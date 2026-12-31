"""Voice latency on the PC page (1.3.1), in a real browser, against stand-ins only. The page is this checkout's built
index.html (LUKE_PAGE_FILE, else interface/ui/index.html), opened on a port nobody listens on; every request is
answered here (eval/demo/make_demo.py's stand-in answers, plus the routes below). Spoken replies are off.

  1. What Claude is shown (/brain/context) is asked for while the session text for a named project (/session_detail) is
     fetched, not after it: with each held back 700 ms in the page, the model request leaves about 0.7 s sooner.
  2. A change to the instructions (a note added) asks his server for a Claude process for the new instructions within
     a few seconds (/brain/warm), so the next turn does not start cold; nothing more is asked while nothing changes.

    python t_latency_page.py        (the system Python, which has Playwright)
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
from playwright.sync_api import sync_playwright  # noqa: E402

HOLD_MS = 700
ok, fails, errors = 0, [], []
INIT = """
try{ delete window.BroadcastChannel; }catch(e){}
const s = JSON.parse(localStorage.getItem('luke.settings') || '{}');
Object.assign(s, { voiceOn: false, micOn: false, barge: false, watch: false, askSend: true, brain: true });
localStorage.setItem('luke.settings', JSON.stringify(s));
// Two requests are held back in the page itself (a route handler that sleeps would hold every other request too).
window.__t = {};
const realFetch = window.fetch.bind(window);
window.fetch = async function(u, o){ const url = String(u && u.url || u);
  if (/\\/brain\\/context|\\/session_detail/.test(url)) await new Promise(r => setTimeout(r, %d));
  if (/\\/v1\\/chat\\/completions/.test(url) && window.__t.sent == null) window.__t.sent = performance.now();
  return realFetch(u, o); };
""" % HOLD_MS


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
        PG["page"].wait_for_timeout(100) if PG["page"] else time.sleep(0.1)
    return False


MODEL, WARMS = [], []


def model(rt):
    body = rt.request.post_data_json or {}
    MODEL.append(body)
    sse = "data: " + json.dumps({"choices": [{"delta": {"content": "It is running its tests."}}]}) + "\n\n"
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
           "/projects": {"projects": [{"id": "p-heron", "name": "Heron Yard", "age_s": 60}]},
           "/session_detail": {"age_s": 30, "messages": [{"role": "user", "text": "run the tests"},
                                                         {"role": "assistant", "text": "Running them now."}]},
           "/brain/context": {"text": "[LIVE SYSTEM CONTEXT — stand-in]\n"},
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


def warm_route(rt):
    WARMS.append((time.time(), rt.request.post_data_json or {}))
    rt.fulfill(status=200, content_type="application/json", body='{"ok":true,"started":true}')


with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge", headless=True)
    ctx = br.new_context(viewport={"width": 1280, "height": 900})
    ctx.add_init_script(INIT)
    ctx.route("**/*", standin)
    ctx.route_web_socket(re.compile(".*"), lambda ws: ws.close())
    ctx.route("**/v1/chat/completions", model)
    ctx.route("**/brain/warm", warm_route)
    for p in ("**/brain/turn", "**/phonelink/lines", "**/phonelink/page", "**/session_send", "**/term/notify"):
        ctx.route(p, lambda r: r.fulfill(content_type="application/json", body='{"ok":true}'))
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    PG["page"] = page
    page.goto(BASE + "/", wait_until="domcontentloaded")
    page.wait_for_function("() => typeof send === 'function' && typeof CFG !== 'undefined' && CFG && modelUp", timeout=40000)
    page.evaluate("() => { projects = [{id:'p-heron', name:'Heron Yard', age_s:60}]; }")

    # 1. the context and the session text are fetched side by side
    t0 = page.evaluate("() => { window.__t = {start: performance.now()}; send('How is Heron Yard getting on?'); return window.__t.start; }")
    check(until(lambda: page.evaluate("window.__t.sent != null"), 10), "the model request went out")
    waited = page.evaluate("window.__t.sent - window.__t.start")
    print(f"     from send() to the model request: {waited:.0f} ms (each of the two look-ups held back {HOLD_MS} ms)")
    check(waited < HOLD_MS * 1.6, f"the two look-ups overlap: {waited:.0f} ms, under {HOLD_MS * 1.6:.0f} (one after the other is {2 * HOLD_MS}+)")
    check(until(lambda: len(MODEL) >= 1, 5), "the model was asked")
    last = (MODEL[-1].get("messages") or [{}])[-1].get("content", "") if MODEL else ""
    check("LIVE SYSTEM CONTEXT — stand-in" in last and "WHAT WAS SAID" in last and "Running them now." in last,
          "what the model is shown still holds both: the context and the session's words")
    check(last.rstrip().endswith("How is Heron Yard getting on?"), "the user's words still come last")
    check(t0 > 0, "timing taken")

    # 2. a change to the instructions asks for a process for the new ones within seconds
    until(lambda: len(WARMS) >= 1, 8)                             # the window's own first warm-up
    page.wait_for_timeout(5500)
    n0 = len(WARMS)
    page.wait_for_timeout(5500)
    check(len(WARMS) == n0, f"nothing changes: no more warm-ups ({len(WARMS) - n0} in 5.5 s)")
    page.evaluate("() => { notes.push({text:'Robin takes his tea without sugar (stand-in note)'}); }")
    check(until(lambda: len(WARMS) > n0 and 'without sugar' in (WARMS[-1][1].get('system') or ''), 8),
          "a note added: a warm-up with the new instructions within a few seconds")
    sys_now = page.evaluate("persona()")
    check(bool(WARMS) and WARMS[-1][1].get("system") == sys_now, "it carries exactly the instructions the next turn will send")
    check(not errors, f"no page errors ({errors[:2]})")
    br.close()

print(f"\n{ok} passed, {len(fails)} failed")
sys.exit(1 if fails else 0)
