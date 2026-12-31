"""Luke's pages under their script-src policy, in a real browser (1.3.x cleanup).

Each page (index.html, term.html, classic.html, nightdesk.html) is opened from a scratch listener of this script that
serves interface/ui with the Content-Security-Policy luke_csp gives (as luke_server's Handler sends it); every API
request is answered by eval/demo/make_demo.py's stand-ins through Playwright routes. Nothing reaches a running Luke;
spoken replies are off.

    python t_csp_page.py        (the system Python, which has Playwright; LUKE_PAGE_FILE for another index.html)

Checked: each page starts with no policy violation; xterm draws in term.html; the microphone's capture worklet loads
from /cap-worklet.js while a blob: worklet is refused; an injected <script> and an onclick attribute do not run.
"""
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "eval" / "demo"))
sys.path.insert(0, str(ROOT / "interface"))
UI = ROOT / "interface" / "ui"
PAGE = Path(os.environ.get("LUKE_PAGE_FILE") or UI / "index.html")
import luke_csp  # noqa: E402
import make_demo  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402


class Files(BaseHTTPRequestHandler):
    """The files of interface/ui with luke_csp's headers, as luke_server's Handler sends them. A real listener: an
    AudioWorklet's module fetch does not pass through Playwright's routes. Anything else is 404 (a WebSocket too)."""
    def do_GET(self):
        path = urlparse(self.path).path
        f = PAGE if path in ("/", "/index.html") else (UI / path.lstrip("/")).resolve()
        if f != PAGE and (not f.is_file() or not f.is_relative_to(UI.resolve())):
            self.send_response(404)
            self.send_header("Content-Security-Policy", luke_csp.NOT_A_PAGE)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        body = f.read_bytes()
        page = f.suffix == ".html"
        self.send_response(200)
        self.send_header("Content-Type", {".html": "text/html; charset=utf-8", ".js": "application/javascript",
                                          ".css": "text/css"}.get(f.suffix, "application/octet-stream"))
        self.send_header("Content-Security-Policy", luke_csp.for_page(body) if page else luke_csp.NOT_A_PAGE)
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


