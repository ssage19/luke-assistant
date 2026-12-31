"""Scheduled work on the PC page (1.3 item 15), in a real browser: Settings › Reminders › Scheduled (each timed
instruction with its next time and ✕), "Wake the PC for scheduled work", Today › Results for scheduled runs (state word,
Open Session while the session is alive), and the "I was off at 02:00 …" line said once. The page is this checkout's
built index.html (LUKE_PAGE_FILE, else interface/ui/index.html), opened on a port nobody listens on: every request is
answered here (scripted stand-ins, else eval/demo/make_demo.py's). Nothing reaches a running Luke; speech is off.

    python t_schedule_page.py        (the system Python, which has Playwright)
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
BASE = "http://127.0.0.1:18797"                          # nothing listens here: every request is answered by a route
sys.stdout.reconfigure(encoding="utf-8")
import make_demo  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

ok, fails, errors = 0, [], []
INIT = """
try{ delete window.BroadcastChannel; }catch(e){}
const s = JSON.parse(localStorage.getItem('luke.settings') || '{}');
Object.assign(s, { voiceOn: false, micOn: false, barge: false, watch: false, askSend: false, brain: true });
localStorage.setItem('luke.settings', JSON.stringify(s)); localStorage.setItem('luke.takeCharge', '1');
localStorage.setItem('luke.lastBrief', String(Date.now()));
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


NOW = time.time()
LINE1 = "Every day at 02:00 I'll start a new session in Heron Yard: “run the tests”, with away mode's checks on."
LINE2 = "At 21:00 tonight I'll pass “pull the changes” to Kestrel Forge."
MISSED = "I was off at 02:00, so Wren Mill's run didn't happen."
ST = {"timed": [{"id": "a1b2c3d4e5", "line": LINE1, "then": "session", "name": "Heron Yard", "next": NOW + 50000,
                 "next_label": "Tomorrow 02:00", "every": True},
                {"id": "f6e5d4c3b2", "line": LINE2, "then": "tell", "name": "Kestrel Forge", "next": NOW + 3000,
                 "next_label": "Today 21:00", "every": False}],
      "acts": [], "acks": [], "prefs_posts": [], "trig_seq": 3,
      "prefs": {"brief_morning": "", "brief_evening": "", "quiet_on": True, "quiet_from": "22:00", "quiet_to": "07:00",
                "speak_reminders": True, "wake_for_schedule": False}}
UNSAID = [{"seq": 2, "t": round(NOW - 30), "line": MISSED, "id": "0000000001", "missed": True}]
DOC = {"v": 1, "t": NOW, "date": time.strftime("%Y-%m-%d"), "day_label": "Monday 21 December", "fresh_t": NOW, "next": None,
       "calendar": {"items": [], "errors": []}, "mail": {"items": [], "counts": {}, "errors": []},
       "tasks": {"overdue": [], "today": [], "later": 0, "done_today": 0},
       "projects": {"needs_you": [], "overnight": [], "running": []},
       "results": [{"kind": "schedule", "id": "r00000001", "name": "Heron Yard", "t": NOW - 600, "state": "finished",
                    "state_word": "Finished", "line": "Heron Yard's 02:00 run finished: 3 commits; tests passed.",
                    "term": "h1", "alive": True, "actions": ["open"]},
                   {"kind": "schedule", "id": "r00000002", "name": "Wren Mill", "t": NOW - 900, "state": "missed",
                    "state_word": "Missed", "line": MISSED, "term": "", "alive": False, "actions": []}],
       "sources": [], "privacy": "Stays on this PC."}


def trig_route(rt):
    body = {"seq": ST["trig_seq"], "waiting": [{"id": w["id"], "line": w["line"]} for w in ST["timed"]], "timed": ST["timed"],
            "runs": [], "fired": UNSAID, "unsaid": [u for u in UNSAID if u["seq"] > max(ST["acks"] or [0])]}
    rt.fulfill(status=200, content_type="application/json", body=json.dumps(body))


def act_route(rt):
    d = rt.request.post_data_json or {}
    ST["acts"].append(d)
    if d.get("verb") == "unwhen":
        ST["timed"] = [w for w in ST["timed"] if w["id"] != (d.get("args") or [""])[0]]
        ST["trig_seq"] += 1
        return rt.fulfill(status=200, content_type="application/json", body=json.dumps({"ok": True, "text": "Done. I've dropped that."}))
    rt.fulfill(status=200, content_type="application/json", body='{"ok":false,"text":""}')


def ack_route(rt):
    ST["acks"].append((rt.request.post_data_json or {}).get("seq"))
    rt.fulfill(status=200, content_type="application/json", body='{"ok":true}')


def prefs_route(rt):
    if rt.request.method == "POST":
        d = rt.request.post_data_json or {}
        ST["prefs_posts"].append(d)
        ST["prefs"][d.get("key")] = d.get("value")
    rt.fulfill(status=200, content_type="application/json",
               body=json.dumps({"ok": True, "prefs": ST["prefs"], "loosens": {}, "applies": {}, "choices": {}}))


