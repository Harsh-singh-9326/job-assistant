import asyncio
import logging
import time
from typing import Any, Callable, Dict, List, Optional

from app.services.captcha.base import (
    CaptchaAdapter,
    CaptchaDetectionResult,
    CaptchaProvider,
    ChallengeClassification,
    ChallengeType,
    ResolutionMethod,
    ResolutionOutcome,
    VerificationState,
)

logger = logging.getLogger(__name__)


async def safe_page_evaluate(page: Any, script: str, arg: Any = None) -> Any:
    """Safely runs JS evaluation against Playwright Page/Frame without raising on closed targets."""
    if page is None:
        return None
    try:
        if arg is not None:
            return await page.evaluate(script, arg)
        return await page.evaluate(script)
    except Exception as exc:
        logger.debug(f"Page evaluate skipped: {exc}")
        return None


async def snapshot_form_values(page: Any) -> Dict[str, str]:
    """Captures filled form field values (excluding passwords) to verify non-destructive preservation."""
    res = await safe_page_evaluate(
        page,
        """() => {
            const values = {};
            const controls = Array.from(document.querySelectorAll('input, textarea, select'));
            for (const el of controls) {
                const type = (el.type || '').toLowerCase();
                if (type === 'password' || type === 'hidden' || type === 'file') continue;
                const key = el.id || el.name || el.getAttribute('aria-label') || '';
                if (!key) continue;
                if (type === 'checkbox' || type === 'radio') {
                    values[key] = String(Boolean(el.checked));
                } else {
                    const v = String(el.value || '');
                    if (v) values[key] = v;
                }
            }
            return values;
        }""",
    )
    return res if isinstance(res, dict) else {}


