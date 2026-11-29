from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.models.user import User
from app.models.profile import UserProfile
from app.models.job import JobPosting
from app.models.match import JobMatch
from app.schemas.match import JobMatchResponse, MatchListResponse
from app.api.v1.auth import get_current_user
from app.services.ai_matcher import ai_matcher

router = APIRouter(prefix="/matches", tags=["AI Matching"])

@router.get("", response_model=MatchListResponse)
async def list_matches(
    category: Optional[str] = Query(None),
    min_score: Optional[float] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    profile_query = select(UserProfile).where(UserProfile.user_id == current_user.id)
    profile = (await db.execute(profile_query)).scalars().first()
    if not profile:
        return {"total": 0, "page": page, "page_size": page_size, "items": []}
        
    query = (
        select(JobMatch)
        .where(JobMatch.profile_id == profile.id)
        .options(selectinload(JobMatch.job))
    )
    
    if category:
        query = query.where(JobMatch.category.ilike(f"%{category}%"))
    if min_score is not None:
        query = query.where(JobMatch.overall_score >= min_score)
        
    query = query.order_by(desc(JobMatch.overall_score))
    
    # Execute query
    result = await db.execute(query)
    all_matches = result.scalars().all()
    
    total = len(all_matches)
    start = (page - 1) * page_size
    paged = all_matches[start:start + page_size]
    
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": paged
    }

@router.post("/evaluate-all")
async def evaluate_all_jobs(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Runs AI compatibility calculation on all active jobs against the user's profile."""
    profile_query = (
        select(UserProfile)
        .where(UserProfile.user_id == current_user.id)
        .options(
            selectinload(UserProfile.skills),
            selectinload(UserProfile.experiences),
            selectinload(UserProfile.certifications)
        )
    )
    profile = (await db.execute(profile_query)).scalars().first()
    if not profile:
        raise HTTPException(status_code=400, detail="Profile must be created first before matching")
        
    jobs_query = select(JobPosting).where(JobPosting.is_active == True)
    jobs = (await db.execute(jobs_query)).scalars().all()
    
    evaluated = []
    for job in jobs:
        match = await ai_matcher.evaluate_match(db, profile, job)
        evaluated.append({
            "job_id": job.id,
            "title": job.title,
            "company": job.company_name,
            "score": match.overall_score,
            "category": match.category
        })
        
    return {
        "status": "success",
        "evaluated_count": len(evaluated),
        "results": evaluated
    }

@router.post("/evaluate/{job_id}", response_model=JobMatchResponse)
async def evaluate_single_job(
    job_id: str,
    force_recalculate: bool = False,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    profile_query = (
        select(UserProfile)
        .where(UserProfile.user_id == current_user.id)
        .options(
            selectinload(UserProfile.skills),
            selectinload(UserProfile.experiences),
            selectinload(UserProfile.certifications)
        )
    )
    profile = (await db.execute(profile_query)).scalars().first()
    if not profile:
        raise HTTPException(status_code=400, detail="Profile not found")
        
    job_query = select(JobPosting).where(JobPosting.id == job_id)
    job = (await db.execute(job_query)).scalars().first()
    if not job:
        raise HTTPException(status_code=404, detail="Job posting not found")
        
    match = await ai_matcher.evaluate_match(db, profile, job, force_recalculate=force_recalculate)
    # Load relationship for response
    await db.refresh(match, attribute_names=["job"])
    return match
