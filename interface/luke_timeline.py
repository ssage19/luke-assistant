"""What happened in each project, one line per thing, for its row panel and for "what happened today in X?"; and
(1.3) the action ledger: one line for everything Luke did on the user's behalf, for Today's Record.

Kinds: start, end, turn (a turn finished), sent (a message Luke typed or passed in), perm (a prompt answered from
Luke's window), limit (the usage limit, as Claude Code said it), fail (a turn ended by another error), commit (read
from git when asked for, never stored), act (an action of Luke's: record()), undone (marks an act entry undone).

The ledger (actions()) is every act line, every sent line (action "tell") and every perm line (action "answer"): a
tell is written once, as its sent line, never twice. Act lines may carry no folder (an away switch, a memory); those
with a folder also show in that project's activity.

Kept in memory and in a small log file (logs\\timeline.jsonl). When it is rewritten (every 100 writes) lines older than
KEEP_DAYS are dropped, then it is cut to MAX_LINES lines and MAX_BYTES. Only one clipped line of text is ever kept per
entry: never a whole prompt, reply or command. Commits are read with luke_projects' read-only git, and only in folders
the user has allowed Luke to read. Other processes (luke_guard, the updater's helper) append lines of their own, so
actions() reads the file itself.
"""
import contextlib
import hashlib
import json
import os
import re
import secrets
import threading
import time
from collections import deque
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
LOG = HERE / "logs" / "timeline.jsonl"
_DEFAULT_LOG = LOG
_FILE_ON = [False]                  # the file is written once the server calls enable() (or a test points LOG elsewhere)
KEEP_DAYS = 30                      # in the file
MAX_LINES = 20000
MAX_BYTES = 8_000_000
MAX_MEM = 3000                      # in memory, over every project
LINE_MAX = 140
SAID_MAX = 200
KINDS = ("start", "end", "turn", "sent", "perm", "limit", "near", "fail", "commit", "act", "undone")
ACTIONS = ("tell", "open", "answer", "end", "interrupt", "away", "alias", "rule", "when", "trigger", "task", "remind",
           "memory", "guard", "update", "workbench", "copyback", "schedule", "handoff", "connection")
WHO = ("pc", "phone", "settings", "trigger", "schedule", "system")
RESULTS = ("ok", "failed", "asked", "refused")
UNDO_KINDS = ("rule", "memory", "trigger", "task", "away", "connection")
DEDUPE_S = {"start": 25, "end": 25, "turn": 20, "limit": 600, "near": 1800, "fail": 30}
_LOCK = threading.Lock()
_ITEMS = deque(maxlen=MAX_MEM)
_LOADED = [False]
_WRITES = [0]
_UNDONE = set()                     # ids marked undone by this process (the file holds the rest)
_CACHE = {"key": None, "rows": [], "undone": set()}
_LEDGER = deque(maxlen=MAX_MEM)     # ledger rows while there is no file (the suites)
_CTRL = re.compile(r"[\x00-\x1f\x7f-\x9f]")
_CTX = threading.local()


def key(folder):
    return os.path.normcase(os.path.normpath(str(folder or "").strip())) if folder else ""


def clip(text, n=LINE_MAX):
    s = " ".join(_CTRL.sub(" ", str(text or "")).split()).replace("[[", "[ [").replace("]]", "] ]")
    return s if len(s) <= n else s[: n - 1].rsplit(" ", 1)[0] + "…"


def enable(path=None):
    """Write the log file (luke_server.main). Until then entries are kept in memory only, so the suites that import
    the modules writing here never touch the user's log."""
    global LOG
    if path:
        LOG = Path(path)
    _FILE_ON[0] = True


def file_on():
    return _FILE_ON[0] or LOG != _DEFAULT_LOG


def new_id():
    return "a" + secrets.token_hex(5)


# ------------------------------------------------------------------------ who is acting, and in whose words
@contextlib.contextmanager
def acting(who=None, said=None):
    """Within this block, entries written without who/said take these (luke_brain.act, a phone request, a trigger)."""
    prev = (getattr(_CTX, "who", None), getattr(_CTX, "said", None))
    _CTX.who = who if who in WHO else prev[0]
    _CTX.said = said if said is not None else prev[1]
    try:
        yield
    finally:
        _CTX.who, _CTX.said = prev


def current():
    return getattr(_CTX, "who", None) or "pc", getattr(_CTX, "said", None) or ""


def who_or(default):
    """The acting() person when one is set, else `default` (a connection switched in Settings: "settings")."""
    w = getattr(_CTX, "who", None)
    return w if w in WHO else default


def carry(fn):
    """fn wrapped so that a thread it runs in acts for the same person, in the same words, as the caller."""
    who, said = getattr(_CTX, "who", None), getattr(_CTX, "said", None)

    def run(*a, **kw):
        with acting(who, said):
            return fn(*a, **kw)
    return run


