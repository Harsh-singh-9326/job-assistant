from typing import List, Dict, Any, Optional
from pydantic import BaseModel
from app.schemas.job import JobPostingResponse
from app.schemas.match import JobMatchResponse
from app.schemas.application import ApplicationResponse
from app.schemas.recruiter import RecruiterResponse, OutreachMessageResponse

class DashboardMetrics(BaseModel):
    total_jobs_discovered: int = 0
    new_jobs_today: int = 0
    jobs_matching_profile: int = 0
    excellent_matches: int = 0
    applications_prepared: int = 0
    applications_submitted: int = 0
    recruiters_identified: int = 0
    recruiters_contacted: int = 0
    responses_received: int = 0
    interviews_scheduled: int = 0
    rejections: int = 0
    pending_follow_ups: int = 0

class PipelineCount(BaseModel):
    stage: str
    count: int

class DailyActivityItem(BaseModel):
    time: str
    phase: str # Morning, Afternoon, Evening, Real-time
    action: str
    details: str
    status: str # success, pending, info, warning

class DashboardOverviewResponse(BaseModel):
    metrics: DashboardMetrics
    pipeline: List[PipelineCount]
    best_matching_jobs: List[JobMatchResponse] = []
    pending_application_approvals: List[ApplicationResponse] = []
    pending_outreach_approvals: List[OutreachMessageResponse] = []
    upcoming_follow_ups: List[ApplicationResponse] = []
    recent_recruiters: List[RecruiterResponse] = []
    daily_activity: List[DailyActivityItem] = []
    welcome_message: Optional[str] = None
    profile_completion_percentage: int = 100
    resume_status: Optional[str] = None
    ai_profile_analysis_status: Optional[str] = None
    recommended_job_categories: List[str] = []
    currency: str = "INR"
