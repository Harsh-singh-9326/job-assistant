from typing import Any, List, Optional, Tuple

from app.services.captcha.base import CaptchaAdapter, CaptchaDetectionResult, CaptchaProvider
from app.services.captcha.providers import (
    ArkoseFunCaptchaAdapter,
    AwsWafCaptchaAdapter,
    CustomImageCaptchaAdapter,
    GeeTestAdapter,
    HCaptchaAdapter,
    RecaptchaEnterpriseAdapter,
    RecaptchaV2Adapter,
    RecaptchaV3Adapter,
    TurnstileAdapter,
)


class CaptchaDetector:
    """
    Non-intrusive DOM & frame detector scanning for supported CAPTCHA providers
    without modifying page inputs, triggering reloads, or interrupting active forms.
    """

    def __init__(self, adapters: Optional[List[CaptchaAdapter]] = None) -> None:
        self.adapters: List[CaptchaAdapter] = adapters or [
            RecaptchaEnterpriseAdapter(),
            RecaptchaV2Adapter(),
            RecaptchaV3Adapter(),
            TurnstileAdapter(),
            HCaptchaAdapter(),
            AwsWafCaptchaAdapter(),
            GeeTestAdapter(),
            ArkoseFunCaptchaAdapter(),
            CustomImageCaptchaAdapter(),
        ]

    def register_adapter(self, adapter: CaptchaAdapter, priority_front: bool = False) -> None:
        if priority_front:
            self.adapters.insert(0, adapter)
        else:
            self.adapters.append(adapter)

    def get_adapter(self, provider: CaptchaProvider) -> Optional[CaptchaAdapter]:
        for adapter in self.adapters:
            if adapter.identifyProvider() == provider:
                return adapter
        return None

    async def scan_all(self, page: Any) -> List[Tuple[CaptchaAdapter, CaptchaDetectionResult]]:
        """Runs all provider detectors across the page and child frames if present."""
        findings: List[Tuple[CaptchaAdapter, CaptchaDetectionResult]] = []
        scopes = [page]
        if hasattr(page, "frames"):
            try:
                for f in page.frames:
                    if f != getattr(page, "main_frame", None) and f not in scopes:
                        scopes.append(f)
            except Exception:
                pass

        seen_providers = set()
        for scope in scopes:
            for adapter in self.adapters:
                if adapter.identifyProvider() in seen_providers:
                    continue
                det = await adapter.detect(scope)
                if det and det.detected:
                    seen_providers.add(det.provider)
                    findings.append((adapter, det))

        # Prioritize blocking challenges ahead of passive score-only badges
        findings.sort(
            key=lambda item: (1 if item[1].blocking else 0, item[1].confidence),
            reverse=True,
        )
        return findings

    async def detect_primary(
        self, page: Any
    ) -> Optional[Tuple[CaptchaAdapter, CaptchaDetectionResult]]:
        findings = await self.scan_all(page)
        return findings[0] if findings else None