SRV = ThreadingHTTPServer(("127.0.0.1", 0), Files)
threading.Thread(target=SRV.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{SRV.server_address[1]}"      # a scratch port: never Luke's

ok, fails = 0, []
INIT = """
try{ delete window.BroadcastChannel; }catch(e){}
window.__csp=[];
document.addEventListener('securitypolicyviolation', e=>{ window.__csp.push(e.violatedDirective+' '+(e.blockedURI||'inline')); });
try{
const s = JSON.parse(localStorage.getItem('luke.settings') || '{}');
Object.assign(s, { voiceOn: false, micOn: false, barge: false, watch: false, askSend: false });
localStorage.setItem('luke.settings', JSON.stringify(s));
}catch(e){}
"""


def check(c, what, got=None):
    global ok
    if c:
        ok += 1
        print("ok   " + what, flush=True)
    else:
        fails.append(what)
        print("FAIL " + what + ("" if got is None else f"  (got {str(got)[:300]!r})"), flush=True)


def standin(rt):
    u = urlparse(rt.request.url)
    if u.scheme in ("data", "blob"):
        return rt.fallback()
    if f"{u.scheme}://{u.netloc}" != BASE:
        return rt.abort()
    path = u.path
    f = UI / path.lstrip("/")
    if rt.request.method == "GET" and (path in ("/", "/index.html") or (f.is_file() and UI in f.resolve().parents)):
        return rt.fallback()                                  # the page and its files: from the scratch listener
    if path.startswith(("/setup/", "/update/", "/connect/")):
        return rt.fulfill(status=404, content_type="application/json", body='{"error":"not_found"}')
    term = [{"id": "abc123abc123", "name": "Heron Yard", "folder": "D:\\Work\\Heron Yard", "alive": True}] \
        if "/term.html" in (rt.request.headers.get("referer") or "") else []         # the pop-out's one session only
    own = {"/board": {"projects": [], "hours": 24}, "/term/state": {"ok": True, "seq": 0, "up": True, "sessions": term},
           "/term/key": {"key": "k"}, "/phonelink/state": {"devices": [], "code": "", "settings": {}}, "/channels": {"channels": []},
           "/config": dict(make_demo.config(), profile={"file": "", "text": "", "address": "Robin"})}
    if path in own:
        a = own[path]
    else:
        try:
            body = rt.request.post_data_json or {}
        except Exception:  # noqa: BLE001
            body = {}
        a = make_demo.answer(path, parse_qs(u.query), body if isinstance(body, dict) else {})
        if a is None:
            a = {}
    rt.fulfill(status=200, content_type="application/json", body=json.dumps(a))


def setup(ctx):
    ctx.add_init_script(INIT)
    ctx.route("**/*", standin)                                # a WebSocket goes to the scratch listener: 404, closed
    ctx.route("**/v1/chat/completions", lambda r: r.fulfill(status=200, headers={"Content-Type": "text/event-stream"},
                                                             body='data: {"choices":[{"delta":{"content":"Fine."}}]}\n\ndata: [DONE]\n\n'))
    for p in ("**/session_send", "**/session_start", "**/term/send", "**/term/answer", "**/term/open", "**/term/close",
              "**/term/notify", "**/phonelink/interrupt", "**/phonelink/lines", "**/phonelink/page", "**/brain/turn", "**/sleep"):
        ctx.route(p, lambda r: r.fulfill(content_type="application/json", body='{"ok":true}'))


WORKLET = """async (u) => { try{ const cx=new AudioContext(); await cx.audioWorklet.addModule(u); new AudioWorkletNode(cx,'cap'); cx.close(); return 'loaded'; }
                         catch(e){ return 'refused: '+e.name; } }"""
BLOB = """async () => { try{ const cx=new AudioContext(); const u=URL.createObjectURL(new Blob(["registerProcessor('b',class extends AudioWorkletProcessor{process(){return true}})"],{type:'application/javascript'}));
                         await cx.audioWorklet.addModule(u); cx.close(); return 'loaded'; } catch(e){ return 'refused: '+e.name; } }"""
INJECT = """() => { window.__inj=0; const s=document.createElement('script'); s.textContent='window.__inj=1'; document.body.appendChild(s);
                    const b=document.createElement('button'); b.setAttribute('onclick','window.__inj=2'); b.hidden=true; document.body.appendChild(b); b.click(); b.remove();
                    return window.__inj; }"""

with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge", headless=True, args=["--autoplay-policy=no-user-gesture-required"])
    for name, path, ready in (("index.html", "/", "typeof send==='function' && typeof handleHeard==='function' && !!document.querySelector('#micBtn')"),
                              ("term.html", "/term.html?id=abc123abc123", "!!document.querySelector('#t .xterm') && typeof xt==='object'"),
                              ("classic.html", "/classic.html", "typeof useLocal==='function'"),
                              ("nightdesk.html", "/nightdesk.html", "typeof useLocal==='function'")):
        print(f"\n== {name}")
        ctx = br.new_context(viewport={"width": 1280, "height": 900})
        setup(ctx)
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e, errs=errs: errs.append(str(e)))
        pg.on("console", lambda m, errs=errs: errs.append(m.text) if m.type == "error" and "Content Security Policy" in m.text else None)
        resp = pg.goto(BASE + path)
        csp = (resp.headers or {}).get("content-security-policy", "") if resp else ""
        check("script-src 'self' 'sha256-" in csp, f"{name} is served with script-src 'self' and its hashes", csp)
        try:
            pg.wait_for_function(ready, timeout=8000)
            started = True
        except Exception:  # noqa: BLE001
            started = False
        check(started, f"{name}: its scripts ran ({ready})", errs[:3])
        pg.wait_for_timeout(1200)
        print("     (started; reading the violations)", flush=True)
        v = pg.evaluate("window.__csp.slice()")
        check(v == [] and not [e for e in errs if "Content Security Policy" in e], f"{name}: no policy violation while starting", v + errs[:3])
        check(pg.evaluate(INJECT) == 0, f"{name}: an injected <script> and an onclick attribute do not run")
        v = pg.evaluate("window.__csp.slice()")
        check(any(x.startswith("script-src") for x in v), f"{name}: ... and the browser reports both as refused", v)
        if name != "term.html":
            got = pg.evaluate(WORKLET, pg.evaluate("CAP_WORKLET"))
            check(got == "loaded", f"{name}: the capture worklet loads from {pg.evaluate('CAP_WORKLET')}", got)
            got = pg.evaluate(BLOB)
            check(got.startswith("refused"), f"{name}: a blob: worklet is refused under the policy", got)
        ctx.close()
    print("\n== control: the same page with the policy bypassed")
    ctx = br.new_context(bypass_csp=True)
    setup(ctx)
    pg = ctx.new_page()
    pg.goto(BASE + "/")
    pg.wait_for_function("typeof send==='function'", timeout=8000)
    check(pg.evaluate(BLOB) == "loaded", "without the policy a blob: worklet loads: the refusal above is script-src's")
    check(pg.evaluate(INJECT) == 2, "without the policy the injected <script> and onclick run: the refusal above is the policy's")
    ctx.close()
    br.close()
SRV.shutdown()

print(f"\n{ok} passed, {len(fails)} failed")
for f in fails:
    print("  FAIL", f)
sys.exit(1 if fails else 0)
