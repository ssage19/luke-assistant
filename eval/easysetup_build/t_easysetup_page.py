"""Easier setup (1.3.1) on the PC page, in a real browser: the email address filling the mail form, a pasted calendar
link recognised and read at once, Today's "Getting set up" card and Settings › Advanced › Check This PC. The page is
this checkout's built index.html (LUKE_PAGE_FILE, else interface/ui/index.html), opened on a port nobody listens on:
every request is answered here (the page's own files, scripted /connect/*, /setup/fixes, /setup/fix and /brain/today,
else eval/demo/make_demo.py's stand-in answers); nothing reaches a running Luke, and window.open is recorded, not run.

    python t_easysetup_page.py        (the system Python, which has Playwright)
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
Object.assign(s, { voiceOn: false, micOn: false, barge: false, watch: false, askSend: true, brain: true });
localStorage.setItem('luke.settings', JSON.stringify(s));
window.__opened = []; window.open = (u, t, f) => { window.__opened.push([u, t, f]); return null; };
"""
POSTS = []
ST = {"check": {"ok": True, "items": [{"id": "phone", "done": False}, {"id": "calendar", "done": True},
                                      {"id": "email", "done": False}, {"id": "push", "done": False}],
                "done": 1, "total": 4, "all_done": False},
      "fixes": [{"id": "hooks", "what": "Sessions can't tell Luke what they're doing", "detail": "The session hooks aren't in Claude Code's settings.",
                 "action": "Install Them", "how": "Sessions already open start reporting once they're opened again."},
                {"id": "github", "what": "GitHub sign-in has expired", "detail": "New projects can't get a private GitHub repository.",
                 "action": "", "how": "Open a terminal and run: gh auth login. It opens your browser to sign in."}]}
DISCOVER = {
    "robin@gmail.com": {"ok": True, "domain": "gmail.com", "host": "imap.gmail.com", "port": 993, "tls": "ssl", "user": "robin@gmail.com",
                        "source": "known", "provider": "gmail", "name": "Gmail", "password_ok": True,
                        "app_password_url": "https://myaccount.google.com/apppasswords",
                        "help": ["Gmail needs an app password: turn on 2-Step Verification, then make one on the page that opens.",
                                 "Paste it as the password below. Your usual Google password won't work here."], "note": ""},
    "robin@kestrel-forge.example": {"ok": True, "domain": "kestrel-forge.example", "host": "mail.kestrel-forge.example", "port": 143,
                                    "tls": "starttls", "user": "robin", "source": "autoconfig", "provider": "", "name": "",
                                    "password_ok": True, "app_password_url": "", "help": [],
                                    "note": "Found in your mail provider's own settings file."},
    "robin@hotmail.com": {"ok": True, "domain": "hotmail.com", "host": "outlook.office365.com", "port": 993, "tls": "ssl",
                          "user": "robin@hotmail.com", "source": "known", "provider": "outlook", "name": "Outlook.com",
                          "password_ok": False, "app_password_url": "",
                          "help": ["Outlook.com only lets mail programs in through a Microsoft sign-in, which Luke can't do yet.",
                                   "A password, even an app password, is refused."], "note": ""}}
GOOGLE = "https://calendar.google.com/calendar/ical/robin%40gmail.com/private-0123456789abcdef0123456789abcdef/basic.ics"
OUTLOOK_HTML = "https://outlook.office365.com/owa/calendar/abc/def/calendar.html"
TODAY_DOC = {"v": 1, "day_label": "Monday 21 December", "calendar": {"items": []}, "mail": {"items": []},
             "tasks": {"overdue": [], "today": []}, "projects": {}, "results": [], "sources": [], "privacy": "Stays on this PC."}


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
            "kinds": ["mail", "calendar", "notes", "mcp"], "builtins": [], "connections": []}


def connect_route(rt):
    req = rt.request
    path = urlparse(req.url).path
    if req.method == "GET":
        body = ST["check"] if path == "/connect/checklist" else conn_state()
        return rt.fulfill(status=200, content_type="application/json", body=json.dumps(body))
    d = json.loads(req.post_data or "{}")
    POSTS.append((path, d))
    out = {"ok": True}
    if path == "/connect/discover":
        time.sleep(0.2)
        out = DISCOVER.get(d.get("address"), {"ok": False, "error": "I couldn't find the mail server for wren-mill.example. Type it below; your provider's help pages give it."})
    elif path == "/connect/callink":
        if d.get("url") == GOOGLE:
            out = {"ok": True, "url": GOOGLE, "provider": "google", "name": "Google Calendar", "secret": True, "note": "",
                   "where": "Settings › your calendar › Integrate calendar › Secret address in iCal format.",
                   "help_url": "https://support.google.com/calendar/answer/37648", "test": "Connected. 4 events in the next seven days."}
        else:
            out = {"ok": False, "url": d.get("url"), "provider": "outlook", "name": "Outlook", "secret": False, "note": "",
                   "where": "Settings › Calendar › Shared calendars › Publish a calendar, then copy the ICS link.",
                   "help_url": "https://support.microsoft.com/x", "error": "That's the link for viewing in a browser. Copy the ICS link from the same place instead."}
    rt.fulfill(status=200, content_type="application/json", body=json.dumps(out))


