"""Guard your unsaved work (1.3.1, roadmap item 24): "Kestrel Forge has 12 unpushed commits, the oldest 5 days old",
"Yarrow Panel has had uncommitted changes since Tuesday", "Your disk C: is 92% full".

    check(now=None, rows=None, fresh=False) -> {"t", "repos": [per project: name, id, ahead, ahead_oldest_t, changed,
        changed_oldest_t, last_commit_t, upstream], "disks": [{label, used_pct, free_gb}], "items": [{kind, key, name,
        id, text, n, age_s}], "lines": [the items' texts]}
        Everything is read here, read-only: git with luke_projects._GIT_SAFE (no hooks, no fsmonitor, no pager, the
        repository's own content filters off for status) over the board's projects whose folder the user has allowed,
        and the disk from psutil (shutil when psutil is missing). `repos` is every project read (the wrap-up says every
        unpushed commit); `items` only what crossed a threshold. Cached CACHE_S.
    claim(now=None) -> {"card": {...} | None}: the quiet card, at most once a calendar day (the day is kept in
        luke_care.json before the card is handed out, so a restart never shows it twice).
    today_part(now=None) -> {"items", "lines"} for Today (and so /phone/today): no paths, only names and sentences.

No model, nothing leaves this PC, nothing is written into a project. State: interface\\luke_care.json (git-ignored),
memory only until the server's enable().
"""
import datetime as dt
import os
import shutil
import threading
import time
from pathlib import Path

import luke_persist

HERE = Path(__file__).resolve().parent
CACHE_S = 600                       # a check costs a few git commands per project: at most this often
BOARD_HOURS = 168                   # projects active in the last week are looked at
MAX_REPOS = 16
UNPUSHED_AGE_S = 2 * 86400          # commits not pushed: said once the oldest is two days old,
UNPUSHED_MANY = 20                  # ... or there are this many and the oldest is half a day old
UNPUSHED_MANY_AGE_S = 12 * 3600
UNCOMMITTED_AGE_S = 86400           # changes not committed: said once the oldest has sat a day
DISK_PCT = 90                       # a disk this full,
DISK_FREE_GB = 5                    # ... or with less than this free
STAT_MAX = 300                      # changed paths stat'ed for their age, at most
GIT_BUDGET_S = 20                   # all git commands of one check together

_LOCK = threading.RLock()
_D = {"v": 1, "shown_day": "", "shown_t": 0.0}
_CACHE = {"t": 0.0, "res": None}
ROWS = None                         # tests: a function returning board rows; the phone's cached board otherwise


def _snapshot():
    with _LOCK:
        return {"v": 1, "shown_day": _D["shown_day"], "shown_t": _D["shown_t"]}


_STORE = luke_persist.Store("care", _snapshot)


def enable(path):
    data = _STORE.enable(path)
    with _LOCK:
        if isinstance(data, dict):
            day = data.get("shown_day")
            _D["shown_day"] = day if isinstance(day, str) and len(day) == 10 else ""
            try:
                _D["shown_t"] = float(data.get("shown_t") or 0)
            except (TypeError, ValueError):
                _D["shown_t"] = 0.0
    return True


def disable():
    """For tests: memory only, empty."""
    _STORE.disable()
    with _LOCK:
        _D.update(v=1, shown_day="", shown_t=0.0)
        _CACHE.update(t=0.0, res=None)


def log(msg):
    try:
        import luke_phone
        luke_phone.log("care: " + msg)
    except Exception:  # noqa: BLE001
        pass


# ---------------------------------------------------------------- words
def _day(t):
    return time.strftime("%Y-%m-%d", time.localtime(t))


def since_words(t, now):
    """'since yesterday' | 'since Tuesday' | 'since 3 December' (the change is at least a day old)."""
    a, b = dt.date.fromtimestamp(t), dt.date.fromtimestamp(now)
    days = (b - a).days
    if days <= 0:
        return "since this morning" if dt.datetime.fromtimestamp(t).hour < 12 else "since earlier today"
    if days == 1:
        return "since yesterday"
    if days < 7:
        return "since " + a.strftime("%A")
    return f"since {a.day} {a.strftime('%B')}"


