import os
import re
import html
import uuid
import asyncio
import tempfile
try:
    import fcntl
except ImportError:
    fcntl = None
import logging
import urllib.parse
import httpx
from typing import Optional, Dict, Any, Tuple
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.config import settings
from app.core.database import AsyncSessionLocal
from app.models.user import User
from app.models.profile import UserProfile, ResumeDocument
from app.models.job import JobPosting
from app.models.application import Application
from app.models.resume import TailoredResume
from app.services.ats_checker_service import ats_checker_service
from app.services.ats_optimizer import ats_optimizer
from app.services.email_service import email_service
from app.services.candidate_identity import load_candidate_identity
from app.services.email_composer_service import (
    compose_application_email,
    compose_application_email_sync,
)

from app.core.logging import setup_logger
logger = setup_logger("telegram_service")

TOKEN = settings.TELEGRAM_BOT_TOKEN
TELEGRAM_API = f"https://api.telegram.org/bot{TOKEN}"

GREETING_WORDS = {
    "hi", "hello", "hey", "hii", "hiii", "heyy", "heyyy", "hola",
    "namaste", "good morning", "good evening", "good afternoon", "greetings",
    "what's up", "whats up", "sup", "yo", "help", "who are you",
    "what can you do", "menu", "start", "info", "test", "how does this work"
}

def extract_connect_code(text: str) -> Optional[str]:
    """Extract a 5-8 digit dashboard connect code or AH-XXXXXX from any user input format."""
    raw = text.strip()
    
    # 1. /start <code> or /link <code> or /connect <code>
    m = re.match(r"^/(?:start|link|connect)\s+([A-Za-z0-9_-]{4,12})$", raw, re.I)
    if m:
        return m.group(1).strip()
        
    # 2. Pure 5 to 8 digit code (e.g. 526012, AH-526012, CONNECT-526012)
    m = re.match(r"^(?:AH-|CONNECT-|CODE\s*[:=-]?\s*)?([0-9]{5,8})$", raw, re.I)
    if m:
        return m.group(1).strip()
        
    # 3. Explicit keywords: "code: 526012", "code is 526012", "link 526012", "connect 526012"
    m = re.search(r"\b(?:code|link|connect|ah)(?:\s+is|\s*[:=-])?\s+([0-9]{5,8})\b", raw, re.I)
    if m:
        return m.group(1).strip()
        
    # 4. Anywhere with AH- prefix: AH-526012
    m = re.search(r"\bAH-([0-9]{5,8})\b", raw, re.I)
    if m:
        return m.group(1).strip()

    # 5. If the short message contains a standalone 6-digit number (e.g. "my code 526012" or "here is 526012")
    digits = re.findall(r"\b([0-9]{6})\b", raw)
    if len(digits) == 1 and len(raw) <= 30 and not any(kw in raw.lower() for kw in ["http", "salary", "inr", "rs"]):
        return digits[0]

    return None

def is_greeting_or_casual(text: str) -> bool:
    """Detect if the message is a casual greeting, conversational check, or help request."""
    clean = re.sub(r"[^\w\s]", "", text.strip().lower())
    if clean in GREETING_WORDS:
        return True
    for g in ["hi", "hello", "hey", "hii", "heyy", "good morning", "good evening", "good afternoon"]:
        if clean == g or clean.startswith(g + " "):
            return True
    return False

