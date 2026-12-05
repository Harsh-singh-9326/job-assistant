from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Dict, List, Optional


class CaptchaProvider(str, Enum):
    RECAPTCHA_V2 = "recaptcha_v2"
    RECAPTCHA_V3 = "recaptcha_v3"
    RECAPTCHA_ENTERPRISE = "recaptcha_enterprise"
    CLOUDFLARE_TURNSTILE = "cloudflare_turnstile"
    HCAPTCHA = "hcaptcha"
    AWS_WAF = "aws_waf"
    GEETEST = "geetest"
    ARKOSE_FUNCAPTCHA = "arkose_funcaptcha"
    CUSTOM_IMAGE_TEXT = "custom_image_text"
    UNKNOWN = "unknown"


class ChallengeType(str, Enum):
    CHECKBOX_OR_INTERACTIVE_WIDGET = "checkbox_or_interactive_widget"
    IMAGE_SELECTION_GRID = "image_selection_grid"
    INVISIBLE_SCORE_BASED = "invisible_score_based"
    MANAGED_JS_INTERSTITIAL = "managed_js_interstitial"
    SLIDER_PUZZLE_OR_ICON = "slider_puzzle_or_icon"
    ROTATION_OR_GAMING_CHALLENGE = "rotation_or_gaming_challenge"
    PORTAL_IMAGE_TEXT_INPUT = "portal_image_text_input"
    AUDIO_ALTERNATIVE = "audio_alternative"


class ResolutionMethod(str, Enum):
    HUMAN_IN_THE_LOOP_BROWSER = "human_in_the_loop_browser"
    HUMAN_IN_THE_LOOP_SNAPSHOT = "human_in_the_loop_snapshot"
    AUTHORIZED_TEST_SITEKEY = "authorized_test_sitekey"
    PROVIDER_ACCESSIBILITY_PASS = "provider_accessibility_pass"
    NON_BLOCKING_SCORE_OBSERVE = "non_blocking_score_observe"
    UNSUPPORTED_AUTOMATED_BYPASS = "unsupported_automated_bypass"


class VerificationState(str, Enum):
    NOT_DETECTED = "not_detected"
    DETECTED_BLOCKING = "detected_blocking"
    DETECTED_NON_BLOCKING = "detected_non_blocking"
    AWAITING_HUMAN_VERIFICATION = "awaiting_human_verification"
    VERIFIED_COMPLETE = "verified_complete"
    VERIFICATION_FAILED = "verification_failed"
    EXPIRED = "expired"


@dataclass
class CaptchaDetectionResult:
    detected: bool
    provider: CaptchaProvider
    challenge_type: ChallengeType
    blocking: bool
    confidence: float
    sitekey: Optional[str] = None
    action: Optional[str] = None
    selector: Optional[str] = None
    response_token_selector: Optional[str] = None
    iframe_src: Optional[str] = None
    evidence: List[str] = field(default_factory=list)
    test_sitekey_matched: bool = False
    is_visible: bool = True
    detected_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data["provider"] = self.provider.value
        data["challenge_type"] = self.challenge_type.value
        return data


@dataclass
class ChallengeClassification:
    provider: CaptchaProvider
    challenge_type: ChallengeType
    is_blocking: bool
    requires_human_action: bool
    authorized_automation_available: bool
    accessibility_options: List[str] = field(default_factory=list)
    browser_compatibility: str = "Chromium, Firefox, WebKit (modern standards-compliant browsers)"
    limitations: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data["provider"] = self.provider.value
        data["challenge_type"] = self.challenge_type.value
        return data


@dataclass
class ResolutionOutcome:
    verified: bool
    state: VerificationState
    provider: CaptchaProvider
    method_used: ResolutionMethod
    message: str
    challenge_disappeared: bool = False
    token_present: bool = False
    form_state_intact: bool = True
    snapshot_path: Optional[str] = None
    session_id: Optional[str] = None
    details: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data["state"] = self.state.value
        data["provider"] = self.provider.value
        data["method_used"] = self.method_used.value
        return data