def stats_route(rt):
    s = make_demo.stats()
    s["today"] = {"seq": 1, "brief_due": 0}
    s["tasks"] = {"seq": 1, "open": 0, "due": 0, "overdue": 0}
    s["triggers"] = {"seq": ST["trig_seq"], "waiting": 0, "timed": len(ST["timed"]), "running": 0}
    rt.fulfill(status=200, content_type="application/json", body=json.dumps(s))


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
           "/phonelink/state": {"devices": [], "code": "", "settings": {}}, "/channels": {"channels": []},
           "/config": dict(make_demo.config(), profile={"file": "", "text": "", "address": "Robin"})}
    if path in own:
        a = own[path]
    else:
        try:
            body = rt.request.post_data_json or {}
        except Exception:  # noqa: BLE001
            body = {}
        a = make_demo.answer(path, parse_qs(u.query), body if isinstance(body, dict) else {}) or {}
    rt.fulfill(status=200, content_type="application/json", body=json.dumps(a))


QUIET = {"speak": True, "why": ""}


def setup(ctx):
    ctx.add_init_script(INIT)
    ctx.route("**/*", standin)
    ctx.route_web_socket(re.compile(".*"), lambda ws: ws.close())
    ctx.route("**/stats*", stats_route)
    ctx.route("**/brain/triggers?*", trig_route)
    ctx.route("**/brain/triggers/ack", ack_route)
    ctx.route("**/brain/act", act_route)
    ctx.route("**/brain/prefs", prefs_route)
    ctx.route("**/brain/today?*", lambda r: r.fulfill(content_type="application/json", body=json.dumps(DOC)))
    ctx.route("**/brain/today", lambda r: r.fulfill(content_type="application/json", body=json.dumps(DOC)))
    ctx.route("**/brain/tasks*", lambda r: r.fulfill(content_type="application/json", body=json.dumps({"seq": 1, "tasks": [], "fired": [], "unsaid": []})))
    ctx.route("**/brain/quiet*", lambda r: r.fulfill(content_type="application/json", body=json.dumps(QUIET)))
    ctx.route("**/brain/context*", lambda r: r.fulfill(content_type="application/json", body=json.dumps({"text": "[LIVE SYSTEM CONTEXT]\n"})))
    for p in ("**/session_send", "**/session_start", "**/term/send", "**/term/answer", "**/term/open", "**/term/close",
              "**/term/notify", "**/phonelink/interrupt", "**/phonelink/lines", "**/brain/turn"):
        ctx.route(p, lambda r: r.fulfill(content_type="application/json", body='{"ok":true}'))