def is_job_post_or_link(text: str) -> Tuple[bool, str]:
    """
    Determines if text is a genuine job posting or career URL.
    Returns (is_valid, reason).
    STRICT RULE: Only triggers on actual URLs or structured posts containing a recruiter application email.
    Plain conversational text without a link or email is never treated as a job opportunity.
    """
    clean_text = text.strip()
    urls = re.findall(r'https?://[^\s<>"\')]+', clean_text)
    
    # 1. Any HTTP/HTTPS link is considered a job/career post share
    if urls:
        return True, "url"
        
    # 2. Contains recruiter application email and explicit hiring context
    emails = re.findall(r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+', clean_text)
    clean_emails = [e for e in emails if not any(x in e.lower() for x in ["example.com", "domain.com", "w3.org", "sentry.io", "github.com", "schema.org"])]
    if clean_emails:
        lower_text = clean_text.lower()
        if any(kw in lower_text for kw in ["hiring", "looking for", "role", "position", "opening", "devops", "cloud", "engineer", "sre", "linux", "drop your cv", "apply"]):
            return True, "email_lead"
        
    # Plain text without a URL or recruiter email must NOT trigger resume generation
    return False, "not_a_job"

def check_email_mx(email: str) -> Tuple[bool, str]:
    """Verify that the email domain actually has valid MX mail exchange records."""
    import dns.resolver
    try:
        domain = email.split('@')[-1].strip().lower()
        if not domain or any(x in domain for x in ["example.", "techemployer.", "test.", "domain."]):
            return False, "Placeholder or invalid domain"
        answers = dns.resolver.resolve(domain, 'MX')
        exchanges = [str(r.exchange).rstrip('.') for r in answers]
        if not exchanges or exchanges == ['.']:
            return False, "Domain does not accept email (Null MX)"
        return True, f"Verified MX: {exchanges[0]}"
    except Exception as e:
        return False, f"MX lookup failed: {e}"


class TelegramBotService:
    def __init__(self):
        self.is_running = False
        self._pending_otp_sessions: Dict[int, Dict[str, Any]] = {}
        self._career_drafts: Dict[str, Dict[str, Any]] = {}
        self._background_tasks: set = set()

    @staticmethod
    def _esc(val: Any) -> str:
        return html.escape(str(val or ""), quote=False)

    @staticmethod
    def _strip_html(text: str) -> str:
        clean = re.sub(r"</?(?:b|i|u|s|code|pre|strong|em|a)(?:\s+[^>]*)?>", "", text or "")
        return html.unescape(clean)

    def _spawn_background(self, coro, label: str = "tg_task"):
        task = asyncio.create_task(coro)
        # Hold a strong reference so Python's GC cannot drop running tasks mid-await
        self._background_tasks.add(task)
        def _on_done(t: asyncio.Task):
            self._background_tasks.discard(t)
            try:
                exc = t.exception()
                if exc:
                    logger.error(f"Telegram background task '{label}' failed: {exc}", exc_info=exc)
            except asyncio.CancelledError:
                logger.warning(f"Telegram background task '{label}' was cancelled cleanly.")
        task.add_done_callback(_on_done)
        return task

    def send_message(self, chat_id: int, text: str, reply_markup: Optional[dict] = None) -> dict:
        if not TOKEN:
            return {}
        url = f"{TELEGRAM_API}/sendMessage"
        safe_text = (text or "")[:4090]
        payload: Dict[str, Any] = {
            "chat_id": chat_id,
            "text": safe_text,
            "parse_mode": "HTML",
            "disable_web_page_preview": True
        }
        if reply_markup:
            payload["reply_markup"] = reply_markup
        try:
            with httpx.Client(timeout=12) as client:
                res = client.post(url, json=payload)
                if res.status_code != 200:
                    logger.warning(f"Telegram sendMessage HTTP {res.status_code} (chat={chat_id}): {res.text[:240]}")
                    if res.status_code == 400:
                        fallback_payload = {
                            "chat_id": chat_id,
                            "text": self._strip_html(safe_text)[:4090],
                            "disable_web_page_preview": True,
                        }
                        if reply_markup:
                            fallback_payload["reply_markup"] = reply_markup
                        res2 = client.post(url, json=fallback_payload)
                        if res2.status_code != 200:
                            logger.error(f"Telegram plain fallback HTTP {res2.status_code}: {res2.text[:240]}")
                        return res2.json()
                return res.json()
        except Exception as e:
            logger.error(f"Error sending Telegram message: {e}")
            return {}

    def answer_callback_query(self, callback_id: str, text: str = "") -> dict:
        if not TOKEN:
            return {}
        try:
            with httpx.Client(timeout=8) as client:
                res = client.post(
                    f"{TELEGRAM_API}/answerCallbackQuery",
                    json={"callback_query_id": callback_id, "text": text[:180]},
                )
                return res.json()
        except Exception:
            return {}

    def send_photo(self, chat_id: int, file_path: str, caption: str = "") -> dict:
        if not TOKEN or not os.path.exists(file_path):
            return {}
        url = f"{TELEGRAM_API}/sendPhoto"
        try:
            with open(file_path, "rb") as f:
                raw_bytes = f.read()
            files = {"photo": (os.path.basename(file_path), raw_bytes, "image/png")}
            data = {"chat_id": chat_id, "caption": (caption or "")[:1000], "parse_mode": "HTML"}
            with httpx.Client(timeout=25) as client:
                res = client.post(url, data=data, files=files)
                if res.status_code != 200:
                    logger.warning(f"Telegram sendPhoto HTTP {res.status_code}: {res.text[:240]}")
                    if res.status_code == 400:
                        files2 = {"photo": (os.path.basename(file_path), raw_bytes, "image/png")}
                        res2 = client.post(url, data={"chat_id": chat_id, "caption": self._strip_html(caption)[:1000]}, files=files2)
                        return res2.json()
                return res.json()
        except Exception as e:
            logger.error(f"Error sending Telegram photo: {e}")
            return {}

    def send_document(self, chat_id: int, file_path: str, caption: str = "") -> dict:
        if not TOKEN or not os.path.exists(file_path):
            return {}
        url = f"{TELEGRAM_API}/sendDocument"
        ext = os.path.splitext(file_path)[1].lower()
        mime = (
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            if ext == ".docx"
            else "application/pdf"
        )
        try:
            with open(file_path, "rb") as f:
                raw_bytes = f.read()
            files = {"document": (os.path.basename(file_path), raw_bytes, mime)}
            data = {"chat_id": chat_id, "caption": (caption or "")[:1000], "parse_mode": "HTML"}
            with httpx.Client(timeout=25) as client:
                res = client.post(url, data=data, files=files)
                if res.status_code != 200:
                    logger.warning(f"Telegram sendDocument HTTP {res.status_code}: {res.text[:240]}")
                    if res.status_code == 400:
                        files2 = {"document": (os.path.basename(file_path), raw_bytes, mime)}
                        res2 = client.post(url, data={"chat_id": chat_id, "caption": self._strip_html(caption)[:1000]}, files=files2)
                        return res2.json()
                return res.json()
        except Exception as e:
            logger.error(f"Error sending Telegram document: {e}")
            return {}

    async def get_user_by_chat_id(self, chat_id: int) -> Optional[User]:
        async with AsyncSessionLocal() as db:
            query = select(User).where(User.telegram_chat_id == str(chat_id))
            return (await db.execute(query)).scalars().first()

    async def link_account_with_code(self, chat_id: int, code: str) -> Tuple[bool, str]:
        code_clean = code.strip().upper().replace("CONNECT-", "").replace("AH-", "").replace("CODE:", "").strip()
        async with AsyncSessionLocal() as db:
            query = select(User).where(
                (User.telegram_verify_code == code_clean) | 
                (User.telegram_verify_code == f"AH-{code_clean}")
            )
            user = (await db.execute(query)).scalars().first()
            if not user:
                return False, (
                    "❌ <b>Invalid or Expired Connect Code</b>\n\n"
                    "Please get your current 6-digit connect code from your dashboard:\n"
                    "👉 <code>http://103.135.121.152:5443/telegram</code>\n\n"
                    "Then enter your code here (e.g. <code>526012</code>)."
                )

            # Unlink any other user record that had this chat_id previously
            other_users = (await db.execute(select(User).where(User.telegram_chat_id == str(chat_id)))).scalars().all()
            for u in other_users:
                u.telegram_chat_id = None

            user.telegram_chat_id = str(chat_id)
            user.telegram_verify_code = None
            await db.commit()
            return True, (
                f"✅ <b>Account Successfully Connected!</b>\n\n"
                f"Welcome, <b>{user.full_name}</b> (<code>{user.email}</code>)!\n\n"
                f"Your Telegram is now linked to your JobOrbit account.\n\n"
                f"📌 <b>What you can send here:</b>\n"
                f"• <b>Any Career / Job URL</b> → Opens website, clicks Apply, fills all textboxes &amp; cover letter, checks 85% ATS rule, and submits or exports a DOCX Audit Report.\n"
                f"• <b>Recruiter Email Lead</b> → Drafts a tailored pitch with 1-click SMTP dispatch.\n\n"
                f"💡 Type <code>/signout</code> anytime to switch to another account!"
            )

    async def unlink_account(self, chat_id: int) -> str:
        self._pending_otp_sessions.pop(chat_id, None)
        async with AsyncSessionLocal() as db:
            query = select(User).where(User.telegram_chat_id == str(chat_id))
            users = (await db.execute(query)).scalars().all()
            if users:
                emails = [u.email for u in users if u.email]
                for u in users:
                    for did in [k for k, v in self._career_drafts.items() if v.get("user_id") == u.id]:
                        self._career_drafts.pop(did, None)
                    u.telegram_chat_id = None
                await db.commit()
                acct = f" (<code>{', '.join(emails)}</code>)" if emails else ""
                return (
                    f"🔓 <b>Signed Out Successfully!</b>\n\n"
                    f"Your Telegram chat has been disconnected from{acct}.\n\n"
                    f"👉 <b>To sign in with another account:</b>\n"
                    f"1️⃣ Log into that account at <code>http://103.135.121.152:5443/telegram</code>\n"
                    f"2️⃣ Click <b>Generate Connect Code</b>\n"
                    f"3️⃣ Send the 6-digit code here (e.g. <code>/link 123456</code> or tap the connect link)."
                )
            return (
                "ℹ️ No account is currently linked to this Telegram chat.\n\n"
                "Open <code>http://103.135.121.152:5443/telegram</code> to generate a Connect Code and sign in."
            )

    async def register_bot_commands(self):
        if not TOKEN:
            return
        commands = [
            {"command": "start", "description": "Check linked account & usage guide"},
            {"command": "status", "description": "View active signed-in account"},
            {"command": "signout", "description": "Sign out and switch to another account"},
            {"command": "unlink", "description": "Disconnect Telegram from current account"},
            {"command": "backdoor", "description": "View startup founder outreach leads"},
            {"command": "email", "description": "Force recruiter email pitch mode"},
        ]
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                await client.post(f"{TELEGRAM_API}/setMyCommands", json={"commands": commands})
        except Exception as e:
            logger.debug(f"setMyCommands failed: {e}")

    async def download_telegram_photo(self, file_id: str) -> Optional[bytes]:
        """Download high-resolution photo from Telegram Bot API."""
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                res = await client.get(f"{TELEGRAM_API}/getFile", params={"file_id": file_id})
                if res.status_code == 200:
                    file_path = res.json().get("result", {}).get("file_path")
                    if file_path:
                        img_res = await client.get(f"https://api.telegram.org/file/bot{TOKEN}/{file_path}")
                        if img_res.status_code == 200:
                            return img_res.content
        except Exception as e:
            logger.error(f"Error downloading photo {file_id}: {e}")
        return None

    def extract_text_from_image_bytes(self, img_bytes: bytes) -> str:
        """Run OCR on image bytes using pytesseract."""
        try:
            import io
            from PIL import Image
            import pytesseract
            img = Image.open(io.BytesIO(img_bytes))
            text = pytesseract.image_to_string(img)
            return text.strip()
        except Exception as e:
            logger.error(f"Error extracting text from image with OCR: {e}")
            return ""

    def generate_jd_tailored_pitch(
        self,
        job_title: str,
        company_name: str,
        description: str,
        identity: Optional[Dict[str, Any]] = None,
    ) -> Tuple[str, str]:
        """Composes a role-adaptive, non-templated application pitch grounded in real candidate facts."""
        return compose_application_email_sync(
            identity=identity or {},
            job_title=job_title,
            company_name=company_name,
            description=description,
            channel_hint="telegram",
        )

    async def extract_job_info_from_text(self, text: str) -> Dict[str, Any]:
        """Parser to extract Company, Role, Recruiter Email, Experience, and Apply Links from post/message, with web scraping & LinkedIn intelligence."""
        import html
        from bs4 import BeautifulSoup
        from app.models.linkedin_post import LinkedInPost
        from app.services.linkedin_lead_service import VERIFIED_RECRUITER_POSTS

        lines = [l.strip() for l in text.split("\n") if l.strip()]
        
        # 1. Direct Emails from message text with clean boundary trimming
        raw_email_matches = re.findall(r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+', text)
        clean_emails = []
        for em in raw_email_matches:
            # Strip trailing common concatenated words (e.g. vnurt.comwith -> vnurt.com)
            m = re.search(r'([a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z]{2,10})', em)
            if m:
                clean_e = m.group(1).rstrip('.,;:()[]"\'')
                clean_e = re.sub(r'(?:with|subject|and|for|or|at|pls|please)$', '', clean_e, flags=re.I).strip('.,;()[]"\'')
                if clean_e and not any(x in clean_e.lower() for x in ["example.com", "domain.com", "w3.org", "sentry.io", "github.com", "schema.org"]):
                    if clean_e not in clean_emails:
                        clean_emails.append(clean_e)
        
        # 2. URLs
        urls = re.findall(r'https?://[^\s<>"\')]+', text)
        apply_links = [u for u in urls if any(k in u.lower() for k in ["linkedin.com", "lever.co", "greenhouse.io", "ashbyhq", "naukri", "apply", "careers", "job"])]
        if not apply_links and urls:
            apply_links = urls

        # 3. Experience parsing
        exp_min = 0
        exp_max = 2
        exp_match = re.search(r'(?:exp|experience)\s*[:\-]?\s*(\d+)\s*(?:–|-|to)\s*(\d+)\s*(?:yrs|years|yr)?', text, re.I)
        if exp_match:
            try:
                exp_min = int(exp_match.group(1))
                exp_max = int(exp_match.group(2))
            except Exception:
                pass
        else:
            single_exp = re.search(r'(?:exp|experience)\s*[:\-]?\s*(\d+)\+?\s*(?:yrs|years|yr)?', text, re.I)
            if single_exp:
                try:
                    exp_min = int(single_exp.group(1))
                    exp_max = exp_min + 2
                except Exception:
                    pass
        
        # 4. Default Role & Company
        role = "Cloud & DevOps Engineer"
        company = "Tech Employer"
        description = text

        # If a direct job URL was provided, fetch & resolve metadata
        if apply_links:
            target_url = apply_links[0]
            clean_target = target_url.split("?")[0].rstrip("/")
            
            # A. Check DB / Verified Recruiter Posts first
            try:
                async with AsyncSessionLocal() as db:
                    stmt = select(LinkedInPost).where(
                        or_(
                            LinkedInPost.post_url == target_url,
                            LinkedInPost.post_url == clean_target,
                            LinkedInPost.post_url.contains(clean_target),
                            target_url.contains(LinkedInPost.post_urn)
                        )
                    )
                    db_post = (await db.execute(stmt)).scalars().first()
                    if db_post:
                        role = db_post.extracted_job_title or role
                        company = db_post.company_name or company
                        description = db_post.post_content or description
                        if db_post.extracted_email and db_post.extracted_email not in clean_emails:
                            clean_emails.insert(0, db_post.extracted_email)
                        if db_post.extracted_application_url:
                            apply_links.insert(0, db_post.extracted_application_url)
            except Exception as dbe:
                logger.debug(f"DB post lookup skipped: {dbe}")

            # Also check verified recruiter posts array
            if role == "Cloud & DevOps Engineer" or not clean_emails:
                for vp in VERIFIED_RECRUITER_POSTS:
                    if vp.get("urn") in target_url or vp.get("post_url") in target_url or clean_target in vp.get("post_url", ""):
                        role = vp.get("extracted_job_title") or role
                        company = vp.get("company_name") or company
                        description = vp.get("post_content") or description
                        if vp.get("extracted_email") and vp.get("extracted_email") not in clean_emails:
                            clean_emails.insert(0, vp.get("extracted_email"))
                        if vp.get("extracted_application_url"):
                            apply_links.insert(0, vp.get("extracted_application_url"))
                        break

            # B. If not in DB, live fetch the page over HTTP with real browser headers
            if description == text or not clean_emails or company == "Tech Employer":
                try:
                    headers = {
                        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                        "Accept-Language": "en-US,en;q=0.9"
                    }
                    async with httpx.AsyncClient(timeout=8.0, follow_redirects=True, headers=headers) as client:
                        page_resp = await client.get(target_url)
                        if page_resp.status_code == 200:
                            page_html = page_resp.text
                            soup = BeautifulSoup(page_html, "html.parser")

                            # 1. Extract all emails from page content
                            found_emails = re.findall(r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+', page_html)
                            for fe in found_emails:
                                m = re.search(r'([a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z]{2,10})', fe)
                                if m:
                                    fe_clean = m.group(1).rstrip('.,;:()[]"\'')
                                    fe_clean = re.sub(r'(?:with|subject|and|for|or|at|pls|please)$', '', fe_clean, flags=re.I).strip('.,;()[]"\'')
                                    if fe_clean and not any(x in fe_clean.lower() for x in ["example.com", "domain.com", "w3.org", "sentry.io", "github.com", "schema.org", "linkedin.com"]):
                                        if fe_clean not in clean_emails:
                                            clean_emails.append(fe_clean)

                            # 2. Extract Title and Company
                            if "linkedin.com" in target_url:
                                title_tag = soup.find('h2', class_=re.compile(r'top-card-layout__title|topcard__title'))
                                comp_tag = soup.find('a', class_=re.compile(r'topcard__org-name-link|topcard__flavor'))
                                if title_tag:
                                    role = title_tag.get_text(strip=True)
                                if comp_tag:
                                    company = comp_tag.get_text(strip=True)

                            # If still defaults, check page title
                            if role == "Cloud & DevOps Engineer" or company == "Tech Employer":
                                title_m = soup.title.string if soup.title else ""
                                if not title_m:
                                    og_t = soup.find("meta", property="og:title")
                                    title_m = og_t["content"] if og_t and og_t.get("content") else ""
                                if title_m:
                                    page_title = html.unescape(title_m).strip()
                                    if " at " in page_title:
                                        parts = page_title.split(" at ")
                                        role = parts[0].strip()[:60]
                                        company = parts[1].split("—")[0].split("|")[0].split("-")[0].strip()[:40]
                                    elif " - " in page_title:
                                        parts = page_title.split(" - ")
                                        if len(parts) >= 2:
                                            role = parts[0].strip()[:60]
                                            company = parts[1].split("|")[0].strip()[:40]
                                    elif " | " in page_title:
                                        parts = page_title.split(" | ")
                                        if len(parts) >= 2:
                                            role = parts[0].strip()[:60]
                                            company = parts[1].strip()[:40]

                            # 3. Extract Full Job Description content
                            desc_elem = soup.find('div', class_=re.compile(r'description|show-more-less-html|decoratedJobPosting'))
                            if desc_elem:
                                extracted_desc = desc_elem.get_text('\n', strip=True)
                                if len(extracted_desc) > 80:
                                    description = extracted_desc
                            else:
                                main_elem = soup.find('main') or soup.find('article') or soup.find('body')
                                if main_elem:
                                    extracted_text = main_elem.get_text('\n', strip=True)
                                    if len(extracted_text) > 120:
                                        description = extracted_text[:3500]
                except Exception as e:
                    logger.debug(f"Live URL scraping fallback: {e}")

        # Intelligent Headline & Role Detection from text lines
        FORBIDDEN_COMPANIES = {
            "we are hiring", "we're hiring", "we’re hiring", "hiring", "hiring alert",
            "urgent requirement", "immediate joiners", "bangalore", "mumbai", "pune",
            "delhi", "hyderabad", "india", "remote", "hybrid", "devops", "cloud",
            "engineer", "tech employer", "company", "full-time", "contract", "permanent",
            "experienced", "freshers", "interview", "location", "job opportunity",
            "looking for", "exp 3-5 yrs", "exp 0-2 yrs", "face-to-face"
        }

        # Check for role in text lines (ignoring URLs and hashtag lines completely)
        PROMOTIONAL_SLOGANS = [
            "build your future", "future in", "career in", "transform your",
            "grow your career", "unlock your", "career opportunity", "walk in", "walk-in",
            "immediate hiring", "urgent opening", "urgent requirement", "we are hiring",
            "we're hiring", "hiring now", "hiring alert", "looking for talented", "join our team",
            "great opportunity", "opening for", "openings for"
        ]

        detected_role = None
        for l in lines:
            if l.startswith("http://") or l.startswith("https://") or l.startswith("#") or "#" in l:
                continue
            # Strip emojis
            clean_l = re.sub(r'[\U00010000-\U0010ffff]|[\u2600-\u27bf]', '', l).strip()
            # Split pipe or dash separated headline chunks
            chunks = [c.strip() for c in re.split(r'\||—|-', clean_l) if c.strip()]
            for ch in chunks:
                ch_clean = re.sub(r'^(?:we[\'’]?re\s+hiring|we\s+are\s+hiring|hiring\s+now|hiring\s+alert|urgent\s+requirement|looking\s+for|role\s*:?|position\s*:?)\s*[:\-]?\s*', '', ch, flags=re.I).strip(' -:|•#!')
                ch_clean = " ".join(ch_clean.replace("\r", " ").replace("\n", " ").split())
                ch_lower = ch_clean.lower()

                # Skip promotional slogans so slogans never become job titles
                if any(s in ch_lower for s in PROMOTIONAL_SLOGANS):
                    continue

                if any(r in ch_lower for r in ["devops", "cloud engineer", "linux administrator", "linux engineer", "sre", "platform engineer", "systems engineer", "aws engineer", "cloud support", "infrastructure engineer"]):
                    if len(ch_clean.split()) <= 6 and ch_clean.lower() not in FORBIDDEN_COMPANIES:
                        if not any(ch_clean.lower().startswith(x) for x in ["1-", "2-", "3-", "exp", "core"]):
                            detected_role = ch_clean
                            break
            if detected_role:
                break

        if detected_role:
            role = detected_role

        # If role is still default or a URL, check URL slug
        if role.startswith("http") or role == "Cloud & DevOps Engineer":
            if apply_links:
                target_url = apply_links[0]
                li_m = re.search(r'/jobs/view/([a-zA-Z0-9-]+?)(?:-at-([a-zA-Z0-9-]+))?(?:-(\d+))?/?(?:\?|$)', target_url)
                if li_m:
                    role = li_m.group(1).replace('-', ' ').title()
                    if li_m.group(2) and (company == "Tech Employer" or not company):
                        company = re.sub(r'\b\d+\b', '', li_m.group(2)).replace('-', ' ').strip().title()

        # Sanitize role: strip newlines, hashtags, headlines, trailing symbols
        role = re.sub(r'[\r\n]+', ' ', role)
        role = re.sub(r'#[A-Za-z0-9_]+', '', role)
        role = re.sub(r'(?i)build\s+your\s+future\s+(?:in\s+)?|we[\'’]?re\s+hiring|we\s+are\s+hiring|hiring\s+now|urgent\s+requirement', '', role).strip(' |-:•#!')
        role = " ".join(role.split())

        # If role is still slogan-heavy or long, normalize to canonical target role
        role_lower = role.lower()
        if any(sl in role_lower for sl in ["build your future", "future in", "career in", "join our"]) or len(role) > 40:
            if "devops" in role_lower:
                role = "Junior DevOps Engineer"
            elif "cloud" in role_lower:
                role = "Cloud Infrastructure Engineer"
            elif "linux" in role_lower:
                role = "Linux Administrator"
            elif "sre" in role_lower:
                role = "Site Reliability Engineer"
            else:
                role = "DevOps Engineer"

        if not role or len(role) < 3:
            role = "DevOps Engineer"

        # Company Extraction with strict blacklist against headlines and personal names
        detected_company = None

        # A. Check headline pipe chunks (e.g. "We’re Hiring: DevOps Engineer | InnovationM")
        for l in lines:
            if "|" in l or "—" in l:
                parts = [p.strip() for p in re.split(r'\||—', l) if p.strip()]
                for p in parts:
                    p_clean = re.sub(r'^(?:we[\'’]?re\s+hiring|hiring\s*:\s*)', '', p, flags=re.I).strip(' :•-#')
                    if p_clean and not any(r in p_clean.lower() for r in ["devops", "cloud", "engineer", "we are", "hiring", "exp"]):
                        if len(p_clean.split()) <= 4 and len(p_clean) >= 2:
                            detected_company = p_clean
                            break
            if detected_company:
                break

        # B. Check explicit company keywords in lines (ignoring lines containing email addresses!)
        if not detected_company:
            for l in lines:
                if "@" in l or l.startswith("http://") or l.startswith("https://") or l.startswith("#"):
                    continue
                m = re.search(r'\b(?:at|company\s*:|hiring\s+at|join)\s+([A-Za-z0-9\s&.-]{2,30})\b', l, re.I)
                if m:
                    c_cand = m.group(1).strip().rstrip('.,;:!?')
                    if c_cand.lower() not in FORBIDDEN_COMPANIES and not any(h in c_cand.lower() for h in ["we're", "we are", "hiring", "devops", "cloud", "the", "our"]):
                        detected_company = c_cand
                        break

        # C. Deduce company from email domain if still unknown (e.g. samriddhi.sharma@innovationm.com -> InnovationM)
        if (not detected_company or detected_company == "Tech Employer" or detected_company.lower() in FORBIDDEN_COMPANIES) and clean_emails:
            domain = clean_emails[0].split("@")[-1].split(".")[0]
            if domain.lower() not in ["gmail", "yahoo", "outlook", "hotmail", "proton", "icloud", "example", "test"]:
                if domain.lower() == "innovationm":
                    detected_company = "InnovationM"
                else:
                    detected_company = domain.title()

        if detected_company:
            company = detected_company

        # Author name is saved ONLY as recruiter_author, never used as company name
        author_match = re.search(r'([A-Za-z\s]+)[\'’]s\s+Post', text)
        recruiter_author = author_match.group(1).strip() if author_match else None

        return {
            "title": role,
            "company_name": company,
            "emails": clean_emails,
            "apply_links": apply_links if apply_links else urls,
            "description": description,
            "exp_min": exp_min,
            "exp_max": exp_max,
            "recruiter_author": recruiter_author
        }

    def _present_career_ready_draft(self, user: User, chat_id: int, career_url: str, res: Dict[str, Any]):
        from app.services.career_link_applier import SCREENSHOT_DIR

        shot_name = res.get("screenshot_filename")
        shot_path = os.path.join(SCREENSHOT_DIR, os.path.basename(shot_name)) if shot_name else None
        fields = res.get("fields") or []
        ats_check = res.get("ats_check") or {}
        ats_score = ats_check.get("ats_score", 0)
        rec_type = res.get("recommended_resume_type", "auto")

        draft_id = uuid.uuid4().hex[:12]
        self._career_drafts[draft_id] = {
            "user_id": user.id,
            "url": res.get("url") or career_url,
            "fields": fields,
            "cover_letter": res.get("cover_letter", ""),
            "resume_type": rec_type,
            "job_id": res.get("job_id"),
            "job_title": res.get("job_title", ""),
            "company_name": res.get("company_name", ""),
        }

        if shot_path and os.path.exists(shot_path):
            self.send_photo(
                chat_id,
                shot_path,
                caption=f"📸 Inspected Career Form: {res.get('job_title')} @ {res.get('company_name')}",
            )

        preview_lines = []
        for idx, f in enumerate(fields[:12], 1):
            lbl_s = self._esc((f.get("label") or "")[:38])
            val_str = self._esc(str(f.get("value") or "").replace("\n", " ")[:45])
            preview_lines.append(f"{idx}. <b>{lbl_s}</b>: <code>{val_str or '(blank)'}</code>")
        if len(fields) > 12:
            preview_lines.append(f"<i>...and {len(fields) - 12} more controls ready to fill</i>")

        open_url = str(res.get("url") or career_url or "").strip()
        workbench_url = f"http://103.135.121.152:5443/career-apply?url={urllib.parse.quote(open_url)}"
        kb_rows = [
            [
                {"text": "🧪 Dry Run + Audit DOCX", "callback_data": f"career_dry:{draft_id}"},
                {"text": "🚀 Fill All & Submit Live", "callback_data": f"career_submit:{draft_id}"},
            ],
            [
                {"text": "✏️ Edit Answers in Web UI", "url": workbench_url},
            ]
        ]
        if open_url.startswith(("http://", "https://")):
            kb_rows[1].append({"text": "🌐 Open Career Page", "url": open_url})
        inline_keyboard = {"inline_keyboard": kb_rows}

        msg_body = (
            f"✅ <b>Career Application Form Ready!</b>\n"
            f"<b>Company:</b> {self._esc(res.get('company_name'))}\n"
            f"<b>Role:</b> {self._esc(res.get('job_title'))}\n"
            f"<b>Portal:</b> {self._esc(res.get('portal_type'))} (<code>{self._esc(res.get('domain'))}</code>)\n"
            f"<b>ATS Score:</b> <b>{ats_score}%</b> → "
            f"{'AI-Tailored ATS Resume (&lt;85%)' if ats_check.get('needs_tailoring') else 'Original Master Resume (≥85%)'}\n"
            f"<b>Controls Found:</b> {len(fields)} form boxes + Tailored Cover Letter\n\n"
            f"📋 <b>Pre-Filled Preview:</b>\n" + "\n".join(preview_lines) + "\n\n"
            f"<i>Tap <b>Dry Run + Audit DOCX</b> to test-fill &amp; inspect the Word report, or <b>Fill All &amp; Submit Live</b> to submit on the website.</i>"
        )
        self.send_message(chat_id, msg_body, reply_markup=inline_keyboard)

    def _present_career_submit_outcome(self, chat_id: int, draft_id: Optional[str], url: str, res: Dict[str, Any], dry_run: bool = False):
        from app.services.career_link_applier import SCREENSHOT_DIR, AUDIT_DIR

        if res.get("status") == "captcha_required":
            cap_name = res.get("captcha_image_filename") or res.get("screenshot_filename")
            cap_path = os.path.join(SCREENSHOT_DIR, os.path.basename(cap_name)) if cap_name else None
            if cap_path and os.path.exists(cap_path):
                self.send_photo(
                    chat_id,
                    cap_path,
                    caption=f"🧩 Visual CAPTCHA on {self._esc(res.get('company_name') or 'Career Portal')}",
                )
            self._pending_otp_sessions[chat_id] = {
                "challenge_type": "captcha",
                "session_id": res.get("challenge_session_id"),
                "action": "submit",
                "draft_id": draft_id,
                "dry_run": dry_run,
                "url": url,
            }
            self.send_message(
                chat_id,
                f"🧩 <b>CAPTCHA Verification Needed ({self._esc(res.get('company_name'))})</b>\n\n"
                f"{self._esc(res.get('message'))}\n\n"
                f"👉 <b>Reply with the exact CAPTCHA characters</b> above within 3 minutes (e.g. <code>a7X9k</code> or <code>/captcha a7X9k</code>) to enter them live &amp; finish submitting!\n"
                f"<i>(Type <code>/cancel</code> to abort.)</i>"
            )
            return

        if res.get("status") == "otp_required":
            shot_name = res.get("screenshot_filename")
            shot_path = os.path.join(SCREENSHOT_DIR, os.path.basename(shot_name)) if shot_name else None
            if shot_path and os.path.exists(shot_path):
                self.send_photo(chat_id, shot_path, caption="🔐 Career Portal Email OTP Prompt")
            self._pending_otp_sessions[chat_id] = {
                "challenge_type": "otp",
                "session_id": res.get("challenge_session_id"),
                "action": "submit",
                "draft_id": draft_id,
                "dry_run": dry_run,
                "url": url,
            }
            self.send_message(
                chat_id,
                f"🔐 <b>Email OTP Verification Required</b>\n\n"
                f"{self._esc(res.get('message'))}\n\n"
                f"👉 Reply with your 4–8 digit OTP code here within 3 minutes to complete submission."
            )
            return

        shot_name = res.get("screenshot_filename")
        if shot_name:
            shot_path = os.path.join(SCREENSHOT_DIR, os.path.basename(shot_name))
            if os.path.exists(shot_path):
                self.send_photo(
                    chat_id,
                    shot_path,
                    caption=f"📸 Verification Screenshot ({self._esc(res.get('pipeline_stage'))})",
                )

        audit_name = res.get("audit_doc_filename")
        if audit_name:
            audit_path = os.path.join(AUDIT_DIR, os.path.basename(audit_name))
            if os.path.exists(audit_path):
                self.send_document(
                    chat_id,
                    audit_path,
                    caption="📑 Fill Audit Report (.docx) — Every option, cover letter &amp; screenshot",
                )

        field_results = res.get("field_results") or []
        ok_count = sum(
            1 for fr in field_results
            if not str(fr.get("fill_status", "")).startswith(("SKIPPED", "FAILED"))
        )
        msg_text_l = str(res.get("message") or "").lower()
        stopped_on_challenge = res.get("status") != "applied" and any(
            k in msg_text_l for k in ("captcha", "turnstile", "cloudflare", "verify you are human", "verification gate", "verification check", "challenge")
        )
        if res.get("status") == "applied":
            header = "✅ <b>Application Submitted Live!</b>"
            next_step = "👉 Review the attached <b>.docx Audit Report</b> and confirmation screenshot above."
        elif stopped_on_challenge:
            header = "⚠️ <b>Form Filled — Stopped Before Submit (CAPTCHA Verification Needed)</b>"
            next_step = (
                "ℹ️ <i>This site uses an interactive checkbox/puzzle widget (e.g. Google reCAPTCHA / Turnstile) "
                "instead of a plain text CAPTCHA box, so automation cannot fill or bypass it. "
                "All other fields &amp; resume were verified cleanly in the attached DOCX &amp; screenshot — tap below to open the portal and complete the CAPTCHA + Submit in your browser.</i>"
            )
        else:
            header = "📋 <b>Career Form Execution Complete (Not Yet Submitted)</b>"
            next_step = "👉 Review the attached <b>.docx Audit Report</b> and verification screenshot above!"

        kb_rows = []
        open_url = str(res.get("url") or url or "").strip()
        if stopped_on_challenge and open_url.startswith(("http://", "https://")):
            kb_rows.append([{"text": "🌐 Open Career Page to Complete CAPTCHA & Submit", "url": open_url}])
        reply_markup = {"inline_keyboard": kb_rows} if kb_rows else None

        self.send_message(
            chat_id,
            f"{header}\n\n"
            f"<b>Company:</b> {self._esc(res.get('company_name'))}\n"
            f"<b>Role:</b> {self._esc(res.get('job_title'))}\n"
            f"<b>Pipeline Stage:</b> {self._esc(res.get('pipeline_stage'))}\n"
            f"<b>Resume Attached:</b> {self._esc(res.get('resume_used'))}\n"
            f"<b>Fields Populated:</b> {ok_count} / {len(field_results)}\n\n"
            f"{self._esc(res.get('message'))}\n\n"
            f"{next_step}",
            reply_markup=reply_markup,
        )

    async def process_career_link_message(
        self,
        user: User,
        chat_id: int,
        career_url: str,
        otp_code: Optional[str] = None,
        auto_submit: bool = True,
    ):
        """
        Dedicated Career Link Website Application flow for Telegram.
        Opens the link in Playwright, clicks Apply button if on a JD page, inspects all form boxes,
        handles login/signup (unified Default Password) + OTP, and by default automatically fills
        all controls, uploads resume/cover letter, and submits live (with no extra tap required)
        unless paused on a human-only gate (OTP or visual CAPTCHA) or `/dry <url>` is requested.
        NEVER triggers email outreach pitches or Gmail/SMTP recruiter mail workflows.
        """
        from app.services.career_link_applier import career_link_applier, SCREENSHOT_DIR

        logger.info(f"Starting career link workflow chat={chat_id} auto_submit={auto_submit} url={career_url[:120]}")
        await asyncio.to_thread(
            self.send_message,
            chat_id,
            (
                f"🚀 <b>Career Link Auto-Apply Mode</b>\n"
                f"Opening portal, applying ATS 85% rule, auto-filling every form field &amp; cover letter, "
                f"and submitting directly (no manual confirmation tap needed unless a CAPTCHA/OTP blocks)...\n"
                f"<code>{self._esc(career_url)}</code>\n"
                f"<i>(Prefix <code>/dry</code> before a link anytime if you only want a preview first.)</i>"
                if auto_submit
                else f"🧪 <b>Career Link Preview Mode (/dry)</b>\n"
                f"Opening website in headless browser, clicking Apply button if needed, "
                f"checking ATS score (85% rule), and preparing draft preview...\n"
                f"<code>{self._esc(career_url)}</code>"
            ),
        )

        try:
            async with AsyncSessionLocal() as db:
                prof_query = (
                    select(UserProfile)
                    .where(UserProfile.user_id == user.id)
                    .options(
                        selectinload(UserProfile.skills),
                        selectinload(UserProfile.experiences),
                        selectinload(UserProfile.educations),
                        selectinload(UserProfile.certifications),
                    )
                )
                profile = (await db.execute(prof_query)).scalars().first()
                if not profile:
                    await asyncio.to_thread(self.send_message, chat_id, "⚠️ Profile not found. Upload your resume in the web dashboard first.")
                    return

                res = await asyncio.wait_for(
                    career_link_applier.inspect_career_link(
                        db=db,
                        user=user,
                        profile=profile,
                        url=career_url,
                        auto_create_account=True,
                        otp_code=otp_code,
                    ),
                    timeout=110.0,
                )
                logger.info(
                    f"Career link inspection finished chat={chat_id} status={res.get('status')} domain={res.get('domain')}"
                )

                shot_name = res.get("screenshot_filename")
                shot_path = os.path.join(SCREENSHOT_DIR, os.path.basename(shot_name)) if shot_name else None

                if res.get("status") == "otp_required":
                    self._pending_otp_sessions[chat_id] = {
                        "challenge_type": "otp",
                        "session_id": res.get("challenge_session_id"),
                        "action": "inspect",
                        "auto_submit": auto_submit,
                        "url": res.get("url") or career_url,
                    }
                    if shot_path and os.path.exists(shot_path):
                        await asyncio.to_thread(self.send_photo, chat_id, shot_path, "🔐 Career Portal Email OTP Prompt")
                    await asyncio.to_thread(
                        self.send_message,
                        chat_id,
                        f"🔐 <b>Email OTP Verification Required ({self._esc(res.get('domain'))})</b>\n\n"
                        f"{self._esc(res.get('message'))}\n\n"
                        f"👉 <b>Reply with your 4–8 digit OTP code</b> right here within 3 minutes (e.g. <code>482910</code> or <code>/otp 482910</code>) to verify and continue.",
                    )
                    return

                if res.get("status") != "ready":
                    if shot_path and os.path.exists(shot_path):
                        await asyncio.to_thread(self.send_photo, chat_id, shot_path, "⚠️ Career Portal State")
                    await asyncio.to_thread(
                        self.send_message,
                        chat_id,
                        f"⚠️ <b>Paused on Career Portal ({self._esc(res.get('domain'))})</b>\n\n"
                        f"{self._esc(res.get('message'))}\n\n"
                        f"👉 You can review or complete this step in the Career Link workbench:\n"
                        f"<code>http://103.135.121.152:5443/career-apply?url={urllib.parse.quote(res.get('url') or career_url)}</code>",
                    )
                    return

                if not auto_submit:
                    await asyncio.to_thread(self._present_career_ready_draft, user, chat_id, career_url, res)
                    return

                # Direct 1-step autonomous execution: fill all inspected controls & submit live right away
                draft_id = uuid.uuid4().hex[:12]
                fields = res.get("fields") or []
                rec_type = res.get("recommended_resume_type", "auto")
                target_url = res.get("url") or career_url
                await asyncio.to_thread(
                    self.send_message,
                    chat_id,
                    f"⚙️ <b>Form Inspected ({len(fields)} fields)</b> for <b>{self._esc(res.get('job_title'))}</b> @ <b>{self._esc(res.get('company_name'))}</b>\n"
                    f"Filling all answers, attaching PDFs &amp; submitting now...",
                )
                self._career_drafts[draft_id] = {
                    "user_id": user.id,
                    "url": target_url,
                    "fields": fields,
                    "cover_letter": res.get("cover_letter", ""),
                    "resume_type": rec_type,
                    "job_id": res.get("job_id"),
                    "job_title": res.get("job_title", ""),
                    "company_name": res.get("company_name", ""),
                }
                submit_res = await asyncio.wait_for(
                    career_link_applier.submit_career_link(
                        db=db,
                        user=user,
                        profile=profile,
                        url=target_url,
                        fields=fields,
                        cover_letter=res.get("cover_letter", ""),
                        resume_type=rec_type,
                        job_id=res.get("job_id"),
                        job_title=res.get("job_title", ""),
                        company_name=res.get("company_name", ""),
                        auto_create_account=True,
                        otp_code=otp_code,
                        dry_run=False,
                    ),
                    timeout=150.0,
                )
                await asyncio.to_thread(self._present_career_submit_outcome, chat_id, draft_id, target_url, submit_res, False)
        except asyncio.TimeoutError:
            logger.error(f"Career link inspection timed out after 110s chat={chat_id} url={career_url}")
            await asyncio.to_thread(
                self.send_message,
                chat_id,
                f"⏱️ <b>Career Portal Timed Out (110s)</b>\n"
                f"The website took too long to respond: <code>{self._esc(career_url)}</code>\n\n"
                f"👉 You can retry or open it in the web workbench: <code>http://103.135.121.152:5443/career-apply?url={urllib.parse.quote(career_url)}</code>",
            )
        except Exception as exc:
            logger.error(f"Career link Telegram inspection error: {exc}", exc_info=True)
            await asyncio.to_thread(
                self.send_message,
                chat_id,
                f"⚠️ <b>Could not inspect career link:</b>\n{self._esc(str(exc)[:220])}",
            )

    async def execute_career_draft(
        self,
        user: User,
        chat_id: int,
        draft_id: str,
        dry_run: bool = False,
        otp_code: Optional[str] = None,
    ):
        from app.services.career_link_applier import career_link_applier

        draft = self._career_drafts.get(draft_id)
        if not draft or draft.get("user_id") != user.id:
            self.send_message(chat_id, "⚠️ This career form session expired. Please send the career URL again.")
            return

        await asyncio.to_thread(
            self.send_message,
            chat_id,
            f"{'🧪 <b>Running Dry-Run Form Fill...</b>' if dry_run else '🚀 <b>Filling All Form Controls & Submitting Live...</b>'}\n"
            f"{self._esc(draft.get('job_title'))} @ {self._esc(draft.get('company_name'))}",
        )

        try:
            async with AsyncSessionLocal() as db:
                prof_query = (
                    select(UserProfile)
                    .where(UserProfile.user_id == user.id)
                    .options(
                        selectinload(UserProfile.skills),
                        selectinload(UserProfile.experiences),
                        selectinload(UserProfile.educations),
                        selectinload(UserProfile.certifications),
                    )
                )
                profile = (await db.execute(prof_query)).scalars().first()
                res = await asyncio.wait_for(
                    career_link_applier.submit_career_link(
                        db=db,
                        user=user,
                        profile=profile,
                        url=draft["url"],
                        fields=draft["fields"],
                        cover_letter=draft.get("cover_letter", ""),
                        resume_type=draft.get("resume_type", "auto"),
                        job_id=draft.get("job_id"),
                        job_title=draft.get("job_title", ""),
                        company_name=draft.get("company_name", ""),
                        auto_create_account=True,
                        otp_code=otp_code,
                        dry_run=dry_run,
                    ),
                    timeout=150.0,
                )
                await asyncio.to_thread(self._present_career_submit_outcome, chat_id, draft_id, draft["url"], res, dry_run)
        except asyncio.TimeoutError:
            logger.error(f"Career link submit timed out after 150s chat={chat_id}")
            await asyncio.to_thread(
                self.send_message,
                chat_id,
                f"⏱️ <b>Career Form Submission Timed Out (150s)</b>\n"
                f"Please check <code>http://103.135.121.152:5443/applications</code> or retry.",
            )
        except Exception as exc:
            logger.error(f"Career link Telegram submit error: {exc}", exc_info=True)
            await asyncio.to_thread(
                self.send_message,
                chat_id,
                f"❌ <b>Career form execution error:</b> {self._esc(str(exc)[:220])}",
            )

    async def process_user_job_message(self, user: User, chat_id: int, raw_text: str):
        # Strictly separate Career Link websites from Email Outreach pitches!
        urls = re.findall(r'https?://[^\s<>"\')]+', raw_text)
        explicit_email_mode = raw_text.strip().lower().startswith("/email")
        if urls and not explicit_email_mode:
            dry_preview = raw_text.strip().lower().startswith(("/dry", "/review", "/preview"))
            await self.process_career_link_message(
                user=user,
                chat_id=chat_id,
                career_url=urls[0],
                auto_submit=not dry_preview,
            )
            return

        self.send_message(
            chat_id,
            f"⚡ <b>Analyzing Recruiter Email Lead...</b>\nChecking ATS alignment against <b>{user.full_name}</b>'s profile with the 85% threshold rule."
        )

        try:
            async with AsyncSessionLocal() as db:
                # Load user profile with relationships
                prof_query = (
                    select(UserProfile)
                    .where(UserProfile.user_id == user.id)
                    .options(
                        selectinload(UserProfile.skills),
                        selectinload(UserProfile.experiences),
                        selectinload(UserProfile.educations),
                        selectinload(UserProfile.certifications)
                    )
                )
                profile = (await db.execute(prof_query)).scalars().first()
                if not profile:
                    self.send_message(chat_id, "⚠️ Profile not found. Please log in to your dashboard and complete onboarding first.")
                    return

                parsed = await self.extract_job_info_from_text(raw_text)
                job_title = parsed["title"]
                company_name = parsed["company_name"]
                recruiter_emails = parsed["emails"]
                apply_links = parsed["apply_links"]
                description = parsed["description"]

                # 1. ATS Score Check
                ats_res = ats_checker_service.evaluate_resume_for_job(
                    profile=profile,
                    job_title=job_title,
                    job_company=company_name,
                    job_description=description
                )
                ats_score = ats_res["ats_score"]
                needs_tailoring = ats_res["needs_tailoring"]  # True if < 85

                # 2. Persist or get Job
                import hashlib
                job_slug = f"{company_name.lower().replace(' ', '-')}-{job_title.lower().replace(' ', '-')}"[:80]
                fingerprint = hashlib.sha256(f"{company_name.lower().strip()}:{job_title.lower().strip()}:{job_slug}".encode()).hexdigest()
                verified_career_url = apply_links[0] if apply_links else f"https://www.google.com/search?q={urllib.parse.quote(company_name + ' ' + job_title + ' careers application')}"
                
                existing_job = (await db.execute(select(JobPosting).where(
                    (JobPosting.external_job_id == job_slug) | (JobPosting.fingerprint == fingerprint)
                ))).scalars().first()

                if not existing_job:
                    existing_job = JobPosting(
                        source="Telegram",
                        external_job_id=job_slug,
                        fingerprint=fingerprint,
                        title=job_title,
                        company_name=company_name,
                        normalized_company=company_name.lower().strip(),
                        location="Mumbai / Remote, India",
                        work_type="Remote",
                        description_raw=description,
                        description_cleaned=description[:2500],
                        application_url=verified_career_url,
                        salary_currency="INR"
                    )
                    db.add(existing_job)
                    await db.flush()
                elif not existing_job.application_url or not existing_job.application_url.startswith("http"):
                    existing_job.application_url = verified_career_url
                    await db.flush()

                # 3. Resume Selection based on 85% rule
                doc_query = select(ResumeDocument).where(ResumeDocument.profile_id == profile.id, ResumeDocument.file_type == "pdf")
                orig_doc = (await db.execute(doc_query)).scalars().first()
                orig_pdf_path = orig_doc.file_path if orig_doc and orig_doc.file_path and os.path.exists(orig_doc.file_path) and orig_doc.file_path.endswith(".pdf") else None

                tailored_resume = None
                if needs_tailoring or not orig_pdf_path:
                    tailored_resume = await ats_optimizer.optimize_for_job(
                        db=db,
                        user=user,
                        profile=profile,
                        job=existing_job
                    )
                    resume_pdf_path = tailored_resume.pdf_path
                    resume_type_label = f"AI-Tailored ATS Resume (Original scored {ats_score}%, below 85%)" if needs_tailoring else f"ATS-Optimized Resume ({ats_score}% Match)"
                else:
                    resume_pdf_path = orig_pdf_path
                    resume_type_label = f"Original Resume (ATS Strong Match: {ats_score}% >= 85%)"

                # 4. Create or update application in DB under this authenticated user with immediate dashboard sync
                app_query = select(Application).where(Application.user_id == user.id, Application.job_id == existing_job.id)
                app_rec = (await db.execute(app_query)).scalars().first()
                if not app_rec:
                    app_rec = Application(
                        user_id=user.id,
                        job_id=existing_job.id,
                        tailored_resume_id=tailored_resume.id if tailored_resume else None,
                        status="Ready_For_Approval",
                        mode="assisted",
                        approval_status="pending_review",
                        notes=f"Created via Telegram. ATS Match: {ats_score}%. Status: Pending Dispatch."
                    )
                    db.add(app_rec)
                    await db.commit()
                else:
                    app_rec.tailored_resume_id = tailored_resume.id if tailored_resume else app_rec.tailored_resume_id
                    app_rec.notes = f"Updated via Telegram. ATS Match: {ats_score}%."
                    await db.commit()

                # 5. Send PDF Document to Telegram
                if resume_pdf_path and os.path.exists(resume_pdf_path):
                    self.send_document(
                        chat_id=chat_id,
                        file_path=resume_pdf_path,
                        caption=f"📄 <b>{resume_type_label}</b>\nRole: {job_title} @ {company_name}"
                    )

                # 6. Prepare Action Buttons & Summary using candidate's verified identity
                identity = await load_candidate_identity(db, user=user)
                candidate_email = identity["email"]
                candidate_phone = identity["phone"]
                candidate_name = identity["full_name"]

                # Dynamically compose creative, role-adaptive pitch matching JD & candidate background
                email_subject, email_body = await compose_application_email(
                    identity=identity,
                    job_title=job_title,
                    company_name=company_name,
                    description=description,
                    channel_hint="telegram",
                )

                exp_min = parsed.get("exp_min", 0)
                exp_max = parsed.get("exp_max", 2)
                exp_warning = ""
                if exp_min > 2:
                    exp_warning = f"\n⚠️ <b>Experience Alert:</b> Job requires <b>{exp_min}–{exp_max} years</b> (the candidate's target: 0–2 years). Flagged for review.\n"

                has_real_recruiter_email = bool(recruiter_emails)
                recipient = recruiter_emails[0] if has_real_recruiter_email else None
                mx_valid = False
                mx_note = ""

                if recipient:
                    mx_valid, mx_note = check_email_mx(recipient)
                    if mx_valid:
                        gmail_url = f"https://mail.google.com/mail/?view=cm&fs=1&to={urllib.parse.quote(recipient)}&su={urllib.parse.quote(email_subject)}&body={urllib.parse.quote(email_body)}"
                        mailto_url = f"mailto:{urllib.parse.quote(recipient)}?subject={urllib.parse.quote(email_subject)}&body={urllib.parse.quote(email_body)}"
                        contact_label = f"<code>{recipient}</code> (✅ Verified MX: {mx_note.replace('Verified MX: ', '')})"
                        mail_link_section = f"📱 <b>Direct Mail Link:</b> <a href=\"{mailto_url}\">Open in Gmail App / Mobile Mail</a>\n\n"
                        action_buttons = [
                            [
                                {"text": "🚀 Dispatch via SMTP", "callback_data": f"smtp_apply:{app_rec.id}"},
                                {"text": "✉️ Open in Gmail Web", "url": gmail_url}
                            ],
                            [
                                {"text": "🌐 View Verified Career Page", "url": verified_career_url}
                            ]
                        ]
                        footer_hint = "<i>Tap <b>Dispatch via SMTP</b> below to send immediately with PDF attached, or manage in your dashboard:</i>"
                    else:
                        contact_label = f"<code>{recipient}</code> (⚠️ <i>Unverified Domain / No MX: {mx_note}</i>)"
                        mail_link_section = f"⚠️ <i>Email domain failed MX verification ({mx_note}). SMTP dispatch disabled to prevent 'Address not found' bounce.</i>\n\n"
                        action_buttons = [
                            [
                                {"text": "🌐 Apply on Career Page", "url": verified_career_url}
                            ]
                        ]
                        footer_hint = "<i>Apply directly on the official career page below:</i>"
                else:
                    contact_label = f"<i>Direct Career Portal / Easy Apply (No email in listing)</i>"
                    mail_link_section = f"ℹ️ <i>No recruiter email in listing. Apply directly via career portal below:</i>\n\n"
                    action_buttons = [
                        [
                            {"text": "🌐 Apply on Career Page", "url": verified_career_url}
                        ]
                    ]
                    footer_hint = "<i>Tap <b>Apply on Career Page</b> below to submit directly on their official job portal:</i>"

                inline_keyboard = {"inline_keyboard": action_buttons}

                summary_msg = f"""🎯 <b>Job Evaluated &amp; Saved to Dashboard!</b>
<b>Company:</b> {self._esc(company_name)}
<b>Role:</b> {self._esc(job_title)}
<b>ATS Score:</b> <b>{ats_score}%</b> { '⚠️ (&lt;85% AI-Tailored)' if needs_tailoring else '✅ (&gt;=85% Strong Match)' }
<b>Resume:</b> {self._esc(resume_type_label)}
<b>Status in Dashboard:</b> <b>⏳ Ready for Approval (Not Yet Dispatched)</b>
<b>Recruiter Contact:</b> {contact_label}
<b>Career Portal:</b> <a href="{verified_career_url}">Verify Source Listing</a>
{exp_warning}
{mail_link_section}✉️ <b>JD-Tailored Outreach Pitch:</b>
<code>Subject: {self._esc(email_subject)}

{self._esc(email_body)}</code>

{footer_hint}"""

                self.send_message(chat_id, summary_msg, reply_markup=inline_keyboard)

                # 7. Application Synced Notification
                logger.info(f"Job {job_title} @ {company_name} synced for user {candidate_email}. ATS Score: {ats_score}%. Status: Ready_For_Approval.")
        except Exception as proc_exc:
            logger.error(f"Error processing job message in Telegram: {proc_exc}", exc_info=True)
            self.send_message(
                chat_id,
                f"⚠️ <b>Job Analysis Encountered An Issue:</b>\n{str(proc_exc)[:200]}\n\n"
                f"Please ensure the link is public or send the job description text directly."
            )

    async def handle_callback_query(self, callback: dict):
        cb_id = callback["id"]
        data = callback.get("data", "")
        chat_id = callback["message"]["chat"]["id"]

        self.answer_callback_query(cb_id)
        if data == "tg_signout":
            msg_resp = await self.unlink_account(chat_id)
            self.send_message(chat_id, msg_resp)
            return

        user = await self.get_user_by_chat_id(chat_id)
        if not user:
            self.send_message(chat_id, "🔒 Please link your account before dispatching applications.")
            return

        if data.startswith("career_dry:"):
            draft_id = data.split(":", 1)[1]
            await self.execute_career_draft(user=user, chat_id=chat_id, draft_id=draft_id, dry_run=True)
            return

        if data.startswith("career_submit:"):
            draft_id = data.split(":", 1)[1]
            await self.execute_career_draft(user=user, chat_id=chat_id, draft_id=draft_id, dry_run=False)
            return

        if data.startswith("smtp_apply:"):
            app_id = data.split(":")[1]
            async with AsyncSessionLocal() as db:
                from app.models.audit import IntegrationConfig
                from app.core.security import decrypt_credential
                import json

                app_query = select(Application).where(Application.id == app_id, Application.user_id == user.id)
                app_rec = (await db.execute(app_query)).scalars().first()
                if not app_rec:
                    self.send_message(chat_id, "❌ Application not found.")
                    return

                job_query = select(JobPosting).where(JobPosting.id == app_rec.job_id)
                job = (await db.execute(job_query)).scalars().first()

                # Get recipient email with clean boundary trimming
                raw_emails = re.findall(r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+', job.description_raw or "")
                recipient = None
                for em in raw_emails:
                    m = re.search(r'([a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z]{2,10})', em)
                    if m:
                        clean_e = m.group(1).rstrip('.,;:()[]"\'')
                        clean_e = re.sub(r'(?:with|subject|and|for|or|at|pls|please)$', '', clean_e, flags=re.I).strip('.,;()[]"\'')
                        if clean_e and not any(x in clean_e.lower() for x in ["example.com", "domain.com", "w3.org", "sentry.io", "github.com", "schema.org"]):
                            recipient = clean_e
                            break

                if not recipient:
                    self.send_message(
                        chat_id,
                        f"⚠️ <b>No recruiter email found in this job posting.</b>\n\n"
                        f"Please tap <b>🌐 View Verified Career Page</b> above to submit your application directly on their career portal."
                    )
                    return

                # DNS MX verification to prevent 'address not found' bounce
                is_valid_mx, mx_info = check_email_mx(recipient)
                if not is_valid_mx:
                    self.send_message(
                        chat_id,
                        f"⚠️ <b>Email Verification Failed:</b>\n\n"
                        f"Recipient domain for <code>{recipient}</code> failed mail server (MX) check: <i>{mx_info}</i>.\n"
                        f"Direct SMTP dispatch is withheld to prevent bounce ('Address not found').\n\n"
                        f"Please check the job posting or apply directly on the career portal."
                    )
                    return

                # Check SMTP configuration
                smtp_stmt = select(IntegrationConfig).where(IntegrationConfig.provider == f"smtp_{user.id}")
                smtp_cfg = (await db.execute(smtp_stmt)).scalars().first()
                if not smtp_cfg:
                    smtp_stmt_global = select(IntegrationConfig).where(IntegrationConfig.provider == "smtp")
                    smtp_cfg = (await db.execute(smtp_stmt_global)).scalars().first()

                if not smtp_cfg or not smtp_cfg.encrypted_credentials or not smtp_cfg.is_enabled:
                    self.send_message(
                        chat_id,
                        f"⚠️ <b>SMTP Not Yet Configured:</b>\n"
                        f"Configure your email credentials at: <code>http://103.135.121.152:5443/smtp</code>\n\n"
                        f"Or tap <b>✉️ Open in Gmail Web</b> above to send directly with 1 click."
                    )
                    return

                identity = await load_candidate_identity(db, user=user)
                candidate_name = identity["full_name"]
                candidate_email = identity["email"]
                candidate_phone = identity["phone"]

                # Attachment
                attachment = None
                if app_rec.tailored_resume_id:
                    tailored = (await db.execute(select(TailoredResume).where(TailoredResume.id == app_rec.tailored_resume_id))).scalars().first()
                    if tailored and tailored.pdf_path and os.path.exists(tailored.pdf_path):
                        attachment = tailored.pdf_path

                if not attachment:
                    prof = (await db.execute(select(UserProfile).where(UserProfile.user_id == user.id))).scalars().first()
                    if prof:
                        resume_query = select(ResumeDocument).where(ResumeDocument.profile_id == prof.id)
                        resume_doc = (await db.execute(resume_query)).scalars().first()
                        if resume_doc and resume_doc.file_path and os.path.exists(resume_doc.file_path):
                            attachment = resume_doc.file_path

                clean_cand = re.sub(r'[^a-zA-Z0-9]+', '_', candidate_name.strip()).strip('_') or "Candidate"
                clean_org = re.sub(r'[^a-zA-Z0-9]+', '_', (job.company_name or "Company").strip()).strip('_')[:30]
                clean_role = re.sub(r'[\r\n]+', '_', (job.title or "Engineer").strip())
                clean_role = re.sub(r'[^a-zA-Z0-9]+', '_', clean_role).strip('_')[:40]
                attachment_name = f"{clean_cand}_{clean_org}_{clean_role}_Resume.pdf"

                attachment_bytes = None
                if attachment and os.path.exists(attachment):
                    with open(attachment, "rb") as f:
                        raw_att = f.read()
                    if attachment.endswith(".enc"):
                        from app.core.security import _cipher
                        try:
                            raw_att = _cipher.decrypt(raw_att)
                        except Exception:
                            pass
                    attachment_bytes = raw_att

                try:
                    cred = json.loads(decrypt_credential(smtp_cfg.encrypted_credentials))
                    raw_from_name = (cred.get("from_name") or "").strip()
                    from_name = raw_from_name if raw_from_name and "alex sharma" not in raw_from_name.lower() else candidate_name

                    # Generate role-adaptive, creative subject & body from real identity
                    subject, body_text = await compose_application_email(
                        identity=identity,
                        job_title=job.title,
                        company_name=job.company_name,
                        description=job.description_raw or "",
                        channel_hint="telegram_smtp",
                    )
                    subject = " ".join(subject.replace("\r", " ").replace("\n", " ").split()).strip()
                    recipient = "".join(recipient.replace("\r", "").replace("\n", "").split()).strip()

                    send_res = email_service.send_email(
                        smtp_host=cred.get("smtp_host", "smtp.gmail.com"),
                        smtp_port=int(cred.get("smtp_port", 587)),
                        username=cred["username"],
                        password=cred["password"],
                        to_email=recipient,
                        subject=subject,
                        body_text=body_text,
                        from_name=from_name,
                        use_tls=cred.get("use_tls", True),
                        use_ssl=cred.get("use_ssl", False),
                        attachment_bytes=attachment_bytes,
                        attachment_filename=attachment_name or "Candidate_Resume.pdf"
                    )

                    app_rec.status = "Applied"
                    app_rec.submitted_at = __import__("datetime").datetime.utcnow()
                    await db.commit()
                    self.send_message(
                        chat_id,
                        f"✅ <b>Successfully Dispatched via SMTP!</b>\n\n"
                        f"<b>Sent to:</b> <code>{recipient}</code>\n"
                        f"<b>From:</b> <code>{cred['username']}</code>\n"
                        f"<b>Role:</b> {job.title} @ {job.company_name}\n"
                        f"<b>Attachment:</b> {attachment_name or 'Candidate_Resume.pdf'}\n"
                        f"<b>Status in Dashboard:</b> <b>Applied</b>\n\n"
                        f"Check your dashboard: <code>http://103.135.121.152:5443/applications</code>"
                    )
                except Exception as mail_exc:
                    logger.error(f"Error during SMTP dispatch: {mail_exc}")
                    self.send_message(
                        chat_id,
                        f"❌ <b>SMTP Dispatch Failed:</b> {mail_exc}\n\n"
                        f"Please check your credentials at <code>http://103.135.121.152:5443/smtp</code> or tap <b>Open in Gmail Web</b> above."
                    )

    async def run_loop(self):
        if not TOKEN:
            logger.warning("No TELEGRAM_BOT_TOKEN set. Telegram bot is idle.")
            return

        # Multi-worker lock: Ensure only 1 uvicorn worker runs getUpdates poller
        if fcntl is not None:
            try:
                lock_path = os.path.join(tempfile.gettempdir(), "joborbit_telegram_poller.lock")
                self._lock_file = open(lock_path, "w")
                fcntl.flock(self._lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except (BlockingIOError, IOError):
                try:
                    self._lock_file.close()
                except Exception:
                    pass
                logger.info("Another worker holds the Telegram bot poller lock. Skipping polling in this process.")
                return

        self.is_running = True
        logger.info("Starting Telegram Bot listener for @JobApplyHashbot (single worker lock acquired)...")
        await self.register_bot_commands()
        offset = 0

        while self.is_running:
            try:
                url = f"{TELEGRAM_API}/getUpdates"
                params = {"offset": offset, "timeout": 20}
                async with httpx.AsyncClient(timeout=25.0) as client:
                    resp = await client.get(url, params=params)
                    if resp.status_code == 200:
                        updates = resp.json().get("result", [])
                        for u in updates:
                            offset = u["update_id"] + 1

                            if "callback_query" in u:
                                self._spawn_background(self.handle_callback_query(u["callback_query"]), "callback")
                                continue

                            if "message" in u:
                                msg = u["message"]
                                chat_id = msg["chat"]["id"]
                                text = (msg.get("text") or msg.get("caption") or "").strip()
                                logger.info(f"Telegram incoming update chat={chat_id}: {text[:80]!r}")

                                # Handle photo or screenshot of job post
                                if "photo" in msg and msg["photo"]:
                                    self.send_message(chat_id, "🔍 <i>Screenshot detected! Downloading & running OCR extraction...</i>")
                                    largest_photo = msg["photo"][-1]
                                    photo_bytes = await self.download_telegram_photo(largest_photo["file_id"])
                                    if photo_bytes:
                                        ocr_text = self.extract_text_from_image_bytes(photo_bytes)
                                        if ocr_text:
                                            text = f"{text}\n{ocr_text}".strip()
                                            logger.info(f"Extracted {len(ocr_text)} chars from photo via OCR.")

                                if not text:
                                    continue

                                # 1. Sign Out / Unlink / Switch Account commands (always checked first)
                                cmd_lower = text.lower().strip()
                                if (
                                    cmd_lower.startswith(("/unlink", "/signout", "/logout", "/switch"))
                                    or cmd_lower in {"unlink", "signout", "sign out", "logout", "log out", "switch account", "disconnect"}
                                ):
                                    msg_resp = await self.unlink_account(chat_id)
                                    self.send_message(chat_id, msg_resp)
                                    continue

                                # 1A. Account status / whoami check
                                if cmd_lower.startswith(("/status", "/account")) or cmd_lower in {"status", "whoami", "account"}:
                                    user = await self.get_user_by_chat_id(chat_id)
                                    if not user:
                                        self.send_message(
                                            chat_id,
                                            "🔒 <b>Not Signed In</b>\n\n"
                                            "Open <code>http://103.135.121.152:5443/telegram</code> to generate a Connect Code and send <code>/link &lt;CODE&gt;</code> here."
                                        )
                                    else:
                                        self.send_message(
                                            chat_id,
                                            f"✅ <b>Currently Signed In</b>\n\n"
                                            f"<b>Name:</b> {user.full_name}\n"
                                            f"<b>Email:</b> <code>{user.email}</code>\n\n"
                                            f"Send any career URL to auto-fill &amp; apply, or tap below to switch accounts:",
                                            reply_markup={
                                                "inline_keyboard": [[
                                                    {"text": "🚪 Sign Out / Switch Account", "callback_data": "tg_signout"}
                                                ]]
                                            },
                                        )
                                    continue

                                # 1A2. Connect Google Gemini API key via Telegram (/setgemini <KEY>)
                                if cmd_lower.startswith(("/setgemini", "/gemini")):
                                    user = await self.get_user_by_chat_id(chat_id)
                                    if not user:
                                        self.send_message(chat_id, "🔒 Please link your account first before saving AI credentials.")
                                        continue
                                    parts = text.strip().split(None, 1)
                                    raw_key = parts[1].strip() if len(parts) > 1 else ""
                                    if not raw_key or "..." in raw_key or len(raw_key) < 20:
                                        self.send_message(
                                            chat_id,
                                            "⚠️ <b>Valid Full Gemini API Key Required</b>\n\n"
                                            "Notice keys displayed in previews ending in <code>...</code> are truncated.\n"
                                            "In Google AI Studio, tap the <b>Copy</b> button next to your key and send:\n"
                                            "<code>/setgemini YOUR_FULL_COPIED_KEY</code>",
                                        )
                                        continue
                                    from app.services.llm_provider import llm_service
                                    from app.config import settings as app_settings
                                    prev_key = llm_service.gemini_key
                                    prev_prov = llm_service.provider
                                    llm_service.set_gemini_key(raw_key)
                                    probe = await llm_service._call_gemini("Reply strictly with OK.", "Connectivity check.", json_mode=False)
                                    if not probe:
                                        llm_service.gemini_key = prev_key
                                        llm_service.provider = prev_prov
                                        app_settings.GEMINI_API_KEY = prev_key
                                        self.send_message(
                                            chat_id,
                                            "❌ <b>Gemini Key Verification Failed</b>\n"
                                            "Google Gemini did not accept that key. Please double-check you copied the complete key and retry <code>/setgemini ...</code>.",
                                        )
                                        continue
                                    env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), ".env")
                                    try:
                                        lines = []
                                        if os.path.exists(env_path):
                                            with open(env_path, "r", encoding="utf-8") as ef:
                                                lines = [ln for ln in ef.read().splitlines() if not ln.startswith(("GEMINI_API_KEY=", "LLM_PROVIDER="))]
                                        lines.append(f"LLM_PROVIDER=gemini")
                                        lines.append(f"GEMINI_API_KEY={raw_key}")
                                        with open(env_path, "w", encoding="utf-8") as ef:
                                            ef.write("\n".join(lines) + "\n")
                                    except Exception as env_err:
                                        logger.warning(f"Could not persist GEMINI_API_KEY to .env: {env_err}")
                                    masked = f"{raw_key[:6]}...{raw_key[-4:]}"
                                    self.send_message(
                                        chat_id,
                                        f"✅ <b>Google Gemini Connected ({llm_service.gemini_model})!</b>\n"
                                        f"Saved active key (<code>{masked}</code>).\n\n"
                                        f"Gemini will now generate creative tailored emails, cover letters, and answer any unknown job portal screening questions automatically.",
                                    )
                                    continue

                                # 1B. Check if user requested Backdoor / Founders
                                if text.lower().startswith("/backdoor") or text.lower().startswith("/founders") or text.lower() in ["founders", "backdoor"]:
                                    user = await self.get_user_by_chat_id(chat_id)
                                    if not user:
                                        self.send_message(chat_id, "🔒 Please link your account first by sending your 6-digit connect code.")
                                        continue
                                    from app.services.backdoor_service import backdoor_service
                                    async with AsyncSessionLocal() as db:
                                        founders = await backdoor_service.get_startup_founders(db, user_id=user.id)
                                        if not founders:
                                            founders = await backdoor_service.harvest_startup_founders(db, user_id=user.id)

                                        lines_msg = ["🚀 <b>Startup Founder Signals (Backdoor Mode)</b>\n"]
                                        lines_msg.append("Here are high-growth startups hiring for Cloud & Linux infrastructure, with verified Founder/CTO direct emails:\n")
                                        for idx, f in enumerate(founders[:5], 1):
                                            lines_msg.append(
                                                f"<b>{idx}. {f['company_name']}</b> ({f['stage']})\n"
                                                f"👤 <b>{f['founder_name']}</b> • {f['founder_title']}\n"
                                                f"✉️ <code>{f['founder_email']}</code>\n"
                                                f"🎯 <i>{f['fit_headline']}</i>\n"
                                                f"💡 {f['fit_rationale']}\n"
                                            )
                                        lines_msg.append("\n👉 Review & dispatch pitches with tailored 1-page ATS resumes directly from your dashboard: <code>http://103.135.121.152:5443/recruiters</code>")
                                        self.send_message(chat_id, "\n".join(lines_msg))
                                    continue

                                # 1C. Check if chat is waiting for a live CAPTCHA or Email OTP reply BEFORE connect-code check
                                if chat_id in self._pending_otp_sessions:
                                    if cmd_lower in {"/cancel", "cancel"}:
                                        self._pending_otp_sessions.pop(chat_id, None)
                                        self.send_message(chat_id, "🛑 Cancelled pending CAPTCHA / OTP challenge.")
                                        continue
                                    code_match = re.match(r"^(?:/(?:otp|captcha)\s+)?([A-Za-z0-9_-]{3,16})$", text.strip(), re.I)
                                    if code_match:
                                        user = await self.get_user_by_chat_id(chat_id)
                                        if user:
                                            from app.services.career_link_applier import career_link_applier

                                            pending = self._pending_otp_sessions.pop(chat_id)
                                            code_val = code_match.group(1).strip()
                                            challenge_type = pending.get("challenge_type", "otp")
                                            session_id = pending.get("session_id")

                                            if session_id:
                                                self.send_message(
                                                    chat_id,
                                                    f"⚡ Applying your {'CAPTCHA' if challenge_type == 'captcha' else 'OTP'} code into the live browser session..."
                                                )
                                                hitl_res = await career_link_applier.resolve_hitl_challenge(
                                                    user_id=user.id, session_id=session_id, code=code_val
                                                )
                                                if hitl_res.get("status") != "session_expired":
                                                    if hitl_res.get("status") == "error":
                                                        self.send_message(chat_id, f"❌ {hitl_res.get('message')}")
                                                    elif pending.get("action") == "inspect" and hitl_res.get("status") == "ready":
                                                        if pending.get("auto_submit", True):
                                                            draft_id = uuid.uuid4().hex[:12]
                                                            self._career_drafts[draft_id] = {
                                                                "user_id": user.id,
                                                                "url": hitl_res.get("url") or pending["url"],
                                                                "fields": hitl_res.get("fields") or [],
                                                                "cover_letter": hitl_res.get("cover_letter", ""),
                                                                "resume_type": hitl_res.get("recommended_resume_type", "auto"),
                                                                "job_id": hitl_res.get("job_id"),
                                                                "job_title": hitl_res.get("job_title", ""),
                                                                "company_name": hitl_res.get("company_name", ""),
                                                            }
                                                            await self.execute_career_draft(user=user, chat_id=chat_id, draft_id=draft_id, dry_run=False)
                                                        else:
                                                            self._present_career_ready_draft(user, chat_id, pending["url"], hitl_res)
                                                    elif hitl_res.get("status") == "otp_required" and pending.get("action") == "inspect":
                                                        self._pending_otp_sessions[chat_id] = pending
                                                        self.send_message(chat_id, f"⚠️ {hitl_res.get('message')}")
                                                    else:
                                                        self._present_career_submit_outcome(
                                                            chat_id,
                                                            pending.get("draft_id"),
                                                            pending.get("url", ""),
                                                            hitl_res,
                                                            dry_run=bool(pending.get("dry_run", False)),
                                                        )
                                                    continue

                                            # Fallback if live session expired: CAPTCHA cannot reuse stale session, OTP can retry saved state
                                            if challenge_type == "captcha":
                                                self.send_message(
                                                    chat_id,
                                                    "⏱️ That CAPTCHA session timed out (3-minute limit). Send the career URL again or tap Submit to get a fresh CAPTCHA image."
                                                )
                                                continue
                                            if pending.get("action") == "submit" and pending.get("draft_id"):
                                                await self.execute_career_draft(
                                                    user=user,
                                                    chat_id=chat_id,
                                                    draft_id=pending["draft_id"],
                                                    dry_run=bool(pending.get("dry_run", False)),
                                                    otp_code=code_val,
                                                )
                                            else:
                                                await self.process_career_link_message(
                                                    user=user,
                                                    chat_id=chat_id,
                                                    career_url=pending["url"],
                                                    otp_code=code_val,
                                                    auto_submit=bool(pending.get("auto_submit", True)),
                                                )
                                            continue

                                # 2. Check if message contains a connect code (e.g. 526012, /link 526012, AH-526012, etc.)
                                potential_code = extract_connect_code(text)
                                if potential_code:
                                    ok, link_msg = await self.link_account_with_code(chat_id, potential_code)
                                    self.send_message(chat_id, link_msg)
                                    continue

                                # 3. Check authentication status
                                user = await self.get_user_by_chat_id(chat_id)

                                # If user is NOT linked:
                                if not user:
                                    self.send_message(
                                        chat_id,
                                        "🔒 <b>AgentHunt AI — Account Connection Required</b>\n\n"
                                        "Welcome! Before evaluating jobs or generating resumes, please link your dashboard account:\n\n"
                                        "1️⃣ Open your dashboard: <code>http://103.135.121.152:5443/telegram</code>\n"
                                        "2️⃣ Copy your 6-digit Connect Code (e.g. <code>526012</code>)\n"
                                        "3️⃣ Send the code here in this chat (e.g. <code>526012</code> or <code>/link 526012</code>)\n\n"
                                        "<i>Once connected, your ATS resumes and recruiter emails will sync directly with your profile.</i>"
                                    )
                                    continue

                                # 4. User IS authenticated!
                                # Check if message is a greeting or casual chat
                                if is_greeting_or_casual(text):
                                    self.send_message(
                                        chat_id,
                                        f"👋 <b>Hello {user.full_name}!</b>\n\n"
                                        f"Signed in as: <code>{user.email}</code>\n\n"
                                        f"📌 <b>How to apply on any career site:</b>\n"
                                        f"• Paste any <b>Career / Job Link</b> (<code>https://...</code>) → I open the page, click Apply, apply the 85% ATS rule, fill all fields &amp; cover letter, and submit automatically (sending your confirmation screenshot + <code>.docx</code> Audit Report), pausing only for Email OTP or CAPTCHA.\n"
                                        f"• Send <code>/dry https://...</code> if you want to preview before submitting.\n"
                                        f"• Or paste a recruiter email post (<code>hr@company.com</code>) for direct email outreach.\n\n"
                                        f"👉 Paste a career link now, or tap below / type <code>/signout</code> to switch accounts:",
                                        reply_markup={
                                            "inline_keyboard": [[
                                                {"text": "🚪 Sign Out / Switch Account", "callback_data": "tg_signout"}
                                            ]]
                                        },
                                    )
                                    continue

                                # 5. Validate if message is an actual job posting or job link
                                is_job, reason = is_job_post_or_link(text)
                                if not is_job:
                                    self.send_message(
                                        chat_id,
                                        "ℹ️ <b>Please Provide a Job Link or Application Destination</b>\n\n"
                                        "I couldn't detect a job URL or verified application channel in your message.\n\n"
                                        "To evaluate a role and generate your tailored resume, please send:\n"
                                        "• A <b>LinkedIn job link</b> (e.g. <code>https://www.linkedin.com/jobs/view/...</code>)\n"
                                        "• A <b>Careers portal URL</b> (Greenhouse, Lever, etc.)\n"
                                        "• Or a recruiter hiring post containing an application email (e.g. <code>careers@company.com</code>).\n\n"
                                        "<i>Note: Normal conversational text without a link or email is ignored to prevent unintended resume generation.</i>"
                                    )
                                    continue

                                # 6. Legitimate Job Posting / Link: Run in background so poller stays non-blocking!
                                self._spawn_background(self.process_user_job_message(user, chat_id, text), f"job_msg_{chat_id}")

                    elif resp.status_code == 409:
                        logger.warning("Telegram 409 Conflict: another poller detected. Backing off 5s...")
                        await __import__("asyncio").sleep(5)

            except Exception as e:
                logger.error(f"Telegram polling loop exception: {e}")
                await __import__("asyncio").sleep(4)

        logger.info("Telegram Bot loop stopped.")

telegram_bot_service = TelegramBotService()