def _who(who):
    w = who if who is not None else getattr(_CTX, "who", None)
    return w if w in WHO else "pc"


def _said(said):
    s = said if said is not None else getattr(_CTX, "said", None)
    return clip(s or "", SAID_MAX)


# ------------------------------------------------------------------------ the file
def _tail_lines(path, max_bytes=MAX_BYTES):
    with open(path, "rb") as f:
        f.seek(0, 2)
        size = f.tell()
        f.seek(max(0, size - max_bytes))
        data = f.read()
    lines = data.decode("utf-8", "replace").splitlines()
    if size > max_bytes and lines:
        lines = lines[1:]                     # the first one was cut
    return lines


def _old_id(e):
    return "a" + hashlib.sha1(f"{e.get('t')}|{e.get('kind')}|{e.get('folder')}|{e.get('line')}".encode("utf-8", "replace")).hexdigest()[:10]


def _load():
    if _LOADED[0]:
        return
    _LOADED[0] = True
    if not file_on():
        return
    try:
        lines = _tail_lines(LOG)[-MAX_LINES:]
    except OSError:
        return
    for ln in lines:
        try:
            e = json.loads(ln)
        except ValueError:
            continue
        if not isinstance(e, dict):
            continue
        if e.get("kind") == "undone":
            _UNDONE.add(str(e.get("ref") or ""))
            continue
        if e.get("kind") in KINDS and (e.get("folder") or e.get("kind") == "act"):
            _ITEMS.append(_mem(e))


def _line_of(e):
    """An entry's line. The away guard before 1.3.1 could take a quoted value ("PASS='…' psql") for the program's name:
    in its lines a name that is not a known program is not shown."""
    line = clip(e.get("line"))
    if e.get("action") == "guard" and "“" in line and "”" in line:
        a, rest = line.split("“", 1)
        name, b = rest.split("”", 1)
        try:
            import luke_guard
            name = luke_guard.known(name)
        except Exception:  # noqa: BLE001
            name = "a command"
        line = f"{a}“{name}”{b}"
    return line


def _mem(e):
    out = {"t": float(e.get("t") or 0), "folder": str(e.get("folder") or "")[:400], "name": clip(e.get("name"), 80),
           "kind": e["kind"], "line": _line_of(e), "id": str(e.get("id") or _old_id(e))[:12]}
    if e["kind"] == "act":
        out["action"] = str(e.get("action") or "")[:20]
    return out


def _rewrite():
    """Lines older than KEEP_DAYS dropped, then at most MAX_LINES lines and MAX_BYTES. Never raises."""
    try:
        lines = LOG.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return
    cut = time.time() - KEEP_DAYS * 86400
    keep = []
    for ln in lines:
        try:
            t = float((json.loads(ln) or {}).get("t") or 0)
        except (ValueError, AttributeError, TypeError):
            continue
        if t >= cut:
            keep.append(ln)
    keep = keep[-MAX_LINES:]
    size = sum(len(x.encode("utf-8")) + 1 for x in keep)
    i = 0
    while size > MAX_BYTES and i < len(keep):
        size -= len(keep[i].encode("utf-8")) + 1
        i += 1
    keep = keep[i:]
    if len(keep) == len(lines):
        return
    try:
        tmp = LOG.with_suffix(".tmp")
        tmp.write_text("\n".join(keep) + ("\n" if keep else ""), encoding="utf-8")
        os.replace(tmp, LOG)
    except OSError:
        pass


