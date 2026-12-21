"""Tasks and reminders on the PC page (1.3), in a real browser. The page is this checkout's built index.html
(LUKE_PAGE_FILE, else interface/ui/index.html), opened on a port nobody listens on: every request is answered here
(the page's own files from interface/ui, /brain/tasks, /brain/task and /brain/prefs by a scripted stand-in that keeps
its own list, the rest from eval/demo/make_demo.py's stand-in answers). Nothing reaches a running Luke; spoken replies
are off and noticeSay is watched by a spy.

    python t_tasks_page.py        (the system Python, which has Playwright)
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
import make_demo  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

ok, fails, errors = 0, [], []
INIT = """
try{ delete window.BroadcastChannel; }catch(e){}
const s = JSON.parse(localStorage.getItem('luke.settings') || '{}');
Object.assign(s, { voiceOn: false, micOn: false, barge: false, watch: false, askSend: false, brain: true });
localStorage.setItem('luke.settings', JSON.stringify(s)); localStorage.setItem('luke.takeCharge', '1');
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
    """Wait for fn() to hold. The page's own wait (not time.sleep) lets Playwright run the route handlers meanwhile."""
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


# ---------------------------------------------------------------- the stand-in list (what luke_tasks would answer)
NOW = time.time()
ST = {"seq": 1, "tasks": [], "fired": [], "unsaid": [], "posts": [], "prefs": {"speak_reminders": True, "quiet_on": True,
                                                                             "quiet_from": "22:00", "quiet_to": "07:00", "learn": True}}
PREFS_POSTS, ACTS, MODEL_SAID = [], [], []


def task(tid, text, fired=True):
    return {"id": tid, "text": text, "kind": "reminder", "due": NOW, "due_hm": "17:00", "due_label": "Today 17:00", "every": None,
            "state": "open", "overdue": False, "snoozed_until": None, "created": NOW - 600, "done_t": None, "origin": "pc",
            "fired_t": NOW if fired else None}


def fire(t, speak=True, why=""):
    ST["seq"] += 1
    ST["tasks"].append(t)
    ST["fired"].append({"seq": ST["seq"], "t": time.time(), "id": t["id"], "text": t["text"], "line": f"Reminder: {t['text']}.",
                        "speak": speak, "why_quiet": why, "missed": False, "said": False})


def tasks_route(rt):
    req = rt.request
    u = urlparse(req.url)
    if req.method == "GET":
        since = int((parse_qs(u.query).get("since") or ["0"])[0] or 0)
        body = {"seq": ST["seq"], "tasks": ST["tasks"], "fired": [f for f in ST["fired"] if f["seq"] > since],
                "unsaid": [f for f in ST["unsaid"] if not f["said"]], "last_ref": ""}
        return rt.fulfill(status=200, content_type="application/json", body=json.dumps(body))
    d = json.loads(req.post_data or "{}")
    ST["posts"].append(d)
    out = {"ok": True, "text": "Done."}
    t = next((x for x in ST["tasks"] if x["id"] == d.get("id")), None)
    if d.get("op") == "done" and t:
        t.update(state="done", fired_t=None, done_t=time.time())
        out = {"ok": True, "text": f"Done: {t['text']}.", "task": t, "change": "cdone0001"}
    elif d.get("op") == "snooze" and t:
        t.update(fired_t=None, due_label="Today 17:10")
        out = {"ok": True, "text": f"Snoozed: Today 17:10 — {t['text']}.", "task": t, "change": "csnz00001"}
    elif d.get("op") == "undo":
        out = {"ok": True, "text": "Undone: lock the shed is back to Today 17:00."}
    elif d.get("op") == "add":
        out = {"ok": True, "text": "Reminder set: Today 18:00 — call mum.", "task": task("t00000099", "call mum", False), "change": "cadd00001"}
    elif d.get("op") == "ack":
        for f in ST["unsaid"]:
            if f["seq"] == d.get("seq"):
                f["said"] = True
    ST["seq"] += 1
    rt.fulfill(status=200, content_type="application/json", body=json.dumps(out))


