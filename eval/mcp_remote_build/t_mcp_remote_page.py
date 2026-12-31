"""Connect a Service (1.3.1) on the PC page, in a real browser: the list of hosted MCP servers with a Connect button
each and Other with a pasted address, a sign-in followed through its steps (Open the Sign-In Page, Cancel, done,
failed), a hosted connection's Disconnect and Sign In Again, and editing one (its address is never editable).
The page is this checkout's built index.html (LUKE_PAGE_FILE, else interface/ui/index.html) on a port nobody listens
on: /connect/* is scripted here, everything else gets eval/demo/make_demo.py's stand-in answers; nothing reaches a
running Luke, and window.open is recorded, not run.

    python t_mcp_remote_page.py        (the system Python, which has Playwright)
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
BASE = "http://127.0.0.1:18799"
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
POSTS = []
SERVICES = [
    {"id": "notion", "name": "Notion", "url": "https://mcp.notion.com/mcp", "reads": "Your pages and databases", "about": "notion pages", "conn": ""},
    {"id": "linear", "name": "Linear", "url": "https://mcp.linear.app/mcp/readonly", "reads": "Issues, projects and cycles (its read-only address)",
     "about": "linear issues", "conn": ""},
    {"id": "sentry", "name": "Sentry", "url": "https://mcp.sentry.dev/mcp", "reads": "Errors, issues and releases", "about": "sentry", "conn": ""},
]
AUTH_URL = "https://mcp.notion.com/authorize?response_type=code&client_id=c1&state=abc&code_challenge_method=S256"
NOTION_CONN = {"id": "a1b2c3d4e5f6", "kind": "mcp", "name": "Notion", "cfg": {"command": "", "url": "https://mcp.notion.com/mcp", "about": "notion pages", "allow": []},
               "secret_set": True, "last": {"ok": True, "msg": "Connected. 3 tools, 1 marked read-only.", "t": time.time()}, "on": True,
               "in_today": True, "in_brief": True, "policy": "allowed", "remote": True, "auth": True, "signed_in": True,
               "tools": [{"name": "search", "description": "Search pages", "read_only": True, "offered": True}]}
ST = {"conns": [], "jobs": {}, "seq": 0}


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
    have = {c["cfg"]["url"]: c["id"] for c in ST["conns"]}
    return {"mode": "auto", "local_tools": False, "provider": "claude_code", "leaves_pc": True, "uses": "tools",
            "kinds": ["mail", "calendar", "notes", "mcp"], "builtins": [], "connections": ST["conns"],
            "services": [{**s, "conn": have.get(s["url"], "")} for s in SERVICES]}


def connect_route(rt):
    req = rt.request
    path = urlparse(req.url).path
    if req.method == "GET":
        body = {"ok": True, "items": [], "done": 0, "total": 0} if path == "/connect/checklist" else conn_state()
        return rt.fulfill(status=200, content_type="application/json", body=json.dumps(body))
    d = json.loads(req.post_data or "{}")
    POSTS.append((path, d))
    out = {"ok": True}
    if path == "/connect/remote/start":
        ST["seq"] += 1
        jid = f"job{ST['seq']}"
        script = ST.get("next") or []
        ST["jobs"][jid] = list(script)
        out = {"ok": True, "job": jid}
    elif path == "/connect/remote/job":
        steps = ST["jobs"].get(d.get("job")) or []
        step = steps.pop(0) if len(steps) > 1 else (steps[0] if steps else {"state": "failed", "error": "gone"})
        if step.get("state") == "done" and step.get("conn"):
            ST["conns"] = [c for c in ST["conns"] if c["id"] != step["conn"]["id"]] + [step["conn"]]
        out = {"ok": True, "job": d.get("job"), "error": "", "auth_url": "", "conn": None, "test": "", **step}
    elif path == "/connect/remote/cancel":
        ST["jobs"][d.get("job")] = [{"state": "cancelled", "error": "Stopped."}]
    elif path == "/connect/remote/disconnect":
        for c in ST["conns"]:
            if c["id"] == d.get("id"):
                c["signed_in"] = False
        out = {"ok": True, "revoked": True}
    elif path == "/connect/save":
        out = {"ok": True, "conn": NOTION_CONN, "test": "Connected."}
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
    if path.startswith("/update/") or path.startswith("/setup/fix"):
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
        if path in ("/session_send", "/session_start", "/term/send", "/term/answer", "/term/open", "/phonelink/lines", "/brain/act", "/brain/turn"):
            POSTS.append(("REAL-ACTION " + path, body))
        a = make_demo.answer(path, parse_qs(u.query), body if isinstance(body, dict) else {})
        if a is None:
            a = {}
    rt.fulfill(status=200, content_type="application/json", body=json.dumps(a))


def posts(p):
    return [d for (x, d) in POSTS if x == p]


def svc(page, sid, sel):
    return page.locator(f'.cnsvc[data-svc="{sid}"] {sel}')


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
    page.wait_for_function("() => typeof connLoad === 'function' && typeof svcRender === 'function' && typeof CFG !== 'undefined' && CFG", timeout=40000)
    check(until(lambda: page.evaluate("!document.getElementById('secConnections').hidden"), 8), "Connections shows")
    page.evaluate("openDrawer(true)")

    # ---------------------------------------------------------------- the list
    check(until(lambda: page.evaluate("document.querySelectorAll('#cnSvc .cnsvc').length") == 4), "one row per service, and Other")
    order = page.evaluate("[...document.querySelectorAll('#secConnections > *')].map(e=>e.id||e.className)")
    check(order.index("cnList") < order.index("cnSvc") < order.index("cnadd"), f"between your connections and Add a Connection ({order})")
    check(page.text_content("#cnSvcLbl") == "Connect a service", "headed Connect a service (sentence case)")
    rows = page.evaluate("[...document.querySelectorAll('#cnSvc .cnsvc')].map(r=>[r.dataset.svc, (r.querySelector('.cnname')||{}).textContent, (r.querySelector('.cnkind')||{}).textContent||'', (r.querySelector('.cnsvcgo')||{}).textContent||''])")
    check([r[0] for r in rows] == ["notion", "linear", "sentry", "other"] and rows[0][1] == "Notion" and rows[0][2] == "Your pages and databases"
          and all(r[3] == "Connect" for r in rows), f"name, what it reads and Connect ({rows})")
    check(page.get_attribute('.cnsvc[data-svc="notion"] .cnsvcgo', "aria-label") == "Connect Notion", "each Connect button names its service")
    # 1.3.1 RC validation: the setup help suite's rule (every Settings row and list heading has a one-line note) failed
    # here, because each row's footnote was its status line and stayed empty at rest.
    feet = page.evaluate("[...document.querySelectorAll('#cnSvc > .set')].map(r=>[r.dataset.svc, [...r.querySelectorAll(':scope > small.foot')].map(x=>x.textContent.trim()).filter(Boolean)])")
    check(all(f and all(len(x) <= 90 for x in f) for _, f in feet), f"every service row has a one-line note at rest, at most 90 characters ({feet})")
    lab_note = page.evaluate("(()=>{ const n=document.getElementById('cnSvcLbl').nextElementSibling; return n && n.matches('small.foot') ? n.textContent.trim() : ''; })()")
    check(lab_note and len(lab_note) <= 90, f"…and so has the Connect a service heading ({lab_note!r})")

    # ---------------------------------------------------------------- a sign-in, step by step
    ST["next"] = [{"state": "starting"}, {"state": "waiting", "auth_url": AUTH_URL}, {"state": "waiting", "auth_url": AUTH_URL},
                  {"state": "waiting", "auth_url": AUTH_URL}, {"state": "finishing"},
                  {"state": "done", "conn": NOTION_CONN, "test": "Connected. 3 tools, 1 marked read-only."}]
    svc(page, "notion", ".cnsvcgo").click()
    check(until(lambda: posts("/connect/remote/start")) and posts("/connect/remote/start")[0] ==
          {"url": "https://mcp.notion.com/mcp", "name": "Notion", "about": "notion pages"}, f"Connect starts it with the address ({posts('/connect/remote/start')})")
    check(until(lambda: "Sign in on the page that opened" in (svc(page, "notion", ".cnsvcst").text_content() or "")), "it says where to sign in")
    check(page.evaluate("document.querySelector('.cnsvc[data-svc=\"notion\"] .cnsvcgo').disabled"), "Connect waits while the sign-in runs")
    check(svc(page, "notion", ".cnsvccancel").count() == 1, "with a Cancel button")
    svc(page, "notion", ".cnsvcopen").click()
    check(page.evaluate("window.__opened")[-1] == [AUTH_URL, "_blank", "noopener"], "Open the Sign-In Page opens it in a new tab, noopener")
    check(until(lambda: "Notion: Connected. 3 tools" in (page.text_content("#toast") or ""), 10), "done: a toast says so")
    check(until(lambda: page.evaluate("!!document.querySelector('.cnsvc[data-svc=\"notion\"] .cnsvcdone')")), "the row now says Connected")
    check(svc(page, "notion", ".cnsvcgo").count() == 0, "and has no Connect button")
    check(until(lambda: "Your connections" in (svc(page, "notion", ".cnsvcst").text_content() or "")),
          f"…and its note says where it went ({svc(page, 'notion', '.cnsvcst').text_content()!r})")
    row = page.locator('.cnconn[data-id="a1b2c3d4e5f6"]')
    check(until(lambda: row.count() == 1), "Notion is in Your connections")
    check(row.locator(".cnkind").text_content() == "Hosted service · mcp.notion.com", "marked a hosted service, with its host")
    check(row.locator(".cndisc").count() == 1 and row.locator(".cnsignin").count() == 0, "with Disconnect")
    check(not posts("/connect/save"), "nothing was saved by the page itself")

    # ---------------------------------------------------------------- Disconnect, then Sign In Again
    row.locator(".cndisc").click()
    check(row.locator(".cndisc").text_content() == "Disconnect? Press Again" and not posts("/connect/remote/disconnect"), "Disconnect asks for a second press")
    row.locator(".cndisc").click()
    check(until(lambda: posts("/connect/remote/disconnect") == [{"id": "a1b2c3d4e5f6"}]), "the second press signs it out")
    check(until(lambda: "Signed out of Notion" in (page.text_content("#toast") or "")), "a toast says so")
    check(until(lambda: page.locator('.cnconn[data-id="a1b2c3d4e5f6"] .cnsignin').count() == 1), "Sign In Again appears")
    row = page.locator('.cnconn[data-id="a1b2c3d4e5f6"]')
    check("Signed out" in row.locator(".cnlast").text_content(), "the row says it is signed out")
    ST["next"] = [{"state": "waiting", "auth_url": AUTH_URL}]
    row.locator(".cnsignin").click()
    check(until(lambda: posts("/connect/remote/start")[-1] == {"id": "a1b2c3d4e5f6"}), "Sign In Again starts a sign-in for that connection")
    check(until(lambda: row.locator(".cnsvccancel").count() == 1), "its row shows the sign-in's line and Cancel")
    row.locator(".cnsvccancel").click()
    check(until(lambda: posts("/connect/remote/cancel")), "Cancel stops it")
    check(until(lambda: "Stopped" in (page.locator("#cnSvcSt-c\\:a1b2c3d4e5f6").text_content() or "")), "and says Stopped")

    # ---------------------------------------------------------------- Other
    n = len(posts("/connect/remote/start"))
    svc(page, "other", ".cnsvcgo").click()
    check("Paste the server" in svc(page, "other", ".cnsvcst").text_content() and len(posts("/connect/remote/start")) == n, "Other with no address: said, nothing sent")
    page.fill("#cnSvcUrl", "http://mcp.heron-yard.example/mcp")
    page.press("#cnSvcUrl", "Enter")
    check("https://" in svc(page, "other", ".cnsvcst").text_content() and page.get_attribute("#cnSvcUrl", "aria-invalid") == "true"
          and len(posts("/connect/remote/start")) == n, "an http address is refused on the page and never sent")
    ST["next"] = [{"state": "starting"}, {"state": "failed", "error": "This service needs an app registered with it first, which Luke can't do yet."}]
    page.fill("#cnSvcUrl", "https://mcp.wren-mill.example/mcp")
    svc(page, "other", ".cnsvcgo").click()
    check(until(lambda: posts("/connect/remote/start")[-1] == {"url": "https://mcp.wren-mill.example/mcp", "name": "", "about": ""}),
          "a pasted https address is sent")
    check(until(lambda: "app registered" in (svc(page, "other", ".cnsvcst").text_content() or "")), "a failure is said under it")
    check(page.evaluate("document.querySelector('.cnsvc[data-svc=\"other\"] .cnsvcst').classList.contains('bad')"), "in red, and in words")
    check(not page.evaluate("document.querySelector('.cnsvc[data-svc=\"other\"] .cnsvcgo').disabled"), "Connect can be pressed again")
    page.evaluate("connLoad()")
    check(until(lambda: "app registered" in (svc(page, "other", ".cnsvcst").text_content() or "")) and page.input_value("#cnSvcUrl").endswith("wren-mill.example/mcp"),
          "a refresh of the list keeps the address and the line")

    # ---------------------------------------------------------------- editing a hosted connection
    page.evaluate("connEdit(CONN.st.connections.find(c=>c.id==='a1b2c3d4e5f6'))")
    check(until(lambda: page.evaluate("!document.getElementById('cnPanel').hidden")), "Edit opens the panel")
    check(page.locator("#cn-cmd").count() == 0 and "mcp.notion.com" in (page.text_content(".cnsvcaddr code") or ""), "the address is shown, not editable")
    page.fill("#cn-about", "notion pages and plans")
    page.click("#cnSave")
    check(until(lambda: posts("/connect/save")), "Save & Test sends it")
    sv = posts("/connect/save")[-1]
    check(sv == {"kind": "mcp", "name": "Notion", "cfg": {"about": "notion pages and plans"}, "id": "a1b2c3d4e5f6"},
          f"only the name and what it's for; no command, address or secret ({sv})")

    check(not [p for p in POSTS if p[0].startswith("REAL-ACTION")], f"nothing was sent, opened or pressed ({[p for p in POSTS if p[0].startswith('REAL-ACTION')]})")
    check(not errors, f"no page errors ({errors})")
    br.close()

print(f"{ok} passed, {len(fails)} failed")
sys.exit(1 if fails else 0)
