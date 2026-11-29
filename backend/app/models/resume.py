from sqlalchemy import Column, String, Text, ForeignKey, JSON, Integer
from sqlalchemy.orm import relationship
from app.models.base import BaseModel

class TailoredResume(BaseModel):
    __tablename__ = "tailored_resumes"

    match_id = Column(String(36), ForeignKey("job_matches.id", ondelete="CASCADE"), nullable=True, index=True)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    title = Column(String(255), nullable=False)
    targeted_summary = Column(Text, nullable=True)
    optimized_experience = Column(JSON, default=list)
    highlighted_skills = Column(JSON, default=list)
    cover_letter_text = Column(Text, nullable=True)
    
    pdf_path = Column(String(512), nullable=True)
    docx_path = Column(String(512), nullable=True)
    version = Column(Integer, default=1)

    match = relationship("JobMatch", back_populates="tailored_resumes")
    user = relationship("User", back_populates="tailored_resumes")
    applications = relationship("Application", back_populates="tailored_resume")
