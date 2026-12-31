"""A request in several parts on the PC page (1.3.1), in a real browser: up to six actions from one reply, each through
its own gate; several questions asked as one ("These need your yes:") that one yes carries out and a no leaves; parts
that could not be done listed with why; a reply that drew on a connection still asking about one action only; replies
drawn as lists (mdLite) and a list never read out.
The page is this checkout's built index.html (LUKE_PAGE_FILE, else interface/ui/index.html), opened on a port nobody
listens on: every request is answered here (stand-ins for /brain/act, /channels, /session_send; the rest from
eval/demo/make_demo.py). Nothing reaches a running Luke; spoken replies are off (the speaker is fed directly).

    python t_multipart_page.py        (the system Python, which has Playwright)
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
localStorage.setItem('luke.lastBrief', String(Date.now()));
"""
ST = {"acts": [], "sent": [], "n": 0}
CHANNELS = [{"id": "ch-hy", "name": "Heron Yard", "cwd": r"D:\scratch\Heron Yard", "connected_s": 300, "session": "aa11"},
            {"id": "ch-kf", "name": "Kestrel Forge", "cwd": r"D:\scratch\Kestrel Forge", "connected_s": 200, "session": "bb22"}]


def check(c, what):
    global ok
    if c:
        ok += 1
        print("ok   " + what, flush=True)
    else:
        fails.append(what)
        print("FAIL " + what, flush=True)


def until(page, fn, t=6.0):
    end = time.time() + t
    while time.time() < end:
        try:
            if fn():
                return True
        except Exception:  # noqa: BLE001
            pass
        page.wait_for_timeout(100)
    return False


def act_route(rt):
    d = rt.request.post_data_json or {}
    ST["acts"].append(d)
    ST["n"] += 1
    verb, a = d.get("verb"), d.get("args") or []
    if verb in ("task", "remind"):
        what = a[1] if verb == "task" and len(a) > 1 else (a[1] if len(a) > 1 else "")
        body = {"ok": True, "text": f"Added: {what}.", "change": f"c{ST['n']:07d}", "task": {"id": f"t{ST['n']:08x}"}}
    elif verb == "end":
        body = {"ok": True, "text": f"Closed {a[0] if a else ''}."}
    else:
        body = {"ok": True, "text": "Done."}
    rt.fulfill(status=200, content_type="application/json", body=json.dumps(body))


def send_route(rt):
    d = rt.request.post_data_json or {}
    ST["sent"].append(d)
    name = next((c["name"] for c in CHANNELS if c["id"] == d.get("to")), "?")
    rt.fulfill(status=200, content_type="application/json", body=json.dumps({"ok": True, "name": name}))


