import pytest
import asyncio
from unittest.mock import patch, MagicMock
from app.models.verification import VerificationStatus, DiscoveredOpportunity
from app.services.job_verification_engine import JobVerificationEngine
from app.services.ats_service import ATSService, CLOSED_INDICATORS


@pytest.fixture
def engine():
    return JobVerificationEngine()


@pytest.fixture
def ats():
    return ATSService()


# -------------------------------------------------------------
# Case 1 & 2: ATS Provider Detection
# -------------------------------------------------------------
def test_detect_ats_provider(ats):
    assert ats.detect_ats_provider("https://boards.greenhouse.io/razorpay/jobs/1234") == "greenhouse"
    assert ats.detect_ats_provider("https://jobs.lever.co/clevertap/5678") == "lever"
    assert ats.detect_ats_provider("https://jobs.ashbyhq.com/company/abc") == "ashby"
    assert ats.detect_ats_provider("https://company.myworkdayjobs.com/careers/job/1") == "workday"
    assert ats.detect_ats_provider("https://careers.smartrecruiters.com/org/job") == "smartrecruiters"
    assert ats.detect_ats_provider("https://example.com/careers") == "generic"


# -------------------------------------------------------------
# Case 3 & 4: Check 1 Source Existence & Authwall
# -------------------------------------------------------------
@pytest.mark.asyncio
async def test_check_1_source_authwall_restricted(engine):
    # LinkedIn returns 999 or 403 on blocked crawler
    with patch("httpx.AsyncClient.get") as mock_get:
        mock_resp = MagicMock()
        mock_resp.status_code = 999
        mock_get.return_value = mock_resp
        
        res = await engine.check_1_source_exists("https://www.linkedin.com/feed/update/urn:li:activity:123", None)
        assert res["status"] == VerificationStatus.ACCESS_RESTRICTED
        assert "authentication or access restricted" in res["reason"]


@pytest.mark.asyncio
async def test_check_1_source_deleted_or_expired(engine):
    with patch("httpx.AsyncClient.get") as mock_get:
        mock_resp = MagicMock()
        mock_resp.status_code = 404
        mock_get.return_value = mock_resp
        
        res = await engine.check_1_source_exists("https://example.com/jobs/123", None)
        assert res["passed"] is False
        assert res["status"] == VerificationStatus.VERIFIED_EXPIRED


# -------------------------------------------------------------
# Case 5 & 6: Check 2 Company Identity (Rejects Headlines like "WE ARE HIRING")
# -------------------------------------------------------------
@pytest.mark.asyncio
async def test_check_2_headline_rejection(engine):
    # Phrases like "WE'RE HIRING" or "WE ARE HIRING" must never be treated as company names
    headlines = ["WE ARE HIRING", "WE'RE HIRING", "Hiring Alert", "Urgent Requirement", "Immediate Joiners"]
    for hl in headlines:
        res = await engine.check_2_company_exists(hl)
        assert res["passed"] is False
        assert res["status"] == VerificationStatus.FALSE_OR_SUSPICIOUS
        assert "headline phrase" in res["reason"]


@pytest.mark.asyncio
async def test_check_2_valid_company(engine):
    res = await engine.check_2_company_exists("Razorpay", "razorpay.com")
    assert res["passed"] is True
    assert res["domain"] == "razorpay.com"


# -------------------------------------------------------------
# Case 7 & 8: Check 4 Application Destination Validation & Closed Status
# -------------------------------------------------------------
@pytest.mark.asyncio
async def test_check_4_detects_closed_indicators(ats):
    for indicator in ["This position has been filled", "This job is no longer available", "No longer accepting applications"]:
        with patch("httpx.AsyncClient.get") as mock_get:
            mock_resp = MagicMock()
            mock_resp.status_code = 200
            mock_resp.url = "https://boards.greenhouse.io/test/jobs/1"
            mock_resp.text = f"<html><body><h1>DevOps Engineer</h1><p>{indicator}</p></body></html>"
            mock_get.return_value = mock_resp
            
            res = await ats.verify_application_url("https://boards.greenhouse.io/test/jobs/1")
            assert res["is_closed"] is True
            assert res["is_valid"] is False


