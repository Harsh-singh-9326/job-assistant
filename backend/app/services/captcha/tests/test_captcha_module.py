import pytest
from playwright.async_api import async_playwright

from app.services.captcha import (
    CaptchaProvider,
    ChallengeType,
    ResolutionMethod,
    StandaloneCaptchaService,
)
from app.services.captcha.classification import ActionDirective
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
from app.services.captcha.verification import DuplicateSubmissionGuard


@pytest.mark.asyncio
async def test_detect_and_classify_all_nine_providers_in_headless_chromium():
    service = StandaloneCaptchaService()

    fixtures = [
        (
            "recaptcha_v2_test_key",
            """
            <form>
              <input id="first_name" value="Harsh" />
              <div class="g-recaptcha" data-sitekey="6LeIxAcTAAAAAJcZVRqyHh71UMIEGNQ_MXjiZKhI" style="width:304px;height:78px;"></div>
              <textarea id="g-recaptcha-response" name="g-recaptcha-response">verified-test-token-123456</textarea>
            </form>
            """,
            CaptchaProvider.RECAPTCHA_V2,
            ActionDirective.AUTHORIZED_SANDBOX_TEST,
        ),
        (
            "recaptcha_v3_passive",
            """
            <form>
              <script src="https://www.google.com/recaptcha/api.js?render=6LdRealKeyExample"></script>
              <div class="grecaptcha-badge"></div>
            </form>
            """,
            CaptchaProvider.RECAPTCHA_V3,
            ActionDirective.OBSERVE_NON_BLOCKING_SCORE,
        ),
        (
            "recaptcha_enterprise",
            """
            <form>
              <script src="https://www.google.com/recaptcha/enterprise.js?render=6LdEntKey"></script>
              <iframe src="https://www.google.com/recaptcha/enterprise/anchor" width="300" height="80"></iframe>
            </form>
            """,
            CaptchaProvider.RECAPTCHA_ENTERPRISE,
            ActionDirective.HANDOFF_HUMAN_IN_LOOP,
        ),
        (
            "cloudflare_turnstile_interstitial",
            """
            <html><head><title>Just a moment...</title></head>
            <body><div id="challenge-stage">Verify you are human</div></body></html>
            """,
            CaptchaProvider.CLOUDFLARE_TURNSTILE,
            ActionDirective.HANDOFF_HUMAN_IN_LOOP,
        ),
        (
            "hcaptcha_widget",
            """
            <form>
              <div class="h-captcha" data-sitekey="10000000-ffff-ffff-ffff-000000000001" style="width:300px;height:78px;"></div>
              <textarea name="h-captcha-response"></textarea>
            </form>
            """,
            CaptchaProvider.HCAPTCHA,
            ActionDirective.AUTHORIZED_SANDBOX_TEST,
        ),
        (
            "aws_waf_captcha",
            """
            <form>
              <div id="captcha-container" style="width:320px;height:180px;">Confirm you are human</div>
              <script src="https://edge.sdk.awswaf.com/example/challenge.js"></script>
            </form>
            """,
            CaptchaProvider.AWS_WAF,
            ActionDirective.HANDOFF_HUMAN_IN_LOOP,
        ),
        (
            "geetest_widget",
            """
            <form>
              <div class="geetest_holder" style="width:280px;height:44px;">Click to verify</div>
              <input type="hidden" name="geetest_validate" value="" />
            </form>
            """,
            CaptchaProvider.GEETEST,
            ActionDirective.HANDOFF_HUMAN_IN_LOOP,
        ),
        (
            "arkose_funcaptcha",
            """
            <form>
              <div id="FunCaptcha" data-pkey="69A21A01-CC7B-B9C6-0F9A-E7FA06677FFC"></div>
              <iframe src="https://client-api.arkoselabs.com/fc/gc/" width="320" height="240"></iframe>
              <input type="hidden" name="fc-token" value="" />
            </form>
            """,
            CaptchaProvider.ARKOSE_FUNCAPTCHA,
            ActionDirective.HANDOFF_HUMAN_IN_LOOP,
        ),
        (
            "custom_image_captcha",
            """
            <form>
              <input id="candidate_name" name="candidate_name" value="Harsh Singh" />
              <div class="d-flex captcha-box">
                <svg width="140" height="42" role="img" aria-label="Captcha">
                  <rect width="140" height="42" fill="#f1f5f9"></rect>
                  <text x="16" y="28" font-size="22" font-family="monospace">7K9P2</text>
                </svg>
                <input id="captchaCode" name="captcha" placeholder="Enter Captcha" />
              </div>
            </form>
            """,
            CaptchaProvider.CUSTOM_IMAGE_TEXT,
            ActionDirective.HANDOFF_HUMAN_IN_LOOP,
        ),
    ]

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        try:
            for name, html, expected_provider, expected_directive in fixtures:
                page = await browser.new_page()
                await page.set_content(html)
                insp = await service.inspect_page(page)
                assert insp["has_challenge"] is True, f"{name} should be detected"
                assert insp["detection"].provider == expected_provider, f"{name} provider mismatch"
                assert insp["decision_obj"].directive == expected_directive, f"{name} directive mismatch"
                report = insp["adapter"].reportStatus()
                assert report.provider == expected_provider
                await page.close()
        finally:
            await browser.close()


