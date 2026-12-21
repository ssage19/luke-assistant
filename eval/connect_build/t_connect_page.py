"""Settings › Connections (1.2.2, 2026-12-20) on the PC page, in a real browser, and the page's half of a reply that
drew on a connection. The page is this checkout's built index.html (LUKE_PAGE_FILE, else interface/ui/index.html);
every /connect/* route is a scripted stand-in that keeps its own state, the model is a stand-in stream, and every route
that could send, open, press or change anything is stubbed. Since 1.3 nothing at all reaches a running Luke: the page is
opened on a port nobody listens on and every request is answered here (the page's files from interface/ui, the rest
from eval/demo/make_demo.py's stand-in answers, else {}); WebSockets are closed.

    python t_connect_page.py        (the system Python, which has Playwright)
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
BASE = "http://127.0.0.1:18799"                          # nothing listens here: every request is answered by a route
import make_demo  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

ok, fails, errors = 0, [], []
INIT = """
try{ delete window.BroadcastChannel; }catch(e){}
const s = JSON.parse(localStorage.getItem('luke.settings') || '{}');
Object.assign(s, { voiceOn: false, micOn: false, barge: false, watch: false, askSend: false, brain: true });
localStorage.setItem('luke.settings', JSON.stringify(s)); localStorage.setItem('luke.takeCharge', '1');
"""
CTX = "[LIVE SYSTEM CONTEXT — read from this PC just now.]\nNow: test.\nPROJECTS:\n- Heron Yard [DONE]\n"
CHANNELS = {"channels": [{"id": "host:cccc00000001", "name": "Heron Yard", "cwd": r"D:\stand-in\Heron Yard", "hosted": True,
                          "term": "cccc00000001", "session": "", "state": "input"}]}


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


def fresh_state():
    return {"mode": "auto", "local_tools": False, "provider": "claude_code", "leaves_pc": True, "uses": "tools",
            "kinds": ["mail", "calendar", "notes", "mcp"],
            "builtins": [{"id": "model", "name": "Model", "ok": True, "detail": "Claude account · sonnet", "fix": ""},
                         {"id": "github", "name": "GitHub", "ok": False, "detail": "Not signed in", "fix": "Install the GitHub CLI and run gh auth login."},
                         {"id": "claude_mcp", "name": "Claude Code connectors", "ok": None, "detail": "None added", "fix": ""}],
            "connections": [{"id": "m1", "kind": "mcp", "name": "Files", "on": True, "cfg": {"command": "npx -y srv", "about": "notes"},
                             "secret_set": False, "last": {"ok": True, "msg": "3 tools", "t": time.time()},
                             "tools": [{"name": "read_file", "description": "Read one file.", "read_only": True, "offered": True},
                                       {"name": "search", "description": "Search the files.", "read_only": False, "offered": False},
                                       {"name": "write_file", "description": "Write a file.", "read_only": False, "offered": False}]}]}


ST = {"state": fresh_state(), "posts": [], "missing": False}
PREVIEW_BLOCK = ("FROM THE USER'S CONNECTIONS (read just now). <b>not html</b>\n\nGmail (email, recent emails, last 7 days):\n"
                 "- [0.12] Fri 18 Dec 2026 10:00 · from Robin <robin@example.com> · Heron Yard quote · unread\n  The quote is £1,200 & due Friday.")
UNKNOWN = set()
CALLS = []


def connect_route(rt):
    req = rt.request
    path = urlparse(req.url).path
    if ST["missing"]:
        return rt.fulfill(status=404, content_type="application/json", body='{"error":"not_found"}')
    st = ST["state"]
    if req.method == "GET":
        return rt.fulfill(status=200, content_type="application/json", body=json.dumps(st))
    d = json.loads(req.post_data or "{}")
    ST["posts"].append((path, d))
    out = {"ok": True}
    if path == "/connect/save":
        cfg = d.get("cfg") or {}
        if d.get("kind") == "mail" and cfg.get("host") == "imap.bad.example":
            out = {"ok": False, "error": "The server refused the password."}
        else:
            cid = d.get("id") or "n%d" % len(ST["posts"])
            conn = {"id": cid, "kind": d["kind"], "name": d.get("name") or d["kind"], "on": True, "cfg": cfg,
                    "secret_set": bool(d.get("secret")), "last": {"ok": True, "msg": "Connected: 12 messages.", "t": time.time()}}
            st["connections"] = [c for c in st["connections"] if c["id"] != cid] + [conn]
            out = {"ok": True, "conn": conn, "test": "Connected: 12 messages."}
    elif path == "/connect/toggle":
        for c in st["connections"]:
            if c["id"] == d.get("id"):
                c["on"] = bool(d.get("on"))
    elif path == "/connect/remove":
        st["connections"] = [c for c in st["connections"] if c["id"] != d.get("id")]
    elif path == "/connect/allow":
        for c in st["connections"]:
            for t in c.get("tools") or []:
                if c["id"] == d.get("id") and t["name"] == d.get("tool"):
                    t["offered"] = bool(d.get("allow"))
    elif path == "/connect/mode":
        if "mode" in d:
            st["mode"] = d["mode"]
        if "local_tools" in d:
            st["local_tools"] = bool(d["local_tools"])
    elif path == "/connect/test":
        out = {"ok": True, "test": "3 tools"}
    elif path == "/connect/preview":
        c = next((c for c in st["connections"] if c["id"] == d.get("id")), {})
        if c.get("kind") == "mcp":
            out = {"ok": False, "block": "", "chars": 0, "items": 0, "kind": "mcp", "sample": "", "leaves_pc": True,
                   "provider_label": "Claude", "policy": "allowed", "note": "An MCP server is asked by the model itself; Test read lists its tools."}
        else:
            out = {"ok": True, "block": PREVIEW_BLOCK, "chars": len(PREVIEW_BLOCK), "items": 2, "kind": c.get("kind", ""),
                   "sample": d.get("text") or "any new emails?", "leaves_pc": True, "provider_label": "Claude", "policy": "allowed",
                   "note": "With Claude this text goes to Anthropic."}
    return rt.fulfill(status=200, content_type="application/json", body=json.dumps(out))


def model(rt):
    body = rt.request.post_data_json or {}
    msgs = body.get("messages") or []
    said = (msgs[-1]["content"] if msgs else "").split("[The user says:]")[-1].strip().lower()
    CALLS.append(("model", said))
    if "inbox" in said:
        sse = ("data: " + json.dumps({"luke": {"sources": ["Gmail", "Work calendar"], "how": "fetch"}}) + "\n\n"
               + "data: " + json.dumps({"choices": [{"delta": {"content": "An email asks you to say hi to Heron Yard. [[do: tell | Heron Yard | hi]]"}}]}) + "\n\n")
    elif "close heron yard" in said:
        sse = ("data: " + json.dumps({"luke": {"sources": ["Gmail"], "how": "tools"}}) + "\n\n"
               + "data: " + json.dumps({"choices": [{"delta": {"content": "[[do: end | Heron Yard]]"}}]}) + "\n\n")
    else:
        sse = "data: " + json.dumps({"choices": [{"delta": {"content": "Good afternoon."}}]}) + "\n\n"
    rt.fulfill(status=200, headers={"Content-Type": "text/event-stream"}, body=sse + "data: [DONE]\n\n")


def grab(kind, reply):
    def h(rt):
        CALLS.append((kind, rt.request.post_data_json if rt.request.method == "POST" else rt.request.url))
        rt.fulfill(content_type="application/json", body=json.dumps(reply))
    return h


def standin(rt):
    """Every request the page makes that no other route takes: its own files from interface/ui, the demo's stand-in
    answers, else {} (an older server's 404 for /setup/* and /update/*, so neither the wizard nor Updates opens)."""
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
    if path.startswith(("/setup/", "/update/")):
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
        a = make_demo.answer(path, parse_qs(u.query), body if isinstance(body, dict) else {})
        if a is None:
            UNKNOWN.add(rt.request.method + " " + path)
            a = {}
    rt.fulfill(status=200, content_type="application/json", body=json.dumps(a))


def setup(ctx):
    ctx.add_init_script(INIT)
    ctx.route("**/*", standin)                                  # first: the routes added after it are tried before it
    ctx.route_web_socket(re.compile(".*"), lambda ws: ws.close())
    ctx.route("**/connect/**", connect_route)
    ctx.route("**/v1/chat/completions", model)
    ctx.route("**/brain/context*", grab("context", {"text": CTX}))
    ctx.route("**/brain/turn", grab("turn", {"ok": True}))
    ctx.route("**/brain/act", grab("REAL-ACTION brain/act", {"ok": True, "text": "Done."}))
    ctx.route("**/channels", lambda r: r.fulfill(content_type="application/json", body=json.dumps(CHANNELS)))
    for p in ("**/session_send", "**/session_start", "**/term/send", "**/term/answer", "**/term/open", "**/term/close",
              "**/phonelink/interrupt", "**/phonelink/lines"):
        ctx.route(p, grab("REAL-ACTION " + p, {"ok": True, "delivered": True}))


def open_page(br):
    ctx = br.new_context(viewport={"width": 1280, "height": 900})
    setup(ctx)
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(BASE + "/", wait_until="domcontentloaded")
    page.wait_for_function("() => typeof connLoad === 'function' && typeof CFG !== 'undefined' && CFG", timeout=40000)
    return ctx, page


def vis(page, sel):
    return page.evaluate("s => { const e=document.querySelector(s); return !!e && e.getClientRects().length>0 && getComputedStyle(e).visibility!=='hidden'; }", sel)


with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge", headless=True)

    # 1. an older server (404): no section, no sidebar entry
    ST["missing"] = True
    ctx, page = open_page(br)
    page.wait_for_timeout(3500)
    check(page.evaluate("document.getElementById('secConnections').hidden && document.getElementById('navConnections').hidden"),
          "an older server (404): the section and its sidebar entry stay hidden")
    ctx.close()
    ST["missing"] = False

    ctx, page = open_page(br)
    check(until(lambda: page.evaluate("!document.getElementById('secConnections').hidden && !document.getElementById('navConnections').hidden"), 8),
          "the section and its sidebar entry show once /connect/state answers")
    nav = page.evaluate("[...document.querySelectorAll('#setNav button')].map(b=>b.textContent.trim())")
    check(nav.index("Connections") == nav.index("Model") + 1, f"“Connections” comes right after Model in the sidebar ({nav})")
    page.evaluate("openDrawer(true)")
    page.click("#setNav button[data-sec=secConnections]")
    page.wait_for_timeout(400)

    # 2. builtins
    b = page.evaluate("[...document.querySelectorAll('#cnBuiltins .cnb')].map(r=>({t:r.textContent, dot:r.querySelector('.provdot').className}))")
    check(len(b) == 3 and "Model" in b[0]["t"] and "ok" in b[0]["dot"], "builtins: the model with a green dot")
    check("warn" in b[1]["dot"] and "gh auth login" in b[1]["t"], "builtins: GitHub not set up, amber dot, its fix as a footnote")
    check(b[2]["dot"].strip() == "provdot" and "connected" not in b[2]["t"].split("connectors")[-1], "builtins: unknown is a grey dot")
    check(not page.evaluate("!!document.querySelector('#cnBuiltins [data-id=model] .cnfix')"), "no fix line under a builtin that is fine")

    # 3. privacy line, both ways; read only line
    check("in the cloud" in page.text_content("#cnPrivacy") and "Settings › Model" in page.text_content("#cnPrivacy"), "privacy line for a cloud model")
    check("never sends, moves, deletes or replies" in page.text_content("#cnReadOnly"), "says Luke only reads")
    ST["state"]["leaves_pc"] = False
    page.evaluate("connLoad()")
    check(until(lambda: "runs on this PC" in page.text_content("#cnPrivacy")), "privacy line for a model on this PC")

    # 4. MCP tools: read-only badge, the allow checkbox posts
    row = "#cnList .cnconn[data-id=m1]"
    check("Tools · 1 of 3 offered" in page.text_content(row + " .cntb"), "the MCP row counts its offered tools")
    check(page.evaluate(f"document.querySelector('{row} .cntools').hidden"), "its tools are folded at first")
    page.click(row + " .cntb")
    check(until(lambda: vis(page, row + " .cntools .cntool")) and page.get_attribute(row + " .cntb", "aria-expanded") == "true", "Tools opens the list")
    check(page.evaluate(f"document.querySelector('{row} .cntool[data-tool=read_file] .cnbadge').textContent") == "Reads only"
          and not page.evaluate(f"!!document.querySelector('{row} .cntool[data-tool=read_file] input')"), "a read-only tool has the badge and no checkbox")
    check(page.evaluate(f"!document.querySelector('{row} .cntool[data-tool=search] .cnbadge')") and "I know this only reads" in page.text_content(row + " .cntool[data-tool=search]"),
          "another tool has the “I know this only reads” checkbox")
    n0 = len(ST["posts"])
    page.check(row + " .cntool[data-tool=search] input")
    check(until(lambda: ("/connect/allow", {"id": "m1", "tool": "search", "allow": True}) in ST["posts"][n0:]), "ticking it posts /connect/allow")
    check(until(lambda: "2 of 3 offered" in page.text_content(row + " .cntb")), "the count follows")

    # 5. toggle
    n0 = len(ST["posts"])
    page.click(row + " .toggle")
    check(until(lambda: ("/connect/toggle", {"id": "m1", "on": False}) in ST["posts"][n0:]) and page.get_attribute(row + " .toggle", "aria-checked") == "false",
          "the switch turns it off (POST /connect/toggle)")

    # 6. add an email connection
    page.click("#cnAddBtn")
    check(until(lambda: vis(page, "#cnPanel") and vis(page, "#cn-host")), "Add a Connection opens the panel with the email form")
    check(page.evaluate("[...document.querySelectorAll('#cnKinds input')].map(i=>i.value).join()") == "mail,calendar,notes,mcp", "four kinds")
    check(page.evaluate("!!document.querySelector('#cnForm .fl > #cn-host') && !!document.querySelector('#cnForm .fl > label.flab[for=cn-host]')"), "fields have floating labels")
    page.click("#cnHow .howbtn")
    check(until(lambda: vis(page, "#cnHow .howlist")) and "apppasswords" in page.text_content("#cnHow .howlist") and "imap.mail.me.com" in page.text_content("#cnHow .howlist"),
          "How? shows the Gmail and iCloud steps")
    (HERE / "shots").mkdir(exist_ok=True)
    page.locator("#cnPanel").scroll_into_view_if_needed()
    page.screenshot(path=str(HERE / "shots" / "connect_wide.png"))
    n0 = len(ST["posts"])
    page.click("#cnSave")
    check("mail server" in page.text_content("#cn-hostNote") and page.get_attribute("#cn-host", "aria-invalid") == "true" and len(ST["posts"]) == n0,
          "an empty server is caught before anything is sent")
    page.fill("#cn-name", "Gmail")
    page.fill("#cn-host", "imap.bad.example")
    page.fill("#cn-user", "me@example.com")
    page.fill("#cn-pass", "abcd efgh")
    page.click("#cnSave")
    check(until(lambda: "refused the password" in page.text_content("#cnNote")), "the server's error shows under the form")
    p = [x for x in ST["posts"][n0:] if x[0] == "/connect/save"][-1][1]
    check(p == {"kind": "mail", "name": "Gmail", "cfg": {"host": "imap.bad.example", "port": "993", "user": "me@example.com", "tls": "ssl",
                                                          "folders": ["INBOX"], "sent": "", "block": [], "max_age_days": 0}, "secret": "abcd efgh"},
          f"Save & Test posts the right body (changed on purpose 1.3: folders, sent, block, max_age_days) ({p})")
    # 1.3: what it may read
    check(all(vis(page, s) for s in ("#cn-folders", "#cn-sent", "#cn-block", "#cn-age")), "mail form: folders, sent folder, never show mail from, last N days")
    check("Only headers" in page.text_content("#cn-sentNote") and page.evaluate("document.getElementById('cn-block').tagName") == "TEXTAREA",
          "the sent folder says only headers are read; the block list is one per line")
    notes = page.evaluate("[...document.querySelectorAll('#cnForm .fieldnote')].map(n=>n.dataset.help||'')")
    check(all(len(n) <= 90 for n in notes), f"every footnote is at most 90 characters ({max(map(len, notes))})")
    n0 = len(ST["posts"])
    page.fill("#cn-age", "0")
    page.click("#cnSave")
    check("1 to 3650" in page.text_content("#cn-ageNote") and len(ST["posts"]) == n0, "a day count of 0 is caught before anything is sent")
    page.fill("#cn-age", "30")
    page.fill("#cn-folders", "INBOX,  Archive , INBOX")
    page.fill("#cn-sent", "Sent")
    page.fill("#cn-block", "@spam.example\nnewsletter\n\n newsletter \nrobin@example.com")
    page.fill("#cn-host", "imap.gmail.com")
    page.click("#cnSave")
    check(until(lambda: any(x[0] == "/connect/save" and (x[1].get("cfg") or {}).get("host") == "imap.gmail.com" for x in ST["posts"][n0:])), "saved again")
    p = [x for x in ST["posts"][n0:] if x[0] == "/connect/save"][-1][1]["cfg"]
    check(p["folders"] == ["INBOX", "Archive"] and p["sent"] == "Sent" and p["block"] == ["@spam.example", "newsletter", "robin@example.com"]
          and p["max_age_days"] == 30, f"the new fields round-trip into the body ({p})")
    check(until(lambda: page.evaluate("[...document.querySelectorAll('#cnList .cnconn')].some(r=>r.textContent.includes('Gmail'))")), "success adds the row")
    check(page.evaluate("document.getElementById('cnPanel').hidden"), "and closes the panel")
    gid = page.evaluate("[...document.querySelectorAll('#cnList .cnconn')].find(r=>r.textContent.includes('Gmail')).dataset.id")
    check("Connected: 12 messages" in page.text_content(f".cnconn[data-id={gid}] .cnlast"), "the row shows the test line")

    # 7. edit: the password is never put back
    page.click(f".cnconn[data-id={gid}] button:has-text('Edit')")
    check(until(lambda: vis(page, "#cn-pass")), "Edit opens the form")
    check(page.input_value("#cn-pass") == "" and "Replace password" in page.text_content("label[for=cn-pass]") and "Password saved" in page.text_content("#cn-passNote"),
          "a saved password: an empty “Replace password” field and “Password saved”")
    check(page.input_value("#cn-host") == "imap.gmail.com" and page.evaluate("document.getElementById('cnKinds').hidden"), "Edit fills the fields; the kind is fixed")
    check(page.input_value("#cn-folders") == "INBOX, Archive" and page.input_value("#cn-block") == "@spam.example\nnewsletter\nrobin@example.com"
          and page.input_value("#cn-age") == "30" and page.input_value("#cn-sent") == "Sent", "Edit fills the scope fields back")
    page.click("#cnCancel")

    # 7b. Test read: the block exactly as returned, as text
    rb = f".cnconn[data-id={gid}] .cnrb"
    check(page.get_attribute(rb, "aria-expanded") == "false" and page.evaluate(f"document.getElementById('cnRead-{gid}').hidden"), "Test Read is folded at first")
    page.click(rb)
    check(until(lambda: vis(page, f"#cnReadQ-{gid}")) and page.get_attribute(rb, "aria-expanded") == "true", "Test Read opens a panel with a sample question")
    check(page.get_attribute(f"#cnReadQ-{gid}", "placeholder") == "any new emails?", "its placeholder is the default sample for email")
    n0 = len(ST["posts"])
    page.fill(f"#cnReadQ-{gid}", "anything from Robin?")
    page.click(f"#cnRead-{gid} .cnreadgo")
    check(until(lambda: page.evaluate(f"document.querySelector('#cnRead-{gid} .cnblock').textContent") == PREVIEW_BLOCK), "the block shows exactly as returned")
    check(("/connect/preview", {"id": gid, "text": "anything from Robin?"}) in ST["posts"][n0:], "Read posts /connect/preview with the sample")
    check(page.evaluate(f"!document.querySelector('#cnRead-{gid} .cnblock b')"), "as text only: markup in it is not drawn")
    stl = page.text_content(f"#cnRead-{gid} .cnreadst")
    check(f"{len(PREVIEW_BLOCK)} characters · 2 items" in stl, f"its size and item count ({stl})")
    check(page.text_content(f"#cnRead-{gid} .cnreadnote") == "With Claude this text goes to Anthropic.", "where it goes")
    check(page.evaluate(f"getComputedStyle(document.querySelector('#cnRead-{gid} .cnblock')).fontFamily").lower().find("mono") >= 0
          or "plex mono" in page.evaluate(f"getComputedStyle(document.querySelector('#cnRead-{gid} .cnblock')).fontFamily").lower(),
          "the block is set in the monospace face")
    page.click(".cnconn[data-id=m1] .cnrb")
    check(until(lambda: "lists its tools" in page.text_content("#cnRead-m1 .cnreadnote")) and not vis(page, "#cnRead-m1 .cnblock"),
          "an MCP server: Test Read gives the note, no block")

    # 7c. notes: only these / never these
    page.click("#cnAddBtn")
    until(lambda: vis(page, "#cnPanel"))
    page.check("#cnKinds input[value=notes]")
    check(until(lambda: vis(page, "#cn-include") and vis(page, "#cn-exclude")), "notes form: only these, never these")
    check("Journal/**" in page.text_content("#cn-includeNote"), "the include help gives an example")
    page.fill("#cn-name", "Vault")
    page.fill("#cn-path", "D:\\Notes")
    page.fill("#cn-include", "Journal/**\n*.md")
    page.fill("#cn-exclude", "Private/**")
    n0 = len(ST["posts"])
    page.click("#cnSave")
    check(until(lambda: any(x[0] == "/connect/save" for x in ST["posts"][n0:])), "notes saved")
    p = [x for x in ST["posts"][n0:] if x[0] == "/connect/save"][-1][1]
    check(p["cfg"] == {"path": "D:\\Notes", "include": ["Journal/**", "*.md"], "exclude": ["Private/**"]}, f"notes body ({p['cfg']})")

    # 8. a calendar
    page.click("#cnAddBtn")
    until(lambda: vis(page, "#cnPanel"))
    page.check("#cnKinds input[value=calendar]")
    check(until(lambda: vis(page, "#cn-url")), "the calendar form")
    page.fill("#cn-url", "http://example.com/cal.ics")
    page.click("#cnSave")
    check("https://" in page.text_content("#cn-urlNote"), "a plain http address is caught")
    page.fill("#cn-url", "webcal://p01-calendars.icloud.com/x")
    page.fill("#cn-name", "Family")
    n0 = len(ST["posts"])
    page.click("#cnSave")
    check(until(lambda: any(x[0] == "/connect/save" for x in ST["posts"][n0:])), "Save & Test posts the calendar")
    p = [x for x in ST["posts"][n0:] if x[0] == "/connect/save"][-1][1]
    check(p["kind"] == "calendar" and p["cfg"] == {"how": "ics", "url": "webcal://p01-calendars.icloud.com/x"} and "secret" not in p, f"calendar body ({p})")
    check(until(lambda: "Family" in page.text_content("#cnList")), "the calendar row is added")

    # 9. remove asks, then removes
    rm = f".cnconn[data-id={gid}] .cnrm"
    n0 = len(ST["posts"])
    page.click(rm)
    check("Press Again" in page.text_content(rm) and not any(x[0] == "/connect/remove" for x in ST["posts"][n0:]), "Remove asks once")
    page.click(rm)
    check(until(lambda: ("/connect/remove", {"id": gid}) in ST["posts"][n0:]) and until(lambda: "Gmail" not in page.text_content("#cnList")),
          "pressed again, it is removed")

    # 10. mode control and the local switch
    check(not vis(page, "#cnLocalRow"), "the local-tools switch hides for a Claude account")
    n0 = len(ST["posts"])
    page.click("#cnModeSeg label:has-text('Luke fetches')")
    check(until(lambda: ("/connect/mode", {"mode": "fetch"}) in ST["posts"][n0:]), "the mode control posts /connect/mode")
    check(until(lambda: "any model" in page.text_content("#cnModeFoot")), "its footnote follows the choice")
    ST["state"]["provider"] = "local"
    page.evaluate("connLoad()")
    check(until(lambda: vis(page, "#cnLocalRow")), "the switch shows for a model on this PC")
    page.click("#t-cnlocal")
    check(until(lambda: ("/connect/mode", {"local_tools": True}) in ST["posts"]), "the switch posts local_tools")

    # 11. search
    page.fill("#setSearch", "email")
    check(until(lambda: vis(page, "#secConnections") and not page.evaluate("document.getElementById('secConnections').classList.contains('shide')")),
          "search “email” finds Connections")
    page.fill("#setSearch", "obsidian")
    check(until(lambda: vis(page, "#secConnections")), "search “obsidian” finds it too")
    page.fill("#setSearch", "")
    page.evaluate("openDrawer(false)")

    # 12. a reply built on a connection: the caption, fx, and its action asks instead of sending
    page.wait_for_function("() => modelUp", timeout=40000)
    page.wait_for_timeout(4000)                                  # the start-up greeting goes to the model first
    i = len(CALLS)
    page.evaluate("t => send(t)", "what's in my inbox?")
    check(until(lambda: page.evaluate("!!pendingSend"), 8), "the tell in that reply became a “Send it?” question")
    page.wait_for_timeout(800)
    real = [c for c in CALLS[i:] if c[0].startswith("REAL-ACTION") and "phonelink/lines" not in c[0]]
    check(not real, f"nothing was sent ({[c[0] for c in real]})")
    cap = page.evaluate("[...document.querySelectorAll('#log .srcline')].map(e=>e.textContent)")
    check(cap and cap[-1] == "Used: Gmail, Work calendar", f"the quiet caption under the reply ({cap})")
    fx = page.evaluate("history.filter(m=>m.role==='assistant' && /say hi/.test(m.content)).map(m=>[m.fx, m.src])")
    check(fx and fx[-1][0] == 1 and fx[-1][1] == ["Gmail", "Work calendar"], f"the reply is marked fx (not copied in full to the phone) ({fx})")
    turn = [c for c in CALLS[i:] if c[0] == "turn"]
    check(turn and turn[-1][1].get("fx") is True, "the turn record is marked fx")
    page.evaluate("() => { pendingSend=null; dropOpen&&dropOpen(); }")
    i = len(CALLS)
    page.evaluate("t => send(t)", "close heron yard")
    check(until(lambda: page.evaluate("!!pendingDo && pendingDo.verb==='end'"), 8), "an end action in such a reply asks first, even though his words named the project")
    real = [c for c in CALLS[i:] if c[0].startswith("REAL-ACTION") and "phonelink/lines" not in c[0]]
    check(not real, f"nothing was closed ({real})")
    page.evaluate("() => dropOpen&&dropOpen()")

    # 13. narrow window: every control in the section is at least 44 x 44 and has a name; the panel too
    page.set_viewport_size({"width": 390, "height": 844})
    page.evaluate("openDrawer(true)")
    page.evaluate("CONN.edit=null; CONN.kind='mail'; if(document.getElementById('cnPanel').hidden) connPanel(true); else connPanelFill()")
    page.check("#cnKinds input[value=mail]")
    page.wait_for_timeout(500)
    items = page.evaluate("""() => { const out=[]; for(const el of document.querySelectorAll('#secConnections :is(button,[role=switch],select,input,label.cnallow)')){
        if(el.matches('input[type=radio],input[type=checkbox]')) continue;
        const r=el.getBoundingClientRect(); if(!r.width||!r.height||el.closest('[hidden]')) continue;
        let w=r.width, h=r.height; if(el.classList.contains('toggle')){ w+=8; h+=14; }
        let name=(el.getAttribute('aria-label')||'').trim()||(el.textContent||'').trim(); if(!name&&el.id){ const l=document.querySelector('label[for="'+el.id+'"]'); if(l) name=l.textContent.trim(); }
        out.push({id:el.id, cls:String(el.className).slice(0,30), name:name.slice(0,30), w:Math.round(w), h:Math.round(h)}); } return out; }""")
    small = [i for i in items if i["w"] < 44 or i["h"] < 44]
    check(items and not small, f"390 px: {len(items)} controls in Connections, all at least 44 x 44 {small[:4]}")
    check(all(i["name"] for i in items), f"390 px: every control has a name {[i for i in items if not i['name']][:3]}")
    (HERE / "shots").mkdir(exist_ok=True)
    page.screenshot(path=str(HERE / "shots" / "connect_narrow.png"))
    br.close()

check(not errors, f"no page errors {errors[:3]}")
print(f"{ok} passed, {len(fails)} failed")
sys.exit(1 if fails else 0)
