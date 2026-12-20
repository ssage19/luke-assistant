"""Opening a session from the phone, with the installed app unchanged (2026-12-15).
luke_phone against stand-ins only: the server module, the session host (luke_term) and Claude are fakes, so nothing is
opened, typed or sent for real.
    D:\\LUKE\\interface\\server-venv\\Scripts\\python.exe t_phone_open.py
"""
import os
import sys
import tempfile
import threading
import time
import types

TMP = tempfile.mkdtemp(prefix="luke_phone_open_")
os.environ["LUKE_PHONE_FILE"] = os.path.join(TMP, "luke_phone.json")
os.environ["LUKE_PHONE_PORT"] = "18756"
os.environ["LUKE_FCM_KEY"] = os.path.join(TMP, "no-key.json")
sys.path.insert(0, r"D:\LUKE\interface")

# the session host, as luke_phone sees it: row(hid) -> {alive, state}
TERM = types.ModuleType("luke_term")
HOST = {}                                 # hid -> list of (seconds after start, alive, state); the last entry holds
STARTED = {}


def _row(hid):
    if hid not in HOST:
        return None
    el = time.time() - STARTED[hid]
    cur = HOST[hid][0]
    for step in HOST[hid]:
        if el >= step[0]:
            cur = step
    return {"id": hid, "alive": cur[1], "state": cur[2]}


TERM.row = _row
sys.modules["luke_term"] = TERM

import luke_phone as P          # noqa: E402
import luke_projects            # noqa: E402

P.LOG_FILE = type(P.LOG_FILE)(os.path.join(TMP, "phone.log"))
F = r"D:\stand\in"
ROWS = [
    {"id": "p_linked", "sid": "aaaa1111-0000-0000-0000-000000000001", "name": "Yarrow Panel", "folder": F + r"\Yarrow Panel",
     "state": "done", "wait": "", "questions": [], "ask_id": "", "linked": True},
    {"id": "p_closed", "sid": "96814f46-b8ee-41b6-95d3-6f7f82cb3a22", "name": "The Anchored", "folder": F + r"\The Anchored",
     "state": "done", "wait": "", "questions": ["Run the paid steps?"], "ask_id": "q1", "linked": False},
    {"id": "p_perm", "sid": "cccc", "name": "Perm Wait", "folder": F + r"\Perm Wait", "state": "needs_you", "wait": "permission",
     "questions": [], "ask_id": "", "linked": False},
    {"id": "p_window", "sid": "dddd", "name": "Window Ask", "folder": F + r"\Window Ask", "state": "needs_you", "wait": "window",
     "questions": ["?"], "ask_id": "w1", "linked": False},
]
CHANS = [{"id": "ch1", "name": "Yarrow Panel", "cwd": F + r"\Yarrow Panel", "session": ""}]
CALLS = {"dry": [], "start": [], "send": [], "claude": 0}
PLAN = {"mode": "resume", "session": "96814f46-b8ee-41b6-95d3-6f7f82cb3a22"}     # what a dry plan says (tests change it)
START = {"hosted": True, "ok": True, "steps": [(0, True, "working"), (0.6, True, "input")]}
REPLY = {"text": ""}

S = types.ModuleType("fake_srv")
S._PAGE = {"awake": 0.0}
S._MODEL = {"mode": "claude", "status": "ready"}
S.MODES = {}
S.CONFIG = {"systemPrompt": "You are Luke.", "profile": {}, "params": {}, "sessionsHosted": True}
S.board_may_use_claude = lambda: False
S.channels_live = lambda: [dict(c) for c in CHANS]
S._same_folder = lambda a, b: bool(a and b) and os.path.normcase(os.path.normpath(a)) == os.path.normcase(os.path.normpath(b))
S._norm = lambda t: "".join(ch for ch in str(t).lower() if ch.isalnum())
S._mentions = lambda text, name: S._norm(name) in S._norm(text)
S.load_notes = lambda: []
S.port_open = lambda: False
S.pick_startup_mode = lambda: "claude"


def session_send(to, text):
    CALLS["send"].append((to, text))
    return True, "x"


