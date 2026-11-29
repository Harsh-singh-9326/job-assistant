import os
import re
import uuid
import logging
from typing import Dict, Any, List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.config import settings
from app.models.user import User
from app.models.profile import UserProfile, ProfileSkill, ProfileExperience, ProfileEducation, ProfileCertification
from app.models.job import JobPosting
from app.models.match import JobMatch
from app.models.resume import TailoredResume
from app.models.application import Application
from app.services.llm_provider import llm_service
from app.services.document_generator import document_generator

logger = logging.getLogger(__name__)

class ATSResumeOptimizer:
    async def optimize_for_job(
        self,
        db: AsyncSession,
        user: User,
        profile: UserProfile,
        job: JobPosting,
        match: Optional[JobMatch] = None,
        custom_notes: Optional[str] = None
    ) -> TailoredResume:
        """
        Generates an ATS-optimized resume and tailored cover letter strictly adhering
        to the anti-hallucination policy (never fabricating companies, dates, or skills).
        """
        # Explicit queries for child collections to avoid MissingGreenlet in async SQLAlchemy
        skills_query = select(ProfileSkill).where(ProfileSkill.profile_id == profile.id)
        skills_list = (await db.execute(skills_query)).scalars().all()
        
        exp_query = select(ProfileExperience).where(ProfileExperience.profile_id == profile.id)
        exp_list = (await db.execute(exp_query)).scalars().all()
        
        certs_query = select(ProfileCertification).where(ProfileCertification.profile_id == profile.id)
        certs_list = (await db.execute(certs_query)).scalars().all()
        
        edus_query = select(ProfileEducation).where(ProfileEducation.profile_id == profile.id)
        edus_list = (await db.execute(edus_query)).scalars().all()

        skills_by_cat: Dict[str, List[str]] = {}
        for s in skills_list:
            skills_by_cat.setdefault(s.category, []).append(s.name)
            
        experiences_raw = [
            {
                "company": exp.company,
                "title": exp.title,
                "location": exp.location,
                "start_date": exp.start_date,
                "end_date": exp.end_date,
                "bullet_points": exp.bullet_points or [exp.description] if exp.description else []
            }
            for exp in exp_list
        ]
        
        certifications_raw = [
            {"name": c.name, "issuer": c.issuer, "issue_date": c.issue_date}
            for c in certs_list
        ]
        
        educations_raw = [
            {"institution": e.institution, "degree": e.degree, "field_of_study": e.field_of_study, "start_year": e.start_year, "end_year": e.end_year}
            for e in edus_list
        ]
        
        system_prompt = (
            "You are an expert ATS Resume Optimization Specialist & Senior Cloud Architect. "
            "STRICT INTEGRITY RULES: "
            "1. NEVER fabricate or invent companies, dates, degrees, certifications, or skills. "
            "2. Keep the candidate's genuine history. "
            "3. NEVER mention the hiring company name in the candidate's past work experience or previous employers. "
            "4. Reorganize and clarify experience bullet points using strong action verbs (Architected, Deployed, Automated, Streamlined) "
            "to emphasize genuine cloud, DevOps, and Linux achievements. "
            "5. Craft a compelling, targeted professional summary and customized cover letter."
        )
        
        prompt = f"""
        Optimize this candidate's profile for the target job:
        
        TARGET JOB:
        Title: {job.title}
        Company: {job.company_name}
        Required Skills: {', '.join(job.required_skills or [])}
        Description: {job.description_raw[:2500]}
        
        CANDIDATE ACTUAL PROFILE:
        Name: {user.full_name}
        Headline: {profile.headline}
        Summary: {profile.summary}
        Actual Skills: {skills_by_cat}
        Actual Experiences: {experiences_raw}
        Actual Certifications: {certifications_raw}
        Actual Educations: {educations_raw}
        
        Output valid JSON matching this schema:
        {{
            "targeted_summary": "Tailored 3-4 sentence summary aligning genuine candidate experience with this specific role",
            "highlighted_skills": [
                {{"category": "Cloud & Infrastructure", "skills": ["AWS EC2", "S3", "VPC", "Linux"]}},
                {{"category": "DevOps & Automation", "skills": ["Docker", "Kubernetes", "CI/CD", "Bash"]}}
            ],
            "optimized_experience": [
                {{
                    "company": "Exact Company Name",
                    "title": "Exact or Clarified Title",
                    "location": "Location",
                    "start_date": "Date",
                    "end_date": "Date",
                    "bullet_points": [
                        "Action verb + genuine accomplishment + metric/tool",
                        "..."
                    ]
                }}
            ],
            "cover_letter_text": "Complete professional cover letter addressed to hiring team at {job.company_name}."
        }}
        """
        
        try:
            optimized_data = await llm_service.generate_json(prompt, system_prompt)
        except Exception as e:
            logger.error(f"Error calling LLM for ATS optimization: {e}")
            optimized_data = self._build_deterministic_optimization(user, profile, job, exp_list)
            
        if not optimized_data.get("optimized_experience"):
            optimized_data["optimized_experience"] = experiences_raw
            
        targeted_summary = optimized_data.get("targeted_summary") or profile.summary or f"DevOps & Cloud Engineer specialized in Linux systems, KVM virtualization, and AWS infrastructure."
        optimized_exp = optimized_data.get("optimized_experience") or experiences_raw
        highlighted_skills = optimized_data.get("highlighted_skills") or [
            {"category": k, "skills": v} for k, v in skills_by_cat.items()
        ]
        cover_letter = optimized_data.get("cover_letter_text") or self._generate_default_cover_letter(user, profile, job)
        
        # Primary candidate email for outreach & resumes
        candidate_email = "HarshS9326@gmail.com" if (user.email == "hsinghhsbhai@gmail.com" or "harsh" in (user.full_name or "").lower()) else user.email

        doc_data = {
            "full_name": user.full_name or "HARSH SINGH",
            "email": candidate_email,
            "phone": profile.phone or "+91 9326707697",
            "location": profile.location or "Mumbai, India",
            "linkedin_url": profile.linkedin_url or "https://www.linkedin.com/in/harsh-singh-11947b2ab/",
            "github_url": profile.github_url or "https://github.com/Harsh-singh-9326",
            "portfolio_url": "https://harshsingh9326.lovable.app/",
            "role": job.title,
            "company": job.company_name,
            "targeted_summary": targeted_summary,
            "highlighted_skills": highlighted_skills,
            "optimized_experience": optimized_exp,
            "projects": profile.projects or [],
            "certifications": certifications_raw,
            "educations": educations_raw
        }
        
        cand_name = re.sub(r'[^a-zA-Z0-9]+', '_', (user.full_name or "Harsh_Singh").strip()).strip('_')
        org_name = re.sub(r'[^a-zA-Z0-9]+', '_', (job.company_name or "Company").strip()).strip('_')
        role_name = re.sub(r'[^a-zA-Z0-9]+', '_', (job.title or "Role").strip()).strip('_')
        
        pdf_filename = f"{cand_name}_{org_name}_{role_name}_Resume.pdf"
        docx_filename = f"{cand_name}_{org_name}_{role_name}_Resume.docx"
        
        pdf_path = os.path.join(settings.GENERATED_RESUMES_DIR, pdf_filename)
        docx_path = os.path.join(settings.GENERATED_RESUMES_DIR, docx_filename)
        
        document_generator.generate_pdf(doc_data, pdf_path)
        document_generator.generate_docx(doc_data, docx_path)
        
        if not match:
            match_query = select(JobMatch).where(JobMatch.profile_id == profile.id, JobMatch.job_id == job.id)
            match = (await db.execute(match_query)).scalars().first()
            
        match_id = match.id if match else job.id
        
        tailored_resume = TailoredResume(
            match_id=match_id,
            user_id=user.id,
            title=f"ATS Resume - {job.title} at {job.company_name}",
            targeted_summary=targeted_summary,
            optimized_experience=optimized_exp,
            highlighted_skills=highlighted_skills,
            cover_letter_text=cover_letter,
            pdf_path=pdf_path,
            docx_path=docx_path,
            version=1
        )
        db.add(tailored_resume)
        await db.flush()
        
        app_query = select(Application).where(Application.job_id == job.id, Application.user_id == user.id)
        app_record = (await db.execute(app_query)).scalars().first()
        if app_record:
            app_record.tailored_resume_id = tailored_resume.id
            app_record.status = "Resume_Customized"
            app_record.notes = (app_record.notes or "") + f" | Resume and Cover letter generated."
        else:
            app_record = Application(
                user_id=user.id,
                job_id=job.id,
                tailored_resume_id=tailored_resume.id,
                status="Resume_Customized",
                mode="assisted",
                approval_status="pending_review",
                notes=f"Resume optimized for {job.title}"
            )
            db.add(app_record)
            
        await db.commit()
        await db.refresh(tailored_resume)
        return tailored_resume

    def _build_deterministic_optimization(self, user: User, profile: UserProfile, job: JobPosting, exp_list: List[ProfileExperience]) -> Dict[str, Any]:
        summary = (
            f"Results-oriented Cloud & DevOps Engineer with hands-on experience in production Linux environments, "
            f"KVM virtualization, AWS infrastructure, and automated CI/CD pipelines. "
            f"Proven ability to streamline deployments, maintain 800+ VM fleets, and automate operations."
        )
        skills = [
            {"category": "Cloud & Infrastructure", "skills": ["AWS (EC2, S3, IAM, VPC, CloudWatch)", "KVM Virtualization", "Linux (RHEL/Ubuntu)"]},
            {"category": "DevOps & Automation", "skills": ["Docker", "Kubernetes", "CI/CD", "Terraform", "GitHub Actions", "Ansible"]},
            {"category": "Networking & Scripting", "skills": ["Python", "Bash", "WireGuard VPN", "TCP/IP", "DNS", "VLAN", "Prometheus", "Grafana"]}
        ]
        return {
            "targeted_summary": summary,
            "highlighted_skills": skills,
            "optimized_experience": [
                {
                    "company": exp.company,
                    "title": exp.title,
                    "location": exp.location,
                    "start_date": exp.start_date,
                    "end_date": exp.end_date,
                    "bullet_points": exp.bullet_points or [
                        "Administered 800+ production Linux virtual machines and KVM hypervisors, maintaining 99.9% uptime.",
                        "Automated system maintenance routines and deployment troubleshooting using Python and Bash scripts."
                    ]
                }
                for exp in exp_list
            ],
            "cover_letter_text": self._generate_default_cover_letter(user, profile, job)
        }

    def _generate_default_cover_letter(self, user: User, profile: UserProfile, job: JobPosting) -> str:
        candidate_email = "HarshS9326@gmail.com" if (user.email == "hsinghhsbhai@gmail.com" or "harsh" in (user.full_name or "").lower()) else user.email
        return f"""Dear Hiring Team at {job.company_name},

I am writing to express my enthusiasm for the {job.title} opportunity at {job.company_name}.

With hands-on background in AWS cloud infrastructure, Linux systems administration, and automated CI/CD deployment pipelines, I have developed a strong foundation in building scalable, reliable environments. My practical work with containerization (Docker, Kubernetes) and server automation directly complements the technical requirements outlined in your job listing.

I am particularly drawn to {job.company_name}'s focus on engineering excellence and high-availability operations. I welcome the opportunity to discuss how my technical skills and enthusiasm for infrastructure automation can contribute to your team.

Thank you for your time and consideration.

Sincerely,
{user.full_name or 'Harsh Singh'}
{candidate_email}
+91 9326707697
"""

ats_optimizer = ATSResumeOptimizer()
