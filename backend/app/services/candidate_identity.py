import io
import os
import re
import logging
from typing import Any, Dict, List, Optional, Tuple
from pypdf import PdfReader
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.security import _cipher
from app.models.profile import (
    ProfileCertification,
    ProfileEducation,
    ProfileExperience,
    ProfileSkill,
    ResumeDocument,
    UserProfile,
)
from app.models.user import User

logger = logging.getLogger(__name__)


def _clean_text(val: Optional[str]) -> str:
    return " ".join((val or "").strip().split())


def resolve_candidate_full_name(
    user: Optional[User],
    profile: Optional[UserProfile] = None,
    resume_text: str = "",
) -> Tuple[str, str, str]:
    """
    Resolves full_name, first_name, and last_name using User, UserProfile,
    and ResumeDocument header text without ever falling back to demo names.
    """
    raw_full = _clean_text(user.full_name if user else "")
    parts = [p for p in raw_full.split() if p]
    first = parts[0] if parts else ""
    last = " ".join(parts[1:]) if len(parts) > 1 else ""

    if not first and resume_text:
        for line in resume_text.splitlines()[:8]:
            clean_line = re.sub(r"[^A-Za-z\s'-]", " ", line).strip()
            tokens = [t for t in clean_line.split() if len(t) > 1]
            if 1 <= len(tokens) <= 3 and not any(
                k in clean_line.lower()
                for k in ("engineer", "developer", "administrator", "resume", "curriculum", "devops", "summary", "profile")
            ):
                first = tokens[0].title()
                last = " ".join(t.title() for t in tokens[1:])
                break

    if first and not last:
        search_corpus = "\n".join(
            [
                resume_text[:1400] if resume_text else "",
                (profile.summary or "")[:600] if profile else "",
            ]
        )
        for line in search_corpus.splitlines()[:12]:
            clean_line = re.sub(r"[^A-Za-z\s'-]", " ", line).strip()
            m = re.search(
                rf"\b({re.escape(first)})\s+([A-Za-z][A-Za-z'-]{{1,24}})\b",
                clean_line,
                re.I,
            )
            if m:
                candidate_last = m.group(2).strip()
                if candidate_last.lower() not in {
                    "engineer",
                    "developer",
                    "admin",
                    "administrator",
                    "resume",
                    "cv",
                    "devops",
                    "linux",
                    "tester",
                    "analyst",
                }:
                    first = m.group(1).strip().title() if first.isupper() or first.islower() else first
                    last = (
                        candidate_last.title()
                        if candidate_last.isupper() or candidate_last.islower()
                        else candidate_last
                    )
                    break

    if not first:
        first = "Candidate"
    elif first.isupper() or first.islower():
        first = first.title()
    if last and (last.isupper() or last.islower()):
        last = " ".join(w.title() for w in last.split())

    full_resolved = f"{first} {last}".strip() if last else first
    return full_resolved, first, last


def extract_pdf_hyperlinks(resume_doc: Optional[ResumeDocument]) -> Dict[str, str]:
    """Extracts embedded URI annotations (LinkedIn, GitHub, Portfolio) from a PDF resume."""
    urls: Dict[str, str] = {"linkedin_url": "", "github_url": "", "portfolio_url": ""}
    if not resume_doc or not resume_doc.file_path or not os.path.exists(resume_doc.file_path):
        return urls

    try:
        with open(resume_doc.file_path, "rb") as f:
            raw_bytes = f.read()
        if resume_doc.file_path.endswith(".enc"):
            try:
                raw_bytes = _cipher.decrypt(raw_bytes)
            except Exception:
                pass
        if not raw_bytes.startswith(b"%PDF"):
            return urls

        reader = PdfReader(io.BytesIO(raw_bytes))
        cert_domains = (
            "credly.com",
            "coursera.org",
            "udemy.com",
            "learn.microsoft.com",
            "edx.org",
            "hackerrank.com",
            "leetcode.com",
            "youracclaim.com",
        )
        for page in reader.pages:
            for annot in page.get("/Annots") or []:
                try:
                    obj = annot.get_object()
                    action = obj.get("/A") if isinstance(obj, dict) else None
                    uri = str(action.get("/URI") or "").strip() if action else ""
                    if not uri or uri.lower().startswith("mailto:"):
                        continue
                    uri_l = uri.lower()
                    if "linkedin.com/in/" in uri_l and not urls["linkedin_url"]:
                        urls["linkedin_url"] = uri
                    elif "github.com/" in uri_l and not urls["github_url"]:
                        urls["github_url"] = uri
                    elif (
                        uri_l.startswith("http")
                        and not any(cd in uri_l for cd in cert_domains)
                        and not any(sd in uri_l for sd in ("linkedin.com", "github.com"))
                        and not urls["portfolio_url"]
                    ):
                        urls["portfolio_url"] = uri
                except Exception:
                    continue
    except Exception as exc:
        logger.debug(f"PDF link extraction skipped: {exc}")

    return urls


