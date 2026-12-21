"""Check 3 of the 1.3 validation: time, restarts and the clock for reminders (luke_tasks) and scheduled work
(luke_triggers at/every), the time parser (luke_when), the PC-awake hold and wake timer (luke_power), and what came due
while Luke was off. Offline: stand-ins for the phone, board, sessions, calendar and Claude; the real modules keep their
real state files in eval/validate_build/clock/scratch/run-<pid>-<zone>/ (removed after a clean run, kept on a failure).

The clock is injected as the existing suites do (luke_tasks._now, the `now` the functions take), extended: the `time`
name inside luke_when, luke_quiet, luke_tasks, luke_triggers and luke_power is replaced by a stand-in whose time() is
the test's clock (strftime/localtime without a time read that clock too). No product code is changed.

Time zones. Windows has no tzset, so a zone is tried three ways:
    os      the PC's own zone (this PC: US Central, which keeps the same DST dates as New York)
    os-tz   TZ=EST5EDT for the child process: the C runtime then converts with US rules (America/New_York); the run
            checks the offsets first and says "not run" when the runtime ignored TZ
    shim    a test-side zone: `dt.datetime` and `time.localtime/mktime/strftime` inside those modules convert through
            zoneinfo (Europe/London, America/New_York). The os run checks the shim against the OS on DST edges first.
Restarts are simulated by dropping the old state store without a flush (a crash), reloading luke_tasks and
luke_triggers with importlib, reading the state files back, and running the server's start sequence
(luke_tasks.catch_up(), luke_triggers.catch_up()).

    python t_clock.py                       all zones, one child process each; exit 1 on any failure
    python t_clock.py --zone Europe/London --mode shim     one run
"""
import contextlib
import datetime as _dtmod
import importlib
import json
import os
import shutil
import subprocess
import sys
import time as _time
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
IFACE = next(p for p in HERE.parents if (p / "interface" / "luke_server.py").exists()) / "interface"
sys.stdout.reconfigure(encoding="utf-8")

# zone -> spring change day, a wall time that does not exist that day, fall change day, a wall time that happens twice
ZONES = {
    "Europe/London": {"spring": (2027, 3, 28), "gap": (1, 30), "gap_words": "1:30am", "gap_end": (2, 0),
                      "fall": (2027, 10, 31), "rep": (1, 30), "rep_words": "1:30am"},
    "America/New_York": {"spring": (2027, 3, 14), "gap": (2, 30), "gap_words": "2:30am", "gap_end": (3, 0),
                         "fall": (2027, 11, 7), "rep": (1, 30), "rep_words": "1:30am"},
    "America/Chicago": {"spring": (2027, 3, 14), "gap": (2, 30), "gap_words": "2:30am", "gap_end": (3, 0),
                        "fall": (2027, 11, 7), "rep": (1, 30), "rep_words": "1:30am"},
}


# ======================================================================================== orchestrator
def orchestrate():
    py = sys.executable
    runs = [("America/Chicago", "os", {}), ("America/New_York", "os-tz", {"TZ": "EST5EDT"}),
            ("America/New_York", "shim", {}), ("Europe/London", "shim", {})]
    total_ok = total_bad = 0
    summary = []
    for zone, mode, env_add in runs:
        env = dict(os.environ, **env_add)
        if mode == "os":
            env.pop("TZ", None)
        print(f"\n=========== {zone} ({mode}) ===========", flush=True)
        p = subprocess.run([py, "-X", "utf8", str(Path(__file__).resolve()), "--zone", zone, "--mode", mode],
                           env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800)
        sys.stdout.write(p.stdout)
        if p.stderr.strip():
            sys.stdout.write("[stderr]\n" + p.stderr[-4000:] + "\n")
        res = None
        for ln in p.stdout.splitlines():
            if ln.startswith("RESULT "):
                res = json.loads(ln[7:])
        if res is None:
            summary.append((zone, mode, "crashed", 0, 1))
            total_bad += 1
            continue
        summary.append((zone, mode, res.get("status"), res["ok"], res["bad"]))
        total_ok += res["ok"]
        total_bad += res["bad"]
    print("\n=========== summary ===========")
    for zone, mode, status, a, b in summary:
        print(f"{zone:18s} {mode:6s} {status:8s} {a} passed, {b} failed")
    print(f"{total_ok} passed, {total_bad} failed")
    return 1 if total_bad else 0


if __name__ == "__main__" and "--zone" not in sys.argv:
    sys.exit(orchestrate())

# ======================================================================================== one zone
ZONE_NAME = sys.argv[sys.argv.index("--zone") + 1]
MODE = sys.argv[sys.argv.index("--mode") + 1]
Z = ZONES[ZONE_NAME]
sys.path.insert(0, str(IFACE))
ok = bad = 0
NOTES_OUT = []


def check(cond, what):
    global ok, bad
    ok, bad = (ok + 1, bad) if cond else (ok, bad + 1)
    print(("ok   " if cond else "FAIL ") + what, flush=True)
    return cond


def note(s):
    NOTES_OUT.append(s)
    print("NOTE " + s, flush=True)


def finish(status="ran"):
    print("RESULT " + json.dumps({"ok": ok, "bad": bad, "status": status, "notes": NOTES_OUT}))
    sys.exit(1 if bad else 0)


from zoneinfo import ZoneInfo  # noqa: E402

ZI = ZoneInfo(ZONE_NAME)
SHIM = MODE == "shim"
CLOCK = {"t": 0.0}


class ZDT(_dtmod.datetime):
    """A naive datetime that is local to ZI (shim mode only)."""

    @classmethod
    def fromtimestamp(cls, t, tz=None):
        if tz is not None:
            return _dtmod.datetime.fromtimestamp(t, tz)
        a = _dtmod.datetime.fromtimestamp(t, ZI)
        return cls(a.year, a.month, a.day, a.hour, a.minute, a.second, a.microsecond, fold=a.fold)

    @classmethod
    def now(cls, tz=None):
        return cls.fromtimestamp(CLOCK["t"], tz)

    def timestamp(self):
        if self.tzinfo is None:
            return _dtmod.datetime.timestamp(_dtmod.datetime(self.year, self.month, self.day, self.hour, self.minute,
                                                             self.second, self.microsecond, tzinfo=ZI, fold=self.fold))
        return _dtmod.datetime.timestamp(self)

    def astimezone(self, tz=None):
        s = self
        if s.tzinfo is None:
            s = _dtmod.datetime(s.year, s.month, s.day, s.hour, s.minute, s.second, s.microsecond, tzinfo=ZI, fold=s.fold)
        return _dtmod.datetime.astimezone(s, tz or ZI)


