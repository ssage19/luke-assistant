"""Scheduled work on projects (1.3 item 15): luke_triggers' timed "session" instructions and their runs, away mode for a
run, Today's results and the brief, keeping the PC awake and the wake timer. Offline: stand-ins for the board, the phone
module, the session host (luke_term), presets, git commits and Claude; the state files are temporary ones under
eval/schedule_build/scratch/, and nothing is written anywhere else.
    python t_schedule.py
"""
import json
import os
import shutil
import sys
import threading
import time
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
IFACE = next(p for p in HERE.parents if (p / "interface" / "luke_server.py").exists()) / "interface"
sys.path.insert(0, str(IFACE))
sys.stdout.reconfigure(encoding="utf-8")
ok = bad = 0


def check(cond, what):
    global ok, bad
    ok, bad = (ok + 1, bad) if cond else (ok, bad + 1)
    if not cond:
        print("FAIL", what, flush=True)


TMP = HERE / "scratch" / f"run-{os.getpid()}"
TMP.mkdir(parents=True, exist_ok=True)
FEED, PUSH, LEDGER, OPENED, ASKED, SENT = [], [], [], [], [], []

# ---------------------------------------------------------------- stand-ins
ROWS = [{"id": "p1", "name": "Heron Yard", "folder": str(TMP / "Heron Yard"), "state": "done"},
        {"id": "p2", "name": "Kestrel Forge", "folder": str(TMP / "Kestrel Forge"), "state": "done"}]
CFG = {"sessionsHosted": 1}
SRVS = {"may": True, "reply": "Ran the whole test suite.\nFixed one import in the loader.\nAll 42 tests passed."}
S = types.SimpleNamespace(_same_folder=lambda a, b: bool(a and b) and os.path.normcase(a) == os.path.normcase(b),
                          session_detail=lambda sid, n=14: {"reply": SRVS["reply"]}, CONFIG=CFG,
                          board_may_use_claude=lambda: SRVS["may"])
P = types.ModuleType("luke_phone")
P.SRV = S
P._board_raw = lambda max_age=2.0: [dict(r) for r in ROWS]
P._channels = lambda: []
P._hosted_now = lambda c: ("input", None)
P._squash = lambda t: "".join(ch for ch in str(t).lower() if ch.isalnum())
P._loose = lambda said, name: P._squash(name) in P._squash(said) and len(P._squash(name)) >= 5
P._find_rows = lambda rows, name: [r for r in rows if P._squash(r["name"]) == P._squash(name)]
P._named = lambda said, row, did: P._loose(said, row["name"])
P._alias_hit = lambda said, row: False
P.add_feed = lambda it, phone=False: (FEED.append(it), dict(it, seq=len(FEED)))[1]
P.log = lambda m: None
sys.modules["luke_phone"] = P
PC = types.ModuleType("luke_phone_chat")
PC._act = lambda did, p, msg, fresh, said, mended, **k: (SENT.append((p["name"], msg)), ("Done. I've passed that to " + p["name"] + ".", None))[1]
sys.modules["luke_phone_chat"] = PC
PP = types.ModuleType("luke_phone_push")
PP._queue_push = lambda kind, it: PUSH.append((kind, dict(it)))
sys.modules["luke_phone_push"] = PP
LT = types.ModuleType("luke_timeline")
LT.WHO = ("pc", "phone", "settings", "trigger", "schedule", "system")
LT.add = lambda *a, **k: None
LT.record = lambda action, line, **k: LEDGER.append(dict(k, action=action, line=line))
COMMITS = {"n": 3}
LT.commits = lambda folder, since: (True, [{"t": since + 1, "kind": "commit", "line": f"abc{i} fix"} for i in range(COMMITS["n"])], "")
sys.modules["luke_timeline"] = LT
LP = types.ModuleType("luke_projects")
LP.ago = lambda s: f"{int(s)} seconds ago"
LP.ask_claude = lambda system, prompt, **k: (ASKED.append((k.get("purpose"), prompt)), ("Tests passed after one import was fixed.", ""))[1]
sys.modules["luke_projects"] = LP
PRE = types.ModuleType("luke_presets")
PRE.get = lambda folder: {"model": "haiku", "effort": "", "mode": "", "prompt": "the preset's own first words"}
sys.modules["luke_presets"] = PRE
HOST = {}                                     # host id -> row
TERMM = types.ModuleType("luke_term")


