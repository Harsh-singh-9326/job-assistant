import os
import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.core.database import async_engine, Base
from app.core.logging import logger
from app.api.v1.router import api_router
from app.services.scheduler_service import autonomous_scheduler
from app.services.telegram_service import telegram_bot_service
import app.models # ensure all models are registered

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Initializing database schema...")
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database schema initialized.")
    
    logger.info("Starting Autonomous Scheduler...")
    autonomous_scheduler.start()

    logger.info("Starting Telegram Bot listener...")
    tg_task = asyncio.create_task(telegram_bot_service.run_loop())
    
    yield
    
    logger.info("Shutting down Autonomous Scheduler & Telegram Bot...")
    autonomous_scheduler.stop()
    telegram_bot_service.is_running = False
    tg_task.cancel()

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Production Autonomous AI Job Search, Resume Optimization & Application Agent",
    lifespan=lifespan
)

# CORS setup (explicit origins instead of wildcard with credentials)
allowed_origins = [
    origin.strip()
    for origin in settings.ALLOWED_ORIGINS.split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static file serving for resumes
os.makedirs(settings.GENERATED_RESUMES_DIR, exist_ok=True)
os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
app.mount("/static/resumes", StaticFiles(directory=settings.GENERATED_RESUMES_DIR), name="resumes")

# API Router
app.include_router(api_router, prefix=settings.API_V1_STR)

@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "scheduler_running": autonomous_scheduler.is_running
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