@pytest.mark.asyncio
async def test_custom_captcha_hitl_preserves_form_state_and_blocks_duplicate_submit(tmp_path):
    service = StandaloneCaptchaService()
    html = """
    <form id="appForm">
      <input id="first_name" name="first_name" />
      <input id="email" name="email" />
      <input id="experience" name="experience" />
      <input id="consent" name="consent" type="checkbox" />
      <div class="d-flex">
        <svg id="captchaImg" width="150" height="44">
          <rect width="150" height="44" fill="#e2e8f0"></rect>
          <text x="20" y="30" font-size="22">KWEI6</text>
        </svg>
        <input id="captchaInput" name="captcha" placeholder="Captcha" />
      </div>
      <button id="submitBtn" type="button" onclick="window.__submits = (window.__submits || 0) + 1;">Submit</button>
    </form>
    """
    callbacks = []

    async def on_hitl(payload):
        callbacks.append(payload)

    async def human_reply():
        return "KWEI6"

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        await page.context.add_cookies(
            [{"name": "joborbit_session", "value": "sess_abc123", "domain": "localhost", "path": "/"}]
        )
        await page.goto("http://localhost/", wait_until="domcontentloaded") if False else await page.set_content(html)
        await page.fill("#first_name", "Harsh Singh")
        await page.fill("#email", "harshs9326@gmail.com")
        await page.fill("#experience", "1")
        await page.check("#consent")

        res = await service.handle_challenge(
            page=page,
            user_id="user-harsh",
            target_url="https://example.portal/careers/apply/148594",
            draft_id="draft-1",
            hitl_callback=on_hitl,
            human_input_provider=human_reply,
            timeout_seconds=10.0,
            screenshot_dir=str(tmp_path),
            wait_for_completion=True,
        )

        # HITL snapshot was captured and passed to callback cleanly
        assert len(callbacks) == 1
        assert callbacks[0]["provider"] == CaptchaProvider.CUSTOM_IMAGE_TEXT.value
        assert callbacks[0]["snapshot_path"] and callbacks[0]["snapshot_path"].endswith(".png")

        # Resolution succeeded & filled inputs stayed intact
        assert res["status"] == "verified"
        assert res["gate"]["allowed_to_submit"] is True
        assert res["gate"]["form_state_intact"] is True
        assert await page.input_value("#captchaInput") == "KWEI6"
        assert await page.input_value("#first_name") == "Harsh Singh"
        assert await page.input_value("#email") == "harshs9326@gmail.com"
        assert await page.is_checked("#consent") is True

        # Second verification/submit with same key is blocked against duplicate submit
        dup_gate = await service.verifier.verify_ready_to_submit(
            page=page,
            adapter=CustomImageCaptchaAdapter(),
            detection=None,
            snapshot=res["snapshot"],
            submission_key=service.guard.make_key(
                "user-harsh", "https://example.portal/careers/apply/148594", "draft-1"
            ),
        )
        assert dup_gate.allowed_to_submit is False
        assert dup_gate.duplicate_blocked is True
        await browser.close()


@pytest.mark.asyncio
async def test_never_claims_solved_when_challenge_remains_unverified():
    service = StandaloneCaptchaService()
    html = """
    <form>
      <input id="full_name" value="Harsh Singh" />
      <div class="g-recaptcha" data-sitekey="6LdProductionSitekey"></div>
      <textarea id="g-recaptcha-response" name="g-recaptcha-response"></textarea>
    </form>
    """
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        await page.set_content(html)

        res = await service.handle_challenge(
            page=page,
            user_id="user-harsh",
            target_url="https://example.portal/apply",
            timeout_seconds=0.3,
            wait_for_completion=True,
        )
        assert res["status"] != "verified"
        assert res["outcome"]["verified"] is False
        assert res["gate"] is None
        await browser.close()


@pytest.mark.asyncio
async def test_recovery_manager_preserves_and_restores_fields_without_reload(tmp_path):
    service = StandaloneCaptchaService()
    html = """
    <form>
      <input id="first_name" name="first_name" value="Harsh Singh" />
      <input id="captchaInput" name="captcha" placeholder="Captcha" />
    </form>
    """
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        await page.set_content(html)

        snapshot = await service.preserver.capture(page)
        # Simulate accidental DOM wipe of filled input during partial update
        await page.fill("#first_name", "")

        plan = await service.recovery_manager.handle_verification_retry(
            page=page,
            adapter=CustomImageCaptchaAdapter(),
            snapshot=snapshot,
            attempt=0,
            screenshot_dir=str(tmp_path),
        )
        assert plan.can_retry is True
        assert plan.attempt == 1
        assert await page.input_value("#first_name") == "Harsh Singh"
        await browser.close()


def test_adapters_never_expose_bypass_for_production_gates():
    adapters = [
        RecaptchaV2Adapter(),
        RecaptchaV3Adapter(),
        RecaptchaEnterpriseAdapter(),
        TurnstileAdapter(),
        HCaptchaAdapter(),
        AwsWafCaptchaAdapter(),
        GeeTestAdapter(),
        ArkoseFunCaptchaAdapter(),
        CustomImageCaptchaAdapter(),
    ]
    for adapter in adapters:
        methods = adapter.getSupportedResolutionMethods(None)
        assert ResolutionMethod.UNSUPPORTED_AUTOMATED_BYPASS not in methods
        classification = adapter.classifyChallenge(None)
        assert classification.provider == adapter.identifyProvider()
