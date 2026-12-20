"""Which conversation Luke reopens in a project, and how.

When the user asks Luke to tell a project something and no session there is linked to him, Luke opens one himself.
This module decides WHAT is opened, from what is on this PC and nothing else:

  resume   the conversation is closed: it is reopened by its own id (claude --resume <id>), with all it knew
  fork     the conversation is open in a window Luke cannot reach: a linked COPY is opened
           (claude --resume <id> --fork-session). Claude Code's documentation: two windows on one conversation
           write to one transcript and messages can go missing; --fork-session is what it gives for that.
  linked   that very conversation is already linked to Luke: nothing is opened
  new      there is no conversation to reopen in that folder, or a new one was asked for

It never uses "claude --continue": that reopens "the most recent conversation in the folder", which can be a
different one from the one the board shows (an empty window that was opened and closed, a second conversation).

Read here: the names, sizes and times of the transcripts in ~/.claude/projects, the first and last part of each
(to see where it was started, how, and whether anything was said in it), and the list of open sessions Claude Code
keeps in ~/.claude/sessions/<pid>.json (process id, conversation id, folder). Nothing else in ~/.claude is opened:
never a .key file, never the sign-in. Nothing is written.
"""
import json
import os
import re
import time
from pathlib import Path

PROJECTS_DIR = None                 # None: ~/.claude/projects. Tests point these at folders of their own.
LIVE_DIR = None                     # None: ~/.claude/sessions
HEAD_BYTES = 262144                 # how much of each end of a transcript is looked at (they can be gigabytes)
WRITING_S = 30                      # a transcript written this recently has a window open on it, whatever the list says
UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)
_ENTRY = re.compile(rb'"entrypoint"\s*:\s*"([^"]{1,40})"')
_CWD = re.compile(rb'"cwd"\s*:\s*("(?:[^"\\]|\\.){1,600}")')
_SAID = re.compile(rb'"type"\s*:\s*"assistant"')
_ASKED = re.compile(rb'"type"\s*:\s*"user"')


def _projects():
    return Path(PROJECTS_DIR) if PROJECTS_DIR else Path.home() / ".claude" / "projects"


def _live_dir():
    return Path(LIVE_DIR) if LIVE_DIR else Path.home() / ".claude" / "sessions"


def _normf(p):
    try:
        return os.path.normcase(os.path.normpath(str(p))).rstrip("\\/")
    except Exception:  # noqa: BLE001
        return ""


def same_folder(a, b):
    return bool(a and b) and _normf(a) == _normf(b)


def encode(folder):
    """The name Claude Code gives a folder's transcripts directory: every character that is not a letter or a digit
    becomes "-" (D:\\The Anchored -> D--The-Anchored)."""
    return re.sub(r"[^A-Za-z0-9]", "-", str(folder).rstrip("\\/"))


def describe(f):
    """One transcript: {id, path, mtime, size, cwd, headless, said}. `said` is False for a window that was opened
    and closed with nothing in it; `headless` is True for a run made with "claude -p" or the Agent SDK."""
    f = Path(f)
    st = f.stat()
    with open(f, "rb") as fh:
        head = fh.read(HEAD_BYTES)
        tail = b""
        if st.st_size > HEAD_BYTES:
            fh.seek(max(HEAD_BYTES, st.st_size - HEAD_BYTES))
            tail = fh.read(HEAD_BYTES)
    both = head + b"\n" + tail
    m = _ENTRY.search(head) or _ENTRY.search(tail)
    entry = m.group(1).decode("ascii", "ignore").lower() if m else ""
    cwd = ""
    m = _CWD.search(head) or _CWD.search(tail)
    if m:
        try:
            cwd = json.loads(m.group(1).decode("utf-8", "ignore"))
        except ValueError:
            cwd = ""
    return {"id": f.stem, "path": str(f), "mtime": st.st_mtime, "size": st.st_size, "cwd": cwd,
            "headless": entry.startswith("sdk") or b'"promptSource":"sdk"' in head,
            "said": bool(_SAID.search(both)) and bool(_ASKED.search(both))}


def conversations(folder):
    """Every conversation saved for exactly this folder, newest first. Helper transcripts are not conversations."""
    out, root, want = [], _projects(), encode(folder).lower()
    try:
        dirs = [d for d in root.iterdir() if d.is_dir() and d.name.lower() == want]
    except OSError:
        return out
    for d in dirs:
        try:
            files = list(d.glob("*.jsonl"))
        except OSError:
            continue
        for f in files:
            if not UUID_RE.match(f.stem):
                continue                                 # agent-*.jsonl and anything else that is not a conversation
            try:
                c = describe(f)
            except OSError:
                continue
            if c["cwd"] and not same_folder(c["cwd"], folder):
                continue                                 # two folders can share an encoded name ("a b" and "a-b")
            out.append(c)
    out.sort(key=lambda c: -c["mtime"])
    return out


