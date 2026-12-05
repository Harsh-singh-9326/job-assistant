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


class ArkoseFunCaptchaAdapter(BaseInteractiveProviderAdapter):
    provider = CaptchaProvider.ARKOSE_FUNCAPTCHA
    accessibility_notes = [
        "Arkose MatchKey provides an audio challenge alternative for visually impaired users."
    ]
    provider_limitations = [
        "Interactive multi-step 3D/spatial rotation puzzles resist automated solving.",
        "Requires direct human completion or legitimate audio accessibility flow by the user."
    ]

    def getSupportedResolutionMethods(
        self, detection: Optional[CaptchaDetectionResult] = None
    ) -> List[ResolutionMethod]:
        return [
            ResolutionMethod.HUMAN_IN_THE_LOOP_BROWSER,
            ResolutionMethod.PROVIDER_ACCESSIBILITY_PASS,
        ]

    async def detect(self, page: Any) -> Optional[CaptchaDetectionResult]:
        info = await safe_page_evaluate(
            page,
            """() => {
                const arkIframe = Array.from(document.querySelectorAll('iframe')).find(f => {
                    const src = (f.getAttribute('src') || '').toLowerCase();
                    return src.includes('arkoselabs.com') || src.includes('funcaptcha.com');
                });
                const arkScript = Array.from(document.querySelectorAll('script[src]')).some(s => {
                    const src = (s.src || '').toLowerCase();
                    return src.includes('arkoselabs.com') || src.includes('funcaptcha.com');
                });
                const fcContainer = document.querySelector('#FunCaptcha, [data-pkey], input[name="fc-token"], input[name="FunCaptcha-Token"]');
                if (!arkIframe && !arkScript && !fcContainer) return null;

                return {
                    sitekey: fcContainer ? fcContainer.getAttribute('data-pkey') : null,
                    iframe_src: arkIframe ? arkIframe.getAttribute('src') : null,
                    selector: arkIframe ? 'iframe[src*="arkoselabs"], iframe[src*="funcaptcha"]' : '#FunCaptcha',
                    visible: Boolean(arkIframe || fcContainer),
                };
            }""",
        )
        if not info:
            self._last_detection = None
            return None

        det = CaptchaDetectionResult(
            detected=True,
            provider=self.provider,
            challenge_type=ChallengeType.ROTATION_OR_GAMING_CHALLENGE,
            blocking=True,
            confidence=0.94,
            sitekey=info.get("sitekey"),
            selector=info.get("selector"),
            response_token_selector='input[name="fc-token"], input[name="FunCaptcha-Token"]',
            iframe_src=info.get("iframe_src"),
            is_visible=bool(info.get("visible")),
            evidence=["Arkose Labs / FunCaptcha iframe or container detected"],
        )
        self._last_detection = det
        return det

    async def verifyCompletion(
        self, page: Any, detection: Optional[CaptchaDetectionResult] = None
    ) -> bool:
        ok = await safe_page_evaluate(
            page,
            """() => {
                const fc = document.querySelector('input[name="fc-token"], input[name="FunCaptcha-Token"]');
                return Boolean(fc && String(fc.value || '').trim().length > 10);
            }""",
        )
        return bool(ok)
