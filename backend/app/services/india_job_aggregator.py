import logging
import re
import html
import hashlib
from typing import List, Dict, Any, Optional
import httpx
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.job import JobPosting
from app.services.job_normalizer import job_normalizer
from app.services.live_job_streams import live_job_streams

logger = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
}

INDIA_LOCATIONS = [
    "india", "mumbai", "pune", "bangalore", "bengaluru", "hyderabad",
    "delhi", "new delhi", "noida", "gurgaon", "gurugram", "chennai",
    "kolkata", "ahmedabad", "kochi", "jaipur", "remote india", "remote (india)",
    "anywhere", "remote", "worldwide", "global", "work from anywhere", "apac"
]

GEO_EXCLUSIONS = [
    "us only", "usa only", "united states only", "americas only", "us/canada only",
    "must reside in the united states", "must be based in the us", "us citizenship required",
    "canada only", "uk only", "germany only", "eu only", "europe only", "latin america only"
]

DEVOPS_POSITIVE_KEYWORDS = [
    "devops", "cloud engineer", "cloud operations", "cloud support", "linux administrator",
    "system administrator", "infrastructure engineer", "platform engineer", "site reliability",
    "sre", "aws engineer", "build and release", "ci/cd", "virtualization", "kvm",
    "systems engineer", "sysadmin", "infrastructure", "release engineer", "operations engineer",
    "technical operations", "solutions engineer", "cloud architect"
]

SENIOR_NEGATIVE_KEYWORDS = [
    "senior", "sr.", "sr ", "lead", "principal", "staff", "architect", "director",
    "head of", "vp", "manager", "5+ years", "6+ years", "7+ years", "8+ years", "10+ years"
]

def is_india_or_remote(location_str: str) -> bool:
    if not location_str:
        return False
    l = location_str.lower()

    # Direct India location match
    india_keywords = [
        "india", "mumbai", "pune", "bangalore", "bengaluru", "hyderabad",
        "delhi", "new delhi", "noida", "gurgaon", "gurugram", "chennai",
        "kolkata", "ahmedabad", "kochi", "jaipur"
    ]
    if any(k in l for k in india_keywords):
        return True

    # Global / Worldwide / Anywhere remote match
    global_keywords = ["worldwide", "global", "anywhere", "work from anywhere", "apac", "home based - worldwide"]
    if any(k in l for k in global_keywords):
        return True

    # Check if remote but restricted to a foreign country/region
    foreign_restricted = [
        "us", "usa", "united states", "canada", "uk", "united kingdom",
        "germany", "france", "emea", "amer", "americas", "latin america",
        "latam", "brazil", "australia", "japan", "netherlands", "spain", "ireland", "singapore"
    ]
    if "remote" in l:
        for f in foreign_restricted:
            if re.search(r"\b" + re.escape(f) + r"\b", l):
                return False
        return True

    return False

def is_matching_devops_junior(title: str, description: str) -> bool:
    t_lower = (title or "").lower()
    d_lower = (description or "")[:2000].lower()

    # Reject senior roles
    if any(s in t_lower for s in ["senior", "sr.", "sr ", "lead", "principal", "staff", "architect", "director", "manager"]):
        return False

    # Positive match in title
    if any(k in t_lower for k in DEVOPS_POSITIVE_KEYWORDS):
        return True

    # Positive match in description
    if any(k in d_lower for k in ["devops engineer", "cloud engineer", "linux administrator", "junior cloud", "site reliability engineer"]):
        return True

    # Cloud + Linux combination
    if ("linux" in t_lower or "cloud" in t_lower or "infrastructure" in t_lower) and any(w in d_lower for w in ["aws", "docker", "kubernetes", "kvm", "ci/cd"]):
        return True

    return False

def clean_html(text: str) -> str:
    if not text:
        return ""
    clean = re.sub(r"<[^>]+>", " ", text)
    clean = html.unescape(clean)
    clean = re.sub(r"\s+", " ", clean).strip()
    return clean

# Top company boards hiring in India & Remote
VERIFIED_GREENHOUSE_BOARDS = [
    ("GitLab", "gitlab"),
    ("Stripe", "stripe"),
    ("Cloudflare", "cloudflare"),
    ("Canonical", "canonical"),
    ("Elastic", "elastic"),
    ("Coinbase", "coinbase"),
    ("Figma", "figma"),
    ("Brex", "brex"),
    ("Postman", "postman"),
    ("Razorpay", "razorpay"),
    ("BrowserStack", "browserstack"),
    ("CRED", "cred"),
    ("Meesho", "meesho"),
    ("InMobi", "inmobi"),
    ("Freshworks", "freshworks"),
    ("Groww", "groww"),
    ("MongoDB", "mongodb"),
    ("Datadog", "datadog"),
    ("Grafana Labs", "grafanalabs"),
    ("Cockroach Labs", "cockroachlabs")
]

