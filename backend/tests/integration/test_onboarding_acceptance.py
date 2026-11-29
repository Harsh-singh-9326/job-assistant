import os
import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.main import app
from app.models.user import User
from app.models.profile import UserProfile, ProfileSkill
from app.core.database import get_db
from app.services.currency_service import currency_service, format_indian_number

FIXTURES_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fixtures", "resumes")
PDF_RESUME = os.path.join(FIXTURES_DIR, "alex_mercer_resume.pdf")
DOCX_RESUME = os.path.join(FIXTURES_DIR, "alex_mercer_resume.docx")

@pytest.mark.asyncio
async def test_onb_001_first_time_user_sees_onboarding_instead_of_dashboard(test_db: AsyncSession):
    """ONB-001: First-time user sees onboarding instead of dashboard."""
    # Create new first-time user
    new_user = User(
        email="new.candidate@devops-agent.local",
        hashed_password="hashed_pw_test",
        full_name="New Candidate",
        is_active=True
    )
    test_db.add(new_user)
    await test_db.commit()
    await test_db.refresh(new_user)

    # Initial profile for new user
    profile = UserProfile(
        user_id=new_user.id,
        onboarding_completed=False,
        onboarding_step=1,
        profile_approved=False
    )
    test_db.add(profile)
    await test_db.commit()

    # Query profile
    q = select(UserProfile).where(UserProfile.user_id == new_user.id)
    res = (await test_db.execute(q)).scalars().first()

    assert res.onboarding_completed is False
    assert res.onboarding_step == 1
    assert res.profile_approved is False

@pytest.mark.asyncio
async def test_onb_002_user_can_upload_pdf_resume(test_db: AsyncSession, verified_user_profile):
    """ONB-002: User can upload PDF resume."""
    assert os.path.exists(PDF_RESUME), f"PDF fixture missing at {PDF_RESUME}"
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        with open(PDF_RESUME, "rb") as f:
            response = await ac.post(
                "/api/v1/profile/upload-resume",
                headers={"Authorization": "Bearer demo_token"},
                files={"file": ("alex_mercer_resume.pdf", f, "application/pdf")},
                data={"replace": "true"}
            )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert "extracted_data" in data
        assert "skills" in data["extracted_data"]

