from datetime import datetime, timezone, timedelta
from typing import Dict, Any, List
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.models.user import User
from app.models.profile import UserProfile
from app.models.job import JobPosting
from app.models.match import JobMatch
from app.models.application import Application
from app.models.recruiter import Recruiter, OutreachMessage
from app.models.audit import AuditLog
from app.schemas.dashboard import DashboardOverviewResponse, DashboardMetrics, PipelineCount, DailyActivityItem
from app.api.v1.auth import get_current_user
from app.services.scheduler_service import autonomous_scheduler

router = APIRouter(prefix="/analytics", tags=["Dashboard & Analytics"])

PIPELINE_STAGES = [
    "Discovered", "Analyzed", "Shortlisted", "Resume_Customized",
    "Ready_For_Approval", "Applied", "Recruiter_Contacted",
    "Interview", "Offer", "Rejected"
]

@router.get("/dashboard", response_model=DashboardOverviewResponse)
async def get_dashboard_overview(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    profile_query = (
        select(UserProfile)
        .where(UserProfile.user_id == current_user.id)
        .options(
            selectinload(UserProfile.skills),
            selectinload(UserProfile.documents)
        )
    )
    profile = (await db.execute(profile_query)).scalars().first()
    profile_id = profile.id if profile else ""
    
    today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    
    # 1. Total jobs discovered
    total_jobs = (await db.execute(select(func.count(JobPosting.id)))).scalar() or 0
    new_jobs_today = (await db.execute(select(func.count(JobPosting.id)).where(JobPosting.created_at >= today_start))).scalar() or 0
    
    # 2. Matching counts
    matching_query = select(func.count(JobMatch.id)).where(JobMatch.profile_id == profile_id, JobMatch.overall_score >= 60.0)
    jobs_matching = (await db.execute(matching_query)).scalar() or 0
    
    excellent_query = select(func.count(JobMatch.id)).where(JobMatch.profile_id == profile_id, JobMatch.overall_score >= 90.0)
    excellent_matches = (await db.execute(excellent_query)).scalar() or 0
    
    # 3. Application metrics
    apps_prepared = (await db.execute(
        select(func.count(Application.id)).where(
            Application.user_id == current_user.id,
            Application.status.in_(["Resume_Customized", "Ready_For_Approval"])
        )
    )).scalar() or 0
    
    apps_submitted = (await db.execute(
        select(func.count(Application.id)).where(
            Application.user_id == current_user.id,
            Application.status.in_(["Applied", "Recruiter_Contacted", "Interview", "Offer"])
        )
    )).scalar() or 0
    
    # 4. Recruiters & outreach
    recruiters_total = (await db.execute(select(func.count(Recruiter.id)))).scalar() or 0
    recruiters_contacted = (await db.execute(
        select(func.count(OutreachMessage.id)).where(
            OutreachMessage.user_id == current_user.id,
            OutreachMessage.status == "sent"
        )
    )).scalar() or 0
    
    responses_received = (await db.execute(
        select(func.count(Application.id)).where(
            Application.user_id == current_user.id,
            Application.status.in_(["Interview", "Offer", "Recruiter_Contacted", "Assessment"])
        )
    )).scalar() or 0
    
    interviews = (await db.execute(
        select(func.count(Application.id)).where(
            Application.user_id == current_user.id,
            Application.status == "Interview"
        )
    )).scalar() or 0
    
    rejections = (await db.execute(
        select(func.count(Application.id)).where(
            Application.user_id == current_user.id,
            Application.status == "Rejected"
        )
    )).scalar() or 0
    
    pending_follow_ups = (await db.execute(
        select(func.count(Application.id)).where(
            Application.user_id == current_user.id,
            Application.follow_up_date != None
        )
    )).scalar() or 0
    
    metrics = DashboardMetrics(
        total_jobs_discovered=total_jobs,
        new_jobs_today=new_jobs_today,
        jobs_matching_profile=jobs_matching,
        excellent_matches=excellent_matches,
        applications_prepared=apps_prepared,
        applications_submitted=apps_submitted,
        recruiters_identified=recruiters_total,
        recruiters_contacted=recruiters_contacted,
        responses_received=responses_received,
        interviews_scheduled=interviews,
        rejections=rejections,
        pending_follow_ups=pending_follow_ups
    )
    
    # Pipeline stages breakdown
    pipeline_counts = []
    for stage in PIPELINE_STAGES:
        c = (await db.execute(
            select(func.count(Application.id)).where(
                Application.user_id == current_user.id,
                Application.status.ilike(stage)
            )
        )).scalar() or 0
        pipeline_counts.append(PipelineCount(stage=stage, count=c))
        
    # Best matching jobs
    best_matches_query = (
        select(JobMatch)
        .where(JobMatch.profile_id == profile_id)
        .options(selectinload(JobMatch.job))
        .order_by(desc(JobMatch.overall_score))
        .limit(5)
    )
    best_matches = (await db.execute(best_matches_query)).scalars().all()
    
    # Pending applications approvals
    pending_apps_query = (
        select(Application)
        .where(Application.user_id == current_user.id, Application.approval_status == "pending_review")
        .options(selectinload(Application.job), selectinload(Application.tailored_resume))
        .limit(5)
    )
    pending_apps = (await db.execute(pending_apps_query)).scalars().all()
    
    # Pending outreach approvals
    pending_outreach_query = (
        select(OutreachMessage)
        .where(OutreachMessage.user_id == current_user.id, OutreachMessage.approval_status == "pending_review")
        .options(selectinload(OutreachMessage.recruiter).selectinload(Recruiter.job))
        .limit(5)
    )
    pending_outreach = (await db.execute(pending_outreach_query)).scalars().all()
    
    # Recent recruiters
    recent_rec_query = select(Recruiter).options(selectinload(Recruiter.job)).order_by(desc(Recruiter.created_at)).limit(5)
    recent_recruiters = (await db.execute(recent_rec_query)).scalars().all()
    
    # Activities
    activities = [DailyActivityItem(**a) for a in autonomous_scheduler.daily_activities[:10]]
    if not activities:
        activities.append(DailyActivityItem(
            time=datetime.now(timezone.utc).strftime("%H:%M UTC"),
            phase="Real-time",
            action="SYSTEM_READY",
            details="Autonomous AI Recruitment Assistant initialized and monitoring channels.",
            status="success"
        ))

    # Profile completion & status calculation
    completion_pct = 0
    resume_status = "No Resume Uploaded"
    if profile:
        if profile.documents:
            completion_pct += 25
            primary_doc = next((d for d in profile.documents if str(d.is_primary).lower() == "true"), profile.documents[0])
            resume_status = f"Active ({primary_doc.filename})"
        if profile.about_me:
            completion_pct += 25
        if profile.skills:
            completion_pct += 20
        if profile.job_preferences:
            completion_pct += 15
        if profile.profile_approved:
            completion_pct += 15
        if profile.onboarding_completed:
            completion_pct = 100
    else:
        completion_pct = 0

    ai_analysis_status = "Not Generated"
    if profile and profile.profile_approved:
        ai_analysis_status = "Approved"
    elif profile and profile.ai_analysis:
        ai_analysis_status = "Analysis Ready (Pending Review)"

    recommended_cats = []
    if profile and profile.ai_analysis and "recommended_job_titles" in profile.ai_analysis:
        recommended_cats = profile.ai_analysis["recommended_job_titles"][:6]
    elif profile and profile.target_roles:
        recommended_cats = profile.target_roles[:6]
    else:
        recommended_cats = []

    first_name = current_user.full_name.split()[0] if current_user.full_name else "Candidate"
    welcome_msg = f"Welcome back, {first_name}! Your autonomous job search agent is active."

    return DashboardOverviewResponse(
        metrics=metrics,
        pipeline=pipeline_counts,
        best_matching_jobs=best_matches,
        pending_application_approvals=pending_apps,
        pending_outreach_approvals=pending_outreach,
        upcoming_follow_ups=[],
        recent_recruiters=recent_recruiters,
        daily_activity=activities,
        welcome_message=welcome_msg,
        profile_completion_percentage=completion_pct,
        resume_status=resume_status,
        ai_profile_analysis_status=ai_analysis_status,
        recommended_job_categories=recommended_cats,
        currency="INR"
    )