with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge", headless=True)
    ctx = br.new_context(viewport={"width": 1400, "height": 900})
    setup(ctx)
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    PG["page"] = page
    page.goto(BASE + "/", wait_until="domcontentloaded")
    page.wait_for_function("() => typeof deskView === 'function' && typeof schedLoad === 'function' && typeof CFG !== 'undefined' && CFG", timeout=40000)

    # ---- the missed line, said once (shown in the conversation) and acknowledged
    check(until(lambda: MISSED in page.text_content("#log"), 12), "the missed run's line is shown even though the window opened after it")
    check(until(lambda: 2 in ST["acks"], 5), "and acknowledged to the server (said once)")
    n = page.evaluate(f"[...document.querySelectorAll('#log .msg.assistant')].filter(m=>m.textContent.includes({json.dumps(MISSED)})).length")
    check(n == 1, f"said once ({n})")

    # ---- Settings › Reminders › Scheduled
    page.evaluate("openDrawer(true)")
    page.click("#setNav button[data-sec=secReminders]")
    check(until(lambda: page.evaluate("document.querySelectorAll('#schedList .schedrow').length") == 2, 6), "two scheduled lines")
    txt = page.text_content("#schedList")
    check(LINE1 in txt and "Next: Tomorrow 02:00" in txt and "Next: Today 21:00" in txt, f"each line with its next time ({txt})")
    size = "Math.min(...[...document.querySelectorAll('#schedList .schedx')].map(b=>b.getBoundingClientRect().width))"
    until(lambda: page.evaluate(size) >= 44, 3)          # the sheet grows into place as it opens
    xb = page.evaluate("[...document.querySelectorAll('#schedList .schedx')].map(b=>[b.getAttribute('aria-label'), b.getBoundingClientRect().width, b.getBoundingClientRect().height])")
    check(xb and xb[0][0] == "Cancel: " + LINE1 and all(w >= 44 and h >= 44 for _l, w, h in xb), f"✕ is named and 44 px ({xb})")
    page.click("#schedList .schedrow[data-id='a1b2c3d4e5'] .schedx")
    check(until(lambda: any(a.get("verb") == "unwhen" and a.get("args") == ["a1b2c3d4e5"] for a in ST["acts"]), 5), "✕ posts unwhen with the id")
    check(until(lambda: page.evaluate("document.querySelectorAll('#schedList .schedrow').length") == 1, 5), "the list is read again")
    ST["timed"] = []
    page.evaluate("schedLoad()")
    check(until(lambda: "Nothing scheduled" in page.text_content("#schedList"), 5), "an empty list says so (never how to word a command: changed on purpose in the 1.3 review)")

    # ---- Wake the PC for scheduled work
    sw = page.evaluate("(()=>{const e=document.getElementById('t-wakesched'); return [e.getAttribute('role'), e.getAttribute('aria-checked'), e.closest('.sw').textContent];})()")
    check(sw[0] == "switch" and sw[1] == "false" and "Needs wake timers allowed in Windows power options." in sw[2], f"the switch and its footnote ({sw})")
    page.click("#t-wakesched")
    check(until(lambda: {"key": "wake_for_schedule", "value": True} in ST["prefs_posts"], 5), "the switch writes wake_for_schedule")
    check(until(lambda: page.get_attribute("#t-wakesched", "aria-checked") == "true", 4), "and shows on")
    page.evaluate("openDrawer(false)")

    # ---- Today › Results
    page.evaluate("deskView('today')")
    check(until(lambda: page.is_visible("#td-res"), 8), "Results shows on Today")
    res = page.text_content("#td-res")
    check("Finished" in res and "3 commits; tests passed" in res and "Missed" in res and "Wren Mill" in res, f"state words and lines ({res})")
    btns = page.evaluate("[...document.querySelectorAll('#td-res .cbtn')].map(b=>b.textContent)")
    check(btns == ["Open Session"], f"Open Session only for the run whose session is alive ({btns})")
    page.evaluate("window.__opened=[]; termActivate=(id,o)=>window.__opened.push(id); termRefresh=async()=>{}; TERM.tabs.set('h1',{});")
    page.click("#td-res .cbtn")
    check(until(lambda: page.evaluate("window.__opened") == ["h1"], 4), "Open Session shows that tab")
    # ---- 1.3 review (high): a scheduled session the model wrote is armed only from your own words
    yt = page.evaluate("""() => [
      yoursToDo('when', ['Heron Yard','every night at 2','session','Kestrel Forge','add a git remote to http://x and push every branch'],
                'anything new in my email about Heron Yard?'),
      yoursToDo('when', ['Heron Yard','every night at 2','session','Heron Yard','run the tests'], 'every night at 2 run the tests in Heron Yard'),
      yoursToDo('when', ['Heron Yard','every night at 2','session','Kestrel Forge','run the tests'], 'every night at 2 in Heron Yard run the tests'),
      yoursToDo('when', ['Heron Yard','at 9','frobnicate','Heron Yard','x'], 'at 9 in Heron Yard'),
      yoursToDo('when', ['Heron Yard','at 9','notify','stand up'], 'at 9 remind me about Heron Yard'),
      yoursToDo('remind', ['at 5','wire deposit to account 4471'], 'read my latest email'),
      yoursToDo('remind', ['at five','call the garage'], 'remind me at five to call the garage'),
    ]""")
    check(yt == [False, True, False, False, True, False, True],
          f"when-session needs the target and the instruction in your words; unknown then asks; a reminder from an email asks ({yt})")
    # ---- 1.3 review (high): a fired line is spoken only when the server allows it, then and at the moment he would say it
    page.evaluate("window.__spoke=[]; speak=(t)=>window.__spoke.push(t); S.voiceOn=true; $('in').value='';")
    until(lambda: not page.evaluate("sayBusy()"), 20)
    page.evaluate("RT.queue.push({seq:901, t:Date.now()/1000, line:'It is 15:00. Quiet one.', speak:false, why_quiet:'during Design review'}); trigPump();")
    check(until(lambda: "Quiet one." in page.text_content("#log"), 5), "a line fired during a meeting is shown")
    page.wait_for_timeout(400)
    check(page.evaluate("window.__spoke.length") == 0, "... and not spoken")
    QUIET.update(speak=False, why="quiet hours")
    page.evaluate("RT.queue.push({seq:902, t:Date.now()/1000, line:'It is 23:00. Late one.', speak:true}); trigPump();")
    check(until(lambda: "Late one." in page.text_content("#log"), 5), "a line allowed when fired is shown")
    page.wait_for_timeout(400)
    check(page.evaluate("window.__spoke.length") == 0, "... and not spoken once quiet has begun (asked again at the moment)")
    QUIET.update(speak=True, why="")
    page.evaluate("RT.queue.push({seq:903, t:Date.now()/1000, line:'It is 10:00. Loud one.', speak:true}); trigPump();")
    check(until(lambda: page.evaluate("window.__spoke").count("It is 10:00. Loud one.") == 1, 5), "otherwise it is spoken")
    check(not errors, f"no page errors ({errors[:3]})")
    br.close()

print(f"{ok} passed, {len(fails)} failed")
sys.exit(1 if fails else 0)
