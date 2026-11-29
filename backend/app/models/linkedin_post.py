from sqlalchemy import Column, String, Text, Float, JSON, ForeignKey, DateTime
from sqlalchemy.orm import relationship
from app.models.base import BaseModel

class LinkedInPost(BaseModel):
    __tablename__ = "linkedin_recruitment_posts"

    post_urn = Column(String(255), unique=True, index=True, nullable=False)
    author_name = Column(String(255), nullable=False)
    author_headline = Column(String(255), nullable=True)
    author_profile_url = Column(String(512), nullable=True)
    company_name = Column(String(255), nullable=False, index=True)
    post_content = Column(Text, nullable=False)
    post_url = Column(String(512), nullable=True)
    
    extracted_job_title = Column(String(255), nullable=False)
    extracted_location = Column(String(255), default="Remote / India")
    extracted_email = Column(String(255), nullable=True, index=True)
    extracted_application_url = Column(String(512), nullable=True)
    experience_required = Column(String(100), default="0-2 years")
    required_skills = Column(JSON, default=list)
    application_instructions = Column(Text, nullable=True)
    
    match_score = Column(Float, default=85.0)
    match_explanation = Column(Text, nullable=True)
    published_at = Column(DateTime, nullable=True)
    time_window = Column(String(50), default="r3600") # "r3600" (~1h) or "r86400" (~24h)
    status = Column(String(50), default="new", index=True) # new, reviewed, applied_via_email, applied_via_link, dismissed
    tags = Column(JSON, default=list)
    
    tailored_resume_path = Column(String(512), nullable=True)
    generated_email_subject = Column(String(255), nullable=True)
    generated_email_body = Column(Text, nullable=True)
    email_sent_at = Column(DateTime, nullable=True)
    
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
