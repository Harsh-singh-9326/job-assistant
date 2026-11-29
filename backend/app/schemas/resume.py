from typing import List, Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel

class ResumeOptimizeRequest(BaseModel):
    job_id: str
    custom_notes: Optional[str] = None
    target_role: Optional[str] = None

class TailoredResumeResponse(BaseModel):
    id: str
    match_id: str
    user_id: str
    title: str
    targeted_summary: str
    optimized_experience: List[Dict[str, Any]] = []
    highlighted_skills: List[Dict[str, Any]] = []
    cover_letter_text: Optional[str] = None
    pdf_path: Optional[str] = None
    docx_path: Optional[str] = None
    version: int
    created_at: datetime

    class Config:
        from_attributes = True
