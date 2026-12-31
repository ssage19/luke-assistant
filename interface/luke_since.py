"""Since you left (1.3.1, roadmap item 23): what happened between the user's last activity before an overnight gap and
his return, for the day's first brief and a section of Today.

    left(times, now) -> (left_t, back_t): the user's last activity before the latest gap, and the first activity after
        it (or `now` when he has not said anything since). A gap is GAP_S (6 h) or more between two of his turns, or a
        new calendar day with at least DAY_GAP_S (1 h) between them. Only gaps that end today count; none = (0, 0).
    block(now) -> {key, left_t, back_t, when, items, acked} or None. Items, one per project or record line, with ids:
        {id, kind (stalled | finished | worked | did), name, project_id, line, asked, text, t, hm}. `text` is the
        sentence for the brief, written here; the model may only word it (luke_today checks numbers and times).
    ack(key) / acked(key): the block was said; it is never put into a brief again (the Today section still shows it).

Facts come from code only: the user's turn times (logs\\turns.jsonl: when, never what), the timeline (luke_timeline:
turns finished, the usage limit, errors, the last message passed to each project, things done for him by a trigger or
a scheduled run), and the board (finished and stalled rows). Nothing from a connection, so the brief's policy-"never"
rule has nothing to hold back here; the block still goes through luke_today.brief like every other fact.

State: interface\\luke_since.json (git-ignored; acked keys), memory only until enable() (luke_today.enable calls it).
"""
import datetime as dt
import json
import threading
import time
from pathlib import Path

import luke_persist

GAP_S = 6 * 3600              # a pause this long is "you left"
DAY_GAP_S = 3600              # a new calendar day counts as leaving only after a pause this long
MAX_BACK_S = 3 * 86400        # how far back his last activity is looked for
MAX_PROJECTS = 4
MAX_DID = 2
ASK_MAX = 80
TAIL_BYTES = 2_000_000

HERE = Path(__file__).resolve().parent
_LOCK = threading.RLock()
_D = {"acked": {}}
_HOOK = {"turns": None, "board": None}     # tests: () -> [turn times], () -> [board rows]
_TCACHE = {}                  # file name -> ((path, size, mtime), [turn times])


def _snapshot():
    with _LOCK:
        return {"v": 1, "acked": dict(_D["acked"])}


_STORE = luke_persist.Store("since", _snapshot)


def enable(path):
    data = _STORE.enable(path)
    with _LOCK:
        if isinstance(data, dict) and isinstance(data.get("acked"), dict):
            _D["acked"] = {str(k): float(v) for k, v in data["acked"].items() if isinstance(v, (int, float))}
    return True


def disable():
    """For tests: memory only, empty."""
    _STORE.disable()
    with _LOCK:
        _D["acked"] = {}
        _TCACHE.clear()


def log(msg):
    try:
        import luke_phone
        luke_phone.log("since: " + msg)
    except Exception:  # noqa: BLE001
        pass


# ---------------------------------------------------------------- when he left
def _day(t):
    return dt.datetime.fromtimestamp(t).date()


def _gap(a, b):
    return b - a >= GAP_S or (_day(a) != _day(b) and b - a >= DAY_GAP_S)


def left(times, now):
    """-> (left_t, back_t), or (0.0, 0.0) when no gap ends today."""
    ts = sorted(float(t) for t in times if now - MAX_BACK_S <= float(t) <= now)
    if not ts:
        return 0.0, 0.0
    seq = ts + [now]
    for i in range(len(ts) - 1, -1, -1):
        a, b = seq[i], seq[i + 1]
        if _gap(a, b):
            return (a, b) if _day(b) == _day(now) else (0.0, 0.0)
    return 0.0, 0.0


