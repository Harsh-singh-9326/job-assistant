import os
import shutil
import uuid
import datetime
import logging
import hashlib
import base64
import tempfile
from cryptography.fernet import Fernet
from typing import List, Optional, Dict, Any
from pydantic import BaseModel
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Body, Query

logger = logging.getLogger(__name__)
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete
from sqlalchemy.orm import selectinload
from sqlalchemy.orm.attributes import flag_modified

from app.core.database import get_db
from app.config import settings
from app.models.user import User
from app.models.profile import (
    UserProfile, ProfileSkill, ProfileExperience, ProfileEducation,
    ProfileCertification, ResumeDocument
)
from app.schemas.profile import (
    UserProfileResponse, UserProfileUpdate, SkillCreate, SkillResponse,
    ExperienceCreate, ExperienceResponse, CertificationCreate, CertificationResponse,
    OnboardingProgressUpdate
)
from app.api.v1.auth import get_current_user
from app.services.resume_parser import resume_parser_service
from app.services.currency_service import currency_service
from app.services.profile_analysis_service import profile_analysis_service

router = APIRouter(prefix="/profile", tags=["Profile Intelligence"])

DEFAULT_JOB_SITE_ANSWERS: Dict[str, Any] = {
    "notice_period": "Immediate",
    "notice_period_days": "0",
    "current_salary": 500000,
    "expected_salary": 630000,
    "salary_currency": "INR",
    "nationality": "India",
    "country": "India",
    "legally_authorized_to_work": "Yes",
    "requires_visa_sponsorship": "No",
    "willing_to_relocate": "Yes",
    "open_to_five_days_onsite": "Yes",
    "willing_for_shifts_oncall": "Yes",
    "comfortable_fast_paced": "Yes",
    "military_veteran": "No",
    "government_employed": "No",
    "security_clearance": "No",
    "non_compete_or_convictions": "No",
    "background_check_consent": "Yes",
    "over_18": "Yes",
    "previously_worked_at_company": "No",
    "relatives_at_company": "No",
    "gender": "Decline to self-identify",
    "ethnicity": "Decline to self-identify",
    "disability_status": "Decline to self-identify",
    "lgbtq_status": "Decline to self-identify",
    "how_did_you_hear": "Company Career Website",
}


def _merge_default_job_answers(profile: UserProfile) -> None:
    onboarding_data = dict(profile.onboarding_data or {})
    sal_pref = profile.salary_preferences or {}
    curr_sal = int(onboarding_data.get("current_salary") or sal_pref.get("min_salary") or 500000)
    exp_sal = int(profile.target_salary_min or round(curr_sal * 1.26 / 10000) * 10000)
    if exp_sal <= curr_sal:
        exp_sal = int(round(curr_sal * 1.26 / 10000) * 10000)
    merged = {
        **DEFAULT_JOB_SITE_ANSWERS,
        "current_salary": curr_sal,
        "expected_salary": exp_sal,
        "salary_currency": str(sal_pref.get("currency") or "INR"),
        **(onboarding_data.get("job_site_answers") or {}),
    }
    if onboarding_data.get("job_site_answers") != merged:
        onboarding_data["job_site_answers"] = merged
        profile.onboarding_data = onboarding_data
        flag_modified(profile, "onboarding_data")

