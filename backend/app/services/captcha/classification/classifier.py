from dataclasses import asdict, dataclass
from enum import Enum
from typing import Any, Dict, Optional

from app.services.captcha.base import (
    CaptchaAdapter,
    CaptchaDetectionResult,
    ChallengeClassification,
    ResolutionMethod,
)


class ActionDirective(str, Enum):
    PROCEED_NO_CHALLENGE = "proceed_no_challenge"
    OBSERVE_NON_BLOCKING_SCORE = "observe_non_blocking_score"
    AUTHORIZED_SANDBOX_TEST = "authorized_sandbox_test"
    HANDOFF_HUMAN_IN_LOOP = "handoff_human_in_loop"
    BLOCK_AND_REPORT = "block_and_report"


@dataclass
class ClassificationDecision:
    directive: ActionDirective
    classification: Optional[ChallengeClassification]
    recommended_method: Optional[ResolutionMethod]
    explanation: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "directive": self.directive.value,
            "classification": self.classification.to_dict() if self.classification else None,
            "recommended_method": self.recommended_method.value if self.recommended_method else None,
            "explanation": self.explanation,
        }


class CaptchaClassifier:
    """Evaluates detection findings into explicit, compliant workflow directives."""

    def classify(
        self,
        adapter: Optional[CaptchaAdapter],
        detection: Optional[CaptchaDetectionResult],
    ) -> ClassificationDecision:
        if not adapter or not detection or not detection.detected:
            return ClassificationDecision(
                directive=ActionDirective.PROCEED_NO_CHALLENGE,
                classification=None,
                recommended_method=None,
                explanation="No CAPTCHA detected on page.",
            )

        classification = adapter.classifyChallenge(detection)
        methods = adapter.getSupportedResolutionMethods(detection)
        primary_method = methods[0] if methods else ResolutionMethod.UNSUPPORTED_AUTOMATED_BYPASS

        if detection.test_sitekey_matched:
            return ClassificationDecision(
                directive=ActionDirective.AUTHORIZED_SANDBOX_TEST,
                classification=classification,
                recommended_method=ResolutionMethod.AUTHORIZED_TEST_SITEKEY,
                explanation=(
                    f"Detected official sandbox test sitekey ({detection.sitekey}) for "
                    f"{detection.provider.value}."
                ),
            )

        if not detection.blocking:
            return ClassificationDecision(
                directive=ActionDirective.OBSERVE_NON_BLOCKING_SCORE,
                classification=classification,
                recommended_method=ResolutionMethod.NON_BLOCKING_SCORE_OBSERVE,
                explanation=(
                    f"Detected passive score-based {detection.provider.value}; "
                    f"no interactive blocking challenge present."
                ),
            )

        if primary_method in (
            ResolutionMethod.HUMAN_IN_THE_LOOP_BROWSER,
            ResolutionMethod.HUMAN_IN_THE_LOOP_SNAPSHOT,
        ):
            return ClassificationDecision(
                directive=ActionDirective.HANDOFF_HUMAN_IN_LOOP,
                classification=classification,
                recommended_method=primary_method,
                explanation=(
                    f"Detected interactive/blocking {detection.provider.value} challenge "
                    f"({detection.challenge_type.value}); routing cleanly to authorized human verification."
                ),
            )

        return ClassificationDecision(
            directive=ActionDirective.BLOCK_AND_REPORT,
            classification=classification,
            recommended_method=ResolutionMethod.UNSUPPORTED_AUTOMATED_BYPASS,
            explanation=f"Blocking {detection.provider.value} gate requires manual user handling.",
        )
