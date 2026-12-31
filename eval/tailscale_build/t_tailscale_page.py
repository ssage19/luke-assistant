""""Connect my phone" on the PC page (1.3.1), in a real browser. The page is this checkout's built index.html
(LUKE_PAGE_FILE, else interface/ui/index.html), opened on a port nobody listens on: every request is answered here
(/setup/tailscale/* by a scripted stand-in whose steps the test moves on, /phonelink/* and the model by stubs, the rest
from eval/demo/make_demo.py). Nothing reaches a running Luke or a real Tailscale; spoken replies are off.

    python t_tailscale_page.py        (the system Python, which has Playwright)
"""
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import parse_qs, urlparse

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "eval" / "demo"))
UI = ROOT / "interface" / "ui"
PAGE = Path(os.environ.get("LUKE_PAGE_FILE") or UI / "index.html")
BASE = "http://127.0.0.1:18798"
import make_demo  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

ok, fails, errors = 0, [], []
INIT = """
try{ delete window.BroadcastChannel; }catch(e){}
const s = JSON.parse(localStorage.getItem('luke.settings') || '{}');
Object.assign(s, { voiceOn: false, micOn: false, barge: false, watch: false, askSend: false, brain: true });
localStorage.setItem('luke.settings', JSON.stringify(s)); localStorage.setItem('luke.takeCharge', '1');
"""
DNS = "heron-pc.tail0000.ts.net"


def check(c, what):
    global ok
    if c:
        ok += 1
        print("ok   " + what, flush=True)
    else:
        fails.append(what)
        print("FAIL " + what, flush=True)


PG = {"page": None}


def until(fn, t=6.0):
    end = time.time() + t
    while time.time() < end:
        try:
            if fn():
                return True
        except Exception:  # noqa: BLE001
            pass
        if PG["page"]:
            PG["page"].wait_for_timeout(100)
        else:
            time.sleep(0.1)
    return False


def base_state():
    return {"os": "Windows", "installed": False, "version": "", "backend": "", "signed_in": False, "account": "",
            "dns_name": "", "magicdns": False, "https": False, "serving": False, "address": "", "port_taken": False,
            "problem": "", "problem_text": "", "needs_operator": False, "operator_cmd": "", "auth_url": "", "step": "install",
            "jobs": {}, "store": {"ios": "https://apps.apple.com/app/tailscale/id1470499037",
                                  "android": "https://play.google.com/store/apps/details?id=com.tailscale.ipn"},
            "install": {"how": "winget", "download": "https://tailscale.com/download/windows", "commands": []}}


ST = {"s": base_state()}
POSTS, GETS, CODES, MODEL_SAID = [], [], [], []


def ts_route(rt):
    req = rt.request
    path = urlparse(req.url).path
    if req.method == "GET":
        GETS.append(time.time())
        return rt.fulfill(status=200, content_type="application/json", body=json.dumps(ST["s"]))
    d = json.loads(req.post_data or "{}")
    POSTS.append((path, d))
    out = {"ok": True}
    if path.endswith("/install"):
        ST["s"]["jobs"] = {"install": {"id": "j1", "kind": "ts_install", "state": "running", "error": "", "lines": []}}
        out = {"ok": True, "job": "j1"}
    elif path.endswith("/login"):
        ST["s"]["jobs"] = {"login": {"id": "j2", "kind": "ts_login", "state": "running", "error": "", "lines": [],
                                     "url": "https://login.tailscale.com/a/1a2b3c"}}
        out = {"ok": True, "job": "j2"}
    elif path.endswith("/serve"):
        ST["s"]["jobs"] = {"serve": {"id": "j3", "kind": "ts_serve", "state": "running", "error": "", "lines": []}}
        out = {"ok": True, "job": "j3"}
    elif path.endswith("/open"):
        out = {"ok": True, "url": "https://login.tailscale.com/admin/dns"}
    rt.fulfill(status=200, content_type="application/json", body=json.dumps(out))


def code_route(rt):
    CODES.append(1)
    rt.fulfill(status=200, content_type="application/json", body=json.dumps(
        {"code": "123456", "expires_in": 300, "links": {"address": "https://" + DNS, "web": f"https://{DNS}/phone/app/#pair=123456",
                                                         "app": f"luke-pair://{DNS}?code=123456", "qr": f"https://{DNS}/phone/app/#pair=123456"}}))


def model(rt):
    body = rt.request.post_data_json or {}
    msgs = body.get("messages") or []
    said = (msgs[-1]["content"] if msgs else "").split("[The user says:]")[-1].strip().lower()
    MODEL_SAID.append(said)
    text = "The phone setup is open.\n[[do: guide | phone]]" if "phone" in said else "Good afternoon."
    sse = "data: " + json.dumps({"choices": [{"delta": {"content": text}}]}) + "\n\n"
    rt.fulfill(status=200, headers={"Content-Type": "text/event-stream"}, body=sse + "data: [DONE]\n\n")