def prefs_route(rt):
    req = rt.request
    if req.method == "POST":
        d = json.loads(req.post_data or "{}")
        PREFS_POSTS.append(d)
        ST["prefs"][d.get("key")] = d.get("value")
    rt.fulfill(status=200, content_type="application/json",
               body=json.dumps({"ok": True, "prefs": ST["prefs"], "loosens": {}, "applies": {}, "choices": {}}))


def stats_route(rt):
    s = make_demo.stats()
    s["tasks"] = {"seq": ST["seq"], "open": 0, "due": 0, "overdue": 0}
    rt.fulfill(status=200, content_type="application/json", body=json.dumps(s))


def act_route(rt):
    d = rt.request.post_data_json or {}
    ACTS.append(d)
    out = {"ok": True, "text": "Reminder set: Today 17:00 — call the garage.", "change": "cact00001",
           "task": task("t00000077", "call the garage", False)} if d.get("verb") == "remind" else {"ok": True, "text": "Done."}
    rt.fulfill(status=200, content_type="application/json", body=json.dumps(out))


def model(rt):
    body = rt.request.post_data_json or {}
    msgs = body.get("messages") or []
    said = (msgs[-1]["content"] if msgs else "").split("[The user says:]")[-1].strip().lower()
    MODEL_SAID.append(said)
    text = "[[do: remind | at five | call the garage]]" if "garage" in said else "Good afternoon."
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
    ctx.route("**/*", standin)                                  # first: the routes added after it are tried before it
    ctx.route_web_socket(re.compile(".*"), lambda ws: ws.close())
    ctx.route("**/stats*", stats_route)
    ctx.route("**/brain/tasks*", tasks_route)
    ctx.route("**/brain/task", tasks_route)
    ctx.route("**/brain/prefs", prefs_route)
    ctx.route("**/brain/act", act_route)
    ctx.route("**/v1/chat/completions", model)
    ctx.route("**/brain/context*", lambda r: r.fulfill(content_type="application/json", body=json.dumps({"text": "[LIVE SYSTEM CONTEXT]\n"})))
    for p in ("**/session_send", "**/session_start", "**/term/send", "**/term/answer", "**/term/open", "**/term/close",
              "**/term/notify", "**/phonelink/interrupt", "**/phonelink/lines"):
        ctx.route(p, lambda r: r.fulfill(content_type="application/json", body='{"ok":true}'))


SPY = """() => { window.__said=[]; window.__spoken=[];
  const ns=noticeSay; noticeSay=function(l,s){ window.__said.push(l); return ns(l,s); };
  const sp=speak; speak=function(t){ window.__spoken.push(t); return sp.apply(this, arguments); }; }"""


