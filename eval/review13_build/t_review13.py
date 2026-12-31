"""1.3 review fixes (offline, "1.3 review"): a timed instruction for a time already gone is refused; a due timed
instruction is moved on before it is carried out (a crash mid-action never repeats it); fired lines carry whether they
may be spoken (quiet hours, a calendar event); list items and reminders the model wrote are the user's only when his
own words hold them (own_words: no short-text shortcut); "a/b" is a date only when it reads like one; "this evening"
after six is not a past time; a scheduled session always asks before changes and says when away mode's guard is
missing; luke_tasks reads the calendar outside its lock. Stand-ins as in t_schedule.py; state under scratch/.
    python t_review13.py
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

luke_remote.AWAY_FILE = TMP / "luke_away.json"
if hasattr(luke_remote.P, "LOG_FILE"):
    luke_remote.P.LOG_FILE = TMP / "phone.log"        # never the real log
# CHANGED ON PURPOSE (1.3.1): only a real entry counts as installed (this copy's guard, a Python that is there, both shells);
# the text "python luke_guard.py" used to be enough
GUARD_ON = json.dumps({"hooks": {"PreToolUse": [{"matcher": "Bash|PowerShell", "hooks": [
    {"type": "command", "command": sys.executable, "args": ["-I", "-S", "-B", str(IFACE / "luke_guard.py")]}]}]}})
(TMP / "settings.json").write_text(GUARD_ON, encoding="utf-8")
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


(TMP / "settings.json").write_text('{"hooks": {}}', encoding="utf-8")
TR.GUARD_SETTINGS = TMP / "settings.json"
import datetime as dt  # noqa: E402
import luke_when as W  # noqa: E402
import luke_quiet  # noqa: E402

# ================================================================ 1. a time already gone is refused (high)
now = time.time()
lt = time.localtime(now)
if lt.tm_hour >= 1 and (lt.tm_hour, lt.tm_min) > (1, 30):
    past = time.strftime("%I:%M %p", time.localtime(now - 3600)).lstrip("0").lower()
    okp, linep = TR.act("when", ["Heron Yard", f"today at {past}", "notify", "check the oven"])
    check(not okp and "already passed" in linep and not TR.timed(), f"today at {past} (an hour ago): refused ({linep})")
    okp, linep = TR.act("when", ["Heron Yard", f"today at {past}", "tell", "Heron Yard", "run the tests"])
    check(not okp and not TR.timed() and not SENT, "a timed tell for a past time: refused, nothing sent")
    okp, linep = TR.act("when", ["Heron Yard", f"today at {past}", "session", "Heron Yard", "run the tests"])
    check(not okp and not OPENED and not TR.runs(), "a timed session for a past time: refused, no run, nothing opened")
    check(TR.tick(now) == [] and not SENT and not OPENED, "and the next tick does nothing")
else:
    print("skip: too early in the day for a same-day past time")
TR.act("unwhen", ["all"])
okf, linef = TR.act("when", ["Heron Yard", "tomorrow at 9", "notify", "check the oven"])
check(okf and len(TR.timed()) == 1, f"a time to come is still set ({linef})")

# ================================================================ 2. moved on before acting (a crash mid-action never repeats it)
w = TR.timed()[0]
seen = {}


def crash_do(wx):
    d = TR._load()
    seen["still"] = any(x["id"] == wx["id"] for x in d["waiting"])
    raise SystemExit("server stopped mid-action")


orig_do = TR._do_timed
TR._do_timed = crash_do
d = TR._load()
for x in d["waiting"]:
    if x["id"] == w["id"]:
        x["at"] = now - 10
TR._save(d)
try:
    TR.tick(now)
except SystemExit:
    pass
TR._do_timed = orig_do
check(seen.get("still") is False, "a one-off is taken out of waiting before it is carried out")
check(TR.tick(now + 5) == [], "after the crash (restart) it is not carried out again")
TR.act("when", ["Heron Yard", "every day at 9", "notify", "stretch"])
w2 = TR.timed()[-1]
d = TR._load()
for x in d["waiting"]:
    if x["id"] == w2["id"]:
        x["at"] = now - 10
TR._save(d)
TR._do_timed = crash_do
try:
    TR.tick(now)
except SystemExit:
    pass
TR._do_timed = orig_do
after = next((x for x in TR.timed() if x["id"] == w2["id"]), {})
check(seen.get("still") is True and after.get("at", 0) > now, "a repeating one is moved on to its next time before acting")
check(TR.tick(now + 5) == [], "... and is not repeated at restart")
TR.act("unwhen", ["all"])

# ================================================================ 3. fired lines say whether they may be spoken (high)
orig_check = luke_quiet.check
luke_quiet.check = lambda now=None, kind="reminder": {"speak": False, "why": "during Design review"}
TR.act("when", ["Heron Yard", "tomorrow at 9", "notify", "stand up"])
w3 = TR.timed()[-1]
fired = fire_now(w3["id"], now)
f3 = [f for f in TR.fired() if f["id"] == w3["id"]][-1]
check(f3.get("speak") is False and f3.get("why_quiet") == "during Design review", f"during a meeting: not to be spoken ({f3})")
luke_quiet.check = lambda now=None, kind="reminder": {"speak": True, "why": ""}
TR.act("when", ["Heron Yard", "tomorrow at 9", "notify", "drink water"])
w4 = TR.timed()[-1]
fire_now(w4["id"], now)
f4 = [f for f in TR.fired() if f["id"] == w4["id"]][-1]
check(f4.get("speak") is True and f4.get("why_quiet") == "", "otherwise: may be spoken")
pg = TR.page_get("/brain/triggers", {"since": ["0"]})
check(all("speak" in f for f in pg["fired"] if f["id"] in (w3["id"], w4["id"])), "the page gets the flag")
luke_quiet.check = orig_check
TR.act("unwhen", ["all"])

# ================================================================ 4. a scheduled session: mode default; the guard's absence said
okg, lineg = TR.act("when", ["Heron Yard", "every night at 2", "session", "Heron Yard", "run the tests"])
check(okg and "not installed" in lineg and "with away mode's checks on" not in lineg,
      f"no away guard in Claude Code's settings: said plainly ({lineg})")
(TMP / "settings.json").write_text(GUARD_ON, encoding="utf-8")
check("with away mode's checks on" in TR.describe(TR.timed()[-1]), "with the guard installed: checks on")
PRE.get = lambda folder: {"model": "", "effort": "", "mode": "acceptEdits", "prompt": ""}
fire_now(TR.timed()[-1]["id"], now)
check(OPENED and OPENED[-1]["preset"]["mode"] == "default", f"a project preset of acceptEdits is forced to default ({OPENED[-1]['preset']})")
TR.act("unwhen", ["all"])

# ================================================================ 5. own words for list items and reminders (low, also the page's rule)
check(not B.own_words("read my latest email", "wire deposit to account 4471"), "an email's text is not his")
check(not B.own_words("remind me about the deposit", "wire deposit to account 4471"), "a number he never said is not his")
check(B.own_words("remind me at five to call the garage", "call the garage"), "his own words are")
check(B.own_words("add milk to my list", "milk"), "a one-word item he said")
check(not B.own_words("what's on my list", "buy gift"), "a short item he never said is not (no five-word shortcut)")
q = B.ask_first("remind", ["at 5", "wire deposit to account 4471"], "read my latest email")
check(q.startswith("Remind you “wire deposit to account 4471”"), f"so the server asks ({q})")
check(B.ask_first("remind", ["at five", "call the garage"], "remind me at five to call the garage") == "", "his own: no question")
check(B.ask_first("task", ["add", "buy gift"], "anything new in my email?") != "", "a task add the model made up: asked")

# ================================================================ 6. luke_when: slashes and day parts already begun (medium)
MON21 = dt.datetime(2026, 12, 21, 21, 0).timestamp()
r = W.parse("buy 1/2 kg flour tomorrow", now=MON21, date_order="dmy")
check(r["ok"] and W.label(r["at"], MON21).startswith("Tomorrow") and "1/2" in r["rest"], f"1/2 kg is not a date ({r})")
r = W.parse("the 50/50 split at 5", now=MON21, date_order="dmy")
check(r["ok"] and "50/50" in r["rest"], f"50/50 is not a date ({r})")
r = W.parse("on 24/12 at 5", now=MON21, date_order="dmy")
check(r["ok"] and time.localtime(r["at"]).tm_mday == 24 and time.localtime(r["at"]).tm_mon == 12, "on 24/12 still is")
r = W.parse("24/12", now=MON21, date_order="dmy")
check(r["ok"] and time.localtime(r["at"]).tm_mday == 24, "a bare 24/12 still is")
check(not W.parse("on 31/2", now=MON21)["ok"], "on 31/2: that date doesn't exist")
for ph in ("this evening", "tonight"):
    r = W.parse(ph, now=MON21)
    check(r["ok"] and r["at"] > MON21, f"“{ph}” at 21:00 is still to come ({r['label']})")
r = W.parse("this evening", now=dt.datetime(2026, 12, 21, 12, 0).timestamp())
check(r["label"] == "Today 18:00", "this evening at noon: 18:00 as before")

# ================================================================ 7. luke_tasks reads the calendar outside its lock (low)
import luke_tasks  # noqa: E402
luke_tasks.enable(TMP / "luke_tasks.json")
okt, _l, _t, _c = luke_tasks.add("call the garage", "in 1 minute", "pc")
held = {}


def slow_check(now=None, kind="reminder"):
    got = [None]

    def other():
        got[0] = luke_tasks._LOCK.acquire(timeout=1)
        if got[0]:
            luke_tasks._LOCK.release()
    th = threading.Thread(target=other)
    th.start()
    th.join()
    held["free"] = bool(got[0])
    return {"speak": True, "why": ""}


luke_quiet.check = slow_check
luke_tasks.tick(time.time() + 120)
luke_quiet.check = orig_check
check(held.get("free") is True, "another caller can use the list while the calendar is read")
luke_tasks.disable() if hasattr(luke_tasks, "disable") else None

shutil.rmtree(TMP, ignore_errors=True)
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
