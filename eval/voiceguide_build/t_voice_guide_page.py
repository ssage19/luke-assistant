""""Add my calendar", "connect my email" by voice (1.3.1, roadmap item 33), in a real browser. The page is this
checkout's built index.html (LUKE_PAGE_FILE, else interface/ui/index.html), opened on a port nobody listens on: every
request is answered here (/connect/* by a stand-in, the model by a stub that writes [[do: guide | …]], the rest from
eval/demo/make_demo.py). Nothing reaches a running Luke, a mail server or a calendar; spoken replies are off, so what
Luke would say is read from the conversation.

    python t_voice_guide_page.py        (the system Python, which has Playwright)

Checked: the guide action opens Settings › Connections' Add panel at the right kind; Luke says each next step once
(link read or not, server found, connected); nothing is saved before Save & Test; a guide line the user's own words
did not ask for (the model reading a report) opens nothing; "connect my phone" still opens the phone flow.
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
BASE = "http://127.0.0.1:18789"
import make_demo  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

ok, fails, errors = 0, [], []
INIT = """
try{ delete window.BroadcastChannel; }catch(e){}
const s = JSON.parse(localStorage.getItem('luke.settings') || '{}');
Object.assign(s, { voiceOn: false, micOn: false, barge: false, watch: false, askSend: false, brain: true });
localStorage.setItem('luke.settings', JSON.stringify(s)); localStorage.setItem('luke.takeCharge', '1');
window.open = () => null;
"""
GOOD_LINK = "https://calendar.example.com/ical/standin/basic.ics"
BAD_LINK = "https://calendar.example.com/ical/standin/private.html"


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


POSTS = []
CONNS = []


def connect_route(rt):
    req = rt.request
    path = urlparse(req.url).path
    j = lambda d: rt.fulfill(status=200, content_type="application/json", body=json.dumps(d))  # noqa: E731
    if req.method == "GET" and path == "/connect/state":
        return j({"connections": CONNS, "builtins": [], "leaves_pc": True, "mode": "auto", "provider": "claude_code"})
    d = json.loads(req.post_data or "{}")
    POSTS.append((path, d))
    if path == "/connect/discover":
        return j({"ok": True, "host": "imap.mail.example.com", "port": 993, "tls": "ssl", "user": d.get("address", ""),
                  "name": "Example Mail", "provider": "example", "source": "table", "help": [], "password_ok": True})
    if path == "/connect/callink":
        if d.get("url") == GOOD_LINK:
            return j({"ok": True, "provider": "google", "name": "Google Calendar", "secret": True, "test": "3 events in the next week."})
        return j({"ok": False, "provider": "google", "name": "Google Calendar", "error": "that is the calendar's web page, not its iCal link."})
    if path == "/connect/save":
        c = {"id": "c%d" % (len(CONNS) + 1), "kind": d.get("kind"), "name": d.get("name") or d.get("kind"), "on": True, "cfg": {}, "last": {}}
        CONNS.append(c)
        return j({"ok": True, "conn": c, "test": "it reads."})
    return j({"ok": True})


def model(rt):
    body = rt.request.post_data_json or {}
    msgs = body.get("messages") or []
    said = (msgs[-1]["content"] if msgs else "").split("[The user says:]")[-1].strip().lower()
    if "calendar" in said:
        text = "The calendar form is open.\n[[do: guide | calendar]]"
    elif "email" in said:
        text = "The email form is open.\n[[do: guide | email]]"
    elif "phone" in said:
        text = "The phone setup is open.\n[[do: guide | phone]]"
    elif "heron yard" in said:            # the model acting on what a report said, not on his words
        text = "Heron Yard says it needs your calendar.\n[[do: guide | calendar]]"
    else:
        text = "Good afternoon."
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
    if path.startswith(("/setup/", "/update/")):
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
    ctx.route("**/connect/**", connect_route)
    ctx.route("**/v1/chat/completions", model)
    ctx.route("**/brain/context*", lambda r: r.fulfill(content_type="application/json", body=json.dumps({"text": "[LIVE SYSTEM CONTEXT]\n"})))
    for p in ("**/session_send", "**/session_start", "**/term/send", "**/term/answer", "**/term/open", "**/term/close",
              "**/term/notify", "**/phonelink/interrupt", "**/phonelink/lines", "**/phonelink/page", "**/brain/turn",
              "**/brain/care/claim", "**/setup/tailscale/**"):
        ctx.route(p, lambda r: r.fulfill(content_type="application/json", body='{"ok":true}'))


def log(page):
    return page.text_content("#log") or ""


def panel_kind(page):
    return page.evaluate("(() => { const p = document.getElementById('cnPanel'); const k = document.querySelector('#cnKinds input:checked');"
                         " return p && !p.hidden ? (k ? k.value : '?') : ''; })()")


def paste(page, sel, value):
    page.fill(sel, value)
    page.evaluate(f"document.querySelector({json.dumps(sel)}).dispatchEvent(new Event('change', {{bubbles: true}}))")


with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge", headless=True)
    ctx = br.new_context(viewport={"width": 1280, "height": 900})
    setup(ctx)
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    PG["page"] = page
    page.goto(BASE + "/", wait_until="domcontentloaded")
    page.wait_for_function("() => typeof guideOpen === 'function' && typeof CFG !== 'undefined' && CFG && CONN.on", timeout=40000)

    # 1. a calendar, by voice
    page.evaluate("send('Luke, add my calendar')")
    check(until(lambda: page.evaluate("document.getElementById('drawer').classList.contains('open')") and panel_kind(page) == "calendar", 8),
          "'add my calendar': Settings › Connections opens at the calendar form")
    check(until(lambda: "The calendar form is open." in log(page), 4), "the model's own one sentence is the reply")
    check(until(lambda: page.evaluate("document.activeElement && document.activeElement.id") == "cn-url", 3), "the link field is ready to type in")
    check(not [p for p, _ in POSTS if p == "/connect/save"], "nothing is saved by opening it")

    paste(page, "#cn-url", BAD_LINK)
    check(until(lambda: "That link didn’t work. Show Me Where has the right one." in log(page), 8), "a link that does not read: Luke says so, briefly")
    paste(page, "#cn-url", GOOD_LINK)
    check(until(lambda: "That calendar reads. Press Save & Test to keep it." in log(page), 8), "a link that reads: Luke says the next step")
    check(not [p for p, _ in POSTS if p == "/connect/save"], "still nothing saved before Save & Test")
    page.click("#cnSave")
    check(until(lambda: any(p == "/connect/save" and d.get("kind") == "calendar" and d["cfg"].get("url") == GOOD_LINK for p, d in POSTS), 6),
          "Save & Test saves the calendar")
    check(until(lambda: "Your calendar is connected." in log(page), 8), "connected: Luke says so")
    page.wait_for_timeout(1500)
    check(log(page).count("That calendar reads.") == 1 and log(page).count("Your calendar is connected.") == 1, "each line said once")
    check(not page.evaluate("guiding('calendar')"), "the guidance ends once it is connected")
    page.evaluate("openDrawer(false)")

    # 2. email, by voice
    page.evaluate("send('connect my email')")
    check(until(lambda: panel_kind(page) == "mail", 8), "'connect my email': the Add panel opens at Email")
    check(until(lambda: page.evaluate("document.activeElement && document.activeElement.id") == "cn-addr", 3), "the address field is ready")
    page.fill("#cn-addr", "robin@example.com")
    page.press("#cn-addr", "Enter")
    check(until(lambda: ("/connect/discover", {"address": "robin@example.com"}) in POSTS, 6), "the address is looked up (the address only)")
    check(until(lambda: "I found your mail server. Now type an app password and press Save & Test." in log(page), 8), "found: Luke says the next step")
    check(page.input_value("#cn-host") == "imap.mail.example.com", "the server field is filled from it")
    check(not [d for p, d in POSTS if p == "/connect/save" and d.get("kind") == "mail"], "no mail connection saved without the press")
    page.evaluate("openDrawer(false)")

    # 3. a guide line the user's words did not ask for opens nothing
    page.evaluate("GUIDE.kind=''; connPanel(false)")
    page.wait_for_timeout(500)
    page.evaluate("send('what did heron yard say?')")
    check(until(lambda: "Heron Yard says it needs your calendar." in log(page), 6), "(the model's reply arrives)")
    page.wait_for_timeout(1500)
    check(not page.evaluate("document.getElementById('drawer').classList.contains('open')") and panel_kind(page) == ""
          and not page.evaluate("guiding('calendar')"), "a guide line from what a report said, not from his words: nothing opens")

    # 4. the phone keeps its own flow
    page.evaluate("send('set up Luke on my phone')")
    check(until(lambda: page.evaluate("document.getElementById('drawer').classList.contains('open')") and page.is_visible("#phoneTs"), 8),
          "'set up Luke on my phone': the phone steps open in Settings › Phones")
    check(page.evaluate("guideOpen.length") == 2 and page.evaluate("DO_GATE.guide.test('add my calendar') && DO_GATE.guide.test('connect my email')"),
          "the gate without the brain knows the calendar and email words too")

    check(not errors, f"no page errors ({errors[:3]})")
    br.close()

print(f"\n{ok} passed, {len(fails)} failed")
sys.exit(1 if fails else 0)
