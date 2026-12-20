"""The phone opens sessions, sends straight, and brings answers back (2026-12-15, "seamless"), installed app unchanged.
luke_phone against stand-ins only: the server module, the session host (luke_term), the timeline and Claude are fakes,
so nothing is opened, typed or sent for real.
    D:\\LUKE\\interface\\server-venv\\Scripts\\python.exe t_phone_open.py
"""
import os
import sys
import tempfile
import time
import types
from pathlib import Path

TMP = tempfile.mkdtemp(prefix="luke_phone_open_")
os.environ["LUKE_PHONE_FILE"] = os.path.join(TMP, "luke_phone.json")
os.environ["LUKE_PHONE_PORT"] = "18756"
os.environ["LUKE_FCM_KEY"] = os.path.join(TMP, "no-key.json")
IFACE = next(p for p in __import__("pathlib").Path(__file__).resolve().parents if (p / "interface" / "luke_server.py").exists()) / "interface"
sys.path.insert(0, str(IFACE))

# ---------------------------------------------------------------- the session host, as luke_phone sees it
TERM = types.ModuleType("luke_term")
HOST = {}                                 # hid -> [(seconds after start, alive, state, extra dict)]; the last reached step holds
STARTED = {}


def _row(hid):
    if hid not in HOST:
        return None
    el = time.time() - STARTED[hid]
    cur = HOST[hid][0]
    for step in HOST[hid]:
        if el >= step[0]:
            cur = step
    r = {"id": hid, "alive": cur[1], "state": cur[2], "conv": CONV.get(hid, "")}
    r.update(cur[3] if len(cur) > 3 else {})
    return r


TERM.row = _row
KEYS = []                                 # what was pressed / typed into a hosted session: (hid, data)


def _screen(hid):
    r = _row(hid) or {}
    return [], {"state": r.get("state", "unknown"), "prompt": r.get("prompt")}


TERM.screen = _screen
TERM.keys = lambda hid, data: KEYS.append((hid, data)) or True
sys.modules["luke_term"] = TERM
TL = types.ModuleType("luke_timeline")
TL.timeline = lambda folder, hours=24.0, today=False: {"said": f"{Path(folder).name} today: 2 turns finished.",
                                                         "items": [{"line": "Finished a turn"}, {"line": "I passed in: “x”"}]}
sys.modules["luke_timeline"] = TL

import luke_phone as P          # noqa: E402
import luke_projects            # noqa: E402

P.LOG_FILE = type(P.LOG_FILE)(os.path.join(TMP, "phone.log"))
F = r"D:\stand\in"
ROWS = [
    {"id": "p_yarrow", "sid": "2b4341b9-0000-0000-0000-000000000001", "name": "Yarrow Panel", "folder": F + r"\Yarrow Panel",
     "state": "done", "wait": "", "questions": [], "ask_id": "", "linked": True},
    {"id": "p_ans", "sid": "96814f46-b8ee-41b6-95d3-6f7f82cb3a22", "name": "The Anchored", "folder": F + r"\The Anchored",
     "state": "done", "wait": "", "questions": [], "ask_id": "", "linked": False},
    {"id": "p_perm", "sid": "cccc", "name": "Perm Wait", "folder": F + r"\Perm Wait", "state": "needs_you", "wait": "permission",
     "questions": [], "ask_id": "", "linked": False},
    {"id": "p_window", "sid": "dddd", "name": "Window Ask", "folder": F + r"\Window Ask", "state": "needs_you", "wait": "window",
     "questions": ["?"], "ask_id": "w1", "linked": False},
    {"id": "p_asks", "sid": "eeee1111-0000-0000-0000-000000000000", "name": "Heron Asks", "folder": F + r"\Heron Asks",
     "state": "needs_you", "wait": "", "questions": ["Delete the old builds?"], "ask_id": "q9", "linked": False},
]
BASE_CHANS = [{"id": "ch1", "name": "Yarrow Panel", "cwd": F + r"\Yarrow Panel", "session": "2b4341b9"}]
CHANS = list(BASE_CHANS)
CONV = {}
FOLDER = {}                               # hid -> folder, for sessions the stand-in host opened
CALLS = {"dry": [], "start": [], "send": [], "claude": 0, "haiku": 0}
PLAN = {"mode": "resume", "session": "96814f46-b8ee-41b6-95d3-6f7f82cb3a22"}
START = {"hosted": True, "ok": True, "steps": [(0, True, "working"), (0.6, True, "input")]}
REPLY = {"text": ""}
TAIL = {}                                 # conversation id -> messages the transcript ends with
PROJ = Path(TMP) / "projects" / "D--stand-in"
PROJ.mkdir(parents=True)

