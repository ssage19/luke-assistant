"""Today on the PC page (1.3), in a real browser. The page is this checkout's built index.html (LUKE_PAGE_FILE, else
interface/ui/index.html), opened on a port nobody listens on: every request is answered here (the page's own files
from interface/ui; /brain/today, /brain/today/check, /brain/today/briefed, /brain/task, /brain/prefs, /connect/* and
the model's stream by scripted stand-ins; the rest from eval/demo/make_demo.py's stand-in answers). Nothing reaches a
running Luke; spoken replies are off and speak() is watched by a spy.

    python t_today_page.py        (the system Python, which has Playwright)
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
BASE = "http://127.0.0.1:18796"                          # nothing listens here: every request is answered by a route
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
        if PG["page"]:
            PG["page"].wait_for_timeout(100)
        else:
            time.sleep(0.1)
    return False


NOW = time.time()


def hm(t):
    return time.strftime("%H:%M", time.localtime(t))


FACTS = [{"id": "F1", "text": f"Next: Stand-up at {hm(NOW + 1500)}, in 25 minutes.", "must": True, "keys": ["Stand-up"], "nums": [hm(NOW + 1500), "25"]},
         {"id": "F2", "text": "Heron Yard needs you: Should I merge the branch?", "must": True, "keys": ["Heron Yard"], "nums": []}]
PLAIN = f"Next: Stand-up at {hm(NOW + 1500)}, in 25 minutes. Heron Yard needs you: Should I merge the branch?"
DOC = {"v": 1, "t": NOW, "date": time.strftime("%Y-%m-%d"), "day_label": "Monday 21 December", "fresh_t": NOW,
       "next": {"id": "e:c2:1", "title": "Stand-up", "start": NOW + 1500, "start_hm": hm(NOW + 1500), "end": NOW + 3300,
                "end_hm": hm(NOW + 3300), "in_s": 1500, "where": "Room 2", "conn": "Work", "now": False},
       "calendar": {"items": [
           {"id": "e:c2:0", "conn": "Work", "title": "Early sync", "start": NOW - 7200, "start_hm": hm(NOW - 7200), "end": NOW - 3600,
            "end_hm": hm(NOW - 3600), "all_day": False, "where": "", "overlaps": [], "now": False, "past": True},
           {"id": "e:c2:1", "conn": "Work", "title": "Stand-up", "start": NOW + 1500, "start_hm": hm(NOW + 1500), "end": NOW + 3300,
            "end_hm": hm(NOW + 3300), "all_day": False, "where": "Room 2", "overlaps": [], "now": False, "past": False},
           {"id": "e:c2:3", "conn": "Work", "title": "Design review", "start": NOW + 18000, "start_hm": hm(NOW + 18000), "end": NOW + 21600,
            "end_hm": hm(NOW + 21600), "all_day": False, "where": "", "overlaps": ["e:c1:1"], "now": False, "past": False},
           {"id": "e:c1:1", "conn": "Home", "title": "Dentist", "start": NOW + 19800, "start_hm": hm(NOW + 19800), "end": NOW + 23400,
            "end_hm": hm(NOW + 23400), "all_day": False, "where": "High Street", "overlaps": ["e:c2:3"], "now": False, "past": False}],
           "errors": []},
       "mail": {"items": [{"id": "m:m1:0.1", "conn": "Personal mail", "from_name": "Sam Ortiz", "from_addr": "sam@friends.example",
                           "subject": "Dinner on Friday?", "t": NOW - 600, "date_hm": hm(NOW - 600), "unread": True, "tier": "person",
                           "why": "you've written to them"}],
                "counts": {"person": 1, "direct": 0, "cc": 3, "fyi": 12}, "errors": ["Work mail"]},
       "tasks": {"overdue": [{"id": "t00000001", "text": "call the garage", "due_hm": "06:30", "due_label": "Today 06:30", "state": "open"}],
                 "today": [{"id": "t00000002", "text": "post the parcel", "due_hm": "17:00", "due_label": "Today 17:00", "state": "open"}],
                 "later": 2, "done_today": 1},
       "projects": {"needs_you": [{"id": "p1", "name": "Heron Yard", "questions": ["Should I merge the branch?"], "wait": ""}],
                    "overnight": [{"id": "p3", "name": "Wren Mill", "did": "3 turns finished", "standing": "tests pass", "last_t": NOW - 3600}],
                    "running": []},
       "results": [], "sources": [{"kind": "calendar", "name": "Work", "in_brief": True, "policy": "allowed", "ok": True}],
       "privacy": "For the spoken brief, subjects, senders and event titles go to Claude; message bodies never."}
ST = {"today_gets": 0, "task_posts": [], "checks": [], "briefed": 0, "model_calls": 0, "reply": "", "use_model": True,
      "flags": [], "prefs_posts": [], "prefs": {"brief_morning": "", "brief_evening": "", "quiet_on": True, "quiet_from": "22:00",
                                                "quiet_to": "07:00", "speak_reminders": True}}


def today_route(rt):
    u = urlparse(rt.request.url)
    q = parse_qs(u.query)
    ST["today_gets"] += 1
    d = json.loads(json.dumps(DOC))
    if q.get("brief"):
        d["brief"] = {"facts": FACTS, "plain": PLAIN, "use_model": ST["use_model"], "withheld": [] if ST["use_model"] else ["Work"]}
    rt.fulfill(status=200, content_type="application/json", body=json.dumps(d))


def check_route(rt):
    d = rt.request.post_data_json or {}
    ST["checks"].append(d.get("reply"))
    good = "40" not in (d.get("reply") or "")
    rt.fulfill(status=200, content_type="application/json",
               body=json.dumps({"ok": good, "why": "" if good else "“40” is not in the facts", "text": d.get("reply") if good else PLAIN}))


def briefed_route(rt):
    ST["briefed"] += 1
    rt.fulfill(status=200, content_type="application/json", body='{"ok":true}')


def task_route(rt):
    d = rt.request.post_data_json or {}
    ST["task_posts"].append(d)
    rt.fulfill(status=200, content_type="application/json", body=json.dumps({"ok": True, "text": "Done: call the garage.", "change": "c00000001"}))


def prefs_route(rt):
    if rt.request.method == "POST":
        d = rt.request.post_data_json or {}
        ST["prefs_posts"].append(d)
        ST["prefs"][d.get("key")] = d.get("value")
    rt.fulfill(status=200, content_type="application/json",
               body=json.dumps({"ok": True, "prefs": ST["prefs"], "loosens": {}, "applies": {}, "choices": {}}))


CONN_STATE = {"ok": True, "leaves_pc": True, "builtins": [], "mode": "auto", "local_tools": False,
              "connections": [{"id": "c2", "kind": "calendar", "name": "Work", "on": True, "in_today": True, "in_brief": True,
                               "policy": "allowed", "cfg": {}, "secret_set": False, "last": {}},
                              {"id": "n1", "kind": "notes", "name": "Notes", "on": True, "in_today": True, "in_brief": True,
                               "policy": "allowed", "cfg": {}, "secret_set": False, "last": {}}]}


def connect_route(rt):
    path = urlparse(rt.request.url).path
    if path == "/connect/flags":
        ST["flags"].append(rt.request.post_data_json or {})
        return rt.fulfill(status=200, content_type="application/json", body='{"ok":true}')
    if path == "/connect/state":
        return rt.fulfill(status=200, content_type="application/json", body=json.dumps(CONN_STATE))
    rt.fulfill(status=200, content_type="application/json", body='{"ok":true}')


def model(rt):
    ST["model_calls"] += 1
    sse = "".join("data: " + json.dumps({"choices": [{"delta": {"content": w + " "}}]}) + "\n\n" for w in ST["reply"].split())
    rt.fulfill(status=200, headers={"Content-Type": "text/event-stream"}, body=sse + "data: [DONE]\n\n")


def stats_route(rt):
    s = make_demo.stats()
    s["today"] = {"seq": 1, "brief_due": 0}
    s["tasks"] = {"seq": 1, "open": 0, "due": 0, "overdue": 0}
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
    own = {"/board": {"projects": [{"id": "p1", "name": "Heron Yard", "state": "needs_you", "questions": ["Should I merge the branch?"],
                                    "folder": "", "summarised": True, "purpose": "A yard", "standing": "Waiting"}], "hours": 24},
           "/term/state": {"ok": True, "seq": 0, "up": True, "sessions": []},
           "/phonelink/state": {"devices": [], "code": "", "settings": {}}, "/channels": {"channels": []},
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
    ctx.route("**/stats*", stats_route)
    ctx.route("**/brain/today?*", today_route)
    ctx.route("**/brain/today", today_route)
    ctx.route("**/brain/today/check", check_route)
    ctx.route("**/brain/today/briefed", briefed_route)
    ctx.route("**/brain/task", task_route)
    ctx.route("**/brain/tasks*", lambda r: r.fulfill(content_type="application/json", body=json.dumps({"seq": 1, "tasks": [], "fired": [], "unsaid": []})))
    ctx.route("**/brain/prefs", prefs_route)
    ctx.route("**/connect/*", connect_route)
    ctx.route("**/v1/chat/completions", model)
    ctx.route("**/brain/context*", lambda r: r.fulfill(content_type="application/json", body=json.dumps({"text": "[LIVE SYSTEM CONTEXT]\n"})))
    for p in ("**/session_send", "**/session_start", "**/term/send", "**/term/answer", "**/term/open", "**/term/close",
              "**/term/notify", "**/phonelink/interrupt", "**/phonelink/lines", "**/brain/turn"):
        ctx.route(p, lambda r: r.fulfill(content_type="application/json", body='{"ok":true}'))


SPY = """() => { window.__spoken=[]; window.__logSeen=[];
  const sp=speak; speak=function(t){ window.__spoken.push(t); return sp.apply(this, arguments); };
  new MutationObserver(()=>{ window.__logSeen.push(document.getElementById('log').textContent); })
    .observe(document.getElementById('log'), {childList:true, subtree:true, characterData:true}); }"""

with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge", headless=True)

    # ================================================================ wide
    ctx = br.new_context(viewport={"width": 1400, "height": 900})
    setup(ctx)
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    PG["page"] = page
    page.goto(BASE + "/", wait_until="domcontentloaded")
    page.wait_for_function("() => typeof deskView === 'function' && typeof CFG !== 'undefined' && CFG && document.getElementById('deskSeg')._on", timeout=40000)
    page.evaluate(SPY)

    tabs = page.evaluate("[...document.querySelectorAll('#deskSeg [role=tab]')].map(b=>[b.textContent,b.getAttribute('aria-selected'),b.getBoundingClientRect().height])")
    # (changed on purpose 1.3, item 4: the Record is the third segment)
    check([t[0] for t in tabs] == ["Today", "Work in progress", "Record"] and tabs[1][1] == "true" and tabs[0][1] == "false",
          f"segmented control: Today | Work in progress | Record, work chosen by default ({tabs})")
    check(all(t[2] >= 44 for t in tabs), "segments are 44 px high")
    st = page.evaluate("[document.getElementById('deskSeg').getAttribute('role'), document.getElementById('todayCard').hidden, "
                       "getComputedStyle(document.getElementById('todayCard')).display, document.getElementById('workCard').hidden]")
    check(st == ["tablist", True, "none", False], f"a tablist; Today hidden until chosen ({st})")
    n0 = ST["today_gets"]
    page.focus("#deskTabWork")
    page.keyboard.press("ArrowLeft")
    check(until(lambda: page.evaluate("document.activeElement.id") == "deskTabToday" and page.is_visible("#todayCard"), 4),
          "arrow keys move between the segments and choose")
    check(page.is_hidden("#workCard"), "Work in progress hidden while Today shows")
    check(until(lambda: ST["today_gets"] > n0 and page.is_visible("#td-next"), 6), "Today is fetched when shown")
    check(page.evaluate("localStorage.getItem('luke.deskView')") == "today", "the choice is remembered (luke.deskView)")
    nxt = page.text_content("#td-next")
    check("Stand-up" in nxt and "Room 2" in nxt and re.search(r"in 2[45] min", nxt), f"Next: title, where, a countdown ({nxt})")
    check("Today" in page.text_content("#todayTitle") and page.text_content("#todayDay") == "Monday 21 December", "heading and the day")
    cal = page.text_content("#td-cal")
    check("Overlaps Dentist" in cal and "Overlaps Design review" in cal, "overlapping events carry an orange note")
    check(page.evaluate("getComputedStyle(document.querySelector('#td-cal .tdwarn')).color") ==
          page.evaluate("(()=>{const e=document.createElement('span'); e.style.color='var(--orange-text)'; document.body.append(e); const c=getComputedStyle(e).color; e.remove(); return c;})()"),
          "the overlap note is --orange-text")
    check(page.evaluate("document.querySelector('#td-cal .tdrow.past .tdtitle').textContent") == "Early sync", "a past event is marked past")
    mail = page.text_content("#td-mail")
    check("Sam Ortiz" in mail and "Dinner on Friday?" in mail and "3 more in CC · 12 newsletters" in mail, f"mail rows and the counts line ({mail})")
    check("Work mail couldn’t be read" in mail, "a mail error is said")
    check(page.get_attribute("#td-mail .tdrow", "title") == "You've written to them.", "why as a tooltip")
    tk = page.text_content("#td-tasks")
    check("call the garage" in tk and "post the parcel" in tk and "2 more on your list · 1 done today" in tk, "tasks: overdue, today, counts")
    check("overdue" in page.get_attribute("#td-tasks .tdrow", "class"), "overdue row marked (--red-text)")
    check("bodies never" in page.text_content("#todayFoot") and "From Work" in page.text_content("#todayFoot"), "footer: privacy and sources")

    page.click("#td-tasks .tdrow.overdue .tdcheck")
    check(until(lambda: any(p.get("op") == "done" and p.get("id") == "t00000001" and p.get("confirmed") is True for p in ST["task_posts"]), 5),
          "the check button posts done for that task")
    until(lambda: not page.evaluate("TODAY.loading"), 3)
    page.fill("#tdAddIn", "call the garage at 5")
    page.press("#tdAddIn", "Enter")
    check(until(lambda: any(p.get("op") == "add" and p.get("text") == "call the garage at 5" and p.get("when") == "call the garage at 5"
                            for p in ST["task_posts"]), 5), "Add posts the words; the server splits the time out")
    check(page.get_attribute("#tdAddIn", "placeholder") == "Add a task or reminder", "the Add field's placeholder")

    pr = page.text_content("#td-proj")
    check("Heron Yard" in pr and "Should I merge the branch?" in pr and "Wren Mill" in pr, "projects: needs you and overnight")
    page.click("#td-proj .tdrow.link")
    check(until(lambda: page.is_visible("#workCard") and page.evaluate("TODAY.view") == "work", 4), "a needs-you row opens Work in progress")
    page.evaluate("deskView('today')")
    check(not page.evaluate("[...document.querySelectorAll('#todayBody *')].some(e=>e.children.length===0 && /<[a-z]/i.test(e.textContent||''))"),
          "no markup ever (textContent only)")

    # the brief
    ST["reply"] = "Good morning, Robin. Stand-up is in 25 minutes, and Heron Yard needs you."
    page.evaluate("briefing(false)")
    check(until(lambda: ST["briefed"] >= 1, 10), "the brief marks itself given (/brain/today/briefed)")
    check(ST["model_calls"] == 1 and ST["checks"][-1].strip() == ST["reply"], "the model's wording is checked by the server")
    last = page.evaluate("[...document.querySelectorAll('#log .msg.assistant .body')].pop().textContent")
    check(last == ST["reply"], f"a faithful reply is shown ({last})")
    check(page.evaluate("document.querySelectorAll('#log .tdbrief').length") == 1 and "Stand-up" in page.text_content("#log .tdbrief"),
          "a brief card is drawn from the day")
    ST["reply"] = "Stand-up is in 40 minutes and Heron Yard needs you."
    page.evaluate("window.__logSeen=[]")
    page.evaluate("briefing(false)")
    check(until(lambda: ST["briefed"] >= 2, 10), "second brief given")
    last = page.evaluate("[...document.querySelectorAll('#log .msg.assistant .body')].pop().textContent")
    check(last == PLAIN, f"an invented number is replaced by the plain brief ({last})")
    check(not any("40 minutes" in s for s in page.evaluate("window.__logSeen")), "the unchecked words were never drawn (silent stream)")
    ST["use_model"] = False
    calls = ST["model_calls"]
    page.evaluate("briefing(false)")
    check(until(lambda: ST["briefed"] >= 3, 10), "third brief given")
    check(ST["model_calls"] == calls, "use_model false never calls the model")
    last = page.evaluate("[...document.querySelectorAll('#log .msg.assistant .body')].pop().textContent")
    check(last == PLAIN, "the plain brief is used whole")

    # settings: brief times and the connection switches
    page.evaluate("openDrawer(true)")
    page.click("#setNav button[data-sec=secReminders]")
    page.wait_for_timeout(500)
    page.fill("#s-briefMorning", "07:30")
    page.dispatch_event("#s-briefMorning", "change")
    check(until(lambda: {"key": "brief_morning", "value": "07:30"} in ST["prefs_posts"], 5), "Morning brief writes brief_morning")
    page.evaluate("const e=document.getElementById('s-briefMorning'); e.value=''; e.dispatchEvent(new Event('change'))")
    check(until(lambda: {"key": "brief_morning", "value": ""} in ST["prefs_posts"], 5), "an empty time turns it off")
    page.evaluate("connLoad()")
    check(until(lambda: page.is_visible("#secConnections .cnconn[data-id=c2] .cnflags"), 6), "a calendar connection has the Today switches")
    check(page.query_selector("#secConnections .cnconn[data-id=n1] .cnflags") is None, "a notes folder does not")
    # (changed on purpose 1.3, item 4: the policy switch is a .cnflag too, outside the Today group)
    labs = page.evaluate("[...document.querySelectorAll('#secConnections .cnconn[data-id=c2] .cnflags .cnflag span')].map(e=>e.textContent)")
    check(labs == ["Show in Today", "Include in the spoken brief"], f"switch labels ({labs})")
    page.click("#secConnections .cnconn[data-id=c2] .cnflag[data-flag=in_brief] .toggle")
    check(until(lambda: {"id": "c2", "in_brief": False} in ST["flags"], 5), "the brief switch posts /connect/flags")
    page.evaluate("openDrawer(false)")

    # reduced motion
    page.emulate_media(reduced_motion="reduce")
    check(page.evaluate("getComputedStyle(document.querySelector('#deskSeg button')).transitionDuration") in ("0s", "0s, 0s"),
          "reduced motion: no transition on the segments")
    check(not errors, f"no page errors ({errors[:3]})")
    ctx.close()

    # ================================================================ narrow (390 px) and the remembered choice
    ctx = br.new_context(viewport={"width": 390, "height": 844})
    setup(ctx)
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    PG["page"] = page
    page.goto(BASE + "/", wait_until="domcontentloaded")
    page.wait_for_function("() => typeof deskView === 'function' && CFG && document.getElementById('deskSeg')._on", timeout=40000)
    names = page.evaluate("[...document.querySelectorAll('#tabBar .tab')].map(t=>t.textContent.trim())")
    check(names == ["Luke", "Today", "Projects", "Sessions", "Settings"], f"tab bar: Today between Luke and Projects ({names})")
    check(page.is_hidden("#deskSeg"), "no segmented control on a narrow window")
    page.click("#tabBar .tab[data-view=today]")
    check(until(lambda: page.is_visible("#td-next"), 6), "the Today tab shows the Today card")
    box = page.evaluate("(()=>{const r=document.getElementById('todayCard').getBoundingClientRect(); return [r.left, r.width]})()")
    check(box[1] >= 340 and page.is_hidden(".conv") and page.is_hidden("#workCard"), f"full width, conversation and the board hidden ({box})")
    check(page.evaluate("document.documentElement.scrollWidth") <= 390, "no sideways scroll")
    page.click("#tabBar .tab[data-view=projects]")
    check(until(lambda: page.is_visible("#workCard") and page.is_hidden("#todayCard"), 4), "Projects shows the board, not Today")
    ht = page.evaluate("document.querySelector('#tabBar .tab[data-view=today]').getBoundingClientRect().height")
    check(ht >= 44, "the Today tab is 44 px or more")
    check(not errors, f"no page errors ({errors[:3]})")
    ctx.close()
    br.close()

print(f"{ok} passed, {len(fails)} failed")
sys.exit(1 if fails else 0)
