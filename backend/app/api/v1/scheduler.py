from typing import Dict, Any
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from app.models.user import User
from app.api.v1.auth import get_current_user
from app.services.scheduler_service import autonomous_scheduler

router = APIRouter(prefix="/scheduler", tags=["Autonomous Scheduler"])

@router.get("/status")
async def get_scheduler_status(current_user: User = Depends(get_current_user)):
    return {
        "is_running": autonomous_scheduler.is_running,
        "active_jobs": [
            {"id": job.id, "next_run_time": str(job.next_run_time)}
            for job in autonomous_scheduler.scheduler.get_jobs()
        ] if autonomous_scheduler.is_running else [],
        "recent_activities": autonomous_scheduler.daily_activities[:15]
    }

@router.post("/trigger/{cycle}")
async def trigger_cycle(
    cycle: str,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user)
):
    cycle_clean = cycle.lower()
    if cycle_clean == "morning":
        background_tasks.add_task(autonomous_scheduler.morning_cycle)
        return {"status": "triggered", "cycle": "morning", "message": "Morning Discovery cycle dispatched."}
    elif cycle_clean == "afternoon":
        background_tasks.add_task(autonomous_scheduler.afternoon_cycle)
        return {"status": "triggered", "cycle": "afternoon", "message": "Afternoon Preparation & Outreach cycle dispatched."}
    elif cycle_clean == "evening":
        background_tasks.add_task(autonomous_scheduler.evening_cycle)
        return {"status": "triggered", "cycle": "evening", "message": "Evening Audit & Report cycle dispatched."}
    elif cycle_clean in ["four_hour", "four-hour", "4hr", "learning", "discovery"]:
        background_tasks.add_task(autonomous_scheduler.four_hour_discovery_and_learning_cycle)
        return {"status": "triggered", "cycle": "four_hour", "message": "4-Hour Autonomous Learning & Recruiter Discovery cycle dispatched."}
    else:
        raise HTTPException(status_code=400, detail="Invalid cycle name. Expected 'morning', 'afternoon', 'evening', or 'four_hour'.")
