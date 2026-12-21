"""Run one browser suite against the RUNNING trial with the phone feed guarded.

  python eval\\validate_build\\live\\run_guarded.py eval\\brain_build\\t_brain_page.py [args...]

Why: with phones paired, the real page posts every line it shows to /phonelink/lines (kind "luke" lines in the phone's
feed) and its settings to /phonelink/page. Several suites let those through to the running Luke, and the paired
physical phone's app would show the lines as notifications. This wrapper adds a PAGE-level route on every page the
suite opens (page routes win over context routes) that answers those two paths itself, and records every other
/phonelink POST that reaches the network (none should). The suite itself is unchanged and runs as __main__.
Summary -> scratch/guard_<suite>.json
"""
import json
import runpy
import sys
import time
from pathlib import Path

from playwright.sync_api._generated import Browser, BrowserContext

HERE = Path(__file__).resolve().parent
suite = Path(sys.argv[1]).resolve()
LOG = {"suite": str(suite), "held": [], "phonelink_to_network": [], "start": time.time()}
HOLD = ("/phonelink/lines", "/phonelink/page")


def _hold(rt):
    LOG["held"].append(rt.request.url.split("?")[0].split("8750")[-1])
    rt.fulfill(status=200, content_type="application/json", body='{"ok": true}')


def _watch(req):
    if "/phonelink/" in req.url and req.method == "POST" and not any(h in req.url for h in HOLD):
        LOG["phonelink_to_network"].append(req.url.split("8750")[-1])


def _arm(page):
    for h in HOLD:
        page.route("**" + h, _hold)
    page.on("request", _watch)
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
    print(f"[guard] held {LOG['held_count']} phone-feed posts; /phonelink POSTs to the network: {LOG['phonelink_to_network']}", flush=True)
sys.exit(code)
