"""Chained instructions (2026-12-18): "when Kestrel Forge finishes, tell Heron Yard to pull its changes".

The brain writes `[[do: when | Project | event | verb | args…]]`:
    event  finished | needs you | stopped, optionally followed by "if <condition>" ("finished if the tests failed")
    verb   tell <project> <message> | notify <words to say> | interrupt <project>
and `[[do: unwhen | Project]]` (or `all`) to cancel. Each instruction runs once. A watcher (one thread, a look every
POLL_S seconds, only while something is waiting) reads the board and the sessions in Luke's window and fires on the
change: a session that was working and no longer is (or a new `finished` id from the hooks), a new question or
permission wait, a stall or a usage-limit stop. A condition is judged by Claude Haiku against the session's latest
report, only while Claude answers for Luke; when it does not hold, or cannot be judged, nothing is done and the user is told so. What fired is said on the page (and goes to
the phone's feed), and is in what Claude is shown, so "did you tell Heron Yard?" has an answer.

The project to act on is kept as its folder (and the conversation that was open there) when the instruction is given,
and that folder is what is used when it fires, on the board or not: a name alone could by then mean another project.

State: `interface\\luke_triggers.json` (git-ignored), so an instruction survives a restart of Luke. Instructions
older than KEEP_S are dropped unfired, and the user is told.

Timed instructions (1.3): when the event words are a time ("at 9 tonight", "every weekday at 2"), the entry waits for
that time instead (on "at" or "every"; luke_when reads the words). "at" runs once; "every" runs and moves on to its next
time. One missed by more than its grace (the PC was asleep or Luke was off) is not carried out late: the user is told.
Timed entries never expire. The same watcher thread also drives luke_tasks (reminders) while anything waits.

Scheduled work (1.3 item 15): `[[do: when | P | every night at 2 | session | P | run the tests]]` starts a new
conversation in P at that time, in Luke's own window, with the instruction typed as its first message. Each firing is a
run (state "runs", last RUNS_KEEP): away mode is on while it works (and put back if Luke turned it on), the watcher
follows it to finished / needs you / stopped (no progress for six hours), and the result goes to Today, the record, the
phone's feed and push. A project already working at that time is not started twice (the run is "missed"), and a time
missed while Luke was off is said once ("I was off at 02:00, so Heron Yard's run didn't happen.").
"""
import hashlib
import json
import os
import re
import shutil
import threading
import time
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
STORE = HERE / "luke_triggers.json"
POLL_S = 3.0
KEEP_S = 12 * 3600
MAX_WAITING = 12            # event instructions only
MAX_TIMED = 40
GRACE_S = 900
FIRED_KEEP = 40
_LOCK = threading.RLock()
_STATE = {"thread": None, "prev": {}}
EVENTS = {"finished": "finishes", "needs_you": "needs you", "stopped": "stops", "at": "is due", "every": "comes round"}
TIMED = ("at", "every")
THEN = ("tell", "notify", "interrupt", "session")
RUNS_KEEP = 30
RUN_STALL_S = 6 * 3600      # a run that shows no progress this long is stopped (counted as stopped, not killed)
RUN_GRACE_S = 90            # a session that has not shown up in the host's list by then counts as ended
RUN_IDLE_S = 600            # a run that never started working within this is over
ACTIVE = ("running", "needs_you")
_STARTED = 0.0              # when Luke started (enable()): his session host needs a moment to list what is open


def _P():
    import luke_phone
    return luke_phone


def _rows():
    """The board's rows, plus each session open in Luke's window whose folder has no row yet: a conversation that has
    said nothing has no transcript, so the board does not list it (validation 2026-12-21: "in 4 minutes tell Wren Mill
    …" right after opening it was refused). The added row is the folder's name and path, as a PC row click opens it."""
    P = _P()
    rows = list(P._board_raw() or [])
    try:
        have = {P._fkey(r.get("folder")) for r in rows if r.get("folder")}
        for c in P._channels():
            cwd = c.get("cwd") or ""
            if not c.get("hosted") or not cwd or P._fkey(cwd) in have:
                continue
            have.add(P._fkey(cwd))
            rows.append({"id": "host:" + str(c.get("term") or c.get("id") or ""), "name": os.path.basename(cwd.rstrip("\\/")) or cwd,
                         "folder": cwd, "state": "idle", "label": "OPEN", "hosted_only": True})
    except Exception as e:  # noqa: BLE001
        log(f"rows: hosted sessions {type(e).__name__}")
    return rows


def log(msg):
    try:
        _P().log("triggers: " + msg)
    except Exception:  # noqa: BLE001
        pass


# ---------------------------------------------------------------- state
# Memory only until the server calls enable() (tests and tools never write the user's file).
_MEM = {"on": False, "d": None}


def enable(path=None):
    global STORE, _STARTED
    if path:
        STORE = Path(path)
    _STARTED = time.time()
    _MEM["on"] = True


def _load():
    if not _MEM["on"]:
        return json.loads(json.dumps(_MEM["d"])) if _MEM["d"] else {"waiting": [], "fired": []}
    try:
        d = json.loads(STORE.read_text(encoding="utf-8"))
        if isinstance(d, dict):
            d.setdefault("waiting", [])
            d.setdefault("fired", [])
            return d
    except FileNotFoundError:
        pass
    except Exception as e:  # noqa: BLE001
        log(f"{STORE.name} unreadable ({type(e).__name__}); starting empty")
    return {"waiting": [], "fired": []}


def _save(d):
    if not _MEM["on"]:
        _MEM["d"] = json.loads(json.dumps(d))
        return
    import luke_persist
    luke_persist.write_json(STORE, d, ascii=False)
    luke_persist.restrict(STORE)                     # never raises


def seq():
    """Moves whenever what is waiting or what fired changes; kept in the file so it never goes back after a restart."""
    with _LOCK:
        return int(_load().get("seq") or 0)


def stats_part():
    with _LOCK:
        d = _load()
    ws = d["waiting"]
    return {"seq": int(d.get("seq") or 0), "waiting": sum(1 for w in ws if w.get("on") not in TIMED),
            "timed": sum(1 for w in ws if w.get("on") in TIMED),
            "running": sum(1 for r in d.get("runs") or [] if isinstance(r, dict) and r.get("state") == "running")}


def waiting():
    with _LOCK:
        return list(_load()["waiting"])


def timed():
    """The timed instructions, soonest first."""
    return sorted((w for w in waiting() if w.get("on") in TIMED), key=lambda w: w.get("at") or 0)


def next_at():
    ts = [float(w["at"]) for w in waiting() if w.get("on") in TIMED and w.get("at")]
    return min(ts) if ts else None


def drop(wid):
    """Take one instruction out by its id. -> True when it was there."""
    with _LOCK:
        d = _load()
        keep = [w for w in d["waiting"] if w.get("id") != wid]
        if len(keep) == len(d["waiting"]):
            return False
        d["waiting"] = keep
        d["seq"] = int(d.get("seq") or 0) + 1
        _save(d)
    return True


def runs(since=0):
    """Scheduled session runs (1.3 item 15 fills these; kept here so the state file has one owner)."""
    with _LOCK:
        return [r for r in _load().get("runs") or [] if isinstance(r, dict) and (r.get("started") or 0) > since]