def _open(folder, session="", fresh=False, fork_ok=False, cols=120, rows=34, preset=None):
    hid = f"h{len(OPENED) + 1}"
    OPENED.append({"folder": folder, "fresh": fresh, "preset": preset, "id": hid})
    HOST[hid] = {"id": hid, "folder": folder, "alive": True, "state": "input", "conv": f"c0nv{len(OPENED)}", "started": time.time()}
    return {"ok": True, "id": hid, "mode": "new"}


TERMM.open_session = _open
TERMM.row = lambda hid: dict(HOST[hid]) if hid in HOST else None
TERMM.find_in = lambda folder, conv="": [dict(r) for r in HOST.values() if r.get("alive") and S._same_folder(r["folder"], folder)]
TERMM.hosted_rows = lambda: [dict(r) for r in HOST.values() if r.get("alive")]
TERMM.host_available = lambda: True
sys.modules["luke_term"] = TERMM
WB = types.ModuleType("luke_workbench")
WB.active = lambda: False
WB.today_results = lambda d0: []
sys.modules["luke_workbench"] = WB
CONN = types.ModuleType("luke_connect")
CONN.calendar_events = lambda *a, **k: []
CONN.conns = lambda: []
sys.modules["luke_connect"] = CONN

import luke_prefs  # noqa: E402
import luke_remote  # noqa: E402
import luke_triggers as TR  # noqa: E402
import luke_brain as B  # noqa: E402
import luke_today as D  # noqa: E402
import luke_power  # noqa: E402

luke_remote.AWAY_FILE = TMP / "luke_away.json"
# CHANGED ON PURPOSE (1.3.1, G4): only an entry that really runs this copy's guard counts as installed
(TMP / "settings.json").write_text(json.dumps({"hooks": {"PreToolUse": [{"matcher": "Bash|PowerShell", "hooks": [
    {"type": "command", "command": sys.executable, "args": ["-I", "-S", "-B", str(IFACE / "luke_guard.py")]}]}]}}), encoding="utf-8")
TR.GUARD_SETTINGS = TMP / "settings.json"     # the away guard counts as installed (never the user's own settings)
check(not luke_prefs._MEM["on"] and not TR._MEM["on"], "prefs and triggers start in memory only")
TR.enable(TMP / "luke_triggers.json")
HY = str(TMP / "Heron Yard")


def away():
    return luke_remote.away_state()["on"]


def fire_now(wid, now):
    d = TR._load()
    for x in d["waiting"]:
        if x["id"] == wid:
            x["at"] = now - 10
    TR._save(d)
    return TR.tick(now)


def set_host(hid, **k):
    HOST[hid].update(k)


def run_of(rid):
    return TR._get_run(rid)


# ================================================================ 1. setting one up
now = time.time()
okw, line = TR.act("when", ["Heron Yard", "every night at 2", "session", "Heron Yard", "run the tests and report the result"])
w = TR.timed()[0] if TR.timed() else {}
lt = time.localtime(w.get("at") or 0)
check(okw and w.get("then") == "session" and w.get("on") == "every" and w["target"]["name"] == "Heron Yard", f"a session entry: {w}")
check(lt.tm_hour == 2 and lt.tm_min == 0 and now < w["at"] <= now + 86400, "every night at 2 is 02:00, next one within a day")
check(line == "Will do. Every day at 02:00 I'll start a new session in Heron Yard: “run the tests and report the result”, "
      "with away mode's checks on.", f"describe: {line}")
