import pytest
import os
from typing import AsyncGenerator
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

from sqlalchemy import text
from app.core.database import Base, get_db
from app.main import app
from app.models.user import User
from app.models.profile import UserProfile, ProfileSkill, ProfileExperience, ProfileEducation, ProfileCertification
from app.models.job import JobPosting
from app.models.match import JobMatch
from app.models.application import Application
from app.models.recruiter import Recruiter, OutreachMessage
from app.core.security import hash_password

TEST_DATABASE_URL = "sqlite+aiosqlite:///./test_app.db"
test_engine = create_async_engine(TEST_DATABASE_URL, echo=False)
TestSessionLocal = async_sessionmaker(bind=test_engine, class_=AsyncSession, expire_on_commit=False)

@pytest.fixture(scope="function")
async def test_db() -> AsyncGenerator[AsyncSession, None]:
    async with test_engine.begin() as conn:
        await conn.execute(text("PRAGMA foreign_keys = OFF"))
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
        await conn.execute(text("PRAGMA foreign_keys = ON"))

    async with TestSessionLocal() as session:
        yield session

@pytest.fixture(autouse=True)
def override_get_db(test_db: AsyncSession):
    async def _override_get_db():
        yield test_db
    app.dependency_overrides[get_db] = _override_get_db
    yield
    app.dependency_overrides.pop(get_db, None)

@pytest.fixture
async def verified_user_profile(test_db: AsyncSession):
    # Create candidate: Alex Mercer
    user = User(
        email="alex.mercer@devops-agent.local",
        hashed_password=hash_password("DevOpsSecure2026!"),
        full_name="Alex Mercer"
    )
    test_db.add(user)
    await test_db.flush()

    profile = UserProfile(
        user_id=user.id,
        headline="Cloud & DevOps Engineer | AWS, Linux, Terraform, Docker",
        summary="Skilled Cloud and Infrastructure Engineer with 3 years of hands-on experience in AWS architecture, Linux systems administration, and automated CI/CD pipelines.",
        phone="+1 (555) 345-6789",
        location="New York, NY",
        target_roles=["AWS Cloud Engineer", "Junior DevOps Engineer", "Linux System Administrator"],
        target_salary_min=95000,
        preferred_work_type="remote"
    )
    test_db.add(profile)
    await test_db.flush()

    # Add verified skills
    skills_data = [
        ("AWS", "Cloud Computing", 3.0),
        ("EC2", "Cloud Computing", 3.0),
        ("S3", "Cloud Computing", 3.0),
        ("VPC", "Cloud Computing", 3.0),
        ("IAM", "Cloud Computing", 3.0),
        ("CloudWatch", "Cloud Computing", 3.0),
        ("Linux", "Linux & Infrastructure", 3.0),
        ("Ubuntu", "Linux & Infrastructure", 3.0),
        ("RHEL", "Linux & Infrastructure", 2.0),
        ("Bash", "Linux & Infrastructure", 3.0),
        ("Docker", "DevOps", 2.5),
        ("Terraform", "DevOps", 2.0),
        ("GitHub Actions", "DevOps", 2.5),
        ("CI/CD", "DevOps", 2.5),
        ("Python", "Programming", 2.0),
        ("Git", "DevOps", 3.0)
    ]
    for s_name, s_cat, s_yrs in skills_data:
        test_db.add(ProfileSkill(
            profile_id=profile.id,
            name=s_name,
            category=s_cat,
            years_experience=s_yrs,
            proficiency="Advanced"
        ))

    # Add experience
    test_db.add(ProfileExperience(
        profile_id=profile.id,
        company="CloudScale Systems",
        title="Cloud & DevOps Engineer",
        location="Remote",
        start_date="2023-01",
        end_date=None,
        bullet_points=[
            "Architected and deployed AWS VPC environments with multi-AZ EC2 and S3.",
            "Automated infrastructure provisioning using Terraform modules and GitHub Actions CI/CD.",
            "Maintained Ubuntu and RHEL production instances with high reliability."
        ]
    ))
    test_db.add(ProfileExperience(
        profile_id=profile.id,
        company="DataCore Networks",
        title="Junior Linux Administrator",
        location="New York, NY",
        start_date="2021-06",
        end_date="2022-12",
        bullet_points=[
            "Configured SSH, user security, and Bash shell scripts for routine tasks.",
            "Handled systemd services, automated backup scripts, and firewall policies."
        ]
    ))

    # Add education
    test_db.add(ProfileEducation(
        profile_id=profile.id,
        institution="State University",
        degree="Bachelor of Science",
        field_of_study="Computer Science",
        start_year=2017,
        end_year=2021
    ))

    # Add certification
    test_db.add(ProfileCertification(
        profile_id=profile.id,
        name="AWS Certified Solutions Architect - Associate",
        issuer="Amazon Web Services",
        issue_date="2023-05"
    ))

    await test_db.commit()
    return user, profile

@pytest.fixture
async def api_client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client:
        yield client

@pytest.fixture
def db_session(test_db):
    return test_db

@pytest.fixture
def active_candidate_token():
    return "demo_token"