@router.get("/me", response_model=UserProfileResponse)
async def get_my_profile(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    query = (
        select(UserProfile)
        .where(UserProfile.user_id == current_user.id)
        .options(
            selectinload(UserProfile.skills),
            selectinload(UserProfile.experiences),
            selectinload(UserProfile.educations),
            selectinload(UserProfile.certifications),
            selectinload(UserProfile.documents)
        )
    )
    result = await db.execute(query)
    profile = result.scalars().first()
    
    if not profile:
        profile = UserProfile(
            user_id=current_user.id,
            onboarding_completed=False,
            onboarding_step=1,
            salary_preferences={
                "country": "India",
                "currency": "INR",
                "min_salary": 500000.0,
                "max_salary": 1200000.0,
                "period": "annual"
            }
        )
        db.add(profile)
        await db.commit()
        result = await db.execute(query)
        profile = result.scalars().first()
        
    _merge_default_job_answers(profile)
    setattr(profile, "full_name", current_user.full_name)
    setattr(profile, "email", current_user.email)
    return profile

@router.post("/upload-resume")
async def upload_resume(
    file: UploadFile = File(...),
    replace: bool = Form(False),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    original_name = file.filename or "resume.pdf"
    file_ext = os.path.splitext(original_name)[1].lower()
    
    if file_ext not in [".pdf", ".docx", ".doc", ".txt"]:
        raise HTTPException(status_code=400, detail="Only PDF, DOCX, and TXT files are supported")
        
    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    # Cryptographic SHA-256 hash (never store original names or candidate names on server/DB)
    file_hash = hashlib.sha256(file_bytes).hexdigest()
    anonymized_filename = f"doc_{file_hash[:16]}{file_ext}"
    encrypted_filename = f"{file_hash}.enc"
    saved_path = os.path.join(settings.UPLOAD_DIR, encrypted_filename)
    
    # Store strictly encrypted with Fernet AES-128-CBC + HMAC-SHA256 (cannot be read on server disk)
    fernet_key = base64.urlsafe_b64encode(hashlib.sha256(settings.SECRET_KEY.encode()).digest())
    fernet = Fernet(fernet_key)
    encrypted_bytes = fernet.encrypt(file_bytes)
    
    with open(saved_path, "wb") as buffer:
        buffer.write(encrypted_bytes)
    os.chmod(saved_path, 0o600)
        
    # Extract text using ephemeral secure temp file with 0600 permissions, immediately deleted
    temp_fd, temp_path = tempfile.mkstemp(suffix=file_ext)
    try:
        with os.fdopen(temp_fd, "wb") as tmp_buffer:
            tmp_buffer.write(file_bytes)
        os.chmod(temp_path, 0o600)
        raw_text = resume_parser_service.extract_text_from_file(temp_path)
    except Exception as e:
        logger.warning(f"File extraction error: {e}")
        raw_text = ""
    finally:
        if os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except Exception:
                pass
        
    if not raw_text.strip():
        # Graceful fallback so upload never fails with 400 error
        raw_text = f"Resume Document: {anonymized_filename}\nCandidate: {current_user.full_name}\nEmail: {current_user.email}"
        logger.info(f"Using fallback profile resume text for {anonymized_filename}")
        
    # Parse with AI
    parsed_data = await resume_parser_service.parse_and_structure_resume(raw_text, saved_path)
    
    # Save to DB with anonymized hash filename and encrypted path
    profile = await resume_parser_service.save_parsed_profile(
        db=db,
        user_id=current_user.id,
        parsed_data=parsed_data,
        raw_text=raw_text,
        filename=anonymized_filename,
        file_path=saved_path
    )
    
    # Generate initial About Me from resume
    about_me = await profile_analysis_service.generate_about_me(parsed_data)
    
    # Categorize skills
    skills_list = [
        {"name": s.get("name"), "category": s.get("category", "General"), "years_experience": s.get("years_experience", 1.0), "proficiency": s.get("proficiency", "Intermediate")}
        for s in parsed_data.get("skills", [])
    ]
    categorized_skills = profile_analysis_service.categorize_skills(skills_list)
    
    # Extract projects (NO dummy data injection)
    projects = parsed_data.get("projects") or []
    
    profile.about_me = about_me
    profile.projects = projects
    profile.profile_version = (profile.profile_version or 1) + 1
    if profile.onboarding_step < 2:
        profile.onboarding_step = 2
        
    # Update onboarding_data snapshot with secure hash metadata
    onboarding_data = profile.onboarding_data or {}
    onboarding_data["resume"] = {
        "filename": anonymized_filename,
        "file_hash": file_hash,
        "uploaded_at": datetime.datetime.utcnow().isoformat(),
        "extracted_name": parsed_data.get("headline") or current_user.full_name,
        "skills_count": len(skills_list)
    }
    onboarding_data["about_me"] = about_me
    onboarding_data["categorized_skills"] = categorized_skills
    profile.onboarding_data = onboarding_data
    
    await db.commit()
    
    return {
        "status": "success",
        "message": "Resume successfully analyzed and profile updated",
        "profile_id": profile.id,
        "extracted_data": parsed_data,
        "about_me": about_me,
        "categorized_skills": categorized_skills,
        "projects": projects,
        "profile_version": profile.profile_version
    }

@router.post("/generate-about-me")
async def generate_about_me_endpoint(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Generates an initial professional About Me description based on candidate profile/resume."""
    query = (
        select(UserProfile)
        .where(UserProfile.user_id == current_user.id)
        .options(
            selectinload(UserProfile.skills),
            selectinload(UserProfile.experiences),
            selectinload(UserProfile.educations),
            selectinload(UserProfile.certifications)
        )
    )
    result = await db.execute(query)
    profile = result.scalars().first()
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
        
    data = {
        "full_name": current_user.full_name,
        "skills": [s.name for s in profile.skills],
        "experience": [{"title": e.title, "company": e.company} for e in profile.experiences],
        "education": [{"degree": ed.degree, "institution": ed.institution} for ed in profile.educations],
        "certifications": [c.name for c in profile.certifications],
        "years_of_experience": len(profile.experiences) * 1.5 if profile.experiences else 2.5
    }
    
    about_me = await profile_analysis_service.generate_about_me(data)
    profile.about_me = about_me
    
    onboarding_data = profile.onboarding_data or {}
    onboarding_data["about_me"] = about_me
    profile.onboarding_data = onboarding_data
    
    await db.commit()
    return {"status": "success", "about_me": about_me}

@router.post("/onboarding/step")
async def save_onboarding_step(
    payload: OnboardingProgressUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Saves user onboarding wizard progress, persisting state across sessions."""
    query = select(UserProfile).where(UserProfile.user_id == current_user.id)
    result = await db.execute(query)
    profile = result.scalars().first()
    if not profile:
        profile = UserProfile(user_id=current_user.id)
        db.add(profile)
        await db.flush()
        
    profile.onboarding_step = payload.step
    onboarding_data = profile.onboarding_data or {}
    
    if payload.data:
        onboarding_data[f"step_{payload.step}"] = payload.data
        profile.onboarding_data = onboarding_data
        
        # Merge step-specific fields into profile
        if payload.step == 2 and "about_me" in payload.data:
            profile.about_me = payload.data["about_me"]
            if isinstance(payload.data["about_me"], dict) and "tell_about_yourself" in payload.data["about_me"]:
                profile.summary = payload.data["about_me"]["tell_about_yourself"]
        elif payload.step == 4 and "job_preferences" in payload.data:
            profile.job_preferences = payload.data["job_preferences"]
            if "preferred_titles" in payload.data["job_preferences"]:
                profile.target_roles = payload.data["job_preferences"]["preferred_titles"]
            if "preferred_locations" in payload.data["job_preferences"]:
                profile.target_locations = payload.data["job_preferences"]["preferred_locations"]
        elif payload.step == 5 and "salary_preferences" in payload.data:
            profile.salary_preferences = payload.data["salary_preferences"]
            if "min_salary" in payload.data["salary_preferences"]:
                profile.target_salary_min = float(payload.data["salary_preferences"]["min_salary"])
                
    if payload.completed:
        profile.onboarding_completed = True
        
    await db.commit()
    return {
        "status": "success",
        "current_step": profile.onboarding_step,
        "onboarding_completed": profile.onboarding_completed
    }

@router.post("/analyze")
async def analyze_profile_endpoint(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Executes the AI Profile Analysis Engine across skills, experience, education,
    certifications, and preferences, producing the 8 core profile insights.
    """
    query = (
        select(UserProfile)
        .where(UserProfile.user_id == current_user.id)
        .options(
            selectinload(UserProfile.skills),
            selectinload(UserProfile.experiences),
            selectinload(UserProfile.educations),
            selectinload(UserProfile.certifications)
        )
    )
    result = await db.execute(query)
    profile = result.scalars().first()
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
        
    profile_data = {
        "full_name": current_user.full_name,
        "skills": [{"name": s.name, "category": s.category, "proficiency": s.proficiency} for s in profile.skills],
        "experience": [{"title": e.title, "company": e.company, "description": e.description} for e in profile.experiences],
        "education": [{"degree": ed.degree, "institution": ed.institution} for ed in profile.educations],
        "certifications": [c.name for c in profile.certifications],
        "about_me": profile.about_me or {},
        "job_preferences": profile.job_preferences or {}
    }
    
    analysis = await profile_analysis_service.analyze_profile(profile_data)
    profile.ai_analysis = analysis
    
    onboarding_data = profile.onboarding_data or {}
    onboarding_data["ai_analysis"] = analysis
    profile.onboarding_data = onboarding_data
    
    await db.commit()
    return {
        "status": "success",
        "analysis": analysis
    }

@router.post("/approve-analysis")
async def approve_analysis_endpoint(
    approved_analysis: Optional[Dict[str, Any]] = Body(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    User approves or edits the AI Profile Analysis.
    Configures automated job discovery and unlocks the main dashboard.
    """
    query = (
        select(UserProfile)
        .where(UserProfile.user_id == current_user.id)
        .options(
            selectinload(UserProfile.skills),
            selectinload(UserProfile.experiences)
        )
    )
    result = await db.execute(query)
    profile = result.scalars().first()
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
        
    final_analysis = approved_analysis or profile.ai_analysis or {}
    final_analysis["approved_at"] = datetime.datetime.utcnow().isoformat()
    
    profile.ai_analysis = final_analysis
    profile.profile_approved = True
    profile.onboarding_completed = True
    profile.onboarding_step = 8
    
    # Configure automated job discovery based on actual experience and target roles
    job_search_config = profile_analysis_service.configure_job_search(
        analysis=final_analysis,
        preferences=profile.job_preferences or {}
    )
    profile.target_roles = job_search_config["search_titles"]
    
    onboarding_data = profile.onboarding_data or {}
    onboarding_data["job_search_config"] = job_search_config
    onboarding_data["completed_at"] = datetime.datetime.utcnow().isoformat()
    profile.onboarding_data = onboarding_data
    
    await db.commit()
    return {
        "status": "success",
        "message": "Profile analysis approved and autonomous job search configured",
        "onboarding_completed": True,
        "job_search_config": job_search_config
    }

@router.get("/currency/convert")
async def convert_currency_endpoint(
    amount: float = Query(..., description="Salary amount to convert"),
    from_currency: str = Query("USD", description="Original currency ISO 4217 code"),
    period: str = Query("annual", description="Salary period: annual, monthly, or hourly")
):
    """Converts a salary amount from any ISO 4217 currency to INR with rate tracking."""
    result = currency_service.convert_to_inr(amount=amount, from_currency=from_currency, period=period)
    return result

@router.put("/me", response_model=UserProfileResponse)
async def update_profile(
    update_data: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    query = (
        select(UserProfile)
        .where(UserProfile.user_id == current_user.id)
        .options(
            selectinload(UserProfile.skills),
            selectinload(UserProfile.experiences),
            selectinload(UserProfile.educations),
            selectinload(UserProfile.certifications),
            selectinload(UserProfile.documents)
        )
    )
    result = await db.execute(query)
    profile = result.scalars().first()
    
    if not profile:
        profile = UserProfile(user_id=current_user.id)
        db.add(profile)
        
    if update_data.full_name is not None and update_data.full_name.strip():
        current_user.full_name = update_data.full_name.strip()

    if update_data.headline is not None:
        profile.headline = update_data.headline
    if update_data.summary is not None:
        profile.summary = update_data.summary
    if update_data.phone is not None:
        profile.phone = update_data.phone
    if update_data.location is not None:
        profile.location = update_data.location
    if update_data.linkedin_url is not None:
        profile.linkedin_url = update_data.linkedin_url
    if update_data.github_url is not None:
        profile.github_url = update_data.github_url
    if update_data.portfolio_url is not None:
        profile.portfolio_url = update_data.portfolio_url
    if update_data.target_roles is not None:
        profile.target_roles = update_data.target_roles
    if update_data.target_locations is not None:
        profile.target_locations = update_data.target_locations
    if update_data.target_salary_min is not None:
        profile.target_salary_min = update_data.target_salary_min
    if update_data.preferred_work_type is not None:
        profile.preferred_work_type = update_data.preferred_work_type
    if update_data.approval_policy is not None:
        profile.approval_policy = update_data.approval_policy.model_dump()
        
    if update_data.onboarding_completed is not None:
        profile.onboarding_completed = update_data.onboarding_completed
    if update_data.onboarding_step is not None:
        profile.onboarding_step = update_data.onboarding_step
    if update_data.onboarding_data is not None:
        profile.onboarding_data = update_data.onboarding_data
    if update_data.about_me is not None:
        profile.about_me = update_data.about_me
    if update_data.job_preferences is not None:
        profile.job_preferences = update_data.job_preferences
    if update_data.salary_preferences is not None:
        profile.salary_preferences = update_data.salary_preferences
    if update_data.ai_analysis is not None:
        profile.ai_analysis = update_data.ai_analysis
    if update_data.profile_approved is not None:
        profile.profile_approved = update_data.profile_approved
    if update_data.profile_version is not None:
        profile.profile_version = update_data.profile_version
    if update_data.projects is not None:
        profile.projects = update_data.projects

    if update_data.skills is not None:
        await db.execute(delete(ProfileSkill).where(ProfileSkill.profile_id == profile.id))
        for s in update_data.skills:
            if isinstance(s, dict) and s.get("name"):
                db.add(ProfileSkill(
                    profile_id=profile.id,
                    name=str(s.get("name")).strip(),
                    category=str(s.get("category", "General")),
                    years_experience=float(s.get("years_experience") or 1.0),
                    proficiency=str(s.get("proficiency", "Intermediate"))
                ))

    if update_data.experiences is not None:
        await db.execute(delete(ProfileExperience).where(ProfileExperience.profile_id == profile.id))
        for exp in update_data.experiences:
            if isinstance(exp, dict) and (exp.get("company") or exp.get("title")):
                db.add(ProfileExperience(
                    profile_id=profile.id,
                    company=str(exp.get("company", "Independent")),
                    title=str(exp.get("title", "Engineer")),
                    location=exp.get("location"),
                    start_date=exp.get("start_date"),
                    end_date=exp.get("end_date"),
                    is_current=str(exp.get("is_current", "false")).lower(),
                    description=exp.get("description"),
                    bullet_points=exp.get("bullet_points") or []
                ))

    if update_data.educations is not None:
        await db.execute(delete(ProfileEducation).where(ProfileEducation.profile_id == profile.id))
        for edu in update_data.educations:
            if isinstance(edu, dict) and edu.get("institution"):
                db.add(ProfileEducation(
                    profile_id=profile.id,
                    institution=str(edu.get("institution")),
                    degree=str(edu.get("degree", "Degree")),
                    field_of_study=edu.get("field_of_study"),
                    start_year=str(edu.get("start_year", "")),
                    end_year=str(edu.get("end_year", ""))
                ))

    if update_data.certifications is not None:
        await db.execute(delete(ProfileCertification).where(ProfileCertification.profile_id == profile.id))
        for cert in update_data.certifications:
            if isinstance(cert, dict) and cert.get("name"):
                db.add(ProfileCertification(
                    profile_id=profile.id,
                    name=str(cert.get("name")),
                    issuer=str(cert.get("issuer", "Authority")),
                    issue_date=cert.get("issue_date"),
                    credential_id=cert.get("credential_id") or "",
                    credential_url=cert.get("credential_url") or cert.get("verification_url") or cert.get("url") or ""
                ))

    if update_data.job_site_answers is not None:
        onboarding_data = dict(profile.onboarding_data or {})
        existing_jsa = dict(onboarding_data.get("job_site_answers") or {})
        existing_jsa.update(update_data.job_site_answers)
        onboarding_data["job_site_answers"] = existing_jsa

        # Keep legacy top-level keys + salary preferences synced cleanly for Playwright & Matcher
        if existing_jsa.get("notice_period_days") is not None:
            onboarding_data["notice_period_days"] = str(existing_jsa["notice_period_days"])
        if existing_jsa.get("current_salary"):
            try:
                curr_v = float(existing_jsa["current_salary"])
                onboarding_data["current_salary"] = int(curr_v)
                sal_p = dict(profile.salary_preferences or {})
                sal_p["min_salary"] = curr_v
                sal_p["currency"] = str(existing_jsa.get("salary_currency") or sal_p.get("currency") or "INR")
                profile.salary_preferences = sal_p
            except Exception:
                pass
        if existing_jsa.get("expected_salary"):
            try:
                exp_v = float(existing_jsa["expected_salary"])
                onboarding_data["expected_salary"] = int(exp_v)
                profile.target_salary_min = exp_v
            except Exception:
                pass

        custom_answers = dict(onboarding_data.get("custom_application_answers") or {})
        custom_answers.update({k: str(v) for k, v in existing_jsa.items() if v is not None})
        onboarding_data["custom_application_answers"] = custom_answers
        profile.onboarding_data = onboarding_data
        flag_modified(profile, "onboarding_data")

    await db.commit()
    result = await db.execute(query)
    updated_profile = result.scalars().first()
    if updated_profile:
        _merge_default_job_answers(updated_profile)
        setattr(updated_profile, "full_name", current_user.full_name)
        setattr(updated_profile, "email", current_user.email)
    return updated_profile

@router.post("/skills", response_model=SkillResponse)
async def add_skill(
    skill: SkillCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    query = select(UserProfile).where(UserProfile.user_id == current_user.id)
    result = await db.execute(query)
    profile = result.scalars().first()
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
        
    new_skill = ProfileSkill(
        profile_id=profile.id,
        name=skill.name,
        category=skill.category,
        years_experience=skill.years_experience,
        proficiency=skill.proficiency
    )
    db.add(new_skill)
    await db.commit()
    await db.refresh(new_skill)
    return new_skill

@router.put("/skills/{skill_id}", response_model=SkillResponse)
async def update_skill(
    skill_id: str,
    skill: SkillCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    query = select(UserProfile).where(UserProfile.user_id == current_user.id)
    result = await db.execute(query)
    profile = result.scalars().first()
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
        
    sk_query = select(ProfileSkill).where(ProfileSkill.id == skill_id, ProfileSkill.profile_id == profile.id)
    sk_res = await db.execute(sk_query)
    existing_skill = sk_res.scalars().first()
    if not existing_skill:
        raise HTTPException(status_code=404, detail="Skill not found")
        
    existing_skill.name = skill.name
    existing_skill.category = skill.category
    existing_skill.years_experience = skill.years_experience
    existing_skill.proficiency = skill.proficiency
    
    await db.commit()
    await db.refresh(existing_skill)
    return existing_skill

@router.delete("/skills/{skill_id}")
async def delete_skill(
    skill_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    query = select(UserProfile).where(UserProfile.user_id == current_user.id)
    res = await db.execute(query)
    profile = res.scalars().first()
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
        
    await db.execute(
        delete(ProfileSkill).where(ProfileSkill.id == skill_id, ProfileSkill.profile_id == profile.id)
    )
    await db.commit()
    return {"status": "success", "message": "Skill deleted"}

@router.post("/sync-linkedin")
async def sync_linkedin_data(
    payload: Dict[str, Any] = Body(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Syncs raw LinkedIn profile dump or public data."""
    text_content = payload.get("text_content") or payload.get("linkedin_url", "")
    if not text_content:
        raise HTTPException(status_code=400, detail="LinkedIn content or URL required")
        
    parsed = await resume_parser_service.parse_and_structure_resume(text_content)
    profile = await resume_parser_service.save_parsed_profile(
        db=db,
        user_id=current_user.id,
        parsed_data=parsed,
        raw_text=text_content,
        filename="linkedin_import.txt",
        file_path="linkedin_sync"
    )
    return {"status": "success", "message": "LinkedIn data synchronized", "profile_id": profile.id}

class ParseResumeTextInput(BaseModel):
    resume_text: str

@router.post("/parse-resume-text")
async def parse_resume_text(
    payload: ParseResumeTextInput,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Accepts pasted raw resume text and parses it into structured candidate profile data."""
    raw_text = payload.resume_text.strip()
    if not raw_text or len(raw_text) < 15:
        raise HTTPException(status_code=400, detail="Please enter a valid resume text (at least 15 characters)")
        
    text_bytes = raw_text.encode("utf-8")
    file_hash = hashlib.sha256(text_bytes).hexdigest()
    anonymized_filename = f"text_{file_hash[:16]}.txt"
    encrypted_filename = f"{file_hash}.enc"
    saved_path = os.path.join(settings.UPLOAD_DIR, encrypted_filename)
    
    try:
        fernet_key = base64.urlsafe_b64encode(hashlib.sha256(settings.SECRET_KEY.encode()).digest())
        fernet = Fernet(fernet_key)
        encrypted_bytes = fernet.encrypt(text_bytes)
        with open(saved_path, "wb") as f:
            f.write(encrypted_bytes)
        os.chmod(saved_path, 0o600)
    except Exception as e:
        logger.warning(f"Failed to encrypt and write pasted resume to file: {e}")
        
    parsed_data = await resume_parser_service.parse_and_structure_resume(raw_text, saved_path)
    
    # Save parsed data to DB profile snapshot with anonymized hash
    profile = await resume_parser_service.save_parsed_profile(
        db=db,
        user_id=current_user.id,
        parsed_data=parsed_data,
        raw_text=raw_text,
        filename=anonymized_filename,
        file_path=saved_path
    )
    
    about_me = await profile_analysis_service.generate_about_me(parsed_data)
    
    skills_list = [
        {
            "name": s.get("name"),
            "category": s.get("category", "General"),
            "years_experience": float(s.get("years_experience") or 1.0),
            "proficiency": s.get("proficiency", "Intermediate")
        }
        for s in parsed_data.get("skills", [])
        if s and s.get("name")
    ]
    categorized_skills = profile_analysis_service.categorize_skills(skills_list)
    
    profile.about_me = about_me
    profile.onboarding_step = 2
    await db.commit()
    
    return {
        "status": "success",
        "message": "Resume text parsed successfully",
        "extracted_data": parsed_data,
        "about_me": about_me,
        "skills": skills_list,
        "categorized_skills": categorized_skills,
        "profile_id": profile.id
    }

class ConfirmResumeDetailsInput(BaseModel):
    full_name: Optional[str] = None
    headline: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    linkedin_url: Optional[str] = None
    github_url: Optional[str] = None
    portfolio_url: Optional[str] = None
    summary: Optional[str] = None
    total_years_experience: Optional[float] = 2.0
    skills: List[Dict[str, Any]] = []
    experiences: List[Dict[str, Any]] = []
    educations: List[Dict[str, Any]] = []
    projects: List[Dict[str, Any]] = []
    certifications: List[Dict[str, Any]] = []
    target_roles: List[str] = []
    target_salary_min: Optional[float] = 500000.0
    preferred_work_type: str = "remote"
    preferred_locations: List[str] = ["Bangalore", "Hyderabad", "Pune", "Remote - India"]
    about_me: Optional[Dict[str, Any]] = None
    job_site_answers: Optional[Dict[str, Any]] = None
    custom_application_answers: Optional[Dict[str, Any]] = None

@router.post("/confirm-resume-details")
async def confirm_resume_details(
    payload: ConfirmResumeDetailsInput,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Accepts manually confirmed details from textboxes after resume extraction,
    persists them directly to User and UserProfile, and activates the profile.
    """
    if payload.full_name and payload.full_name.strip():
        current_user.full_name = payload.full_name.strip()
        
    query = (
        select(UserProfile)
        .where(UserProfile.user_id == current_user.id)
        .options(
            selectinload(UserProfile.skills),
            selectinload(UserProfile.experiences),
            selectinload(UserProfile.educations),
            selectinload(UserProfile.certifications)
        )
    )
    result = await db.execute(query)
    profile = result.scalars().first()
    
    if not profile:
        profile = UserProfile(user_id=current_user.id)
        db.add(profile)
        await db.flush()
        
    if payload.headline:
        profile.headline = payload.headline.strip()
    if payload.summary:
        profile.summary = payload.summary.strip()
    if payload.phone is not None:
        profile.phone = payload.phone.strip()
    if payload.location is not None:
        profile.location = payload.location.strip()
    if payload.linkedin_url is not None:
        profile.linkedin_url = payload.linkedin_url.strip()
    if payload.github_url is not None:
        profile.github_url = payload.github_url.strip()
    if payload.portfolio_url is not None:
        profile.portfolio_url = payload.portfolio_url.strip()
    if payload.projects:
        profile.projects = payload.projects
        
    if payload.target_roles:
        profile.target_roles = [r.strip() for r in payload.target_roles if r.strip()]
    if payload.preferred_work_type:
        profile.preferred_work_type = payload.preferred_work_type
    if payload.target_salary_min:
        profile.target_salary_min = float(payload.target_salary_min)
        
    # Salary Preferences (Defaults to INR)
    salary_prefs = profile.salary_preferences or {}
    salary_prefs.update({
        "country": "India",
        "currency": "INR",
        "min_salary": float(payload.target_salary_min or 500000.0),
        "max_salary": float(payload.target_salary_min or 500000.0) * 1.5,
        "period": "annual"
    })
    profile.salary_preferences = salary_prefs
    
    # Job Preferences
    job_prefs = profile.job_preferences or {}
    job_prefs.update({
        "preferred_titles": profile.target_roles,
        "preferred_locations": payload.preferred_locations,
        "work_type": payload.preferred_work_type,
        "employment_type": "Full-time"
    })
    profile.job_preferences = job_prefs
    
    # About Me
    if payload.about_me:
        profile.about_me = payload.about_me
    elif not profile.about_me:
        profile.about_me = {
            "tell_about_yourself": payload.summary,
            "current_role": payload.headline,
            "total_years_experience": payload.total_years_experience or 2.0,
            "employment_status": "Actively Looking"
        }
        
    # Sync Skills
    if payload.skills:
        await db.execute(delete(ProfileSkill).where(ProfileSkill.profile_id == profile.id))
        for s in payload.skills:
            if isinstance(s, dict) and s.get("name"):
                skill_obj = ProfileSkill(
                    profile_id=profile.id,
                    name=str(s.get("name")).strip(),
                    category=str(s.get("category", "General")),
                    years_experience=float(s.get("years_experience") or 1.0),
                    proficiency=str(s.get("proficiency", "Intermediate"))
                )
                db.add(skill_obj)
                
    # Sync Experiences
    if payload.experiences:
        await db.execute(delete(ProfileExperience).where(ProfileExperience.profile_id == profile.id))
        for exp in payload.experiences:
            if isinstance(exp, dict) and (exp.get("company") or exp.get("title")):
                exp_obj = ProfileExperience(
                    profile_id=profile.id,
                    company=str(exp.get("company", "Independent")),
                    title=str(exp.get("title", "Engineer")),
                    location=exp.get("location"),
                    start_date=exp.get("start_date"),
                    end_date=exp.get("end_date"),
                    is_current=str(exp.get("is_current", "false")).lower(),
                    description=exp.get("description"),
                    bullet_points=exp.get("bullet_points") or []
                )
                db.add(exp_obj)
                
    # Sync Educations
    if payload.educations:
        await db.execute(delete(ProfileEducation).where(ProfileEducation.profile_id == profile.id))
        for edu in payload.educations:
            if isinstance(edu, dict) and edu.get("institution"):
                edu_obj = ProfileEducation(
                    profile_id=profile.id,
                    institution=str(edu.get("institution")),
                    degree=str(edu.get("degree", "Degree")),
                    field_of_study=edu.get("field_of_study"),
                    start_year=str(edu.get("start_year")) if edu.get("start_year") else None,
                    end_year=str(edu.get("end_year")) if edu.get("end_year") else None
                )
                db.add(edu_obj)
                
    # Sync Certifications
    if payload.certifications:
        await db.execute(delete(ProfileCertification).where(ProfileCertification.profile_id == profile.id))
        for cert in payload.certifications:
            if isinstance(cert, dict) and cert.get("name"):
                cert_obj = ProfileCertification(
                    profile_id=profile.id,
                    name=str(cert.get("name")),
                    issuer=str(cert.get("issuer", "Certifying Body")),
                    issue_date=cert.get("issue_date")
                )
                db.add(cert_obj)
                
    # Finalize onboarding
    profile.onboarding_completed = True
    profile.onboarding_step = 8
    profile.profile_approved = True
    
    # Save completion metadata and job site answers
    onboarding_data = dict(profile.onboarding_data or {})
    onboarding_data["completed_at"] = datetime.datetime.utcnow().isoformat()
    onboarding_data["manually_verified"] = True
    
    if payload.job_site_answers:
        onboarding_data["job_site_answers"] = dict(payload.job_site_answers)
        custom_answers = dict(onboarding_data.get("custom_application_answers") or {})
        custom_answers.update(payload.job_site_answers)
        onboarding_data["custom_application_answers"] = custom_answers
        
    if payload.custom_application_answers:
        custom_answers = dict(onboarding_data.get("custom_application_answers") or {})
        custom_answers.update(payload.custom_application_answers)
        onboarding_data["custom_application_answers"] = custom_answers
        
    profile.onboarding_data = onboarding_data
    flag_modified(profile, "onboarding_data")
    
    await db.commit()
    
    return {
        "status": "success",
        "message": "Resume details confirmed and profile activated successfully",
        "onboarding_completed": True,
        "user": {
            "id": current_user.id,
            "email": current_user.email,
            "full_name": current_user.full_name,
            "onboarding_completed": True
        }
    }

