"""Lets the browser suites test a page other than the one the running Luke serves.

    LUKE_PAGE_FILE=D:\\path\\to\\interface\\ui\\index.html  python eval\\brain_build\\t_brain_page.py

With LUKE_PAGE_FILE set, the root document (http://127.0.0.1:8750/ and /index.html) is answered with that file, and
the few static files that travel with the page (SIBLINGS: the microphone's AudioWorklet, which the page's script-src
policy keeps in a file of its own) are answered from that file's folder, so an older running Luke without them still
serves the new page; every other request still goes to the running Luke (each suite stubs what it acts on). Without
it, nothing changes. Used for a page built in a git worktree, which the running Luke (serving the main checkout) does
not see.

Importing this module also holds back, in every browser context and page the suite opens, the POSTs a freshly loaded
page makes by itself that change the running Luke's data or reach a paired phone (HELD: the brief marked given, which
also acks "since you left"; the care card claimed; the "I was off" lines acked; the phone feed; the turn record). They
are answered {"ok": true} here and never reach Luke. The hold is registered when the context (or page) is made, before
any of the suite's own routes, so a suite that stubs one of these paths itself still sees its own stub (Playwright asks
the route added last first), and a suite route that passes one on with continue_() is answered the same way. The 1.3.1 RC validation found the updates page suite's page acking the trial's "since you
left" block through /brain/today/briefed.
"""
import json
import os
from pathlib import Path

LUKE = "http://127.0.0.1:8750"
SIBLINGS = {"cap-worklet.js": "text/javascript; charset=utf-8"}
HELD = ("/brain/today/briefed", "/brain/care/claim", "/brain/triggers/ack", "/phonelink/lines", "/phonelink/page",
        "/brain/turn")
HELD_SEEN = []          # the held paths, in order (for a suite that wants to see what its page tried)


def _held_url(url):
    if not url.startswith(LUKE + "/"):
        return False
    return url[len(LUKE):].split("?")[0].split("#")[0] in HELD


def _hold(route):
    if route.request.method != "POST":
        return route.fallback()
    HELD_SEEN.append(route.request.url[len(LUKE):].split("?")[0])
    return route.fulfill(status=200, content_type="application/json", body='{"ok": true}')


def hold_writes(target):
    """Hold HELD on a Playwright context or page (done for you on every context and page made after this import)."""
    target.route(_held_url, _hold)
    return target


def _install():
    try:
        from playwright.sync_api._generated import Browser, Route
    except Exception:  # noqa: BLE001 - no Playwright: nothing to hold
        return
    if getattr(Browser, "_luke_hold", False):
        return
    new_context, new_page = Browser.new_context, Browser.new_page
    Browser.new_context = lambda self, *a, **k: hold_writes(new_context(self, *a, **k))
    Browser.new_page = lambda self, *a, **k: hold_writes(new_page(self, *a, **k))
    # A suite's catch-all route that ends in continue_() (or fetch()) sends the request to the network straight away,
    # past the hold registered before it: those two hold the same POSTs.
    cont, fetch = Route.continue_, Route.fetch

    def continue_(self, *a, **k):
        if self.request.method == "POST" and _held_url(self.request.url):
            return _hold(self)
        return cont(self, *a, **k)

    def fetch_(self, *a, **k):
        if self.request.method == "POST" and _held_url(k.get("url") or self.request.url):
            raise RuntimeError("page_file: a held write (%s) is never fetched from the running Luke" % self.request.url)
        return fetch(self, *a, **k)

    Route.continue_, Route.fetch = continue_, fetch_
    Browser._luke_hold = True


_install()


def page_bytes(default=None):
    """The page to serve in place of Luke's own: LUKE_PAGE_FILE, else `default` (a path), else None."""
    f = os.environ.get("LUKE_PAGE_FILE") or default
    return Path(f).read_bytes() if f else None


def use_page_file(target):
    """Route Luke's root document to LUKE_PAGE_FILE on a Playwright page or context. Returns the path used, or ''."""
    f = os.environ.get("LUKE_PAGE_FILE")
    if not f:
        return ""
    body = Path(f).read_bytes()
    for url in (LUKE + "/", LUKE + "/index.html"):
        target.route(url, lambda r: r.fulfill(status=200, content_type="text/html; charset=utf-8", body=body))
    for name, ctype in SIBLINGS.items():
        side = Path(f).parent / name
        if side.is_file():
            data = side.read_bytes()
            target.route(f"{LUKE}/{name}", lambda r, d=data, t=ctype: r.fulfill(status=200, content_type=t, body=d))
            # An AudioWorklet's module fetch never reaches Playwright's routes: when the running Luke has no such file
            # (404), load the same bytes from a blob: URL instead. The routed document carries no CSP header, so the
            # blob is allowed here; under Luke's real policy the first, real fetch is the one that succeeds.
            target.add_init_script(WORKLET_FALLBACK % (json.dumps("/" + name), json.dumps(data.decode("utf-8"))))
    return f


WORKLET_FALLBACK = """(() => { if (!window.AudioWorklet) return; const want = %s, src = %s, base = AudioWorklet.prototype.addModule;
  AudioWorklet.prototype.addModule = function (url, opts) { const self = this;
    return base.call(self, url, opts).catch(err => { if (new URL(url, location.href).pathname !== want) throw err;
      return base.call(self, URL.createObjectURL(new Blob([src], {type: 'text/javascript'})), opts); }); }; })();"""
