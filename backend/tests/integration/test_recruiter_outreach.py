import pytest
from app.services.recruiter_service import recruiter_service
from app.services.outreach_service import outreach_service
from app.models.job import JobPosting
from app.models.recruiter import Recruiter, OutreachMessage

@pytest.mark.asyncio
async def test_recruiter_extraction_from_job(test_db):
    job = JobPosting(
        source="linkedin",
        title="Junior Cloud Operations Engineer",
        company_name="CloudMatrix Systems",
        location="Remote",
        description_raw=(
            "Join our team! Hiring Manager: Jessica Sanders (Technical Lead). "
            "Please send questions to jessica.sanders@cloudmatrix.io. "
            "LinkedIn: https://www.linkedin.com/in/jessica-sanders-cloudops"
        ),
        recruiter_name="Jessica Sanders",
        recruiter_email="jessica.sanders@cloudmatrix.io",
        recruiter_linkedin="https://www.linkedin.com/in/jessica-sanders-cloudops",
        fingerprint="fp-cloudmatrix-rec-1"
    )
    test_db.add(job)
    await test_db.commit()

    recruiters = await recruiter_service.discover_recruiters_for_job(test_db, job.id)
    assert len(recruiters) > 0
    rec = recruiters[0]
    assert rec.full_name == "Jessica Sanders"
    assert rec.email == "jessica.sanders@cloudmatrix.io"
    assert "linkedin.com/in/jessica-sanders" in rec.linkedin_url

@pytest.mark.asyncio
async def test_outreach_drafting_email_and_linkedin(test_db, verified_user_profile):
    user, profile = verified_user_profile
    recruiter = Recruiter(
        company_name="CloudMatrix Systems",
        full_name="Jessica Sanders",
        title="Technical Recruiter",
        email="jessica.sanders@cloudmatrix.io",
        linkedin_url="https://www.linkedin.com/in/jessica-sanders-cloudops"
    )
    test_db.add(recruiter)
    await test_db.commit()

    # 1. Test Cold Email Draft
    email_draft = await outreach_service.generate_outreach_draft(
        db=test_db,
        user=user,
        profile=profile,
        recruiter=recruiter,
        channel="email"
    )
    assert email_draft is not None
    assert email_draft.channel == "email"
    assert email_draft.status == "drafted"
    assert email_draft.approval_status == "pending_review"
    assert len(email_draft.subject) > 5
    assert len(email_draft.body) > 30
    assert "Jessica" in email_draft.body or "CloudMatrix" in email_draft.body

    # 2. Test LinkedIn Connection Note (strictly <= 300 characters)
    linkedin_note = await outreach_service.generate_outreach_draft(
        db=test_db,
        user=user,
        profile=profile,
        recruiter=recruiter,
        channel="linkedin_connection"
    )
    assert linkedin_note is not None
    assert linkedin_note.channel == "linkedin_connection"
    assert len(linkedin_note.body) <= 300, f"LinkedIn connection note length {len(linkedin_note.body)} exceeds 300 chars"

@pytest.mark.asyncio
async def test_outreach_approval_workflow(test_db, verified_user_profile):
    user, profile = verified_user_profile
    recruiter = Recruiter(company_name="TechInc", full_name="Sarah Connor")
    test_db.add(recruiter)
    await test_db.flush()

    msg = OutreachMessage(
        user_id=user.id,
        recruiter_id=recruiter.id,
        channel="email",
        subject="Introduction",
        body="Hello Sarah, I noticed your opening.",
        status="drafted",
        approval_status="pending_review"
    )
    test_db.add(msg)
    await test_db.commit()

    # User approves message
    res = await outreach_service.send_or_approve_outreach(test_db, msg, action="approve")
    assert res["status"] == "success"
    assert msg.status == "sent"
    assert msg.approval_status == "approved"
    assert msg.sent_at is not None
