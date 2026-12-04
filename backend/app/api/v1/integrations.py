import json
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Body
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.database import get_db
from app.core.security import encrypt_credential, decrypt_credential
from app.models.audit import IntegrationConfig
from app.models.user import User
from app.api.v1.auth import get_current_user
from app.config import settings

router = APIRouter(prefix="/integrations", tags=["Integrations & Credentials"])

def mask_secret(secret: str) -> str:
    if not secret:
        return ""
    if len(secret) <= 8:
        return "********"
    return secret[:4] + "*" * (len(secret) - 8) + secret[-4:]

@router.get("", response_model=List[Dict[str, Any]])
async def list_integrations(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    query = select(IntegrationConfig)
    configs = (await db.execute(query)).scalars().all()
    
    # Standard integrations list
    providers = ["jsearch", "serpapi", "apify", "openai", "anthropic", "gmail", "linkedin"]
    existing_map = {c.provider: c for c in configs}
    
    result = []
    for p in providers:
        if p in existing_map:
            c = existing_map[p]
            decrypted = decrypt_credential(c.encrypted_credentials) if c.encrypted_credentials else ""
            result.append({
                "provider": p,
                "is_enabled": c.is_enabled,
                "is_configured": bool(decrypted),
                "masked_token": mask_secret(decrypted),
                "config_metadata": c.config_metadata or {}
            })
        else:
            # Check env var fallback
            env_val = getattr(settings, f"{p.upper()}_API_KEY", None) or getattr(settings, f"{p.upper()}_API_TOKEN", None)
            result.append({
                "provider": p,
                "is_enabled": bool(env_val),
                "is_configured": bool(env_val),
                "masked_token": mask_secret(env_val or ""),
                "config_metadata": {}
            })
            
    return result

@router.post("/{provider}")
async def save_integration_config(
    provider: str,
    payload: Dict[str, Any] = Body(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    token = payload.get("token") or payload.get("api_key") or ""
    metadata = payload.get("metadata") or {}
    is_enabled = payload.get("is_enabled", True)
    
    query = select(IntegrationConfig).where(IntegrationConfig.provider == provider.lower())
    config = (await db.execute(query)).scalars().first()
    
    encrypted_secret = encrypt_credential(token) if token else ""
    
    if not config:
        config = IntegrationConfig(
            provider=provider.lower(),
            is_enabled=is_enabled,
            encrypted_credentials=encrypted_secret,
            config_metadata=metadata
        )
        db.add(config)
    else:
        config.is_enabled = is_enabled
        if encrypted_secret:
            config.encrypted_credentials = encrypted_secret
        if metadata:
            config.config_metadata = metadata
            
    # Also update in-memory settings if applicable
    if provider.lower() == "apify" and token:
        settings.APIFY_API_TOKEN = token
    elif provider.lower() == "jsearch" and token:
        settings.JSEARCH_API_KEY = token
    elif provider.lower() == "serpapi" and token:
        settings.SERPAPI_API_KEY = token
    elif provider.lower() == "openai" and token:
        settings.OPENAI_API_KEY = token
    elif provider.lower() == "anthropic" and token:
        settings.ANTHROPIC_API_KEY = token
        
    await db.commit()
    await db.refresh(config)
    
    return {
        "status": "success",
        "provider": provider,
        "is_enabled": config.is_enabled,
        "message": f"{provider.capitalize()} integration settings updated securely."
    }