def running():
    return [r for r in runs() if r.get("state") == "running"]


def fired(since=0):
    with _LOCK:
        return [f for f in _load()["fired"] if f.get("seq", 0) > since]


def parse_event(text):
    """'finished if the tests failed' -> ('finished', 'the tests failed'); unknown -> (None, '')."""
    t = " ".join(str(text or "").split())
    cond = ""
    m = re.search(r"(?:^|\s)if\s+(\S.*)$", t, re.I)
    if m:
        cond, t = m.group(1).strip(), t[:m.start()].strip()
    low = t.lower()
    if re.search(r"finish|done|complete|ends?\b|stops? working|is free|idle|ready", low):
        ev = "finished"
    elif re.search(r"need|ask|question|permission|wait|prompt|stuck on", low):
        ev = "needs_you"
    elif re.search(r"stop|stall|fail|limit|error|crash", low):
        ev = "stopped"
    else:
        ev = None
    return ev, cond[:300]


# ---------------------------------------------------------------- the brain's verbs
def act(verb, args, origin="pc"):
    """-> (ok, line to say)."""
    P = _P()
    args = [str(a).strip() for a in args or [] if str(a).strip()]
    if verb == "unwhen":
        who = (args[0] if args else "all").lower()
        with _LOCK:
            d = _load()
            if re.fullmatch(r"[0-9a-f]{10}", who) and any(w.get("id") == who for w in d["waiting"]):
                w0 = next(w for w in d["waiting"] if w.get("id") == who)        # one instruction, by its id (Settings' ✕)
                d["waiting"] = [w for w in d["waiting"] if w.get("id") != who]
                _save(d)
                _bump()
                _ledger("when", "Dropped: " + _short(describe(w0, done=True), 120), origin, w0.get("folder") or "", w0.get("name") or "")
                return True, "Done. I've dropped that."
            keep = [w for w in d["waiting"] if not (who in ("all", "everything") or P._squash(w["name"]) == P._squash(who)
                                                   or P._loose(who, w["name"]))]
            gone = len(d["waiting"]) - len(keep)
            d["waiting"] = keep
            _save(d)
        _bump()
        if gone:
            _ledger("when", f"Dropped {gone} waiting instruction{'s' if gone != 1 else ''}" + ("" if who in ("all", "everything") else f" for {args[0]}"),
                    origin)
        return (gone > 0), (f"Done. I've dropped {'that' if gone == 1 else f'those {gone}'}." if gone else
                            "I wasn't waiting on anything like that.")
    if len(args) < 3:
        return False, "When what happens, and what should I do then?"
    rows = P._find_rows(_rows(), args[0])
    if len(rows) != 1 or not rows[0].get("folder"):
        return False, f"I couldn't find one project called {args[0]} to watch."
    p = rows[0]
    ev, cond = parse_event(args[1])
    tw = _timed_words(args[1])
    if tw:
        ev, cond = tw["on"], ""
    if not ev:
        return False, f"I can watch for {p['name']} finishing, needing you, or stopping. Which?"
    then = args[2].lower()
    rest = args[3:]
    if then in ("session", "run", "start", "start session", "new session"):
        if ev not in TIMED:
            return False, (f"I can start a session at a time, like “every night at 2”. When {p['name']} {EVENTS[ev]}, "
                           "I can pass a message on instead.")
        then = "session"
    elif then in ("tell", "send", "pass", "ask", "message"):
        then = "tell"
    elif then in ("notify", "say", "tell me", "remind", "let me know", "me"):
        then = "notify"
    elif then in ("interrupt", "stop", "halt", "esc"):
        then = "interrupt"
    if then not in THEN:
        return False, "I can pass a message on, tell you, or stop a session. Which?"
    target = None
    if then in ("tell", "interrupt", "session"):
        if not rest:
            return False, "Which project should I act on then?"
        t_rows = P._find_rows(_rows(), rest[0])
        if len(t_rows) != 1:
            return False, f"I couldn't find one project called {rest[0]}."
        target = _target(t_rows[0])
        if not target["folder"]:
            return False, f"I don't know where {target['name']} is on this PC."
        msg = " | ".join(rest[1:]).strip()
        if then == "tell" and not msg:
            return False, f"What should I tell {target['name']}?"
        if then == "session" and not msg:
            return False, f"What should the new session in {target['name']} do?"
        import luke_screen
        msg = luke_screen.clean_typed(msg).strip()
        if then in ("tell", "session") and luke_screen.command_like(msg):
            return False, f"I won't pass that to {target['name']} later: {luke_screen.command_like(msg)}."
    else:
        msg = " | ".join(rest).strip() or f"{p['name']} {EVENTS[ev]}."
    if ev in TIMED:
        if tw["on"] == "at" and float(tw["at"] or 0) <= time.time():      # a time already gone is never carried out "now"
            return False, f"{tw['label'] or 'That time'} has already passed, so I didn't set it."
        if then == "notify" and msg == f"{p['name']} {EVENTS[ev]}.":
            msg = ""
        w = {"id": uuid.uuid4().hex[:10], "on": ev, "at": tw["at"], "every": tw["every"], "when_label": tw["label"],
             "name": p["name"], "folder": p["folder"], "then": then, "target": target, "msg": msg[:1500],
             "t": round(time.time()), "origin": origin, "said": _said_now(), "base": {}, "grace_s": GRACE_S, "cond": ""}
    else:
        w = {"id": uuid.uuid4().hex[:10], "name": p["name"], "folder": p["folder"], "on": ev, "cond": cond, "then": then,
             "target": target, "msg": msg[:1500], "t": round(time.time()), "origin": origin,
             "base": _snapshot(p["folder"])}
    with _LOCK:
        d = _load()
        if ev in TIMED and sum(1 for x in d["waiting"] if x.get("on") in TIMED) >= MAX_TIMED:
            return False, f"I already have {MAX_TIMED} timed instructions; drop one first."
        if ev not in TIMED and sum(1 for x in d["waiting"] if x.get("on") not in TIMED) >= MAX_WAITING:
            return False, f"I'm already waiting on {MAX_WAITING} things; drop one first."
        d["waiting"].append(w)
        _save(d)
    _bump()
    start()
    log(f"waiting: {p['name']} {ev}{' if …' if cond else ''} -> {then}")
    _ledger("when", describe(w, done=True), origin, p["folder"], p["name"], {"kind": "trigger", "ref": w["id"]}, w["id"])
    return True, describe(w, done=False)


# ---------------------------------------------------------------- the project an instruction acts on
def _allowed(folder):
    try:
        import luke_files
        return luke_files.root_of(folder) is not None
    except Exception:  # noqa: BLE001
        return False


def _open_in(folder):
    """The sessions open in this folder that Luke can reach."""
    P = _P()
    return [c for c in P._channels() if P.SRV._same_folder(c.get("cwd") or "", folder)]