S = types.ModuleType("fake_srv")
S._PAGE = {"awake": 0.0}
S._MODEL = {"mode": "claude", "status": "ready"}
S.MODES = {}
S.CONFIG = {"systemPrompt": "You are Luke.", "profile": {}, "params": {}, "sessionsHosted": True}
S.CLAUDE_PROJECTS = Path(TMP) / "projects"
S.board_may_use_claude = lambda: False
def channels_live():
    out = [dict(c) for c in CHANS]
    for hid, fol in FOLDER.items():                    # as the real one: Luke's hosted sessions are listed too
        r = _row(hid)
        if r and r["alive"] and not any(c.get("term") == hid for c in out):
            out.append({"id": "host:" + hid, "name": Path(fol).name, "cwd": fol, "hosted": True, "term": hid,
                        "state": r["state"], "session": r["conv"][:8]})
    return out


S.channels_live = channels_live
S._same_folder = lambda a, b: bool(a and b) and os.path.normcase(os.path.normpath(a)) == os.path.normcase(os.path.normpath(b))
S._norm = lambda t: "".join(ch for ch in str(t).lower() if ch.isalnum())
S._mentions = lambda text, name: bool(S._norm(name)) and S._norm(name) in S._norm(text)
S.load_notes = lambda: []
S.port_open = lambda: False
S.pick_startup_mode = lambda: "claude"
S.session_detail = lambda sid: {"age_s": 120, "reply": f"REPORT-{sid}: three open items remain."}
S.tail_messages = lambda f: TAIL.get(Path(f).stem, [])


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
        FOLDER[hid] = folder
        CONV[hid] = det["session"] or f"0000000{len(CALLS['start'])}-new0-0000-0000-000000000000"
        det.update(hosted=True, term=hid)
    return True, det


S.session_send = session_send
S.session_start = session_start
P.SRV = S
luke_projects.board = lambda hours=24, use_claude=False: {"projects": [dict(r) for r in ROWS]}
luke_projects.ago = lambda s: "2 minutes ago"

fake_claude = types.ModuleType("luke_claude")
fake_claude.DEFAULT_MODEL = "sonnet"


def reply(messages, model, max_out, holder, effort=""):
    if model == "haiku":
        CALLS["haiku"] += 1
        yield "text", "SUMMARY: it closed two items; 1) ship it or 2) wait?"
        yield "done", {}
        return
    CALLS["claude"] += 1
    CALLS["claude_msgs"] = messages
    yield "text", REPLY["text"]
    yield "done", {}


fake_claude.reply = reply
sys.modules["luke_claude"] = fake_claude

P._DB["devices"] = [{"device_id": "d_one", "name": "Pixel"}, {"device_id": "d_two", "name": "Other"}]
P._save = lambda: None
DEV, DEV2 = {"device_id": "d_one"}, {"device_id": "d_two"}
P.SEND_WAIT_S = 3
P.OPEN_WAIT_S = 4

ok_n = bad_n = 0


def check(cond, what):
    global ok_n, bad_n
    if cond:
        ok_n += 1
    else:
        bad_n += 1
        print("FAIL:", what)


def settle():
    """Let background deliveries and watches end (they stop when their session is no longer known)."""
    for h in list(HOST):
        HOST[h] = [(0, False, "ended")]
    time.sleep(2.5)


def reset():
    settle()
    for k in ("dry", "start", "send"):
        CALLS[k].clear()
    for d in (P._CONFIRMS, P._INTENTS, P._GOING, P._RATE, P._FOCUS, P._OPENED, P._GUESS, P._WATCHERS, P._LAST_REPLY, HOST, STARTED, CONV, TAIL, FOLDER):
        d.clear()
    P._DB["aliases"] = {}
    sys.modules["luke_phone_chat"]._ASKED.clear()          # a question put instead of acting (2026-12-19)
    CHANS[:] = [dict(c) for c in BASE_CHANS]
    P._BOARD["t"] = 0.0
    PLAN.update(mode="resume", session="96814f46-b8ee-41b6-95d3-6f7f82cb3a22")
    START.update(hosted=True, ok=True, steps=[(0, True, "working"), (0.6, True, "input")])