def _pid_alive(pid):
    """Is that process still there, and is it Claude Code? None when it cannot be told."""
    try:
        import psutil
    except Exception:  # noqa: BLE001
        return None
    try:
        p = psutil.Process(int(pid))
        n = (p.name() or "").lower()
        return n.startswith("claude") or n.startswith("node") or n.startswith("bun")
    except psutil.NoSuchProcess:
        return False
    except Exception:  # noqa: BLE001
        return None


def live(pid_alive=None):
    """The sessions Claude Code says are open: [{pid, session, cwd, kind, status}], or None when its list cannot be
    read at all (then nothing is concluded from it). An entry whose process has gone is left out."""
    d = _live_dir()
    try:
        files = [f for f in d.iterdir() if f.suffix == ".json" and f.stem.isdigit()]
    except OSError:
        return None
    alive = pid_alive or _pid_alive
    out = []
    for f in files:
        try:
            if f.stat().st_size > 65536:
                continue
            row = json.loads(f.read_text(encoding="utf-8", errors="ignore"))
        except (OSError, ValueError):
            continue
        if not isinstance(row, dict):
            continue
        pid, sid = row.get("pid"), str(row.get("sessionId") or "")
        if not isinstance(pid, int) or not UUID_RE.match(sid):
            continue
        if alive(pid) is False:
            continue
        out.append({"pid": pid, "session": sid.lower(), "cwd": str(row.get("cwd") or ""),
                    "kind": str(row.get("kind") or ""), "status": str(row.get("status") or "")})
    return out


def session_of_pid(pid, rows=None):
    """The conversation a Claude Code process has open, "" when unknown."""
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return ""
    for r in (live() if rows is None else rows) or []:
        if r["pid"] == pid:
            return r["session"]
    return ""


def _find(convs, want):
    """The conversation meant by an id or the first eight characters of one; None unless exactly one fits."""
    want = str(want or "").strip().lower()
    if not re.match(r"^[0-9a-f-]{8,36}$", want):
        return None
    hits = [c for c in convs if c["id"].lower() == want] or [c for c in convs if c["id"].lower().startswith(want)]
    return hits[0] if len(hits) == 1 else None


def plan(folder, want="", fresh=False, linked_pids=(), ended=(), reported=(), now=None, rows=None, convs=None):
    """What to open in `folder`. -> {mode, session, why, open, pid, sure, headless, age_s, count}

    want: the conversation the board row shows (its id, or the first eight characters). fresh: a new conversation
    was asked for. linked_pids: Claude Code processes that already have Luke's channel. ended / reported: ids of
    conversations whose window has told Luke it closed / has reported anything at all (luke_events).
    """
    now = time.time() if now is None else now
    res = {"mode": "new", "session": "", "why": "asked" if fresh else "none", "open": False, "pid": 0, "sure": False,
           "headless": False, "age_s": None, "count": 0}
    if fresh:
        return res
    convs = conversations(folder) if convs is None else convs
    res["count"] = len(convs)
    real = [c for c in convs if c["said"]]
    pick, why = None, ""
    named = _find(convs, want)
    if named and named["said"] and not named["headless"]:
        pick, why = named, "row"                                   # the one the board row is about
    if not pick:
        pick = next((c for c in real if not c["headless"]), None)  # the newest real conversation held in a window
        why = "latest" if pick else ""
    if not pick:
        pick = next(iter(real), None)                              # only "claude -p" runs: better than nothing known
        why = "headless" if pick else ""
    if not pick:
        return res                                                 # nothing was ever said here: a new conversation
    sid = pick["id"].lower()
    rows = live() if rows is None else rows
    mine = [r for r in (rows or []) if r["session"] == sid]
    is_open, sure, pid = bool(mine), bool(mine), (mine[0]["pid"] if mine else 0)
    if not is_open and now - pick["mtime"] < WRITING_S and sid not in {str(e).lower() for e in ended}:
        is_open = True                                             # something is writing it this very moment
    if not is_open and rows is None and sid in {str(e).lower() for e in reported} and sid not in {str(e).lower() for e in ended}:
        is_open = True                                             # Claude Code's own list is unreadable: believe the window's reports
    res.update(session=pick["id"], why=why, open=is_open, pid=pid, sure=sure, headless=pick["headless"],
               age_s=round(max(0.0, now - pick["mtime"])))
    if is_open and pid and pid in {int(p) for p in linked_pids if str(p).isdigit()}:
        res["mode"] = "linked"
    elif is_open:
        res["mode"] = "fork"
    else:
        res["mode"] = "resume"
    return res


def launch_args(p, preset=None):
    """The arguments claude_luke.ps1 is given for a plan, and the project's preset flags (luke_presets.flag_args:
    --model/--effort/--permission-mode, values from fixed lists only; checked here again before they are used)."""
    import luke_presets
    extra = luke_presets.flag_args(preset) if preset else []
    if p["mode"] == "resume" and UUID_RE.match(p["session"]):
        return ["--resume", p["session"]] + extra
    if p["mode"] == "fork" and UUID_RE.match(p["session"]):
        return ["--resume", p["session"], "--fork-session"] + extra
    return extra
