"""Sign In With Microsoft / Google on the PC page (1.3.1), in a real browser: no buttons without a sign-in app, the
Sign-In Apps fields, a sign-in followed to the end, a signed-in row (whose account, Disconnect, Sign In Again) and its
edit form, and the Outlook.com address offering the sign-in. The page is this checkout's built index.html
(LUKE_PAGE_FILE, else interface/ui/index.html), opened on a port nobody listens on: every request is answered here
(scripted /connect/*, else eval/demo/make_demo.py's stand-in answers); nothing reaches a running Luke, and
window.open is recorded, not run.

    python t_signin_page.py        (the system Python, which has Playwright)
"""
import copy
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
BASE = "http://127.0.0.1:18811"                          # nothing listens here: every request is answered by a route
import make_demo  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

ok, fails, errors = 0, [], []
INIT = """
try{ delete window.BroadcastChannel; }catch(e){}
const s = JSON.parse(localStorage.getItem('luke.settings') || '{}');
Object.assign(s, { voiceOn: false, micOn: false, barge: false, watch: false, askSend: true, brain: true });
localStorage.setItem('luke.settings', JSON.stringify(s));
window.__opened = []; window.open = (u, t, f) => { window.__opened.push([u, t, f]); return null; };
"""
MS_ID = "1234abcd-12ab-34cd-56ef-1234567890ab"
G_ID = "123456789012-abcdefghijklmnopqrstuvwx12345678.apps.googleusercontent.com"
AUTH = "https://login.microsoftonline.com/common/oauth2/v2.0/authorize?client_id=" + MS_ID
POSTS = []
NONE = {"providers": {"microsoft": {"name": "Microsoft", "ready": False}, "google": {"name": "Google", "ready": False}},
        "clients": {"google_client": "", "microsoft_client": "", "microsoft_tenant": "common", "google_secret_set": False}, "flow": None}
ST = {"signin": copy.deepcopy(NONE), "connections": [], "polls": [], "flow": None}
OUTLOOK = {"id": "a1b2c3d4e5f6", "kind": "mail", "name": "Outlook mail", "on": True, "in_today": True, "in_brief": True, "policy": "allowed",
           "cfg": {"how": "microsoft", "grant": "0a0b0c0d0e0f", "user": "robin@tern-quay.example", "block": [], "max_age_days": 0},
           "secret_set": False, "last": {"ok": True, "msg": "Connected. 1 unread in the Inbox.", "t": time.time()},
           "signin": {"provider": "microsoft", "name": "Microsoft", "account": "robin@tern-quay.example", "needs_signin": False}}


def check(c, what):
    global ok
    if c:
        ok += 1
        print("ok   " + what, flush=True)
    else:
        fails.append(what)
        print("FAIL " + what, flush=True)


def until(fn, t=6.0):
    end = time.time() + t
    while time.time() < end:
        try:
            if fn():
                return True
        except Exception:  # noqa: BLE001
            pass
        time.sleep(0.1)
    return False


def conn_state():
    return {"mode": "auto", "local_tools": False, "provider": "claude_code", "leaves_pc": True, "uses": "tools",
            "kinds": ["mail", "calendar", "notes", "mcp"], "builtins": [], "connections": ST["connections"],
            "services": [], "signin": ST["signin"]}


def flow(state, msg="", added=None):
    return {"id": "f1", "provider": "microsoft", "services": ["mail"], "state": state, "msg": msg, "account": "",
            "added": added or [], "note": "", "url": AUTH if state == "waiting" else "", "opened": True, "left_s": 290}


