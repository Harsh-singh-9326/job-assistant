import os
import re
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Header
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.models.user import User
from app.models.profile import UserProfile
from app.api.v1.auth import get_current_user
from app.services.career_link_applier import (
    career_link_applier,
    SCREENSHOT_DIR,
    AUDIT_DIR,
    _extract_domain,
)

router = APIRouter(prefix="/career-apply", tags=["Career Link Auto-Applier"])


class InspectCareerRequest(BaseModel):
    url: str
    portal_email: Optional[str] = None
    portal_password: Optional[str] = None
    auto_create_account: bool = False
    otp_code: Optional[str] = None


class SubmitCareerRequest(BaseModel):
    url: str
    fields: List[Dict[str, Any]]
    cover_letter: str = ""
    resume_type: str = "auto"  # auto | original | tailored
    job_id: Optional[str] = None
    job_title: str = ""
    company_name: str = ""
    portal_email: Optional[str] = None
    portal_password: Optional[str] = None
    auto_create_account: bool = False
    otp_code: Optional[str] = None
    dry_run: bool = False


class SavePortalCredentialRequest(BaseModel):
    domain: str
    email: str
    password: str


class DefaultPasswordRequest(BaseModel):
    password: Optional[str] = None


class ResolveChallengeRequest(BaseModel):
    session_id: str
    code: str


async def _load_full_profile(db: AsyncSession, user_id: str) -> UserProfile:
    query = (
        select(UserProfile)
        .where(UserProfile.user_id == user_id)
        .options(
            selectinload(UserProfile.skills),
            selectinload(UserProfile.experiences),
            selectinload(UserProfile.educations),
            selectinload(UserProfile.certifications),
        )
    )
    profile = (await db.execute(query)).scalars().first()
    if not profile:
        raise HTTPException(
            status_code=400,
            detail="Candidate profile not found. Please upload your resume or complete onboarding first.",
        )
    return profile


async def _verify_token_prefix(
    token: Optional[str],
    authorization: Optional[str],
    db: AsyncSession,
) -> str:
    raw_token = token
    if not raw_token and authorization and authorization.lower().startswith("bearer "):
        raw_token = authorization.split(" ", 1)[1].strip()
    if not raw_token:
        raise HTTPException(status_code=401, detail="Authentication required.")

    user = await get_current_user(token=raw_token, db=db)
    return str(user.id)[:8]