def _target(row):
    """What is kept of the project named in an instruction: its folder, the conversation there now, and whether Luke
    was allowed in that folder (if that is taken back later, the instruction is not carried out)."""
    folder = row.get("folder") or ""
    sid = row.get("sid") or ""
    if folder and not sid:
        mine = _open_in(folder)
        sid = (mine[0].get("session") or "") if len(mine) == 1 else ""
    return {"name": row["name"], "folder": folder, "id": row.get("id"), "sid": sid, "allowed": bool(folder) and _allowed(folder)}


def _same_conv(a, b):
    a, b = str(a or "").lower(), str(b or "").lower()
    return len(a) >= 8 and len(b) >= 8 and (a.startswith(b) or b.startswith(a))


def _target_row(w):
    """The project an instruction was given for, as a board row. -> (row, "") or (None, why not). Found by its folder;
    a project that has left the board (it lists the last day's) is used as it was kept. Never another folder that only
    has the same name. An instruction from before 1.3.1 may hold no folder: then its name counts, exactly, and only
    when one project has it; the folder found is kept from then on."""
    P = _P()
    tgt = w.get("target") or {}
    name, folder = tgt.get("name") or w.get("name") or "", tgt.get("folder") or ""
    if not folder:
        def plain(t):
            return " ".join(str(t or "").split()).casefold()
        hits = [r for r in _rows() if r.get("folder") and plain(r.get("name")) == plain(name)]
        if len({P._fkey(r["folder"]) for r in hits}) > 1:
            return None, f"I couldn't tell which {name} you meant"
        if not hits:
            return None, f"I couldn't find {name} any more"
        kept = _target(hits[0])
        with _LOCK:
            d = _load()
            for x in d["waiting"]:
                if x.get("id") == w.get("id"):
                    x["target"] = kept
                    _save(d)
        return dict(hits[0], id=hits[0].get("id") or _id_for(kept["folder"])), ""
    once = w.get("on") != "every"                    # a repeating one goes to the newest conversation there each time
    row = next((r for r in _rows() if r.get("folder") and P.SRV._same_folder(r["folder"], folder)), None)
    if row:
        asks = row.get("wait") or row.get("questions") or row.get("state") in ("needs_you", "running")
        if once and tgt.get("sid") and not asks and not _open_in(folder):
            row = dict(row, sid=tgt["sid"])          # nothing is open there: the conversation it was given for is reopened
        return dict(row, id=row.get("id") or _id_for(folder)), ""
    import luke_platform
    if tgt.get("allowed") and not _allowed(folder):
        return None, f"I'm no longer allowed in {name}'s folder"
    if not Path(folder).is_dir() or luke_platform.refuse_session_in(Path(folder)):
        return None, f"I couldn't find {name} any more"
    return {"id": tgt.get("id") or _id_for(folder), "name": name, "folder": folder, "sid": (tgt.get("sid") or "") if once else "",
            "state": "", "wait": ""}, ""


def _id_for(folder):
    return "t" + hashlib.sha256(os.path.normcase(os.path.normpath(folder)).encode("utf-8", "replace")).hexdigest()[:11]


def _its_session(w, p, live):
    """Of several sessions open in the project's folder, the one whose conversation the instruction was given for."""
    sid = (w.get("target") or {}).get("sid") if w.get("on") != "every" else ""
    return next((c for c in live if sid and _same_conv(c.get("session"), sid)), None) if len(live) > 1 else None


def _tell(w, p):
    """Pass a fired instruction's message on. -> what became of it ("Done. ..." when it went straight in)."""
    P = _P()
    c = _its_session(w, p, _open_in(p["folder"]))
    if c is None:
        import luke_phone_chat
        # confirmed: the instruction passed luke_brain's check (or his yes) when it was set up; "!"/"/command" still refused
        line, _offer = luke_phone_chat._act("luke", p, w["msg"], False, f"tell {p['name']} {w['msg']}", False, confirmed=True)
        return line or ""
    import luke_screen
    msg = luke_screen.clean_typed(w["msg"]).strip()
    if luke_screen.command_like(msg):
        return f"I didn't pass that to {p['name']}: {luke_screen.command_like(msg)} at the PC."
    dec = P.route(p, answer=False, live=[c])
    if dec["how"] == "wait":
        if P._deliver_later("luke", p, dec["hid"], msg) is None:
            return f"That message is already waiting for {p['name']}."
        return f"{p['name']} is busy at the moment; I'll pass that along as soon as it finishes."
    if dec["how"] != "send":
        return dec["why"][1] if dec.get("why") else f"I couldn't reach {p['name']}."
    ok, detail = P.SRV.session_send(c["id"], msg)
    if not ok:
        return f"I'm sorry, that didn't reach {p['name']}: {detail}."
    P._after_send("luke", p, c, msg)
    return f"Done. I've passed that to {p['name']}."


def _passed(w, p, line):
    """The two ways a fired tell is reported: passed on, or what stopped it."""
    said = _short(w["msg"], 60)
    if line.startswith("Certainly. I'm opening"):          # nothing was open there: said, for it opens by itself
        return f"so I'm opening {p['name']} and passing “{said}” along."
    if re.match(r"(Done|Certainly)\b", line):
        return f"so I passed “{said}” to {p['name']}. "
    if "as soon as it" in line or "already waiting" in line:
        return f"so I'm passing “{said}” to {p['name']}. {line}"
    return f"but “{said}” wasn't passed on. {line}"


def _interrupt(w, p):
    """Esc in the project's session in Luke's window, found by its folder. -> the line to say."""
    P = _P()
    mine = [c for c in _open_in(p["folder"]) if c.get("hosted")]
    if not mine:
        return f"{p['name']} isn't running in my window, so I can't stop it from here."
    c = _its_session(w, p, mine)
    if c is None:
        c = P._pick_open(p, mine)[0] if len(mine) > 1 else mine[0]
    st, pr = P._hosted_now(c) if c else ("", None)
    if st == "prompt" and (pr or {}).get("kind") in ("trust", "resume"):
        return f"{p['name']} is asking a start-up question, so I didn't stop it (that would close it). It's in your inbox."
    if not c or not _term().keys(c["term"], "\x1b"):
        return f"I'm sorry, I couldn't stop {p['name']}."
    log(f"interrupted {p['name']}")
    return f"Stopped. {p['name']} has been interrupted and is waiting for you."


def _ledger(action, line, who, folder="", name="", undo=None, ref=""):
    """The record (1.3). Never raises."""
    try:
        import luke_timeline
        luke_timeline.record(action, line, who=who if who in luke_timeline.WHO else "pc", folder=folder, name=name,
                             undo=undo, ref=ref)
    except Exception:  # noqa: BLE001
        pass


def _said_now():
    try:
        import luke_timeline
        return luke_timeline.current()[1][:400]
    except Exception:  # noqa: BLE001
        return ""


def _as_trigger(w):
    """What a fired instruction does is the trigger's doing, in the words it was given in (1.3)."""
    try:
        import luke_timeline
        return luke_timeline.acting("trigger", w.get("said") or "")
    except Exception:  # noqa: BLE001
        import contextlib
        return contextlib.nullcontext()


