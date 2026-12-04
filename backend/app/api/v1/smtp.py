import asyncio
import json
import logging
from typing import Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Body
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel, EmailStr

from app.core.database import get_db
from app.core.security import encrypt_credential, decrypt_credential
from app.models.audit import IntegrationConfig
from app.models.user import User
from app.api.v1.auth import get_current_user
from app.services.email_service import email_service
from app.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/smtp", tags=["SMTP Setup & Verification"])

class SMTPConfigSchema(BaseModel):
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    username: str
    password: Optional[str] = None
    from_name: Optional[str] = None
    use_tls: bool = True
    use_ssl: bool = False
    is_enabled: bool = True

class SMTPVerifyRequest(BaseModel):
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    username: str
    password: str
    from_name: Optional[str] = None
    use_tls: bool = True
    use_ssl: bool = False
    test_recipient: Optional[str] = None

def mask_secret(secret: str) -> str:
    if not secret:
        return ""
    if len(secret) <= 4:
        return "****"
    return secret[:2] + "*" * (len(secret) - 4) + secret[-2:]

@router.get("/config")
async def get_smtp_config(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Retrieves the configured SMTP settings with masked credentials.
    """
    query = select(IntegrationConfig).where(IntegrationConfig.provider == f"smtp_{current_user.id}")
    config = (await db.execute(query)).scalars().first()
    
    # Fallback to global config or empty
    if not config:
        query_global = select(IntegrationConfig).where(IntegrationConfig.provider == "smtp")
        config = (await db.execute(query_global)).scalars().first()

    if config and config.encrypted_credentials:
        try:
            decrypted = decrypt_credential(config.encrypted_credentials)
            cred = json.loads(decrypted)
            return {
                "is_configured": True,
                "is_enabled": config.is_enabled,
                "smtp_host": cred.get("smtp_host", "smtp.gmail.com"),
                "smtp_port": cred.get("smtp_port", 587),
                "username": cred.get("username", ""),
                "masked_password": mask_secret(cred.get("password", "")),
                "from_name": cred.get("from_name", current_user.full_name or "AgentHunt AI"),
                "use_tls": cred.get("use_tls", True),
                "use_ssl": cred.get("use_ssl", False),
                "verified": config.config_metadata.get("verified", False),
                "verified_at": config.config_metadata.get("verified_at"),
                "last_test_latency_ms": config.config_metadata.get("last_test_latency_ms")
            }
        except Exception as e:
            logger.error(f"Error reading SMTP config: {e}")

    return {
        "is_configured": False,
        "is_enabled": False,
        "smtp_host": "smtp.gmail.com",
        "smtp_port": 587,
        "username": current_user.email or "",
        "masked_password": "",
        "from_name": current_user.full_name or "Candidate",
        "use_tls": True,
        "use_ssl": False,
        "verified": False
    }

@router.post("/verify")
async def verify_smtp(
    payload: SMTPVerifyRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Executes live verification test against the SMTP server and sends a verification email.
    """
    test_to = payload.test_recipient or payload.username or current_user.email
    from_name = payload.from_name or current_user.full_name or "AgentHunt AI"

    res = await asyncio.to_thread(
        email_service.test_smtp_connection,
        smtp_host=payload.smtp_host,
        smtp_port=payload.smtp_port,
        username=payload.username,
        password=payload.password,
        use_tls=payload.use_tls,
        use_ssl=payload.use_ssl,
        from_name=from_name,
        test_recipient=test_to
    )

    if res.get("status") == "success":
        # Automatically update or save verified configuration in DB
        provider_key = f"smtp_{current_user.id}"
        query = select(IntegrationConfig).where(IntegrationConfig.provider == provider_key)
        config = (await db.execute(query)).scalars().first()

        cred_json = json.dumps({
            "smtp_host": payload.smtp_host,
            "smtp_port": payload.smtp_port,
            "username": payload.username,
            "password": payload.password.replace(" ", ""),
            "from_name": from_name,
            "use_tls": payload.use_tls,
            "use_ssl": payload.use_ssl
        })
        encrypted = encrypt_credential(cred_json)

        meta = {
            "verified": True,
            "verified_at": res.get("verified_at"),
            "last_test_latency_ms": res.get("latency_ms"),
            "test_recipient": test_to
        }

        if not config:
            config = IntegrationConfig(
                provider=provider_key,
                is_enabled=True,
                encrypted_credentials=encrypted,
                config_metadata=meta
            )
            db.add(config)
        else:
            config.is_enabled = True
            config.encrypted_credentials = encrypted
            config.config_metadata = meta

        await db.commit()

    return res

@router.post("/config")
async def save_smtp_config(
    payload: SMTPConfigSchema,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Saves or updates user's SMTP configuration securely encrypted with AES-256.
    """
    provider_key = f"smtp_{current_user.id}"
    query = select(IntegrationConfig).where(IntegrationConfig.provider == provider_key)
    config = (await db.execute(query)).scalars().first()

    existing_password = ""
    if config and config.encrypted_credentials:
        try:
            decrypted = decrypt_credential(config.encrypted_credentials)
            existing_password = json.loads(decrypted).get("password", "")
        except:
            pass

    final_password = payload.password.replace(" ", "") if payload.password else existing_password
    if not final_password:
        raise HTTPException(status_code=400, detail="An App Password or SMTP password is required.")

    cred_json = json.dumps({
        "smtp_host": payload.smtp_host,
        "smtp_port": payload.smtp_port,
        "username": payload.username,
        "password": final_password,
        "from_name": payload.from_name or current_user.full_name or "AgentHunt AI",
        "use_tls": payload.use_tls,
        "use_ssl": payload.use_ssl
    })
    encrypted = encrypt_credential(cred_json)

    if not config:
        config = IntegrationConfig(
            provider=provider_key,
            is_enabled=payload.is_enabled,
            encrypted_credentials=encrypted,
            config_metadata={"verified": False}
        )
        db.add(config)
    else:
        config.is_enabled = payload.is_enabled
        config.encrypted_credentials = encrypted

    await db.commit()
    return {"status": "success", "message": "SMTP configuration saved securely."}