DTNS = types.SimpleNamespace(datetime=ZDT, date=_dtmod.date, timedelta=_dtmod.timedelta, time=_dtmod.time,
                             timezone=_dtmod.timezone)
DT = ZDT if SHIM else _dtmod.datetime


class FakeTime:
    """`time` for the modules under test: the test's clock, and (shim) the test's zone."""

    def __getattr__(self, n):
        return getattr(_time, n)

    def time(self):
        return CLOCK["t"]

    def localtime(self, secs=None):
        t = CLOCK["t"] if secs is None else float(secs)
        if not SHIM:
            return _time.localtime(t)
        return _dtmod.datetime.fromtimestamp(t, ZI).timetuple()

    def mktime(self, tup):
        if not SHIM:
            return _time.mktime(tup)
        y, mo, d, h, mi, s = tuple(tup)[:6]
        return _dtmod.datetime(y, mo, d, h, mi, s, tzinfo=ZI).timestamp()

    def strftime(self, fmt, tup=None):
        return _time.strftime(fmt, self.localtime() if tup is None else tup)


FAKE = FakeTime()


def T(*a, fold=0):
    return DT(*a, fold=fold).timestamp()


def shift(d, n):
    """(y, m, d) moved by n days (across a month end too)."""
    x = _dtmod.date(*d) + _dtmod.timedelta(days=n)
    return x.year, x.month, x.day


def L(t):
    return DT.fromtimestamp(t)


def hm(t):
    d = L(t)
    return f"{d:%Y-%m-%d %H:%M}" + (" (2nd)" if d.fold else "")


@contextlib.contextmanager
def real_time_at_clock():
    """luke_power._wanted imports `time` inside the function: point the real module's time() at the clock meanwhile."""
    keep = _time.time
    _time.time = lambda: CLOCK["t"]
    try:
        yield
    finally:
        _time.time = keep


# ---------------------------------------------------------------- is the zone really in force?
def utc_off(t):
    """The offset the code under test will use at epoch t (hours)."""
    d = L(t)
    return round((DT(d.year, d.month, d.day, d.hour, d.minute, d.second, fold=d.fold).timestamp() -
                  _dtmod.datetime(d.year, d.month, d.day, d.hour, d.minute, d.second, tzinfo=_dtmod.timezone.utc).timestamp())
                 / -3600, 2)


def zone_ok():
    probes = [_dtmod.datetime(2027, 1, 15, 12, tzinfo=_dtmod.timezone.utc), _dtmod.datetime(2027, 7, 15, 12, tzinfo=_dtmod.timezone.utc)]
    for p in probes:
        want = p.astimezone(ZI).utcoffset().total_seconds() / 3600
        if utc_off(p.timestamp()) != want:
            return False, f"{p:%Y-%m-%d}: the code sees UTC{utc_off(p.timestamp()):+} but {ZONE_NAME} is UTC{want:+}"
    return True, ""


good, why = zone_ok()
if not good:
    print(f"NOT RUN: {why} (the runtime did not take this zone)")
    finish("not run")
print(f"zone {ZONE_NAME} via {MODE}: winter UTC{utc_off(T(2027, 1, 15, 12)):+}, summer UTC{utc_off(T(2027, 7, 15, 12)):+}")

if MODE == "os":
    # the shim must agree with the OS where it matters (only meaningful for the PC's own zone)
    keep = SHIM
    pairs = []
    for (y, mo, d) in (Z["spring"], Z["fall"]):
        for h in range(0, 5):
            for mi in (0, 30, 59):
                for f in (0, 1):
                    os_t = _dtmod.datetime(y, mo, d, h, mi, fold=f).timestamp()
                    sh_t = ZDT(y, mo, d, h, mi, fold=f).timestamp()
                    os_back = _dtmod.datetime.fromtimestamp(os_t)
                    sh_back = ZDT.fromtimestamp(os_t)
                    pairs.append((os_t == sh_t and (os_back.hour, os_back.minute, os_back.fold) == (sh_back.hour, sh_back.minute, sh_back.fold),
                                  (y, mo, d, h, mi, f, os_t, sh_t, os_back, sh_back)))
    bad_pairs = [p[1] for p in pairs if not p[0]]
    check(not bad_pairs, f"the zone shim agrees with Windows on {len(pairs)} DST-edge times ({bad_pairs[:2]})")

# ---------------------------------------------------------------- scratch and stand-ins
TMP = HERE / "scratch" / f"run-{os.getpid()}-{ZONE_NAME.replace('/', '_')}-{MODE}"
TMP.mkdir(parents=True, exist_ok=True)
TASKS_FILE, TRIG_FILE, PREFS_FILE = TMP / "luke_tasks.json", TMP / "luke_triggers.json", TMP / "luke_prefs.json"
FEED, PUSH, NOTES, SENT, LEDGER = [], [], [], [], []
ROWS = [{"id": "p1", "name": "Heron Yard", "folder": str(TMP / "Heron Yard"), "state": "done"},
        {"id": "p2", "name": "Kestrel Forge", "folder": str(TMP / "Kestrel Forge"), "state": "done"}]
HOST = {}
EVENTS = []
AWAY = {"on": False, "stay_awake": False}
S = types.SimpleNamespace(_same_folder=lambda a, b: bool(a and b) and os.path.normcase(a) == os.path.normcase(b),
                          session_detail=lambda sid, n=14: {"reply": ""}, CONFIG={"sessionsHosted": 1},
                          board_may_use_claude=lambda: False)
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
P.add_feed = lambda it, phone=False: (FEED.append(dict(it, at_clock=CLOCK["t"])), dict(it, seq=len(FEED)))[1]
P.log = lambda m: None
sys.modules["luke_phone"] = P


def _act(did, p, msg, fresh, said, mended, **k):
    SENT.append((p["name"], msg, k.get("confirmed"), CLOCK["t"]))
    busy = any(r.get("alive") and r.get("state") == "working" and S._same_folder(r["folder"], p["folder"]) for r in HOST.values())
    if busy:
        return (f"{p['name']} is busy at the moment; I'll pass that along as soon as it finishes.", None)
    return ("Done. I've passed that to " + p["name"] + ".", None)


