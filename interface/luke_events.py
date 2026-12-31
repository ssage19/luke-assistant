"""What Claude Code sessions say about themselves.

interface\\install_session_events.ps1 adds hooks to the user's Claude Code settings. Each one hands the event's JSON
to POST /session_event on this machine and does nothing else: it prints nothing, decides nothing and always succeeds.
This module keeps the latest state of each session in memory (never on disk) so that luke_projects.board() can know
at once that a session is waiting at a permission prompt, has finished its turn, or has been closed, instead of
working it out from the transcript some time later.

Kept per session: its state, when, the folder, which tool it wants permission for and a word or two of what that
is (the program's name, never its arguments; a file's name, never its folder). Never kept: what the user typed, what
the session answered, command lines, file contents. The hook (luke_hook.py) already leaves those out before it posts;
an event that still carries them (a session opened under the earlier hook) is cut down here in the same way.

Every string that arrives is untrusted text (a prompt, a command line, a file name): it is clipped and defused the way
luke_projects does it before it is stored.
"""
import json
import os
import re
import threading
import time
from pathlib import Path

import luke_persist

HERE = Path(__file__).resolve().parent
OWN_FOLDERS = [HERE / "claude_work"]          # Luke's own Claude processes (replies and board summaries) run here: never a project

MAX_BODY = 2_000_000                # a body larger than this is not parsed; its first part is searched for the few fields needed
SALVAGE_HEAD = 16_384
MAX_SESSIONS = 200
KEEP_S = 24 * 3600                  # a session that has reported nothing for this long is forgotten
ENDED_KEEP_S = 3600                 # ... sooner once it has been closed
PERMISSION_MAX_S = 12 * 3600        # a permission wait nobody has cleared is dropped after this
PERMISSION_BLIND_MAX_S = 2 * 3600   # ... sooner when it cannot be told whether its session is still open
PERMISSION_UNSURE_S = 10            # Claude Code itself says "still waiting" about six seconds after the prompt appears, and
                                    # only while nobody has answered. A request with no such notice by now was answered.
SETTLE_S = 2.5                      # the transcript can be written a moment after the event: the page looks again then
MAX_TIMERS = 8                      # "look again shortly" timers pending at once, whatever arrives
AGENT_TASKS = ("subagent", "workflow", "teammate", "cloud session")     # its own work that ends and wakes it again

_LOCK = threading.Lock()
_TABLE = {}                         # session id -> record
_SEQ = {"n": 0, "t": 0.0}           # goes up when what a session is doing has changed, so the page knows to look
_PENDING = []                       # when the pending "look again" timers fire
STATS = {"received": 0, "ignored": 0, "bad": 0}

_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{5,79}$")
QUESTION_TOOLS = {"AskUserQuestion", "ExitPlanMode"}       # the transcript already tells the board what these are asking
_WAIT_KINDS = {"permission_prompt": "permission", "idle_prompt": "idle", "elicitation_dialog": "asking",
               "elicitation_url_dialog": "asking", "agent_needs_input": "asking"}
_TOOL_WANT = (
    (("Bash", "PowerShell", "Monitor", "BashOutput", "KillShell"), "to run a command"),
    (("Write", "Edit", "MultiEdit", "NotebookEdit"), "to change a file"),
    (("Read", "Glob", "Grep", "LS"), "to read files"),
    (("WebFetch", "WebSearch"), "to use the web"),
)


def clean(s, n=160):
    """One line of plain text: no control characters, never an action line ("[[ ]]"), never markup, at most n characters."""
    if not isinstance(s, str):
        return ""
    s = re.sub(r"[\x00-\x1f\x7f  ]+", " ", s[: n * 8])
    s = re.sub(r"\[{2,}", "[", s)
    s = re.sub(r"\]{2,}", "]", s).replace("<", "‹").replace(">", "›")
    s = " ".join(s.split())
    return s if len(s) <= n else s[:n].rstrip() + "…"


def _norm(p):
    try:
        return os.path.normcase(os.path.normpath(str(p)))
    except Exception:  # noqa: BLE001
        return ""


def is_own(cwd):
    """Is this one of Luke's own Claude processes?"""
    c = _norm(cwd) if isinstance(cwd, str) and cwd else ""
    if not c:
        return False
    for f in OWN_FOLDERS:
        o = _norm(f)
        if c == o or c.startswith(o + os.sep):
            return True
    return False


def permission_line(tool):
    """The plain sentence for the board. Luke cannot grant it, so it says where it has to be done."""
    tool = tool if isinstance(tool, str) else ""
    what = ""
    for names, phrase in _TOOL_WANT:
        if tool in names:
            what = phrase
            break
    if not what and tool:
        what = "to use a tool"
    return f"It is waiting for your permission {what} in its window." if what else "It is waiting for your permission in its window."