check(not TR.act("when", ["Heron Yard", "finished", "session", "Heron Yard", "go on"])[0], "a session on an event is not offered")
okc, why = TR.act("when", ["Heron Yard", "tomorrow at 9", "session", "Heron Yard", "!rm -rf build"])
check(not okc and "won't pass that" in why, f"a command-like first message is refused: {why}")
check(not TR.act("when", ["Heron Yard", "tomorrow at 9", "session", "Heron Yard"])[0], "a session needs an instruction")
check(TR.stats_part()["timed"] == 1, "one timed entry")
pg = TR.page_get("/brain/triggers", {})
check(pg["timed"] and pg["timed"][0]["id"] == w["id"] and pg["timed"][0]["next_label"].endswith("02:00"), f"page list: {pg['timed']}")
ph = TR.phone_get()
check("folder" not in json.dumps(ph) and str(TMP) not in json.dumps(ph), "the phone gets no folder")

# ================================================================ 2. whose idea (ask_first)
args = ["Heron Yard", "every night at 2", "session", "Heron Yard", "run the tests"]
check(B.ask_first("when", args, "every night at 2 run the tests in heron yard") == "", "his own words: no question")
q = B.ask_first("when", args, "sounds good")
check(q.startswith("Every day at 02:00, start a new session in Heron Yard with “run the tests”?"), f"not named: {q}")
q = B.ask_first("when", ["Heron Yard", "every night at 2", "session", "Kestrel Forge", "run the tests"], "every night at 2 in heron yard run the tests")
check(q.startswith("Every day at 02:00, start a new session in Kestrel Forge"), f"the target must be named too: {q}")
q = B.ask_first("when", ["Heron Yard", "every night at 2", "session", "Heron Yard",
                         "delete the release branch, force push main and publish the package to the registry"],
                "every night at 2 heron yard run the tests")
check(q.startswith("Every day at 02:00, start a new session"), f"a message that is not his words asks: {q}")
check(B.act_ex("when", args, "pc", "pc", "ok then")["ask"], "act_ex asks instead of setting it up")

# ================================================================ 3. firing: away on, the session opened with the preset and first message
check(not away(), "away mode is off to begin with")
fired = fire_now(w["id"], now)
check(fired and fired[0].startswith("It's ") and "I've started a new session in Heron Yard" in fired[0], f"fired: {fired}")
check(len(OPENED) == 1 and OPENED[0]["fresh"] is True and OPENED[0]["folder"] == HY, f"opened fresh in the folder: {OPENED}")
# changed on purpose (1.3 review): a scheduled session always asks before changes (mode "default"), whatever the preset
check(OPENED[0]["preset"] == {"model": "haiku", "effort": "", "mode": "default", "prompt": "run the tests and report the result"},
      f"the project's preset with the instruction as its first message, mode default: {OPENED[0]['preset']}")
rs = TR.active_runs()
r1 = rs[0] if rs else {}
check(len(rs) == 1 and r1["state"] == "running" and r1["term"] == "h1" and r1["away_set"] is True, f"a run: {r1}")
check(away(), "away mode turned on for the run")
check(TR.timed() and TR.timed()[0]["at"] > now, "every night: moved on to the next night")
check(TR.stats_part()["running"] == 1, "stats: running 1")
want, whyp = luke_power._wanted()
check(want and whyp == "Heron Yard's scheduled run is working", f"the PC is kept awake during a run: {whyp}")

# ================================================================ 4. states: input (not started) -> working -> needs you -> working -> input = finished
TR._runs_tick(now + 1)
check(run_of(r1["id"])["state"] == "running" and not run_of(r1["id"])["seen_work"], "input before any work: still running")
set_host("h1", state="working")
TR._runs_tick(now + 5)
check(run_of(r1["id"])["seen_work"], "working seen")
set_host("h1", state="prompt")
n_feed = len(FEED)
TR._runs_tick(now + 10)
TR._runs_tick(now + 13)
check(run_of(r1["id"])["state"] == "needs_you", "at a prompt: needs you")
yes_lines = [f for f in FEED[n_feed:] if "waiting for your yes" in (f.get("text") or "")]
check(len(yes_lines) == 1 and yes_lines[0]["event"] == "schedule", f"one feed line for the yes: {FEED[n_feed:]}")
check(TR.stats_part()["running"] == 0 and len(TR.active_runs()) == 1, "needs you is still followed but not counted as running")
set_host("h1", state="working")
TR._runs_tick(now + 20)
check(run_of(r1["id"])["state"] == "running", "working again: running")
set_host("h1", state="input")
SRVS["may"] = True
luke_prefs.set("provider", "claude_code")
n_led, n_push, seq0 = len(LEDGER), len(PUSH), D.seq()
out = TR._runs_tick(now + 30)
r = run_of(r1["id"])
check(r["state"] == "finished" and r["ended"], f"input after working: finished ({r['state']})")
check(ASKED and ASKED[-1][0] == "schedule_summary", "Haiku summary through ask_claude for a Claude provider")
check(r["commits"] == 3 and out and out[0] == "Heron Yard's " + time.strftime("%H:%M", time.localtime(now - 10))
      + " run finished: 3 commits; tests passed after one import was fixed.", f"the line: {out}")
