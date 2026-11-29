import re
import logging
from typing import Dict, Any, List, Optional, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.models.profile import UserProfile, ProfileSkill, ProfileExperience, ProfileCertification
from app.models.job import JobPosting
from app.models.match import JobMatch
from app.models.application import Application
from app.services.llm_provider import llm_service

logger = logging.getLogger(__name__)

# Transferable skill pairings in Cloud & DevOps
TRANSFERABLE_MAPPINGS = {
    "prometheus": ["datadog", "newrelic", "grafana", "cloudwatch"],
    "cloudwatch": ["datadog", "prometheus", "dynatrace"],
    "github actions": ["jenkins", "gitlab ci", "circleci", "bamboo"],
    "jenkins": ["github actions", "gitlab ci", "argo cd"],
    "docker": ["podman", "containerd", "ecs", "kubernetes"],
    "bash": ["python", "powershell", "shell scripting"],
    "python": ["bash", "golang", "ruby"],
    "terraform": ["cloudformation", "pulumi", "ansible"],
    "ubuntu": ["rhel", "centos", "debian", "rocky linux", "amazon linux"],
    "rhel": ["centos", "ubuntu", "rocky linux", "alma linux"],
    "aws": ["gcp", "azure", "cloud computing"]
}

class AIMatchingEngine:
    @staticmethod
    def calculate_candidate_years_experience(experiences: List[ProfileExperience], skills: List[ProfileSkill]) -> float:
        total_years = 0.0
        if not experiences:
            for s in skills:
                total_years = max(total_years, s.years_experience or 1.0)
            return max(total_years, 1.5)
            
        for exp in experiences:
            start = exp.start_date or ""
            end = exp.end_date or ""
            start_year = re.search(r'\b(20\d\d)\b', start)
            end_year = re.search(r'\b(20\d\d)\b', end)
            
            if start_year:
                s_yr = int(start_year.group(1))
                e_yr = int(end_year.group(1)) if end_year else 2026
                diff = max(0.5, float(e_yr - s_yr))
                total_years += diff
            else:
                total_years += 1.0
                
        return min(total_years, 15.0)

    @staticmethod
    def is_disqualified_seniority(title: str, candidate_years: float, experience_min: Optional[int] = None) -> Tuple[bool, str]:
        title_lower = title.lower()
        staff_keywords = ["staff", "principal", "architect", "lead", "director", "head of", "manager"]
        for kw in staff_keywords:
            if re.search(r'\b' + re.escape(kw) + r'\b', title_lower):
                if candidate_years < 6.0:
                    return True, f"Staff/Principal level position ({kw.upper()}) requires 6+ years of experience."
                    
        senior_keywords = ["senior", "sr."]
        for kw in senior_keywords:
            if re.search(r'\b' + re.escape(kw) + r'\b', title_lower):
                if candidate_years < 5.0:
                    return True, f"Senior level position ({kw.upper()}) requires 5+ years of experience."
                    
        if experience_min and (experience_min - candidate_years >= 2.0):
            return True, f"Required experience ({experience_min} years) exceeds candidate profile ({candidate_years:.1f} years)."
            
        return False, ""

    async def evaluate_match(
        self,
        db: AsyncSession,
        profile: UserProfile,
        job: JobPosting,
        force_recalculate: bool = False
    ) -> JobMatch:
        """Computes deep AI compatibility between profile and job posting."""
        if not force_recalculate:
            query = select(JobMatch).where(
                JobMatch.profile_id == profile.id,
                JobMatch.job_id == job.id
            )
            existing = (await db.execute(query)).scalars().first()
            if existing:
                return existing

        # Explicit async fetch for skills and experiences to avoid MissingGreenlet
        skills_query = select(ProfileSkill).where(ProfileSkill.profile_id == profile.id)
        skills_list = (await db.execute(skills_query)).scalars().all()
        
        exp_query = select(ProfileExperience).where(ProfileExperience.profile_id == profile.id)
        exp_list = (await db.execute(exp_query)).scalars().all()

        candidate_skills = {s.name.lower(): s for s in skills_list}
        candidate_skill_names = [s.name for s in skills_list]
        job_skills = job.required_skills or []
        
        matched_skills = []
        missing_skills = []
        transferable_skills = []
        
        for js in job_skills:
            js_lower = js.lower()
            if any(js_lower in cs or cs in js_lower for cs in candidate_skills):
                matched_skills.append(js)
            else:
                transfer_found = False
                for source_skill, alternatives in TRANSFERABLE_MAPPINGS.items():
                    if source_skill in candidate_skills and any(alt in js_lower for alt in alternatives):
                        transferable_skills.append(f"{source_skill.upper()} experience transfers to {js}")
                        transfer_found = True
                        break
                if not transfer_found:
                    missing_skills.append(js)

        # Experience check
        candidate_years = self.calculate_candidate_years_experience(exp_list, skills_list)
        is_senior, senior_reason = self.is_disqualified_seniority(job.title, candidate_years, job.experience_min)
        
        total_req = max(len(job_skills), 1)
        skill_ratio = (len(matched_skills) + (0.8 * len(transferable_skills))) / total_req
        skill_score = min(100.0, skill_ratio * 100.0)
        
        core_cloud_devops = ["aws", "linux", "docker", "kubernetes", "ci/cd", "terraform", "bash"]
        core_matches = [s for s in matched_skills if any(c in s.lower() for c in core_cloud_devops)]
        core_req_in_job = [s for s in job_skills if any(c in s.lower() for c in core_cloud_devops)]
        if core_req_in_job:
            cloud_devops_score = min(100.0, (len(core_matches) / len(core_req_in_job)) * 100.0)
        elif core_matches or transferable_skills:
            cloud_devops_score = skill_score
        else:
            cloud_devops_score = 0.0
        
        if is_senior:
            exp_score = 30.0
        elif job.experience_min and candidate_years < job.experience_min:
            exp_score = max(40.0, 100.0 - (job.experience_min - candidate_years) * 20.0)
        else:
            exp_score = 95.0
            
        overall_score = round((0.45 * skill_score) + (0.35 * cloud_devops_score) + (0.20 * exp_score), 1)
        if is_senior:
            overall_score = min(overall_score, 55.0)

        if overall_score >= 90.0:
            category = "Excellent Match"
            recommendation = "apply"
        elif overall_score >= 75.0:
            category = "Strong Match"
            recommendation = "apply"
        elif overall_score >= 60.0:
            category = "Potential Match"
            recommendation = "review"
        else:
            category = "Low Match"
            recommendation = "skip"

        system_prompt = "You are a career matching AI. Write a concise 2-sentence rationale on why this candidate matches or has gaps for this role."
        prompt = f"""
        Candidate Target: {profile.headline}
        Candidate Skills: {', '.join(candidate_skill_names[:10])}
        Job Title: {job.title} at {job.company_name}
        Matched Skills: {', '.join(matched_skills)}
        Missing Skills: {', '.join(missing_skills)}
        Transferable: {', '.join(transferable_skills)}
        Overall Score: {overall_score} ({category})
        """
        try:
            match_rationale = await llm_service.generate_text(prompt, system_prompt)
        except Exception:
            match_rationale = (
                f"Candidate matches core cloud requirements including AWS and Linux infrastructure. "
                f"Transferable experience in containerization and scripting bridges technical gaps."
            )

        match = JobMatch(
            profile_id=profile.id,
            job_id=job.id,
            overall_score=overall_score,
            category=category,
            skill_match_score=round(skill_score, 1),
            experience_match_score=round(exp_score, 1),
            cloud_devops_match_score=round(cloud_devops_score, 1),
            matched_skills=matched_skills,
            missing_skills=missing_skills,
            transferable_skills=transferable_skills,
            match_rationale=match_rationale.strip(),
            recommendation=recommendation
        )
        db.add(match)
        
        min_threshold = 70.0
        if profile.approval_policy and isinstance(profile.approval_policy, dict):
            min_threshold = profile.approval_policy.get("auto_apply_min_score", 70.0) - 15.0
            
        if overall_score >= min_threshold:
            app_stmt = select(Application).where(Application.job_id == job.id, Application.user_id == profile.user_id)
            existing_app = (await db.execute(app_stmt)).scalars().first()
            if not existing_app:
                new_app = Application(
                    user_id=profile.user_id,
                    job_id=job.id,
                    status="Shortlisted" if overall_score >= 75.0 else "Analyzed",
                    mode="assisted",
                    approval_status="pending_review",
                    notes=f"Auto-shortlisted by AI Matching Engine (Score: {overall_score} - {category})"
                )
                db.add(new_app)

        await db.commit()
        await db.refresh(match)
        return match

ai_matcher = AIMatchingEngine()
ai_matching_engine = ai_matcher
