from datetime import datetime, timezone
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query, Body
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from sqlalchemy.orm import selectinload
from sqlalchemy.orm.attributes import flag_modified

from app.core.database import get_db
from app.models.user import User
from app.models.profile import UserProfile
from app.models.job import JobPosting
from app.models.resume import TailoredResume
from app.models.application import Application
from app.schemas.application import ApplicationResponse, ApplicationCreate, ApplicationActionRequest, ApplicationListResponse
from app.api.v1.auth import get_current_user
from app.services.application_runner import application_runner

router = APIRouter(prefix="/applications", tags=["Applications & Approvals"])

@router.get("", response_model=ApplicationListResponse)
async def list_applications(
    status: Optional[str] = Query(None),
    mode: Optional[str] = Query(None),
    approval_status: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    query = (
        select(Application)
        .where(Application.user_id == current_user.id)
        .options(
            selectinload(Application.job),
            selectinload(Application.tailored_resume)
        )
    )
    if status:
        query = query.where(Application.status.ilike(f"%{status}%"))
    if mode:
        query = query.where(Application.mode == mode.lower())
    if approval_status:
        query = query.where(Application.approval_status == approval_status.lower())
        
    query = query.order_by(desc(Application.updated_at))
    
    result = await db.execute(query)
    all_apps = result.scalars().all()
    
    total = len(all_apps)
    start = (page - 1) * page_size
    paged = all_apps[start:start + page_size]

    import urllib.parse
    for app in paged:
        if app.job and (not app.job.application_url or not app.job.application_url.startswith("http")):
            app.job.application_url = f"https://www.google.com/search?q={urllib.parse.quote(app.job.company_name + ' ' + app.job.title + ' career jobs apply')}"
    
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": paged
    }

