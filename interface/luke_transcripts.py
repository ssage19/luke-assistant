"""Reading Claude Code's own transcripts for luke_server.py (read-only): the human lines at the end of a
session, its gist, the recent sessions and projects, one session's detail, and the briefing (what happened while you
were away).

Moved out of luke_server.py on 2026-12-17 without change; luke_server re-exports every name here. CLAUDE_PROJECTS and the
tail cache stay in luke_server and are read through SRV, which luke_server sets when it imports this module."""
import json
import re
import time
from pathlib import Path

SRV = None                                   # the luke_server module (set by it when it imports this one)


NOISE = ("[Request interrupted", "Caveat:", "This session is being continued")


def tail_messages(f, nbytes=1_500_000):
    """Human-written user prompts and assistant prose from the tail of a session file, oldest first.

    Skips tool traffic and harness-injected blocks (anything starting with '<'), so what is left
    reads like the conversation: what was asked, and what was reported back.
    """
    try:
        st = f.stat()
        hit = SRV._TAIL_CACHE.get(str(f))
        if hit and hit[0] == st.st_mtime:
            return hit[1]
        with open(f, "rb") as fh:
            fh.seek(max(0, st.st_size - nbytes))
            chunk = fh.read().decode("utf-8", "ignore")
    except OSError:
        return []
    out = []
    for line in chunk.splitlines():
        line = line.strip()
        if not line or line[0] != "{":
            continue
        try:
            j = json.loads(line)
        except ValueError:
            continue
        if j.get("type") not in ("user", "assistant") or j.get("isSidechain") or j.get("isMeta"):
            continue
        c = (j.get("message") or {}).get("content")
        if isinstance(c, str):
            parts = [c]
        elif isinstance(c, list):
            parts = [b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") == "text"]
        else:
            parts = []
        parts = [" ".join(t.split()) for t in parts]
        txt = " ".join(t for t in parts if t and t[0] != "<" and not t.startswith(NOISE))
        if txt:
            out.append({"role": j["type"], "text": txt})
    SRV._TAIL_CACHE[str(f)] = (st.st_mtime, out)
    return out


# A reply like "go ahead" says nothing about what a session is for; look past those for the last real requests.
NOT_A_REQUEST = re.compile(r"^(?:yes|yep|yeah|ok(?:ay)?|go ahead|go for it|continue|proceed|do it|sure|thanks?|thank you|update|status|next|keep going|"
                           r"sounds good|approved?|agreed?|i agree|correct|exactly|no|stop|wait|perfect|great|good)\b[^a-z]{0,3}.{0,48}$", re.I)


def session_gist(msgs):
    """What a session is about, from the recent end of it: the user's last real requests (oldest first), and its latest report.

    A long report is given as its opening and its close, because the conclusion or the question for the user is usually at one end.
    """
    asks = [m["text"] for m in msgs if m["role"] == "user" and len(m["text"]) >= 25 and not NOT_A_REQUEST.match(m["text"])][-3:]
    latest = next((m["text"] for m in reversed(msgs) if m["role"] == "user"), "")
    last = next((m["text"] for m in reversed(msgs) if m["role"] == "assistant"), "")
    report = last if len(last) <= 720 else last[:400] + " […] " + last[-280:]
    return {"asks": [a[:280] for a in asks], "latest": latest[:200], "report": report, "last": last}


def session_cwd(f):
    """The folder a session was started in. It is not always on the first line of the file, so look a little further."""
    try:
        with open(f, "r", encoding="utf-8", errors="ignore") as fh:
            for _ in range(12):
                line = fh.readline()
                if not line:
                    break
                try:
                    cwd = json.loads(line).get("cwd")
                except ValueError:
                    continue
                if cwd:
                    return cwd
    except OSError:
        pass
    return None


def read_sessions(limit=12):
    """Only ACTIVE sessions (touched in the last 90s), described by goal, not by statistics."""
    if not SRV.CLAUDE_PROJECTS.exists():
        return {"sessions": [], "total": 0}
    now = time.time()
    files = []
    for f in SRV.CLAUDE_PROJECTS.glob("*/*.jsonl"):
        try:
            m = f.stat().st_mtime
            if now - m < 90:
                files.append((m, f))
        except OSError:
            pass
    files.sort(key=lambda x: -x[0])
    sess = []
    for mtime, f in files[:limit]:
        cwd = session_cwd(f)
        msgs = tail_messages(f)
        gist = session_gist(msgs)
        goal, last = (gist["asks"][-1] if gist["asks"] else gist["latest"]) or None, gist["report"] or None
        sess.append({"id": f.stem[:8], "project": cwd or f.parent.name.replace("--", ":\\", 1),
                     "age_s": round(now - mtime), "active": True,
                     "subagent": f.parent.name == "subagents" or f.stem.startswith("agent-"),
                     "goal": goal[:240] if goal else None, "asks": gist["asks"], "latest": gist["latest"],
                     "last": {"role": "assistant", "text": last[:720]} if last else None})
    return {"sessions": sess, "total": len(files)}


_PROJ_CACHE = {"t": 0.0, "list": []}


def list_projects():
    """Every project that has a Claude session on disk, with its most recent session (cached 60s)."""
    now = time.time()
    if now - _PROJ_CACHE["t"] < 60:
        return _PROJ_CACHE["list"]
    out = []
    if SRV.CLAUDE_PROJECTS.exists():
        for d in SRV.CLAUDE_PROJECTS.iterdir():
            try:
                files = list(d.glob("*.jsonl")) if d.is_dir() else []
                if not files or d.name == "subagents":
                    continue
                f = max(files, key=lambda x: x.stat().st_mtime)
                cwd = session_cwd(f)
                name = Path(cwd).name if cwd else d.name.split("--", 1)[-1]
                if name:
                    out.append({"name": name, "id": f.stem[:8], "age_s": round(now - f.stat().st_mtime), "cwd": cwd or ""})
            except Exception:
                continue
    _PROJ_CACHE.update(t=now, list=out)
    return out


def session_detail(sid, n=14):
    """The last few exchanges of one session, for a real status summary on request."""
    if not sid or not SRV.CLAUDE_PROJECTS.exists():
        return {"messages": []}
    cands = [f for f in SRV.CLAUDE_PROJECTS.glob("*/*.jsonl") if f.stem.startswith(sid)]
    if not cands:
        return {"messages": []}
    f = max(cands, key=lambda x: x.stat().st_mtime)
    msgs = tail_messages(f)
    out = {"age_s": round(time.time() - f.stat().st_mtime),
           "messages": [{"role": m["role"], "text": m["text"][:600]} for m in msgs[-n:]]}
    last = next((m for m in reversed(msgs) if m["role"] == "assistant"), None)
    if last:
        t = last["text"]
        out["reply"] = t if len(t) <= 2400 else t[:700].rstrip() + " [...] " + t[-1600:].lstrip()
    return out


# ---------------------------------------------------------------- briefing: what happened while you were away
ASKS_YOU = re.compile(r"\?|let me know|should i\b|shall i\b|do you want|would you like|which (one|do you|would you)|your call|"
                      r"please confirm|waiting (on|for) you|needs? you(r)?\b|go-ahead", re.I)


def briefing(hours):
    """Each project's most recent Claude session that was active in the last `hours`, sorted by what needs you first."""
    try:
        hours = max(1.0, min(float(hours or 16), 72.0))
    except ValueError:
        hours = 16.0
    now, items = time.time(), []
    since = now - hours * 3600
    if SRV.CLAUDE_PROJECTS.exists():
        for d in SRV.CLAUDE_PROJECTS.iterdir():
            try:
                files = [f for f in d.glob("*.jsonl") if not f.stem.startswith("agent-")] if d.is_dir() and d.name != "subagents" else []
                if not files:
                    continue
                f = max(files, key=lambda x: x.stat().st_mtime)
                mtime = f.stat().st_mtime
                if mtime < since:
                    continue
                msgs = tail_messages(f)
                if not msgs:
                    continue
                cwd = session_cwd(f)
                gist = session_gist(msgs)
                goal, last = gist["asks"][-1] if gist["asks"] else gist["latest"], gist["last"]
                age = now - mtime
                if age < 300:
                    state = "running"
                elif msgs[-1]["role"] == "assistant" and ASKS_YOU.search(last[-400:]):
                    state = "waiting"
                elif msgs[-1]["role"] == "assistant":
                    state = "finished"
                else:
                    state = "stopped"
                items.append({"name": Path(cwd).name if cwd else d.name.split("--", 1)[-1], "id": f.stem[:8], "state": state,
                              "age_s": round(age), "goal": goal[:300], "asks": gist["asks"], "latest": gist["latest"], "report": gist["report"],
                              "last": last[-500:] if state == "waiting" else last[:500]})
            except Exception:  # noqa: BLE001
                continue
    order = {"waiting": 0, "running": 1, "finished": 2, "stopped": 3}
    items.sort(key=lambda x: (order[x["state"]], x["age_s"]))
    return {"hours": hours, "items": items[:10]}