def session_start(folder, resume=False, session="", fresh=None, dry=False, context=False, fork_ok=False):
    name = folder.rsplit("\\", 1)[-1]
    if dry:
        CALLS["dry"].append((folder, session, fresh))
        mode = "new" if fresh else PLAN["mode"]
        return True, {"folder": folder, "name": name, "mode": mode, "session": "" if mode == "new" else PLAN["session"]}
    CALLS["start"].append({"folder": folder, "session": session, "fresh": fresh, "fork_ok": fork_ok})
    if not START["ok"]:
        return False, "that folder does not exist"
    mode = "new" if fresh else PLAN["mode"]
    det = {"folder": folder, "name": name, "mode": mode, "session": "" if mode == "new" else PLAN["session"], "tag": "t"}
    if START["hosted"]:
        hid = f"h{len(CALLS['start'])}"
        HOST[hid], STARTED[hid] = START["steps"], time.time()
        det.update(hosted=True, term=hid)
    return True, det


S.session_send = session_send
S.session_start = session_start
P.SRV = S
luke_projects.board = lambda hours=24, use_claude=False: {"projects": [dict(r) for r in ROWS]}
luke_projects.ago = lambda s: "a moment ago"

fake_claude = types.ModuleType("luke_claude")
fake_claude.DEFAULT_MODEL = "sonnet"


def reply(messages, model, max_out, holder, effort=""):
    CALLS["claude"] += 1
    CALLS["claude_msgs"] = messages
    yield "text", REPLY["text"]
    yield "done", {}


fake_claude.reply = reply
sys.modules["luke_claude"] = fake_claude

P._DB["devices"] = [{"device_id": "d_one", "name": "Pixel"}, {"device_id": "d_two", "name": "Other"}]   # the feed keeps lines only when paired
DEV, DEV2 = {"device_id": "d_one"}, {"device_id": "d_two"}

ok_n = bad_n = 0


def check(cond, what):
    global ok_n, bad_n
    if cond:
        ok_n += 1
    else:
        bad_n += 1
        print("FAIL:", what)


def reset():
    for k in ("dry", "start", "send"):
        CALLS[k].clear()
    P._CONFIRMS.clear(); P._INTENTS.clear(); P._PENDING_OPEN.clear(); P._GOING.clear(); P._RATE.clear()
    P._BOARD["t"] = 0.0
    PLAN.update(mode="resume", session="96814f46-b8ee-41b6-95d3-6f7f82cb3a22")
    START.update(hosted=True, ok=True, steps=[(0, True, "working"), (0.6, True, "input")])


def feed_after(seq):
    return [i for i in P._FEED if i["seq"] > seq]


def seq():
    return P._SEQ["n"]


P.SEND_WAIT_S = 3
P.OPEN_WAIT_S = 4

# ---------------------------------------------------------------- 1. the board as the phone sees it
reset()
rows = {r["id"]: r for r in P.board_rows()}
check(rows["p_linked"]["can_send"] and rows["p_linked"]["opens"] == "", "linked row: sendable, nothing to open")
check(rows["p_closed"]["can_send"] and rows["p_closed"]["opens"] == "open", "closed row: sendable through an open")
check("opens it" in rows["p_closed"]["send_note"], "closed row says sending opens it")
check(not rows["p_perm"]["can_send"], "permission wait: never")
check(not rows["p_window"]["can_send"], "asking in its own window: never")
S.CONFIG["sessionsHosted"] = False
P._BOARD["t"] = 0.0
rows = {r["id"]: r for r in P.board_rows()}
check(not rows["p_closed"]["can_send"], "no session host: a closed row is not sendable (as before)")
S.CONFIG["sessionsHosted"] = True
check(CALLS["start"] == [], "the board opened nothing")

# ---------------------------------------------------------------- 2. prepare + send to a closed project (the installed app's two calls)
reset()
code, body = P.prepare(DEV, {"project_id": "p_closed", "ask_id": "q1", "text": "proceed with Stage Two"})
check(code == 200 and body["confirm_id"].startswith("c_"), "prepare for a closed project: 200")
check("REOPENS IT FIRST" in body["target"]["folder"] and body["target"]["folder"].startswith("The Anchored"),
      "review card's folder line says SEND reopens it")
