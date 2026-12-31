"""The PC page's inbox (in the Alerts popover since 2026-12-19), in a real (headless) browser against the running Luke, with /phonelink/inbox and the
answer/reply/away routes stubbed (nothing real is answered). Spoken replies and the microphone off; BroadcastChannel
removed so no other Luke window goes to standby.
    python t_pc_inbox.py
"""
import json
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tests"))
from page_file import use_page_file  # noqa: E402

INBOX = {"away": {"on": True}, "items": [
    {"kind": "question", "project_id": "p1", "name": "Yarrow Panel", "questions": ["Order the boards now?"], "ask_id": "q77", "age_s": 900},
    {"kind": "prompt", "session_id": "host:aaaa00000000", "project_id": "p2", "name": "The Anchored", "age_s": 0,
     "prompt": {"kind": "ask", "title": "☐ Style block", "question": "How should we resolve it?", "sure": True, "sig": "abc123",
                "options": [{"n": 1, "label": "Reword our set lines", "desc": "Keep the block", "selected": True},
                            {"n": 2, "label": "Change the style block"}, {"n": 3, "label": "Type something.", "free": True},
                            {"n": 4, "label": "Chat about this", "chat": True}]}}]}
INIT = """
window.BroadcastChannel = class { constructor() {} postMessage() {} close() {} addEventListener() {} set onmessage(f) {} };
const s = JSON.parse(localStorage.getItem('luke.settings') || '{}');
Object.assign(s, { voiceOn: false, micOn: false, barge: false, watch: false });
localStorage.setItem('luke.settings', JSON.stringify(s)); localStorage.setItem('luke.takeCharge', '1');
"""
posted, ok, bad = [], 0, 0


def check(c, what):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    print(("ok   " if c else "FAIL ") + what)


with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge", headless=True)
    ctx = b.new_context(viewport={"width": 1400, "height": 900})
    ctx.add_init_script(INIT)
    page = ctx.new_page()
    use_page_file(page)                                       # LUKE_PAGE_FILE: test that page instead of Luke's own
    page.route("**/phonelink/inbox", lambda r: r.fulfill(content_type="application/json", body=json.dumps(INBOX)))

    def grab(kind, reply):
        def h(r):
            posted.append((kind, r.request.post_data_json))
            r.fulfill(content_type="application/json", body=json.dumps(reply))
        return h
    page.route("**/phonelink/answer", grab("answer", {"ok": True, "chose": "Change the style block"}))
    page.route("**/phonelink/reply", grab("reply", {"ok": True, "text": "Done. I've passed that to Yarrow Panel."}))
    page.route("**/phonelink/away", grab("away", {"ok": True, "on": False}))
    page.goto("http://127.0.0.1:8750/", wait_until="domcontentloaded")
    # changed on purpose (one-row header, 2026-12-19): no inbox strip above the composer; the count is the Alerts badge and
    # the items open in the Alerts popover. Away is a small "Away" control among the header's buttons, shown only while on.
    page.wait_for_function("() => typeof IB !== 'undefined' && IB.items.length === 2", timeout=25000)
    page.evaluate("() => { unseen.clear(); updateBell(); }")      # system alerts of the running Luke are not this test's business
    check(not page.evaluate("() => !!document.querySelector('.composer #inboxBar')"), "no inbox strip above the composer")
    page.wait_for_function("() => !document.getElementById('stAway').hidden", timeout=10000)
    away = page.text_content("#stAway").strip()
    check(page.text_content("#bellBadge") == "2" and away == "Away", f"badge: {page.text_content('#bellBadge')!r}, header: {away!r}")
    page.click("#bellBtn")
    page.wait_for_selector("#alertDrop.open #inboxBar .ibhead", timeout=5000)
    head = page.text_content("#inboxBar .ibhead")
    check("Inbox · 2 waiting" in head and "Away" not in head, f"alerts popover: {head!r}")
    items = page.eval_on_selector_all("#inboxBar .ibitem", "els => els.map(e => e.innerText.replace(/\\s+/g,' '))")
    check(len(items) == 2 and "Order the boards now?" in items[0] and "Style block" in items[1] and "2. Change the style block" in items[1],
          f"items shown: {[i[:70] for i in items]}")
    check("Keep the block" in items[1], "what the screen says under an option is shown with it")
    check("Type something" not in items[1], "the free option is a box, not a button")
    page.screenshot(path=str(HERE / "pc_inbox.png"))
    page.click('#inboxBar .ibopt[data-n="2"]')
    page.wait_for_timeout(400)
    # changed on purpose (1.3.1 audit, I1): an item is found by what it is, not by its place; its buttons no longer carry one
    yarrow, anchored = ("#inboxBar .ibitem:has(.ibname:has-text('%s')) " % n for n in ("Yarrow Panel", "The Anchored"))
    page.fill(yarrow + "input", "Yes, order them.")
    page.press(yarrow + "input", "Enter")
    page.wait_for_timeout(400)
    page.fill(anchored + "input", "Keep both, shorter")
    page.click(anchored + ".ibbtn")
    page.wait_for_timeout(400)
    check(page.evaluate("() => document.getElementById('alertDrop').classList.contains('open')"), "the popover stays open while you answer")
    page.keyboard.press("Escape")
    page.click("#stAway")                                   # was #ibAway in the inbox bar (changed on purpose, 2026-12-18)
    page.wait_for_timeout(600)
    print("posted:", posted)
    check(("answer", {"id": "host:aaaa00000000", "sig": "abc123", "n": 2}) in posted, "option 2 answered with the prompt's sig")
    check(("reply", {"project_id": "p1", "text": "Yes, order them.", "ask_id": "q77"}) in posted, "a reply to Yarrow Panel's question (Enter), naming that question")   # changed on purpose (F1): ask_id
    check(("answer", {"id": "host:aaaa00000000", "sig": "abc123", "n": 3, "text": "Keep both, shorter"}) in posted, "own answer through Type something")
    check(("away", {"on": False}) in posted, "the header's Away control switches it off")
    b.close()
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
