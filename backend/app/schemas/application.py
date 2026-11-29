from typing import List, Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel
from app.schemas.job import JobPostingResponse
from app.schemas.resume import TailoredResumeResponse

class QuestionAnswer(BaseModel):
    question: str
    answer: str
    source: str = "profile"
    verified: bool = True
    confidence: float = 1.0

class AutomationStepLog(BaseModel):
    timestamp: str
    action: str
    details: str
    status: str

class ApplicationCreate(BaseModel):
    job_id: str
    tailored_resume_id: Optional[str] = None
    mode: str = "assisted"
    notes: Optional[str] = None

class ApplicationUpdate(BaseModel):
    status: Optional[str] = None
    approval_status: Optional[str] = None
    mode: Optional[str] = None
    notes: Optional[str] = None
    follow_up_date: Optional[datetime] = None
    recruiter_response: Optional[str] = None

class ApplicationActionRequest(BaseModel):
    action: str
    reason: Optional[str] = None
    follow_up_date: Optional[datetime] = None
    new_status: Optional[str] = None

class ApplicationResponse(BaseModel):
    id: str
    user_id: str
    job_id: str
    tailored_resume_id: Optional[str] = None
    status: str
    mode: str
    approval_status: str
    portal_type: str
    form_questions_answers: List[Dict[str, Any]] = []
    automation_log: List[Dict[str, Any]] = []
    submitted_at: Optional[datetime] = None
    follow_up_date: Optional[datetime] = None
    notes: Optional[str] = None
    recruiter_response: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    job: Optional[JobPostingResponse] = None
    tailored_resume: Optional[TailoredResumeResponse] = None

    class Config:
        from_attributes = True

class ApplicationListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: List[ApplicationResponse]
