from app.services.captcha.tests.test_captcha_module import (  # noqa: F401
    test_adapters_never_expose_bypass_for_production_gates,
    test_custom_captcha_hitl_preserves_form_state_and_blocks_duplicate_submit,
    test_detect_and_classify_all_nine_providers_in_headless_chromium,
    test_never_claims_solved_when_challenge_remains_unverified,
    test_recovery_manager_preserves_and_restores_fields_without_reload,
)