PC = types.ModuleType("luke_phone_chat")
PC._act = _act
sys.modules["luke_phone_chat"] = PC
PP = types.ModuleType("luke_phone_push")
PP._queue_push = lambda kind, it: PUSH.append((kind, dict(it), CLOCK["t"]))
sys.modules["luke_phone_push"] = PP
LT = types.ModuleType("luke_timeline")
LT.WHO = ("pc", "phone", "settings", "trigger", "schedule", "system")
LT.add = lambda *a, **k: None
LT.record = lambda action, line, **k: LEDGER.append(dict(k, action=action, line=line))
LT.acting = lambda *a, **k: contextlib.nullcontext()
LT.current = lambda: ("", "")
LT.mark_undone_ref = lambda *a, **k: None
LT.commits = lambda folder, since: (True, [], "")
sys.modules["luke_timeline"] = LT
LPJ = types.ModuleType("luke_projects")
LPJ.ago = lambda s: f"{int(s)} seconds ago"
LPJ.ask_claude = lambda system, prompt, **k: ("", "no Claude in this test")
sys.modules["luke_projects"] = LPJ
RM = types.ModuleType("luke_remote")
RM.away_state = lambda: dict(AWAY)
RM.set_away = lambda on=None, stay_awake=None, who="phone", record=True: AWAY.update(on=bool(on)) or dict(AWAY)
RM.interrupt_project = lambda name: f"Stopped {name}."
sys.modules["luke_remote"] = RM
TERMM = types.ModuleType("luke_term")
TERMM.notify = lambda key, title, body: NOTES.append((key, title, body, CLOCK["t"]))
TERMM.hosted_rows = lambda: [dict(r) for r in HOST.values() if r.get("alive")]
TERMM.find_in = lambda folder, conv="": [dict(r) for r in HOST.values() if r.get("alive") and S._same_folder(r["folder"], folder)]
TERMM.row = lambda hid: dict(HOST[hid]) if hid in HOST else None
TERMM.host_available = lambda: True
TERMM.open_session = lambda *a, **k: {"ok": False, "message": "no sessions are opened in this test"}
sys.modules["luke_term"] = TERMM
CONN = types.ModuleType("luke_connect")
CONN.calendar_events = lambda start, end, max_age_s=300, purpose="today": [dict(e) for e in EVENTS]
CONN.conns = lambda: []
sys.modules["luke_connect"] = CONN
TOD = types.ModuleType("luke_today")
TOD.pending = lambda: False
TOD.brief_tick = lambda now: None
TOD.bump = lambda: None
sys.modules["luke_today"] = TOD
WB = types.ModuleType("luke_workbench")
WB.active = lambda: False
sys.modules["luke_workbench"] = WB

import luke_prefs  # noqa: E402
import luke_when  # noqa: E402
import luke_quiet  # noqa: E402
import luke_tasks  # noqa: E402
import luke_triggers  # noqa: E402
import luke_power  # noqa: E402

luke_prefs.enable(PREFS_FILE)
M = {}


def patch():
    """Point every module under test at the clock (and, in shim mode, at the zone). Run again after each reload."""
    K, TR = sys.modules["luke_tasks"], sys.modules["luke_triggers"]
    for mod in (luke_when, luke_quiet, K, TR, luke_power):
        mod.time = FAKE
        if SHIM and hasattr(mod, "dt"):
            mod.dt = DTNS
    K._now = lambda: CLOCK["t"]
    TR.start = lambda: None            # no watcher thread: the test ticks by hand, at the clock it chooses
    M["K"], M["TR"] = K, TR


def boot(now):
    """The server's start: the state files read back, then catch_up for reminders and timed instructions."""
    CLOCK["t"] = now
    patch()
    M["K"].enable(TASKS_FILE)
    M["TR"].enable(TRIG_FILE)
    missed_k = M["K"].catch_up()
    ALL_FIRED.extend(missed_k)
    missed_t = M["TR"].catch_up()
    return missed_k, missed_t


def crash_and_restart(now):
    """Luke stops without a goodbye (nothing flushed after this moment), then starts again at `now`."""
    old = M["K"]
    old._STORE.disable()                       # a pending timed write is lost, as when the process dies
    importlib.reload(sys.modules["luke_tasks"])
    importlib.reload(sys.modules["luke_triggers"])
    return boot(now)


ALL_FIRED = []          # every reminder item as it fired, kept by the test (the module keeps only its last 60)


def tick(now):
    CLOCK["t"] = now
    ALL_FIRED.extend(M["K"].tick(now))
    return M["TR"]._tick_all(now)


def fired_for(tid):
    return [f for f in ALL_FIRED if f.get("id") == tid]


def sweep(t0, t1, step=60):
    t = t0
    while t <= t1:
        tick(t)
        t += step


def task_by_text(text):
    return next((x for x in M["K"]._D["tasks"] if x["text"] == text), None)


patch()
boot(T(2026, 12, 1, 10, 0))
K, TR = M["K"], M["TR"]
check(TASKS_FILE.parent == TMP and luke_prefs.load().get("quiet_on") is True, "state files in the scratch folder; quiet hours on by default")
luke_prefs.set("speak_reminders", True)


def add(text, when, at_now):
    CLOCK["t"] = at_now
    okk, line, task, cid = M["K"].add(text, when, "pc", f"remind me {when} to {text}")
    return okk, line, task


# ======================================================================================== 1. spring forward: the hour that does not exist
sp = Z["spring"]
gh, gm = Z["gap"]
okk, line, t = add("water the ferns", f"tomorrow at {Z['gap_words']}", T(*shift(sp, -1), 20, 0))
check(okk and t and t["due"], f"spring: a reminder for {gh:02d}:{gm:02d} on the change day is set ({line})")
if okk:
    note(f"spring: asked for {gh:02d}:{gm:02d} on {sp}, which does not exist; set for {hm(t['due'])}; said: {line}")
    sweep(T(*shift(sp, -1), 20, 1), T(sp[0], sp[1], sp[2], 7, 0))
    fs = fired_for(t["id"])
    check(len(fs) == 1, f"spring: fires exactly once ({len(fs)})")
    if fs:
        f_at = L(fs[0]["t"])
        gap_end = T(sp[0], sp[1], sp[2], Z["gap_end"][0], Z["gap_end"][1])
        check(fs[0]["t"] >= gap_end, f"spring: not before the clocks have gone forward ({hm(fs[0]['t'])})")
        check(fs[0]["t"] - gap_end <= 3600, f"spring: within the hour after the change ({hm(fs[0]['t'])})")
        check((f_at.hour, f_at.minute) == (Z["gap_end"][0], gm), f"spring: at {Z['gap_end'][0]:02d}:{gm:02d} local, the same minutes "
              f"an hour on, as Python reads a time in the gap ({f_at:%H:%M})")
        note(f"spring: fired at {hm(fs[0]['t'])} local")

