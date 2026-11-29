import pytest
from httpx import AsyncClient, ASGITransport
from app.main import app
from app.models.job import JobPosting
from app.models.application import Application
from app.models.recruiter import Recruiter, OutreachMessage

@pytest.mark.asyncio
async def test_dashboard_metrics_correspondence_with_db(test_db, verified_user_profile):
    user, profile = verified_user_profile

    # Seed known records in test_db
    for i in range(5):
        test_db.add(JobPosting(
            source="linkedin",
            title=f"Cloud Ops Engineer {i}",
            company_name=f"Company-{i}",
            location="Remote",
            description_raw="AWS Linux role",
            fingerprint=f"fp-dash-job-{i}"
        ))
    test_db.add(Recruiter(company_name="Company-0", full_name="Alice Recruiter"))
    await test_db.commit()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        # Request dashboard overview with auth header
        resp = await client.get("/api/v1/analytics/dashboard", headers={"Authorization": "Bearer demo_token"})
        assert resp.status_code == 200
        data = resp.json()
        assert "metrics" in data
        assert "pipeline" in data
        assert "best_matching_jobs" in data

        metrics = data["metrics"]
        assert metrics["total_jobs_discovered"] >= 5
        assert metrics["recruiters_identified"] >= 1

@pytest.mark.asyncio
async def test_jobs_filtering_and_pagination(test_db):
    for i in range(15):
        test_db.add(JobPosting(
            source="linkedin" if i % 2 == 0 else "indeed",
            title=f"Specialist Role {i}",
            company_name=f"Enterprise {i}",
            location="Remote" if i % 3 == 0 else "Hybrid",
            work_type="remote" if i % 3 == 0 else "hybrid",
            description_raw="DevOps Linux",
            fingerprint=f"fp-page-job-{i}"
        ))
    await test_db.commit()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        # Test pagination
        resp = await client.get("/api/v1/jobs?page=1&page_size=5")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] >= 15
        assert len(data["items"]) == 5

        # Test source filter
        resp_filter = await client.get("/api/v1/jobs?source=indeed")
        assert resp_filter.status_code == 200
        filtered_data = resp_filter.json()
        for item in filtered_data["items"]:
            assert item["source"] == "indeed"