def feed_after(seq):
    return [i for i in P._FEED if i["seq"] > seq]


def seq():
    return P._SEQ["n"]


def wait_for(cond, limit=8.0):
    end = time.time() + limit
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.1)
    return cond()


def turn(said, model_text, mended=False):
    REPLY["text"] = model_text
    tid = P.start_turn(DEV, said, "voice" if mended else "phone", mended)
    wait_for(lambda: not P._TURNS[tid]["busy"], 10)
    return P._TURNS[tid]


ROW = {r["id"]: r for r in ROWS}

# ================================================================ 1. the board
reset()
rows = {r["id"]: r for r in P.board_rows()}
check(rows["p_yarrow"]["can_send"] and rows["p_yarrow"]["opens"] == "", "open project: sendable")
check(rows["p_ans"]["can_send"] and rows["p_ans"]["opens"] == "open" and "opens it" in rows["p_ans"]["send_note"], "closed: sendable by opening")
check(not rows["p_perm"]["can_send"] and not rows["p_window"]["can_send"], "permission wait / question in its own window: never")
check(rows["p_asks"]["can_send"] and rows["p_asks"]["opens"] == "open", "a closed project asking a question: reopens the asker")
S.CONFIG["sessionsHosted"] = False
P._BOARD["t"] = 0.0
check(not {r["id"]: r for r in P.board_rows()}["p_ans"]["can_send"], "no session host: closed is not sendable")
S.CONFIG["sessionsHosted"] = True
check(CALLS["start"] == [] and CALLS["dry"] == [], "the board neither opened nor planned anything")

# ================================================================ 2. where a message goes (the bug of 10:00: a second, older conversation)
reset()
CHANS.append({"id": "host:hNEW", "name": "The Anchored", "cwd": F + r"\The Anchored", "hosted": True, "term": "hNEW",
              "state": "input", "session": "aaaa0000"})
d = P.route(ROW["p_ans"])
check(d["how"] == "send" and d["chan"]["id"] == "host:hNEW", "a message goes to the session open in the folder, not the row's old conversation")
CHANS[-1]["state"] = "working"
d = P.route(ROW["p_ans"])
check(d["how"] == "wait" and d["hid"] == "hNEW", "busy: it waits for that session")
CHANS[-1]["state"] = "prompt"
check(P.route(ROW["p_ans"])["how"] == "refuse", "at a prompt: refused")
CHANS[-1]["state"] = "input"
CHANS.append({"id": "chX", "name": "The Anchored", "cwd": F + r"\The Anchored", "session": "bbbb"})
check(P.route(ROW["p_ans"])["how"] == "send" and P.route(ROW["p_ans"])["chan"]["id"] == "host:hNEW",
      "a window and Luke's session: Luke's (the one he can type into)")
CHANS.append({"id": "host:hTWO", "name": "The Anchored", "cwd": F + r"\The Anchored", "hosted": True, "term": "hTWO", "state": "input", "session": "cccc"})
CHANS[-3]["connected_s"], CHANS[-1]["connected_s"] = 400, 30
check(P.route(ROW["p_ans"])["chan"]["id"] == "host:hTWO", "two of Luke's sessions: he takes the most recently started, never refuses")
P._OPENED[P._fkey(F + r"\The Anchored")] = {"hid": "hNEW", "t": time.time(), "did": "d_one"}
check(P.route(ROW["p_ans"])["chan"]["id"] == "host:hNEW", "...and the one the phone last used wins")
reset()
CHANS.append({"id": "host:hX", "name": "Heron Asks", "cwd": F + r"\Heron Asks", "hosted": True, "term": "hX", "state": "input", "session": "ffff9999"})
d = P.route(ROW["p_asks"])
check(d["how"] == "open" and CALLS["dry"][-1][1].startswith("eeee1111"), "an answer to a question: never another conversation; the asker is reopened")

