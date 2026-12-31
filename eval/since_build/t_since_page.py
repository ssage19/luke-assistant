"""Since you left on the PC page (1.3.1 item 23), in a real browser. The page is this checkout's built index.html
(LUKE_PAGE_FILE, else interface/ui/index.html), opened on a port nobody listens on: every request is answered here
(the page's own files from interface/ui; /brain/today*, the model's stream by scripted stand-ins; the rest from
eval/demo/make_demo.py). Nothing reaches a running Luke; spoken replies are off.

    python t_since_page.py        (the system Python, which has Playwright)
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


NOW = time.time()
SINCE = {"key": "1766293500.0", "left_t": NOW - 33000, "back_t": NOW, "left_hm": "23:05", "when": "last night",
         "label": "Since you left last night", "acked": False,
         "items": [{"id": "s:p:kf000001", "kind": "stalled", "name": "Kestrel Forge", "project_id": "kf000001",
                    "line": "Stopped partway at 01:10, stopped by the usage limit", "asked": "Run the nightly <b>import</b>",
                    "text": "Since you left last night, Kestrel Forge stopped partway at 01:10.", "t": NOW - 26000, "hm": "01:10", "must": True},
                   {"id": "s:p:hy000001", "kind": "finished", "name": "Heron Yard", "project_id": "hy000001",
                    "line": "Finished at 23:40 after 2 turns", "asked": "", "text": "Heron Yard finished at 23:40 after 2 turns.",
                    "t": NOW - 31000, "hm": "23:40", "must": False},
                   {"id": "s:a:a1", "kind": "did", "name": "Wren Mill", "project_id": "", "line": "Told Wren Mill “run the tests”",
                    "asked": "", "text": "At 23:41, as you'd asked: Told Wren Mill “run the tests”.", "t": NOW - 30900, "hm": "23:41", "must": False}]}
FACTS = [{"id": "F1", "text": SINCE["items"][0]["text"], "must": True, "keys": ["Kestrel Forge"], "nums": ["01:10"]},
         {"id": "F2", "text": SINCE["items"][1]["text"], "must": False, "keys": ["Heron Yard"], "nums": ["23:40", "2"]}]
PLAIN = " ".join(f["text"] for f in FACTS)
DOC = {"v": 1, "t": NOW, "date": time.strftime("%Y-%m-%d"), "day_label": "Monday 21 December", "fresh_t": NOW, "next": None,
       "calendar": {"items": [], "errors": []}, "mail": {"items": [], "counts": {}, "errors": []},
       "tasks": {"overdue": [], "today": [], "later": 0, "done_today": 0},
       "projects": {"needs_you": [], "overnight": [], "running": []}, "results": [], "sources": [], "privacy": "Stays on this PC.",
       "since": SINCE}
ST = {"briefed": [], "acked": False, "model_calls": 0}


def today_route(rt):
    q = parse_qs(urlparse(rt.request.url).query)
    d = json.loads(json.dumps(DOC))
    d["since"]["acked"] = ST["acked"]
    if q.get("brief"):
        d["brief"] = {"facts": [] if ST["acked"] else FACTS, "plain": PLAIN if not ST["acked"] else "Nothing on your calendar today and nothing waiting on you.",
                      "use_model": False, "withheld": [], "since_key": "" if ST["acked"] else SINCE["key"], "id": "b123"}
    rt.fulfill(status=200, content_type="application/json", body=json.dumps(d))


def briefed_route(rt):
    d = rt.request.post_data_json or {}
    ST["briefed"].append(d)
    ST["acked"] = True
    rt.fulfill(status=200, content_type="application/json", body='{"ok":true}')


def model(rt):
    ST["model_calls"] += 1
    rt.fulfill(status=200, headers={"Content-Type": "text/event-stream"}, body="data: [DONE]\n\n")


def stats_route(rt):
    s = make_demo.stats()
    s["today"] = {"seq": 1, "brief_due": 0}
    s["tasks"] = {"seq": 1, "open": 0, "due": 0, "overdue": 0}
    rt.fulfill(status=200, content_type="application/json", body=json.dumps(s))


BOARD = {"projects": [{"id": "kf000001", "name": "Kestrel Forge", "state": "stalled", "questions": [], "folder": "", "summarised": True,
                       "purpose": "A forge", "standing": "Stopped"}], "hours": 24}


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


def setup(ctx):
    ctx.add_init_script(INIT)
    ctx.route("**/*", standin)
    ctx.route_web_socket(re.compile(".*"), lambda ws: ws.close())
    ctx.route("**/stats*", stats_route)
    ctx.route("**/brain/today?*", today_route)
    ctx.route("**/brain/today", today_route)
    ctx.route("**/brain/today/briefed", briefed_route)
    ctx.route("**/brain/today/check", lambda r: r.fulfill(content_type="application/json", body=json.dumps({"ok": False, "text": PLAIN})))
    ctx.route("**/v1/chat/completions", model)
    ctx.route("**/brain/tasks*", lambda r: r.fulfill(content_type="application/json", body=json.dumps({"seq": 1, "tasks": [], "fired": [], "unsaid": []})))
    ctx.route("**/brain/context*", lambda r: r.fulfill(content_type="application/json", body=json.dumps({"text": "[LIVE SYSTEM CONTEXT]\n"})))
    for p in ("**/session_send", "**/session_start", "**/term/send", "**/term/answer", "**/term/open", "**/term/close",
              "**/term/notify", "**/phonelink/interrupt", "**/phonelink/lines", "**/phonelink/page", "**/brain/turn"):
        ctx.route(p, lambda r: r.fulfill(content_type="application/json", body='{"ok":true}'))


with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge", headless=True)
    ctx = br.new_context(viewport={"width": 1400, "height": 900})
    setup(ctx)
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(BASE + "/", wait_until="domcontentloaded")
    page.wait_for_function("() => typeof deskView === 'function' && typeof CFG !== 'undefined' && CFG && document.getElementById('deskSeg')._on", timeout=40000)
    page.evaluate("deskView('today')")
    check(until(page, lambda: page.is_visible("#td-since"), 8), "Today shows the section")
    sec = page.text_content("#td-since")
    check(page.text_content("#tdh-since") == "Since you left last night", f"its heading says when ({page.text_content('#tdh-since')})")
    check("Kestrel Forge" in sec and "Stopped partway at 01:10" in sec and "Heron Yard" in sec and "Finished at 23:40" in sec,
          "one row per project, with its line")
    check("You’d asked: “Run the nightly <b>import</b>”" in sec and page.query_selector("#td-since b") is None,
          "the last thing he asked, as text (never markup)")
    words = page.evaluate("[...document.querySelectorAll('#td-since .tdrunst')].map(e=>e.textContent)")
    check(words == ["Stopped", "Finished", "Done for you"], f"state words, not colour alone ({words})")
    first = page.evaluate("document.querySelector('#td-since .tdsec, #todayBody > section').id")
    check(first == "td-since", f"the section comes first ({first})")
    check(page.evaluate("document.querySelectorAll('#td-since .tdrow.link').length") == 2, "project rows open the project; the record line does not")
    check(page.get_attribute("#td-since .tdrow.link", "aria-label") == "Kestrel Forge: Stopped partway at 01:10, stopped by the usage limit. Open it.",
          "a row's name for screen readers")
    page.click("#td-since .tdrow.link")
    check(until(page, lambda: page.evaluate("TODAY.view") == "work", 4), "a row opens Work in progress")
    page.evaluate("deskView('today')")

    # the brief: opens with the block, posts its id when given (the server then acks the block)
    page.evaluate("briefing(false)")
    check(until(page, lambda: len(ST["briefed"]) >= 1, 10), "the brief is given")
    check(ST["briefed"][0].get("id") == "b123", f"briefed carries the brief's id ({ST['briefed'][0]})")
    last = page.evaluate("[...document.querySelectorAll('#log .msg.assistant .body')].pop().textContent")
    check(last.startswith("Since you left last night, Kestrel Forge"), f"the spoken brief opens with it ({last[:60]})")
    card = page.text_content("#log .tdbrief")
    check("Kestrel Forge" in card and "Heron Yard" in card, "the brief card lists it")
    check(ST["model_calls"] == 0, "use_model false never calls the model")
    page.evaluate("briefing(false)")
    check(until(page, lambda: len(ST["briefed"]) >= 2, 10), "a second brief is given")
    cards = page.evaluate("[...document.querySelectorAll('#log .tdbrief')].map(c=>c.textContent)")
    last = page.evaluate("[...document.querySelectorAll('#log .msg.assistant .body')].pop().textContent")
    check(len(cards) == 2 and "Kestrel Forge" not in cards[1] and "Since you left" not in last, "said once: the next brief leaves it out")
    page.evaluate("todayLoad(false, true)")
    page.wait_for_timeout(500)
    check(page.is_visible("#td-since"), "Today still shows it after it was said")

    # narrow: the Today view
    page.set_viewport_size({"width": 420, "height": 860})
    page.evaluate("showView('today')")
    check(until(page, lambda: page.is_visible("#td-since"), 6), "narrow: the section shows in the Today view")
    w = page.evaluate("[document.documentElement.scrollWidth, innerWidth]")
    check(w[0] <= w[1], f"no sideways scroll ({w})")
    check(not errors, f"no page errors ({errors[:2]})")
    br.close()

print(f"{ok} passed, {len(fails)} failed")
sys.exit(1 if fails else 0)
