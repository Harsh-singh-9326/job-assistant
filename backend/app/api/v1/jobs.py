from typing import List, Optional, Dict, Any
import urllib.parse
from fastapi import APIRouter, Depends, HTTPException, Query, Body
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc

from app.core.database import get_db
from app.models.job import JobPosting
from app.models.user import User
from app.schemas.job import JobPostingResponse, JobPostingCreate, JobListResponse
from app.api.v1.auth import get_current_user
from app.services.job_discovery import job_discovery_engine, SUPPORTED_SOURCES
from app.services.job_normalizer import job_normalizer
from app.services.currency_service import currency_service

router = APIRouter(prefix="/jobs", tags=["Job Discovery"])

@router.get("/sources")
async def get_supported_sources():
    """Returns list of supported job scraping sources and apify status."""
    return {"sources": SUPPORTED_SOURCES}

@router.get("", response_model=JobListResponse)
async def list_jobs(
    search: Optional[str] = Query(None),
    source: Optional[str] = Query(None),
    work_type: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    query = select(JobPosting).where(JobPosting.is_active == True)
    
    if search:
        search_filter = f"%{search}%"
        query = query.where(
            (JobPosting.title.ilike(search_filter)) |
            (JobPosting.company_name.ilike(search_filter)) |
            (JobPosting.description_raw.ilike(search_filter))
        )
    if source:
        query = query.where(JobPosting.source == source.lower())
    if work_type:
        query = query.where(JobPosting.work_type == work_type.lower())
        
    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total_items = total_result.scalar() or 0
    
    # Paginate and order by newest
    query = query.order_by(desc(JobPosting.created_at)).offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    jobs = result.scalars().all()
    
    # Enrich with INR conversion details & verified career URLs
    import urllib.parse
    enriched_jobs = []
    for j in jobs:
        if not j.application_url or not j.application_url.startswith("http"):
            j.application_url = f"https://www.google.com/search?q={urllib.parse.quote(j.company_name + ' ' + j.title + ' career jobs apply')}"
        conv = currency_service.format_range_inr(
            min_amount=j.salary_min,
            max_amount=j.salary_max,
            currency=j.salary_currency or "USD",
            period="annual"
        )
        j.salary_display_inr = conv.get("display_text")
        j.salary_conversion = conv
        enriched_jobs.append(j)
    
    return {
        "total": total_items,
        "page": page,
        "page_size": page_size,
        "items": enriched_jobs
    }

@router.get("/{job_id}", response_model=JobPostingResponse)
async def get_job_detail(
    job_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    query = select(JobPosting).where(JobPosting.id == job_id)
    result = await db.execute(query)
    job = result.scalars().first()
    if not job:
        raise HTTPException(status_code=404, detail="Job posting not found")
        
    if not job.application_url or not job.application_url.startswith("http"):
        job.application_url = f"https://www.google.com/search?q={urllib.parse.quote(job.company_name + ' ' + job.title + ' career jobs apply')}"
        
    conv = currency_service.format_range_inr(
        min_amount=job.salary_min,
        max_amount=job.salary_max,
        currency=job.salary_currency or "USD",
        period="annual"
    )
    job.salary_display_inr = conv.get("display_text")
    job.salary_conversion = conv
    return job

@router.post("/discover")
async def trigger_job_discovery(
    payload: Dict[str, Any] = Body(default={}),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Triggers autonomous or on-demand multi-source job discovery."""
    keywords = payload.get("keywords")
    sources = payload.get("sources")
    location = payload.get("location", "Remote")
    
    discovery_result = await job_discovery_engine.run_discovery_cycle(
        db=db,
        user_id=current_user.id,
        custom_keywords=keywords,
        sources=sources,
        location=location
    )
    return discovery_result

@router.post("/crawl")
async def crawl_multi_source_jobs(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Crawls verified employer ATS feeds (Greenhouse, Lever, Ashby) and live tech streams
    filtered strictly for 0-2 years Cloud & DevOps positions in India & Remote.
    """
    from app.services.india_job_aggregator import india_job_aggregator
    result = await india_job_aggregator.crawl_and_save_to_db(db)
    return result

@router.post("/manual", response_model=JobPostingResponse)
async def add_manual_job(
    job_in: JobPostingCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Manually add a job description or portal link."""
    norm = job_normalizer.normalize_job_dict(job_in.model_dump(), source=job_in.source or "manual")
    
    # Check duplicate
    stmt = select(JobPosting).where(JobPosting.fingerprint == norm["fingerprint"])
    existing = (await db.execute(stmt)).scalars().first()
    if existing:
        return existing
        
    job = JobPosting(**norm)
    db.add(job)
    await db.commit()
    await db.refresh(job)
    return job


@router.post("/ingest-alerts")
async def ingest_job_alert_emails(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Ban-safe IMAP ingestion: reads LinkedIn, Naukri, Indeed, and Wellfound job-alert emails
    from the user's configured Gmail/SMTP account and saves deduplicated JobPostings.
    """
    import json
    from app.models.audit import IntegrationConfig
    from app.core.security import decrypt_credential
    from app.services.email_alert_ingestor import email_alert_ingestor

    config = (
        await db.execute(
            select(IntegrationConfig).where(
                IntegrationConfig.provider == f"smtp_{current_user.id}"
            )
        )
    ).scalars().first()
    if not config or not config.encrypted_credentials:
        raise HTTPException(
            status_code=400,
            detail="Configure your Gmail/SMTP App Password in SMTP Settings first to ingest job alert emails.",
        )

    cred = json.loads(decrypt_credential(config.encrypted_credentials))
    username = cred.get("username")
    password = cred.get("password")
    if not username or not password:
        raise HTTPException(status_code=400, detail="Incomplete Gmail/IMAP credentials.")

    extracted = await email_alert_ingestor.ingest_from_imap(
        username=username,
        password=password,
        imap_host="imap.gmail.com",
    )

    added = 0
    skipped = 0
    for item in extracted:
        existing = (
            await db.execute(
                select(JobPosting).where(JobPosting.fingerprint == item["fingerprint"])
            )
        ).scalars().first()
        if existing:
            skipped += 1
            continue
        db.add(JobPosting(**item))
        added += 1

    await db.commit()
    return {
        "status": "success",
        "ingested_count": added,
        "duplicate_count": skipped,
        "message": f"Ingested {added} new jobs from LinkedIn/Naukri email alerts ({skipped} duplicates skipped).",
    }
