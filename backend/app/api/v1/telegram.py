import random
import logging
from typing import Dict, Any
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.database import get_db
from app.models.user import User
from app.api.v1.auth import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/telegram", tags=["Telegram Bot Integration"])

BOT_USERNAME = "JobApplyHashbot"

@router.get("/status")
async def get_telegram_status(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Returns Telegram connection status and bot details for current user."""
    u_stmt = select(User).where(User.id == current_user.id)
    user = (await db.execute(u_stmt)).scalars().first()

    is_linked = bool(user.telegram_chat_id)
    return {
        "is_linked": is_linked,
        "chat_id_masked": f"...{user.telegram_chat_id[-4:]}" if is_linked and user.telegram_chat_id else None,
        "bot_username": BOT_USERNAME,
        "bot_url": f"https://t.me/{BOT_USERNAME}",
        "verify_code": user.telegram_verify_code,
        "connect_link": f"https://t.me/{BOT_USERNAME}?start={user.telegram_verify_code}" if user.telegram_verify_code else None
    }

@router.post("/code")
async def generate_telegram_connect_code(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Generates a secure 6-digit verification code to link user's Telegram chat."""
    u_stmt = select(User).where(User.id == current_user.id)
    user = (await db.execute(u_stmt)).scalars().first()

    code = str(random.randint(100000, 999999))
    user.telegram_verify_code = code
    await db.commit()

    return {
        "verify_code": code,
        "bot_username": BOT_USERNAME,
        "connect_link": f"https://t.me/{BOT_USERNAME}?start={code}",
        "instructions": f"Open @{BOT_USERNAME} on Telegram and send '/link {code}' or click the connect link."
    }

@router.post("/disconnect")
async def disconnect_telegram(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Unlinks Telegram chat from current user's profile."""
    u_stmt = select(User).where(User.id == current_user.id)
    user = (await db.execute(u_stmt)).scalars().first()

    user.telegram_chat_id = None
    user.telegram_verify_code = None
    await db.commit()

    return {"success": True, "message": "Telegram account successfully disconnected."}
