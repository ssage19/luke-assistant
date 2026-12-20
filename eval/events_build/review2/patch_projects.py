"""Review 2, luke_projects.py: a permission wait must be confirmed (or young) to stand, and its session must still
be open; 'working' no longer hides a turn that ended without a Stop; a Stop with only a dev server left running is
DONE; StopFailure; a headless run that ends is 'finished'; another conversation's wait does not override a row
whose own session has reported since."""
import sys
sys.path.insert(0, r"D:\LUKE\eval\events_build\review2")
from patchlib import patch

P = r"D:\LUKE\interface\luke_projects.py"
patch(P, [
    ("""WORKING_MAX_S = 1800               # "it has not said it stopped" keeps a silent session RUNNING for this long at most
WINDOW_LINE = "It is asking you something in its window."
""",
     """WORKING_MAX_S = 1800               # "it has not said it stopped" keeps a session that is in the middle of a tool RUNNING this long
WINDOW_LINE = "It is asking you something in its window."
DEAD_AFTER_S = 120                 # a permission wait this old is believed only while a Claude Code process is open in that folder
PROCS_EVERY_S = 15                 # how often the running Claude Code processes are looked up, at most
HEADLESS_END_S = 5                 # a session that closes this soon after its turn ended was not being watched (claude -p)
_PROCS = {"t": 0.0, "folders": None, "blind": True}
_STOPPED_BY = {"rate_limit": "the usage limit", "max_output_tokens": "the length of its own reply",
               "authentication_failed": "a sign-in problem", "billing_error": "a billing problem"}


def _normf(p):
    try:
        return os.path.normcase(os.path.normpath(str(p))).rstrip("\\\\/")
    except Exception:  # noqa: BLE001
        return ""


def _claude_folders():
    \"\"\"(the folders Claude Code processes are running in, with how many each; whether one could not be read).
    Looked up at most every PROCS_EVERY_S. Names and folders only; nothing of a process is touched.\"\"\"
    now = time.time()
    if now - _PROCS["t"] < PROCS_EVERY_S:
        return _PROCS["folders"], _PROCS["blind"]
    folders, blind = {}, False
    try:
        import psutil
        for p in psutil.process_iter(["name"]):
            n = (p.info.get("name") or "").lower()
            try:
                if not n.startswith("claude"):
                    if n not in ("node.exe", "node", "bun.exe", "bun") or "claude" not in " ".join(p.cmdline()).lower():
                        continue
            except psutil.Error:
                continue                                   # somebody else's process: not a session of his
            try:
                c = _normf(p.cwd())
                if c:
                    folders[c] = folders.get(c, 0) + 1
            except psutil.Error:
                blind = True                               # one of his that cannot be read (started as administrator)
    except Exception:  # noqa: BLE001
        folders, blind = None, True
    _PROCS.update(t=now, folders=folders, blind=blind)
    return folders, blind


def _session_alive(*places):
    \"\"\"How many Claude Code processes are open in (or above, or below) any of these folders; None when that cannot
    be told. 0 means the window that was asking is gone.\"\"\"
    folders, blind = _claude_folders()
    if folders is None:
        return None
    n = 0
    want = [w for w in (_normf(p) for p in places if p) if w]
    for c, k in folders.items():
        if any(c == w or c.startswith(w + os.sep) or w.startswith(c + os.sep) for w in want):
            n += k
    return n if (n or not blind) and want else None
"""),
    ("""def permission_open(ev, mtime, tail_kind, now, f=None):
    \"\"\"Is the permission wait this event reports still going on? It is over as soon as the transcript of whoever
    asked has moved on (the tool ran, or was refused), or when nothing has cleared it for half a day.\"\"\"
    if not ev or ev.get("state") != "permission":
        return False
    t = float(ev.get("t") or 0)
    if now - float(ev.get("since") or t) > _events_const("PERMISSION_MAX_S", 12 * 3600):
        return False
""",
     """def permission_open(ev, mtime, tail_kind, now, f=None, alive=None):
    \"\"\"Is the permission wait this event reports still going on? It is over as soon as the transcript of whoever
    asked has moved on (the tool ran, or was refused), or when nothing has cleared it for half a day.

    Claude Code reports the request, never the answer, and the transcript stays still while an approved command runs.
    So a request is believed for its first seconds only; after that it must have been confirmed by Claude Code's own
    notice that the prompt is still unanswered (`sure`), which is sent about six seconds in and only while nobody has
    answered. `alive`: how many Claude Code processes are open in that folder (None: cannot be told). With none, the
    window that asked has been closed and nobody can answer it any more.\"\"\"
    if not ev or ev.get("state") != "permission":
        return False
    t = float(ev.get("t") or 0)
    waited = now - float(ev.get("since") or t)
    if not ev.get("sure") and waited > _events_const("PERMISSION_UNSURE_S", 10):
        return False
    if waited > (_events_const("PERMISSION_MAX_S", 12 * 3600) if alive else _events_const("PERMISSION_BLIND_MAX_S", 2 * 3600)):
        return False
    if alive == 0 and alive is not None and waited > DEAD_AFTER_S:
        return False
"""),
    ("""def merge_event(state, ev, mtime, worked, tail_kind, last_role, now, f=None):
""",
     """def merge_event(state, ev, mtime, worked, tail_kind, last_role, now, f=None, alive=None, waiting_bg=False):
"""),
    ("""    since, and finished {id, ran_s, age_s} for a turn the session has reported as over.
    \"\"\"
""",
     """    since, sure (the wait is confirmed by Claude Code's own notice), finished {id, ran_s, age_s, away} for a turn the
    session has reported as over (away: nobody was at that window: its idle notice came, or it was a headless run),
    failed (the error that ended the turn). `alive` as for permission_open; `waiting_bg`: its last words say it is
    waiting on work of its own.
    \"\"\"
"""),
    ("""        if permission_open(ev, mtime, tail_kind, now, f):
            line = E.permission_line(ev.get("tool")) if E is not None else "It is waiting for your permission in its window."
            info.update({"live": True, "wait": "permission", "line": _clip_chars(line, 160),
                         "wants": _clip_chars(ev.get("wants") or "", 120), "since": float(ev.get("since") or t)})
""",
     """        if permission_open(ev, mtime, tail_kind, now, f, alive):
            line = E.permission_line(ev.get("tool")) if E is not None else "It is waiting for your permission in its window."
            info.update({"live": True, "wait": "permission", "line": _clip_chars(line, 160), "sure": bool(ev.get("sure")),
                         "wants": _clip_chars(ev.get("wants") or "", 120), "since": float(ev.get("since") or t)})
"""),
    ("""        if t >= mtime - EVENT_LAG_S and now - t <= _events_const("PERMISSION_MAX_S", 12 * 3600):
            if ev.get("window"):                           # a form from one of its tools: the transcript shows nothing of it
                info.update({"live": True, "wait": "window", "line": WINDOW_LINE, "wants": "", "since": float(ev.get("since") or t)})
""",
     """        if (t >= mtime - EVENT_LAG_S and now - t <= (_events_const("PERMISSION_MAX_S", 12 * 3600) if alive else _events_const("PERMISSION_BLIND_MAX_S", 2 * 3600))
                and not (alive == 0 and alive is not None and now - t > DEAD_AFTER_S)):
            if ev.get("window"):                           # a form from one of its tools: the transcript shows nothing of it
                info.update({"live": True, "wait": "window", "line": WINDOW_LINE, "wants": "", "sure": True, "since": float(ev.get("since") or t)})
"""),
    ("""        # It has taken the user's word and has not said it stopped. Quiet for a while is a long job, not a stall.
        if state in ("running", "done", "stalled") and now - worked <= WORKING_MAX_S:
            info["live"] = True
            return "running", info
        info["live"] = newer and state == "needs_you"
        return state, info
""",
     """        if state in ("running", "done", "stalled"):
            # It has taken the user's word and has not said it stopped. In the middle of a tool, or with helpers still
            # writing, quiet for a while is a long job, not a stall.
            mid = tail_kind in ("tool_use", "tool_result") or worked > mtime + EVENT_LAG_S
            if mid and now - worked <= WORKING_MAX_S:
                info["live"] = True
                return "running", info
            # The word has only just been given and the transcript does not show it yet.
            if t > mtime + EVENT_LAG_S and now - t < RUNNING_S:
                info["live"] = True
                return "running", info
            # Otherwise the transcript has the last word: a turn can end with no Stop at all (Esc, the usage limit, an
            # error, Luke restarting at that moment), and then its last line is finished text or the user's own.
            return state, info
        info["live"] = newer and state == "needs_you"
        return state, info
"""),
    ("""        info["live"] = True
        if ev.get("bg") and state in ("running", "done", "stalled"):
            return ("running" if now - t < BACKGROUND_S else "stalled"), info      # it stopped talking; its own jobs go on
        if state in ("running", "stalled"):
            state = "done"
        fin = float(ev.get("fin") or 0)
        if state == "done" and fin and not ev.get("bg"):
            info["finished"] = {"id": _h("fin", str(ev.get("id") or ""), str(int(fin))), "ran_s": int(ev.get("ran_s") or 0),
                                "age_s": round(max(0.0, now - fin))}
        return state, info
    if st == "ended":
        if not newer:
            return state, info
        info["live"] = True
        if state == "running":                             # its window was closed: nothing is working there now
            state = "done" if (last_role == "assistant" and tail_kind == "text") else "stalled"
        return state, info
""",
     """        info["live"] = True
        if ev.get("failed"):                               # the turn was ended by an error: it has stopped, and not because it finished
            info["failed"] = str(ev.get("failed"))[:40]
            return ("stalled" if state in ("running", "done", "stalled") else state), info
        # It stopped talking but work of its own goes on: helpers or a workflow that will wake it, or a job it left
        # running that its last words say it is waiting for. A dev server left up is not that. Never STALLED for this.
        if state in ("running", "done", "stalled") and (ev.get("bg") or (ev.get("bg_other") and waiting_bg)):
            return ("running" if now - t < BACKGROUND_S else "done"), info
        if state in ("running", "stalled"):
            state = "done"
        fin = float(ev.get("fin") or 0)
        if state == "done" and fin and not ev.get("bg"):
            info["finished"] = {"id": _h("fin", str(ev.get("id") or ""), str(int(fin))), "ran_s": int(ev.get("ran_s") or 0),
                                "age_s": round(max(0.0, now - fin)), "away": st == "idle"}
        return state, info
    if st == "ended":
        if not newer:
            return state, info
        info["live"] = True
        if state == "running":                             # its window was closed: nothing is working there now
            state = "done" if (last_role == "assistant" and tail_kind == "text") else "stalled"
        fin = float(ev.get("fin") or 0)
        if (state == "done" and fin and 0 <= t - fin <= HEADLESS_END_S
                and ev.get("reason") not in ("prompt_input_exit", "clear", "logout")):
            # A run nobody was sitting at (claude -p): it ended its turn and closed in the same breath.
            info["finished"] = {"id": _h("fin", str(ev.get("id") or ""), str(int(fin))), "ran_s": int(ev.get("ran_s") or 0),
                                "age_s": round(max(0.0, now - fin)), "away": True}
        return state, info
"""),
    ("""            ev, info = None, {"live": False}
            try:
                ev = _event_of(E, f.stem, now)
                state, info = merge_event(state, ev, mtime, worked, tail["kind"] or "text", last_role, now, f)
                if info.get("wait") != "permission":
                    # another conversation in the same folder that is sitting at a permission prompt
                    for m2, f2 in others.get(str(f), []):
                        ev2 = _event_of(E, f2.stem, now)
                        if ev2 and permission_open(ev2, m2, _tail_info(f2, m2)["kind"] or "text", now, f2):
                            state, info = merge_event(state, ev2, m2, m2, "tool_use", "", now, f2)
                            ev = ev2
                            break
""",
     """            ev, info = None, {"live": False}
            try:
                ev = _event_of(E, f.stem, now)
                alive = _session_alive(cwd, ev.get("cwd")) if ev and ev.get("state") in ("permission", "asking") else None
                waiting_bg = last_role == "assistant" and bool(_BACKGROUND.search(str(msgs[-1]["text"])[-600:]))
                state, info = merge_event(state, ev, mtime, worked, tail["kind"] or "text", last_role, now, f, alive, waiting_bg)
                if info.get("wait") != "permission":
                    # another conversation in the same folder that is sitting at a permission prompt
                    for m2, f2 in others.get(str(f), []):
                        ev2 = _event_of(E, f2.stem, now)
                        if not ev2 or ev2.get("state") != "permission":
                            continue
                        alive2 = _session_alive(cwd, ev2.get("cwd"))
                        # With one window open there, a row whose own session has reported since that wait began is
                        # the live one: the wait belongs to a conversation that was closed or replaced.
                        if (ev and ev.get("state") in ("working", "stopped", "idle") and alive2 is not None and alive2 < 2
                                and float(ev.get("t") or 0) > float(ev2.get("since") or 0)):
                            continue
                        if permission_open(ev2, m2, _tail_info(f2, m2)["kind"] or "text", now, f2, alive2):
                            state, info = merge_event(state, ev2, m2, m2, "tool_use", "", now, f2, alive2)
                            ev = ev2
                            break
"""),
    ("""            if state == "stalled" and tail["kind"] == "tool_use":
                standing = QUIET_TOOL                             # which of the two it is cannot be told from here
""",
     """            if state == "stalled" and tail["kind"] == "tool_use":
                standing = QUIET_TOOL                             # which of the two it is cannot be told from here
            if state == "stalled" and info.get("failed"):
                standing = f"Stopped by {_STOPPED_BY.get(info['failed'], 'an error from Claude’s service')}."
"""),
    ("""                        "wait_s": round(max(0.0, now - info["since"])) if wait and info.get("since") else 0,
                        "finished": info.get("finished") if state == "done" else None,
""",
     """                        "wait_s": round(max(0.0, now - info["since"])) if wait and info.get("since") else 0,
                        "wait_sure": bool(wait and info.get("sure")),
                        "finished": info.get("finished") if state == "done" else None,
"""),
    ("""    of what the permission is for, for the row only) and finished ({id, ran_s, age_s} once it has reported a turn
    over). With no hooks, or no event for a session, the entry is what it always was, with live false.
""",
     """    of what the permission is for, for the row only), wait_sure (Claude Code itself has confirmed that the prompt is
    still unanswered: the only time Luke may say so aloud) and finished ({id, ran_s, age_s, away} once it has
    reported a turn over). With no hooks, or no event for a session, the entry is what it always was, with live false.
"""),
    ("""             "age_s": p["age_s"], "linked": p["linked"], "wait": p.get("wait") or "", "live": bool(p.get("live"))} for p in rows]
""",
     """             "age_s": p["age_s"], "linked": p["linked"], "wait": p.get("wait") or "", "wait_sure": bool(p.get("wait_sure")),
             "live": bool(p.get("live"))} for p in rows]
"""),
])
