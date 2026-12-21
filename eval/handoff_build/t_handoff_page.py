"""Hand-off between phone and desk (1.3) on the PC page, in a real browser. The page is this checkout's built index.html
(LUKE_PAGE_FILE, else interface/ui/index.html), opened on a port nobody listens on: every request is answered here
(/stats with a phone.handoff seq, /phonelink/handoff and its take, the sessions from eval/demo/make_demo.py's stand-in;
anything that would send something is recorded and must stay unused). Nothing reaches a running Luke. The window's
focus is a stand-in (document.hasFocus is replaced), so "not in front" can be tested headless.

    python t_handoff_page.py        (the system Python, which has Playwright)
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
BASE = "http://127.0.0.1:18781"                          # nothing listens here: every request is answered by a route
import make_demo  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

ok, fails, errors = 0, [], []
INIT = """
try{ delete window.BroadcastChannel; }catch(e){}
const s = JSON.parse(localStorage.getItem('luke.settings') || '{}');
Object.assign(s, { voiceOn: false, micOn: false, barge: false, watch: false, askSend: false, brain: true });
localStorage.setItem('luke.settings', JSON.stringify(s)); localStorage.setItem('luke.takeCharge', '1');
localStorage.setItem('luke.lastBrief', String(Date.now()));
window.__focus = false; document.hasFocus = () => window.__focus;
"""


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
        PG["page"].wait_for_timeout(100)
    return False


HY = make_demo.TERM["hy"]
ST = {"seq": 0, "paired": 1, "pending": None, "takes": [], "to_phone": [], "sends": [], "handoff_gets": 0}


def hand(seq, draft="", sid="host:hy"):
    ST["seq"] = seq
    ST["pending"] = {"seq": seq, "to": "pc", "t": time.time(), "session_id": sid, "project_id": "heron", "name": "Heron Yard",
                     "folder": HY["folder"], "draft": draft, "device": "d_robin"}


def stats_route(rt):
    s = make_demo.stats()
    s["phone"] = {"paired": ST["paired"], "seq": 0, "up": True, "handoff": ST["seq"] if ST["pending"] else 0}
    rt.fulfill(status=200, content_type="application/json", body=json.dumps(s))


def handoff_route(rt):
    path = urlparse(rt.request.url).path
    if rt.request.method == "GET":
        ST["handoff_gets"] += 1
        return rt.fulfill(content_type="application/json", body=json.dumps({"handoff": ST["pending"]}))
    d = rt.request.post_data_json or {}
    if path.endswith("/take"):
        ST["takes"].append(d.get("seq"))
        good = bool(ST["pending"]) and d.get("seq") == ST["pending"]["seq"]
        if good:
            ST["pending"] = None
        return rt.fulfill(content_type="application/json", body=json.dumps({"ok": good}))
    ST["to_phone"].append(d)
    rt.fulfill(content_type="application/json", body=json.dumps({"ok": True, "seq": 9, "text": "Sent to your phone."}))


def send_route(rt):
    ST["sends"].append(urlparse(rt.request.url).path)
    rt.fulfill(content_type="application/json", body='{"ok":true}')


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
    own = {"/phonelink/state": {"devices": [{"device_id": "d_robin", "name": "Robin's phone", "last_seen": time.time(), "push": True}],
                                "up": True, "pair": {"active": False}, "push": {"configured": True, "content": "full"}},
           "/phonelink/feed": {"seq": 0, "items": []},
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
    ctx.route_web_socket(re.compile(".*"), lambda ws: None)      # left open and silent: a closed one makes the tab reconnect
    ctx.route("**/stats*", stats_route)
    ctx.route("**/phonelink/handoff", handoff_route)
    ctx.route("**/phonelink/handoff/take", handoff_route)
    for p in ("**/session_send", "**/session_start", "**/term/send", "**/term/answer", "**/term/open", "**/term/close",
              "**/phonelink/reply", "**/phonelink/answer", "**/v1/chat/completions", "**/brain/turn", "**/brain/act"):
        ctx.route(p, send_route)
    ctx.route("**/brain/context*", lambda r: r.fulfill(content_type="application/json", body=json.dumps({"text": "[LIVE SYSTEM CONTEXT]\n"})))


def focus(page, on):
    page.evaluate(f"() => {{ window.__focus = {'true' if on else 'false'}; if ({'true' if on else 'false'}) window.dispatchEvent(new Event('focus')); }}")


def quiet_lines(page):
    return page.evaluate("[...document.querySelectorAll('#log .qline .qtx')].map(e=>e.textContent)")


with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge", headless=True)
    # ================================================================ wide
    ctx = br.new_context(viewport={"width": 1500, "height": 900})
    setup(ctx)
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    PG["page"] = page
    page.goto(BASE + "/", wait_until="domcontentloaded")
    page.wait_for_function("() => typeof hoSeen === 'function' && typeof CFG !== 'undefined' && CFG && typeof TERM !== 'undefined'", timeout=40000)
    check(until(lambda: page.evaluate("TERM.rows.length") >= 2, 10), "the stand-in sessions are listed")
    page.evaluate("() => { termActivate('kf', {quiet:true}); }")

    # ---- a hand-off arrives while the window is not in front
    hand(3, draft="Please merge the branch and tell me when the tests pass.")
    check(until(lambda: ST["handoff_gets"] > 0, 8), "a new phone.handoff seq: the page fetches it")
    page.wait_for_timeout(2500)                             # at least one more pollStats
    check(page.evaluate("TERM.active") == "kf" and not ST["takes"] and page.evaluate("document.getElementById('in').value") == "",
          "not applied while the window is not in front (tab, box and take unchanged)")
    check(page.evaluate("HO.pending && HO.pending.seq") == 3, "held as HO.pending")
    # asleep: still nothing, even in front
    page.evaluate("() => { asleepPage = true; }")
    focus(page, True)
    page.wait_for_timeout(1500)
    check(not ST["takes"] and page.evaluate("TERM.active") == "kf", "not applied while he is asleep")
    page.evaluate("() => { asleepPage = false; window.__focus = false; }")
    # in front
    focus(page, True)
    check(until(lambda: ST["takes"] == [3], 6), "applied once the window is in front, and taken once")
    check(page.evaluate("TERM.active") == "hy", "the session's tab is the active one")
    check(page.evaluate("focusP && focusP.name") == "Heron Yard", "the project is in focus")
    check(page.evaluate("document.getElementById('in').value") == "Please merge the branch and tell me when the tests pass.",
          "the draft is in the message box")
    check(page.evaluate("document.activeElement && document.activeElement.id") == "in", "the message box has the keyboard")
    check(not page.evaluate("app.classList.contains('tfold')"), "the sessions pane is unfolded")
    check(until(lambda: any("Continued from your phone: Heron Yard" in t for t in quiet_lines(page)), 3), "one quiet line says so")
    page.wait_for_timeout(2500)
    check(ST["takes"] == [3] and not ST["sends"], f"taken once; nothing was sent ({ST['takes']}, {ST['sends']})")
    n_lines = sum("Continued from your phone" in t for t in quiet_lines(page))
    check(n_lines == 1, f"the quiet line is written once ({n_lines})")

    # ---- the box already has words: a toast offers the draft
    page.evaluate("() => { const b=document.getElementById('in'); b.value='my own words'; termActivate('kf',{quiet:true}); }")
    hand(4, draft="Run the migrations.")
    check(until(lambda: ST["takes"][-1:] == [4], 8), "a second hand-off is applied (window still in front)")
    check(page.evaluate("document.getElementById('in').value") == "my own words", "words already in the box are left alone")
    toast = page.evaluate("[document.getElementById('toast').className, document.getElementById('toast').textContent]")
    check("show" in toast[0] and "Your draft from the phone: Run the migrations." in toast[1] and "Use" in toast[1] and "Dismiss" in toast[1],
          f"a toast offers it with Use and Dismiss ({toast})")
    page.click("#toast .tact:has-text('Use')")
    check(page.evaluate("document.getElementById('in').value") == "my own words\nRun the migrations.", "Use adds the draft to the box")
    check(not ST["sends"], "still nothing sent")
    page.evaluate("() => { document.getElementById('in').value=''; }")

    # ---- a project with no session open here: focus only
    hand(5, draft="", sid="")
    ST["pending"].update(name="Wren Mill", folder=r"D:\nowhere\Wren Mill", project_id="wren")
    check(until(lambda: ST["takes"][-1:] == [5], 8), "a project-only hand-off is taken")
    check(page.evaluate("focusP && focusP.name") == "Wren Mill", "its project is in focus")
    check(not ST["sends"] and not any(s.endswith("/term/open") for s in ST["sends"]), "nothing is opened or sent for it")

    # ---- Take This With Me (title case: changed on purpose in the 1.3 review)
    page.evaluate("() => { termActivate('hy',{quiet:true}); termSummary(); }")
    btn = page.evaluate("(() => { const b=document.getElementById('termTake'); if(!b) return null; const r=b.getBoundingClientRect(); return [b.textContent, b.disabled, b.hidden, r.width>0]; })()")
    check(btn and btn[0] == "Take This With Me" and btn[1] is False and btn[2] is False and btn[3], f"the summary line has Take this with me ({btn})")
    page.click("#termTake")
    check(until(lambda: ST["to_phone"], 4) and ST["to_phone"][-1] == {"to": "phone", "session_id": "host:hy"},
          f"it posts to the phone ({ST['to_phone']})")
    check(until(lambda: "Sent to your phone." in page.evaluate("document.getElementById('toast').textContent"), 3), "toast: Sent to your phone.")
    # the palette command
    page.evaluate("() => palOpen('take heron')")
    labels = page.evaluate("[...document.querySelectorAll('#palList [role=option], #palList .palitem, #palList > *')].map(e=>e.textContent)")
    check(any("Take Heron Yard with me" in t for t in labels), f"the palette offers Take Heron Yard with me ({labels[:4]})")
    n = len(ST["to_phone"])
    page.evaluate("() => { const c=palCommands().find(x=>x.label==='Take Heron Yard with me'); c.run(); }")
    check(until(lambda: len(ST["to_phone"]) == n + 1, 4), "the palette command posts it too")
    page.keyboard.press("Escape")
    # no phone paired: disabled, with a footnote
    page.evaluate("() => { PH.paired = 0; termSummary(); }")
    st = page.evaluate("(() => { const b=document.getElementById('termTake'); const n=document.getElementById(b.getAttribute('aria-describedby')||'x'); return [b.disabled, n&&n.textContent]; })()")
    check(st[0] is True and st[1] and "Pair a phone" in st[1], f"no phone: the button is disabled with a footnote ({st})")
    hint = page.evaluate("palCommands().find(x=>x.label==='Take Heron Yard with me').hint")
    check(hint == "pair a phone first", f"the palette says a phone is needed ({hint})")
    page.evaluate("() => { PH.paired = 1; }")
    check(not errors, f"no page errors ({errors[:3]})")
    ctx.close()

    # ================================================================ narrow
    ctx = br.new_context(viewport={"width": 390, "height": 844})
    setup(ctx)
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    PG["page"] = page
    ST.update(pending=None, seq=0, takes=[], sends=[])
    page.goto(BASE + "/", wait_until="domcontentloaded")
    page.wait_for_function("() => typeof hoSeen === 'function' && typeof CFG !== 'undefined' && CFG && typeof TERM !== 'undefined'", timeout=40000)
    until(lambda: page.evaluate("TERM.rows.length") >= 2, 10)
    hand(7, draft="From the bus.")
    focus(page, True)
    check(until(lambda: ST["takes"] == [7], 8), "narrow: applied and taken")
    check(page.evaluate("app.dataset.view") == "sessions" and page.evaluate("TERM.active") == "hy", "narrow: the Sessions view shows that session")
    check(page.evaluate("document.getElementById('in').value") == "From the bus.", "narrow: the draft waits in the message box")
    check(not ST["sends"], "narrow: nothing sent")
    check(not errors, f"no page errors ({errors[:3]})")
    ctx.close()
    br.close()

print(f"\n{ok} passed, {len(fails)} failed")
sys.exit(1 if fails else 0)
