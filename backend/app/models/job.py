from sqlalchemy import Column, String, Text, DateTime, JSON, Float, Integer, Boolean
from sqlalchemy.orm import relationship
from app.models.base import BaseModel

class JobPosting(BaseModel):
    __tablename__ = "job_postings"

    source = Column(String(50), nullable=False, index=True) # linkedin, indeed, naukri, foundit, wellfound, instahyre, glassdoor, cutshort, hirist, career_site, apify
    external_job_id = Column(String(255), nullable=True)
    title = Column(String(255), nullable=False, index=True)
    company_name = Column(String(255), nullable=False, index=True)
    normalized_company = Column(String(255), nullable=True, index=True)
    location = Column(String(255), nullable=True)
    work_type = Column(String(50), default="remote") # remote, hybrid, on-site, not_specified
    
    description_raw = Column(Text, nullable=False)
    description_cleaned = Column(Text, nullable=True)
    
    required_skills = Column(JSON, default=list) # e.g. ["AWS", "Docker", "Linux", "Kubernetes", "Terraform"]
    experience_min = Column(Integer, default=0)
    experience_max = Column(Integer, nullable=True)
    
    salary_min = Column(Float, nullable=True)
    salary_max = Column(Float, nullable=True)
    salary_currency = Column(String(10), default="USD")
    
    application_url = Column(Text, nullable=True)
    posted_date = Column(DateTime, nullable=True)
    deadline = Column(DateTime, nullable=True)
    
    # Recruiter details extracted from job listing
    recruiter_name = Column(String(255), nullable=True)
    recruiter_title = Column(String(255), nullable=True)
    recruiter_linkedin = Column(String(512), nullable=True)
    recruiter_email = Column(String(255), nullable=True)
    
    is_active = Column(Boolean, default=True)
    raw_metadata = Column(JSON, default=dict)
    
    # Fingerprint to guarantee deduplication across scrapers and runs:
    # SHA-256(normalized_title + normalized_company + normalized_location)
    fingerprint = Column(String(64), unique=True, index=True, nullable=False)

    matches = relationship("JobMatch", back_populates="job", cascade="all, delete-orphan")
    applications = relationship("Application", back_populates="job", cascade="all, delete-orphan")
    recruiters = relationship("Recruiter", back_populates="job", cascade="all, delete-orphan")
