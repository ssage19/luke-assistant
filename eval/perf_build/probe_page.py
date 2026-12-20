"""The page at rest (2026-12-18): requests per minute by route and the page's own CPU time, in a headless copy of the real
page with spoken replies and the microphone off and every acting route stubbed. Read-only for the running Luke.
    python probe_page.py          (system Python, which has Playwright)
"""
import json
import sys
import time
from collections import Counter
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding="utf-8")
L = "http://127.0.0.1:8750"
SECONDS = 60
INIT = """
window.BroadcastChannel = class { constructor() {} postMessage() {} close() {} addEventListener() {} set onmessage(f) {} };
window.WebSocket = class { constructor() { this.readyState = 3; } send() {} close() {} addEventListener() {} };
const s = JSON.parse(localStorage.getItem('luke.settings') || '{}');
Object.assign(s, { voiceOn: false, micOn: false, watch: false });
localStorage.setItem('luke.settings', JSON.stringify(s));
"""
seen = Counter()


def route(rt):
    u = rt.request.url
    if any(x in u for x in ("/chat/completions", "/speak", "/term/open", "/term/answer", "/term/send", "/term/close",
                            "/session_start", "/session_send", "/term/notify", "/brain/act", "/brain/prefs")) and rt.request.method == "POST":
        return rt.fulfill(status=200, content_type="application/json", body="{}")
    return rt.continue_()


with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge", headless=True)
    ctx = b.new_context(viewport={"width": 1400, "height": 900})
    ctx.add_init_script(INIT)
    ctx.route("**/*", route)
    page = ctx.new_page()
    t_nav = time.perf_counter()
    page.goto(L + "/", wait_until="load")
    load_ms = round((time.perf_counter() - t_nav) * 1000)
    page.wait_for_timeout(15000)                              # let start-up settle (greeting, first board read)
    cdp = ctx.new_cdp_session(page)
    cdp.send("Performance.enable")
    m0 = {m["name"]: m["value"] for m in cdp.send("Performance.getMetrics")["metrics"]}
    page.on("request", lambda r: seen.update([r.url.split("?")[0].replace(L, "") or "/"]))
    page.wait_for_timeout(SECONDS * 1000)
    m1 = {m["name"]: m["value"] for m in cdp.send("Performance.getMetrics")["metrics"]}
    heap = page.evaluate("() => performance.memory ? Math.round(performance.memory.usedJSHeapSize / 1048576) : null")
    dom = page.evaluate("() => document.getElementsByTagName('*').length")
    b.close()

out = {"page load (ms)": load_ms,
       "page CPU while idle (% of one core)": round(100 * (m1["TaskDuration"] - m0["TaskDuration"]) / SECONDS, 2),
       "script time while idle (% of one core)": round(100 * (m1["ScriptDuration"] - m0["ScriptDuration"]) / SECONDS, 2),
       "layouts per minute": int(m1["LayoutCount"] - m0["LayoutCount"]),
       "style recalcs per minute": int(m1["RecalcStyleCount"] - m0["RecalcStyleCount"]),
       "JS heap (MB)": heap, "DOM elements": dom,
       "requests per minute": sum(seen.values()), "by route": dict(seen.most_common())}
print(json.dumps(out, indent=1))
(Path(__file__).with_name("page_probe.json")).write_text(json.dumps(out, indent=1), encoding="utf-8")
