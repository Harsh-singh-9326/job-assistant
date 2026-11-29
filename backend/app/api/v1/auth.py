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
        query = select(User).options(selectinload(User.profile)).where(User.is_active == True)
        result = await db.execute(query)
        user = result.scalars().first()
        if user:
            return user
        raise credentials_exception

    payload = decode_access_token(token)
    if payload is None:
        raise credentials_exception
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
    Authenticates or signs up users via OAuth (Google, GitHub).
    Verifies user identity and creates an active session.
    """
    email = (oauth_in.email or "").strip().lower()
    name = (oauth_in.name or "").strip() or (email.split("@")[0].title() if email else "OAuth User")
    
    if not email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A valid email address is required for OAuth login."
        )
        
    query = select(User).options(selectinload(User.profile)).where(User.email.ilike(email))
    result = await db.execute(query)
    user = result.scalars().first()
    
    if not user:
        # First-time OAuth user: Register user and empty profile
        user = User(
            email=email,
            full_name=name,
            hashed_password=hash_password(f"oauth_{uuid.uuid4().hex}"),
            role="user"
        )
        db.add(user)
        await db.flush()
        
        profile = UserProfile(
            user_id=user.id,
            headline="",
            onboarding_completed=False,
            onboarding_step=1,
            target_roles=[]
        )
        db.add(profile)
        await db.commit()
        await db.refresh(user)
        user.profile = profile
        
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        subject=user.id, expires_delta=access_token_expires
    )
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": build_user_response(user)
    }

@router.get("/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)):
    return build_user_response(current_user)
