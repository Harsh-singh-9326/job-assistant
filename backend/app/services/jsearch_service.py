import logging
from typing import List, Dict, Any, Optional
import httpx

from app.config import settings
from app.services.job_normalizer import job_normalizer

logger = logging.getLogger(__name__)


class JSearchService:
    """
    Ban-safe unified job aggregator powered by RapidAPI JSearch and/or SerpAPI Google Jobs.
    Aggregates live listings from LinkedIn, Naukri, Indeed, Glassdoor, and company career pages
    without ever touching personal browser sessions or cookies.
    """

    JSEARCH_RAPIDAPI_URL = "https://jsearch.p.rapidapi.com/search"
    JSEARCH_OPENWEBNINJA_URL = "https://api.openwebninja.com/jsearch/search"
    SERPAPI_URL = "https://serpapi.com/search.json"

    def is_jsearch_configured(self) -> bool:
        return bool(settings.JSEARCH_API_KEY and settings.JSEARCH_API_KEY.strip())

    def is_serpapi_configured(self) -> bool:
        return bool(settings.SERPAPI_API_KEY and settings.SERPAPI_API_KEY.strip())

    def is_configured(self) -> bool:
        return self.is_jsearch_configured() or self.is_serpapi_configured()

    async def search_jsearch(
        self,
        queries: List[str],
        location: str = "India",
        date_posted: str = "week",
        limit_per_query: int = 10,
    ) -> List[Dict[str, Any]]:
        if not self.is_jsearch_configured():
            return []

        api_key = settings.JSEARCH_API_KEY.strip()
        is_openwebninja = api_key.startswith("ak_")
        endpoint_url = self.JSEARCH_OPENWEBNINJA_URL if is_openwebninja else self.JSEARCH_RAPIDAPI_URL
        headers = (
            {"x-api-key": api_key}
            if is_openwebninja
            else {
                "X-RapidAPI-Key": api_key,
                "X-RapidAPI-Host": "jsearch.p.rapidapi.com",
            }
        )
        results: List[Dict[str, Any]] = []

        async with httpx.AsyncClient(timeout=30.0) as client:
            for role in queries[:3]:
                loc = (location or "India").strip()
                if "india" not in loc.lower():
                    loc = f"{loc}, India"
                q = f"{role} in {loc}"
                try:
                    resp = await client.get(
                        endpoint_url,
                        headers=headers,
                        params={
                            "query": q,
                            "page": "1",
                            "num_pages": "1",
                            "country": "in",
                            "date_posted": date_posted,
                        },
                    )
                    if resp.status_code != 200:
                        logger.warning(
                            f"JSearch HTTP {resp.status_code} for '{q}': {resp.text[:200]}"
                        )
                        continue
                    data = resp.json().get("data", []) or []
                    for raw in data[:limit_per_query]:
                        publisher = (raw.get("job_publisher") or "google_jobs").lower()
                        source = (
                            "linkedin"
                            if "linkedin" in publisher
                            else "naukri"
                            if "naukri" in publisher
                            else "indeed"
                            if "indeed" in publisher
                            else publisher.replace(" ", "_")
                        )
                        city = raw.get("job_city") or ""
                        country = raw.get("job_country") or location
                        loc_str = ", ".join(p for p in [city, country] if p) or location
                        mapped = {
                            "title": raw.get("job_title") or role,
                            "company_name": raw.get("employer_name") or "Hiring Company",
                            "location": "Remote" if raw.get("job_is_remote") else loc_str,
                            "work_type": "remote" if raw.get("job_is_remote") else "on-site",
                            "employment_type": (raw.get("job_employment_type") or "full_time").lower(),
                            "description": raw.get("job_description") or "",
                            "application_url": raw.get("job_apply_link") or raw.get("job_google_link") or "",
                            "salary_min": raw.get("job_min_salary"),
                            "salary_max": raw.get("job_max_salary"),
                            "salary_currency": raw.get("job_salary_currency") or "INR",
                            "posted_at": raw.get("job_posted_at_datetime_utc") or raw.get("job_posted_at_timestamp"),
                            "posted_at_label": raw.get("job_posted_at"),
                        }
                        results.append(job_normalizer.normalize_job_dict(mapped, source=source))
                except Exception as e:
                    logger.error(f"JSearch fetch error for '{q}': {e}")

        return results

    async def search_serpapi(
        self,
        queries: List[str],
        location: str = "India",
        limit_per_query: int = 10,
    ) -> List[Dict[str, Any]]:
        if not self.is_serpapi_configured():
            return []

        results: List[Dict[str, Any]] = []
        async with httpx.AsyncClient(timeout=30.0) as client:
            for role in queries[:3]:
                loc = (location or "India").strip()
                if "india" not in loc.lower():
                    loc = f"{loc}, India"
                q = f"{role} {loc}".strip()
                try:
                    resp = await client.get(
                        self.SERPAPI_URL,
                        params={
                            "engine": "google_jobs",
                            "q": q,
                            "gl": "in",
                            "hl": "en",
                            "api_key": settings.SERPAPI_API_KEY.strip(),
                        },
                    )
                    if resp.status_code != 200:
                        logger.warning(f"SerpAPI HTTP {resp.status_code} for '{q}'")
                        continue
                    jobs_list = resp.json().get("jobs_results", []) or []
                    for raw in jobs_list[:limit_per_query]:
                        via = (raw.get("via") or "google_jobs").lower()
                        source = (
                            "linkedin"
                            if "linkedin" in via
                            else "naukri"
                            if "naukri" in via
                            else "indeed"
                            if "indeed" in via
                            else "google_jobs"
                        )
                        apply_options = raw.get("apply_options") or []
                        apply_url = (
                            apply_options[0].get("link")
                            if apply_options and isinstance(apply_options[0], dict)
                            else raw.get("share_link") or ""
                        )
                        loc_str = raw.get("location") or location
                        is_remote = "remote" in loc_str.lower() or "anywhere" in loc_str.lower()
                        mapped = {
                            "title": raw.get("title") or role,
                            "company_name": raw.get("company_name") or "Hiring Company",
                            "location": loc_str,
                            "work_type": "remote" if is_remote else "on-site",
                            "description": raw.get("description") or "",
                            "application_url": apply_url,
                        }
                        results.append(job_normalizer.normalize_job_dict(mapped, source=source))
                except Exception as e:
                    logger.error(f"SerpAPI fetch error for '{q}': {e}")

        return results

    async def search_all(
        self,
        queries: List[str],
        location: str = "India",
        limit_per_query: int = 10,
        date_posted: str = "3days",
    ) -> List[Dict[str, Any]]:
        items: List[Dict[str, Any]] = []
        if self.is_jsearch_configured():
            items.extend(
                await self.search_jsearch(
                    queries,
                    location=location,
                    date_posted=date_posted,
                    limit_per_query=limit_per_query,
                )
            )
        if self.is_serpapi_configured():
            items.extend(await self.search_serpapi(queries, location=location, limit_per_query=limit_per_query))
        seen: set[str] = set()
        deduped: List[Dict[str, Any]] = []
        for it in items:
            fp = it.get("fingerprint") or f"{it.get('company_name')}|{it.get('title')}"
            if fp not in seen:
                seen.add(fp)
                deduped.append(it)
        return deduped


jsearch_service = JSearchService()
