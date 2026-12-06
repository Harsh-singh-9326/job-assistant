import os
import re
import json
import uuid
import email
import imaplib
import asyncio
import secrets
import string
import hashlib
import logging
from email.header import decode_header
from urllib.parse import urlparse
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional, Tuple

from docx import Document
from docx.shared import Pt, Inches, RGBColor
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.orm.attributes import flag_modified
try:
    from playwright.async_api import async_playwright, Page, Frame, Locator, BrowserContext
except ImportError:
    async_playwright = None  # type: ignore[assignment]
    Page = Frame = Locator = BrowserContext = Any  # type: ignore[misc,assignment]

from app.config import settings
from app.core.database import AsyncSessionLocal
from app.core.security import encrypt_credential, decrypt_credential
from app.models.user import User
from app.models.profile import UserProfile, ResumeDocument
from app.models.job import JobPosting
from app.models.application import Application
from app.models.audit import AuditLog, IntegrationConfig
from app.services.application_runner import application_runner
from app.services.ats_checker_service import ats_checker_service
from app.services.ats_optimizer import ats_optimizer
from app.services.candidate_identity import build_candidate_identity
from app.services.job_normalizer import job_normalizer
from app.services.llm_provider import llm_service

logger = logging.getLogger(__name__)

SCREENSHOT_DIR = os.path.join(settings.GENERATED_RESUMES_DIR, "screenshots")
AUDIT_DIR = os.path.join(settings.GENERATED_RESUMES_DIR, "audits")
STATE_DIR = os.path.join(settings.GENERATED_RESUMES_DIR, "browser_states")
HITL_SOCKET_DIR = "/tmp"
HITL_TIMEOUT_SECONDS = 180
os.makedirs(SCREENSHOT_DIR, exist_ok=True)
os.makedirs(AUDIT_DIR, exist_ok=True)
os.makedirs(STATE_DIR, exist_ok=True)


def _hitl_socket_path(session_id: str) -> str:
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "", session_id or "")
    return os.path.join(HITL_SOCKET_DIR, f"joborbit_hitl_{safe_id}.sock")

BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)


def _credential_provider_key(user_id: str, domain: str) -> str:
    digest = hashlib.sha256(f"{user_id}:{domain.lower().strip()}".encode("utf-8")).hexdigest()[:24]
    return f"pcred_{digest}"


def _default_password_provider_key(user_id: str) -> str:
    digest = hashlib.sha256(f"default_portal_pwd:{user_id}".encode("utf-8")).hexdigest()[:24]
    return f"pdef_{digest}"


def _state_file_path(user_id: str, domain: str) -> str:
    digest = hashlib.sha256(f"{user_id}:{domain.lower().strip()}".encode("utf-8")).hexdigest()[:12]
    return os.path.join(STATE_DIR, f"state_{user_id[:8]}_{digest}.json")


def _extract_domain(url: str) -> str:
    try:
        parsed = urlparse(url)
        host = (parsed.netloc or "").lower()
        if host.startswith("www."):
            host = host[4:]
        return host or "career-portal"
    except Exception:
        return "career-portal"


def _generate_strong_password(length: int = 16) -> str:
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
    while True:
        pwd = "".join(secrets.choice(alphabet) for _ in range(length))
        if (
            any(c.islower() for c in pwd)
            and any(c.isupper() for c in pwd)
            and any(c.isdigit() for c in pwd)
            and any(c in "!@#$%^&*" for c in pwd)
        ):
            return pwd