# a daily reminder at that nonexistent time: once on the change day, then back to its own time
okk, line, t = add("check the incubator", f"every day at {Z['gap_words']}", T(*shift(sp, -2), 12, 0))
check(okk and t["every"] and t["every"]["freq"] == "daily", f"spring: every day at {gh:02d}:{gm:02d} set ({line})")
sweep(T(*shift(sp, -2), 12, 0, 2), T(*shift(sp, 1), 12, 0), 120)
fs = fired_for(t["id"])
days = [L(f["t"]).date() for f in fs]
check(len(fs) == 3 and len(set(days)) == 3, f"spring: the daily {gh:02d}:{gm:02d} fires once a day, three days ({[hm(f['t']) for f in fs]})")
check(all((L(f["t"]).hour, L(f["t"]).minute) == (gh, gm) for f in fs if L(f["t"]).date() != _dtmod.date(*sp)),
      "spring: on the other days at its own time")
nxt = task_by_text("check the incubator")["due"]
check((L(nxt).hour, L(nxt).minute) == (gh, gm) and L(nxt).date() == _dtmod.date(*shift(sp, 2)),
      f"spring: next one back at {gh:02d}:{gm:02d} ({hm(nxt)})")
K.drop(t["id"], "pc")

# ======================================================================================== 2. fall back: the hour that happens twice
fa = Z["fall"]
rh, rm_ = Z["rep"]
okk, line, t = add("move the car", f"tomorrow at {Z['rep_words']}", T(*shift(fa, -1), 20, 0))
check(okk, f"fall: a reminder for {rh:02d}:{rm_:02d} on the change day is set ({line})")
if okk:
    first, second = T(*fa, rh, rm_, fold=0), T(*fa, rh, rm_, fold=1)
    check(second - first == 3600, f"fall: {rh:02d}:{rm_:02d} happens twice that night, an hour apart")
    check(abs(t["due"] - first) < 1, f"fall: set for the first {rh:02d}:{rm_:02d} ({hm(t['due'])})")
    sweep(T(*shift(fa, -1), 20, 1), T(fa[0], fa[1], fa[2], 6, 0))
    fs = fired_for(t["id"])
    check(len(fs) == 1, f"fall: fires exactly once, not again when {rh:02d}:{rm_:02d} comes round the second time ({[hm(f['t']) for f in fs]})")
    if fs:
        check(first <= fs[0]["t"] < first + 120, f"fall: at the first {rh:02d}:{rm_:02d} ({hm(fs[0]['t'])})")
okk, line, t = add("feed the night cat", f"every day at {Z['rep_words']}", T(*shift(fa, -2), 12, 0))
sweep(T(*shift(fa, -2), 12, 0, 2), T(*shift(fa, 1), 12, 0), 120)
fs = fired_for(t["id"])
per_day = {}
for f in fs:
    per_day[L(f["t"]).date()] = per_day.get(L(f["t"]).date(), 0) + 1
check(okk and len(fs) == 3 and all(v == 1 for v in per_day.values()),
      f"fall: the daily {rh:02d}:{rm_:02d} fires once on each of three days, once on the change day ({[hm(f['t']) for f in fs]})")
K.drop(t["id"], "pc")

# ======================================================================================== 3. every day at 9 across both changes
for name, day in (("spring", sp), ("fall", fa)):
    okk, line, t = add(f"read the meter {name}", "every day at 9", T(*shift(day, -3), 12, 0))
    check(okk and t["every"]["freq"] == "daily" and t["every"]["time"] == "09:00", f"{name}: every day at 9 set ({line})")
    sweep(T(*shift(day, -3), 12, 0, 2), T(*shift(day, 3), 12, 0), 300)
    fs = fired_for(t["id"])
    loc = [L(f["t"]) for f in fs]
    check(len(fs) == 6 and len({d.date() for d in loc}) == 6, f"{name}: six days, six firings ({[f'{d:%m-%d %H:%M}' for d in loc]})")
    check(all((d.hour, d.minute) == (9, 0) for d in loc), f"{name}: always 09:00 local, before and after the change")
    gaps = [round((b["t"] - a["t"]) / 3600, 2) for a, b in zip(fs, fs[1:])]
    check(sorted(set(gaps)) == [23.0, 24.0] if name == "spring" else sorted(set(gaps)) == [24.0, 25.0],
          f"{name}: one day is {'23' if name == 'spring' else '25'} hours long, the others 24 ({gaps})")
    K.drop(t["id"], "pc")

# timed instruction (luke_triggers every) at 9 across the spring change
CLOCK["t"] = T(*shift(sp, -2), 12, 0)
okw, line = TR.act("when", ["Heron Yard", "every day at 9", "notify", "Look at the overnight build."])
check(okw and TR.timed() and TR.timed()[0]["on"] == "every", f"a timed 'every day at 9' instruction ({line})")
n0 = len([x for x in TR.fired(0)])
sweep(T(*shift(sp, -2), 12, 0, 2), T(*shift(sp, 1), 12, 0), 300)
tf = TR.fired(0)[n0:]
check(len(tf) == 3 and all(f["line"].startswith("It's 09:00") for f in tf),
      f"triggers: fires three days at 09:00 across the spring change ({[(hm(f['t']), f['line'][:30]) for f in tf]})")
check(all(not f.get("missed") for f in tf), "triggers: none counted as missed")
TR.act("unwhen", ["all"])
for w in TR.timed():
    TR.drop(w["id"])

