import os
import re
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query, Body
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from sqlalchemy.orm import selectinload
from pydantic import BaseModel

from app.config import settings
from app.core.logging import logger
from app.core.database import get_db
from app.models.user import User
from app.models.profile import UserProfile
from app.models.recruiter import Recruiter, OutreachMessage
from app.schemas.recruiter import (
    RecruiterResponse, OutreachMessageResponse, OutreachActionRequest, RecruiterListResponse, OutreachListResponse
)
from app.api.v1.auth import get_current_user
from app.services.recruiter_service import recruiter_service
from app.services.outreach_service import outreach_service
from app.services.backdoor_service import backdoor_service

router = APIRouter(prefix="/recruiters", tags=["Recruiter Intelligence & Outreach"])

@router.get("", response_model=RecruiterListResponse)
async def list_recruiters(
    search: Optional[str] = Query(None),
    company: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    query = select(Recruiter).options(selectinload(Recruiter.job))
    if search:
        search_filter = f"%{search}%"
        query = query.where(
            (Recruiter.full_name.ilike(search_filter)) |
            (Recruiter.title.ilike(search_filter)) |
            (Recruiter.company_name.ilike(search_filter))
        )
    if company:
        query = query.where(Recruiter.company_name.ilike(f"%{company}%"))
        
    query = query.order_by(desc(Recruiter.created_at))
    result = await db.execute(query)
    all_rec = result.scalars().all()
    
    total = len(all_rec)
    start = (page - 1) * page_size
    paged = all_rec[start:start + page_size]
    
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": paged
    }

class FounderDispatchPayload(BaseModel):
    subject: Optional[str] = None
    body: Optional[str] = None

@router.get("/founders")
async def get_startup_founders(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Backdoor Mode: Retrieves high-growth seed/Series-A/Series-B startup founders and CTOs.
    Includes verified direct emails, LinkedIn URLs, fit rationale, pre-drafted cold pitches, and tailored resumes.
    """
    return await backdoor_service.get_startup_founders(db, user_id=current_user.id)

@router.post("/founders/harvest")
async def harvest_startup_founders(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Backdoor Mode: Scans for fresh startup signals, extracts founder contacts, and prepares tailored 1-page ATS resumes.
    """
    founders = await backdoor_service.harvest_startup_founders(db, user_id=current_user.id)
    return {
        "status": "success",
        "message": f"Successfully harvested {len(founders)} startup founder leads (Backdoor Mode).",
        "count": len(founders),
        "items": founders
    }

@router.post("/founders/{founder_id}/dispatch")
async def dispatch_founder_outreach(
    founder_id: str,
    payload: FounderDispatchPayload = Body(default_factory=FounderDispatchPayload),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Backdoor Mode: 1-click dispatch of personalized founder cold email with 1-page ATS resume attached via authenticated SMTP.
    """
    try:
        res = await backdoor_service.dispatch_founder_email(
            db=db,
            user=current_user,
            recruiter_id=founder_id,
            custom_subject=payload.subject,
            custom_body=payload.body
        )
        return res
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        logger.error(f"Failed to dispatch founder outreach: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to dispatch founder email: {str(e)}")

from app.services.candidate_identity import load_candidate_identity, build_resume_doc_data
from app.services.document_generator import document_generator

@router.get("/founders/{founder_id}/resume")
async def download_founder_resume(
    founder_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    recruiter = (await db.execute(select(Recruiter).where(Recruiter.id == founder_id))).scalars().first()
    if not recruiter:
        raise HTTPException(status_code=404, detail="Founder not found")
    
    identity = await load_candidate_identity(db, user=current_user)
    clean_comp = re.sub(r'[^a-zA-Z0-9]+', '_', recruiter.company_name).strip('_')
    filename = f"{identity['file_prefix']}_{clean_comp}_Resume.pdf"
    resume_path = os.path.join(settings.GENERATED_RESUMES_DIR, filename)
    if not os.path.exists(resume_path):
        os.makedirs(settings.GENERATED_RESUMES_DIR, exist_ok=True)
        document_generator.generate_pdf(
            build_resume_doc_data(identity, recruiter.company_name, "Cloud & Infrastructure Engineer"),
            resume_path,
        )

    return FileResponse(
        resume_path,
        media_type="application/pdf",
        filename=filename
    )

@router.post("/find-for-job/{job_id}", response_model=List[RecruiterResponse])
async def find_recruiters_for_job(
    job_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    recruiters = await recruiter_service.discover_recruiters_for_job(db, job_id)
    return recruiters

@router.post("/{recruiter_id}/outreach", response_model=OutreachMessageResponse)
async def draft_recruiter_outreach(
    recruiter_id: str,
    channel: str = Query("email", regex="^(email|linkedin_connection|linkedin_message|follow_up|thank_you)$"),
    custom_instructions: Optional[str] = Body(None, embed=True),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    recruiter_query = select(Recruiter).where(Recruiter.id == recruiter_id)
    recruiter = (await db.execute(recruiter_query)).scalars().first()
    if not recruiter:
        raise HTTPException(status_code=404, detail="Recruiter not found")
        
    profile_query = (
        select(UserProfile)
        .where(UserProfile.user_id == current_user.id)
        .options(selectinload(UserProfile.skills), selectinload(UserProfile.experiences))
    )
    profile = (await db.execute(profile_query)).scalars().first()
    if not profile:
        raise HTTPException(status_code=400, detail="Profile required to draft outreach")
        
    message = await outreach_service.generate_outreach_draft(
        db=db,
        user=current_user,
        profile=profile,
        recruiter=recruiter,
        channel=channel,
        custom_instructions=custom_instructions
    )
    msg_query = (
        select(OutreachMessage)
        .where(OutreachMessage.id == message.id)
        .options(selectinload(OutreachMessage.recruiter).selectinload(Recruiter.job))
    )
    return (await db.execute(msg_query)).scalars().first()

@router.get("/outreach/messages", response_model=OutreachListResponse)
async def list_outreach_messages(
    channel: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    query = (
        select(OutreachMessage)
        .where(OutreachMessage.user_id == current_user.id)
        .options(selectinload(OutreachMessage.recruiter).selectinload(Recruiter.job))
    )
    if channel:
        query = query.where(OutreachMessage.channel == channel.lower())
    if status:
        query = query.where(OutreachMessage.status == status.lower())
        
    query = query.order_by(desc(OutreachMessage.created_at))
    result = await db.execute(query)
    all_msgs = result.scalars().all()
    
    total = len(all_msgs)
    start = (page - 1) * page_size
    paged = all_msgs[start:start + page_size]
    
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": paged
    }

@router.post("/outreach/{message_id}/action", response_model=Dict[str, Any])
async def handle_outreach_action(
    message_id: str,
    action_in: OutreachActionRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    query = select(OutreachMessage).where(OutreachMessage.id == message_id, OutreachMessage.user_id == current_user.id)
    message = (await db.execute(query)).scalars().first()
    if not message:
        raise HTTPException(status_code=404, detail="Outreach message not found")
        
    result = await outreach_service.send_or_approve_outreach(db, message, action=action_in.action)
    return result