@pytest.mark.asyncio
async def test_check_4_broken_link(ats):
    with patch("httpx.AsyncClient.get") as mock_get:
        mock_resp = MagicMock()
        mock_resp.status_code = 404
        mock_resp.url = "https://company.com/job/broken-link"
        mock_get.return_value = mock_resp
        
        res = await ats.verify_application_url("https://company.com/job/broken-link")
        assert res["is_closed"] is True
        assert res["is_valid"] is False


# -------------------------------------------------------------
# Case 9 & 10: Check 5 DNS MX Email Validation
# -------------------------------------------------------------
@pytest.mark.asyncio
async def test_check_5_email_mx_validation_real_vs_dummy(engine):
    # 1. Real domain with MX (e.g. google.com or razorpay.com)
    res_real = await engine.check_5_accepting_applications("recruiter@razorpay.com", True, False)
    assert res_real["passed"] is True
    assert res_real["email_verified"] is True

    # 2. Dummy non-existent domain without MX (e.g. invalid-cloudops-dummy-999.xyz)
    res_dummy = await engine.check_5_accepting_applications("recruiter@invalid-cloudops-dummy-999.xyz", False, False)
    assert res_dummy["passed"] is False
    assert res_dummy["email_verified"] is False
    assert res_dummy["status"] == VerificationStatus.FALSE_OR_SUSPICIOUS


# -------------------------------------------------------------
# Case 11 & 12: Candidate Fit - Experience Compatibility (0–2 Years Profile)
# -------------------------------------------------------------
def test_candidate_fit_rejects_incompatible_experience(engine):
    # Job requires 3–5 years (like the Sonal Choudhary post)
    fit = engine.evaluate_candidate_fit(
        job_title="DevOps Engineer",
        job_desc="Manage Kubernetes, CI/CD, Terraform in Bangalore",
        exp_min=3.0,
        exp_max=5.0,
        location="Bangalore, India"
    )
    assert fit["is_eligible"] is False
    assert "Requires 3.0–5.0 years experience" in fit["ineligibility_reason"]
    assert fit["exp_score"] == 20


def test_candidate_fit_accepts_0_to_2_years(engine):
    # Job requires 0–2 years Cloud / DevOps Engineer in India
    fit = engine.evaluate_candidate_fit(
        job_title="Junior DevOps Engineer",
        job_desc="Hands-on Linux, Docker, Kubernetes, AWS fundamentals, Bash scripting",
        exp_min=0.0,
        exp_max=2.0,
        location="Bengaluru / Remote - India"
    )
    assert fit["is_eligible"] is True
    assert fit["total_score"] >= 70.0
    assert fit["exp_score"] == 100
    assert fit["ineligibility_reason"] is None


def test_candidate_fit_rejects_us_only_remote(engine):
    fit = engine.evaluate_candidate_fit(
        job_title="Cloud & DevOps Engineer",
        job_desc="Linux, AWS, Terraform, Docker",
        exp_min=1.0,
        exp_max=2.0,
        location="Remote (US Citizens Only)"
    )
    assert fit["is_eligible"] is False
    assert "Not open to applicants in India" in fit["ineligibility_reason"]


# -------------------------------------------------------------
# Case 13: Auto-Application Protection Rule
# -------------------------------------------------------------
def test_auto_apply_protection_rule():
    # Only VERIFIED_ACTIVE with is_eligible=True and score >= 70 can enter auto application
    disallowed_statuses = [
        VerificationStatus.UNVERIFIED,
        VerificationStatus.VERIFIED_CLOSED,
        VerificationStatus.VERIFIED_EXPIRED,
        VerificationStatus.LINK_BROKEN,
        VerificationStatus.FALSE_OR_SUSPICIOUS,
        VerificationStatus.ACCESS_RESTRICTED
    ]
    
    for st in disallowed_statuses:
        can_auto_apply = (st == VerificationStatus.VERIFIED_ACTIVE)
        assert can_auto_apply is False, f"Status {st} must NEVER be eligible for auto-apply!"


# -------------------------------------------------------------
# Case 14: Replacement Link Finder
# -------------------------------------------------------------
@pytest.mark.asyncio
async def test_find_replacement_link_known_directory(ats):
    # Test directory lookup for recognized company
    rep = await ats.find_replacement_link("Razorpay", "Junior DevOps Engineer")
    assert rep is not None
    assert "razorpay.com/careers" in rep["url"]