BOARD = {"projects": [{"id": "hy", "name": "Heron Yard", "state": "done", "questions": [], "folder": CHANNELS[0]["cwd"], "summarised": True},
                      {"id": "kf", "name": "Kestrel Forge", "state": "done", "questions": [], "folder": CHANNELS[1]["cwd"], "summarised": True}],
         "hours": 24}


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
    own = {"/board": BOARD, "/term/state": {"ok": True, "seq": 0, "up": True, "sessions": []},
           "/phonelink/state": {"devices": [], "code": "", "settings": {}}, "/channels": {"channels": CHANNELS},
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


def setup(ctx):
    ctx.add_init_script(INIT)
    ctx.route("**/*", standin)
    ctx.route_web_socket(re.compile(".*"), lambda ws: ws.close())
    ctx.route("**/brain/act", act_route)
    ctx.route("**/session_send", send_route)
    ctx.route("**/v1/chat/completions", lambda r: r.fulfill(status=200, headers={"Content-Type": "text/event-stream"}, body="data: [DONE]\n\n"))
    ctx.route("**/brain/tasks*", lambda r: r.fulfill(content_type="application/json", body=json.dumps({"seq": 1, "tasks": [], "fired": [], "unsaid": []})))
    ctx.route("**/brain/context*", lambda r: r.fulfill(content_type="application/json", body=json.dumps({"text": "[LIVE SYSTEM CONTEXT]\n"})))
    for p in ("**/session_start", "**/term/send", "**/term/answer", "**/term/open", "**/term/close", "**/term/notify",
              "**/phonelink/interrupt", "**/phonelink/lines", "**/phonelink/page", "**/brain/turn", "**/project_activity*"):
        ctx.route(p, lambda r: r.fulfill(content_type="application/json", body='{"ok":true}'))


def reset(page, take=True):
    ST["acts"].clear()
    ST["sent"].clear()
    page.evaluate(f"(()=>{{ dropOpen(); PARTS=null; S.takeCharge={'true' if take else 'false'}; S.askSend=true; $('log').innerHTML=''; history=[]; }})()")


def acts_js(lines):
    return json.dumps([{"verb": v, "args": a} for v, a in lines])


def run(page, lines, said, info=None):
    page.evaluate(f"runActions({acts_js(lines)}, {json.dumps(said)}, false, '', {json.dumps(info or {'voice': False, 'barge': False, 'named': True, 't': 0})})")
    page.wait_for_timeout(400)


def bodies(page):
    return page.evaluate("[...document.querySelectorAll('#log .msg.assistant .body')].map(b=>b.innerText)")


with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge", headless=True)
    ctx = br.new_context(viewport={"width": 1400, "height": 900})
    setup(ctx)
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(BASE + "/", wait_until="domcontentloaded")
    page.wait_for_function("() => typeof runActions === 'function' && typeof CFG !== 'undefined' && CFG && typeof partsEnd === 'function'", timeout=40000)
    page.wait_for_timeout(1500)
    page.evaluate("channels=" + json.dumps(CHANNELS))

    # 1. three list items in his words, Hands-free on: all three added, each with its quiet line and Undo, one sentence said
    reset(page)
    run(page, [("task", ["add", "milk"]), ("task", ["add", "eggs"]), ("task", ["add", "bread"])], "add milk, eggs and bread to my list")
    check(until(page, lambda: len(ST["acts"]) == 3), f"three actions carried out ({len(ST['acts'])})")
    check([a["args"][1] for a in ST["acts"]] == ["milk", "eggs", "bread"] and all(a.get("confirmed") for a in ST["acts"]),
          "each through its own gate, as his own words")
    check(until(page, lambda: page.evaluate("document.querySelectorAll('#log .qline.qtask .qundo').length") == 3), "three quiet lines, each with Undo")
    note = page.evaluate("history.filter(m=>m.note).map(m=>m.content).pop()||''")
    check(note == "Done, all three.", f"one sentence said for the three ({note!r})")
    check(not bodies(page), "no message drawn for it")

    # 2. two tells, Hands-free off: one question for both, no send before the yes
    reset(page, take=False)
    run(page, [("tell", ["Heron Yard", "Run the tests."]), ("tell", ["Kestrel Forge", "Run the tests."])], "tell heron yard and kestrel forge to run the tests")
    check(until(page, lambda: page.evaluate("!!pendingDo && pendingDo.verb==='many'")), "one question waits (pendingDo many)")
    b = bodies(page)
    check(len(b) == 1 and "These need your yes:" in b[0] and "Tell Heron Yard: “Run the tests.”" in b[0] and "Tell Kestrel Forge" in b[0],
          f"both in one question ({b})")
    check(page.evaluate("document.querySelectorAll('#log .msg.assistant .body li').length") == 2, "drawn as a list")
    check(page.evaluate("document.querySelectorAll('#log .askrow .askbtn').length") == 2, "Yes and No buttons")
    check(not ST["sent"], "nothing sent before his yes")
    check(page.evaluate("openQ()") != "", "his question is open (the model sees it; a yes over his voice still needs his name)")
    page.evaluate("localCommand('yes')")
    check(until(page, lambda: len(ST["sent"]) == 2), f"one yes sends both ({ST['sent']})")
    check([s["to"] for s in ST["sent"]] == ["ch-hy", "ch-kf"] and all(s["text"] == "Run the tests." for s in ST["sent"]), "each to its own session, his words")
    check(page.evaluate("pendingDo") is None, "the question is closed")

    # 3. a no leaves them all
    reset(page, take=False)
    run(page, [("tell", ["Heron Yard", "Run the tests."]), ("tell", ["Kestrel Forge", "Run the tests."])], "tell heron yard and kestrel forge to run the tests")
    until(page, lambda: page.evaluate("!!pendingDo"))
    page.evaluate("localCommand('no')")
    page.wait_for_timeout(600)
    check(not ST["sent"] and page.evaluate("pendingDo") is None, "a no sends nothing")

    # 4. the No button, then the Yes button on another question
    reset(page, take=False)
    run(page, [("task", ["add", "caviar"]), ("end", ["Heron Yard"])], "sort those out")
    until(page, lambda: page.evaluate("!!pendingDo && pendingDo.verb==='many'"))
    check(not ST["acts"], f"neither done: not his words, so both asked ({ST['acts']})")
    page.click("#log .askrow .askbtn.yes")
    check(until(page, lambda: len(ST["acts"]) == 2), "the Yes button carries both out")
    check(all(a.get("yes") for a in ST["acts"]), "as confirmed by his yes")
    until(page, lambda: "Closed Heron Yard." in bodies(page)[-1])      # the line comes a moment after the second one is done
    last = bodies(page)[-1]
    check("Closed Heron Yard." in last, f"what was done, said ({last!r})")

    # 5. one part done, one left with why, one asked: one reply that says all three
    reset(page)
    run(page, [("task", ["add", "milk"]), ("tell", ["Tern Quay", "Run the tests."]), ("end", ["Kestrel Forge"])], "add milk to my list and tell tern quay to run the tests")
    until(page, lambda: page.evaluate("!!pendingDo"))
    b = bodies(page)
    txt = b[-1] if b else ""
    check("Not done:" in txt and "Tern Quay" in txt, f"what was left, and why ({txt!r})")
    check("This one needs your yes:" in txt and "Close Kestrel Forge session" in txt, f"what needs his yes ({txt!r})")
    check([a["args"][1] for a in ST["acts"] if a["verb"] == "task"] == ["milk"], "his own part was done")
    sp = page.evaluate("history.filter(m=>m.role==='assistant').pop().content")
    check(page.evaluate("[...document.querySelectorAll('#log .qline.qtask')].length") == 1, "the list change keeps its own line with Undo")

    # 6. seven parts: six done, the seventh left and said
    reset(page)
    items = ["oil", "flour", "rice", "lentils", "salt", "tea", "jam"]
    run(page, [("task", ["add", i]) for i in items], "add " + ", ".join(items) + " to my list")
    check(until(page, lambda: len(ST["acts"]) == 6, 8), f"six carried out ({len(ST['acts'])})")
    page.wait_for_timeout(400)
    check(len(ST["acts"]) == 6 and "jam" not in [a["args"][1] for a in ST["acts"]], "the seventh is not")
    txt = (bodies(page) or [""])[-1]
    check("more than six things" in txt, f"and he says so ({txt!r})")

    # 7. a reply that drew on a connection: one action, asked, nothing else
    reset(page)
    run(page, [("task", ["add", "milk"]), ("task", ["add", "eggs"])], "add milk and eggs to my list",
        {"voice": False, "barge": False, "named": True, "t": 0, "sources": ["Mail"]})
    until(page, lambda: page.evaluate("!!pendingDo"))
    check(not ST["acts"] and page.evaluate("pendingDo.verb") == "task", f"one asked, nothing done ({page.evaluate('pendingDo')})")
    check(len(bodies(page)) == 1, "one question only")

    # 8. a single part goes exactly the old way
    reset(page)
    run(page, [("task", ["add", "milk"])], "add milk to my list")
    check(until(page, lambda: len(ST["acts"]) == 1), "one action")
    note = page.evaluate("history.filter(m=>m.note).map(m=>m.content).pop()||''")
    check(note == "Added: milk.", f"said as before ({note!r})")
    check(page.evaluate("PARTS") is None, "nothing left gathering")

    # 9. replies drawn as a list, as text only
    html = page.evaluate("mdLite('Three things:\\n- call the **garage**\\n- <b>paper</b>\\n- [x](http://evil)')")
    check("<ul><li>call the <b>garage</b></li><li>&lt;b&gt;paper&lt;/b&gt;</li><li>[x](http://evil)</li></ul>" in html, f"bullets, bold, nothing else ({html!r})")
    html = page.evaluate("mdLite('Steps:\\n1. one\\n2. two')")
    check("<ol><li>one</li><li>two</li></ol>" in html, f"a numbered list ({html!r})")
    check("<ol>" not in page.evaluate("mdLite('The answer is\\n42. Done.')"), "a lone number stays text")

    # 10. a list is not read out: the sentence before it is
    said = page.evaluate("""(()=>{ const got=[]; const was=enqueueTTS; enqueueTTS=t=>got.push(t); const v=S.voiceOn, th=throttle.voice; S.voiceOn=true; throttle.voice=true;
      try{ let sp=makeSpeaker(); const a='Four things are on your list.\\n- call the garage\\n- buy printer paper\\n- book the boiler\\n- return the books';
        for(let i=10;i<=a.length;i+=7) sp.feed(a.slice(0,i),false); sp.feed(a,true);
        sp=makeSpeaker(); sp.feed('- one\\n- two\\n- three',true);
        sp=makeSpeaker(); sp.feed('All fine. Nothing waits on you.',true); }
      finally{ enqueueTTS=was; S.voiceOn=v; throttle.voice=th; } return got; })()""")
    check(said[0] == "Four things are on your list." and not any("garage" in s for s in said), f"the sentence only ({said})")
    check("It’s on the screen." in said, "a reply that is only a list says where it is")
    check(any("Nothing waits on you" in s for s in said), "a reply without a list is said in full")

    check(not errors, f"no page errors ({errors[:3]})")

    br.close()

print(f"{ok} passed, {len(fails)} failed")
sys.exit(1 if fails else 0)