check(body["target"]["opens"] == "resume" and "96814f46" in body["target"]["note"], "newer fields: opens + note")
check(body["target"]["question"] == "Run the paid steps?", "the question is still shown")
check(CALLS["start"] == [] and len(CALLS["dry"]) == 1 and CALLS["dry"][0][1].startswith("96814f46"), "prepare only planned (dry) the row's conversation")
s0 = seq()
t0 = time.time()
code, body2 = P.send(DEV, {"confirm_id": body["confirm_id"], "text": "proceed with Stage Two"})
took = time.time() - t0
check(code == 200 and body2["ok"] and body2["name"] == "The Anchored", "send: 200 once it was typed in")
check(0.5 < took < 2.5, f"send waited for the input box ({took:.1f}s)")
check(len(CALLS["start"]) == 1 and CALLS["start"][0]["session"].startswith("96814f46") and not CALLS["start"][0]["fresh"]
      and not CALLS["start"][0]["fork_ok"], "opened that conversation by id, not new, not a copy")
check(CALLS["send"] == [("host:h1", "proceed with Stage Two")], "the exact text, once, into the session it opened")
ev = [i.get("event") for i in feed_after(s0)]
check(ev == ["opened", "sent"], f"feed: opened then sent ({ev})")
check(all(i.get("_phone") for i in feed_after(s0)), "both lines go to the PC page too")
check("reopening its conversation 96814f46" in feed_after(s0)[0]["text"], "the opened line says which conversation")
code, b3 = P.send(DEV, {"confirm_id": body["confirm_id"], "text": "proceed with Stage Two"})
check(code == 409 and b3["error"] == "used", "the confirmation is single-use")

# ---------------------------------------------------------------- 3. refusals that must still hold
reset()
code, b = P.prepare(DEV, {"project_id": "p_perm", "text": "go"})
check(code == 409 and b["error"] == "permission_wait", "permission wait refused")
code, b = P.prepare(DEV, {"project_id": "p_window", "ask_id": "w1", "text": "go"})
check(code == 409 and b["error"] == "not_linked", "question in its own window refused")
code, b = P.prepare(DEV, {"project_id": "p_closed", "ask_id": "OLD", "text": "go"})
check(code == 409 and b["error"] == "stale", "changed question still refused")
code, b = P.prepare(DEV, {"project_id": "p_closed", "text": ""})
check(code == 400, "empty text from the installed app refused")
code, b = P.prepare(DEV, {"project_id": "p_closed", "text": "x"})
code2, b2 = P.send(DEV2, {"confirm_id": b["confirm_id"], "text": "x"})
check(code2 == 410 and CALLS["start"] == [], "another phone cannot use the confirmation")
code, b = P.prepare(DEV, {"project_id": "p_closed", "text": "x"})
code2, b2 = P.send(DEV, {"confirm_id": b["confirm_id"], "text": "y"})
check(code2 == 409 and b2["error"] == "mismatch" and CALLS["start"] == [], "changed text: nothing opened")
check(CALLS["send"] == [], "nothing typed in any of the refusals")

# ---------------------------------------------------------------- 4. the plan changed between review and send
reset()
code, b = P.prepare(DEV, {"project_id": "p_closed", "text": "hello"})
PLAN.update(mode="fork")
code, b2 = P.send(DEV, {"confirm_id": b["confirm_id"], "text": "hello"})
check(code == 409 and b2["error"] == "stale" and CALLS["start"] == [], "reviewed as reopen, now a copy: refused, nothing opened")

# ---------------------------------------------------------------- 5. a copy is said on the card and opened with fork_ok
reset()
PLAN.update(mode="fork")
code, b = P.prepare(DEV, {"project_id": "p_closed", "text": "hello"})
check(code == 200 and "LINKED COPY" in b["target"]["folder"] and b["target"]["opens"] == "copy", "copy: the card says so")
code, b2 = P.send(DEV, {"confirm_id": b["confirm_id"], "text": "hello"})
check(code == 200 and CALLS["start"][0]["fork_ok"], "copy opened only with fork_ok after the review")

