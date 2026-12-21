"""Check 6 follow-up (2026-12-21): /term/presets answering without ok:true (a server error, or an older server's shape)
used to send fillRowPreset() into a tight loop (about 4,500 requests in 10 s). With the back-off it is asked a handful
of times. Uses pc_a11y13.py's route-only stand-in (nothing reaches a running Luke).

    python t_presets_backoff.py [page.html]      exit 1 when the page asks more than 12 times in 12 s
"""
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.stdout.reconfigure(encoding="utf-8")
import pc_a11y13 as S  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

S.PAGE = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parents[2] / "interface" / "ui" / "index.html"
hits = []


def route(rt):
    u = rt.request.url
    if "/term/presets" in u:
        hits.append(time.time())
        return S.js(rt, {"presets": {}, "models": [], "efforts": [], "modes": []})     # no ok:true
    return S.standin(rt)


with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge", headless=True)
    ctx = br.new_context(viewport={"width": 1400, "height": 900})
    ctx.add_init_script(S.INIT.replace("%SCHEME%", "dark"))
    ctx.route("**/*", route)
    ctx.route_web_socket(re.compile(".*"), lambda ws: None)
    page = ctx.new_page()
    page.goto(S.BASE + "/", wait_until="load")
    page.wait_for_timeout(3000)
    hits.clear()
    # sessions in Luke's window on (the stand-in's /config may not say so), then the board's own call
    page.evaluate("() => { CFG.sessionsHosted = true; fillRowPreset(); }")
    page.wait_for_timeout(12000)
    br.close()

n = len(hits)
good = n <= 12
print(("ok   " if good else "FAIL ") + f"/term/presets without ok:true asked {n} times in 12 s (was thousands)")
sys.exit(0 if good else 1)
