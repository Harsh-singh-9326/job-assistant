import logging
from typing import List, Dict, Any, Optional
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.job import JobPosting
from app.models.recruiter import Recruiter
from app.models.audit import AuditLog
from app.models.profile import UserProfile
from app.services.apify_service import apify_service
from app.services.jsearch_service import jsearch_service
from app.services.job_normalizer import job_normalizer
from app.services.india_job_aggregator import india_job_aggregator
from app.services.ai_matcher import ai_matching_engine

logger = logging.getLogger(__name__)

SUPPORTED_SOURCES = [
    {"id": "remoteok", "name": "RemoteOK Live", "type": "live_stream", "status": "active"},
    {"id": "arbeitnow", "name": "Arbeitnow Portal", "type": "live_stream", "status": "active"},
    {"id": "remotive", "name": "Remotive DevOps", "type": "live_stream", "status": "active"},
    {"id": "jobicy", "name": "Jobicy Tech", "type": "live_stream", "status": "active"},
    {"id": "linkedin", "name": "LinkedIn Jobs", "type": "apify_or_api", "status": "active"},
    {"id": "indeed", "name": "Indeed", "type": "apify_or_api", "status": "active"},
    {"id": "naukri", "name": "Naukri", "type": "apify_or_api", "status": "active"},
    {"id": "wellfound", "name": "Wellfound (AngelList)", "type": "startup_api", "status": "active"},
    {"id": "joindevops", "name": "JoinDevOps & Tech Boards", "type": "live_stream", "status": "active"}
]