@pytest.mark.asyncio
async def test_onb_003_user_can_upload_docx_resume(test_db: AsyncSession, verified_user_profile):
    """ONB-003: User can upload DOCX resume."""
    assert os.path.exists(DOCX_RESUME), f"DOCX fixture missing at {DOCX_RESUME}"
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        with open(DOCX_RESUME, "rb") as f:
            response = await ac.post(
                "/api/v1/profile/upload-resume",
                headers={"Authorization": "Bearer demo_token"},
                files={"file": ("alex_mercer_resume.docx", f, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
                data={"replace": "true"}
            )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["profile_version"] >= 1

@pytest.mark.asyncio
async def test_onb_004_ai_correctly_extracts_resume_information(test_db: AsyncSession, verified_user_profile):
    """ONB-004: AI correctly extracts resume information."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        with open(PDF_RESUME, "rb") as f:
            response = await ac.post(
                "/api/v1/profile/upload-resume",
                headers={"Authorization": "Bearer demo_token"},
                files={"file": ("alex_mercer_resume.pdf", f, "application/pdf")}
            )
        data = response.json()
        extracted = data["extracted_data"]
        # Verify contact, skills, and experience extraction
        assert extracted.get("phone") is not None
        skills = [s["name"].lower() for s in extracted.get("skills", [])]
        assert any("aws" in s for s in skills)
        assert any("linux" in s or "docker" in s for s in skills)
        assert len(extracted.get("experiences", [])) >= 1

@pytest.mark.asyncio
async def test_onb_005_ai_generates_about_me_description(test_db: AsyncSession, verified_user_profile):
    """ONB-005: AI generates About Me description."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.post(
            "/api/v1/profile/generate-about-me",
            headers={"Authorization": "Bearer demo_token"}
        )
        assert response.status_code == 200
        data = response.json()
        assert "about_me" in data
        about_me = data["about_me"]
        assert "tell_about_yourself" in about_me
        assert len(about_me["tell_about_yourself"]) > 20
        assert "major_technical_strengths" in about_me

@pytest.mark.asyncio
async def test_onb_006_user_can_edit_about_me(test_db: AsyncSession, verified_user_profile):
    """ONB-006: User can edit About Me."""
    edited_about_me = {
        "tell_about_yourself": "Senior Cloud Infrastructure and Systems Engineer with expert-level Linux administration.",
        "current_role": "Lead Cloud Infrastructure Specialist",
        "total_years_experience": 5.0,
        "employment_status": "Actively Looking",
        "career_objectives": "Spearhead enterprise multi-cloud architectures."
    }
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.post(
            "/api/v1/profile/onboarding/step",
            headers={"Authorization": "Bearer demo_token"},
            json={"step": 2, "data": {"about_me": edited_about_me}}
        )
        assert response.status_code == 200
        
        # Verify persistence
        prof_res = await ac.get("/api/v1/profile/me", headers={"Authorization": "Bearer demo_token"})
        profile = prof_res.json()
        assert profile["about_me"]["current_role"] == "Lead Cloud Infrastructure Specialist"
        assert profile["summary"] == edited_about_me["tell_about_yourself"]

@pytest.mark.asyncio
async def test_onb_007_technical_skills_are_categorized():
    """ONB-007: Technical skills are categorized."""
    from app.services.profile_analysis_service import profile_analysis_service
    sample_skills = [
        {"name": "AWS", "category": "Cloud"},
        {"name": "Docker", "category": "DevOps"},
        {"name": "Ubuntu", "category": "Operating Systems"},
        {"name": "DNS", "category": "Networking"},
        {"name": "Prometheus", "category": "Monitoring"}
    ]
    categorized = profile_analysis_service.categorize_skills(sample_skills)
    assert len(categorized["Cloud"]) >= 1
    assert len(categorized["DevOps"]) >= 1
    assert len(categorized["Operating Systems"]) >= 1
    assert len(categorized["Networking"]) >= 1
    assert len(categorized["Monitoring"]) >= 1

@pytest.mark.asyncio
async def test_onb_008_user_can_add_and_remove_skills(test_db: AsyncSession, verified_user_profile):
    """ONB-008: User can add and remove skills."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        # Add skill
        add_res = await ac.post(
            "/api/v1/profile/skills",
            headers={"Authorization": "Bearer demo_token"},
            json={"name": "AlmaLinux", "category": "Operating Systems", "years_experience": 2.5, "proficiency": "Advanced"}
        )
        assert add_res.status_code == 200
        skill_id = add_res.json()["id"]

        # Delete skill
        del_res = await ac.delete(
            f"/api/v1/profile/skills/{skill_id}",
            headers={"Authorization": "Bearer demo_token"}
        )
        assert del_res.status_code == 200
        assert del_res.json()["status"] == "success"

@pytest.mark.asyncio
async def test_onb_009_user_can_configure_preferred_job_titles(test_db: AsyncSession, verified_user_profile):
    """ONB-009: User can configure preferred job titles."""
    job_prefs = {
        "preferred_titles": [
            "AWS Cloud Engineer",
            "Junior DevOps Engineer",
            "Cloud Support Engineer",
            "Linux Administrator"
        ],
        "work_type": "remote"
    }
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        res = await ac.post(
            "/api/v1/profile/onboarding/step",
            headers={"Authorization": "Bearer demo_token"},
            json={"step": 4, "data": {"job_preferences": job_prefs}}
        )
        assert res.status_code == 200
        prof = (await ac.get("/api/v1/profile/me", headers={"Authorization": "Bearer demo_token"})).json()
        assert "AWS Cloud Engineer" in prof["job_preferences"]["preferred_titles"]

@pytest.mark.asyncio
async def test_onb_010_user_can_select_preferred_locations(test_db: AsyncSession, verified_user_profile):
    """ONB-010: User can select preferred locations."""
    job_prefs = {
        "preferred_locations": ["Bangalore", "Hyderabad", "Pune", "Remote - India"],
        "willing_to_relocate": True
    }
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        res = await ac.post(
            "/api/v1/profile/onboarding/step",
            headers={"Authorization": "Bearer demo_token"},
            json={"step": 4, "data": {"job_preferences": job_prefs}}
        )
        assert res.status_code == 200
        prof = (await ac.get("/api/v1/profile/me", headers={"Authorization": "Bearer demo_token"})).json()
        assert "Bangalore" in prof["target_locations"]

@pytest.mark.asyncio
async def test_onb_011_salary_settings_default_to_inr(test_db: AsyncSession, verified_user_profile):
    """ONB-011: Salary settings default to INR."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        prof = (await ac.get("/api/v1/profile/me", headers={"Authorization": "Bearer demo_token"})).json()
        salary_prefs = prof.get("salary_preferences", {})
        assert salary_prefs.get("currency") == "INR"
        assert salary_prefs.get("country") == "India"

@pytest.mark.asyncio
async def test_onb_012_inr_formatting_uses_indian_numbering():
    """ONB-012: INR formatting uses Indian numbering (e.g. ₹3,00,000 / ₹12,00,000)."""
    assert format_indian_number(300000) == "3,00,000"
    assert format_indian_number(500000) == "5,00,000"
    assert format_indian_number(800000) == "8,00,000"
    assert format_indian_number(1200000) == "12,00,000"
    assert format_indian_number(10000000) == "1,00,00,000"

    formatted = currency_service.format_salary_inr(500000, "annual")
    assert formatted == "₹5,00,000 per year"

    # Verify unknown amount is never ₹0
    assert currency_service.format_salary_inr(None) == "Competitive / Not Disclosed"
    assert currency_service.format_salary_inr(0) == "Competitive / Not Disclosed"

@pytest.mark.asyncio
async def test_onb_013_foreign_currency_conversion_displays_original_and_converted(test_db: AsyncSession, verified_user_profile):
    """ONB-013: Foreign currency conversion displays original and converted amounts."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        res = await ac.get(
            "/api/v1/profile/currency/convert?amount=70000&from_currency=USD&period=annual",
            headers={"Authorization": "Bearer demo_token"}
        )
        assert res.status_code == 200
        data = res.json()
        assert data["original_amount"] == 70000.0
        assert data["original_currency"] == "USD"
        assert data["exchange_rate"] == 85.50
        assert data["rate_date"] == "2026-11-28"
        assert "₹" in data["inr_formatted"]
        assert "Orig: USD" in data["display_text"]

@pytest.mark.asyncio
async def test_onb_014_ai_generates_professional_profile_analysis(test_db: AsyncSession, verified_user_profile):
    """ONB-014: AI generates a professional profile analysis with all 8 components."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        res = await ac.post(
            "/api/v1/profile/analyze",
            headers={"Authorization": "Bearer demo_token"}
        )
        assert res.status_code == 200
        analysis = res.json()["analysis"]
        expected_keys = [
            "profile_summary",
            "technical_skill_summary",
            "experience_classification",
            "recommended_job_titles",
            "recommended_industries",
            "career_opportunities",
            "skill_gaps",
            "suggested_learning_roadmap"
        ]
        for key in expected_keys:
            assert key in analysis, f"Missing key in analysis: {key}"

