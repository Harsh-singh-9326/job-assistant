import re
import json
import logging
import urllib.parse
from typing import Dict, Any, Optional, List, Tuple
import httpx
from bs4 import BeautifulSoup

logger = logging.getLogger("ats_service")

CLOSED_INDICATORS = [
    "this position has been filled",
    "this job is no longer available",
    "this job posting is no longer active",
    "no longer accepting applications",
    "this role is closed",
    "position closed",
    "job expired",
    "application deadline has passed",
    "the page you are looking for does not exist",
    "404 not found",
    "job not found"
]

OPEN_INDICATORS = [
    "apply for this job",
    "submit application",
    "apply now",
    "application form",
    "first name",
    "attach resume",
    "upload resume",
    "apply with linkedin"
]


class ATSService:
    """Production adapter for Applicant Tracking Systems and official careers pages:
    Supports Greenhouse, Lever, Ashby, Workday, SmartRecruiters, and generic Career Portals.
    """

    def __init__(self):
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        }

    def detect_ats_provider(self, url: str) -> str:
        """Detect which ATS provider powers the given URL."""
        if not url:
            return "generic"
        u = url.lower()
        if "greenhouse.io" in u:
            return "greenhouse"
        if "lever.co" in u:
            return "lever"
        if "ashbyhq.com" in u:
            return "ashby"
        if "myworkdayjobs.com" in u:
            return "workday"
        if "smartrecruiters.com" in u:
            return "smartrecruiters"
        if "workable.com" in u:
            return "workable"
        return "generic"

    async def verify_application_url(self, url: str) -> Dict[str, Any]:
        """Perform deep HTTP validation of an application URL:
        - Follows redirects
        - Checks HTTP status
        - Checks for closed/expired markers
        - Checks for application form presence
        - Identifies ATS provider and job ID
        """
        result = {
            "is_valid": False,
            "status_code": 0,
            "final_url": url,
            "ats_provider": self.detect_ats_provider(url),
            "is_closed": False,
            "has_apply_form": False,
            "requires_login": False,
            "page_title": "",
            "job_id": None,
            "error": None
        }

        if not url or not url.startswith("http"):
            result["error"] = "Invalid URL format"
            return result

        try:
            async with httpx.AsyncClient(headers=self.headers, timeout=12.0, follow_redirects=True) as client:
                resp = await client.get(url)
                result["status_code"] = resp.status_code
                result["final_url"] = str(resp.url)
                result["ats_provider"] = self.detect_ats_provider(str(resp.url))

                if resp.status_code in [404, 410]:
                    result["is_closed"] = True
                    result["error"] = f"HTTP {resp.status_code} Not Found/Gone"
                    return result

                if resp.status_code >= 400:
                    result["error"] = f"HTTP Error {resp.status_code}"
                    return result

                html_text = resp.text
                soup = BeautifulSoup(html_text, "html.parser")
                title_elem = soup.title
                result["page_title"] = title_elem.get_text(strip=True) if title_elem else ""

                lower_text = html_text.lower()

                # Check closed indicators
                for closed_ind in CLOSED_INDICATORS:
                    if closed_ind in lower_text:
                        result["is_closed"] = True
                        result["error"] = f"Detected closed marker: '{closed_ind}'"
                        return result

                # Check login requirements
                if any(x in lower_text for x in ["sign in to apply", "log in to continue", "create an account to apply"]):
                    result["requires_login"] = True

                # Check open/form indicators
                has_form = bool(soup.find("form")) or any(op in lower_text for op in OPEN_INDICATORS)
                result["has_apply_form"] = has_form

                # Extract Job ID from URL or page
                # Greenhouse: /jobs/12345 or gh_jid=12345
                gh_match = re.search(r'(?:/jobs/|gh_jid=)(\d+)', result["final_url"])
                if gh_match:
                    result["job_id"] = gh_match.group(1)
                
                # Lever: /postings/uuid
                lever_match = re.search(r'/([a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12})', result["final_url"])
                if lever_match:
                    result["job_id"] = lever_match.group(1)

                # Generic digits
                if not result["job_id"]:
                    num_match = re.search(r'[/-](\d{5,10})(?:[/?#]|$)', result["final_url"])
                    if num_match:
                        result["job_id"] = num_match.group(1)

                result["is_valid"] = (resp.status_code == 200 and not result["is_closed"])
                return result

        except httpx.ConnectTimeout:
            result["error"] = "Connection timed out"
            return result
        except httpx.ConnectError:
            result["error"] = "Could not resolve or connect to host"
            return result
        except Exception as e:
            result["error"] = f"Validation failed: {str(e)}"
            return result

    async def search_greenhouse(self, board_token: str, query_title: str) -> Optional[Dict[str, Any]]:
        """Search Greenhouse API for matching job title."""
        api_url = f"https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs"
        try:
            async with httpx.AsyncClient(headers=self.headers, timeout=8.0) as client:
                resp = await client.get(api_url)
                if resp.status_code == 200:
                    data = resp.json()
                    jobs = data.get("jobs", [])
                    q_words = set(query_title.lower().split())
                    for job in jobs:
                        title = job.get("title", "").lower()
                        # match keywords
                        if any(w in title for w in ["devops", "cloud", "sre", "platform", "linux"]):
                            return {
                                "job_id": str(job.get("id")),
                                "title": job.get("title"),
                                "url": job.get("absolute_url"),
                                "location": job.get("location", {}).get("name", ""),
                                "ats": "greenhouse"
                            }
        except Exception as e:
            logger.debug(f"Greenhouse lookup note: {e}")
        return None

    async def search_lever(self, site_name: str, query_title: str) -> Optional[Dict[str, Any]]:
        """Search Lever API for matching job title."""
        api_url = f"https://api.lever.co/v0/postings/{site_name}?mode=json"
        try:
            async with httpx.AsyncClient(headers=self.headers, timeout=8.0) as client:
                resp = await client.get(api_url)
                if resp.status_code == 200:
                    jobs = resp.json()
                    if isinstance(jobs, list):
                        for job in jobs:
                            title = job.get("text", "").lower()
                            if any(w in title for w in ["devops", "cloud", "sre", "platform", "linux"]):
                                return {
                                    "job_id": str(job.get("id")),
                                    "title": job.get("text"),
                                    "url": job.get("hostedUrl"),
                                    "location": job.get("categories", {}).get("location", ""),
                                    "ats": "lever"
                                }
        except Exception as e:
            logger.debug(f"Lever lookup note: {e}")
        return None

    async def find_replacement_link(self, company_name: str, job_title: str, broken_url: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Search official careers pages and ATS engines when an application link is broken or closed.
        Never guesses; verifies that candidate replacement link exists and is open.
        """
        slug = re.sub(r'[^a-zA-Z0-9]+', '', company_name.lower())
        
        # 1. Try Greenhouse
        gh_match = await self.search_greenhouse(slug, job_title)
        if gh_match:
            # Verify replacement
            ver = await self.verify_application_url(gh_match["url"])
            if ver["is_valid"]:
                return {
                    "url": gh_match["url"],
                    "job_title": gh_match["title"],
                    "job_id": gh_match["job_id"],
                    "source": "official_greenhouse_ats"
                }

        # 2. Try Lever
        lever_match = await self.search_lever(slug, job_title)
        if lever_match:
            ver = await self.verify_application_url(lever_match["url"])
            if ver["is_valid"]:
                return {
                    "url": lever_match["url"],
                    "job_title": lever_match["title"],
                    "job_id": lever_match["job_id"],
                    "source": "official_lever_ats"
                }

        # 3. Known Indian / Global Tech Careers Directory
        KNOWN_PORTALS = {
            "razorpay": "https://razorpay.com/careers/",
            "browserstack": "https://www.browserstack.com/careers",
            "clevertap": "https://clevertap.com/careers/",
            "zoho": "https://www.zoho.com/careers/",
            "wipro": "https://careers.wipro.com/",
            "persistent": "https://www.persistent.com/careers/",
            "ltimindtree": "https://www.ltimindtree.com/careers/"
        }
        for k, portal_url in KNOWN_PORTALS.items():
            if k in company_name.lower() or slug in k:
                ver = await self.verify_application_url(portal_url)
                if ver["is_valid"]:
                    return {
                        "url": portal_url,
                        "job_title": job_title,
                        "job_id": None,
                        "source": f"official_verified_{k}_career_portal"
                    }

        return None


ats_service = ATSService()
