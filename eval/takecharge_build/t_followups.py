"""No follow-ups for one instruction (2026-12-16 15:35). The BUILT page (out/index.html, served in place of the real
one) in a headless browser against the running Luke, with the session host's state and every route that would press,
send or ask the model stubbed: nothing real is pressed or sent.
    python t_followups.py
"""
import json
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tests"))
from page_file import page_bytes  # noqa: E402
PAGE = page_bytes(r"D:\LUKE\interface\ui\index.html")      # the real page, built from interface\ui\src (or LUKE_PAGE_FILE)
PROMPT = {"kind": "permission", "title": "Bash command", "command": "git push origin main", "question": "Do you want to proceed?",
          "sure": True, "sig": "sig777", "options": [{"n": 1, "text": "Yes", "label": "Yes"},
                                                     {"n": 2, "text": "Yes, and don't ask again", "label": "Yes, and don't ask again"},
                                                     {"n": 3, "text": "No", "label": "No"}]}
STATE = {"seq": 5, "up": True, "sessions": [
    {"id": "aaaa00000001", "name": "The Anchored", "folder": r"D:\stand-in\The Anchored", "alive": True, "state": "prompt", "prompt": PROMPT},
    {"id": "aaaa00000002", "name": "Yarrow Panel", "folder": r"D:\stand-in\Yarrow Panel", "alive": True, "state": "input", "prompt": None}]}
INIT = """
window.BroadcastChannel = class { constructor() {} postMessage() {} close() {} addEventListener() {} set onmessage(f) {} };
const s = JSON.parse(localStorage.getItem('luke.settings') || '{}');
Object.assign(s, { voiceOn: false, micOn: false, barge: false, watch: false, askSend: false, brain: false });
localStorage.setItem('luke.settings', JSON.stringify(s)); localStorage.setItem('luke.takeCharge', '1');
"""
posted, ok, bad = [], 0, 0


def check(c, what):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    print(("ok   " if c else "FAIL ") + what, flush=True)


def last_luke(page):
    return page.evaluate("() => { const h=history.filter(x=>x.role==='assistant'); return h.length ? h[h.length-1].content : ''; }")


with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge", headless=True)
    ctx = b.new_context(viewport={"width": 1400, "height": 900})
    ctx.add_init_script(INIT)
    page = ctx.new_page()
    page.route("http://127.0.0.1:8750/", lambda r: r.fulfill(content_type="text/html; charset=utf-8", body=PAGE))
    page.route("**/term/state", lambda r: r.fulfill(content_type="application/json", body=json.dumps(STATE)))

    def grab(kind, reply):
        def h(r):
            posted.append((kind, r.request.post_data_json if r.request.method == "POST" else None))
            r.fulfill(content_type="application/json", body=json.dumps(reply))
        return h
    page.route("**/term/answer", grab("press", {"ok": True, "option": {"n": 1, "text": "Yes"}, "cleared": True}))
    page.route("**/session_send", grab("send", {"ok": True, "delivered": True}))
    page.route("**/term/send", grab("send", {"ok": True}))
    page.route("**/v1/chat/completions", grab("model", {}))
    # 2026-12-21: never into the running Luke's phone feed or its turns record
    for path in ("**/phonelink/lines", "**/phonelink/page", "**/brain/turn"):
        page.route(path, lambda r: r.fulfill(content_type="application/json", body='{"ok": true}'))
    page.goto("http://127.0.0.1:8750/", wait_until="domcontentloaded")
    page.wait_for_function("() => typeof TERM !== 'undefined' && TERM.rows && TERM.rows.length === 2 && CFG && CFG.sessionsHosted", timeout=30000)

    # 1. the sentence as typed on 2026-12-16: one turn, the prompt's Yes pressed, no question, no model call
    page.wait_for_timeout(4000)                      # the start-up greeting goes to the model first; not part of this
    posted.clear()
    said = "You cannot give the anchor the permission, whatever it's asking for, just tell it to proceed."
    page.evaluate("t => send(t)", said)
    page.wait_for_timeout(1500)
    print("posted:", posted)
    check(("press", {"id": "aaaa00000001", "sig": "sig777", "n": 1}) in posted, "The Anchored's Yes pressed (option 1, its sig)")
    check(not any(k in ("model", "send") for k, _ in posted), "no model call, nothing typed into the session")
    reply = last_luke(page)
    check("Send it?" not in reply and "The Anchored" in reply, f"one plain line back: {reply[:90]!r}")
    check(not page.evaluate("() => !!pendingSend || !!TERM.perm"), "no question left open")

    # 2. a "Send it?" that is open is confirmed by a yes with a word more ("Yes, proceed.", "yes, perceive.")
    for yes in ("Yes, proceed.", "yes, perceive."):
        posted.clear()
        page.evaluate("() => { pendingSend={id:'host:aaaa00000002', name:'Yarrow Panel', text:'Check the BOM totals.', at:Date.now()}; }")
        page.evaluate("t => send(t)", yes)
        page.wait_for_timeout(1200)
        check(any(k == "send" for k, _ in posted) and not any(k == "model" for k, _ in posted), f"{yes!r} sends it ({[k for k, _ in posted]})")
        check(not page.evaluate("() => !!pendingSend"), f"{yes!r}: nothing asked again")

    # 3. a yes with a change in it is not taken as a yes
    posted.clear()
    page.evaluate("() => { pendingSend={id:'host:aaaa00000002', name:'Yarrow Panel', text:'Check the BOM totals.', at:Date.now()}; }")
    page.evaluate("t => send(t)", "yes but change it to check the shipping")
    page.wait_for_timeout(1200)
    check(not any(k == "send" for k, _ in posted), "'yes but change it…' does not send the old text")
    (HERE / "shots").mkdir(exist_ok=True)
    page.screenshot(path=str(HERE / "shots" / "followups.png"))
    b.close()
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
