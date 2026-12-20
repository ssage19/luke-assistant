"""Makes luke_projects.board() take a session's own word (luke_events) over what the transcript suggests, when the
event is the newer of the two. Run once; refuses to run twice."""
import sys
from pathlib import Path

P = Path(r"D:\LUKE\interface\luke_projects.py")
s = P.read_bytes().decode("utf-8")
assert "\r" not in s
if "merge_event" in s:
    sys.exit("already patched")


def rep(old, new, count=1):
    global s
    if s.count(old) != count:
        sys.exit(f"expected {count} of {old!r}, found {s.count(old)}")
    s = s.replace(old, new)


rep('''def _same_folder(a, b):
''', '''# ---------------------------------------------------------------- what the session itself says (luke_events)
EVENT_LAG_S = 2.0                  # a transcript line can reach the disk a moment after the event that follows it
WORKING_MAX_S = 3600               # "it has not said it stopped" keeps a silent session RUNNING for this long at most
WINDOW_LINE = "It is asking you something in its window."


def _events():
    """luke_events, or None: the board must work exactly as before without it."""
    try:
        import luke_events
        return luke_events
    except Exception:  # noqa: BLE001
        return None


def _event_of(E, sid, now):
    if E is None:
        return None
    try:
        return E.get(sid, now)
    except Exception:  # noqa: BLE001
        return None


def _agent_mtime(f, agent):
    """When the helper that asked for permission last wrote anything, or None when its transcript is not found."""
    if not agent or not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", agent):
        return None
    base = Path(f).with_suffix("") / "subagents"
    for name in (f"agent-{agent}.jsonl", f"{agent}.jsonl"):
        try:
            return (base / name).stat().st_mtime
        except OSError:
            continue
    return None


def permission_open(ev, mtime, tail_kind, now, f=None):
    """Is the permission wait this event reports still going on? It is over as soon as the transcript of whoever
    asked has moved on (the tool ran, or was refused), or when nothing has cleared it for half a day."""
    if not ev or ev.get("state") != "permission":
        return False
    t = float(ev.get("t") or 0)
    if now - float(ev.get("since") or t) > _events_const("PERMISSION_MAX_S", 12 * 3600):
        return False
    if ev.get("agent") and f is not None:
        am = _agent_mtime(f, ev["agent"])
        if am is not None:
            return t >= am - EVENT_LAG_S
    return t >= mtime or (t >= mtime - EVENT_LAG_S and tail_kind == "tool_use")


def _events_const(name, default):
    E = _events()
    return getattr(E, name, default) if E is not None else default


def merge_event(state, ev, mtime, worked, tail_kind, last_role, now, f=None):
    """The board state once the session's own latest event is taken into account, and what the event adds.

    `state` is what the transcript says (classify), `mtime` when the transcript was last written, `worked` the same
    counting the helpers it started. An event newer than the transcript wins; an older one changes nothing.
    Returns (state, info): info has live (the state rests on an event), and when it applies wait ("permission": at a
    permission prompt; "window": a form only its window can answer), line (the plain sentence for the board), wants,
    since, and finished {id, ran_s, age_s} for a turn the session has reported as over.
    """
    info = {"live": False}
    if not ev or not isinstance(ev, dict):
        return state, info
    st, t = ev.get("state"), float(ev.get("t") or 0)
    newer = t >= worked - EVENT_LAG_S
    E = _events()
    if st == "permission":
        if permission_open(ev, mtime, tail_kind, now, f):
            line = E.permission_line(ev.get("tool")) if E is not None else "It is waiting for your permission in its window."
            info.update({"live": True, "wait": "permission", "line": _clip_chars(line, 160),
                         "wants": _clip_chars(ev.get("wants") or "", 120), "since": float(ev.get("since") or t)})
            return "needs_you", info
        return state, info
    if st == "asking":
        if t >= mtime - EVENT_LAG_S and now - t <= _events_const("PERMISSION_MAX_S", 12 * 3600):
            if ev.get("window"):                           # a form from one of its tools: the transcript shows nothing of it
                info.update({"live": True, "wait": "window", "line": WINDOW_LINE, "wants": "", "since": float(ev.get("since") or t)})
                return "needs_you", info
            info["live"] = state == "needs_you"            # a question or a plan: the transcript has the words
        return state, info
    if st == "working":
        # It has taken the user's word and has not said it stopped. Quiet for a while is a long job, not a stall.
        if state in ("running", "done", "stalled") and now - worked <= WORKING_MAX_S:
            info["live"] = True
            return "running", info
        info["live"] = newer and state == "needs_you"
        return state, info
    if st in ("stopped", "idle"):
        if not newer:
            return state, info                             # something has been written since: the transcript knows better
        info["live"] = True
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
    if st == "started":
        info["live"] = newer
    return state, info


def _same_folder(a, b):
''')

