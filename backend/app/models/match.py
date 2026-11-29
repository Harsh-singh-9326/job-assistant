from sqlalchemy import Column, String, Text, ForeignKey, JSON, Float
from sqlalchemy.orm import relationship
from app.models.base import BaseModel

class JobMatch(BaseModel):
    __tablename__ = "job_matches"

    profile_id = Column(String(36), ForeignKey("user_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    job_id = Column(String(36), ForeignKey("job_postings.id", ondelete="CASCADE"), nullable=False, index=True)
    
    overall_score = Column(Float, nullable=False, index=True) # 0 to 100
    category = Column(String(50), nullable=False, index=True) # Excellent Match, Strong Match, Potential Match, Low Match
    
    skill_match_score = Column(Float, default=0.0)
    experience_match_score = Column(Float, default=0.0)
    cloud_devops_match_score = Column(Float, default=0.0)
    
    matched_skills = Column(JSON, default=list)
    missing_skills = Column(JSON, default=list)
    transferable_skills = Column(JSON, default=list)
    
    match_rationale = Column(Text, nullable=True)
    recommendation = Column(String(50), default="review") # apply, review, skip
    
    profile = relationship("UserProfile", back_populates="matches")
    job = relationship("JobPosting", back_populates="matches")
    tailored_resumes = relationship("TailoredResume", back_populates="match", cascade="all, delete-orphan")
