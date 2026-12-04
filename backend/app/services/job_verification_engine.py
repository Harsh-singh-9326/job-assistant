import os
import re
import json
import logging
import asyncio
from datetime import datetime, timezone
from typing import Dict, Any, Optional, List, Tuple
import httpx
import dns.resolver
from sqlalchemy import select, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.models.verification import (
    VerificationStatus,
    DiscoveredOpportunity,
    CompanyEntity,
    JobVerificationRecord,
    VerificationHistory
)
from app.services.ats_service import ats_service

logger = logging.getLogger("job_verification_engine")

FORBIDDEN_COMPANIES = {
    "we are hiring", "we're hiring", "we’re hiring", "hiring", "hiring alert",
    "urgent requirement", "immediate joiners", "bangalore", "mumbai", "pune",
    "delhi", "hyderabad", "india", "remote", "hybrid", "devops", "cloud",
    "engineer", "tech employer", "company", "full-time", "contract", "permanent",
    "experienced", "freshers", "interview", "location", "job opportunity",
    "looking for", "exp 3-5 yrs", "exp 0-2 yrs", "face-to-face"
}

ALLOWED_ROLE_KEYWORDS = [
    "engineer", "developer", "programmer", "architect", "analyst", "scientist",
    "designer", "manager", "specialist", "consultant", "coordinator", "associate",
    "frontend", "backend", "full stack", "full-stack", "fullstack", "software",
    "data", "ml", "ai", "mobile", "android", "ios", "qa", "test", "security",
    "product", "ux", "ui", "marketing", "sales", "finance", "operations",
    "support", "cloud", "devops", "sre", "platform", "linux", "infrastructure"
]

CANDIDATE_SKILLS = {
    "python", "javascript", "typescript", "react", "next.js", "node.js", "express",
    "mongodb", "sql", "postgresql", "mysql", "redis", "java", "go", "c++",
    "fastapi", "django", "rest", "api", "git", "docker", "kubernetes", "aws",
    "azure", "gcp", "linux", "bash", "ci/cd", "figma", "excel", "tableau",
    "power bi", "machine learning", "pandas", "tensorflow", "seo", "analytics",
    "agile", "scrum", "html", "css", "tailwind", "flutter", "android", "ios"
}