# ================================================================ 3. the review card (installed app's two calls)
reset()
code, b = P.prepare(DEV, {"project_id": "p_ans", "text": "proceed with Stage Two"})
check(code == 200 and "REOPENS IT FIRST" in b["target"]["folder"] and b["target"]["opens"] == "resume", "card for a closed project")
s0 = seq()
code, b2 = P.send(DEV, {"confirm_id": b["confirm_id"], "text": "proceed with Stage Two"})
check(code == 200 and CALLS["send"] == [("host:h1", "proceed with Stage Two")], "SEND opened it and typed it in")
check([i.get("event") for i in feed_after(s0)] == ["opened", "sent"], "feed: opened, sent")
check(P.send(DEV, {"confirm_id": b["confirm_id"], "text": "proceed with Stage Two"})[0] == 409, "single use")
reset()
CHANS.append({"id": "host:hB", "name": "The Anchored", "cwd": F + r"\The Anchored", "hosted": True, "term": "hB", "state": "working", "session": "aaaa"})
HOST["hB"], STARTED["hB"], CONV["hB"] = [(0, True, "working"), (0.8, True, "input")], time.time(), "aaaa"
code, b = P.prepare(DEV, {"project_id": "p_ans", "text": "next"})
check(code == 200 and "BUSY" in b["target"]["folder"], "card for a busy session says so")
code, b2 = P.send(DEV, {"confirm_id": b["confirm_id"], "text": "next"})
check(code == 200 and CALLS["send"] == [("host:hB", "next")] and CALLS["start"] == [], "busy: typed in when it finished, nothing opened")
reset()
for pid, err in (("p_perm", "permission_wait"), ("p_window", "not_linked")):
    code, b = P.prepare(DEV, {"project_id": pid, "ask_id": ROW[pid]["ask_id"], "text": "go"})
    check(code == 409 and b["error"] == err, f"card refused: {pid}")
code, b = P.prepare(DEV, {"project_id": "p_ans", "text": "x"})
check(P.send(DEV2, {"confirm_id": b["confirm_id"], "text": "x"})[0] == 410, "another phone cannot use it")
code, b = P.prepare(DEV, {"project_id": "p_ans", "text": "x"})
check(P.send(DEV, {"confirm_id": b["confirm_id"], "text": "y"})[1]["error"] == "mismatch", "changed text refused")
code, b = P.prepare(DEV, {"project_id": "p_ans", "text": "hello"})
PLAN.update(mode="fork")
check(P.send(DEV, {"confirm_id": b["confirm_id"], "text": "hello"})[1]["error"] == "stale", "plan changed after review: refused")
check(CALLS["start"] == [] and CALLS["send"] == [], "none of the refusals opened or typed anything")
reset()
START["steps"] = [(0, True, "working"), (3.6, True, "input")]
code, b = P.prepare(DEV, {"project_id": "p_ans", "text": "slow"})
code, b2 = P.send(DEV, {"confirm_id": b["confirm_id"], "text": "slow"})
check(code == 502 and "Don't send it again" in b2["message"], "slow to open: the app is told it is coming")
check(wait_for(lambda: CALLS["send"] == [("host:h1", "slow")], 3), "...and it went in once")

# ================================================================ 4. chat turns: straight, no "say yes"
reset()
t = turn("open The Anchored", "[[do: resume_session | The Anchored]]")
check(t["text"] == "Certainly. I'm opening The Anchored now." and t["offer"] is None,
      f"open only: opened at once ({t['text']!r})")
check(len(CALLS["start"]) == 1 and not CALLS["start"][0]["fresh"], "one start, not new")
check("Say yes" not in t["text"], "no yes asked")
reset()
t = turn("can you open another session for the YarrowPanel project, I want to review any open items there.",
         "[[do: resume_session | Yarrow Panel]]\n[[do: tell | Yarrow Panel | Review any open items and list them.]]")
