# Standalone CAPTCHA Handling & Resolution Module

A modular, Playwright-compatible CAPTCHA **detection, classification, session-preservation, authorized HITL verification, and anti-duplicate submission** package located under `backend/app/services/captcha/`.

This module intentionally **never** performs automated OCR cracking, checkbox auto-clicking, proof-of-work evasion, or stealth bypasses against third-party anti-bot gates. Instead, it minimizes wasted manual work by keeping browser state, cookies, and filled form controls intact while routing blocking challenges cleanly to authorized human verification or validating passive/sandbox states.

---

## 1. Architecture Overview

```
captcha/
├── base.py                 # Abstract CaptchaAdapter + typed models
├── service.py              # StandaloneCaptchaService entrypoint
├── providers/
│   ├── common.py           # Shared non-destructive DOM helpers & wait loop
│   ├── recaptcha/          # Google reCAPTCHA v2, v3, Enterprise
│   ├── turnstile/          # Cloudflare Turnstile + managed interstitial
│   ├── hcaptcha/           # hCaptcha widget & accessibility metadata
│   ├── aws_waf/            # AWS WAF CAPTCHA container & token check
│   ├── geetest/            # GeeTest v3/v4 slider & icon challenge detection
│   ├── arkose/             # Arkose Labs FunCaptcha iframe & token check
│   └── custom/             # Portal-native image/text input HITL snapshot
├── detection/              # Multi-frame DOM scanner (CaptchaDetector)
├── classification/         # Workflow routing policy (CaptchaClassifier)
├── resolution/             # Authorized HITL / sandbox coordinator
├── session/                # Cookie & filled form-field state preservation
├── verification/           # Challenge disappearance + DuplicateSubmissionGuard
├── recovery/               # Non-destructive retry & lost-field reconciliation
└── tests/                  # Unit + headless Playwright fixture tests
```

---

## 2. CAPTCHA Providers Matrix

| Provider | Detection Mechanism | Challenge Types | Accessibility Options | Official Integration / Test Mode | Authorized Automated Solving? | Browser Compatibility & Limitations |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Google reCAPTCHA v2** | `.g-recaptcha[data-sitekey]`, `iframe[src*="recaptcha/api2"]`, `#g-recaptcha-response` | Checkbox + image-grid step-up, invisible badge, audio challenge | Built-in audio challenge for humans; session cookie continuity | Official test sitekey `6LeIxAcTAAAAAJcZVRqyHh71UMIEGNQ_MXjiZKhI` (test env only) | **No** (for third-party sites). Interactive grid requires human action. | Chromium/Firefox/WebKit. Blocks headless automation on high-risk scores. |
| **Google reCAPTCHA v3** | `script[src*="recaptcha/api.js?render=<key>"]`, `.grecaptcha-badge` | Passive background score (`0.0`–`1.0`) evaluated on submit action | None needed (invisible execution) | Server-side `siteverify`; low scores may drop user to step-up v2 | Passive / non-blocking telemetry; server decides acceptance | Standard JS browsers; automated sessions often score lower server-side. |
| **Google reCAPTCHA Enterprise** | `script[src*="recaptcha/enterprise.js"]`, `iframe[src*="recaptcha/enterprise"]` | Score-based assessment + optional checkbox/visual challenge | Built-in Enterprise widget visual/audio fallback | Google Cloud `CreateAssessment` API (site-owner only) | **No** (for third-party applicants) | Modern browsers; triggers interactive gate when risk score is high. |
| **Cloudflare Turnstile** | `.cf-turnstile`, `challenges.cloudflare.com/turnstile/`, `cf-turnstile-response`, or `#challenge-stage` / `"Just a moment..."` | Managed JS interstitial, non-interactive widget, or interactive checkbox | Minimizes visual puzzles; supports Private Access Tokens where client supports | Official dummy test sitekeys (`1x00000000000000000000AA` pass, `2x00...AB` block, `3x00...FF` interactive) | **No** (for third-party sites) | Headless environments frequently hit interactive/managed stop gates. |
| **hCaptcha** | `.h-captcha`, `iframe[src*="hcaptcha.com"]`, `textarea[name="h-captcha-response"]` | Checkbox + image categorization puzzle | Official `hc_accessibility` Accessibility Pass cookie + text questions for humans | Official publisher test key `10000000-ffff-ffff-ffff-000000000001` | **No** (for third-party applicants) | Standard browsers; strict image classification requires human or user's accessibility pass. |
| **AWS WAF CAPTCHA** | `script[src*="awswaf"]`, `#captcha-container`, `awswaf-captcha`, `aws-waf-token` cookie | Managed puzzle / audio challenge bound to cryptographic WAF cookie | Built-in audio alternative for humans | AWS WAF JS Integration API (site-owner only) | **No** (for third-party sites) | Modern JS browsers; blocks requests missing signed `aws-waf-token`. |
| **GeeTest (v3/v4)** | `.geetest_holder`, `gt.js` / `gt4.js`, `input[name="geetest_validate"]` / `captcha_output` | Slide puzzle, icon click sequence, word selection | Keyboard focus support on v4 widgets | GeeTest server signature validation (site-owner only) | **No** (trajectory kinematics reject synthetic dragging) | Standard DOM browsers; sensitive to non-human pointer trajectories. |
| **Arkose Labs FunCaptcha** | `iframe[src*="arkoselabs.com" \| "funcaptcha.com"]`, `#FunCaptcha`, `fc-token` | Multi-round 3D object rotation, dice matching, spatial puzzles | Arkose MatchKey audio option for human accessibility | Arkose Enforcement API (site-owner only) | **No** | Modern WebGL/Canvas browsers; designed specifically against automated solvers. |
| **Custom Image/Text CAPTCHA** | Visible `<input>` matching `/\bcaptcha\b/` paired with adjacent `<img>`, `<canvas>`, or `<svg>` | Distorted alphanumeric image, simple math image | Refresh image button; occasional portal audio option | None (portal-specific session state) | **No** automated bypass; supports **Human-in-the-Loop Snapshot** | Works universally across Playwright/Puppeteer via clipped image snapshot + user text reply. |

