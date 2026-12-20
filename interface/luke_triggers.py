"""Chained instructions (2026-12-18): "when Kestrel Forge finishes, tell Heron Yard to pull its changes".

The brain writes `[[do: when | Project | event | verb | args…]]`:
    event  finished | needs you | stopped, optionally followed by "if <condition>" ("finished if the tests failed")
    verb   tell <project> <message> | notify <words to say> | interrupt <project>
and `[[do: unwhen | Project]]` (or `all`) to cancel. Each instruction runs once. A watcher (one thread, a look every
POLL_S seconds, only while something is waiting) reads the board and the sessions in Luke's window and fires on the
change: a session that was working and no longer is (or a new `finished` id from the hooks), a new question or
permission wait, a stall or a usage-limit stop. A condition is judged by Claude Haiku against the session's latest
report; when it does not hold, nothing is done and the user is told so. What fired is said on the page (and goes to
the phone's feed), and is in what Claude is shown, so "did you tell Heron Yard?" has an answer.

State: `interface\\luke_triggers.json` (git-ignored), so an instruction survives a restart of Luke. Instructions
older than KEEP_S are dropped unfired, and the user is told.
"""
import json
import os
import re
import threading
import time
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
STORE = HERE / "luke_triggers.json"
POLL_S = 3.0
KEEP_S = 12 * 3600
MAX_WAITING = 12
FIRED_KEEP = 40
_LOCK = threading.RLock()
_STATE = {"thread": None, "prev": {}}
EVENTS = {"finished": "finishes", "needs_you": "needs you", "stopped": "stops"}
THEN = ("tell", "notify", "interrupt")


def _P():
    import luke_phone
    return luke_phone


def log(msg):
    try:
        _P().log("triggers: " + msg)
    except Exception:  # noqa: BLE001
        pass


# ---------------------------------------------------------------- state
# Memory only until the server calls enable() (tests and tools never write the user's file).
_MEM = {"on": False, "d": None}


def enable(path=None):
    global STORE
    if path:
        STORE = Path(path)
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
    tmp = STORE.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, STORE)
    try:
        import luke_persist
        luke_persist.restrict(STORE)
    except Exception:  # noqa: BLE001
        pass


def seq():
    """Moves whenever what is waiting or what fired changes; kept in the file so it never goes back after a restart."""
    with _LOCK:
        return int(_load().get("seq") or 0)


def stats_part():
    with _LOCK:
        d = _load()
    return {"seq": int(d.get("seq") or 0), "waiting": len(d["waiting"])}


def waiting():
    with _LOCK:
        return list(_load()["waiting"])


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
            keep = [w for w in d["waiting"] if not (who in ("all", "everything") or P._squash(w["name"]) == P._squash(who)
                                                   or P._loose(who, w["name"]))]
            gone = len(d["waiting"]) - len(keep)
            d["waiting"] = keep
            _save(d)
        _bump()
        return (gone > 0), (f"Done. I've dropped {'that' if gone == 1 else f'those {gone}'}." if gone else
                            "I wasn't waiting on anything like that.")
    if len(args) < 3:
        return False, "When what happens, and what should I do then?"
    rows = P._find_rows(P._board_raw(), args[0])
    if len(rows) != 1 or not rows[0].get("folder"):
        return False, f"I couldn't find one project called {args[0]} to watch."
    p = rows[0]
    ev, cond = parse_event(args[1])
    if not ev:
        return False, f"I can watch for {p['name']} finishing, needing you, or stopping. Which?"
    then = args[2].lower()
    rest = args[3:]
    if then in ("tell", "send", "pass", "ask", "message"):
        then = "tell"
    elif then in ("notify", "say", "tell me", "remind", "let me know", "me"):
        then = "notify"
    elif then in ("interrupt", "stop", "halt", "esc"):
        then = "interrupt"
    if then not in THEN:
        return False, "I can pass a message on, tell you, or stop a session. Which?"
    target = None
    if then in ("tell", "interrupt"):
        if not rest:
            return False, "Which project should I act on then?"
        t_rows = P._find_rows(P._board_raw(), rest[0])
        if len(t_rows) != 1:
            return False, f"I couldn't find one project called {rest[0]}."
        target = {"name": t_rows[0]["name"], "folder": t_rows[0].get("folder") or "", "id": t_rows[0].get("id")}
        msg = " | ".join(rest[1:]).strip()
        if then == "tell" and not msg:
            return False, f"What should I tell {target['name']}?"
        import luke_screen
        msg = luke_screen.clean_typed(msg).strip()
        if then == "tell" and luke_screen.command_like(msg):
            return False, f"I won't pass that to {target['name']} later: {luke_screen.command_like(msg)}."
    else:
        msg = " | ".join(rest).strip() or f"{p['name']} {EVENTS[ev]}."
    w = {"id": uuid.uuid4().hex[:10], "name": p["name"], "folder": p["folder"], "on": ev, "cond": cond, "then": then,
         "target": target, "msg": msg[:1500], "t": round(time.time()), "origin": origin,
         "base": _snapshot(p["folder"])}
    with _LOCK:
        d = _load()
        if len(d["waiting"]) >= MAX_WAITING:
            return False, f"I'm already waiting on {MAX_WAITING} things; drop one first."
        d["waiting"].append(w)
        _save(d)
    _bump()
    start()
    log(f"waiting: {p['name']} {ev}{' if …' if cond else ''} -> {then}")
    return True, describe(w, done=False)


