from typing import Any, Callable, Dict, List, Optional

from app.services.captcha.base import (
    CaptchaAdapter,
    CaptchaDetectionResult,
    CaptchaStatusReport,
    ResolutionOutcome,
)
from app.services.captcha.classification import (
    ActionDirective,
    CaptchaClassifier,
    ClassificationDecision,
)
from app.services.captcha.detection import CaptchaDetector
from app.services.captcha.recovery import CaptchaRecoveryManager
from app.services.captcha.resolution import ResolutionCoordinator
from app.services.captcha.session import PreservedSessionSnapshot, SessionStatePreserver
from app.services.captcha.verification import (
    CompletionVerifier,
    DuplicateSubmissionGuard,
    VerificationGateResult,
)


class StandaloneCaptchaService:
    """
    Pluggable orchestrator for Playwright/Puppeteer browser sessions:
      1. Detect active challenges non-intrusively across page/frames
      2. Classify provider, blocking state, and authorized methods
      3. Preserve cookies and filled application inputs
      4. Coordinate HITL / official test-key resolution
      5. Positively verify completion & prevent duplicate submissions before resuming submit
    """

    def __init__(
        self,
        detector: Optional[CaptchaDetector] = None,
        classifier: Optional[CaptchaClassifier] = None,
        coordinator: Optional[ResolutionCoordinator] = None,
        preserver: Optional[SessionStatePreserver] = None,
        verifier: Optional[CompletionVerifier] = None,
        recovery_manager: Optional[CaptchaRecoveryManager] = None,
    ) -> None:
        self.detector = detector or CaptchaDetector()
        self.classifier = classifier or CaptchaClassifier()
        self.coordinator = coordinator or ResolutionCoordinator()
        self.preserver = preserver or SessionStatePreserver()
        self.guard = DuplicateSubmissionGuard()
        self.verifier = verifier or CompletionVerifier(preserver=self.preserver, guard=self.guard)
        self.recovery_manager = recovery_manager or CaptchaRecoveryManager()

    async def inspect_page(self, page: Any) -> Dict[str, Any]:
        findings = await self.detector.scan_all(page)
        if not findings:
            decision = self.classifier.classify(None, None)
            return {
                "has_challenge": False,
                "primary": None,
                "all_detections": [],
                "decision": decision.to_dict(),
                "adapter": None,
                "detection": None,
                "decision_obj": decision,
            }

        adapter, detection = findings[0]
        decision = self.classifier.classify(adapter, detection)
        return {
            "has_challenge": True,
            "primary": detection.to_dict(),
            "all_detections": [d.to_dict() for _, d in findings],
            "decision": decision.to_dict(),
            "adapter": adapter,
            "detection": detection,
            "decision_obj": decision,
            "status_report": adapter.reportStatus().to_dict(),
        }

    async def handle_challenge(
        self,
        page: Any,
        user_id: str = "",
        target_url: str = "",
        draft_id: str = "",
        hitl_callback: Optional[Callable[[Any], Any]] = None,
        human_input_provider: Optional[Callable[[], Any]] = None,
        timeout_seconds: float = 180.0,
        screenshot_dir: Optional[str] = None,
        wait_for_completion: bool = True,
    ) -> Dict[str, Any]:
        snapshot: PreservedSessionSnapshot = await self.preserver.capture(page)
        inspection = await self.inspect_page(page)
        adapter: Optional[CaptchaAdapter] = inspection["adapter"]
        detection: Optional[CaptchaDetectionResult] = inspection["detection"]
        decision: ClassificationDecision = inspection["decision_obj"]

        if decision.directive == ActionDirective.PROCEED_NO_CHALLENGE:
            sub_key = self.guard.make_key(user_id, target_url or snapshot.url, draft_id) if user_id else None
            gate = await self.verifier.verify_ready_to_submit(page, None, None, snapshot, submission_key=sub_key)
            return {
                "status": "clear",
                "decision": decision.to_dict(),
                "gate": gate.to_dict(),
                "outcome": None,
                "snapshot": snapshot,
            }

        outcome: ResolutionOutcome = await self.coordinator.resolve(
            page=page,
            adapter=adapter,
            detection=detection,
            decision=decision,
            hitl_callback=hitl_callback,
            human_input_provider=human_input_provider,
            timeout_seconds=timeout_seconds,
            screenshot_dir=screenshot_dir,
            wait_for_completion=wait_for_completion,
        )

        gate: Optional[VerificationGateResult] = None
        if outcome.verified:
            sub_key = self.guard.make_key(user_id, target_url or snapshot.url, draft_id) if user_id else None
            gate = await self.verifier.verify_ready_to_submit(
                page=page,
                adapter=adapter,
                detection=detection,
                snapshot=snapshot,
                submission_key=sub_key,
            )

        status_report: Optional[CaptchaStatusReport] = adapter.reportStatus() if adapter else None
        return {
            "status": "verified" if (outcome.verified and gate and gate.allowed_to_submit) else outcome.state.value,
            "decision": decision.to_dict(),
            "outcome": outcome.to_dict(),
            "gate": gate.to_dict() if gate else None,
            "status_report": status_report.to_dict() if status_report else None,
            "snapshot": snapshot,
        }


captcha_service = StandaloneCaptchaService()
