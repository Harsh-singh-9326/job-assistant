from typing import List, Optional
from datetime import datetime
from pydantic import BaseModel
from app.schemas.job import JobPostingResponse

class JobMatchBase(BaseModel):
    overall_score: float
    category: str
    skill_match_score: float
    experience_match_score: float
    cloud_devops_match_score: float
    matched_skills: List[str] = []
    missing_skills: List[str] = []
    transferable_skills: List[str] = []
    match_rationale: Optional[str] = None
    recommendation: str = "review"

class JobMatchResponse(JobMatchBase):
    id: str
    profile_id: str
    job_id: str
    created_at: datetime
    job: Optional[JobPostingResponse] = None

    class Config:
        from_attributes = True

class MatchListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: List[JobMatchResponse]

class MatchEvaluationRequest(BaseModel):
    job_id: str
    profile_id: Optional[str] = None
    force_recalculate: bool = False
