from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List

from app.services.captcha.providers.common import (
    safe_page_evaluate,
    snapshot_form_values,
)


@dataclass
class PreservedSessionSnapshot:
    url: str
    cookies: List[Dict[str, Any]] = field(default_factory=list)
    form_values: Dict[str, str] = field(default_factory=dict)
    captured_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class SessionStatePreserver:
    """
    Captures and verifies cookies, URL stability, and filled form controls across
    CAPTCHA verification pauses without refreshing the application page.
    """

    async def capture(self, page: Any) -> PreservedSessionSnapshot:
        url = ""
        try:
            url = str(getattr(page, "url", "") or "")
        except Exception:
            url = ""

        cookies: List[Dict[str, Any]] = []
        ctx = getattr(page, "context", None)
        if ctx and hasattr(ctx, "cookies"):
            try:
                cookies = await ctx.cookies()
            except Exception:
                cookies = []

        form_values = await snapshot_form_values(page)
        return PreservedSessionSnapshot(url=url, cookies=cookies, form_values=form_values)

    async def verify_state_preserved(
        self, page: Any, snapshot: PreservedSessionSnapshot
    ) -> Dict[str, Any]:
        current_values = await snapshot_form_values(page)
        lost_fields = []
        for k, prev_val in snapshot.form_values.items():
            # Never expect a blank CAPTCHA box to stay blank after completion
            if "captcha" in k.lower():
                continue
            if prev_val and current_values.get(k) != prev_val:
                lost_fields.append(k)

        cookies_count = len(snapshot.cookies)
        ctx = getattr(page, "context", None)
        if ctx and hasattr(ctx, "cookies"):
            try:
                cookies_count = len(await ctx.cookies())
            except Exception:
                pass

        return {
            "intact": len(lost_fields) == 0,
            "lost_fields": lost_fields,
            "preserved_field_count": len(snapshot.form_values) - len(lost_fields),
            "cookies_count": cookies_count,
        }

    async def restore_lost_fields(
        self, page: Any, snapshot: PreservedSessionSnapshot, lost_fields: List[str]
    ) -> int:
        if not lost_fields:
            return 0
        payload = {k: snapshot.form_values[k] for k in lost_fields if k in snapshot.form_values}
        restored = await safe_page_evaluate(
            page,
            """(fields) => {
                let count = 0;
                for (const [k, v] of Object.entries(fields || {})) {
                    const el = document.getElementById(k) || document.querySelector(`[name="${k.replace(/"/g, '\\\\"')}"]`);
                    if (!el) continue;
                    const t = (el.type || '').toLowerCase();
                    if (t === 'checkbox' || t === 'radio') {
                        el.checked = v === 'true';
                    } else {
                        el.value = v;
                    }
                    el.dispatchEvent(new Event('input', { bubbles: true }));
                    el.dispatchEvent(new Event('change', { bubbles: true }));
                    count++;
                }
                return count;
            }""",
            payload,
        )
        return int(restored or 0)
