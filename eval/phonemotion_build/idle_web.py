"""Idle cost of the web phone app at rest (2026-12-19, "Motion on the phone apps"): paired, on the Luke tab with cards and
a conversation, nothing touched for 20 s; CPU time from the DevTools Performance domain (TaskDuration, ScriptDuration,
LayoutCount, RecalcStyleCount), and the running animations at the end (must be none: nothing loops at rest).

    python idle_web.py [app_dir]     (the system Python, which has Playwright)

app_dir: a copy of interface/phone_web to measure instead (e.g. the version before, from `git show`); default this one.
"""
import os
import sys
import time
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "webapp_build"))
import standin  # noqa: E402

PORT = 18771
P = standin.start(PORT)
import luke_phone_web  # noqa: E402
if len(sys.argv) > 1:
    luke_phone_web.APP_DIR = Path(sys.argv[1]).resolve()
from playwright.sync_api import sync_playwright  # noqa: E402

APP = f"http://127.0.0.1:{PORT}/phone/app/"
for i in range(4):
    P.add_feed({"kind": "you", "text": f"question {i}", "via": "phone"}, phone=True)
    P.add_feed({"kind": "luke", "text": f"Answer {i}.", "turn": f"t{i}"}, phone=True)

with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge", headless=True)
    ctx = br.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    page.goto(APP)
    page.wait_for_selector("#v-pair:not([hidden])")
    code = P.make_code()["code"]
    if page.locator("#pairCode input").count():
        page.fill("#pairCode input >> nth=0", code)
    else:
        page.fill("#pairCode", code)
    page.click("#pairBtn")
    page.wait_for_selector("#v-luke:not([hidden])", timeout=10000)
    time.sleep(4)
    cdp = ctx.new_cdp_session(page)
    cdp.send("Performance.enable")
    m0 = {m["name"]: m["value"] for m in cdp.send("Performance.getMetrics")["metrics"]}
    time.sleep(20)
    m1 = {m["name"]: m["value"] for m in cdp.send("Performance.getMetrics")["metrics"]}
    anim = page.evaluate("document.getAnimations().length")
    br.close()
d = {k: m1[k] - m0[k] for k in ("TaskDuration", "ScriptDuration", "LayoutCount", "RecalcStyleCount")}
print(f"20 s at rest: task {d['TaskDuration'] * 1000:.0f} ms ({d['TaskDuration'] / 20 * 100:.2f} % of a core), "
      f"script {d['ScriptDuration'] * 1000:.0f} ms, layouts {d['LayoutCount']:.0f}, style recalcs {d['RecalcStyleCount']:.0f}, "
      f"animations running at the end {anim}")