check(not away(), "away mode put back (Luke had turned it on)")
led = [e for e in LEDGER[n_led:] if e["action"] == "schedule"]
check(led and led[-1].get("who") == "schedule" and led[-1].get("folder") == HY and led[-1].get("name") == "Heron Yard", f"ledger: {led}")
res = [f for f in FEED if f.get("event") == "result" and f.get("run_id") == r1["id"]]
check(res and res[-1]["text"] == r["line"], "feed event result with the run id")
check(PUSH[n_push:] and PUSH[-1][0] == "result" and PUSH[-1][1].get("run_id") == r1["id"], f"push kind result: {PUSH[n_push:]}")
check(D.seq() > seq0, "Today was bumped")
tr = [x for x in D._results(now + 31) if x["kind"] == "schedule"]
check(tr and tr[0]["id"] == r1["id"] and tr[0]["state"] == "finished" and tr[0]["state_word"] == "Finished"
      and tr[0]["actions"] == ["open"] and tr[0]["term"] == "h1", f"Today's results hold the run (its session still alive): {tr}")
check(not luke_power._wanted()[0] or "scheduled" not in luke_power._wanted()[1], "no run: not kept awake for it")

# ================================================================ 5. away mode already on (his) is left on; two runs keep Luke's on until both end
luke_remote.set_away(on=True, who="pc")
okw, _l = TR.act("when", ["Kestrel Forge", "tomorrow at 9", "session", "Kestrel Forge", "update the dependencies"])
wk = [x for x in TR.timed() if x["name"] == "Kestrel Forge"][0]
fire_now(wk["id"], now + 40)
rk = [x for x in TR.active_runs() if x["name"] == "Kestrel Forge"][0]
check(rk["away_set"] is False, "away was his: the run did not set it")
set_host(rk["term"], state="working")
TR._runs_tick(now + 41)
set_host(rk["term"], alive=False)
TR._runs_tick(now + 42)
check(run_of(rk["id"])["state"] == "finished" and away(), "an ended session finishes the run; his away mode stays on")
luke_remote.set_away(on=False, who="pc")
okw, _l = TR.act("when", ["Heron Yard", "tomorrow at 9", "session", "Heron Yard", "run the tests"])
okw, _l = TR.act("when", ["Kestrel Forge", "tomorrow at 9", "session", "Kestrel Forge", "run the linter"])
for x in [x for x in TR.timed() if x["on"] == "at"]:
    fire_now(x["id"], now + 50)
two = TR.active_runs()
check(len(two) == 2 and away() and sum(1 for x in two if x["away_set"]) == 1, f"two runs, away set once: {[(x['name'], x['away_set']) for x in two]}")
first = next(x for x in two if x["away_set"])
second = next(x for x in two if not x["away_set"])
set_host(first["term"], alive=False)
TR._runs_tick(now + 51)
check(run_of(first["id"])["state"] == "finished" and away(), "the first run ends: away stays on for the other")
check(run_of(second["id"])["away_set"] is True, "the other run now holds it")
set_host(second["term"], alive=False)
TR._runs_tick(now + 52)
check(run_of(second["id"])["state"] == "finished" and not away(), "both ended: away mode back off")

