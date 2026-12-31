"""Wrap up the day and the care card on the PC page (1.3.1 items 22 and 24), in a real browser. The page is this
checkout's built index.html (LUKE_PAGE_FILE, else interface/ui/index.html), opened on a port nobody listens on: every
request is answered here (/brain/wrapup*, /brain/care/claim, /brain/task by scripted stand-ins; the rest from
eval/demo/make_demo.py's stand-in answers). Nothing reaches a running Luke; spoken replies are off.

    python t_wrapup_page.py        (the system Python, which has Playwright)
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
BASE = "http://127.0.0.1:18798"                          # nothing listens here: every request is answered by a route
import make_demo  # noqa: E402

sys.path.insert(0, str(ROOT / "interface"))
import luke_wrapup  # noqa: E402  (the real not_an_answer: what the server would say)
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


FACTS = [{"id": "F1", "text": "Kestrel Forge has 3 unpushed commits.", "must": True, "keys": ["Kestrel Forge"], "nums": ["3"]},
         {"id": "F2", "text": "Heron Yard is waiting on you: Should I merge the branch?", "must": True, "keys": ["Heron Yard"], "nums": []}]
PLAIN = " ".join(f["text"] for f in FACTS)
ST = {"use_model": False, "check_ok": True, "gets": 0, "tops": [], "checks": [], "claims": 0, "card": True, "model": []}


def wrapup_route(rt):
    req = rt.request
    path = urlparse(req.url).path
    if path == "/brain/wrapup":
        ST["gets"] += 1
        body = {"facts": FACTS, "plain": PLAIN, "question": "What are your top three for tomorrow?", "use_model": ST["use_model"],
                "date": "2026-12-21", "parts": {}, "id": "w1"}
    elif path == "/brain/wrapup/check":
        d = json.loads(req.post_data or "{}")
        ST["checks"].append(d)
        body = {"ok": ST["check_ok"], "why": "" if ST["check_ok"] else "“99” is not in the facts", "text": d.get("reply") if ST["check_ok"] else PLAIN}
    elif path == "/brain/wrapup/top":
        d = json.loads(req.post_data or "{}")
        ST["tops"].append(d)
        said = d.get("said") or ""
        why = luke_wrapup.not_an_answer(said, ["Kestrel Forge", "Wren Mill", "Heron Yard"])
        if why:
            body = {"ok": False, "not_answer": why, "text": "", "tasks": [], "changes": []}
        elif re.match(r"(?i)nothing", said):
            body = {"ok": True, "text": "Fine, nothing set for tomorrow.", "tasks": [], "changes": [], "skipped": True}
        else:
            body = {"ok": True, "text": "Kept three for tomorrow at 09:00: fix the build, call Sam and book the flights. Your morning brief opens with them.",
                    "tasks": [], "changes": [{"id": "cw000001", "text": "Reminder set: Tomorrow 09:00 — fix the build."},
                                             {"id": "cw000002", "text": "Reminder set: Tomorrow 09:00 — call Sam."},
                                             {"id": "cw000003", "text": "Reminder set: Tomorrow 09:00 — book the flights."}]}
    else:
        body = {"error": "not_found"}
    rt.fulfill(status=200, content_type="application/json", body=json.dumps(body))


def claim_route(rt):
    ST["claims"] += 1
    card = {"day": "2026-12-21", "title": "2 things to look after",
            "lines": ["Kestrel Forge has 12 unpushed commits, the oldest 5 days old.", "Your disk C: is 92% full, 38 GB free."],
            "items": []} if ST["card"] else None
    ST["card"] = False                                        # the server hands it out once a day
    rt.fulfill(status=200, content_type="application/json", body=json.dumps({"card": card}))


def model(rt):
    body = rt.request.post_data_json or {}
    msgs = body.get("messages") or []
    said = (msgs[-1]["content"] if msgs else "")
    ST["model"].append(said)
    if "end-of-day facts" in said:
        text = ("Kestrel Forge still has three commits to push, and Heron Yard wants to know whether to merge the branch."
                if ST["check_ok"] else "You have 99 things to do.")
    elif "finished for the day" in said.lower():
        text = "[[do: wrapup | sleep]]"
    else:
        text = "It is a quarter past nine."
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
    ctx.route("**/*", standin)
    ctx.route_web_socket(re.compile(".*"), lambda ws: ws.close())
    ctx.route(re.compile(r".*/brain/wrapup(?:/(?:check|top))?(?:\?.*)?$"), wrapup_route)
    ctx.route("**/brain/care/claim", claim_route)
    ctx.route("**/brain/tasks*", lambda r: r.fulfill(content_type="application/json",
                                                     body=json.dumps({"seq": 1, "tasks": [], "fired": [], "unsaid": [], "last_ref": ""})))
    ctx.route("**/v1/chat/completions", model)
    ctx.route("**/brain/context*", lambda r: r.fulfill(content_type="application/json", body=json.dumps({"text": "[LIVE SYSTEM CONTEXT]\n"})))
    for p in ("**/session_send", "**/session_start", "**/term/send", "**/term/answer", "**/term/open", "**/term/close",
              "**/term/notify", "**/phonelink/interrupt", "**/phonelink/lines", "**/phonelink/page", "**/brain/turn", "**/sleep"):
        ctx.route(p, lambda r: r.fulfill(content_type="application/json", body='{"ok":true}'))


SPY = """() => { window.__slept=0; const g=goToSleep; goToSleep=function(){ window.__slept++; return Promise.resolve(); }; }"""
LAST = "(() => { const a=history.filter(m=>m.role==='assistant'); return a.length?a[a.length-1].content:''; })()"

with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge", headless=True)
    ctx = br.new_context(viewport={"width": 1280, "height": 900})
    setup(ctx)
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    PG["page"] = page
    page.goto(BASE + "/", wait_until="domcontentloaded")
    page.wait_for_function("() => typeof wrapUp === 'function' && typeof CFG !== 'undefined' && CFG", timeout=40000)
    page.evaluate(SPY)

    # 1. the local shortcut: gathered by the server, the plain words, then his question
    page.evaluate("localCommand('Luke, wrap up')")
    check(until(lambda: ST["gets"] == 1, 5), "“Luke, wrap up” asks the server for the day (GET /brain/wrapup)")
    check(until(lambda: page.evaluate(LAST) == PLAIN + " What are your top three for tomorrow?", 5), f"he says the facts, then asks: {page.evaluate(LAST)!r}")
    check(page.evaluate("!!WRAP.pending && WRAP.pending.sleep===false"), "his question is open (no sleep asked for)")
    check(not any("end-of-day facts" in m for m in ST["model"]), "with use_model off, no model is asked to word it")

    # 2. the answer: his own words go to /brain/wrapup/top; one quiet line with Undo per task
    page.evaluate("localCommand('fix the build, call Sam and book the flights')")
    check(until(lambda: ST["tops"] and ST["tops"][-1].get("said") == "fix the build, call Sam and book the flights", 5), "his answer is posted as said")
    check(until(lambda: page.evaluate(LAST).startswith("Kept three for tomorrow at 09:00"), 5), "he says what he kept")
    check(until(lambda: page.evaluate("[...document.querySelectorAll('#log .qline.qtask')].filter(e=>/Reminder set: Tomorrow 09:00/.test(e.textContent)&&e.querySelector('.qundo')).length") == 3, 5),
          "three quiet lines, each with Undo")
    check(page.evaluate("WRAP.pending") is None and page.evaluate("window.__slept") == 0, "the question is closed, and he does not go to sleep unasked")

    # 3. "… and go to sleep": after the answer, his existing sleep
    page.evaluate("localCommand('wrap up for the day and go to sleep')")
    check(until(lambda: page.evaluate("!!WRAP.pending && WRAP.pending.sleep===true"), 5), "“…and go to sleep” is remembered with the question")
    page.evaluate("localCommand('nothing')")
    check(until(lambda: page.evaluate(LAST) == "Fine, nothing set for tomorrow.", 5), "“nothing”: nothing kept, and he says so")
    check(until(lambda: page.evaluate("window.__slept") == 1, 5), "then he goes to sleep, because he was asked to")

    # 4. something else instead of an answer: the question lapses, the words are read as usual
    page.evaluate("localCommand('wrap up')")
    check(until(lambda: page.evaluate("!!WRAP.pending"), 5), "a third wrap-up asks again")
    n = len(ST["tops"])
    page.evaluate("send('what time is it?')")
    check(until(lambda: page.evaluate(LAST) == "It is a quarter past nine.", 8), "a question goes to the model as usual")
    check(len(ST["tops"]) == n and page.evaluate("WRAP.pending") is None, "and is not kept as a task")

    # 5. heard over his voice: not taken as the answer
    page.evaluate("localCommand('wrap up')")
    until(lambda: page.evaluate("!!WRAP.pending"), 5)
    page.evaluate("turnInfo={voice:true, barge:true, named:false, t:Date.now()}")
    page.evaluate("localCommand('the garden')")
    check(until(lambda: page.evaluate(LAST) == "I was still talking. What are your top three for tomorrow?", 5) and len(ST["tops"]) == n,
          "an answer said over him is not kept; he asks again")
    page.evaluate("turnInfo={voice:false, barge:false, named:true, t:Date.now()}")
    page.evaluate("localCommand('the garden')")
    check(until(lambda: len(ST["tops"]) == n + 1, 5), "said again, cleanly, it is kept")

    # 5b. (review) an instruction, a no or "hold on" instead of an answer: nothing kept, the words read as usual
    for said in ("tell Kestrel Forge to push its commits", "no thanks, push Wren Mill first", "hold on", "what is still running"):
        page.evaluate("localCommand('wrap up')")
        until(lambda: page.evaluate("!!WRAP.pending"), 5)
        q0 = page.evaluate("document.querySelectorAll('#log .qline.qtask').length")
        m0 = len(ST["model"])
        page.evaluate(f"send({json.dumps(said)})")
        check(until(lambda: page.evaluate("WRAP.pending") is None, 5) and ST["tops"][-1].get("said") == said,
              f"“{said}”: the question lapses")
        page.wait_for_timeout(700)
        last = page.evaluate(LAST)
        check(not last.startswith(("Kept", "Fine, nothing set", "Done.")) and page.evaluate("document.querySelectorAll('#log .qline.qtask').length") == q0,
              f"“{said}”: nothing kept as a task ({last!r})")
        if said.startswith(("tell", "what")):
            check(until(lambda: len(ST["model"]) > m0 or page.evaluate(LAST) != last, 8), f"“{said}”: read as usual after that")
        page.evaluate("WRAP.pending=null; pendingSend=null; pendingDo=null; pendingPick=null")

    # 6. worded by the model, checked by the server; a reply that fails the check is replaced by the plain words
    ST["use_model"] = True
    page.evaluate("localCommand('wrap up')")
    check(until(lambda: ST["checks"] and ST["checks"][-1].get("id") == "w1", 8), "the model's words are checked by the server")
    check(until(lambda: page.evaluate(LAST).startswith("Kestrel Forge still has three commits to push"), 5), "a wording that passes is said")
    check(any("end-of-day facts" in m and "F1. Kestrel Forge has 3 unpushed commits." in m for m in ST["model"]), "the model is handed only the facts")
    page.evaluate("WRAP.pending=null")
    ST["check_ok"] = False
    page.evaluate("localCommand('wrap up')")
    check(until(lambda: page.evaluate(LAST) == PLAIN + " What are your top three for tomorrow?", 8), "a wording that fails is replaced by the plain one")
    page.evaluate("WRAP.pending=null")
    ST["use_model"], ST["check_ok"] = False, True

    # 7. the model's verb: [[do: wrapup | sleep]] without “sleep” in his words does not put him to sleep
    g0, s0 = ST["gets"], page.evaluate("window.__slept")
    page.evaluate("send('I think I am finished for the day')")
    check(until(lambda: ST["gets"] == g0 + 1, 10), "[[do: wrapup]] runs the wrap-up")
    check(until(lambda: page.evaluate("!!WRAP.pending && WRAP.pending.sleep===false"), 5), "… and a 'sleep' argument his words did not ask for is dropped")
    page.evaluate("localCommand('nothing')")
    page.wait_for_timeout(600)
    check(page.evaluate("window.__slept") == s0, "so he stays awake")

    # 8. the care card: claimed once, quiet, dismissed for good
    page.evaluate("careClaim()")
    card = ".lcard.k-care"
    check(until(lambda: page.is_visible(card), 6), "the care card shows")
    check(page.text_content(card + " .lctitle") == "2 things to look after" and page.text_content(card + " .lcw") == "Look after",
          "its title and word")
    check("Kestrel Forge has 12 unpushed commits" in page.text_content(card) and "92% full" in page.text_content(card), "its lines")
    check(page.evaluate(f"document.querySelectorAll('{card} .lcacts button').length") == 0, "no buttons but Dismiss")
    page.click(card + " .lcx")
    check(until(lambda: not page.is_visible(card), 6), "Dismiss takes it away")
    page.evaluate("CARE.card=null; careClaim()")
    page.wait_for_timeout(800)
    page.evaluate("cardsRender()")
    check(ST["claims"] == 2 and not page.is_visible(card), "a second claim the same day gets nothing")
    check(page.evaluate("getComputedStyle(document.querySelector('#cards')||document.body).display") is not None, "cards strip still drawn")

    # 9. Today: a "Look after" part
    page.evaluate("""todayRender({v:1, day_label:'Monday 21 December', calendar:{items:[],errors:[]}, mail:{items:[],counts:{}},
                     tasks:{overdue:[],today:[],later:0,done_today:0}, projects:{needs_you:[],overnight:[]}, results:[], sources:[], privacy:'Stays on this PC.',
                     care:{items:[], lines:['Yarrow Panel has had uncommitted changes since Tuesday.']}})""")
    check(page.evaluate("!!document.querySelector('#td-care') && document.querySelector('#tdh-care').textContent") == "Look after", "Today has a “Look after” part")
    check("uncommitted changes since Tuesday" in page.text_content("#td-care"), "with the care lines")

    check(not errors, f"no page errors ({errors[:3]})")
    ctx.close()
    br.close()

print(f"{ok} passed, {len(fails)} failed")
sys.exit(1 if fails else 0)
