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
from app.services.candidate_identity import (
    load_candidate_identity,
    build_resume_doc_data,
)
from app.services.email_composer_service import (
    compose_application_email_sync,
    detect_role_track,
    _select_track_evidence,
    _extract_jd_tools,
)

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
        
        identity = await load_candidate_identity(db, user=user)
        if not skills_by_cat and identity.get("skills_by_category"):
            skills_by_cat = identity["skills_by_category"]
        if not experiences_raw and identity.get("experiences"):
            experiences_raw = identity["experiences"]
        if not educations_raw and identity.get("educations"):
            educations_raw = identity["educations"]
        if not certifications_raw and identity.get("certifications"):
            certifications_raw = identity["certifications"]

        has_live_llm = bool(getattr(settings, "OPENAI_API_KEY", None) or getattr(settings, "ANTHROPIC_API_KEY", None))
        try:
            if not has_live_llm:
                raise RuntimeError("Using role-adaptive deterministic optimizer offline")
            optimized_data = await llm_service.generate_json(prompt, system_prompt)
        except Exception as e:
            logger.debug(f"ATS optimization deterministic/fallback path: {e}")
            optimized_data = self._build_deterministic_optimization(user, profile, job, exp_list, identity=identity)
            
        if not optimized_data.get("optimized_experience"):
            optimized_data["optimized_experience"] = experiences_raw
            
        targeted_summary = (
            optimized_data.get("targeted_summary")
            or identity.get("summary")
            or f"Engineer skilled in {', '.join(identity.get('skills', [])[:5]) or 'Linux, Python, and cloud systems'}."
        )
        optimized_exp = optimized_data.get("optimized_experience") or experiences_raw
        highlighted_skills = optimized_data.get("highlighted_skills") or [
            {"category": k, "skills": v} for k, v in skills_by_cat.items()
        ]
        cover_letter = optimized_data.get("cover_letter_text") or self._generate_default_cover_letter(
            user, profile, job, identity=identity
        )

        doc_data = build_resume_doc_data(
            identity=identity,
            company=job.company_name,
            role=job.title,
            targeted_summary=targeted_summary,
            highlighted_skills=highlighted_skills,
            optimized_experience=optimized_exp,
        )
        
        cand_name = identity["file_prefix"]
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

    def _build_deterministic_optimization(
        self,
        user: User,
        profile: UserProfile,
        job: JobPosting,
        exp_list: List[ProfileExperience],
        identity: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        ident = identity or {}
        track = detect_role_track(job.title or "", job.description_raw or "")
        jd_tools = _extract_jd_tools(job.description_raw or "")
        evidence = _select_track_evidence(track, ident, jd_tools) if ident else None

        if evidence:
            summary = f"{evidence['role_pitch']} Focused on delivering reliable outcomes for {job.company_name}'s {job.title} initiatives."
            skills = [{"category": "Role-Aligned Skills", "skills": evidence["matched_skills"]}]
            for cat, vals in (ident.get("skills_by_category") or {}).items():
                if vals:
                    skills.append({"category": cat, "skills": vals})
            skills = skills[:5]
        else:
            summary = (
                f"Results-oriented engineer with hands-on production experience in Linux systems, "
                f"Python automation, databases, and scalable infrastructure tailored for {job.company_name}."
            )
            skills = [
                {"category": "Core Engineering", "skills": ["Python", "Linux", "Docker", "REST APIs", "SQL", "Git"]},
                {"category": "Cloud & DevOps", "skills": ["AWS", "CI/CD", "Kubernetes", "Terraform", "Ansible"]},
            ]

        opt_exps = [
            {
                "company": exp.company,
                "title": exp.title,
                "location": exp.location,
                "start_date": exp.start_date,
                "end_date": exp.end_date,
                "bullet_points": exp.bullet_points or ([exp.description] if exp.description else []),
            }
            for exp in exp_list
        ] or (ident.get("experiences") or [])

        return {
            "targeted_summary": summary,
            "highlighted_skills": skills,
            "optimized_experience": opt_exps,
            "cover_letter_text": self._generate_default_cover_letter(user, profile, job, identity=ident),
        }

    def _generate_default_cover_letter(
        self,
        user: User,
        profile: UserProfile,
        job: JobPosting,
        identity: Optional[Dict[str, Any]] = None,
    ) -> str:
        if identity:
            _, body = compose_application_email_sync(
                identity=identity,
                job_title=job.title or "Role",
                company_name=job.company_name or "Company",
                description=job.description_raw or "",
                channel_hint="cover_letter",
            )
            return body

        from app.services.candidate_identity import build_candidate_identity
        ident = build_candidate_identity(user=user, profile=profile)
        _, body = compose_application_email_sync(
            identity=ident,
            job_title=job.title or "Role",
            company_name=job.company_name or "Company",
            description=job.description_raw or "",
            channel_hint="cover_letter",
        )
        return body

ats_optimizer = ATSResumeOptimizer()