def _timed_words(text):
    """-> {on, at, every, label} when the words are a time and name no event ("at 9 tonight", "every weekday at 2"), else None."""
    try:
        import luke_when
        r = luke_when.parse(text)
    except Exception:  # noqa: BLE001
        return None
    if not r["ok"] or not (r["at"] or r["every"]):
        return None
    if r["rest"] and parse_event(r["rest"])[0]:
        return None
    if r["every"]:
        return {"on": "every", "at": luke_when.next_after(r["every"], time.time()), "every": r["every"], "label": r["label"]}
    return {"on": "at", "at": r["at"], "every": None, "label": r["label"]}


def _when_words(w, now=None):
    """'At 21:00 tonight' / 'At 09:00 tomorrow' / 'On Fri 19 Dec at 17:00' / 'Every weekday at 02:00'."""
    import luke_when
    if w.get("on") == "every" and w.get("every"):
        lab = w["every"].get("label") or luke_when.rule_label(w["every"])
        return lab[0].upper() + lab[1:]
    now = time.time() if now is None else now
    at = float(w.get("at") or now)
    lab = luke_when.label(at, now)
    hm = time.strftime("%H:%M", time.localtime(at))
    if lab.startswith("Today"):
        return f"At {hm} " + ("tonight" if time.localtime(at).tm_hour >= 18 else "today")
    if lab.startswith("Tomorrow"):
        return f"At {hm} tomorrow"
    return "On " + lab[:-6] + f" at {hm}"


def describe(w, done=False):
    if w.get("on") in TIMED:
        if w["then"] == "session":
            what = f"I'll start a new session in {w['target']['name']}: “{_short(w['msg'])}”, " + (
                "with away mode's checks on" if guard_installed() else
                "asking before every change; away mode's checks are not installed, so risky commands are not held")
            return (f"Will do. {_when_words(w)} {what}." if not done else f"{_when_words(w)} {what}.")
        if w["then"] == "tell":
            what = f"I'll pass “{_short(w['msg'])}” to {w['target']['name']}"
        elif w["then"] == "interrupt":
            what = f"I'll stop {w['target']['name']}"
        else:
            what = "I'll remind you" + (f": {_short(w['msg']).rstrip('.')}" if w.get("msg") else f" about {w['name']}")
        return (f"Will do. {_when_words(w)} {what}." if not done else f"{_when_words(w)} {what}.")
    when = f"When {w['name']} {EVENTS[w['on']]}" + (f", if {w['cond']}," if w.get("cond") else "")
    if w["then"] == "tell":
        what = f"I'll pass “{_short(w['msg'])}” to {w['target']['name']}"
    elif w["then"] == "interrupt":
        what = f"I'll stop {w['target']['name']}"
    else:
        what = "I'll tell you"
    return f"Will do. {when} {what}." if not done else f"{when} {what}."


def _short(t, n=80):
    t = " ".join(str(t or "").split())
    return t if len(t) <= n else t[:n - 1].rstrip() + "…"


def context_lines():
    out = []
    ws = waiting()
    if ws:
        out.append("WAITING TO ACT (the user's own instructions; cancel with [[do: unwhen | Project]] or [[do: unwhen | all]]): " +
                   "; ".join(describe(w, done=True) + f" (set {_ago(w['t'])})" for w in ws[:8]))
    recent = [f for f in fired() if time.time() - f.get("t", 0) < 3600][-3:]
    if recent:
        out.append("ACTED ON IN THE LAST HOUR: " + " / ".join(f["line"] for f in recent))
    return out


def _ago(t):
    try:
        import luke_projects
        return luke_projects.ago(max(0, time.time() - t))
    except Exception:  # noqa: BLE001
        return "earlier"


# ---------------------------------------------------------------- watching
def _row(folder):
    P = _P()
    return next((r for r in P._board_raw(POLL_S) if r.get("folder") and P.SRV._same_folder(r["folder"], folder)), None)


def _snapshot(folder):
    """What a project is doing right now: {state, wait, fin, work, prompt, held}. held: not working, but not finished
    either: it waits at a permission or a prompt on its screen, or nothing at all can be read about it."""
    P = _P()
    r = _row(folder) or {}
    work = r.get("state") == "running"
    prompt = bool(r.get("wait")) or r.get("state") == "needs_you"
    asks, seen = bool(r.get("wait")), bool(r.get("state"))
    for c in P._channels():
        if c.get("hosted") and P.SRV._same_folder(c.get("cwd") or "", folder):
            st, _pr = P._hosted_now(c)
            work = work or st == "working"
            prompt = prompt or st == "prompt"
            asks, seen = asks or st == "prompt", seen or st == "input"
    return {"state": r.get("state") or "", "wait": r.get("wait") or "", "fin": (r.get("finished") or {}).get("id") or "",
            "work": bool(work), "prompt": bool(prompt), "stopped": r.get("state") == "stalled" or bool(r.get("stopped_by")),
            "sid": r.get("sid") or "", "held": asks or not seen}


def happened(on, base, prev, cur):
    """Did the event happen between prev and cur (base = when the instruction was given)?"""
    if on == "finished":
        new_fin = bool(cur["fin"]) and cur["fin"] != base.get("fin") and cur["fin"] != prev.get("fin")
        return new_fin or (prev.get("work") and not cur["work"] and not cur["stopped"])
    if on == "needs_you":
        return cur["prompt"] and not prev.get("prompt")
    if on == "stopped":
        return cur["stopped"] and not prev.get("stopped")
    return False


def _report(folder, sid):
    P = _P()
    try:
        d = P.SRV.session_detail(str(sid)[:8]) if sid else {}
        return str(d.get("reply") or "")
    except Exception as e:  # noqa: BLE001
        log(f"report: {type(e).__name__}")
        return ""


CHECK_PROMPT = ("You check one condition against the latest report of a Claude Code session. Reply with exactly one "
                "word: YES if the report shows the condition holds, NO if it shows it does not, UNKNOWN if the report "
                "does not say.")


def check(cond, report):
    """-> 'yes' | 'no' | 'unknown' (Claude Haiku; 'unknown' when it cannot be asked). A session's report goes to Claude only
    while Claude is who answers for Luke: never for a model on this PC, another service, or nobody chosen (1.3.1)."""
    if not report.strip() or not _claude_answers():
        return "unknown"
    clipped = report if len(report) <= 6000 else report[:1500] + "\n[...]\n" + report[-4000:]
    try:
        import luke_claude
        out = ""
        msgs = [{"role": "system", "content": CHECK_PROMPT},
                {"role": "user", "content": f"Condition: {cond}\n\nReport:\n{clipped}"}]
        try:                                       # what left this PC (1.3): counts only
            import luke_egress
            luke_egress.record("condition", luke_egress.claude_provider(), model="haiku", origin="system",
                               chars=luke_egress.chars_of(msgs))
        except Exception:  # noqa: BLE001
            pass
        for k, v in luke_claude.reply(msgs, "haiku", 8, {}, "low"):
            if k == "text":
                out += v
            elif k in ("done", "error"):
                break
        w = out.strip().split()[:1]
        return {"yes": "yes", "no": "no"}.get(w[0].lower().strip(".") if w else "", "unknown")
    except Exception as e:  # noqa: BLE001
        log(f"check: {type(e).__name__}")
        return "unknown"


