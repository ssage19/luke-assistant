"""Workbench jobs on the PC page (1.3 item 14), in a real browser. The page is this checkout's built index.html
(LUKE_PAGE_FILE, else interface/ui/index.html), opened on a port nobody listens on: every request is answered here
(the page's own files from interface/ui; /brain/workbench* and /brain/today by scripted stand-ins; the rest from
eval/demo/make_demo.py's stand-in answers). Nothing reaches a running Luke and nothing is written.

    python t_workbench_page.py        (the system Python, which has Playwright)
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
BASE = "http://127.0.0.1:18803"                          # nothing listens here: every request is answered by a route
import make_demo  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")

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
DL = "C:\\Users\\Robin\\Downloads"
JOB = {"id": "w1a2b3c", "name": "Budget", "slug": "Budget", "folder": "C:\\Users\\Robin\\LUKE Workbench\\2026-12-21 Budget",
       "created": NOW - 600, "state": "done", "instruction": "Make a monthly budget", "term": "0123456789ab",
       "result": {"t": NOW - 60, "new": ["out/budget.xlsx"], "changed": ["in/statement-nov.csv"]}, "origin": "pc",
       "copied_t": None, "sources": [], "line": "1 new file, 1 changed; waiting for you to copy back", "summary": "1 new file, 1 changed"}
PLAN = [{"from": "out/budget.xlsx", "to": DL + "\\budget.xlsx", "action": "new", "why": "", "size": 20480},
        {"from": "in/statement-nov.csv", "to": DL + "\\statement-nov.csv", "action": "overwrite", "why": "", "size": 312},
        {"from": "out/notes.txt", "to": DL + "\\notes.txt", "action": "skip", "why": "the original changed since it was copied", "size": 12}]
ST = {"jobs": [JOB], "plans": 0, "copyback": [], "open": [], "forget": [], "today_seq": 1}
DOC = {"v": 1, "t": NOW, "date": time.strftime("%Y-%m-%d"), "day_label": "Monday 21 December", "fresh_t": NOW, "next": None,
       "calendar": {"items": [], "errors": []}, "mail": {"items": [], "counts": {}, "errors": []},
       "tasks": {"overdue": [], "today": [], "later": 0, "done_today": 0}, "projects": {"needs_you": [], "overnight": [], "running": []},
       "results": [{"kind": "workbench", "id": JOB["id"], "name": "Budget", "t": NOW - 60, "state": "done",
                    "line": "1 new file, 1 changed", "actions": ["copy_back", "open"]}],
       "sources": [], "privacy": "Stays on this PC."}


def js(rt, obj):
    rt.fulfill(status=200, content_type="application/json", body=json.dumps(obj))


def wb_route(rt):
    path = urlparse(rt.request.url).path
    d = {}
    if rt.request.method == "POST":
        try:
            d = rt.request.post_data_json or {}
        except Exception:  # noqa: BLE001
            d = {}
    if path == "/brain/workbench":
        return js(rt, {"seq": 3, "jobs": ST["jobs"]})
    if path == "/brain/workbench/plan":
        ST["plans"] += 1
        return js(rt, {"ok": True, "plan": PLAN, "hash": "h" * 64})
    if path == "/brain/workbench/copyback":
        ST["copyback"].append(d)
        ST["jobs"] = [dict(JOB, state="copied_back", copied_t=time.time())]
        return js(rt, {"ok": True, "written": 2, "backed_up": 1, "skipped": 1,
                       "text": "Copied 2 files back from “Budget”: 1 new, 1 replaced. What I replaced is kept in C:\\…\\backup. 1 skipped."})
    if path == "/brain/workbench/open":
        ST["open"].append(d)
        return js(rt, {"ok": True, "id": JOB["id"], "term": "0123456789ab"})
    if path == "/brain/workbench/forget":
        ST["forget"].append(d)
        return js(rt, {"ok": True, "text": "I've forgotten “Budget”. Its folder stays at C:\\…"})
    js(rt, {"ok": False})


def stats_route(rt):
    s = make_demo.stats()
    s["today"] = {"seq": ST["today_seq"], "brief_due": 0}
    s["tasks"] = {"seq": 1, "open": 0, "due": 0, "overdue": 0}
    js(rt, s)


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
        a = make_demo.answer(path, parse_qs(u.query), body if isinstance(body, dict) else {})
        if a is None:
            a = {}
    js(rt, a)


def setup(ctx):
    ctx.add_init_script(INIT)
    ctx.route("**/*", standin)
    ctx.route_web_socket(re.compile(".*"), lambda ws: None)
    ctx.route("**/stats*", stats_route)
    ctx.route(re.compile(r".*/brain/workbench(/.*)?$"), wb_route)
    ctx.route("**/brain/today*", lambda r: js(r, DOC))
    ctx.route("**/brain/tasks*", lambda r: js(r, {"seq": 1, "tasks": [], "fired": [], "unsaid": []}))
    for p in ("**/session_send", "**/session_start", "**/term/send", "**/term/answer", "**/term/open", "**/term/close",
              "**/term/notify", "**/phonelink/interrupt", "**/phonelink/lines", "**/brain/turn"):
        ctx.route(p, lambda r: js(r, {"ok": True}))


CARD = "#cards .lcard[data-key='w:w1a2b3c']"

with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge", headless=True)
    ctx = br.new_context(viewport={"width": 1400, "height": 900})
    setup(ctx)
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    PG["page"] = page
    page.goto(BASE + "/", wait_until="domcontentloaded")
    page.wait_for_function("() => typeof wbLoad === 'function' && typeof CFG !== 'undefined' && CFG", timeout=40000)

    # ---------------------------------------------------------------- the card
    check(until(lambda: page.is_visible(CARD), 12), "the result card shows")
    check(page.evaluate(f"document.querySelector(\"{CARD}\").className").find("k-result") >= 0, "kind result")
    check(page.text_content(CARD + " .lcw") == "Result", "word: Result")
    check(page.text_content(CARD + " .lctitle") == "Budget is done", "title: Budget is done")
    check(page.text_content(CARD + " .lcq").startswith("1 new file, 1 changed"), "text: the counts")
    check(page.text_content(CARD + " .lcnote") == "Copies went to the session; Claude Code sends what it reads to Anthropic.", "note")
    btns = page.evaluate(f"[...document.querySelectorAll(\"{CARD} .lcacts button\")].map(b=>b.textContent)")
    check(btns == ["Copy Back…", "Open", "Dismiss"], f"buttons ({btns})")
    check(page.get_attribute(CARD, "aria-label") == "Budget is done", "the card is a named group")
    hs = page.evaluate(f"[...document.querySelectorAll(\"{CARD} .lcacts button\")].map(b=>b.getBoundingClientRect().height)")
    check(min(hs) >= 44, f"buttons are 44 px or more ({hs})")

    # ---------------------------------------------------------------- the sheet
    page.click(CARD + " .lcacts button:has-text('Copy back')")
    check(until(lambda: page.is_visible("#wbSheet"), 5), "Copy back… opens the sheet")
    check(page.get_attribute("#wbSheet", "role") == "dialog" and page.get_attribute("#wbSheet", "aria-modal") == "true", "role dialog, modal")
    check(page.evaluate("document.getElementById(document.getElementById('wbSheet').getAttribute('aria-labelledby')).textContent")
          == "Copy back from “Budget”", "named by its heading")
    items = page.evaluate("[...document.querySelectorAll('#wbSheet .wbitem')].map(li=>[li.querySelector('.wbact').textContent, li.querySelector('.wbto').textContent, li.querySelector('.wbsub').textContent, li.querySelector('.wbsize').textContent])")
    check(len(items) == 3, f"every write listed ({len(items)})")
    check(items[0][:2] == ["New", DL + "\\budget.xlsx"] and items[0][3] == "20 KB", f"a new file ({items[0]})")
    check(items[1][:2] == ["Replace", DL + "\\statement-nov.csv"] and items[1][3] == "312 bytes", f"a replacement ({items[1]})")
    check(items[2][0] == "Skipped" and items[2][2].startswith("The original changed since it was copied"), f"a skip with why ({items[2]})")
    # (changed on purpose 1.3.1 polish: buttons in title case)
    check(page.text_content("#wbGo") == "Copy 2 Files Back", "the one filled button counts the writes")
    check(page.evaluate("document.activeElement.id") == "wbGo", "focus starts on the button")
    page.keyboard.press("Tab")
    check(page.evaluate("document.getElementById('wbSheet').contains(document.activeElement)"), "Tab stays in the sheet (wraps)")
    page.keyboard.press("Shift+Tab")
    page.keyboard.press("Shift+Tab")
    check(page.evaluate("document.getElementById('wbSheet').contains(document.activeElement)"), "Shift+Tab stays in the sheet")
    page.keyboard.press("Escape")
    check(until(lambda: page.query_selector("#wbSheet") is None, 3), "Esc closes the sheet")
    check(page.evaluate("document.activeElement && document.activeElement.textContent") == "Copy Back…", "focus goes back to Copy back…")
    check(not ST["copyback"], "nothing was copied by opening and closing")

    page.click(CARD + " .lcacts button:has-text('Copy back')")
    until(lambda: page.is_visible("#wbGo"), 5)
    page.click("#wbGo")
    check(until(lambda: ST["copyback"], 5), "the button posts copyback")
    check(ST["copyback"][0] == {"id": "w1a2b3c", "hash": "h" * 64}, f"with the plan's hash ({ST['copyback'][0]})")
    check(until(lambda: page.query_selector("#wbSheet") is None, 3), "the sheet closes")
    check(until(lambda: "Copied 2 files back" in (page.text_content("#toast") or ""), 3), "a toast says what was copied")
    check(until(lambda: "Copied 2 files back" in page.text_content("#log"), 3), "and a quiet line in the conversation")
    check(until(lambda: page.query_selector(CARD) is None, 8), "the card goes once the job is copied back")

    # ---------------------------------------------------------------- Today's Results row
    page.evaluate("deskView('today')")
    check(until(lambda: page.is_visible("#td-res"), 6), "Today has a Results section")
    rb = page.evaluate("[...document.querySelectorAll('#td-res .tdacts button')].map(b=>b.textContent)")
    check(rb == ["Copy Back…", "Open", "Forget"], f"Today's row has the same actions ({rb})")
    page.click("#td-res .tdacts button:has-text('Open')")
    check(until(lambda: ST["open"], 4) and ST["open"][0] == {"id": "w1a2b3c"}, "Open posts /brain/workbench/open")
    page.click("#td-res .tdacts button:has-text('Forget')")
    check(page.text_content("#td-res .tdacts button:nth-child(3)") == "Forget? Press again" and not ST["forget"], "Forget asks for a second press")
    page.click("#td-res .tdacts button:nth-child(3)")
    check(until(lambda: ST["forget"], 4), "the second press forgets")
    page.evaluate("deskView('work')")

    # ---------------------------------------------------------------- Dismiss
    ST["jobs"] = [dict(JOB, id="w9f8e7d", name="Letters")]
    page.evaluate("wbLoad()")
    k2 = "#cards .lcard[data-key='w:w9f8e7d']"
    check(until(lambda: page.is_visible(k2), 5), "a second result card")
    page.click(k2 + " .lcacts button:has-text('Dismiss')")
    check(until(lambda: page.query_selector(k2) is None, 6), "Dismiss takes the card away")
    check("w9f8e7d" in page.evaluate("localStorage.getItem('luke.wbDismissed')"), "and remembers it")
    check(not ST["forget"][1:] , "Dismiss forgets nothing on the server")

    # ---------------------------------------------------------------- the voice gate (jobYours, DO_ASK.job)
    a = ["Budget", "Make a monthly budget from these bank statements", "statement-oct.csv", "statement-nov.csv"]
    check(page.evaluate("([a,s]) => jobYours(a, s)", [a, "make a monthly budget from these bank statements, statement-oct and statement-nov"]),
          "files named and the words theirs: no question")
    check(not page.evaluate("([a,s]) => jobYours(a, s)", [a, "make a monthly budget from my bank files"]), "files not named: asks")
    check(page.evaluate("(a) => DO_ASK.job(a)", a) == "Start a workbench job with statement-oct.csv and statement-nov.csv?", "the question")
    check(page.evaluate("BRAIN_VERBS.has('job')"), "job is a brain verb")

    # ---------------------------------------------------------------- reduced motion
    page.emulate_media(reduced_motion="reduce")
    ST["jobs"] = [dict(JOB, id="w5555aa", name="Photos")]
    page.evaluate("wbLoad()")
    until(lambda: page.is_visible("#cards .lcard[data-key='w:w5555aa']"), 5)
    page.click("#cards .lcard[data-key='w:w5555aa'] .lcacts button:has-text('Copy back')")
    until(lambda: page.is_visible("#wbSheet"), 5)
    check(page.evaluate("getComputedStyle(document.getElementById('wbSheet')).animationName") == "none", "reduced motion: the sheet does not slide")
    page.keyboard.press("Escape")
    check(not errors, f"no page errors ({errors[:3]})")
    ctx.close()
    br.close()

print(f"{ok} passed, {len(fails)} failed")
sys.exit(1 if fails else 0)