# (1.3.1, G9) he says "away mode on" himself while the run has it on: it stays on when the run ends
okw, _l = TR.act("when", ["Heron Yard", "tomorrow at 9", "session", "Heron Yard", "run the tests"])
fire_now([x for x in TR.timed() if x["on"] == "at"][0]["id"], now + 53)
rs9 = TR.active_runs()[0]
check(rs9["away_set"] and away(), "a run turned away mode on")
set_host(rs9["term"], state="working")
TR._runs_tick(now + 54)
luke_remote.set_away(on=True, who="pc")
set_host(rs9["term"], state="input")
TR._runs_tick(now + 55)
check(run_of(rs9["id"])["state"] == "finished" and away(), "his own yes to away mode outlives the run")
set_host(rs9["term"], alive=False)
luke_remote.set_away(on=False, who="pc")

# (1.3.1, K4) the session window went away while it worked: stopped, never "finished"
for how in ("lost", "gone"):
    okw, _l = TR.act("when", ["Heron Yard", "tomorrow at 9", "session", "Heron Yard", "run the tests"])
    fire_now([x for x in TR.timed() if x["on"] == "at"][0]["id"], now + 56)
    rl4 = TR.active_runs()[0]
    set_host(rl4["term"], state="working")
    TR._runs_tick(now + 57)
    n_led = len(LEDGER)
    if how == "lost":
        set_host(rl4["term"], alive=False, lost=True)
        out = TR._runs_tick(now + 58)
    else:
        HOST.pop(rl4["term"])
        TR._runs_tick(now + 58)
        check(run_of(rl4["id"])["state"] == "running", "no row for a moment: still followed")
        out = TR._runs_tick(now + 58 + TR.RUN_GRACE_S + 5)
    r4 = run_of(rl4["id"])
    check(r4["state"] == "stopped" and out and "run stopped: my session window closed while it was working" in out[0], f"{how}: {out}")
    check(not away(), f"{how}: away mode put back")
    led = [e for e in LEDGER[n_led:] if e["action"] == "schedule"]
    check(led and led[-1].get("result") == "failed", f"{how}: the record does not call it ok ({led})")
okw, _l = TR.act("when", ["Heron Yard", "tomorrow at 9", "session", "Heron Yard", "run the tests"])
fire_now([x for x in TR.timed() if x["on"] == "at"][0]["id"], now + 59)
rl5 = TR.active_runs()[0]
set_host(rl5["term"], state="prompt")
TR._runs_tick(now + 59.5)
kept = HOST.pop(rl5["term"])
TR._STARTED = now + 500                               # Luke has just started: the session host has not answered him yet
TR._runs_tick(now + 501)
check(run_of(rl5["id"])["state"] in TR.ACTIVE, "right after Luke's own start a session not listed yet is not lost")
out = TR._runs_tick(now + 500 + TR.RUN_GRACE_S + 5)
check(run_of(rl5["id"])["state"] == "stopped" and "while it waited for your yes" in out[0], f"lost at a prompt: {out}")
TR._STARTED = 0.0

# (1.3.1, G2) the project left the board: its own folder, never another of the same name
(TMP / "Wren Mill" / "frontend").mkdir(parents=True)
(TMP / "Tern Quay" / "frontend").mkdir(parents=True)
ROWS.append({"id": "p3", "name": "frontend", "folder": str(TMP / "Wren Mill" / "frontend"), "state": "done"})
okw, _l = TR.act("when", ["frontend", "tomorrow at 9", "session", "frontend", "tidy the exports"])
ROWS[2] = {"id": "p4", "name": "frontend", "folder": str(TMP / "Tern Quay" / "frontend"), "state": "done"}
fire_now([x for x in TR.timed() if x["on"] == "at"][0]["id"], now + 59.8)
check(OPENED[-1]["folder"] == str(TMP / "Wren Mill" / "frontend"), f"a scheduled session opens in the folder it was given for: {OPENED[-1]}")
set_host(OPENED[-1]["id"], state="working")
TR._runs_tick(now + 59.9)
set_host(OPENED[-1]["id"], alive=False)
TR._runs_tick(now + 60)
okw, _l = TR.act("when", ["frontend", "tomorrow at 9", "session", "frontend", "tidy the exports"])
shutil.rmtree(TMP / "Tern Quay")
ROWS.pop()
n_open = len(OPENED)
fired = fire_now([x for x in TR.timed() if x["on"] == "at"][0]["id"], now + 60)
check(len(OPENED) == n_open and "couldn't find frontend" in fired[0] and TR.runs()[-1]["state"] == "failed" and not away(),
      f"its folder is gone: not started, and said: {fired}")