class JobDiscoveryEngine:
    async def run_discovery_cycle(
        self,
        db: AsyncSession,
        user_id: Optional[str] = None,
        custom_keywords: Optional[List[str]] = None,
        sources: Optional[List[str]] = None,
        location: str = "Mumbai, India"
    ) -> Dict[str, Any]:
        """Executes a multi-source India-focused discovery run across live streams and APIs."""
        # Determine target search keywords
        keywords = custom_keywords or []
        profile = None
        if user_id:
            profile_query = select(UserProfile).where(UserProfile.user_id == user_id)
            res = await db.execute(profile_query)
            profile = res.scalars().first()
            if profile and profile.target_roles and not keywords:
                keywords = [r.strip() for r in profile.target_roles if r and r.strip()][:3]
            if profile and profile.location and location in ("Remote", "India", "Mumbai, India"):
                location = profile.location
        if "india" not in (location or "").lower():
            location = f"{location}, India" if location else "Mumbai, India"

        if not keywords:
            keywords = ["Software Engineer", "Full-Stack Developer", "Cloud Engineer"]

        target_sources = sources or ["remoteok", "arbeitnow", "remotive", "jobicy"]
        discovered_count = 0
        duplicate_count = 0
        newly_saved_jobs: List[JobPosting] = []

        # 1. Unified Ban-Safe Aggregator (LinkedIn + Naukri + Indeed via JSearch / SerpAPI Google Jobs)
        scraped_list: List[Dict[str, Any]] = []
        if jsearch_service.is_configured():
            try:
                unified_jobs = await jsearch_service.search_all(
                    queries=keywords,
                    location=location,
                    limit_per_query=10,
                )
                scraped_list.extend(unified_jobs)
            except Exception as e:
                logger.error(f"Error fetching JSearch/SerpAPI jobs: {e}")

        # 2. Direct Public ATS & Live Job Streams (Greenhouse, Lever, Ashby, RemoteOK, Remotive, Arbeitnow, Jobicy)
        try:
            live_jobs = await india_job_aggregator.aggregate_all_sources()
            # Filter live stream jobs to match the user's chosen fields when custom roles are set
            role_tokens = {
                tok.lower()
                for kw in keywords
                for tok in kw.replace("/", " ").replace("-", " ").split()
                if len(tok) > 2
            }
            if role_tokens:
                matched_live = [
                    j for j in live_jobs
                    if any(
                        tok in f"{j.get('title', '')} {j.get('description_raw', '')[:400]}".lower()
                        for tok in role_tokens
                    )
                ]
                scraped_list.extend(matched_live or live_jobs[:20])
            else:
                scraped_list.extend(live_jobs)
        except Exception as e:
            logger.error(f"Error aggregating live ATS & remote streams: {e}")

        # 3. Cookie-less Apify Actors (LinkedIn, Indeed, Naukri) when configured
        if apify_service.is_configured():
            for src in ["linkedin", "naukri", "indeed"]:
                try:
                    apify_jobs = await apify_service.scrape_source(
                        source=src,
                        keywords=keywords,
                        location=location,
                        limit=10
                    )
                    scraped_list.extend(apify_jobs)
                except Exception as e:
                    logger.error(f"Error scraping Apify source {src}: {e}")

        # 3. Save new jobs & deduplicate
        for item in scraped_list:
            stmt = select(JobPosting).where(JobPosting.fingerprint == item["fingerprint"])
            existing = (await db.execute(stmt)).scalars().first()
            
            if existing:
                duplicate_count += 1
                continue
                
            new_job = JobPosting(
                source=item.get("source", "LiveStream"),
                external_job_id=item.get("external_job_id", ""),
                title=item["title"],
                company_name=item["company_name"],
                normalized_company=item["normalized_company"],
                location=item.get("location", "Remote"),
                work_type=item.get("work_type", "remote"),
                description_raw=item.get("description_raw", ""),
                description_cleaned=item.get("description_cleaned", ""),
                required_skills=item.get("required_skills", []),
                experience_min=item.get("experience_min", 1.0),
                experience_max=item.get("experience_max", 5.0),
                salary_min=item.get("salary_min"),
                salary_max=item.get("salary_max"),
                salary_currency=item.get("salary_currency", "USD"),
                application_url=item.get("application_url", ""),
                posted_date=item.get("posted_date") or datetime.now(timezone.utc),
                recruiter_name=item.get("recruiter_name"),
                recruiter_email=item.get("recruiter_email"),
                recruiter_linkedin=item.get("recruiter_linkedin"),
                fingerprint=item["fingerprint"],
                raw_metadata=item.get("raw_metadata") or {"company_logo": item.get("company_logo", "")}
            )
            db.add(new_job)
            await db.flush()
            
            # Recruiter record
            if item.get("recruiter_name") or item.get("recruiter_email") or item.get("recruiter_linkedin"):
                recruiter = Recruiter(
                    job_id=new_job.id,
                    company_name=new_job.company_name,
                    full_name=item.get("recruiter_name") or f"Hiring Team at {new_job.company_name}",
                    title=item.get("recruiter_title") or "Technical Recruiter",
                    linkedin_url=item.get("recruiter_linkedin"),
                    email=item.get("recruiter_email"),
                    source=f"{item.get('source', 'stream')}_job_post"
                )
                db.add(recruiter)
                
            newly_saved_jobs.append(new_job)
            discovered_count += 1

            # 4. If profile exists, immediately run AI matching for this new job
            if profile:
                try:
                    await ai_matching_engine.match_profile_against_job(db, profile, new_job)
                except Exception as e:
                    logger.debug(f"AI match error for job {new_job.id}: {e}")

        # Audit Log
        audit = AuditLog(
            event_type="job_discovery",
            user_id=user_id,
            status="success",
            message=f"Discovered {discovered_count} live opportunities across public tech streams ({duplicate_count} duplicates skipped).",
            details={
                "keywords": keywords,
                "sources": target_sources,
                "new_count": discovered_count,
                "duplicates": duplicate_count
            }
        )
        db.add(audit)
        await db.commit()
        
        return {
            "status": "success",
            "discovered_count": discovered_count,
            "duplicate_count": duplicate_count,
            "sources_queried": target_sources,
            "new_jobs": [
                {
                    "id": j.id,
                    "title": j.title,
                    "company": j.company_name,
                    "location": j.location,
                    "source": j.source,
                    "skills": j.required_skills
                } for j in newly_saved_jobs[:50]
            ]
        }

job_discovery_engine = JobDiscoveryEngine()