# ======================================================================================== 4. every weekday across a month
okk, line, t = add("stand-up notes", "every weekday at 8:30", T(2027, 2, 28, 12, 0))
check(okk and t["every"]["freq"] == "weekdays", f"every weekday at 8:30 set ({line})")
sweep(T(2027, 2, 28, 12, 0, 2), T(2027, 3, 31, 23, 55), 300)
fs = fired_for(t["id"])
loc = [L(f["t"]) for f in fs]
want = [_dtmod.date(2027, 3, d) for d in range(1, 32) if _dtmod.date(2027, 3, d).weekday() < 5]
check([d.date() for d in loc] == want, f"weekdays: March 2027 fires on its {len(want)} weekdays and no weekend day "
      f"({len(loc)} firings; weekend: {[str(d.date()) for d in loc if d.weekday() >= 5]})")
check(all((d.hour, d.minute) == (8, 30) for d in loc), f"weekdays: always 08:30 local, across the DST change in March "
      f"({sorted({f'{d:%H:%M}' for d in loc})})")
check(len(fs) == len({f["t"] for f in fs}), "weekdays: no day fired twice")
nxt = task_by_text("stand-up notes")["due"]
check(L(nxt) == DT(2027, 4, 1, 8, 30), f"weekdays: next is Thu 1 April 08:30 ({hm(nxt)})")
K.drop(t["id"], "pc")

# ======================================================================================== 5. due while Luke was off
day = (2027, 5, 12)                                       # a Wednesday, no DST change near
FEED.clear()
PUSH.clear()
NOTES.clear()
add("call the dentist", "at 11", T(*day, 9, 0))
add("water the tomatoes", "every day at 11:15", T(*day, 9, 0))
okk, _l, t_late = add("check the post", "at 12", T(*day, 9, 0))
CLOCK["t"] = T(*day, 9, 0)
okw, line = TR.act("when", ["Heron Yard", "at 11:05", "notify", "Stretch your legs."])
check(okw, f"a timed notify for 11:05 ({line})")
tick(T(*day, 10, 30))                                    # running, nothing due yet
mk, mt = crash_and_restart(T(*day, 14, 0))               # off from 10:30 to 14:00
K, TR = M["K"], M["TR"]
check(len(mk) == 1 and mk[0]["missed"], f"off: one 'while I was off' item at start ({mk})")
if mk:
    check("call the dentist (11:00)" in mk[0]["line"] and "water the tomatoes (11:15)" in mk[0]["line"]
          and "check the post (12:00)" in mk[0]["line"], f"off: names each missed reminder with its time ({mk[0]['line']})")
check(len(mt) == 1 and mt[0].startswith("I was off at 11:05, so I didn't remind you"), f"off: the timed notify is told, not carried out ({mt})")
check(sum(1 for f in FEED if f.get("event") == "missed") == 1 and sum(1 for k, *_ in PUSH if k == "reminder") == 1,
      f"off: one feed line and one push for the missed reminders ({[f.get('event') for f in FEED]})")
check(len(K.page_get({"since": ["0"]})["unsaid"]) == 1, "off: the page has it to say, once")
look = tick(T(*day, 14, 1))
late = [f for f in ALL_FIRED if T(*day, 14, 0, 30) < f["t"] <= T(*day, 14, 1)]     # (earlier sections ran later dates)
check(look == [] and late == [], f"off: the first look after start fires nothing again ({look} {late})")
# a second restart before the page said it: nothing new, still owed once
mk2, mt2 = crash_and_restart(T(*day, 14, 5))
K, TR = M["K"], M["TR"]
check(mk2 == [] and mt2 == [], f"off: a second restart announces nothing new ({mk2} {mt2})")
check(sum(1 for f in FEED if f.get("event") == "missed") == 1 and len(PUSH) == 1, "off: no second feed line or push")
uns = K.page_get({"since": ["0"]})["unsaid"]
check(len(uns) == 1, f"off: still owed to the page once after the restart ({len(uns)})")
check(K.ack(uns[0]["seq"]) if uns else False, "off: the page says it (ack)")
mk3, mt3 = crash_and_restart(T(*day, 14, 10))
K, TR = M["K"], M["TR"]
check(mk3 == [] and mt3 == [] and K.page_get({"since": ["0"]})["unsaid"] == [], "off: after it was said and a third restart: nothing")
sweep(T(*day, 14, 10, 2), T(*shift(day, 1), 12, 0), 300)
tom = [f for f in ALL_FIRED if not f.get("missed") and f["text"] == "water the tomatoes"]
check(len(tom) == 1 and (L(tom[0]["t"]).hour, L(tom[0]["t"]).minute) == (11, 15) and L(tom[0]["t"]).date() == _dtmod.date(*shift(day, 1)),
      f"off: the repeating one comes round once the next day at 11:15 ({[hm(f['t']) for f in tom]})")
check(not any(f["text"] in ("call the dentist", "check the post") and not f.get("missed") for f in ALL_FIRED),
      "off: the missed one-offs are never fired late")
check(any(x["overdue"] for x in K.list_open() if x["text"] == "call the dentist"), "off: a missed one-off stays open, overdue")
# due 30 s before the restart (inside catch_up's minute): exactly once in all
add("take the pills", "at 16:00", T(*day, 15, 0))
tick(T(*day, 15, 59, 0))
mk4, _ = crash_and_restart(T(*day, 16, 0, 30))
K, TR = M["K"], M["TR"]
tick(T(*day, 16, 0, 33))
tick(T(*day, 16, 5))
pills = [f for f in ALL_FIRED if "take the pills" in f["text"]]
check(len(pills) == 1, f"off: a reminder due 30 s before the restart is said exactly once ({[(f['line'], f.get('missed')) for f in pills]})")
# a timed notify missed by less than the 15-minute grace: carried out late, once
CLOCK["t"] = T(*day, 16, 10)
TR.act("when", ["Heron Yard", "at 17:00", "notify", "Feed the fish."])
tick(T(*day, 16, 50))
_, mt5 = crash_and_restart(T(*day, 17, 5))
K, TR = M["K"], M["TR"]
check(len(mt5) == 1 and "Feed the fish." in mt5[0] and not mt5[0].startswith("I was off"),
      f"off: 5 minutes late (within the grace) it is carried out at start ({mt5})")
_, mt6 = crash_and_restart(T(*day, 17, 6))
K, TR = M["K"], M["TR"]
check(mt6 == [] and tick(T(*day, 17, 7)) == [], "off: and not again after another restart")