# ================================================================ 6. six hours without progress
okw, _l = TR.act("when", ["Heron Yard", "tomorrow at 9", "session", "Heron Yard", "tidy the docs"])
fire_now([x for x in TR.timed() if x["on"] == "at"][0]["id"], now + 60)
rs6 = [x for x in TR.active_runs()][0]
set_host(rs6["term"], state="working")
TR._runs_tick(now + 61)
set_host(rs6["term"], state="prompt")
TR._runs_tick(now + 62)
out = TR._runs_tick(now + 62 + 6 * 3600 + 5)
check(run_of(rs6["id"])["state"] == "stopped" and out and "run stopped: it showed no progress for six hours" in out[0], f"stalled: {out}")
check(not away(), "away mode back after a stop")
set_host(rs6["term"], alive=False)

# ================================================================ 7. already working -> missed; host unavailable -> failed
HOST["busy"] = {"id": "busy", "folder": HY, "alive": True, "state": "working", "conv": "b", "started": now}
n_open = len(OPENED)
okw, _l = TR.act("when", ["Heron Yard", "tomorrow at 9", "session", "Heron Yard", "run the tests"])
fired = fire_now([x for x in TR.timed() if x["on"] == "at"][0]["id"], now + 70)
hm70 = time.strftime("%H:%M", time.localtime(now + 60))
check(fired == [f"Heron Yard was already working at {hm70}, so I didn't start another session."], f"already working: {fired}")
check(len(OPENED) == n_open and not away(), "nothing opened, away untouched")
check(TR.runs()[-1]["state"] == "missed", "the run is missed")
HOST["busy"]["alive"] = False
CFG["sessionsHosted"] = 0
okw, _l = TR.act("when", ["Heron Yard", "tomorrow at 9", "session", "Heron Yard", "run the tests"])
fired = fire_now([x for x in TR.timed() if x["on"] == "at"][0]["id"], now + 80)
check(fired == [f"I couldn't start Heron Yard at {time.strftime('%H:%M', time.localtime(now + 70))}: my session window isn't available."],
      f"host unavailable: {fired}")
check(TR.runs()[-1]["state"] == "failed" and len(OPENED) == n_open and not away(), "failed, nothing opened, away untouched")
sch = [e for e in LEDGER if e["action"] == "schedule"]
check(sch[-1].get("result") == "failed" and "isn't available" in sch[-1]["line"], "a failed run is in the record as failed")
CFG["sessionsHosted"] = 1

# ================================================================ 8. missed while Luke was off: said once
okw, _l = TR.act("when", ["Heron Yard", "tomorrow at 9", "session", "Heron Yard", "run the tests"])
wm = [x for x in TR.timed() if x["on"] == "at"][0]
d = TR._load()
for x in d["waiting"]:
    if x["id"] == wm["id"]:
        x["at"] = now - 3000
TR._save(d)
n_open = len(OPENED)
fired = TR.tick(now + 90)
hmm = time.strftime("%H:%M", time.localtime(now - 3000))
check(fired == [f"I was off at {hmm}, so Heron Yard's run didn't happen."] and len(OPENED) == n_open, f"missed while off: {fired}")
check(TR.runs()[-1]["state"] == "missed", "a missed run")
un = TR.page_get("/brain/triggers", {})["unsaid"]
check(len(un) == 1 and un[0]["line"] == fired[0] and un[0]["missed"], f"to be said: {un}")
check(TR.ack_missed(un[0]["seq"]) and TR.page_get("/brain/triggers", {})["unsaid"] == [], "said once: gone after the ack")
today_missed = [x for x in D._results(now + 91) if x["kind"] == "schedule" and x["state"] == "missed"]
check(today_missed and today_missed[0]["state_word"] == "Missed", "Today shows the missed run")

