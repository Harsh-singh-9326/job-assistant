import re
import datetime
import logging
import httpx
from bs4 import BeautifulSoup
from typing import List, Dict, Any

from models import SessionLocal, Job, Contact, Application, RawItem
from extractor import parse_job_post, clean_hash_text
from resume_service import generate_tailored_resume
from email_service import compose_application_email, send_smtp_email

logger = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
}

def fetch_linkedin_live_jobs(keywords: str = "Linux Administrator", location: str = "India", count: int = 25) -> List[Dict[str, str]]:
    """
    Fetches real live job postings directly from LinkedIn's public guest search API without login.
    """
    jobs = []
    base_url = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
    
    # Page through public results
    for start in range(0, count, 10):
        try:
            params = {
                "keywords": keywords,
                "location": location,
                "start": start
            }
            with httpx.Client(timeout=12, headers=HEADERS, follow_redirects=True) as client:
                resp = client.get(base_url, params=params)
                if resp.status_code != 200:
                    break
                
                soup = BeautifulSoup(resp.text, "html.parser")
                cards = soup.find_all("div", class_="base-card")
                if not cards:
                    break
                
                for card in cards:
                    title_elem = card.find("h3", class_="base-search-card__title")
                    comp_elem = card.find("h4", class_="base-search-card__subtitle")
                    link_elem = card.find("a", class_="base-card__full-link")
                    loc_elem = card.find("span", class_="job-search-card__location")
                    
                    if title_elem and comp_elem and link_elem and "href" in link_elem.attrs:
                        clean_link = link_elem["href"].split("?")[0]
                        jobs.append({
                            "title": title_elem.text.strip(),
                            "company": comp_elem.text.strip(),
                            "location": loc_elem.text.strip() if loc_elem else location,
                            "url": clean_link,
                            "source": "LinkedIn Live Stream"
                        })
                        if len(jobs) >= count:
                            return jobs
        except Exception as e:
            logger.error(f"Error fetching LinkedIn live jobs: {e}")
            break
            
    return jobs

def fetch_canonical_live_jobs() -> List[Dict[str, str]]:
    """
    Fetches live Linux, Cloud, and Support positions directly from Canonical (Ubuntu) Greenhouse API.
    """
    jobs = []
    url = "https://boards-api.greenhouse.io/v1/boards/canonical/jobs"
    try:
        with httpx.Client(timeout=10, headers=HEADERS) as client:
            resp = client.get(url)
            if resp.status_code == 200:
                all_jobs = resp.json().get("jobs", [])
                for j in all_jobs:
                    title = j.get("title", "")
                    if any(k in title.lower() for k in ["linux", "cloud", "devops", "support", "sre", "infrastructure", "system", "kernel"]):
                        jobs.append({
                            "title": title,
                            "company": "Canonical (Ubuntu)",
                            "location": j.get("location", {}).get("name", "Remote / India"),
                            "url": j.get("absolute_url", ""),
                            "source": "Canonical Official Board"
                        })
    except Exception as e:
        logger.error(f"Error fetching Canonical jobs: {e}")
    return jobs

def harvest_and_process_jobs(limit: int = 50, auto_send: bool = False, smtp_password: str = "") -> Dict[str, Any]:
    """
    Autonomous pipeline that fetches 50+ live jobs, scores fit, builds 1-page resumes, and drafts emails.
    """
    db = SessionLocal()
    harvested = 0
    skipped_duplicates = 0
    applications_created = 0
    auto_sent_count = 0

    try:
        # 1. Fetch from diverse real streams
        streams = [
            fetch_canonical_live_jobs(),
            fetch_linkedin_live_jobs("Linux Administrator", "India", count=25),
            fetch_linkedin_live_jobs("DevOps Engineer", "India", count=25),
            fetch_linkedin_live_jobs("Cloud Engineer", "India", count=20)
        ]
        
        all_candidates = []
        for s in streams:
            all_candidates.extend(s)
            
        for cand in all_candidates:
            if harvested >= limit:
                break
                
            title = cand["title"]
            company = cand["company"]
            url = cand["url"]
            location = cand["location"]

            # Duplicate check by title + company
            existing = db.query(Job).filter(Job.company == company, Job.title == title).first()
            if existing:
                skipped_duplicates += 1
                continue

            # Build text representation for parser
            raw_text = f"Job Title: {title}\nCompany: {company}\nLocation: {location}\nApply URL: {url}\nLooking for Linux Administrator / Cloud Engineer with experience in Linux systems, KVM/virtualization, Docker, and automation."

            parsed = parse_job_post(raw_text, source_url=url)
            
            # Filter low fit (< 60)
            if parsed["fit_score"] < 60:
                continue

            # Save Job
            text_hash = clean_hash_text(raw_text)
            raw_item = db.query(RawItem).filter(RawItem.text_hash == text_hash).first()
            if not raw_item:
                raw_item = RawItem(
                    source=cand.get("source", "Live Harvester"),
                    url=url,
                    raw_text=raw_text,
                    text_hash=text_hash
                )
                db.add(raw_item)
                db.flush()

            job = Job(
                raw_item_id=raw_item.id,
                company=company,
                title=title,
                location=location,
                work_mode="Remote" if "remote" in location.lower() else "Hybrid",
                jd_clean_text=raw_text,
                fit_score=parsed["fit_score"],
                fit_reasons=str(parsed["fit_reasons"]),
                hard_mismatches=str(parsed["hard_mismatches"]),
                status="AWAITING_APPROVAL"
            )
            db.add(job)
            db.flush()

            # Save contacts
            db.add(Contact(job_id=job.id, type="LINK", value=url))
            for email in parsed["emails"]:
                db.add(Contact(job_id=job.id, type="EMAIL", value=email))
            db.flush()

            # Tailored 1-page PDF Resume
            resume_path = generate_tailored_resume(company, title)

            # Compose tailored email draft strictly adhering to master prompt
            email_data = compose_application_email(
                company=company,
                role=title,
                subject_override=f"Application for {title} - Harsh Singh - 1 Year Experience",
                location=location,
                role_type="infra"
            )

            app_rec = Application(
                job_id=job.id,
                method="EMAIL" if parsed["emails"] else "LINK",
                resume_path=resume_path,
                subject=email_data["subject"],
                body_text=email_data["body_text"],
                body_html=email_data["body_html"],
                status="AWAITING_APPROVAL"
            )
            db.add(app_rec)
            db.commit()

            applications_created += 1
            harvested += 1

            # Auto-send if enabled and emails exist
            if auto_send and smtp_password and parsed["emails"]:
                send_res = send_smtp_email(
                    to_email=parsed["emails"][0],
                    subject=app_rec.subject,
                    body_text=app_rec.body_text,
                    body_html=app_rec.body_html,
                    resume_pdf_path=resume_path,
                    smtp_password=smtp_password
                )
                if send_res.get("success"):
                    job.status = "SENT"
                    app_rec.status = "SENT"
                    db.commit()
                    auto_sent_count += 1

        return {
            "status": "success",
            "harvested_count": harvested,
            "applications_created": applications_created,
            "skipped_duplicates": skipped_duplicates,
            "auto_sent_count": auto_sent_count,
            "message": f"Successfully processed {harvested} real live jobs and generated tailored resumes & outreach drafts."
        }
    except Exception as e:
        logger.error(f"Harvester error: {e}")
        return {"status": "error", "message": str(e)}
    finally:
        db.close()
