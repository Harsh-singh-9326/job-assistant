import asyncio
import email
import imaplib
import logging
import re
from email.header import decode_header
from typing import List, Dict, Any

from app.services.job_normalizer import job_normalizer

logger = logging.getLogger(__name__)

ALERT_SENDERS = [
    "linkedin.com",
    "naukri.com",
    "indeed.com",
    "instahyre.com",
    "wellfound.com",
    "foundit.in",
]

JOB_URL_REGEX = re.compile(
    r"https?://(?:www\.)?(?:linkedin\.com/jobs/view/[^\s\"'<>]+|naukri\.com/job-listings[^\s\"'<>]+|indeed\.com/(?:rc/clk|viewjob)[^\s\"'<>]+|boards\.greenhouse\.io/[^\s\"'<>]+|jobs\.lever\.co/[^\s\"'<>]+|jobs\.ashbyhq\.com/[^\s\"'<>]+)",
    re.IGNORECASE,
)


def _decode_str(val: str) -> str:
    if not val:
        return ""
    parts = decode_header(val)
    decoded = []
    for text, enc in parts:
        if isinstance(text, bytes):
            decoded.append(text.decode(enc or "utf-8", errors="replace"))
        else:
            decoded.append(str(text))
    return " ".join(decoded).strip()


def _fetch_job_alerts_sync(
    imap_host: str,
    username: str,
    password: str,
    max_emails: int = 25,
) -> List[Dict[str, Any]]:
    """
    Safely reads recent LinkedIn, Naukri, Indeed, and Wellfound job-alert emails
    via IMAP and extracts normalized job postings — zero scraping, zero ban risk.
    """
    extracted: List[Dict[str, Any]] = []
    mail = None
    try:
        mail = imaplib.IMAP4_SSL(imap_host, 993)
        mail.login(username.strip(), password.replace(" ", "").strip())
        mail.select("INBOX")

        status, msg_nums = mail.search(None, "ALL")
        if status != "OK" or not msg_nums or not msg_nums[0]:
            return []

        ids = msg_nums[0].split()[-max_emails:]
        for num in reversed(ids):
            try:
                res, data = mail.fetch(num, "(RFC822)")
                if res != "OK" or not data or not data[0]:
                    continue
                msg = email.message_from_bytes(data[0][1])
                sender = _decode_str(msg.get("From", "")).lower()
                subject = _decode_str(msg.get("Subject", ""))

                matched_source = next((s for s in ALERT_SENDERS if s in sender), None)
                if not matched_source:
                    continue

                body_text = ""
                if msg.is_multipart():
                    for part in msg.walk():
                        ctype = part.get_content_type()
                        if ctype in ("text/plain", "text/html"):
                            payload = part.get_payload(decode=True)
                            if payload:
                                body_text += "\n" + payload.decode(errors="replace")
                else:
                    payload = msg.get_payload(decode=True)
                    if payload:
                        body_text = payload.decode(errors="replace")

                urls = list(dict.fromkeys(JOB_URL_REGEX.findall(body_text)))
                source_name = matched_source.split(".")[0]

                for url in urls[:5]:
                    clean_title = re.sub(r"^(new jobs?:|job alert:)\s*", "", subject, flags=re.I).strip()
                    mapped = {
                        "title": clean_title[:120] or f"{source_name.title()} Alert Opportunity",
                        "company_name": f"{source_name.title()} Alert",
                        "location": "India / Remote",
                        "work_type": "remote" if "remote" in (subject + body_text[:600]).lower() else "on-site",
                        "description": f"Ingested from verified {source_name.title()} email alert: {subject}",
                        "application_url": url,
                    }
                    extracted.append(job_normalizer.normalize_job_dict(mapped, source=f"{source_name}_alert"))
            except Exception as inner_e:
                logger.debug(f"Skipping alert email {num}: {inner_e}")
    except Exception as e:
        logger.error(f"IMAP job-alert ingest failed: {e}")
        raise
    finally:
        if mail is not None:
            try:
                mail.logout()
            except Exception:
                pass
    return extracted


class EmailAlertIngestor:
    async def ingest_from_imap(
        self,
        username: str,
        password: str,
        imap_host: str = "imap.gmail.com",
        max_emails: int = 25,
    ) -> List[Dict[str, Any]]:
        return await asyncio.to_thread(
            _fetch_job_alerts_sync,
            imap_host,
            username,
            password,
            max_emails,
        )


email_alert_ingestor = EmailAlertIngestor()