# ---------------------------------------------------------------- 6. slow to come up: the app is told the truth, the PC finishes it
reset()
START["steps"] = [(0, True, "working"), (3.6, True, "input")]
code, b = P.prepare(DEV, {"project_id": "p_closed", "text": "slow one"})
s0 = seq()
t0 = time.time()
code, b2 = P.send(DEV, {"confirm_id": b["confirm_id"], "text": "slow one"})
check(code == 502 and b2["error"] == "no_ack" and "still opening" in b2["message"] and "Don't send it again" in b2["message"],
      "not ready in time: 502 with the reason")
check(time.time() - t0 < P.SEND_WAIT_S + 1, "the answer came before the app's 35 s")
code, b3 = P.prepare(DEV, {"project_id": "p_closed", "text": "slow one"})
check(code == 409 and "already waiting" in b3["message"], "the same message again while it waits: refused")
time.sleep(1.5)
check(CALLS["send"] == [("host:h1", "slow one")], "delivered once when it was ready")
check([i.get("event") for i in feed_after(s0)] == ["opened", "sent"], "feed says it went")
check(("p_closed", "slow one") not in P._GOING, "no longer waiting")

# ---------------------------------------------------------------- 7. never ready / closed / at a prompt
reset()
START["steps"] = [(0, True, "working")]
code, b = P.prepare(DEV, {"project_id": "p_closed", "text": "never"})
s0 = seq()
code, b2 = P.send(DEV, {"confirm_id": b["confirm_id"], "text": "never"})
time.sleep(P.OPEN_WAIT_S - P.SEND_WAIT_S + 0.8)
check(CALLS["send"] == [] and [i.get("event") for i in feed_after(s0)][-1] == "not_sent", "never ready: not sent, and the feed says so")
check("never" in feed_after(s0)[-1]["text"], "the not-sent line carries the message")
reset()
START["steps"] = [(0, True, "working"), (0.4, False, "ended")]
code, b = P.prepare(DEV, {"project_id": "p_closed", "text": "closed"})
code, b2 = P.send(DEV, {"confirm_id": b["confirm_id"], "text": "closed"})
check(code == 409 and "closed before it was ready" in b2["message"] and CALLS["send"] == [], "closed while opening: 409, not sent")
reset()
START["steps"] = [(0, True, "prompt"), (1.0, True, "input")]
code, b = P.prepare(DEV, {"project_id": "p_closed", "text": "after prompt"})
s0 = seq()
code, b2 = P.send(DEV, {"confirm_id": b["confirm_id"], "text": "after prompt"})
ev = [i.get("event") for i in feed_after(s0)]
check(code == 200 and ev == ["opened", "waiting", "sent"], f"a Claude Code prompt first: one waiting line, then sent ({ev})")

# ---------------------------------------------------------------- 8. the session host would not start: a window, nothing passed in
reset()
START["hosted"] = False
code, b = P.prepare(DEV, {"project_id": "p_closed", "text": "w"})
code, b2 = P.send(DEV, {"confirm_id": b["confirm_id"], "text": "w"})
check(code == 409 and b2["error"] == "cannot_open" and "nothing was passed in" in b2["message"] and CALLS["send"] == [],
      "window fallback: said, nothing typed")
reset()
START["ok"] = False
code, b = P.prepare(DEV, {"project_id": "p_closed", "text": "w"})
code, b2 = P.send(DEV, {"confirm_id": b["confirm_id"], "text": "w"})
check(code == 409 and b2["error"] == "cannot_open", "start failed: 409 cannot_open")

# ---------------------------------------------------------------- 9. a NEW conversation, remembered from the chat turn
reset()
offer, unknown, req = P._offer_for([{"verb": "start_session", "args": ["The Anchored"]},
                                    {"verb": "tell", "args": ["The Anchored", "proceed with Stage Two"]}],
                                   "can you open a new session for The Anchored and have it proceed with Stage Two")
check(offer and offer["fresh"] and offer["text"] == "proceed with Stage Two" and not req, "start + tell + 'new' -> a fresh offer")
offer2, _u, _r = P._offer_for([{"verb": "start_session", "args": ["The Anchored"]},
                               {"verb": "tell", "args": ["The Anchored", "proceed"]}], "open The Anchored and tell it to proceed")