check(len(CALLS["start"]) == 1 and CALLS["start"][0]["fresh"] is True, "'another session': a NEW conversation even though the model wrote resume")
check(t["text"] == "Certainly. I'm opening Yarrow Panel in a new conversation and passing that along." and t["offer"] is None, f"the purpose goes in with it ({t['text']!r})")
check(wait_for(lambda: CALLS["send"] == [("host:h1", "Review any open items and list them.")], 3), "typed into the new session once ready")
check(not any(c == ("ch1", "Review any open items and list them.") for c in CALLS["send"]), "not into the old Yarrow Panel session")
reset()
t = turn("tell The Anchored to proceed with Stage Two", "[[do: tell | The Anchored | proceed with Stage Two]]")
check(t["offer"] is None and t["text"] == "Certainly. I'm opening The Anchored and passing that along.", "named + closed: opened and passed in, no card, no echo")
check(wait_for(lambda: CALLS["send"] == [("host:h1", "proceed with Stage Two")], 3), "delivered")
reset()
t = turn("tell Yarrow Panel to run the tests", "[[do: tell | Yarrow Panel | run the tests]]")
check(t["text"] == "Done. I've passed that to Yarrow Panel." and CALLS["send"] == [("ch1", "run the tests")], "named + open: sent at once, no echo")
check(CALLS["start"] == [], "nothing opened")
t = turn("and tell it to commit afterwards", "[[do: tell | Yarrow Panel | commit afterwards]]")
check(t["text"] == "Done. I've passed that to Yarrow Panel." and CALLS["send"][-1] == ("ch1", "commit afterwards"), "'it' = the project just talked about: straight")
reset()
t = turn("tell Perm Wait to go on", "[[do: tell | Perm Wait | go on]]")
check("allow it at the PC" in t["text"] and CALLS["send"] == [] and CALLS["start"] == [], f"permission wait: said, nothing done ({t['text']!r})")
t = turn("open the window ask", "[[do: resume_session | Window Ask]]")
check(CALLS["start"] == [], "a question asked in its own window: not reopened")
t = turn("tell Ghost Ship hi", "[[do: tell | Ghost Ship | hi]]")
check("couldn’t find one project called Ghost Ship" in t["text"], "unknown project: said")
t = turn("switch to fast", "Done. [[do: mode | fast]]")
check("[[" not in t["text"] and "mode" not in str(CALLS), "the mode action does nothing (Claude only, changed on purpose 2026-12-16)")

# ================================================================ 5. he takes charge: no card, ever, from a chat turn
reset()
t = turn("can you have our game proceed with the next list of open cards", "[[do: tell | The Anchored | proceed with the next list of open cards]]")
# CHANGED ON PURPOSE (2026-12-19, M2): a project the user did not name is asked about once; his yes sends it
check(t["offer"] is None and t["text"] == "Tell The Anchored: “proceed with the next list of open cards”? Reply yes to do it." and CALLS["send"] == [] and CALLS["start"] == [], f"guessed project: asked once, nothing done ({t['text']!r})")
t = turn("yes", "")
check(t["text"] == "Certainly. I'm opening The Anchored and passing that along.", f"...his yes carries it out ({t['text']!r})")
check(wait_for(lambda: CALLS["send"] == [("host:h1", "proceed with the next list of open cards")], 3), "...delivered")
check(wait_for(lambda: P._DB["aliases"].get(P._fkey(F + r"\The Anchored")) == ["game"], 3), "and 'our game' is remembered for The Anchored")
reset()
P._DB["aliases"] = {P._fkey(F + r"\The Anchored"): ["game"]}
check("[About The Anchored" in P._context("how is our game doing?", "d_one"), "a remembered name brings the project's report")
reset()
P._GUESS["d_one"] = {"project_id": "p_ans", "said": "tell our panel to stop", "t": time.time()}
P._learn_alias("d_one", ROW["p_ans"])
check(P._DB["aliases"] == {}, "never learns a word from another project's name ('panel' is Yarrow Panel's)")
reset()
t = turn("tell The Anchored to delete the old builds", "[[do: tell | The Anchored | delete the old builds]]", mended=True)
check(t["offer"] is None and wait_for(lambda: CALLS["send"] == [("host:h1", "delete the old builds")], 3), "a mended recording: done at once too")
reset()
t = turn("start a session in the YarrowRackPanel directory, then ask it if there are any additional checks",
         "[[do: start_session | YarrowRackPanel]]\n[[do: tell | YarrowRackPanel | Are there any additional checks to be done?]]")
check(t["offer"] is None and t["text"] == "Done. I've passed that to Yarrow Panel." and CALLS["send"] == [("ch1", "Are there any additional checks to be done?")],
      f"the user's own spelling of the project (seen 2026-12-15): found and sent ({t['text']!r})")
