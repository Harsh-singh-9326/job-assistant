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

HCAPTCHA_TEST_SITEKEYS = {
    "10000000-ffff-ffff-ffff-000000000001",  # Official Publisher Test Key
    "20000000-ffff-ffff-ffff-000000000002",  # Enterprise Safe End User test key
}


class HCaptchaAdapter(BaseInteractiveProviderAdapter):
    provider = CaptchaProvider.HCAPTCHA
    official_test_sitekeys = HCAPTCHA_TEST_SITEKEYS
    accessibility_notes = [
        "Supports official hCaptcha Accessibility Pass (hc_accessibility cookie registered by a human user).",
        "Supports text-based accessibility questions inside the Accessibility mode."
    ]
    provider_limitations = [
        "No authorized automated solver API exists for third-party applicants.",
        "Visual image classification puzzles require human completion or a user's valid accessibility session."
    ]

    def getSupportedResolutionMethods(
        self, detection: Optional[CaptchaDetectionResult] = None
    ) -> List[ResolutionMethod]:
        methods = [
            ResolutionMethod.HUMAN_IN_THE_LOOP_BROWSER,
            ResolutionMethod.PROVIDER_ACCESSIBILITY_PASS,
        ]
        if detection and detection.test_sitekey_matched:
            methods.insert(0, ResolutionMethod.AUTHORIZED_TEST_SITEKEY)
        return methods

    async def detect(self, page: Any) -> Optional[CaptchaDetectionResult]:
        info = await safe_page_evaluate(
            page,
            """() => {
                const widget = document.querySelector('.h-captcha[data-sitekey], .h-captcha');
                const hIframe = Array.from(document.querySelectorAll('iframe')).find(f =>
                    (f.getAttribute('src') || '').toLowerCase().includes('hcaptcha.com')
                );
                const hScript = Array.from(document.querySelectorAll('script[src]')).some(s =>
                    (s.src || '').toLowerCase().includes('hcaptcha.com/1/api.js')
                );
                const resp = document.querySelector('textarea[name="h-captcha-response"], [name="g-recaptcha-response"][data-hcaptcha-response]');
                if (!widget && !hIframe && !hScript && !resp) return null;

                return {
                    sitekey: widget ? widget.getAttribute('data-sitekey') : null,
                    iframe_src: hIframe ? hIframe.getAttribute('src') : null,
                    selector: widget ? '.h-captcha' : 'iframe[src*="hcaptcha"]',
                    visible: Boolean(widget || hIframe),
                };
            }""",
        )
        if not info:
            self._last_detection = None
            return None

        sitekey = info.get("sitekey")
        det = CaptchaDetectionResult(
            detected=True,
            provider=self.provider,
            challenge_type=ChallengeType.IMAGE_SELECTION_GRID,
            blocking=True,
            confidence=0.95,
            sitekey=sitekey,
            selector=info.get("selector"),
            response_token_selector='textarea[name="h-captcha-response"]',
            iframe_src=info.get("iframe_src"),
            test_sitekey_matched=(sitekey in HCAPTCHA_TEST_SITEKEYS) if sitekey else False,
            is_visible=bool(info.get("visible")),
            evidence=["hCaptcha widget/iframe/script present"],
        )
        self._last_detection = det
        return det

    async def verifyCompletion(
        self, page: Any, detection: Optional[CaptchaDetectionResult] = None
    ) -> bool:
        ok = await safe_page_evaluate(
            page,
            """() => {
                const resp = document.querySelector('textarea[name="h-captcha-response"]');
                const hasToken = Boolean(resp && String(resp.value || '').trim().length > 10);
                const challengeVisible = Array.from(document.querySelectorAll('iframe')).some(f => {
                    const src = (f.getAttribute('src') || '').toLowerCase();
                    if (!src.includes('hcaptcha') || !src.includes('challenge')) return false;
                    const r = f.getBoundingClientRect();
                    const st = window.getComputedStyle(f);
                    return r.width > 60 && r.height > 60 && st.display !== 'none' && st.visibility !== 'hidden';
                });
                return hasToken && !challengeVisible;
            }""",
        )
        return bool(ok)
