import re
import logging
from typing import Dict, Any, List, Optional
from app.models.profile import UserProfile
from app.models.job import JobPosting

logger = logging.getLogger(__name__)

CLOUD_DEVOPS_KEYWORDS = [
    "aws", "azure", "gcp", "linux", "ubuntu", "rhel", "kvm", "docker", "kubernetes", "k8s",
    "helm", "terraform", "ansible", "jenkins", "github actions", "gitlab ci", "ci/cd",
    "python", "bash", "shell", "prometheus", "grafana", "elk", "datadog", "wireguard", "vpn",
    "networking", "dns", "tcp/ip", "vlan", "rest apis", "mysql", "postgresql", "mongodb",
    "virtualization", "disaster recovery", "backup", "ext4", "ntfs", "ipam", "novnc"
]

class ATSCheckerService:
    """
    Evaluates ATS compliance and keyword alignment between a candidate's genuine profile
    and a specific Job Description (JD).
    Enforces the 85% score threshold rule:
    - If ATS Score >= 85%: Original resume is ATS-ready.
    - If ATS Score < 85%: AI-Tailored ATS Resume must be generated.
    """

    @classmethod
    def evaluate_resume_for_job(
        cls,
        profile: UserProfile,
        job_title: str,
        job_company: str,
        job_description: str,
        required_skills: Optional[List[str]] = None,
        experience_min: Optional[float] = None
    ) -> Dict[str, Any]:
        jd_text = (job_description or "").lower()
        title_lower = (job_title or "").lower()

        # 1. Extract candidate genuine skills & tokens
        candidate_skills = set()
        if hasattr(profile, "skills") and profile.skills:
            for s in profile.skills:
                candidate_skills.add(s.name.lower().strip())
        
        # Also include skills from projects and summary
        summary_text = (profile.summary or "") + " " + (profile.headline or "")
        for proj in (profile.projects or []):
            if isinstance(proj, dict):
                for t in proj.get("technologies") or []:
                    candidate_skills.add(str(t).lower().strip())
                summary_text += " " + (proj.get("name") or "") + " " + " ".join(proj.get("highlights") or [])

        # 2. Extract JD required keywords
        jd_keywords = set()
        if required_skills:
            for s in required_skills:
                jd_keywords.add(s.lower().strip())

        for kw in CLOUD_DEVOPS_KEYWORDS:
            if re.search(r'\b' + re.escape(kw) + r'\b', jd_text) or re.search(r'\b' + re.escape(kw) + r'\b', title_lower):
                jd_keywords.add(kw)

        if not jd_keywords:
            jd_keywords = {"linux", "aws", "docker", "python", "ci/cd"}

        # 3. Calculate keyword match
        matched_keywords = []
        missing_keywords = []

        for kw in jd_keywords:
            # Check if kw is in candidate skills or resume text
            matched = False
            for cs in candidate_skills:
                if kw in cs or cs in kw:
                    matched = True
                    break
            if not matched and re.search(r'\b' + re.escape(kw) + r'\b', summary_text.lower()):
                matched = True

            if matched:
                matched_keywords.append(kw.upper())
            else:
                missing_keywords.append(kw.upper())

        total_kw = len(jd_keywords)
        skill_score = (len(matched_keywords) / total_kw * 100) if total_kw > 0 else 80.0

        # 4. Experience alignment score (0 - 2 years target)
        exp_score = 90.0
        # Check for senior disqualifiers
        if any(w in title_lower or w in jd_text[:200] for w in ["senior", "lead", "principal", "staff", "architect", "director", "manager"]):
            exp_score = 65.0
        elif any(w in jd_text for w in ["5+ years", "6+ years", "7+ years", "8+ years"]):
            exp_score = 70.0
        elif any(w in title_lower or w in jd_text for w in ["junior", "fresher", "entry", "0-2 years", "1 year", "1-2 years", "associate"]):
            exp_score = 100.0

        # 5. Domain alignment (Virtualization, Automation, Linux administration)
        domain_score = 80.0
        domain_matches = 0
        if "linux" in jd_text or "linux" in title_lower:
            domain_matches += 1
        if any(w in jd_text for w in ["kvm", "virtualization", "vmware", "hypervisor"]):
            domain_matches += 1
        if any(w in jd_text for w in ["cloud", "aws", "azure"]):
            domain_matches += 1
        if any(w in jd_text for w in ["automation", "scripting", "python", "bash"]):
            domain_matches += 1
        if any(w in jd_text for w in ["docker", "container", "kubernetes", "k8s"]):
            domain_matches += 1

        domain_score = min(100.0, 70.0 + (domain_matches * 6.0))

        # 6. Education & Certifications
        edu_cert_score = 90.0  # Harsh Singh has M.Sc. CS, B.Sc. CS, and 4 industry certs

        # Composite score
        raw_score = (skill_score * 0.40) + (exp_score * 0.30) + (domain_score * 0.20) + (edu_cert_score * 0.10)
        ats_score = int(round(max(40.0, min(98.0, raw_score))))

        needs_tailoring = ats_score < 85

        if needs_tailoring:
            recommendation = (
                f"Your manual resume scored {ats_score}% (below 85% threshold). "
                f"Missing keywords: {', '.join(missing_keywords[:5]) if missing_keywords else 'Role-specific phrasing'}. "
                f"AI-Tailored ATS Resume recommended and will be generated for optimal interview callbacks."
            )
        else:
            recommendation = (
                f"Your manual resume scored {ats_score}% (ATS strong match >= 85%). "
                f"Excellent alignment for {job_title} at {job_company}. Original resume is ATS-ready."
            )

        return {
            "ats_score": ats_score,
            "threshold": 85,
            "needs_tailoring": needs_tailoring,
            "matched_keywords": sorted(list(set(matched_keywords))),
            "missing_keywords": sorted(list(set(missing_keywords))),
            "skill_match_pct": int(round(skill_score)),
            "experience_match_pct": int(round(exp_score)),
            "domain_match_pct": int(round(domain_score)),
            "recommendation": recommendation,
            "recommended_resume_type": "tailored" if needs_tailoring else "original"
        }

ats_checker_service = ATSCheckerService()