# ======================================================================================== 6. two reminders in the same minute
day = (2027, 5, 13)
FEED.clear()
PUSH.clear()
o1, _l, a1 = add("ring the plumber", "at 4pm", T(*day, 10, 0))
o2, _l, a2 = add("send the invoice", "at 16:00", T(*day, 10, 1))
check(o1 and o2 and a1["due"] == a2["due"], "same minute: two reminders for 16:00")
tick(T(*day, 16, 0, 2))
tick(T(*day, 16, 0, 5))
tick(T(*day, 16, 0, 40))
tick(T(*day, 16, 3))
check(len(fired_for(a1["id"])) == 1 and len(fired_for(a2["id"])) == 1, "same minute: both fire, each once")
check(sum(1 for f in FEED if f.get("event") == "reminder") == 2 and sum(1 for k, *_ in PUSH if k == "reminder") == 2,
      "same minute: two feed lines, two pushes")
crash_and_restart(T(*day, 16, 10))
K, TR = M["K"], M["TR"]
tick(T(*day, 16, 11))
check(len(fired_for(a1["id"])) == 1 and len(fired_for(a2["id"])) == 1, "same minute: still once each after a restart")

# ======================================================================================== 7. snooze, then restart
o, _l, sn = add("put the bins out", "at 17:00", T(*day, 16, 30))
tick(T(*day, 17, 0, 3))
check(len(fired_for(sn["id"])) == 1, "snooze: came due at 17:00")
CLOCK["t"] = T(*day, 17, 1)
oks, line, s2 = K.snooze(sn["id"], "", 10, "pc")
check(oks and L(s2["due"]) == DT(*day, 17, 11), f"snooze: 10 minutes ({line})")
crash_and_restart(T(*day, 17, 5))
K, TR = M["K"], M["TR"]
for m in range(5, 11):
    tick(T(*day, 17, m, 30))
check(len(fired_for(sn["id"])) == 1, "snooze: not before 17:11 after the restart")
tick(T(*day, 17, 11, 2))
tick(T(*day, 17, 30))
check(len(fired_for(sn["id"])) == 2, f"snooze: comes due once more at 17:11 ({[hm(f['t']) for f in fired_for(sn['id'])]})")
# snoozed, and Luke is off when the snooze ends
CLOCK["t"] = T(*day, 17, 31)
K.snooze(sn["id"], "", 10, "pc")
mk, _ = crash_and_restart(T(*day, 18, 30))
K, TR = M["K"], M["TR"]
check(len(mk) == 1 and "put the bins out (17:41)" in mk[0]["line"], f"snooze: a snooze that ended while off is told once at start ({mk})")
mk, _ = crash_and_restart(T(*day, 18, 35))
K, TR = M["K"], M["TR"]
tick(T(*day, 18, 36))
check(mk == [] and len(fired_for(sn["id"])) == 3, "snooze: and not again")

# ======================================================================================== 8. done, then restart
o, _l, dn = add("pay the window cleaner", "at 19:00", T(*day, 18, 40))
tick(T(*day, 19, 0, 2))
CLOCK["t"] = T(*day, 19, 5)
okd, line, _x = K.done(dn["id"], "pc")
check(okd and line.startswith("Done"), f"done: {line}")
crash_and_restart(T(*day, 19, 10))
K, TR = M["K"], M["TR"]
sweep(T(*day, 19, 11), T(*shift(day, 2), 12, 0), 900)
check(len(fired_for(dn["id"])) == 1 and not any(x["id"] == dn["id"] for x in K.list_open()), "done: never fires again, not on the list")
o, _l, dn2 = add("renew the parking permit", "at 20:00", T(*shift(day, 2), 12, 0))
CLOCK["t"] = T(*shift(day, 2), 12, 1)
K.done(dn2["id"], "pc")
mk, _ = crash_and_restart(T(*shift(day, 2), 21, 0))       # off across its time
K, TR = M["K"], M["TR"]
tick(T(*shift(day, 2), 21, 1))
check(mk == [] and fired_for(dn2["id"]) == [], "done before its time, Luke off across it: never said")

# ======================================================================================== 9. a scheduled tell to a busy session
day = (2027, 5, 17)
KF = str(TMP / "Kestrel Forge")
HOST["h1"] = {"id": "h1", "folder": KF, "alive": True, "state": "working", "conv": "c0nv1", "started": T(*day, 19, 0)}
CLOCK["t"] = T(*day, 20, 0)
n_sent = len(SENT)
okw, line = TR.act("when", ["Kestrel Forge", "at 9 tonight", "tell", "Kestrel Forge", "run the slow tests"])
check(okw and TR.timed() and L(TR.timed()[0]["at"]) == DT(*day, 21, 0), f"busy tell: set for 21:00 ({line})")
for m in range(55, 60):
    tick(T(*day, 20, m))
check(len(SENT) == n_sent, "busy tell: nothing before 21:00")
out = tick(T(*day, 21, 0, 2))
check(len(SENT) == n_sent + 1 and SENT[-1][:3] == ("Kestrel Forge", "run the slow tests", True),
      f"busy tell: handed over once at 21:00 ({SENT[n_sent:]})")
check(out and "busy at the moment" in out[0], f"busy tell: the line says it waits for the session ({out})")
check(not TR.active_runs(), "busy tell: not a run of its own (queued as any tell to a busy session)")
for m in range(1, 6):
    tick(T(*day, 21, m))
crash_and_restart(T(*day, 21, 10))
K, TR = M["K"], M["TR"]
HOST["h1"]["state"] = "input"                             # the session finishes its turn
sweep(T(*day, 21, 11), T(*day, 23, 0), 300)
check(len(SENT) == n_sent + 1 and TR.timed() == [], f"busy tell: fired once in all, also after a restart ({len(SENT) - n_sent})")
note("busy tell: the waiting itself is luke_phone_chat._act's queue (a stand-in here); luke_triggers hands it over once")

# ======================================================================================== 10. keeping the PC awake (10 minutes ahead) and the wake timer
day = (2027, 5, 18)
for x in list(K.list_open()):
    K.drop(x["id"], "pc")
HOST.clear()
o, _l, aw = add("start the bread machine", "at 15:00", T(*day, 12, 0))


def wanted(at):
    CLOCK["t"] = at
    with real_time_at_clock():
        return luke_power._wanted()


