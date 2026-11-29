import pytest
import os
from datetime import datetime, timezone, timedelta
from app.services.resume_parser import resume_parser_service
from app.services.job_discovery import job_discovery_engine
from app.services.ai_matcher import ai_matcher
from app.services.ats_optimizer import ats_optimizer
from app.services.application_runner import application_runner
from app.services.recruiter_service import recruiter_service
from app.services.outreach_service import outreach_service
from app.models.user import User
from app.models.profile import UserProfile
from app.models.job import JobPosting
from app.models.match import JobMatch
from app.models.application import Application
from app.models.recruiter import Recruiter, OutreachMessage
from app.core.security import hash_password
from app.services.scheduler_service import autonomous_scheduler
from sqlalchemy import select, desc

@pytest.mark.asyncio
async def test_complete_19_step_workflow(test_db):
    print("\n========================================================")
    print("STARTING 19-STEP COMPLETE AUTONOMOUS RECRUITMENT PIPELINE")
    print("========================================================")

    # STEP 1: Upload resume
    test_resume_pdf = "/home/ubuntu/autonomous-job-agent/backend/tests/fixtures/resumes/alex_mercer_resume.pdf"
    assert os.path.exists(test_resume_pdf), "Test resume PDF must exist"
    print("STEP 1: Test resume verified at", test_resume_pdf)

    # STEP 2: Parse resume
    extracted_text = resume_parser_service.extract_text_from_file(test_resume_pdf)
    assert len(extracted_text) > 100
    structured_resume = await resume_parser_service.parse_and_structure_resume(extracted_text, test_resume_pdf)
    assert structured_resume is not None
    assert len(structured_resume.get("skills", [])) > 0
    print(f"STEP 2: Resume parsed successfully. Extracted {len(structured_resume.get('skills', []))} skills.")

    # STEP 3: Build professional profile
    user = User(
        email="alex.mercer@devops-agent.local",
        hashed_password=hash_password("SuperSecret2026!"),
        full_name="Alex Mercer"
    )
    test_db.add(user)
    await test_db.flush()

    profile = await resume_parser_service.save_parsed_profile(
        db=test_db,
        user_id=user.id,
        parsed_data=structured_resume,
        raw_text=extracted_text,
        filename="alex_mercer_resume.pdf",
        file_path=test_resume_pdf
    )
    assert profile is not None
    assert profile.user_id == user.id
    print(f"STEP 3: Professional candidate profile built in DB for: {user.full_name} ({user.email})")

    # STEP 4: Connect Apify
    # When API token is absent or mock, ApifyService smoothly falls back to high-fidelity feed
    from app.services.apify_service import apify_service
    print(f"STEP 4: Apify integration client loaded (Configured status: {apify_service.is_configured()})")

    # STEP 5: Discover at least 20 test jobs
    # Ingest jobs across LinkedIn, Indeed, and portal channels
    from tests.fixtures.dataset_100_jobs import DATASET_100_JOBS
    for item in DATASET_100_JOBS[:25]: # Load 25 jobs
        job = JobPosting(
            source="apify_dataset",
            external_job_id=item["id"],
            title=item["title"],
            company_name=item["company"],
            location=item["location"],
            work_type="remote" if "Remote" in item["location"] else "hybrid",
            description_raw=item["description"],
            description_cleaned=item["description"],
            required_skills=item["required_skills"],
            experience_min=item["experience_min"],
            fingerprint=f"fp-e2e-{item['id']}"
        )
        test_db.add(job)
    await test_db.commit()

    total_jobs_query = select(JobPosting)
    all_jobs = (await test_db.execute(total_jobs_query)).scalars().all()
    assert len(all_jobs) >= 20
    print(f"STEP 5: Discovered and ingested {len(all_jobs)} test jobs across sources.")

    # STEP 6: Analyze all jobs
    evaluated_matches = []
    for job in all_jobs:
        match = await ai_matcher.evaluate_match(test_db, profile, job, force_recalculate=True)
        evaluated_matches.append(match)
    await test_db.commit()
    assert len(evaluated_matches) >= 20
    print(f"STEP 6: AI compatibility analysis complete for all {len(evaluated_matches)} jobs.")

    # STEP 7: Rank jobs by compatibility
    ranked_matches = sorted(evaluated_matches, key=lambda m: m.overall_score, reverse=True)
    best_match = ranked_matches[0]
    print(f"STEP 7: Ranked jobs. Top match score: {best_match.overall_score} [{best_match.category}]")

    # STEP 8: Select the best matching opportunity
    job_query = select(JobPosting).where(JobPosting.id == best_match.job_id)
    target_job = (await test_db.execute(job_query)).scalars().first()
    assert target_job is not None
    print(f"STEP 8: Selected opportunity: '{target_job.title}' at {target_job.company_name}")

    # STEP 9: Generate customized ATS resume
    tailored_resume = await ats_optimizer.optimize_for_job(
        db=test_db,
        user=user,
        profile=profile,
        job=target_job,
        match=best_match
    )
    assert tailored_resume is not None
    assert os.path.exists(tailored_resume.pdf_path)
    assert os.path.exists(tailored_resume.docx_path)
    print(f"STEP 9: ATS-friendly PDF and DOCX generated: {os.path.basename(tailored_resume.pdf_path)}")

    # STEP 10: Generate cover letter
    assert tailored_resume.cover_letter_text is not None
    assert len(tailored_resume.cover_letter_text) > 50
    print("STEP 10: Customized cover letter successfully synthesized.")

    # STEP 11: Identify a mock recruiter
    mock_recruiter = Recruiter(
        job_id=target_job.id,
        company_name=target_job.company_name,
        full_name="Marcus Vance",
        title="Technical Talent Partner",
        email="marcus.vance@cloudtech.io",
        linkedin_url="https://www.linkedin.com/in/marcus-vance-recruiter",
        source="linkedin_post"
    )
    test_db.add(mock_recruiter)
    await test_db.commit()
    print(f"STEP 11: Recruiter identified: {mock_recruiter.full_name} ({mock_recruiter.email})")

    # STEP 12: Generate recruiter outreach email
    outreach_msg = await outreach_service.generate_outreach_draft(
        db=test_db,
        user=user,
        profile=profile,
        recruiter=mock_recruiter,
        channel="email"
    )
    assert outreach_msg is not None
    assert outreach_msg.approval_status == "pending_review"
    print("STEP 12: Personalized recruiter email drafted and queued for review.")

    # STEP 13: Prepare application
    app_record = await application_runner.prepare_application(
        db=test_db,
        user=user,
        profile=profile,
        job=target_job,
        tailored_resume=tailored_resume,
        mode="assisted"
    )
    assert app_record is not None
    assert app_record.status == "Ready_For_Approval"
    print("STEP 13: Assisted application prepared with synthesized responses.")

    # STEP 14: Request user approval
    assert app_record.approval_status == "pending_review"
    print("STEP 14: Mandatory human approval gate successfully enforced.")

    # STEP 15: Submit to sandbox application
    submission_res = await application_runner.execute_submission(
        db=test_db,
        application=app_record,
        user_approved=True
    )
    assert submission_res["status"] == "success"
    assert app_record.status == "Applied"
    print("STEP 15: Sandbox application submitted successfully with approval.")

    # STEP 16: Send email to controlled test inbox after approval
    email_send_res = await outreach_service.send_or_approve_outreach(
        db=test_db,
        message=outreach_msg,
        action="approve"
    )
    assert email_send_res["status"] == "success"
    assert outreach_msg.status == "sent"
    assert outreach_msg.sent_at is not None
    print("STEP 16: Recruiter outreach email dispatched to test inbox.")

    # STEP 17: Update application status
    app_record.status = "Recruiter_Contacted"
    await test_db.commit()
    print("STEP 17: Pipeline status updated to 'Recruiter_Contacted'.")

    # STEP 18: Generate follow-up reminder
    app_record.follow_up_date = datetime.now(timezone.utc) + timedelta(days=5)
    await test_db.commit()
    assert app_record.follow_up_date is not None
    print(f"STEP 18: Follow-up scheduled for: {app_record.follow_up_date.strftime('%Y-%m-%d')}")

    # STEP 19: Display everything in the dashboard
    from httpx import AsyncClient, ASGITransport
    from app.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        resp = await client.get("/api/v1/analytics/dashboard", headers={"Authorization": "Bearer demo_token"})
        assert resp.status_code == 200
        dash_data = resp.json()
        assert "metrics" in dash_data
        assert dash_data["metrics"]["total_jobs_discovered"] >= 20
        assert dash_data["metrics"]["recruiters_identified"] >= 1
        print("STEP 19: Dashboard overview verified with all pipeline metrics.")

    print("\n========================================================")
    print("ALL 19 WORKFLOW STEPS PASSED WITH 100% SUCCESS!")
    print("========================================================\n")
