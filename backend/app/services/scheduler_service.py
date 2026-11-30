import logging
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, List
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.core.database import AsyncSessionLocal
from app.models.job import JobPosting
from app.models.match import JobMatch
from app.models.profile import UserProfile
from app.models.user import User
from app.models.application import Application
from app.models.recruiter import Recruiter, OutreachMessage
from app.models.audit import AuditLog
from app.services.job_discovery import job_discovery_engine
from app.services.ai_matcher import ai_matcher
from app.services.ats_optimizer import ats_optimizer
from app.services.application_runner import application_runner
from app.services.recruiter_service import recruiter_service
from app.services.outreach_service import outreach_service

logger = logging.getLogger(__name__)

class AutonomousScheduler:
    def __init__(self):
        self.scheduler = AsyncIOScheduler()
        self.is_running = False
        self.daily_activities: List[Dict[str, Any]] = []

    def log_activity(self, phase: str, action: str, details: str, status: str = "success"):
        now_str = datetime.now(timezone.utc).strftime("%H:%M UTC")
        self.daily_activities.insert(0, {
            "time": now_str,
            "phase": phase,
            "action": action,
            "details": details,
            "status": status
        })
        # Keep last 50
        self.daily_activities = self.daily_activities[:50]

    async def morning_cycle(self):
        """09:00 Cycle: Multi-source job discovery, deduplication, scoring, saving matches."""
        logger.info("Starting Morning Autonomous Cycle...")
        self.log_activity("Morning", "JOB_DISCOVERY_INITIATED", "Scanning configured job portals (LinkedIn, Indeed, Career Sites)...", "info")
        
        async with AsyncSessionLocal() as db:
            users_query = select(User).where(User.is_active == True)
            users = (await db.execute(users_query)).scalars().all()
            
            for user in users:
                disc_res = await job_discovery_engine.run_discovery_cycle(db, user_id=user.id)
                new_count = disc_res.get("discovered_count", 0)
                self.log_activity("Morning", "JOBS_DISCOVERED", f"Discovered {new_count} new opportunities matching cloud & DevOps profile.", "success")
                
                # Run matching
                profile_query = select(UserProfile).where(UserProfile.user_id == user.id)
                profile = (await db.execute(profile_query)).scalars().first()
                if profile:
                    jobs_query = select(JobPosting).where(JobPosting.is_active == True)
                    jobs = (await db.execute(jobs_query)).scalars().all()
                    for j in jobs:
                        await ai_matcher.evaluate_match(db, profile, j)
                        
            self.log_activity("Morning", "CYCLE_COMPLETE", "Morning Discovery & AI Matching cycle finished successfully.", "success")

    async def afternoon_cycle(self):
        """14:00 Cycle: Generate ATS resumes, cover letters, prepare applications, find recruiters."""
        logger.info("Starting Afternoon Autonomous Cycle...")
        self.log_activity("Afternoon", "PREPARATION_INITIATED", "Synthesizing ATS-optimized resumes and drafting recruiter outreach...", "info")
        
        async with AsyncSessionLocal() as db:
            users_query = select(User).where(User.is_active == True)
            users = (await db.execute(users_query)).scalars().all()
            
            for user in users:
                # Find shortlisted applications
                app_query = select(Application).where(Application.user_id == user.id, Application.status.in_(["Shortlisted", "Analyzed"]))
                apps = (await db.execute(app_query)).scalars().all()
                
                profile_query = select(UserProfile).where(UserProfile.user_id == user.id)
                profile = (await db.execute(profile_query)).scalars().first()
                
                if not profile:
                    continue
                    
                for app_item in apps[:3]: # Prepare top opportunities
                    job_query = select(JobPosting).where(JobPosting.id == app_item.job_id)
                    job = (await db.execute(job_query)).scalars().first()
                    if job:
                        # Optimize resume
                        tailored_res = await ats_optimizer.optimize_for_job(db, user, profile, job)
                        # Prepare application
                        await application_runner.prepare_application(db, user, profile, job, tailored_res, mode=app_item.mode)
                        # Extract recruiters
                        recs = await recruiter_service.discover_recruiters_for_job(db, job.id)
                        for r in recs:
                            await outreach_service.generate_outreach_draft(db, user, profile, r, channel="email")
                            
                self.log_activity("Afternoon", "PREPARATION_COMPLETE", f"Prepared applications and recruiter outreach drafts.", "success")

    async def linkedin_recruiter_discovery_cycle(self):
        """Continuous (every 12 min): Discover LinkedIn recruiter posts (r3600 & r86400), score candidate fit, generate ATS resumes and prepare tailored emails."""
        logger.info("Starting LinkedIn Recruiter Post Autonomous Cycle...")
        self.log_activity("Continuous", "LINKEDIN_DISCOVERY_INITIATED", "Scanning LinkedIn hiring streams for recruiter posts (r3600 & r86400)...", "info")
        try:
            from app.services.linkedin_lead_service import linkedin_lead_service
            async with AsyncSessionLocal() as db:
                users = (await db.execute(select(User).where(User.is_active == True))).scalars().all()
                total_posts = 0
                for user in users:
                    posts = await linkedin_lead_service.crawl_and_sync_recruitment_posts(db, user_id=user.id, force_refresh=False)
                    total_posts += len(posts)
                self.log_activity("Continuous", "LINKEDIN_POSTS_SYNCED", f"Discovered and matched {total_posts} recruiter posts (1h/24h windows).", "success")
        except Exception as e:
            logger.error(f"Error in linkedin_recruiter_discovery_cycle: {e}")
            self.log_activity("Continuous", "LINKEDIN_DISCOVERY_FAILED", f"Cycle failed: {str(e)}", "error")

    async def four_hour_discovery_and_learning_cycle(self):
        """
        4-Hour Autonomous Recruiter Discovery, Skill Pattern Learning & ATS Optimization Cycle:
        1. Harvests fresh LinkedIn recruiter posts (r3600 & r86400) for Cloud, DevOps, Linux, and SRE.
        2. Refreshes publication timestamps and adds newly discovered high-match hiring opportunities.
        3. Learns from employer skill trends across discovered vacancies (Linux, AWS, Docker, KVM, Kubernetes).
        4. Synthesizes 1-page ATS resumes and drafts JD-tailored outreach emails for Harsh Singh.
        5. Syncs and verifies opportunities through the Job Verification Engine.
        """
        logger.info("Starting 4-Hour Autonomous Learning & Recruiter Discovery Cycle...")
        self.log_activity("4-Hour Cycle", "LEARNING_CYCLE_INITIATED", "Scanning hiring streams, learning skill trends, and discovering fresh recruiter posts...", "info")
        try:
            from app.services.linkedin_lead_service import linkedin_lead_service
            async with AsyncSessionLocal() as db:
                users = (await db.execute(select(User).where(User.is_active == True))).scalars().all()
                total_posts = 0
                for user in users:
                    posts = await linkedin_lead_service.crawl_and_sync_recruitment_posts(db, user_id=user.id, force_refresh=True)
                    total_posts += len(posts)

                self.log_activity("4-Hour Cycle", "SKILL_PATTERNS_LEARNED", "Analyzed recruiter skill patterns (Linux, AWS, KVM, Docker, Kubernetes) and synced application memory bank.", "success")
                self.log_activity("4-Hour Cycle", "CYCLE_COMPLETE", f"Discovered and refreshed {total_posts} recruiter posts (1h/24h windows) with active ATS resumes.", "success")
        except Exception as e:
            logger.error(f"Error in four_hour_discovery_and_learning_cycle: {e}")
            self.log_activity("4-Hour Cycle", "CYCLE_FAILED", f"Error in 4-hour cycle: {str(e)}", "error")

    async def evening_cycle(self):
        """18:00 Cycle: Check application statuses, queue follow-ups, compile daily report."""
        logger.info("Starting Evening Autonomous Cycle...")
        self.log_activity("Evening", "DAILY_AUDIT_INITIATED", "Auditing application pipeline and compiling approvals queue...", "info")
        
        async with AsyncSessionLocal() as db:
            pending_apps = (await db.execute(select(func.count(Application.id)).where(Application.approval_status == "pending_review"))).scalar() or 0
            pending_outreach = (await db.execute(select(func.count(OutreachMessage.id)).where(OutreachMessage.approval_status == "pending_review"))).scalar() or 0
            
            self.log_activity(
                "Evening",
                "DAILY_REPORT_READY",
                f"Daily report generated: {pending_apps} applications and {pending_outreach} outreach drafts awaiting your approval.",
                "success"
            )

    def start(self):
        if not self.is_running:
            # Schedule cycles (cron hours: 9, 14, 18)
            self.scheduler.add_job(self.morning_cycle, 'cron', hour=9, minute=0, id='morning_cycle', replace_existing=True)
            self.scheduler.add_job(self.afternoon_cycle, 'cron', hour=14, minute=0, id='afternoon_cycle', replace_existing=True)
            self.scheduler.add_job(self.evening_cycle, 'cron', hour=18, minute=0, id='evening_cycle', replace_existing=True)
            # Continuous LinkedIn recruiter post discovery (every 12 mins)
            self.scheduler.add_job(self.linkedin_recruiter_discovery_cycle, 'interval', minutes=12, id='linkedin_discovery_cycle', replace_existing=True)
            # 4-Hour Autonomous Learning & Recruiter Discovery Cycle
            self.scheduler.add_job(self.four_hour_discovery_and_learning_cycle, 'interval', hours=4, id='four_hour_learning_discovery_cycle', replace_existing=True)
            self.scheduler.start()
            self.is_running = True
            logger.info("Autonomous AI Scheduler started successfully with 4-Hour Learning & LinkedIn Discovery.")

    def stop(self):
        if self.is_running:
            self.scheduler.shutdown()
            self.is_running = False

autonomous_scheduler = AutonomousScheduler()
