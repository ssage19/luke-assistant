"""(Wording expectations changed on purpose 2026-12-18 for the Apple-style redesign: title/sentence case, no font files.)
(Changed on purpose 2026-12-19, "Simpler phone apps and the message style", marked "(2026-12-19)": the header shows only the
logo, an Away chip and the connection when it is not online; cards beyond two wait behind "n more waiting"; session rows
are one line; the inbox group left Sessions; Settings keeps the everyday few on top and the rest under More.)
(Changed on purpose 2026-12-19, "Motion on the phone apps": the pairing code is six boxes in the group #pairCode, filled
through its first box. Added: the boxes advance, go back and take a paste, a fill and a #pair= link; the tab marker slides;
a count pops only when it goes up; the sheet springs; floating labels; the first lists stagger; a fold glides and ends at
its natural height; the header compacts when you read back up; reduced motion leaves only the end states.)
The web phone app in a real browser (Edge, headless, a phone-sized window, a fresh profile) against the stand-in Luke
of standin.py. Pair with a code, talk (typed and held-to-talk with Chrome's fake microphone), see the board and answer a
question in two steps, open a session and answer its prompt card (an option, and "Type something"), type into it,
turn notifications on (the browser's push subscription is a stand-in: headless Edge has no push service), follow a
notification's option button, unpair. No console error, no CSP violation, and no request leaves the stand-in's origin.

    python t_webapp_page.py            (the system Python, which has Playwright)
"""
import base64
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import standin  # noqa: E402

PORT = 18758
P = standin.start(PORT)
P.LIMITS["read"] = 5000                         # (1.3.1) a minute of this suite holds more tab changes than a person makes
standin.stub_connections_and_handoff()          # 1.3 (2026-12-21): the connections list and hand-off are stand-ins here
from cryptography.hazmat.primitives import serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import ec  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

BASE = f"http://127.0.0.1:{PORT}"
APP = BASE + "/phone/app/"
SHOTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shots")
os.makedirs(SHOTS, exist_ok=True)
ok = 0
fails = []


def check(c, what):
    global ok
    if c:
        ok += 1
    else:
        fails.append(what)
        print("FAIL:", what)


ua = ec.generate_private_key(ec.SECP256R1()).public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
b64 = lambda b: base64.urlsafe_b64encode(b).decode().rstrip("=")  # noqa: E731
EP = "https://fcm.googleapis.com/fcm/send/standInEndpoint123456"
PUSH_STUB = """(() => {
  if (!window.PushManager) return;
  let sub = null;
  const mk = () => ({ endpoint: %s, options: { applicationServerKey: window.__askKey || null },
    toJSON() { return { endpoint: %s, expirationTime: null, keys: %s }; }, unsubscribe: async () => { sub = null; return true; } });
  PushManager.prototype.subscribe = async function (o) { window.__askKey = o && o.applicationServerKey; sub = mk(); return sub; };
  PushManager.prototype.getSubscription = async function () { return sub; };
})();""" % (json.dumps(EP), json.dumps(EP), json.dumps({"p256dh": b64(ua), "auth": b64(os.urandom(16))}))

errors, foreign, requests = [], [], []


def until(fn, t=10.0, step=0.1):
    end = time.time() + t
    while time.time() < end:
        try:
            if fn():
                return True
        except Exception:  # noqa: BLE001
            pass
        time.sleep(step)
    return False