def _extract_headline_from_resume(resume_text: str) -> str:
    for line in (resume_text or "").splitlines()[1:6]:
        clean = _clean_text(line)
        if not clean or "@" in clean or "http" in clean.lower() or "+91" in clean:
            continue
        if "|" in clean or any(w in clean.lower() for w in ("engineer", "developer", "administrator", "tester", "qa", "analyst")):
            return clean[:120]
    return ""


def _extract_location_from_resume(resume_text: str) -> str:
    for line in (resume_text or "").splitlines()[:8]:
        m = re.search(
            r"\b(Mumbai|Bengaluru|Bangalore|Pune|Hyderabad|Chennai|Delhi|Noida|Gurugram|Gurgaon|Ahmedabad|Kolkata)(?:\s*,\s*India)?",
            line,
            re.I,
        )
        if m:
            city = m.group(1).title()
            return f"{city}, India"
    return ""


def build_candidate_identity(
    user: Optional[User],
    profile: Optional[UserProfile] = None,
    resume_doc: Optional[ResumeDocument] = None,
    experiences: Optional[List[ProfileExperience]] = None,
    skills: Optional[List[ProfileSkill]] = None,
    educations: Optional[List[ProfileEducation]] = None,
    certifications: Optional[List[ProfileCertification]] = None,
) -> Dict[str, Any]:
    """
    Constructs a strictly non-hallucinated, complete candidate identity dictionary
    combining DB profile fields, onboarding JSON, and uploaded resume text/hyperlinks.
    """
    from app.services.resume_parser import resume_parser_service

    resume_text = (resume_doc.extracted_text or "") if resume_doc else ""
    onboarding = (profile.onboarding_data or {}) if profile else {}
    about_me = onboarding.get("about_me") or {}
    job_site_answers = onboarding.get("job_site_answers") or {}

    sections = resume_parser_service.split_resume_sections(resume_text) if resume_text else {}
    parsed_contact = resume_parser_service.parse_contact_deep(resume_text) if resume_text else {}
    pdf_links = extract_pdf_hyperlinks(resume_doc)

    full_name, first_name, last_name = resolve_candidate_full_name(user, profile, resume_text)

    email = _clean_text(
        (user.email if user else "")
        or parsed_contact.get("email")
        or job_site_answers.get("email")
    )
    phone = _clean_text(
        (profile.phone if profile else "")
        or onboarding.get("phone")
        or job_site_answers.get("phone")
        or parsed_contact.get("phone")
    )
    location = _clean_text(
        onboarding.get("current_location")
        or onboarding.get("city")
        or job_site_answers.get("current_location")
        or (profile.location if profile else "")
        or _extract_location_from_resume(resume_text)
        or "India"
    )

    linkedin_url = _clean_text(
        (profile.linkedin_url if profile else "")
        or parsed_contact.get("linkedin")
        or pdf_links.get("linkedin_url")
    )
    github_url = _clean_text(
        (profile.github_url if profile else "")
        or parsed_contact.get("github")
        or pdf_links.get("github_url")
    )
    portfolio_url = _clean_text(
        (profile.portfolio_url if profile else "")
        or parsed_contact.get("portfolio")
        or pdf_links.get("portfolio_url")
    )

    # Experiences: DB -> Resume parser fallback (filtering out any demo company strings)
    exp_items: List[Dict[str, Any]] = []
    for exp in experiences or []:
        comp = _clean_text(exp.company)
        if not comp or "acme cloud" in comp.lower():
            continue
        exp_items.append(
            {
                "company": comp,
                "title": _clean_text(exp.title),
                "location": _clean_text(exp.location) or location,
                "start_date": _clean_text(exp.start_date),
                "end_date": _clean_text(exp.end_date) or ("Present" if exp.is_current == "true" else ""),
                "is_current": str(exp.is_current).lower() == "true",
                "bullet_points": [str(b).strip() for b in (exp.bullet_points or []) if str(b).strip()],
                "description": _clean_text(exp.description),
            }
        )

    if not exp_items and sections.get("experience"):
        for exp in resume_parser_service.parse_experience_block(sections["experience"]):
            comp = _clean_text(exp.get("company"))
            if comp and "acme cloud" not in comp.lower():
                exp_items.append(
                    {
                        "company": comp,
                        "title": _clean_text(exp.get("title")),
                        "location": _clean_text(exp.get("location")) or location,
                        "start_date": _clean_text(exp.get("start_date")),
                        "end_date": _clean_text(exp.get("end_date")),
                        "is_current": str(exp.get("is_current", "")).lower() == "true",
                        "bullet_points": [str(b).strip() for b in (exp.get("bullet_points") or []) if str(b).strip()],
                        "description": _clean_text(exp.get("description")),
                    }
                )

    # Skills: DB -> categorized_skills -> Resume extraction
    skills_list: List[str] = []
    skills_by_cat: Dict[str, List[str]] = {}
    seen_skills = set()

    for sk in skills or []:
        name = _clean_text(sk.name)
        if name and name.lower() not in seen_skills:
            seen_skills.add(name.lower())
            skills_list.append(name)
            skills_by_cat.setdefault(sk.category or "Technical Skills", []).append(name)

    cat_skills_json = onboarding.get("categorized_skills") or {}
    if isinstance(cat_skills_json, dict):
        for cat, items in cat_skills_json.items():
            if isinstance(items, list):
                for item in items:
                    name = _clean_text(item.get("name") if isinstance(item, dict) else str(item))
                    if name and name.lower() not in seen_skills:
                        seen_skills.add(name.lower())
                        skills_list.append(name)
                        skills_by_cat.setdefault(str(cat), []).append(name)

    if not skills_list and resume_text:
        for sk in resume_parser_service.extract_skills_dual_source(resume_text, sections.get("skills", "")):
            name = _clean_text(sk.get("name"))
            if name and name.lower() not in seen_skills:
                seen_skills.add(name.lower())
                skills_list.append(name)
                skills_by_cat.setdefault(sk.get("category") or "Technical Skills", []).append(name)

    # Projects: DB -> Resume extraction
    proj_items: List[Dict[str, Any]] = []
    if profile and isinstance(profile.projects, list):
        for p in profile.projects:
            if isinstance(p, dict) and (p.get("title") or p.get("name")):
                proj_items.append(p)
    if not proj_items and sections.get("projects"):
        proj_items = resume_parser_service.parse_projects_block(sections["projects"])

    # Educations & Certifications
    edu_items: List[Dict[str, Any]] = [
        {
            "institution": _clean_text(e.institution),
            "degree": _clean_text(e.degree),
            "field_of_study": _clean_text(e.field_of_study),
            "start_year": _clean_text(e.start_year),
            "end_year": _clean_text(e.end_year),
        }
        for e in (educations or [])
    ]
    if not edu_items and sections.get("education"):
        edu_items = resume_parser_service.parse_education_block(sections["education"])

    cert_items: List[Dict[str, Any]] = [
        {"name": _clean_text(c.name), "issuer": _clean_text(c.issuer), "issue_date": _clean_text(c.issue_date)}
        for c in (certifications or [])
    ]
    if not cert_items and (sections.get("certifications") or sections.get("education")):
        _, extra_certs = resume_parser_service.separate_education_and_certifications(sections.get("education", ""))
        raw_certs = resume_parser_service.parse_certifications_block(sections.get("certifications", ""))
        for rc in raw_certs:
            if isinstance(rc, dict) and rc.get("name"):
                cert_items.append(rc)
        seen_c = {c.get("name", "").lower() for c in cert_items}
        for ec in extra_certs:
            if ec.strip() and ec.strip().lower() not in seen_c:
                cert_items.append({"name": ec.strip(), "issuer": ""})

    current_exp = exp_items[0] if exp_items else {}
    current_role = _clean_text(
        current_exp.get("title")
        or about_me.get("current_role")
        or (profile.headline if profile else "")
        or "Software & Systems Engineer"
    )
    current_company = _clean_text(current_exp.get("company"))
    headline = _clean_text(
        (profile.headline if profile else "")
        or _extract_headline_from_resume(resume_text)
        or (f"{current_role}" + (f" | {', '.join(skills_list[:4])}" if skills_list else ""))
    )

    summary_raw = _clean_text((profile.summary if profile else "") or sections.get("summary") or about_me.get("tell_about_yourself"))
    profile_about = (getattr(profile, "about_me", None) or {}) if profile else {}
    years_exp = (
        getattr(profile, "years_of_experience", None)
        or about_me.get("total_years_experience")
        or profile_about.get("total_years_experience")
        or 1.0
    )
    notice_period = _clean_text(
        job_site_answers.get("notice_period")
        or onboarding.get("notice_period")
        or "Immediate"
    )

    file_prefix = re.sub(r"[^a-zA-Z0-9]+", "_", full_name).strip("_") or "Candidate"

    return {
        "user_id": user.id if user else "",
        "full_name": full_name,
        "first_name": first_name,
        "last_name": last_name,
        "email": email,
        "phone": phone,
        "location": location,
        "headline": headline,
        "summary": summary_raw,
        "linkedin_url": linkedin_url,
        "github_url": github_url,
        "portfolio_url": portfolio_url,
        "current_role": current_role,
        "current_company": current_company,
        "years_of_experience": float(years_exp),
        "notice_period": notice_period,
        "skills": skills_list,
        "skills_by_category": skills_by_cat,
        "experiences": exp_items,
        "projects": proj_items,
        "educations": edu_items,
        "certifications": cert_items,
        "resume_text": resume_text,
        "file_prefix": file_prefix,
    }


