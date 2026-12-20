"""What happened in each project, one line per thing, for its row panel and for "what happened today in X?".

Kinds: start, end, turn (a turn finished), sent (a message Luke typed or passed in), perm (a prompt answered from
Luke's window), limit (the usage limit, as Claude Code said it), fail (a turn ended by another error), commit (read
from git when asked for, never stored).

Kept in memory and in a small log file (logs\\timeline.jsonl, at most MAX_LINES lines; older lines are dropped when it
is rewritten). Only one clipped line of text is ever kept per entry: never a whole prompt, reply or command.
Commits are read with luke_projects' read-only git, and only in folders the user has allowed Luke to read.
"""
import json
import os
import re
import threading
import time
from collections import deque
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
LOG = HERE / "logs" / "timeline.jsonl"
MAX_LINES = 1500                    # in the file
MAX_MEM = 3000                      # in memory, over every project
LINE_MAX = 140
KINDS = ("start", "end", "turn", "sent", "perm", "limit", "near", "fail", "commit")
DEDUPE_S = {"start": 25, "end": 25, "turn": 20, "limit": 600, "near": 1800, "fail": 30}
_LOCK = threading.Lock()
_ITEMS = deque(maxlen=MAX_MEM)
_LOADED = [False]
_WRITES = [0]
_CTRL = re.compile(r"[\x00-\x1f\x7f-\x9f]")


def key(folder):
    return os.path.normcase(os.path.normpath(str(folder or "").strip())) if folder else ""


def clip(text, n=LINE_MAX):
    s = " ".join(_CTRL.sub(" ", str(text or "")).split()).replace("[[", "[ [").replace("]]", "] ]")
    return s if len(s) <= n else s[: n - 1].rsplit(" ", 1)[0] + "…"


def _load():
    if _LOADED[0]:
        return
    _LOADED[0] = True
    try:
        if LOG.stat().st_size > 2_000_000:
            return
        for ln in LOG.read_text(encoding="utf-8", errors="replace").splitlines()[-MAX_LINES:]:
            try:
                e = json.loads(ln)
            except ValueError:
                continue
            if isinstance(e, dict) and e.get("kind") in KINDS and e.get("folder"):
                _ITEMS.append({"t": float(e.get("t") or 0), "folder": str(e["folder"])[:400], "name": clip(e.get("name"), 80),
                               "kind": e["kind"], "line": clip(e.get("line"))})
    except OSError:
        pass


