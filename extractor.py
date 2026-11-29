import re
import datetime
import hashlib
from typing import List, Dict, Tuple, Optional
from rapidfuzz import fuzz
import httpx
from bs4 import BeautifulSoup

def fetch_and_scrape_url(url: str) -> dict:
    """
    Directly scrapes job description and metadata from any shared URL (LinkedIn, Greenhouse, Lever, company site).
    """
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
    }
    clean_url = url.strip()
    try:
        with httpx.Client(timeout=15, follow_redirects=True, headers=headers) as client:
            resp = client.get(clean_url)
            if resp.status_code != 200:
                return {"error": f"HTTP {resp.status_code} fetching URL"}

            soup = BeautifulSoup(resp.text, "html.parser")

            # Extract title
            title_elem = soup.find("h1") or soup.find("meta", property="og:title") or soup.find("title")
            title_text = ""
            if title_elem:
                title_text = title_elem.get("content") if title_elem.name == "meta" else title_elem.text.strip()

            # Extract job description block
            desc_elem = soup.find("div", class_=re.compile(r"description|job-description|show-more-less-html|posting-requirements", re.I))
            if desc_elem:
                body_text = desc_elem.text.strip()
            else:
                # Remove script and style tags
                for s in soup(["script", "style", "nav", "footer", "header"]):
                    s.decompose()
                body_text = " ".join(soup.stripped_strings)

            company = ""
            comp_elem = soup.find("meta", property="og:site_name") or soup.find("a", class_=re.compile(r"company|org", re.I))
            if comp_elem:
                company = comp_elem.get("content") if comp_elem.name == "meta" else comp_elem.text.strip()

            combined_text = f"Job Title: {title_text}\nCompany: {company}\nURL: {clean_url}\n\nDescription:\n{body_text[:7000]}"
            return {
                "success": True,
                "title": title_text,
                "company": company,
                "combined_text": combined_text,
                "url": clean_url
            }
    except Exception as e:
        return {"error": str(e), "success": False}

HARSH_CONFIRMED = {
    "name": "Harsh Singh",
    "current_role": "Linux Administrator",
    "company": "IdeaStack Pvt Solution Ltd",
    "experience_years": 1.0,
    "skills": {
        "Linux", "KVM", "Virtualization", "Bash", "Python", "Docker", "Kubernetes", "Amazon EKS",
        "Terraform", "Ansible", "CloudFormation", "AWS", "EC2", "S3", "VPC", "IAM", "Prometheus",
        "Grafana", "ELK Stack", "Datadog", "Jenkins", "GitHub Actions", "GitLab CI/CD", "GitOps",
        "ArgoCD", "Helm", "TCP/IP", "DNS", "HTTP/HTTPS", "VLAN", "WireGuard", "PostgreSQL", "MySQL",
        "MongoDB", "REST APIs", "Node.js", "Next.js", "Java", "System Design"
    },
    "key_metrics": ["800+ VMs", "40+ backup servers", "200+ protected machines", "WireGuard mesh"]
}

def clean_hash_text(text: str) -> str:
    cleaned = re.sub(r'\s+', ' ', text).strip().lower()
    return hashlib.sha256(cleaned.encode('utf-8')).hexdigest()

def extract_emails(text: str) -> List[str]:
    """
    Extracts standard and obfuscated emails:
    - user@domain.com
    - user [at] domain [dot] com
    - user(at)domain.com
    - user at domain dot com
    """
    found = set()
    
    # Standard email regex
    std_pattern = r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+'
    for m in re.findall(std_pattern, text):
        found.add(m.strip().lower())

    # Obfuscated pattern: user [at] domain [dot] com or user(at)domain.com or user at domain dot com
    obf_pattern = r'([a-zA-Z0-9_.+-]+)\s*(?:\[at\]|\(at\)|\bat\b|@)\s*([a-zA-Z0-9-]+)\s*(?:\[dot\]|\(dot\)|\bdot\b|\.)\s*([a-zA-Z]{2,10})'
    for m in re.findall(obf_pattern, text, re.IGNORECASE):
        constructed = f"{m[0]}@{m[1]}.{m[2]}".lower()
        found.add(constructed)

    # Filter out common non-emails
    filtered = []
    for e in found:
        domain = e.split('@')[-1]
        if not any(dummy in domain for dummy in ['example.com', 'domain.com', 'test.com']) and '.' in domain:
            filtered.append(e)
            
    return filtered

