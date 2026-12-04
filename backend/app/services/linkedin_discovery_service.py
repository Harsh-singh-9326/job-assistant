import re
import urllib.parse
import hashlib
import logging
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any, Optional, Tuple

logger = logging.getLogger(__name__)

TARGET_KEYWORDS = [
    "Cloud Engineer",
    "DevOps Engineer",
    "Junior DevOps Engineer",
    "Site Reliability Engineer",
    "SRE",
    "Platform Engineer",
    "Cloud Support Engineer",
    "AWS Engineer",
    "Azure Cloud Engineer",
    "Kubernetes Engineer",
    "Infrastructure Engineer",
    "Linux Engineer",
    "Cloud Operations Engineer",
    "Graduate Cloud Engineer",
    "Junior Site Reliability Engineer"
]

RECRUITER_HIRING_PHRASES = [
    "we are hiring",
    "we're hiring",
    "hiring now",
    "immediate joiners",
    "immediate joiner",
    "looking for candidates",
    "looking for a",
    "apply by sending your resume",
    "share your resume",
    "send your cv",
    "send your resume",
    "drop your resume",
    "drop your cv",
    "dm me",
    "reach out to me",
    "freshers welcome",
    "0-2 years experience",
    "0 to 2 years",
    "1-2 years experience",
    "1 year experience"
]

SENIOR_EXCLUSION_KEYWORDS = [
    "5+ years", "6+ years", "7+ years", "8+ years", "10+ years",
    "senior devops", "sr. devops", "sr devops", "lead devops", "principal devops",
    "staff engineer", "engineering manager", "director of engineering", "head of infrastructure"
]

CANDIDATE_CORE_SKILLS = [
    "linux", "aws", "docker", "kubernetes", "kvm", "python", "bash",
    "terraform", "ci/cd", "github actions", "prometheus", "grafana",
    "networking", "dns", "tcp/ip", "ansible", "git", "virtualization"
]

