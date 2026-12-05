import os
from typing import List, Optional
from pydantic_settings import BaseSettings
from pydantic import Field

class Settings(BaseSettings):
    APP_NAME: str = "Autonomous AI Job & Application Agent"
    APP_VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"
    
    # Environment
    ENV: str = Field(default="development", env="ENV")
    DEBUG: bool = Field(default=True, env="DEBUG")
    
    # Secret Key for JWT & Crypto
    SECRET_KEY: str = Field(default="dev-super-secret-key-change-in-production-min-32-chars-long!", env="SECRET_KEY")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days
    
    # Database (portable relative SQLite default; override via DATABASE_URL in .env)
    DATABASE_URL: str = Field(
        default="sqlite+aiosqlite:///./app.db",
        env="DATABASE_URL"
    )
    SYNC_DATABASE_URL: str = Field(
        default="sqlite:///./app.db",
        env="SYNC_DATABASE_URL"
    )

    # CORS & Clerk Auth
    ALLOWED_ORIGINS: str = Field(
        default="http://localhost:3000,http://127.0.0.1:3000",
        env="ALLOWED_ORIGINS"
    )
    CLERK_SECRET_KEY: Optional[str] = Field(default=None, env="CLERK_SECRET_KEY")
    
    # Storage Paths
    BASE_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    UPLOAD_DIR: str = os.path.join(BASE_DIR, "uploads")
    GENERATED_RESUMES_DIR: str = os.path.join(BASE_DIR, "generated_resumes")
    
    # AI Providers
    LLM_PROVIDER: str = Field(default="openai", env="LLM_PROVIDER") # gemini, openai, anthropic, ollama, mock
    GEMINI_API_KEY: Optional[str] = Field(default=None, env="GEMINI_API_KEY")
    GEMINI_MODEL: str = Field(default="gemini-2.5-flash", env="GEMINI_MODEL")
    OPENAI_API_KEY: Optional[str] = Field(default=None, env="OPENAI_API_KEY")
    OPENAI_MODEL: str = Field(default="gpt-4o-mini", env="OPENAI_MODEL")
    ANTHROPIC_API_KEY: Optional[str] = Field(default=None, env="ANTHROPIC_API_KEY")
    ANTHROPIC_MODEL: str = Field(default="claude-3-5-sonnet-20241022", env="ANTHROPIC_MODEL")
    
    # Apify & Ban-Safe Job Aggregator APIs
    APIFY_API_TOKEN: Optional[str] = Field(default=None, env="APIFY_API_TOKEN")
    APIFY_ACTOR_LINKEDIN: str = Field(default="curious_coder/linkedin-jobs-scraper", env="APIFY_ACTOR_LINKEDIN")
    APIFY_ACTOR_INDEED: str = Field(default="misceres/indeed-scraper", env="APIFY_ACTOR_INDEED")
    APIFY_ACTOR_NAUKRI: str = Field(default="muhammetakkurtt/naukri-job-scraper", env="APIFY_ACTOR_NAUKRI")
    APIFY_ACTOR_GENERIC: str = Field(default="epctex/generic-job-scraper", env="APIFY_ACTOR_GENERIC")
    JSEARCH_API_KEY: Optional[str] = Field(default=None, env="JSEARCH_API_KEY")
    SERPAPI_API_KEY: Optional[str] = Field(default=None, env="SERPAPI_API_KEY")
    SMTP_MAX_EMAILS_PER_DAY: int = Field(default=20, env="SMTP_MAX_EMAILS_PER_DAY")
    
    # Email / Outreach
    GMAIL_CLIENT_ID: Optional[str] = Field(default=None, env="GMAIL_CLIENT_ID")
    GMAIL_CLIENT_SECRET: Optional[str] = Field(default=None, env="GMAIL_CLIENT_SECRET")
    SMTP_HOST: Optional[str] = Field(default="smtp.gmail.com", env="SMTP_HOST")
    SMTP_PORT: int = Field(default=587, env="SMTP_PORT")
    SMTP_USER: Optional[str] = Field(default=None, env="SMTP_USER")
    SMTP_PASSWORD: Optional[str] = Field(default=None, env="SMTP_PASSWORD")
    
    # Telegram Bot (must be supplied via environment variable — never hardcoded)
    TELEGRAM_BOT_TOKEN: str = Field(default="", env="TELEGRAM_BOT_TOKEN")
    
    # Autonomous Agent Settings
    AUTO_DISCOVERY_INTERVAL_HOURS: int = 6
    MIN_MATCH_SCORE_TO_SHORTLIST: float = 70.0
    AUTO_APPLY_ENABLED: bool = False  # Safe default: assisted mode requires explicit confirmation
    MAX_APPLICATIONS_PER_DAY: int = 15
    REQUIRE_MANUAL_APPROVAL_SALARY: bool = True
    REQUIRE_MANUAL_APPROVAL_LEGAL: bool = True

    class Config:
        case_sensitive = True
        env_file = ".env"
        extra = "ignore"

settings = Settings()

# Ensure directories exist
os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
os.makedirs(settings.GENERATED_RESUMES_DIR, exist_ok=True)
