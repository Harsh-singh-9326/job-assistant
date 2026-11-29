from typing import List, Optional
from datetime import datetime
from pydantic import BaseModel
from app.schemas.job import JobPostingResponse

class RecruiterBase(BaseModel):
    company_name: str
    full_name: str
    title: Optional[str] = None
    linkedin_url: Optional[str] = None
    email: Optional[str] = None
    source: str = "public_listing"
    job_id: Optional[str] = None

class RecruiterCreate(RecruiterBase):
    pass

class RecruiterResponse(RecruiterBase):
    id: str
    created_at: datetime
    job: Optional[JobPostingResponse] = None

    class Config:
        from_attributes = True

class RecruiterListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: List[RecruiterResponse]

class OutreachMessageBase(BaseModel):
    recruiter_id: str
    channel: str = "email"
    subject: Optional[str] = None
    body: str

class OutreachMessageCreate(OutreachMessageBase):
    pass

class OutreachActionRequest(BaseModel):
    action: str
    custom_instructions: Optional[str] = None

class OutreachMessageResponse(OutreachMessageBase):
    id: str
    user_id: str
    status: str
    approval_status: str
    sent_at: Optional[datetime] = None
    error_message: Optional[str] = None
    created_at: datetime
    recruiter: Optional[RecruiterResponse] = None

    class Config:
        from_attributes = True

class OutreachListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: List[OutreachMessageResponse]