@router.get("/{application_id}", response_model=ApplicationResponse)
async def get_application(
    application_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    query = (
        select(Application)
        .where(Application.id == application_id, Application.user_id == current_user.id)
        .options(
            selectinload(Application.job),
            selectinload(Application.tailored_resume)
        )
    )
    app_record = (await db.execute(query)).scalars().first()
    if not app_record:
        raise HTTPException(status_code=404, detail="Application record not found")
    if app_record.job and (not app_record.job.application_url or not app_record.job.application_url.startswith("http")):
        import urllib.parse
        app_record.job.application_url = f"https://www.google.com/search?q={urllib.parse.quote(app_record.job.company_name + ' ' + app_record.job.title + ' career jobs apply')}"
    return app_record

@router.post("/prepare/{job_id}", response_model=ApplicationResponse)
async def prepare_job_application(
    job_id: str,
    mode: str = Query("assisted", regex="^(assisted|auto)$"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    profile_query = (
        select(UserProfile)
        .where(UserProfile.user_id == current_user.id)
        .options(
            selectinload(UserProfile.skills),
            selectinload(UserProfile.experiences),
            selectinload(UserProfile.educations),
            selectinload(UserProfile.certifications)
        )
    )
    profile = (await db.execute(profile_query)).scalars().first()
    if not profile:
        raise HTTPException(status_code=400, detail="Profile required to prepare application")
        
    job_query = select(JobPosting).where(JobPosting.id == job_id)
    job = (await db.execute(job_query)).scalars().first()
    if not job:
        raise HTTPException(status_code=404, detail="Job posting not found")
        
    # Find tailored resume if any
    resume_query = select(TailoredResume).where(TailoredResume.user_id == current_user.id)
    tailored_resume = (await db.execute(resume_query)).scalars().first()
    
    app_record = await application_runner.prepare_application(
        db=db,
        user=current_user,
        profile=profile,
        job=job,
        tailored_resume=tailored_resume,
        mode=mode
    )
    
    await db.refresh(app_record, attribute_names=["job", "tailored_resume"])
    return app_record

@router.post("/{application_id}/update-answers")
async def update_application_answers(
    application_id: str,
    payload: Dict[str, Any] = Body(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Updates the answers for an application form and persists learned answers
    to the user's permanent Q&A bank so subsequent applications reuse them.
    """
    query = (
        select(Application)
        .where(Application.id == application_id, Application.user_id == current_user.id)
    )
    app_record = (await db.execute(query)).scalars().first()
    if not app_record:
        raise HTTPException(status_code=404, detail="Application not found")
        
    qa_list = payload.get("form_questions_answers", [])
    if qa_list:
        app_record.form_questions_answers = qa_list
        
        # Persist to Profile Q&A memory bank
        profile_query = select(UserProfile).where(UserProfile.user_id == current_user.id)
        profile = (await db.execute(profile_query)).scalars().first()
        if profile:
            onboarding_data = dict(profile.onboarding_data or {})
            custom_bank = dict(onboarding_data.get("custom_application_answers") or {})
            learned_count = 0
            for item in qa_list:
                q = item.get("question")
                a = item.get("answer")
                if q and a:
                    custom_bank[q] = a
                    learned_count += 1
            onboarding_data["custom_application_answers"] = custom_bank
            profile.onboarding_data = onboarding_data
            flag_modified(profile, "onboarding_data")
            
            # Log to automation log
            app_record.automation_log = (app_record.automation_log or []) + [{
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "action": "QA_MEMORY_TRAINED",
                "details": f"Persisted {learned_count} question answers to user memory bank for future auto-applications.",
                "status": "success"
            }]
            
        await db.commit()
        await db.refresh(app_record)
        
    return {
        "status": "success",
        "message": "Answers updated and saved to persistent memory bank",
        "form_questions_answers": app_record.form_questions_answers
    }

@router.post("/{application_id}/approve")
async def approve_and_submit_application(
    application_id: str,
    payload: Optional[Dict[str, Any]] = Body(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    query = (
        select(Application)
        .where(Application.id == application_id, Application.user_id == current_user.id)
        .options(selectinload(Application.job), selectinload(Application.tailored_resume))
    )
    app_record = (await db.execute(query)).scalars().first()
    if not app_record:
        raise HTTPException(status_code=404, detail="Application not found")
        
    # Handle resume type selection (original vs AI-tailored)
    resume_type = (payload.get("resume_type") if payload else None) or ("tailored" if app_record.tailored_resume_id else "original")
    if resume_type == "original":
        app_record.tailored_resume_id = None
        submission_note = "Application authorized and submitted using Original Resume! Screening answers remembered for future applications."
    else:
        submission_note = "Application authorized and submitted using AI-Tailored ATS Resume! Screening answers remembered for future applications."
    
    app_record.notes = (app_record.notes or "") + f" | {submission_note}"

    # If edited answers were submitted during approval, persist them first
    if payload and "form_questions_answers" in payload:
        qa_list = payload["form_questions_answers"]
        app_record.form_questions_answers = qa_list
        profile_query = select(UserProfile).where(UserProfile.user_id == current_user.id)
        profile = (await db.execute(profile_query)).scalars().first()
        if profile:
            onboarding_data = dict(profile.onboarding_data or {})
            custom_bank = dict(onboarding_data.get("custom_application_answers") or {})
            for item in qa_list:
                q = item.get("question")
                a = item.get("answer")
                if q and a:
                    custom_bank[q] = a
            onboarding_data["custom_application_answers"] = custom_bank
            profile.onboarding_data = onboarding_data
            flag_modified(profile, "onboarding_data")
        await db.flush()
        
    result = await application_runner.execute_submission(db, app_record, user_approved=True)
    return result

@router.post("/{application_id}/action", response_model=ApplicationResponse)
async def take_application_action(
    application_id: str,
    action_in: ApplicationActionRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    query = (
        select(Application)
        .where(Application.id == application_id, Application.user_id == current_user.id)
        .options(selectinload(Application.job), selectinload(Application.tailored_resume))
    )
    app_record = (await db.execute(query)).scalars().first()
    if not app_record:
        raise HTTPException(status_code=404, detail="Application not found")
        
    if action_in.action == "approve":
        await application_runner.execute_submission(db, app_record, user_approved=True)
    elif action_in.action == "reject":
        app_record.status = "Rejected"
        app_record.approval_status = "rejected"
        app_record.notes = (app_record.notes or "") + f" | Rejected by user: {action_in.reason or 'User skipped'}"
    elif action_in.action == "set_status" and action_in.new_status:
        app_record.status = action_in.new_status
        if action_in.new_status.lower() == "applied":
            app_record.submitted_at = datetime.now(timezone.utc)
    elif action_in.action == "schedule_followup" and action_in.follow_up_date:
        app_record.follow_up_date = action_in.follow_up_date
        app_record.notes = (app_record.notes or "") + f" | Follow-up scheduled for {action_in.follow_up_date.strftime('%Y-%m-%d')}"
        
    await db.commit()
    await db.refresh(app_record)
    return app_record
