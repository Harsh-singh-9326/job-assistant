import pytest
from types import SimpleNamespace

from app.services.candidate_identity import build_candidate_identity, resolve_candidate_full_name
from app.services.email_composer_service import (
    compose_application_email_sync,
    compose_founder_cold_email,
    detect_role_track,
)


def _sample_identity():
    user = SimpleNamespace(id="u1", full_name="Harsh", email="harshs9326@gmail.com")
    profile = SimpleNamespace(
        headline="",
        summary="",
        phone="+91 9326707697",
        location="Mumbai, India",
        linkedin_url="https://www.linkedin.com/in/harsh-singh-11947b2ab/",
        github_url="https://github.com/Harsh-singh-9326",
        portfolio_url="https://harshsingh9326.lovable.app/",
        projects=[],
        about_me={"total_years_experience": 1.0},
        onboarding_data={"job_site_answers": {"notice_period": "Immediate"}},
    )
    resume_doc = SimpleNamespace(
        file_path="",
        extracted_text=(
            "HARSH SINGH\n"
            "Junior DevOps Engineer | Linux | AWS | Docker | Kubernetes | CI/CD\n"
            "PROFESSIONAL EXPERIENCE\n"
            "Linux Administrator | IdeaStack Pvt Solution Ltd, Mumbai    Oct 2025 - Present\n"
            "- Monitor and maintain 800+ virtual machines on KVM-based Linux infrastructure.\n"
            "- Manage 40+ backup servers and write Python and Bash automation scripts.\n"
            "- Perform MySQL and PostgreSQL database administration and Agile incident triage.\n"
        ),
    )
    return build_candidate_identity(user=user, profile=profile, resume_doc=resume_doc)


def test_resolve_candidate_name_from_resume():
    user = SimpleNamespace(full_name="Harsh")
    full_name, first, last = resolve_candidate_full_name(user, resume_text="HARSH SINGH\nMumbai")
    assert full_name == "Harsh Singh"
    assert first == "Harsh"
    assert last == "Singh"


def test_role_track_detection_separates_qa_from_devops():
    assert detect_role_track("QA Automation Engineer", "Selenium, Playwright, Docker CI") == "qa"
    assert detect_role_track("Ubuntu Linux Kernel Test Engineer", "Automated QA & regression testing") == "qa"
    assert detect_role_track("Junior DevOps Engineer", "AWS, Kubernetes, Terraform, Linux") == "devops_cloud"
    assert detect_role_track("Backend / API Engineer", "Python, FastAPI, PostgreSQL") == "backend"


def test_qa_email_uses_real_identity_and_adapts_away_from_devops_boilerplate():
    ident = _sample_identity()
    subject, body = compose_application_email_sync(
        identity=ident,
        job_title="QA Automation Engineer",
        company_name="BrowserStack",
        description="API testing, Playwright, Python, SQL checks, Agile bug triage.",
        recruiter_name="Riya",
    )

    combined = f"{subject}\n{body}"
    assert "Harsh Singh" in combined
    assert "harshs9326@gmail.com" in body
    assert "https://harshsingh9326.lovable.app/" in body
    assert "https://www.linkedin.com/in/harsh-singh-11947b2ab/" in body

    # Must NEVER leak hardcoded demo identity or irrelevant DevOps-only lines
    for forbidden in ("alex sharma", "alex.sharma", "alexsharma.dev", "9876543210", "acme cloud", "40+ backup servers"):
        assert forbidden not in combined.lower()

    # Signature subtitle adapts to QA rather than "Linux Administrator | DevOps"
    assert "QA & Test Automation" in body


def test_founder_email_uses_real_identity():
    ident = _sample_identity()
    sub, body = compose_founder_cold_email(
        {
            "founder_name": "Harshit Joshi",
            "company_name": "KubeScale Cloud",
            "domain": "KVM Virtualization",
            "stage": "Seed",
            "required_skills": ["Linux", "KVM", "Python"],
        },
        ident,
    )
    assert "Harsh Singh" in body
    assert "harshs9326@gmail.com" in body
    assert "alex sharma" not in f"{sub}\n{body}".lower()
