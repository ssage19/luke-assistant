"""What left this PC (1.3): one line for every request whose words went to a model service, for Today's Record.

Only counts, names and ids are kept, never content: the purpose ("reply", "brief"…), the provider and model, which
connections were read for it (sources) and the ids of the items they gave (items, at most 40), how many characters
were sent, whether the profile went with it, and which connections were held back because they are set to never leave
this PC (withheld). A request that stays on this PC (a local model, a server on 127.0.0.1) is not written at all.

Append-only file logs\\egress.jsonl (also appended to by the MCP server Claude Code runs, `luke_connect.py mcp`, a
process of its own: each line is written with one O_APPEND write). Lines older than KEEP_DAYS are dropped when the file
is rewritten (every 200 writes of this process). The file can be pointed elsewhere with LUKE_EGRESS_LOG (tests, and
the MCP server is handed the server's path).
"""
import json
import os
import re
import secrets
import threading
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
LOG = Path(os.environ.get("LUKE_EGRESS_LOG") or HERE / "logs" / "egress.jsonl")
_DEFAULT_LOG = HERE / "logs" / "egress.jsonl"
_FILE_ON = [False]                  # written once the server calls enable() (or LOG points elsewhere: tests, the MCP server)
_MEM = []                           # entries while there is no file (the suites), newest last


def enable(path=None):
    global LOG
    if path:
        LOG = Path(path)
    _FILE_ON[0] = True


def file_on():
    return _FILE_ON[0] or LOG != _DEFAULT_LOG
KEEP_DAYS = 30
MAX_LINES = 20000
MAX_ITEMS = 40
PURPOSES = ("reply", "phone_reply", "brief", "tools", "board_summary", "learn", "condition", "gist", "summary",
            "schedule_summary")
ORIGINS = ("pc", "phone", "system")
_LOCK = threading.Lock()
_WRITES = [0]
_ID = re.compile(r"[^\w:.@/ -]")


def _name(s, n=60):
    return _ID.sub("", " ".join(str(s or "").split()))[:n]


def leaves(provider):
    try:
        import luke_providers
        return bool(luke_providers.leaves_pc(provider))
    except Exception:  # noqa: BLE001
        return provider != "local"


def claude_provider():
    """The provider a direct Claude call (board summaries, learning, checks) goes through: the Claude one in use."""
    try:
        import luke_prefs
        p = luke_prefs.get("provider")
        return p if p in ("claude_code", "anthropic_api") else "claude_code"
    except Exception:  # noqa: BLE001
        return "claude_code"


def chars_of(messages):
    n = 0
    for m in messages or []:
        c = m.get("content") if isinstance(m, dict) else None
        if isinstance(c, str):
            n += len(c)
        elif isinstance(c, list):
            n += sum(len(str(x.get("text") or "")) for x in c if isinstance(x, dict))
    return n


def record(purpose, provider, *, model="", origin="pc", chars=0, sources=(), items=(), profile=False, withheld=()):
    """-> the entry written, or None when the words stay on this PC (or the purpose is unknown). Never raises."""
    try:
        if purpose not in PURPOSES or not leaves(provider):
            return None
        e = {"id": "x" + secrets.token_hex(5), "t": round(time.time(), 1), "purpose": purpose, "provider": _name(provider, 40),
             "model": _name(model, 60), "origin": origin if origin in ORIGINS else "pc",
             "sources": [_name(s) for s in [*(sources or ())][:12] if _name(s)],
             "items": [_name(i, 160) for i in [*(items or ())][:MAX_ITEMS] if _name(i, 160)],
             "chars": max(0, int(chars or 0)), "profile": bool(profile),
             "withheld": [_name(s) for s in [*(withheld or ())][:12] if _name(s)]}
        _append(e)
        return e
    except Exception:  # noqa: BLE001
        return None


def _append(e):
    line = (json.dumps(e, ensure_ascii=False) + "\n").encode("utf-8")
    if not file_on():
        with _LOCK:
            _MEM.append(e)
            del _MEM[:-2000]
        return
    with _LOCK:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(str(LOG), os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_BINARY", 0), 0o600)
        try:
            os.write(fd, line)
        finally:
            os.close(fd)
        _WRITES[0] += 1
        if _WRITES[0] % 200 == 0:
            _rewrite()


def _rewrite():
    try:
        lines = LOG.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return
    cut = time.time() - KEEP_DAYS * 86400
    keep = []
    for ln in lines:
        try:
            if float((json.loads(ln) or {}).get("t") or 0) >= cut:
                keep.append(ln)
        except (ValueError, AttributeError, TypeError):
            continue
    keep = keep[-MAX_LINES:]
    if len(keep) == len(lines):
        return
    try:
        tmp = LOG.with_suffix(".tmp")
        tmp.write_text("\n".join(keep) + ("\n" if keep else ""), encoding="utf-8")
        os.replace(tmp, LOG)
    except OSError:
        pass


def list(since=0, limit=200):  # noqa: A001  (the contract's name)
    """Entries newest first."""
    if not file_on():
        with _LOCK:
            rows = [e for e in reversed(_MEM) if float(e.get("t") or 0) >= since]
        return rows[:max(1, int(limit))]
    try:
        with open(LOG, "rb") as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - 8_000_000))
            lines = f.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return []
    out = []
    for ln in reversed(lines):
        try:
            e = json.loads(ln)
        except ValueError:
            continue
        if not isinstance(e, dict) or e.get("purpose") not in PURPOSES:
            continue
        if float(e.get("t") or 0) < since:
            break
        out.append(e)
        if len(out) >= max(1, int(limit)):
            break
    return out


def day_start(now=None):
    d = datetime.fromtimestamp(now or time.time())
    return d.replace(hour=0, minute=0, second=0, microsecond=0).timestamp()


def today_summary(now=None):
    """{"sent": n, "left_pc": bool, "since_hm": "08:12" | "", "by_purpose": {purpose: n}}: today's requests."""
    now = now or time.time()
    rows = list(day_start(now), 100000)
    by = {}
    for e in rows:
        by[e["purpose"]] = by.get(e["purpose"], 0) + 1
    first = min((float(e.get("t") or 0) for e in rows), default=0)
    return {"sent": len(rows), "left_pc": bool(rows), "since_hm": time.strftime("%H:%M", time.localtime(first)) if first else "",
            "by_purpose": by}


def counts(days, now=None):
    """{purpose: n} over the last `days` days (doctor's report)."""
    now = now or time.time()
    by = {}
    for e in list(now - days * 86400, 100000):
        by[e["purpose"]] = by.get(e["purpose"], 0) + 1
    return by


def allowed(conn, provider):
    """May this connection be read for a request to `provider`? A connection set to never leave this PC is read only
    when the words stay here."""
    pol = (conn or {}).get("policy") if isinstance(conn, dict) else None
    return pol != "never" or not leaves(provider)
