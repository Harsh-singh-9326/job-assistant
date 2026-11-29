from sqlalchemy import Column, String, Text, ForeignKey, JSON, Float, Integer, Boolean
from sqlalchemy.orm import relationship
from app.models.base import BaseModel

class UserProfile(BaseModel):
    __tablename__ = "user_profiles"

    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    headline = Column(String(255), nullable=True)
    summary = Column(Text, nullable=True)
    phone = Column(String(50), nullable=True)
    location = Column(String(255), nullable=True)
    linkedin_url = Column(String(512), nullable=True)
    github_url = Column(String(512), nullable=True)
    portfolio_url = Column(String(512), nullable=True)
    
    # Target preferences
    target_roles = Column(JSON, default=list)  # list of titles
    target_locations = Column(JSON, default=list)
    target_salary_min = Column(Float, nullable=True)
    preferred_work_type = Column(String(50), default="remote")  # remote, hybrid, on-site, any
    
    # Onboarding and Profile Analysis Engine state
    onboarding_completed = Column(Boolean, default=False)
    onboarding_step = Column(Integer, default=1)
    onboarding_data = Column(JSON, default=dict)
    about_me = Column(JSON, default=dict)
    job_preferences = Column(JSON, default=dict)
    salary_preferences = Column(JSON, default=lambda: {
        "country": "India",
        "currency": "INR",
        "min_salary": 500000.0,
        "max_salary": 1200000.0,
        "period": "annual"
    })
    ai_analysis = Column(JSON, default=dict)
    profile_approved = Column(Boolean, default=False)
    profile_version = Column(Integer, default=1)
    projects = Column(JSON, default=list)
    
    # Autonomous Approval Policy Configuration
    approval_policy = Column(JSON, default=lambda: {
        "auto_apply_min_score": 85.0,
        "auto_apply_enabled": False,
        "require_salary_approval": True,
        "require_legal_approval": True,
        "allowed_sources": ["linkedin", "indeed", "naukri", "career_site", "wellfound"],
        "blacklisted_companies": [],
        "max_daily_applications": 10
    })

    user = relationship("User", back_populates="profile")
    skills = relationship("ProfileSkill", back_populates="profile", cascade="all, delete-orphan")
    experiences = relationship("ProfileExperience", back_populates="profile", cascade="all, delete-orphan")
    educations = relationship("ProfileEducation", back_populates="profile", cascade="all, delete-orphan")
    certifications = relationship("ProfileCertification", back_populates="profile", cascade="all, delete-orphan")
    documents = relationship("ResumeDocument", back_populates="profile", cascade="all, delete-orphan")
    matches = relationship("JobMatch", back_populates="profile", cascade="all, delete-orphan")


class ProfileSkill(BaseModel):
    __tablename__ = "profile_skills"

    profile_id = Column(String(36), ForeignKey("user_profiles.id", ondelete="CASCADE"), nullable=False)
    name = Column(String(100), nullable=False, index=True)
    category = Column(String(50), default="General")  # Cloud, DevOps, Linux, Networking, IaC, Programming
    years_experience = Column(Float, default=1.0)
    proficiency = Column(String(50), default="Intermediate")  # Beginner, Intermediate, Advanced, Expert

    profile = relationship("UserProfile", back_populates="skills")


class ProfileExperience(BaseModel):
    __tablename__ = "profile_experiences"

    profile_id = Column(String(36), ForeignKey("user_profiles.id", ondelete="CASCADE"), nullable=False)
    company = Column(String(255), nullable=False)
    title = Column(String(255), nullable=False)
    location = Column(String(255), nullable=True)
    start_date = Column(String(50), nullable=True)
    end_date = Column(String(50), nullable=True)  # or 'Present'
    is_current = Column(String(10), default="false")
    description = Column(Text, nullable=True)
    bullet_points = Column(JSON, default=list)  # list of key achievement strings

    profile = relationship("UserProfile", back_populates="experiences")


class ProfileEducation(BaseModel):
    __tablename__ = "profile_educations"

    profile_id = Column(String(36), ForeignKey("user_profiles.id", ondelete="CASCADE"), nullable=False)
    institution = Column(String(255), nullable=False)
    degree = Column(String(255), nullable=False)
    field_of_study = Column(String(255), nullable=True)
    start_year = Column(String(10), nullable=True)
    end_year = Column(String(10), nullable=True)

    profile = relationship("UserProfile", back_populates="educations")


class ProfileCertification(BaseModel):
    __tablename__ = "profile_certifications"

    profile_id = Column(String(36), ForeignKey("user_profiles.id", ondelete="CASCADE"), nullable=False)
    name = Column(String(255), nullable=False)
    issuer = Column(String(255), nullable=False)  # e.g., AWS, Linux Foundation, HashiCorp
    issue_date = Column(String(50), nullable=True)
    expiry_date = Column(String(50), nullable=True)
    credential_id = Column(String(255), nullable=True)
    credential_url = Column(String(512), nullable=True)

    profile = relationship("UserProfile", back_populates="certifications")


class ResumeDocument(BaseModel):
    __tablename__ = "resume_documents"

    profile_id = Column(String(36), ForeignKey("user_profiles.id", ondelete="CASCADE"), nullable=False)
    filename = Column(String(255), nullable=False)
    file_type = Column(String(50), nullable=False)  # pdf, docx
    file_path = Column(String(512), nullable=False)
    extracted_text = Column(Text, nullable=True)
    is_primary = Column(String(10), default="true")

    profile = relationship("UserProfile", back_populates="documents")