def extract_urls(text: str) -> List[Dict[str, str]]:
    """
    Extracts URLs and classifies them into Apply Link vs Social/Generic.
    """
    raw_urls = re.findall(r'https?://[^\s<>"\')]+', text)
    results = []
    
    for u in raw_urls:
        u_clean = u.rstrip('.,;:)]')
        u_lower = u_clean.lower()
        
        # Classify link type
        is_apply = any(ats in u_lower for ats in [
            'greenhouse.io', 'lever.co', 'ashbyhq.com', 'myworkdayjobs.com', 
            'smartrecruiters.com', 'workable.com', 'bamboohr.com', 'forms.gle', 
            'docs.google.com/forms', 'typeform.com', 'careers', 'jobs', 'apply'
        ])
        
        results.append({
            "url": u_clean,
            "is_apply": is_apply,
            "domain": u_clean.split('/')[2] if len(u_clean.split('/')) > 2 else ""
        })
    return results

def is_job_post(text: str) -> Tuple[bool, str]:
    """
    Classifies whether text is an actual hiring/recruitment post.
    """
    text_lower = text.lower()
    signals = [
        "hiring", "we are looking", "job opening", "send your resume", "send cv", 
        "apply here", "role:", "responsibilities:", "requirements:", "experience:", 
        "full-time", "devops", "cloud engineer", "linux", "sre", "developer", "salary:"
    ]
    matched = [s for s in signals if s in text_lower]
    if len(matched) >= 2 or ("hiring" in text_lower and len(matched) >= 1):
        return True, f"Matched hiring signals: {', '.join(matched[:3])}"
    return False, "Not enough hiring signals found in post."

def check_post_age(text: str) -> Tuple[Optional[datetime.datetime], bool, bool]:
    """
    Checks if post is older than 14 days.
    Returns: (inferred_date, is_older_than_14d, is_date_unknown)
    """
    text_lower = text.lower()
    now = datetime.datetime.utcnow()
    
    # Matches: "posted 3 weeks ago", "posted 20 days ago", "posted 1 month ago"
    m_weeks = re.search(r'(\d+)\s+(?:weeks?|wks?)\s+ago', text_lower)
    if m_weeks:
        weeks = int(m_weeks.group(1))
        inferred = now - datetime.timedelta(days=weeks*7)
        return inferred, weeks >= 2, False

    m_days = re.search(r'(\d+)\s+days?\s+ago', text_lower)
    if m_days:
        days = int(m_days.group(1))
        inferred = now - datetime.timedelta(days=days)
        return inferred, days > 14, False

    m_months = re.search(r'(\d+)\s+months?\s+ago', text_lower)
    if m_months:
        months = int(m_months.group(1))
        inferred = now - datetime.timedelta(days=months*30)
        return inferred, True, False

    # Check for keywords like "urgent" or "today" or "yesterday"
    if any(k in text_lower for k in ["today", "just now", "1 day ago", "yesterday"]):
        return now, False, False

    # Date unknown
    return None, False, True

def extract_required_subject(text: str, default_role: str, candidate_name: str = "Harsh Singh") -> str:
    """
    Extracts custom subject line format required by the recruiter.
    e.g. 'Subject: Application for DevOps - <Name>'
    """
    m = re.search(r'subject\s*(?:line)?\s*(?::|as|-)\s*["\']?([^"\'\n]+)["\']?', text, re.IGNORECASE)
    if m:
        sub = m.group(1).strip()
        # Replace placeholders if present
        sub = sub.replace("<Name>", candidate_name).replace("[Name]", candidate_name).replace("Your Name", candidate_name)
        return sub
    return f"Application for {default_role} - {candidate_name} (Linux & Cloud Infrastructure)"

def evaluate_fit(text: str, title: str, exp_min: float = 1.0, exp_max: float = 3.0) -> Tuple[int, List[str], List[str]]:
    """
    Evaluates fit score against Harsh Singh's confirmed profile.
    """
    score = 65
    reasons = []
    hard_mismatches = []
    text_lower = text.lower()
    title_lower = title.lower()

    # Role matching
    is_infra = any(r in title_lower or r in text_lower for r in ["linux", "devops", "cloud", "sre", "infrastructure", "sysadmin", "support"])
    is_software = any(r in title_lower or r in text_lower for r in ["backend", "software engineer", "full stack", "python developer"])
    
    if is_infra:
        score += 15
        reasons.append("Role aligns directly with Linux Administrator & DevOps/Cloud infrastructure background.")
    elif is_software:
        score += 10
        reasons.append("Role matches Backend / Software development skills (Python, REST APIs).")

    # Experience range check
    exp_matches = re.findall(r'(\d+)\+?\s*(?:to|-)?\s*(\d+)?\s*(?:years?|yrs?)\s*(?:of)?\s*exp', text_lower)
    if exp_matches:
        req_min = float(exp_matches[0][0])
        if req_min > 4.0:
            score -= 30
            hard_mismatches.append(f"Requires {int(req_min)}+ years experience (Harsh has ~1 year production experience).")
        else:
            reasons.append(f"Experience requirement ({int(req_min)} yrs) fits entry/mid profile.")

    # Match confirmed skills
    matched_skills = []
    for skill in HARSH_CONFIRMED["skills"]:
        pat = r'(?<![a-zA-Z0-9])' + re.escape(skill.lower()) + r'(?![a-zA-Z0-9])'
        if re.search(pat, text_lower):
            matched_skills.append(skill)

    if len(matched_skills) >= 5:
        score += 15
        reasons.append(f"Strong tech stack overlap: {', '.join(matched_skills[:6])}.")
    elif len(matched_skills) >= 2:
        score += 5
        reasons.append(f"Matches key skills: {', '.join(matched_skills)}.")

    # Clamp score
    final_score = min(max(score, 20), 98)
    return final_score, reasons, hard_mismatches