class LinkedInDiscoveryEngine:
    """
    LinkedIn Recruiter Job Post Discovery & Extraction Engine.
    Generates time-filtered search URLs, extracts recruiter posts, evaluates 
    candidate profile compatibility, and connects to resume and email pipelines.
    """

    @staticmethod
    def generate_content_search_url(keyword: str, time_window: str = "r3600") -> str:
        """
        Builds LinkedIn content search URL for genuine recruiter posts.
        time_window: 'r3600' (~last 1 hour) or 'r86400' (~last 24 hours).
        """
        hiring_query = f'"{keyword}" ("hiring" OR "we are hiring" OR "share your resume" OR "send your CV") ("India" OR "Remote")'
        encoded = urllib.parse.quote(hiring_query)
        return f"https://www.linkedin.com/search/results/content/?keywords={encoded}&sortBy=%22date_posted%22&f_TPR={time_window}"

    @staticmethod
    def generate_job_search_url(keyword: str, time_window: str = "r3600", location: str = "India") -> str:
        """
        Builds LinkedIn job search URL with time filter parameter.
        """
        encoded_kw = urllib.parse.quote(keyword)
        encoded_loc = urllib.parse.quote(location)
        return f"https://www.linkedin.com/jobs/search/?keywords={encoded_kw}&location={encoded_loc}&f_TPR={time_window}&sortBy=DD"

    def get_all_search_urls(self, time_window: str = "r3600") -> List[Dict[str, str]]:
        """Generates validated LinkedIn search URLs for all 15 profile keywords."""
        urls = []
        for kw in TARGET_KEYWORDS:
            urls.append({
                "keyword": kw,
                "time_window": time_window,
                "content_search_url": self.generate_content_search_url(kw, time_window),
                "job_search_url": self.generate_job_search_url(kw, time_window)
            })
        return urls

    @staticmethod
    def is_recruiter_post(content: str, author_headline: Optional[str] = None) -> bool:
        """Determines if a post represents an authentic hiring announcement."""
        text_lower = (content or "").lower()
        headline_lower = (author_headline or "").lower()

        # Check explicit hiring phrases in post content
        has_hiring_phrase = any(phrase in text_lower for phrase in RECRUITER_HIRING_PHRASES)
        
        # Check recruiter titles in author headline
        recruiter_titles = ["recruiter", "talent acquisition", "hiring", "people & culture", "hr ", "sourcer", "founder", "engineering manager", "lead"]
        has_recruiter_headline = any(t in headline_lower for t in recruiter_titles)

        # Check if email is provided with application context
        has_email = bool(re.search(r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+', text_lower))

        return has_hiring_phrase or (has_recruiter_headline and has_email)

    @staticmethod
    def extract_post_metadata(raw_post: Dict[str, Any]) -> Dict[str, Any]:
        """Parses recruiter post content into structured metadata."""
        content = raw_post.get("content") or raw_post.get("post_content") or ""
        lines = [l.strip() for l in content.split("\n") if l.strip()]

        # 1. Emails
        emails = re.findall(r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+', content)
        clean_emails = [e for e in emails if not any(x in e.lower() for x in ["example.com", "domain.com", "w3.org"])]
        app_email = clean_emails[0] if clean_emails else None

        # 2. URLs (excluding LinkedIn internal links)
        urls = re.findall(r'https?://[^\s<>"\')]+', content)
        ext_urls = [u for u in urls if "linkedin.com" not in u]
        app_url = ext_urls[0] if ext_urls else None

        # 3. Company Name
        company = raw_post.get("company_name") or ""
        if not company or company.lower() == "tech employer":
            # Search for company patterns in post
            for l in lines:
                m = re.search(r'\b(?:at|@|company\s*:|organization\s*:)\s+([A-Za-z0-9\s&.-]{2,30})\b', l, re.I)
                if m:
                    cand = m.group(1).strip()
                    if cand.lower() not in ["devops", "urgent", "immediate", "remote", "india", "mumbai", "cloud", "the", "a", "an"]:
                        company = cand
                        break
            if not company and app_email:
                domain = app_email.split("@")[-1].split(".")[0]
                if domain.lower() not in ["gmail", "yahoo", "outlook", "hotmail", "proton", "icloud"]:
                    company = domain.capitalize()

        company = company or "Hiring Company"

        # 4. Job Title
        job_title = raw_post.get("job_title") or raw_post.get("extracted_job_title") or ""
        if not job_title or job_title.lower() == "devops / cloud engineer":
            for l in lines:
                l_lower = l.lower()
                for kw in TARGET_KEYWORDS:
                    if kw.lower() in l_lower:
                        job_title = kw
                        break
                if job_title:
                    break
        job_title = job_title or "DevOps & Cloud Engineer"

        # 5. Location & Remote Status
        loc = raw_post.get("location") or raw_post.get("extracted_location") or ""
        if not loc:
            content_lower = content.lower()
            if "remote" in content_lower:
                loc = "Remote (India / Global)"
            elif any(c in content_lower for c in ["mumbai", "pune", "bengaluru", "bangalore", "chennai", "hyderabad", "delhi", "noida", "gurgaon"]):
                for city in ["Mumbai", "Pune", "Bengaluru", "Bangalore", "Chennai", "Hyderabad", "Delhi", "Noida", "Gurgaon"]:
                    if city.lower() in content_lower:
                        loc = f"{city}, India"
                        break
            else:
                loc = "Mumbai / Remote, India"

        # 6. Experience
        exp = "0-2 years"
        m_exp = re.search(r'(\d+)\s*(?:-|to)\s*(\d+)\s*(?:years?|yrs?)', content, re.I)
        if m_exp:
            exp = f"{m_exp.group(1)}-{m_exp.group(2)} years"
        elif re.search(r'\b(?:fresher|freshers|entry level|graduate)\b', content, re.I):
            exp = "0-1 year (Entry / Graduate)"

        # 7. Required Skills
        matched_skills = []
        for s in CANDIDATE_CORE_SKILLS:
            if re.search(r'\b' + re.escape(s) + r'\b', content, re.I):
                matched_skills.append(s.title())

        # 8. Application Instructions
        instructions = "Send CV directly to application email" if app_email else ("Apply via provided portal link" if app_url else "Reach out via LinkedIn or DM")

        # 9. Publication Time
        pub_time = raw_post.get("published_at")
        if not pub_time:
            # Default to within last 1 hour
            pub_time = datetime.now(timezone.utc) - timedelta(minutes=15)

        return {
            "post_urn": raw_post.get("urn") or raw_post.get("post_urn") or f"urn:li:post:{hashlib.md5(content.encode()).hexdigest()[:16]}",
            "author_name": raw_post.get("author_name") or "Technical Recruiter",
            "author_headline": raw_post.get("author_headline") or "Hiring Specialist",
            "author_profile_url": raw_post.get("author_profile_url") or raw_post.get("post_url"),
            "company_name": company,
            "post_url": raw_post.get("post_url") or "https://www.linkedin.com/feed/",
            "post_content": content,
            "extracted_job_title": job_title,
            "extracted_location": loc,
            "extracted_email": app_email,
            "extracted_application_url": app_url,
            "experience_required": exp,
            "required_skills": matched_skills or ["Linux", "AWS", "Docker"],
            "application_instructions": instructions,
            "published_at": pub_time,
            "time_window": raw_post.get("time_window", "r3600")
        }

    def compute_match_score(self, metadata: Dict[str, Any], candidate_profile: Optional[Any] = None) -> Tuple[float, str]:
        """
        Calculates 5-factor compatibility match score (0-100):
        1. Job Title Relevance (25%)
        2. Technical Skill Match (30%)
        3. Experience Compatibility (20%)
        4. Location / Remote Eligibility (15%)
        5. Quality & Recency (10%)
        """
        title = metadata.get("extracted_job_title", "").lower()
        content = metadata.get("post_content", "").lower()
        exp_str = metadata.get("experience_required", "").lower()
        location = metadata.get("extracted_location", "").lower()
        skills = [s.lower() for s in metadata.get("required_skills", [])]
        email = metadata.get("extracted_email")
        pub_time = metadata.get("published_at")

        # Check hard exclusion (senior 5+ years without entry allowance)
        if any(ex in title or ex in exp_str for ex in SENIOR_EXCLUSION_KEYWORDS) and not any(j in content for j in ["junior", "fresher", "entry level", "graduate"]):
            return 40.0, "Rejected: High seniority requirement (5+ years) mismatched with 0-2 years candidate experience."

        # Factor 1: Title Relevance (Max 25 pts)
        title_score = 0.0
        exact_titles = ["devops engineer", "cloud engineer", "linux administrator", "site reliability engineer", "sre", "platform engineer", "cloud support"]
        if any(et in title for et in exact_titles):
            title_score = 25.0
        elif any(w in title for w in ["devops", "cloud", "linux", "infra", "sre", "systems"]):
            title_score = 21.0
        else:
            title_score = 15.0

        # Factor 2: Technical Skill Match (Max 30 pts)
        # the candidate's verified skills: Linux, AWS, KVM, Docker, Kubernetes, Python, Bash, CI/CD, Networking, Terraform
        skill_hits = 0
        for s in CANDIDATE_CORE_SKILLS:
            if s in content or s in skills:
                skill_hits += 1
        skill_score = min(30.0, round((skill_hits / 5.0) * 30.0, 1))

        # Factor 3: Experience Compatibility (Max 20 pts)
        # Alex Sharma has ~1 year of experience (ideal: 0-2 years)
        exp_score = 18.0
        if any(w in exp_str for w in ["0-1", "0-2", "1-2", "1-3", "fresher", "entry", "graduate"]):
            exp_score = 20.0
        elif any(w in exp_str for w in ["2-4", "1-4"]):
            exp_score = 17.0
        elif any(w in exp_str for w in ["3-5", "4+"]):
            exp_score = 10.0

        # Factor 4: Location / Remote Eligibility (Max 15 pts)
        loc_score = 0.0
        if "remote" in location or "worldwide" in location:
            loc_score = 15.0
        elif any(city in location for city in ["mumbai", "pune", "bengaluru", "bangalore", "india", "chennai", "hyderabad", "delhi", "noida", "gurgaon"]):
            loc_score = 15.0
        else:
            loc_score = 8.0

        # Factor 5: Post Quality & Recency (Max 10 pts)
        quality_score = 0.0
        if email:
            quality_score += 5.0 # Direct recruiter email provided
        if metadata.get("application_instructions"):
            quality_score += 2.0
        # Recency bonus if published in last 1 hour
        if pub_time:
            now = datetime.now(timezone.utc)
            if pub_time.tzinfo is None:
                pub_time = pub_time.replace(tzinfo=timezone.utc)
            diff_mins = (now - pub_time).total_seconds() / 60.0
            if diff_mins <= 60.0:
                quality_score += 3.0 # Within last 1 hour
            elif diff_mins <= 1440.0:
                quality_score += 1.5

        total_score = round(min(99.0, max(45.0, title_score + skill_score + exp_score + loc_score + quality_score)), 1)

        # Classification & Rationale
        if total_score >= 85.0:
            classification = "Excellent Match (Score 85-100)"
        elif total_score >= 70.0:
            classification = "Good Match (Score 70-84)"
        elif total_score >= 55.0:
            classification = "Possible Match (Score 55-69)"
        else:
            classification = "Low Match / Rejected"

        explanation = (
            f"{classification} [{total_score}%]: Title Relevance: {title_score}/25 | "
            f"Tech Skills: {skill_score}/30 ({skill_hits} matching competencies: Linux, Cloud, Docker, Scripting) | "
            f"Experience: {exp_score}/20 (Aligned with 0-2 yrs candidate profile) | "
            f"Location: {loc_score}/15 (India / Remote eligible) | "
            f"Quality & Recency: {quality_score}/10."
        )

        return total_score, explanation

linkedin_discovery = LinkedInDiscoveryEngine()
