from sqlalchemy import Column, String, Text, JSON, Boolean
from app.models.base import BaseModel

class AuditLog(BaseModel):
    __tablename__ = "audit_logs"

    event_type = Column(String(50), nullable=False, index=True) # auth, job_discovery, ai_matching, resume_optimization, application_action, recruiter_outreach, policy_override
    user_id = Column(String(36), nullable=True, index=True)
    entity_id = Column(String(36), nullable=True, index=True)
    status = Column(String(50), default="success") # success, failed, warning, pending_review
    message = Column(Text, nullable=False)
    details = Column(JSON, default=dict)


class IntegrationConfig(BaseModel):
    __tablename__ = "integration_configs"

    provider = Column(String(50), unique=True, nullable=False, index=True) # apify, openai, anthropic, gmail, linkedin
    is_enabled = Column(Boolean, default=False)
    encrypted_credentials = Column(Text, nullable=True) # encrypted JSON of API keys/tokens
    config_metadata = Column(JSON, default=dict) # non-secret settings like actor IDs, models, refresh intervals
