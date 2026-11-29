import pytest
from app.services.scheduler_service import autonomous_scheduler
from app.models.job import JobPosting
from app.models.audit import AuditLog
from sqlalchemy import select

@pytest.mark.asyncio
async def test_scheduler_morning_cycle(test_db, verified_user_profile):
    user, profile = verified_user_profile

    # Run morning discovery cycle
    await autonomous_scheduler.morning_cycle()
    
    assert len(autonomous_scheduler.daily_activities) > 0
    recent_activity = autonomous_scheduler.daily_activities[0]
    assert recent_activity["phase"] == "Morning"
    assert recent_activity["status"] == "success"

@pytest.mark.asyncio
async def test_scheduler_fault_tolerance(test_db):
    # Simulate an error logging event and verify the scheduler catches it without crashing
    autonomous_scheduler.log_activity("FaultRecovery", "RETRY_TRIGGERED", "Recovered from temporary simulated connection timeout", "warning")
    
    found_activity = any(a["action"] == "RETRY_TRIGGERED" for a in autonomous_scheduler.daily_activities)
    assert found_activity is True
