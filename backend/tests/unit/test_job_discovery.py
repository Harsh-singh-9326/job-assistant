import pytest
from app.services.apify_service import ApifyService
from app.services.job_normalizer import job_normalizer
from app.services.job_discovery import JobDiscoveryEngine

@pytest.mark.asyncio
async def test_deterministic_deduplication():
    # Two identical jobs must yield identical fingerprints
    job1 = {
        "title": "AWS Cloud Engineer",
        "company": "CloudSphere Technologies",
        "location": "Remote - US",
        "description": "AWS infrastructure role with EC2, S3, Terraform"
    }
    job2 = {
        "title": "aws cloud engineer",
        "company": "  CloudSphere Technologies  ",
        "location": "Remote - US",
        "description": "AWS infrastructure role with EC2, S3, Terraform"
    }
    fp1 = job_normalizer.generate_fingerprint(job1["title"], job1["company"], job1["location"])
    fp2 = job_normalizer.generate_fingerprint(job2["title"], job2["company"], job2["location"])
    assert fp1 == fp2, "Fingerprints must be identical for same normalized title/company/location"

    # Distinct jobs must yield distinct fingerprints
    job3 = {
        "title": "Junior DevOps Engineer",
        "company": "CloudSphere Technologies",
        "location": "Remote - US"
    }
    fp3 = job_normalizer.generate_fingerprint(job3["title"], job3["company"], job3["location"])
    assert fp1 != fp3, "Distinct titles must produce different fingerprints"

@pytest.mark.asyncio
async def test_job_normalizer_skill_extraction():
    raw_desc = (
        "We are looking for a Cloud DevOps Engineer with extensive AWS experience, "
        "including EC2, S3, VPC, Docker containers, Kubernetes, Terraform IaC, "
        "and strong Linux administration with Bash and Python scripting."
    )
    skills = job_normalizer.extract_skills_from_text(raw_desc)
    assert "AWS" in skills
    assert "Docker" in skills
    assert "Terraform" in skills
    assert "Linux" in skills
    assert "Bash" in skills

@pytest.mark.asyncio
async def test_apify_service_fallback_feed():
    service = ApifyService(api_token=None)
    assert not service.is_configured()
    
    # Scrapes using high-fidelity fallback feed
    jobs = await service.scrape_source("linkedin", ["AWS Cloud Engineer", "DevOps"], limit=5)
    assert len(jobs) > 0
    for j in jobs:
        assert "title" in j
        assert "company_name" in j
        assert "fingerprint" in j
        assert len(j["required_skills"]) > 0

@pytest.mark.asyncio
async def test_multi_source_discovery(test_db):
    engine = JobDiscoveryEngine()
    result = await engine.run_discovery_cycle(
        db=test_db,
        custom_keywords=["AWS Cloud Engineer", "Junior DevOps", "Linux Administrator"],
        sources=["linkedin", "indeed"],
        location="Remote"
    )
    assert result["discovered_count"] >= 5
    assert result["duplicate_count"] >= 0