def setup_route(rt):
    req = rt.request
    path = urlparse(req.url).path
    if path == "/setup/fixes":
        return rt.fulfill(status=200, content_type="application/json", body=json.dumps({"ok": True, "fixes": ST["fixes"]}))
    if path == "/setup/fix":
        d = json.loads(req.post_data or "{}")
        POSTS.append((path, d))
        return rt.fulfill(status=200, content_type="application/json",
                          body=json.dumps({"ok": True, "text": "Installed. Sessions you open from now on report to Luke."}))
    return rt.fulfill(status=404, content_type="application/json", body='{"error":"not_found"}')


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
    if path.startswith("/update/"):
        return rt.fulfill(status=404, content_type="application/json", body='{"error":"not_found"}')
    own = {"/board": {"projects": [], "hours": 24}, "/term/state": {"ok": True, "seq": 0, "up": True, "sessions": []},
           "/phonelink/state": {"devices": [], "code": "", "settings": {}}, "/brain/today": TODAY_DOC,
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


def open_page(br):
    ctx = br.new_context(viewport={"width": 1280, "height": 900})
    ctx.add_init_script(INIT)
    ctx.route("**/*", standin)
    ctx.route_web_socket(re.compile(".*"), lambda ws: ws.close())
    ctx.route("**/connect/**", connect_route)
    ctx.route("**/setup/**", setup_route)
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(BASE + "/", wait_until="domcontentloaded")
    page.wait_for_function("() => typeof connLoad === 'function' && typeof CFG !== 'undefined' && CFG && typeof setupCheckDraw === 'function'", timeout=40000)
    return ctx, page


def posts(p):
    return [d for (x, d) in POSTS if x == p]


with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge", headless=True)
    ctx, page = open_page(br)
    check(until(lambda: page.evaluate("!document.getElementById('secConnections').hidden"), 8), "Connections shows")

    # ---------------------------------------------------------------- 31: email from the address
    page.evaluate("connAddKind('mail')")
    check(until(lambda: page.evaluate("document.activeElement && document.activeElement.id==='cn-addr'")),
          "Add Your Email opens the panel at the email kind with the address field focused")
    labels = page.evaluate("[...document.querySelectorAll('#cnForm label')].map(l=>l.textContent)")
    check(labels[:3] == ["Name", "Email address", "Mail server"], f"the address comes right after the name ({labels[:3]})")
    page.fill("#cn-addr", "robin@gmail.com")
    page.press("#cn-addr", "Tab")
    check(until(lambda: page.input_value("#cn-host") == "imap.gmail.com"), "the server fills itself from the address")
    check(page.input_value("#cn-port") == "993" and page.input_value("#cn-user") == "robin@gmail.com" and page.input_value("#cn-tls") == "ssl"
          and page.input_value("#cn-name") == "Gmail", "port, user name, security and the name too")
    check(posts("/connect/discover") == [{"address": "robin@gmail.com"}], f"one lookup, for that address ({posts('/connect/discover')})")
    t = page.text_content("#cnFound")
    check("imap.gmail.com, port 993, SSL/TLS" in t and "2-Step Verification" in t and "usual Google password" in t,
          "it says what it found, with two lines of help")
    check(page.evaluate("document.querySelector('#cnFound .cnfoundst').classList.contains('ok')"), "found is marked in green, in words too")
    page.click("#cnFound .cnapppw")
    opened = page.evaluate("window.__opened")
    check(opened and opened[-1] == ["https://myaccount.google.com/apppasswords", "_blank", "noopener"],
          f"Open the App Password Page opens Google's page in a new tab ({opened})")
    check(not posts("/connect/save"), "nothing saved and no password sent by the lookup")

    page.fill("#cn-host", "imap.mine.example")
    page.fill("#cn-addr", "robin@kestrel-forge.example")
    page.press("#cn-addr", "Tab")
    check(until(lambda: "Found in your mail provider" in (page.text_content("#cnFound") or "")), "a second address is looked up")
    check(page.input_value("#cn-host") == "imap.mine.example", "a server he typed himself is never overwritten")
    check(page.input_value("#cn-port") == "143" and page.input_value("#cn-tls") == "starttls" and page.input_value("#cn-user") == "robin",
          "fields Luke filled are updated (port, security, user)")
    check(page.input_value("#cn-name") == "Gmail", "a filled name is kept")
    check(not page.evaluate("!!document.querySelector('#cnFound .cnapppw')"), "no app-password button where none is needed")

    page.fill("#cn-addr", "robin@hotmail.com")
    page.press("#cn-addr", "Tab")
    check(until(lambda: "Microsoft sign-in" in (page.text_content("#cnFound") or "")), "Outlook.com: says a password won't work")
    check(page.evaluate("document.querySelector('#cnFound .cnfoundst').classList.contains('warn')") and
          not page.evaluate("!!document.querySelector('#cnFound .cnapppw')"), "marked as a warning, no app-password button")
    page.fill("#cn-addr", "robin@wren-mill.example")
    page.press("#cn-addr", "Tab")
    check(until(lambda: "Type it below" in (page.text_content("#cnFound") or "")), "nothing found: says to type the server")
    page.fill("#cn-addr", "robin at heron yard")
    page.press("#cn-addr", "Tab")
    check(until(lambda: "doesn’t look like an email address" in (page.text_content("#cnFound") or "")), "not an address: said at once")
    check(len(posts("/connect/discover")) == 4, "a non-address is never sent")

    # ---------------------------------------------------------------- 32: a calendar from a pasted link
    page.evaluate("connAddKind('calendar')")
    check(until(lambda: page.evaluate("document.activeElement && document.activeElement.id==='cn-url'")), "Add Your Calendar: the link field focused")
    where = page.evaluate("[...document.querySelectorAll('#cnCalWhere .cnwherebtn')].map(b=>[b.textContent,b.dataset.url])")
    check([w[0] for w in where] == ["Google", "Outlook", "iCloud"] and all(w[1].startswith("https://") for w in where),
          f"where to find it, for Google, Outlook and iCloud ({where})")
    page.click("#cnCalWhere .cnwherebtn")
    check(page.evaluate("window.__opened")[-1][0] == "https://calendar.google.com/calendar/r/settings", "Google opens its settings page")
    page.fill("#cn-url", GOOGLE)
    page.dispatch_event("#cn-url", "change")
    check(until(lambda: "Connected. 4 events" in (page.text_content("#cnCalFound") or "")), "the pasted link is read at once")
    t = page.text_content("#cnCalFound")
    check("Google Calendar (secret address)" in t and page.input_value("#cn-name") == "Google Calendar", "named by its provider; the name filled")
    check(posts("/connect/callink") == [{"url": GOOGLE}] and not posts("/connect/save"), "one check, nothing saved")
    page.fill("#cn-url", OUTLOOK_HTML)
    page.dispatch_event("#cn-url", "change")
    check(until(lambda: "Copy the ICS link" in (page.text_content("#cnCalFound") or "")), "Outlook's web-view link: which link to copy")
    check("Publish a calendar" in page.text_content("#cnCalFound") and page.evaluate("!!document.querySelector('#cnCalFound .cnapppw')"),
          "with where to find it and Show Me Where")
    page.fill("#cn-url", "http://heron-yard.example/a.ics")
    page.dispatch_event("#cn-url", "change")
    page.wait_for_timeout(300)
    check(len(posts("/connect/callink")) == 2 and page.get_attribute("#cn-url", "aria-invalid") == "true",
          "an http link is refused on the page and never sent")
    page.evaluate("connPanel(false); openDrawer(false)")

    # ---------------------------------------------------------------- 34: Getting set up on Today
    page.evaluate("try{ localStorage.removeItem('luke.setupHidden'); }catch(e){} deskView('today')")
    check(until(lambda: page.evaluate("!!document.querySelector('#todayBody > #td-setup')"), 8), "the card shows on Today")
    check(page.evaluate("document.querySelector('#todayBody').firstElementChild.id") == "td-setup", "at the top")
    rows = page.evaluate("[...document.querySelectorAll('#td-setup .tdsetrow')].map(r=>({id:r.dataset.item, done:r.classList.contains('done'), btn:(r.querySelector('button')||{}).textContent||'', dis:!!(r.querySelector('button')||{}).disabled}))")
    check([r["id"] for r in rows] == ["phone", "calendar", "email", "push"], f"Phone · Calendar · Email · Phone notifications ({rows})")
    check(rows[1]["done"] and not rows[1]["btn"] and rows[0]["btn"] == "Connect Your Phone" and rows[2]["btn"] == "Add Your Email",
          "done items have no button; the others say what they start")
    check(rows[3]["dis"] and "Connect your phone first" in page.text_content("#td-setup [data-item=push]"),
          "notifications wait for the phone, and say so")
    check("1 of 4 done" in page.text_content("#td-setup .tdsetn"), "it counts what is done")
    page.click("#td-setup [data-item=email] button")
    check(until(lambda: page.evaluate("document.getElementById('drawer').classList.contains('open') && !document.getElementById('cnPanel').hidden && !!document.getElementById('cn-addr')")),
          "Add Your Email opens Settings › Connections at the email form")
    page.evaluate("connPanel(false); openDrawer(false)")
    page.click("#td-setup [data-item=phone] button")
    check(until(lambda: page.evaluate("document.getElementById('drawer').classList.contains('open') && document.querySelector('#setNav button[data-sec=secPhones]').classList.contains('on')")),
          "Connect Your Phone opens Settings › Phones")
    # review: the button used to call a phoneConnectStart no file defined, so the steps never opened
    check(page.evaluate("typeof phoneConnectStart==='function'"), "phoneConnectStart is defined (52-phone-connect.js)")
    check(until(lambda: page.evaluate("!!document.getElementById('phoneTs') && !document.getElementById('phoneTs').hidden && TS.open===true")),
          "… with the Connect My Phone steps open, not only the Pair button")
    page.evaluate("tsSettingsOpen(false); openDrawer(false)")
    page.click("#td-setup .tdsethide")
    check(until(lambda: not page.evaluate("!!document.getElementById('td-setup')")) and page.evaluate("localStorage.getItem('luke.setupHidden')") == "1",
          "Hide puts it away, in this browser")
    page.evaluate("todayRender(TODAY.doc)")
    check(not page.evaluate("!!document.getElementById('td-setup')"), "and it stays away after Today is drawn again")
    page.evaluate("localStorage.removeItem('luke.setupHidden')")
    ST["check"] = dict(ST["check"], all_done=True, done=4, items=[dict(x, done=True) for x in ST["check"]["items"]])
    page.evaluate("setupCheckLoad(true)")
    check(until(lambda: not page.evaluate("!!document.getElementById('td-setup')")), "everything done: no card")

    # ---------------------------------------------------------------- 33: Check This PC
    page.evaluate("openDrawer(true)")
    page.click("#setNav button[data-sec=secAdvanced]")
    # changed on purpose (1.3.1 loose ends): like every Advanced button, Check This PC now has its one-line note under it
    check(page.evaluate("(() => { const b = document.getElementById('fixBtn'); let n = b && b.nextElementSibling;"
                        " if (n && n.matches('small.shelp')) n = n.nextElementSibling; return !!n && n.id === 'diagBtn'; })()"),
          "Check This PC sits beside Copy Diagnostics")
    check(not posts("/setup/fix"), "nothing is fixed before a press")
    page.click("#fixBtn")
    check(until(lambda: page.evaluate("document.querySelectorAll('#pcFixes .pcfix').length") == 2), "the fixes are listed")
    check(page.text_content("#fixBtn") == "Check Again" and page.get_attribute("#fixBtn", "aria-expanded") == "true", "the button then says Check Again")
    gh = "#pcFixes .pcfix[data-fix=github]"
    check(not page.evaluate(f"!!document.querySelector('{gh} button')") and "gh auth login" in page.text_content(gh),
          "GitHub: what to type, no button")
    check(not posts("/setup/fix"), "listing them fixes nothing")
    page.click("#pcFixes .pcfix[data-fix=hooks] .pcfixgo")
    check(until(lambda: "Installed." in page.text_content("#pcFixes .pcfix[data-fix=hooks] .pcfixst")), "Install Them: the result is said under it")
    check(posts("/setup/fix") == [{"id": "hooks"}] and not page.evaluate("!!document.querySelector('#pcFixes .pcfix[data-fix=hooks] .pcfixgo')"),
          "exactly that fix was asked for, once; its button is gone")
    ST["fixes"] = []
    page.click("#fixBtn")
    check(until(lambda: "Nothing to fix here." in page.text_content("#pcFixes")), "nothing to fix: said so")

    check(not [p for p, _ in POSTS if p.startswith("REAL-ACTION")], f"nothing was sent, opened or pressed ({[p for p, _ in POSTS if p.startswith('REAL')]})")
    check(not errors, f"no page errors ({errors[:3]})")
    ctx.close()
    br.close()

print(f"\n{ok} passed, {len(fails)} failed")
sys.exit(1 if fails else 0)