def _append_file(e):
    try:
        LOG.parent.mkdir(exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
        _WRITES[0] += 1
        if _WRITES[0] % 100 == 0:                     # now and then: keep only the last MAX_LINES lines
            lines = LOG.read_text(encoding="utf-8", errors="replace").splitlines()
            if len(lines) > MAX_LINES:
                tmp = LOG.with_suffix(".tmp")
                tmp.write_text("\n".join(lines[-MAX_LINES:]) + "\n", encoding="utf-8")
                os.replace(tmp, LOG)
    except OSError:
        pass


def add(folder, kind, line, name=None, t=None, dedupe=True):
    """One entry. Returns it, or None when it was a repeat of the same thing a moment ago."""
    if kind not in KINDS or kind == "commit" or not folder:
        return None
    t = float(t or time.time())
    folder = str(folder)[:400]
    e = {"t": round(t, 1), "folder": folder, "name": clip(name or Path(folder).name or folder, 80), "kind": kind, "line": clip(line)}
    k = key(folder)
    with _LOCK:
        _load()
        win = DEDUPE_S.get(kind, 0) if dedupe else 0
        if win:
            for old in reversed(_ITEMS):
                if t - old["t"] > win:
                    break
                if old["kind"] == kind and key(old["folder"]) == k:
                    if kind in ("limit", "near") and old["line"] != e["line"]:
                        continue
                    return None
        _ITEMS.append(e)
    _append_file(e)
    return e


def entries(folder, since=0.0, limit=80):
    k = key(folder)
    with _LOCK:
        _load()
        out = [dict(e) for e in _ITEMS if key(e["folder"]) == k and e["t"] >= since]
    return out[-limit:]


def commits(folder, since):
    """Commits since `since` in an ALLOWED folder: (ok, [{t, kind, line}], need_access). Read-only git, as look() does."""
    import luke_files
    import luke_projects
    try:
        p = Path(str(folder)).resolve()
    except (OSError, ValueError):
        return False, [], ""
    if luke_files.root_of(p) is None or luke_files.in_secret_dir(p) or not p.is_dir():
        return False, [], str(p)
    deadline = time.time() + 8
    ok, inside = luke_projects._git(p, ["rev-parse", "--is-inside-work-tree"], deadline)
    if not ok or inside.strip() != "true":
        return True, [], ""
    ok, top = luke_projects._git(p, ["rev-parse", "--show-toplevel"], deadline)
    scope = [] if ok and top and luke_files.root_of(top) is not None else ["--", "."]
    ok, out = luke_projects._git(p, ["log", "-40", "--no-color", "--no-show-signature", "--since=" + datetime.fromtimestamp(int(since)).strftime("%Y-%m-%d %H:%M:%S"),
                                     "--format=%ct%x09%h%x09%s", *scope], deadline)
    rows = []
    if ok:
        for ln in out.splitlines():
            parts = ln.split("\t", 2)
            if len(parts) == 3 and parts[0].isdigit():
                rows.append({"t": float(parts[0]), "kind": "commit", "line": clip(f"{parts[1]} {parts[2]}"), "name": p.name})
    return ok, rows, ""


def day_start(now=None):
    d = datetime.fromtimestamp(now or time.time())
    return d.replace(hour=0, minute=0, second=0, microsecond=0).timestamp()


def timeline(folder, hours=24.0, today=False):
    """{ok, folder, name, items (oldest first), commits_read, need_access?, said}."""
    now = time.time()
    since = day_start(now) if today else now - max(0.5, min(float(hours or 24), 24 * 14)) * 3600
    items = entries(folder, since)
    cok, crow, need = commits(folder, since)
    items = sorted(items + crow, key=lambda e: e["t"])
    name = Path(str(folder)).name or str(folder)
    res = {"ok": True, "folder": str(folder), "name": name, "since": since, "items": items[-120:], "commits_read": bool(cok)}
    if need:
        res["need_access"] = need
    res["said"] = spoken(name, items, bool(cok), today)
    return res


def _n(n, one, many=None):
    return f"{n} {one if n == 1 else (many or one + 's')}"


def spoken(name, items, commits_read, today=True):
    """A short, true summary for Luke to say. Counts and the latest commit only; never a guess."""
    when = "today" if today else "in the last day"
    c = {k: [e for e in items if e["kind"] == k] for k in KINDS}
    bits = []
    if c["start"]:
        bits.append(_n(len(c["start"]), "session") + " opened")
    if c["turn"]:
        bits.append(_n(len(c["turn"]), "turn") + " finished")
    if c["sent"]:
        bits.append(f"I passed it {_n(len(c['sent']), 'message')}")
    if c["perm"]:
        bits.append(f"you answered {_n(len(c['perm']), 'prompt')} from my window")
    if c["commit"]:
        last = c["commit"][-1]
        subj = last["line"].split(" ", 1)[1] if " " in last["line"] else last["line"]
        bits.append(_n(len(c["commit"]), "commit") + f", the latest “{clip(subj, 70)}” at {datetime.fromtimestamp(last['t']).strftime('%H:%M')}")
    if c["limit"]:
        bits.append("it hit the usage limit at " + datetime.fromtimestamp(c["limit"][-1]["t"]).strftime("%H:%M"))
    if c["end"]:
        bits.append(_n(len(c["end"]), "session") + " ended")
    if not bits:
        line = f"Nothing I saw happened in {name} {when}."
        if not commits_read:
            line = line[:-1] + ", and I can’t read its commits."
        return line
    if len(bits) > 1:
        text = ", ".join(bits[:-1]) + " and " + bits[-1]
    else:
        text = bits[0]
    line = f"{name} {when}: {text}."
    if not commits_read:
        line += " I can’t read its commits."
    return line


# ------------------------------------------------------------------------ from what sessions report (luke_events)
def from_event(ev, state):
    """A hook event that luke_events took (`state` is what it made of it)."""
    try:
        if not isinstance(ev, dict) or not state:
            return
        cwd = ev.get("cwd") if isinstance(ev.get("cwd"), str) else ""
        if not cwd or ev.get("agent_id"):
            return
        import luke_events
        if luke_events.is_own(cwd):
            return
        name = ev.get("hook_event_name")
        if name == "SessionStart" and state == "started":
            src = ev.get("source") if isinstance(ev.get("source"), str) else ""
            add(cwd, "start", {"resume": "Session started (an earlier conversation, resumed)",
                               "clear": "Session started afresh (/clear)"}.get(src, "Session started"))
        elif name == "Stop":
            rec = luke_events.get(str(ev.get("session_id") or "")) or {}
            ran = int(rec.get("ran_s") or 0)
            add(cwd, "turn", "Finished a turn" + (f" after {_dur(ran)}" if ran >= 5 else ""))
        elif name == "StopFailure":
            err = luke_events.clean(ev.get("error"), 40) or "error"
            if err == "rate_limit":
                add(cwd, "limit", "Stopped by the usage limit")
            else:
                add(cwd, "fail", f"A turn ended with an error ({err})")
        elif name == "SessionEnd":
            add(cwd, "end", "Session ended")
    except Exception as e:  # noqa: BLE001
        print(f"timeline: event skipped ({type(e).__name__})")


def _dur(s):
    s = int(s)
    if s < 90:
        return f"{s} s"
    if s < 5400:
        return f"{round(s / 60)} min"
    return f"{s / 3600:.1f} h"