def _turn_times():
    """When the user said something (PC or phone), from the turn record: times only. Cached while the file is unchanged."""
    fn = _HOOK.get("turns")
    if fn is not None:
        return list(fn())
    if _STORE.path is None:                   # not under the real server (the suites): never the user's own record
        return []
    out = []
    for f in (HERE / "logs" / "turns.1.jsonl", HERE / "logs" / "turns.jsonl"):
        try:
            st = f.stat()
        except OSError:
            continue
        ck = (str(f), st.st_size, st.st_mtime_ns)
        with _LOCK:
            hit = _TCACHE.get(f.name)
        if hit and hit[0] == ck:
            out += hit[1]
            continue
        times = []
        try:
            with open(f, "rb") as fh:
                fh.seek(max(0, st.st_size - TAIL_BYTES))
                lines = fh.read().decode("utf-8", "replace").splitlines()
            for ln in lines:
                try:
                    d = json.loads(ln)
                except ValueError:
                    continue
                if isinstance(d, dict) and (d.get("said") or d.get("heard")) and isinstance(d.get("t"), (int, float)):
                    times.append(float(d["t"]))      # a turn the page worded itself (a greeting) is not his activity
        except OSError:
            continue
        with _LOCK:
            _TCACHE[f.name] = (ck, times)
        out += times
    return out


def _board():
    fn = _HOOK.get("board")
    if fn is not None:
        return list(fn())
    import luke_phone
    return list(luke_phone._board_raw() or [])


# ---------------------------------------------------------------- the words
def _hm(t):
    return time.strftime("%H:%M", time.localtime(t)) if t else ""


def when_words(left_t, back_t):
    """'last night' | 'yesterday' | 'this morning' | 'on Friday' … (no numbers: the brief's check counts them)."""
    a, b = dt.datetime.fromtimestamp(left_t), dt.datetime.fromtimestamp(back_t)
    days = (b.date() - a.date()).days
    if days == 0:
        if a.hour < 5:
            return "last night"
        return "this morning" if a.hour < 12 else "this afternoon" if a.hour < 17 else "this evening"
    if days == 1:
        return "last night" if a.hour >= 17 else "yesterday"
    return "on " + a.strftime("%A")


def _clip(s, n):
    s = " ".join(str(s or "").split()).replace("[[", "[ [").replace("]]", "] ]")
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def _stopped_by(code):
    try:
        import luke_projects
        return luke_projects._STOPPED_BY.get(code, "")
    except Exception:  # noqa: BLE001
        return ""


def _project(row, left_t, back_t, now):
    """One board row -> an item, or None when nothing happened there while he was away."""
    import luke_timeline
    folder, name = row.get("folder") or "", row.get("name") or ""
    if not folder or not name:
        return None
    try:
        ents = luke_timeline.entries(folder, now - MAX_BACK_S, limit=400)
    except Exception:  # noqa: BLE001
        ents = []
    inside = [e for e in ents if left_t < e["t"] <= back_t]
    turns = [e for e in inside if e["kind"] == "turn"]
    limits = [e for e in inside if e["kind"] == "limit"]
    fails = [e for e in inside if e["kind"] == "fail"]
    sent = [e for e in ents if e["kind"] == "sent" and e["t"] <= back_t]
    asked = _clip(sent[-1]["line"], ASK_MAX) if sent else ""
    state = row.get("state") or ""
    last_t = now - float(row.get("age_s") or 0) if isinstance(row.get("age_s"), (int, float)) else 0.0
    fin = row.get("finished") if isinstance(row.get("finished"), dict) else None
    fin_t = now - float(fin.get("age_s") or 0) if fin else 0.0
    kind, t, line = "", 0.0, ""
    if state == "stalled" and left_t < last_t <= back_t + 60:
        why = _stopped_by(row.get("stopped_by") or "") or ("the usage limit" if limits else "")
        kind, t = "stalled", last_t
        line = f"stopped partway at {_hm(t)}" + (f", stopped by {why}" if why else "")
    elif limits:
        kind, t = "stalled", limits[-1]["t"]
        line = f"hit the usage limit at {_hm(t)}"
    elif fails and (not turns or fails[-1]["t"] >= turns[-1]["t"]):
        kind, t = "stalled", fails[-1]["t"]
        line = f"a turn ended with an error at {_hm(t)}"
    elif state == "done" and fin and left_t < fin_t <= back_t + 60:
        kind, t = "finished", fin_t
        line = f"finished at {_hm(t)}"
    elif turns:
        kind, t = ("finished" if state == "done" else "worked"), turns[-1]["t"]
        line = f"finished a turn at {_hm(t)}" if len(turns) == 1 else f"finished {len(turns)} turns, the last at {_hm(t)}"
    if not kind:
        return None
    if kind == "finished" and len(turns) > 1 and "turns" not in line:
        line += f" after {len(turns)} turns"
    pid = str(row.get("id") or "")[:12]
    text = f"{name} {line}."
    if asked:
        text = f"{name}, where you'd asked “{asked.rstrip('.')}”, {line}."
    return {"id": f"s:p:{pid or name}", "kind": kind, "name": name, "project_id": pid, "line": line[0].upper() + line[1:],
            "asked": asked, "text": text, "t": round(t, 1), "hm": _hm(t), "must": kind == "stalled"}