with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge", headless=True,
                            args=["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"])
    ctx = br.new_context(viewport={"width": 360, "height": 780}, is_mobile=True, has_touch=True, device_scale_factor=2,
                         user_agent="Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36")
    ctx.grant_permissions(["microphone", "notifications"], origin=BASE)
    ctx.add_init_script(PUSH_STUB)

    def on_req(r):
        requests.append(r.url)
        if not (r.url.startswith(BASE + "/") or r.url.startswith("blob:") or r.url.startswith("data:")):
            foreign.append(r.url)
    ctx.on("request", on_req)
    page = ctx.new_page()
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append("pageerror: " + str(e)))

    # ---------------------------------------------------------------- pair
    page.goto(APP)
    page.wait_for_selector("#v-pair:not([hidden])")
    check(page.is_visible("#pairCode") and page.is_hidden("#tabs"), "pair screen first")
    check(page.input_value("#pairName").startswith("Web — Android"), "a name for the phone")
    # (changed on purpose 2026-12-19, "Motion on the phone apps": the code is six boxes, #pairCode is their group)
    OTP = "#pairCode input"
    otp_vals = lambda: page.evaluate("[...document.querySelectorAll('#pairCode input')].map(i => i.value).join(',')")  # noqa: E731
    otp_at = lambda: page.evaluate("[...document.querySelectorAll('#pairCode input')].indexOf(document.activeElement)")  # noqa: E731
    attrs = page.evaluate("""[...document.querySelectorAll('#pairCode input')].map(i =>
        [i.getAttribute('aria-label'), i.inputMode, i.autocomplete].join('|'))""")
    check(attrs == [f"Digit {i} of 6|numeric|one-time-code" for i in range(1, 7)], f"six boxes, labelled “Digit n of 6”, numeric, one-time-code ({attrs[:2]})")
    check(page.get_attribute("#pairCode", "role") == "group" and page.get_attribute("#pairCode", "aria-labelledby") == "pairCodeLabel",
          "the boxes are one labelled group")
    page.click(OTP + " >> nth=0")
    page.keyboard.type("12")
    check(otp_vals() == "1,2,,,," and otp_at() == 2, f"typing a digit moves to the next box ({otp_vals()}, at {otp_at()})")
    page.keyboard.press("Backspace")
    check(otp_vals() == "1,,,,," and otp_at() == 1, f"Backspace on an empty box goes back and clears it ({otp_vals()}, at {otp_at()})")
    page.keyboard.type("x")
    check(otp_vals() == "1,,,,," and "Digits only" in page.text_content("#pairCodeHint"), "a letter is refused: “Digits only.”")
    page.evaluate("""() => { const i = document.querySelectorAll('#pairCode input')[2], dt = new DataTransfer(); dt.setData('text/plain', '987 654');
        i.dispatchEvent(new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true })); }""")
    check(otp_vals() == "9,8,7,6,5,4" and otp_at() == 5 and "Six digits" in page.text_content("#pairCodeHint"),
          f"a pasted code fills all six boxes ({otp_vals()}, at {otp_at()})")
    page.fill(OTP + " >> nth=0", "000000")                                # what the browser's one-time-code fill does
    check(otp_vals() == "0,0,0,0,0,0", f"a code filled into one box spreads over all six ({otp_vals()})")
    page.click("#pairBtn")
    until(lambda: page.text_content("#pairErr"), 10)          # (wait_for_function evaluates a string: the page's CSP forbids it)
    check("pairing code" in page.text_content("#pairErr").lower() or "no pairing code" in page.text_content("#pairErr").lower(), "no code open: said")
    # the name field's label floats up once it holds words (7)
    fl_y = page.evaluate("getComputedStyle(document.querySelector('#pairName + .fl-l')).transform")
    check(fl_y not in ("none", "") and page.locator("#pairName + .fl-l").text_content() == "Name", f"the Name label floats above the name ({fl_y})")
    page.goto(APP + "#pair=12345")                                         # a link fills the boxes (five digits: not paired)
    check(until(lambda: otp_vals() == "1,2,3,4,5,", 5) and "this has 5" in page.text_content("#pairCodeHint"),
          f"a #pair= link fills the boxes ({otp_vals()})")
    code = P.make_code()["code"]
    page.fill(OTP + " >> nth=0", code)
    page.click("#pairBtn")
    page.wait_for_selector("#v-luke:not([hidden])", timeout=10000)
    tok = page.evaluate("localStorage.getItem('luke.token')")
    dev = P._DB["devices"][-1]
    check(tok and len(tok) == 43 and dev["app_version"] == "web-1" and dev["name"].startswith("Web"), "paired: token kept, device web-1")
    check(page.text_content("#connPlate") == "Online", "Online")
    # (2026-12-19) one mark only: no core emblem beside the logo; online shows nothing; no status line under the logo
    check(page.locator("#core, .core").count() == 0, "no core emblem beside the logo")
    check(page.locator("#connPlate").bounding_box()["width"] <= 1, "online: the connection word is not shown (screen readers still hear it)")
    check(page.locator("#stRow, #stProv, #stFocus").count() == 0 and page.is_hidden("#stAway"), "header: nothing extra when online and away is off")
    check(page.is_hidden("#actPlate") or page.locator("#actPlate").bounding_box()["width"] <= 1, "no “n need you” or state word in the header")

    # ---------------------------------------------------------------- talk (typed)
    page.fill("#sayText", "what needs me")
    page.click("#sayBtn")
    check(until(lambda: standin.REPLY["text"] in page.text_content("#live") or standin.REPLY["text"] in page.text_content("#convo"), 15),
          "Luke's reply streamed in")
    check(until(lambda: "what needs me" in page.text_content("#convo"), 10), "my line from the feed")
    page.screenshot(path=os.path.join(SHOTS, "1-luke.png"), full_page=True)

    # ---------------------------------------------------------------- hold to talk (Chrome's fake microphone: a beep)
    until(lambda: page.text_content("#talkBtn") == "Hold to Talk", 15)
    n_stt = standin.CALLS["stt"]
    box = page.locator("#talkBtn").bounding_box()
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    page.mouse.down()
    until(lambda: page.text_content("#talkBtn") == "Release to Send", 5)
    check(page.text_content("#actPlate") == "Listening", "Listening while held")
    time.sleep(1.6)
    page.mouse.up()
    check(until(lambda: standin.CALLS["stt"] == n_stt + 1, 10), "recording sent to /phone/voice and accepted (16 kHz mono 16-bit WAV)")
    vb = standin.CALLS["voice_bytes"]
    check(16000 * 2 * 1.0 < vb - 44 < 16000 * 2 * 2.2, f"about 1.6 s of 16 kHz audio ({vb} bytes)")
    check(until(lambda: "what needs me" in page.text_content("#live"), 10), "HEARD line shown")
    until(lambda: page.text_content("#talkBtn") == "Hold to Talk", 15)
    # a tap is not a recording
    n_stt = standin.CALLS["stt"]
    box = page.locator("#talkBtn").bounding_box()
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    page.mouse.down(); time.sleep(0.1); page.mouse.up()
    check(until(lambda: "Hold the button" in page.text_content("#toast"), 5) and standin.CALLS["stt"] == n_stt,
          f"a tap sends nothing (toast {page.text_content('#toast')!r}, talk {page.text_content('#talkBtn')!r})")

    # ---------------------------------------------------------------- motion (2026-12-19): the tab marker slides, a count pops
    mark_tf = lambda: page.evaluate("getComputedStyle(document.getElementById('tabMark')).transform")  # noqa: E731
    tf_luke = mark_tf()
    check(page.evaluate("getComputedStyle(document.getElementById('tabMark')).transitionDuration") == "0.3s", "the tab marker moves with a 0.3 s transition")
    check(until(lambda: page.text_content("#boardCount") == "1", 8) and int(page.get_attribute("#boardCount", "data-pops") or 0) >= 1,
          "a tab count that goes up pops (data-pops counts the pops)")
    page.click("#tabs button[data-tab=board]")
    page.wait_for_timeout(80)
    tf_mid = mark_tf()
    page.wait_for_timeout(450)
    tf_board = mark_tf()
    check(tf_luke != tf_board and tf_mid not in (tf_luke, tf_board), f"the marker slides from Luke to Projects ({tf_luke} -> {tf_mid} -> {tf_board})")
    tx = lambda tf: float(tf.split(",")[4]) if tf.startswith("matrix(") else 0.0  # noqa: E731
    # (changed on purpose 1.3: Today is the second tab, so Projects is the third of five: two fifths of 360 px along)
    check(abs(tx(tf_board) - 144) < 2, f"it ends under Projects, two fifths of the bar along ({tx(tf_board)})")

    # ---------------------------------------------------------------- the board: two-step answer
    page.wait_for_selector("#boardList .prow")
    check("Kestrel Forge" in page.text_content("#boardList") and "Needs you" in page.text_content("#boardList"), "board row")
    check(page.text_content("#boardCount") == "1", "count on the BOARD tab")
    page.click("#p-a1b2c3d4 .head")
    # (changed on purpose 2026-12-18: a yes-or-no question has Yes / No / Reply…; Reply… is the two-step answer)
    check([b.text_content() for b in page.locator("#p-a1b2c3d4 .q button").all()] == ["Yes", "No", "Reply…"], "Yes / No / Reply… on a yes-or-no question")
    page.click("#p-a1b2c3d4 .q button:has-text('Reply')")
    page.wait_for_selector("#answerPanel:not([hidden]) #ansText")
    # (2026-12-19, 6 and 7) the sheet springs in (a small overshoot, then settles); its box has a floating label
    check(page.evaluate("getComputedStyle(document.querySelector('#answerPanel .sheet')).animationName") == "sheet-spring", "the answer sheet springs in")
    check(page.locator("#answerPanel label.fl .fl-l").text_content() == "Your answer"
          and page.evaluate("document.getElementById('ansText').labels[0].textContent") == "Your answer", "“Your answer” is the box's floating label")
    page.fill("#ansText", "Yes, make both fixes.")
    page.click("#answerPanel button:has-text('REVIEW')")
    page.wait_for_selector("#answerPanel .exact")
    check(page.text_content("#answerPanel .exact") == "Yes, make both fixes." and not standin.CALLS["send"], "review shows the exact text; nothing sent yet")
    page.screenshot(path=os.path.join(SHOTS, "2-review.png"))
    page.click("#answerPanel button:has-text('SEND')")
    page.wait_for_selector("#answerPanel :text('DELIVERED TO')")
    check(standin.CALLS["send"] == [("ch1", "Yes, make both fixes.")], f"delivered once {standin.CALLS['send']}")
    page.click("#answerPanel button:has-text('DONE')")

    # ---------------------------------------------------------------- live cards, answers, summary, status, history (2026-12-18)
    import luke_projects
    import luke_remote
    from pathlib import Path as _P
    luke_remote.AWAY_FILE = _P(standin.TMP) / "luke_away.json"          # never the real away file
    LONG = ('git commit -q -m "Merge the phone apps\' look into one branch" && git log --oneline -3 '
            '&& for w in agent-a agent-b; do git worktree remove --force $w; done')
    PERM = {"kind": "permission", "title": "Bash command", "question": "", "command": LONG, "detail": [], "sig": "sig-perm", "sure": True,
            "options": [{"n": 1, "label": "Yes"}, {"n": 2, "label": "Yes, and don't ask again for git commit commands"},
                        {"n": 3, "label": "No, and tell Claude what to do differently"}]}
    HY = {"id": "host:hy1", "name": "Heron Yard", "folder": "Heron Yard", "state": "prompt", "hosted": True, "conv": "b7", "since_s": 10,
          "prompt": PERM, "project_id": "b7c8d9e0", "questions": []}
    calls = {"answer": [], "reply": [], "asked": []}      # asked: the ask_id each reply carried (1.3.1)
    after_answer = []                                     # prompts that come up right behind the one just answered (1.3.1)
    real_sessions, real_answer, real_reply = P.phone_sessions, P.phone_session_answer, luke_remote.reply
    P.phone_sessions = lambda: [dict(standin.SESSION), dict(HY)]

    def answer2(dev, d, watch=True):
        if d.get("id") != "host:hy1":
            return real_answer(dev, d, watch)
        calls["answer"].append((d.get("id"), d.get("sig"), d.get("n")))
        if d.get("sig") == "sig-moved":
            return 409, {"error": "changed", "message": "The question on its screen has changed. Look again."}
        HY["state"], HY["prompt"] = ("prompt", after_answer.pop(0)) if after_answer else ("working", None)
        return 200, {"ok": True, "name": "Heron Yard", "cleared": True, "chose": "Yes"}
    P.phone_session_answer = answer2

    def reply2(dev, d):
        calls["reply"].append((d.get("project_id"), d.get("text")))
        calls["asked"].append(d.get("ask_id"))               # None: the field was not sent at all (only an older app does that)
        if d.get("project_id") == "ffff0000":
            return 409, {"error": "not_linked", "message": "Osprey Bank did not take it."}
        row = next((r for r in standin.ROWS if r["id"] == d.get("project_id")), {})
        if d.get("ask_id") and d["ask_id"] != row.get("ask_id"):          # as luke_remote.reply does (1.3.1)
            frozen.clear()
            P._BOARD["t"] = 0
            return 409, {"error": "stale", "message": STALE}
        if undelivered:                                                    # the words went nowhere (1.3.1, second round)
            return 409, {"error": "not_sent", "message": undelivered[0]}
        return 200, {"ok": True, "text": "Done. I’ve passed that to Tern Quay."}
    undelivered = []
    luke_remote.reply = reply2
    STALE = "That question has changed. Look at it again before you answer."
    # (1.3.1) while this holds rows, the board the phone reads is this older copy: the question changes behind its back
    frozen = []
    real_board = luke_projects.board
    luke_projects.board = lambda hours=24, use_claude=False: {"projects": [dict(r) for r in frozen]} if frozen else real_board(hours, use_claude)
    standin.ROWS.append({"id": "c1d2e3f4", "sid": "c1", "name": "Tern Quay", "folder": standin.F + r"\Tern Quay", "state": "needs_you", "wait": "",
                         "wait_sure": False, "wants": "", "age_s": 50, "wait_s": 0, "purpose": "Quay works.", "standing": "Merged the branch.",
                         "questions": ["Should I push the 47 commits now?"], "ask_id": "q1", "linked": False, "finished": None})
    standin.ROWS.append({"id": "d1e2f3a4", "sid": "d1", "name": "Wren Mill", "folder": standin.F + r"\Wren Mill", "state": "needs_you", "wait": "",
                         "wait_sure": False, "wants": "", "age_s": 60, "wait_s": 0, "purpose": "A mill.", "standing": "All done.",
                         "questions": ["Nothing is waiting on you."], "ask_id": "q2", "linked": False, "finished": None})
    standin.ROWS.append({"id": "ffff0000", "sid": "ff", "name": "Osprey Bank", "folder": standin.F + r"\Osprey Bank", "state": "needs_you", "wait": "",
                         "wait_sure": False, "wants": "", "age_s": 70, "wait_s": 0, "purpose": "A bank.", "standing": "Waiting.",
                         "questions": ["Can I tag the release?"], "ask_id": "q3", "linked": False, "finished": None})
    P._PAGE_PREFS["claudeModel"] = "sonnet"
    dev_id = P._DB["devices"][-1]["device_id"]
    P._FOCUS[dev_id] = {"project_id": "b7c8d9e0", "t": time.time()}
    luke_remote.set_away(on=True)
    # the feed: a line from two days ago, a phone line, a long "sent" line, a usage line, and notices the cards cover
    old = P.add_feed({"kind": "you", "text": "An old question from two days ago", "via": "pc"})
    old["t"] = time.time() - 2 * 86400
    P.add_feed({"kind": "you", "text": "Tell Heron Yard to merge", "via": "phone"}, phone=True)
    P.add_feed({"kind": "event", "event": "sent", "name": "Heron Yard", "project_id": "b7c8d9e0",
                "text": "Sent to Heron Yard: " + LONG}, phone=True)
    P.add_feed({"kind": "event", "event": "limit", "name": "Heron Yard", "text": "You've used 90% of your weekly limit · resets Mon 9:00"}, phone=True)
    P.add_feed({"kind": "event", "event": "needs_you", "name": "Tern Quay", "project_id": "c1d2e3f4", "text": "Tern Quay has a question: “Should I push?”"}, phone=True)
    P._BOARD["t"] = 0
    page.click("#tabs button[data-tab=luke]")
    check(until(lambda: page.locator("#cards .lcard").count() >= 4, 12), f"live cards at the top of the Luke tab ({page.locator('#cards .lcard').count()})")
    cards = lambda: page.text_content("#cards")
    check("Heron Yard wants to run three commands" in cards(), "permission card: “Heron Yard wants to run three commands”")
    check(page.locator("#cards .k-perm .lccmds li[value]").count() == 3, "its commands one line each")
    # changed on purpose (round 3): the first and the last command shown, those between behind "+n more" (the last was hidden)
    check(page.locator("#cards .k-perm .lccmds li[value]:visible").count() == 2 and page.text_content("#cards .k-perm .lcmore") == "+1 more", "first and last command shown, “+1 more”")
    page.click("#cards .k-perm .lcmore")
    check(page.locator("#cards .k-perm .lccmds li[value]:visible").count() == 3, "“+1 more” shows the one between")
    # (2026-12-19) at most two cards shown whole; the rest behind "n more waiting"
    n_cards = page.locator("#cards .lcard").count()
    check(page.locator("#cards .lcard:visible").count() == 2 and page.text_content("#cardsMore") == f"{n_cards - 2} more waiting",
          f"two cards shown, “{n_cards - 2} more waiting”")
    page.click("#cardsMore")
    check(page.locator("#cards .lcard:visible").count() == n_cards and page.get_attribute("#cardsMore", "aria-expanded") == "true", "“n more waiting” opens the rest")
    one_line = page.evaluate("[...document.querySelectorAll('#cards .k-perm .lccmds li')].every(li => li.getBoundingClientRect().height < 40)")
    check(one_line, "each command is one line (long ones cut, with More)")
    check([b.text_content() for b in page.locator("#cards .k-perm .lcacts button").all()] == ["Allow", "Deny", "Open"], "Allow / Deny / Open")
    ask_btns = [b.text_content() for b in page.locator("#cards .k-ask .lcacts button").all()]
    check(ask_btns == ["Amber", "Green", "Reply…", "Open"], f"a question from the session: its options as buttons, Reply… for its own words ({ask_btns})")
    check("Tern Quay is asking" in cards() and [b.text_content() for b in page.locator("#cards .k-question .lcacts button").all()][:3] == ["Yes", "No", "Reply…"],
          "a yes-or-no question from the board: Yes / No / Reply…")
    check("Wren Mill" not in cards(), "“Nothing is waiting on you.” makes no card")
    check("near its usage limit" in cards(), "the account's usage is a card (once, no session named)")
    convo = lambda: page.text_content("#convo")
    check("Should I push?" not in convo() and "90% of your weekly" not in convo() and page.locator("#convo .msg.event").count() == 0,
          "notices a card covers are not drawn as feed bubbles")
    page.screenshot(path=os.path.join(SHOTS, "5-cards-dark.png"), full_page=True)
    # header status
    # (2026-12-19) the header: only the Away chip; no provider, no project in focus
    check(until(lambda: page.is_visible("#stAway"), 8) and page.text_content("#stAway") == "Away", "header: the Away chip while away is on")
    check("via Claude" not in page.text_content("#bar") and "About Heron Yard" not in page.text_content("#bar"), "header: no provider, no focus")
    # Allow: optimistic, then a quiet line when the card goes
    page.click("#cards .k-perm button:has-text('Allow')")
    check(until(lambda: "· Answered" in cards(), 1.0), "Allow: “· Answered” at once")
    check(until(lambda: calls["answer"][-1:] == [("host:hy1", "sig-perm", 1)], 5), "Allow pressed option 1 with the shown sig")
    check(until(lambda: "Heron Yard wants" not in cards() and "Heron Yard — allowed" in convo(), 12), "the card goes and leaves one quiet line")
    # a refused press corrects itself (the stand-in refuses this sig, as Luke does when the screen moved on)
    HY.update(state="prompt", prompt=dict(PERM, sig="sig-moved"))
    check(until(lambda: "Heron Yard wants" in cards(), 10), "a new prompt: a new card")
    page.click("#cards .k-perm button:has-text('Deny')")
    check(until(lambda: calls["answer"][-1:] == [("host:hy1", "sig-moved", 3)], 5), "Deny pressed the last “No” option")
    check(until(lambda: "nothing was pressed" in page.text_content("#toast") and "· Answered" not in page.text_content("#cards .k-perm"), 6),
          "refused: the card goes back and says so")
    HY.update(state="working", prompt=None)
    # Yes on a board question
    page.click("#cards .k-question button:has-text('Yes')")
    check(until(lambda: calls["reply"][-1:] == [("c1d2e3f4", "Yes.")], 5), "Yes went to Tern Quay as a reply")
    check(calls["asked"][-1:] == ["q1"], f"…with the question it answers ({calls['asked'][-1:]})")
    # a notification's No (the service worker opens #board=…&reply=no&ask=…): answered while that question stands
    # changed on purpose (2026-12-19, security fixes L1): the link asks for one confirming tap, and needs the question's id
    n_rep = len(calls["reply"])
    page.evaluate("() => { window.__ans = false; window.__asked = []; window.confirm = m => (window.__asked.push(m), window.__ans); }")
    page.goto(APP + "#board=c1d2e3f4&reply=no&ask=q1")
    asked = lambda: page.evaluate("() => window.__asked || []")  # noqa: E731
    check(until(lambda: asked(), 6) and "Tern Quay" in asked()[0] and len(calls["reply"]) == n_rep, f"a notification's No asks first; declined, nothing goes ({asked()})")
    page.goto(APP + "#board=c1d2e3f4&reply=no")
    check(until(lambda: "question has changed" in page.text_content("#toast"), 6) and len(calls["reply"]) == n_rep, "a link without the question's id answers nothing")
    page.evaluate("() => { window.__ans = true; }")
    page.goto(APP + "#board=c1d2e3f4&reply=no&ask=q1")
    check(until(lambda: calls["reply"][-1:] == [("c1d2e3f4", "No.")] and len(calls["reply"]) == n_rep + 1, 8), "a notification's No answers Tern Quay")
    check(calls["asked"][-1:] == ["q1"], f"…naming the question the notification showed ({calls['asked'][-1:]})")
    check("reply=" not in page.evaluate("location.hash"), "the answer is not left in the address")
    page.goto(APP + "#board=c1d2e3f4&reply=yes&ask=old")
    check(until(lambda: "question has changed" in page.text_content("#toast"), 6) and len(calls["reply"]) == n_rep + 1, "a stale notification answers nothing")
    # Projects: Yes / No / Reply…, and a failed Yes goes back
    page.click("#tabs button[data-tab=board]")
    page.wait_for_selector("#p-ffff0000")
    page.click("#p-ffff0000 .head")
    page.click("#p-ffff0000 .q button:has-text('No')")
    check(until(lambda: calls["reply"][-1:] == [("ffff0000", "No.")], 5), "No on a Projects row")
    check(calls["asked"][-1:] == ["q3"], f"…with that row's question ({calls['asked'][-1:]})")
    # (changed on purpose 1.3.1: Luke's own reason is shown; it said "I can't reach Osprey Bank" whatever had happened)
    check(until(lambda: page.text_content("#toast") == "Osprey Bank did not take it." and page.locator("#p-ffff0000 .q button:has-text('Yes')").count() == 1, 6),
          "a failed answer: the row's Yes / No come back")
    # sessions: one line each
    STAGGER = """(sel) => document.querySelector(sel).getAnimations({ subtree: true })
        .map(a => a.effect.getTiming().delay).filter(d => d > 0).length"""
    page.click("#tabs button[data-tab=sessions]")
    page.wait_for_selector("#sessList .srow")
    # (2026-12-19, 8) the first time the list appears its rows fade up one after another (30 ms apart)
    st_n = page.evaluate(STAGGER, "#v-sessions")
    check(st_n >= 1, f"Sessions: first appearance, the rows fade up one after another ({st_n}; "
          f"{page.evaluate('document.getAnimations().map(a => (a.effect.target && a.effect.target.className) + a.effect.getTiming().delay).join()')})")
    page.wait_for_timeout(1200)
    st_n = page.evaluate("""[...document.querySelectorAll('#sessList .srow')].map(e => getComputedStyle(e).opacity).join()""")
    check(set(st_n.split(",")) == {"1"}, f"…and end fully shown ({st_n})")
    sl = page.text_content("#sessList")
    # (2026-12-19) one line per row: name and state; the summary line is in the session view
    check("Asking you" in sl and "Which colour" not in sl and "Working on the tests" not in sl, "Sessions: one line per row (name + state)")
    check(page.locator("#sessList .srow .status.hot").count() == 1, "Sessions: a badge only on the one that needs you")
    page.click("#sessList .srow:has-text('Kestrel Forge')")
    page.wait_for_selector("#promptBox .pcard")
    check(until(lambda: "Asking you: Which colour" in page.text_content("#sessSum"), 5) and page.is_hidden("#sessSum"),
          "at a prompt the summary line is kept quiet (the card says it)")
    page.click("#sessBack")
    # Settings: the model, read-only
    page.click("#tabs button[data-tab=settings]")
    check(page.evaluate(STAGGER, "#v-settings") >= 3, "Settings: first appearance, the groups fade up one after another")
    check(until(lambda: page.text_content("#setProv") == "Claude (your account)" and page.text_content("#setModel") == "Sonnet", 6),
          "Settings: the provider and its model, read-only")
    check("Change it on the PC" in page.text_content("#v-settings"), "“Change it on the PC”")
    check(page.get_attribute("#awayBtn", "aria-checked") == "true", "Away mode shown on")
    page.click("#awayBtn")
    check(until(lambda: not luke_remote.away_state()["on"] and page.is_hidden("#stAway"), 6), "Away switched off from the phone; the header follows")
    # history: earlier behind “Show earlier”, long lines cut, the phone icon
    page.click("#tabs button[data-tab=luke]")
    page.wait_for_selector("#convo")
    check("An old question from two days ago" not in convo() and page.is_visible("#showEarlier")
          and page.text_content("#showEarlier").startswith("Show earlier ("), "an older line waits behind “Show earlier”")
    page.click("#showEarlier")
    check("An old question from two days ago" in convo() and page.get_attribute("#showEarlier", "aria-expanded") == "true", "Show earlier shows it")
    for b in page.locator("#convo .qfoldbtn[aria-expanded=false]").all():      # (2026-12-19) runs of quiet lines fold
        b.click()
    sent = page.locator("#convo .qline:has-text('Sent to Heron Yard')")
    check(sent.count() == 1 and "lt" in (sent.locator(".qtx").get_attribute("class") or ""), "a long command is one line with More")
    sent.locator(".ltb").click()
    check(sent.locator(".ltb").get_attribute("aria-expanded") == "true" and sent.locator(".ltb").text_content() == "Less", "More shows it all (and says Less)")
    check(page.locator("#convo .msg.you:has-text('Tell Heron Yard to merge') .phico[aria-label='from your phone']").count() == 1,
          "a line from the phone carries the phone icon")
    page.screenshot(path=os.path.join(SHOTS, "6-history-dark.png"), full_page=True)
    # (2026-12-19) the PC's message style: Luke on a rail, you in a bubble, a run of quiet lines folded, an older long reply folded
    LONGR = "\n".join(f"Line {i} of a long report about the projects." for i in range(1, 13))
    P.add_feed({"kind": "luke", "text": LONGR, "turn": "tlong"}, phone=True)
    for i in range(3):
        P.add_feed({"kind": "event", "event": "opened", "name": "Heron Yard", "text": f"Opened Heron Yard ({i})."}, phone=True)
    P.add_feed({"kind": "luke", "text": "Short and newest.", "turn": "tshort"}, phone=True)
    check(until(lambda: "Short and newest." in convo(), 8), "new lines arrived")
    rail = page.evaluate("getComputedStyle(document.querySelector('#convo .msg.luke'), '::after').backgroundImage")
    check("gradient" in rail, f"Luke's messages sit on a rail ({rail[:40]})")
    check(page.evaluate("getComputedStyle(document.querySelector('#convo .msg.luke .wn')).textTransform") == "uppercase", "a small uppercase LUKE")
    br_ = page.evaluate("getComputedStyle(document.querySelector('#convo .msg.you .text')).borderRadius")
    check(br_ in ("18px 18px 6px 18px", "18px 18px 6px"), f"your messages are a bubble ({br_})")
    ai_ = page.evaluate("getComputedStyle(document.querySelector('#convo .msg.you')).alignItems")
    html_ = page.evaluate("document.querySelector('#convo .msg.you').outerHTML.slice(0, 200)")
    check(ai_ in ("flex-end", "flow-end"), f"on the right ({ai_}, {html_})")
    check(page.evaluate("getComputedStyle(document.querySelector('#convo .msg ~ .msg'), '::before').backgroundImage").startswith("linear-gradient"),
          "a hairline between messages")
    fold = page.locator("#convo .qfoldbtn:has-text('3 updates from your sessions')").last
    check( fold.get_attribute("aria-expanded") == "false" and "latest" in fold.text_content() and fold.text_content().endswith("Show"),
          "three quiet lines fold into one closed row")
    fold.click()
    # (2026-12-19, 3) the run opens with its height: a height transition while it opens, then its natural height
    GL = """() => { const l = [...document.querySelectorAll('#convo .qfoldlist')].pop();
        return [l.classList.contains('gliding'), l.style.height, getComputedStyle(l).transitionProperty, l.offsetHeight, l.scrollHeight]; }"""
    g1 = page.evaluate(GL)
    check(g1[0] and g1[1].endswith("px") and "height" in g1[2], f"the run glides open (height transition) {g1}")
    page.wait_for_timeout(550)
    g2 = page.evaluate(GL)
    check(not g2[0] and g2[1] == "" and abs(g2[3] - g2[4]) <= 1 and g2[3] > 40, f"…and ends at its natural (auto) height {g2}")
    check(page.locator("#convo .qline:has-text('Opened Heron Yard (1)')").is_visible(), "Show opens the run")
    # (2026-12-19, 9) reading back up the conversation compacts the header; at its end it returns
    tall = page.evaluate("document.scrollingElement.scrollHeight - innerHeight")
    page.evaluate("window.scrollTo(0, 0)")
    check(tall < 150 or until(lambda: "compact" in page.get_attribute("#bar", "class"), 3), f"scrolled up: the header compacts ({tall} px to scroll)")
    page.wait_for_timeout(350)
    logo_tf = page.evaluate("getComputedStyle(document.querySelector('#bar .logo')).transform")
    check(tall < 150 or logo_tf.startswith("matrix(0.73"), f"the logo shrinks to about 22 px ({logo_tf})")
    page.evaluate("window.scrollTo(0, document.scrollingElement.scrollHeight)")
    check(until(lambda: "compact" not in page.get_attribute("#bar", "class"), 3), "at the conversation's end the header is whole again")
    longm = page.locator("#convo .msg.luke:has-text('Line 12 of a long report')")
    newest = page.locator("#convo .msg.luke").last
    check("clamped" in longm.get_attribute("class") and longm.locator(".rfold").text_content() == "Show all", "an older long reply folds, with Show all")
    check("clamped" not in newest.get_attribute("class") and newest.locator(".rfold").count() == 0, "the newest reply is never folded")
    longm.locator(".rfold").click()
    P.add_feed({"kind": "event", "event": "opened", "name": "Heron Yard", "text": "One more line, which re-draws the conversation."}, phone=True)
    check(until(lambda: "One more line" in convo(), 8) and "clamped" not in longm.get_attribute("class")
          and page.locator("#convo .qline:has-text('Opened Heron Yard (1)')").is_visible(), "a reply you opened stays open; an opened run stays open")
    page.evaluate("localStorage.setItem('luke.appearance','light'); window.lukeAppearance && window.lukeAppearance('light')")
    page.wait_for_timeout(300)
    page.evaluate("window.scrollTo(0,0)")
    page.screenshot(path=os.path.join(SHOTS, "5-cards-light.png"), full_page=True)
    page.evaluate("localStorage.removeItem('luke.appearance'); window.lukeAppearance && window.lukeAppearance('dark')")
    # the cards' dismiss
    page.click("#cards .k-usage .lcx")
    check(until(lambda: "usage limit" not in cards(), 5), "the usage card can be dismissed")
    # ---------------------------------------------------------------- answers reach the question they were given to (1.3.1)
    TQ = next(r for r in standin.ROWS if r["id"] == "c1d2e3f4")

    def ask(q, aid, row=TQ, state="needs_you", behind=False):
        """The project now asks q (aid). behind: the phone's copy of the board stays as it was until a reply is refused."""
        frozen[:] = [dict(r) for r in standin.ROWS] if behind else []
        row.update(questions=[q] if q else [], ask_id=aid, state=state)
        P._BOARD["t"] = 0
    qcard = page.locator("#cards .k-question[data-key='p:c1d2e3f4']")
    box = qcard.locator(".lcin input")
    # the mark belongs to the question, not the project: the next one is not "Answered" (it stayed so for a minute)
    HY.update(state="prompt", prompt=dict(PERM, sig="sig-one", command="git add ."))
    check(until(lambda: "wants to run a command" in cards() and "git add ." in cards(), 12), "a prompt: git add")
    after_answer.append(dict(PERM, sig="sig-two", command="git push"))
    page.click("#cards .k-perm button:has-text('Allow')")
    check(until(lambda: "git push" in page.text_content("#cards .k-perm"), 12), "the next prompt comes up right behind it")
    check("Answered" not in page.text_content("#cards .k-perm") and page.locator("#cards .k-perm button:has-text('Allow')").is_enabled(),
          f"the second prompt is not marked answered, and can be answered ({page.text_content('#cards .k-perm')[:80]})")
    check(until(lambda: convo().count("Heron Yard — allowed") >= 2, 3), "the first one leaves its quiet line")
    # the whole command is there to read, folded; a command that is not whole cannot be allowed here (1.3.1, second round)
    BIG = " && ".join(f"echo part{i:02d}" for i in range(16)) + " && rm -rf /important"
    ONE = "python build.py " + "--define NAME=value " * 60 + "--wipe /important"
    HY.update(state="prompt", prompt=dict(PERM, sig="sig-big", command=BIG))
    kp = page.locator("#cards .k-perm")
    check(until(lambda: "part00" in kp.text_content(), 12) and "17 commands" in kp.text_content() and kp.locator(".lcmore").text_content() == "+15 more",
          f"seventeen commands are seventeen, those between behind More ({kp.text_content()[:120]})")
    check(kp.locator(".lccmds li[value]:visible").last.text_content().startswith("rm -rf /important"), "…and the last one is read without opening them")
    kp.locator(".lcmore").click()
    check(kp.locator(".lccmds li[value]:visible").count() == 17 and "rm -rf /important" in kp.locator(".lccmds li").last.text_content(), "…and the last one can be read")
    HY.update(prompt=dict(PERM, sig="sig-one-long", command=ONE))
    check(until(lambda: "build.py" in kp.text_content(), 12) and "--wipe /important" in kp.text_content() and kp.locator(".ltb:has-text('More')").count() == 1, "one long command: whole, with More")
    check(kp.locator("button:has-text('Allow')").count() == 1, "…and Allow")
    HY.update(prompt=dict(PERM, sig="sig-cut", command=ONE, cut=True))
    check(until(lambda: [b.text_content() for b in kp.locator(".lcacts button").all()] == ["Open"], 20) and "first part of this command" in kp.text_content(),
          f"not all of it could be read: only Open, and why ({kp.text_content()[-160:]!r})")
    page.screenshot(path=os.path.join(SHOTS, "6c-cut-command.png"))
    real_session = P.phone_session
    P.phone_session = lambda sid, n=40: (200, dict(HY, messages=[])) if sid == HY["id"] else real_session(sid, n)
    kp.locator("button:has-text('Open')").click()
    page.wait_for_selector("#promptBox .pcard")
    check([b.is_enabled() for b in page.locator("#promptBox .opt").all()] == [False, False, True] and "first part of this command" in page.text_content("#promptBox"),
          "in its session: neither yes can be pressed, No can")
    P.phone_session = real_session
    page.click("#tabs button[data-tab=luke]")
    HY.update(state="working", prompt=None)
    ask("Shall I tidy the changelog?", "q4")
    check(until(lambda: "changelog" in cards(), 12) and "Answered" not in qcard.text_content() and qcard.locator("button:has-text('Yes')").is_enabled(),
          "the next question of a project just answered is live")
    # Yes to a question that has changed since the phone last looked: nothing goes, Luke's words, the new question
    ask("Shall I delete the old branch?", "q5", behind=True)
    n_rep = len(calls["reply"])
    qcard.locator("button:has-text('Yes')").click()
    check(until(lambda: len(calls["reply"]) == n_rep + 1, 5) and calls["asked"][-1] == "q4", f"Yes names the question on screen ({calls['asked'][-1:]})")
    check(until(lambda: page.text_content("#toast") == STALE, 3), f"refused: Luke's own words ({page.text_content('#toast')})")
    check(until(lambda: "old branch" in qcard.text_content() and "Answered" not in qcard.text_content(), 5), "…and the card shows what it asks now")
    check(real_reply({"device_id": dev_id}, {"project_id": "c1d2e3f4", "text": "Yes.", "ask_id": "q4"}) == (409, {"error": "stale", "message": STALE}),
          "the real reply route refuses it in the same words (the stand-in above answers for it)")
    # an open Reply box whose question changes says so, and keeps the words
    qcard.locator("button:has-text('Reply')").click()
    box.fill("Keep it for now")
    top0 = page.evaluate("document.querySelector('#cards .lcin input').getBoundingClientRect().top")
    page.evaluate("document.getElementById('toast').hidden = true")
    ask("Shall I rename the repository?", "q6")
    check(until(lambda: "rename the repository" in qcard.text_content(), 12), "the open box does not hold the old question on screen")
    check(box.count() == 1 and box.input_value() == "Keep it for now" and qcard.locator(".lcin-note").text_content() == STALE,
          "the box keeps the words and says the question has changed")
    check(page.evaluate("document.activeElement === document.querySelector('#cards .lcin input')"), "…and you are still in it")
    top1 = page.evaluate("document.querySelector('#cards .lcin input').getBoundingClientRect().top")
    check(abs(top1 - top0) < 120, f"…and it is still where it was ({top0} -> {top1})")
    page.screenshot(path=os.path.join(SHOTS, "6b-question-changed.png"))
    n_rep = len(calls["reply"])
    qcard.locator(".lcin button:has-text('Send')").click()
    page.wait_for_timeout(500)
    # changed on purpose (1.3.1, second round): the box already says it, so Send says nothing else anywhere
    check(len(calls["reply"]) == n_rep and box.input_value() == "Keep it for now", "Send then, with the words untouched: nothing goes, the words stay")
    check(page.is_hidden("#toast") and qcard.locator(".lcin-note").text_content() == STALE, "…and it is said once, under the box")
    qcard.locator(".lcin button:has-text('Send')").click()
    check(until(lambda: calls["reply"][-1:] == [("c1d2e3f4", "Keep it for now")], 5) and calls["asked"][-1] == "q6", "looked at again and sent: it goes to the new question")
    check(until(lambda: "Answered" in qcard.text_content() and box.count() == 0, 5), "…and the box is gone")
    # an answer rewritten after the note was shown has been looked at: one Send, to the question on the card
    ask("Shall I squash the commits?", "q61")
    check(until(lambda: "squash the commits" in qcard.text_content() and "Answered" not in qcard.text_content(), 12), "another question")
    qcard.locator("button:has-text('Reply')").click()
    box.fill("Yes, all of them")
    ask("Shall I drop the old tags?", "q62")
    check(until(lambda: "drop the old tags" in qcard.text_content() and qcard.locator(".lcin-note").text_content() == STALE, 12), "it changes under the open box")
    page.wait_for_timeout(1100)
    box.press("End")
    box.press_sequentially(" but the last")
    check(qcard.locator(".lcin-note").text_content() == "", "you have looked and are writing: the note goes")
    n_rep = len(calls["reply"])
    qcard.locator(".lcin button:has-text('Send')").click()
    check(until(lambda: calls["reply"][n_rep:] == [("c1d2e3f4", "Yes, all of them but the last")], 5) and calls["asked"][-1] == "q62",
          f"an edited answer goes at once, to the question on the card ({calls['reply'][n_rep:]}, {calls['asked'][-1:]})")
    # …but words typed straight on, as it changed, were not written to it
    ask("Shall I tag it?", "q63")
    check(until(lambda: "Shall I tag it" in qcard.text_content() and "Answered" not in qcard.text_content(), 12), "another question")
    qcard.locator("button:has-text('Reply')").click()
    ask("Shall I delete the tag?", "q64")
    end = time.time() + 12
    while time.time() < end and "delete the tag" not in qcard.text_content():
        box.press_sequentially("ok ")
        page.wait_for_timeout(150)
    box.press_sequentially("go")
    check(qcard.locator(".lcin-note").text_content() == STALE, "still typing as it changed: the note stays")
    n_rep = len(calls["reply"])
    qcard.locator(".lcin button:has-text('Send')").click()
    page.wait_for_timeout(400)
    check(len(calls["reply"]) == n_rep and box.input_value().endswith("go"), "…and the first Send goes nowhere")
    box.press("Escape")
    # the words went nowhere (a failed send, a session at a prompt): kept, with Luke's own line, and no Answered
    ask("Shall I publish the notes?", "q65")
    check(until(lambda: "publish the notes" in qcard.text_content(), 12), "another question")
    undelivered.append("I’m sorry, that didn’t reach Tern Quay.")
    page.evaluate("document.getElementById('toast').hidden = true")
    qcard.locator("button:has-text('Reply')").click()
    box.fill("Yes, but tag it 1.4 first")
    qcard.locator(".lcin button:has-text('Send')").click()
    check(until(lambda: box.count() == 1 and qcard.locator(".lcin-note").text_content() == undelivered[0], 6) and box.input_value() == "Yes, but tag it 1.4 first",
          "not delivered: the words are kept, with why under the box")
    check(page.is_hidden("#toast") and "Answered" not in qcard.text_content() and qcard.locator("button:has-text('Yes')").is_enabled(), "…said once, and the card is not marked answered")
    page.screenshot(path=os.path.join(SHOTS, "6d-not-sent.png"))
    page.wait_for_timeout(1500)
    check(qcard.locator(".lcin-note").text_content() == undelivered[0], "…and it is still there a moment later")
    box.press("Escape")
    qcard.locator("button:has-text('Yes')").click()
    check(until(lambda: page.is_visible("#toast") and page.text_content("#toast") == undelivered[0], 5) and until(lambda: "Answered" not in qcard.text_content(), 3),
          "Yes that was not delivered: said (there is no box to say it under), not marked answered")
    undelivered.clear()
    ask("Shall I sort the list?", "")
    check(until(lambda: "sort the list" in qcard.text_content(), 12), "a question without an id")
    qcard.locator("button:has-text('Yes')").click()
    check(until(lambda: calls["reply"][-1:] == [("c1d2e3f4", "Yes.")], 5) and calls["asked"][-1] == "", f"the field is always sent, empty here ({calls['asked'][-1:]})")
    # the same, when only Luke knows it has changed
    ask("Shall I archive the notes?", "q7")
    check(until(lambda: "archive the notes" in qcard.text_content() and "Answered" not in qcard.text_content(), 12), "another question")
    qcard.locator("button:has-text('Reply')").click()
    box.fill("Only the old ones")
    ask("Shall I archive the drawings?", "q8", behind=True)
    qcard.locator(".lcin button:has-text('Send')").click()
    # changed on purpose (second round): the refusal stands under the box, not in a toast as well
    check(until(lambda: calls["asked"][-1] == "q7", 5) and until(lambda: qcard.locator(".lcin-note").count() == 1 and qcard.locator(".lcin-note").text_content() == STALE, 5),
          "a typed reply names the question its box was opened on; refused under the box")
    check(until(lambda: "archive the drawings" in qcard.text_content() and box.count() == 1 and box.input_value() == "Only the old ones", 5),
          "refused: the words are back in the box, under the question as it is now")
    # no answer from Luke: it may have gone, so that is what is said
    page.route("**/phone/reply", lambda r: r.abort())
    qcard.locator(".lcin button:has-text('Send')").click()
    check(until(lambda: box.count() == 1 and "may have gone" in qcard.locator(".lcin-note").text_content(), 5), "no answer: it may have gone, said under the box")
    check(until(lambda: box.count() == 1 and box.input_value() == "Only the old ones", 3), "…and the words are kept")
    page.unroute("**/phone/reply")
    # the question goes while the box is open: the card stays with the words, until closed
    ask("", "", state="running")
    check(until(lambda: "isn’t asking" in qcard.text_content(), 14) and box.input_value() == "Only the old ones", "nothing asked any more: said, the words are still there")
    check("may have gone" in qcard.locator(".lcin-note").text_content(), "…and that they may have gone still stands")
    page.wait_for_timeout(3000)
    check(box.count() == 1, "…and they stay")
    said = convo().count("Tern Quay — answered")
    qcard.locator("button:has-text('Close')").click()
    page.wait_for_timeout(150)
    check(qcard.count() == 0, "Close takes the card away at once")
    page.wait_for_timeout(3000)
    check(convo().count("Tern Quay — answered") == said, "…and nothing claims he answered it")
    # the answer sheet (Projects, Reply…): the same
    KF = standin.ROWS[0]
    kf0 = dict(KF)
    page.click("#tabs button[data-tab=board]")
    page.wait_for_selector("#p-a1b2c3d4")
    if "open" not in page.get_attribute("#p-a1b2c3d4", "class").split():
        page.click("#p-a1b2c3d4 .head")
    page.click("#p-a1b2c3d4 .q button:has-text('Reply')")
    page.fill("#ansText", "Only the first one.")
    ask("Shall I drop both fixes?", "kf2", row=KF)
    check(until(lambda: "question has changed" in page.text_content("#answerPanel .err"), 12) and page.input_value("#ansText") == "Only the first one.",
          "the open answer sheet says the question has changed")
    page.click("#answerPanel button:has-text('Review')")
    check(until(lambda: "drop both fixes" in page.text_content("#answerPanel"), 6) and page.input_value("#ansText") == "Only the first one."
          and page.locator("#answerPanel .exact").count() == 0, "Review is refused: the sheet shows the question as it is now and keeps the words")
    page.click("#answerPanel button:has-text('Review')")
    check(until(lambda: page.locator("#answerPanel .exact").count() == 1, 6), "…and can then be reviewed")
    page.click("#answerPanel button:has-text('Cancel')")
    KF.update(kf0)
    P._BOARD["t"] = 0
    # away mode: the server's own sentence, and what it says about the check
    page.click("#tabs button[data-tab=settings]")
    AWAY = "Away mode is on, but the check that holds risky commands isn’t set up on this PC."
    real_away, real_status, fix = luke_remote.set_away, luke_remote.status, [False]
    luke_remote.set_away = lambda on=None, stay=None, **k: dict(real_away(on, stay), guard=not on, can_install=fix[0], text=AWAY if on else "Away mode is off.")
    luke_remote.status = lambda *a, **k: (lambda st: dict(st, away=dict(st["away"], guard=not st["away"]["on"])))(real_status(*a, **k))
    # changed on purpose (round 3): said once, under the switch; no toast with the same sentence
    was = page.text_content("#toast")
    page.click("#awayBtn")
    check(until(lambda: page.text_content("#awaySub") == AWAY, 6), f"away mode: Luke's own reason where Install can't mend it ({page.text_content('#awaySub')})")
    page.click("#awayBtn")
    check(until(lambda: page.text_content("#awaySub") == "Risky commands ask you first.", 6), "off again")
    fix[0] = True
    page.click("#awayBtn")
    check(until(lambda: page.text_content("#awaySub").startswith("On, but risky commands won’t wait"), 6) and "Check This PC" not in page.text_content("#awaySub"), f"its check missing: one short line, with no button this phone hasn't got ({page.text_content('#awaySub')})")
    check(page.text_content("#toast") == was, f"and no toast says it again ({page.text_content('#toast')})")
    page.click("#awayBtn")
    until(lambda: page.get_attribute("#awayBtn", "aria-checked") == "false", 6)
    luke_remote.set_away, luke_remote.status = real_away, real_status
    page.click("#tabs button[data-tab=luke]")
    luke_projects.board = real_board
    # back to the stand-in as the rest of the suite expects it
    P.phone_sessions, P.phone_session_answer, luke_remote.reply = real_sessions, real_answer, real_reply
    n_before = page.text_content("#boardCount")
    pops0 = int(page.get_attribute("#boardCount", "data-pops") or 0)
    check(pops0 >= 1, f"the count popped again when it went up ({pops0} pops, now {n_before})")
    del standin.ROWS[2:]
    P._BOARD["t"] = 0
    P._FOCUS.pop(dev_id, None)
    # (2026-12-19, 2) a count that goes down just changes: no pop
    check(until(lambda: page.text_content("#boardCount") == "1", 12) and int(page.get_attribute("#boardCount", "data-pops") or 0) == pops0
          and "pop" not in (page.get_attribute("#boardCount", "class") or "").split(),
          f"the count went down ({n_before} -> 1) without a pop")

    # ---------------------------------------------------------------- sessions: answer the prompt card
    page.click("#tabs button[data-tab=sessions]")
    page.wait_for_selector("#sessList .srow")
    check(page.evaluate(STAGGER, "#v-sessions") == 0, "Sessions again: no stagger (first appearance only)")
    # (2026-12-19) the inbox group left Sessions: the Luke tab's cards and Projects show the same questions
    check("Asking you" in page.text_content("#sessList") and page.locator("#inboxList").count() == 0, "session list, no inbox group")
    page.click("#sessList .srow")
    page.wait_for_selector("#promptBox .pcard")
    check(page.locator("#msgs .smsg").count() == 2 and page.locator("#msgs b").first.text_content() == "Two"
          and page.locator("#msgs pre code").text_content() == "colour = amber", "conversation with markdown read safely")
    check(page.locator("#promptBox .opt").count() == 3 and "Which colour" in page.text_content("#promptBox"), "prompt card as the CLI draws it")
    page.screenshot(path=os.path.join(SHOTS, "3-session.png"), full_page=True)
    page.click("#promptBox .opt:has-text('Green')")
    check(until(lambda: standin.CALLS["answer"][-1:] == [("host:kf1", "sig-abc123", 2, None)], 5), "option 2 answered with the shown sig")
    check(until(lambda: page.locator("#promptBox .pcard").count() == 0 and "→ Green" in page.text_content("#msgs"), 8), "card gone, answer shown")
    check(until(lambda: page.is_visible("#sessSum") and page.text_content("#sessSum").startswith("Working"), 5),
          "(2026-12-19) the session view has the summary line once the prompt is answered")
    standin.reset_prompt()
    page.wait_for_selector("#promptBox .pcard", timeout=8000)
    page.click("#promptBox .opt:has-text('Type something')")
    check(page.text_content("#sessSend") == "Answer", "Type something: the box answers")
    page.fill("#sessText", "purple")
    page.click("#sessSend")
    check(until(lambda: standin.CALLS["answer"][-1:] == [("host:kf1", "sig-abc123", 3, "purple")], 5), "own words sent as option 3")
    until(lambda: page.locator("#promptBox .pcard").count() == 0, 8)
    page.fill("#sessText", "carry on with the tests")
    page.click("#sessSend")
    check(until(lambda: standin.CALLS["session_send"][-1:] == [("host:kf1", "carry on with the tests")], 5), "typed into the session")
    check(page.is_visible("#sessStop"), "STOP shown while it works")
    page.click("#sessStop")
    check(until(lambda: standin.CALLS["interrupt"] == ["host:kf1"], 5), "STOP interrupts it")

    # ---------------------------------------------------------------- notifications (stand-in subscription)
    page.click("#tabs button[data-tab=settings]")
    page.wait_for_selector("#v-settings:not([hidden])")
    check(until(lambda: (P._DB["devices"][-1].get("webpush") or {}).get("endpoint") == EP, 8), "subscribed on pairing (permission already given)")
    check(until(lambda: page.text_content("#pushMeta") == "On", 5), "Settings says On")
    key = page.evaluate("window.__askKey ? btoa(String.fromCharCode(...new Uint8Array(window.__askKey))) : ''")
    import luke_webpush
    check(base64.b64decode(key) == base64.urlsafe_b64decode(luke_webpush.public_key() + "=="), "subscribed with Luke's VAPID key")
    # (2026-12-19) the four kinds are under More
    check(page.is_hidden("#prefRows"), "the kinds wait under More")
    page.click("#setMore > summary")
    # (changed on purpose 1.3: reminders, the brief, hand-off and results joined the four)
    check(page.locator("#prefRows .switch").count() == 8, "eight kinds to choose")
    page.click("#prefRows .switch >> nth=2")
    check(until(lambda: P._DB["devices"][-1]["prefs"]["finished"] is False, 5), "a kind switched off on the server")
    page.screenshot(path=os.path.join(SHOTS, "4-settings.png"), full_page=True)
    # appearance (2026-12-18): dark by default on a light system; Light and System apply at once and are kept
    bg = lambda: page.evaluate("getComputedStyle(document.body).backgroundColor")
    check(page.evaluate("document.documentElement.dataset.theme") == "dark" and bg() == "rgb(0, 0, 0)"
          and page.get_attribute("[data-appearance=dark]", "aria-checked") == "true", "dark by default under a light system")
    page.click("[data-appearance=light]")
    check(until(lambda: bg() != "rgb(0, 0, 0)", 3) and page.evaluate("localStorage.getItem('luke.appearance')") == "light"
          and page.get_attribute("[data-appearance=light]", "aria-checked") == "true", "Light applies at once and is kept")
    page.click("[data-appearance=system]")
    check(until(lambda: bg() != "rgb(0, 0, 0)", 3) and page.evaluate("document.documentElement.dataset.theme") == "system",
          "System follows the (light) system")
    page.click("[data-appearance=dark]")
    check(until(lambda: bg() == "rgb(0, 0, 0)", 3) and page.evaluate("localStorage.getItem('luke.appearance')") is None,
          "back to Dark: nothing stored")
    page.click("#pushBtn")
    check(until(lambda: not P._DB["devices"][-1].get("webpush"), 5), "TURN OFF clears it on the server")

    # ---------------------------------------------------------------- a notification's option button opens the app and answers
    standin.reset_prompt()
    n_ans = len(standin.CALLS["answer"])
    page.goto(APP + "#session=" + "host%3Akf1" + "&answer=1&sig=sig-abc123")
    check(until(lambda: len(standin.CALLS["answer"]) == n_ans + 1 and standin.CALLS["answer"][-1][:3] == ("host:kf1", "sig-abc123", 1), 8),
          "answer from a notification link")
    # (1.3.1) the page takes one answer at a time: wait for this one to be drawn before the next link
    until(lambda: "→ Amber" in page.text_content("#msgs"), 5)
    standin.reset_prompt()
    n_ans = len(standin.CALLS["answer"])
    page.goto(APP + "#session=host%3Akf1&answer=2&sig=old-sig")
    check(until(lambda: "changed" in page.text_content("#sessErr"), 8) and standin.CALLS["answer"][-1][1] == "old-sig", "a stale notification is refused by Luke")
    check(page.evaluate("location.hash") == "#session=host%3Akf1", "the answer is not left in the address")

    # ---------------------------------------------------------------- 1.3 (2026-12-21): Today, your list and reminders,
    # results, scheduled work, the record, connections and hand-off (stand-ins in standin.T13; nothing real is read)
    T, C13 = standin.T13, standin.CALLS13
    now = time.time()
    T["tasks"][:] = [
        {"id": "t00000001", "text": "Call the garage", "kind": "reminder", "due": now - 60, "due_label": "Today 17:00", "state": "open",
         "overdue": False, "fired_t": now - 30, "every": None},
        {"id": "t00000002", "text": "Buy stamps", "kind": "task", "due": None, "due_label": "", "state": "open", "overdue": False,
         "fired_t": None, "every": None},
        {"id": "t00000003", "text": "Water the plants", "kind": "reminder", "due": now - 7200, "due_label": "Today 08:00", "state": "open",
         "overdue": True, "fired_t": now - 7000, "every": None}]
    T["jobs"][:] = [{"id": "w1a2b3c", "name": "Budget", "state": "done", "created": now - 600, "instruction": "make a budget",
                     "files": ["in/oct.csv"], "result": {"t": now - 60, "new": ["out/budget.xlsx", "out/notes.md"], "changed": []},
                     "copied_t": None, "line": "2 new files; waiting for you to copy back", "summary": "2 new files", "session_id": "host:kf1"}]
    T["runs"][:] = [{"id": "r1234abcd", "name": "Heron Yard", "started": now - 4000, "ended": now - 100, "state": "finished",
                     "line": "Heron Yard's 02:00 run finished: 3 commits.", "summary": "", "commits": 3, "alive": True, "session_id": "host:kf1"}]
    T["timed"][:] = [{"id": "0123456789", "line": "Every day at 02:00 I'll start a new session in Heron Yard: “Run the tests.”, with away mode's checks on.",
                      "then": "session", "name": "Heron Yard", "next": now + 3600, "next_label": "Tomorrow 02:00", "every": True}]
    T["conns"][:] = [{"id": "c1", "name": "Work mail", "kind": "mail", "on": True, "last": {"ok": True, "t": now - 300}},
                     {"id": "c2", "name": "Family calendar", "kind": "calendar", "on": True, "last": {"ok": False, "t": now - 60}, "refuse": True}]
    T["ledger"] = {"actions": [
        {"id": "a0000000001", "t": now - 3000, "t_hm": "08:12", "t_label": "Today 08:12", "kind": "act", "action": "tell", "line": "Told Heron Yard: “merge the branch”",
         "who": "phone", "said": "tell heron yard to merge the branch", "name": "Heron Yard", "result": "ok", "undo": None, "undone": False, "can_undo": False},
        {"id": "a0000000002", "t": now - 2000, "t_hm": "08:29", "t_label": "Today 08:29", "kind": "act", "action": "away", "line": "Away mode on",
         "who": "pc", "said": "", "name": "", "result": "ok", "undo": None, "undone": True, "can_undo": False}],
        "sent": [{"id": "s1", "t": now - 2500, "t_hm": "08:20", "t_label": "Today 08:20", "purpose": "reply", "provider": "Claude", "model": "Sonnet",
                  "origin": "phone", "sources": ["Work mail", "memory"], "items": ["m:c1:0.12"], "chars": 1234, "profile": True, "withheld": ["Diary"]}]}
    T["today"] = {"v": 1, "t": now, "day_label": "Monday 21 December",
                  "next": {"id": "e:c2:1", "title": "Stand-up", "start": now + 25 * 60, "start_hm": "08:55", "end": now + 40 * 60, "end_hm": "09:10",
                           "in_s": 25 * 60, "where": "Room 2", "now": False},
                  "calendar": {"items": [
                      {"id": "e:c2:1", "title": "Stand-up", "start_hm": "08:55", "end_hm": "09:10", "all_day": False, "where": "Room 2", "overlaps": ["e:c2:2"], "now": False, "past": False},
                      {"id": "e:c2:2", "title": "Dentist", "start_hm": "09:00", "end_hm": "09:30", "all_day": False, "where": "", "overlaps": ["e:c2:1"], "now": False, "past": False}],
                      "errors": ["Family calendar"]},
                  "mail": {"items": [{"id": "m:c1:0.12", "from_name": "Robin", "from_addr": "robin@example.com", "subject": "Invoice for December",
                                      "t": now - 900, "date_hm": "07:41", "unread": True, "tier": "person", "why": "you have written to Robin"}],
                           "counts": {"person": 1, "direct": 0, "cc": 3, "fyi": 2}, "errors": []},
                  "tasks": {"overdue": [], "today": [], "later": 0, "done_today": 0},
                  "projects": {"needs_you": [{"id": "a1b2c3d4", "name": "Kestrel Forge", "questions": ["Do you approve the two fixes?"], "wait": ""}],
                               "overnight": [{"id": "b7c8d9e0", "name": "Heron Yard", "did": "Rewrote the planner's tests.", "standing": "", "last_t": now - 20000}],
                               "running": []},
                  "results": [{"kind": "schedule", "id": "r1234abcd", "name": "Heron Yard", "t": now - 100, "state": "finished", "state_word": "Finished",
                               "line": "Heron Yard's 02:00 run finished: 3 commits.", "term": "kf1", "alive": True, "actions": ["open"]}],
                  "sources": [{"kind": "calendar", "name": "Family calendar", "in_brief": True, "policy": "", "ok": False}],
                  "privacy": "For the spoken brief, subjects, senders and event titles go to Claude; message bodies never."}

    # the tab bar: Today is the second of five, the Luke tab stays the first
    tabs = page.evaluate("[...document.querySelectorAll('#tabs button')].map(b => b.dataset.tab)")
    check(tabs == ["luke", "today", "board", "sessions", "settings"], f"Today is the second tab ({tabs})")

    # a reminder card in the Luke tab: Done / Snooze 10 min / Later…
    page.click("#tabs button[data-tab=luke]")
    # the PC says a reminder came due (feed event "reminder"): the app reads the list, and each one that has come due is a card
    P.add_feed({"kind": "event", "event": "reminder", "task_id": "t00000001", "text": "Call the garage", "due": now - 60,
                "due_label": "Today 17:00", "line": "Reminder: Call the garage."}, phone=True)
    check(until(lambda: page.locator("#cards .lcard.k-reminder").count() == 2, 8), "a card for each reminder that has come due")
    if page.locator("#cardsMore").count() and page.get_attribute("#cardsMore", "aria-expanded") == "false":
        page.click("#cardsMore")
    card1 = page.locator("#cards .lcard.k-reminder", has_text="Call the garage")
    labels = card1.locator(".lcacts button").all_text_contents()
    check(labels[:3] == ["Done", "Snooze 10 min", "Later…"], f"the reminder's buttons ({labels})")
    check("Today 17:00" in card1.text_content(), "the reminder says when it was due")
    card1.locator("button:has-text('Done')").click()
    check(until(lambda: "· Done" in card1.text_content(), 2), "Done shows at once (· Done)")
    check(until(lambda: C13["task"] and C13["task"][-1] == {"op": "done", "id": "t00000001"}, 5), f"Done posts op done with the task's id ({C13['task'][-1:]})")
    check(until(lambda: "Call the garage — done" in page.text_content("#convo"), 8), "the card leaves a quiet line when it goes")
    card3 = page.locator("#cards .lcard.k-reminder", has_text="Water the plants")
    card3.locator("button:has-text('Later…')").click()
    later = card3.locator(".lcmenu button").all_text_contents()
    check(later == ["In 1 hour", "This evening", "Tomorrow morning"], f"Later… offers three times ({later})")
    card3.locator(".lcmenu button:has-text('This evening')").click()
    check(until(lambda: C13["task"][-1] == {"op": "snooze", "id": "t00000003", "when": "this evening"}, 5), f"a later time is a snooze with words ({C13['task'][-1]})")
    check(until(lambda: page.locator("#convo .qline:has-text('Snoozed until 17:10') .qundo").count() == 1, 6), "a snooze leaves its own line with Undo")
    page.locator("#convo .qline:has-text('Snoozed until 17:10') .qundo").evaluate("b => b.click()")    # (it may sit in a folded run)
    check(until(lambda: C13["task"][-1] == {"op": "undo", "id": "c0000004"}, 5), "Undo posts op undo with the change's id")
    # a reminder notification's Done (the service worker opens #task=…&op=done; the app acts while it is still open)
    T["tasks"][2].update(fired_t=now, state="open")
    page.goto(APP + "#task=t00000003&op=done")
    check(until(lambda: C13["task"][-1] == {"op": "done", "id": "t00000003"}, 8), "a notification's Done marks it done")
    check(page.evaluate("location.hash") == "#luke", "the task is not left in the address")
    n_task = len(C13["task"])
    page.goto(APP + "#task=t00000003&op=done")
    check(until(lambda: "already been dealt with" in page.text_content("#toast"), 6) and len(C13["task"]) == n_task, "a second tap does nothing")

    # a workbench result card, a scheduled run's result line, the brief and a hand-off from the PC
    P.add_feed({"kind": "event", "event": "result", "job_id": "w1a2b3c", "name": "Budget", "text": "Budget is done: 2 new files."}, phone=True)
    check(until(lambda: page.locator("#cards .lcard.k-result").count() == 1, 8), "a workbench result is a card")
    rc = page.locator("#cards .lcard.k-result")
    check("Budget is done" in rc.text_content() and "Copy back at the PC." in rc.text_content() and rc.locator("button:has-text('Open Session')").count() == 1,
          f"the result card: title, the note, Open Session ({rc.text_content()!r})")
    page.goto(APP + "#today")
    page.wait_for_selector("#v-today:not([hidden])")
    page.goto(APP + "#luke")
    P.add_feed({"kind": "event", "event": "result", "run_id": "r1234abcd", "name": "Heron Yard", "text": "Heron Yard's 02:00 run finished: 3 commits."}, phone=True)
    P.add_feed({"kind": "event", "event": "brief", "text": "Next: Stand-up at 08:55. Nothing else needs you."}, phone=True)
    P.add_feed({"kind": "event", "event": "handoff", "to": "phone", "session_id": "host:kf1", "project_id": "a1b2c3d4", "name": "Kestrel Forge",
                "text": "Continue Kestrel Forge on your phone."}, phone=True)
    P.add_feed({"kind": "event", "event": "connection", "text": "Work mail is off."}, phone=True)
    check(until(lambda: page.locator("#convo .msg.luke:has-text('02:00 run finished')").count() == 1, 8), "a scheduled run's result is Luke's line")
    check(page.locator("#convo .msg.luke:has-text('02:00 run finished') button:has-text('Open Session')").count() == 1, "with Open Session while its session is open")
    check(page.locator("#convo .msg.luke:has-text('Stand-up at 08:55')").count() == 1, "the brief is Luke's line")
    check(page.locator("#convo .qline:has-text('Work mail is off.')").count() == 1, "a connection change is a quiet line")
    ho = page.locator("#convo .msg.luke:has-text('Continue Kestrel Forge on your phone.')")
    check(ho.count() == 1, "a hand-off from the PC is Luke's line")
    ho.locator("button:has-text('Open Session')").click()
    check(until(lambda: page.is_visible("#v-session") and page.text_content("#sessName") == "Kestrel Forge", 6), "its Open Session opens that session")

    # Continue on PC: from a session (with the box's draft) and from a project row
    check(until(lambda: page.is_visible("#sessHand"), 5), "a session shows Continue on PC")
    check(page.get_attribute("#sessHand", "aria-label") == "Continue on PC", "the button is named")
    page.fill("#sessText", "half a thought about the fixes")
    page.click("#sessHand")
    check(until(lambda: C13["handoff"] and C13["handoff"][-1] == {"to": "pc", "session_id": "host:kf1", "draft": "half a thought about the fixes"}, 5),
          f"Continue on PC posts the session and the draft ({C13['handoff'][-1:]})")
    check(until(lambda: "It opens when you’re at your desk." in page.text_content("#toast"), 4), "and says when it opens")
    page.fill("#sessText", "")
    page.evaluate("document.activeElement.blur()")                   # (the tab bar hides while you type)
    page.click("#tabs button[data-tab=board]")
    page.wait_for_selector("#p-b7c8d9e0")
    if "open" not in (page.get_attribute("#p-b7c8d9e0", "class") or ""):
        page.click("#p-b7c8d9e0 .head")
    page.click("#p-b7c8d9e0 button:has-text('Continue on PC')")
    check(until(lambda: C13["handoff"][-1] == {"to": "pc", "project_id": "b7c8d9e0"}, 5), "a project row's Continue on PC posts the project")

    # Today: next with a countdown, the calendar with overlaps, the list, mail, needs you, results, the brief
    page.click("#tabs button[data-tab=today]")
    check(until(lambda: page.is_visible("#tdIn"), 8), "Today shows what is next")
    tdin = page.text_content("#tdIn")
    check(tdin in ("in 25 min", "in 24 min"), f"a countdown to it from the PC's clock ({tdin})")
    check(page.text_content("#todayDay") == "Monday 21 December", "the day, as the PC words it")
    body = lambda: page.text_content("#todayBody")  # noqa: E731
    check("Overlaps Dentist" in body() and "Overlaps Stand-up" in body(), "the calendar notes the overlaps")
    check("Couldn’t read Family calendar." in body(), "a calendar that could not be read says so")
    check("Robin · Invoice for December" in body() and page.text_content("#tdMailMore") == "3 more in CC · 2 newsletters", "mail rows and the counts line")
    check(page.locator("#todayBody .tk").count() == 1 and "Buy stamps" in body(), "your list: the open tasks")
    page.click("#todayBody .tk >> nth=0 >> .check")
    check(until(lambda: C13["task"][-1] == {"op": "done", "id": "t00000002"}, 5), "the check button posts done")
    check(until(lambda: "Done: Buy stamps." in body() and page.locator("#todayBody .tdline .qundo").count() == 1, 5), "the result line, with Undo")
    page.click("#todayBody .tdline .qundo")
    check(until(lambda: C13["task"][-1] == {"op": "undo", "id": "c0000002"}, 5), "Undo takes it back")
    page.fill("#tdAdd", "call Wren at five")
    page.click("#todayBody .tdadd button")
    check(until(lambda: C13["task"][-1] == {"op": "add", "text": "call Wren at five", "when": "call Wren at five"}, 5), "Add posts the words (when included)")
    check(until(lambda: "Added to your list: call Wren at five." in body() and page.input_value("#tdAdd") == "", 5), "the field empties and the line says what was added")
    check(until(lambda: page.locator("#todayBody .tk:has-text('call Wren at five') .tkx").count() == 1, 5), "the new task is on the list")
    page.click("#todayBody .tk:has-text('call Wren at five') .tkx")
    check(until(lambda: C13["task"][-1]["op"] == "drop", 5), "✕ drops a task")
    res = page.locator("#todayBody .cell:has-text('Budget')")
    check(res.count() == 1 and "Done" in res.text_content() and "Copy back at the PC." in res.text_content(), "Results: the workbench job, its state and the note")
    check(page.locator("#todayBody .cell:has-text('02:00 run finished') .word").text_content() == "Finished", "Results: the scheduled run's state word")
    # a job that was cut off (1.3.1, second round): its reason, not "2 changed", and it can be copied back
    LOST = {"id": "w9f8e7d", "name": "Accounts", "state": "failed", "created": now - 500, "instruction": "tidy", "files": ["in/a.csv"],
            "result": {"t": now - 50, "new": [], "changed": ["out/a.csv"]}, "copied_t": None, "line": "my session window closed while it was working",
            "summary": "1 changed", "session_id": ""}
    T["jobs"].append(LOST)
    P.add_feed({"kind": "event", "event": "result", "job_id": "w9f8e7d", "name": "Accounts", "text": "Accounts stopped."}, phone=True)
    lost = page.locator("#todayBody .cell:has-text('Accounts')")
    check(until(lambda: lost.count() == 1, 8) and lost.locator(".word").text_content() == "Failed" and "bad" in lost.locator(".word").get_attribute("class")
          and "My session window closed while it was working" in lost.text_content() and "Copy back at the PC." in lost.text_content(),
          f"a cut-off job: its reason and the Copy Back note ({lost.text_content() if lost.count() else None})")
    page.click("#tabs button[data-tab=luke]")
    lc = page.locator("#cards .lcard.k-result:has-text('Accounts')")
    check(until(lambda: lc.count() == 1, 8) and "My session window closed" in lc.text_content() and "Copy back at the PC." in lc.text_content(), "…the same on its card")
    lc.locator(".lcx").evaluate("b => b.click()")
    T["jobs"].remove(LOST)
    # the job list could not be read: Today's own rows, with the server's state, never a green Done
    T["today"]["results"].append({"kind": "workbench", "id": "w9f8e7d", "name": "Accounts", "t": now - 50, "state": "stopped",
                                  "line": "Stopped: my session window closed while it was working; 1 changed so far", "actions": ["copy_back", "open"]})
    n_err = len(errors)
    page.route("**/phone/workbench", lambda r: r.abort())
    page.goto(APP + "#today")
    page.reload()
    check(until(lambda: lost.count() == 1, 10) and lost.locator(".word").text_content() == "Stopped" and "bad" in lost.locator(".word").get_attribute("class")
          and "My session window closed" in lost.text_content() and "Copy back at the PC." in lost.text_content(),
          f"without the job list: Stopped, in red, and why ({lost.text_content() if lost.count() else None})")
    page.unroute("**/phone/workbench")
    errors[n_err:] = [e for e in errors[n_err:] if "ERR_FAILED" not in e]              # that list, refused on purpose
    T["today"]["results"].pop()
    page.goto(APP + "#today")
    page.reload()
    check(until(lambda: page.locator("#todayBody .cell:has-text('02:00 run finished')").count() == 1 and lost.count() == 0, 10), "Today again")
    check(page.locator("#todayBody .cell:has-text('02:00 run finished') button:has-text('Open Session')").count() == 1, "Results: Open Session while it is open")
    check("Rewrote the planner's tests." in body(), "what happened while you were away")
    check("message bodies never" in body(), "the privacy line")
    page.click("#tdBriefBtn")
    check(until(lambda: page.is_visible("#tdBrief") and "Stand-up at 08:55" in page.text_content("#tdBrief"), 3), "Show Brief shows the plain brief")
    n_today = len(C13["today"])
    page.click("#tdRefresh")
    check(until(lambda: len(C13["today"]) > n_today and C13["today"][n_today] is True, 5), "Refresh asks for a fresh copy")
    n_today = len(C13["today"])
    page.click("#tdRefresh")
    check(until(lambda: len(C13["today"]) > n_today, 5) and True not in C13["today"][n_today:], "a second Refresh within 15 s reads the cached copy")
    check(page.evaluate("document.documentElement.scrollWidth") <= 360, "Today: no sideways scroll at 360 px")
    page.screenshot(path=os.path.join(SHOTS, "13-today.png"), full_page=True)
    page.click("#todayBody button.td-row:has-text('Kestrel Forge')")
    check(until(lambda: page.is_visible("#v-board") and "open" in (page.get_attribute("#p-a1b2c3d4", "class") or ""), 6), "a project that needs you opens its row")

    # Settings › More: connections (switches only), scheduled work (✕), the record (read only)
    page.click("#tabs button[data-tab=settings]")
    if page.get_attribute("#setMore", "open") is None:
        page.click("#setMore > summary")
    check(until(lambda: page.locator("#connList .cell").count() == 2, 6), "Connections lists the two")
    cl = page.text_content("#connList")
    check("Email · read 5 min ago" in cl and "Calendar · couldn’t read" in cl, f"each with its kind and last read ({cl!r})")
    check(page.locator("#connList .conn-last.bad").count() == 1, "couldn’t read is in red text")
    check(page.locator("#connWrap .footnote").text_content() == "Add or change connections on the PC.", "nothing to add or edit here")
    page.click("#connList .switch >> nth=0")
    check(page.get_attribute("#connList .switch >> nth=0", "aria-checked") == "false", "a switch flips at once")
    check(until(lambda: C13["toggle"] and C13["toggle"][-1] == {"id": "c1", "on": False}, 5), "and posts the toggle")
    page.click("#connList .switch >> nth=1")
    check(until(lambda: page.get_attribute("#connList .switch >> nth=1", "aria-checked") == "true" and "didn’t change" in page.text_content("#toast"), 5),
          "a refused toggle goes back, with a toast")
    check(until(lambda: page.locator("#schedList .cell").count() == 1, 6) and "Next: Tomorrow 02:00" in page.text_content("#schedList"), "Scheduled lists what is set, with its next time")
    page.click("#schedList .tkx")
    check(until(lambda: C13["drop"] and C13["drop"][-1] == ("unwhen", ["0123456789"]), 5) and until(lambda: page.is_hidden("#schedWrap"), 5),
          "✕ cancels a scheduled instruction")
    page.click("#recordBtn")
    check(until(lambda: page.is_visible("#v-record") and page.locator("#recList .rec-row").count() == 2, 6), "Record opens on today's actions")
    check(page.text_content("#recSum") == "Today Luke did two things for you; one request left this PC, the first at 08:12.", f"the header sentence ({page.text_content('#recSum')!r})")
    rl = page.text_content("#recList")
    check("Your words: “tell heron yard to merge the branch”" in rl and "From your phone · Heron Yard" in rl, "an action: its line, your words, who")
    check(page.locator("#recList .rec-row.undone .word").text_content() == "Undone", "an undone action is marked")
    check(page.locator("#recList button").count() == 0 and "Undo at the PC" in page.text_content("#v-record"), "no Undo on the phone")
    check(page.get_attribute("#tabs button[data-tab=settings]", "aria-current") == "page", "Settings stays the current tab")
    page.click("#recTabSent")
    check(until(lambda: "1,234 characters" in page.text_content("#recList"), 5), "Sent out: provider, model and characters")
    sl = page.text_content("#recList")
    check("Profile shared" in sl and "From Work mail, memory" in sl and "Held back: Diary" in sl and C13["ledger"][-1] == ("sent", 1), f"sources, the profile and what was held back ({sl!r})")
    page.click("[data-recdays='7']")
    check(until(lambda: C13["ledger"][-1] == ("sent", 7), 5) and page.get_attribute("[data-recdays='7']", "aria-checked") == "true", "the days filter")
    check(page.evaluate("document.documentElement.scrollWidth") <= 360, "Record: no sideways scroll at 360 px")
    page.screenshot(path=os.path.join(SHOTS, "13-record.png"), full_page=True)
    page.click("#recBack")
    check(until(lambda: page.is_visible("#v-settings"), 4), "Back returns to Settings")

    # ---------------------------------------------------------------- service worker registered for /phone/app/
    check(until(lambda: page.evaluate("navigator.serviceWorker.getRegistration().then(r => r ? r.scope : '')").endswith("/phone/app/"), 8),
          "service worker scope /phone/app/")

    # ---------------------------------------------------------------- unpair
    page.click("#tabs button[data-tab=settings]")
    if page.get_attribute("#setMore", "open") is None:                       # (2026-12-19) pairing is under More
        page.click("#setMore > summary")
    page.click("#unpairBtn")
    page.click("#unpairYes")
    page.wait_for_selector("#v-pair:not([hidden])")
    check(page.evaluate("localStorage.getItem('luke.token')") is None and not P._DB["devices"], "unpaired here and on the PC")

    # ---------------------------------------------------------------- the PC's QR code: https://<pc>/phone/app/#pair=NNNNNN (2026-12-18)
    code = P.make_code()["code"]
    page.goto(APP + "#pair=" + code)
    check(until(lambda: page.is_visible("#v-luke") and page.evaluate("localStorage.getItem('luke.token')"), 10) and len(P._DB["devices"]) == 1,
          "opening the QR code's link pairs this browser at once")
    check(code not in page.evaluate("location.href"), "the code leaves the address bar")
    page.goto(APP + "#pair=123456")
    check(until(lambda: "already paired" in page.text_content("#toast"), 6) and len(P._DB["devices"]) == 1, "a second link on a paired phone pairs nothing")

    # ---------------------------------------------------------------- reduced motion (2026-12-19): no movement, the end state only
    page.emulate_media(reduced_motion="reduce")
    dur = page.evaluate("""[...['tabMark', 'bar'].map(i => getComputedStyle(document.getElementById(i)).transitionDuration),
        getComputedStyle(document.querySelector('#bar .logo')).transitionDuration]""")
    check(all(set(d.replace(" ", "").split(",")) == {"0s"} for d in dur), f"reduced motion: the marker, the header and the logo do not move ({dur})")
    page.click("#tabs button[data-tab=sessions]")
    anims = page.evaluate("document.getAnimations().map(a => { const t = a.effect && a.effect.target; return (t ? (t.id || t.className) : '?') + ':' + (a.animationName || a.constructor.name); })")
    check(not anims, f"reduced motion: changing tab starts no animation ({anims})")
    page.click("#tabs button[data-tab=luke]")
    fb = page.locator("#convo .qfoldbtn")
    if fb.count():
        was = fb.first.get_attribute("aria-expanded")
        fb.first.click()
        now = [page.evaluate("document.querySelectorAll('#convo .gliding').length"), fb.first.get_attribute("aria-expanded")]
        check(now[0] == 0 and now[1] != was, f"reduced motion: a fold opens (or closes) at once, with no glide ({was} -> {now})")
    page.emulate_media(reduced_motion="no-preference")

    # ---------------------------------------------------------------- (1.3.1) Luke's line as a list: drawn as one, as text only
    P.add_feed({"kind": "luke", "text": "Three things are on your list.\n- call the **garage**\n- <b>paper</b>\n- book the boiler", "turn": "tlist"}, phone=True)
    check(until(lambda: page.locator("#convo .msg.luke .text.md li").count() == 3, 8), "a list from Luke is drawn as a list")
    lst = page.evaluate("[...document.querySelectorAll('#convo .msg.luke .text.md')].pop().innerHTML")
    check("<b>garage</b>" in lst and "&lt;b&gt;paper&lt;/b&gt;" in lst and "<p>Three things are on your list.</p>" in lst,
          f"bold drawn, markup kept as text ({lst[:160]})")
    P.add_feed({"kind": "luke", "text": "Plain - not a list.", "turn": "tplain"}, phone=True)
    check(until(lambda: page.locator("#convo .msg.luke .text:not(.md):has-text('Plain - not a list.')").count() == 1, 8), "a plain line stays plain text")

    width = page.evaluate("document.documentElement.scrollWidth")
    check(width <= 360, f"no sideways scroll at 360 px ({width})")
    small = page.evaluate("""[...document.querySelectorAll('button')].filter(b => b.offsetParent && b.getBoundingClientRect().height < 44)
                             .map(b => b.textContent.trim()).slice(0, 5)""")
    check(not small, f"targets at least 44 px tall: {small}")
    br.close()