# ================================================================ 9. no Haiku with another provider, or while summaries are not allowed
luke_prefs.set("provider", "local")
n_ask = len(ASKED)
okw, _l = TR.act("when", ["Heron Yard", "tomorrow at 9", "session", "Heron Yard", "run the tests"])
fire_now([x for x in TR.timed() if x["on"] == "at"][0]["id"], now + 100)
rl = TR.active_runs()[0]
set_host(rl["term"], state="working")
TR._runs_tick(now + 101)
set_host(rl["term"], state="input")
out = TR._runs_tick(now + 102)
check(len(ASKED) == n_ask, "a local provider: Claude is never asked")
check(out and out[0].endswith("run finished: 3 commits; ran the whole test suite."), f"the first sentence of the report: {out}")
check(run_of(rl["id"])["summary"] == "Ran the whole test suite. … All 42 tests passed.", "summary: the report's first and last lines")
luke_prefs.set("provider", "claude_code")
SRVS["may"] = False
COMMITS["n"] = 0
okw, _l = TR.act("when", ["Heron Yard", "tomorrow at 9", "session", "Heron Yard", "run the tests"])
fire_now([x for x in TR.timed() if x["on"] == "at"][0]["id"], now + 110)
rl = TR.active_runs()[0]
set_host(rl["term"], state="working")
TR._runs_tick(now + 111)
set_host(rl["term"], alive=False)
out = TR._runs_tick(now + 112)
check(len(ASKED) == n_ask and out and ": no commits; " in out[0], f"summaries not allowed now: not asked; no commits: {out}")
SRVS["may"] = True
COMMITS["n"] = 3

# ================================================================ 10. a timed tell to a free project is a run; to a busy one it is queued
n_sent = len(SENT)
okw, _l = TR.act("when", ["Kestrel Forge", "tomorrow at 9", "tell", "Kestrel Forge", "pull the latest changes"])
fire_now([x for x in TR.timed() if x["on"] == "at"][0]["id"], now + 120)
rt = [x for x in TR.active_runs() if x["then"] == "tell"]
check(len(SENT) == n_sent + 1 and rt and away(), f"a tell to a free project: sent, a run, away on ({rt})")
ROWS[1]["state"] = "running"
TR._runs_tick(now + 125)
ROWS[1]["state"] = "done"
out = TR._runs_tick(now + 130)
check(out and "Kestrel Forge's" in out[0] and "run finished" in out[0] and not away(), f"followed on the board: {out}")
HOST["busy2"] = {"id": "busy2", "folder": str(TMP / "Kestrel Forge"), "alive": True, "state": "working", "conv": "b2", "started": now}
n_runs = len(TR.runs())
okw, _l = TR.act("when", ["Kestrel Forge", "tomorrow at 9", "tell", "Kestrel Forge", "and then the docs"])
fire_now([x for x in TR.timed() if x["on"] == "at"][0]["id"], now + 140)
check(len(SENT) == n_sent + 2 and len(TR.runs()) == n_runs, "a tell to a busy project: queued as before, no run")
HOST["busy2"]["alive"] = False

# ================================================================ 11. Today and the brief
D._D["last_brief_t"] = 0.0
doc = {"t": now, "results": [{"kind": "schedule", "id": "rA", "name": "Heron Yard", "t": now - 60, "state": "needs_you",
                              "line": "Heron Yard's scheduled run is waiting for your yes."},
                             {"kind": "schedule", "id": "rB", "name": "Kestrel Forge", "t": now - 120, "state": "finished",
                              "line": "Kestrel Forge's 02:00 run finished: 3 commits; tests passed."},
                             {"kind": "schedule", "id": "rC", "name": "Kestrel Forge", "t": now - 30, "state": "running", "line": ""}]}
fs = D.facts_of(doc, now)
check([f["must"] for f in fs] == [True, False] and "waiting for your yes" in fs[0]["text"] and "3 commits" in fs[1]["text"],
      f"brief facts: a run waiting must be said, a finished one may be: {fs}")
D._D["last_brief_t"] = now - 90
fs = D.facts_of(doc, now)
check(len(fs) == 1 and fs[0]["must"], "only runs since the last brief")
D._D["last_brief_t"] = 0.0