def _wants(tool, tin, brief=None):
    """A word or two of what the permission is for, for the row only (never spoken, never sent anywhere): the program's
    name without its arguments, a file's name without its folder. A command line can hold a password or a key, and the
    row is on a screen others may see. `brief` is that word as the hook already worked it out."""
    if not isinstance(brief, str):
        brief = ""
        try:
            import luke_hook
            brief = luke_hook.brief(tool, tin)
        except Exception:  # noqa: BLE001
            brief = ""
    words = clean(brief, 60)
    if not re.fullmatch(r"[A-Za-z0-9._+-]{1,60}(?: [a-z0-9:-]{1,24})?(?: …)?", words):
        words = ""
    return words or clean(tool, 60)


def _bg(ev):
    """(helpers and workflows still going, other jobs of its own left running) as a Stop reports them. Scheduled
    wake-ups are not work in progress and are not counted."""
    lb = ev.get("luke_bg")
    if isinstance(lb, dict):
        a, o = lb.get("agents"), lb.get("other")
        ok = lambda v: type(v) is int and v > 0      # noqa: E731
        return (min(a, 99) if ok(a) else 0), (min(o, 99) if ok(o) else 0)
    agents = other = 0
    tasks = ev.get("background_tasks")
    for t in tasks if isinstance(tasks, list) else []:
        kind = t.get("type") if isinstance(t, dict) else ""
        if isinstance(kind, str) and kind.lower() in AGENT_TASKS:
            agents += 1
        else:
            other += 1
    return min(agents, 99), min(other, 99)


def parse(raw):
    """The event as a dict, or None. A body too large to parse (a permission request to write a big file) is searched
    for the handful of plain fields that matter, which Claude Code writes first."""
    if not raw:
        return None
    if len(raw) <= MAX_BODY:
        try:
            j = json.loads(raw.decode("utf-8", "replace"))
            return j if isinstance(j, dict) else None
        except (ValueError, RecursionError):
            pass
    head = raw[:SALVAGE_HEAD].decode("utf-8", "replace")
    for stop in ('"tool_input"', '"prompt"', '"last_assistant_message"'):      # nothing inside free text is believed
        i = head.find(stop)
        if i >= 0:
            head = head[:i]
    out = {}
    for k in ("session_id", "hook_event_name", "cwd", "transcript_path", "tool_name", "notification_type", "agent_id",
              "source", "reason"):
        m = re.search(r'"%s"\s*:\s*"((?:[^"\\]|\\.){0,600})"' % k, head)
        if m:
            try:
                out[k] = json.loads('"' + m.group(1) + '"')
            except ValueError:
                pass
    return out if out.get("session_id") and out.get("hook_event_name") else None


def _bump():
    _SEQ["n"] += 1
    _SEQ["t"] = time.time()


def _bump_later(delay=SETTLE_S):
    """Have the page look again in a moment. One timer serves every request for about the same moment, and no more than
    MAX_TIMERS are ever pending, however many events arrive."""
    due = time.time() + delay
    with _LOCK:
        _PENDING[:] = [t for t in _PENDING if t > due - delay - 1.0]
        if len(_PENDING) >= MAX_TIMERS or any(abs(t - due) < 1.0 for t in _PENDING):
            return
        _PENDING.append(due)

    def go():
        with _LOCK:
            _bump()
            try:
                _PENDING.remove(due)
            except ValueError:
                pass
    t = threading.Timer(delay, go)
    t.daemon = True
    t.start()


def _prune(now):
    for sid in [k for k, r in _TABLE.items()
                if now - r["t"] > (ENDED_KEEP_S if r["state"] == "ended" else KEEP_S)]:
        del _TABLE[sid]
    if len(_TABLE) > MAX_SESSIONS:
        for sid, _ in sorted(_TABLE.items(), key=lambda kv: kv[1]["t"])[: len(_TABLE) - MAX_SESSIONS]:
            del _TABLE[sid]


def note(ev, now=None):
    """Take one event. Returns the state it put the session in, or "" when it was ignored. Never raises."""
    try:
        return _note(ev, time.time() if now is None else now)
    except Exception as e:  # noqa: BLE001
        STATS["bad"] += 1
        print(f"session event: dropped ({type(e).__name__}: {e})")
        return ""


