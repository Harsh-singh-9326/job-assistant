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

GOOGLE_RECAPTCHA_V2_TEST_KEY = "6LeIxAcTAAAAAJcZVRqyHh71UMIEGNQ_MXjiZKhI"


class RecaptchaV2Adapter(BaseInteractiveProviderAdapter):
    provider = CaptchaProvider.RECAPTCHA_V2
    official_test_sitekeys = {GOOGLE_RECAPTCHA_V2_TEST_KEY}
    accessibility_notes = [
        "Built-in audio challenge toggle for visually impaired human users.",
        "Cookie-based Google session continuity can reduce interactive challenges for signed-in humans.",
    ]
    provider_limitations = [
        "No authorized automated solving API exists for third-party applicants.",
        "Requires genuine human interaction via visible browser when an interactive image/audio grid renders.",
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
                const scripts = Array.from(document.querySelectorAll('script[src]')).map(s => (s.src || '').toLowerCase());
                const isEnterprise = scripts.some(s => s.includes('recaptcha/enterprise.js'));
                if (isEnterprise) return null;

                const widget = document.querySelector('.g-recaptcha[data-sitekey], [data-sitekey].g-recaptcha');
                const iframes = Array.from(document.querySelectorAll('iframe'));
                const v2Iframe = iframes.find(f => {
                    const src = (f.getAttribute('src') || '').toLowerCase();
                    const title = (f.getAttribute('title') || '').toLowerCase();
                    return src.includes('recaptcha/api2') || title.includes('recaptcha');
                });
                const bframe = iframes.find(f => {
                    const src = (f.getAttribute('src') || '').toLowerCase();
                    const title = (f.getAttribute('title') || '').toLowerCase();
                    const r = f.getBoundingClientRect();
                    return (src.includes('recaptcha/api2/bframe') || title.includes('recaptcha challenge')) && r.width > 40 && r.height > 40;
                });
                const respEl = document.querySelector('textarea[name="g-recaptcha-response"], #g-recaptcha-response');
                const v2Script = scripts.some(s => s.includes('recaptcha/api.js') && !s.includes('render=6'));

                if (!widget && !v2Iframe && !bframe && !(respEl && v2Script)) return null;

                const sitekey = (widget && widget.getAttribute('data-sitekey')) || '';
                const size = (widget && (widget.getAttribute('data-size') || '').toLowerCase()) || 'normal';
                const challengeType = bframe
                    ? 'image_selection_grid'
                    : (size === 'invisible' ? 'invisible_score_based' : 'checkbox_or_interactive_widget');

                return {
                    sitekey: sitekey || null,
                    iframe_src: (bframe || v2Iframe)?.getAttribute('src') || null,
                    selector: widget ? '.g-recaptcha' : (v2Iframe ? 'iframe[src*="recaptcha"]' : '#g-recaptcha-response'),
                    response_token_selector: 'textarea[name="g-recaptcha-response"], #g-recaptcha-response',
                    challenge_type: challengeType,
                    visible: Boolean(bframe || (widget && widget.getBoundingClientRect().height > 0) || v2Iframe),
                };
            }""",
        )
        if not info:
            self._last_detection = None
            return None

        sitekey = info.get("sitekey")
        c_type = ChallengeType(info.get("challenge_type") or ChallengeType.CHECKBOX_OR_INTERACTIVE_WIDGET.value)
        det = CaptchaDetectionResult(
            detected=True,
            provider=self.provider,
            challenge_type=c_type,
            blocking=c_type != ChallengeType.INVISIBLE_SCORE_BASED or bool(info.get("visible")),
            confidence=0.95,
            sitekey=sitekey,
            selector=info.get("selector"),
            response_token_selector=info.get("response_token_selector"),
            iframe_src=info.get("iframe_src"),
            test_sitekey_matched=(sitekey == GOOGLE_RECAPTCHA_V2_TEST_KEY),
            is_visible=bool(info.get("visible")),
            evidence=["Google reCAPTCHA v2 widget/iframe present"],
        )
        self._last_detection = det
        return det

    async def verifyCompletion(
        self, page: Any, detection: Optional[CaptchaDetectionResult] = None
    ) -> bool:
        ok = await safe_page_evaluate(
            page,
            """() => {
                const tokenEl = document.querySelector('textarea[name="g-recaptcha-response"], #g-recaptcha-response');
                const hasToken = Boolean(tokenEl && String(tokenEl.value || '').trim().length > 10);
                const challengeOpen = Array.from(document.querySelectorAll('iframe')).some(f => {
                    const src = (f.getAttribute('src') || '').toLowerCase();
                    const title = (f.getAttribute('title') || '').toLowerCase();
                    if (!(src.includes('bframe') || title.includes('recaptcha challenge'))) return false;
                    const r = f.getBoundingClientRect();
                    const st = window.getComputedStyle(f);
                    return r.width > 40 && r.height > 40 && st.display !== 'none' && st.visibility !== 'hidden';
                });
                return hasToken && !challengeOpen;
            }""",
        )
        return bool(ok)


class RecaptchaV3Adapter(BaseInteractiveProviderAdapter):
    provider = CaptchaProvider.RECAPTCHA_V3
    accessibility_notes = [
        "No UI interaction required from users; runs passive behavioral telemetry in the background."
    ]
    provider_limitations = [
        "Score is evaluated server-side by the target site after grecaptcha.execute(sitekey, {action}).",
        "Automated clients may receive low scores and get downgraded to a step-up v2 challenge or server block.",
    ]

    def getSupportedResolutionMethods(
        self, detection: Optional[CaptchaDetectionResult] = None
    ) -> List[ResolutionMethod]:
        return [ResolutionMethod.NON_BLOCKING_SCORE_OBSERVE]

    async def detect(self, page: Any) -> Optional[CaptchaDetectionResult]:
        info = await safe_page_evaluate(
            page,
            r"""() => {
                const scripts = Array.from(document.querySelectorAll('script[src]')).map(s => s.src || '');
                const v3Script = scripts.find(s => /recaptcha\/api\.js\?.*render=(?!explicit)/i.test(s));
                const badge = document.querySelector('.grecaptcha-badge');
                if (!v3Script && !badge) return null;
                let sitekey = null;
                if (v3Script) {
                    const m = v3Script.match(/render=([^&]+)/i);
                    if (m) sitekey = m[1];
                }
                return {
                    sitekey,
                    selector: badge ? '.grecaptcha-badge' : 'script[src*="recaptcha/api.js"]',
                    visible: Boolean(badge),
                };
            }""",
        )
        if not info:
            self._last_detection = None
            return None

        det = CaptchaDetectionResult(
            detected=True,
            provider=self.provider,
            challenge_type=ChallengeType.INVISIBLE_SCORE_BASED,
            blocking=False,
            confidence=0.9,
            sitekey=info.get("sitekey"),
            selector=info.get("selector"),
            response_token_selector='textarea[name="g-recaptcha-response"]',
            is_visible=bool(info.get("visible")),
            evidence=["Google reCAPTCHA v3 render script or badge detected"],
        )
        self._last_detection = det
        return det

    async def verifyCompletion(
        self, page: Any, detection: Optional[CaptchaDetectionResult] = None
    ) -> bool:
        # Score-based v3 generates its token dynamically on form submit handler execution.
        present = await safe_page_evaluate(
            page,
            """() => {
                const el = document.querySelector('textarea[name="g-recaptcha-response"], input[name="g-recaptcha-response"]');
                if (el && String(el.value || '').trim().length > 10) return true;
                return Boolean(window.grecaptcha || document.querySelector('.grecaptcha-badge'));
            }""",
        )
        return bool(present)


class RecaptchaEnterpriseAdapter(BaseInteractiveProviderAdapter):
    provider = CaptchaProvider.RECAPTCHA_ENTERPRISE
    accessibility_notes = [
        "Supports visual/audio step-up challenges cleanly via Google's Enterprise widget when rendered."
    ]
    provider_limitations = [
        "Server-side CreateAssessment validation requires site owner Google Cloud credentials.",
        "Interactive challenges triggered by risk thresholds require direct human completion.",
    ]

    def getSupportedResolutionMethods(
        self, detection: Optional[CaptchaDetectionResult] = None
    ) -> List[ResolutionMethod]:
        if detection and not detection.blocking:
            return [ResolutionMethod.NON_BLOCKING_SCORE_OBSERVE, ResolutionMethod.HUMAN_IN_THE_LOOP_BROWSER]
        return [ResolutionMethod.HUMAN_IN_THE_LOOP_BROWSER]

    async def detect(self, page: Any) -> Optional[CaptchaDetectionResult]:
        info = await safe_page_evaluate(
            page,
            """() => {
                const scripts = Array.from(document.querySelectorAll('script[src]')).map(s => s.src || '');
                const entScript = scripts.find(s => s.toLowerCase().includes('recaptcha/enterprise.js'));
                const entIframe = Array.from(document.querySelectorAll('iframe')).find(f =>
                    (f.getAttribute('src') || '').toLowerCase().includes('recaptcha/enterprise')
                );
                if (!entScript && !entIframe) return null;

                let sitekey = null;
                const w = document.querySelector('.g-recaptcha[data-sitekey]');
                if (w) sitekey = w.getAttribute('data-sitekey');
                else if (entScript) {
                    const m = entScript.match(/render=([^&]+)/i);
                    if (m && m[1].toLowerCase() !== 'explicit') sitekey = m[1];
                }
                const visibleChallenge = Array.from(document.querySelectorAll('iframe')).some(f => {
                    const src = (f.getAttribute('src') || '').toLowerCase();
                    const r = f.getBoundingClientRect();
                    return src.includes('recaptcha/enterprise') && r.width > 40 && r.height > 40;
                });
                return {
                    sitekey,
                    visibleChallenge,
                    iframe_src: entIframe?.getAttribute('src') || null,
                    selector: w ? '.g-recaptcha' : 'script[src*="recaptcha/enterprise.js"]',
                };
            }""",
        )
        if not info:
            self._last_detection = None
            return None

        blocking = bool(info.get("visibleChallenge"))
        det = CaptchaDetectionResult(
            detected=True,
            provider=self.provider,
            challenge_type=(
                ChallengeType.CHECKBOX_OR_INTERACTIVE_WIDGET
                if blocking
                else ChallengeType.INVISIBLE_SCORE_BASED
            ),
            blocking=blocking,
            confidence=0.94,
            sitekey=info.get("sitekey"),
            selector=info.get("selector"),
            response_token_selector='textarea[name="g-recaptcha-response"]',
            iframe_src=info.get("iframe_src"),
            is_visible=blocking,
            evidence=["Google reCAPTCHA Enterprise script/iframe detected"],
        )
        self._last_detection = det
        return det

    async def verifyCompletion(
        self, page: Any, detection: Optional[CaptchaDetectionResult] = None
    ) -> bool:
        det = detection or self._last_detection
        if det and not det.blocking:
            return True
        ok = await safe_page_evaluate(
            page,
            """() => {
                const tokenEl = document.querySelector('textarea[name="g-recaptcha-response"]');
                const hasToken = Boolean(tokenEl && String(tokenEl.value || '').trim().length > 10);
                const openChallenge = Array.from(document.querySelectorAll('iframe')).some(f => {
                    const src = (f.getAttribute('src') || '').toLowerCase();
                    const r = f.getBoundingClientRect();
                    return src.includes('recaptcha/enterprise/bframe') && r.width > 40 && r.height > 40;
                });
                return hasToken && !openChallenge;
            }""",
        )
        return bool(ok)