# The browser logs every non-2xx answer as a console error; two were asked for on purpose (no pairing code open: 410;
# a stale notification: 409). Anything else is a real error.
EXPECTED = ["status of 410", "status of 409", "status of 409", "status of 409", "status of 500"] + [
    "status of 409"] * 5 + ["net::ERR_FAILED"]     # + three changed questions, two not delivered and one lost reply (1.3.1)     # + a refused connection toggle (1.3)     # + a refused press and a refused reply (2026-12-18)
for e in list(errors):
    hit = next((x for x in EXPECTED if e.startswith("Failed to load resource") and x in e), None)
    if hit:
        EXPECTED.remove(hit)
        errors.remove(e)
check(not errors, f"console errors: {errors[:5]}")
check(not foreign, f"requests outside the stand-in: {foreign[:5]}")
check(not any("/fonts/" in u or u.endswith(".woff2") for u in requests), "no font files: the system font stack")
posts = [(o, s) for m, o, s, st in standin.SEEN if m == "POST"]
check(len(posts) > 10 and all(o == BASE and s == "same-origin" for o, s in posts),
      f"every POST from the app: Origin = its own, Sec-Fetch-Site same-origin, never 'null' ({set(posts)})")
api_gets = [(o, s) for m, o, s, st in standin.SEEN if m == "GET" and not st]
check(api_gets and all(s == "same-origin" and o in (None, BASE) for o, s in api_gets), f"API GETs same-origin ({set(api_gets)})")
if fails:
    print("phone.log (tail):\n" + "".join(open(P.LOG_FILE, encoding="utf-8").readlines()[-25:]))
print(f"{ok} passed, {len(fails)} failed" + (": " + "; ".join(fails) if fails else ""))
sys.exit(1 if fails else 0)