@router.post("/inspect")
async def inspect_career_page(
    payload: InspectCareerRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Opens the given career link in Playwright Chromium, handles login/signup + OTP (auto IMAP or prompt),
    extracts JD, computes ATS match score (85% rule), generates Cover Letter, and returns all form boxes pre-filled.
    """
    url = (payload.url or "").strip()
    if not url.startswith(("http://", "https://")):
        raise HTTPException(status_code=400, detail="Please enter a valid http:// or https:// career URL.")

    profile = await _load_full_profile(db, current_user.id)
    try:
        return await career_link_applier.inspect_career_link(
            db=db,
            user=current_user,
            profile=profile,
            url=url,
            portal_email=payload.portal_email,
            portal_password=payload.portal_password,
            auto_create_account=payload.auto_create_account,
            otp_code=payload.otp_code,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to inspect career page: {str(exc)}")


@router.post("/submit")
async def submit_career_application(
    payload: SubmitCareerRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Fills every career form field, uploads resume PDF, injects cover letter, submits (or dry-run previews),
    and exports a DOCX Fill Audit Report documenting every option & value filled.
    """
    url = (payload.url or "").strip()
    if not url.startswith(("http://", "https://")):
        raise HTTPException(status_code=400, detail="Please enter a valid http:// or https:// career URL.")

    profile = await _load_full_profile(db, current_user.id)
    try:
        return await career_link_applier.submit_career_link(
            db=db,
            user=current_user,
            profile=profile,
            url=url,
            fields=payload.fields,
            cover_letter=payload.cover_letter,
            resume_type=payload.resume_type,
            job_id=payload.job_id,
            job_title=payload.job_title,
            company_name=payload.company_name,
            portal_email=payload.portal_email,
            portal_password=payload.portal_password,
            auto_create_account=payload.auto_create_account,
            otp_code=payload.otp_code,
            dry_run=payload.dry_run,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Career form execution error: {str(exc)}")


@router.post("/resolve-challenge")
async def resolve_career_challenge(
    payload: ResolveChallengeRequest,
    current_user: User = Depends(get_current_user),
):
    """
    Delivers user-supplied CAPTCHA characters or Email OTP code into the live paused Playwright session
    (held open for up to 3 minutes across workers) and completes inspection or submission.
    """
    session_id = (payload.session_id or "").strip()
    code = (payload.code or "").strip()
    if not session_id or not code:
        raise HTTPException(status_code=400, detail="Session ID and verification code are required.")

    result = await career_link_applier.resolve_hitl_challenge(
        user_id=current_user.id,
        session_id=session_id,
        code=code,
    )
    if result.get("status") == "error":
        raise HTTPException(status_code=400, detail=result.get("message") or "Challenge resolution failed.")
    return result


@router.get("/default-password")
async def get_default_portal_password(
    reveal: bool = Query(False),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Returns unified default career portal password status and IMAP auto-OTP readiness."""
    return await career_link_applier.get_default_portal_password_info(db, current_user.id, reveal=reveal)


@router.post("/default-password")
async def set_default_portal_password(
    payload: DefaultPasswordRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Sets or auto-generates the user's unified Default Career Portal Password for all career portals."""
    return await career_link_applier.set_default_portal_password(
        db=db,
        user_id=current_user.id,
        password=payload.password,
        auto_generated=not bool(payload.password and payload.password.strip()),
    )


@router.get("/credentials")
async def list_portal_credentials(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    items = await career_link_applier.list_user_portal_credentials(db, current_user.id)
    return {"items": items}


@router.post("/credentials")
async def save_portal_credential(
    payload: SavePortalCredentialRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    domain = _extract_domain(payload.domain) if "://" in payload.domain else payload.domain.lower().strip()
    if not domain or not payload.email or not payload.password:
        raise HTTPException(status_code=400, detail="Domain, email, and password are required.")
    rec = await career_link_applier.save_portal_credential(
        db=db,
        user_id=current_user.id,
        domain=domain,
        email=payload.email.strip(),
        password=payload.password,
        created_via_agent=False,
    )
    return {"status": "saved", "id": rec.id, "domain": domain, "login_email": payload.email.strip()}


@router.delete("/credentials/{config_id}")
async def delete_portal_credential(
    config_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ok = await career_link_applier.delete_portal_credential(db, current_user.id, config_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Saved portal credential not found.")
    return {"status": "deleted"}


@router.get("/screenshot/{filename}")
async def get_screenshot(
    filename: str,
    token: Optional[str] = Query(None),
    authorization: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
):
    """Serves user-scoped Playwright preview/verification screenshots."""
    user_prefix = await _verify_token_prefix(token, authorization, db)
    safe_name = os.path.basename(filename)
    if not re.match(r"^[a-zA-Z0-9_.-]+\.png$", safe_name) or f"_{user_prefix}_" not in safe_name:
        raise HTTPException(status_code=403, detail="Access denied to screenshot.")

    full_path = os.path.join(SCREENSHOT_DIR, safe_name)
    if not os.path.exists(full_path):
        raise HTTPException(status_code=404, detail="Screenshot not found.")

    return FileResponse(full_path, media_type="image/png")


@router.get("/audit-doc/{filename}")
async def download_audit_doc(
    filename: str,
    token: Optional[str] = Query(None),
    authorization: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
):
    """Downloads the DOCX Career Page Fill Audit Report containing all filled values & screenshots."""
    user_prefix = await _verify_token_prefix(token, authorization, db)
    safe_name = os.path.basename(filename)
    if not re.match(r"^[a-zA-Z0-9_.-]+\.docx$", safe_name) or f"_{user_prefix}_" not in safe_name:
        raise HTTPException(status_code=403, detail="Access denied to audit document.")

    full_path = os.path.join(AUDIT_DIR, safe_name)
    if not os.path.exists(full_path):
        raise HTTPException(status_code=404, detail="Audit document not found.")

    return FileResponse(
        full_path,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename=safe_name,
    )