def _do(w):
    """Carry out a fired instruction. -> the line to tell the user."""
    ev = PAST[w["on"]]
    if w["then"] == "notify":
        return f"{w['name']} {ev}. {w['msg']}" if w["msg"] and w["msg"] != f"{w['name']} {EVENTS[w['on']]}." else f"{w['name']} {ev}."
    p, why = _target_row(w)
    if not p:
        return f"{w['name']} {ev}, but {why}, so I did nothing."
    if w["then"] == "interrupt":
        return f"{w['name']} {ev}. " + _interrupt(w, p)
    return f"{w['name']} {ev}, " + _passed(w, p, _tell(w, p))


PAST = {"finished": "has finished", "needs_you": "needs you", "stopped": "has stopped"}


def _claim(w, keep_at):
    """Take a due instruction for this tick, saved at once: a repeating one moves on to keep_at, any other is taken
    out. -> False when it is no longer waiting (already claimed, or the user has just dropped it)."""
    with _LOCK:
        d = _load()
        x = next((x for x in d["waiting"] if x.get("id") == w.get("id")), None)
        if not x or float(x.get("at") or 0) != float(w.get("at") or 0):
            return False
        if keep_at:
            x["at"] = keep_at
        else:
            d["waiting"] = [y for y in d["waiting"] if y.get("id") != w["id"]]
        _save(d)
    return True


def _quiet(now=None):
    """May a fired line be said aloud now (quiet hours, a calendar event)? Never raises; read outside the lock."""
    try:
        import luke_quiet
        return luke_quiet.check(now, "trigger")
    except Exception:  # noqa: BLE001
        return {"speak": True, "why": ""}


def _fire(w, line, keep_at=None, missed=False):
    """Record what an instruction did. keep_at: a repeating one stays, moved on to this time. missed: it was not
    carried out because Luke was off at its time (the page says such a line once, even when it opens later)."""
    chk = _quiet()
    with _LOCK:
        d = _load()
        if keep_at:
            for x in d["waiting"]:
                if x["id"] == w["id"]:
                    x["at"] = keep_at
        else:
            d["waiting"] = [x for x in d["waiting"] if x["id"] != w["id"]]
        d["seq"] = int(d.get("seq") or 0) + 1
        f = {"seq": d["seq"], "t": round(time.time()), "line": line.strip(), "id": w["id"],
             "speak": bool(chk.get("speak", True)), "why_quiet": chk.get("why") or ""}
        if missed:
            f["missed"] = True
        d["fired"] = (d["fired"] + [f])[-FIRED_KEEP:]
        _save(d)
    _STATE["prev"].pop(w["id"], None)
    log(f"fired: {w['name']} {w['on']} -> {w['then']}")
    try:
        _P().add_feed({"kind": "luke", "text": line.strip()})
    except Exception:  # noqa: BLE001
        pass
    _ledger("trigger", _short(line, 140), "trigger", w["folder"], w["name"], None, w["id"])


def _bump():
    with _LOCK:
        d = _load()
        d["seq"] = int(d.get("seq") or 0) + 1
        _save(d)


def _do_timed(w):
    """Carry out a timed instruction. -> the line to tell the user."""
    hm = time.strftime("%H:%M")
    if w["then"] == "notify":
        return f"It's {hm}. " + (w["msg"] or f"You asked me to remind you about {w['name']}.")
    p, why = _target_row(w)
    if not p:
        return f"It's {hm}, but {why}, so I did nothing."
    if w["then"] == "interrupt":
        return f"It's {hm}. " + _interrupt(w, p)
    return f"It's {hm}, " + _passed(w, p, _tell(w, p))


def _missed_line(w):
    hm = time.strftime("%H:%M", time.localtime(float(w.get("at") or 0)))
    if w["then"] == "session":
        return f"I was off at {hm}, so {(w.get('target') or {}).get('name') or w['name']}'s run didn't happen."
    if w["then"] == "tell":
        what = f"pass “{_short(w['msg'], 60)}” to {w['target']['name']}"
    elif w["then"] == "interrupt":
        what = f"stop {w['target']['name']}"
    else:
        what = "remind you" + (f": {_short(w['msg'], 60).rstrip('.')}" if w.get("msg") else f" about {w['name']}")
    return f"I was off at {hm}, so I didn't {what}."


def _timed_tick(now):
    out = []
    import luke_when
    for w in waiting():
        if w.get("on") not in TIMED or not w.get("at") or float(w["at"]) > now:
            continue
        nxt = luke_when.next_after(w["every"], now) if w.get("on") == "every" and w.get("every") else None
        missed = now - float(w["at"]) > float(w.get("grace_s") or GRACE_S)
        if not _claim(w, nxt):             # moved on / taken out BEFORE acting: a crash mid-action never repeats it
            continue
        if missed:
            line = _missed_line(w)
            if w["then"] == "session":
                _new_run(w, now, state="missed", line=line)
        else:
            try:
                with _as_trigger(w):
                    line = _start_run(w, now) if w["then"] in ("session", "tell") else _do_timed(w)
            except Exception as e:  # noqa: BLE001
                log(f"timed {w['name']}: {type(e).__name__}: {e}")
                line = f"It was time to act for {w['name']}, but I couldn't carry out what you asked."
        _fire(w, line, keep_at=nxt, missed=missed)
        out.append(line)
    return out


# ---------------------------------------------------------------- scheduled runs (1.3 item 15)
# A timed "session" instruction starts a new conversation in the project at its time (in Luke's own window, with the
# project's preset, the instruction typed as its first message). A timed "tell" to a project that is not working counts
# as a run too. Away mode is turned on for the run (risky commands then ask: luke_guard), and put back when the last run
# that needed it ends, if Luke turned it on. The watcher follows each run until it finishes, stops, waits for a yes,
# or shows no progress for six hours; then its result goes to Today, the record, the phone's feed and push.
def _hm(t):
    return time.strftime("%H:%M", time.localtime(float(t or time.time())))


def _term():
    import luke_term
    return luke_term


def _hosted_ok():
    """Sessions can open in Luke's own window (the server's CONFIG, else whether the host could start)."""
    try:
        return bool(_P().SRV.CONFIG.get("sessionsHosted"))
    except Exception:  # noqa: BLE001
        try:
            return bool(_term().host_available())
        except Exception:  # noqa: BLE001
            return False


def _working_here(folder):
    """A session in Luke's window in this folder is working right now."""
    try:
        return any(r.get("state") == "working" and r.get("alive", True) for r in _term().find_in(folder))
    except Exception:  # noqa: BLE001
        return False


def _new_run(w, now, state="running", line="", term=""):
    tgt = w.get("target") or {}
    r = {"id": "r" + uuid.uuid4().hex[:8], "trigger_id": w.get("id") or "", "name": tgt.get("name") or w.get("name") or "",
         "folder": tgt.get("folder") or w.get("folder") or "", "started": round(now, 1), "ended": None if state in ACTIVE else round(now, 1),
         "state": state, "term": term, "away_set": False, "line": line, "summary": "", "commits": 0,
         "then": w.get("then") or "", "at_hm": _hm(w.get("at") or now), "seen_work": False, "last_move": round(now, 1),
         "needs_said": False, "sid": ""}
    _put_run(r)
    if state not in ACTIVE:
        _run_over_extras(r)
    return r


