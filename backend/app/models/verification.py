import json
from datetime import datetime, timezone
from typing import Dict, Any, Optional
from sqlalchemy import Column, String, Text, Float, Boolean, Integer, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from app.models.base import BaseModel, utc_now

class VerificationStatus:
    VERIFIED_ACTIVE = "VERIFIED_ACTIVE"
    VERIFIED_CLOSED = "VERIFIED_CLOSED"
    VERIFIED_EXPIRED = "VERIFIED_EXPIRED"
    VERIFIED_POST_ONLY = "VERIFIED_POST_ONLY"
    UNVERIFIED = "UNVERIFIED"
    LINK_BROKEN = "LINK_BROKEN"
    REDIRECT_INVALID = "REDIRECT_INVALID"
    ACCESS_RESTRICTED = "ACCESS_RESTRICTED"
    POSSIBLE_DUPLICATE = "POSSIBLE_DUPLICATE"
    FALSE_OR_SUSPICIOUS = "FALSE_OR_SUSPICIOUS"


class DiscoveredOpportunity(BaseModel):
    __tablename__ = "discovered_opportunities"

    source_type = Column(String(50), default="linkedin_recruiter_post", index=True) # linkedin_recruiter_post, linkedin_company_post, careers_page, ats_board, telegram
    source_url = Column(String(1024), nullable=True)
    source_post_id = Column(String(255), nullable=True, index=True)
    raw_content = Column(Text, nullable=True)

    company_name = Column(String(255), nullable=False, index=True)
    company_domain = Column(String(255), nullable=True, index=True)
    job_title = Column(String(255), nullable=False, index=True)
    location = Column(String(255), default="India / Remote", index=True)
    remote_type = Column(String(50), default="Remote") # Remote, Hybrid, Onsite

    experience_min = Column(Float, default=0.0)
    experience_max = Column(Float, default=2.0)
    job_description = Column(Text, nullable=True)
    
    application_url = Column(String(1024), nullable=True)
    application_email = Column(String(255), nullable=True, index=True)
    
    recruiter_name = Column(String(255), nullable=True)
    recruiter_title = Column(String(255), nullable=True)
    recruiter_linkedin_url = Column(String(1024), nullable=True)
    ats_provider = Column(String(50), nullable=True) # greenhouse, lever, ashby, workday, smartrecruiters

    # Verification state machine
    verification_status = Column(String(50), default=VerificationStatus.UNVERIFIED, index=True)
    verification_confidence = Column(Float, default=0.0)
    
    # Candidate fit
    match_score = Column(Float, default=0.0)
    is_eligible = Column(Boolean, default=False, index=True)
    ineligibility_reason = Column(Text, nullable=True)

    job_id = Column(String(36), ForeignKey("job_postings.id", ondelete="SET NULL"), nullable=True)

    discovered_at = Column(DateTime, default=utc_now)
    verified_at = Column(DateTime, nullable=True)

    # Relationships
    verification_records = relationship("JobVerificationRecord", back_populates="opportunity", cascade="all, delete-orphan")
    history = relationship("VerificationHistory", back_populates="opportunity", cascade="all, delete-orphan")


class CompanyEntity(BaseModel):
    __tablename__ = "verified_companies"

    company_name = Column(String(255), nullable=False, unique=True, index=True)
    official_domain = Column(String(255), nullable=True, index=True)
    careers_url = Column(String(1024), nullable=True)
    ats_provider = Column(String(50), nullable=True) # greenhouse, lever, ashby, workday, smartrecruiters
    verification_status = Column(String(50), default="VERIFIED")
    verified_at = Column(DateTime, default=utc_now)


class JobVerificationRecord(BaseModel):
    __tablename__ = "job_verification_records"

    opportunity_id = Column(String(36), ForeignKey("discovered_opportunities.id", ondelete="CASCADE"), nullable=False, index=True)
    verification_status = Column(String(50), nullable=False, index=True)
    verification_confidence = Column(Float, default=0.0)

    official_job_url = Column(String(1024), nullable=True)
    application_url = Column(String(1024), nullable=True)
    http_status = Column(Integer, nullable=True)
    redirect_destination = Column(String(1024), nullable=True)
    job_identifier = Column(String(255), nullable=True)
    
    evidence_json = Column(Text, nullable=True)
    checked_at = Column(DateTime, default=utc_now)
    error_reason = Column(Text, nullable=True)

    opportunity = relationship("DiscoveredOpportunity", back_populates="verification_records")

    @property
    def evidence(self) -> Dict[str, Any]:
        if self.evidence_json:
            try:
                return json.loads(self.evidence_json)
            except Exception:
                return {}
        return {}


class VerificationHistory(BaseModel):
    __tablename__ = "verification_history"

    opportunity_id = Column(String(36), ForeignKey("discovered_opportunities.id", ondelete="CASCADE"), nullable=False, index=True)
    previous_status = Column(String(50), nullable=False)
    new_status = Column(String(50), nullable=False)
    changed_by = Column(String(100), default="verification_engine")
    reason = Column(Text, nullable=False)
    evidence_json = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utc_now)

    opportunity = relationship("DiscoveredOpportunity", back_populates="history")