def _note(ev, now):
    if not isinstance(ev, dict):
        STATS["bad"] += 1
        return ""
    sid, name = ev.get("session_id"), ev.get("hook_event_name")
    if not isinstance(sid, str) or not _ID.match(sid) or not isinstance(name, str):
        STATS["bad"] += 1
        return ""
    cwd = ev.get("cwd") if isinstance(ev.get("cwd"), str) else ""
    agent = ev.get("agent_id") if isinstance(ev.get("agent_id"), str) else ""
    if is_own(cwd):
        STATS["ignored"] += 1
        return ""
    # A helper a session started is that session working. Only its permission request (and Claude Code's notice that
    # the request is still unanswered) is the session's business: that prompt is shown in the session's window and
    # holds the whole thing up.
    if agent and name not in ("PermissionRequest", "Notification"):
        STATS["ignored"] += 1
        return ""

    state, fields, later = "", {}, 0.0
    if name == "SessionStart":
        if ev.get("source") == "compact":                  # tidying its memory in the middle of work: nothing has changed
            STATS["ignored"] += 1
            return ""
        state, fields = "started", {"work_since": 0.0, "bg": 0}
    elif name == "UserPromptSubmit":
        state = "working"
    elif name == "PermissionRequest":
        tool = ev.get("tool_name") if isinstance(ev.get("tool_name"), str) else ""
        if tool in QUESTION_TOOLS:
            state = "asking"
            fields = {"tool": clean(tool, 60), "since": now, "window": False}
        else:
            state, later = "permission", PERMISSION_UNSURE_S + 1.0      # unconfirmed by then, it was answered: look again
            fields = {"tool": clean(tool, 60), "wants": _wants(tool, ev.get("tool_input"), ev.get("luke_wants")), "since": now,
                      "agent": agent if _ID.match(agent or "") else "", "sure": False}
    elif name == "Notification":
        ntype = ev.get("notification_type") if isinstance(ev.get("notification_type"), str) else ""
        kind = _WAIT_KINDS.get(ntype)
        if not kind and not ntype and (ev.get("luke_permission") is True
                                       or re.search(r"\bpermission\b", clean(ev.get("message"), 160), re.I)):
            kind = "permission"                            # an older Claude Code names no type
        if not kind or (agent and kind != "permission"):
            STATS["ignored"] += 1
            return ""
        state = kind
        if kind == "permission":
            fields = {"sure": True}                        # Claude Code's own word that the prompt is still unanswered
        elif kind == "asking":
            fields = {"since": now, "window": True, "tool": ""}
    elif name == "Stop":
        state, later = "stopped", SETTLE_S
        agents, other = _bg(ev)
        fields = {"bg": agents, "bg_other": other, "failed": ""}
    elif name == "StopFailure":                            # the turn was ended by an error (the usage limit, the service): no Stop follows
        state, later = "stopped", SETTLE_S
        fields = {"bg": 0, "bg_other": 0, "failed": clean(ev.get("error"), 40) or "error"}
    elif name == "SessionEnd":
        state = "ended"
        fields = {"reason": clean(ev.get("reason"), 40)}
    else:
        STATS["ignored"] += 1
        return ""

    with _LOCK:
        old = _TABLE.get(sid)
        if state == "idle" and old and old.get("state") in ("permission", "asking"):
            # "Waiting for your input" cannot end a wait: only its answer does (the session works on, stops or is closed,
            # or its transcript moves). Taken as an end, every prompt left alone for a minute would drop off the board.
            STATS["ignored"] += 1
            return ""
        STATS["received"] += 1
        rec = dict(old) if old else {"id": sid, "work_since": 0.0, "bg": 0, "ran_s": 0, "fin": 0.0}
        before = (rec.get("state"), rec.get("since"), bool(rec.get("sure")))
        if state == "permission":
            if name == "Notification" and rec.get("state") == "permission":
                fields["since"] = rec.get("since") or now  # the same wait, now confirmed by Claude Code itself
            elif name == "Notification":
                fields.update({"since": now, "tool": "", "wants": "", "agent": ""})
        if state == "working":
            fields["fin"] = 0.0                            # whatever finished before is no longer the last thing it did
            if rec.get("state") != "working" or not rec.get("work_since"):
                fields["work_since"] = now                 # a piece of work begins with the user's word
        if state == "stopped":
            ws = rec.get("work_since") or 0.0
            fields["ran_s"] = int(max(0.0, now - ws)) if ws else 0
            fields["fin"] = 0.0
            if not fields["bg"]:                           # the turn is over and no helper of its own will wake it again
                fields["work_since"] = 0.0
                fields["fin"] = 0.0 if fields["failed"] else now
        if state in ("started", "ended"):
            fields.setdefault("work_since", 0.0)
        if state != "permission":                          # what an earlier wait was for is of no use once it is over
            for k in ("tool", "wants", "agent"):
                fields.setdefault(k, "")
            fields.setdefault("sure", False)
        if state != "stopped":
            fields.setdefault("failed", "")
        rec.pop("said", None)
        rec.update(fields)
        rec["state"], rec["t"], rec["event"] = state, now, clean(name, 40)
        if cwd:
            rec["cwd"] = clean(cwd, 300)
        tp = ev.get("transcript_path")
        if isinstance(tp, str) and tp:
            rec["transcript"] = clean(Path(tp).name, 120)
        _TABLE[sid] = rec
        _prune(now)
        if (rec["state"], rec.get("since"), bool(rec.get("sure"))) != before or state == "stopped":
            _bump()
    _STORE.changed()
    if later:
        _bump_later(later)
    return state


