from sqlalchemy import Column, String, Text, ForeignKey, DateTime
from sqlalchemy.orm import relationship
from app.models.base import BaseModel

class Recruiter(BaseModel):
    __tablename__ = "recruiters"

    job_id = Column(String(36), ForeignKey("job_postings.id", ondelete="SET NULL"), nullable=True, index=True)
    company_name = Column(String(255), nullable=False, index=True)
    full_name = Column(String(255), nullable=False, index=True)
    title = Column(String(255), nullable=True) # e.g. Technical Recruiter, Talent Acquisition Lead, Cloud Hiring Manager
    linkedin_url = Column(String(512), nullable=True)
    email = Column(String(255), nullable=True)
    source = Column(String(50), default="public_listing") # linkedin_post, career_page, job_listing, public_profile

    job = relationship("JobPosting", back_populates="recruiters")
    messages = relationship("OutreachMessage", back_populates="recruiter", cascade="all, delete-orphan")


class OutreachMessage(BaseModel):
    __tablename__ = "outreach_messages"

    recruiter_id = Column(String(36), ForeignKey("recruiters.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    channel = Column(String(50), default="email") # email, linkedin_connection, linkedin_message, follow_up, thank_you
    subject = Column(String(255), nullable=True)
    body = Column(Text, nullable=False)
    status = Column(String(50), default="drafted", index=True) # drafted, pending_approval, approved, sent, replied, failed
    approval_status = Column(String(50), default="pending_review") # pending_review, approved, rejected
    
    sent_at = Column(DateTime, nullable=True)
    error_message = Column(Text, nullable=True)

    recruiter = relationship("Recruiter", back_populates="messages")