def _append_file(e):
    if e.get("kind") in ("act", "sent", "perm"):
        _LEDGER.append(e)
    if not file_on():
        return
    try:
        LOG.parent.mkdir(exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
        _WRITES[0] += 1
        if _WRITES[0] % 100 == 0:                     # now and then: drop old lines, keep it small
            _rewrite()
    except OSError:
        pass


def add(folder, kind, line, name=None, t=None, dedupe=True, who=None, said=None):
    """One entry. Returns it, or None when it was a repeat of the same thing a moment ago. who/said (optional, else the
    acting() context): who asked for it and in what words, for the ledger (a sent line is the ledger's "tell")."""
    if kind not in KINDS or kind in ("commit", "act", "undone") or not folder:
        return None
    t = float(t or time.time())
    folder = str(folder)[:400]
    e = {"t": round(t, 1), "folder": folder, "name": clip(name or Path(folder).name or folder, 80), "kind": kind,
         "line": clip(line), "id": new_id()}
    if kind in ("sent", "perm"):
        e["who"] = _who(who)
        s = _said(said)
        if s:
            e["said"] = s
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
        _ITEMS.append(_mem(e))
    _append_file(e)
    return e


def entries(folder, since=0.0, limit=80):
    k = key(folder)
    with _LOCK:
        _load()
        out = [dict(e) for e in _ITEMS if e["folder"] and key(e["folder"]) == k and e["t"] >= since]
    return out[-limit:]


# ------------------------------------------------------------------------ the action ledger (1.3)
def _undo_ok(undo):
    if not isinstance(undo, dict) or undo.get("kind") not in UNDO_KINDS:
        return None
    ref = str(undo.get("ref") or "")
    if not ref or len(ref) > 2000:
        return None
    return {"kind": undo["kind"], "ref": ref}


def record(action, line, who=None, said=None, folder="", name="", result="ok", undo=None, ref=""):
    """One thing Luke did (or was asked to do and did not). -> the entry, or None when `action` is not a known one.
    Never raises."""
    try:
        if action not in ACTIONS:
            return None
        folder = str(folder or "")[:400]
        e = {"id": new_id(), "t": round(time.time(), 1), "kind": "act", "action": action, "line": clip(line),
             "who": _who(who), "said": _said(said), "folder": folder,
             "name": clip(name or (Path(folder).name if folder else ""), 80),
             "result": result if result in RESULTS else "ok", "undo": _undo_ok(undo), "undone": False}
        if ref:
            e["ref"] = clip(ref, 80)
        with _LOCK:
            _load()
            _ITEMS.append(_mem(e))
        _append_file(e)
        return e
    except Exception:  # noqa: BLE001  (the record must never cost the action)
        return None


def _parse_file():
    """Every ledger row in the file (cached while the file is unchanged): (rows oldest first, undone ids)."""
    if not file_on():
        rows = [_ledger_row(e) for e in _LEDGER]
        return rows, set()
    try:
        st = LOG.stat()
        ck = (str(LOG), st.st_size, st.st_mtime_ns)
    except OSError:
        return [], set()
    if _CACHE["key"] == ck:
        return _CACHE["rows"], _CACHE["undone"]
    rows, undone = [], set()
    try:
        lines = _tail_lines(LOG)
    except OSError:
        return [], set()
    for ln in lines:
        try:
            e = json.loads(ln)
        except ValueError:
            continue
        if not isinstance(e, dict):
            continue
        k = e.get("kind")
        if k == "undone":
            undone.add(str(e.get("ref") or ""))
        elif k in ("act", "sent", "perm"):
            rows.append(_ledger_row(e))
    _CACHE.update(key=ck, rows=rows, undone=undone)
    return rows, undone


def _ledger_row(e):
    k = e.get("kind")
    action = str(e.get("action") or "") if k == "act" else ("tell" if k == "sent" else "answer")
    undo = _undo_ok(e.get("undo")) if k == "act" else None
    return {"id": str(e.get("id") or _old_id(e))[:12], "t": float(e.get("t") or 0), "kind": "act",
            "action": action if action in ACTIONS else "update", "line": _line_of(e),
            "who": e.get("who") if e.get("who") in WHO else ("system" if action in ("guard", "update") else "pc"),
            "said": clip(e.get("said") or "", SAID_MAX), "folder": str(e.get("folder") or "")[:400],
            "name": clip(e.get("name"), 80), "result": e.get("result") if e.get("result") in RESULTS else "ok",
            "undo": undo, "undone": False, **({"ref": clip(e["ref"], 80)} if e.get("ref") else {})}


def actions(since=0, limit=200):
    """The ledger, newest first: [entry] with `undone` merged in."""
    with _LOCK:
        rows, undone = _parse_file()
        mine = set(_UNDONE)
    out = []
    for r in reversed(rows):
        if r["t"] < since:
            continue
        out.append(dict(r, undone=r["id"] in undone or r["id"] in mine))
        if len(out) >= max(1, int(limit)):
            break
    return out


def get(entry_id):
    """One ledger entry by its id (the last 30 days), or None."""
    for r in actions(0, MAX_LINES):
        if r["id"] == entry_id:
            return r
    return None


def mark_undone(entry_id):
    """Mark one entry undone (a line in the file). -> True when it was not marked before."""
    entry_id = str(entry_id or "")[:12]
    if not entry_id:
        return False
    with _LOCK:
        _load()
        if entry_id in _UNDONE:
            return False
        _UNDONE.add(entry_id)
    _append_file({"t": round(time.time(), 1), "kind": "undone", "ref": entry_id})
    return True


def mark_undone_ref(kind, ref):
    """Something was undone another way (a quiet line's Undo, ✕ in Settings): the entries whose undo it was are marked.
    -> how many. Never raises."""
    try:
        n = 0
        for r in actions(0, MAX_LINES):
            u = r.get("undo") or {}
            if u.get("kind") == kind and u.get("ref") == str(ref) and not r["undone"]:
                n += bool(mark_undone(r["id"]))
        return n
    except Exception:  # noqa: BLE001
        return 0


# ------------------------------------------------------------------------ commits and a project's day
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
    """A short, true summary for Luke to say. Counts and the latest commit only; never a guess. Act entries are left
    out (a tell is counted once, as its sent line)."""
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