class CareerLinkApplierService:
    """
    Playwright-powered Career Link Form Inspector & Auto-Applier.
    - Inspects any career page URL (Greenhouse, Lever, Ashby, Workday, or custom career sites)
    - Detects Login / Create Account walls and manages encrypted per-domain portal credentials
    - Extracts live Job Description, runs 85% ATS Score Check, and generates a tailored Cover Letter
    - Discovers every form control (textboxes, textareas, dropdowns, checkboxes, radios, file upload)
    - Pre-fills all fields from UserProfile + learned Q&A memory bank
    - Fills and submits the live form (or runs a dry-run preview) and captures verification screenshots
    - Halts cleanly if a visible CAPTCHA / Turnstile / MFA / OTP verification gate is encountered
    """

    # ------------------------------------------------------------------
    # Credential Vault Helpers (per-user, per-domain)
    # ------------------------------------------------------------------
    async def get_portal_credential(
        self, db: AsyncSession, user_id: str, domain: str
    ) -> Optional[Dict[str, Any]]:
        key = _credential_provider_key(user_id, domain)
        rec = (
            await db.execute(select(IntegrationConfig).where(IntegrationConfig.provider == key))
        ).scalars().first()
        if not rec or not rec.encrypted_credentials:
            return None
        try:
            decrypted = json.loads(decrypt_credential(rec.encrypted_credentials))
            return {
                "config_id": rec.id,
                "domain": domain,
                "email": decrypted.get("email", ""),
                "username": decrypted.get("username", ""),
                "password": decrypted.get("password", ""),
                "created_via_agent": bool((rec.config_metadata or {}).get("created_via_agent", False)),
            }
        except Exception:
            return None

    async def save_portal_credential(
        self,
        db: AsyncSession,
        user_id: str,
        domain: str,
        email: str,
        password: str,
        username: Optional[str] = None,
        created_via_agent: bool = False,
    ) -> IntegrationConfig:
        key = _credential_provider_key(user_id, domain)
        rec = (
            await db.execute(select(IntegrationConfig).where(IntegrationConfig.provider == key))
        ).scalars().first()
        payload = json.dumps({
            "email": email,
            "username": username or email,
            "password": password,
        })
        encrypted = encrypt_credential(payload)
        meta = {
            "user_id": user_id,
            "domain": domain,
            "login_email": email,
            "created_via_agent": created_via_agent,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        if not rec:
            rec = IntegrationConfig(
                provider=key,
                is_enabled=True,
                encrypted_credentials=encrypted,
                config_metadata=meta,
            )
            db.add(rec)
        else:
            rec.is_enabled = True
            rec.encrypted_credentials = encrypted
            rec.config_metadata = meta
            flag_modified(rec, "config_metadata")
        await db.commit()
        await db.refresh(rec)
        return rec

    async def list_user_portal_credentials(
        self, db: AsyncSession, user_id: str
    ) -> List[Dict[str, Any]]:
        rows = (
            await db.execute(
                select(IntegrationConfig).where(IntegrationConfig.provider.like("pcred_%"))
            )
        ).scalars().all()
        items = []
        for r in rows:
            meta = r.config_metadata or {}
            if meta.get("user_id") == user_id:
                items.append({
                    "id": r.id,
                    "domain": meta.get("domain", ""),
                    "login_email": meta.get("login_email", ""),
                    "created_via_agent": bool(meta.get("created_via_agent", False)),
                    "updated_at": meta.get("updated_at"),
                })
        return items

    async def delete_portal_credential(
        self, db: AsyncSession, user_id: str, config_id: str
    ) -> bool:
        rec = (
            await db.execute(select(IntegrationConfig).where(IntegrationConfig.id == config_id))
        ).scalars().first()
        if not rec:
            return False
        if (rec.config_metadata or {}).get("user_id") != user_id:
            return False
        await db.delete(rec)
        await db.commit()
        return True

    async def get_default_portal_password(
        self, db: AsyncSession, user_id: str, create_if_missing: bool = False
    ) -> Optional[str]:
        """Returns the user's unified default career portal password (decrypting from IntegrationConfig)."""
        key = _default_password_provider_key(user_id)
        rec = (
            await db.execute(select(IntegrationConfig).where(IntegrationConfig.provider == key))
        ).scalars().first()
        if rec and rec.encrypted_credentials:
            try:
                data = json.loads(decrypt_credential(rec.encrypted_credentials))
                if data.get("password"):
                    return data["password"]
            except Exception:
                pass
        if create_if_missing:
            new_pwd = _generate_strong_password()
            await self.set_default_portal_password(db, user_id, new_pwd, auto_generated=True)
            return new_pwd
        return None

    async def set_default_portal_password(
        self,
        db: AsyncSession,
        user_id: str,
        password: Optional[str] = None,
        auto_generated: bool = False,
    ) -> Dict[str, Any]:
        """Stores a unified default password used whenever any career site requires Sign In / Sign Up."""
        pwd = password.strip() if password and password.strip() else _generate_strong_password()
        key = _default_password_provider_key(user_id)
        rec = (
            await db.execute(select(IntegrationConfig).where(IntegrationConfig.provider == key))
        ).scalars().first()
        encrypted = encrypt_credential(json.dumps({"password": pwd}))
        meta = {
            "user_id": user_id,
            "auto_generated": auto_generated,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        if not rec:
            rec = IntegrationConfig(
                provider=key,
                is_enabled=True,
                encrypted_credentials=encrypted,
                config_metadata=meta,
            )
            db.add(rec)
        else:
            rec.is_enabled = True
            rec.encrypted_credentials = encrypted
            rec.config_metadata = meta
            flag_modified(rec, "config_metadata")
        await db.commit()
        masked = ("•" * max(8, len(pwd) - 2)) + pwd[-2:] if len(pwd) >= 4 else "••••••••"
        return {
            "has_default_password": True,
            "masked_password": masked,
            "auto_generated": auto_generated,
            "updated_at": meta["updated_at"],
        }

    async def get_default_portal_password_info(
        self, db: AsyncSession, user_id: str, reveal: bool = False
    ) -> Dict[str, Any]:
        key = _default_password_provider_key(user_id)
        rec = (
            await db.execute(select(IntegrationConfig).where(IntegrationConfig.provider == key))
        ).scalars().first()
        smtp_rec = (
            await db.execute(select(IntegrationConfig).where(IntegrationConfig.provider == f"smtp_{user_id}"))
        ).scalars().first()
        imap_configured = bool(smtp_rec and smtp_rec.encrypted_credentials)
        if not rec or not rec.encrypted_credentials:
            return {
                "has_default_password": False,
                "masked_password": "",
                "revealed_password": None,
                "imap_configured": imap_configured,
                "updated_at": None,
            }
        try:
            pwd = json.loads(decrypt_credential(rec.encrypted_credentials)).get("password", "")
        except Exception:
            pwd = ""
        meta = rec.config_metadata or {}
        masked = ("•" * max(8, len(pwd) - 2)) + pwd[-2:] if len(pwd) >= 4 else "••••••••"
        return {
            "has_default_password": bool(pwd),
            "masked_password": masked,
            "revealed_password": pwd if reveal else None,
            "auto_generated": bool(meta.get("auto_generated", False)),
            "imap_configured": imap_configured,
            "updated_at": meta.get("updated_at"),
        }

    # ------------------------------------------------------------------
    # IMAP Auto-OTP Reader + Fill Audit DOCX Exporter
    # ------------------------------------------------------------------
    async def _fetch_recent_otp_from_imap(
        self, db: AsyncSession, user_id: str, domain: str
    ) -> Tuple[Optional[str], bool, str]:
        """
        Reads recent emails in the user's configured Gmail/SMTP inbox (smtp_{user_id})
        for an OTP / verification code matching the career portal.
        Returns (otp_code, imap_is_configured, note).
        """
        cfg = (
            await db.execute(
                select(IntegrationConfig).where(IntegrationConfig.provider == f"smtp_{user_id}")
            )
        ).scalars().first()
        if not cfg or not cfg.encrypted_credentials:
            return None, False, "Gmail/SMTP not configured in SMTP & Verify."

        try:
            cred = json.loads(decrypt_credential(cfg.encrypted_credentials))
            username = cred.get("username")
            password = cred.get("password")
        except Exception:
            return None, False, "Could not decrypt SMTP/IMAP credentials."

        if not username or not password:
            return None, False, "Incomplete SMTP/IMAP credentials."

        def _sync_check() -> Optional[str]:
            domain_root = domain.split(".")[0].lower() if domain else ""
            mail = imaplib.IMAP4_SSL("imap.gmail.com", 993)
            try:
                mail.login(username, password)
                mail.select("INBOX")
                status, msgs = mail.search(None, "ALL")
                if status != "OK" or not msgs or not msgs[0]:
                    return None
                ids = msgs[0].split()[-12:]  # Inspect latest 12 emails
                for msg_id in reversed(ids):
                    st, data = mail.fetch(msg_id, "(RFC822)")
                    if st != "OK" or not data or not data[0]:
                        continue
                    msg = email.message_from_bytes(data[0][1])
                    subj_raw = msg.get("Subject", "")
                    subj_parts = decode_header(subj_raw)
                    subj = "".join(
                        p.decode(enc or "utf-8", errors="ignore") if isinstance(p, bytes) else str(p)
                        for p, enc in subj_parts
                    )
                    sender = str(msg.get("From", ""))
                    combined_meta = f"{subj} {sender}".lower()

                    if not any(
                        kw in combined_meta
                        for kw in ["otp", "verification", "verify", "passcode", "security code", "one-time", domain_root]
                    ):
                        continue

                    body_text = ""
                    if msg.is_multipart():
                        for part in msg.walk():
                            ctype = part.get_content_type()
                            if ctype in ("text/plain", "text/html"):
                                raw = part.get_payload(decode=True)
                                if raw:
                                    body_text += raw.decode(errors="ignore") + "\n"
                    else:
                        raw = msg.get_payload(decode=True)
                        if raw:
                            body_text = raw.decode(errors="ignore")

                    clean_body = re.sub(r"<[^>]+>", " ", body_text)
                    clean_body = re.sub(r"\s+", " ", clean_body)
                    # Look for OTP pattern near keywords first
                    m_ctx = re.search(
                        r"(?:code|otp|passcode|pin|verify|verification)[^\d]{0,40}(\b\d{4,8}\b)",
                        f"{subj} {clean_body}",
                        re.I,
                    )
                    if m_ctx:
                        return m_ctx.group(1)
                    # Fallback standalone 6-digit code
                    m_six = re.search(r"\b(\d{6})\b", clean_body)
                    if m_six:
                        return m_six.group(1)
            finally:
                try:
                    mail.logout()
                except Exception:
                    pass
            return None

        # Wait briefly and poll twice so incoming OTP emails have time to land
        for attempt in range(2):
            await asyncio.sleep(4 if attempt == 0 else 4)
            try:
                code = await asyncio.to_thread(_sync_check)
                if code:
                    return code, True, f"OTP retrieved automatically from {username}."
            except Exception as exc:
                logger.warning(f"IMAP OTP check failed: {exc}")
                return None, True, f"IMAP check error: {exc}"

        return None, True, f"Checked {username} inbox twice; OTP email not arrived yet."

    def generate_fill_audit_docx(
        self,
        user: User,
        job_title: str,
        company_name: str,
        url: str,
        portal_type: str,
        pipeline_stage: str,
        outcome_message: str,
        resume_label: str,
        portal_account_email: str,
        used_default_password: bool,
        field_results: List[Dict[str, Any]],
        cover_letter: str,
        logs: List[Dict[str, Any]],
        screenshot_filename: Optional[str] = None,
    ) -> str:
        """
        Generates a detailed .docx Audit Report documenting EVERY option, label, value,
        cover letter, portal login info (masked), execution log, and browser screenshot.
        """
        doc = Document()
        style = doc.styles["Normal"]
        style.font.name = "Calibri"
        style.font.size = Pt(10)

        # Header Title
        h = doc.add_heading("Career Page Auto-Apply & Form Fill Audit Report", level=0)
        for run in h.runs:
            run.font.color.rgb = RGBColor(29, 78, 216)

        sub = doc.add_paragraph(
            f"Generated by JobOrbit Playwright Engine · {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}"
        )
        sub.runs[0].font.size = Pt(9)
        sub.runs[0].font.color.rgb = RGBColor(100, 116, 139)

        # 1. Summary Table
        doc.add_heading("1. Application & Portal Summary", level=1)
        summary_rows = [
            ("Candidate", f"{user.full_name} ({user.email})"),
            ("Company & Role", f"{company_name} — {job_title}"),
            ("Career Link URL", url),
            ("Portal Platform", portal_type),
            ("Final Status", f"{pipeline_stage} — {outcome_message}"),
            ("Resume Attached", resume_label),
            (
                "Portal Account Used",
                f"{portal_account_email} ({'Unified Default Career Password Used (encrypted)' if used_default_password else 'Saved / Form Session'})",
            ),
        ]
        t_sum = doc.add_table(rows=len(summary_rows), cols=2)
        t_sum.style = "Table Grid"
        for idx, (k, v) in enumerate(summary_rows):
            c0 = t_sum.rows[idx].cells[0]
            c1 = t_sum.rows[idx].cells[1]
            c0.text = k
            c1.text = str(v)
            if c0.paragraphs[0].runs:
                c0.paragraphs[0].runs[0].bold = True

        # 2. All Fields & Options Filled Table
        doc.add_heading(f"2. Form Fields & Options Filled ({len(field_results)} Controls)", level=1)
        t_fields = doc.add_table(rows=1, cols=5)
        t_fields.style = "Table Grid"
        headers = ["#", "Field Label", "Type", "Value Entered / Selected", "Fill Result"]
        for i, ht in enumerate(headers):
            cell = t_fields.rows[0].cells[i]
            cell.text = ht
            if cell.paragraphs[0].runs:
                cell.paragraphs[0].runs[0].bold = True

        for idx, fr in enumerate(field_results, start=1):
            row = t_fields.add_row().cells
            row[0].text = str(idx)
            row[1].text = str(fr.get("label", ""))[:120]
            row[2].text = str(fr.get("control_type", "text"))
            val_txt = str(fr.get("value_filled", "") or "(left blank)")
            row[3].text = val_txt[:500] + ("..." if len(val_txt) > 500 else "")
            row[4].text = str(fr.get("fill_status", "UNKNOWN"))

        # 3. Cover Letter
        doc.add_heading("3. Cover Letter Text Used", level=1)
        doc.add_paragraph(cover_letter.strip() if cover_letter else "(No cover letter required on this form)")

        # 4. Execution Logs
        doc.add_heading("4. Playwright Step-by-Step Execution Log", level=1)
        for lg in logs:
            doc.add_paragraph(
                f"[{lg.get('action', '')}] ({lg.get('status', 'info')}) {lg.get('details', '')}",
                style="List Bullet",
            )

        # 5. Embedded Browser Screenshot
        if screenshot_filename:
            shot_path = os.path.join(SCREENSHOT_DIR, os.path.basename(screenshot_filename))
            if os.path.exists(shot_path):
                doc.add_heading("5. Verification Browser Screenshot", level=1)
                try:
                    doc.add_picture(shot_path, width=Inches(6.2))
                except Exception as pic_err:
                    doc.add_paragraph(f"(Screenshot saved as {screenshot_filename}; embed skipped: {pic_err})")

        safe_comp = re.sub(r"[^a-zA-Z0-9_-]", "_", company_name or "Company")[:25]
        safe_role = re.sub(r"[^a-zA-Z0-9_-]", "_", job_title or "Role")[:25]
        filename = f"Audit_{safe_comp}_{safe_role}_{user.id[:8]}_{uuid.uuid4().hex[:6]}.docx"
        out_path = os.path.join(AUDIT_DIR, filename)
        doc.save(out_path)
        return filename

    # ------------------------------------------------------------------
    # Cover Letter & Answer Synthesis
    # ------------------------------------------------------------------
    async def generate_cover_letter(
        self,
        user: User,
        profile: UserProfile,
        job_title: str,
        company_name: str,
        job_description: str,
        resume_doc: Optional[ResumeDocument] = None,
    ) -> str:
        """Generates a crisp, factual cover letter grounded strictly in UserProfile + uploaded ResumeDocument."""
        identity = build_candidate_identity(
            user=user,
            profile=profile,
            resume_doc=resume_doc,
            experiences=list(profile.experiences or []),
            skills=list(profile.skills or []),
            educations=list(profile.educations or []),
            certifications=list(profile.certifications or []),
        )
        skills = identity.get("skills")[:12]
        exps = identity.get("experiences") or []
        projects = identity.get("projects") or []

        exp_lines = []
        for e in exps[:3]:
            bullets = "; ".join((e.get("bullet_points") or [])[:2])
            exp_lines.append(f"- {e.get('title')} at {e.get('company')} ({e.get('start_date') or ''} - {e.get('end_date') or 'Present'}): {bullets}")

        proj_lines = []
        for p in projects[:3]:
            if isinstance(p, dict):
                proj_lines.append(f"- {p.get('name') or p.get('title') or 'Project'}: {str(p.get('description', ''))[:160]}")

        fallback_letter = self._deterministic_cover_letter(
            user=user,
            profile=profile,
            job_title=job_title,
            company_name=company_name,
            skills=skills,
            exps=exps,
            identity=identity,
        )

        # If any generative AI key (Gemini / OpenAI / Anthropic) is configured, generate a refined version while strictly preserving facts
        if llm_service.is_configured():
            prompt = (
                f"Write a concise, genuine 3-paragraph cover letter for {identity['full_name']} applying for "
                f"'{job_title}' at '{company_name}'.\n"
                f"STRICT RULES: Use ONLY the verified skills, roles, and projects listed below. "
                f"Never invent employers, metrics, or credentials.\n\n"
                f"Candidate Email: {identity.get('email') or user.email}\n"
                f"Phone: {identity.get('phone') or ''}\n"
                f"Location: {identity.get('location') or 'India'}\n"
                f"Skills: {', '.join(skills)}\n"
                f"Experience:\n" + "\n".join(exp_lines) + "\n"
                f"Projects:\n" + "\n".join(proj_lines) + "\n\n"
                f"Target Job Description Snippet:\n{(job_description or '')[:1500]}"
            )
            try:
                text = await llm_service.generate_text(
                    prompt=prompt,
                    system_prompt="You are a truthful career writing assistant. Output only the cover letter body without placeholders.",
                    json_mode=False,
                )
                if text and len(text.strip()) > 120 and "{" not in text[:10]:
                    return text.strip()
            except Exception as e:
                logger.warning(f"Cover letter LLM fallback triggered: {e}")

        return fallback_letter

    @staticmethod
    def _deterministic_cover_letter(
        user: User,
        profile: UserProfile,
        job_title: str,
        company_name: str,
        skills: List[str],
        exps: List[Any],
        identity: Optional[Dict[str, Any]] = None,
    ) -> str:
        ident = identity or {}
        top_skills = ", ".join(skills[:8]) if skills else "Linux, Cloud Infrastructure, Docker, AWS, and CI/CD"
        first_exp = exps[0] if exps else {}
        if isinstance(first_exp, dict):
            e_title, e_comp, e_bullets = first_exp.get("title"), first_exp.get("company"), first_exp.get("bullet_points") or []
        else:
            e_title, e_comp, e_bullets = getattr(first_exp, "title", ""), getattr(first_exp, "company", ""), getattr(first_exp, "bullet_points", []) or []

        recent_role = f"{e_title} at {e_comp}" if (e_title and e_comp) else (ident.get("headline") or profile.headline or "Linux Administrator")
        bullet_highlight = ""
        if e_bullets:
            bullet_highlight = f" Most recently as {recent_role}, I delivered hands-on engineering work including: {e_bullets[0]}."

        full_name = ident.get("full_name") or user.full_name
        email_val = ident.get("email") or user.email
        phone_val = ident.get("phone") or profile.phone or ""

        return (
            f"Dear Hiring Team at {company_name},\n\n"
            f"I am excited to apply for the {job_title} position at {company_name}. With practical experience as a {recent_role} "
            f"and core proficiency across {top_skills}, I am eager to contribute reliable, scalable engineering to your team.{bullet_highlight}\n\n"
            f"My background spans Linux administration, containerization, virtualization, automated deployment pipelines, and cloud operations. "
            f"I enjoy troubleshooting complex infrastructure issues, automating repetitive workflows, and collaborating closely with engineering teams "
            f"to keep production systems resilient.\n\n"
            f"Thank you for considering my application. I have attached my resume and welcome the opportunity to discuss how I can support {company_name}.\n\n"
            f"Best regards,\n"
            f"{full_name}\n"
            f"{email_val}"
            + (f" | {phone_val}" if phone_val else "")
        )

    # ------------------------------------------------------------------
    # Playwright Helpers: Context, Challenge Detection, Login/Signup, Form Extraction
    # ------------------------------------------------------------------
    @staticmethod
    async def _take_screenshot(page: Page, user_id: str, prefix: str) -> Optional[str]:
        try:
            filename = f"{prefix}_{user_id[:8]}_{uuid.uuid4().hex[:8]}.png"
            path = os.path.join(SCREENSHOT_DIR, filename)
            await page.screenshot(path=path, full_page=False)
            return filename
        except Exception as e:
            logger.warning(f"Screenshot failed: {e}")
            return None

    @staticmethod
    async def _detect_blocking_challenge(
        page: Page,
        include_form_captcha: bool = False,
        block_only_if_no_form: bool = False,
    ) -> Optional[str]:
        """
        Detects visible interactive CAPTCHA / Cloudflare Turnstile / human-verification gates.
        When block_only_if_no_form=True (pre-fill scan), only blocks immediately for full-page gates
        or when no fillable application form controls exist on the page, allowing inline form fields
        to be inspected and filled before stopping cleanly at the challenge prior to Submit.
        Never attempts to solve or bypass challenges.
        """
        try:
            info = await page.evaluate(
                """([includeFormCaptcha, blockOnlyIfNoForm]) => {
                    const bodyText = (document.body ? document.body.innerText : '').toLowerCase();
                    const title = (document.title || '').toLowerCase();
                    if (title.includes('just a moment') || bodyText.includes('verify you are human') || bodyText.includes('checking your browser')) {
                        return 'Cloudflare / Anti-bot human verification gate detected.';
                    }
                    const fillableCount = Array.from(document.querySelectorAll('input, textarea, select')).filter(el => {
                        const t = (el.type || '').toLowerCase();
                        if (['hidden', 'submit', 'button', 'reset'].includes(t)) return false;
                        const m = ((el.name || '') + ' ' + (el.id || '') + ' ' + (el.placeholder || '')).toLowerCase();
                        if (m.includes('captcha') || m.includes('g-recaptcha') || m.includes('turnstile')) return false;
                        const r = el.getBoundingClientRect();
                        return r.width > 10 && r.height > 10;
                    }).length;
                    if (blockOnlyIfNoForm && fillableCount >= 2) {
                        return null;
                    }
                    // Visible reCAPTCHA / hCaptcha / Cloudflare Turnstile challenge widgets (scroll centered for screenshot clarity)
                    const iframes = Array.from(document.querySelectorAll('iframe'));
                    for (const f of iframes) {
                        const src = (f.getAttribute('src') || '').toLowerCase();
                        const titleAttr = (f.getAttribute('title') || '').toLowerCase();
                        const idCls = ((f.id || '') + ' ' + (f.className || '')).toLowerCase();
                        const rect = f.getBoundingClientRect();
                        const visible = rect.width > 40 && rect.height > 20;
                        const isCf = src.includes('challenges.cloudflare.com') || src.includes('turnstile') || titleAttr.includes('cloudflare') || idCls.includes('cf-chl');
                        const isHc = src.includes('hcaptcha');
                        const isRc = (titleAttr.includes('recaptcha challenge') || (src.includes('recaptcha/api2/anchor') && !titleAttr.includes('badge')));
                        if (visible && (isCf || isHc || isRc)) {
                            const wrap = f.closest('[class*="turnstile" i], [id*="turnstile" i], [class*="captcha" i], div') || f;
                            wrap.scrollIntoView({ block: 'center' });
                            if (isCf) return 'Cloudflare Turnstile human verification ("Verify you are human") detected.';
                            if (isHc) return 'Interactive hCaptcha verification challenge detected on form.';
                            return 'Interactive CAPTCHA / verification challenge detected on form.';
                        }
                    }
                    // Also check mounted Cloudflare Turnstile token containers when iframe uses shadow DOM
                    const cfToken = document.querySelector('input[name="cf-turnstile-response"]');
                    if (cfToken) {
                        const cfHost = cfToken.closest('[class*="turnstile" i], [id*="cf-" i], div') || cfToken.parentElement;
                        if (cfHost && cfHost.getBoundingClientRect().height > 15 && !(cfToken.value || '').trim()) {
                            cfHost.scrollIntoView({ block: 'center' });
                            return 'Cloudflare Turnstile human verification ("Verify you are human") detected.';
                        }
                    }
                    if (includeFormCaptcha) {
                        const captchaInput = Array.from(document.querySelectorAll('input')).find(el => {
                            if (el.type === 'hidden') return false;
                            const r = el.getBoundingClientRect();
                            if (r.width === 0 || r.height === 0) return false;
                            const m = ((el.name || '') + ' ' + (el.id || '') + ' ' + (el.placeholder || '') + ' ' + (el.getAttribute('aria-label') || '')).toLowerCase();
                            return /\\bcaptcha\\b/.test(m);
                        });
                        if (captchaInput) {
                            return 'Visual image/text CAPTCHA input detected on form. Automated systems cannot solve CAPTCHAs — please complete verification manually on the portal.';
                        }
                    }
                    return null;
                }""",
                [include_form_captcha, block_only_if_no_form],
            )
            return info
        except Exception:
            return None

    async def _detect_form_captcha_info(
        self, scope: Page | Frame, page: Page, user_id: str
    ) -> Optional[Dict[str, Any]]:
        """
        Detects a visible portal-native image/text CAPTCHA input box and captures a zoomed screenshot
        of the CAPTCHA image so the human user can read and reply with the characters in Telegram or Web UI.
        Never attempts to solve or OCR CAPTCHAs automatically.
        """
        try:
            info = await scope.evaluate(
                """() => {
                    const input = Array.from(document.querySelectorAll('input')).find(el => {
                        if (el.type === 'hidden') return false;
                        const r = el.getBoundingClientRect();
                        if (r.width === 0 || r.height === 0) return false;
                        const m = ((el.name || '') + ' ' + (el.id || '') + ' ' + (el.placeholder || '') + ' ' + (el.getAttribute('aria-label') || '')).toLowerCase();
                        return /\\bcaptcha\\b/.test(m);
                    });
                    if (!input) return null;

                    let selector = '';
                    if (input.id) selector = `input[id="${input.id.replace(/"/g, '\\"')}"]`;
                    else if (input.name) selector = `input[name="${input.name.replace(/"/g, '\\"')}"]`;

                    const container = input.closest('.d-flex, [class*="captcha" i], .form-group, div') || input.parentElement;
                    if (container) container.scrollIntoView({ block: 'center' });
                    else input.scrollIntoView({ block: 'center' });

                    return {
                        selector,
                        label: input.placeholder || input.name || 'Captcha',
                    };
                }"""
            )
            if not info:
                return None

            await page.wait_for_timeout(300)
            clip_rect = await scope.evaluate(
                """() => {
                    const input = Array.from(document.querySelectorAll('input')).find(el => {
                        if (el.type === 'hidden') return false;
                        const m = ((el.name || '') + ' ' + (el.id || '') + ' ' + (el.placeholder || '')).toLowerCase();
                        return /\\bcaptcha\\b/.test(m);
                    });
                    if (!input) return null;
                    const parent = input.closest('div.d-flex, [class*="captcha" i], div') || input.parentElement;
                    const grand = parent && parent.parentElement ? parent.parentElement : parent;
                    const img = (grand && grand.querySelector('img, canvas')) || document.querySelector('img[src*="captcha" i], img[alt*="captcha" i]');
                    const target = img || grand || parent;
                    const r = target.getBoundingClientRect();
                    if (!r || r.width < 20 || r.height < 12) return null;
                    return {
                        x: Math.max(0, Math.floor(r.x) - 10),
                        y: Math.max(0, Math.floor(r.y) - 10),
                        width: Math.min(800, Math.ceil(r.width) + 20),
                        height: Math.min(400, Math.ceil(r.height) + 20),
                    };
                }"""
            )

            captcha_shot = None
            if clip_rect:
                try:
                    fname = f"captcha_{user_id[:8]}_{uuid.uuid4().hex[:8]}.png"
                    fpath = os.path.join(SCREENSHOT_DIR, fname)
                    await page.screenshot(path=fpath, clip=clip_rect)
                    captcha_shot = fname
                except Exception as ce:
                    logger.debug(f"Clipped captcha screenshot fallback to viewport: {ce}")

            if not captcha_shot:
                captcha_shot = await self._take_screenshot(page, user_id, "captcha")

            return {
                "selector": info.get("selector") or 'input[name*="captcha" i], input[id*="captcha" i]',
                "label": info.get("label") or "Captcha",
                "captcha_image_filename": captcha_shot,
            }
        except Exception as e:
            logger.debug(f"_detect_form_captcha_info error: {e}")
            return None

    async def _launch_hitl_session(
        self,
        session_id: str,
        user_id: str,
        playwright_inst: Any,
        browser: Any,
        resolver_fn: Any,
    ) -> None:
        """
        Keeps the live Playwright browser open up to HITL_TIMEOUT_SECONDS listening on a UNIX domain socket
        so any Uvicorn worker (Web UI or Telegram) can deliver the human's Captcha/OTP input into the exact same session.
        """
        sock_path = _hitl_socket_path(session_id)
        try:
            if os.path.exists(sock_path):
                os.unlink(sock_path)
        except Exception:
            pass

        done_event = asyncio.Event()
        result_lock = asyncio.Lock()

        async def handle_client(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
            try:
                raw = await asyncio.wait_for(reader.readline(), timeout=15.0)
                if not raw:
                    writer.write(json.dumps({"error": "Empty HITL request."}).encode("utf-8") + b"\n")
                    await writer.drain()
                    return
                req = json.loads(raw.decode("utf-8"))
                if req.get("user_id") != user_id:
                    writer.write(json.dumps({"error": "Unauthorized HITL session access."}).encode("utf-8") + b"\n")
                    await writer.drain()
                    return
                code = str(req.get("code") or "").strip()
                if not code:
                    writer.write(json.dumps({"error": "Verification code cannot be empty."}).encode("utf-8") + b"\n")
                    await writer.drain()
                    return

                async with result_lock:
                    resp = await resolver_fn(code)
                    writer.write(json.dumps(resp, default=str).encode("utf-8") + b"\n")
                    await writer.drain()
                    if resp.get("status") not in ("captcha_required", "otp_required"):
                        done_event.set()
            except Exception as exc:
                try:
                    writer.write(json.dumps({"status": "error", "message": f"HITL handler failed: {str(exc)[:200]}"}).encode("utf-8") + b"\n")
                    await writer.drain()
                except Exception:
                    pass
                done_event.set()
            finally:
                try:
                    writer.close()
                except Exception:
                    pass

        server = await asyncio.start_unix_server(handle_client, path=sock_path)

        async def lifecycle():
            try:
                await asyncio.wait_for(done_event.wait(), timeout=HITL_TIMEOUT_SECONDS)
            except asyncio.TimeoutError:
                logger.info(f"HITL browser session {session_id} timed out after {HITL_TIMEOUT_SECONDS}s.")
            except Exception as e:
                logger.warning(f"HITL lifecycle error for {session_id}: {e}")
            finally:
                server.close()
                try:
                    await server.wait_closed()
                except Exception:
                    pass
                try:
                    if os.path.exists(sock_path):
                        os.unlink(sock_path)
                except Exception:
                    pass
                try:
                    await browser.close()
                except Exception:
                    pass
                try:
                    await playwright_inst.stop()
                except Exception:
                    pass

        asyncio.create_task(lifecycle())

    async def resolve_hitl_challenge(
        self, user_id: str, session_id: str, code: str
    ) -> Dict[str, Any]:
        """Sends human-supplied CAPTCHA or OTP input to the live paused Playwright session (worker-agnostic)."""
        sock_path = _hitl_socket_path(session_id)
        if not os.path.exists(sock_path):
            return {
                "status": "session_expired",
                "message": "This live browser challenge session expired (3-minute limit). Please re-run the application link.",
            }
        try:
            reader, writer = await asyncio.wait_for(asyncio.open_unix_connection(sock_path), timeout=5.0)
            payload = json.dumps({"user_id": user_id, "code": code.strip()}).encode("utf-8") + b"\n"
            writer.write(payload)
            await writer.drain()
            raw_resp = await asyncio.wait_for(reader.readline(), timeout=60.0)
            writer.close()
            if not raw_resp:
                return {"status": "session_expired", "message": "No response from live browser session."}
            return json.loads(raw_resp.decode("utf-8"))
        except (FileNotFoundError, ConnectionRefusedError):
            return {
                "status": "session_expired",
                "message": "This live browser challenge session expired (3-minute limit). Please re-run the application link.",
            }
        except Exception as exc:
            return {
                "status": "error",
                "message": f"Failed to deliver code to live browser: {str(exc)[:180]}",
            }

    @staticmethod
    async def _detect_otp_wall(page: Page) -> bool:
        """Detects visible Email Verification / One-Time Passcode (OTP) input prompts."""
        try:
            return await page.evaluate(
                """() => {
                    const inputs = Array.from(document.querySelectorAll('input')).filter(el => {
                        const r = el.getBoundingClientRect();
                        return r.width > 0 && r.height > 0 && el.type !== 'hidden';
                    });
                    const text = (document.body ? document.body.innerText : '').toLowerCase();
                    const hasOtpText = (
                        text.includes('verification code') ||
                        text.includes('one-time') ||
                        text.includes('enter otp') ||
                        text.includes('enter the code') ||
                        text.includes('passcode') ||
                        text.includes('verify your email')
                    );
                    if (!hasOtpText) return false;
                    const otpInput = inputs.find(el => {
                        const meta = (el.name + ' ' + el.id + ' ' + el.placeholder + ' ' + (el.getAttribute('autocomplete') || '') + ' ' + (el.getAttribute('aria-label') || '')).toLowerCase();
                        return meta.includes('otp') || meta.includes('code') || meta.includes('pin') || meta.includes('token') || el.maxLength === 1 || el.type === 'number' || el.type === 'tel' || el.type === 'text';
                    });
                    return Boolean(otpInput);
                }"""
            )
        except Exception:
            return False

    async def _try_submit_otp(self, page: Page, otp_code: str) -> bool:
        """Fills either a single OTP textbox or split digit boxes and submits verification."""
        clean_code = otp_code.strip()
        if not clean_code:
            return False
        filled = await page.evaluate(
            """(code) => {
                const setVal = (el, val) => {
                    el.focus();
                    const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
                    setter.call(el, val);
                    el.dispatchEvent(new Event('input', { bubbles: true }));
                    el.dispatchEvent(new Event('change', { bubbles: true }));
                };
                const inputs = Array.from(document.querySelectorAll('input')).filter(el => {
                    const r = el.getBoundingClientRect();
                    return r.width > 0 && r.height > 0 && ['text', 'tel', 'number', ''].includes((el.type || '').toLowerCase());
                });
                // Split digit OTP boxes (maxlength=1)
                const singleDigitBoxes = inputs.filter(e => e.maxLength === 1);
                if (singleDigitBoxes.length >= 4 && singleDigitBoxes.length <= 8) {
                    for (let i = 0; i < Math.min(code.length, singleDigitBoxes.length); i++) {
                        setVal(singleDigitBoxes[i], code[i]);
                    }
                    return true;
                }
                const target = inputs.find(el => {
                    const meta = (el.name + ' ' + el.id + ' ' + el.placeholder + ' ' + (el.getAttribute('autocomplete') || '') + ' ' + (el.getAttribute('aria-label') || '')).toLowerCase();
                    return meta.includes('otp') || meta.includes('code') || meta.includes('passcode') || meta.includes('verify');
                }) || inputs[0];
                if (!target) return false;
                setVal(target, code);
                return true;
            }""",
            clean_code,
        )
        if not filled:
            return False
        await self._click_matching_button(page, ["verify", "confirm", "continue", "submit"])
        await page.wait_for_timeout(3000)
        return True

    @staticmethod
    async def _detect_auth_wall(page: Page) -> Dict[str, Any]:
        """Checks whether current page is showing a login or account registration wall."""
        try:
            return await page.evaluate(
                """() => {
                    const pwdInputs = Array.from(document.querySelectorAll('input[type="password"]')).filter(el => {
                        const r = el.getBoundingClientRect();
                        return r.width > 0 && r.height > 0;
                    });
                    if (pwdInputs.length === 0) {
                        return { has_auth_wall: false, mode: 'none' };
                    }
                    const text = (document.body ? document.body.innerText : '').toLowerCase();
                    const hasRegister = pwdInputs.length >= 2 ||
                        text.includes('create account') ||
                        text.includes('create an account') ||
                        text.includes('sign up') ||
                        text.includes('register');
                    const hasLogin = text.includes('sign in') || text.includes('log in') || text.includes('login');
                    return {
                        has_auth_wall: true,
                        mode: hasRegister && !hasLogin ? 'signup' : (hasLogin && hasRegister ? 'login_or_signup' : 'login'),
                        password_count: pwdInputs.length
                    };
                }"""
            )
        except Exception:
            return {"has_auth_wall": False, "mode": "none"}

    async def _resolve_otp_if_needed(
        self,
        db: AsyncSession,
        context: BrowserContext,
        page: Page,
        user: User,
        domain: str,
        otp_code: Optional[str],
        logs: List[Dict[str, Any]],
    ) -> Tuple[bool, Optional[str]]:
        """
        If an OTP / email verification wall is visible:
        1. Uses user-provided otp_code if present.
        2. Otherwise checks user's connected Gmail IMAP inbox for a recent verification code.
        3. If still missing, saves Playwright storage_state and returns ('__OTP_REQUIRED__:' + detail).
        """
        now_iso = lambda: datetime.now(timezone.utc).isoformat()
        if not await self._detect_otp_wall(page):
            return True, None

        logs.append({
            "timestamp": now_iso(),
            "action": "OTP_WALL_DETECTED",
            "details": f"Email OTP / Verification Code prompt detected on {domain}.",
            "status": "info",
        })

        code_to_use = otp_code.strip() if otp_code and otp_code.strip() else None
        if code_to_use:
            logs.append({"timestamp": now_iso(), "action": "OTP_MANUAL_ENTRY", "details": "Applying user-supplied OTP verification code.", "status": "info"})
        else:
            auto_code, imap_ok, imap_note = await self._fetch_recent_otp_from_imap(db, user.id, domain)
            if auto_code:
                code_to_use = auto_code
                logs.append({"timestamp": now_iso(), "action": "OTP_AUTO_FETCHED_IMAP", "details": f"Retrieved OTP code from Gmail IMAP inbox: {imap_note}", "status": "success"})
            else:
                await context.storage_state(path=_state_file_path(user.id, domain))
                extra = (
                    "Enter the OTP code sent to your email below to verify and continue."
                    if not imap_ok
                    else f"{imap_note} Enter the OTP code manually below once it arrives."
                )
                return False, f"__OTP_REQUIRED__:{extra}"

        submitted = await self._try_submit_otp(page, code_to_use)
        if not submitted or await self._detect_otp_wall(page):
            await context.storage_state(path=_state_file_path(user.id, domain))
            return False, "__OTP_REQUIRED__:OTP code was not accepted or an additional code is needed. Please verify the code and try again."

        await context.storage_state(path=_state_file_path(user.id, domain))
        logs.append({"timestamp": now_iso(), "action": "OTP_VERIFIED", "details": f"OTP accepted on {domain}. Session state saved.", "status": "success"})
        return True, None

    async def _handle_auth_wall(
        self,
        db: AsyncSession,
        context: BrowserContext,
        page: Page,
        user: User,
        profile: UserProfile,
        domain: str,
        portal_email: Optional[str],
        portal_password: Optional[str],
        auto_create_account: bool,
        otp_code: Optional[str],
        logs: List[Dict[str, Any]],
    ) -> Tuple[bool, Optional[str], bool]:
        """
        Handles login, unified default password lookup/creation, candidate account creation, and OTP verification.
        Returns (authenticated_or_progressed, message_if_blocked, used_default_password).
        """
        now_iso = lambda: datetime.now(timezone.utc).isoformat()
        saved_cred = await self.get_portal_credential(db, user.id, domain)
        default_pwd = await self.get_default_portal_password(db, user.id, create_if_missing=auto_create_account)
        use_email = portal_email or (saved_cred["email"] if saved_cred else user.email)
        use_password = portal_password or (saved_cred["password"] if saved_cred else (default_pwd or ""))
        used_default = bool(not portal_password and (not saved_cred or saved_cred.get("password") == default_pwd) and default_pwd)

        if not use_password and not auto_create_account:
            return False, (
                f"Career portal ({domain}) requires Sign In or Account Creation. "
                f"Set your Default Career Password or enable 'Auto-Create Portal Account'."
            ), False

        first_name = (user.full_name or "Candidate").split()[0]
        last_name = " ".join((user.full_name or "").split()[1:]) or "Applicant"
        auth_state = await self._detect_auth_wall(page)
        auth_mode = auth_state.get("mode", "login")

        # 1. Attempt Sign In first when page is not exclusively a Sign-Up form
        if use_password and auth_mode != "signup":
            logs.append({
                "timestamp": now_iso(),
                "action": "PORTAL_LOGIN_ATTEMPT",
                "details": f"Attempting Sign In on {domain} as {use_email} ({'Default Portal Password' if used_default else 'Saved/Custom Password'})",
                "status": "info",
            })
            filled_login = await page.evaluate(
                """(creds) => {
                    const emailEl = document.querySelector('input[type="email"], input[name*="email" i], input[id*="email" i], input[name*="user" i], input[id*="user" i]');
                    const pwdEl = document.querySelector('input[type="password"]');
                    if (!emailEl || !pwdEl) return false;
                    const setVal = (el, val) => {
                        el.focus();
                        const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
                        setter.call(el, val);
                        el.dispatchEvent(new Event('input', { bubbles: true }));
                        el.dispatchEvent(new Event('change', { bubbles: true }));
                    };
                    setVal(emailEl, creds.email);
                    setVal(pwdEl, creds.password);
                    return true;
                }""",
                {"email": use_email, "password": use_password},
            )
            if filled_login:
                clicked = await self._click_matching_button(page, ["sign in", "log in", "login", "continue", "submit"])
                if clicked:
                    await page.wait_for_timeout(2500)
                    otp_ok, otp_msg = await self._resolve_otp_if_needed(db, context, page, user, domain, otp_code, logs)
                    if not otp_ok:
                        return False, otp_msg, used_default
                    wall_after = await self._detect_auth_wall(page)
                    if not wall_after.get("has_auth_wall"):
                        await self.save_portal_credential(db, user.id, domain, use_email, use_password, created_via_agent=False)
                        await context.storage_state(path=_state_file_path(user.id, domain))
                        logs.append({"timestamp": now_iso(), "action": "PORTAL_LOGIN_SUCCESS", "details": f"Authenticated on {domain}.", "status": "success"})
                        return True, None, used_default

        # 2. Attempt Create Account / Sign Up using unified default password
        if auto_create_account:
            new_password = use_password or (await self.get_default_portal_password(db, user.id, create_if_missing=True))
            used_default = bool(not portal_password and new_password == default_pwd) or used_default

            # Only click a Create Account / Sign Up switcher link/tab if we're currently on a Login form
            current_wall = await self._detect_auth_wall(page)
            if current_wall.get("mode") != "signup":
                switched = await page.evaluate(
                    """() => {
                        const els = Array.from(document.querySelectorAll('a, [role="tab"], button:not([type="submit"])'));
                        for (const pat of ['create account', 'create an account', 'sign up', 'register', 'new user']) {
                            for (const el of els) {
                                const r = el.getBoundingClientRect();
                                if (r.width === 0 || r.height === 0) continue;
                                const txt = (el.innerText || '').toLowerCase();
                                if (txt.includes(pat)) {
                                    el.click();
                                    return true;
                                }
                            }
                        }
                        return false;
                    }"""
                )
                if switched:
                    await page.wait_for_timeout(1500)

            logs.append({
                "timestamp": now_iso(),
                "action": "PORTAL_ACCOUNT_CREATE",
                "details": f"Creating candidate account on {domain} for {use_email} using unified Default Career Password.",
                "status": "info",
            })
            created = await page.evaluate(
                """(data) => {
                    const setVal = (el, val) => {
                        if (!el) return;
                        el.focus();
                        const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
                        setter.call(el, val);
                        el.dispatchEvent(new Event('input', { bubbles: true }));
                        el.dispatchEvent(new Event('change', { bubbles: true }));
                    };
                    const inputs = Array.from(document.querySelectorAll('input')).filter(e => {
                        const r = e.getBoundingClientRect();
                        return r.width > 0 && r.height > 0 && e.type !== 'hidden';
                    });
                    let filledPwd = 0;
                    for (const el of inputs) {
                        const meta = (el.name + ' ' + el.id + ' ' + el.placeholder + ' ' + (el.getAttribute('aria-label') || '')).toLowerCase();
                        if (el.type === 'password') {
                            setVal(el, data.password);
                            filledPwd++;
                        } else if (el.type === 'email' || meta.includes('email')) {
                            setVal(el, data.email);
                        } else if (meta.includes('first')) {
                            setVal(el, data.first_name);
                        } else if (meta.includes('last')) {
                            setVal(el, data.last_name);
                        } else if (meta.includes('name') || meta.includes('user')) {
                            setVal(el, data.full_name);
                        } else if (el.type === 'checkbox') {
                            if (!el.checked) el.click();
                        }
                    }
                    return filledPwd > 0;
                }""",
                {
                    "email": use_email,
                    "password": new_password,
                    "first_name": first_name,
                    "last_name": last_name,
                    "full_name": user.full_name or "Candidate",
                },
            )
            if created:
                await self._click_matching_button(page, ["create account", "sign up", "register", "submit", "continue"])
                await page.wait_for_timeout(2500)
                await self.save_portal_credential(db, user.id, domain, use_email, new_password, created_via_agent=True)
                await context.storage_state(path=_state_file_path(user.id, domain))

                # Check if registration triggered an Email OTP Verification prompt
                otp_ok, otp_msg = await self._resolve_otp_if_needed(db, context, page, user, domain, otp_code, logs)
                if not otp_ok:
                    return False, otp_msg, used_default

                wall_after = await self._detect_auth_wall(page)
                if not wall_after.get("has_auth_wall"):
                    logs.append({"timestamp": now_iso(), "action": "PORTAL_ACCOUNT_CREATED", "details": f"Created candidate portal account and saved encrypted credentials for {domain}.", "status": "success"})
                    return True, None, used_default
                return False, (
                    f"Submitted registration for {use_email} on {domain} (saved with your Default Career Password), "
                    f"but portal requires email confirmation link or additional verification."
                ), used_default

        return False, f"Portal {domain} requires manual login or email verification before accessing the application form.", used_default

    @staticmethod
    async def _click_matching_button(scope: Page | Frame, patterns: List[str]) -> bool:
        try:
            return await scope.evaluate(
                """(patterns) => {
                    const scoreContainer = (root) => {
                        const clsId = ((root.id || '') + ' ' + (root.className || '')).toLowerCase();
                        if (/search|filter|newsletter|subscribe|cookie/.test(clsId)) return -10;
                        let score = 0;
                        if (root.querySelector('input[type="file"]')) score += 10;
                        if (root.querySelector('input[type="email"]')) score += 5;
                        if (root.querySelector('textarea')) score += 4;
                        score += root.querySelectorAll('input:not([type="hidden"]):not([type="submit"]):not([type="button"]):not([type="search"]), textarea, select').length;
                        return score;
                    };
                    const activeForm = Array.from(document.querySelectorAll('form, [role="dialog"], [aria-modal="true"]'))
                        .filter(el => el.getBoundingClientRect().height > 20)
                        .sort((a, b) => scoreContainer(b) - scoreContainer(a))[0];

                    const pools = activeForm
                        ? [activeForm.querySelectorAll('button, a, input[type="submit"], [role="button"]'), document.querySelectorAll('button, a, input[type="submit"], [role="button"]')]
                        : [document.querySelectorAll('button, a, input[type="submit"], [role="button"]')];

                    for (const pool of pools) {
                        const candidates = Array.from(pool);
                        for (const pat of patterns) {
                            for (const el of candidates) {
                                if (el.disabled || el.closest('nav, footer')) continue;
                                const rect = el.getBoundingClientRect();
                                if (rect.width === 0 || rect.height === 0) continue;
                                const txt = (el.innerText || el.value || el.getAttribute('aria-label') || '').toLowerCase().replace(/\\s+/g, ' ').trim();
                                if (!txt || txt.length > 60) continue;
                                if (txt === pat || txt.includes(pat)) {
                                    el.scrollIntoView({ block: 'center' });
                                    el.click();
                                    return true;
                                }
                            }
                        }
                    }
                    return false;
                }""",
                patterns,
            )
        except Exception:
            return False

    @staticmethod
    def _build_role_keywords(profile: Optional[UserProfile], preferred_role_title: str = "") -> Dict[str, Any]:
        preferred = (preferred_role_title or "").strip()
        target_roles: List[str] = []
        skill_terms: List[str] = []
        if profile:
            for r in (profile.target_roles or []):
                if str(r).strip():
                    target_roles.append(str(r).strip())
            if profile.headline and profile.headline.strip():
                target_roles.append(profile.headline.strip())
            for s in (profile.skills or []):
                name = getattr(s, "name", "")
                if name and len(name) >= 2:
                    skill_terms.append(name.strip())
        if not target_roles:
            target_roles = ["devops", "cloud", "linux", "infrastructure", "software", "engineer", "developer"]
        return {
            "preferred": preferred,
            "target_roles": target_roles[:8],
            "skills": skill_terms[:20],
        }

    async def _resolve_form_scope(
        self,
        page: Page,
        url: str,
        profile: Optional[UserProfile] = None,
        preferred_role_title: str = "",
        logs: Optional[List[Dict[str, Any]]] = None,
    ) -> Tuple[Page, Page | Frame, str]:
        """
        Finds the target Page, embedded ATS Frame, and selected role title containing real application form fields.
        Handles:
          1) Direct job application pages & embedded ATS iframes (Greenhouse, Lever, Ashby, Workday, SmartRecruiters, Zoho, etc.)
          2) Ashby /application URLs
          3) Landing on job description pages with an Apply CTA (same-tab redirect, modal popup, or new tab)
          4) General company career directories / job boards (expands/opens highest-matching role card, then clicks Apply)
        """
        selected_role_title = ""
        now_iso = lambda: datetime.now(timezone.utc).isoformat()

        async def _count_app_inputs(target: Page | Frame) -> int:
            try:
                return await target.evaluate(
                    """() => {
                        const isHiddenOrFilter = (el) => {
                            const t = (el.type || '').toLowerCase();
                            if (['hidden', 'submit', 'button', 'reset', 'search', 'image'].includes(t)) return true;
                            const meta = ((el.name || '') + ' ' + (el.id || '') + ' ' + (el.placeholder || '') + ' ' + (el.getAttribute('aria-label') || '')).toLowerCase();
                            if (/g-recaptcha|h-captcha|turnstile|newsletter|subscribe|cookie|search|keyword|filter/.test(meta)) return true;
                            if (el.closest('nav, header, footer, aside, [role="search"], [class*="filter" i], [id*="filter" i]')) return true;
                            if (t !== 'file') {
                                const r = el.getBoundingClientRect();
                                if (r.width < 5 || r.height < 5) return true;
                            }
                            return false;
                        };

                        // Prefer genuine <form> or modal dialog containing applicant controls
                        const containers = Array.from(document.querySelectorAll('form, [role="dialog"], [aria-modal="true"]'));
                        let bestCount = 0;
                        for (const box of containers) {
                            const br = box.getBoundingClientRect();
                            if (br.width < 40 || br.height < 40) continue;
                            const boxMeta = ((box.id || '') + ' ' + (box.className || '') + ' ' + (box.getAttribute('role') || '')).toLowerCase();
                            if (/search|filter|newsletter|cookie/.test(boxMeta)) continue;
                            const ctrls = Array.from(box.querySelectorAll('input, textarea, select')).filter(el => !isHiddenOrFilter(el));
                            const nonToggle = ctrls.filter(el => !['checkbox', 'radio'].includes((el.type || '').toLowerCase()));
                            if (nonToggle.length >= 2 || ctrls.some(e => (e.type || '').toLowerCase() === 'file')) {
                                bestCount = Math.max(bestCount, ctrls.length);
                            }
                        }
                        if (bestCount >= 2) return bestCount;

                        // Fallback for SPA forms rendered without <form> (require clear applicant input signature, never filter checkboxes alone)
                        const loose = Array.from(document.querySelectorAll('input, textarea, select')).filter(el => !isHiddenOrFilter(el));
                        const hasFile = loose.some(e => (e.type || '').toLowerCase() === 'file');
                        const hasEmail = loose.some(e => (e.type || '').toLowerCase() === 'email' || /email/i.test((e.name || '') + ' ' + (e.placeholder || '')));
                        const hasTextarea = loose.some(e => e.tagName.toLowerCase() === 'textarea');
                        const nonToggle = loose.filter(e => !['checkbox', 'radio'].includes((e.type || '').toLowerCase()));
                        if (hasFile || (hasEmail && nonToggle.length >= 2) || (hasTextarea && nonToggle.length >= 2)) {
                            return loose.length;
                        }
                        return 0;
                    }"""
                )
            except Exception:
                return 0

        async def _find_frame_or_page(p: Page) -> Optional[Page | Frame]:
            for frame in p.frames:
                f_url = (frame.url or "").lower()
                if any(ats in f_url for ats in ["greenhouse", "lever.co", "ashbyhq", "workday", "smartrecruiters", "bamboohr", "breezy", "recruitee", "zohorecruit"]):
                    if await _count_app_inputs(frame) >= 2:
                        return frame
            if await _count_app_inputs(p) >= 2:
                return p
            for frame in p.frames:
                if frame != p.main_frame and await _count_app_inputs(frame) >= 2:
                    return frame
            return None

        async def _try_click_apply(curr_page: Page) -> Tuple[Page, bool]:
            apply_res = await curr_page.evaluate(
                """() => {
                    const candidates = Array.from(document.querySelectorAll('a, button, [role="button"], input[type="submit"], input[type="button"]'));
                    const patterns = [
                        'apply for this job', 'apply now', 'apply to this job', 'apply to job',
                        'apply for this position', 'apply for role', 'start application',
                        'easy apply', 'apply online', 'apply here', 'apply'
                    ];
                    // Prefer Apply button inside an expanded card or main content over chrome
                    for (const pat of patterns) {
                        for (const el of candidates) {
                            if (el.disabled || el.closest('nav, header, footer')) continue;
                            const rect = el.getBoundingClientRect();
                            if (rect.width === 0 || rect.height === 0) continue;
                            const txt = (el.innerText || el.value || el.getAttribute('aria-label') || '').toLowerCase().replace(/\\s+/g, ' ').trim();
                            if (!txt || txt.length > 48) continue;
                            const matched = (txt === pat || (pat !== 'apply' && txt.includes(pat)) || (pat === 'apply' && /^apply\\b/.test(txt)));
                            if (!matched) continue;
                            const href = el.getAttribute('href') || '';
                            if (href && /^https?:\\/\\//i.test(href) && !el.closest('[role="dialog"]')) {
                                return { action: 'goto', href };
                            }
                            el.scrollIntoView({ block: 'center' });
                            el.click();
                            return { action: 'clicked', label: txt };
                        }
                    }
                    return { action: 'none' };
                }"""
            )

            next_page = curr_page
            act = (apply_res or {}).get("action", "none")
            if act == "goto" and apply_res.get("href"):
                try:
                    await next_page.goto(apply_res["href"], timeout=30000, wait_until="domcontentloaded")
                    await next_page.wait_for_timeout(2500)
                    return next_page, True
                except Exception:
                    return next_page, False
            if act == "clicked":
                pages_before = len(curr_page.context.pages)
                await curr_page.wait_for_timeout(2500)
                if len(curr_page.context.pages) > pages_before:
                    next_page = curr_page.context.pages[-1]
                    try:
                        await next_page.wait_for_load_state("domcontentloaded", timeout=15000)
                        await next_page.wait_for_timeout(1800)
                    except Exception:
                        pass
                return next_page, True
            return next_page, False

        async def _try_open_matching_job_card(curr_page: Page) -> Tuple[Page, str]:
            kw_data = self._build_role_keywords(profile, preferred_role_title)
            pick_res = await curr_page.evaluate(
                """(kwData) => {
                    const preferred = (kwData.preferred || '').toLowerCase().trim();
                    const roles = (kwData.target_roles || []).map(x => x.toLowerCase());
                    const skills = (kwData.skills || []).map(x => x.toLowerCase());
                    const badNav = /^(home|about|about us|careers|jobs|services|products|blog|blogs|contact|contact us|privacy|terms|login|sign in|search|filters?)$/i;

                    const scoreTitle = (title) => {
                        const tl = title.toLowerCase();
                        let s = 1;
                        if (preferred && tl === preferred) s += 200;
                        else if (preferred && (tl.includes(preferred) || preferred.includes(tl))) s += 120;
                        for (const r of roles) {
                            for (const w of r.split(/[\\s/,|&-]+/).filter(x => x.length >= 3)) {
                                if (tl.includes(w)) s += 20;
                            }
                        }
                        for (const sk of skills) {
                            if (sk.length >= 2 && tl.includes(sk)) s += 10;
                        }
                        if (/engineer|developer|devops|cloud|linux|sre|architect|admin|analyst|software|qa|backend|fullstack|data/i.test(tl)) s += 5;
                        return s;
                    };

                    const candidates = [];
                    const seenTitles = new Set();

                    // Strategy 1: Links that look like individual job postings
                    for (const a of Array.from(document.querySelectorAll('a[href]'))) {
                        if (a.closest('nav, header, footer')) continue;
                        const r = a.getBoundingClientRect();
                        if (r.width === 0 || r.height === 0) continue;
                        const href = (a.getAttribute('href') || '').trim();
                        const tlHref = href.toLowerCase();
                        const txt = (a.innerText || '').replace(/\\s+/g, ' ').trim();
                        if (!txt || txt.length < 4 || txt.length > 110 || badNav.test(txt)) continue;
                        const looksLikeJobHref = /(\\/jobs?\\/|\\/careers?\\/.+|\\/positions?\\/|\\/openings?\\/|\\/roles?\\/|greenhouse\\.io|lever\\.co|ashbyhq\\.com|workday|smartrecruiters|breezy|bamboohr|zohorecruit)/i.test(tlHref);
                        if (!looksLikeJobHref) continue;
                        const heading = a.querySelector('h1, h2, h3, h4');
                        const title = (heading ? heading.innerText : txt).replace(/\\s+/g, ' ').trim().split('\\n')[0].slice(0, 90);
                        if (!title || badNav.test(title) || seenTitles.has(title.toLowerCase())) continue;
                        seenTitles.add(title.toLowerCase());
                        candidates.push({ title, score: scoreTitle(title) + 12, kind: 'href', el: a, href: a.href || href });
                    }

                    // Strategy 2: Job listing cards with heading (h2/h3/h4) + action button (expand/view/apply/arrow) or clickable card
                    for (const h of Array.from(document.querySelectorAll('h2, h3, h4'))) {
                        if (h.closest('nav, header, footer')) continue;
                        const hr = h.getBoundingClientRect();
                        if (hr.width === 0 || hr.height === 0) continue;
                        const title = (h.innerText || '').replace(/\\s+/g, ' ').trim();
                        if (!title || title.length < 4 || title.length > 90 || badNav.test(title)) continue;
                        const card = h.closest('[class*="card" i], [class*="job" i], [class*="role" i], [class*="position" i], [class*="border" i], li, article, section > div > div');
                        if (!card) continue;
                        const cardText = (card.innerText || '').trim();
                        if (cardText.length > 1200) continue; // Avoid capturing huge wrapper sections
                        const btn = card.querySelector('button, a, [role="button"]');
                        if (!btn) continue;
                        const br = btn.getBoundingClientRect();
                        if (br.width === 0 || br.height === 0) continue;
                        const aria = (btn.getAttribute('aria-label') || '').toLowerCase();
                        const btnTxt = (btn.innerText || '').toLowerCase();
                        const hasCardCta = /expand|view|detail|apply|open|more|select/.test(aria + ' ' + btnTxt) || Boolean(btn.querySelector('svg'));
                        if (!hasCardCta) continue;
                        if (seenTitles.has(title.toLowerCase())) continue;
                        seenTitles.add(title.toLowerCase());
                        const extra = /engineer|developer|devops|cloud|linux|data|qa|intern|manager|architect|analyst|designer|consultant/i.test(title) ? 15 : 0;
                        candidates.push({ title, score: scoreTitle(title) + extra, kind: 'button', el: btn });
                    }

                    if (!candidates.length) return { found: false };
                    candidates.sort((a, b) => b.score - a.score);
                    const best = candidates[0];
                    best.el.scrollIntoView({ block: 'center' });
                    if (best.kind === 'href' && best.href && /^https?:\\/\\//i.test(best.href)) {
                        // Also allow direct navigation if external ATS link
                        return { found: true, action: 'goto', href: best.href, title: best.title };
                    }
                    best.el.click();
                    return { found: true, action: 'clicked', title: best.title };
                }""",
                kw_data,
            )
            if not pick_res or not pick_res.get("found"):
                return curr_page, ""

            role_title = str(pick_res.get("title") or "").strip()
            next_page = curr_page
            if pick_res.get("action") == "goto" and pick_res.get("href"):
                try:
                    await next_page.goto(pick_res["href"], timeout=30000, wait_until="domcontentloaded")
                    await next_page.wait_for_timeout(2500)
                except Exception:
                    pass
            else:
                pages_before = len(curr_page.context.pages)
                await curr_page.wait_for_timeout(2200)
                if len(curr_page.context.pages) > pages_before:
                    next_page = curr_page.context.pages[-1]
                    try:
                        await next_page.wait_for_load_state("domcontentloaded", timeout=15000)
                        await next_page.wait_for_timeout(1800)
                    except Exception:
                        pass
            return next_page, role_title

        # 1. Check embedded ATS iframes or direct form on landing page
        found = await _find_frame_or_page(page)
        if found:
            return page, found, selected_role_title

        # Ensure lazy-loaded React/Next/SPA career sections have hydrated into the DOM
        try:
            await page.wait_for_timeout(1200)
            await page.evaluate("window.scrollTo(0, Math.min(document.body.scrollHeight * 0.55, 1600))")
            await page.wait_for_timeout(800)
            found = await _find_frame_or_page(page)
            if found:
                return page, found, selected_role_title
        except Exception:
            pass

        # 2. Ashby SPA convention: append /application if on a posting URL
        if "jobs.ashbyhq.com" in url.lower() and not url.rstrip("/").endswith("/application"):
            try:
                await page.goto(url.rstrip("/") + "/application", timeout=25000, wait_until="networkidle")
                await page.wait_for_timeout(1200)
                found = await _find_frame_or_page(page)
                if found:
                    return page, found, selected_role_title
            except Exception:
                pass

        # 3. Decide whether landing page is a multi-job board or a single-role JD page
        is_multi_job_board = False
        try:
            is_multi_job_board = await page.evaluate(
                """() => {
                    const applyBtns = Array.from(document.querySelectorAll('a, button, [role="button"]')).filter(el => {
                        if (el.closest('nav, header, footer')) return false;
                        const r = el.getBoundingClientRect();
                        if (r.width === 0 || r.height === 0) return false;
                        const txt = (el.innerText || el.getAttribute('aria-label') || '').toLowerCase().trim();
                        return /^apply(\\b|\\s)/.test(txt) || /expand job|view job|view details/.test(txt);
                    });
                    return applyBtns.length >= 2;
                }"""
            )
        except Exception:
            is_multi_job_board = False

        active_page = page
        if not is_multi_job_board:
            # Try direct Apply CTA first on single-job description pages
            active_page, clicked_apply = await _try_click_apply(active_page)
            if clicked_apply:
                found_after = await _find_frame_or_page(active_page)
                if found_after:
                    return active_page, found_after, selected_role_title

        # 4. Career directory / multi-job listing page (or no standalone Apply button found):
        #    Pick & open best-matching job card against candidate profile, then click Apply if needed
        active_page, picked_title = await _try_open_matching_job_card(active_page)
        if picked_title:
            selected_role_title = picked_title
            if logs is not None:
                logs.append({
                    "timestamp": now_iso(),
                    "action": "BOARD_ROLE_SELECTED",
                    "details": f"Opened matching career listing '{picked_title}' on job board.",
                    "status": "info",
                })
            found_card = await _find_frame_or_page(active_page)
            if found_card:
                return active_page, found_card, selected_role_title

            # Expanding/opening the job card often reveals the 'Apply Now' CTA or form
            active_page, clicked_apply_after_card = await _try_click_apply(active_page)
            if clicked_apply_after_card:
                found_modal = await _find_frame_or_page(active_page)
                if found_modal:
                    return active_page, found_modal, selected_role_title

        # Final fallback if multi-job card match skipped a lone Apply CTA
        if is_multi_job_board:
            active_page, clicked_apply_fallback = await _try_click_apply(active_page)
            if clicked_apply_fallback:
                found_fb = await _find_frame_or_page(active_page)
                if found_fb:
                    return active_page, found_fb, selected_role_title

        return active_page, active_page, selected_role_title

    async def _extract_job_metadata_and_fields(
        self,
        scope: Page | Frame,
        page: Page,
        url: str,
        selected_role_title: str = "",
    ) -> Tuple[Dict[str, str], List[Dict[str, Any]]]:
        """Extracts job title, company, location, JD text, and real application form controls."""
        meta = await page.evaluate(
            """(selectedRoleTitle) => {
                const titleTag = document.title || '';
                const h1 = document.querySelector('h1');
                const h1Text = h1 ? h1.innerText.trim() : '';
                const modalTitleEl = document.querySelector('[role="dialog"] h1, [role="dialog"] h2, [role="dialog"] h3, [aria-modal="true"] h2, [aria-modal="true"] h3');
                const modalTitle = modalTitleEl ? modalTitleEl.innerText.trim() : '';
                const ogSite = document.querySelector('meta[property="og:site_name"]')?.getAttribute('content') || '';
                const mainEl = document.querySelector('[role="dialog"], main, [role="main"], article, .job-description, #content') || document.body;
                const jdText = mainEl ? mainEl.innerText.trim() : '';
                return { titleTag, h1Text, modalTitle, ogSite, selectedRoleTitle: selectedRoleTitle || '', jdText: jdText.slice(0, 6000) };
            }""",
            selected_role_title or "",
        )

        # Clean job title and company heuristics
        sel_role = (meta.get("selectedRoleTitle") or "").strip()
        h1_text = (meta.get("h1Text") or "").strip()
        modal_title = (meta.get("modalTitle") or "").strip()
        raw_title = sel_role or modal_title or h1_text or meta.get("titleTag") or "Software / DevOps Role"
        if h1_text and not sel_role:
            # Prefer cleaner modal heading if page <h1> is generic/long marketing copy
            if modal_title and (len(h1_text) > 70 or h1_text.lower() in ["careers", "jobs", "join us", "work with us"]):
                raw_title = modal_title
        company_name = meta.get("ogSite") or ""

        # Parse "Job Application for X at Company" or "Role @ Company"
        m_at = re.search(r'(?:job application for\s+)?(.+?)\s+(?:at|@|\||-)\s+([A-Za-z0-9\s.&_-]{2,40})$', meta.get("titleTag", ""), re.I)
        if m_at:
            if not sel_role and not meta.get("h1Text"):
                raw_title = m_at.group(1).strip()
            if not company_name or company_name.lower() in ["greenhouse", "lever", "ashby", "jobs"]:
                company_name = m_at.group(2).strip()

        raw_title = re.sub(r'^Job Application for\s+|^Application:\s*', '', raw_title, flags=re.I).strip()
        if not company_name or company_name.lower() in ["jobs", "careers", "greenhouse", "ashby", "lever", "rippling", "rippling recruiting", "workday", "smartrecruiters"]:
            # Derive from URL path or domain (e.g. ats.rippling.com/<company>/jobs/...)
            parsed = urlparse(url)
            parts = [p for p in parsed.path.split("/") if p]
            if any(h in parsed.netloc.lower() for h in ["greenhouse.io", "lever.co", "ashbyhq.com", "rippling.com", "smartrecruiters.com"]) and parts:
                company_name = parts[0].replace("-", " ").title()
            else:
                company_name = _extract_domain(url).split(".")[0].title()

        fields = await scope.evaluate(
            """() => {
                const results = [];
                const seenSelectors = new Set();

                const isStyleHidden = (el) => {
                    const cs = window.getComputedStyle(el);
                    if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity || '1') === 0) return true;
                    let cur = el.parentElement;
                    for (let depth = 0; depth < 4 && cur; depth++) {
                        const wcs = window.getComputedStyle(cur);
                        const wr = cur.getBoundingClientRect();
                        if (wcs.display === 'none' || wcs.visibility === 'hidden') return true;
                        if (wcs.overflow === 'hidden' && (wr.width <= 3 || wr.height <= 3)) return true;
                        cur = cur.parentElement;
                    }
                    return false;
                };

                const isIgnorable = (el) => {
                    if (el.disabled || el.readOnly) return true;
                    const tag = el.tagName.toLowerCase();
                    const role = (el.getAttribute('role') || '').toLowerCase();
                    const type = role === 'combobox' && tag !== 'input' && tag !== 'select'
                        ? 'combobox'
                        : (tag === 'textarea' ? 'textarea' : (tag === 'select' ? 'select' : (el.type || 'text').toLowerCase()));
                    if (['hidden', 'submit', 'button', 'reset', 'search', 'image'].includes(type)) return true;
                    const cls = String(el.className || '').toLowerCase();
                    if (cls.includes('readonly') || cls.includes('requiredinput') || cls.includes('dropzone-input')) return true;
                    if (type !== 'file' && type !== 'checkbox' && type !== 'radio' && isStyleHidden(el)) return true;
                    const nameId = ((el.name || '') + ' ' + (el.id || '')).toLowerCase();
                    if (nameId.includes('g-recaptcha') || nameId.includes('h-captcha') || nameId.includes('turnstile')) return true;
                    if ((el.id || '').includes('iti-') && type === 'search') return true;
                    if (tag === 'input' && type === 'text' && !el.name && !el.id && !el.placeholder && !el.getAttribute('aria-label') && role !== 'combobox') {
                        const v = (el.value || '').trim().toLowerCase();
                        if (['years', 'year', 'months', 'month', 'days', 'inr', 'usd', 'eur', 'gbp', ''].includes(v) && el.closest('.input-group-dropdown, .dropdown')) return true;
                    }
                    const meta = (nameId + ' ' + (el.placeholder || '') + ' ' + (el.getAttribute('aria-label') || '')).toLowerCase();
                    if (/search keyword|search job|newsletter|subscribe|cookie/.test(meta)) return true;
                    if (el.closest('nav, header, footer, [role="search"], [class*="filter" i], [id*="filter" i], .wpforms-field-hp')) return true;
                    return false;
                };

                // Pick the active application <form> or modal container if present, so sidebar filters outside <form> are ignored!
                const scoreRoot = (root) => {
                    const meta = ((root.id || '') + ' ' + (root.className || '')).toLowerCase();
                    if (/search|filter|newsletter|subscribe|cookie/.test(meta)) return -100;
                    const ctrls = Array.from(root.querySelectorAll('input, textarea, select, [role="combobox"]')).filter(el => !isIgnorable(el));
                    const nonToggle = ctrls.filter(el => !['checkbox', 'radio'].includes((el.type || '').toLowerCase()));
                    if (nonToggle.length === 0) return -10;
                    let s = ctrls.length;
                    if (ctrls.some(el => (el.type || '').toLowerCase() === 'file')) s += 15;
                    if (ctrls.some(el => (el.type || '').toLowerCase() === 'email')) s += 8;
                    if (ctrls.some(el => el.tagName.toLowerCase() === 'textarea')) s += 6;
                    if (root.matches('[role="dialog"], [aria-modal="true"]')) s += 4;
                    return s;
                };

                const containerCandidates = Array.from(document.querySelectorAll('form, [role="dialog"], [aria-modal="true"]'))
                    .filter(c => c.getBoundingClientRect().height > 20)
                    .map(c => ({ el: c, score: scoreRoot(c) }))
                    .filter(x => x.score >= 2)
                    .sort((a, b) => b.score - a.score);

                const activeRoot = containerCandidates.length ? containerCandidates[0].el : null;
                let controls = Array.from((activeRoot || document).querySelectorAll('input, textarea, select, [role="combobox"]'));
                if (!activeRoot) {
                    controls = controls.filter(el => !isIgnorable(el));
                }

                const GENERIC_LABELS = new Set(['search', 'select', 'select...', 'choose', 'textbox', 'combobox', 'input', 'enter text', 'please mention below', 'total 0 file selected', 'drop or select (.doc / .docx / .pdf)']);

                const cleanQuestionText = (raw) => {
                    const firstBlock = String(raw || '').split(/\\n+/)[0].replace(/\\s+/g, ' ').trim();
                    if (!firstBlock) return '';
                    return firstBlock.length > 210 ? firstBlock.slice(0, 207) + '...' : firstBlock;
                };

                const isGenericLbl = (txt) => {
                    const t = String(txt || '').replace(/\\s+/g, ' ').trim().toLowerCase();
                    return !t || GENERIC_LABELS.has(t);
                };

                const getLabel = (el) => {
                    const tag = el.tagName.toLowerCase();
                    const type = (el.type || '').toLowerCase();
                    const isBool = type === 'checkbox' || type === 'radio';

                    if (el.id) {
                        try {
                            const lbl = document.querySelector('label[for="' + CSS.escape(el.id) + '"]');
                            if (lbl && !isGenericLbl(lbl.innerText)) return cleanQuestionText(lbl.innerText);
                        } catch (e) {}
                    }
                    const innerField = el.closest('.wpforms-field:not(.wpforms-field-layout), .field, .form-field, .form-group, [class*="question" i]');
                    if (innerField && !isBool) {
                        const lbl = innerField.querySelector('label, legend');
                        if (lbl && lbl !== el && !isGenericLbl(lbl.innerText)) {
                            return cleanQuestionText(lbl.innerText);
                        }
                    }
                    const aria = el.getAttribute('aria-label');
                    if (aria && !isGenericLbl(aria)) return cleanQuestionText(aria);
                    const ariaBy = el.getAttribute('aria-labelledby');
                    if (ariaBy) {
                        const ref = document.getElementById(ariaBy.split(' ')[0]);
                        if (ref && !isGenericLbl(ref.innerText)) return cleanQuestionText(ref.innerText);
                    }
                    const closestLbl = el.closest('label');
                    if (closestLbl && !isGenericLbl(closestLbl.innerText)) return cleanQuestionText(closestLbl.innerText);

                    // Universal React/ATS ancestor walker (covers Rippling, Ashby, Workday, Lever, etc.)
                    let cur = el.parentElement;
                    const isComboOrSelect = el.getAttribute('role') === 'combobox' || isGenericLbl(el.placeholder) || tag === 'select';
                    for (let d = 1; d <= 12 && cur; d++) {
                        if (cur.tagName && ['form', 'body', 'html'].includes(cur.tagName.toLowerCase())) break;
                        const innerControls = Array.from(cur.querySelectorAll('input:not([type="hidden"]), textarea, select, [role="combobox"]'))
                            .filter(c => !isIgnorable(c));
                        // Stop if container already holds multiple unrelated fields, except Phone + Country Code pair
                        if (!isBool && innerControls.length > 1) {
                            const hasPhoneSibling = innerControls.some(c =>
                                c !== el && ((c.type === 'tel') || /phone|mobile|tel/i.test((c.placeholder || '') + ' ' + (c.getAttribute('aria-label') || '') + ' ' + (c.name || '')))
                            );
                            if (hasPhoneSibling && isComboOrSelect) {
                                return 'Phone Country Code';
                            }
                            if (d > 4) break;
                        }
                        if (d > 9) { cur = cur.parentElement; continue; }
                        if (isBool && d > 4) break;

                        const sibTexts = [];
                        for (const ch of Array.from(cur.children)) {
                            if (ch === el || ch.contains(el)) continue;
                            const txt = cleanQuestionText(ch.innerText || '');
                            if (txt && !isGenericLbl(txt) && !txt.startsWith('Drop or select') && !txt.startsWith('Total ')) {
                                sibTexts.push(txt);
                            }
                        }
                        if (sibTexts.length) {
                            return sibTexts[0];
                        }
                        if (!isBool) {
                            const qNodes = Array.from(cur.querySelectorAll('label, legend, p, span, h3, h4'))
                                .filter(n => n !== el && !n.contains(el) && !el.contains(n))
                                .map(n => cleanQuestionText(n.innerText || ''))
                                .filter(t => t && !isGenericLbl(t) && !t.startsWith('Drop or select') && !t.startsWith('Total '));
                            if (qNodes.length) {
                                return qNodes[0];
                            }
                        }
                        cur = cur.parentElement;
                    }
                    return el.placeholder || el.name || el.id || '';
                };

                const buildUniqueSelector = (el) => {
                    const tag = el.tagName.toLowerCase();
                    if (el.id) {
                        const idSel = `${tag}[id="${el.id.replace(/"/g, '\\"')}"]`;
                        try {
                            if (document.querySelectorAll(idSel).length === 1) return idSel;
                        } catch (e) {}
                    }
                    if (el.name) {
                        const nameSel = el.type === 'radio' && el.value
                            ? `${tag}[name="${el.name.replace(/"/g, '\\"')}"][value="${el.value.replace(/"/g, '\\"')}"]`
                            : `${tag}[name="${el.name.replace(/"/g, '\\"')}"]`;
                        try {
                            if (document.querySelectorAll(nameSel).length === 1) return nameSel;
                        } catch (e) {}
                    }
                    // Build real CSS structural path using sibling :nth-of-type
                    const parts = [];
                    let cur = el;
                    while (cur && cur.nodeType === 1 && cur.tagName.toLowerCase() !== 'html') {
                        const cTag = cur.tagName.toLowerCase();
                        if (cur.id) {
                            const escId = cur.id.replace(/"/g, '\\"');
                            try {
                                if (document.querySelectorAll(`[id="${escId}"]`).length === 1) {
                                    parts.unshift(`${cTag}[id="${escId}"]`);
                                    break;
                                }
                            } catch (e) {}
                        }
                        let sameTagIdx = 1;
                        let sib = cur.previousElementSibling;
                        while (sib) {
                            if (sib.tagName === cur.tagName) sameTagIdx++;
                            sib = sib.previousElementSibling;
                        }
                        parts.unshift(`${cTag}:nth-of-type(${sameTagIdx})`);
                        if (cTag === 'form' || cTag === 'body') break;
                        cur = cur.parentElement;
                    }
                    return parts.join(' > ');
                };

                controls.forEach((el) => {
                    if (isIgnorable(el)) return;
                    const tag = el.tagName.toLowerCase();
                    const isCombobox = el.getAttribute('role') === 'combobox' || el.getAttribute('aria-autocomplete') === 'list';
                    const type = (isCombobox && tag !== 'input' && tag !== 'select')
                        ? 'combobox'
                        : (tag === 'textarea' ? 'textarea' : (tag === 'select' ? 'select' : (el.type || 'text').toLowerCase()));

                    const rect = el.getBoundingClientRect();
                    const isFile = type === 'file';
                    const isBool = type === 'checkbox' || type === 'radio';
                    const isSelect2 = tag === 'select' && (
                        String(el.className || '').toLowerCase().includes('select2') ||
                        Boolean(el.nextElementSibling && String(el.nextElementSibling.className || '').toLowerCase().includes('select2'))
                    );
                    if (isCombobox) {
                        const parentRect = el.parentElement ? el.parentElement.getBoundingClientRect() : rect;
                        if (parentRect.width < 10 || parentRect.height < 10) return;
                    } else if (isBool) {
                        let visibleWrap = rect.width > 0 && rect.height > 0;
                        if (!visibleWrap) {
                            let cur = el.parentElement;
                            for (let d = 0; d < 4 && cur; d++) {
                                const wr = cur.getBoundingClientRect();
                                if (wr.width > 8 && wr.height > 8) { visibleWrap = true; break; }
                                cur = cur.parentElement;
                            }
                        }
                        if (!visibleWrap) return;
                    } else if (isSelect2) {
                        const parentRect = el.parentElement ? el.parentElement.getBoundingClientRect() : rect;
                        if (parentRect.width < 10 || parentRect.height < 10) return;
                    } else if (!isFile && (rect.width < 5 || rect.height < 5)) {
                        return;
                    }

                    const selector = buildUniqueSelector(el);
                    if (!selector || (seenSelectors.has(selector) && type !== 'radio')) return;
                    seenSelectors.add(selector);

                    let label = getLabel(el).replace(/\\s+/g, ' ').trim();
                    if (!label && el.getAttribute('role') === 'combobox') return;
                    // Skip unlabelled anonymous shims inside dropdowns
                    if (!label && !el.name && !el.id && !el.placeholder && !isFile) return;

                    const options = [];
                    if (tag === 'select') {
                        Array.from(el.options).forEach(opt => {
                            if (opt.value || opt.text) {
                                options.push({ value: opt.value, text: opt.text.trim() });
                            }
                        });
                    }

                    results.push({
                        index: results.length,
                        selector,
                        tag,
                        type,
                        name: el.name || '',
                        id: el.id || '',
                        label: label || `Field ${results.length + 1}`,
                        placeholder: el.placeholder || '',
                        maxlength: el.maxLength > 0 ? el.maxLength : 0,
                        select2: isSelect2,
                        required: Boolean(el.required || el.getAttribute('aria-required') === 'true' || label.includes('*')),
                        role: el.getAttribute('role') || '',
                        options: options.slice(0, 300)
                    });
                });

                // Detect Dropzone.js / custom drag-and-drop upload widgets where <input type="file"> lives on document.body
                if (!results.some(r => r.type === 'file')) {
                    const dzTriggers = Array.from((activeRoot || document).querySelectorAll('.dz-clickable, .wpforms-uploader, [class*="dropzone" i]:not(input), [class*="file-upload" i]'));
                    for (const dz of dzTriggers) {
                        const r = dz.getBoundingClientRect();
                        if (r.width < 20 || r.height < 20) continue;
                        const wrapper = dz.closest('.wpforms-field, .field, .form-field, .form-group, div') || dz;
                        const lblEl = wrapper.querySelector('label, legend');
                        const dzLbl = (lblEl && lblEl.innerText.trim()) || 'Upload Resume / CV';
                        const trigSel = buildUniqueSelector(dz.classList.contains('dz-clickable') ? dz : (dz.querySelector('.dz-clickable') || dz));
                        const hiddenFile = (activeRoot && activeRoot.querySelector('input[type="file"]')) || document.querySelector('input[type="file"].dz-hidden-input, input[type="file"]');
                        const fileSel = hiddenFile ? buildUniqueSelector(hiddenFile) : '';
                        if (trigSel || fileSel) {
                            results.push({
                                index: results.length,
                                selector: fileSel || trigSel,
                                dropzone_trigger: trigSel,
                                tag: 'input',
                                type: 'file',
                                name: hiddenFile?.name || 'resume',
                                id: hiddenFile?.id || '',
                                label: dzLbl.replace(/\\s+/g, ' ').trim(),
                                placeholder: '',
                                maxlength: 0,
                                select2: false,
                                required: true,
                                role: '',
                                options: [],
                            });
                            break;
                        }
                    }
                }
                return results;
            }"""
        )

        # Extract realistic job/organization location from page metadata/JD when available
        job_loc = "India / Remote"
        jd_preview = (meta.get("jdText") or "")[:2500]
        loc_m = re.search(
            r"(?:Location|Locations|City|Office)\s*[:\-]\s*([A-Za-z][A-Za-z\s,]{2,45})",
            jd_preview,
            re.I,
        )
        if loc_m:
            job_loc = loc_m.group(1).strip().split("\n")[0][:60]

        return {
            "job_title": raw_title[:180],
            "company_name": company_name[:120],
            "location": job_loc,
            "jd_text": meta.get("jdText", ""),
        }, fields

    # ------------------------------------------------------------------
    # Profile Resolution Helpers (General Across All Portals)
    # ------------------------------------------------------------------
    @staticmethod
    def _resolve_candidate_name(
        user: User, profile: Optional[UserProfile], resume_text: str = ""
    ) -> Tuple[str, str, str]:
        raw_full = (user.full_name or "").strip()
        parts = [p for p in raw_full.split() if p]
        first = parts[0] if parts else "Candidate"
        last = " ".join(parts[1:]) if len(parts) > 1 else ""

        if not last:
            search_corpus = "\n".join([
                resume_text[:1200] if resume_text else "",
                (profile.summary or "")[:600] if profile else "",
            ])
            # Match header full name like "HARSH SINGH" -> ("Harsh", "Singh")
            for line in search_corpus.splitlines()[:12]:
                clean_line = re.sub(r"[^A-Za-z\s'-]", " ", line).strip()
                m = re.search(
                    rf"\b({re.escape(first)})\s+([A-Za-z][A-Za-z'-]{{1,24}})\b",
                    clean_line,
                    re.I,
                )
                if m:
                    candidate_last = m.group(2).strip()
                    if candidate_last.lower() not in {"engineer", "developer", "admin", "administrator", "resume", "cv", "devops", "linux"}:
                        first = m.group(1).strip().title() if first.isupper() or first.islower() else first
                        last = candidate_last.title() if candidate_last.isupper() or candidate_last.islower() else candidate_last
                        break

        full_resolved = f"{first} {last}".strip() if last else first
        return full_resolved, first, last

    @staticmethod
    def _resolve_candidate_location(
        profile: UserProfile,
        job: Optional[JobPosting],
        resume_text: str = "",
        jd_text: str = "",
    ) -> str:
        onboarding = profile.onboarding_data or {}
        explicit_city = (onboarding.get("city") or onboarding.get("current_location") or "").strip()
        if explicit_city:
            return explicit_city

        # Check top header lines of uploaded resume first for contact city (e.g., "Mumbai, India")
        resume_city = ""
        if resume_text:
            for line in resume_text.splitlines()[:10]:
                m_city = re.search(
                    r"\b([A-Za-z][A-Za-z ]{1,22}?),\s*(?:India|Maharashtra|Karnataka|Delhi|Telangana|Tamil Nadu|Gujarat|West Bengal|Kerala|Haryana|Uttar Pradesh|Rajasthan|USA|UK)\b",
                    line,
                    re.I,
                )
                if m_city:
                    cand = m_city.group(1).strip()
                    if len(cand.split()) <= 3 and not any(k in cand.lower() for k in ["engineer", "devops", "cloud", "linux", "skills", "summary"]):
                        resume_city = cand.title()
                        break

        prof_loc = (profile.location or "").strip()
        if resume_city:
            # Prefer verified city from resume header if profile.location is missing or absent from resume text
            if not prof_loc or (resume_text and prof_loc.lower() not in resume_text.lower()):
                return resume_city

        if prof_loc:
            return prof_loc

        # Fallback to job/organization location if neither profile nor resume specifies one
        if job and job.location and "remote" not in job.location.lower():
            return job.location
        if jd_text:
            m_org = re.search(r"\b(Mumbai|Bengaluru|Bangalore|Ahmedabad|Pune|Hyderabad|Chennai|Delhi|Noida|Gurugram|Kochi|Kolkata)\b", jd_text, re.I)
            if m_org:
                return m_org.group(1).title()
        return "India"

    @staticmethod
    def _split_phone(raw_phone: str) -> Tuple[str, str]:
        p = (raw_phone or "").strip()
        if not p:
            return "+91", "9326707697"
        m = re.match(r"^\+?(\d{1,3})[\s\-().]*(.+)$", p) if p.startswith("+") else None
        if m:
            code = f"+{m.group(1)}"
            digits = re.sub(r"\D", "", m.group(2))
            return code, digits or re.sub(r"\D", "", p)
        digits = re.sub(r"\D", "", p)
        if len(digits) > 10 and digits.startswith("91"):
            return "+91", digits[2:]
        return "+91", digits

    @staticmethod
    def _compute_experience_ym(profile: UserProfile, resume_text: str = "") -> Tuple[int, int]:
        def parse_dt(s: str, is_end: bool = False) -> Optional[datetime]:
            txt = (s or "").strip()
            if not txt:
                return datetime.now(timezone.utc) if is_end else None
            if any(k in txt.lower() for k in ["present", "current", "till date", "now"]):
                return datetime.now(timezone.utc)
            for fmt in ("%b %Y", "%B %Y", "%Y-%m-%d", "%Y-%m", "%m/%Y", "%Y"):
                try:
                    dt = datetime.strptime(txt, fmt)
                    return dt.replace(tzinfo=timezone.utc)
                except Exception:
                    continue
            m = re.search(r"(20\d{2}|19\d{2})", txt)
            if m:
                return datetime(int(m.group(1)), 1, 1, tzinfo=timezone.utc)
            return None

        total_months = 0
        for exp in (profile.experiences or []):
            sd = parse_dt(exp.start_date or "", is_end=False)
            ed = parse_dt(exp.end_date or "", is_end=True)
            if sd and ed and ed >= sd:
                months = (ed.year - sd.year) * 12 + (ed.month - sd.month)
                total_months += max(1, months)

        about_yoe = (profile.onboarding_data or {}).get("about_me", {}).get("total_years_experience")
        try:
            yoe_float = float(about_yoe) if about_yoe is not None else 0.0
        except Exception:
            yoe_float = 0.0
        yoe_months = int(round(yoe_float * 12))

        effective_months = max(total_months, yoe_months)
        if effective_months == 0 and resume_text:
            m_yr = re.search(r"(\d+(?:\.\d+)?)\+?\s*(?:years?|yrs?)\s+(?:of\s+)?experience", resume_text, re.I)
            if m_yr:
                effective_months = int(round(float(m_yr.group(1)) * 12))

        return effective_months // 12, effective_months % 12

    # ------------------------------------------------------------------
    # Field-to-Profile Mapping
    # ------------------------------------------------------------------
    def _map_fields_to_profile(
        self,
        fields: List[Dict[str, Any]],
        user: User,
        profile: UserProfile,
        job: JobPosting,
        cover_letter: str,
        resume_text: str = "",
        resume_doc: Optional[ResumeDocument] = None,
    ) -> List[Dict[str, Any]]:
        identity = build_candidate_identity(
            user=user,
            profile=profile,
            resume_doc=resume_doc,
            experiences=list(profile.experiences or []),
            skills=list(profile.skills or []),
            educations=list(profile.educations or []),
            certifications=list(profile.certifications or []),
        )
        full_name = identity.get("full_name") or user.full_name or "Candidate"
        first_name = identity.get("first_name") or full_name.split()[0]
        last_name = identity.get("last_name") or (" ".join(full_name.split()[1:]) if len(full_name.split()) > 1 else "")
        dial_code, local_phone = self._split_phone(identity.get("phone") or profile.phone or "+91 9326707697")
        exp_years, exp_months = self._compute_experience_ym(profile, resume_text)
        if exp_years == 0 and exp_months == 0 and identity.get("years_of_experience"):
            tot_m = int(round(float(identity["years_of_experience"]) * 12))
            exp_years, exp_months = tot_m // 12, tot_m % 12

        exps = identity.get("experiences") or []
        edus = identity.get("educations") or []
        school_name = (edus[0].get("institution") if isinstance(edus[0], dict) else getattr(edus[0], "institution", "")) if edus else ""
        degree_name = (edus[0].get("degree") if isinstance(edus[0], dict) else getattr(edus[0], "degree", "")) if edus else ""
        discipline = (edus[0].get("field_of_study") if isinstance(edus[0], dict) else getattr(edus[0], "field_of_study", "")) if edus else "Computer Science / IT"
        current_company = identity.get("current_company") or (exps[0].get("company") if exps else "")
        current_title = identity.get("current_role") or profile.headline or "Linux Administrator"
        location_str = self._resolve_candidate_location(
            profile, job, resume_text=resume_text, jd_text=(job.description_raw or "") if job else ""
        )
        cand_skills = identity.get("skills") or []
        cand_skills_l = {s.lower() for s in cand_skills}
        cloud_list = [c for c in ("AWS", "Azure", "GCP") if c.lower() in cand_skills_l or c.lower() in (resume_text or "").lower()]
        if not cloud_list:
            cloud_list = ["AWS"]

        onboarding_data = profile.onboarding_data or {}
        job_answers = onboarding_data.get("job_site_answers") or {}
        sal_pref = profile.salary_preferences or {}
        currency_code = str(job_answers.get("salary_currency") or sal_pref.get("currency") or "INR").upper()
        try:
            curr_sal_num = int(job_answers.get("current_salary") or onboarding_data.get("current_salary") or sal_pref.get("min_salary") or 500000)
        except Exception:
            curr_sal_num = 500000
        raw_exp_sal = job_answers.get("expected_salary") or onboarding_data.get("expected_salary") or profile.target_salary_min
        try:
            exp_sal_num = int(raw_exp_sal) if (raw_exp_sal and int(raw_exp_sal) > curr_sal_num) else int(round(curr_sal_num * 1.26 / 10000) * 10000)
        except Exception:
            exp_sal_num = int(round(curr_sal_num * 1.26 / 10000) * 10000)

        notice_days_saved = job_answers.get("notice_period_days") if job_answers.get("notice_period_days") is not None else onboarding_data.get("notice_period_days")
        notice_label_saved = job_answers.get("notice_period") or (onboarding_data.get("about_me") or {}).get("notice_period") or "Immediate"

        nationality_val = str(job_answers.get("nationality") or "India")
        country_val = str(job_answers.get("country") or "India")
        gender_val = str(job_answers.get("gender") or "Decline to self-identify")
        ethnicity_val = str(job_answers.get("ethnicity") or "Decline to self-identify")
        disability_val = str(job_answers.get("disability_status") or "Decline to self-identify")
        veteran_val = str(job_answers.get("military_veteran") or "No")
        lgbtq_val = str(job_answers.get("lgbtq_status") or "Decline to self-identify")

        # Inspect form context globally so paired fields (countryCode+phone, currency+amount) format cleanly
        all_metas = [
            f"{(f.get('label') or '').lower()} {f.get('name', '').lower()} {f.get('id', '').lower()} {f.get('placeholder', '').lower()}"
            for f in fields
        ]
        has_country_code_ctrl = any(
            any(k in m for k in ["countrycode", "country code", "dialcode", "isd"])
            for m in all_metas
        )
        has_currency_ctrl = any("currency" in m for m in all_metas)

        def has_word(pattern: str, text: str) -> bool:
            return bool(re.search(r"\b(?:" + pattern + r")\b", text))

        mapped = []
        for f in fields:
            lbl = (f.get("label") or "").lower()
            meta = f"{lbl} {f.get('name', '').lower()} {f.get('id', '').lower()} {f.get('placeholder', '').lower()}"
            ftype = f.get("type", "text")
            value: Any = ""
            source = "profile"

            if ftype == "file":
                if any(k in meta for k in ["cover", "letter"]):
                    value = "Will upload generated PDF Cover Letter"
                    source = "cover_letter_pdf"
                else:
                    value = "Will upload selected PDF Resume"
                    source = "resume_pdf"
            elif has_word("captcha", meta):
                value = ""
                source = "captcha_manual"
            elif ftype == "checkbox":
                if any(k in meta for k in ["agree", "acknowledge", "privacy", "consent", "terms", "confirm", "truth", "accurate", "own words"]):
                    value = "true"
                    source = "compliance_consent"
                elif lbl.strip() == "both":
                    value = "true"
                    source = "company_preferable_default"
                elif any(k in lbl for k in ["morning", "afternoon", "evening", "night shift"]):
                    has_both_opt = any((other.get("label") or "").strip().lower() == "both" and other.get("name") == f.get("name") for other in fields)
                    value = "false" if has_both_opt else "true"
                    source = "company_preferable_default"
                else:
                    value = "true" if f.get("required") else "false"
                    source = "checkbox"
            elif ftype == "radio":
                if any(k in lbl for k in ["yes", "i consent", "i agree", "accept"]) and "do not" not in lbl:
                    value = "true"
                    source = "compliance_consent"
                elif "do not" in lbl or lbl.startswith("no ") or lbl == "no":
                    value = "false"
                    source = "compliance_consent"
                else:
                    value = "false"
                    source = "radio"
            elif "first name" in meta or f.get("id") in ("first_name", "firstName") or "firstname" in meta:
                value = first_name
            elif "middle name" in meta or "middlename" in meta:
                value = ""
            elif "last name" in meta or f.get("id") in ("last_name", "lastName") or "lastname" in meta:
                value = last_name
            elif any(k in meta for k in ["full name", "your name", "_systemfield_name"]) or lbl.strip(" *:").lower() in ("name", "full name", "your name", "candidate name"):
                value = full_name
            elif ftype == "email" or has_word("email|e-mail", meta):
                onboarding_email = onboarding_data.get("contact_email") or onboarding_data.get("email")
                value = onboarding_email if onboarding_email else ("" if user.email.endswith(".local") else user.email)
                if not value:
                    value = user.email
            elif any(k in meta for k in ["countrycode", "country code", "dialcode", "dial code", "isd", "phone country code"]):
                value = "India" if dial_code == "+91" else dial_code
            elif ftype == "tel" or has_word("phone|mobile|telephone", meta) or "mobilephone" in meta:
                max_len = int(f.get("maxlength") or 0)
                if has_country_code_ctrl or (0 < max_len <= 13) or ".number" in meta:
                    value = local_phone
                else:
                    value = f"{dial_code} {local_phone}"
            elif "pronoun" in lbl:
                value = str(job_answers.get("pronouns") or "He/Him")
                source = "eeo_default"
            elif "ai disclaimer" in lbl or ("consent" in lbl and "ai" in lbl):
                value = "Yes"
                source = "compliance_consent"
            elif "linkedin" in meta:
                value = identity.get("linkedin_url") or profile.linkedin_url or ""
            elif "github" in meta:
                value = identity.get("github_url") or profile.github_url or ""
            elif has_word("website|portfolio|personal url|blog", meta):
                value = identity.get("portfolio_url") or profile.portfolio_url or identity.get("github_url") or identity.get("linkedin_url") or ""
            elif has_word("nationality|citizenship|citizen", lbl):
                value = nationality_val
                source = "career_profile_answer"
            elif has_word("gender|sex", lbl):
                value = gender_val
                source = "eeo_default"
            elif has_word("race|ethnicity|hispanic|latino", lbl):
                value = ethnicity_val
                source = "eeo_default"
            elif has_word("disability|disabled", lbl):
                value = disability_val
                source = "eeo_default"
            elif has_word("lgbtq|sexual orientation|transgender", lbl):
                value = lgbtq_val
                source = "eeo_default"
            elif has_word("veteran|military|armed forces", lbl):
                value = veteran_val
                source = "eeo_default"
            elif has_word("country", lbl) and "currently work" not in lbl:
                value = country_val
            elif "in which country" in lbl or "country do you" in lbl:
                value = country_val
            elif "preferred location" in meta or "locationpreference" in meta:
                value = location_str
            elif has_word("location|city|address|reside|residence", lbl) or "currentlocation" in meta:
                if "events" not in lbl:
                    value = location_str
            elif has_word("school|university|college|institution", lbl) and not any(
                ex in lbl for ex in ["high school", "result", "rationale", "past ten years", "ranking", "top "]
            ):
                value = school_name or "University of Mumbai"
            elif has_word("degree", lbl) and not any(ex in lbl for ex in ["result", "expected", "past ten years", "ranking"]):
                value = degree_name or "Bachelor's Degree"
            elif "multi-cloud" in lbl or ("rank your" in lbl and ("aws" in lbl or "azure" in lbl or "gcp" in lbl)):
                value = " > ".join(cloud_list) if len(cloud_list) >= 2 else f"{cloud_list[0]} (primary)"
                source = "profile_skills_synthesis"
            elif ("which cloud" in lbl or ("google cloud" in lbl and "aws" in lbl)) and ("year" in lbl or "worked" in lbl):
                yr_txt = f"{max(1, exp_years)} year"
                value = f"{', '.join(cloud_list)} ({yr_txt} hands-on & certification experience)"
                source = "profile_skills_synthesis"
            elif has_word("discipline|field of study|college major|your major|academic major", lbl):
                value = discipline or "Information Technology / Computer Science"
            elif "current company" in meta or "current employer" in meta:
                value = current_company or "IdeaStack Pvt Solution Ltd"
            elif "current title" in meta or "headline" in meta:
                value = current_title
            elif "currency" in meta:
                value = currency_code
            elif has_word("salary|compensation|ctc|pay", meta) or "salary" in meta:
                is_current_sal = any(k in meta for k in ["current", "present", "existing", "last drawn"])
                amt = curr_sal_num if is_current_sal else exp_sal_num
                if ftype == "number" or has_currency_ctrl or ".amount" in meta or "amount" in meta:
                    value = str(amt)
                else:
                    value = f"{amt} {currency_code}"
                source = "salary_computed"
            elif "months" in meta and any(k in meta for k in ["experience", "workexperience"]):
                value = str(exp_months)
                source = "experience_computed"
            elif has_word("experience|yoe|how many years", meta) or "workexperience" in meta or "years of exp" in meta:
                tech_checks = {
                    "git": "1 year" if ("git" in cand_skills_l or "github" in cand_skills_l or "git" in (resume_text or "").lower()) else "1 year",
                    "iac": "1 year (Terraform & Ansible)" if ("terraform" in cand_skills_l or "ansible" in cand_skills_l) else "Working knowledge",
                    "terraform": "1 year (Terraform & Ansible)",
                    "microservice": "1 year (Docker, Kubernetes, TCP/IP, DNS, KVM)" if ("docker" in cand_skills_l or "kubernetes" in cand_skills_l) else f"{max(1, exp_years)} year",
                    "docker": "1 year (Docker & Kubernetes)",
                    "kubernetes": "1 year (Kubernetes & Docker)",
                }
                matched_tech_ans = next((ans for tok, ans in tech_checks.items() if tok in lbl), None)
                if matched_tech_ans and ftype not in ("number", "combobox", "select"):
                    value = matched_tech_ans
                else:
                    value = str(max(1, exp_years))
                source = "experience_computed"
            elif any(k in meta for k in ["available to join", "availability", "notice period", "when can you join", "join date", "how soon", "how much notice"]):
                if ftype == "number" or "days" in meta:
                    n_digits = re.sub(r"\D", "", str(notice_days_saved if notice_days_saved is not None else notice_label_saved))
                    value = n_digits if n_digits else "0"
                else:
                    value = str(notice_label_saved or "Immediate")
                source = "availability_default"
            elif any(k in meta for k in ["cover letter", "cover_letter", "why are you interested", "why do you want", "motivation", "about yourself", "additional information", "anything else", "tell us about", "your message", "cover note"]) or (ftype == "textarea" and has_word("message|note|summary|bio|introduction", lbl)):
                value = cover_letter
                source = "cover_letter"
            elif any(k in lbl for k in ["i agree", "own words", "read and agree", "meet in person"]):
                value = "Yes"
                source = "compliance_consent"
            elif ftype == "textarea" or any(k in lbl for k in ["describe your", "share your", "explain"]):
                # Answer technical / screening long-form prompt grounded in verified profile
                skills_txt = ", ".join([s.name for s in (profile.skills or [])[:10]]) or "Linux, AWS, Docker, CI/CD"
                exp_txt = ""
                if exps and exps[0].bullet_points:
                    exp_txt = f" As {exps[0].title} at {exps[0].company}, I worked directly on: {' '.join(exps[0].bullet_points[:2])}"
                value = f"I bring hands-on production experience across {skills_txt}.{exp_txt}".strip()
                source = "profile_synthesis"
            else:
                res = application_runner.resolve_screening_question(f.get("label", ""), user, profile, job)
                if res.get("source") == "employer_screening_prompt":
                    value = ""
                    source = "needs_input"
                else:
                    value = res["answer"]
                    source = res["source"]

            # If <select> has options, pick closest matching option text/value
            if f.get("options"):
                opts = [o for o in f["options"] if o.get("text") or o.get("value")]
                val_str = str(value).lower().strip()
                matched_opt = None
                for o in opts:
                    o_val = (o.get("value") or "").lower().strip()
                    o_txt = (o.get("text") or "").lower().strip()
                    if val_str and (val_str == o_val or val_str == o_txt):
                        matched_opt = o["value"] or o["text"]
                        break
                if matched_opt is None and val_str:
                    for o in opts:
                        o_val = (o.get("value") or "").lower()
                        o_txt = (o.get("text") or "").lower()
                        if val_str in o_txt or val_str in o_val:
                            matched_opt = o["value"] or o["text"]
                            break
                if matched_opt is None and opts:
                    # Pick first non-empty meaningful option if previous was placeholder (e.g. Location Preference or fallback)
                    non_empty = [
                        o for o in opts
                        if (o.get("value") or "").strip()
                        and not (o.get("text") or "").lower().strip().startswith("select")
                    ]
                    if non_empty:
                        matched_opt = non_empty[0]["value"]
                if matched_opt is not None:
                    value = matched_opt

            mapped.append({**f, "value": value, "source": source})

        return mapped

    async def _ai_resolve_unknown_fields(
        self,
        mapped_fields: List[Dict[str, Any]],
        user: User,
        profile: UserProfile,
        job: Optional[JobPosting] = None,
        resume_text: str = "",
        resume_doc: Optional[ResumeDocument] = None,
    ) -> List[Dict[str, Any]]:
        """
        Uses the configured Generative AI (Gemini / OpenAI / Anthropic) to answer
        unrecognized or custom employer screening questions strictly from verified
        candidate facts, saving human manual intervention for true blockers only.
        """
        if not llm_service.is_configured():
            return mapped_fields

        unknown_items = []
        for idx, f in enumerate(mapped_fields):
            val = str(f.get("value") or "").strip()
            lbl = str(f.get("label") or "").strip()
            lbl_l = lbl.lower()
            src = str(f.get("source") or "")
            if val or f.get("type") in ("file", "password", "radio", "checkbox"):
                continue
            if src == "captcha_manual" or "captcha" in lbl_l or "middle name" in lbl_l:
                continue
            opts = [o.get("text") or o.get("value") for o in (f.get("options") or []) if (o.get("text") or o.get("value"))][:15]
            unknown_items.append({
                "index": idx,
                "label": lbl[:180],
                "type": f.get("type", "text"),
                "required": bool(f.get("required")),
                "options": opts,
            })

        if not unknown_items:
            return mapped_fields

        identity = build_candidate_identity(
            user=user,
            profile=profile,
            resume_doc=resume_doc,
            experiences=list(profile.experiences or []),
            skills=list(profile.skills or []),
            educations=list(profile.educations or []),
            certifications=list(profile.certifications or []),
        )
        prompt = (
            f"Answer these unanswered job application form questions truthfully using ONLY the candidate's verified background below.\n\n"
            f"TARGET ROLE: {job.title if job else 'Engineering / IT Role'} @ {job.company_name if job else 'Company'}\n"
            f"CANDIDATE IDENTITY:\n"
            f"- Name: {identity.get('full_name')}\n"
            f"- Location: {identity.get('location')}\n"
            f"- Current Role: {identity.get('current_role')} at {identity.get('current_company')}\n"
            f"- Experience: {identity.get('years_of_experience')} years\n"
            f"- Notice Period: {identity.get('notice_period')}\n"
            f"- Skills: {', '.join((identity.get('skills') or [])[:15])}\n"
            f"- Resume Excerpt: {(resume_text or '')[:1200]}\n\n"
            f"QUESTIONS JSON:\n{json.dumps(unknown_items, ensure_ascii=False)}\n\n"
            f"RULES:\n"
            f"1. Keep answers crisp, accurate, and directly matching the control type (numeric for number fields, exact option string if `options` is non-empty).\n"
            f"2. NEVER invent fake employers or certifications.\n"
            f"3. Output strict JSON object mapping stringified question index to string answer: {{\"answers\": {{\"12\": \"...\"}}}}"
        )
        try:
            res = await llm_service.generate_json(
                prompt,
                "You are an accurate job application assistant grounded strictly in candidate facts.",
            )
            ans_map = res.get("answers") if isinstance(res, dict) and isinstance(res.get("answers"), dict) else (res if isinstance(res, dict) else {})
            for item in unknown_items:
                k = str(item["index"])
                if k in ans_map and str(ans_map[k] or "").strip():
                    mapped_fields[item["index"]]["value"] = str(ans_map[k]).strip()
                    mapped_fields[item["index"]]["source"] = "gemini_ai_resolved"
        except Exception as exc:
            logger.debug(f"AI form field batch resolution skipped: {exc}")
        return mapped_fields

    # ------------------------------------------------------------------
    # Public Flow 1: Inspect Career URL
    # ------------------------------------------------------------------
    async def _finalize_inspect_from_page(
        self,
        db: AsyncSession,
        page: Page,
        user: User,
        profile: UserProfile,
        url: str,
        domain: str,
        portal_type: str,
        auth_handled: bool,
        logs: List[Dict[str, Any]],
        default_pwd_info: Dict[str, Any],
    ) -> Dict[str, Any]:
        now_iso = lambda: datetime.now(timezone.utc).isoformat()
        page, scope, selected_role_title = await self._resolve_form_scope(page, url, profile=profile, logs=logs)
        effective_url = page.url or url
        if effective_url != url:
            logs.append({
                "timestamp": now_iso(),
                "action": "APPLY_REDIRECT",
                "details": f"Clicked Apply and navigated to {effective_url}",
                "status": "info",
            })
            domain = _extract_domain(effective_url)
            portal_type = application_runner.detect_portal_type(effective_url)

        meta, raw_fields = await self._extract_job_metadata_and_fields(
            scope, page, effective_url, selected_role_title=selected_role_title
        )
        logs.append({
            "timestamp": now_iso(),
            "action": "FORM_INSPECTED",
            "details": f"Discovered {len(raw_fields)} form controls for '{meta['job_title']}' at '{meta['company_name']}'.",
            "status": "success",
        })

        ats_res = ats_checker_service.evaluate_resume_for_job(
            profile=profile,
            job_title=meta["job_title"],
            job_company=meta["company_name"],
            job_description=meta["jd_text"],
        )

        primary_doc = (
            await db.execute(select(ResumeDocument).where(ResumeDocument.profile_id == profile.id))
        ).scalars().first()
        resume_text = (primary_doc.extracted_text or "") if primary_doc else ""

        cover_letter = await self.generate_cover_letter(
            user=user,
            profile=profile,
            job_title=meta["job_title"],
            company_name=meta["company_name"],
            job_description=meta["jd_text"],
            resume_doc=primary_doc,
        )

        norm = job_normalizer.normalize_job_dict({
            "title": meta["job_title"],
            "company_name": meta["company_name"],
            "location": meta["location"],
            "description_raw": meta["jd_text"],
            "description_cleaned": meta["jd_text"][:3500],
            "application_url": url,
            "source": portal_type,
        }, source=portal_type)
        job_rec = (
            await db.execute(select(JobPosting).where(JobPosting.fingerprint == norm["fingerprint"]))
        ).scalars().first()
        if not job_rec:
            job_rec = JobPosting(**norm)
            db.add(job_rec)
            await db.commit()
            await db.refresh(job_rec)

        mapped_fields = self._map_fields_to_profile(
            raw_fields, user, profile, job_rec, cover_letter, resume_text=resume_text, resume_doc=primary_doc
        )
        mapped_fields = await self._ai_resolve_unknown_fields(
            mapped_fields, user=user, profile=profile, job=job_rec, resume_text=resume_text, resume_doc=primary_doc
        )
        shot = await self._take_screenshot(page, user.id, "inspect")
        saved_cred_after = await self.get_portal_credential(db, user.id, domain)

        return {
            "status": "ready",
            "url": effective_url or url,
            "original_url": url,
            "domain": domain,
            "portal_type": portal_type,
            "job_id": job_rec.id,
            "job_title": meta["job_title"],
            "company_name": meta["company_name"],
            "location": meta["location"],
            "jd_snippet": meta["jd_text"][:1800],
            "ats_check": ats_res,
            "recommended_resume_type": "tailored" if ats_res.get("needs_tailoring") else "original",
            "cover_letter": cover_letter,
            "fields": mapped_fields,
            "has_saved_credentials": bool(saved_cred_after) or auth_handled,
            "saved_email": saved_cred_after["email"] if saved_cred_after else user.email,
            "imap_configured": default_pwd_info.get("imap_configured", False),
            "screenshot_filename": shot,
            "logs": logs,
        }

    async def inspect_career_link(
        self,
        db: AsyncSession,
        user: User,
        profile: UserProfile,
        url: str,
        portal_email: Optional[str] = None,
        portal_password: Optional[str] = None,
        auto_create_account: bool = False,
        otp_code: Optional[str] = None,
    ) -> Dict[str, Any]:
        logs: List[Dict[str, Any]] = []
        now_iso = lambda: datetime.now(timezone.utc).isoformat()
        domain = _extract_domain(url)
        portal_type = application_runner.detect_portal_type(url)
        saved_cred = await self.get_portal_credential(db, user.id, domain)
        default_pwd_info = await self.get_default_portal_password_info(db, user.id, reveal=False)
        state_path = _state_file_path(user.id, domain)

        logs.append({"timestamp": now_iso(), "action": "NAVIGATE", "details": f"Opening {url} in headless Chromium...", "status": "info"})

        p = await async_playwright().start()
        browser = await p.chromium.launch(headless=True)
        ctx_kwargs: Dict[str, Any] = {"user_agent": BROWSER_UA, "viewport": {"width": 1280, "height": 900}}
        if os.path.exists(state_path):
            ctx_kwargs["storage_state"] = state_path
        context = await browser.new_context(**ctx_kwargs)
        page = await context.new_page()
        handed_off = False

        async def _handoff_otp_inspect(otp_prompt_msg: str, target_url: str, curr_domain: str, auth_mode: Optional[str] = None) -> Dict[str, Any]:
            nonlocal handed_off
            shot = await self._take_screenshot(page, user.id, "otp_wall")
            hitl_id = f"otp_{user.id[:8]}_{uuid.uuid4().hex[:10]}"
            user_id_val = user.id

            async def _on_otp_code(code: str) -> Dict[str, Any]:
                ok = await self._try_submit_otp(page, code)
                if not ok or await self._detect_otp_wall(page):
                    retry_shot = await self._take_screenshot(page, user_id_val, "otp_wall")
                    return {
                        "status": "otp_required",
                        "challenge_type": "otp",
                        "challenge_session_id": hitl_id,
                        "url": page.url or target_url,
                        "domain": curr_domain,
                        "message": "OTP code was not accepted or an additional code is needed. Please enter the code and try again.",
                        "screenshot_filename": retry_shot,
                    }
                await context.storage_state(path=_state_file_path(user_id_val, curr_domain))
                logs.append({"timestamp": datetime.now(timezone.utc).isoformat(), "action": "OTP_VERIFIED", "details": f"OTP verified via live handoff on {curr_domain}.", "status": "success"})
                async with AsyncSessionLocal() as bg_db:
                    bg_user = await bg_db.get(User, user_id_val)
                    bg_profile = (
                        await bg_db.execute(
                            select(UserProfile)
                            .where(UserProfile.user_id == user_id_val)
                            .options(
                                selectinload(UserProfile.skills),
                                selectinload(UserProfile.experiences),
                                selectinload(UserProfile.educations),
                                selectinload(UserProfile.certifications),
                            )
                        )
                    ).scalars().first()
                    return await self._finalize_inspect_from_page(
                        bg_db, page, bg_user, bg_profile,
                        page.url or target_url, curr_domain,
                        application_runner.detect_portal_type(page.url or target_url),
                        True, logs, default_pwd_info,
                    )

            await self._launch_hitl_session(hitl_id, user.id, p, browser, _on_otp_code)
            handed_off = True
            return {
                "status": "otp_required",
                "challenge_type": "otp",
                "challenge_session_id": hitl_id,
                "expires_in_seconds": HITL_TIMEOUT_SECONDS,
                "auth_mode": auth_mode,
                "message": otp_prompt_msg,
                "url": target_url,
                "domain": curr_domain,
                "portal_type": portal_type,
                "imap_configured": default_pwd_info.get("imap_configured", False),
                "has_default_password": default_pwd_info.get("has_default_password", False),
                "has_saved_credentials": bool(saved_cred),
                "saved_email": saved_cred["email"] if saved_cred else user.email,
                "screenshot_filename": shot,
                "logs": logs,
                "fields": [],
            }

        try:
            await page.goto(url, timeout=30000, wait_until="domcontentloaded")
            await page.wait_for_timeout(2000)

            challenge = await self._detect_blocking_challenge(page, block_only_if_no_form=True)
            if challenge:
                shot = await self._take_screenshot(page, user.id, "challenge")
                logs.append({"timestamp": now_iso(), "action": "CHALLENGE_DETECTED", "details": challenge, "status": "warning"})
                return {
                    "status": "blocked_by_challenge",
                    "message": challenge,
                    "url": url,
                    "domain": domain,
                    "portal_type": portal_type,
                    "screenshot_filename": shot,
                    "logs": logs,
                    "fields": [],
                }

            otp_ok, otp_msg = await self._resolve_otp_if_needed(db, context, page, user, domain, otp_code, logs)
            if not otp_ok:
                return await _handoff_otp_inspect((otp_msg or "").replace("__OTP_REQUIRED__:", ""), url, domain)

            auth_info = await self._detect_auth_wall(page)
            auth_handled = False
            if auth_info.get("has_auth_wall"):
                logs.append({"timestamp": now_iso(), "action": "AUTH_WALL_DETECTED", "details": f"Portal {domain} shows a {auth_info.get('mode')} form.", "status": "info"})
                ok, block_msg, used_default = await self._handle_auth_wall(
                    db=db,
                    context=context,
                    page=page,
                    user=user,
                    profile=profile,
                    domain=domain,
                    portal_email=portal_email,
                    portal_password=portal_password,
                    auto_create_account=auto_create_account,
                    otp_code=otp_code,
                    logs=logs,
                )
                if not ok:
                    is_otp = bool(block_msg and block_msg.startswith("__OTP_REQUIRED__:"))
                    clean_msg = (block_msg or "").replace("__OTP_REQUIRED__:", "")
                    if is_otp:
                        return await _handoff_otp_inspect(clean_msg, url, domain, auth_mode=auth_info.get("mode"))
                    shot = await self._take_screenshot(page, user.id, "auth_wall")
                    return {
                        "status": "auth_required",
                        "auth_mode": auth_info.get("mode"),
                        "message": clean_msg,
                        "url": url,
                        "domain": domain,
                        "portal_type": portal_type,
                        "imap_configured": default_pwd_info.get("imap_configured", False),
                        "has_saved_credentials": bool(saved_cred) or used_default,
                        "saved_email": saved_cred["email"] if saved_cred else user.email,
                        "screenshot_filename": shot,
                        "logs": logs,
                        "fields": [],
                    }
                auth_handled = True

            # Pre-check if Apply button leads to an auth/OTP wall before finalizing
            page, scope, selected_role_title = await self._resolve_form_scope(page, url, profile=profile, logs=logs)
            effective_url = page.url or url
            if effective_url != url:
                domain = _extract_domain(effective_url)
                portal_type = application_runner.detect_portal_type(effective_url)
                post_click_auth = await self._detect_auth_wall(page)
                if post_click_auth.get("has_auth_wall") and not auth_handled:
                    ok, block_msg, used_default = await self._handle_auth_wall(
                        db=db, context=context, page=page, user=user, profile=profile, domain=domain,
                        portal_email=portal_email, portal_password=portal_password,
                        auto_create_account=auto_create_account, otp_code=otp_code, logs=logs,
                    )
                    if not ok:
                        is_otp = bool(block_msg and block_msg.startswith("__OTP_REQUIRED__:"))
                        clean_msg = (block_msg or "").replace("__OTP_REQUIRED__:", "")
                        if is_otp:
                            return await _handoff_otp_inspect(clean_msg, effective_url, domain, auth_mode=post_click_auth.get("mode"))
                        shot = await self._take_screenshot(page, user.id, "auth_wall")
                        return {
                            "status": "auth_required",
                            "auth_mode": post_click_auth.get("mode"),
                            "message": clean_msg,
                            "url": effective_url,
                            "domain": domain,
                            "portal_type": portal_type,
                            "imap_configured": default_pwd_info.get("imap_configured", False),
                            "has_saved_credentials": bool(saved_cred) or used_default,
                            "saved_email": saved_cred["email"] if saved_cred else user.email,
                            "screenshot_filename": shot,
                            "logs": logs,
                            "fields": [],
                        }

            return await self._finalize_inspect_from_page(
                db, page, user, profile, url, domain, portal_type, auth_handled, logs, default_pwd_info
            )
        finally:
            if not handed_off:
                try:
                    await browser.close()
                except Exception:
                    pass
                try:
                    await p.stop()
                except Exception:
                    pass

    # ------------------------------------------------------------------
    # Public Flow 2: Fill All Form Controls & Submit (or Dry Run)
    # ------------------------------------------------------------------
    async def submit_career_link(
        self,
        db: AsyncSession,
        user: User,
        profile: UserProfile,
        url: str,
        fields: List[Dict[str, Any]],
        cover_letter: str = "",
        resume_type: str = "auto",
        job_id: Optional[str] = None,
        job_title: str = "",
        company_name: str = "",
        portal_email: Optional[str] = None,
        portal_password: Optional[str] = None,
        auto_create_account: bool = False,
        otp_code: Optional[str] = None,
        dry_run: bool = False,
    ) -> Dict[str, Any]:
        logs: List[Dict[str, Any]] = []
        field_results: List[Dict[str, Any]] = []
        now_iso = lambda: datetime.now(timezone.utc).isoformat()
        domain = _extract_domain(url)
        portal_type = application_runner.detect_portal_type(url)
        state_path = _state_file_path(user.id, domain)
        default_pwd_info = await self.get_default_portal_password_info(db, user.id, reveal=False)

        # 1. Resolve JobPosting
        job_rec = None
        if job_id:
            job_rec = (await db.execute(select(JobPosting).where(JobPosting.id == job_id))).scalars().first()
        if not job_rec:
            norm = job_normalizer.normalize_job_dict({
                "title": job_title or "Applied Role",
                "company_name": company_name or domain.split(".")[0].title(),
                "location": "India / Remote",
                "application_url": url,
                "description_raw": "",
                "source": portal_type,
            }, source=portal_type)
            job_rec = (
                await db.execute(select(JobPosting).where(JobPosting.fingerprint == norm["fingerprint"]))
            ).scalars().first()
            if not job_rec:
                job_rec = JobPosting(**norm)
                db.add(job_rec)
                await db.flush()

        # 2. Resolve Resume PDF based on 85% rule or user choice
        ats_res = ats_checker_service.evaluate_resume_for_job(
            profile=profile,
            job_title=job_rec.title,
            job_company=job_rec.company_name,
            job_description=job_rec.description_cleaned or job_rec.description_raw or "",
        )
        effective_resume_type = (
            ("tailored" if ats_res.get("needs_tailoring") else "original")
            if resume_type == "auto"
            else resume_type
        )

        doc_query = select(ResumeDocument).where(
            ResumeDocument.profile_id == profile.id, ResumeDocument.file_type == "pdf"
        )
        orig_doc = (await db.execute(doc_query)).scalars().first()
        orig_pdf_path = (
            orig_doc.file_path
            if (
                orig_doc
                and orig_doc.file_path
                and os.path.exists(orig_doc.file_path)
                and orig_doc.file_path.lower().endswith(".pdf")
            )
            else None
        )

        tailored_resume = None
        if effective_resume_type == "tailored" or not orig_pdf_path:
            tailored_resume = await ats_optimizer.optimize_for_job(
                db=db, user=user, profile=profile, job=job_rec
            )
            resume_pdf_path = tailored_resume.pdf_path
            resume_label = f"AI-Tailored ATS Resume ({ats_res['ats_score']}% ATS Match)"
        else:
            resume_pdf_path = orig_pdf_path
            resume_label = f"Original Master Resume ({ats_res['ats_score']}% ATS Match)"

        logs.append({
            "timestamp": now_iso(),
            "action": "RESUME_SELECTED",
            "details": f"Using {resume_label}: {os.path.basename(resume_pdf_path) if resume_pdf_path else 'No PDF available'}",
            "status": "info",
        })

        # 3. Persist Q&A answers to user's persistent learning bank
        onboarding_data = dict(profile.onboarding_data or {})
        custom_bank = dict(onboarding_data.get("custom_application_answers") or {})
        qa_summary = []
        for f in fields:
            lbl = f.get("label")
            val = str(f.get("value", "")).strip()
            if lbl and val and f.get("type") not in ["file", "password"]:
                qa_summary.append({"question": lbl, "answer": val, "source": f.get("source", "career_link_form"), "verified": True})
                if f.get("type") in ["text", "textarea", "select"] and len(lbl) > 8:
                    custom_bank[lbl] = val
        onboarding_data["custom_application_answers"] = custom_bank
        profile.onboarding_data = onboarding_data
        flag_modified(profile, "onboarding_data")

        # 4. Run Playwright form-fill & submit
        submission_status = "Ready_For_Approval"
        approval_status = "pending_review"
        outcome_message = ""
        shot = None
        used_default_password = False
        portal_account_email = portal_email or user.email
        tailored_resume_id = tailored_resume.id if tailored_resume else None
        job_rec_id = job_rec.id
        job_title_str = job_rec.title
        company_name_str = job_rec.company_name
        user_id_str = user.id
        imap_cfg = default_pwd_info.get("imap_configured", False)

        p = await async_playwright().start()
        browser = await p.chromium.launch(headless=True)
        ctx_kwargs: Dict[str, Any] = {"user_agent": BROWSER_UA, "viewport": {"width": 1280, "height": 900}}
        if os.path.exists(state_path):
            ctx_kwargs["storage_state"] = state_path
        context = await browser.new_context(**ctx_kwargs)
        page = await context.new_page()
        handed_off = False
        scope: Page | Frame = page

        async def _complete_live_submit(
            active_db: AsyncSession,
            active_user: User,
            active_job: JobPosting,
            filled_count_val: int,
            curr_domain: str,
        ) -> Tuple[str, str, str, Optional[str]]:
            s_status = "Ready_For_Approval"
            a_status = "pending_review"
            msg_out = ""
            final_shot = None

            submitted_click = await self._click_matching_button(
                scope,
                ["submit application", "submit", "send application", "complete application", "apply now", "apply"],
            )
            if not submitted_click and scope != page:
                submitted_click = await self._click_matching_button(
                    page,
                    ["submit application", "submit", "send application", "apply"],
                )

            if submitted_click:
                CONFIRM_PHRASES = [
                    "thank you for applying", "thank you for your application",
                    "application has been received", "application has been submitted",
                    "your application has been submitted", "application received",
                    "successfully submitted", "we have received your application",
                    "we received your application", "thanks for applying",
                    "application submitted", "thank you",
                ]

                async def _wait_for_submit_settlement() -> Tuple[str, str, List[str]]:
                    body_low = ""
                    errs: List[str] = []
                    for _poll in range(15):
                        await page.wait_for_timeout(1000)
                        try:
                            state = await page.evaluate(
                                """() => {
                                    const bodyText = (document.body ? document.body.innerText : '').toLowerCase();
                                    const busyBtn = Array.from(document.querySelectorAll('button[type="submit"], button'))
                                        .some(b => {
                                            const txt = (b.innerText || '').toLowerCase().trim();
                                            const isSub = b.type === 'submit' || txt === 'apply' || txt.includes('submit application');
                                            if (!isSub) return false;
                                            return b.disabled || b.getAttribute('aria-busy') === 'true' || Boolean(b.querySelector('svg, [class*="spinner" i], [role="progressbar"]'));
                                        });
                                    const errs = Array.from(document.querySelectorAll('[role="alert"], [aria-invalid="true"], .wpforms-error, [class*="error-message" i], [data-testid*="error" i]'))
                                        .filter(el => el.getBoundingClientRect().height > 0 && (el.innerText || '').trim())
                                        .map(el => el.innerText.trim())
                                        .slice(0, 6);
                                    return { bodyText, busyBtn, errs, href: window.location.href };
                                }"""
                            )
                            body_low = state.get("bodyText", "")
                            errs = state.get("errs") or []
                            href_low = str(state.get("href") or "").lower()
                            if any(k in body_low for k in CONFIRM_PHRASES):
                                return "confirmed", body_low, errs
                            if any(k in href_low for k in ["/thank", "/confirm", "/submitted", "/success"]) and not state.get("busyBtn"):
                                return "confirmed", body_low, errs
                            if errs and not state.get("busyBtn"):
                                return "errors", body_low, errs
                            if _poll >= 3 and not state.get("busyBtn") and not errs:
                                # Settled without spinner
                                return "settled", body_low, errs
                        except Exception:
                            pass
                    return "timeout", body_low, errs

                settle_state, page_text, err_list = await _wait_for_submit_settlement()

                # One smart self-healing repair pass if validation failed and NO CAPTCHA gate is present
                if settle_state == "errors":
                    pre_retry_cap = await self._detect_blocking_challenge(page)
                    if not pre_retry_cap:
                        repaired = await page.evaluate(
                            """() => {
                                let fixes = 0;
                                // Auto-pick first valid option on any aria-invalid select/combobox or unchecked required consent checkbox
                                document.querySelectorAll('[aria-invalid="true"]').forEach(el => {
                                    if (el.tagName === 'INPUT' && (el.type === 'checkbox' || el.type === 'radio') && !el.checked) {
                                        (el.closest('label') || el).click();
                                        fixes++;
                                    }
                                });
                                return fixes;
                            }"""
                        )
                        if repaired:
                            logs.append({"timestamp": datetime.now(timezone.utc).isoformat(), "action": "VALIDATION_AUTO_REPAIR", "details": f"Auto-repaired {repaired} portal validation control(s) and retried Submit.", "status": "info"})
                            retry_click = await self._click_matching_button(
                                scope,
                                ["submit application", "submit", "send application", "complete application", "apply now", "apply"],
                            )
                            if retry_click:
                                settle_state, page_text, err_list = await _wait_for_submit_settlement()

                final_challenge = await self._detect_blocking_challenge(page)
                final_shot = await self._take_screenshot(page, active_user.id, "submitted")
                if settle_state == "confirmed" or any(k in page_text for k in CONFIRM_PHRASES):
                    s_status = "Applied"
                    a_status = "approved"
                    msg_out = f"Live application submitted and confirmed by {active_job.company_name} ({curr_domain})!"
                    logs.append({"timestamp": datetime.now(timezone.utc).isoformat(), "action": "APPLICATION_CONFIRMED", "details": msg_out, "status": "success"})
                else:
                    post_submit_challenge = final_challenge
                    if post_submit_challenge:
                        msg_out = f"Form filled ({filled_count_val} fields), paused at verification check: {post_submit_challenge}"
                        logs.append({"timestamp": datetime.now(timezone.utc).isoformat(), "action": "VERIFICATION_REQUIRED", "details": msg_out, "status": "warning"})
                    else:
                        if err_list:
                            err_preview = "; ".join(dict.fromkeys(e[:80] for e in err_list))
                            msg_out = (
                                f"Filled {filled_count_val} fields and clicked Submit on {curr_domain}, "
                                f"but portal validation requested review: {err_preview}"
                            )
                            logs.append({"timestamp": datetime.now(timezone.utc).isoformat(), "action": "PORTAL_VALIDATION_ALERT", "details": msg_out, "status": "warning"})
                        else:
                            msg_out = (
                                f"Filled {filled_count_val} fields and clicked Submit on {curr_domain}. "
                                f"Please check the verification screenshot and audit DOCX to confirm submission."
                            )
                            logs.append({"timestamp": datetime.now(timezone.utc).isoformat(), "action": "SUBMIT_CLICKED_NEEDS_CHECK", "details": msg_out, "status": "info"})
            else:
                final_shot = await self._take_screenshot(page, active_user.id, "no_submit_btn")
                msg_out = f"Filled {filled_count_val} fields, but no Submit button matched automatically. Check screenshot."
                logs.append({"timestamp": datetime.now(timezone.utc).isoformat(), "action": "SUBMIT_BUTTON_MISSING", "details": msg_out, "status": "warning"})
            return s_status, a_status, msg_out, final_shot

        async def _resolve_live_locator(f_spec: Dict[str, Any], idx: int) -> Locator:
            sel = f_spec.get("selector", "")
            lbl_target = str(f_spec.get("label") or "").strip()
            ph_target = str(f_spec.get("placeholder") or "").strip()
            ftype_target = str(f_spec.get("type") or "").strip()

            # React ATS portals generate ephemeral #field-XX or random 8-12 char names on each load
            is_ephemeral = bool(
                re.search(r'id="field-\d+"', sel)
                or re.search(r'name="[A-Za-z0-9_-]{8,14}"', sel)
                or ":nth-of-type(" in sel
            )
            if sel and not is_ephemeral:
                cand = scope.locator(sel).first
                if await cand.count() > 0:
                    return cand

            if lbl_target and not lbl_target.startswith("Field "):
                matched_attr = f"ah-fld-{idx}"
                matched = await scope.evaluate(
                    """([targetLbl, targetPh, targetType, attrVal]) => {
                        const norm = s => String(s || '').replace(/\\*/g, '').replace(/\\s+/g, ' ').trim().toLowerCase();
                        const want = norm(targetLbl);
                        const wantPh = norm(targetPh);
                        const GENERIC = new Set(['search', 'select', 'select...', 'choose', 'textbox', 'combobox', 'input', 'please mention below', 'total 0 file selected', 'drop or select (.doc / .docx / .pdf)']);
                        const cleanQ = raw => String(raw || '').split(/\\n+/)[0].replace(/\\s+/g, ' ').trim().slice(0, 210);
                        const getLbl = (el) => {
                            const tag = el.tagName.toLowerCase();
                            const t = (el.type || '').toLowerCase();
                            const isBool = t === 'checkbox' || t === 'radio';
                            if (el.id) {
                                try { const l = document.querySelector('label[for="' + CSS.escape(el.id) + '"]'); if (l && !GENERIC.has(norm(l.innerText))) return cleanQ(l.innerText); } catch(e){}
                            }
                            const innerF = el.closest('.wpforms-field:not(.wpforms-field-layout), .field, .form-field, .form-group, [class*="question" i]');
                            if (innerF && !isBool) {
                                const l = innerF.querySelector('label, legend');
                                if (l && l !== el && !GENERIC.has(norm(l.innerText))) return cleanQ(l.innerText);
                            }
                            const aria = el.getAttribute('aria-label');
                            if (aria && !GENERIC.has(norm(aria))) return cleanQ(aria);
                            const cl = el.closest('label');
                            if (cl && !GENERIC.has(norm(cl.innerText))) return cleanQ(cl.innerText);
                            let cur = el.parentElement;
                            const isComboOrSel = el.getAttribute('role') === 'combobox' || GENERIC.has(norm(el.placeholder)) || tag === 'select';
                            for (let d = 1; d <= 12 && cur; d++) {
                                if (cur.tagName && ['form', 'body', 'html'].includes(cur.tagName.toLowerCase())) break;
                                const innerC = Array.from(cur.querySelectorAll('input:not([type="hidden"]), textarea, select, [role="combobox"]'));
                                if (!isBool && innerC.length > 1) {
                                    const hasPhone = innerC.some(c => c !== el && (c.type === 'tel' || /phone|mobile|tel/i.test((c.placeholder || '') + ' ' + (c.getAttribute('aria-label') || '') + ' ' + (c.name || ''))));
                                    if (hasPhone && isComboOrSel) return 'Phone Country Code';
                                    if (d > 4) break;
                                }
                                if (d > 9) { cur = cur.parentElement; continue; }
                                if (isBool && d > 4) break;
                                for (const ch of Array.from(cur.children)) {
                                    if (ch === el || ch.contains(el)) continue;
                                    const txt = cleanQ(ch.innerText || '');
                                    if (txt && !GENERIC.has(norm(txt)) && !txt.startsWith('Drop or select') && !txt.startsWith('Total ')) return txt;
                                }
                                if (!isBool) {
                                    const qn = Array.from(cur.querySelectorAll('label, legend, p, span, h3, h4')).filter(n => n !== el && !n.contains(el) && !el.contains(n)).map(n => cleanQ(n.innerText || '')).find(t => t && !GENERIC.has(norm(t)) && !t.startsWith('Drop or select') && !t.startsWith('Total '));
                                    if (qn) return qn;
                                }
                                cur = cur.parentElement;
                            }
                            return el.placeholder || el.name || el.id || '';
                        };
                        const all = Array.from(document.querySelectorAll('input:not([type="hidden"]), textarea, select, [role="combobox"]'));
                        for (const el of all) {
                            if (el.getAttribute('data-ah-target')) continue;
                            const tag = el.tagName.toLowerCase();
                            const role = (el.getAttribute('role') || '').toLowerCase();
                            const t = (role === 'combobox' && tag !== 'input' && tag !== 'select') ? 'combobox' : (tag === 'textarea' ? 'textarea' : (tag === 'select' ? 'select' : (el.type || 'text').toLowerCase()));
                            if (targetType && t !== targetType && !(targetType === 'combobox' && role === 'combobox')) continue;
                            const l = norm(getLbl(el));
                            if (l && (l === want || (want.length >= 6 && (l.includes(want) || want.includes(l))))) {
                                el.setAttribute('data-ah-target', attrVal);
                                return true;
                            }
                            if (wantPh && norm(el.placeholder) === wantPh) {
                                el.setAttribute('data-ah-target', attrVal);
                                return true;
                            }
                        }
                        return false;
                    }""",
                    [lbl_target, ph_target, ftype_target, matched_attr],
                )
                if matched:
                    return scope.locator(f'[data-ah-target="{matched_attr}"]').first

            if sel:
                cand = scope.locator(sel).first
                if await cand.count() > 0:
                    return cand
            if ph_target:
                return scope.get_by_placeholder(ph_target).first
            return scope.locator(sel or "__none__").first

        async def _fill_custom_combobox(loc: Locator, desired_val: str) -> bool:
            want = str(desired_val or "").strip()
            if not want:
                return False
            want_l = want.lower()
            try:
                await loc.scroll_into_view_if_needed(timeout=2000)
            except Exception:
                pass
            await loc.click(force=True, timeout=3000)
            await page.wait_for_timeout(450)

            # Check if element is an editable search combobox input
            tag_name = await loc.evaluate("el => el.tagName.toLowerCase()")
            if tag_name == "input":
                try:
                    search_str = "India" if want_l in ("+91", "india") else want
                    await loc.fill(search_str, timeout=2000)
                    await page.wait_for_timeout(450)
                except Exception:
                    pass

            # Inspect visible floating listbox/menu options anywhere on document.body
            opt_idx = await page.evaluate(
                """(wantLower) => {
                    const opts = Array.from(document.querySelectorAll('[role="option"], [role="listbox"] li, [class*="option" i][role], [data-testid*="option"]'))
                        .filter(o => {
                            const r = o.getBoundingClientRect();
                            return r.width > 5 && r.height > 5 && (o.innerText || '').trim().length > 0;
                        });
                    if (!opts.length) return -1;
                    const norm = s => String(s || '').replace(/\\s+/g, ' ').trim().toLowerCase();
                    let bestIdx = -1;
                    let bestScore = -1;
                    opts.forEach((o, i) => {
                        const t = norm(o.innerText);
                        let sc = 0;
                        if (t === wantLower) sc = 100;
                        else if (wantLower === 'india' && (t.includes('+91') || /\\bindia\\b/.test(t))) sc = t.includes('+91') ? 96 : 88;
                        else if (t.includes(wantLower) || wantLower.includes(t)) sc = 70;
                        else if ((wantLower === 'yes' || wantLower === 'i consent') && /^(yes|agree|accept|i agree|i consent)/i.test(t)) sc = 80;
                        else if (wantLower === 'immediate' && /immediate|0\\s*-|within\\s*15|now/i.test(t)) sc = 75;
                        else if (/^\\d+$/.test(wantLower)) {
                            const n = parseInt(wantLower, 10);
                            const rangeM = t.match(/(\\d+)\\s*[-–to]+\\s*(\\d+)/);
                            if (rangeM && n >= parseInt(rangeM[1], 10) && n <= parseInt(rangeM[2], 10)) sc = 80;
                            else if (t.startsWith(wantLower + ' ') || t.includes(wantLower + ' year')) sc = 75;
                            else if ((t.includes('less than 2') || t.includes('0-2') || t.includes('0 - 2')) && n <= 2) sc = 70;
                        } else if (wantLower.includes('he/him') && /he\\s*\\/\\s*him|prefer not/i.test(t)) sc = 75;
                        if (sc > bestScore) { bestScore = sc; bestIdx = i; }
                    });
                    if (bestScore > 0 && bestIdx >= 0) {
                        opts[bestIdx].scrollIntoView({ block: 'nearest' });
                        opts[bestIdx].click();
                        return bestIdx;
                    }
                    return -1;
                }""",
                want_l,
            )
            if opt_idx >= 0:
                await page.wait_for_timeout(200)
                return True
            try:
                await loc.press("Enter", timeout=1500)
                return True
            except Exception:
                try:
                    await page.keyboard.press("Escape")
                except Exception:
                    pass
                return False

        async def _fill_and_submit_pipeline(curr_domain: str) -> Optional[Dict[str, Any]]:
            nonlocal scope, submission_status, approval_status, outcome_message, shot, handed_off
            filled_count = 0

            # Generate optional Cover Letter PDF cleanly if portal exposes a dedicated Cover letter file field
            cover_pdf_path = None
            if any(f.get("source") == "cover_letter_pdf" for f in fields) and cover_letter:
                try:
                    from reportlab.lib.pagesizes import A4
                    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
                    from reportlab.lib.styles import getSampleStyleSheet
                    cover_pdf_path = os.path.join(settings.GENERATED_RESUMES_DIR, f"CoverLetter_{user_id_str[:8]}_{uuid.uuid4().hex[:6]}.pdf")
                    doc = SimpleDocTemplate(cover_pdf_path, pagesize=A4)
                    st = getSampleStyleSheet()["Normal"]
                    story = []
                    for para in cover_letter.split("\n\n"):
                        story.append(Paragraph(para.replace("\n", "<br/>"), st))
                        story.append(Spacer(1, 10))
                    doc.build(story)
                except Exception as cl_err:
                    logger.debug(f"Cover letter PDF synthesis skipped: {cl_err}")
                    cover_pdf_path = None

            for idx, f in enumerate(fields):
                selector = f.get("selector", "")
                ftype = f.get("type", "text")
                val = f.get("value", "")
                lbl = f.get("label", "")

                if f.get("source") == "cover_letter" and cover_letter:
                    val = cover_letter

                ctrl_type = "dropdown" if f.get("role") == "combobox" or f.get("tag") == "select" or ftype == "combobox" else ftype
                display_val = str(val or "")

                if not selector and not f.get("dropzone_trigger") and not lbl:
                    field_results.append({
                        "label": lbl, "control_type": ctrl_type, "source": f.get("source", "profile"),
                        "value_filled": display_val, "fill_status": "SKIPPED (no selector)",
                    })
                    continue

                try:
                    loc: Locator = await _resolve_live_locator(f, idx)
                    if ftype == "file":
                        target_upload = cover_pdf_path if (f.get("source") == "cover_letter_pdf" and cover_pdf_path and os.path.exists(cover_pdf_path)) else resume_pdf_path
                        if f.get("source") != "optional_file" and target_upload and os.path.exists(target_upload):
                            uploaded_ok = False
                            dz_trig = f.get("dropzone_trigger")
                            if dz_trig:
                                try:
                                    async with page.expect_file_chooser(timeout=5000) as fc_info:
                                        await page.locator(dz_trig).first.click(force=True, timeout=4000)
                                    fc = await fc_info.value
                                    await fc.set_files(target_upload)
                                    await page.wait_for_timeout(2000)
                                    uploaded_ok = True
                                except Exception as dz_exc:
                                    logger.debug(f"Dropzone chooser fallback to input[type=file]: {dz_exc}")
                            if not uploaded_ok:
                                target_file_loc = loc if await loc.count() > 0 else page.locator('input[type="file"]').first
                                await target_file_loc.set_input_files(target_upload, timeout=5000)
                                await page.wait_for_timeout(1500)
                            filled_count += 1
                            pdf_name = os.path.basename(target_upload)
                            logs.append({"timestamp": now_iso(), "action": "FILE_UPLOADED", "details": f"Uploaded PDF ({pdf_name}) to '{lbl}'", "status": "success"})
                            field_results.append({
                                "label": lbl, "control_type": "file", "source": f.get("source", "resume_pdf"),
                                "value_filled": pdf_name, "fill_status": "UPLOADED",
                            })
                        else:
                            field_results.append({
                                "label": lbl, "control_type": "file", "source": f.get("source", "optional_file"),
                                "value_filled": "(optional file skipped)", "fill_status": "SKIPPED",
                            })
                    elif ftype == "checkbox":
                        should_check = str(val).lower() in ["true", "yes", "1", "checked"]
                        is_checked = await loc.is_checked(timeout=2000)
                        if should_check != is_checked:
                            try:
                                if should_check:
                                    await loc.check(force=True, timeout=2500)
                                else:
                                    await loc.uncheck(force=True, timeout=2500)
                            except Exception:
                                await loc.evaluate("el => (el.closest('label') || el.parentElement)?.click()")
                        filled_count += 1
                        field_results.append({
                            "label": lbl, "control_type": "checkbox", "source": f.get("source", "checkbox"),
                            "value_filled": "Checked" if should_check else "Unchecked", "fill_status": "CHECKED" if should_check else "UNCHECKED",
                        })
                    elif ftype == "radio":
                        if str(val).lower() in ["true", "yes", "1"]:
                            try:
                                await loc.check(force=True, timeout=2500)
                            except Exception:
                                await loc.evaluate("el => (el.closest('label') || el.parentElement)?.click()")
                            filled_count += 1
                            field_results.append({
                                "label": lbl, "control_type": "radio", "source": f.get("source", "profile"),
                                "value_filled": "Selected", "fill_status": "SELECTED",
                            })
                        else:
                            field_results.append({
                                "label": lbl, "control_type": "radio", "source": f.get("source", "profile"),
                                "value_filled": "(not selected)", "fill_status": "SKIPPED",
                            })
                    elif f.get("tag") == "select":
                        if str(val).strip():
                            try:
                                await loc.select_option(value=str(val), force=True, timeout=3000)
                            except Exception:
                                await loc.select_option(label=str(val), force=True, timeout=3000)
                            try:
                                await loc.evaluate(
                                    "el => { el.dispatchEvent(new Event('change', { bubbles: true })); if (window.jQuery) { try { window.jQuery(el).trigger('change'); } catch(e){} } }"
                                )
                            except Exception:
                                pass
                            filled_count += 1
                            field_results.append({
                                "label": lbl, "control_type": "select", "source": f.get("source", "profile"),
                                "value_filled": display_val, "fill_status": "SELECTED",
                            })
                        else:
                            field_results.append({
                                "label": lbl, "control_type": "select", "source": f.get("source", "profile"),
                                "value_filled": "", "fill_status": "SKIPPED (empty)",
                            })
                    elif f.get("role") == "combobox" or ftype == "combobox":
                        if str(val).strip():
                            ok_combo = await _fill_custom_combobox(loc, str(val))
                            if ok_combo:
                                filled_count += 1
                                field_results.append({
                                    "label": lbl, "control_type": "dropdown", "source": f.get("source", "profile"),
                                    "value_filled": display_val, "fill_status": "SELECTED",
                                })
                            else:
                                field_results.append({
                                    "label": lbl, "control_type": "dropdown", "source": f.get("source", "profile"),
                                    "value_filled": display_val, "fill_status": "FAILED (option match unavailable)",
                                })
                        else:
                            field_results.append({
                                "label": lbl, "control_type": "dropdown", "source": f.get("source", "profile"),
                                "value_filled": "", "fill_status": "SKIPPED (empty)",
                            })
                    else:
                        if str(val).strip():
                            lbl_low = (lbl or "").lower()
                            is_typeahead = any(k in lbl_low for k in ("location", "city", "address", "reside", "school", "university", "college"))
                            if is_typeahead:
                                try:
                                    await loc.click(force=True, timeout=2000)
                                except Exception:
                                    pass
                            await loc.fill(str(val), timeout=3000)
                            # Commit autocomplete/typeahead option (e.g. Location/City pickers on Rippling/Ashby/Places)
                            if is_typeahead:
                                picked_opt = ""
                                for _tick in range(6):
                                    await page.wait_for_timeout(300)
                                    picked_opt = await page.evaluate(
                                        """(wantLower) => {
                                            const opts = Array.from(document.querySelectorAll('[role="option"], [role="listbox"] li, .pac-item, [class*="option" i][role]'))
                                                .filter(o => {
                                                    const r = o.getBoundingClientRect();
                                                    return r.width > 5 && r.height > 5 && (o.innerText || '').trim().length > 0;
                                                });
                                            if (!opts.length) return '';
                                            const norm = s => String(s || '').replace(/\\s+/g, ' ').trim().toLowerCase();
                                            const wantTokens = norm(wantLower).split(/[\\s,]+/).filter(tok => tok.length >= 2);
                                            const primaryCity = wantTokens[0] || '';
                                            let best = null;
                                            let bestScore = -1;
                                            for (const o of opts) {
                                                const t = norm(o.innerText);
                                                let sc = 0;
                                                if (t === wantLower) sc = 100;
                                                else if (t.startsWith(wantLower)) sc = 94 + (t.includes('india') ? 4 : 0);
                                                else if (t.includes(wantLower)) sc = 85 + (t.includes('india') ? 4 : 0);
                                                else if (primaryCity && t.startsWith(primaryCity)) {
                                                    const tokHits = wantTokens.filter(tok => t.includes(tok)).length;
                                                    sc = 75 + tokHits * 6;
                                                } else if (wantTokens.length && wantTokens.every(tok => t.includes(tok))) {
                                                    sc = 72;
                                                }
                                                if (sc > bestScore) { bestScore = sc; best = o; }
                                            }
                                            if (best && bestScore > 0) {
                                                const txt = best.innerText.trim();
                                                best.scrollIntoView({ block: 'nearest' });
                                                best.click();
                                                return txt;
                                            }
                                            return '';
                                        }""",
                                        str(val).strip().lower(),
                                    )
                                    if picked_opt:
                                        display_val = picked_opt
                                        await page.wait_for_timeout(200)
                                        break
                            filled_count += 1
                            field_results.append({
                                "label": lbl, "control_type": ctrl_type, "source": f.get("source", "profile"),
                                "value_filled": display_val, "fill_status": "FILLED",
                            })
                        else:
                            field_results.append({
                                "label": lbl, "control_type": ctrl_type, "source": f.get("source", "profile"),
                                "value_filled": "", "fill_status": "SKIPPED (empty)",
                            })
                except Exception as field_err:
                    logger.debug(f"Could not fill field '{lbl}' ({selector}): {field_err}")
                    field_results.append({
                        "label": lbl, "control_type": ctrl_type, "source": f.get("source", "profile"),
                        "value_filled": display_val, "fill_status": f"FAILED ({str(field_err)[:60]})",
                    })

            logs.append({
                "timestamp": now_iso(),
                "action": "FORM_FILLED",
                "details": f"Populated {filled_count} form fields on {curr_domain}.",
                "status": "success",
            })

            if dry_run:
                shot = await self._take_screenshot(page, user.id, "dry_run")
                outcome_message = f"Dry-run completed: filled {filled_count} fields cleanly. Ready for live submit."
                logs.append({"timestamp": now_iso(), "action": "DRY_RUN_COMPLETE", "details": outcome_message, "status": "success"})
                return None

            # Option A HITL: Check if portal has a visual image/text CAPTCHA box right before Submit
            captcha_info = await self._detect_form_captcha_info(scope, page, user.id)
            if captcha_info:
                form_shot = await self._take_screenshot(page, user.id, "pre_submit_captcha")
                hitl_id = f"cap_{user_id_str[:8]}_{uuid.uuid4().hex[:10]}"
                logs.append({
                    "timestamp": now_iso(),
                    "action": "CAPTCHA_HANDOFF_PAUSED",
                    "details": f"Filled {filled_count} fields on {curr_domain}. Holding live session {hitl_id} (180s) for user CAPTCHA entry.",
                    "status": "info",
                })

                async def _on_captcha_code(user_captcha_text: str) -> Dict[str, Any]:
                    c_sel = captcha_info["selector"]
                    try:
                        c_loc = scope.locator(c_sel).first
                        await c_loc.fill(user_captcha_text, timeout=3000)
                    except Exception as fill_err:
                        return {"status": "error", "message": f"Could not type CAPTCHA into live page: {str(fill_err)[:150]}"}

                    # Update existing skipped Captcha row in field_results cleanly
                    updated_row = False
                    for row in field_results:
                        if row.get("source") == "captcha_manual" or "captcha" in (row.get("label") or "").lower():
                            row["value_filled"] = user_captcha_text
                            row["fill_status"] = "FILLED"
                            updated_row = True
                            break
                    if not updated_row:
                        field_results.append({
                            "label": captcha_info.get("label", "Captcha"),
                            "control_type": "text",
                            "source": "captcha_manual",
                            "value_filled": user_captcha_text,
                            "fill_status": "FILLED",
                        })

                    logs.append({
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "action": "CAPTCHA_USER_ENTERED",
                        "details": f"Entered user-supplied CAPTCHA characters into live session on {curr_domain}.",
                        "status": "info",
                    })

                    async with AsyncSessionLocal() as bg_db:
                        bg_user = await bg_db.get(User, user_id_str)
                        bg_job = await bg_db.get(JobPosting, job_rec_id)
                        s_st, a_st, out_msg, fin_shot = await _complete_live_submit(
                            bg_db, bg_user, bg_job, filled_count + 1, curr_domain
                        )

                        # Detect explicit "Invalid captcha" retry message while portal stays on form
                        body_low = (await page.inner_text("body")).lower()
                        if s_st != "Applied" and any(k in body_low for k in ["invalid captcha", "incorrect captcha", "wrong captcha", "captcha does not match", "captcha expired"]):
                            retry_cap = await self._detect_form_captcha_info(scope, page, user_id_str)
                            retry_form_shot = await self._take_screenshot(page, user_id_str, "captcha_retry")
                            logs.append({
                                "timestamp": datetime.now(timezone.utc).isoformat(),
                                "action": "CAPTCHA_RETRY_NEEDED",
                                "details": "Portal indicated CAPTCHA mismatch — refreshed CAPTCHA image ready.",
                                "status": "warning",
                            })
                            return {
                                "status": "captcha_required",
                                "pipeline_stage": "CAPTCHA_Required",
                                "challenge_type": "captcha",
                                "challenge_session_id": hitl_id,
                                "expires_in_seconds": HITL_TIMEOUT_SECONDS,
                                "company_name": company_name_str,
                                "job_title": job_title_str,
                                "resume_used": resume_label,
                                "message": "Portal reported the CAPTCHA did not match. Please enter the refreshed CAPTCHA image characters below:",
                                "screenshot_filename": retry_form_shot,
                                "captcha_image_filename": retry_cap.get("captcha_image_filename") if retry_cap else retry_form_shot,
                                "field_results": field_results,
                                "logs": logs,
                            }

                        audit_doc_name_bg = self.generate_fill_audit_docx(
                            user=bg_user,
                            job_title=bg_job.title,
                            company_name=bg_job.company_name,
                            url=url,
                            portal_type=portal_type,
                            pipeline_stage=s_st,
                            outcome_message=out_msg,
                            resume_label=resume_label,
                            portal_account_email=portal_account_email,
                            used_default_password=used_default_password,
                            field_results=field_results,
                            cover_letter=cover_letter,
                            logs=logs,
                            screenshot_filename=fin_shot,
                        )
                        logs.append({
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                            "action": "AUDIT_DOC_EXPORTED",
                            "details": f"Generated DOCX audit report ({audit_doc_name_bg}) containing {len(field_results)} field details.",
                            "status": "success",
                        })
                        return await self._persist_application_record(
                            bg_db, bg_user, bg_job, None, portal_type, qa_summary, logs,
                            s_st, a_st, out_msg, fin_shot, resume_label,
                            field_results=field_results, audit_doc_filename=audit_doc_name_bg,
                            imap_configured=imap_cfg, tailored_resume_id=tailored_resume_id,
                        )

                await self._launch_hitl_session(hitl_id, user_id_str, p, browser, _on_captcha_code)
                handed_off = True
                return {
                    "status": "captcha_required",
                    "pipeline_stage": "CAPTCHA_Required",
                    "challenge_type": "captcha",
                    "challenge_session_id": hitl_id,
                    "expires_in_seconds": HITL_TIMEOUT_SECONDS,
                    "company_name": company_name_str,
                    "job_title": job_title_str,
                    "resume_used": resume_label,
                    "message": (
                        f"Populated {filled_count} form fields on {curr_domain}. "
                        f"Enter the characters shown in the CAPTCHA image within 3 minutes to complete live submission."
                    ),
                    "screenshot_filename": form_shot,
                    "captcha_image_filename": captcha_info.get("captcha_image_filename") or form_shot,
                    "field_results": field_results,
                    "logs": logs,
                }

            # Check interactive iframe challenges (reCAPTCHA / Turnstile / Cloudflare) right before Submit
            post_fill_challenge = await self._detect_blocking_challenge(page, include_form_captcha=False)
            if post_fill_challenge:
                shot = await self._take_screenshot(page, user.id, "pre_submit_challenge")
                outcome_message = (
                    f"Populated {filled_count} form fields on {curr_domain}, and stopped cleanly before Submit: "
                    f"{post_fill_challenge} Review the verification screenshot & DOCX Audit Report, or complete verification in your browser."
                )
                logs.append({"timestamp": now_iso(), "action": "CHALLENGE_STOP", "details": outcome_message, "status": "warning"})
                return None

            submission_status, approval_status, outcome_message, shot = await _complete_live_submit(
                db, user, job_rec, filled_count, curr_domain
            )
            return None

        async def _handoff_otp_submit(otp_prompt_msg: str, target_url: str, curr_domain: str) -> Dict[str, Any]:
            nonlocal handed_off, scope, domain, submission_status, approval_status, outcome_message, shot
            otp_shot = await self._take_screenshot(page, user.id, "otp_wall")
            hitl_id = f"sotp_{user_id_str[:8]}_{uuid.uuid4().hex[:10]}"

            async def _on_otp_submit_code(code: str) -> Dict[str, Any]:
                nonlocal scope, domain
                ok = await self._try_submit_otp(page, code)
                if not ok or await self._detect_otp_wall(page):
                    retry_shot = await self._take_screenshot(page, user_id_str, "otp_wall")
                    return {
                        "status": "otp_required",
                        "challenge_type": "otp",
                        "challenge_session_id": hitl_id,
                        "url": page.url or target_url,
                        "domain": curr_domain,
                        "company_name": company_name_str,
                        "job_title": job_title_str,
                        "message": "OTP code was not accepted. Please verify the code from your email and try again.",
                        "screenshot_filename": retry_shot,
                    }
                await context.storage_state(path=_state_file_path(user_id_str, curr_domain))
                logs.append({"timestamp": datetime.now(timezone.utc).isoformat(), "action": "OTP_VERIFIED", "details": f"OTP verified in live submit session on {curr_domain}.", "status": "success"})
                async with AsyncSessionLocal() as bg_db:
                    bg_user = await bg_db.get(User, user_id_str)
                    bg_profile = (
                        await bg_db.execute(
                            select(UserProfile)
                            .where(UserProfile.user_id == user_id_str)
                            .options(
                                selectinload(UserProfile.skills),
                                selectinload(UserProfile.experiences),
                                selectinload(UserProfile.educations),
                                selectinload(UserProfile.certifications),
                            )
                        )
                    ).scalars().first()
                    bg_job = await bg_db.get(JobPosting, job_rec_id)
                    page_out, scope_out, _ = await self._resolve_form_scope(
                        page, page.url or target_url, profile=bg_profile, preferred_role_title=job_title_str, logs=logs
                    )
                    scope = scope_out
                    eff = page_out.url or target_url
                    curr_d = _extract_domain(eff)
                    domain = curr_d

                    # Note: if Captcha also appears on the unlocked form, return captcha_required directly!
                    early_resp = await _fill_and_submit_pipeline(curr_d)
                    if early_resp:
                        return early_resp

                    audit_doc_bg = self.generate_fill_audit_docx(
                        user=bg_user, job_title=bg_job.title, company_name=bg_job.company_name,
                        url=eff, portal_type=portal_type, pipeline_stage=submission_status,
                        outcome_message=outcome_message, resume_label=resume_label,
                        portal_account_email=portal_account_email, used_default_password=used_default_password,
                        field_results=field_results, cover_letter=cover_letter, logs=logs, screenshot_filename=shot,
                    )
                    return await self._persist_application_record(
                        bg_db, bg_user, bg_job, None, portal_type, qa_summary, logs,
                        submission_status, approval_status, outcome_message, shot, resume_label,
                        field_results=field_results, audit_doc_filename=audit_doc_bg,
                        imap_configured=imap_cfg, tailored_resume_id=tailored_resume_id,
                    )

            await self._launch_hitl_session(hitl_id, user_id_str, p, browser, _on_otp_submit_code)
            handed_off = True
            return {
                "status": "otp_required",
                "pipeline_stage": "OTP_Required",
                "challenge_type": "otp",
                "challenge_session_id": hitl_id,
                "expires_in_seconds": HITL_TIMEOUT_SECONDS,
                "url": target_url,
                "domain": curr_domain,
                "company_name": company_name_str,
                "job_title": job_title_str,
                "resume_used": resume_label,
                "message": otp_prompt_msg,
                "screenshot_filename": otp_shot,
                "imap_configured": imap_cfg,
                "field_results": field_results,
                "logs": logs,
            }

        try:
            await page.goto(url, timeout=30000, wait_until="domcontentloaded")
            await page.wait_for_timeout(2000)

            challenge = await self._detect_blocking_challenge(page, block_only_if_no_form=True)
            if challenge:
                shot = await self._take_screenshot(page, user.id, "blocked")
                logs.append({"timestamp": now_iso(), "action": "CHALLENGE_DETECTED", "details": challenge, "status": "warning"})
                outcome_message = challenge
            else:
                otp_ok, otp_msg = await self._resolve_otp_if_needed(db, context, page, user, domain, otp_code, logs)
                if not otp_ok:
                    return await _handoff_otp_submit((otp_msg or "").replace("__OTP_REQUIRED__:", ""), url, domain)

                auth_info = await self._detect_auth_wall(page)
                if auth_info.get("has_auth_wall"):
                    ok, block_msg, used_default_password = await self._handle_auth_wall(
                        db=db,
                        context=context,
                        page=page,
                        user=user,
                        profile=profile,
                        domain=domain,
                        portal_email=portal_email,
                        portal_password=portal_password,
                        auto_create_account=auto_create_account,
                        otp_code=otp_code,
                        logs=logs,
                    )
                    if not ok:
                        is_otp = bool(block_msg and block_msg.startswith("__OTP_REQUIRED__:"))
                        clean_msg = (block_msg or "Authentication required on portal.").replace("__OTP_REQUIRED__:", "")
                        if is_otp:
                            return await _handoff_otp_submit(clean_msg, url, domain)
                        shot = await self._take_screenshot(page, user.id, "auth_blocked")
                        audit_doc_name = self.generate_fill_audit_docx(
                            user=user, job_title=job_rec.title, company_name=job_rec.company_name,
                            url=url, portal_type=portal_type, pipeline_stage="Auth_Required",
                            outcome_message=clean_msg, resume_label=resume_label,
                            portal_account_email=portal_account_email, used_default_password=used_default_password,
                            field_results=field_results, cover_letter=cover_letter, logs=logs, screenshot_filename=shot,
                        )
                        return await self._persist_application_record(
                            db, user, job_rec, tailored_resume, portal_type, qa_summary, logs,
                            "Ready_For_Approval", "pending_review", clean_msg, shot, resume_label,
                            field_results=field_results, audit_doc_filename=audit_doc_name,
                            status_override="needs_review",
                            imap_configured=default_pwd_info.get("imap_configured", False),
                        )

                preferred_role = (job_rec.title or job_title or "").strip()
                page, scope, _ = await self._resolve_form_scope(
                    page, url, profile=profile, preferred_role_title=preferred_role, logs=logs
                )
                effective_submit_url = page.url or url
                if effective_submit_url != url:
                    domain = _extract_domain(effective_submit_url)
                    post_click_auth = await self._detect_auth_wall(page)
                    if post_click_auth.get("has_auth_wall"):
                        ok, block_msg, used_default_password = await self._handle_auth_wall(
                            db=db, context=context, page=page, user=user, profile=profile, domain=domain,
                            portal_email=portal_email, portal_password=portal_password,
                            auto_create_account=auto_create_account, otp_code=otp_code, logs=logs,
                        )
                        if not ok:
                            is_otp = bool(block_msg and block_msg.startswith("__OTP_REQUIRED__:"))
                            clean_msg = (block_msg or "Authentication required on portal.").replace("__OTP_REQUIRED__:", "")
                            if is_otp:
                                return await _handoff_otp_submit(clean_msg, effective_submit_url, domain)
                            shot = await self._take_screenshot(page, user.id, "auth_blocked")
                            audit_doc_name = self.generate_fill_audit_docx(
                                user=user, job_title=job_rec.title, company_name=job_rec.company_name,
                                url=effective_submit_url, portal_type=portal_type, pipeline_stage="Auth_Required",
                                outcome_message=clean_msg, resume_label=resume_label,
                                portal_account_email=portal_account_email, used_default_password=used_default_password,
                                field_results=field_results, cover_letter=cover_letter, logs=logs, screenshot_filename=shot,
                            )
                            return await self._persist_application_record(
                                db, user, job_rec, tailored_resume, portal_type, qa_summary, logs,
                                "Ready_For_Approval", "pending_review", clean_msg, shot, resume_label,
                                field_results=field_results, audit_doc_filename=audit_doc_name,
                                status_override="needs_review",
                                imap_configured=default_pwd_info.get("imap_configured", False),
                            )
                        page, scope, _ = await self._resolve_form_scope(
                            page, effective_submit_url, profile=profile, preferred_role_title=preferred_role, logs=logs
                        )

                early_hitl = await _fill_and_submit_pipeline(domain)
                if early_hitl:
                    return early_hitl
        finally:
            if not handed_off:
                try:
                    await browser.close()
                except Exception:
                    pass
                try:
                    await p.stop()
                except Exception:
                    pass

        audit_doc_name = self.generate_fill_audit_docx(
            user=user,
            job_title=job_rec.title,
            company_name=job_rec.company_name,
            url=url,
            portal_type=portal_type,
            pipeline_stage=submission_status,
            outcome_message=outcome_message,
            resume_label=resume_label,
            portal_account_email=portal_account_email,
            used_default_password=used_default_password,
            field_results=field_results,
            cover_letter=cover_letter,
            logs=logs,
            screenshot_filename=shot,
        )
        logs.append({
            "timestamp": now_iso(),
            "action": "AUDIT_DOC_EXPORTED",
            "details": f"Generated DOCX audit report ({audit_doc_name}) containing {len(field_results)} field details.",
            "status": "success",
        })

        return await self._persist_application_record(
            db, user, job_rec, tailored_resume, portal_type, qa_summary, logs,
            submission_status, approval_status, outcome_message, shot, resume_label,
            field_results=field_results, audit_doc_filename=audit_doc_name,
            imap_configured=default_pwd_info.get("imap_configured", False),
        )

    async def _persist_application_record(
        self,
        db: AsyncSession,
        user: User,
        job_rec: JobPosting,
        tailored_resume: Any,
        portal_type: str,
        qa_summary: List[Dict[str, Any]],
        logs: List[Dict[str, Any]],
        submission_status: str,
        approval_status: str,
        outcome_message: str,
        screenshot_filename: Optional[str],
        resume_label: str,
        field_results: Optional[List[Dict[str, Any]]] = None,
        audit_doc_filename: Optional[str] = None,
        status_override: Optional[str] = None,
        imap_configured: bool = False,
        tailored_resume_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        app_rec = (
            await db.execute(
                select(Application).where(Application.user_id == user.id, Application.job_id == job_rec.id)
            )
        ).scalars().first()

        resolved_tr_id = tailored_resume.id if tailored_resume else tailored_resume_id
        now = datetime.now(timezone.utc)
        if not app_rec:
            app_rec = Application(
                user_id=user.id,
                job_id=job_rec.id,
                tailored_resume_id=resolved_tr_id,
                status=submission_status,
                mode="auto",
                approval_status=approval_status,
                portal_type=portal_type,
                form_questions_answers=qa_summary,
                automation_log=logs,
                submitted_at=now if submission_status == "Applied" else None,
                notes=f"Career Link Applier ({resume_label}): {outcome_message}",
            )
            db.add(app_rec)
        else:
            if resolved_tr_id:
                app_rec.tailored_resume_id = resolved_tr_id
            app_rec.status = submission_status
            app_rec.approval_status = approval_status
            app_rec.form_questions_answers = qa_summary
            app_rec.automation_log = (app_rec.automation_log or []) + logs
            if submission_status == "Applied":
                app_rec.submitted_at = now
            app_rec.notes = f"Career Link Applier ({resume_label}): {outcome_message}"

        await db.flush()
        db.add(AuditLog(
            event_type="application_action",
            user_id=user.id,
            entity_id=app_rec.id,
            status="success" if submission_status == "Applied" else "warning",
            message=outcome_message,
            details={
                "portal_type": portal_type,
                "url": job_rec.application_url,
                "screenshot": screenshot_filename,
                "audit_doc": audit_doc_filename,
            },
        ))
        await db.commit()
        await db.refresh(app_rec)

        return {
            "status": status_override or ("applied" if submission_status == "Applied" else "needs_review"),
            "pipeline_stage": submission_status,
            "application_id": app_rec.id,
            "job_id": job_rec.id,
            "job_title": job_rec.title,
            "company_name": job_rec.company_name,
            "resume_used": resume_label,
            "message": outcome_message,
            "screenshot_filename": screenshot_filename,
            "audit_doc_filename": audit_doc_filename,
            "field_results": field_results or [],
            "imap_configured": imap_configured,
            "logs": logs,
        }


career_link_applier = CareerLinkApplierService()
