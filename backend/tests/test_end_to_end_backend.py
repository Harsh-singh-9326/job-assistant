import asyncio
import os
import sys
sys.path.insert(0, '/home/ubuntu/autonomous-job-agent/backend')

from app.core.database import AsyncSessionLocal, Base, async_engine
from app.models.user import User
from app.models.profile import UserProfile, ProfileSkill, ProfileExperience
from app.models.job import JobPosting
from app.core.security import hash_password
from app.services.job_discovery import job_discovery_engine
from app.services.ai_matcher import ai_matcher
from app.services.ats_optimizer import ats_optimizer
from app.services.application_runner import application_runner
from app.services.recruiter_service import recruiter_service
from app.services.outreach_service import outreach_service

async def run_pipeline_test():
    print("=== STARTING END-TO-END RECRUITMENT ASSISTANT PIPELINE TEST ===")
    
    # Clean reset tables for test isolation
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    print("1. Database tables cleanly re-initialized.")

    async with AsyncSessionLocal() as db:
        # 2. Create User & Profile
        user = User(
            email="cloud.engineer@devops-agent.local",
            hashed_password=hash_password("DevOpsSecure2026!"),
            full_name="Alex Mercer"
        )
        db.add(user)
        await db.flush()

        profile = UserProfile(
            user_id=user.id,
            headline="Cloud & DevOps Engineer | AWS, Linux, Terraform, Kubernetes",
            summary="Skilled Cloud and Infrastructure Engineer with 3 years hands-on experience in AWS architecture, Linux systems administration, Docker containerization, and automated CI/CD pipelines.",
            phone="+1 (555) 789-0123",
            location="Remote / San Francisco, CA",
            linkedin_url="https://linkedin.com/in/alex-mercer-cloud",
            github_url="https://github.com/alex-mercer-devops",
            target_roles=[
                "AWS Cloud Engineer",
                "DevOps Engineer",
                "Linux System Administrator",
                "Site Reliability Engineer (Junior)"
            ]
        )
        db.add(profile)
        await db.flush()
        
        # Add profile skills
        skills_to_add = [
            ProfileSkill(profile_id=profile.id, name="AWS (EC2, S3, IAM, VPC, CloudWatch)", category="Cloud Computing", years_experience=2.5, proficiency="Advanced"),
            ProfileSkill(profile_id=profile.id, name="Linux Administration (Ubuntu, RHEL)", category="Linux & Infrastructure", years_experience=3.0, proficiency="Advanced"),
            ProfileSkill(profile_id=profile.id, name="Docker", category="DevOps", years_experience=2.0, proficiency="Intermediate"),
            ProfileSkill(profile_id=profile.id, name="Kubernetes", category="DevOps", years_experience=1.5, proficiency="Intermediate"),
            ProfileSkill(profile_id=profile.id, name="CI/CD (GitHub Actions)", category="DevOps", years_experience=2.0, proficiency="Intermediate"),
            ProfileSkill(profile_id=profile.id, name="Terraform", category="DevOps", years_experience=1.5, proficiency="Intermediate"),
            ProfileSkill(profile_id=profile.id, name="Bash", category="Programming", years_experience=3.0, proficiency="Advanced")
        ]
        for s in skills_to_add:
            db.add(s)
            
        # Add profile experience
        exp = ProfileExperience(
            profile_id=profile.id,
            company="Nexus Cloud Services",
            title="Cloud & Systems Engineer",
            location="Remote",
            start_date="2022-01",
            end_date="Present",
            is_current="true",
            description="Administered AWS infrastructure and automated CI/CD releases.",
            bullet_points=[
                "Maintained 99.9% uptime across 30+ AWS EC2 and Linux production servers.",
                "Automated continuous integration and deployment pipelines using GitHub Actions and Docker.",
                "Configured VPC peering, IAM security controls, and CloudWatch metrics monitoring."
            ]
        )
        db.add(exp)
        
        await db.commit()
        await db.refresh(user)
        await db.refresh(profile)
        print(f"2. User & Profile created with verified skills and experience: {user.full_name} ({user.email})")

        # 3. Discover Jobs
        disc_result = await job_discovery_engine.run_discovery_cycle(
            db=db,
            user_id=user.id,
            custom_keywords=profile.target_roles,
            sources=["linkedin", "indeed", "career_pages"]
        )
        print(f"3. Job Discovery cycle complete. Discovered: {disc_result['discovered_count']} jobs.")
        assert disc_result['discovered_count'] > 0, "Should have discovered jobs"

        # 4. AI Matching Engine
        from sqlalchemy import select
        jobs = (await db.execute(select(JobPosting))).scalars().all()
        target_job = jobs[0]
        print(f"4. Testing AI Matching on Job: '{target_job.title}' at '{target_job.company_name}'")
        match = await ai_matcher.evaluate_match(db, profile, target_job)
        print(f"   Match Score: {match.overall_score}/100 [{match.category}]")
        print(f"   Rationale: {match.match_rationale}")
        assert match.overall_score > 0, "Match score must be > 0"

        # 5. ATS Resume & Cover Letter Optimization
        print("5. Generating ATS Resume & Cover Letter...")
        tailored_resume = await ats_optimizer.optimize_for_job(db, user, profile, target_job, match)
        print(f"   Tailored Title: {tailored_resume.title}")
        print(f"   Generated PDF: {tailored_resume.pdf_path} (Exists: {os.path.exists(tailored_resume.pdf_path)})")
        print(f"   Generated DOCX: {tailored_resume.docx_path} (Exists: {os.path.exists(tailored_resume.docx_path)})")
        assert os.path.exists(tailored_resume.pdf_path), "PDF file must exist on disk"
        assert os.path.exists(tailored_resume.docx_path), "DOCX file must exist on disk"

        # 6. Automated Application Preparation
        print("6. Preparing Application (Assisted Apply Mode)...")
        app_record = await application_runner.prepare_application(
            db, user, profile, target_job, tailored_resume, mode="assisted"
        )
        print(f"   Application Status: {app_record.status}")
        print(f"   Approval Status: {app_record.approval_status}")
        print(f"   Questions synthesized: {len(app_record.form_questions_answers)}")
        assert app_record.status == "Ready_For_Approval", "Should be in Ready_For_Approval state for user review"

        # 7. Recruiter Discovery & Outreach Drafting
        print("7. Discovering Recruiters & Drafting Outreach...")
        recruiters = await recruiter_service.discover_recruiters_for_job(db, target_job.id)
        assert len(recruiters) > 0, "Should discover recruiter"
        target_recruiter = recruiters[0]
        print(f"   Found Recruiter: {target_recruiter.full_name} ({target_recruiter.title}) at {target_recruiter.company_name}")

        outreach = await outreach_service.generate_outreach_draft(
            db, user, profile, target_recruiter, channel="email"
        )
        print(f"   Outreach Subject: {outreach.subject}")
        print(f"   Outreach Status: {outreach.status} ({outreach.approval_status})")
        assert outreach.status == "drafted", "Outreach must be in drafted state awaiting review"

        # 8. User Approval & Submission Execution
        print("8. Executing User Approval for Application & Outreach...")
        submit_result = await application_runner.execute_submission(db, app_record, user_approved=True)
        print(f"   Application Submission Result: {submit_result['status']} -> Status: {submit_result['pipeline_stage']}")
        assert submit_result['status'] == "success"

        outreach_result = await outreach_service.send_or_approve_outreach(db, outreach, action="approve")
        print(f"   Outreach Approval Result: {outreach_result['status']}")
        assert outreach_result['status'] == "success"

        print("=== ALL END-TO-END PIPELINE TESTS PASSED SUCCESSFULLY! ===")

if __name__ == "__main__":
    asyncio.run(run_pipeline_test())
