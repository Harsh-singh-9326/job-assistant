from dataclasses import asdict, dataclass
from typing import Any, Optional

from app.services.captcha.base import (
    CaptchaAdapter,
    CaptchaDetectionResult,
    ResolutionOutcome,
    VerificationState,
)
from app.services.captcha.session.preserver import (
    PreservedSessionSnapshot,
    SessionStatePreserver,
)


@dataclass
class RecoveryPlan:
    can_retry: bool
    attempt: int
    max_attempts: int
    message: str
    refreshed_snapshot_path: Optional[str] = None

    def to_dict(self) -> dict:
        return asdict(self)


class CaptchaRecoveryManager:
    """
    Coordinates non-destructive retry recovery if human verification fails or expires,
    ensuring completed application inputs remain preserved across attempts without reloads.
    """

    def __init__(self, max_attempts: int = 3) -> None:
        self.max_attempts = max(1, int(max_attempts))
        self.preserver = SessionStatePreserver()

    async def handle_verification_retry(
        self,
        page: Any,
        adapter: CaptchaAdapter,
        snapshot: Optional[PreservedSessionSnapshot],
        attempt: int,
        screenshot_dir: Optional[str] = None,
    ) -> RecoveryPlan:
        if attempt >= self.max_attempts:
            return RecoveryPlan(
                can_retry=False,
                attempt=attempt,
                max_attempts=self.max_attempts,
                message=(
                    f"Maximum verification retries ({self.max_attempts}) reached. "
                    "Preserving draft safely for manual completion in browser."
                ),
            )

        if snapshot:
            state_check = await self.preserver.verify_state_preserved(page, snapshot)
            if state_check["lost_fields"]:
                await self.preserver.restore_lost_fields(page, snapshot, state_check["lost_fields"])

        det: Optional[CaptchaDetectionResult] = await adapter.detect(page)
        outcome: ResolutionOutcome = await adapter.requestAuthorizedVerification(
            page=page,
            detection=det,
            screenshot_dir=screenshot_dir,
        )
        return RecoveryPlan(
            can_retry=outcome.state != VerificationState.VERIFICATION_FAILED,
            attempt=attempt + 1,
            max_attempts=self.max_attempts,
            message="Re-captured active challenge cleanly without losing form progress.",
            refreshed_snapshot_path=outcome.snapshot_path,
        )
