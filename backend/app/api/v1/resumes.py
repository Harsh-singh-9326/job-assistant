import os
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Body
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.models.user import User
from app.models.profile import UserProfile
from app.models.job import JobPosting
from app.models.resume import TailoredResume
from app.schemas.resume import TailoredResumeResponse, ResumeOptimizeRequest
from app.api.v1.auth import get_current_user
from app.services.ats_optimizer import ats_optimizer
from app.services.ats_checker_service import ats_checker_service

router = APIRouter(prefix="/resumes", tags=["ATS Resume Builder"])

@router.post("/ats-check")
async def check_ats_score(
    payload: dict = Body(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Evaluates candidate's manual resume against target JD.
    Returns ATS score (0-100), keyword match breakdown, and recommendation.
    Enforces the 85% score threshold rule:
    - If score >= 85%: Original resume is recommended.
    - If score < 85%: AI-Tailored ATS Resume is recommended and required.
    """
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
        raise HTTPException(status_code=400, detail="Profile must be created or uploaded first")

    job_id = payload.get("job_id")
    job_title = payload.get("job_title", "")
    job_company = payload.get("company_name", "")
    job_desc = payload.get("description", "")
    req_skills = payload.get("required_skills", [])

    if job_id:
        job = (await db.execute(select(JobPosting).where(JobPosting.id == job_id))).scalars().first()
        if job:
            job_title = job_title or job.title
            job_company = job_company or job.company_name
            job_desc = job_desc or (job.description_cleaned or job.description_raw)
            req_skills = req_skills or job.required_skills

    res = ats_checker_service.evaluate_resume_for_job(
        profile=profile,
        job_title=job_title,
        job_company=job_company,
        job_description=job_desc,
        required_skills=req_skills
    )
    return res

@router.post("/optimize", response_model=TailoredResumeResponse)
async def optimize_resume_for_job(
    request: ResumeOptimizeRequest,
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
        raise HTTPException(status_code=400, detail="Profile must be created or uploaded first")
        
    job_query = select(JobPosting).where(JobPosting.id == request.job_id)
    job = (await db.execute(job_query)).scalars().first()
    if not job:
        raise HTTPException(status_code=404, detail="Job posting not found")
        
    tailored_resume = await ats_optimizer.optimize_for_job(
        db=db,
        user=current_user,
        profile=profile,
        job=job,
        custom_notes=request.custom_notes
    )
    return tailored_resume

@router.get("/{resume_id}", response_model=TailoredResumeResponse)
async def get_tailored_resume(
    resume_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    query = select(TailoredResume).where(TailoredResume.id == resume_id, TailoredResume.user_id == current_user.id)
    resume = (await db.execute(query)).scalars().first()
    if not resume:
        raise HTTPException(status_code=404, detail="Tailored resume not found")
    return resume

@router.get("/{resume_id}/download/pdf")
async def download_resume_pdf(
    resume_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    query = select(TailoredResume).where(TailoredResume.id == resume_id, TailoredResume.user_id == current_user.id)
    resume = (await db.execute(query)).scalars().first()
    if not resume or not resume.pdf_path or not os.path.exists(resume.pdf_path):
        raise HTTPException(status_code=404, detail="Resume PDF file not found")
        
    return FileResponse(
        resume.pdf_path,
        media_type="application/pdf",
        filename=os.path.basename(resume.pdf_path)
    )

@router.get("/{resume_id}/download/docx")
async def download_resume_docx(
    resume_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    query = select(TailoredResume).where(TailoredResume.id == resume_id, TailoredResume.user_id == current_user.id)
    resume = (await db.execute(query)).scalars().first()
    if not resume or not resume.docx_path or not os.path.exists(resume.docx_path):
        raise HTTPException(status_code=404, detail="Resume DOCX file not found")
        
    return FileResponse(
        resume.docx_path,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename=os.path.basename(resume.docx_path)
    )