def connect_route(rt):
    req = rt.request
    path = urlparse(req.url).path
    if req.method == "GET":
        body = {"ok": True, "items": [], "done": 0, "total": 0} if path == "/connect/checklist" else conn_state()
        return rt.fulfill(status=200, content_type="application/json", body=json.dumps(body))
    d = json.loads(req.post_data or "{}")
    POSTS.append((path, d))
    out = {"ok": True}
    if path == "/connect/signin/apps":
        ST["signin"]["clients"].update(google_client=d.get("google_client", ""), microsoft_client=d.get("microsoft_client", ""),
                                       microsoft_tenant=d.get("microsoft_tenant", "common"))
        ST["signin"]["providers"]["microsoft"]["ready"] = bool(d.get("microsoft_client"))
        ST["signin"]["providers"]["google"]["ready"] = bool(d.get("google_client"))
        out = {"ok": True, **ST["signin"]}
    elif path == "/connect/signin":
        ST["flow"] = flow("waiting")
        ST["polls"] = [flow("waiting"), flow("done", "Signed in as robin@tern-quay.example. Added Outlook mail.", ["Outlook mail"])]
        out = {"ok": True, "flow": ST["flow"]}
    elif path == "/connect/signin/state":
        f = ST["polls"].pop(0) if ST["polls"] else ST["flow"]
        ST["flow"] = f
        if f and f["state"] == "done" and not ST["connections"]:
            ST["connections"] = [copy.deepcopy(OUTLOOK)]
        out = {"ok": True, **ST["signin"], "flow": f}
    elif path == "/connect/signin/cancel":
        ST["polls"] = []
        ST["flow"] = flow("cancelled", "Stopped.")
        out = {"ok": True, "flow": ST["flow"]}
    elif path == "/connect/remove":
        ST["connections"] = [c for c in ST["connections"] if c["id"] != d.get("id")]
        out = {"ok": True, "revoked": False, "note": "Microsoft has no way for an app to give up its own access. To remove Luke's access fully, open account.live.com/consent/Manage."}
    elif path == "/connect/save":
        out = {"ok": True, "conn": ST["connections"][0] if ST["connections"] else {}, "test": "Connected."}
    elif path == "/connect/discover":
        out = {"ok": True, "domain": "hotmail.com", "host": "outlook.office365.com", "port": 993, "tls": "ssl", "user": d.get("address"),
               "source": "known", "provider": "outlook", "name": "Outlook.com", "password_ok": False, "app_password_url": "",
               "help": ["Outlook.com only lets mail programs in through a Microsoft sign-in."], "note": ""}
    rt.fulfill(status=200, content_type="application/json", body=json.dumps(out))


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
    if path.startswith("/update/") or path.startswith("/setup/"):
        return rt.fulfill(status=404, content_type="application/json", body='{"error":"not_found"}')
    own = {"/board": {"projects": [], "hours": 24}, "/term/state": {"ok": True, "seq": 0, "up": True, "sessions": []},
           "/phonelink/state": {"devices": [], "code": "", "settings": {}},
           "/config": dict(make_demo.config(), profile={"file": "", "text": "", "address": "Robin"})}
    if path in own:
        a = own[path]
    else:
        try:
            body = rt.request.post_data_json or {}
        except Exception:  # noqa: BLE001
            body = {}
        if path in ("/session_send", "/session_start", "/term/send", "/term/answer", "/term/open", "/phonelink/lines", "/brain/act"):
            POSTS.append(("REAL-ACTION " + path, body))
        a = make_demo.answer(path, parse_qs(u.query), body if isinstance(body, dict) else {})
        if a is None:
            a = {}
    rt.fulfill(status=200, content_type="application/json", body=json.dumps(a))


def posts(p):
    return [d for (x, d) in POSTS if x == p]