# ================================================================ 12. cancelling by id; the phone's view
okw, _l = TR.act("when", ["Heron Yard", "every weekday at 6", "session", "Heron Yard", "run the tests"])
wid = [x for x in TR.timed() if x["name"] == "Heron Yard" and x["then"] == "session"][-1]["id"]
okd, line = TR.act("unwhen", [wid])
check(okd and line == "Done. I've dropped that." and wid not in [x["id"] for x in TR.timed()], f"unwhen by id: {line}")
check(not TR.act("unwhen", ["0123456789"])[0], "an unknown id drops nothing")
check(any(x["id"] for x in TR.timed()), "the nightly one is still there")
ph = TR.phone_get()
check(ph["runs"] and all(set(x) >= {"id", "name", "state", "line", "session_id"} for x in ph["runs"]) and str(TMP) not in json.dumps(ph),
      "phone runs: names and lines, no paths")

# ================================================================ 13. the watcher looks after runs
check(TR._busy() is True, "the watcher keeps running while something waits")
okw, _l = TR.act("when", ["Heron Yard", "tomorrow at 9", "session", "Heron Yard", "one more"])
fire_now([x for x in TR.timed() if x["on"] == "at"][0]["id"], now + 150)
ra = TR.active_runs()[0]
set_host(ra["term"], state="working")
TR._tick_all(now + 151)
set_host(ra["term"], state="input")
TR._tick_all(now + 152)
check(run_of(ra["id"])["state"] == "finished", "_tick_all follows runs")
check(len(TR.runs()) <= TR.RUNS_KEEP, "runs are capped")

# ================================================================ 14. the wake timer
calls = []


class K32:
    def __getattr__(self, name):
        def f(*a):
            calls.append((name, a))
            return {"CreateWaitableTimerExW": 77, "SetWaitableTimer": 1}.get(name, 1)
        return f


luke_power._IS_WINDOWS = False
luke_power._WAKE.update(t=None, h=None, said=False)
check(luke_power.schedule_wake(now + 3600) is False and calls == [], "not Windows: nothing armed")
luke_power._IS_WINDOWS = True
luke_power._kernel32 = lambda: K32()
t_due = now + 3600
check(luke_power.schedule_wake(t_due) is True, "Windows: armed")
names = [c[0] for c in calls]
sw = next(c for c in calls if c[0] == "SetWaitableTimer")
due = sw[1][1]._obj.value
check(names[:2] == ["CreateWaitableTimerExW", "SetWaitableTimer"] and sw[1][0] == 77 and sw[1][5] == 1,
      f"a waitable timer with resume set: {calls}")
check(abs(due - int((t_due - 120 + 11644473600) * 10_000_000)) < 10, "due two minutes early, as an absolute FILETIME")
check(luke_power.wake_state() == {"armed": True, "t": t_due}, "wake state")
calls.clear()
luke_power.schedule_wake(t_due + 60)
check([c[0] for c in calls] == ["SetWaitableTimer"], "re-armed on the same handle")
calls.clear()
luke_prefs.set("wake_for_schedule", False)
luke_power._WAKE["tried"] = "x"
luke_power.wake_tick()
check([c[0] for c in calls] == ["CancelWaitableTimer", "CloseHandle"] and not luke_power.wake_state()["armed"], f"pref off: cancelled {calls}")
calls.clear()
check(luke_prefs.set("wake_for_schedule", True)[0], "the pref takes a bool")
luke_power.wake_tick()
check([c[0] for c in calls][-1:] == ["SetWaitableTimer"] and luke_power.wake_state()["t"] == TR.next_at(), "pref on: armed for next_at()")
luke_power._IS_WINDOWS = os.name == "nt"
luke_prefs.set("wake_for_schedule", False)

# ================================================================ 15. nothing written outside the scratch folder
files = sorted(p.name for p in TMP.iterdir() if p.is_file())
check(set(files) <= {"luke_triggers.json", "luke_triggers.tmp", "luke_away.json", "luke_away.tmp", "settings.json"}, f"only scratch files: {files}")
check(not luke_prefs._MEM["on"], "prefs never written to the user's file")
_ = threading
shutil.rmtree(TMP, ignore_errors=True)
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
