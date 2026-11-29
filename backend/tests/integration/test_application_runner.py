import pytest
from app.services.application_runner import application_runner
from app.models.job import JobPosting
from app.models.application import Application
from app.models.resume import TailoredResume

@pytest.mark.asyncio
async def test_portal_detection():
    assert application_runner.detect_portal_type("https://boards.greenhouse.io/company/jobs/123") == "greenhouse"
    assert application_runner.detect_portal_type("https://jobs.lever.co/company/abc") == "lever"
    assert application_runner.detect_portal_type("https://company.myworkdayjobs.com/en-US/careers") == "workday"
    assert application_runner.detect_portal_type("https://www.linkedin.com/jobs/view/456") == "linkedin_easy_apply"
    assert application_runner.detect_portal_type("https://www.indeed.com/viewjob?jk=789") == "indeed"
    assert application_runner.detect_portal_type("https://www.naukri.com/job-listings-101") == "naukri"
    assert application_runner.detect_portal_type("https://company.com/careers") == "generic"

@pytest.mark.asyncio
async def test_assisted_apply_approval_gate_enforcement(test_db, verified_user_profile):
    user, profile = verified_user_profile
    job = JobPosting(
        source="linkedin",
        title="AWS DevOps Specialist",
        company_name="Apex Global Networks",
        location="Remote",
        description_raw="Manage AWS deployments and CI/CD pipelines.",
        required_skills=["AWS", "Docker", "CI/CD"],
        application_url="https://apexglobal.com/apply/123",
        fingerprint="fp-apex-app-1"
    )
    test_db.add(job)
    await test_db.flush()

    tailored_resume = TailoredResume(
        match_id=None,
        user_id=user.id,
        title="Tailored Resume - AWS DevOps",
        targeted_summary="Experienced DevOps Engineer with AWS and CI/CD background.",
        pdf_path="/tmp/mock_resume.pdf"
    )
    test_db.add(tailored_resume)
    await test_db.flush()

    # Prepare application in Assisted Mode
    app_record = await application_runner.prepare_application(
        db=test_db,
        user=user,
        profile=profile,
        job=job,
        tailored_resume=tailored_resume,
        mode="assisted"
    )
    assert app_record is not None
    assert app_record.status == "Ready_For_Approval"
    assert app_record.approval_status == "pending_review"

    # Verify sensitive questions were detected and flagged
    form_data = app_record.form_questions_answers or []
    assert len(form_data) > 0
    sensitive_items = [item for item in form_data if item.get("requires_approval")]
    assert len(sensitive_items) > 0, "Salary, sponsorship, or legal declarations must be flagged for review"

    # Verify approval gate: submission without user approval is rejected
    unapproved_res = await application_runner.execute_submission(
        db=test_db,
        application=app_record,
        user_approved=False
    )
    assert unapproved_res["status"] == "pending_approval"
    assert app_record.status == "Ready_For_Approval"

    # User explicitly approves and submits application
    submission_res = await application_runner.execute_submission(
        db=test_db,
        application=app_record,
        user_approved=True
    )
    assert submission_res["status"] == "success"
    assert app_record.status == "Applied"
    assert app_record.approval_status == "approved"

@pytest.mark.asyncio
async def test_duplicate_application_prevention(test_db, verified_user_profile):
    user, profile = verified_user_profile
    job = JobPosting(
        source="test",
        title="Linux Administrator",
        company_name="RedHat Labs",
        location="Remote",
        description_raw="Linux server maintenance.",
        fingerprint="fp-duplicate-check-1"
    )
    test_db.add(job)
    await test_db.flush()

    # First application
    app1 = Application(
        user_id=user.id,
        job_id=job.id,
        status="Applied",
        mode="assisted",
        approval_status="approved"
    )
    test_db.add(app1)
    await test_db.commit()

    # Attempting second preparation for same job must detect duplicate
    tailored_resume = TailoredResume(user_id=user.id, title="Test", targeted_summary="Summary", pdf_path="/tmp/test.pdf")
    test_db.add(tailored_resume)
    await test_db.flush()

    app2 = await application_runner.prepare_application(
        db=test_db,
        user=user,
        profile=profile,
        job=job,
        tailored_resume=tailored_resume,
        mode="assisted"
    )
    assert app2.id == app1.id, "Duplicate application should return existing application record"
