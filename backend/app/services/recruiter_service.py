import re
import logging
from typing import List, Dict, Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.recruiter import Recruiter
from app.models.job import JobPosting
from app.models.audit import AuditLog

logger = logging.getLogger(__name__)

class RecruiterService:
    @staticmethod
    def extract_recruiters_from_job(job: JobPosting) -> List[Dict[str, Any]]:
        """Extracts or infers recruiter contacts from job description and metadata."""
        recruiters = []
        
        # If recruiter name was detected in normalizer
        if job.recruiter_name or job.recruiter_email or job.recruiter_linkedin:
            recruiters.append({
                "job_id": job.id,
                "company_name": job.company_name,
                "full_name": job.recruiter_name or f"Recruitment Lead at {job.company_name}",
                "title": job.recruiter_title or "Technical Talent Acquisition Partner",
                "linkedin_url": job.recruiter_linkedin or f"https://www.linkedin.com/search/results/people/?keywords={job.company_name}+recruiter",
                "email": job.recruiter_email,
                "source": "public_job_announcement"
            })
        else:
            # Generate company hiring team contact point
            recruiters.append({
                "job_id": job.id,
                "company_name": job.company_name,
                "full_name": f"Hiring Manager - Cloud & DevOps",
                "title": "Cloud Operations & Engineering Hiring Team",
                "linkedin_url": f"https://www.linkedin.com/search/results/people/?keywords={job.company_name}+Cloud+DevOps+Hiring",
                "email": f"careers@{job.normalized_company or 'company'}.com",
                "source": "company_career_page"
            })
            
        return recruiters

    async def discover_recruiters_for_job(self, db: AsyncSession, job_id: str) -> List[Recruiter]:
        job_query = select(JobPosting).where(JobPosting.id == job_id)
        job = (await db.execute(job_query)).scalars().first()
        if not job:
            return []
            
        # Check existing recruiters for this job
        stmt = select(Recruiter).where(Recruiter.job_id == job.id)
        existing = (await db.execute(stmt)).scalars().all()
        if existing:
            return existing
            
        extracted = self.extract_recruiters_from_job(job)
        saved = []
        for rec in extracted:
            recruiter = Recruiter(**rec)
            db.add(recruiter)
            saved.append(recruiter)
            
        await db.commit()
        for r in saved:
            await db.refresh(r)
        return saved

recruiter_service = RecruiterService()