def _did(left_t, back_t):
    """Things Luke did for him while he was away (a chained instruction, a scheduled run's own lines are in Today's
    results already)."""
    try:
        import luke_timeline
        rows = luke_timeline.actions(left_t, 200)
    except Exception:  # noqa: BLE001
        return []
    out = []
    for r in reversed(rows):                        # oldest first
        if r["t"] > back_t or r.get("who") != "trigger" or r.get("result") != "ok" or r.get("undone"):
            continue
        line = _clip(r.get("line"), 100).rstrip(".")
        if not line:
            continue
        out.append({"id": "s:a:" + str(r.get("id") or "")[:12], "kind": "did", "name": r.get("name") or "",
                    "project_id": "", "line": line, "asked": "", "t": r["t"], "hm": _hm(r["t"]),
                    "text": f"At {_hm(r['t'])}, as you'd asked: {line}.", "must": False})
    return out[-MAX_DID:]


def block(now=None):
    """The "since you left" block for the day, or None (no gap ending today)."""
    now = time.time() if now is None else float(now)
    try:
        lt, bt = left(_turn_times(), now)
    except Exception as e:  # noqa: BLE001
        log(f"turns: {type(e).__name__}")
        return None
    if not lt:
        return None
    try:
        rows = _board()
    except Exception as e:  # noqa: BLE001
        log(f"board: {type(e).__name__}")
        rows = []
    items = []
    for r in rows:
        try:
            it = _project(r, lt, bt, now)
        except Exception as e:  # noqa: BLE001
            log(f"project: {type(e).__name__}")
            it = None
        if it:
            items.append(it)
    order = {"stalled": 0, "finished": 1, "worked": 2}
    items.sort(key=lambda i: (order.get(i["kind"], 3), -i["t"]))
    items = items[:MAX_PROJECTS] + _did(lt, bt)
    key = f"{lt:.1f}"
    when = when_words(lt, bt)
    if items:
        first = items[0]["text"]
        items[0] = dict(items[0], text=f"Since you left {when}, {first[0].lower() + first[1:] if first.startswith('At ') else first}")
    return {"key": key, "left_t": round(lt, 1), "back_t": round(bt, 1), "left_hm": _hm(lt), "when": when,
            "label": f"Since you left {when}", "items": items, "acked": acked(key)}


# ---------------------------------------------------------------- said once
def acked(key):
    with _LOCK:
        return bool(key) and str(key) in _D["acked"]


def ack(key):
    """The block was said (the brief that carried it was given). -> True when it was not acked before."""
    key = str(key or "")[:40]
    if not key:
        return False
    with _LOCK:
        if key in _D["acked"]:
            return False
        _D["acked"][key] = time.time()
        for k in sorted(_D["acked"], key=lambda k: _D["acked"][k])[:-10]:
            _D["acked"].pop(k, None)
    _STORE.changed()
    _STORE.flush()
    return True
