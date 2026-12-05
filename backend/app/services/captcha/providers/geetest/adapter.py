from typing import Any, List, Optional

from app.services.captcha.base import (
    CaptchaDetectionResult,
    CaptchaProvider,
    ChallengeType,
    ResolutionMethod,
)
from app.services.captcha.providers.common import (
    BaseInteractiveProviderAdapter,
    safe_page_evaluate,
)


class GeeTestAdapter(BaseInteractiveProviderAdapter):
    provider = CaptchaProvider.GEETEST
    accessibility_notes = [
        "Provides keyboard focus navigation for v4 widgets and alternative verification modes."
    ]
    provider_limitations = [
        "Behavioral trajectory verification rejects synthetic linear slider dragging.",
        "No authorized automated solver API exists; requires human user interaction."
    ]

    def getSupportedResolutionMethods(
        self, detection: Optional[CaptchaDetectionResult] = None
    ) -> List[ResolutionMethod]:
        return [ResolutionMethod.HUMAN_IN_THE_LOOP_BROWSER]

    async def detect(self, page: Any) -> Optional[CaptchaDetectionResult]:
        info = await safe_page_evaluate(
            page,
            """() => {
                const holder = document.querySelector('.geetest_holder, .geetest_box, [class*="geetest_wrap" i]');
                const gtScript = Array.from(document.querySelectorAll('script[src]')).some(s => {
                    const src = (s.src || '').toLowerCase();
                    return src.includes('geetest.com') || src.includes('/gt.js') || src.includes('/gt4.js');
                });
                const validateInput = document.querySelector('input[name="geetest_validate"], input[name="captcha_output"]');
                if (!holder && !gtScript && !validateInput) return null;

                return {
                    selector: holder ? '.geetest_holder, .geetest_box' : 'input[name="geetest_validate"], input[name="captcha_output"]',
                    visible: Boolean(holder && holder.getBoundingClientRect().height > 0),
                };
            }""",
        )
        if not info:
            self._last_detection = None
            return None

        det = CaptchaDetectionResult(
            detected=True,
            provider=self.provider,
            challenge_type=ChallengeType.SLIDER_PUZZLE_OR_ICON,
            blocking=True,
            confidence=0.92,
            selector=info.get("selector"),
            response_token_selector='input[name="geetest_validate"], input[name="captcha_output"]',
            is_visible=bool(info.get("visible")),
            evidence=["GeeTest holder or gt.js/gt4.js detected"],
        )
        self._last_detection = det
        return det

    async def verifyCompletion(
        self, page: Any, detection: Optional[CaptchaDetectionResult] = None
    ) -> bool:
        ok = await safe_page_evaluate(
            page,
            """() => {
                const v3 = document.querySelector('input[name="geetest_validate"]');
                const v4 = document.querySelector('input[name="captcha_output"]');
                const hasToken = Boolean(
                    (v3 && String(v3.value || '').trim().length > 8)
                    || (v4 && String(v4.value || '').trim().length > 8)
                );
                const popup = document.querySelector('.geetest_popup_wrap');
                const popupVisible = popup ? window.getComputedStyle(popup).display !== 'none' : false;
                return hasToken && !popupVisible;
            }""",
        )
        return bool(ok)