w0 = wanted(T(*day, 14, 49, 59))
w1 = wanted(T(*day, 14, 50, 0))
w2 = wanted(T(*day, 14, 59, 50))
w3 = wanted(T(*day, 15, 0, 20))                           # due, the watcher has not looked yet
check(not w0[0], f"awake: not held at 14:49:59 ({w0})")
check(w1[0] and w1[1].startswith("a reminder is due at "), f"awake: held from 14:50, ten minutes ahead ({w1})")
check(w2[0] and w3[0], "awake: held until it fires")
tick(T(*day, 15, 0, 25))
w4 = wanted(T(*day, 15, 0, 30))
check(not w4[0], f"awake: let go once it has fired ({w4})")
o, _l, aw2 = add("dose the starter", "every day at 15:30", T(*day, 15, 1))
check(not wanted(T(*day, 15, 19, 59))[0] and wanted(T(*day, 15, 20, 0))[0], "awake: a repeating one is held from 10 minutes ahead too")
tick(T(*day, 15, 30, 3))
check(not wanted(T(*day, 15, 30, 10))[0], "awake: and let go after it fired (the next is tomorrow)")
K.drop(aw2["id"], "pc")
CLOCK["t"] = T(*day, 16, 0)
TR.act("when", ["Heron Yard", "at 17:00", "notify", "Check the oven."])
check(not wanted(T(*day, 16, 49, 59))[0] and wanted(T(*day, 16, 50))[0], "awake: a timed instruction is held from 10 minutes ahead")
tick(T(*day, 17, 0, 3))
check(not wanted(T(*day, 17, 0, 10))[0], "awake: let go after the timed instruction fired")
# the wake timer (Windows waitable timer, stood in): 2 minutes before the next timed instruction, pref on
calls = []


class K32:
    def CreateWaitableTimerExW(self, *a):
        calls.append(("Create",))
        return 77

    def SetWaitableTimer(self, h, due, *a):
        calls.append(("Set", due._obj.value if hasattr(due, "_obj") else None))
        return 1

    def CancelWaitableTimer(self, h):
        calls.append(("Cancel",))
        return 1

    def CloseHandle(self, h):
        calls.append(("Close",))
        return 1


luke_power._IS_WINDOWS = True
luke_power._kernel32 = lambda: K32()
luke_power._WAKE.update(t=None, h=None, said=False, tried=None)
luke_prefs.set("wake_for_schedule", True)
CLOCK["t"] = T(*day, 20, 0)
TR.act("when", ["Heron Yard", "at 23:30", "notify", "Lock up."])
luke_power.wake_tick()
sets = [c for c in calls if c[0] == "Set"]
due_ft = int((T(*day, 23, 28) + 11644473600) * 10_000_000)
check(sets and sets[-1][1] == due_ft, f"wake timer: armed for 23:28, two minutes ahead ({sets})")
for w in TR.timed():
    TR.drop(w["id"])
calls.clear()
o, _l, rm1 = add("take the cake out", "at 23:45", T(*day, 20, 1))
luke_power.wake_tick()
armed = luke_power.wake_state()["armed"]
check(True, "wake timer with only a reminder waiting looked at")
note(f"wake timer with only a reminder (no timed instruction) waiting: {'armed' if armed else 'not armed: a sleeping PC is not woken for a reminder'}")
luke_prefs.set("wake_for_schedule", False)
luke_power.wake_tick()
luke_power._IS_WINDOWS = os.name == "nt"
K.drop(rm1["id"], "pc")

# ======================================================================================== 11. quiet hours and calendar events: carded and pushed, never spoken
day = (2027, 5, 19)
FEED.clear()
PUSH.clear()
NOTES.clear()
luke_prefs.set("quiet_on", True)
luke_prefs.set("quiet_from", "22:00")
luke_prefs.set("quiet_to", "07:00")
o, _l, q1 = add("set the alarm", "at 11pm", T(*day, 12, 0))
since = K.seq()
tick(T(*day, 23, 0, 2))
f = fired_for(q1["id"])
check(f and f[0]["speak"] is False and f[0]["why_quiet"] == "quiet hours", f"quiet hours: not spoken ({f})")
check(any(x["id"] == q1["id"] for x in K.page_get({"since": [str(since)]})["fired"]), "quiet hours: still a card on the page")
check(any(e.get("event") == "reminder" and e.get("task_id") == q1["id"] for e in FEED) and any(k == "reminder" and i.get("task_id") == q1["id"] for k, i, _ in PUSH),
      "quiet hours: still in the phone's feed and pushed")
check(any(n[1] == "Reminder" for n in NOTES), "quiet hours: and a system notification (no Luke window in use)")
o, _l, q0 = add("say good morning", "tomorrow at 7am", T(*day, 23, 5))
tick(T(*shift(day, 1), 7, 0, 2))
f = fired_for(q0["id"])
check(f and f[0]["speak"] is True, "quiet hours: spoken again at 07:00 (the end is not quiet)")
day = (2027, 5, 20)
EVENTS[:] = [{"id": "e:c1:0", "title": "Team sync", "start": DT(*day, 13, 0).astimezone(), "end": DT(*day, 14, 0).astimezone(), "all_day": False}]
FEED.clear()
PUSH.clear()
o, _l, c1 = add("chase the quote", "at 13:30", T(*day, 12, 0))
o, _l, c2 = add("book the van", "at 14:00", T(*day, 12, 1))
tick(T(*day, 13, 30, 2))
tick(T(*day, 14, 0, 2))
f1, f2 = fired_for(c1["id"]), fired_for(c2["id"])
check(f1 and f1[0]["speak"] is False and f1[0]["why_quiet"] == "during Team sync", f"event: not spoken during the meeting ({f1})")
check(any(e.get("task_id") == c1["id"] for e in FEED) and any(i.get("task_id") == c1["id"] for _k, i, _ in PUSH), "event: still fed and pushed")
check(f2 and f2[0]["speak"] is True, f"event: spoken once the meeting has ended at 14:00 ({f2})")
CLOCK["t"] = T(*day, 12, 2)
TR.act("when", ["Heron Yard", "at 13:15", "notify", "Stretch."])
n0 = len(TR.fired(0))
tick(T(*day, 13, 15, 2))
tf = TR.fired(0)[n0:]
check(tf and tf[0]["speak"] is False and tf[0]["why_quiet"] == "during Team sync", f"event: a timed instruction is not spoken either ({tf})")
check(any(e.get("kind") == "luke" and "Stretch." in e.get("text", "") for e in FEED), "event: the timed line is in the phone's feed")
# a missed-while-off line that lands in a meeting (the next day, same meeting)
day = (2027, 5, 21)
EVENTS[:] = [{"id": "e:c1:1", "title": "Team sync", "start": DT(*day, 13, 0).astimezone(), "end": DT(*day, 14, 0).astimezone(), "all_day": False}]
o, _l, c3 = add("send the minutes", "at 13:10", T(*day, 12, 3))
tick(T(*day, 13, 0))
mk, _ = crash_and_restart(T(*day, 13, 45))
K, TR = M["K"], M["TR"]
check(mk and mk[0]["speak"] is False and mk[0]["why_quiet"] == "during Team sync", f"event: the 'while I was off' line is not spoken in a meeting ({mk})")
check(any(e.get("event") == "missed" for e in FEED), "event: but it is fed (and pushed)")
EVENTS.clear()

