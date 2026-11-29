from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query, Body
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel

from app.core.database import get_db
from app.models.user import User
from app.api.v1.auth import get_current_user
from app.services.linkedin_lead_service import linkedin_lead_service

router = APIRouter(prefix="/linkedin-posts", tags=["LinkedIn Recruitment Posts & Email Apply"])

class EmailApplyRequest(BaseModel):
    resume_type: str = "tailored" # 'original' or 'tailored'
    custom_subject: Optional[str] = None
    custom_body: Optional[str] = None

@router.get("")
async def get_linkedin_posts(
    status: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    posts = await linkedin_lead_service.get_recruitment_posts(db, user_id=current_user.id, status=status)
    return [
        {
            "id": p.id,
            "post_urn": p.post_urn,
            "author_name": p.author_name,
            "author_headline": p.author_headline,
            "company_name": p.company_name,
            "post_url": p.post_url,
            "post_content": p.post_content,
            "extracted_job_title": p.extracted_job_title,
            "extracted_location": p.extracted_location,
            "extracted_email": p.extracted_email,
            "extracted_application_url": p.extracted_application_url,
            "match_score": p.match_score,
            "status": p.status,
            "tags": p.tags or [],
            "created_at": p.created_at.isoformat() if p.created_at else None
        } for p in posts
    ]

@router.post("/crawl")
async def crawl_linkedin_posts(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    posts = await linkedin_lead_service.crawl_and_sync_recruitment_posts(db, user_id=current_user.id)
    return {
        "status": "success",
        "message": f"Crawled and parsed {len(posts)} recruitment posts from LinkedIn hiring streams.",
        "count": len(posts)
    }

@router.post("/{post_id}/apply-email")
async def apply_via_email(
    post_id: str,
    payload: EmailApplyRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    try:
        result = await linkedin_lead_service.dispatch_email_application(
            db=db,
            user=current_user,
            post_id=post_id,
            resume_type=payload.resume_type,
            custom_subject=payload.custom_subject,
            custom_body=payload.custom_body
        )
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to dispatch application: {str(e)}")

@router.post("/{post_id}/dismiss")
async def dismiss_post(
    post_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    from sqlalchemy import select
    from app.models.linkedin_post import LinkedInPost
    stmt = select(LinkedInPost).where(LinkedInPost.id == post_id)
    post = (await db.execute(stmt)).scalars().first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    post.status = "dismissed"
    await db.commit()
    return {"status": "success", "message": "Post dismissed"}