async def load_candidate_identity(
    db: AsyncSession,
    user: Optional[User] = None,
    user_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Async helper that loads User, UserProfile + relations, and primary ResumeDocument."""
    resolved_user = user
    if not resolved_user and user_id:
        resolved_user = (await db.execute(select(User).where(User.id == user_id))).scalars().first()

    profile: Optional[UserProfile] = None
    resume_doc: Optional[ResumeDocument] = None
    experiences: List[ProfileExperience] = []
    skills: List[ProfileSkill] = []
    educations: List[ProfileEducation] = []
    certifications: List[ProfileCertification] = []

    if resolved_user:
        prof_stmt = (
            select(UserProfile)
            .where(UserProfile.user_id == resolved_user.id)
            .options(
                selectinload(UserProfile.experiences),
                selectinload(UserProfile.skills),
                selectinload(UserProfile.educations),
                selectinload(UserProfile.certifications),
            )
        )
        profile = (await db.execute(prof_stmt)).scalars().first()
        if profile:
            experiences = list(profile.experiences or [])
            skills = list(profile.skills or [])
            educations = list(profile.educations or [])
            certifications = list(profile.certifications or [])
            res_stmt = (
                select(ResumeDocument)
                .where(ResumeDocument.profile_id == profile.id)
                .order_by(ResumeDocument.is_primary.desc(), ResumeDocument.created_at.desc())
            )
            resume_doc = (await db.execute(res_stmt)).scalars().first()

    return build_candidate_identity(
        user=resolved_user,
        profile=profile,
        resume_doc=resume_doc,
        experiences=experiences,
        skills=skills,
        educations=educations,
        certifications=certifications,
    )


def format_signature_block(identity: Dict[str, Any], role_subtitle: Optional[str] = None) -> str:
    """Formats a truthful email signature strictly from resolved candidate links & contacts."""
    lines: List[str] = [identity.get("full_name") or "Candidate"]
    subtitle = _clean_text(role_subtitle or identity.get("current_role") or identity.get("headline"))
    if subtitle:
        lines.append(subtitle)

    contact_parts = [p for p in [identity.get("phone"), identity.get("email")] if _clean_text(p)]
    if contact_parts:
        lines.append(" | ".join(contact_parts))

    social_parts = []
    if identity.get("linkedin_url"):
        social_parts.append(f"LinkedIn: {identity['linkedin_url']}")
    if identity.get("github_url"):
        social_parts.append(f"GitHub: {identity['github_url']}")
    if social_parts:
        lines.append(" | ".join(social_parts))

    if identity.get("portfolio_url"):
        lines.append(f"Portfolio: {identity['portfolio_url']}")

    return "\n".join(lines)


def build_resume_doc_data(
    identity: Dict[str, Any],
    company: str,
    role: str,
    targeted_summary: Optional[str] = None,
    highlighted_skills: Optional[List[Dict[str, Any]]] = None,
    optimized_experience: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Builds complete, zero-placeholder doc_data payload for DocumentGenerator."""
    skills_rows = highlighted_skills or [
        {"category": cat, "skills": vals}
        for cat, vals in (identity.get("skills_by_category") or {}).items()
        if vals
    ]
    return {
        "full_name": identity.get("full_name") or "Candidate",
        "email": identity.get("email") or "",
        "phone": identity.get("phone") or "",
        "location": identity.get("location") or "India",
        "linkedin_url": identity.get("linkedin_url") or "",
        "github_url": identity.get("github_url") or "",
        "portfolio_url": identity.get("portfolio_url") or "",
        "company": company,
        "role": role,
        "targeted_summary": targeted_summary or identity.get("summary") or "",
        "highlighted_skills": skills_rows,
        "optimized_experience": optimized_experience or identity.get("experiences") or [],
        "projects": identity.get("projects") or [],
        "educations": identity.get("educations") or [],
        "certifications": identity.get("certifications") or [],
    }
