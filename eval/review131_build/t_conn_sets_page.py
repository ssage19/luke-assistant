"""1.3.1 review fixes on the PC page, in a real browser: settings changed from a reply.
  1. A reply built on a connection asks about ONE setting, never a list, however its set lines are written (one line
     with k=v; k=v, or several lines), and the question says it came from what Luke read. One yes changes one setting.
  2. A batch of settings from his own words holds at most six (MAX_ACTS); the rest are left and he says so.
  3. Switching off "Tell me when a project needs me" is read back first (it loosens what he hears about).
The page is this checkout's built index.html (LUKE_PAGE_FILE, else interface/ui/index.html), opened on a port nobody
listens on: every request is answered here (stand-ins; the rest from eval/demo/make_demo.py). Nothing reaches a running
Luke; spoken replies are off; setApply is replaced by a recorder, so no real setting or server pref changes.

    python t_conn_sets_page.py        (the system Python, which has Playwright)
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
Object.assign(s, { voiceOn: false, micOn: false, barge: false, watch: false, askSend: true, brain: true });
localStorage.setItem('luke.settings', JSON.stringify(s));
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


def setup(ctx):
    ctx.add_init_script(INIT)
    ctx.route("**/*", standin)
    ctx.route_web_socket(re.compile(".*"), lambda ws: ws.close())
    ctx.route("**/v1/chat/completions", lambda r: r.fulfill(status=200, headers={"Content-Type": "text/event-stream"}, body="data: [DONE]\n\n"))
    ctx.route("**/brain/tasks*", lambda r: r.fulfill(content_type="application/json", body=json.dumps({"seq": 1, "tasks": [], "fired": [], "unsaid": []})))
    ctx.route("**/brain/context*", lambda r: r.fulfill(content_type="application/json", body=json.dumps({"text": "[LIVE SYSTEM CONTEXT]\n"})))
    for p in ("**/brain/act", "**/session_send", "**/session_start", "**/term/send", "**/term/answer", "**/term/open", "**/term/close",
              "**/term/notify", "**/phonelink/interrupt", "**/phonelink/lines", "**/phonelink/page", "**/brain/turn", "**/project_activity*"):
        ctx.route(p, lambda r: r.fulfill(content_type="application/json", body='{"ok":true}'))


def reset(page):
    page.evaluate("""(()=>{ dropOpen(); PARTS=null; S.takeCharge=false; S.askSend=true; S.shareProfile=false; $('log').innerHTML=''; history=[];
      window.APPLIED=[]; setApply=async (r,v)=>{ window.APPLIED.push([r.key, v]); return true; }; })()""")


def run(page, lines, said, sources=None):
    info = {"voice": False, "barge": False, "named": True, "t": 0}
    if sources:
        info["sources"] = sources
    page.evaluate(f"runActions({json.dumps([{'verb': v, 'args': a} for v, a in lines])}, {json.dumps(said)}, false, '', {json.dumps(info)})")
    page.wait_for_timeout(500)


def bodies(page):
    return page.evaluate("[...document.querySelectorAll('#log .msg.assistant .body')].map(b=>b.innerText)")


def applied(page):
    return page.evaluate("window.APPLIED")


with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge", headless=True)
    ctx = br.new_context(viewport={"width": 1400, "height": 900})
    setup(ctx)
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(BASE + "/", wait_until="domcontentloaded")
    page.wait_for_function("() => typeof runActions === 'function' && typeof CFG !== 'undefined' && CFG && typeof settingsMany === 'function'", timeout=40000)
    page.wait_for_timeout(1500)

    # 1. a connection-built reply with one set line of six loosening changes: one setting asked, with where it came from
    reset(page)
    run(page, [("set", ["takeCharge=on; askSend=off; shareProfile=on; away=off; channelEnter=on; watch=off"])],
        "what did that email say", ["Mail"])
    check(until(page, lambda: page.evaluate("!!pendingDo")), "a question waits")
    pd = page.evaluate("pendingDo && {verb:pendingDo.verb, args:pendingDo.args}") or {}
    check(pd.get("verb") == "set" and pd.get("args", [None])[0] == "takeCharge", f"about the first setting only, not a list ({pd})")
    b = bodies(page)
    txt = b[-1] if b else ""
    check(len(b) == 1 and "That came from what I read" in txt, f"one question, saying it came from what he read ({txt!r})")
    check("sharing your profile" not in txt.lower() and "asking before i send" not in txt.lower(), f"no other change in the question ({txt!r})")
    check(not applied(page), "nothing changed before a yes")
    page.evaluate("localCommand('yes')")
    check(until(page, lambda: len(applied(page)) >= 1), "his yes changes it")
    page.wait_for_timeout(400)
    check(applied(page) == [["takeCharge", True]], f"one yes changes one setting ({applied(page)})")

    # 2. the same as six separate set lines: still one setting
    reset(page)
    run(page, [("set", ["takeCharge", "on"]), ("set", ["askSend", "off"]), ("set", ["shareProfile", "on"]),
               ("set", ["away", "off"]), ("set", ["channelEnter", "on"]), ("set", ["watch", "off"])], "read my mail", ["Mail"])
    until(page, lambda: page.evaluate("!!pendingDo"))
    pd = page.evaluate("pendingDo && {verb:pendingDo.verb, args:pendingDo.args}") or {}
    check(pd.get("verb") == "set" and pd.get("args", [None])[0] == "takeCharge", f"separate lines: one setting asked ({pd})")
    check(len(bodies(page)) == 1 and "That came from what I read" in bodies(page)[-1], "one question, with where it came from")
    page.evaluate("localCommand('yes')")
    page.wait_for_timeout(800)
    check(applied(page) == [["takeCharge", True]], f"separate lines: one yes changes one setting ({applied(page)})")

    # 3. a harmless setting from a connection reply is asked too (never done at once), with where it came from
    reset(page)
    run(page, [("set", ["length=detailed; appearance=light"])], "check my calendar", ["Calendar"])
    until(page, lambda: page.evaluate("!!pendingDo"))
    pd = page.evaluate("pendingDo && {verb:pendingDo.verb, args:pendingDo.args}") or {}
    check(pd.get("args", [None])[0] == "length" and not applied(page), f"asked, one setting, nothing done ({pd}, {applied(page)})")
    check("That came from what I read" in ((bodies(page) or [""])[-1]), "says where it came from")

    # 4. eight settings in his own words, none loosening: six done, the rest left and said
    reset(page)
    page.evaluate("S.voiceOn=false; S.barge=false; S.careCard=true; applySettingsUI&&applySettingsUI();")
    run(page, [("set", ["voiceOn=on; barge=on; wake=on; careCard=off; setupCard=off; length=detailed; appearance=light; claudeEffort=high"])],
        "voice on, free conversation on, wake on, care card off, setup card off, detailed length, light appearance, high effort")
    page.wait_for_timeout(800)
    n_applied = len(applied(page))
    plan = page.evaluate("pendingDo && pendingDo.args && pendingDo.args[0]==='*' ? pendingDo.args[1].length : 0")
    check(0 < max(n_applied, plan) <= 6, f"at most six in one go (applied {n_applied}, asked {plan})")
    keys = [k for k, _ in applied(page)] + (page.evaluate("pendingDo && pendingDo.args[0]==='*' ? pendingDo.args[1].map(p=>p[0]) : []") or [])
    check("appearance" not in keys and "claudeEffort" not in keys, f"the seventh and eighth are left ({keys})")
    txt = " ".join(bodies(page))
    check("more than six settings" in txt, f"and he says so ({txt!r})")

    # 5. switching off "Tell me when a project needs me" loosens: read back
    check(page.evaluate("loosens(regOf('watch'), false)") is True and page.evaluate("loosens(regOf('watch'), true)") is False,
          "watch off is read back, watch on is not")
    check("won’t hear when a project needs you" in page.evaluate("setPhrase(regOf('watch'), false)"), "the read-back says why")

    # 6. a setting list waiting among other questions reads as one item, not as a question of its own
    lab = page.evaluate("partLabel({verb:'set', args:['*', [['length','detailed'],['appearance','light']]]})")
    check(lab.startswith("Keep replies detailed") and "Go ahead" not in lab and "I’ll" not in lab, f"the list item for several settings ({lab!r})")

    check(not errors, f"no page errors ({errors[:3]})")
    br.close()

print(f"{ok} passed, {len(fails)} failed")
sys.exit(1 if fails else 0)
