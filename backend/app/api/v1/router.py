from fastapi import APIRouter
from app.api.v1.auth import router as auth_router
from app.api.v1.profile import router as profile_router
from app.api.v1.jobs import router as jobs_router
from app.api.v1.matches import router as matches_router
from app.api.v1.resumes import router as resumes_router
from app.api.v1.applications import router as applications_router
from app.api.v1.recruiters import router as recruiters_router
from app.api.v1.linkedin_posts import router as linkedin_posts_router
from app.api.v1.analytics import router as analytics_router
from app.api.v1.integrations import router as integrations_router
from app.api.v1.smtp import router as smtp_router
from app.api.v1.telegram import router as telegram_router
from app.api.v1.scheduler import router as scheduler_router
from app.api.v1.verification import router as verification_router
from app.api.v1.career_apply import router as career_apply_router

api_router = APIRouter()
api_router.include_router(auth_router)
api_router.include_router(profile_router)
api_router.include_router(jobs_router)
api_router.include_router(matches_router)
api_router.include_router(resumes_router)
api_router.include_router(applications_router)
api_router.include_router(recruiters_router)
api_router.include_router(linkedin_posts_router)
api_router.include_router(verification_router)
api_router.include_router(career_apply_router)
api_router.include_router(analytics_router)
api_router.include_router(integrations_router)
api_router.include_router(smtp_router)
api_router.include_router(telegram_router)
api_router.include_router(scheduler_router)
