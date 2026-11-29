from sqlalchemy import Column, String, Text, ForeignKey, JSON, DateTime
from sqlalchemy.orm import relationship
from app.models.base import BaseModel

class Application(BaseModel):
    __tablename__ = "applications"

    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    job_id = Column(String(36), ForeignKey("job_postings.id", ondelete="CASCADE"), nullable=False, index=True)
    tailored_resume_id = Column(String(36), ForeignKey("tailored_resumes.id", ondelete="SET NULL"), nullable=True)
    
    # Pipeline stages: Discovered, Analyzed, Shortlisted, Resume_Customized, Ready_For_Approval, Applied, Recruiter_Contacted, Interview, Offer, Rejected, Withdrawn
    status = Column(String(50), default="Discovered", index=True, nullable=False)
    
    # Application execution mode
    mode = Column(String(20), default="assisted") # assisted, auto
    approval_status = Column(String(50), default="pending_review") # pending_review, approved, rejected, auto_approved
    
    portal_type = Column(String(50), default="generic") # linkedin_easy_apply, indeed, naukri, greenhouse, lever, workday, generic
    
    form_questions_answers = Column(JSON, default=list) # [{question: str, answer: str, source: str, verified: bool}]
    automation_log = Column(JSON, default=list) # [{timestamp: str, action: str, details: str, status: str}]
    
    submitted_at = Column(DateTime, nullable=True)
    follow_up_date = Column(DateTime, nullable=True)
    notes = Column(Text, nullable=True)
    recruiter_response = Column(Text, nullable=True)

    user = relationship("User", back_populates="applications")
    job = relationship("JobPosting", back_populates="applications")
    tailored_resume = relationship("TailoredResume", back_populates="applications")
