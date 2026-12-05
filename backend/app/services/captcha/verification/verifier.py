from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from threading import Lock
from typing import Any, Dict, Optional, Set

from app.services.captcha.base import CaptchaAdapter, CaptchaDetectionResult
from app.services.captcha.session.preserver import (
    PreservedSessionSnapshot,
    SessionStatePreserver,
)


@dataclass
class VerificationGateResult:
    allowed_to_submit: bool
    challenge_verified: bool
    form_state_intact: bool
    duplicate_blocked: bool
    reason: str
    details: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class DuplicateSubmissionGuard:
    """
    Thread-safe idempotency guard ensuring a verified form is never submitted
    multiple times across concurrent HITL retries or webhook replays.
    """

    def __init__(self) -> None:
        self._lock = Lock()
        self._submitted_keys: Set[str] = set()
        self._timestamps: Dict[str, str] = {}

    def make_key(self, user_id: str, target_url: str, draft_id: str = "") -> str:
        clean_url = (target_url or "").split("#")[0].strip().lower()
        return f"{user_id}:{draft_id}:{clean_url}"

    def acquire(self, key: str) -> bool:
        with self._lock:
            if key in self._submitted_keys:
                return False
            self._submitted_keys.add(key)
            self._timestamps[key] = datetime.now(timezone.utc).isoformat()
            return True

    def is_submitted(self, key: str) -> bool:
        with self._lock:
            return key in self._submitted_keys

    def release_on_pre_submit_abort(self, key: str) -> None:
        """Releases key only when a submission was aborted BEFORE sending the form."""
        with self._lock:
            self._submitted_keys.discard(key)
            self._timestamps.pop(key, None)


class CompletionVerifier:
    """
    Requires positive DOM challenge completion, preserved application fields,
    and an unconsumed duplicate-submission token before permitting final submit.
    """

    def __init__(
        self,
        preserver: Optional[SessionStatePreserver] = None,
        guard: Optional[DuplicateSubmissionGuard] = None,
    ) -> None:
        self.preserver = preserver or SessionStatePreserver()
        self.guard = guard or DuplicateSubmissionGuard()

    async def verify_ready_to_submit(
        self,
        page: Any,
        adapter: Optional[CaptchaAdapter],
        detection: Optional[CaptchaDetectionResult],
        snapshot: Optional[PreservedSessionSnapshot],
        submission_key: Optional[str] = None,
    ) -> VerificationGateResult:
        challenge_ok = True
        if adapter and detection and detection.detected:
            challenge_ok = await adapter.verifyCompletion(page, detection)

        if not challenge_ok:
            return VerificationGateResult(
                allowed_to_submit=False,
                challenge_verified=False,
                form_state_intact=True,
                duplicate_blocked=False,
                reason="CAPTCHA challenge verification did not succeed in live DOM.",
                details={"provider": detection.provider.value if detection else "unknown"},
            )

        state_check = {"intact": True, "lost_fields": [], "preserved_field_count": 0}
        if snapshot:
            state_check = await self.preserver.verify_state_preserved(page, snapshot)
            if not state_check["intact"] and state_check["lost_fields"]:
                await self.preserver.restore_lost_fields(page, snapshot, state_check["lost_fields"])
                state_check = await self.preserver.verify_state_preserved(page, snapshot)

        if not state_check["intact"]:
            return VerificationGateResult(
                allowed_to_submit=False,
                challenge_verified=True,
                form_state_intact=False,
                duplicate_blocked=False,
                reason="Form state lost during challenge pause and could not be fully restored.",
                details=state_check,
            )

        if submission_key:
            acquired = self.guard.acquire(submission_key)
            if not acquired:
                return VerificationGateResult(
                    allowed_to_submit=False,
                    challenge_verified=True,
                    form_state_intact=True,
                    duplicate_blocked=True,
                    reason="Duplicate submission blocked by idempotency guard.",
                    details={"submission_key": submission_key},
                )

        return VerificationGateResult(
            allowed_to_submit=True,
            challenge_verified=True,
            form_state_intact=True,
            duplicate_blocked=False,
            reason="Challenge verified, form state intact, and submission lock acquired.",
            details=state_check,
        )