def _put_run(r):
    with _LOCK:
        d = _load()
        rs = [x for x in d.get("runs") or [] if isinstance(x, dict) and x.get("id") != r["id"]]
        rs.append(r)
        d["runs"] = rs[-RUNS_KEEP:]
        d["seq"] = int(d.get("seq") or 0) + 1
        _save(d)


def _get_run(rid):
    return next((r for r in runs() if r.get("id") == rid), None)


def active_runs():
    """Runs still being followed: working, or waiting for the user's yes."""
    return [r for r in runs() if r.get("state") in ACTIVE]


def _away_on(r):
    try:
        import luke_remote
        if not luke_remote.away_state().get("on"):
            luke_remote.set_away(on=True, who="schedule")
            r["away_set"] = True
    except Exception as e:  # noqa: BLE001
        log(f"away for {r.get('name')}: {type(e).__name__}")


def _away_restore(r):
    """Put away mode back when Luke turned it on for this run and no other run is still going (else hand it on). When
    the user has said "away mode on" himself since, it is his, and stays on."""
    if not r.get("away_set"):
        return
    r["away_set"] = False
    others = [x for x in active_runs() if x["id"] != r["id"]]
    if others:
        others[0]["away_set"] = True
        _put_run(others[0])
        return
    try:
        import luke_remote
        st = luke_remote.away_state()
        if st.get("on") and st.get("by") == "schedule":
            luke_remote.set_away(on=False, who="schedule")
    except Exception as e:  # noqa: BLE001
        log(f"away back for {r.get('name')}: {type(e).__name__}")


GUARD_SETTINGS = None          # tests point this at a settings file of their own
GUARD_FIXABLE = ("missing", "gone", "elsewhere", "part")


def guard_state(path=None):
    """Would Claude Code really run this Luke's away guard (luke_guard.py) before a command? "" = yes, else why not:
    missing (no such hook) | gone (its file or its Python is not there) | elsewhere (it runs another copy of Luke, which
    has an away switch of its own) | part (not for every shell) | off (hooks are switched off in Claude Code) |
    unreadable (the settings are not plain JSON). Without the guard, away mode holds nothing. Its installer can put the
    ones in GUARD_FIXABLE right; the others are his to change."""
    p = Path(path or GUARD_SETTINGS or Path.home() / ".claude" / "settings.json")
    try:
        d = json.loads(p.read_text(encoding="utf-8-sig").strip() or "{}")      # -sig: Windows PowerShell puts a marker in front
        if not isinstance(d, dict):
            return "unreadable"
    except FileNotFoundError:
        return "missing"
    except (OSError, ValueError):
        return "unreadable"
    if d.get("disableAllHooks") is True:
        return "off"
    hooks = d.get("hooks")
    groups = hooks.get("PreToolUse") if isinstance(hooks, dict) else None
    worst = "missing"
    for g in groups if isinstance(groups, list) else []:
        for h in (g.get("hooks") if isinstance(g, dict) and isinstance(g.get("hooks"), list) else []):
            if not isinstance(h, dict) or "luke_guard.py" not in json.dumps(h):
                continue
            st = _guard_hook(h, g.get("matcher"))
            if not st:
                return ""
            worst = st
    return worst


def _guard_hook(h, matcher):
    """One hook that names luke_guard.py. -> "" when it is this copy's and would run."""
    words = ["".join(m) for m in re.findall(r'"([^"]*)"|\'([^\']*)\'|(\S+)', str(h.get("command") or ""))]
    if h.get("args"):
        words = [str(h.get("command") or "")] + [str(a) for a in h["args"]]
    file = next((x for x in words[1:] if x.replace("\\", "/").endswith("luke_guard.py")), "")
    try:
        if not file or not Path(file).is_absolute() or not Path(file).is_file():
            return "gone"
        if os.path.normcase(os.path.realpath(file)) != os.path.normcase(os.path.realpath(HERE / "luke_guard.py")):
            return "elsewhere"
        prog = words[0]
        if not (Path(prog).is_file() if Path(prog).is_absolute() else shutil.which(prog)):
            return "gone"
    except (OSError, ValueError):
        return "gone"
    m = str(matcher or "").strip()
    try:
        fits = m in ("", "*") or all(re.fullmatch(m, tool) for tool in (("Bash", "PowerShell") if os.name == "nt" else ("Bash",)))
    except re.error:
        fits = False
    return "" if fits else "part"


def guard_installed():
    return guard_state() == ""


def _start_run(w, now):
    """Fire a timed session / tell instruction as a run. -> the line to tell the user."""
    hm = _hm(w.get("at") or now)
    tgt = w.get("target") or {}
    p, why = _target_row(w)
    if not p:
        if w["then"] == "tell":
            return f"It's {hm}, but {why}, so I did nothing."
        line = f"I couldn't start {tgt.get('name') or w.get('name')} at {hm}: {why}."
        _new_run(w, now, state="failed", line=line)
        return line
    folder, name = p["folder"], p["name"]
    w = dict(w, target=dict(tgt, name=name, folder=folder))
    busy = _working_here(folder)
    if w["then"] == "tell" and busy:
        return _do_timed(w)                              # queued as any tell to a busy session: not a run of its own
    if w["then"] == "session" and busy:
        line = f"{name} was already working at {hm}, so I didn't start another session."
        _new_run(w, now, state="missed", line=line)
        return line
    if w["then"] == "session" and not _hosted_ok():
        line = f"I couldn't start {name} at {hm}: my session window isn't available."
        _new_run(w, now, state="failed", line=line)
        return line
    r = _new_run(w, now)                                 # recorded before anything is done
    _away_on(r)
    _put_run(r)
    if w["then"] == "session":
        T = _term()
        pre = {}
        try:
            import luke_presets
            pre = dict(luke_presets.get(folder) or {})
        except Exception:  # noqa: BLE001
            pre = {}
        pre["prompt"] = w["msg"]
        pre["mode"] = "default"          # nobody is at the PC: never auto or accept-edits, whatever the project's preset says
        try:
            res = T.open_session(folder, fresh=True, preset=pre) or {}
        except Exception as e:  # noqa: BLE001
            res = {"ok": False, "message": type(e).__name__}
        if not res.get("ok") or not res.get("id"):
            line = f"I couldn't start {name} at {hm}: {res.get('message') or 'my session window did not answer'}."
            _end_run(r, "failed", now, line=line)
            return line
        r["term"] = res["id"]
        _put_run(r)
        log(f"run {r['id']}: started {name} in Luke's window ({res['id']})")
        return f"It's {hm}. I've started a new session in {name}: “{_short(w['msg'], 60)}”."
    line = _do_timed(w)
    try:
        mine = sorted(_term().find_in(folder), key=lambda x: -(x.get("started") or 0))
        if mine:
            pin = next((x for x in mine if _same_conv(x.get("conv"), tgt.get("sid"))), None) if w.get("on") != "every" else None
            r["term"] = (pin or mine[0])["id"]
            _put_run(r)
    except Exception:  # noqa: BLE001
        pass
    return line