# ======================================================================================== 12. the year boundary
now = T(2027, 12, 31, 23, 50)                              # a Friday
o, line, y1 = add("wish everyone happy new year", "in 20 minutes", now)
check(o and L(y1["due"]) == DT(2028, 1, 1, 0, 10) and "Tomorrow 00:10" in line, f"year: in 20 minutes is 00:10 on 1 January ({line})")
o, line, y2 = add("put the decorations away", "on 2 January at 9", now)
check(o and L(y2["due"]) == DT(2028, 1, 2, 9, 0), f"year: '2 January' said on 31 December is next year's ({line})")
o, line, y3 = add("weekly report", "every weekday at 9", now)
check(o and L(y3["due"]) == DT(2028, 1, 3, 9, 0), f"year: every weekday from a Friday night is Monday 3 January ({line})")
o, line, y4 = add("pay the rent", "every month on the 31st at 9", now)
check(o and L(y4["due"]) == DT(2028, 1, 31, 9, 0), f"year: monthly on the 31st from 31 Dec 23:50 is 31 January ({line})")
sweep(T(2027, 12, 31, 23, 50, 2), T(2028, 1, 4, 12, 0), 300)
check([hm(f["t"]) for f in fired_for(y1["id"])] == ["2028-01-01 00:10"], f"year: 00:10 fired once ({[hm(f['t']) for f in fired_for(y1['id'])]})")
check([hm(f["t"]) for f in fired_for(y2["id"])] == ["2028-01-02 09:00"], "year: 2 January 09:00 fired once")
check([hm(f["t"]) for f in fired_for(y3["id"])] == ["2028-01-03 09:00", "2028-01-04 09:00"],
      f"year: weekdays skip New Year's weekend ({[hm(f['t']) for f in fired_for(y3['id'])]})")
check(K.public(task_by_text("put the decorations away"), T(2027, 12, 31, 23, 50))["due_label"] == "Sun 2 Jan 2028 09:00",
      "year: the label names the new year")
mk, _ = crash_and_restart(T(2028, 1, 4, 12, 5))
K, TR = M["K"], M["TR"]
check(mk == [], "year: a restart after the new year says nothing again")
for x in list(K.list_open()):
    K.drop(x["id"], "pc")

# ======================================================================================== 13. 29 February (2028)
o, line, f29 = add("leap day lunch", "on 29 February 2028 at 12:30", T(2027, 12, 1, 10, 0))
check(o and L(f29["due"]) == DT(2028, 2, 29, 12, 30), f"leap: 29 February 2028 with the year ({line})")
o, line, f29b = add("leap day call", "on 29 February at 9", T(2027, 12, 1, 10, 0))
check(o and f29b and L(f29b["due"]) == DT(2028, 2, 29, 9, 0),
      f"leap: '29 February' said in December 2027 (no year) is the coming one ({line})")
o, line, f29c = add("leap check", "on 29 February at 9", T(2028, 2, 1, 10, 0))
check(o and L(f29c["due"]) == DT(2028, 2, 29, 9, 0), f"leap: '29 February' said in February 2028 ({line})")
o, line, bad29 = add("not a day", "on 29 February 2027 at 9", T(2026, 12, 1, 10, 0))
check(not o, f"leap: 29 February 2027 is refused ({line})")
r = luke_when.parse("every month on the 29th at 9", T(2027, 1, 30, 10, 0))
seq_m = []
t0 = T(2027, 1, 30, 10, 0)
for _ in range(14):
    t0 = luke_when.next_after(r["every"], t0)
    seq_m.append(f"{L(t0):%Y-%m-%d}")
check(seq_m[0] == "2027-02-28" and "2028-02-29" in seq_m and "2027-03-29" in seq_m,
      f"leap: monthly on the 29th is 28 Feb in 2027, 29 Feb in 2028 ({seq_m})")
o, line, m31 = add("meter reading", "every month on the 31st at 9", T(2028, 2, 1, 10, 0))
check(o and L(m31["due"]) == DT(2028, 2, 29, 9, 0), f"leap: monthly on the 31st falls on 29 February 2028 ({line})")
o, line, dl = add("daily leap", "every day at 9", T(2028, 2, 28, 10, 0))
sweep(T(2028, 2, 28, 10, 0, 2), T(2028, 3, 1, 12, 0), 300)
check([f"{L(f['t']):%m-%d %H:%M}" for f in fired_for(dl["id"])] == ["02-29 09:00", "03-01 09:00"],
      f"leap: a daily one fires on 29 February and 1 March ({[hm(f['t']) for f in fired_for(dl['id'])]})")
check(len(fired_for(m31["id"])) == 1 and len(fired_for(f29c["id"])) == 1 and len(fired_for(f29["id"])) == 1,
      f"leap: each 29 February reminder fired once ({len(fired_for(m31['id']))} {len(fired_for(f29c['id']))} {len(fired_for(f29['id']))})")
check(luke_when.label(T(2028, 2, 29, 9, 0), T(2028, 2, 1, 10, 0)) == "Tue 29 Feb 09:00", "leap: label Tue 29 Feb")
check(luke_when.label(T(2028, 2, 29, 9, 0), T(2027, 12, 1, 10, 0)) == "Tue 29 Feb 2028 09:00", "leap: label from the year before")

# ======================================================================================== done
for mod in (M["K"],):
    mod._STORE.disable()
if bad == 0:
    shutil.rmtree(TMP, ignore_errors=True)
else:
    print(f"scratch kept: {TMP}")
finish()
