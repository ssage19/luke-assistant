"""tests/page_file.py holds back the writes a freshly loaded page makes by itself (1.3.1 RC validation): the updates
page suite's real page posted /brain/today/briefed to the running trial, which acked its "since you left" block and
moved luke_today.json's last brief, because that suite's catch-all route passes unknown requests on with continue_().

This suite never talks to a real Luke: page_file.LUKE is pointed at a stand-in HTTP server on 127.0.0.1 that counts
what reaches it. Without the hold, the held POSTs reach the stand-in and the checks fail.

    python t_page_hold.py        (the system Python, which has Playwright)
"""
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import page_file  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
ok = bad = 0
HITS = []


def check(c, what):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    print(("ok   " if c else "FAIL ") + what, flush=True)


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _answer(self, body):
        b = json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json" if body is not None else "text/html")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        HITS.append(("GET", self.path))
        if self.path == "/":
            b = b"<!doctype html><title>stand-in</title><p>stand-in"
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)
            return
        self._answer({"real": True})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        self.rfile.read(n)
        HITS.append(("POST", self.path))
        self._answer({"real": True})


srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_address[1]}"
page_file.LUKE = BASE           # the hold matches this origin; the real Luke on 8750 is never asked
HELD = getattr(page_file, "HELD", ("/brain/today/briefed", "/brain/care/claim", "/brain/triggers/ack", "/phonelink/lines",
                                   "/phonelink/page", "/brain/turn"))      # (a page_file without the hold fails, not crashes)

POST_JS = """async (p) => { const r = await fetch(p, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}'});
  return await r.json(); }"""
GET_JS = "async (p) => (await fetch(p)).json()"


def posted(p):
    return [h for h in HITS if h == ("POST", p)]


with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge", headless=True)

    # 1. no route of the suite's own: the hold answers, nothing reaches the server
    ctx = br.new_context()
    page = ctx.new_page()
    page.goto(BASE + "/")
    for p in HELD:
        r = page.evaluate(POST_JS, p)
        check(r == {"ok": True} and not posted(p), f"{p}: held with no route of the suite's own ({r})")
    r = page.evaluate(GET_JS, "/brain/today/briefed")
    check(r == {"real": True}, "a GET of the same path still reaches Luke (reads are not held)")
    r = page.evaluate(POST_JS, "/brain/act")
    check(r == {"real": True} and posted("/brain/act"), "a POST that is not on the list still reaches Luke")
    ctx.close()

    # 2. a catch-all that passes everything on with continue_() (as t_updates_page.py does), registered after the hold
    HITS.clear()
    ctx = br.new_context()
    ctx.route("**/*", lambda rt: rt.continue_())
    page = ctx.new_page()
    page.goto(BASE + "/")
    r = page.evaluate(POST_JS, "/brain/today/briefed")
    check(r == {"ok": True} and not posted("/brain/today/briefed"), f"held through a suite's continue_() ({r}, {HITS})")
    r = page.evaluate(POST_JS, "/brain/today/briefed?x=1")
    check(r == {"ok": True} and not [h for h in HITS if h[0] == "POST" and "briefed" in h[1]], "…with a query string too")
    r = page.evaluate(POST_JS, "/brain/today")
    check(r == {"real": True}, "a near path (/brain/today) is not held")
    ctx.close()

    # 3. a suite that stubs a held path itself still sees its own stub
    HITS.clear()
    ctx = br.new_context()
    ctx.route("**/brain/care/claim", lambda rt: rt.fulfill(status=200, content_type="application/json", body='{"mine": 1}'))
    page = ctx.new_page()
    page.goto(BASE + "/")
    r = page.evaluate(POST_JS, "/brain/care/claim")
    check(r == {"mine": 1} and not posted("/brain/care/claim"), f"a suite's own stub of a held path wins ({r})")
    ctx.close()

    # 4. browser.new_page (its own context) is held as well
    HITS.clear()
    page = br.new_page()
    page.route("**/*", lambda rt: rt.continue_())
    page.goto(BASE + "/")
    r = page.evaluate(POST_JS, "/phonelink/lines")
    check(r == {"ok": True} and not posted("/phonelink/lines"), f"browser.new_page: held ({r})")
    page.close()

    seen = getattr(page_file, "HELD_SEEN", [])
    check("/brain/today/briefed" in seen, f"HELD_SEEN records what was held ({sorted(set(seen))})")
    br.close()

srv.shutdown()
print(f"\n{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