def standin(rt):
    u = urlparse(rt.request.url)
    if u.scheme == "data":
        return rt.fallback()
    if f"{u.scheme}://{u.netloc}" != BASE:
        return rt.abort()
    path = u.path
    if path in ("/", "/index.html"):
        return rt.fulfill(status=200, content_type="text/html; charset=utf-8", body=PAGE.read_bytes())
    f = UI / path.lstrip("/")
    if rt.request.method == "GET" and f.is_file() and UI in f.resolve().parents:
        return rt.fulfill(status=200, path=str(f))
    if path.startswith(("/setup/", "/update/", "/connect/")):
        return rt.fulfill(status=404, content_type="application/json", body='{"error":"not_found"}')
    own = {"/board": {"projects": [], "hours": 24}, "/term/state": {"ok": True, "seq": 0, "up": True, "sessions": []},
           "/phonelink/state": {"up": True, "devices": [], "pair": {"active": False}, "push": {"configured": False}},
           "/channels": {"channels": []}, "/term/key": {"key": "k", "available": True},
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
    ctx.route("**/*", standin)
    ctx.route_web_socket(re.compile(".*"), lambda ws: ws.close())
    ctx.route("**/setup/tailscale/**", ts_route)
    ctx.route("**/phonelink/code", code_route)
    ctx.route("**/v1/chat/completions", model)
    ctx.route("**/brain/context*", lambda r: r.fulfill(content_type="application/json", body=json.dumps({"text": "[LIVE SYSTEM CONTEXT]\n"})))
    for p in ("**/session_send", "**/session_start", "**/term/send", "**/term/answer", "**/term/open", "**/term/close",
              "**/term/notify", "**/phonelink/interrupt", "**/phonelink/lines", "**/phonelink/page", "**/brain/turn"):
        ctx.route(p, lambda r: r.fulfill(content_type="application/json", body='{"ok":true}'))


def step_state(page, host):
    return page.evaluate(f"Object.fromEntries([...document.querySelectorAll('{host} .tsstep')].map(l=>[l.dataset.step, l.className.split(' ')[1]]))")


def move(**kw):
    ST["s"].update(kw)


with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge", headless=True)
    ctx = br.new_context(viewport={"width": 1280, "height": 900})
    setup(ctx)
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    PG["page"] = page
    page.goto(BASE + "/", wait_until="domcontentloaded")
    page.wait_for_function("() => typeof tsInit === 'function' && typeof CFG !== 'undefined' && CFG", timeout=40000)

    # 1. Settings › Phones: one line, then the steps on Connect My Phone
    page.evaluate("openDrawer(true)")
    check(until(lambda: "isn’t on this PC yet" in page.text_content("#tsSum"), 6), "opening Settings reads one summary line")
    check(page.is_hidden("#phoneTs") and page.text_content("#tsOpen") == "Connect My Phone", "the steps stay closed until asked for")
    page.click("#tsOpen")
    check(until(lambda: page.is_visible("#phoneTs .tsstep.now[data-step='install']"), 5), "Connect My Phone opens the steps at Install")
    check(page.get_attribute("#tsOpen", "aria-expanded") == "true", "the button says it is expanded")
    st = step_state(page, "#phoneTs")
    check(st == {"install": "now", "signin": "later", "https": "later", "serve": "later", "phone": "later"}, f"one step now, the rest later ({st})")
    check(page.evaluate("document.querySelectorAll('#phoneTs .tsstep.later button').length") == 0, "later steps have no buttons")

    # 2. Install after his press, then the step ticks itself off
    page.click("#phoneTs [data-ts='install']")
    check(until(lambda: any(p == "/setup/tailscale/install" and d.get("yes") is True for p, d in POSTS), 3), "Install Tailscale posts with yes:true")
    check(until(lambda: "Installing" in page.text_content("#phoneTs .tsstep.now"), 5), "while it runs: Installing… and the permission note")
    move(installed=True, version="1.106.6", step="signin", jobs={})
    check(until(lambda: step_state(page, "#phoneTs").get("install") == "done", 6), "installed is noticed by itself (no press)")
    check("Signed in" in page.text_content("#phoneTs .tsstep.now .tstitle"), "next: sign in")

    # 3. Sign in: the job's page as a link; then signed in
    page.click("#phoneTs [data-ts='signin']")
    check(until(lambda: page.query_selector("#phoneTs .tsstep.now a[href='https://login.tailscale.com/a/1a2b3c']") is not None, 6),
          "a sign-in link while the browser finishes it")
    check(page.get_attribute("#phoneTs .tsstep.now a", "rel") == "noopener noreferrer", "the link opens apart from Luke's page")
    move(signed_in=True, backend="Running", account="robin@example.com<b>x</b>", dns_name=DNS, magicdns=False, step="https", jobs={})
    check(until(lambda: step_state(page, "#phoneTs").get("signin") == "done", 6), "signed in is noticed")
    check("robin@example.com<b>x</b>" in page.text_content("#phoneTs .tsstep[data-step='signin']") and
          page.query_selector("#phoneTs .tsstep[data-step='signin'] b") is None, "the account is shown as text, never as markup")
    txt = page.text_content("#phoneTs .tsstep.now")
    check("MagicDNS" in txt and "Enable HTTPS" in txt and "public log" in txt, "HTTPS: MagicDNS first, Enable HTTPS, the public-log note")

    # 4. The DNS page opens; waiting; noticed
    page.click("#phoneTs [data-ts='dns']")
    check(until(lambda: ("/setup/tailscale/open", {"what": "admin_dns"}) in POSTS, 3), "Open the DNS Page asks the server for the fixed page")
    check(until(lambda: "Waiting for HTTPS" in page.text_content("#phoneTs .tsstep.now"), 4), "then it waits, saying so")
    move(https=True, magicdns=True, step="serve")
    check(until(lambda: step_state(page, "#phoneTs").get("https") == "done", 6), "HTTPS on is noticed")
    check("internet" in page.text_content("#phoneTs .tsstep.now"), "sharing says: your own network only, never the internet")

    # 5. Something else on 443: no button
    move(port_taken=True)
    check(until(lambda: "won’t replace it" in page.text_content("#phoneTs .tsstep.now"), 6) and
          page.query_selector("#phoneTs [data-ts='serve']") is None, "a taken address: said, and no Share button")
    move(port_taken=False)
    check(until(lambda: page.query_selector("#phoneTs [data-ts='serve']") is not None, 6), "free again: Share With My Phones")
    page.click("#phoneTs [data-ts='serve']")
    check(until(lambda: any(p == "/setup/tailscale/serve" and d.get("yes") is True for p, d in POSTS), 3), "Share posts with yes:true")
    move(serving=True, address="https://" + DNS, step="phone", jobs={})
    check(until(lambda: step_state(page, "#phoneTs").get("serve") == "done", 6), "shared is noticed")
    check(DNS in page.text_content("#phoneTs .tsstep[data-step='serve']"), "the address phones use is shown")
    links = page.evaluate("[...document.querySelectorAll('#phoneTs .tsstep.now a')].map(a=>a.href)")
    check(any("id1470499037" in x for x in links) and any("com.tailscale.ipn" in x for x in links), "the phone step links both stores")
    check("same account" in page.text_content("#phoneTs .tsstep.now"), "and says: the same account")
    check("Ready: phones reach Luke at https://" + DNS in page.text_content("#tsSum"), "the summary says ready")

    # 6. It ends in the existing QR code
    page.click("#phoneTs [data-ts='pair']")
    check(until(lambda: page.is_visible("#phoneCode svg.qr"), 5) and CODES, "Show the Pairing Code makes a code and shows its QR code")

    # 7. Polling stops when Settings closes
    page.evaluate("openDrawer(false)")
    page.wait_for_timeout(1500)
    n = len(GETS)
    page.wait_for_timeout(7000)
    check(len(GETS) == n, f"no reads while the flow is out of sight ({len(GETS) - n} more)")

    # 8. Linux: the commands to type are shown as text
    ST["s"] = dict(base_state(), os="Linux", install={"how": "manual", "download": "https://tailscale.com/download/linux",
                                                      "commands": ["curl -fsSL https://tailscale.com/install.sh | sh", "sudo tailscale set --operator=$USER"]})
    page.evaluate("openDrawer(true)")
    check(until(lambda: len(page.query_selector_all("#phoneTs .tscmds code")) == 2, 8), "Linux: the two commands, as code to copy")
    check(page.query_selector("#phoneTs [data-ts='install']") is None, "and no Install button there")
    page.evaluate("openDrawer(false)")

    # 9. "Luke, connect my phone": the model's guide action opens the flow; Luke talks through the next step
    ST["s"] = base_state()
    page.evaluate("TS.open=false; document.getElementById('phoneTs').hidden=true")
    page.evaluate("send('Luke, connect my phone')")
    check(until(lambda: page.evaluate("document.getElementById('drawer').classList.contains('open')") and page.is_visible("#phoneTs .tsstep"), 8),
          "[[do: guide | phone]] opens Settings at the steps")
    check(until(lambda: "The phone setup is open." in page.text_content("#log"), 4), "the model's own sentence is the reply")
    check("I spoke too soon" not in page.text_content("#log"), "opening the flow counts as done (no take-back)")
    move(installed=True, step="signin")
    check(until(lambda: "Tailscale is installed. Next, sign in to it." in page.text_content("#log"), 10), "a step ticking off while guided: Luke says the next one")
    page.wait_for_timeout(4000)
    check(page.text_content("#log").count("Tailscale is installed.") == 1, "said once")
    page.evaluate("openDrawer(false)")

    # 10. The wizard's Phone step carries the same flow
    page.evaluate("wizOpen({step:'phone'})")
    check(until(lambda: page.is_visible("#wzTs .tsstep.now[data-step='signin']"), 8), "the wizard's Phone step shows the steps")
    check(page.is_visible("#wzPair"), "with Pair a Phone still under them")
    page.evaluate("wizClose()")

    check(not errors, f"no page errors ({errors[:3]})")
    br.close()

print(f"\n{ok} passed, {len(fails)} failed")
sys.exit(1 if fails else 0)