class BaseInteractiveProviderAdapter(CaptchaAdapter):
    """
    Shared base logic for widget/interstitial CAPTCHA adapters that enforce
    strictly authorized human completion or official sandbox test-sitekey handling.
    """

    official_test_sitekeys: set = set()
    accessibility_notes: List[str] = []
    provider_limitations: List[str] = []

    def classifyChallenge(
        self, detection: Optional[CaptchaDetectionResult] = None
    ) -> ChallengeClassification:
        det = detection or self._last_detection
        c_type = det.challenge_type if det else ChallengeType.CHECKBOX_OR_INTERACTIVE_WIDGET
        is_blocking = det.blocking if det else True
        is_test_key = bool(det and det.test_sitekey_matched)
        return ChallengeClassification(
            provider=self.identifyProvider(),
            challenge_type=c_type,
            is_blocking=is_blocking,
            requires_human_action=is_blocking and not is_test_key,
            authorized_automation_available=is_test_key or not is_blocking,
            accessibility_options=list(self.accessibility_notes),
            limitations=list(self.provider_limitations),
        )

    async def requestAuthorizedVerification(
        self,
        page: Any,
        detection: Optional[CaptchaDetectionResult] = None,
        hitl_callback: Optional[Callable[[Dict[str, Any]], Any]] = None,
        screenshot_dir: Optional[str] = None,
    ) -> ResolutionOutcome:
        det = detection or self._last_detection or await self.detect(page)
        if not det or not det.detected:
            outcome = ResolutionOutcome(
                verified=True,
                state=VerificationState.NOT_DETECTED,
                provider=self.identifyProvider(),
                method_used=ResolutionMethod.NON_BLOCKING_SCORE_OBSERVE,
                message=f"No active {self.identifyProvider().value} challenge detected.",
                challenge_disappeared=True,
            )
            self._last_outcome = outcome
            return outcome

        # Score-based passive observation (e.g. reCAPTCHA v3 without challenge modal)
        if not det.blocking and det.challenge_type == ChallengeType.INVISIBLE_SCORE_BASED:
            token_ok = await self.verifyCompletion(page, det)
            outcome = ResolutionOutcome(
                verified=True,
                state=VerificationState.VERIFIED_COMPLETE,
                provider=self.identifyProvider(),
                method_used=ResolutionMethod.NON_BLOCKING_SCORE_OBSERVE,
                message=(
                    f"{self.identifyProvider().value} is passive/score-based; "
                    f"no interactive blocking challenge present."
                ),
                challenge_disappeared=True,
                token_present=token_ok,
            )
            self._last_outcome = outcome
            return outcome

        # Official sandbox/test sitekey controlled testing path (never touches production keys)
        if det.test_sitekey_matched and await self.verifyCompletion(page, det):
            outcome = ResolutionOutcome(
                verified=True,
                state=VerificationState.VERIFIED_COMPLETE,
                provider=self.identifyProvider(),
                method_used=ResolutionMethod.AUTHORIZED_TEST_SITEKEY,
                message=f"Verified official provider sandbox test key ({det.sitekey}).",
                challenge_disappeared=True,
                token_present=True,
            )
            self._last_outcome = outcome
            return outcome

        payload = {
            "provider": self.identifyProvider().value,
            "challenge_type": det.challenge_type.value,
            "sitekey": det.sitekey,
            "message": (
                f"Detected {self.identifyProvider().value} challenge. Automated bypass is not supported; "
                f"please complete verification manually in the live browser session."
            ),
        }
        if hitl_callback is not None:
            res = hitl_callback(payload)
            if asyncio.iscoroutine(res):
                await res

        outcome = ResolutionOutcome(
            verified=False,
            state=VerificationState.AWAITING_HUMAN_VERIFICATION,
            provider=self.identifyProvider(),
            method_used=ResolutionMethod.HUMAN_IN_THE_LOOP_BROWSER,
            message=payload["message"],
            details={"sitekey": det.sitekey, "selector": det.selector},
        )
        self._last_outcome = outcome
        return outcome

    async def waitForVerification(
        self,
        page: Any,
        detection: Optional[CaptchaDetectionResult] = None,
        timeout_seconds: float = 180.0,
        human_input_provider: Optional[Callable[[], Any]] = None,
        poll_interval_seconds: float = 1.0,
    ) -> ResolutionOutcome:
        """
        Observes DOM state passively until either the human completes the challenge
        in the visible UI (`verifyCompletion` becomes True) or `timeout_seconds` elapses.
        Never refreshes the page and never attempts automated clicks or solver calls.
        """
        det = detection or self._last_detection
        deadline = time.monotonic() + max(0.2, float(timeout_seconds))

        # Check immediately first
        if await self.verifyCompletion(page, det):
            outcome = ResolutionOutcome(
                verified=True,
                state=VerificationState.VERIFIED_COMPLETE,
                provider=self.identifyProvider(),
                method_used=(
                    ResolutionMethod.AUTHORIZED_TEST_SITEKEY
                    if (det and det.test_sitekey_matched)
                    else ResolutionMethod.HUMAN_IN_THE_LOOP_BROWSER
                ),
                message=f"Verified {self.identifyProvider().value} completion.",
                challenge_disappeared=True,
                token_present=True,
            )
            self._last_outcome = outcome
            return outcome

        # If caller explicitly provided a blocking human signal/input callback (e.g. UI confirm button), await it
        if human_input_provider is not None:
            try:
                remaining = max(0.2, deadline - time.monotonic())
                maybe_val = human_input_provider()
                if asyncio.iscoroutine(maybe_val):
                    await asyncio.wait_for(maybe_val, timeout=remaining)
            except asyncio.TimeoutError:
                pass
            if await self.verifyCompletion(page, det):
                outcome = ResolutionOutcome(
                    verified=True,
                    state=VerificationState.VERIFIED_COMPLETE,
                    provider=self.identifyProvider(),
                    method_used=ResolutionMethod.HUMAN_IN_THE_LOOP_BROWSER,
                    message=f"Human-completed {self.identifyProvider().value} verification confirmed.",
                    challenge_disappeared=True,
                    token_present=True,
                )
                self._last_outcome = outcome
                return outcome

        while time.monotonic() < deadline:
            if await self.verifyCompletion(page, det):
                outcome = ResolutionOutcome(
                    verified=True,
                    state=VerificationState.VERIFIED_COMPLETE,
                    provider=self.identifyProvider(),
                    method_used=ResolutionMethod.HUMAN_IN_THE_LOOP_BROWSER,
                    message=f"{self.identifyProvider().value} verification confirmed via DOM token/widget state.",
                    challenge_disappeared=True,
                    token_present=True,
                )
                self._last_outcome = outcome
                return outcome
            sleep_for = min(poll_interval_seconds, max(0.05, deadline - time.monotonic()))
            await asyncio.sleep(sleep_for)

        outcome = ResolutionOutcome(
            verified=False,
            state=VerificationState.EXPIRED,
            provider=self.identifyProvider(),
            method_used=ResolutionMethod.HUMAN_IN_THE_LOOP_BROWSER,
            message=f"Timed out waiting for human completion of {self.identifyProvider().value}.",
        )
        self._last_outcome = outcome
        return outcome