rep('''    linked (a session with his channel is open in that folder), chan_id (its id when there is exactly one), chans,
    running, summarised, pending, stale. Pass use_claude=True only while Luke is in CLAUDE mode.
''', '''    linked (a session with his channel is open in that folder), chan_id (its id when there is exactly one), chans,
    running, summarised, pending, stale. Pass use_claude=True only while Luke is in CLAUDE mode.

    When Claude Code's hooks are installed (luke_events) each entry also has live (its state is the session's own
    latest report, not a reading of the transcript), wait ("permission" while it sits at a permission prompt, which
    only its own window can answer; "window" for a form of one of its tools; "" otherwise), wants (one clipped line
    of what the permission is for, for the row only) and finished ({id, ran_s, age_s} once it has reported a turn
    over). With no hooks, or no event for a session, the entry is what it always was, with live false.
''')

rep('''                if mtime >= since:
                    found.append((mtime, f, d))
''', '''                if mtime >= since:
                    found.append((mtime, f, d))
                    others[str(f)] = [(m, x) for m, x in files if x != f and m >= since]
''')
rep('''    root = _projects_dir()
    found = []
''', '''    root = _projects_dir()
    found, others = [], {}
    E = _events()
''')

rep('''            if state == "stalled" and tail["kind"] == "tool_use":
                standing = QUIET_TOOL                             # which of the two it is cannot be told from here
''', '''            # What the session itself last reported. Newer than the transcript, it decides; otherwise nothing changes.
            ev, info = None, {"live": False}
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
            except Exception as e:  # noqa: BLE001
                print(f"board: event for {d.name} ignored ({type(e).__name__}: {e})")
                ev, info = None, {"live": False}
            wait = info.get("wait") or ""
            if wait:
                questions = [info["line"]]
            elif state == "needs_you" and not questions and info.get("live") and tool_asks:
                questions = list(tool_asks)
            if state == "stalled" and tail["kind"] == "tool_use":
                standing = QUIET_TOOL                             # which of the two it is cannot be told from here
''')

rep('''                        "ask_id": _h(gist["last"], "\\n".join(tool_asks)) if state == "needs_you" else "", "turn": _h(gist["latest"]),
''', '''                        "ask_id": (_h("wait", wait, str(ev.get("id") or ""), str(int(info.get("since") or 0))) if wait else
                                   _h(gist["last"], "\\n".join(tool_asks))) if state == "needs_you" else "", "turn": _h(gist["latest"]),
                        "live": bool(info.get("live")), "wait": wait, "wants": info.get("wants") or "" if wait else "",
                        "wait_s": round(max(0.0, now - info["since"])) if wait and info.get("since") else 0,
                        "finished": info.get("finished") if state == "done" else None,
''')

rep('''                        "running": age < RUNNING_S, "summarised": summarised, "pending": pending, "stale": stale})
''', '''                        "running": busy, "summarised": summarised, "pending": pending, "stale": stale})
''')
rep('''            wait = info.get("wait") or ""
''', '''            wait = info.get("wait") or ""
            busy = age < RUNNING_S                                # a conversation is open and at work there
            if ev and info.get("live"):
                busy = False if ev.get("state") == "ended" else (busy or ev.get("state") in ("working", "permission", "asking"))
''')
rep('''    if st == "working":
''', '''    if st == "working":
        if t > worked and state == "needs_you" and not tail_kind == "tool_use":
            info["live"] = True                            # the user has just answered it; the transcript has not caught up
            return "running", info
''')

rep('''    return [{"id": p["id"], "name": p["name"], "question": p["question"], "questions": p["questions"], "ask_id": p["ask_id"],
             "age_s": p["age_s"], "linked": p["linked"]} for p in rows]
''', '''    return [{"id": p["id"], "name": p["name"], "question": p["question"], "questions": p["questions"], "ask_id": p["ask_id"],
             "age_s": p["age_s"], "linked": p["linked"], "wait": p.get("wait") or "", "live": bool(p.get("live"))} for p in rows]
''')
P.write_bytes(s.encode("utf-8"))
print("patched", P)
