import asyncio
import logging
import os
import tempfile
import uuid
from typing import Any, Callable, Dict, List, Optional

from app.services.captcha.base import (
    CaptchaDetectionResult,
    CaptchaProvider,
    ChallengeType,
    ResolutionMethod,
    ResolutionOutcome,
    VerificationState,
)
from app.services.captcha.providers.common import (
    BaseInteractiveProviderAdapter,
    safe_page_evaluate,
)

logger = logging.getLogger(__name__)


class CustomImageCaptchaAdapter(BaseInteractiveProviderAdapter):
    """
    Adapter for portal-native image/canvas CAPTCHAs with a text input field (e.g. Keka, custom HR portals).
    Strictly captures a clear image snapshot for human-in-the-loop verification and populates
    user-provided characters into the live DOM without OCR cracking or refreshing form progress.
    """

    provider = CaptchaProvider.CUSTOM_IMAGE_TEXT
    accessibility_notes = [
        "Portal-specific; many portals render a refresh icon or optional audio fallback alongside the image."
    ]
    provider_limitations = [
        "OCR/computer-vision decoding of third-party site CAPTCHAs is intentionally excluded for policy and reliability.",
        "Verification relies strictly on presenting the cropped challenge image to the human user."
    ]

    def getSupportedResolutionMethods(
        self, detection: Optional[CaptchaDetectionResult] = None
    ) -> List[ResolutionMethod]:
        return [ResolutionMethod.HUMAN_IN_THE_LOOP_SNAPSHOT]

    async def detect(self, page: Any) -> Optional[CaptchaDetectionResult]:
        info = await safe_page_evaluate(
            page,
            """() => {
                const input = Array.from(document.querySelectorAll('input')).find(el => {
                    const type = (el.type || '').toLowerCase();
                    if (type === 'hidden' || type === 'submit' || type === 'button') return false;
                    const r = el.getBoundingClientRect();
                    if (r.width === 0 || r.height === 0) return false;
                    const meta = [el.name, el.id, el.placeholder, el.getAttribute('aria-label')].join(' ').toLowerCase();
                    return /\\bcaptcha\\b/.test(meta);
                });
                if (!input) return null;

                let selector = '';
                if (input.id) selector = `input[id="${input.id.replace(/"/g, '\\\\"')}"]`;
                else if (input.name) selector = `input[name="${input.name.replace(/"/g, '\\\\"')}"]`;
                else selector = 'input[name*="captcha" i], input[id*="captcha" i], input[placeholder*="captcha" i]';

                const parent = input.closest('.d-flex, [class*="captcha" i], .form-group, div') || input.parentElement;
                const grand = parent && parent.parentElement ? parent.parentElement : parent;
                const img = (grand && grand.querySelector('img, canvas, svg'))
                    || document.querySelector('img[src*="captcha" i], img[alt*="captcha" i], canvas[id*="captcha" i]');

                let clipRect = null;
                const target = img || grand || parent;
                if (target) {
                    const r = target.getBoundingClientRect();
                    if (r.width >= 20 && r.height >= 12) {
                        clipRect = {
                            x: Math.max(0, Math.floor(r.x) - 10),
                            y: Math.max(0, Math.floor(r.y) - 10),
                            width: Math.min(800, Math.ceil(r.width) + 20),
                            height: Math.min(400, Math.ceil(r.height) + 20),
                        };
                    }
                }

                return {
                    selector,
                    hasVisualElement: Boolean(img),
                    label: input.placeholder || input.name || input.id || 'Captcha',
                    value: String(input.value || ''),
                    clipRect,
                };
            }""",
        )
        if not info:
            self._last_detection = None
            return None

        self._last_clip_rect = info.get("clipRect")
        det = CaptchaDetectionResult(
            detected=True,
            provider=self.provider,
            challenge_type=ChallengeType.PORTAL_IMAGE_TEXT_INPUT,
            blocking=True,
            confidence=0.92 if info.get("hasVisualElement") else 0.82,
            selector=info.get("selector"),
            response_token_selector=info.get("selector"),
            is_visible=True,
            evidence=[
                f"Portal image/text CAPTCHA input detected ({info.get('label')})"
            ],
        )
        self._last_detection = det
        return det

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
                provider=self.provider,
                method_used=ResolutionMethod.HUMAN_IN_THE_LOOP_SNAPSHOT,
                message="No custom image/text CAPTCHA input detected.",
                challenge_disappeared=True,
            )
            self._last_outcome = outcome
            return outcome

        snap_dir = screenshot_dir or tempfile.gettempdir()
        os.makedirs(snap_dir, exist_ok=True)
        snap_path = os.path.join(snap_dir, f"captcha_snap_{uuid.uuid4().hex[:10]}.png")
        saved_snap: Optional[str] = None

        try:
            clip = getattr(self, "_last_clip_rect", None)
            if clip and hasattr(page, "screenshot"):
                await page.screenshot(path=snap_path, clip=clip)
                saved_snap = snap_path
            elif hasattr(page, "screenshot"):
                await page.screenshot(path=snap_path)
                saved_snap = snap_path
        except Exception as exc:
            logger.debug(f"Custom CAPTCHA snapshot fallback note: {exc}")
            try:
                if hasattr(page, "screenshot"):
                    await page.screenshot(path=snap_path)
                    saved_snap = snap_path
            except Exception:
                saved_snap = None

        payload = {
            "provider": self.provider.value,
            "challenge_type": det.challenge_type.value,
            "selector": det.selector,
            "snapshot_path": saved_snap,
            "message": "Captured portal CAPTCHA snapshot for human input.",
        }
        if hitl_callback is not None:
            res = hitl_callback(payload)
            if asyncio.iscoroutine(res):
                await res

        outcome = ResolutionOutcome(
            verified=False,
            state=VerificationState.AWAITING_HUMAN_VERIFICATION,
            provider=self.provider,
            method_used=ResolutionMethod.HUMAN_IN_THE_LOOP_SNAPSHOT,
            message="Waiting for human-provided CAPTCHA text from snapshot.",
            snapshot_path=saved_snap,
            details={"selector": det.selector},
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
        det = detection or self._last_detection
        selector = (det and det.selector) or 'input[name*="captcha" i], input[id*="captcha" i]'

        if human_input_provider is not None:
            try:
                maybe_code = human_input_provider()
                if asyncio.iscoroutine(maybe_code):
                    code = await asyncio.wait_for(maybe_code, timeout=max(1.0, float(timeout_seconds)))
                else:
                    code = maybe_code
                clean_code = str(code or "").strip()
                if clean_code:
                    loc = page.locator(selector).first
                    await loc.fill(clean_code)
            except asyncio.TimeoutError:
                outcome = ResolutionOutcome(
                    verified=False,
                    state=VerificationState.EXPIRED,
                    provider=self.provider,
                    method_used=ResolutionMethod.HUMAN_IN_THE_LOOP_SNAPSHOT,
                    message="Timed out waiting for human CAPTCHA text.",
                )
                self._last_outcome = outcome
                return outcome
            except Exception as exc:
                outcome = ResolutionOutcome(
                    verified=False,
                    state=VerificationState.VERIFICATION_FAILED,
                    provider=self.provider,
                    method_used=ResolutionMethod.HUMAN_IN_THE_LOOP_SNAPSHOT,
                    message=f"Failed to fill human CAPTCHA input cleanly: {exc}",
                )
                self._last_outcome = outcome
                return outcome

            verified = await self.verifyCompletion(page, det)
            outcome = ResolutionOutcome(
                verified=verified,
                state=VerificationState.VERIFIED_COMPLETE if verified else VerificationState.VERIFICATION_FAILED,
                provider=self.provider,
                method_used=ResolutionMethod.HUMAN_IN_THE_LOOP_SNAPSHOT,
                message=(
                    "Human-entered CAPTCHA text populated cleanly into live form."
                    if verified
                    else "CAPTCHA text field did not retain input value."
                ),
                token_present=verified,
                challenge_disappeared=False,
            )
            self._last_outcome = outcome
            return outcome

        return await super().waitForVerification(
            page=page,
            detection=det,
            timeout_seconds=timeout_seconds,
            human_input_provider=None,
            poll_interval_seconds=poll_interval_seconds,
        )

    async def verifyCompletion(
        self, page: Any, detection: Optional[CaptchaDetectionResult] = None
    ) -> bool:
        det = detection or self._last_detection
        selector = (det and det.selector) or 'input[name*="captcha" i], input[id*="captcha" i]'
        ok = await safe_page_evaluate(
            page,
            """(sel) => {
                const el = document.querySelector(sel);
                if (!el) return true; // CAPTCHA field removed/unlocked after successful submit
                const r = el.getBoundingClientRect();
                if (r.width === 0 && r.height === 0) return true;
                return String(el.value || '').trim().length >= 3;
            }""",
            selector,
        )
        return bool(ok)