check(offer2 and not offer2["fresh"], "start + tell without a 'new' word -> not fresh (as the page)")
offer3, _u, _r = P._offer_for([{"verb": "tell", "args": ["The Anchored", "proceed"]}], "tell the anchored to proceed")
check(offer3 and not offer3["fresh"], "a tell alone -> not fresh")
P._INTENTS["d_one"] = {"project_id": "p_closed", "text": "proceed with Stage Two", "fresh": True, "t": time.time()}
code, b = P.prepare(DEV, {"project_id": "p_closed", "ask_id": "q1", "text": "proceed with Stage Two"})
check(code == 200 and "NEW CONVERSATION" in b["target"]["folder"] and b["target"]["question"] == "", "fresh intent -> the card says new")
check(CALLS["dry"][-1][2] is True, "planned as new")
code, b2 = P.send(DEV, {"confirm_id": b["confirm_id"], "text": "proceed with Stage Two"})
check(code == 200 and CALLS["start"][0]["fresh"] is True, "opened as a new conversation")
reset()
P._INTENTS["d_one"] = {"project_id": "p_closed", "text": "something else", "fresh": True, "t": time.time()}
code, b = P.prepare(DEV, {"project_id": "p_closed", "text": "proceed with Stage Two"})
check(code == 200 and "REOPENS" in b["target"]["folder"], "intent for other words: not fresh")
P._INTENTS["d_two"] = {"project_id": "p_closed", "text": "proceed with Stage Two", "fresh": True, "t": time.time()}
P._INTENTS.pop("d_one", None)
code, b = P.prepare(DEV, {"project_id": "p_closed", "text": "proceed with Stage Two"})
check("REOPENS" in b["target"]["folder"], "another phone's intent does not apply")
P._INTENTS["d_one"] = {"project_id": "p_closed", "text": "proceed with Stage Two", "fresh": True, "t": time.time() - 700}
code, b = P.prepare(DEV, {"project_id": "p_closed", "text": "proceed with Stage Two"})
check("REOPENS" in b["target"]["folder"], "an old intent does not apply")
reset()
P._INTENTS["d_one"] = {"project_id": "p_linked", "text": "hi", "fresh": True, "t": time.time()}
code, b = P.prepare(DEV, {"project_id": "p_linked", "text": "hi"})
check(code == 200 and "NEW CONVERSATION" in b["target"]["folder"], "new conversation beside an open one, when asked")
reset()
code, b = P.prepare(DEV, {"project_id": "p_linked", "text": "hi"})
code, b2 = P.send(DEV, {"confirm_id": b["confirm_id"], "text": "hi"})
check(code == 200 and CALLS["start"] == [] and CALLS["send"] == [("ch1", "hi")], "an open project: plain send as before, nothing opened")

# ---------------------------------------------------------------- 10. "open X" with no message: asked, then a yes in the chat
reset()
line = P._ask_open("d_one", {"row": ROWS[1], "fresh": False})
check("Reopen The Anchored's last conversation (96814f46)" in line and line.endswith("Say yes to open it."), "open-only: exact question")
check("d_one" in P._PENDING_OPEN and CALLS["start"] == [], "pending, nothing opened")
check(P._answer_pending("d_two", "yes") is None and CALLS["start"] == [], "another phone's yes does nothing")
said = P._answer_pending("d_one", "yes please")
check(said and said.startswith("Opening The Anchored") and len(CALLS["start"]) == 1, "yes -> opened")
check(P._answer_pending("d_one", "yes") is None and len(CALLS["start"]) == 1, "a second yes opens nothing more")
reset()
P._ask_open("d_one", {"row": ROWS[1], "fresh": False})
check(P._answer_pending("d_one", "no, leave it").startswith("All right") and CALLS["start"] == [], "no -> nothing opened")
reset()
P._ask_open("d_one", {"row": ROWS[1], "fresh": False})
check(P._answer_pending("d_one", "what is it doing?") is None and "d_one" not in P._PENDING_OPEN, "anything else drops it")
check(P._answer_pending("d_one", "yes") is None and CALLS["start"] == [], "...so a later yes opens nothing")
reset()
P._ask_open("d_one", {"row": ROWS[1], "fresh": False})
P._PENDING_OPEN["d_one"]["t"] -= P.CONFIRM_TTL + 1
check(P._answer_pending("d_one", "yes") is None and CALLS["start"] == [], "an old question: a yes opens nothing")
reset()
check(P._ask_open("d_one", {"row": ROWS[0], "fresh": False}) == "Yarrow Panel is already open in Luke on the PC.", "already open")
check("can't open Perm Wait" in P._ask_open("d_one", {"row": ROWS[2], "fresh": False}), "permission row: can't")
check(P._ask_open("d_one", {"row": ROWS[1], "fresh": True}).startswith("Start a new conversation in The Anchored"), "new: asked as new")
P._answer_pending("d_one", "yes")
check(CALLS["start"][-1]["fresh"] is True, "...and opened new")
reset()
P._ask_open("d_one", {"row": ROWS[1], "fresh": False})
PLAN.update(session="eeee2222-0000-0000-0000-000000000000")
check("changed" in P._answer_pending("d_one", "yes") and CALLS["start"] == [], "the conversation changed before the yes: nothing opened")
for y in ("yes", "Yes.", "yeah", "ok", "okay, go ahead", "sure", "Luke, yes", "yes please", "do it", "open it"):
    check(P.YES_RE.match(y), f"yes: {y!r}")
