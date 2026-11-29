import logging
import re
import html
from typing import List, Dict, Any, Optional
import httpx
from datetime import datetime, timezone
from app.services.job_normalizer import job_normalizer

logger = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
}

def clean_html(text: str) -> str:
    if not text:
        return ""
    # Strip HTML tags
    clean = re.sub(r"<[^>]+>", " ", text)
    clean = html.unescape(clean)
    clean = re.sub(r"\s+", " ", clean).strip()
    return clean

class LiveJobStreamService:
    """
    Crawls and aggregates real-time live job streams across multiple boards:
    RemoteOK, Arbeitnow, Remotive, and Jobicy.
    """

    async def fetch_remoteok(self, keywords: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        jobs = []
        try:
            async with httpx.AsyncClient(timeout=15.0, headers=HEADERS) as client:
                resp = await client.get("https://remoteok.com/api")
                if resp.status_code == 200:
                    data = resp.json()
                    # First item in RemoteOK is usually legal notice
                    for item in data[1:]:
                        if not isinstance(item, dict):
                            continue
                        title = item.get("position", "")
                        company = item.get("company", "")
                        if not title or not company:
                            continue

                        tags = item.get("tags", [])
                        raw_desc = item.get("description", "")
                        cleaned_desc = clean_html(raw_desc)
                        apply_url = item.get("url") or item.get("apply_url") or f"https://remoteok.com/l/{item.get('id')}"
                        logo = item.get("company_logo") or item.get("logo") or ""

                        # Parse salary
                        salary_min = None
                        salary_max = None
                        salary_curr = "USD"
                        if item.get("salary_min"):
                            salary_min = float(item["salary_min"])
                        if item.get("salary_max"):
                            salary_max = float(item["salary_max"])

                        location = item.get("location") or "Remote"

                        jobs.append({
                            "source": "RemoteOK",
                            "external_job_id": str(item.get("id", "")),
                            "title": title,
                            "company_name": company,
                            "company_logo": logo,
                            "location": location,
                            "work_type": "Remote",
                            "description_raw": raw_desc[:5000],
                            "description_cleaned": cleaned_desc[:4000],
                            "required_skills": tags if isinstance(tags, list) else [],
                            "experience_min": 1.0,
                            "experience_max": 5.0,
                            "salary_min": salary_min,
                            "salary_max": salary_max,
                            "salary_currency": salary_curr,
                            "application_url": apply_url,
                            "posted_date": item.get("date") or datetime.now(timezone.utc).isoformat()
                        })
        except Exception as e:
            logger.error(f"Error fetching RemoteOK live stream: {e}")
        return jobs

    async def fetch_arbeitnow(self) -> List[Dict[str, Any]]:
        jobs = []
        try:
            async with httpx.AsyncClient(timeout=15.0, headers=HEADERS) as client:
                resp = await client.get("https://www.arbeitnow.com/api/job-board-api")
                if resp.status_code == 200:
                    data = resp.json()
                    items = data.get("data", [])
                    for item in items:
                        title = item.get("title", "")
                        company = item.get("company_name", "")
                        if not title or not company:
                            continue

                        tags = item.get("tags", [])
                        raw_desc = item.get("description", "")
                        cleaned_desc = clean_html(raw_desc)
                        apply_url = item.get("url", "")
                        location = item.get("location", "Remote")
                        is_remote = item.get("remote", False)

                        jobs.append({
                            "source": "Arbeitnow",
                            "external_job_id": item.get("slug", ""),
                            "title": title,
                            "company_name": company,
                            "company_logo": "",
                            "location": location,
                            "work_type": "Remote" if is_remote else "Hybrid",
                            "description_raw": raw_desc[:5000],
                            "description_cleaned": cleaned_desc[:4000],
                            "required_skills": tags if isinstance(tags, list) else [],
                            "experience_min": 1.0,
                            "experience_max": 5.0,
                            "salary_min": None,
                            "salary_max": None,
                            "salary_currency": "USD",
                            "application_url": apply_url,
                            "posted_date": datetime.now(timezone.utc).isoformat()
                        })
        except Exception as e:
            logger.error(f"Error fetching Arbeitnow live stream: {e}")
        return jobs

    async def fetch_remotive(self) -> List[Dict[str, Any]]:
        jobs = []
        endpoints = [
            "https://remotive.com/api/remote-jobs?category=devops",
            "https://remotive.com/api/remote-jobs?category=software-dev"
        ]
        for url in endpoints:
            try:
                async with httpx.AsyncClient(timeout=15.0, headers=HEADERS) as client:
                    resp = await client.get(url)
                    if resp.status_code == 200:
                        data = resp.json()
                        items = data.get("jobs", [])
                        for item in items[:25]:
                            title = item.get("title", "")
                            company = item.get("company_name", "")
                            if not title or not company:
                                continue

                            tags = item.get("tags", [])
                            raw_desc = item.get("description", "")
                            cleaned_desc = clean_html(raw_desc)
                            apply_url = item.get("url", "")
                            logo = item.get("company_logo", "")
                            salary_text = item.get("salary", "")
                            salary_min = None
                            salary_max = None
                            if salary_text and "$" in salary_text:
                                matches = re.findall(r"\$([\d,]+)", salary_text)
                                if matches:
                                    try:
                                        salary_min = float(matches[0].replace(",", ""))
                                        if len(matches) > 1:
                                            salary_max = float(matches[1].replace(",", ""))
                                    except:
                                        pass

                            jobs.append({
                                "source": "Remotive",
                                "external_job_id": str(item.get("id", "")),
                                "title": title,
                                "company_name": company,
                                "company_logo": logo,
                                "location": item.get("candidate_required_location", "Remote"),
                                "work_type": "Remote",
                                "description_raw": raw_desc[:5000],
                                "description_cleaned": cleaned_desc[:4000],
                                "required_skills": tags if isinstance(tags, list) else [],
                                "experience_min": 1.0,
                                "experience_max": 5.0,
                                "salary_min": salary_min,
                                "salary_max": salary_max,
                                "salary_currency": "USD",
                                "application_url": apply_url,
                                "posted_date": item.get("publication_date", datetime.now(timezone.utc).isoformat())
                            })
            except Exception as e:
                logger.error(f"Error fetching Remotive stream from {url}: {e}")
        return jobs

    async def fetch_jobicy(self) -> List[Dict[str, Any]]:
        jobs = []
        try:
            async with httpx.AsyncClient(timeout=15.0, headers=HEADERS) as client:
                resp = await client.get("https://jobicy.com/api/v2/remote-jobs?count=40")
                if resp.status_code == 200:
                    data = resp.json()
                    items = data.get("jobs", [])
                    for item in items:
                        title = item.get("jobTitle", "")
                        company = item.get("companyName", "")
                        if not title or not company:
                            continue

                        raw_desc = item.get("jobDescription", "")
                        cleaned_desc = clean_html(raw_desc)
                        apply_url = item.get("url", "")
                        logo = item.get("companyLogo", "")
                        salary_min = float(item["annualSalaryMin"]) if item.get("annualSalaryMin") else None
                        salary_max = float(item["annualSalaryMax"]) if item.get("annualSalaryMax") else None
                        salary_curr = item.get("salaryCurrency", "USD")

                        jobs.append({
                            "source": "Jobicy",
                            "external_job_id": str(item.get("id", "")),
                            "title": title,
                            "company_name": company,
                            "company_logo": logo,
                            "location": item.get("jobGeo", "Remote"),
                            "work_type": "Remote",
                            "description_raw": raw_desc[:5000],
                            "description_cleaned": cleaned_desc[:4000],
                            "required_skills": [item.get("jobCategory", "DevOps")],
                            "experience_min": 1.0,
                            "experience_max": 5.0,
                            "salary_min": salary_min,
                            "salary_max": salary_max,
                            "salary_currency": salary_curr,
                            "application_url": apply_url,
                            "posted_date": item.get("pubDate", datetime.now(timezone.utc).isoformat())
                        })
        except Exception as e:
            logger.error(f"Error fetching Jobicy stream: {e}")
        return jobs

    async def aggregate_live_jobs(self, keywords: Optional[List[str]] = None, limit_per_source: int = 30) -> List[Dict[str, Any]]:
        """
        Fetches and aggregates jobs from all live streams, normalizes them, and returns unique jobs.
        """
        import asyncio
        results = await asyncio.gather(
            self.fetch_remoteok(keywords),
            self.fetch_arbeitnow(),
            self.fetch_remotive(),
            self.fetch_jobicy(),
            return_exceptions=True
        )

        all_raw_jobs = []
        for r in results:
            if isinstance(r, list):
                all_raw_jobs.extend(r)

        # Normalize jobs
        normalized_jobs = []
        seen_keys = set()

        for raw_job in all_raw_jobs:
            src = raw_job.get("source", "RemoteBoard")
            norm = job_normalizer.normalize_job_dict(raw_job, src)
            norm["company_logo"] = raw_job.get("company_logo", "")
            key = f"{norm['normalized_company']}:{norm['title'].lower()}"
            if key not in seen_keys:
                seen_keys.add(key)
                normalized_jobs.append(norm)

        logger.info(f"Aggregated {len(normalized_jobs)} live tech jobs across public streams.")
        return normalized_jobs

live_job_streams = LiveJobStreamService()