---

## 3. Existing OCR, CV, Accessibility & Provider Test Technologies (Research Distinction)

- **OCR / Computer Vision (`Tesseract OCR`, `EasyOCR`, `PaddleOCR`, `OpenCV`)**:
  - In **controlled local QA/accessibility environments** owned by the developer, OpenCV preprocessing (grayscale conversion, adaptive thresholding, morphological denoising) paired with Tesseract, EasyOCR, or PaddleOCR is used to benchmark how legible a portal's own CAPTCHA generation is or verify document/UI text rendering during automated accessibility audits.
  - **Clear Distinction vs. Production Anti-Bot Challenges**: Modern production CAPTCHAs (reCAPTCHA, Turnstile, hCaptcha, Arkose, GeeTest, AWS WAF) rely on cryptographic behavioral telemetry, TLS/browser signals, and adversarial distortion specifically to block OCR/CV automation. Attempting to deploy OCR pipelines against third-party job portals causes frequent submission errors, IP/account blocks, and violates anti-bot access controls. Therefore, this module excludes third-party OCR solving entirely.
- **Browser Accessibility APIs**:
  - Assistive technologies (`aria-label`, `aria-live`, focusable iframe titles, keyboard traversal) let human users complete audio/text alternatives (such as reCAPTCHA audio mode or hCaptcha's `hc_accessibility` pass). Automated scripts must not spoof or scrape accessibility audio streams to bypass challenges.
- **Official Provider Testing Environments**:
  - When site owners test their own applications in CI/CD (Playwright/Puppeteer), Google reCAPTCHA, Cloudflare Turnstile, and hCaptcha provide official dummy test sitekeys. This module detects official public test keys (`test_sitekey_matched = True`) purely to classify sandbox runs accurately in controlled test suites.

---

## 4. Usage Example (Plugging into Existing Playwright Session)

```python
from app.services.captcha import captcha_service

# 1. Non-intrusive inspection after filling form fields (never reloads page)
result = await captcha_service.handle_challenge(
    page=page,
    user_id=str(user.id),
    target_url=page.url,
    draft_id=draft_id,
    hitl_callback=notify_user_over_telegram_or_ws,
    human_input_provider=wait_for_human_reply,
    timeout_seconds=180.0,
)

# 2. Only resume submission when verified and guard approves
if result["status"] == "verified" and result["gate"]["allowed_to_submit"]:
    await submit_button.click()
```