def parse_job_post(raw_text: str, source_url: str = "") -> Dict:
    """
    Main extraction pipeline combining deterministic regex, direct URL scraping, and rule matching.
    """
    scraped_title = ""
    scraped_company = ""
    
    # If input is a shared URL or contains a URL with little other text, auto-scrape the web page!
    url_match = re.search(r'https?://[^\s<>"\')]+', raw_text.strip())
    if url_match and len(raw_text.strip()) < 350:
        target_url = url_match.group(0)
        scraped = fetch_and_scrape_url(target_url)
        if scraped.get("success"):
            raw_text = scraped["combined_text"]
            scraped_title = scraped.get("title", "")
            scraped_company = scraped.get("company", "")
            if not source_url:
                source_url = target_url

    emails = extract_emails(raw_text)
    urls = extract_urls(raw_text)
    is_job, job_reason = is_job_post(raw_text)
    inferred_date, is_old, is_date_unknown = check_post_age(raw_text)

    # Heuristic Title and Company Extraction
    lines = [l.strip() for l in raw_text.split('\n') if l.strip()]
    first_few = " ".join(lines[:4])
    
    # Try finding title
    title = scraped_title or "DevOps / Linux Administrator"
    if not scraped_title or len(scraped_title) > 60:
        for role_candidate in ["Linux Administrator", "DevOps Engineer", "Cloud Engineer", "Site Reliability Engineer", "SRE", "Backend Engineer", "Python Developer"]:
            if role_candidate.lower() in raw_text.lower():
                title = role_candidate
                break

    # Try finding company
    company = scraped_company or "Tech Startup"
    if not scraped_company or len(scraped_company) > 40:
        m_comp = re.search(r'(?:at|@|join|company)\s+([A-Z0-9][a-zA-Z0-9&.\s-]{1,25}?)(?:\s+is|\s+in|\s+hiring|[.,\n!])', first_few, re.IGNORECASE)
        if m_comp:
            extracted = m_comp.group(1).strip()
            if len(extracted) > 1 and not any(k in extracted.lower() for k in ["hiring", "we", "looking"]):
                company = extracted
        elif lines:
            for l in lines[:3]:
                m_lead = re.match(r'^([A-Z][a-zA-Z0-9&.\s-]{2,25}?)\s+(?:is hiring|hiring|announces|welcomes)', l, re.IGNORECASE)
                if m_lead:
                    company = m_lead.group(1).strip()
                    break

    # Evaluate Fit
    fit_score, fit_reasons, hard_mismatches = evaluate_fit(raw_text, title)

    # Apply URLs
    apply_links = [u["url"] for u in urls if u["is_apply"]]
    if source_url and source_url not in apply_links and any(k in source_url for k in ["linkedin", "greenhouse", "lever", "careers", "jobs"]):
        apply_links.append(source_url)
    other_links = [u["url"] for u in urls if not u["is_apply"]]

    # Required Subject
    subject = extract_required_subject(raw_text, title)

    return {
        "is_job": is_job,
        "classification_reason": job_reason,
        "company": company,
        "title": title,
        "location": "Mumbai / Remote, India",
        "work_mode": "Remote" if "remote" in raw_text.lower() else "Hybrid / Onsite",
        "emails": emails,
        "apply_links": apply_links,
        "other_links": other_links,
        "inferred_date": inferred_date.strftime("%Y-%m-%d") if inferred_date else None,
        "is_older_than_14d": is_old,
        "is_date_unknown": is_date_unknown,
        "fit_score": fit_score,
        "fit_reasons": fit_reasons,
        "hard_mismatches": hard_mismatches,
        "required_subject": subject,
        "raw_text": raw_text
    }
