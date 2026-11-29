from typing import List, Optional, Dict, Any
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, Body
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_, desc
from pydantic import BaseModel

from app.core.database import get_db
from app.models.user import User
from app.models.verification import (
    VerificationStatus,
    DiscoveredOpportunity,
    JobVerificationRecord,
    VerificationHistory
)
from app.models.linkedin_post import LinkedInPost
from app.api.v1.auth import get_current_user
from app.services.job_verification_engine import job_verification_engine
from app.services.ats_service import ats_service

router = APIRouter(prefix="/verification", tags=["Job Existence Verification & Application Filter"])


class OpportunityCreateRequest(BaseModel):
    company_name: str
    job_title: str
    source_type: Optional[str] = "manual"
    source_url: Optional[str] = None
    location: Optional[str] = "India / Remote"
    experience_min: Optional[float] = 0.0
    experience_max: Optional[float] = 2.0
    application_url: Optional[str] = None
    application_email: Optional[str] = None
    job_description: Optional[str] = None


@router.get("/summary")
async def get_verification_summary(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Aggregate statistics for Job Verification & Application Filter."""
    total_q = select(func.count(DiscoveredOpportunity.id))
    total = (await db.execute(total_q)).scalar() or 0

    verified_active_q = select(func.count(DiscoveredOpportunity.id)).where(DiscoveredOpportunity.verification_status == VerificationStatus.VERIFIED_ACTIVE)
    verified_active = (await db.execute(verified_active_q)).scalar() or 0

    verified_closed_q = select(func.count(DiscoveredOpportunity.id)).where(DiscoveredOpportunity.verification_status == VerificationStatus.VERIFIED_CLOSED)
    verified_closed = (await db.execute(verified_closed_q)).scalar() or 0

    broken_links_q = select(func.count(DiscoveredOpportunity.id)).where(DiscoveredOpportunity.verification_status == VerificationStatus.LINK_BROKEN)
    broken_links = (await db.execute(broken_links_q)).scalar() or 0

    unverified_q = select(func.count(DiscoveredOpportunity.id)).where(DiscoveredOpportunity.verification_status == VerificationStatus.UNVERIFIED)
    unverified = (await db.execute(unverified_q)).scalar() or 0

    post_only_q = select(func.count(DiscoveredOpportunity.id)).where(DiscoveredOpportunity.verification_status == VerificationStatus.VERIFIED_POST_ONLY)
    post_only = (await db.execute(post_only_q)).scalar() or 0

    eligible_q = select(func.count(DiscoveredOpportunity.id)).where(DiscoveredOpportunity.is_eligible == True)
    eligible = (await db.execute(eligible_q)).scalar() or 0

    avg_score_q = select(func.avg(DiscoveredOpportunity.match_score))
    avg_score = (await db.execute(avg_score_q)).scalar() or 0.0

    return {
        "total_opportunities": total,
        "verified_active": verified_active,
        "verified_closed": verified_closed,
        "broken_links": broken_links,
        "unverified": unverified,
        "recruiter_post_only": post_only,
        "eligible_for_application": eligible,
        "average_match_score": round(float(avg_score), 1)
    }


@router.get("/opportunities")
async def list_opportunities(
    status: Optional[str] = Query(None, description="Filter by verification status"),
    location: Optional[str] = Query(None, description="Filter by 'india' or 'remote'"),
    category: Optional[str] = Query(None, description="Filter by title keywords"),
    eligible_only: Optional[bool] = Query(False, description="Filter only candidate-eligible vacancies"),
    min_score: Optional[float] = Query(0.0, description="Minimum match score"),
    search: Optional[str] = Query(None, description="Search keyword"),
    limit: int = Query(50, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """List discovered opportunities with real-time verification and filtering."""
    query = select(DiscoveredOpportunity).order_by(desc(DiscoveredOpportunity.match_score), desc(DiscoveredOpportunity.discovered_at))

    conditions = []
    if status and status.upper() != "ALL":
        conditions.append(DiscoveredOpportunity.verification_status == status.upper())

    if eligible_only:
        conditions.append(DiscoveredOpportunity.is_eligible == True)

    if min_score and min_score > 0:
        conditions.append(DiscoveredOpportunity.match_score >= min_score)

    if location and location.lower() != "all":
        conditions.append(DiscoveredOpportunity.location.ilike(f"%{location}%"))

    if category and category.lower() != "all":
        conditions.append(DiscoveredOpportunity.job_title.ilike(f"%{category}%"))

    if search:
        s = f"%{search.strip()}%"
        conditions.append(
            or_(
                DiscoveredOpportunity.job_title.ilike(s),
                DiscoveredOpportunity.company_name.ilike(s),
                DiscoveredOpportunity.recruiter_name.ilike(s)
            )
        )

    if conditions:
        query = query.where(and_(*conditions))

    query = query.limit(limit)
    res = await db.execute(query)
    opportunities = res.scalars().all()

    items = []
    for opp in opportunities:
        items.append({
            "id": opp.id,
            "company_name": opp.company_name,
            "company_domain": opp.company_domain,
            "job_title": opp.job_title,
            "source_type": opp.source_type,
            "source_url": opp.source_url,
            "location": opp.location,
            "remote_type": opp.remote_type,
            "experience_min": opp.experience_min,
            "experience_max": opp.experience_max,
            "application_url": opp.application_url,
            "application_email": opp.application_email,
            "recruiter_name": opp.recruiter_name,
            "recruiter_title": opp.recruiter_title,
            "ats_provider": opp.ats_provider,
            "verification_status": opp.verification_status,
            "verification_confidence": opp.verification_confidence,
            "match_score": opp.match_score,
            "is_eligible": opp.is_eligible,
            "ineligibility_reason": opp.ineligibility_reason,
            "discovered_at": opp.discovered_at.isoformat() if opp.discovered_at else None,
            "verified_at": opp.verified_at.isoformat() if opp.verified_at else None,
            "job_description_snippet": (opp.job_description or opp.raw_content or "")[:250]
        })

    return {"count": len(items), "opportunities": items}


@router.get("/opportunities/{opp_id}")
async def get_opportunity_details(
    opp_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get complete opportunity details, including verification history and evidence."""
    opp = (await db.execute(select(DiscoveredOpportunity).where(DiscoveredOpportunity.id == opp_id))).scalars().first()
    if not opp:
        raise HTTPException(status_code=404, detail="Opportunity not found")

    # Get verification records
    v_records = (await db.execute(
        select(JobVerificationRecord)
        .where(JobVerificationRecord.opportunity_id == opp_id)
        .order_by(desc(JobVerificationRecord.checked_at))
    )).scalars().all()

    # Get history
    hist = (await db.execute(
        select(VerificationHistory)
        .where(VerificationHistory.opportunity_id == opp_id)
        .order_by(desc(VerificationHistory.created_at))
    )).scalars().all()

    return {
        "opportunity": {
            "id": opp.id,
            "company_name": opp.company_name,
            "company_domain": opp.company_domain,
            "job_title": opp.job_title,
            "source_type": opp.source_type,
            "source_url": opp.source_url,
            "location": opp.location,
            "experience_min": opp.experience_min,
            "experience_max": opp.experience_max,
            "application_url": opp.application_url,
            "application_email": opp.application_email,
            "recruiter_name": opp.recruiter_name,
            "recruiter_title": opp.recruiter_title,
            "verification_status": opp.verification_status,
            "verification_confidence": opp.verification_confidence,
            "match_score": opp.match_score,
            "is_eligible": opp.is_eligible,
            "ineligibility_reason": opp.ineligibility_reason,
            "job_description": opp.job_description or opp.raw_content
        },
        "verification_records": [
            {
                "id": r.id,
                "status": r.verification_status,
                "confidence": r.verification_confidence,
                "application_url": r.application_url,
                "official_job_url": r.official_job_url,
                "http_status": r.http_status,
                "evidence": r.evidence,
                "checked_at": r.checked_at.isoformat() if r.checked_at else None
            } for r in v_records
        ],
        "history": [
            {
                "id": h.id,
                "previous_status": h.previous_status,
                "new_status": h.new_status,
                "changed_by": h.changed_by,
                "reason": h.reason,
                "created_at": h.created_at.isoformat() if h.created_at else None
            } for h in hist
        ]
    }


@router.post("/opportunities/{opp_id}/verify")
async def verify_single_opportunity(
    opp_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Re-run the 5-stage verification sequence on an opportunity."""
    opp = (await db.execute(select(DiscoveredOpportunity).where(DiscoveredOpportunity.id == opp_id))).scalars().first()
    if not opp:
        raise HTTPException(status_code=404, detail="Opportunity not found")

    result = await job_verification_engine.verify_opportunity(db, opp)
    return {
        "message": f"Verification completed: {result['status']}",
        "result": result
    }


@router.post("/opportunities/{opp_id}/find-replacement-link")
async def find_replacement_application_link(
    opp_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Search official ATS boards and careers pages to replace broken application links."""
    opp = (await db.execute(select(DiscoveredOpportunity).where(DiscoveredOpportunity.id == opp_id))).scalars().first()
    if not opp:
        raise HTTPException(status_code=404, detail="Opportunity not found")

    replacement = await ats_service.find_replacement_link(opp.company_name, opp.job_title, opp.application_url)
    if not replacement:
        return {
            "found": False,
            "message": f"No active replacement listing found for {opp.job_title} at {opp.company_name}."
        }

    # Preserve old link in history and update
    old_url = opp.application_url
    opp.application_url = replacement["url"]
    
    # Re-run verification
    v_res = await job_verification_engine.verify_opportunity(db, opp)

    return {
        "found": True,
        "old_url": old_url,
        "replacement_url": replacement["url"],
        "source": replacement.get("source"),
        "verification_result": v_res
    }


@router.post("/sync-discovered")
async def sync_discovered_from_leads(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Seed / sync discovered opportunities from LinkedIn Recruiter Posts into the verification table."""
    posts = (await db.execute(select(LinkedInPost))).scalars().all()
    synced_count = 0

    for p in posts:
        # Check if already in discovered_opportunities
        existing = (await db.execute(
            select(DiscoveredOpportunity).where(
                or_(
                    DiscoveredOpportunity.source_post_id == p.id,
                    and_(
                        DiscoveredOpportunity.company_name == p.company_name,
                        DiscoveredOpportunity.job_title == p.extracted_job_title
                    )
                )
            )
        )).scalars().first()

        if not existing:
            opp = DiscoveredOpportunity(
                source_type="linkedin_recruiter_post",
                source_url=p.post_url,
                source_post_id=p.id,
                raw_content=p.post_content,
                company_name=p.company_name or "Tech Employer",
                job_title=p.extracted_job_title or "DevOps Engineer",
                location=p.extracted_location or "India / Remote",
                application_url=p.extracted_application_url or p.post_url,
                application_email=p.extracted_email,
                recruiter_name=p.author_name,
                recruiter_title=p.author_headline,
                recruiter_linkedin_url=p.author_profile_url,
                experience_min=0.0,
                experience_max=2.0
            )
            db.add(opp)
            await db.flush()
            # Run verification
            await job_verification_engine.verify_opportunity(db, opp)
            synced_count += 1

    await db.commit()
    return {"message": f"Successfully synced and verified {synced_count} opportunities from recruiter posts."}