def _run_now(r, now):
    """-> 'working' | 'prompt' | 'input' | 'ended' | 'lost' | 'stopped' | 'waiting' (not known yet). lost: the session
    window went away with the session in it (its host ended, the PC restarted), so how it went is not known."""
    if r.get("term"):
        row = None
        try:
            row = _term().row(r["term"])
        except Exception:  # noqa: BLE001
            row = None
        if row and row.get("conv"):
            r["sid"] = row["conv"]
        if not row:
            return "waiting" if now - max(float(r["started"]), _STARTED) < RUN_GRACE_S else "lost"
        if not row.get("alive", True):
            return "lost" if row.get("lost") else "ended"
        st = row.get("state") or ""
        return st if st in ("working", "prompt", "input") else "waiting"
    b = _row(r["folder"]) or {}
    if b.get("sid"):
        r["sid"] = b["sid"]
    if b.get("state") == "stalled" or b.get("stopped_by"):
        return "stopped"
    if b.get("state") == "running":
        return "working"
    if b.get("wait") or b.get("state") == "needs_you":
        return "prompt"
    if b.get("state"):
        return "input"
    return "waiting"


def _runs_tick(now):
    """Follow each scheduled run: working / waiting for a yes / finished / stopped. -> lines of runs that ended."""
    out = []
    for rid in [x["id"] for x in active_runs()]:
        r = _get_run(rid)                                # read afresh: ending one run may hand away mode to another
        if not r or r.get("state") not in ACTIVE:
            continue
        try:
            st = _run_now(r, now)
        except Exception as e:  # noqa: BLE001
            log(f"run {r.get('id')}: {type(e).__name__}")
            continue
        if st == "lost":
            how = "while it waited for your yes" if r.get("state") == "needs_you" else \
                "while it was working" if r.get("seen_work") else "before it got going"
            out.append(_end_run(r, "stopped", now, why=f"my session window closed {how}"))
            continue
        if st != r.get("last_state") or st == "working":
            r["last_state"] = st
            r["last_move"] = round(now, 1)
        if st == "working":
            r["seen_work"] = True
            r["state"] = "running"
        elif st == "prompt":
            r["state"] = "needs_you"
            if not r.get("needs_said"):
                r["needs_said"] = True
                try:
                    _P().add_feed({"kind": "event", "event": "schedule", "run_id": r["id"], "name": r["name"],
                                   "text": f"{r['name']}'s scheduled run is waiting for your yes."})
                except Exception:  # noqa: BLE001
                    pass
        elif st == "stopped":
            out.append(_end_run(r, "stopped", now, why="Claude Code stopped it"))
            continue
        elif st == "ended" or (st == "input" and r.get("seen_work")):
            out.append(_end_run(r, "finished", now))
            continue
        elif st == "input" and r.get("then") == "tell" and now - float(r["started"]) > 120:
            out.append(_end_run(r, "finished", now))
            continue
        elif st in ("input", "waiting") and not r.get("seen_work") and now - float(r["started"]) > RUN_IDLE_S:
            out.append(_end_run(r, "stopped", now, why="it never started working"))
            continue
        if now - float(r.get("last_move") or r["started"]) > RUN_STALL_S:
            out.append(_end_run(r, "stopped", now, why="it showed no progress for six hours"))
            continue
        if r["state"] == "needs_you" and st == "working":
            r["state"] = "running"
        _put_run(r)
    return out


SUMMARY_PROMPT = ("You summarise the latest report of a Claude Code session that ran on a schedule while its owner was "
                  "away. Reply with one or two plain sentences: what was done and how it ended (for example whether tests "
                  "passed). No lists, no markdown.")


def _claude_answers():
    """Did he choose Claude to answer (his account or an Anthropic key)?"""
    try:
        import luke_prefs
        return luke_prefs.get("provider") in ("claude_code", "anthropic_api")
    except Exception:  # noqa: BLE001
        return False


def _claude_ok():
    if not _claude_answers():
        return False
    try:
        return bool(_P().SRV.board_may_use_claude())
    except Exception:  # noqa: BLE001
        return False


def _head_tail(text, n=400):
    lines = [ln.strip() for ln in str(text or "").splitlines() if ln.strip()]
    if not lines:
        return ""
    s = lines[0] if len(lines) == 1 else lines[0] + " … " + lines[-1]
    return s if len(s) <= n else s[:150].rstrip() + " … " + s[-(n - 155):].lstrip()


def _first_sentence(s):
    m = re.match(r"(.+?[.!?])(\s|$)", str(s or "").strip())
    out = (m.group(1) if m else str(s or "").strip()).rstrip(".!? ")
    return _short(out, 140)


def _summarise(r):
    report = _report(r["folder"], r.get("sid")) if r.get("sid") else ""
    summary = _head_tail(report)
    if report.strip() and _claude_ok():
        try:
            import luke_projects
            clipped = report if len(report) <= 6000 else report[:1500] + "\n[...]\n" + report[-4000:]
            text, err = luke_projects.ask_claude(SUMMARY_PROMPT, clipped, purpose="schedule_summary")
            if text and not err:
                summary = _short(" ".join(str(text).split()), 400)
        except Exception as e:  # noqa: BLE001
            log(f"run summary: {type(e).__name__}")
    return summary


def _commits(folder, since):
    try:
        import luke_timeline
        res = luke_timeline.commits(folder, since)
        rows = res[1] if isinstance(res, tuple) else res
        return len(rows or [])
    except Exception:  # noqa: BLE001
        return 0


def _end_run(r, state, now, line="", why=""):
    """A run is over: its summary, commits, line; away mode put back; Today, the record, the feed and push told."""
    r["state"], r["ended"] = state, round(now, 1)
    if state in ("finished", "stopped"):
        r["summary"] = _summarise(r)
        r["commits"] = _commits(r["folder"], float(r["started"]) - 60)
        n = r["commits"]
        bits = [("no commits" if n == 0 else f"{n} commit{'s' if n != 1 else ''}")]
        first = _first_sentence(r["summary"])
        if first:
            bits.append(first[0].lower() + first[1:] if first[:2] != first[:2].upper() else first)
        if state == "finished":
            line = f"{r['name']}'s {r['at_hm']} run finished: " + "; ".join(bits) + "."
        else:
            line = f"{r['name']}'s {r['at_hm']} run stopped: {why or 'it stopped'}; " + "; ".join(bits) + "."
    r["line"] = line or r.get("line") or f"{r['name']}'s {r['at_hm']} run {state}."
    _away_restore(r)
    _put_run(r)
    _run_over_extras(r)
    log(f"run {r['id']}: {state}")
    return r["line"]


def _run_over_extras(r):
    """The record, Today, the phone's feed and push. Never raises."""
    try:
        import luke_timeline
        luke_timeline.record("schedule", _short(r["line"], 140), who="schedule", folder=r.get("folder") or "",
                             name=r.get("name") or "", result="failed" if r["state"] in ("failed", "stopped") else "ok", ref=r["id"])
    except Exception:  # noqa: BLE001
        pass
    try:
        import luke_today
        luke_today.bump()
    except Exception:  # noqa: BLE001
        pass
    try:
        P = _P()
        f = P.add_feed({"kind": "event", "event": "result", "run_id": r["id"], "name": r.get("name") or "", "text": r["line"]})
        if f:
            import luke_phone_push
            luke_phone_push._queue_push("result", dict(f, run_id=r["id"], name=r.get("name") or "", body=r["line"]))
    except Exception as e:  # noqa: BLE001
        log(f"run result feed: {type(e).__name__}")