@dataclass
class CaptchaStatusReport:
    provider: CaptchaProvider
    state: VerificationState
    blocking: bool
    supported_methods: List[ResolutionMethod]
    verified: bool
    summary: str
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data["provider"] = self.provider.value
        data["state"] = self.state.value
        data["supported_methods"] = [m.value for m in self.supported_methods]
        return data


class CaptchaAdapter(ABC):
    """
    Modular contract for provider-specific CAPTCHA detection, classification,
    and authorized human-in-the-loop / sandbox verification.
    Never implements automated bypasses or OCR solving of third-party challenges.
    """

    provider: CaptchaProvider = CaptchaProvider.UNKNOWN

    def __init__(self) -> None:
        self._last_detection: Optional[CaptchaDetectionResult] = None
        self._last_outcome: Optional[ResolutionOutcome] = None

    @abstractmethod
    async def detect(self, page: Any) -> Optional[CaptchaDetectionResult]:
        """Inspects DOM, scripts, and iframes without mutating or refreshing the page."""

    def identifyProvider(self) -> CaptchaProvider:
        return self.provider

    @abstractmethod
    def classifyChallenge(
        self, detection: Optional[CaptchaDetectionResult] = None
    ) -> ChallengeClassification:
        """Returns challenge subtype, blocking impact, accessibility options, and limitations."""

    @abstractmethod
    def getSupportedResolutionMethods(
        self, detection: Optional[CaptchaDetectionResult] = None
    ) -> List[ResolutionMethod]:
        """Lists strictly authorized verification pathways supported for this provider."""

    @abstractmethod
    async def requestAuthorizedVerification(
        self,
        page: Any,
        detection: Optional[CaptchaDetectionResult] = None,
        hitl_callback: Optional[Callable[[Dict[str, Any]], Any]] = None,
        screenshot_dir: Optional[str] = None,
    ) -> ResolutionOutcome:
        """
        Initiates an authorized resolution flow:
        - Captures context/snapshot for the human user (HITL) when human interaction is required.
        - Validates official provider test/sandbox keys in controlled test environments.
        - Never bypasses, clicks through, computes Proof-of-Work, or OCR-cracks third-party gates.
        """

    @abstractmethod
    async def waitForVerification(
        self,
        page: Any,
        detection: Optional[CaptchaDetectionResult] = None,
        timeout_seconds: float = 180.0,
        human_input_provider: Optional[Callable[[], Any]] = None,
    ) -> ResolutionOutcome:
        """
        Waits for authorized completion (e.g., user completing the widget in a visible UI
        or supplying HITL characters via callback) without refreshing the form.
        """

    @abstractmethod
    async def verifyCompletion(
        self,
        page: Any,
        detection: Optional[CaptchaDetectionResult] = None,
    ) -> bool:
        """
        Positively verifies completion in the live DOM (response token present and/or
        blocking challenge disappeared). Never claims solved without verification.
        """

    def reportStatus(self) -> CaptchaStatusReport:
        detection = self._last_detection
        outcome = self._last_outcome
        state = (
            outcome.state
            if outcome
            else (
                VerificationState.DETECTED_BLOCKING
                if (detection and detection.blocking)
                else (
                    VerificationState.DETECTED_NON_BLOCKING
                    if detection
                    else VerificationState.NOT_DETECTED
                )
            )
        )
        return CaptchaStatusReport(
            provider=self.identifyProvider(),
            state=state,
            blocking=bool(detection.blocking) if detection else False,
            supported_methods=self.getSupportedResolutionMethods(detection),
            verified=bool(outcome.verified) if outcome else False,
            summary=outcome.message if outcome else (
                f"Detected {self.identifyProvider().value} ({detection.challenge_type.value})"
                if detection
                else f"No {self.identifyProvider().value} challenge detected"
            ),
            metadata={
                "detection": detection.to_dict() if detection else None,
                "outcome": outcome.to_dict() if outcome else None,
            },
        )