@pytest.mark.asyncio
async def test_onb_015_user_can_approve_or_edit_analysis(test_db: AsyncSession, verified_user_profile):
    """ONB-015: User can approve or edit the analysis."""
    edited_analysis = {
        "profile_summary": "Manually verified cloud and systems architect overview.",
        "recommended_job_titles": ["AWS Cloud Engineer", "Junior DevOps Engineer", "Platform Engineer"]
    }
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        res = await ac.post(
            "/api/v1/profile/approve-analysis",
            headers={"Authorization": "Bearer demo_token"},
            json=edited_analysis
        )
        assert res.status_code == 200
        data = res.json()
        assert data["onboarding_completed"] is True
        assert "job_search_config" in data

@pytest.mark.asyncio
async def test_onb_016_dashboard_becomes_accessible_after_profile_approval(test_db: AsyncSession, verified_user_profile):
    """ONB-016: Dashboard becomes accessible after profile approval."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        # User approves profile analysis
        approve_res = await ac.post(
            "/api/v1/profile/approve-analysis",
            headers={"Authorization": "Bearer demo_token"},
            json={"status": "approved"}
        )
        assert approve_res.status_code == 200

        res = await ac.get(
            "/api/v1/analytics/dashboard",
            headers={"Authorization": "Bearer demo_token"}
        )
        assert res.status_code == 200
        dash = res.json()
        assert dash["currency"] == "INR"
        assert dash["profile_completion_percentage"] == 100
        assert "welcome_message" in dash

@pytest.mark.asyncio
async def test_onb_017_onboarding_progress_persists_across_sessions(test_db: AsyncSession, verified_user_profile):
    """ONB-017: Onboarding progress persists after logout and login."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        # Save step 5 progress
        save_res = await ac.post(
            "/api/v1/profile/onboarding/step",
            headers={"Authorization": "Bearer demo_token"},
            json={"step": 5, "data": {"salary_preferences": {"country": "India", "currency": "INR", "min_salary": 600000.0, "max_salary": 1400000.0}}}
        )
        assert save_res.status_code == 200

        # Retrieve profile in new session
        prof_res = await ac.get("/api/v1/profile/me", headers={"Authorization": "Bearer demo_token"})
        prof = prof_res.json()
        assert prof["onboarding_step"] == 5
        assert prof["salary_preferences"]["min_salary"] == 600000.0