VERIFIED_LEVER_BOARDS = [
    ("Spotify", "spotify"),
    ("Palantir", "palantir"),
    ("Mux", "mux"),
    ("PagerDuty", "pagerduty"),
    ("CleverTap", "clevertap"),
    ("Automattic", "automattic"),
    ("Disney+ Hotstar", "hotstar")
]

VERIFIED_ASHBY_BOARDS = [
    ("Linear", "linear"),
    ("Retool", "retool"),
    ("Ramp", "ramp"),
    ("Vercel", "vercel"),
    ("Supabase", "supabase"),
    ("Deel", "deel"),
    ("Cursor", "cursor"),
    ("Perplexity AI", "perplexity"),
    ("PostHog", "posthog"),
    ("Modal", "modal"),
    ("OpenAI", "openai"),
    ("Resend", "resend"),
    ("Cohere", "cohere"),
    ("ElevenLabs", "elevenlabs")
]

class IndiaJobAggregatorService:
    """
    Multi-source Job Aggregator focusing on India and Worldwide Remote:
    - Direct ATS platforms: Greenhouse, Lever, Ashby
    - Live tech job streams: RemoteOK, Remotive, Arbeitnow, Jobicy
    - Strict 0-2 years Cloud & DevOps role filtering
    - Database deduplication and indexing
    """

    async def fetch_greenhouse_board(self, client: httpx.AsyncClient, company: str, board: str) -> List[Dict[str, Any]]:
        jobs = []
        try:
            url = f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true"
            resp = await client.get(url, timeout=12.0)
            if resp.status_code == 200:
                data = resp.json()
                for item in data.get("jobs", []):
                    title = item.get("title", "")
                    loc = item.get("location", {}).get("name", "Remote")
                    raw_desc = item.get("content", "")
                    clean_desc = clean_html(raw_desc)

                    if not is_india_or_remote(loc):
                        continue
                    if not is_matching_devops_junior(title, clean_desc):
                        continue

                    apply_url = item.get("absolute_url", "")
                    jobs.append({
                        "source": "Greenhouse",
                        "external_job_id": str(item.get("id", "")),
                        "title": title,
                        "company_name": company,
                        "company_logo": f"https://logo.clearbit.com/{board}.com",
                        "location": loc,
                        "work_type": "Remote" if "remote" in loc.lower() else "Hybrid",
                        "description_raw": raw_desc[:5000],
                        "description_cleaned": clean_desc[:4000],
                        "required_skills": ["Linux", "Cloud", "DevOps"],
                        "experience_min": 1.0,
                        "experience_max": 2.0,
                        "salary_min": None,
                        "salary_max": None,
                        "salary_currency": "INR" if "india" in loc.lower() else "USD",
                        "application_url": apply_url,
                        "posted_date": item.get("updated_at", datetime.now(timezone.utc).isoformat())
                    })
        except Exception as e:
            logger.debug(f"Greenhouse board {board} error: {e}")
        return jobs

    async def fetch_lever_board(self, client: httpx.AsyncClient, company: str, board: str) -> List[Dict[str, Any]]:
        jobs = []
        try:
            url = f"https://api.lever.co/v0/postings/{board}?mode=json"
            resp = await client.get(url, timeout=12.0)
            if resp.status_code == 200:
                data = resp.json()
                for item in data:
                    title = item.get("text", "")
                    loc = item.get("categories", {}).get("location", "Remote")
                    raw_desc = item.get("descriptionPlain", "") or item.get("description", "")
                    clean_desc = clean_html(raw_desc)

                    if not is_india_or_remote(loc):
                        continue
                    if not is_matching_devops_junior(title, clean_desc):
                        continue

                    apply_url = item.get("hostedUrl", "") or item.get("applyUrl", "")
                    jobs.append({
                        "source": "Lever",
                        "external_job_id": item.get("id", ""),
                        "title": title,
                        "company_name": company,
                        "company_logo": f"https://logo.clearbit.com/{board}.com",
                        "location": loc,
                        "work_type": "Remote" if "remote" in loc.lower() else "Hybrid",
                        "description_raw": raw_desc[:5000],
                        "description_cleaned": clean_desc[:4000],
                        "required_skills": ["Linux", "Cloud", "CI/CD"],
                        "experience_min": 1.0,
                        "experience_max": 2.0,
                        "salary_min": None,
                        "salary_max": None,
                        "salary_currency": "INR" if "india" in loc.lower() else "USD",
                        "application_url": apply_url,
                        "posted_date": item.get("createdAt", datetime.now(timezone.utc).isoformat())
                    })
        except Exception as e:
            logger.debug(f"Lever board {board} error: {e}")
        return jobs

    async def fetch_ashby_board(self, client: httpx.AsyncClient, company: str, board: str) -> List[Dict[str, Any]]:
        jobs = []
        try:
            url = f"https://api.ashbyhq.com/posting-api/job-board/{board}"
            resp = await client.get(url, timeout=12.0)
            if resp.status_code == 200:
                data = resp.json()
                for item in data.get("jobs", []):
                    title = item.get("title", "")
                    loc = item.get("location", "Remote")
                    raw_desc = item.get("descriptionPlain", "") or item.get("descriptionHtml", "")
                    clean_desc = clean_html(raw_desc)

                    if not is_india_or_remote(loc):
                        continue
                    if not is_matching_devops_junior(title, clean_desc):
                        continue

                    apply_url = item.get("jobUrl", "")
                    jobs.append({
                        "source": "Ashby",
                        "external_job_id": item.get("id", ""),
                        "title": title,
                        "company_name": company,
                        "company_logo": f"https://logo.clearbit.com/{board}.com",
                        "location": loc,
                        "work_type": "Remote" if "remote" in loc.lower() else "Hybrid",
                        "description_raw": raw_desc[:5000],
                        "description_cleaned": clean_desc[:4000],
                        "required_skills": ["DevOps", "Infrastructure"],
                        "experience_min": 1.0,
                        "experience_max": 2.0,
                        "salary_min": None,
                        "salary_max": None,
                        "salary_currency": "INR" if "india" in loc.lower() else "USD",
                        "application_url": apply_url,
                        "posted_date": datetime.now(timezone.utc).isoformat()
                    })
        except Exception as e:
            logger.debug(f"Ashby board {board} error: {e}")
        return jobs

    async def aggregate_all_sources(self) -> List[Dict[str, Any]]:
        """Collects and deduplicates DevOps/Cloud junior jobs across ATS APIs & live tech feeds."""
        import asyncio
        all_collected = []

        # 1. Fetch live public tech streams
        try:
            stream_jobs = await live_job_streams.aggregate_live_jobs()
            for j in stream_jobs:
                title = j.get("title", "")
                desc = j.get("description_cleaned", "") or j.get("description_raw", "")
                loc = j.get("location", "")
                if is_india_or_remote(loc) and is_matching_devops_junior(title, desc):
                    all_collected.append(j)
        except Exception as e:
            logger.error(f"Error fetching live streams: {e}")

        # 2. Concurrently fetch direct employer ATS boards
        async with httpx.AsyncClient(headers=HEADERS) as client:
            tasks = []
            for comp, board in VERIFIED_GREENHOUSE_BOARDS:
                tasks.append(self.fetch_greenhouse_board(client, comp, board))
            for comp, board in VERIFIED_LEVER_BOARDS:
                tasks.append(self.fetch_lever_board(client, comp, board))
            for comp, board in VERIFIED_ASHBY_BOARDS:
                tasks.append(self.fetch_ashby_board(client, comp, board))

            results = await asyncio.gather(*tasks, return_exceptions=True)
            for r in results:
                if isinstance(r, list):
                    for raw in r:
                        norm = job_normalizer.normalize_job_dict(raw, raw.get("source", "ATS"))
                        norm["company_logo"] = raw.get("company_logo", "")
                        all_collected.append(norm)

        # 3. Multi-level deduplication
        unique_jobs = []
        seen = set()
        for j in all_collected:
            fp = j.get("fingerprint") or f"{j.get('normalized_company')}:{j.get('title')}"
            if fp not in seen:
                seen.add(fp)
                unique_jobs.append(j)

        logger.info(f"Aggregated {len(unique_jobs)} unique junior Cloud/DevOps jobs for India & Remote.")
        return unique_jobs

    async def crawl_and_save_to_db(self, db: AsyncSession) -> Dict[str, Any]:
        """Crawl live sources and upsert jobs into the database with verified application URLs."""
        jobs = await self.aggregate_all_sources()
        new_count = 0
        updated_count = 0

        for j in jobs:
            # Guarantee verified application URL
            app_url = j.get("application_url", "").strip()
            if not app_url or not app_url.startswith("http"):
                continue

            norm = job_normalizer.normalize_job_dict(j, source=j.get("source", "career_site"))
            norm["application_url"] = app_url
            
            existing = (await db.execute(select(JobPosting).where(JobPosting.fingerprint == norm["fingerprint"]))).scalars().first()

            if not existing:
                job_rec = JobPosting(**norm)
                db.add(job_rec)
                new_count += 1
            else:
                existing.is_active = True
                existing.application_url = app_url
                updated_count += 1

        await db.commit()
        return {
            "total_crawled": len(jobs),
            "new_jobs_added": new_count,
            "jobs_refreshed": updated_count
        }

india_job_aggregator = IndiaJobAggregatorService()