with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge", headless=True)
    ctx = br.new_context(viewport={"width": 1280, "height": 900})
    ctx.add_init_script(INIT)
    ctx.route("**/*", standin)
    ctx.route_web_socket(re.compile(".*"), lambda ws: ws.close())
    ctx.route("**/connect/**", connect_route)
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(BASE + "/", wait_until="domcontentloaded")
    page.wait_for_function("() => typeof connLoad === 'function' && typeof signinBlock === 'function' && typeof CFG !== 'undefined' && CFG", timeout=40000)
    check(until(lambda: page.evaluate("!document.getElementById('secConnections').hidden"), 8), "Connections shows")

    # ---------------------------------------------------------------- no sign-in app: nothing changes
    page.evaluate("connAddKind('mail')")
    check(until(lambda: page.evaluate("!!document.getElementById('cn-addr')")), "the Email form opens")
    check(page.evaluate("document.querySelectorAll('.cnsignbtn').length") == 0, "no client ID: no Sign In buttons")
    check(page.evaluate("!!document.getElementById('cn-host') && !!document.getElementById('cn-pass')"), "the app-password form is still there")
    check(page.evaluate("!!document.querySelector('#cnSignin .cnsignapps')"), "Sign-In Apps… is offered to set one up")

    # ---------------------------------------------------------------- Sign-In Apps
    page.click("#cnSignin .cnsignapps")
    check(until(lambda: page.is_visible("#cn-mclient")), "the client ID fields open")
    check(page.get_attribute("#cnSignin .cnsignapps", "aria-expanded") == "true", "the button says it is open")
    page.fill("#cn-mclient", "not-a-guid")
    page.press("#cn-mclient", "Tab")
    check(until(lambda: page.get_attribute("#cn-mclient", "aria-invalid") == "true"), "a wrong ID is marked when he leaves the field")
    page.click("#cnSignApps .cnsignappsave")
    check(until(lambda: "Fix the field" in page.text_content("#cnSignAppsNote")) and not posts("/connect/signin/apps"), "a wrong ID is caught on the page")
    page.fill("#cn-mclient", MS_ID)
    page.select_option("#cn-mtenant", "consumers")
    page.fill("#cn-gsecret", "GOCSPX-abcdefghijklmnop")
    page.click("#cnSignApps .cnsignappsave")
    check(until(lambda: posts("/connect/signin/apps")), "the IDs are saved")
    sent = posts("/connect/signin/apps")[-1]
    check(sent == {"google_client": "", "microsoft_client": MS_ID, "microsoft_tenant": "consumers", "google_secret": "GOCSPX-abcdefghijklmnop"},
          f"with the account type and the secret ({sent})")
    check(until(lambda: page.evaluate("document.querySelectorAll('#cnSignin .cnsignbtn').length") == 1), "now Sign In With Microsoft shows")
    check(page.text_content("#cnSignin .cnsignbtn") == "Sign In With Microsoft", "only the provider that is set up")
    check("never the messages themselves" in page.text_content("#cnSignin"), "it says what Luke reads")
    check(page.evaluate("!document.getElementById('cn-gsecret') || document.getElementById('cn-gsecret').value===''"), "the secret is never put back")

    # ---------------------------------------------------------------- a sign-in, start to end
    page.click("#cnSignin .cnsignbtn")
    check(until(lambda: posts("/connect/signin")), "Sign In asks the server")
    check(posts("/connect/signin")[-1] == {"provider": "microsoft", "services": ["mail"]}, "for mail only (the kind chosen)")
    check(until(lambda: "Sign in on the Microsoft page" in (page.text_content("#cnSignSt") or "")), "says where to go now")
    check(page.evaluate("SIGNIN.busy()") and page.evaluate("document.querySelector('#cnSignin .cnsignbtn').disabled"),
          "busy while waiting (holds the page's self-reload); the button can't be pressed twice")
    page.click("#cnSignCtl .cnsignopen")
    check(page.evaluate("window.__opened")[-1][0] == AUTH, "Open It Again opens the same https page")
    check(until(lambda: page.evaluate("document.getElementById('cnPanel').hidden"), 8), "done: the panel closes")
    check(until(lambda: page.evaluate("!!document.querySelector('.cnconn[data-id=a1b2c3d4e5f6]')"), 6), "the new connection is listed")
    row = ".cnconn[data-id=a1b2c3d4e5f6]"
    check("Microsoft · robin@tern-quay.example" in page.text_content(row + " .cnkind"), "the row says whose account it is")
    check(page.text_content(row + " .cnrm") == "Disconnect", "Remove is Disconnect")
    check("never the messages themselves" in page.text_content(row), "and what Luke reads")
    check(not page.evaluate("SIGNIN.busy()"), "no longer busy")

    # ---------------------------------------------------------------- edit a signed-in connection
    page.click(row + " .cnbtns button:has-text('Edit')")
    check(until(lambda: page.evaluate("!document.getElementById('cnPanel').hidden && !!document.getElementById('cn-block')")), "Edit opens its form")
    check(page.evaluate("!document.getElementById('cn-host') && !document.getElementById('cn-pass') && !document.getElementById('cnSignin')"),
          "no server, password or sign-in fields")
    check("Signed in to Microsoft as robin@tern-quay.example" in page.text_content("#cnForm"), "it says who is signed in")
    page.fill("#cn-block", "@wren-mill.example")
    page.click("#cnSave")
    check(until(lambda: posts("/connect/save")), "Save & Test")
    sv = posts("/connect/save")[-1]
    check(sv["id"] == "a1b2c3d4e5f6" and sv["cfg"] == {"block": ["@wren-mill.example"], "max_age_days": 0} and "secret" not in sv,
          f"only the block list and age are sent ({sv})")

    # ---------------------------------------------------------------- Sign In Again, Disconnect
    ST["connections"][0]["signin"]["needs_signin"] = True
    page.evaluate("connLoad()")
    check(until(lambda: page.evaluate(f"!!document.querySelector('{row} .cnsignagain')")), "a refused sign-in offers Sign In Again")
    check("no longer accepts" in page.text_content(row + " .cnlast"), "and says why")
    page.click(row + " .cnrm")
    check(page.text_content(row + " .cnrm") == "Disconnect? Press Again" and not posts("/connect/remove"), "Disconnect asks for a second press")
    page.click(row + " .cnrm")
    check(until(lambda: posts("/connect/remove") == [{"id": "a1b2c3d4e5f6"}]), "the second press disconnects it")
    check(until(lambda: "account.live.com/consent/Manage" in (page.text_content("#toast") or page.evaluate("document.body.innerText"))),
          "the note says where to remove Microsoft's access")
    check(until(lambda: not page.evaluate(f"!!document.querySelector('{row}')")), "the row is gone")

    # ---------------------------------------------------------------- calendar, Stop, Outlook.com
    ST["signin"]["providers"]["google"]["ready"] = True
    page.evaluate("connLoad().then(()=>connAddKind('calendar'))")
    check(until(lambda: page.evaluate("document.querySelectorAll('#cnSignin .cnsignbtn').length") == 2), "both providers for a calendar")
    check("titles, times and places" in page.text_content("#cnSignin"), "it says what Luke reads from a calendar")
    page.click("#cnSignin .cnsignbtn[data-provider=google]")
    check(until(lambda: posts("/connect/signin")[-1:] == [{"provider": "google", "services": ["calendar"]}]), "Google, for the calendar")
    page.click("#cnSignCtl .cnsigncancel")
    check(until(lambda: posts("/connect/signin/cancel")), "Stop asks the server to stop")
    check(until(lambda: "Stopped" in page.text_content("#cnSignSt")) and not page.evaluate("SIGNIN.busy()"), "and says so")
    ST["connections"] = []
    page.evaluate("connAddKind('mail')")
    until(lambda: page.evaluate("!!document.getElementById('cn-addr')"))
    page.fill("#cn-addr", "robin@hotmail.com")
    page.press("#cn-addr", "Tab")
    check(until(lambda: page.evaluate("!!document.querySelector('#cnFound .cnsignbtn')")), "an Outlook.com address offers Sign In With Microsoft")
    check(page.text_content("#cnFound .cnsignbtn") == "Sign In With Microsoft Instead", "worded as the way instead of a password")
    check(not [p for p, _ in POSTS if p.startswith("REAL-ACTION")], "nothing reached a session or the phone")
    check(not errors, f"no page errors ({errors[:3]})")
    br.close()

print(f"\n{ok} passed, {len(fails)} failed")
sys.exit(1 if fails else 0)
