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


class AwsWafCaptchaAdapter(BaseInteractiveProviderAdapter):
    provider = CaptchaProvider.AWS_WAF
    accessibility_notes = [
        "AWS WAF CAPTCHA includes a built-in audio challenge alternative for accessibility."
    ]
    provider_limitations = [
        "Enforces cryptographic AWS WAF token cookies (`aws-waf-token`) bound to challenge completion.",
        "Automated bypass or puzzle solving is unsupported; requires human completion in browser."
    ]

    def getSupportedResolutionMethods(
        self, detection: Optional[CaptchaDetectionResult] = None
    ) -> List[ResolutionMethod]:
        return [ResolutionMethod.HUMAN_IN_THE_LOOP_BROWSER]

    async def detect(self, page: Any) -> Optional[CaptchaDetectionResult]:
        info = await safe_page_evaluate(
            page,
            """() => {
                const scripts = Array.from(document.querySelectorAll('script[src]')).map(s => (s.src || '').toLowerCase());
                const wafScript = scripts.find(s => s.includes('awswaf.com') || s.includes('captcha.awswaf'));
                const container = document.querySelector('#captcha-container, awswaf-captcha, [id*="aws-waf-captcha" i]');
                const bodyText = (document.body ? document.body.innerText : '').toLowerCase();
                const textSignal = bodyText.includes('confirm you are human') && Boolean(wafScript || container);
                if (!wafScript && !container && !textSignal) return null;

                return {
                    selector: container ? (container.id ? `#${container.id}` : 'awswaf-captcha') : 'script[src*="awswaf"]',
                    visible: Boolean(container || textSignal),
                };
            }""",
        )
        if not info:
            self._last_detection = None
            return None

        det = CaptchaDetectionResult(
            detected=True,
            provider=self.provider,
            challenge_type=ChallengeType.MANAGED_JS_INTERSTITIAL,
            blocking=True,
            confidence=0.93,
            selector=info.get("selector"),
            is_visible=bool(info.get("visible")),
            evidence=["AWS WAF CAPTCHA script or container detected"],
        )
        self._last_detection = det
        return det

    async def verifyCompletion(
        self, page: Any, detection: Optional[CaptchaDetectionResult] = None
    ) -> bool:
        ok = await safe_page_evaluate(
            page,
            """() => {
                const c = document.querySelector('#captcha-container, awswaf-captcha, [id*="aws-waf-captcha" i]');
                if (c) {
                    const r = c.getBoundingClientRect();
                    const st = window.getComputedStyle(c);
                    if (r.width > 20 && r.height > 20 && st.display !== 'none' && st.visibility !== 'hidden') {
                        return false;
                    }
                }
                return document.cookie.includes('aws-waf-token') || Boolean(document.querySelector('form'));
            }""",
        )
        return bool(ok)
