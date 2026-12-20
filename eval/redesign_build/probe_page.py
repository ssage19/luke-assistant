"""The page at rest: its own CPU, layouts, style recalcs and animation frames per minute, in a headless copy of the page
with spoken replies and the microphone off and every acting route stubbed. Read-only for the running Luke.
A copy of eval\\perf_build\\probe_page.py (main checkout) that can test another build and counts animation frames.

    python probe_page.py                      the page the running Luke serves (the main checkout's)
    set LUKE_PAGE_FILE=...\\index.html         this build instead (the root document only; everything else from Luke)
"""
import json
import sys
import time
from collections import Counter
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests"))
from page_file import use_page_file  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
L = "http://127.0.0.1:8750"
SECONDS = int(next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--seconds=")), "60"))
SCHEME = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--scheme=")), "light")
INIT = """
window.BroadcastChannel = class { constructor() {} postMessage() {} close() {} addEventListener() {} set onmessage(f) {} };
window.WebSocket = class { constructor() { this.readyState = 3; } send() {} close() {} addEventListener() {} };
const s = JSON.parse(localStorage.getItem('luke.settings') || '{}');
Object.assign(s, { voiceOn: false, micOn: false, watch: false });
localStorage.setItem('luke.settings', JSON.stringify(s));
window.__raf = 0; const _raf = window.requestAnimationFrame.bind(window);
window.requestAnimationFrame = f => { window.__raf++; return _raf(f); };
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
    ctx = b.new_context(viewport={"width": 1400, "height": 900}, color_scheme=SCHEME)
    ctx.add_init_script(INIT)
    ctx.route("**/*", route)
    which = use_page_file(ctx) or "the page Luke serves"
    page = ctx.new_page()
    t_nav = time.perf_counter()
    page.goto(L + "/", wait_until="load")
    load_ms = round((time.perf_counter() - t_nav) * 1000)
    page.wait_for_timeout(15000)                              # let start-up settle (greeting, first board read)
    cdp = ctx.new_cdp_session(page)
    cdp.send("Performance.enable")
    m0 = {m["name"]: m["value"] for m in cdp.send("Performance.getMetrics")["metrics"]}
    r0 = page.evaluate("() => window.__raf")
    page.on("request", lambda r: seen.update([r.url.split("?")[0].replace(L, "") or "/"]))
    page.wait_for_timeout(SECONDS * 1000)
    m1 = {m["name"]: m["value"] for m in cdp.send("Performance.getMetrics")["metrics"]}
    r1 = page.evaluate("() => window.__raf")
    heap = page.evaluate("() => performance.memory ? Math.round(performance.memory.usedJSHeapSize / 1048576) : null")
    dom = page.evaluate("() => document.getElementsByTagName('*').length")
    b.close()

k = 60 / SECONDS
out = {"page": which, "seconds": SECONDS, "page load (ms)": load_ms,
       "page CPU while idle (% of one core)": round(100 * (m1["TaskDuration"] - m0["TaskDuration"]) / SECONDS, 2),
       "script time while idle (% of one core)": round(100 * (m1["ScriptDuration"] - m0["ScriptDuration"]) / SECONDS, 2),
       "layouts per minute": int((m1["LayoutCount"] - m0["LayoutCount"]) * k),
       "style recalcs per minute": int((m1["RecalcStyleCount"] - m0["RecalcStyleCount"]) * k),
       "animation frames per second": round((r1 - r0) / SECONDS, 1),
       "JS heap (MB)": heap, "DOM elements": dom,
       "requests per minute": int(sum(seen.values()) * k)}
print(json.dumps(out, indent=1))