def catch_up(now=None):
    """At start: timed instructions whose time passed while Luke was off (told, not carried out late)."""
    return _timed_tick(time.time() if now is None else now)


def tick(now=None):
    """One look. Returns the lines fired (for tests)."""
    now = now or time.time()
    out = _timed_tick(now)
    for w in waiting():
        if w.get("on") in TIMED:
            continue
        if now - w["t"] > KEEP_S:
            line = f"I've stopped waiting for {w['name']} ({describe(w, done=True)}): it's been 12 hours."
            _fire(w, line)
            out.append(line)
            continue
        try:
            cur = _snapshot(w["folder"])
        except Exception as e:  # noqa: BLE001
            log(f"snapshot {w['name']}: {type(e).__name__}")
            continue
        prev = _STATE["prev"].get(w["id"]) or w["base"]
        _STATE["prev"][w["id"]] = cur
        if not happened(w["on"], w["base"], prev, cur):
            continue
        new_fin = cur["fin"] and cur["fin"] not in (w["base"].get("fin"), prev.get("fin"))
        if w["on"] == "finished" and cur["held"] and not new_fin:
            _STATE["prev"][w["id"]] = dict(cur, work=True)      # it waits for a yes, or cannot be seen: still at work
            continue
        verdict = check(w["cond"], _report(w["folder"], cur.get("sid"))) if w.get("cond") else "yes"
        if not _claim(w, None):                                 # dropped by the user while the condition was judged
            _STATE["prev"].pop(w["id"], None)
            continue
        if w.get("cond"):
            if verdict == "no":
                line = f"{w['name']} {PAST[w['on']]}, and it doesn't look like {w['cond']}, so I did nothing."
                _fire(w, line)
                out.append(line)
                continue
            if verdict == "unknown":
                line = f"{w['name']} {PAST[w['on']]}, but I couldn't tell whether {w['cond']}, so I did nothing. Have a look."
                _fire(w, line)
                out.append(line)
                continue
        try:
            with _as_trigger(w):
                line = _do(w)
        except Exception as e:  # noqa: BLE001
            log(f"do {w['name']}: {type(e).__name__}: {e}")
            line = f"{w['name']} {PAST[w['on']]}, but I couldn't carry out what you asked."
        _fire(w, line)
        out.append(line)
    return out


def _tasks():
    try:
        import luke_tasks
        return luke_tasks
    except Exception:  # noqa: BLE001
        return None


def _today():
    try:
        import luke_today
        return luke_today
    except Exception:  # noqa: BLE001
        return None


def _workbench():
    try:
        import luke_workbench
        return luke_workbench
    except Exception:  # noqa: BLE001
        return None


def _busy():
    """Anything for the watcher to look after: an instruction, or a reminder still to come due."""
    if waiting() or active_runs():
        return True
    T = _tasks()
    if T and T.pending():
        return True
    D = _today()
    if D and D.pending():
        return True
    W = _workbench()
    return bool(W and W.active())


def _tick_all(now=None):
    """The watcher's one look: reminders first (luke_tasks), then timed and event instructions."""
    now = now or time.time()
    T = _tasks()
    if T:
        try:
            T.tick(now)
        except Exception as e:  # noqa: BLE001
            log(f"tasks tick: {type(e).__name__}: {e}")
    out = tick(now)
    D = _today()
    if D:
        try:
            D.brief_tick(now)
        except Exception as e:  # noqa: BLE001
            log(f"brief tick: {type(e).__name__}: {e}")
    W = _workbench()
    if W and W.active():
        try:
            W.tick(now)
        except Exception as e:  # noqa: BLE001
            log(f"workbench tick: {type(e).__name__}: {e}")
    if active_runs():
        try:
            out += _runs_tick(now)
        except Exception as e:  # noqa: BLE001
            log(f"runs tick: {type(e).__name__}: {e}")
    return out


def _loop():
    while True:
        time.sleep(POLL_S)
        try:
            if not _busy():
                with _LOCK:
                    if not _busy():
                        _STATE["thread"] = None
                        return
            _tick_all()
        except Exception as e:  # noqa: BLE001
            log(f"loop: {type(e).__name__}: {e}")


def start():
    """Start the watcher if something is waiting (called at server start and whenever something is added)."""
    with _LOCK:
        if _STATE["thread"] is not None or not _busy():
            return
        th = threading.Thread(target=_loop, name="luke-triggers", daemon=True)
        _STATE["thread"] = th
        th.start()


def page_get(path, q):
    """GET /brain/triggers?since=N -> {waiting, fired, seq}."""
    try:
        since = int((q.get("since") or ["0"])[0])
    except (TypeError, ValueError):
        since = 0
    now = time.time()
    with _LOCK:
        said = int(_load().get("missed_said") or 0)
    try:
        import luke_when
        lab = luke_when.label
    except Exception:  # noqa: BLE001
        def lab(t, n):
            return _hm(t)
    return {"seq": seq(), "waiting": [{"id": w["id"], "line": describe(w, done=True)} for w in waiting()],
            "timed": [{"id": w["id"], "line": describe(w, done=True), "then": w.get("then") or "", "name": w.get("name") or "",
                       "next": float(w.get("at") or 0), "next_label": lab(float(w["at"]), now) if w.get("at") else "",
                       "every": bool(w.get("every"))} for w in timed()],
            "runs": [public_run(r) for r in runs(now - 86400)][::-1],
            "fired": fired(since),
            "unsaid": [f for f in fired() if f.get("missed") and f.get("seq", 0) > said]}


def public_run(r):
    """A run as the page and the phone get it (no internal bookkeeping)."""
    keys = ("id", "trigger_id", "name", "started", "ended", "state", "term", "away_set", "line", "summary", "commits")
    out = {k: r.get(k) for k in keys}
    out["folder"] = r.get("folder") or ""
    out["alive"] = False
    if r.get("term"):
        try:
            row = _term().row(r["term"])
            out["alive"] = bool(row and row.get("alive", True))
        except Exception:  # noqa: BLE001
            pass
    return out


def phone_get():
    """GET /phone/schedule: the timed instructions and the last day's scheduled runs. No folder or path leaves the PC."""
    d = page_get("/phone/schedule", {})
    out_runs = []
    for r in d["runs"]:
        out_runs.append({k: r.get(k) for k in ("id", "name", "started", "ended", "state", "line", "summary", "commits", "alive")}
                        | {"session_id": ("host:" + r["term"]) if r.get("alive") and r.get("term") else ""})
    return {"seq": d["seq"], "timed": d["timed"], "runs": out_runs}


def ack_missed(upto):
    """The page said the missed lines up to this seq."""
    with _LOCK:
        d = _load()
        try:
            upto = int(upto)
        except (TypeError, ValueError):
            return False
        if upto > int(d.get("missed_said") or 0):
            d["missed_said"] = min(upto, int(d.get("seq") or 0))
            _save(d)
    return True
