import logging
import re
import html
from typing import List, Dict, Any, Optional
import httpx
from datetime import datetime, timezone
from app.services.job_normalizer import job_normalizer

logger = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": "PersonalJobResearchBot/1.0",
    "Accept": "application/json, text/plain, */*",
}

INDIA_LOCATIONS = [
    "india", "mumbai", "pune", "bangalore", "bengaluru", "hyderabad",
    "delhi", "new delhi", "noida", "gurgaon", "gurugram", "chennai",
    "kolkata", "ahmedabad", "kochi", "jaipur", "remote india", "remote (india)",
    "anywhere", "remote"
]

def is_india_or_remote(location_str: str) -> bool:
    if not location_str:
        return True
    loc_lower = location_str.lower()
    return any(k in loc_lower for k in INDIA_LOCATIONS)

def clean_html(text: str) -> str:
    if not text:
        return ""
    clean = re.sub(r"<[^>]+>", " ", text)
    clean = html.unescape(clean)
    clean = re.sub(r"\s+", " ", clean).strip()
    return clean

# Top tech company boards with active hiring in India / Remote
VERIFIED_GREENHOUSE_BOARDS = [
    ("GitLab", "gitlab"),
    ("Stripe", "stripe"),
    ("Cloudflare", "cloudflare"),
    ("Canonical", "canonical"),
    ("Elastic", "elastic"),
    ("Coinbase", "coinbase"),
    ("Figma", "figma"),
    ("Brex", "brex")
]

VERIFIED_LEVER_BOARDS = [
    ("Spotify", "spotify"),
    ("Palantir", "palantir"),
    ("Mux", "mux"),
    ("PagerDuty", "pagerduty")
]

VERIFIED_ASHBY_BOARDS = [
    ("Linear", "linear"),
    ("Retool", "retool"),
    ("Ramp", "ramp")
]

class IndiaJobAggregatorService:
    """
    India-focused Multi-Source Job Aggregator:
    Direct Employer ATS APIs (Greenhouse, Lever, Ashby) + Public Tech Feeds (RemoteOK, Arbeitnow, Remotive, Jobicy).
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
                    if not is_india_or_remote(loc):
                        continue

                    raw_desc = item.get("content", "")
                    clean_desc = clean_html(raw_desc)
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
                        "required_skills": [],
                        "experience_min": 1.0,
                        "experience_max": 5.0,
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
                    if not is_india_or_remote(loc):
                        continue

                    raw_desc = item.get("descriptionPlain", "") or item.get("description", "")
                    clean_desc = clean_html(raw_desc)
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
                        "required_skills": [],
                        "experience_min": 1.0,
                        "experience_max": 5.0,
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
                    if not is_india_or_remote(loc):
                        continue

                    raw_desc = item.get("descriptionPlain", "") or item.get("descriptionHtml", "")
                    clean_desc = clean_html(raw_desc)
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
                        "required_skills": [],
                        "experience_min": 1.0,
                        "experience_max": 5.0,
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
        """Collects jobs from Greenhouse, Lever, Ashby, and live tech streams."""
        import asyncio
        from app.services.live_job_streams import live_job_streams

        all_collected = []
        
        # 1. Fetch live public streams
        try:
            stream_jobs = await live_job_streams.aggregate_live_jobs()
            for j in stream_jobs:
                if is_india_or_remote(j.get("location", "")):
                    all_collected.append(j)
        except Exception as e:
            logger.error(f"Error fetching live public streams: {e}")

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

        # Deduplicate
        unique_jobs = []
        seen = set()
        for j in all_collected:
            fp = j.get("fingerprint") or f"{j.get('normalized_company')}:{j.get('title')}"
            if fp not in seen:
                seen.add(fp)
                unique_jobs.append(j)

        logger.info(f"India Job Aggregator collected {len(unique_jobs)} active tech & cloud opportunities.")
        return unique_jobs

india_job_aggregator = IndiaJobAggregatorService()