reset()
P._post_reply("d_one", ROW["p_ans"], "Start 1, 2 and 4 now. Give me the go-ahead on the four sheets.")
check(P._FOCUS["d_one"]["project_id"] == "p_ans", "an answer reaching the phone makes that project the topic")
ctx = P._context("yes, go ahead", "d_one")
check("This phone conversation is about The Anchored" in ctx and "go-ahead on the four sheets" in ctx, "the model sees who 'yes, go ahead' is for")
CHANS.append({"id": "host:hA", "name": "The Anchored", "cwd": F + r"\The Anchored", "hosted": True, "term": "hA", "state": "input", "session": "96814f46"})
t = turn("yes, go ahead", "[[do: tell | The Anchored | Yes, go ahead.]]")
check(t["text"] == "Done. I've passed that to The Anchored." and CALLS["send"] == [("host:hA", "Yes, go ahead.")], "answering a session's question from the phone: straight")
t = turn("can you have it check what other work can be done that doesnt require Unreal Engine",
         "[[do: tell | The Anchored | Check what other work can be done that doesn't require Unreal Engine.]]")
check(t["offer"] is None and CALLS["send"][-1][0] == "host:hA", "'have it …' after its answer: straight (was a card on 2026-12-15)")
reset()
CHANS[:] = [{"id": "chA", "name": "Yarrow Panel", "cwd": F + r"\Yarrow Panel", "session": "2b4341b9"},
            {"id": "chB", "name": "Yarrow Panel", "cwd": F + r"\Yarrow Panel", "session": "77770000"}]
c, why = P.target_of(dict(ROW["p_yarrow"], questions=["?"], state="needs_you"))
check(c and c["id"] == "chA", "an answer with two sessions open: the one holding the asking conversation")

# ================================================================ 6. the answer comes back to the phone
reset()
t = turn("tell The Anchored to proceed with Stage Two", "[[do: tell | The Anchored | proceed with Stage Two]]")
check(wait_for(lambda: CALLS["send"], 3), "sent")
conv = CONV["h1"]
f = PROJ / f"{conv}.jsonl"
f.write_text("x", encoding="utf-8")
TAIL[conv] = [{"role": "user", "text": "proceed with Stage Two"}, {"role": "assistant", "text": "Done: Stage Two is running, 3 cards left."}]
s0 = seq()
check(wait_for(lambda: any(i.get("event") == "reply" for i in feed_after(s0)), 10), "the answer was posted")
if not any(i.get("event") == "reply" for i in feed_after(s0)):
    print("".join(open(os.path.join(TMP, "phone.log"), encoding="utf-8").readlines()[-12:]), P._WATCHERS, P._FOCUS, P._OPENED)
r = [i for i in feed_after(s0) if i.get("event") == "reply"]
check(r and r[0]["text"] == "The Anchored: Done: Stage Two is running, 3 cards left." and r[0]["kind"] == "luke" and r[0].get("_phone"),
      "short answer as it is, as Luke's line, on the PC too")
check(P._LAST_REPLY["d_one"]["text"].startswith("Done: Stage Two"), "kept for follow-up questions")
check(len(r) == 1, "posted once")
reset()
t = turn("tell Yarrow Panel to summarise", "[[do: tell | Yarrow Panel | summarise]]")
long = "Long report. " * 80
TAIL["2b4341b9-0000-0000-0000-000000000001"] = [{"role": "assistant", "text": "an older answer"}, {"role": "user", "text": "summarise"},
                                                 {"role": "assistant", "text": long}]
f = PROJ / "2b4341b9-0000-0000-0000-000000000001.jsonl"
f.write_text("x", encoding="utf-8")
s0 = seq()
check(wait_for(lambda: any(i.get("event") == "reply" for i in feed_after(s0)), 30), "a window session's answer (no host state) is posted after it settles")
r = [i for i in feed_after(s0) if i.get("event") == "reply"]
check(r and r[0]["text"].startswith("Yarrow Panel: SUMMARY") and CALLS["haiku"] >= 1, "a long answer is summed up (Haiku)")
reset()
START["steps"] = [(0, True, "working"), (0.5, True, "input"), (1.5, True, "prompt", {"prompt": {"sig": "s1", "title": "Bash command", "command": "rm -rf build"}}),
                  (60, True, "input")]
