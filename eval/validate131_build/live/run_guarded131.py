"""Run one browser suite against the RUNNING trial (1.3.1 RC on 8750) with the phone feed and the turn record held back.

  python eval\\validate131_build\\live\\run_guarded131.py eval\\brain_build\\t_brain_page.py [args...]

Adapted from eval/validate_build/live/run_guarded.py (1.3.0). Adds /brain/turn to the held paths, so a suite that does
not stub it never writes the trial's logs/turns.jsonl (and so never feeds the learning pass). The held routes are
registered first on every page, so a suite's own routes for the same paths (registered later) still win. Every other
/phonelink POST that reaches the network is recorded (none should). Console messages that mention a Content Security
Policy are recorded too. The suite itself is unchanged and runs as __main__.
Summary -> scratch/guard_<suite>.json
"""
import json
import runpy
import sys
import time
from pathlib import Path

from playwright.sync_api._generated import Browser, BrowserContext

HERE = Path(__file__).resolve().parent
(HERE / "scratch").mkdir(exist_ok=True)
suite = Path(sys.argv[1]).resolve()
LOG = {"suite": str(suite), "held": [], "phonelink_to_network": [], "csp_console": [], "start": time.time()}
HOLD = ("/phonelink/lines", "/phonelink/page", "/brain/turn",
        # added after the first pass: the updates page suite's page acked the trial's "since you left" block
        "/brain/today/briefed", "/brain/care/claim", "/brain/triggers/ack")


def _hold(rt):
    LOG["held"].append(rt.request.url.split("?")[0].split("8750")[-1])
    rt.fulfill(status=200, content_type="application/json", body='{"ok": true}')


def _watch(req):
    if "/phonelink/" in req.url and req.method == "POST" and not any(h in req.url for h in HOLD):
        LOG["phonelink_to_network"].append(req.url.split("8750")[-1])


def _console(msg):
    try:
        t = msg.text
    except Exception:  # noqa: BLE001
        return
    if "Content Security Policy" in t or "Content-Security-Policy" in t:
        LOG["csp_console"].append(t[:300])


def _arm(page):
    for h in HOLD:
        page.route("**" + h, _hold)
    page.on("request", _watch)
    page.on("console", _console)
    return page


_ctx_new_page, _br_new_page = BrowserContext.new_page, Browser.new_page
BrowserContext.new_page = lambda self, *a, **k: _arm(_ctx_new_page(self, *a, **k))
Browser.new_page = lambda self, *a, **k: _arm(_br_new_page(self, *a, **k))

sys.argv = [str(suite)] + sys.argv[2:]
sys.path.insert(0, str(suite.parent))
code = 0
try:
    runpy.run_path(str(suite), run_name="__main__")
except SystemExit as e:
    code = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
finally:
    LOG["exit"] = code
    LOG["held_count"] = len(LOG["held"])
    LOG["held"] = sorted(set(LOG["held"]))
    (HERE / "scratch" / f"guard_{suite.stem}.json").write_text(json.dumps(LOG, indent=1), encoding="utf-8")
    print(f"[guard] held {LOG['held_count']} posts ({LOG['held']}); /phonelink POSTs to the network: "
          f"{LOG['phonelink_to_network']}; CSP console lines: {len(LOG['csp_console'])}", flush=True)
sys.exit(code)