with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge", headless=True)
    ctx = br.new_context(viewport={"width": 1280, "height": 900})
    setup(ctx)
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    PG["page"] = page
    page.goto(BASE + "/", wait_until="domcontentloaded")
    page.wait_for_function("() => typeof tasksSeen === 'function' && typeof CFG !== 'undefined' && CFG", timeout=40000)
    page.evaluate(SPY)
    check(until(lambda: page.evaluate("TASKS.seq") == 1, 12), "the page reads /stats.tasks.seq")

    # 1. a reminder comes due: a card, and it is said once he is quiet
    fire(task("t00000001", "call the garage"), speak=True)
    card = ".lcard.k-reminder[data-key='r:t00000001']"
    check(until(lambda: page.is_visible(card), 10), "a fired reminder shows a card")
    check(page.get_attribute(card, "role") == "group" and "call the garage" in page.text_content(card + " .lctitle"), "the card: a group titled with the task")
    check("Today 17:00" in page.text_content(card), "the card says when it was due")
    labels = page.evaluate(f"[...document.querySelectorAll(\"{card} .lcacts button\")].map(b=>b.textContent)")
    check(labels == ["Done", "Snooze 10 min", "Later…"], f"its buttons: {labels}")
    hts = page.evaluate(f"[...document.querySelectorAll(\"{card} .lcacts button\")].map(b=>b.getBoundingClientRect().height)")
    check(all(h >= 44 for h in hts), f"buttons are at least 44 px high ({hts})")
    check(until(lambda: "Reminder: call the garage." in page.evaluate("window.__said"), 25), "a speak:true reminder is said (noticeSay)")

    # 2. one that must not be spoken
    fire(task("t00000002", "lock the shed"), speak=False, why="quiet hours")
    card2 = ".lcard.k-reminder[data-key='r:t00000002']"
    check(until(lambda: page.is_visible(card2), 10), "the quiet one shows a card too")
    check("Not spoken: quiet hours" in page.text_content(card2 + " .lcnote"), "the card says why it was not spoken")
    page.wait_for_timeout(4000)
    check("Reminder: lock the shed." not in page.evaluate("window.__said") and
          not any("lock the shed" in s for s in page.evaluate("window.__spoken")), "a speak:false item is never said")

    # 3. Done: posts op done, then one quiet line
    page.click(card + " .lcacts button:has-text('Done')")
    check(until(lambda: any(p.get("op") == "done" and p.get("id") == "t00000001" and p.get("confirmed") is True for p in ST["posts"]), 5),
          "Done posts op done for that task, as his own press")
    check(until(lambda: "· Done" in (page.text_content(card + " .lctitle") or ""), 2) or not page.is_visible(card), "optimistic “· Done” at once")
    check(until(lambda: page.evaluate("[...document.querySelectorAll('#log .qline .qtx')].some(e=>/call the garage — done/.test(e.textContent))"), 8),
          "the card goes and leaves a quiet line “call the garage — done hh:mm”")

    # 4. Snooze 10 min, with Undo on its quiet line
    page.click(card2 + " .lcacts button:has-text('Snooze 10 min')")
    check(until(lambda: any(p.get("op") == "snooze" and p.get("id") == "t00000002" and p.get("minutes") == 10 for p in ST["posts"]), 5),
          "Snooze posts minutes 10")
    sel = "#log .qline.qtask"
    check(until(lambda: page.evaluate(f"[...document.querySelectorAll('{sel}')].some(e=>/Snoozed: Today 17:10/.test(e.textContent))"), 6),
          "a quiet line for the snooze, with Undo")
    page.evaluate(f"[...document.querySelectorAll('{sel}')].find(e=>/Snoozed/.test(e.textContent)).querySelector('.qundo').click()")
    check(until(lambda: any(p.get("op") == "undo" and p.get("id") == "csnz00001" for p in ST["posts"]), 5), "Undo on the quiet line posts undo with its change")
    check(until(lambda: page.evaluate(f"[...document.querySelectorAll('{sel}')].some(e=>/Undone/.test(e.textContent))"), 4), "the line then says it was undone")

    # 5. Later… offers three times
    fire(task("t00000003", "renew the parking permit"), speak=False, why="spoken reminders are off")
    card3 = ".lcard.k-reminder[data-key='r:t00000003']"
    check(until(lambda: page.is_visible(card3), 10), "a third card")
    page.click(card3 + " .lcacts button:has-text('Later…')")
    opts = page.evaluate(f"[...document.querySelectorAll(\"{card3} .lcmenu button\")].map(b=>b.textContent)")
    check(opts == ["In 1 hour", "This evening", "Tomorrow morning"], f"Later… choices: {opts}")
    page.click(card3 + " .lcmenu button:has-text('Tomorrow morning')")
    check(until(lambda: any(p.get("op") == "snooze" and p.get("when") == "tomorrow morning" for p in ST["posts"]), 5), "Later › Tomorrow morning posts the words")

    # 6. what came due while Luke was off: said once, then acknowledged
    ST["seq"] += 1
    ST["unsaid"].append({"seq": ST["seq"], "t": time.time(), "id": "", "text": "feed the cat", "line": "While I was off: feed the cat (18:30).",
                         "speak": True, "why_quiet": "", "missed": True, "said": False})
    check(until(lambda: "While I was off: feed the cat (18:30)." in page.evaluate("window.__said"), 15), "the missed line is said once")
    check(until(lambda: any(p.get("op") == "ack" for p in ST["posts"]), 5), "and acknowledged (ack)")

    # 7. the brain's remind action: carried out, a quiet line with Undo
    page.evaluate("send('remind me at five to call the garage')")
    check(until(lambda: any(a.get("verb") == "remind" and a.get("confirmed") is True for a in ACTS), 10), "[[do: remind]] in his own words goes to /brain/act, confirmed")
    check(until(lambda: page.evaluate("[...document.querySelectorAll('#log .qline.qtask')].some(e=>/Reminder set: Today 17:00 — call the garage/.test(e.textContent))"), 6),
          "a quiet line “Reminder set: …” with Undo")

    # 8. the local shortcut (a local model): his own sentence, posted as an add
    page.evaluate("S.brain=false")
    n = len(ST["posts"])
    page.evaluate("localCommand('remind me to call mum at 6')")
    check(until(lambda: any(p.get("op") == "add" and p.get("text") == "call mum at 6" and p.get("when") == "call mum at 6" and p.get("confirmed") is True
                            for p in ST["posts"][n:]), 5), "“remind me …” posts add with his words")
    page.evaluate("localCommand('add printer paper to my list')")
    check(until(lambda: any(p.get("op") == "add" and p.get("text") == "printer paper" and p.get("when") == "" for p in ST["posts"][n:]), 5),
          "“add … to my list” posts a plain add")
    page.evaluate("S.brain=true")

    # 9. Settings › Reminders
    page.evaluate("openDrawer(true)")
    page.click("#setNav button[data-sec=secReminders]")
    page.wait_for_timeout(600)
    check(page.is_visible("#t-remspeak") and page.is_visible("#s-quietFrom"), "Settings › Reminders shows its rows")
    page.click("#t-remspeak")
    check(until(lambda: {"key": "speak_reminders", "value": False} in PREFS_POSTS, 5), "Speak reminders writes the pref")
    check(until(lambda: page.get_attribute("#t-remspeak", "aria-checked") == "false", 3), "and the switch says it is off")
    page.click("#t-quiet")
    check(until(lambda: {"key": "quiet_on", "value": False} in PREFS_POSTS, 5), "Quiet hours switch writes quiet_on")
    page.fill("#s-quietFrom", "23:15")
    page.dispatch_event("#s-quietFrom", "change")
    check(until(lambda: {"key": "quiet_from", "value": "23:15"} in PREFS_POSTS, 5), "the From field writes quiet_from")
    page.fill("#s-quietTo", "06:45")
    page.dispatch_event("#s-quietTo", "change")
    check(until(lambda: {"key": "quiet_to", "value": "06:45"} in PREFS_POSTS, 5), "the To field writes quiet_to")
    page.wait_for_timeout(500)
    n = len(PREFS_POSTS)
    page.evaluate("const e=document.getElementById('s-quietTo'); e.value=''; e.dispatchEvent(new Event('change'))")
    check(until(lambda: page.get_attribute("#s-quietTo", "aria-invalid") == "true", 3) and len(PREFS_POSTS) == n,
          "an empty time is marked and not saved")
    check("calendar event" in page.text_content("#secReminders"), "the footnote says never during a calendar event")

    check(not errors, f"no page errors ({errors[:3]})")
    ctx.close()
    br.close()

print(f"{ok} passed, {len(fails)} failed")
sys.exit(1 if fails else 0)