t = turn("tell The Anchored to clean up", "[[do: tell | The Anchored | clean up]]")
s0 = seq()
check(wait_for(lambda: any(i.get("event") == "asking" for i in feed_after(s0)), 8), "a prompt on the way is told to the phone")
a = [i for i in feed_after(s0) if i.get("event") == "asking"]
check(len(a) == 1 and "rm -rf build" in a[0]["text"], "once, with what it wants")

# ================================================================ 7. what the phone's model is shown
reset()
ctx = P._context("what's open in Yarrow Panel?", "d_one")
check("[About Yarrow Panel, read on this PC just now]" in ctx and "REPORT-2b4341b9" in ctx and "Yarrow Panel today: 2 turns" in ctx,
      "a question about a project brings its latest report and today's activity")
check("not open on the PC: a message to it opens its last conversation first" in ctx, "each row says what a message would do")
check("[About The Anchored" not in ctx, "only the project asked about")
P._LAST_REPLY["d_one"] = {"project_id": "p_ans", "name": "The Anchored", "text": "FULL-ANSWER-TEXT", "t": time.time()}
check("FULL-ANSWER-TEXT" in P._context("what else did it say?", "d_one"), "the last answer is there for follow-ups")
check("carried out at once" in P.PHONE_NOTE and "Say yes" not in P.PHONE_NOTE, "the model is told it happens at once (wording changed 2026-12-16)")
for said, want in (("open another session for X", True), ("start a new conversation in X", True), ("a fresh session please", True),
                   ("open X", False), ("add a new feature to X", False), ("the second item", False)):
    check(bool(P.NEW_SESSION_RE.search(said)) == want, f"new conversation? {said!r}")

# ================================================================ 8. rate limit
reset()
for i in range(P.OPEN_PER_HOUR + 1):
    t = turn("start a new session in The Anchored", "[[do: start_session | The Anchored]]")
check(len(CALLS["start"]) == P.OPEN_PER_HOUR and "this hour" in t["text"], "the seventh open in an hour is refused")

# ================================================================ 9. the sessions themselves, on the phone
reset()
import json as _json
CHANS.append({"id": "host:hS", "name": "The Anchored", "cwd": F + r"\The Anchored", "hosted": True, "term": "hS", "state": "input",
              "session": "5e5510aa", "connected_s": 60})
HOST["hS"], STARTED["hS"], CONV["hS"] = [(0, True, "input")], time.time(), "5e5510aa-0000-0000-0000-000000000000"
lines = [{"type": "user", "message": {"content": "Run the batch please"}},
         {"type": "assistant", "message": {"content": [{"type": "text", "text": "Started.\n\n1) frontend\n2) combat"}, {"type": "tool_use", "name": "Bash"}]}},
         {"type": "user", "message": {"content": [{"type": "tool_result", "content": "SECRET FILE TEXT"}]}},
         {"type": "assistant", "message": {"content": [{"type": "text", "text": "Done. Shall I merge 584?"}]}},
         {"type": "user", "isMeta": True, "message": {"content": "<system-reminder>x</system-reminder>"}}]
(PROJ / "5e5510aa-0000-0000-0000-000000000000.jsonl").write_text("\n".join(_json.dumps(x) for x in lines), encoding="utf-8")
rows = P.phone_sessions()
check([r["id"] for r in rows] == ["host:hS", "ch1"] and rows[0]["name"] == "The Anchored" and rows[0]["state"] == "input"
      and rows[0]["conv"] == "5e5510aa", f"sessions listed, Luke's first ({[r['id'] for r in rows]})")