class JobVerificationEngine:
    """The central 5-stage Job Existence Verification Engine.
    Establishes real opportunity existence, verifies open application status,
    validates working destination URLs, checks email domain MX records,
    and calculates candidate profile compatibility (0-2 years Cloud/DevOps).
    """

    def __init__(self):
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9"
        }

    # -------------------------------------------------------------
    # Check 1: Does the original source exist?
    # -------------------------------------------------------------
    async def check_1_source_exists(self, source_url: Optional[str], raw_content: Optional[str]) -> Dict[str, Any]:
        """Verify accessibility, presence of content, and check for deletion or login walls."""
        if not source_url and not raw_content:
            return {
                "passed": False,
                "status": VerificationStatus.FALSE_OR_SUSPICIOUS,
                "confidence": 0.0,
                "reason": "Neither source URL nor post content was provided."
            }

        if not source_url or not source_url.startswith("http"):
            # Raw text source (e.g. from Telegram paste)
            if raw_content and len(raw_content.strip()) >= 50:
                return {
                    "passed": True,
                    "status": VerificationStatus.UNVERIFIED,
                    "confidence": 0.5,
                    "reason": "Direct text content provided, source URL not specified."
                }
            return {
                "passed": False,
                "status": VerificationStatus.FALSE_OR_SUSPICIOUS,
                "confidence": 0.0,
                "reason": "Source content too brief or invalid."
            }

        try:
            async with httpx.AsyncClient(headers=self.headers, timeout=10.0, follow_redirects=True) as client:
                resp = await client.get(source_url)
                if resp.status_code in [404, 410]:
                    return {
                        "passed": False,
                        "status": VerificationStatus.VERIFIED_EXPIRED,
                        "confidence": 0.9,
                        "reason": f"Source page returned HTTP {resp.status_code} (deleted or expired)."
                    }
                if resp.status_code in [401, 403, 999]: # 999 is LinkedIn's authwall code
                    return {
                        "passed": True,
                        "status": VerificationStatus.ACCESS_RESTRICTED,
                        "confidence": 0.6,
                        "reason": f"Source page requires authentication or access restricted (HTTP {resp.status_code})."
                    }
                if resp.status_code == 200:
                    text_lower = resp.text.lower()
                    if "this post is no longer available" in text_lower or "post deleted" in text_lower:
                        return {
                            "passed": False,
                            "status": VerificationStatus.VERIFIED_EXPIRED,
                            "confidence": 0.9,
                            "reason": "Source post explicitly removed or deleted."
                        }
                    return {
                        "passed": True,
                        "status": VerificationStatus.UNVERIFIED,
                        "confidence": 0.8,
                        "reason": "Source page is active and accessible."
                    }

                return {
                    "passed": resp.status_code < 400,
                    "status": VerificationStatus.UNVERIFIED if resp.status_code < 400 else VerificationStatus.ACCESS_RESTRICTED,
                    "confidence": 0.5,
                    "reason": f"Source page returned HTTP {resp.status_code}."
                }
        except Exception as e:
            logger.debug(f"Source URL fetch note: {e}")
            return {
                "passed": True,
                "status": VerificationStatus.ACCESS_RESTRICTED,
                "confidence": 0.4,
                "reason": f"Source URL inaccessible: {e}"
            }

    # -------------------------------------------------------------
    # Check 2: Does the company exist & resolve domain?
    # -------------------------------------------------------------
    async def check_2_company_exists(self, company_name: str, domain: Optional[str] = None) -> Dict[str, Any]:
        """Validate company identity, filter out headlines, and verify domain resolution."""
        clean_company = company_name.strip()
        lower_comp = clean_company.lower()

        # Reject headline announcements
        if lower_comp in FORBIDDEN_COMPANIES or any(h in lower_comp for h in ["we are hiring", "we're hiring", "hiring now", "job opportunity"]):
            return {
                "passed": False,
                "status": VerificationStatus.FALSE_OR_SUSPICIOUS,
                "confidence": 0.0,
                "company_name": clean_company,
                "domain": None,
                "reason": f"'{clean_company}' is a headline phrase, not a valid company name."
            }

        # Resolve or verify domain
        resolved_domain = domain
        if not resolved_domain or any(x in resolved_domain for x in ["example.", "techemployer.", "test."]):
            # Try to infer domain from company name
            clean_slug = re.sub(r'[^a-zA-Z0-9]+', '', lower_comp)
            resolved_domain = f"{clean_slug}.com"

        # DNS Check
        dns_valid = False
        try:
            # Check A or MX record
            def _resolve_dns():
                try:
                    dns.resolver.resolve(resolved_domain, 'A')
                    return True
                except Exception:
                    try:
                        dns.resolver.resolve(resolved_domain, 'MX')
                        return True
                    except Exception:
                        return False

            dns_valid = await asyncio.to_thread(_resolve_dns)
        except Exception:
            dns_valid = False

        if not dns_valid:
            return {
                "passed": True, # Keep company but lower confidence
                "status": VerificationStatus.UNVERIFIED,
                "confidence": 0.5,
                "company_name": clean_company,
                "domain": resolved_domain,
                "reason": f"Company '{clean_company}' identified; domain '{resolved_domain}' not fully verified via DNS."
            }

        return {
            "passed": True,
            "status": VerificationStatus.UNVERIFIED,
            "confidence": 0.9,
            "company_name": clean_company,
            "domain": resolved_domain,
            "reason": f"Company '{clean_company}' verified with active domain '{resolved_domain}'."
        }

    # -------------------------------------------------------------
    # Check 3: Does the job exist on official careers page / ATS?
    # -------------------------------------------------------------
    async def check_3_official_listing_exists(self, company_name: str, job_title: str, app_url: Optional[str] = None) -> Dict[str, Any]:
        """Search official careers pages and supported ATS sources."""
        # If application URL is an official ATS link (Greenhouse, Lever, Ashby, Workday)
        if app_url:
            ats_provider = ats_service.detect_ats_provider(app_url)
            if ats_provider != "generic":
                return {
                    "passed": True,
                    "ats_provider": ats_provider,
                    "confidence": 0.95,
                    "official_url": app_url,
                    "reason": f"Application URL directly hosted on recognized ATS ({ats_provider})."
                }

        # Search ATS engines
        found_job = await ats_service.find_replacement_link(company_name, job_title)
        if found_job:
            return {
                "passed": True,
                "ats_provider": found_job.get("source", "official_careers"),
                "confidence": 0.9,
                "official_url": found_job["url"],
                "reason": f"Matched official active listing via {found_job.get('source')}."
            }

        return {
            "passed": False,
            "ats_provider": "none",
            "confidence": 0.4,
            "official_url": None,
            "reason": "No matching official ATS listing found; recruiter post may be direct hire."
        }

    # -------------------------------------------------------------
    # Check 4: Does the application link work?
    # -------------------------------------------------------------
    async def check_4_application_link_works(self, app_url: Optional[str]) -> Dict[str, Any]:
        """Deep validation of application destination URL."""
        if not app_url or not app_url.startswith("http"):
            return {
                "passed": False,
                "status": VerificationStatus.LINK_BROKEN,
                "confidence": 0.0,
                "reason": "No valid application URL specified."
            }

        res = await ats_service.verify_application_url(app_url)
        if res["is_closed"]:
            return {
                "passed": False,
                "status": VerificationStatus.VERIFIED_CLOSED,
                "confidence": 0.95,
                "reason": res.get("error", "Job closed on destination portal.")
            }
        if not res["is_valid"]:
            return {
                "passed": False,
                "status": VerificationStatus.LINK_BROKEN,
                "confidence": 0.8,
                "reason": res.get("error", "Destination URL is broken or inaccessible.")
            }
        return {
            "passed": True,
            "status": VerificationStatus.VERIFIED_ACTIVE,
            "confidence": 0.95,
            "final_url": res["final_url"],
            "ats_provider": res["ats_provider"],
            "has_apply_form": res["has_apply_form"],
            "reason": f"Destination URL active (HTTP {res['status_code']}) with application capability."
        }

    # -------------------------------------------------------------
    # Check 5: Is the position accepting applications? (Email MX check)
    # -------------------------------------------------------------
    async def check_5_accepting_applications(self, email: Optional[str], has_apply_form: bool, is_closed: bool) -> Dict[str, Any]:
        """Confirm application destination is open, and if email provided, verify DNS MX."""
        if is_closed:
            return {
                "passed": False,
                "status": VerificationStatus.VERIFIED_CLOSED,
                "reason": "Position confirmed closed."
            }

        mx_valid = False
        mx_reason = ""
        if email:
            clean_email = email.strip()
            # Verify MX
            try:
                domain = clean_email.split('@')[-1].strip().lower()
                def _resolve_mx():
                    try:
                        answers = dns.resolver.resolve(domain, 'MX')
                        exchanges = [str(r.exchange).rstrip('.') for r in answers]
                        if not exchanges or exchanges == ['.']:
                            return False, "Null MX (domain explicitly rejects mail)"
                        return True, f"Valid MX server: {exchanges[0]}"
                    except Exception as e:
                        return False, f"MX lookup failed: {e}"

                mx_valid, mx_reason = await asyncio.to_thread(_resolve_mx)
            except Exception as e:
                mx_valid = False
                mx_reason = str(e)

        if email and not mx_valid:
            return {
                "passed": has_apply_form, # If it has web form, can still apply via portal
                "status": VerificationStatus.VERIFIED_ACTIVE if has_apply_form else VerificationStatus.FALSE_OR_SUSPICIOUS,
                "email_verified": False,
                "reason": f"Recruiter email '{email}' has no valid MX records ({mx_reason})."
            }

        return {
            "passed": True,
            "status": VerificationStatus.VERIFIED_ACTIVE,
            "email_verified": mx_valid,
            "reason": "Position is open and application channels are confirmed active."
        }

    # -------------------------------------------------------------
    # Candidate Matching & 5-Factor Scoring (0–2 years profile)
    # -------------------------------------------------------------
    def evaluate_candidate_fit(self, job_title: str, job_desc: str, exp_min: float, exp_max: float, location: str) -> Dict[str, Any]:
        """5-Factor scoring tailored to Alex Sharma (0–2 years Cloud / DevOps / Linux).
        Weights:
        - Job title relevance: 25%
        - Technical skills match: 30%
        - Experience compatibility: 20%
        - Location and remote eligibility: 15%
        - Job quality and recency: 10%
        """
        title_lower = job_title.lower()
        desc_lower = (job_desc or "").lower()
        loc_lower = (location or "").lower()

        # 1. Title Score (25%)
        title_score = 0
        if any(r in title_lower for r in ["devops", "cloud engineer", "site reliability", "sre", "linux administrator", "platform engineer"]):
            title_score = 100
        elif any(r in title_lower for r in ["cloud support", "infrastructure", "systems engineer", "aws engineer"]):
            title_score = 80
        elif any(r in title_lower for r in ["junior", "associate", "trainee", "graduate"]):
            title_score = 70
        else:
            title_score = 40

        # 2. Technical Skills Match (30%)
        matched_skills = [s for s in CANDIDATE_SKILLS if s in desc_lower or s in title_lower]
        skills_ratio = min(1.0, len(matched_skills) / 5.0)
        skills_score = int(skills_ratio * 100)

        # 3. Experience Compatibility (20%)
        # Target: 0–2 years. Reject if exp_min > 2.
        exp_score = 100
        exp_compatible = True
        exp_reason = "Compatible with 0-2 years target."

        if exp_min > 2.0:
            exp_score = 20
            exp_compatible = False
            exp_reason = f"Requires {exp_min}–{exp_max} years experience; candidate target is 0–2 years."
        elif exp_min == 0 and exp_max <= 2:
            exp_score = 100
        elif exp_min <= 2:
            exp_score = 90

        # 4. Location Eligibility (15%)
        # India or Worldwide Remote open to India
        loc_score = 50
        loc_eligible = True
        if any(city in loc_lower for city in ["india", "bengaluru", "bangalore", "mumbai", "pune", "hyderabad", "delhi", "noida", "gurugram", "chennai"]):
            loc_score = 100
        elif "remote" in loc_lower:
            if "us only" in loc_lower or "us citizens only" in loc_lower:
                loc_score = 10
                loc_eligible = False
            else:
                loc_score = 85
        else:
            loc_score = 60

        # 5. Quality & Recency (10%)
        quality_score = 90

        # Calculate weighted total
        total = (
            (title_score * 0.25) +
            (skills_score * 0.30) +
            (exp_score * 0.20) +
            (loc_score * 0.15) +
            (quality_score * 0.10)
        )
        total_score = round(total, 1)

        is_eligible = (total_score >= 70.0 and exp_compatible and loc_eligible)
        ineligibility_reason = None
        if not is_eligible:
            reasons = []
            if not exp_compatible:
                reasons.append(exp_reason)
            if not loc_eligible:
                reasons.append("Location restriction: Not open to applicants in India.")
            if total_score < 70.0:
                reasons.append(f"Match score {total_score}% is below required 70% threshold.")
            ineligibility_reason = "; ".join(reasons)

        return {
            "total_score": total_score,
            "title_score": title_score,
            "skills_score": skills_score,
            "exp_score": exp_score,
            "loc_score": loc_score,
            "quality_score": quality_score,
            "is_eligible": is_eligible,
            "ineligibility_reason": ineligibility_reason,
            "matched_skills": matched_skills
        }

    # -------------------------------------------------------------
    # Full Verification Pipeline for an Opportunity
    # -------------------------------------------------------------
    async def verify_opportunity(self, db: AsyncSession, opp: DiscoveredOpportunity) -> Dict[str, Any]:
        """Execute full 5-stage verification sequence on an opportunity."""
        evidence = {}
        old_status = opp.verification_status

        # Check 1: Source
        c1 = await self.check_1_source_exists(opp.source_url, opp.raw_content)
        evidence["check_1_source"] = c1

        # Check 2: Company
        c2 = await self.check_2_company_exists(opp.company_name, opp.company_domain)
        evidence["check_2_company"] = c2
        if c2.get("domain"):
            opp.company_domain = c2["domain"]

        # Check 3: Official Careers Listing / ATS
        c3 = await self.check_3_official_listing_exists(opp.company_name, opp.job_title, opp.application_url)
        evidence["check_3_official_listing"] = c3
        if c3.get("official_url") and not opp.application_url:
            opp.application_url = c3["official_url"]

        # Check 4: Application Link validation
        c4 = await self.check_4_application_link_works(opp.application_url)
        evidence["check_4_app_link"] = c4

        # If application link is broken or closed, attempt replacement link search
        if not c4["passed"] and c4["status"] in [VerificationStatus.LINK_BROKEN, VerificationStatus.VERIFIED_CLOSED]:
            replacement = await ats_service.find_replacement_link(opp.company_name, opp.job_title, opp.application_url)
            if replacement:
                evidence["replacement_found"] = replacement
                opp.application_url = replacement["url"]
                # Re-verify replacement URL
                c4 = await self.check_4_application_link_works(opp.application_url)
                evidence["check_4_replacement_app_link"] = c4

        # Check 5: Position accepting applications & email MX validation
        has_form = c4.get("has_apply_form", False)
        is_closed = (c4.get("status") == VerificationStatus.VERIFIED_CLOSED)
        c5 = await self.check_5_accepting_applications(opp.application_email, has_form, is_closed)
        evidence["check_5_accepting"] = c5

        # Guard all check dictionaries
        c1 = c1 or {"passed": False, "status": VerificationStatus.UNVERIFIED, "confidence": 0.0}
        c2 = c2 or {"passed": False, "status": VerificationStatus.FALSE_OR_SUSPICIOUS, "confidence": 0.0}
        c3 = c3 or {"passed": False, "status": VerificationStatus.UNVERIFIED, "confidence": 0.0}
        c4 = c4 or {"passed": False, "status": VerificationStatus.LINK_BROKEN, "confidence": 0.0}
        c5 = c5 or {"passed": False, "status": VerificationStatus.UNVERIFIED, "confidence": 0.0}

        # Determine Final Status
        if not c2.get("passed"):
            final_status = VerificationStatus.FALSE_OR_SUSPICIOUS
            confidence = 0.9
        elif not c1.get("passed") and c1.get("status") == VerificationStatus.VERIFIED_EXPIRED:
            final_status = VerificationStatus.VERIFIED_EXPIRED
            confidence = c1.get("confidence", 0.8)
        elif c4.get("status") == VerificationStatus.VERIFIED_CLOSED:
            final_status = VerificationStatus.VERIFIED_CLOSED
            confidence = 0.95
        elif c4.get("status") == VerificationStatus.LINK_BROKEN:
            final_status = VerificationStatus.LINK_BROKEN
            confidence = 0.8
        elif c4.get("passed") and c4.get("status") == VerificationStatus.VERIFIED_ACTIVE:
            final_status = VerificationStatus.VERIFIED_ACTIVE
            confidence = 0.95
        elif opp.application_email and c5.get("email_verified"):
            final_status = VerificationStatus.VERIFIED_POST_ONLY
            confidence = 0.8
        else:
            final_status = VerificationStatus.UNVERIFIED
            confidence = 0.5

        # Evaluate candidate fit
        fit = self.evaluate_candidate_fit(
            job_title=opp.job_title,
            job_desc=opp.job_description or opp.raw_content or "",
            exp_min=opp.experience_min or 0.0,
            exp_max=opp.experience_max or 2.0,
            location=opp.location or ""
        )

        # Update model
        opp.verification_status = final_status
        opp.verification_confidence = confidence
        opp.match_score = fit["total_score"]
        opp.is_eligible = fit["is_eligible"]
        opp.ineligibility_reason = fit["ineligibility_reason"]
        opp.verified_at = datetime.now(timezone.utc)

        # Record verification
        v_record = JobVerificationRecord(
            opportunity_id=opp.id,
            verification_status=final_status,
            verification_confidence=confidence,
            official_job_url=c3.get("official_url"),
            application_url=opp.application_url,
            http_status=c4.get("status_code"),
            redirect_destination=c4.get("final_url"),
            evidence_json=json.dumps(evidence)
        )
        db.add(v_record)

        # Record history if status changed
        if old_status != final_status:
            hist = VerificationHistory(
                opportunity_id=opp.id,
                previous_status=old_status,
                new_status=final_status,
                changed_by="job_verification_engine",
                reason=f"Pipeline verification: {final_status}. {fit.get('ineligibility_reason') or 'Eligible'}",
                evidence_json=json.dumps(evidence)
            )
            db.add(hist)

        await db.commit()

        return {
            "opportunity_id": opp.id,
            "status": final_status,
            "confidence": confidence,
            "match_score": fit["total_score"],
            "is_eligible": fit["is_eligible"],
            "ineligibility_reason": fit["ineligibility_reason"],
            "evidence": evidence
        }


job_verification_engine = JobVerificationEngine()