# The key on /session_event (2026-12-17). luke_hook.py reads it from luke_events.key beside itself and sends it as
# X-Luke-Key; the file is readable by this Windows user only, so a program of another user cannot forge an event.
# Since 2026-12-19 an event is refused while no key is in force (before make_key() has run, or when the key could not
# be made private to this user): the route is never open.
_KEY = {"v": ""}


def private_key(path, what="session events"):
    """Read a 64-hex key from `path`, or make one there. -> the key, or "" when it is not (or cannot be made) private
    to this user; that is said loudly in the log. Also used for the channel's key (luke_channels)."""
    path = Path(path)
    try:
        k = path.read_text(encoding="ascii").strip()
    except (OSError, UnicodeDecodeError):
        k = ""
    if re.fullmatch(r"[0-9a-f]{64}", k):
        if not luke_persist.restrict(path):
            print(f"{what}: WARNING the key file could not be made private to this user; every request is refused")
            return ""
        return k
    import secrets
    import luke_platform
    k = secrets.token_hex(32)
    if not luke_platform.write_private(path, k):            # private before the key goes in
        print(f"{what}: WARNING no private key file could be written; every request is refused")
        return ""
    return k


def make_key(path):
    """Read the key, or make one. -> True when a key is in force. A key that cannot be made private to this user is
    not used: events are then refused until the next start."""
    _KEY["v"] = private_key(path)
    return bool(_KEY["v"])


def same_key(given, want):
    """True when `given` is the key `want`, compared in constant time; never while no key is in force. Compared as
    bytes: hmac.compare_digest raises TypeError on a str with a non-ASCII character (a header can carry one).
    The one check for the events key and the channel's key (luke_channels.channel_key_ok)."""
    import hmac
    return bool(want) and hmac.compare_digest(str(given or "").encode("utf-8"), str(want).encode("utf-8"))


def key_ok(given):
    return same_key(given, _KEY["v"])


def _snapshot():
    with _LOCK:
        return {"v": 1, "seq": _SEQ["n"], "sessions": [dict(r) for r in _TABLE.values()]}


_STORE = luke_persist.Store("session events", _snapshot)


def keep_in(path, now=None):
    """Save the table to `path` from now on, and take back what it held (records not yet aged out). Called by the server
    at start; until then nothing is written (the test suites use the table in memory only). -> sessions restored."""
    now = time.time() if now is None else now
    data = _STORE.enable(path)
    if not isinstance(data, dict):
        return 0
    n = 0
    with _LOCK:
        for r in data.get("sessions") or []:
            if not isinstance(r, dict) or not isinstance(r.get("id"), str) or not _ID.match(r["id"]):
                continue
            if r.get("state") not in ("started", "working", "permission", "asking", "idle", "stopped", "ended"):
                continue
            limit = ENDED_KEEP_S if r["state"] == "ended" else KEEP_S
            if not luke_persist.fresh(r.get("t"), limit, now) or r["id"] in _TABLE:
                continue
            _TABLE[r["id"]] = {k: v for k, v in r.items() if isinstance(v, (str, int, float, bool))}
            n += 1
        _prune(now)
        if isinstance(data.get("seq"), int):
            _SEQ["n"] = max(_SEQ["n"], data["seq"]) + 1        # moved on, so a page that looked before the restart looks again
            _SEQ["t"] = now
    return n


def get(sid, now=None):
    """The latest record of a session (a copy), or None. Aged-out records are not returned."""
    now = time.time() if now is None else now
    with _LOCK:
        r = _TABLE.get(sid)
        if not r or now - r["t"] > (ENDED_KEEP_S if r["state"] == "ended" else KEEP_S):
            return None
        return dict(r)


def seq_state():
    """For /stats: the page looks at the board again when seq changes."""
    return {"seq": _SEQ["n"], "age_s": round(time.time() - _SEQ["t"], 1) if _SEQ["t"] else None, "sessions": len(_TABLE),
            "received": STATS["received"]}


def reset():
    """For tests."""
    with _LOCK:
        _TABLE.clear()
        _PENDING.clear()
        _SEQ.update({"n": 0, "t": 0.0})
        for k in STATS:
            STATS[k] = 0


def table_state(now=None):
    """For GET /session_events: every session that has reported, newest first, and the counters."""
    now = time.time() if now is None else now
    with _LOCK:
        rows = [dict(r, age_s=round(now - r["t"], 1)) for r in _TABLE.values()]
    rows.sort(key=lambda r: r["age_s"])
    return {"sessions": rows, "seq": _SEQ["n"], "stats": dict(STATS)}