for n in ("yes but call it Trip1", "yesterday", "yes and tell it to stop", "okay so what is it doing", "no"):
    check(not P.YES_RE.match(n), f"not a plain yes: {n!r}")

# ---------------------------------------------------------------- 11. rate limit
reset()
for i in range(P.OPEN_PER_HOUR):
    P._ask_open("d_one", {"row": ROWS[1], "fresh": False}); P._answer_pending("d_one", "yes")
P._ask_open("d_one", {"row": ROWS[1], "fresh": False})
check("sessions opened from the phone this hour" in P._answer_pending("d_one", "yes")
      and len(CALLS["start"]) == P.OPEN_PER_HOUR, "the seventh open in an hour is refused")

# ---------------------------------------------------------------- 12. whole chat turns (Claude stand-in)
reset()
REPLY["text"] = "[[do: start_session | The Anchored]]\n[[do: tell | The Anchored | proceed with Stage Two]]"
tid = P.start_turn(DEV, "can you open a new session for The Anchored and have it proceed with Stage Two")
for _ in range(50):
    if not P._TURNS[tid]["busy"]:
        break
    time.sleep(0.05)
t = P._TURNS[tid]
check(t["offer"] and t["offer"]["project_id"] == "p_closed" and "fresh" not in t["offer"], "turn: the offer card the app knows")
check("Review it below to send." in t["text"] and "start a new conversation in The Anchored" in t["text"], f"turn says what SEND will do: {t['text']!r}")
check("has to be done at the PC" not in t["text"], "no 'has to be done at the PC'")
check(P._INTENTS["d_one"]["fresh"] is True, "the new-conversation wish is kept for prepare")
check(CALLS["start"] == [], "the turn opened nothing")
ctx = CALLS["claude_msgs"][-1]["content"]
check("not open on the PC: a message to it, once reviewed, reopens its conversation first" in ctx, "model sees what a message would do")
check("Sessions CAN be opened from here" in ctx, "model is told sessions can be opened")
reset()
REPLY["text"] = "Sure. [[do: resume_session | The Anchored]]"
tid = P.start_turn(DEV, "open the anchored")
while P._TURNS[tid]["busy"]:
    time.sleep(0.05)
t = P._TURNS[tid]
check(t["text"].startswith("Reopen The Anchored's last conversation") and t["offer"] is None, "open-only turn: the exact question")
n_claude = CALLS["claude"]
tid = P.start_turn(DEV, "yes")
while P._TURNS[tid]["busy"]:
    time.sleep(0.05)
check(P._TURNS[tid]["text"].startswith("Opening The Anchored") and CALLS["claude"] == n_claude and len(CALLS["start"]) == 1,
      "the yes turn opened it without asking the model")
reset()
REPLY["text"] = "Done. [[do: mode | fast]]"
tid = P.start_turn(DEV, "switch to fast")
while P._TURNS[tid]["busy"]:
    time.sleep(0.05)
check("has to be done at the PC" in P._TURNS[tid]["text"], "other verbs are still refused")

print(f"{ok_n} passed, {bad_n} failed")
sys.exit(1 if bad_n else 0)
