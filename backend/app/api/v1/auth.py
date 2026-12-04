import jwt
import httpx
from datetime import timedelta
from typing import Annotated, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.security import hash_password, verify_password, create_access_token, decode_access_token
from app.config import settings
from app.models.user import User
from app.models.profile import UserProfile
from app.schemas.user import UserCreate, UserLogin, UserResponse, Token, OAuthLogin
import uuid

router = APIRouter(prefix="/auth", tags=["Authentication"])
oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.API_V1_STR}/auth/token", auto_error=False)

def build_user_response(user: User) -> UserResponse:
    onboarding_completed = False
    if hasattr(user, "profile") and user.profile is not None:
        onboarding_completed = bool(user.profile.onboarding_completed)
    return UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        is_active=user.is_active,
        role=user.role or "user",
        onboarding_completed=onboarding_completed
    )

async def get_current_user(
    token: Annotated[Optional[str], Depends(oauth2_scheme)],
    db: AsyncSession = Depends(get_db)
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not token or token == "demo_token":
        raise credentials_exception

    payload = decode_access_token(token)
    if payload is not None:
        user_id: str = payload.get("sub")
        if user_id is None:
            raise credentials_exception
        query = select(User).options(selectinload(User.profile)).where(User.id == user_id)
        result = await db.execute(query)
        user = result.scalars().first()
        if user is None:
            raise credentials_exception
        if not user.is_active:
            raise HTTPException(status_code=400, detail="Inactive user account")
        return user

    # Clerk JWT verification bridge (when signed in via Clerk on frontend)
    if settings.CLERK_SECRET_KEY:
        try:
            unverified = jwt.decode(token, options={"verify_signature": False})
            clerk_user_id = unverified.get("sub")
            if clerk_user_id and str(clerk_user_id).startswith("user_"):
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.get(
                        f"https://api.clerk.com/v1/users/{clerk_user_id}",
                        headers={"Authorization": f"Bearer {settings.CLERK_SECRET_KEY}"},
                    )
                if resp.status_code == 200:
                    c_user = resp.json()
                    emails = c_user.get("email_addresses") or []
                    email_addr = (
                        emails[0].get("email_address")
                        if emails
                        else f"{clerk_user_id}@clerk.local"
                    )
                    first = c_user.get("first_name") or ""
                    last = c_user.get("last_name") or ""
                    full_name = f"{first} {last}".strip() or c_user.get("username") or email_addr.split("@")[0]

                    res = await db.execute(
                        select(User)
                        .options(selectinload(User.profile))
                        .where(User.email.ilike(email_addr))
                    )
                    user = res.scalars().first()
                    if not user:
                        user = User(
                            email=email_addr,
                            full_name=full_name,
                            hashed_password=hash_password(f"clerk_{uuid.uuid4().hex}"),
                            role="user",
                        )
                        db.add(user)
                        await db.flush()
                        profile = UserProfile(
                            user_id=user.id,
                            headline="",
                            onboarding_completed=False,
                            onboarding_step=1,
                            target_roles=[],
                        )
                        db.add(profile)
                        await db.commit()
                        await db.refresh(user)
                        user.profile = profile
                    return user
        except Exception:
            pass

    raise credentials_exception

@router.post("/register", response_model=UserResponse)
async def register(user_in: UserCreate, db: AsyncSession = Depends(get_db)):
    query = select(User).where(User.email.ilike(user_in.email.strip()))
    result = await db.execute(query)
    if result.scalars().first():
        raise HTTPException(status_code=400, detail="User with this email already exists")
        
    user = User(
        email=user_in.email.strip(),
        hashed_password=hash_password(user_in.password),
        full_name=user_in.full_name.strip()
    )
    db.add(user)
    await db.flush()
    
    # Initialize empty profile with onboarding_completed=False
    profile = UserProfile(
        user_id=user.id,
        headline="Cloud & DevOps Engineer",
        onboarding_completed=False,
        onboarding_step=1,
        target_roles=[
            "AWS Cloud Engineer", "Junior DevOps Engineer",
            "Linux System Administrator", "Cloud Infrastructure Engineer"
        ]
    )
    db.add(profile)
    await db.commit()
    await db.refresh(user)
    user.profile = profile
    return build_user_response(user)

@router.post("/token", response_model=Token)
async def login_for_access_token(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    db: AsyncSession = Depends(get_db)
):
    identifier = form_data.username.strip()
    query = (
        select(User)
        .options(selectinload(User.profile))
        .where(or_(User.email.ilike(identifier), User.full_name.ilike(identifier)))
    )
    result = await db.execute(query)
    user = result.scalars().first()
    
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username/email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
        
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        subject=user.id, expires_delta=access_token_expires
    )
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": build_user_response(user)
    }

@router.post("/login", response_model=Token)
async def login_json(
    credentials: UserLogin,
    db: AsyncSession = Depends(get_db)
):
    identifier = credentials.username.strip()
    query = (
        select(User)
        .options(selectinload(User.profile))
        .where(or_(User.email.ilike(identifier), User.full_name.ilike(identifier)))
    )
    result = await db.execute(query)
    user = result.scalars().first()
    
    if not user or not verify_password(credentials.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username/email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
        
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        subject=user.id, expires_delta=access_token_expires
    )
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": build_user_response(user)
    }

@router.post("/oauth", response_model=Token)
async def oauth_authenticate(
    oauth_in: OAuthLogin,
    db: AsyncSession = Depends(get_db)
):
    """
    Disabled unverified direct-email OAuth endpoint.
    Authentication must go through Clerk or /auth/login with verified credentials.
    """
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Direct unverified OAuth login is disabled. Sign in with Clerk or email/password."
    )

@router.get("/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)):
    return build_user_response(current_user)
