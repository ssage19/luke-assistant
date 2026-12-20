"""Review 2, luke_events.py: brackets fully defused; a permission request shows the program's or file's name only;
a wait is 'sure' once Claude Code's own notice confirms nobody has answered; an idle notice cannot end a wait;
only helpers and workflows count as work still going after a Stop; StopFailure; timers capped."""
import sys
sys.path.insert(0, r"D:\LUKE\eval\events_build\review2")
from patchlib import patch

P = r"D:\LUKE\interface\luke_events.py"
patch(P, [
    ("""Kept per session: its state, when, the folder, which tool it wants permission for and one clipped line of what that
is. Never kept: what the user typed, what the session answered, file contents.
""",
     """Kept per session: its state, when, the folder, which tool it wants permission for and a word or two of what that
is (the program's name, never its arguments; a file's name, never its folder). Never kept: what the user typed, what
the session answered, command lines, file contents. The hook (luke_hook.py) already leaves those out before it posts;
an event that still carries them (a session opened under the earlier hook) is cut down here in the same way.
"""),
    ("""PERMISSION_MAX_S = 12 * 3600        # a permission wait nobody has cleared (its process was killed) is dropped after this
SETTLE_S = 2.5                      # the transcript can be written a moment after the event: the page looks again then
""",
     """PERMISSION_MAX_S = 12 * 3600        # a permission wait nobody has cleared is dropped after this
PERMISSION_BLIND_MAX_S = 2 * 3600   # ... sooner when it cannot be told whether its session is still open
PERMISSION_UNSURE_S = 10            # Claude Code itself says "still waiting" about six seconds after the prompt appears, and
                                    # only while nobody has answered. A request with no such notice by now was answered.
SETTLE_S = 2.5                      # the transcript can be written a moment after the event: the page looks again then
MAX_TIMERS = 8                      # "look again shortly" timers pending at once, whatever arrives
AGENT_TASKS = ("subagent", "workflow", "teammate", "cloud session")     # its own work that ends and wakes it again
"""),
    ("""_SEQ = {"n": 0, "t": 0.0}           # goes up when what a session is doing has changed, so the page knows to look
""",
     """_SEQ = {"n": 0, "t": 0.0}           # goes up when what a session is doing has changed, so the page knows to look
_PENDING = []                       # when the pending "look again" timers fire
"""),
    ("""    s = s.replace("[[", "[").replace("]]", "]").replace("<", "‹").replace(">", "›")
""",
     """    s = re.sub(r"\\[{2,}", "[", s)
    s = re.sub(r"\\]{2,}", "]", s).replace("<", "‹").replace(">", "›")
"""),
    ("""def _wants(tool, tin):
    \"\"\"One clipped line of what the permission is for, for the row only (never spoken, never sent anywhere).\"\"\"
    if not isinstance(tin, dict):
        return clean(tool, 60)
    for k in ("command", "file_path", "notebook_path", "url", "query", "pattern", "path"):
        v = tin.get(k)
        if isinstance(v, str) and v.strip():
            return clean(v, 120)
    return clean(tool, 60)
""",
     """def _wants(tool, tin, brief=None):
    \"\"\"A word or two of what the permission is for, for the row only (never spoken, never sent anywhere): the program's
    name without its arguments, a file's name without its folder. A command line can hold a password or a key, and the
    row is on a screen others may see. `brief` is that word as the hook already worked it out.\"\"\"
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
    \"\"\"(helpers and workflows still going, other jobs of its own left running) as a Stop reports them. Scheduled
    wake-ups are not work in progress and are not counted.\"\"\"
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
"""),
    ("""def _bump_later():
    def go():
        with _LOCK:
            _bump()
    t = threading.Timer(SETTLE_S, go)
    t.daemon = True
    t.start()
""",
     """def _bump_later(delay=SETTLE_S):
    \"\"\"Have the page look again in a moment. One timer serves every request for about the same moment, and no more than
    MAX_TIMERS are ever pending, however many events arrive.\"\"\"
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
"""),
    ("""    # A helper a session started is that session working. Only its permission request is the session's business:
    # that prompt is shown in the session's window and holds the whole thing up.
    if agent and name != "PermissionRequest":
        STATS["ignored"] += 1
        return ""

    state, fields, later = "", {}, False
""",
     """    # A helper a session started is that session working. Only its permission request (and Claude Code's notice that
    # the request is still unanswered) is the session's business: that prompt is shown in the session's window and
    # holds the whole thing up.
    if agent and name not in ("PermissionRequest", "Notification"):
        STATS["ignored"] += 1
        return ""

    state, fields, later = "", {}, 0.0
"""),
    ("""            state = "permission"
            fields = {"tool": clean(tool, 60), "wants": _wants(tool, ev.get("tool_input")), "since": now,
                      "agent": agent if _ID.match(agent or "") else "", "said": ""}
    elif name == "Notification":
        kind = _WAIT_KINDS.get(ev.get("notification_type") if isinstance(ev.get("notification_type"), str) else "")
        msg = clean(ev.get("message"), 160)
        if not kind and not ev.get("notification_type") and re.search(r"\\bpermission\\b", msg, re.I):
            kind = "permission"                            # an older Claude Code names no type
        if not kind:
            STATS["ignored"] += 1
            return ""
        state = kind
        if kind == "permission":
            fields = {"said": msg}                         # what it wants, as the notification states it
        elif kind == "asking":
            fields = {"said": msg, "since": now, "window": True, "tool": ""}
    elif name == "Stop":
        state, later = "stopped", True
        bg = 0
        for k in ("background_tasks", "session_crons"):
            v = ev.get(k)
            bg += len(v) if isinstance(v, list) else 0
        fields = {"bg": min(bg, 99)}
    elif name == "SessionEnd":
""",
     """            state, later = "permission", PERMISSION_UNSURE_S + 1.0      # unconfirmed by then, it was answered: look again
            fields = {"tool": clean(tool, 60), "wants": _wants(tool, ev.get("tool_input"), ev.get("luke_wants")), "since": now,
                      "agent": agent if _ID.match(agent or "") else "", "sure": False}
    elif name == "Notification":
        ntype = ev.get("notification_type") if isinstance(ev.get("notification_type"), str) else ""
        kind = _WAIT_KINDS.get(ntype)
        if not kind and not ntype and (ev.get("luke_permission") is True
                                       or re.search(r"\\bpermission\\b", clean(ev.get("message"), 160), re.I)):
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
"""),
    ("""    with _LOCK:
        STATS["received"] += 1
        old = _TABLE.get(sid)
        rec = dict(old) if old else {"id": sid, "work_since": 0.0, "bg": 0, "ran_s": 0, "fin": 0.0}
        before = (rec.get("state"), rec.get("since"))
        if state == "permission":
            if name == "Notification" and rec.get("state") == "permission":
                fields["since"] = rec.get("since") or now  # the same wait, now announced by Claude Code itself
            elif name == "Notification":
                fields.update({"since": now, "tool": "", "wants": "", "agent": ""})
        if state == "working" and not (rec.get("work_since") and rec.get("bg")):
            if rec.get("state") != "working" or not rec.get("work_since"):
                fields["work_since"] = now                 # a piece of work begins with the user's word
        if state == "stopped":
            ws = rec.get("work_since") or 0.0
            fields["ran_s"] = int(max(0.0, now - ws)) if ws else 0
            if not fields["bg"]:                           # really finished: nothing of its own is still going
                fields["work_since"] = 0.0
                fields["fin"] = now
        if state in ("started", "ended"):
            fields.setdefault("work_since", 0.0)
        if state != "permission":                          # what an earlier wait was for is of no use once it is over
            for k in ("tool", "wants", "said", "agent"):
                fields.setdefault(k, "")
        rec.update(fields)
""",
     """    with _LOCK:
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
        if state == "working" and (rec.get("state") != "working" or not rec.get("work_since")):
            fields["work_since"] = now                     # a piece of work begins with the user's word
        if state == "stopped":
            ws = rec.get("work_since") or 0.0
            fields["ran_s"] = int(max(0.0, now - ws)) if ws else 0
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
"""),
    ("""        if (rec["state"], rec.get("since")) != before or state == "stopped":
            _bump()
    if later:
        _bump_later()
    return state
""",
     """        if (rec["state"], rec.get("since"), bool(rec.get("sure"))) != before or state == "stopped":
            _bump()
    if later:
        _bump_later(later)
    return state
"""),
    ("""    return {"seq": _SEQ["n"], "age_s": round(time.time() - _SEQ["t"], 1) if _SEQ["t"] else None, "sessions": len(_TABLE)}
""",
     """    return {"seq": _SEQ["n"], "age_s": round(time.time() - _SEQ["t"], 1) if _SEQ["t"] else None, "sessions": len(_TABLE),
            "received": STATS["received"]}
"""),
    ("""        _TABLE.clear()
        _SEQ.update({"n": 0, "t": 0.0})
""",
     """        _TABLE.clear()
        _PENDING.clear()
        _SEQ.update({"n": 0, "t": 0.0})
"""),
])
