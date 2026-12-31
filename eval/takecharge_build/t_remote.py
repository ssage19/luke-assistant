"""Remote-access server parts (luke_remote, luke_power, luke_guard, the new luke_phone routes and events) against
stand-ins: no real session, project, git or Claude is touched. luke_guard.py is run for real as Claude Code would
(stdin JSON, its own away file), and the away file is put back as it was.
    D:\\LUKE\\interface\\server-venv\\Scripts\\python.exe t_remote.py
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import types
from pathlib import Path

TMP = tempfile.mkdtemp(prefix="luke_remote_t_")
os.environ["LUKE_PHONE_FILE"] = os.path.join(TMP, "luke_phone.json")
os.environ["LUKE_PHONE_PORT"] = "18757"
IFACE = next(p for p in __import__("pathlib").Path(__file__).resolve().parents if (p / "interface" / "luke_server.py").exists()) / "interface"
sys.path.insert(0, str(IFACE))

TERM = types.ModuleType("luke_term")
HOSTED = {}                                   # term -> {"state", "prompt", "conv", "usage"}
KEYS, CLOSED, OPENED = [], [], []
TERM.row = lambda hid: dict(HOSTED[hid], id=hid, alive=True) if hid in HOSTED else None
TERM.screen = lambda hid: ([], {"state": HOSTED.get(hid, {}).get("state", "unknown"), "prompt": HOSTED.get(hid, {}).get("prompt")})
TERM.keys = lambda hid, data: KEYS.append((hid, data)) or True
TERM.close = lambda hid: CLOSED.append(hid) or {"ok": True}
TERM.hosted_rows = lambda: [dict(v, id=k) for k, v in HOSTED.items()]


def _open(folder, session="", fresh=False, fork_ok=False, cols=120, rows=34, preset=None):
    OPENED.append({"folder": folder, "fresh": fresh, "preset": preset})
    return {"ok": True, "id": "newterm00001", "name": Path(folder).name, "mode": "new"}


TERM.open_session = _open
sys.modules["luke_term"] = TERM
TL = types.ModuleType("luke_timeline")
TL.entries = lambda folder, since, limit=80: [{"kind": "turn", "t": time.time() - 60, "line": "Finished a turn"},
                                              {"kind": "sent", "t": time.time() - 50, "line": "I passed in"}] if "Anchored" in folder else []
TL.commits = lambda folder, since: (True, [{"kind": "commit", "t": time.time() - 40, "line": "abc fix"}] if "Anchored" in folder else [], None)
TL.add = lambda *a, **k: None
sys.modules["luke_timeline"] = TL
LP = types.ModuleType("luke_projects")
ALLOWED = set()
LP.board = lambda hours=24, use_claude=False: {"projects": [dict(r) for r in ROWS]}
LP.ago = lambda s: "a minute ago"
LP.changes = lambda folder: ({"ok": True, "folder": folder, "git": True, "branch": "main", "files": [{"path": "a.py", "code": "M", "label": "changed"}],
                              "commits": [{"sha": "abcdef1234", "short": "abcdef1", "subject": "fix"}]} if folder in ALLOWED
                             else {"ok": False, "reason": "not_allowed", "folder": folder})
LP.diff = lambda folder, path="", commit="": {"ok": True, "folder": folder, "text": "+x\n-y", "title": path or commit}
sys.modules["luke_projects"] = LP
LF = types.ModuleType("luke_files")
LF.allow = lambda folder: (ALLOWED.add(folder) or True, folder)
LF.allowed = lambda: []
sys.modules["luke_files"] = LF

import luke_phone as P   # noqa: E402
import luke_remote as R  # noqa: E402
import luke_power        # noqa: E402

P.LOG_FILE = type(P.LOG_FILE)(os.path.join(TMP, "phone.log"))
ROOT = Path(TMP) / "projects"
ANS, YARROW, PERM = ROOT / "The Anchored", ROOT / "Yarrow Panel", ROOT / "Perm Wait"
for d in (ANS, YARROW, PERM):
    (d / ".git" / "info").mkdir(parents=True)
ROWS = [
    {"id": "p_ans", "sid": "96814f46", "name": "The Anchored", "folder": str(ANS), "state": "running", "wait": "", "questions": [], "age_s": 30},
    {"id": "p_yarrow", "sid": "2b4341b9", "name": "Yarrow Panel", "folder": str(YARROW), "state": "needs_you", "wait": "",
     "questions": ["Order now?"], "ask_id": "q1", "age_s": 600},
    {"id": "p_perm", "sid": "cc", "name": "Perm Wait", "folder": str(PERM), "state": "needs_you", "wait": "permission",
     "wants": "npm publish", "wait_s": 90, "questions": [], "age_s": 90},
]
CHANS = []
SENT = []
S = types.ModuleType("srv")
S.CONFIG = {"sessionsHosted": True, "systemPrompt": "", "profile": {}}
S.channels_live = lambda: [dict(c) for c in CHANS]
S._same_folder = lambda a, b: bool(a and b) and os.path.normcase(os.path.normpath(a)) == os.path.normcase(os.path.normpath(b))
S._norm = lambda t: "".join(ch for ch in str(t).lower() if ch.isalnum())
S._mentions = lambda text, name: bool(S._norm(name)) and S._norm(name) in S._norm(text)
S.board_may_use_claude = lambda: False
S.session_send = lambda to, text: SENT.append((to, text)) or (True, "x")
S.session_start = lambda *a, **k: (True, {"mode": "resume", "session": "96814f46", "hosted": True, "term": "t1"})
S.session_detail = lambda sid: {}
S.list_projects = lambda: [{"name": "Side Thing", "cwd": str(ROOT / "Side Thing")}]
S.load_notes = lambda: []
S.pick_startup_mode = lambda: "claude"
P.SRV = S
P._DB["devices"] = [{"device_id": "d1"}]
P._save = lambda: None
DEV = {"device_id": "d1"}

ok_n = bad_n = 0


def check(c, what):
    global ok_n, bad_n
    if c:
        ok_n += 1
    else:
        bad_n += 1
        print("FAIL:", what)


def reset():
    HOSTED.clear(); KEYS.clear(); CLOSED.clear(); OPENED.clear(); SENT.clear(); CHANS.clear(); ALLOWED.clear()
    P._BOARD["t"] = 0.0
    P._RATE.clear()
    P._DB["told"].clear()


ASK = {"kind": "ask", "sure": True, "sig": "s1", "title": "☐ Colour", "question": "Which colour?",
       "options": [{"n": 1, "label": "Red"}, {"n": 2, "label": "Green"}, {"n": 3, "label": "Type something.", "free": True},
                   {"n": 4, "label": "Chat about this", "chat": True}]}

# ================================================================ inbox
reset()
CHANS.append({"id": "host:t1", "name": "The Anchored", "cwd": str(ANS), "hosted": True, "term": "t1", "state": "unknown", "session": "96814f46"})
HOSTED["t1"] = {"state": "prompt", "prompt": ASK, "conv": "96814f46"}
items = R.inbox()
kinds = [(i["kind"], i["name"]) for i in items]
check(("prompt", "The Anchored") in kinds and ("question", "Yarrow Panel") in kinds and ("permission", "Perm Wait") in kinds, f"inbox kinds {kinds}")
check(items[0]["name"] == "Yarrow Panel", "oldest first")
pr = next(i for i in items if i["kind"] == "prompt")
check(pr["session_id"] == "host:t1" and pr["prompt"]["sig"] == "s1" and pr["prompt"]["options"][2]["free"], "the prompt carries what answering needs")

# ================================================================ events for notifications
reset()
CHANS.append({"id": "host:t1", "name": "The Anchored", "cwd": str(ANS), "hosted": True, "term": "t1", "state": "unknown", "session": "96814f46"})
HOSTED["t1"] = {"state": "prompt", "prompt": ASK, "conv": "96814f46"}
s0 = P._SEQ["n"]
P._scan_hosted(first_scan=True)
check(P._SEQ["n"] == s0, "a prompt already up when Luke starts is not announced")
HOSTED["t1"]["prompt"] = dict(ASK, sig="s2")
P._scan_hosted()
P._scan_hosted()
ev = [i for i in P._FEED if i["seq"] > s0]
check(len(ev) == 1 and ev[0]["event"] == "asking" and ev[0]["session_id"] == "host:t1" and ev[0]["sig"] == "s2", "a new prompt: one event")
check([o["label"] for o in ev[0]["options"]] == ["Red", "Green"] and ev[0]["free"] == 3 and ev[0]["project_id"] == "p_ans",
      "event: the first real options, the free one, the project")
HOSTED["t1"] = {"state": "input", "usage": {"kind": "hit", "line": "5-hour limit reached · resets 2pm"}, "conv": "96814f46"}
s0 = P._SEQ["n"]
P._scan_hosted(); P._scan_hosted()
ev = [i for i in P._FEED if i["seq"] > s0]
check(len(ev) == 1 and ev[0]["event"] == "limit" and "resets 2pm" in ev[0]["text"], "usage limit: one event with Claude Code's own line")
rows = [dict(ROWS[0], state="stalled", stopped_by="rate_limit", standing="Stopped by the usage limit.")]
evs = P.board_events(rows)
check(evs and evs[0][0] == "limit" and evs[0][1]["project_id"] == "p_ans" and evs[0][1]["name"] == "The Anchored", "a stalled row at the limit: a limit event")
evs = P.board_events([dict(ROWS[1], ask_id="q9")])
check(evs and evs[0][1]["project_id"] == "p_yarrow", "needs_you events carry the project")

# ================================================================ reply, stop, end
reset()
CHANS.append({"id": "chE", "name": "Yarrow Panel", "cwd": str(YARROW), "session": "2b4341b9"})
code, r = R.reply(DEV, {"project_id": "p_yarrow", "text": "Yes, order now."})
check(code == 200 and SENT == [("chE", "Yes, order now.")] and r["text"].startswith("Done."), f"reply from a notification ({r})")
check(R.reply(DEV, {"project_id": "nope", "text": "x"})[0] == 404 and R.reply(DEV, {"project_id": "p_yarrow", "text": " "})[0] == 400, "reply refusals")
# --- the question an answer is for (2026-12-21, F1): one that has changed or gone is never answered by an old yes
STALE = "That question has changed. Look at it again before you answer."
Y = ROWS[1]
Y0 = dict(Y)


def yrow(**k):
    Y.clear(); Y.update(dict(Y0, **k)); P._BOARD["t"] = 0.0


check(next(i for i in R.inbox() if i["kind"] == "question")["ask_id"] == "q1", "the inbox carries the question's ask_id")
SENT.clear(); n0 = P._SEQ["n"]
yrow(ask_id="q2", questions=["Delete the old orders?"])
code, r = R.reply(DEV, {"project_id": "p_yarrow", "text": "Yes", "ask_id": "q1"})
check(code == 409 and r == {"error": "stale", "message": STALE} and not SENT and P._SEQ["n"] == n0, f"another question stands now: refused, nothing said or sent ({code} {r})")
code, r = R.reply(DEV, {"project_id": "p_yarrow", "text": "Yes", "ask_id": "q2"})
check(code == 200 and SENT == [("chE", "Yes")], "the question standing now: sent")
SENT.clear()
yrow(ask_id="", questions=[], state="done")
check(R.reply(DEV, {"project_id": "p_yarrow", "text": "Yes", "ask_id": "q1"})[0] == 409 and not SENT, "the question is gone: refused")
check(R.reply(DEV, {"project_id": "p_yarrow", "text": "thanks"})[0] == 200 and SENT, "no ask_id and no question (a finished notice): sent")
# an older app: no ask_id, but what /phone/board last showed this device is known
P._SHOWN["d1"] = {"p_yarrow": "q1"}
SENT.clear()
yrow(ask_id="q2")
code, r = R.reply(DEV, {"project_id": "p_yarrow", "text": "Yes"})
check(code == 409 and r["message"] == STALE and not SENT, "no ask_id, the question last shown has changed: refused")
yrow(ask_id="", questions=[], state="running")
# CHANGED ON PURPOSE (2026-12-21, A4): with no other question standing, an older app's word is taken: it is mostly a reply to
# "X has finished", and refusing it lost every one of those
check(R.reply(DEV, {"project_id": "p_yarrow", "text": "Yes"})[0] == 200 and SENT, "no ask_id, the question last shown is gone and none stands: sent")
SENT.clear()
yrow()
check(R.reply(DEV, {"project_id": "p_yarrow", "text": "Yes"})[0] == 200 and SENT, "no ask_id, still the same question: sent")
SENT.clear()
yrow(ask_id="q2")
check(R.reply({"device_id": "pc"}, {"project_id": "p_yarrow", "text": "Yes"})[0] == 200 and SENT, "the PC's page has no such record: taken as before")
P._DB["devices"].append({"device_id": "d9"}); P._SHOWN["d9"] = {"p_yarrow": "q1"}
P.remove_device("d9")
check("d9" not in P._SHOWN, "a removed phone's record goes too")
P._SHOWN.clear()

# (A4) an answer to "X has finished": "" says it answers no question, and goes whatever the board showed before
P.note_shown("d1", [{"id": "p_yarrow", "ask_id": "q1"}])
for now in ({"ask_id": "q2"}, {"ask_id": "", "questions": [], "state": "done"}, {}):
    yrow(**now); SENT.clear()
    code, x = R.reply(DEV, {"project_id": "p_yarrow", "text": "Now run the tests.", "ask_id": ""})
    check(code == 200 and SENT, f"ask_id \"\" with {now}: sent ({code} {x})")
# an older app, told by a notification since it read the board
for told, now, want in (({"kind": "event", "event": "finished", "ask_id": ""}, "q2", 200), ({"kind": "event", "event": "needs_you", "ask_id": "q2"}, "q2", 200),
                        ({"kind": "event", "event": "needs_you", "ask_id": "q2"}, "q3", 409), ({"kind": "event", "event": "reply"}, "q2", 200),
                        ({"kind": "event", "event": "needs_you", "ask_id": "q2", "t": time.time() - 900}, "q2", 409), (None, "q2", 409)):
    P.note_shown("d1", [{"id": "p_yarrow", "ask_id": "q1"}])
    if told:
        P.note_told("d1", [dict({"project_id": "p_yarrow", "t": time.time()}, **told)])
    yrow(ask_id=now); SENT.clear()
    code, _x = R.reply(DEV, {"project_id": "p_yarrow", "text": "Yes"})
    check(code == want and bool(SENT) == (want == 200), f"an older app, told {told} with {now} standing: {code}")
P._SHOWN.clear(); P._SHOWN_T.clear()

# a typed reply never presses a permission prompt
KEYS.clear(); SENT.clear()
yrow()
CHANS.clear()
CHANS.append({"id": "host:tY", "name": "Yarrow Panel", "cwd": str(YARROW), "hosted": True, "term": "tY", "state": "prompt", "session": "2b4341b9"})
HOSTED["tY"] = {"state": "prompt", "prompt": {"kind": "permission", "sure": True, "sig": "sX", "title": "Bash command", "question": "Do you want to proceed?",
                "command": "rm -r build", "options": [{"n": 1, "label": "Yes"}, {"n": 2, "label": "No"}]}}
for text in ("Yes, go ahead", "Go ahead", "Proceed."):
    code, r = R.reply(DEV, {"project_id": "p_yarrow", "text": text})
    check(not KEYS and not SENT and "Done" not in str(r.get("text")), f"{text!r} at a permission prompt: no key pressed ({r})")
    # (A6) and it says it did not go: the app keeps the words
    check(code == 409 and r["error"] == "not_sent" and r["message"], f"{text!r} went nowhere: 409 not_sent ({code} {r})")

# (A6) what did not go in is never called sent, and leaves no "To X" line in the conversation
real_send = P.SRV.session_send
for name, answer in (("the send failed", (False, "that session is not linked any more")), ("not picked up", (False, "it was not picked up"))):
    CHANS.clear(); HOSTED.clear(); yrow(); n0 = P._SEQ["n"]
    CHANS.append({"id": "chE", "name": "Yarrow Panel", "cwd": str(YARROW), "session": "2b4341b9"})
    P.SRV.session_send = lambda *a, answer=answer, **k: answer
    code, r = R.reply(DEV, {"project_id": "p_yarrow", "text": "Run the tests.", "ask_id": "q1"})
    check(code == 409 and r["error"] == "not_sent" and r["message"] and "Sent" not in r["message"], f"{name}: 409 not_sent ({code} {r})")
    check(P._SEQ["n"] == n0, f"{name}: nothing added to the conversation")
P.SRV.session_send = real_send
code, r = R.reply(DEV, {"project_id": "p_yarrow", "text": "/clear", "ask_id": "q1"})
check(code == 409 and r["error"] == "not_sent", f"a command: 409 not_sent ({code} {r})")
CHANS.clear()
CHANS.append({"id": "host:tY", "name": "Yarrow Panel", "cwd": str(YARROW), "hosted": True, "term": "tY", "state": "working", "session": "2b4341b9"})
HOSTED["tY"] = {"state": "working"}
yrow(ask_id="", questions=[], state="running")
real_later, P._deliver_later = P._deliver_later, lambda *a, **k: True            # nothing is left waiting for the checks below
code, r = R.reply(DEV, {"project_id": "p_yarrow", "text": "Run the tests.", "ask_id": ""})
P._deliver_later = real_later
check(code == 200 and r["ok"] and r["text"], f"waiting for a busy session: 200 ({code} {r})")

# (A5) the card carries the whole command, says when even that is not all, and then only a No is pressed from the phone
long = {"kind": "permission", "sure": True, "sig": "sL", "title": "Bash command", "question": "Do you want to proceed?",
        "options": [{"n": 1, "label": "Yes"}, {"n": 2, "label": "Yes, and don't ask again"}, {"n": 3, "label": "No"}]}
card = P._prompt_card(dict(long, command="echo " + "a" * 1500 + " && rm -rf build", cut=False))
check(card["command"].endswith("rm -rf build") and card["cut"] is False, "1500 characters: whole, not cut")
card = P._prompt_card(dict(long, command="a" * 2000, cut=True))
check(len(card["command"]) == 2000 and card["cut"] is True, "more than was read: cut")
feed = []
real_feed, P.add_feed = P.add_feed, lambda it, **k: feed.append(it) or it
import luke_phone_push  # noqa: E402
for cmd, cut, whole in (("npm test", False, True), ("echo " + "a" * 300 + " && rm -rf build", False, False), ("a" * 2000, True, False)):
    feed.clear()
    luke_phone_push._announce_prompt({"id": "host:tY", "name": "Yarrow Panel", "session": "s"}, dict(long, command=cmd, cut=cut, sig=f"sN{len(cmd)}"), dict(Y))
    it = next((x for x in feed if x.get("event") == "asking"), {})
    check(it and bool(it.get("options")) == whole and bool(it.get("cut")) != whole and it["text"].endswith("…") != whole,
          f"a notice of {len(cmd)} characters: {'with its answers' if whole else 'marked cut, no Allow on it'} ({str(it)[:120]})")
P.add_feed = real_feed
CHANS.clear(); HOSTED.clear(); KEYS.clear()
CHANS.append({"id": "host:tY", "name": "Yarrow Panel", "cwd": str(YARROW), "hosted": True, "term": "tY", "state": "prompt", "session": "2b4341b9"})
HOSTED["tY"] = {"state": "prompt", "prompt": dict(long, command="a" * 2000, cut=True)}
for n in (1, 2):
    code, r = P.phone_session_answer(DEV, {"id": "host:tY", "sig": "sL", "n": n})
    check(code == 409 and r["error"] == "too_long" and "PC" in r["message"] and not KEYS, f"option {n} on a cut command: not pressed ({code} {r})")
code, r = P.phone_session_answer(DEV, {"id": "host:tY", "sig": "sL", "n": 3})
check(r.get("error") != "too_long", f"No on a cut command is taken ({code} {r})")

# the review card: the question may change between the review and SEND
CHANS.clear(); HOSTED.clear()
CHANS.append({"id": "chE", "name": "Yarrow Panel", "cwd": str(YARROW), "session": "2b4341b9"})
for ask, moved, want in (("q1", {"ask_id": "q2", "questions": ["Delete the old orders?"]}, 409), ("q1", {}, 200), ("", {"ask_id": "q2"}, 200),
                         ("q1", {"ask_id": "", "questions": [], "state": "running"}, 409)):
    yrow(); SENT.clear()
    code, r = P.prepare(DEV, {"project_id": "p_yarrow", "text": "Yes, order.", "ask_id": ask})
    yrow(**moved)
    code, r = P.send(DEV, {"confirm_id": r.get("confirm_id"), "text": "Yes, order."})
    check(code == want and bool(SENT) == (want == 200) and (want == 200 or r == {"error": "stale", "message": STALE}), f"review then {moved}: {code} {r}")
CHANS.clear(); OPENED.clear()                       # nothing open: SEND would open it first
yrow(); starts = []
real_open, P._do_open = P._do_open, lambda *a, **k: starts.append(1) or (None, ("cannot_open", "x"))
code, r = P.prepare(DEV, {"project_id": "p_yarrow", "text": "Yes, order.", "ask_id": "q1"})
if code == 200:
    yrow(ask_id="q2")
    code, r = P.send(DEV, {"confirm_id": r["confirm_id"], "text": "Yes, order."})
    check(code == 409 and r["error"] == "stale" and not starts, "review of an open, the question changed: nothing opened")
else:
    check(False, f"prepare for an open failed ({r})")
P._do_open = real_open
code, r = P.prepare(DEV, {"project_id": "p_yarrow", "text": "Yes", "ask_id": "zz"})
check(code == 409 and r["message"] == STALE, "prepare says the same")

# an answer waiting for a busy session: the question is looked at again just before it is typed
real_after, P._after_send = P._after_send, lambda *a, **k: None
for now, sent in (({}, True), ({"ask_id": "q2", "questions": ["Delete the old orders?"]}, False), ({"ask_id": "", "questions": [], "turn": "t2"}, False),
                  ({"ask_id": "", "questions": []}, True)):
    yrow(turn="t1"); SENT.clear()
    HOSTED["tY"] = {"state": "working"}
    p = P._row("p_yarrow")
    done = P._deliver_later("d1", p, "tY", "Yes, order.")
    time.sleep(0.2)
    yrow(**dict({"turn": "t1"}, **now)); HOSTED["tY"] = {"state": "input"}
    done["ev"].wait(5)
    last = P._FEED[-1].get("text", "") if P._FEED else ""
    check(bool(SENT) == sent and (sent or "question has changed" in last), f"queued answer, then {now}: sent={bool(SENT)} ({done['result']}; {last})")
yrow(state="running", questions=[], ask_id="")
HOSTED["tY"] = {"state": "working"}; SENT.clear()
done = P._deliver_later("d1", P._row("p_yarrow"), "tY", "Also add a test.")
yrow(ask_id="q5"); HOSTED["tY"] = {"state": "input"}
done["ev"].wait(5)
check(SENT, "a queued message that answered nothing goes in as before")
P._after_send = real_after
yrow()
HOSTED.clear(); CHANS.clear(); KEYS.clear(); SENT.clear()
CHANS.append({"id": "chE", "name": "Yarrow Panel", "cwd": str(YARROW), "session": "2b4341b9"})
CHANS.append({"id": "host:t1", "name": "The Anchored", "cwd": str(ANS), "hosted": True, "term": "t1", "state": "working"})
HOSTED["t1"] = {"state": "working"}
code, r = R.interrupt(DEV, {"id": "host:t1"})
check(code == 200 and KEYS == [("t1", "\x1b")], "interrupt = Esc")
check(R.interrupt(DEV, {"id": "chE"})[1]["error"] == "not_hosted", "a window session is stopped in its window")
code, r = R.end(DEV, {"id": "host:t1"})
check(code == 200 and CLOSED == ["t1"], "end session")
KEYS.clear()
check(R.interrupt_project("The Anchored").startswith("Stopped.") and KEYS == [("t1", "\x1b")], "\"stop The Anchored\"")
check("isn't running in my window" in R.interrupt_project("Yarrow Panel"), "stop: only Luke's own sessions")

# ================================================================ changes, diff, access
reset()
code, r = R.changes("p_ans")
check(r.get("need_access") and not r.get("ok"), "not allowed yet: says so")
code, r = R.allow(DEV, {"project_id": "p_ans"})
check(code == 200 and str(ANS) in ALLOWED, "allowed from the phone")
code, r = R.changes("p_ans")
check(r["ok"] and r["files"][0]["path"] == "a.py" and "folder" not in r and r["name"] == "The Anchored", "changes: files, commits, no full path")
check(R.diff("p_ans", "a.py")[1]["text"] == "+x\n-y" and R.diff("p_ans", "", "zz!")[0] == 400, "diff; a bad commit refused")

# ================================================================ digest
reset()
dg = R.digest(time.time() - 3600)
names = [p["name"] for p in dg["projects"]]
check("The Anchored" in names and "Yarrow Panel" in names, f"digest projects {names}")
a = next(p for p in dg["projects"] if p["name"] == "The Anchored")
check("1 turn finished" in a["did"] and "1 commit" in a["did"] and "1 message passed on" in a["did"], f"digest line {a['did']}")
check(dg["projects"][0]["name"] == "Yarrow Panel", "the one that needs you first")

# ================================================================ new work
reset()
(ROOT / "Side Thing").mkdir(exist_ok=True)
pj = R.projects()
by = {p["name"]: p for p in pj["projects"]}
check({"The Anchored", "Yarrow Panel", "Side Thing"} <= set(by) and "fable" in pj["models"] and "auto" in pj["modes"], "project list and preset options")
check(all("\\" not in p["folder"] and ":" not in p["folder"] for p in pj["projects"]), "no full paths go to the phone")
code, r = R.new_task(DEV, {"key": by["Side Thing"]["key"], "model": "haiku", "effort": "low", "mode": "plan", "prompt": "Plan the README."})
check(code == 200 and OPENED and OPENED[0]["folder"].endswith("Side Thing") and OPENED[0]["fresh"]
      and OPENED[0]["preset"] == {"model": "haiku", "effort": "low", "mode": "plan", "prompt": "Plan the README."}, f"new task started ({r})")
check(R.new_task(DEV, {"key": by["Side Thing"]["key"], "mode": "bypassPermissions"})[1]["error"] == "bad_preset", "a mode outside the list is refused")
check(R.new_task(DEV, {"key": "0123456789ab"})[0] == 404, "an unknown key is refused (no paths from the phone)")

# ================================================================ files from the phone
reset()
CHANS.append({"id": "host:t1", "name": "The Anchored", "cwd": str(ANS), "hosted": True, "term": "t1", "state": "input"})
HOSTED["t1"] = {"state": "input"}
code, r = R.upload(DEV, "host:t1", "IMG_2024.jpg", "the broken connector", b"\xff\xd8\xff\xe0" + b"0" * 100)
saved = list((ANS / ".luke_phone").glob("*.jpg"))
check(code == 200 and len(saved) == 1 and saved[0].read_bytes()[:3] == b"\xff\xd8\xff", f"photo saved in the project ({r})")
check(SENT and SENT[-1][0] == "host:t1" and ".luke_phone/" in SENT[-1][1] and "the broken connector" in SENT[-1][1], "the session is told where it is")
# changed on purpose (2026-12-21, Q3): the folder keeps itself out of git, which also holds in a worktree and in a
# folder inside a repository, where the project has no .git folder of its own; Luke no longer edits .git/info/exclude
check((ANS / ".luke_phone" / ".gitignore").read_text().strip() == "*" and not (ANS / ".git" / "info" / "exclude").exists(), "the folder keeps itself out of git")
JPG = b"\xff\xd8\xff\xe0"
real_strf = time.strftime
time.strftime = lambda *a: "20260101-120000"
try:
    names = [R.upload(DEV, "host:t1", "a.jpg", "", JPG + bytes([65 + i]))[1].get("saved") for i in range(3)]
finally:
    time.strftime = real_strf
check(len(set(names)) == 3 and [(ANS / n).read_bytes()[-1:] for n in names] == [b"A", b"B", b"C"], f"three in the same second: three files ({names})")
import shutil  # noqa: E402
if shutil.which("git"):
    def git(at, *a):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "core.hooksPath=", *a], cwd=at, capture_output=True, text=True)
    main, tree = ROOT / "Heron Yard", ROOT / "Heron Tree"
    (main / "pkg").mkdir(parents=True)
    git(main, "init", "-q")
    (main / "pkg" / "a.txt").write_text("a")
    git(main, "add", "-A"); git(main, "commit", "-q", "-m", "one")
    git(main, "worktree", "add", "-q", "--detach", str(tree))
    for at in (tree, main / "pkg"):
        CHANS[:] = [{"id": "host:t1", "name": "x", "cwd": str(at), "hosted": True, "term": "t1", "state": "input"}]
        code, r = R.upload(DEV, "host:t1", "a.jpg", "", JPG)
        st = git(at, "status", "--porcelain")
        check(code == 200 and (at / r["saved"]).exists() and st.returncode == 0 and st.stdout == "", f"git shows nothing in {at.name}: {st.stdout!r} {st.stderr!r}")
# a .luke_phone that is a link to somewhere else: nothing is written through it
away_to, linked = ROOT / "Elsewhere", ROOT / "Linked"
away_to.mkdir(); linked.mkdir()
if os.name == "nt":
    subprocess.run(["cmd", "/c", "mklink", "/J", str(linked / ".luke_phone"), str(away_to)], capture_output=True)
else:
    os.symlink(away_to, linked / ".luke_phone")
CHANS[:] = [{"id": "host:t1", "name": "Linked", "cwd": str(linked), "hosted": True, "term": "t1", "state": "input"}]
SENT.clear()
code, r = R.upload(DEV, "host:t1", "a.jpg", "", JPG)
check(code == 409 and not list(away_to.iterdir()) and not SENT and "link" in r["message"], f"a linked .luke_phone is refused ({code} {r})")
CHANS[:] = [{"id": "host:t1", "name": "The Anchored", "cwd": str(ANS), "hosted": True, "term": "t1", "state": "input"}]
check(R.upload(DEV, "host:t1", "x.bin", "", b"\x00\x01\x02\xff\xfe")[0] == 415, "an unknown binary refused")
check(R.upload(DEV, "host:none", "a.jpg", "", b"\xff\xd8\xff")[0] == 404, "unknown session")

# ================================================================ power
st = R.status()
check(isinstance(st["wol"], list) and "awake" in st["power"] and "on" in st["away"], f"status shape {list(st)}")
check(all(not a["ip"].startswith("100.") for a in st["wol"]), "the tailnet address is not offered for Wake-on-LAN")
print("   wol:", [(a["adapter"], a["mac"][:8], a["broadcast"], a["wifi"], a["magic"]) for a in st["wol"]])
HOSTED["t1"] = {"state": "working"}
check(luke_power._wanted()[0], "a working session keeps the PC awake")

# ================================================================ away mode and the guard, run for real
# A copy of the guard beside an away file of its own: the real one would hold commands in other sessions for a moment,
# and its lines would go into the real record.
GD = Path(TMP) / "guard"
GD.mkdir()
shutil.copy(IFACE / "luke_guard.py", GD / "luke_guard.py")
real_away, R.AWAY_FILE = R.AWAY_FILE, GD / "luke_away.json"
real_was = real_away.read_bytes() if real_away.exists() else None
# As the hook runs it (isolated, no site packages), with the base Python here and whatever Python runs the tests in CI.
_BASE = Path(sys.base_prefix) / "python.exe"
GUARD = [str(_BASE if _BASE.exists() else Path(sys.executable)), "-I", "-S", "-B", str(GD / "luke_guard.py")]


def guard(tool, cmd):
    t = time.time()
    r = subprocess.run(GUARD, input=json.dumps({"tool_name": tool, "tool_input": {"command": cmd}, "hook_event_name": "PreToolUse"}),
                       capture_output=True, text=True, timeout=10)
    return r.returncode, r.stdout, time.time() - t


try:
    R.set_away(on=False)
    rc, out, dt = guard("Bash", "git push --force")
    check(rc == 0 and out == "", "away off: the guard answers nothing")
    print(f"   guard with away off: {dt * 1000:.0f} ms")
    R.set_away(on=True)
    rc, out, _ = guard("Bash", "git push --force origin main")
    j = json.loads(out or "{}").get("hookSpecificOutput", {})
    check(rc == 0 and j.get("permissionDecision") == "ask" and "force push" in j.get("permissionDecisionReason", ""), "away on: a force push asks")
    rc, out, _ = guard("PowerShell", "Remove-Item -Recurse -Force .\\dist")
    check(json.loads(out or "{}").get("hookSpecificOutput", {}).get("permissionDecision") == "ask", "away on: PowerShell recursive delete asks")
    rc, out, _ = guard("Bash", "npm test")
    check(rc == 0 and out == "", "away on: an ordinary command is untouched")
    rc, out, _ = guard("Write", "rm -rf /")
    check(out == "", "other tools are not looked at")
    r = subprocess.run(GUARD, input="not json", capture_output=True, text=True, timeout=10)
    check(r.returncode == 0 and r.stdout == "", "bad input: nothing, exit 0")
    st = R.set_away(stay_awake=True)
    check(st["on"] and st["stay_awake"] and luke_power._wanted()[0], "stay awake while away")
finally:
    check((real_away.read_bytes() if real_away.exists() else None) == real_was, "the real away file was not touched")
    R.AWAY_FILE = real_away

print(f"{ok_n} passed, {bad_n} failed")
sys.exit(1 if bad_n else 0)
