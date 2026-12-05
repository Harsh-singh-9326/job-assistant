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

TURNSTILE_TEST_SITEKEYS = {
    "1x00000000000000000000AA",  # Always passes (visible test key)
    "2x00000000000000000000AB",  # Always blocks (visible test key)
    "3x00000000000000000000FF",  # Forces interactive challenge (test key)
    "1x00000000000000000000BB",  # Always passes (invisible test key)
}


class TurnstileAdapter(BaseInteractiveProviderAdapter):
    provider = CaptchaProvider.CLOUDFLARE_TURNSTILE
    official_test_sitekeys = TURNSTILE_TEST_SITEKEYS
    accessibility_notes = [
        "Turnstile aims to minimize visual puzzles using non-interactive TLS/JS telemetry when allowed.",
        "Supports Apple Private Access Tokens / Chrome Privacy Sandbox tokens on supported devices.",
    ]
    provider_limitations = [
        "Managed Cloudflare interstitials ('Just a moment...') and interactive Turnstile checkboxes block headless automation.",
        "No authorized automated bypass exists for third-party sites; interactive verification must be completed by the human user.",
    ]

    def getSupportedResolutionMethods(
        self, detection: Optional[CaptchaDetectionResult] = None
    ) -> List[ResolutionMethod]:
        methods = [ResolutionMethod.HUMAN_IN_THE_LOOP_BROWSER]
        if detection and detection.test_sitekey_matched:
            methods.insert(0, ResolutionMethod.AUTHORIZED_TEST_SITEKEY)
        return methods

    async def detect(self, page: Any) -> Optional[CaptchaDetectionResult]:
        info = await safe_page_evaluate(
            page,
            """() => {
                const title = (document.title || '').toLowerCase();
                const bodyText = (document.body ? document.body.innerText : '').toLowerCase();
                const interstitial = (
                    title.includes('just a moment')
                    || bodyText.includes('verify you are human')
                    || bodyText.includes('checking if the site connection is secure')
                    || Boolean(document.querySelector('#challenge-running, #challenge-stage, form[action*="__cf_chl"]'))
                );
                const widget = document.querySelector('.cf-turnstile[data-sitekey], .cf-turnstile');
                const tsIframe = Array.from(document.querySelectorAll('iframe')).find(f =>
                    (f.getAttribute('src') || '').toLowerCase().includes('challenges.cloudflare.com/turnstile')
                );
                const tsScript = Array.from(document.querySelectorAll('script[src]')).some(s =>
                    (s.src || '').toLowerCase().includes('challenges.cloudflare.com/turnstile')
                );
                const respInput = document.querySelector('input[name="cf-turnstile-response"]');

                if (!interstitial && !widget && !tsIframe && !tsScript && !respInput) return null;

                return {
                    interstitial,
                    sitekey: widget ? widget.getAttribute('data-sitekey') : null,
                    iframe_src: tsIframe ? tsIframe.getAttribute('src') : null,
                    selector: widget ? '.cf-turnstile' : (tsIframe ? 'iframe[src*="turnstile"]' : '#challenge-stage'),
                    visible: Boolean(interstitial || widget || tsIframe),
                };
            }""",
        )
        if not info:
            self._last_detection = None
            return None

        sitekey = info.get("sitekey")
        c_type = (
            ChallengeType.MANAGED_JS_INTERSTITIAL
            if info.get("interstitial")
            else ChallengeType.CHECKBOX_OR_INTERACTIVE_WIDGET
        )
        det = CaptchaDetectionResult(
            detected=True,
            provider=self.provider,
            challenge_type=c_type,
            blocking=True,
            confidence=0.96 if info.get("interstitial") or info.get("iframe_src") else 0.9,
            sitekey=sitekey,
            selector=info.get("selector"),
            response_token_selector='input[name="cf-turnstile-response"]',
            iframe_src=info.get("iframe_src"),
            test_sitekey_matched=(sitekey in TURNSTILE_TEST_SITEKEYS) if sitekey else False,
            is_visible=bool(info.get("visible")),
            evidence=[
                "Cloudflare managed challenge interstitial"
                if info.get("interstitial")
                else "Cloudflare Turnstile widget/script present"
            ],
        )
        self._last_detection = det
        return det

    async def verifyCompletion(
        self, page: Any, detection: Optional[CaptchaDetectionResult] = None
    ) -> bool:
        ok = await safe_page_evaluate(
            page,
            """() => {
                const title = (document.title || '').toLowerCase();
                const bodyText = (document.body ? document.body.innerText : '').toLowerCase();
                const stillInterstitial = (
                    title.includes('just a moment')
                    || bodyText.includes('verify you are human')
                    || Boolean(document.querySelector('#challenge-stage'))
                );
                if (stillInterstitial) return false;
                const resp = document.querySelector('input[name="cf-turnstile-response"]');
                if (resp) {
                    return String(resp.value || '').trim().length > 8;
                }
                // Managed interstitial disappeared and form controls exist
                return Boolean(document.querySelector('form, input'));
            }""",
        )
        return bool(ok)