def age_words(s):
    """'5 days' | '3 weeks' | '14 hours' (digits: luke_say speaks them)."""
    s = max(0, int(s))
    if s >= 14 * 86400:
        n = s // (7 * 86400)
        return f"{n} weeks"
    if s >= 86400:
        n = s // 86400
        return f"{n} day{'s' if n != 1 else ''}"
    n = max(1, s // 3600)
    return f"{n} hour{'s' if n != 1 else ''}"


# ---------------------------------------------------------------- reading
def _rows():
    if ROWS is not None:
        return list(ROWS() or [])
    try:
        import luke_projects
        return luke_projects.board(BOARD_HOURS, False).get("projects") or []
    except Exception as e:  # noqa: BLE001
        log(f"board: {type(e).__name__}")
        return []


def _int(s):
    try:
        return int(str(s).strip())
    except (TypeError, ValueError):
        return None


def _oldest_mtime(top, lines):
    """The oldest modification time among the changed paths (secret files skipped, links not followed)."""
    import luke_files
    best = None
    for ln in lines[:STAT_MAX]:
        rel = ln[3:].split(" -> ")[-1].strip().strip('"')
        if not rel or luke_files.is_secret(rel):
            continue
        try:
            st = os.lstat(os.path.join(top, rel.rstrip("/")))
        except OSError:
            continue                                  # deleted: no time of its own
        best = st.st_mtime if best is None else min(best, st.st_mtime)
    return best


def _no_upstream(p, deadline):
    """The commits could not be counted: is that because this branch has no upstream (or no branch is checked out)? False
    when it has one that can't be compared (gone, or its commit isn't here), or git didn't answer: then nothing is known."""
    import luke_projects as LP
    code, ref = LP._git_rc(p, ["symbolic-ref", "--quiet", "HEAD"], deadline)
    if code == 1:
        return True
    code2, up = LP._git_rc(p, ["for-each-ref", "--format=%(upstream)", ref], deadline) if code == 0 and ref else (None, "")
    return code2 == 0 and not up.strip()


def _nothing_new(p, deadline):
    """A branch without an upstream: True when there is nowhere to push to, or a remote already has every commit of it. A
    branch a session has just made, with commits of its own, is neither."""
    import luke_projects as LP
    code, names = LP._git_rc(p, ["remote"], deadline)
    if code != 0:
        return False
    if not names.strip():
        return True
    code, n = LP._git_rc(p, ["rev-list", "--count", "HEAD", "--not", "--remotes"], deadline)
    return code == 0 and _int(n) == 0


def _not_read(folder):
    """read_repo() said nothing about this folder: is there, or may there be, a repository he was not told about?"""
    import luke_projects as LP
    p, bad = LP._allowed_dir(folder)
    if bad:
        return bad.get("reason") == "not_allowed"
    return any(os.path.lexists(d / ".git") for d in (p, *p.parents))


def read_repo(folder, deadline):
    """One allowed project folder -> its facts, or None when it is not an allowed git repository."""
    import luke_projects as LP
    p, bad = LP._allowed_dir(folder)
    if bad:
        return None
    is_repo, scope, has_head = LP._repo(p, deadline)
    if not is_repo or scope:
        return None                                   # scope: the repository reaches above what was allowed; not his to judge here
    ok, top = LP._git(p, ["rev-parse", "--show-toplevel"], deadline)
    out = {"top": os.path.normcase(os.path.normpath(top.strip())) if ok and top.strip() else os.path.normcase(str(p)),
           "ahead": 0, "ahead_oldest_t": None, "upstream": False, "compared": True, "changed": 0, "changed_oldest_t": None,
           "last_commit_t": None, "known": True}
    if has_head:
        ok, ct = LP._git(p, ["log", "-1", "--no-show-signature", "--format=%ct", "HEAD"], deadline)
        out["last_commit_t"] = float(ct) if ok and _int(ct) is not None else None
        code, n = LP._git_rc(p, ["rev-list", "--count", "@{upstream}..HEAD"], deadline)
        if code == 0 and _int(n) is not None:
            out["upstream"], out["ahead"] = True, _int(n)
            if out["ahead"]:
                ok, ts = LP._git(p, ["log", "-n", "1000", "--no-show-signature", "--format=%ct", "@{upstream}..HEAD"], deadline)
                vals = [_int(x) for x in (ts.splitlines() if ok else [])]
                vals = [v for v in vals if v is not None]
                out["ahead_oldest_t"] = float(min(vals)) if vals else None
        else:
            out["compared"] = _no_upstream(p, deadline) and _nothing_new(p, deadline)
    quiet = LP._filters_off(p, deadline)
    if quiet is None:
        out["known"] = False
        return out
    ok, st = LP._git(p, ["status", "--porcelain", "--no-renames", "--ignore-submodules=all", *(["--", "."] if scope else [])],
                     deadline, quiet)
    if not ok:
        out["known"] = False
        return out
    lines = [ln for ln in st.splitlines() if len(ln) > 3 and not LP._status_path_is_secret(ln)]
    out["changed"] = len(lines)
    if lines:
        out["changed_oldest_t"] = _oldest_mtime(top.strip() if ok and top.strip() else str(p), lines)
    return out


def _disk_label(path):
    anchor = Path(path).anchor or os.sep
    return anchor.rstrip("\\/") or anchor


def read_disk(path):
    """-> {label, used_pct, free_gb} or None."""
    try:
        import psutil
        u = psutil.disk_usage(str(path))
        total, free, pct = u.total, u.free, float(u.percent)
    except Exception:  # noqa: BLE001  (psutil missing, or the path is gone)
        try:
            u = shutil.disk_usage(str(path))
            total, free = u.total, u.free
            pct = 100.0 * (u.total - u.free) / u.total if u.total else 0.0
        except OSError:
            return None
    if not total:
        return None
    return {"label": _disk_label(path), "used_pct": round(pct), "free_gb": round(free / 1e9, 1)}


def _disk_key(path):
    try:
        return os.stat(path).st_dev
    except OSError:
        return _disk_label(path)


# ---------------------------------------------------------------- the check
def items_of(repos, disks, now):
    """The thresholds, in one place. -> [{kind, key, name, id, text, n, age_s}]."""
    out = []
    for r in repos:
        a, at = int(r.get("ahead") or 0), r.get("ahead_oldest_t")
        if a and at:
            age = now - float(at)
            if age >= UNPUSHED_AGE_S or (a >= UNPUSHED_MANY and age >= UNPUSHED_MANY_AGE_S):
                word = "commit" if a == 1 else "commits"
                tail = f", {age_words(age)} old" if a == 1 else f", the oldest {age_words(age)} old"
                out.append({"kind": "unpushed", "key": f"unpushed:{r['name']}", "name": r["name"], "id": r.get("id") or "",
                            "text": f"{r['name']} has {a} unpushed {word}{tail}.", "n": a, "age_s": round(age)})
        c, ct = int(r.get("changed") or 0), r.get("changed_oldest_t")
        if c and ct and now - float(ct) >= UNCOMMITTED_AGE_S:
            out.append({"kind": "uncommitted", "key": f"uncommitted:{r['name']}", "name": r["name"], "id": r.get("id") or "",
                        "text": f"{r['name']} has had uncommitted changes {since_words(float(ct), now)}.", "n": c,
                        "age_s": round(now - float(ct))})
    for d in disks:
        if d["used_pct"] >= DISK_PCT or d["free_gb"] < DISK_FREE_GB:
            free = f"{d['free_gb']:.0f} GB" if d["free_gb"] >= 1 else "under 1 GB"
            out.append({"kind": "disk", "key": f"disk:{d['label']}", "name": d["label"], "id": "",
                        "text": f"Your disk {d['label']} is {d['used_pct']}% full, {free} free.", "n": d["used_pct"], "age_s": 0})
    order = {"unpushed": 0, "uncommitted": 1, "disk": 2}
    return sorted(out, key=lambda i: (order[i["kind"]], -i["age_s"]))


def check(now=None, rows=None, fresh=False):
    t = time.time() if now is None else float(now)
    given = rows is not None
    with _LOCK:
        if not fresh and not given and now is None and _CACHE["res"] and time.time() - _CACHE["t"] < CACHE_S:
            return _CACHE["res"]
    rows = _rows() if rows is None else list(rows)
    deadline = time.time() + GIT_BUDGET_S
    repos, tops, places, unread = [], set(), [str(HERE)], False
    for r in rows:
        folder = str(r.get("folder") or "")
        if not folder or not r.get("name"):
            continue
        if len(repos) >= MAX_REPOS or time.time() > deadline:
            unread = True
            continue
        try:
            info = read_repo(folder, deadline)
        except Exception as e:  # noqa: BLE001
            log(f"{type(e).__name__} reading a project")
            info, unread = None, True
        if not info:
            unread = unread or _not_read(folder)
            continue
        if info["top"] in tops:
            continue
        tops.add(info["top"])
        places.append(folder)
        info.update(name=str(r["name"]), id=str(r.get("id") or ""))
        repos.append(info)
    disks, seen = [], set()
    for pl in places:
        k = _disk_key(pl)
        if k in seen:
            continue
        seen.add(k)
        d = read_disk(pl)
        if d:
            disks.append(d)
    items = items_of(repos, disks, t)
    res = {"t": t, "repos": [{k: v for k, v in r.items() if k != "top"} for r in repos], "disks": disks,
           "items": items, "lines": [i["text"] for i in items], "unread": unread}
    if not given and now is None:
        with _LOCK:
            _CACHE.update(t=time.time(), res=res)
    return res


def today_part(now=None):
    """What Today (and the phone's Today) shows: sentences and names, never a path. Only under the real server (after
    enable()) or a test's own ROWS: a suite that builds Today never reads the user's projects."""
    if _STORE.path is None and ROWS is None:
        return {"items": [], "lines": []}
    r = check(now)
    return {"items": [{k: i[k] for k in ("kind", "name", "id", "text")} for i in r["items"]], "lines": list(r["lines"])}


def claim(now=None, res=None):
    """The quiet card, once a calendar day at most. The day is saved before the card is handed out."""
    t = time.time() if now is None else float(now)
    day = _day(t)
    with _LOCK:
        if _D["shown_day"] == day:
            return {"card": None, "why": "shown today"}
    r = res if res is not None else check(now)
    if not r["items"]:
        return {"card": None, "why": "nothing to say"}
    with _LOCK:
        if _D["shown_day"] == day:
            return {"card": None, "why": "shown today"}
        _D.update(shown_day=day, shown_t=round(t, 1))
    _STORE.changed()
    _STORE.flush()
    n = len(r["items"])
    log(f"card: {n} item(s)")
    return {"card": {"day": day, "title": "One thing to look after" if n == 1 else f"{n} things to look after",
                     "lines": [i["text"] for i in r["items"]][:6], "items": [{k: i[k] for k in ("kind", "name", "id")} for i in r["items"]][:6]}}
