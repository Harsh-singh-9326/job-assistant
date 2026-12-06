import re
import hashlib
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime, timezone

# Common Cloud, DevOps, Linux, and Infrastructure skills catalog
KNOWN_TECH_SKILLS = [
    "AWS", "Amazon Web Services", "EC2", "S3", "VPC", "IAM", "CloudWatch", "CloudFormation",
    "Lambda", "EKS", "ECS", "Route53", "RDS", "DynamoDB", "Azure", "GCP", "Google Cloud",
    "Linux", "Ubuntu", "CentOS", "RHEL", "Red Hat", "Debian", "Bash", "Shell Scripting",
    "DevOps", "Docker", "Kubernetes", "K8s", "Terraform", "Ansible", "CI/CD", "GitHub Actions",
    "GitLab CI", "Jenkins", "ArgoCD", "Helm", "Prometheus", "Grafana", "Datadog", "ELK",
    "Python", "Golang", "Git", "Networking", "TCP/IP", "DNS", "VPN", "Nginx", "Apache",
    "Load Balancer", "ALB", "Security Groups", "OpenShift", "Puppet", "Chef"
]

class JobNormalizer:
    @staticmethod
    def generate_fingerprint(title: str, company: str, location: Optional[str] = None) -> str:
        """Generates a unique SHA-256 hash to prevent duplicate listings."""
        clean_title = re.sub(r'[^a-zA-Z0-9]', '', title.lower())
        clean_company = re.sub(r'[^a-zA-Z0-9]', '', company.lower())
        clean_loc = re.sub(r'[^a-zA-Z0-9]', '', (location or 'remote').lower())
        raw = f"{clean_title}|{clean_company}|{clean_loc}"
        return hashlib.sha256(raw.encode('utf-8')).hexdigest()

    @staticmethod
    def extract_skills_from_text(text: str) -> List[str]:
        found_skills = set()
        text_lower = text.lower()
        for skill in KNOWN_TECH_SKILLS:
            # Word boundary regex check
            pattern = r'\b' + re.escape(skill.lower()) + r'\b'
            if re.search(pattern, text_lower):
                found_skills.add(skill)
        return sorted(list(found_skills))

    @staticmethod
    def detect_work_type(title: str, location: str, description: str) -> str:
        combined = f"{title} {location} {description}".lower()
        if "remote" in combined or "work from home" in combined or "wfh" in combined:
            return "remote"
        elif "hybrid" in combined or "flexible" in combined:
            return "hybrid"
        elif "on-site" in combined or "onsite" in combined or "in-office" in combined:
            return "on-site"
        return "remote" if "remote" in location.lower() else "on-site"

    @staticmethod
    def extract_experience_range(text: str) -> Tuple[int, Optional[int]]:
        """Extracts experience requirements e.g. '2-5 years', 'at least 3 years'."""
        patterns = [
            r'(\d+)\s*(?:-|to)\s*(\d+)\+?\s*years?',
            r'(\d+)\+\s*years?',
            r'minimum\s*(\d+)\s*years?',
            r'at\s*least\s*(\d+)\s*years?'
        ]
        for pat in patterns:
            match = re.search(pat, text, re.IGNORECASE)
            if match:
                groups = match.groups()
                if len(groups) == 2 and groups[1]:
                    return int(groups[0]), int(groups[1])
                elif len(groups) >= 1:
                    return int(groups[0]), None
        return 0, None

    @staticmethod
    def extract_recruiter_details(text: str) -> Dict[str, Optional[str]]:
        """Extract publicly listed recruiter names, emails, and LinkedIn links in JD."""
        email_pattern = r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+'
        linkedin_pattern = r'https?:\/\/(?:www\.)?linkedin\.com\/in\/[a-zA-Z0-9_-]+'
        
        emails = re.findall(email_pattern, text)
        linkedins = re.findall(linkedin_pattern, text)
        
        name = None
        # Check for recruiter announcement patterns: "Contact [Name]", "Hiring Manager: [Name]"
        recruiter_match = re.search(r'(?:recruiter|hiring manager|contact|reach out to)\s*:\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)', text, re.IGNORECASE)
        if recruiter_match:
            name = recruiter_match.group(1)
            
        return {
            "recruiter_name": name,
            "recruiter_email": emails[0] if emails else None,
            "recruiter_linkedin": linkedins[0] if linkedins else None
        }

    @classmethod
    def normalize_job_dict(cls, raw: Dict[str, Any], source: str) -> Dict[str, Any]:
        title = raw.get("title") or raw.get("job_title") or "Open Role"
        company = raw.get("company") or raw.get("company_name") or "Leading Tech Organization"
        location = raw.get("location") or raw.get("job_location") or "Remote"
        description = raw.get("description") or raw.get("job_description") or raw.get("text") or ""
        url = raw.get("url") or raw.get("application_url") or raw.get("link") or ""
        
        skills = raw.get("required_skills") or cls.extract_skills_from_text(f"{title} {description}")
        work_type = raw.get("work_type") or cls.detect_work_type(title, location, description)
        exp_min, exp_max = cls.extract_experience_range(description)
        
        recruiter_info = cls.extract_recruiter_details(description)
        if raw.get("recruiter_name"):
            recruiter_info["recruiter_name"] = raw.get("recruiter_name")
        if raw.get("recruiter_email"):
            recruiter_info["recruiter_email"] = raw.get("recruiter_email")
        if raw.get("recruiter_linkedin"):
            recruiter_info["recruiter_linkedin"] = raw.get("recruiter_linkedin")
            
        fingerprint = cls.generate_fingerprint(title, company, location)
        
        # Ensure raw metadata is JSON-serializable
        safe_raw = {}
        for k, v in raw.items():
            if hasattr(v, "isoformat"):
                safe_raw[k] = v.isoformat()
            elif isinstance(v, (str, int, float, bool, list, dict)) or v is None:
                safe_raw[k] = v
            else:
                safe_raw[k] = str(v)

        # Preserve real upstream posted timestamp when available
        raw_posted = (
            raw.get("posted_at")
            or raw.get("posted_date")
            or raw.get("job_posted_at_datetime_utc")
            or raw.get("job_posted_at_timestamp")
        )
        parsed_posted_at: Optional[datetime] = None
        if isinstance(raw_posted, datetime):
            parsed_posted_at = raw_posted if raw_posted.tzinfo else raw_posted.replace(tzinfo=timezone.utc)
        elif isinstance(raw_posted, (int, float)) and raw_posted > 0:
            try:
                parsed_posted_at = datetime.fromtimestamp(float(raw_posted), tz=timezone.utc)
            except Exception:
                parsed_posted_at = None
        elif isinstance(raw_posted, str) and raw_posted.strip():
            try:
                dt = datetime.fromisoformat(raw_posted.strip().replace("Z", "+00:00"))
                parsed_posted_at = dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
            except Exception:
                parsed_posted_at = None

        return {
            "source": source.lower(),
            "external_job_id": str(raw.get("id") or raw.get("job_id") or fingerprint[:16]),
            "title": title.strip(),
            "company_name": company.strip(),
            "normalized_company": company.strip().lower(),
            "location": location.strip(),
            "work_type": work_type,
            "description_raw": description.strip(),
            "description_cleaned": re.sub(r'\s+', ' ', description).strip()[:10000],
            "required_skills": skills,
            "experience_min": exp_min,
            "experience_max": exp_max,
            "salary_min": raw.get("salary_min"),
            "salary_max": raw.get("salary_max"),
            "salary_currency": raw.get("salary_currency", "USD"),
            "application_url": url.strip(),
            "posted_at": parsed_posted_at,
            "posted_at_label": raw.get("posted_at_label") or raw.get("job_posted_at"),
            "posted_date": parsed_posted_at or datetime.now(timezone.utc),
            "recruiter_name": recruiter_info.get("recruiter_name"),
            "recruiter_email": recruiter_info.get("recruiter_email"),
            "recruiter_linkedin": recruiter_info.get("recruiter_linkedin"),
            "fingerprint": fingerprint,
            "raw_metadata": safe_raw
        }

job_normalizer = JobNormalizer()
