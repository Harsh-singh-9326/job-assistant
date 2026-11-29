from typing import List, Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel

class JobPostingBase(BaseModel):
    source: str
    external_job_id: Optional[str] = None
    title: str
    company_name: str
    location: Optional[str] = None
    work_type: str = "remote"
    description_raw: str
    required_skills: List[str] = []
    experience_min: Optional[float] = 0
    experience_max: Optional[float] = None
    salary_min: Optional[float] = None
    salary_max: Optional[float] = None
    salary_currency: str = "USD"
    application_url: Optional[str] = None
    posted_date: Optional[datetime] = None
    deadline: Optional[datetime] = None
    recruiter_name: Optional[str] = None
    recruiter_title: Optional[str] = None
    recruiter_linkedin: Optional[str] = None
    recruiter_email: Optional[str] = None
    raw_metadata: Dict[str, Any] = {}

class JobPostingCreate(JobPostingBase):
    pass

class JobPostingResponse(JobPostingBase):
    id: str
    normalized_company: Optional[str] = None
    description_cleaned: Optional[str] = None
    is_active: bool
    fingerprint: str
    created_at: datetime
    salary_display_inr: Optional[str] = None
    salary_conversion: Optional[Dict[str, Any]] = None

    class Config:
        from_attributes = True

class JobListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: List[JobPostingResponse]

class JobFilterParams(BaseModel):
    category: Optional[str] = None
    work_type: Optional[str] = None
    min_score: Optional[float] = None
    source: Optional[str] = None
    search: Optional[str] = None
    page: int = 1
    page_size: int = 20