check(rows[1]["state"] == "open" and rows[1]["name"] == "Yarrow Panel", "a window session: listed as open")
code, v = P.phone_session("host:hS")
check(code == 200 and [m["role"] for m in v["messages"]] == ["user", "assistant"], f"conversation: user, assistant ({v.get('messages')})")
check(v["messages"][1]["text"].startswith("Started.\n\n1) frontend") and "Shall I merge 584?" in v["messages"][1]["text"], "paragraphs kept, answers joined")
check("SECRET FILE TEXT" not in _json.dumps(v) and "system-reminder" not in _json.dumps(v), "no tool output, no harness text")
check(P.phone_session("host:nope")[0] == 404, "unknown session: 404")
code, r = P.phone_session_send(DEV, {"id": "host:hS", "text": "Yes, merge it."})
check(code == 200 and CALLS["send"] == [("host:hS", "Yes, merge it.")], "typed in from the phone, as written, at once")
check(P._FOCUS["d_one"]["project_id"] == "p_ans", "...and the conversation is about it now")
CHANS[-1]["state"] = "working"
HOST["hS"], STARTED["hS"] = [(0, True, "working"), (0.6, True, "input")], time.time()
code, r = P.phone_session_send(DEV, {"id": "host:hS", "text": "then deploy"})
check(code == 200 and r.get("queued") and wait_for(lambda: ("host:hS", "then deploy") in CALLS["send"], 4), "busy: queued, then typed in")
CHANS[-1]["state"] = "prompt"
PERM = {"sig": "s1", "sure": True, "kind": "permission", "title": "Bash command", "command": "rm -rf build", "question": "Do you want to proceed?",
        "options": [{"n": 1, "text": "Yes", "label": "Yes", "selected": True}, {"n": 2, "text": "No", "label": "No"}]}
HOST["hS"] = [(0, True, "prompt", {"prompt": PERM})]
rows = P.phone_sessions()
card = rows[0]["prompt"]
check(rows[0]["state"] == "prompt" and card["command"] == "rm -rf build" and [o["label"] for o in card["options"]] == ["Yes", "No"]
      and card["sig"] == "s1" and card["sure"] and card["options"][0]["selected"], "a prompt is shown as the CLI shows it, first in the list")
n = len(CALLS["send"])
check(P.phone_session_send(DEV, {"id": "host:hS", "text": "1"})[0] == 409 and len(CALLS["send"]) == n, "at a prompt: typing is refused")
check(P.phone_session_send(DEV, {"id": "host:hS", "text": "  "})[0] == 400, "empty refused")
KEYS.clear()
check(P.phone_session_answer(DEV, {"id": "host:hS", "sig": "old", "n": 2})[1]["error"] == "changed" and not KEYS, "a changed prompt: nothing pressed")
check(P.phone_session_answer(DEV, {"id": "host:hS", "sig": "s1", "n": 9})[0] == 400 and not KEYS, "no such option: nothing pressed")
code, r = P.phone_session_answer(DEV, {"id": "host:hS", "sig": "s1", "n": 2})
check(code == 200 and KEYS == [("hS", "2")], f"option 2 pressed, as the CLI ({code} {r})")
HOST["hS"] = [(0, True, "prompt", {"prompt": dict(PERM, sure=False)})]
KEYS.clear()
check(P.phone_session_answer(DEV, {"id": "host:hS", "sig": "s1", "n": 1})[1]["error"] == "unsure" and not KEYS, "an unsure reading: nothing pressed")
ASK = {"sig": "a1", "sure": True, "kind": "ask", "title": "☐ Style block", "question": "How should we resolve it?",
       "options": [{"n": 1, "label": "Reword", "desc": "Keep the block", "selected": False},
                   {"n": 2, "label": "Type something.", "free": True, "selected": True},
                   {"n": 3, "label": "Chat about this", "chat": True}]}
HOST["hS"] = [(0, True, "prompt", {"prompt": ASK})]
KEYS.clear()
check(P.phone_session_answer(DEV, {"id": "host:hS", "sig": "a1", "n": 2})[1]["error"] == "empty" and not KEYS, "Type something with no words: nothing pressed")
code, r = P.phone_session_answer(DEV, {"id": "host:hS", "sig": "a1", "n": 2, "text": "keep both,\n but shorter"})
check(code == 200 and KEYS == [("hS", "2"), ("hS", "keep both, but shorter"), ("hS", "\r")], f"Type something: number, words, Enter ({KEYS})")
c = [r for r in P.phone_sessions() if r["id"] == "host:hS"][0]["prompt"]
check(c["kind"] == "ask" and c["options"][1]["free"] and c["options"][2]["chat"] and c["options"][0]["desc"] == "Keep the block", "question card: kinds and descriptions")
check(P.phone_session_answer(DEV, {"id": "ch1", "sig": "a1", "n": 1})[1]["error"] == "not_hosted", "a window session: answered in its window")
check(P.phone_session_answer(DEV, {"id": "host:none", "sig": "a1", "n": 1})[0] == 404, "unknown session: 404")

settle()
print(f"{ok_n} passed, {bad_n} failed")
sys.exit(1 if bad_n else 0)
