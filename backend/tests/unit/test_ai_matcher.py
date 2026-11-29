import pytest
from app.services.ai_matcher import AIMatchingEngine, TRANSFERABLE_MAPPINGS
from app.models.job import JobPosting
from tests.fixtures.dataset_100_jobs import DATASET_100_JOBS

@pytest.mark.asyncio
async def test_transferable_skills_mapping():
    assert "datadog" in TRANSFERABLE_MAPPINGS.get("prometheus", [])
    assert "jenkins" in TRANSFERABLE_MAPPINGS.get("github actions", [])
    assert "python" in TRANSFERABLE_MAPPINGS.get("bash", [])

@pytest.mark.asyncio
async def test_seniority_disqualification():
    engine = AIMatchingEngine()
    # Candidate with 2.5 years experience vs Senior role
    is_disq, reason = engine.is_disqualified_seniority("Senior AWS Cloud Engineer", candidate_years=2.5)
    assert is_disq is True
    assert "Senior level position" in reason

    # Candidate with 5.0 years experience vs Senior role
    is_disq, reason = engine.is_disqualified_seniority("Senior AWS Cloud Engineer", candidate_years=5.0)
    assert is_disq is False

    # Junior position vs candidate with 2.5 years
    is_disq, reason = engine.is_disqualified_seniority("Junior DevOps Engineer", candidate_years=2.5)
    assert is_disq is False

@pytest.mark.asyncio
async def test_dataset_100_jobs_matching(test_db, verified_user_profile):
    """
    Evaluates all 100 representative job descriptions against Alex Mercer's verified profile.
    Alex Mercer: 3 years exp, AWS, Linux, Docker, Terraform, Bash, Python, Git.
    """
    user, profile = verified_user_profile
    engine = AIMatchingEngine()

    results = []
    agreement_count = 0

    for job_dict in DATASET_100_JOBS:
        # Create JobPosting in test_db
        job = JobPosting(
            source="test_dataset",
            external_job_id=job_dict["id"],
            title=job_dict["title"],
            company_name=job_dict["company"],
            location=job_dict["location"],
            work_type="remote" if "Remote" in job_dict["location"] else "hybrid",
            description_raw=job_dict["description"],
            description_cleaned=job_dict["description"],
            required_skills=job_dict["required_skills"],
            experience_min=job_dict["experience_min"],
            fingerprint=f"fp-{job_dict['id']}"
        )
        test_db.add(job)
        await test_db.flush()

        match = await engine.evaluate_match(test_db, profile, job, force_recalculate=True)
        results.append({
            "id": job_dict["id"],
            "title": job.title,
            "category_domain": job_dict["category_domain"],
            "expected_tier": job_dict["expected_match_tier"],
            "actual_tier": match.category,
            "score": match.overall_score
        })

        # Check agreement:
        # Non-matching and Senior should be Low Match (<60) or Potential Match (<75)
        if job_dict["expected_match_tier"] == match.category:
            agreement_count += 1
        elif (job_dict["expected_match_tier"] in ["Excellent Match", "Strong Match"]) and (match.category in ["Excellent Match", "Strong Match"]):
            agreement_count += 1
        elif (job_dict["expected_match_tier"] == "Low Match") and (match.category in ["Low Match", "Potential Match"]):
            agreement_count += 1

    total_tested = len(DATASET_100_JOBS)
    agreement_rate = (agreement_count / total_tested) * 100
    print(f"\n[AI MATCHING ENGINE EVALUATION on {total_tested} JOBS]")
    print(f"Agreement Rate: {agreement_rate:.2f}% (Threshold: >= 85.0%)")
    
    mismatches = [
        r for r in results 
        if not (
            (r["expected_tier"] == r["actual_tier"]) or
            (r["expected_tier"] in ["Excellent Match", "Strong Match"] and r["actual_tier"] in ["Excellent Match", "Strong Match"]) or
            (r["expected_tier"] == "Low Match" and r["actual_tier"] in ["Low Match", "Potential Match"])
        )
    ]
    for m in mismatches:
        print("MISMATCH:", m["title"], "Expected:", m["expected_tier"], "Actual:", m["actual_tier"], "Score:", m["score"])

    # Unrelated jobs check
    unrelated_results = [r for r in results if r["category_domain"] == "Non-Matching"]
    for ur in unrelated_results:
        assert ur["score"] < 60.0, f"Unrelated job '{ur['title']}' must have score < 60, got {ur['score']}"
        assert ur["actual_tier"] == "Low Match"

    assert agreement_rate >= 85.0, f"Expected agreement >= 85%, got {agreement_rate:.2f}%"