def describe(w, done=False):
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
    """What a project is doing right now: {state, wait, fin, work, prompt}."""
    P = _P()
    r = _row(folder) or {}
    work = r.get("state") == "running"
    prompt = bool(r.get("wait")) or r.get("state") == "needs_you"
    for c in P._channels():
        if c.get("hosted") and P.SRV._same_folder(c.get("cwd") or "", folder):
            st, _pr = P._hosted_now(c)
            work = work or st == "working"
            prompt = prompt or st == "prompt"
    return {"state": r.get("state") or "", "wait": r.get("wait") or "", "fin": (r.get("finished") or {}).get("id") or "",
            "work": bool(work), "prompt": bool(prompt), "stopped": r.get("state") == "stalled" or bool(r.get("stopped_by")),
            "sid": r.get("sid") or ""}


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
    """-> 'yes' | 'no' | 'unknown' (Claude Haiku; 'unknown' when it cannot be asked)."""
    if not report.strip():
        return "unknown"
    clipped = report if len(report) <= 6000 else report[:1500] + "\n[...]\n" + report[-4000:]
    try:
        import luke_claude
        out = ""
        msgs = [{"role": "system", "content": CHECK_PROMPT},
                {"role": "user", "content": f"Condition: {cond}\n\nReport:\n{clipped}"}]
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
    P = _P()
    ev = PAST[w["on"]]
    if w["then"] == "notify":
        return f"{w['name']} {ev}. {w['msg']}" if w["msg"] and w["msg"] != f"{w['name']} {EVENTS[w['on']]}." else f"{w['name']} {ev}."
    rows = P._find_rows(P._board_raw(), w["target"]["name"])
    if len(rows) != 1:
        return f"{w['name']} {ev}, but I couldn't find {w['target']['name']} any more, so I did nothing."
    p = rows[0]
    if w["then"] == "interrupt":
        import luke_remote
        return f"{w['name']} {ev}. " + luke_remote.interrupt_project(p["name"])
    import luke_phone_chat
    # confirmed: the instruction passed luke_brain's check (or his yes) when it was set up; "!"/"/command" still refused
    line, _offer = luke_phone_chat._act("luke", p, w["msg"], False, f"tell {p['name']} {w['msg']}", False, confirmed=True)
    return f"{w['name']} {ev}, so I passed “{_short(w['msg'], 60)}” to {p['name']}. " + \
        ("" if re.match(r"(Done|Certainly)\b", line or "") else (line or ""))


PAST = {"finished": "has finished", "needs_you": "needs you", "stopped": "has stopped"}


def _fire(w, line):
    with _LOCK:
        d = _load()
        d["waiting"] = [x for x in d["waiting"] if x["id"] != w["id"]]
        d["seq"] = int(d.get("seq") or 0) + 1
        d["fired"] = (d["fired"] + [{"seq": d["seq"], "t": round(time.time()), "line": line.strip(), "id": w["id"]}])[-FIRED_KEEP:]
        _save(d)
    _STATE["prev"].pop(w["id"], None)
    log(f"fired: {w['name']} {w['on']} -> {w['then']}")
    try:
        _P().add_feed({"kind": "luke", "text": line.strip()})
    except Exception:  # noqa: BLE001
        pass
    try:
        import luke_timeline
        luke_timeline.add(w["folder"], "sent" if w["then"] == "tell" else "turn", _short(line, 140), w["name"])
    except Exception:  # noqa: BLE001
        pass


def _bump():
    with _LOCK:
        d = _load()
        d["seq"] = int(d.get("seq") or 0) + 1
        _save(d)


def tick(now=None):
    """One look. Returns the lines fired (for tests)."""
    now = now or time.time()
    out = []
    for w in waiting():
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
        if w.get("cond"):
            verdict = check(w["cond"], _report(w["folder"], cur.get("sid")))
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
            line = _do(w)
        except Exception as e:  # noqa: BLE001
            log(f"do {w['name']}: {type(e).__name__}: {e}")
            line = f"{w['name']} {PAST[w['on']]}, but I couldn't carry out what you asked."
        _fire(w, line)
        out.append(line)
    return out


def _loop():
    while True:
        time.sleep(POLL_S)
        try:
            if not waiting():
                with _LOCK:
                    if not waiting():
                        _STATE["thread"] = None
                        return
            tick()
        except Exception as e:  # noqa: BLE001
            log(f"loop: {type(e).__name__}: {e}")


def start():
    """Start the watcher if something is waiting (called at server start and when an instruction is added)."""
    with _LOCK:
        if _STATE["thread"] is not None or not waiting():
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
    return {"seq": seq(), "waiting": [{"id": w["id"], "line": describe(w, done=True)} for w in waiting()],
            "fired": fired(since)}
