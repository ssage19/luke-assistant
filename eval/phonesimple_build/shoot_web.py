"""Screens of the web phone app for "Simpler phone apps and the message style" (2026-12-19): Luke (top and bottom),
Projects, Sessions, Settings, in Dark and Light, at 390x844, against the stand-in Luke of eval/webapp_build/standin.py
(nothing real is touched). Several cards, a long older reply, a run of quiet lines, Away on.

    python shoot_web.py <label>        (the system Python, which has Playwright)
Writes shots/web-<label>/<screen>-<dark|light>.png (git-ignored).
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "webapp_build"))
import standin  # noqa: E402

LABEL = sys.argv[1] if len(sys.argv) > 1 else "after"
PORT = 18763
P = standin.start(PORT)
import luke_remote  # noqa: E402
from pathlib import Path  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

BASE = f"http://127.0.0.1:{PORT}"
APP = BASE + "/phone/app/"
OUT = os.path.join(HERE, "shots", "web-" + LABEL)
os.makedirs(OUT, exist_ok=True)
luke_remote.AWAY_FILE = Path(standin.TMP) / "luke_away.json"
errors = []

LONG = ('git commit -q -m "Merge the phone apps\' look into one branch" && git log --oneline -3 '
        '&& for w in agent-a agent-b; do git worktree remove --force $w; done')
PERM = {"kind": "permission", "title": "Bash command", "question": "", "command": LONG, "detail": [], "sig": "sig-perm", "sure": True,
        "options": [{"n": 1, "label": "Yes"}, {"n": 2, "label": "Yes, and don't ask again"}, {"n": 3, "label": "No, and tell Claude what to do differently"}]}
HY = {"id": "host:hy1", "name": "Heron Yard", "folder": "Heron Yard", "state": "prompt", "hosted": True, "conv": "b7", "since_s": 10,
      "prompt": PERM, "project_id": "b7c8d9e0", "questions": []}
P.phone_sessions = lambda: [dict(standin.SESSION), dict(HY)]
for pid, name, q in (("c1d2e3f4", "Tern Quay", "Should I push the 47 commits now?"), ("ffff0000", "Osprey Bank", "Can I tag the release?")):
    standin.ROWS.append({"id": pid, "sid": pid[:2], "name": name, "folder": standin.F + "\\" + name, "state": "needs_you", "wait": "",
                         "wait_sure": False, "wants": "", "age_s": 50, "wait_s": 0, "purpose": "A project.", "standing": "Merged the branch.",
                         "questions": [q], "ask_id": "q" + pid, "linked": False, "finished": None})
standin.ROWS.append({"id": "aa11bb22", "sid": "aa", "name": "Wren Mill", "folder": standin.F + "\\Wren Mill", "state": "done", "wait": "",
                     "wait_sure": False, "wants": "", "age_s": 900, "wait_s": 0, "purpose": "A mill.", "standing": "All done.",
                     "questions": [], "ask_id": "", "linked": False, "finished": None})
P._PAGE_PREFS["claudeModel"] = "sonnet"
luke_remote.set_away(on=True)

REPLY_LONG = ("Here is where things stand across your projects this morning.\n\n"
              "Kestrel Forge has two fixes ready for review: the controller's timeout and the panel colour.\n"
              "Heron Yard is rewriting the planner tests and wants to commit and clean up two worktrees.\n"
              "Tern Quay merged its branch and asks whether to push 47 commits.\n"
              "Osprey Bank is ready to tag the release.\n"
              "Wren Mill finished overnight; nothing is waiting there.\n\n"
              "If you only have a minute, the push for Tern Quay is the one thing that blocks other work.")


def feed():
    P.add_feed({"kind": "you", "text": "what needs me this morning?", "via": "phone"}, phone=True)
    P.add_feed({"kind": "luke", "text": REPLY_LONG, "turn": "t1"}, phone=True)
    for name, ev, text in (("Heron Yard", "sent", "Sent to Heron Yard: carry on with the tests"),
                           ("Wren Mill", "finished", "Wren Mill has finished."),
                           ("Kestrel Forge", "opened", "Opened Kestrel Forge's last conversation."),
                           ("Heron Yard", "away", "Away mode is on: risky commands will ask you first.")):
        P.add_feed({"kind": "event", "event": ev, "name": name, "text": text}, phone=True)
    P.add_feed({"kind": "you", "text": "Tell Heron Yard to merge when the tests pass", "via": "phone"}, phone=True)
    P.add_feed({"kind": "luke", "text": "Done. I’ve passed that to Heron Yard.", "turn": "t2"}, phone=True)


with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge", headless=True)
    ctx = br.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=2,
                         user_agent="Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36")
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(APP)
    page.wait_for_selector("#v-pair:not([hidden])")
    code = P.make_code()["code"]
    page.fill("#pairCode", code)
    page.click("#pairBtn")
    page.wait_for_selector("#v-luke:not([hidden])", timeout=10000)
    feed()
    P._BOARD["t"] = 0
    time.sleep(6)

    def tab(t):
        page.evaluate(f"document.querySelector('#tabs button[data-tab={t}]').click()")

    def snap(name, look):
        page.wait_for_timeout(700)
        page.screenshot(path=os.path.join(OUT, f"{name}-{look}.png"))

    for look in ("dark", "light"):
        page.evaluate(f"localStorage.setItem('luke.appearance','{look}'); window.lukeAppearance && window.lukeAppearance('{look}')")
        tab("luke")
        page.wait_for_timeout(1500)
        page.evaluate("window.scrollTo(0,0)")
        snap("luke-top", look)
        page.evaluate("window.scrollTo(0,document.body.scrollHeight)")
        snap("luke-bottom", look)
        tab("board")
        page.wait_for_timeout(1200)
        snap("projects", look)
        tab("sessions")
        page.wait_for_timeout(1500)
        snap("sessions", look)
        page.click("#sessList .srow:has-text('Kestrel Forge'), #inboxList .srow:has-text('Kestrel Forge')")
        page.wait_for_timeout(1500)
        snap("session", look)
        page.evaluate("document.getElementById('sessBack').click()")
        tab("settings")
        page.wait_for_timeout(1500)
        page.evaluate("window.scrollTo(0,0)")
        snap("settings", look)
        page.evaluate("window.scrollTo(0,document.body.scrollHeight)")
        snap("settings-bottom", look)
    br.close()
print("errors:", errors)
print("shots in", OUT)
