from typing import Any, Callable, Optional

from app.services.captcha.base import (
    CaptchaAdapter,
    CaptchaDetectionResult,
    CaptchaProvider,
    ResolutionMethod,
    ResolutionOutcome,
    VerificationState,
)
from app.services.captcha.classification.classifier import (
    ActionDirective,
    ClassificationDecision,
)


class ResolutionCoordinator:
    """
    Executes strictly authorized verification flows returned by CaptchaClassifier:
    - Passive observation for score-based gates
    - Official test-key validation in controlled test environments
    - Human-in-the-loop (HITL) snapshot/UI handoff with live wait & verification
    """

    async def resolve(
        self,
        page: Any,
        adapter: Optional[CaptchaAdapter],
        detection: Optional[CaptchaDetectionResult],
        decision: ClassificationDecision,
        hitl_callback: Optional[Callable[[Any], Any]] = None,
        human_input_provider: Optional[Callable[[], Any]] = None,
        timeout_seconds: float = 180.0,
        screenshot_dir: Optional[str] = None,
        wait_for_completion: bool = True,
    ) -> ResolutionOutcome:
        if decision.directive == ActionDirective.PROCEED_NO_CHALLENGE or not adapter or not detection:
            return ResolutionOutcome(
                verified=True,
                state=VerificationState.NOT_DETECTED,
                provider=CaptchaProvider.UNKNOWN,
                method_used=ResolutionMethod.NON_BLOCKING_SCORE_OBSERVE,
                message="No CAPTCHA challenge present; safe to proceed.",
                challenge_disappeared=True,
            )

        initial = await adapter.requestAuthorizedVerification(
            page=page,
            detection=detection,
            hitl_callback=hitl_callback,
            screenshot_dir=screenshot_dir,
        )
        if initial.verified or not wait_for_completion:
            return initial

        if decision.directive == ActionDirective.HANDOFF_HUMAN_IN_LOOP:
            if human_input_provider is not None or timeout_seconds > 0:
                return await adapter.waitForVerification(
                    page=page,
                    detection=detection,
                    timeout_seconds=timeout_seconds,
                    human_input_provider=human_input_provider,
                )

        return initial
