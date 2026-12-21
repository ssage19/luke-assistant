"""Check 6 (1.3 validation): the PC page at rest, with Today visible, against the 1.2.2 page.

eval/redesign_build/probe_page.py's measurements (CDP Performance metrics: task time, script time, layouts, style
recalcs; animation frames by counting requestAnimationFrame), but on pc_a11y13.py's route-only stand-in so neither page
touches a running Luke and Today has made-up data to show. Each page: 15 s to settle, then SECONDS of rest, dark scheme,
1400 x 900, spoken replies and the microphone off. Runs:
  1.2.2   git show 1549eda:interface/ui/index.html (written to scratch\\index-1.2.2.html), its default side panel
  1.3     this checkout's interface/ui/index.html with Today chosen in the side panel
  1.3 wip this checkout's page on Work in progress (the 1.2.2 view), for the like-for-like comparison

    python idle13.py [--seconds=40] [--rounds=2]     -> idle13.json beside it
"""
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.stdout.reconfigure(encoding="utf-8")
import pc_a11y13 as S  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

SECONDS = int(next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--seconds=")), "40"))
ROUNDS = int(next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--rounds=")), "2"))
OLD = HERE / "scratch" / "index-1.2.2.html"
NEW = ROOT / "interface" / "ui" / "index.html"
INIT = """
window.__raf = 0; const _raf = window.requestAnimationFrame.bind(window);
window.requestAnimationFrame = f => { window.__raf++; return _raf(f); };
try { localStorage.setItem('luke.deskView', '%VIEW%'); } catch (e) {}
"""


def probe(br, page_file, view):
    S.PAGE = page_file
    ctx = br.new_context(viewport={"width": 1400, "height": 900}, color_scheme="dark")
    ctx.add_init_script(S.INIT.replace("%SCHEME%", "dark"))
    ctx.add_init_script(INIT.replace("%VIEW%", view))
    ctx.route("**/*", S.standin)
    import re
    ctx.route_web_socket(re.compile(".*"), lambda ws: None)
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    seen = []
    page.goto(S.BASE + "/", wait_until="load")
    page.wait_for_timeout(4000)
    if view == "today":
        page.evaluate("() => { try{ deskView('today'); }catch(e){} }")
    page.wait_for_timeout(11000)
    shown = page.evaluate("() => { const t=document.getElementById('todayCard'); return t ? (!!t.getClientRects().length && !!document.getElementById('td-next')) : null; }")
    cdp = ctx.new_cdp_session(page)
    cdp.send("Performance.enable")
    m0 = {m["name"]: m["value"] for m in cdp.send("Performance.getMetrics")["metrics"]}
    r0 = page.evaluate("() => window.__raf")
    page.on("request", lambda r: seen.append(r.url))
    page.wait_for_timeout(SECONDS * 1000)
    m1 = {m["name"]: m["value"] for m in cdp.send("Performance.getMetrics")["metrics"]}
    r1 = page.evaluate("() => window.__raf")
    dom = page.evaluate("() => document.getElementsByTagName('*').length")
    ctx.close()
    k = 60 / SECONDS
    return {"cpu_pct": round(100 * (m1["TaskDuration"] - m0["TaskDuration"]) / SECONDS, 2),
            "script_pct": round(100 * (m1["ScriptDuration"] - m0["ScriptDuration"]) / SECONDS, 2),
            "layouts_min": int((m1["LayoutCount"] - m0["LayoutCount"]) * k),
            "recalcs_min": int((m1["RecalcStyleCount"] - m0["RecalcStyleCount"]) * k),
            "raf_s": round((r1 - r0) / SECONDS, 1), "requests_min": int(len(seen) * k), "dom": dom,
            "today_shown": shown, "errors": errs[:3],
            "top_requests": __import__("collections").Counter(u.split("?")[0].replace(S.BASE, "") for u in seen).most_common(4)}


def main():
    OLD.parent.mkdir(exist_ok=True)
    OLD.write_bytes(subprocess.run(["git", "show", "1549eda:interface/ui/index.html"], cwd=ROOT, capture_output=True, check=True).stdout)
    out = {"seconds": SECONDS, "rounds": []}
    with sync_playwright() as pw:
        br = pw.chromium.launch(channel="msedge", headless=True)
        for i in range(ROUNDS):
            rnd = {}
            for label, f, view in (("1.2.2", OLD, "work"), ("1.3 today", NEW, "today"), ("1.3 wip", NEW, "work")):
                rnd[label] = probe(br, f, view)
                print(i, label, json.dumps(rnd[label]), flush=True)
            out["rounds"].append(rnd)
        br.close()
    (HERE / "idle13.json").write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
