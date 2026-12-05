import os
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from app.core.database import AsyncSessionLocal
from app.models.profile import UserProfile
from app.models.user import User
from app.services.career_link_applier import career_link_applier
from app.services.telegram_service import TelegramBotService
from sqlalchemy import select
from sqlalchemy.orm import selectinload


def _start_local_portal(html: str):
    class _Handler(SimpleHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(html.encode("utf-8"))

        def log_message(self, format, *args):
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    return server, f"http://127.0.0.1:{server.server_port}/apply"


_DELAYED_SPA_HTML = """<!doctype html>
<html>
<head><title>Site Reliability Engineer at LocalCloud</title></head>
<body>
  <main>
    <h1>Site Reliability Engineer</h1>
    <form id="app-form" novalidate>
      <div><label>Full Name *</label><input id="f-name" type="text" name="full_name" required></div>
      <div><label>Email *</label><input id="f-email" type="email" name="email" required></div>

      <!-- Deep 10-level React wrapper around Phone Country Code + Phone -->
      <div id="phone-block">
        <div>
          <label>Phone number</label>
          <div><div><div><div><div><div><div><div>
            <input id="field-34" role="combobox" placeholder="Search" type="text" autocomplete="off" style="width:92px;">
          </div></div></div></div></div></div></div></div>
          <input id="field-35" type="tel" placeholder="Phone number" required>
        </div>
        <div id="country-list" role="listbox" style="display:none;">
          <li role="option" data-val="+91">+91 IN - India</li>
          <li role="option" data-val="+1">+1 US - United States</li>
        </div>
      </div>

      <!-- Location autocomplete picker -->
      <div id="loc-block">
        <label>Location *</label>
        <input id="field-42" type="text" autocomplete="off" required>
        <div id="loc-list" role="listbox" style="display:none;">
          <li role="option">Mumbai, Maharashtra, India</li>
          <li role="option">Bombay, MN, USA</li>
        </div>
      </div>

      <div><label>Resume *</label><input id="f-resume" type="file" name="resume"></div>
      <div id="err-msg" role="alert" style="color:red; display:none;">Please pick valid values</div>
      <button id="submit-btn" type="submit">Apply</button>
    </form>
  </main>
  <script>
    const cc = document.getElementById('field-34');
    const cList = document.getElementById('country-list');
    cc.addEventListener('focus', () => { cList.style.display = 'block'; });
    cc.addEventListener('click', () => { cList.style.display = 'block'; });
    cList.querySelectorAll('[role="option"]').forEach(opt => {
      opt.addEventListener('click', () => { cc.value = opt.dataset.val; cList.style.display = 'none'; });
    });

    const loc = document.getElementById('field-42');
    const lList = document.getElementById('loc-list');
    let locPicked = false;
    loc.addEventListener('input', () => { lList.style.display = loc.value.trim() ? 'block' : 'none'; });
    lList.querySelectorAll('[role="option"]').forEach(opt => {
      opt.addEventListener('click', () => { loc.value = opt.innerText.trim(); locPicked = true; lList.style.display = 'none'; });
    });

    document.getElementById('app-form').addEventListener('submit', (e) => {
      e.preventDefault();
      if (!cc.value.includes('+91') || !locPicked) {
        document.getElementById('err-msg').style.display = 'block';
        return;
      }
      const btn = document.getElementById('submit-btn');
      btn.disabled = true;
      btn.setAttribute('aria-busy', 'true');
      btn.innerHTML = '<span class="spinner">...</span>';
      // 4.2s async upload simulation (longer than old naive 3.5s sleep)
      setTimeout(() => {
        document.body.innerHTML = '<main><h1>Thank you for applying!</h1><p>Your application has been submitted and received.</p></main>';
      }, 4200);
    });
  </script>
</body>
</html>
"""


@pytest.mark.asyncio
async def test_universal_phone_country_typeahead_location_and_delayed_submit_settlement():
    server, portal_url = _start_local_portal(_DELAYED_SPA_HTML)
    try:
        async with AsyncSessionLocal() as db:
            user = (await db.execute(select(User).limit(1))).scalars().first()
            profile = (
                await db.execute(
                    select(UserProfile)
                    .where(UserProfile.user_id == user.id)
                    .options(
                        selectinload(UserProfile.skills),
                        selectinload(UserProfile.experiences),
                        selectinload(UserProfile.educations),
                        selectinload(UserProfile.certifications),
                    )
                )
            ).scalars().first()
            assert user is not None and profile is not None

            ins = await career_link_applier.inspect_career_link(
                db=db, user=user, profile=profile, url=portal_url, auto_create_account=False
            )
            assert ins["status"] == "ready"
            labels = [f["label"] for f in ins["fields"]]
            assert "Phone Country Code" in labels, f"Expected Phone Country Code in {labels}"

            cc_field = next(f for f in ins["fields"] if f["label"] == "Phone Country Code")
            assert cc_field["value"] in ("India", "+91")

            sub = await career_link_applier.submit_career_link(
                db=db,
                user=user,
                profile=profile,
                url=portal_url,
                fields=ins["fields"],
                cover_letter=ins.get("cover_letter", ""),
                resume_type=ins.get("recommended_resume_type", "auto"),
                job_id=ins.get("job_id"),
                job_title=ins.get("job_title", ""),
                company_name=ins.get("company_name", ""),
                dry_run=False,
            )
            assert sub["status"] == "applied", f"Expected confirmed applied after 4.2s spinner, got {sub}"
            fr = sub.get("field_results") or []
            loc_row = next(r for r in fr if "location" in r["label"].lower())
            assert "Mumbai" in loc_row["value_filled"] and loc_row["fill_status"] == "FILLED"
            cc_row = next(r for r in fr if r["label"] == "Phone Country Code")
            assert cc_row["fill_status"] == "SELECTED"
    finally:
        server.shutdown()
        server.server_close()


@pytest.mark.asyncio
async def test_telegram_auto_submits_by_default_and_honors_dry_prefix():
    svc = TelegramBotService()
    dummy_user = SimpleNamespace(id="u-1", full_name="Harsh Singh", email="harsh@example.com")

    with patch.object(svc, "process_career_link_message", new_callable=AsyncMock) as mock_proc:
        await svc.process_user_job_message(dummy_user, 12345, "https://ats.example.com/jobs/123")
        mock_proc.assert_awaited_once_with(
            user=dummy_user,
            chat_id=12345,
            career_url="https://ats.example.com/jobs/123",
            auto_submit=True,
        )

    with patch.object(svc, "process_career_link_message", new_callable=AsyncMock) as mock_proc:
        await svc.process_user_job_message(dummy_user, 12345, "/dry https://ats.example.com/jobs/123")
        mock_proc.assert_awaited_once_with(
            user=dummy_user,
            chat_id=12345,
            career_url="https://ats.example.com/jobs/123",
            auto_submit=False,
        )


@pytest.mark.asyncio
async def test_gemini_provider_and_unknown_form_field_resolution():
    from app.services.llm_provider import LLMProvider, llm_service

    prov = LLMProvider()
    prov.set_gemini_key("AIzaTestDummyKeyForUnitVerificationOnly1234")
    assert prov.is_configured()

    fake_resp = SimpleNamespace(
        status_code=200,
        json=lambda: {
            "candidates": [{
                "content": {"parts": [{"text": '{"answers": {"0": "1 year using AWS CloudWatch & Prometheus"}}'}]}
            }]
        },
        text="ok",
    )
    mock_post = AsyncMock(return_value=fake_resp)
    with patch("httpx.AsyncClient.post", mock_post):
        out = await prov.generate_json("Question prompt", "System prompt")
        assert out["answers"]["0"].startswith("1 year")
        assert mock_post.call_count == 1
        call_kwargs = mock_post.call_args.kwargs
        assert call_kwargs["headers"]["x-goog-api-key"] == "AIzaTestDummyKeyForUnitVerificationOnly1234"
        assert call_kwargs["json"]["generationConfig"]["responseMimeType"] == "application/json"

    # Verify _ai_resolve_unknown_fields uses configured LLM to populate blank unknown boxes
    prev_k, prev_p = llm_service.gemini_key, llm_service.provider
    try:
        llm_service.set_gemini_key("AIzaTestDummyKeyForUnitVerificationOnly1234")
        dummy_u = SimpleNamespace(id="u-1", full_name="Harsh Singh", email="harsh@example.com")
        dummy_p = SimpleNamespace(
            location="Mumbai", phone="+91 9326707697", headline="DevOps Engineer",
            summary="Cloud & Linux engineer", linkedin_url="", github_url="", portfolio_url="",
            onboarding_data={}, salary_preferences={}, target_salary_min=None,
            projects=[], experiences=[], skills=[], educations=[], certifications=[],
        )
        mapped = [
            {"label": "Describe your monitoring stack?", "type": "text", "value": "", "source": "needs_input", "required": True, "options": []},
            {"label": "Middle name", "type": "text", "value": "", "source": "profile", "required": False, "options": []},
        ]
        with patch.object(llm_service, "generate_json", new_callable=AsyncMock, return_value={"answers": {"0": "Prometheus and Grafana on Linux/AWS"}}):
            resolved = await career_link_applier._ai_resolve_unknown_fields(mapped, user=dummy_u, profile=dummy_p)
            assert resolved[0]["value"] == "Prometheus and Grafana on Linux/AWS"
            assert resolved[0]["source"] == "gemini_ai_resolved"
            assert resolved[1]["value"] == ""
    finally:
        llm_service.gemini_key = prev_k
        llm_service.provider = prev_p


@pytest.mark.asyncio
async def test_cloudflare_turnstile_widget_detection_without_bypass():
    from playwright.async_api import async_playwright

    cf_html = """<!doctype html><html><body>
      <form><input type="text" name="name"><input type="email" name="email">
      <div class="cf-turnstile" style="width:300px;height:65px;">
        <iframe title="Widget containing a Cloudflare security challenge" width="300" height="65"></iframe>
        <input type="hidden" name="cf-turnstile-response" value="">
      </div>
      <button type="submit">Apply</button></form>
    </body></html>"""
    server, url = _start_local_portal(cf_html)
    try:
        p = await async_playwright().start()
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(viewport={"width": 1280, "height": 900})
        await page.goto(url, wait_until="domcontentloaded")
        msg = await career_link_applier._detect_blocking_challenge(page, include_form_captcha=False, block_only_if_no_form=False)
        assert msg and "cloudflare" in msg.lower(), f"Expected Cloudflare Turnstile challenge alert, got {msg}"
        await browser.close()
        await p.stop()
    finally:
        server.shutdown()
        server.server_close()