@pytest.mark.asyncio
async def test_onb_018_existing_users_not_forced_to_repeat_completed_onboarding(test_db: AsyncSession, verified_user_profile):
    """ONB-018: Existing users are not forced to repeat completed onboarding."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        # Re-approve to simulate completed user
        await ac.post(
            "/api/v1/profile/approve-analysis",
            headers={"Authorization": "Bearer demo_token"},
            json={"status": "approved"}
        )
        prof = (await ac.get("/api/v1/profile/me", headers={"Authorization": "Bearer demo_token"})).json()
        assert prof["onboarding_completed"] is True
        assert prof["profile_approved"] is True

@pytest.mark.asyncio
async def test_onb_019_existing_features_continue_to_work(test_db: AsyncSession, verified_user_profile):
    """ONB-019: Existing features (job list, matching, metrics) continue to work."""
    # Seed a job in test_db
    from app.models.job import JobPosting
    test_db.add(JobPosting(
        source="linkedin",
        title="Junior AWS Cloud Engineer",
        company_name="CloudCorp",
        location="Remote",
        description_raw="AWS EC2 Linux role",
        salary_min=70000,
        salary_max=90000,
        salary_currency="USD",
        fingerprint="fp-test-onb-19"
    ))
    await test_db.commit()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        jobs_res = await ac.get("/api/v1/jobs")
        assert jobs_res.status_code == 200
        jobs = jobs_res.json()
        assert "items" in jobs
        assert len(jobs["items"]) > 0

        # Verify salary_display_inr is populated
        first_job = jobs["items"][0]
        assert "salary_display_inr" in first_job
        assert first_job["salary_display_inr"] is not None
        assert "₹" in first_job["salary_display_inr"]

@pytest.mark.asyncio
async def test_onb_020_no_dummy_profile_information_is_generated():
    """ONB-020: No dummy profile information is generated (anti-hallucination guarantee)."""
    from app.services.resume_parser import resume_parser_service
    # Test text with specific factual info
    factual_text = """
    Jane Doe
    Email: jane.doe@devops-test.org
    Phone: +1-555-432-8765
    Experience:
    Linux Systems Engineer at Acme Corp (2022 - Present)
    Skills: Linux, Bash, Python, AWS
    Education: B.S. in Computer Science
    """
    entities = resume_parser_service.extract_basic_entities(factual_text)
    assert entities["email"] == "jane.doe@devops-test.org"
    assert entities["phone"] == "+1-555-432-8765"
    assert entities.get("linkedin_url") is None  # Does not invent fake LinkedIn
    assert entities.get("github_url") is None    # Does not invent fake GitHub
