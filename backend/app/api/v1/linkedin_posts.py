from typing import List, Optional, Dict, Any
import os
import re
from fastapi import APIRouter, Depends, HTTPException, Query, Body
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel

from app.core.database import get_db
from app.models.user import User
from app.models.linkedin_post import LinkedInPost
from app.api.v1.auth import get_current_user
from app.services.linkedin_lead_service import linkedin_lead_service
from app.services.document_generator import document_generator
from app.config import settings

router = APIRouter(prefix="/linkedin-posts", tags=["LinkedIn Recruitment Posts & Email Apply"])

class EmailApplyRequest(BaseModel):
    resume_type: str = "tailored" # 'original' or 'tailored'
    custom_subject: Optional[str] = None
    custom_body: Optional[str] = None

class EmailUpdateRequest(BaseModel):
    subject: str
    body: str

@router.get("")
async def get_linkedin_posts(
    time_window: Optional[str] = Query(None, description="Filter by 'r3600' (last 1h) or 'r86400' (last 24h)"),
    location: Optional[str] = Query(None, description="Filter by 'india' or 'remote'"),
    category: Optional[str] = Query(None, description="Filter by 'cloud', 'devops', 'sre', 'platform', 'support'"),
    status: Optional[str] = Query(None, description="Filter by 'applied', 'not_applied', 'new', etc."),
    min_score: Optional[float] = Query(None, description="Minimum match score 0-100"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    posts = await linkedin_lead_service.get_recruitment_posts(
        db=db,
        user_id=current_user.id,
        time_window=time_window,
        location=location,
        category=category,
        status=status,
        min_score=min_score
    )

    result = []
    for p in posts:
        result.append({
            "id": p.id,
            "post_urn": p.post_urn,
            "author_name": p.author_name,
            "author_headline": p.author_headline,
            "author_profile_url": p.author_profile_url,
            "company_name": p.company_name,
            "post_url": p.post_url,
            "post_content": p.post_content,
            "extracted_job_title": p.extracted_job_title,
            "extracted_location": p.extracted_location,
            "extracted_email": p.extracted_email,
            "extracted_application_url": p.extracted_application_url,
            "experience_required": p.experience_required,
            "required_skills": p.required_skills or [],
            "application_instructions": p.application_instructions,
            "match_score": p.match_score,
            "match_explanation": p.match_explanation,
            "published_at": p.published_at.isoformat() if p.published_at else None,
            "time_window": p.time_window,
            "status": p.status,
            "tailored_resume_path": p.tailored_resume_path,
            "has_resume": bool(p.tailored_resume_path and os.path.exists(p.tailored_resume_path)),
            "generated_email_subject": p.generated_email_subject,
            "generated_email_body": p.generated_email_body,
            "email_sent_at": p.email_sent_at.isoformat() if p.email_sent_at else None,
            "tags": p.tags or [],
            "created_at": p.created_at.isoformat() if p.created_at else None
        })
    return result

@router.post("/crawl")
@router.post("/discover")
async def crawl_linkedin_posts(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    posts = await linkedin_lead_service.crawl_and_sync_recruitment_posts(db, user_id=current_user.id, force_refresh=True)
    return {
        "status": "success",
        "message": f"Crawled and analyzed {len(posts)} recruiter posts from LinkedIn hiring streams.",
        "count": len(posts)
    }

@router.get("/{post_id}/resume")
async def download_post_resume(
    post_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    stmt = select(LinkedInPost).where(LinkedInPost.id == post_id)
    post = (await db.execute(stmt)).scalars().first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")

    clean_comp = re.sub(r'[^a-zA-Z0-9]+', '_', post.company_name).strip('_')
    clean_role = re.sub(r'[^a-zA-Z0-9]+', '_', post.extracted_job_title).strip('_')
    proper_filename = f"Candidate_{clean_comp}_{clean_role}_Resume.pdf"

    pdf_path = post.tailored_resume_path
    if not pdf_path or not os.path.exists(pdf_path):
        # Generate on-demand
        pdf_path = os.path.join(settings.GENERATED_RESUMES_DIR, proper_filename)
        os.makedirs(settings.GENERATED_RESUMES_DIR, exist_ok=True)
        resume_data = {
            "full_name": "ALEX SHARMA",
            "email": "alex.sharma@example.com",
            "phone": "+91 9876543210",
            "location": "Mumbai, India",
            "company": post.company_name,
            "role": post.extracted_job_title,
            "targeted_summary": f"Linux Administrator with production experience managing 800+ VMs and 40+ backup servers. Specialized in KVM virtualization, Docker, Kubernetes, CI/CD automation, and AWS infrastructure tailored for {post.company_name}."
        }
        document_generator.generate_pdf(resume_data, pdf_path)
        post.tailored_resume_path = pdf_path
        await db.commit()

    return FileResponse(
        path=pdf_path,
        media_type="application/pdf",
        filename=proper_filename,
        headers={"Content-Disposition": f'inline; filename="{proper_filename}"'}
    )

@router.put("/{post_id}/email")
async def update_post_email(
    post_id: str,
    payload: EmailUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    stmt = select(LinkedInPost).where(LinkedInPost.id == post_id)
    post = (await db.execute(stmt)).scalars().first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")

    post.generated_email_subject = payload.subject.strip()
    post.generated_email_body = payload.body.strip()
    await db.commit()
    return {"status": "success", "message": "Email draft updated successfully"}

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

@router.post("/{post_id}/apply-link")
async def apply_via_link(
    post_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    stmt = select(LinkedInPost).where(LinkedInPost.id == post_id)
    post = (await db.execute(stmt)).scalars().first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")

    post.status = "applied_via_link"
    await db.commit()
    return {"status": "success", "message": "Marked as applied via direct link"}

@router.post("/{post_id}/dismiss")
async def dismiss_post(
    post_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    stmt = select(LinkedInPost).where(LinkedInPost.id == post_id)
    post = (await db.execute(stmt)).scalars().first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    post.status = "dismissed"
    await db.commit()
    return {"status": "success", "message": "Post dismissed"}
