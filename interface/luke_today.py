"""Today (1.3): one view of the day, and a personal brief with a fallback written in code.

    build(now=None, fresh=False) -> the Today document (android/API.md "Today"): the next event, today's calendar with
        overlaps, mail that is for the user (headers only: who and what, never a body), the list's overdue and today's
        reminders, projects that need the user or worked overnight, results, the sources and where the words go.
    brief(doc, provider) -> {facts, plain, use_model, withheld}: the facts of the brief in a fixed order. The model may
        word them (a Claude or other model reply is checked by check_reply); `plain` is the same brief written here, used
        whenever the model is not, or its reply does not pass.
    check_reply(reply, brief) -> (ok, why): no number or time that is not in the facts, every fact that must be said is
        said, at most 80 words, no action line.
    The document's `since` (1.3.1, luke_since): what happened since the user left before an overnight gap; the page's
        brief opens with it until it has been given once (/brain/today/briefed {id} acks it).

The server computes everything: times, counts, overlaps, tiers. The model never sees a message body; with a model off
this PC only subjects, senders and event titles go to it (the user's decision), and nothing from a connection whose
policy is "never" (it is then left to the plain brief, said by this PC's own voice).

A brief at a set time (prefs brief_morning / brief_evening, "HH:MM" or "" = off): brief_tick() runs in the one watcher
thread (luke_triggers). With a Luke window in use and no quiet reason it sets `brief_due` (the page says it once);
otherwise the brief goes to the phone's feed and push.

State: interface\\luke_today.json (git-ignored), memory only until the server's enable(): {last_brief_t, seq, brief_said}.
"""
import concurrent.futures as cf
import datetime as dt
import hashlib
import re
import sys
import threading
import time
import uuid
from pathlib import Path

import luke_persist
import luke_prefs
import luke_quiet

PART_S = 20                 # each part of the document gets at most this long
CACHE_S = 60
FRESH_MIN_S = 15
KNOWN_S = 6 * 3600          # who the user has written to, kept in memory (hashes only)
MAX_MAIL = 12
MAX_WORDS = 80
BRIEF_LATE_S = 4 * 3600     # a set brief more than this late (Luke was off) is not given by itself
BRIEF_WAIT_S = 600          # a brief the page did not take within this goes to the phone instead
SLOTS = ("morning", "evening")
NOREPLY_RE = re.compile(r"(?i)^(no-?reply|notifications?|mailer-daemon|newsletters?)@")
EMPTY_DAY = "Nothing on your calendar today and nothing waiting on you."
NOTHING_ELSE = "Nothing else needs you."

_LOCK = threading.RLock()
_D = {"v": 1, "seq": 0, "last_brief_t": 0.0, "brief_said": {}, "brief_due": 0.0}
_CACHE = {"t": 0.0, "doc": None, "day": ""}
_KNOWN = {}                 # conn id -> (t, {sha256 of a lowercase address})
_PAGE = {"awake": None}     # tests set a function here; the server's own _PAGE otherwise


def _hm_ok(v):
    return luke_quiet._hm_ok(v)


luke_prefs.VALIDATORS.setdefault("brief_morning", _hm_ok)
luke_prefs.VALIDATORS.setdefault("brief_evening", _hm_ok)


def _snapshot():
    with _LOCK:
        return {"v": 1, "seq": _D["seq"], "last_brief_t": _D["last_brief_t"], "brief_said": dict(_D["brief_said"])}


_STORE = luke_persist.Store("today", _snapshot)


def enable(path):
    data = _STORE.enable(path)
    with _LOCK:
        if isinstance(data, dict):
            try:
                _D["seq"] = int(data.get("seq") or 0)
                _D["last_brief_t"] = float(data.get("last_brief_t") or 0)
            except (TypeError, ValueError):
                pass
            if isinstance(data.get("brief_said"), dict):
                _D["brief_said"] = {str(k): v for k, v in data["brief_said"].items() if isinstance(v, (int, float))}
    if _on_pref not in luke_prefs.LISTENERS:
        luke_prefs.LISTENERS.append(_on_pref)
    try:                                       # 1.3.1 item 23: "since you left" keeps which block was said beside this file
        import luke_since
        luke_since.enable(Path(path).with_name("luke_since.json"))
    except Exception as e:  # noqa: BLE001
        log(f"since: {type(e).__name__}")
    return True


def disable():
    """For tests: memory only, empty."""
    _STORE.disable()
    try:
        import luke_since
        luke_since.disable()
    except Exception:  # noqa: BLE001
        pass
    with _LOCK:
        _D.update(v=1, seq=0, last_brief_t=0.0, brief_said={}, brief_due=0.0)
        _CACHE.update(t=0.0, doc=None, day="")
        _KNOWN.clear()


def _on_pref(key, old, new):
    if key in ("brief_morning", "brief_evening") and new:
        try:
            import luke_triggers
            luke_triggers.start()
        except Exception:  # noqa: BLE001
            pass


def log(msg):
    try:
        import luke_phone
        luke_phone.log("today: " + msg)
    except Exception:  # noqa: BLE001
        pass


def bump():
    """Something on the Today page changed (a workbench or scheduled result): the page reads it again."""
    with _LOCK:
        _D["seq"] += 1
        _CACHE["t"] = 0.0
    _STORE.changed()


def seq():
    with _LOCK:
        return _D["seq"]


def stats_part():
    with _LOCK:
        return {"seq": _D["seq"], "brief_due": _D["brief_due"] or 0}


# ---------------------------------------------------------------- small helpers
def _now(now):
    return time.time() if now is None else float(now)


def _day0(now):
    d = dt.datetime.fromtimestamp(now)
    return dt.datetime(d.year, d.month, d.day).timestamp()


def _hm(t):
    return time.strftime("%H:%M", time.localtime(t)) if t else ""


def _ts(x):
    if isinstance(x, (int, float)):
        return float(x)
    if isinstance(x, dt.datetime):
        return x.timestamp() if x.tzinfo else x.astimezone().timestamp()
    return 0.0


def _provider():
    """Who answers for Luke; "" when nobody is chosen (then the plain words are used, and go to no model)."""
    try:
        return luke_prefs.get("provider") or ""
    except Exception:  # noqa: BLE001
        return ""


def _leaves(provider):
    try:
        import luke_providers
        return bool(luke_providers.leaves_pc(provider))
    except Exception:  # noqa: BLE001
        return provider != "local"


def _conns(kind):
    try:
        import luke_connect
        return [c for c in luke_connect.conns(True) if c.get("kind") == kind]
    except Exception:  # noqa: BLE001
        return []


def _flag(c, k, default=True):
    v = c.get(k, default)
    return v if isinstance(v, type(default)) else default


def _hash(addr):
    return hashlib.sha256(str(addr or "").strip().lower().encode("utf-8")).hexdigest()


# ---------------------------------------------------------------- the parts
def _calendar(now):
    """Today's events (and the night up to 06:00), overlaps, the next one."""
    import luke_connect
    d0 = _day0(now)
    lo = dt.datetime.fromtimestamp(d0).astimezone()
    hi = (dt.datetime.fromtimestamp(d0) + dt.timedelta(days=1, hours=6)).astimezone()
    evs = luke_connect.calendar_events(lo, hi, purpose="today")
    on_ids = {c["id"] for c in _conns("calendar") if _flag(c, "in_today")}
    items = []
    for e in evs:
        if e.get("conn_id") and on_ids and e["conn_id"] not in on_ids:
            continue
        s, f = _ts(e["start"]), _ts(e.get("end") or e["start"])
        items.append({"id": e["id"], "conn": e.get("conn") or "", "conn_id": e.get("conn_id") or "", "title": e.get("title") or "",
                      "start": s, "start_hm": "" if e.get("all_day") else _hm(s), "end": f,
                      "end_hm": "" if e.get("all_day") else _hm(f), "all_day": bool(e.get("all_day")),
                      "where": e.get("where") or "", "overlaps": [], "now": (s <= now < f) if not e.get("all_day") else False,
                      "past": f <= now})
    timed = [i for i in items if not i["all_day"]]
    for a in timed:
        for b in timed:
            if a is not b and a["start"] < b["end"] and b["start"] < a["end"]:
                a["overlaps"].append(b["id"])
    nxt = next((i for i in timed if i["end"] > now), None)
    nx = None
    if nxt:
        nx = {"id": nxt["id"], "title": nxt["title"], "start": nxt["start"], "start_hm": nxt["start_hm"], "end": nxt["end"],
              "end_hm": nxt["end_hm"], "in_s": round(nxt["start"] - now), "where": nxt["where"], "conn": nxt["conn"],
              "conn_id": nxt["conn_id"], "now": nxt["start"] <= now}
    try:
        names = {c.get("name") for c in _conns("calendar") if _flag(c, "in_today")}
        errs = [n for n in luke_connect.calendar_errors() if n in names]
    except Exception:  # noqa: BLE001
        errs = []
    return {"items": items, "errors": errs}, nx


def _known(c, secret, mail):
    hit = _KNOWN.get(c["id"])
    if hit and time.time() - hit[0] < KNOWN_S:
        return hit[1]
    try:
        addrs = mail.sent_addresses(c.get("cfg") or {}, secret)
    except Exception as e:  # noqa: BLE001
        log(f"sent folder of {c['id']}: {type(e).__name__}")
        addrs = set()
    hs = {_hash(a) for a in addrs}
    _KNOWN[c["id"]] = (time.time(), hs)
    return hs


def tier(h, mine, known):
    """fyi | person | direct | cc, by fixed rules in this order."""
    addr = str(h.get("from_addr") or "").lower()
    if h.get("list") or h.get("auto") or NOREPLY_RE.search(addr):
        return "fyi"
    if addr and _hash(addr) in known:
        return "person"
    to = {str(a).lower() for a in h.get("to") or []}
    if any(m in to for m in mine):
        return "direct"
    return "cc"


def _mail_one(c, since_days):
    import luke_connect
    import luke_connect_mail as mail
    secret = luke_connect._secret(c)
    cfg = c.get("cfg") or {}
    hs = mail.headers(cfg, secret, since_days=since_days, limit=60)
    known = _known(c, secret, mail)
    mine = {str(cfg.get("user") or "").strip().lower()} | {str(x).strip().lower() for x in (cfg.get("me") or []) if isinstance(x, str)}
    mine.discard("")
    out = []
    for h in hs:
        t = tier(h, mine, known)
        out.append({"id": f"m:{c['id']}:{h['id']}", "conn": c.get("name") or "Mail", "conn_id": c["id"],
                    "from_name": h.get("from_name") or h.get("from_addr") or "", "from_addr": h.get("from_addr") or "",
                    "subject": h.get("subject") or "", "t": float(h.get("t") or 0), "date_hm": _hm(h.get("t")),
                    "unread": bool(h.get("unread")), "tier": t,
                    "why": {"person": "you've written to them", "direct": "sent to you"}.get(t, "")})
    return out


def _mail_days(now):
    with _LOCK:
        last = _D["last_brief_t"]
    if last and now - last > 86400:
        return min(3, int((now - last) // 86400) + 1)
    return 1


def _care():
    import luke_care
    return luke_care.today_part()


def _tasks(now):
    try:
        import luke_tasks
        ts = luke_tasks.page_get({}).get("tasks") or []
    except Exception:  # noqa: BLE001
        return {"overdue": [], "today": [], "later": 0, "done_today": 0}
    d0, d1 = _day0(now), _day0(now) + 86400
    op = [t for t in ts if t.get("state") == "open"]
    over = [t for t in op if t.get("due") and float(t["due"]) < now]
    today = [t for t in op if t.get("due") and now <= float(t["due"]) < d1]
    seen = {t["id"] for t in over + today}
    day = time.strftime("%Y-%m-%d", time.localtime(now))
    top = [t for t in op if t.get("top") == day]     # 1.3.1 item 22: the top three he named at last night's wrap-up
    return {"top": sorted(top, key=lambda t: float(t.get("created") or 0)),
            "overdue": sorted(over, key=lambda t: t["due"]), "today": sorted(today, key=lambda t: t["due"]),
            "later": sum(1 for t in op if t["id"] not in seen),
            "done_today": sum(1 for t in ts if t.get("state") == "done" and float(t.get("done_t") or 0) >= d0)}


def waiting_on_you(row):
    """A board row that is waiting on the user: a question, or a permission wait Claude Code has confirmed (`wait_sure`).
    Claude Code reports a permission request, never its answer, so an unconfirmed wait is never said."""
    if row.get("wait"):
        return bool(row.get("wait_sure"))
    return row.get("state") == "needs_you"


def _projects(now):
    import luke_phone
    rows = luke_phone._board_raw()
    need = [{"id": p.get("id") or "", "name": p.get("name") or "", "questions": list(p.get("questions") or [])[:3],
             "wait": p.get("wait") or ""} for p in rows if waiting_on_you(p)]
    running = [{"id": p.get("id") or "", "name": p.get("name") or ""} for p in rows if p.get("state") == "running"]
    with _LOCK:
        last = _D["last_brief_t"]
    since = max(last, _day0(now) - 6 * 3600)
    over = []
    try:
        import luke_remote
        for e in luke_remote.digest(since).get("projects") or []:
            if e.get("did"):
                over.append({"id": e.get("project_id") or "", "name": e.get("name") or "", "did": e["did"],
                             "standing": e.get("standing") or "", "last_t": e.get("last_t") or 0})
    except Exception as ex:  # noqa: BLE001
        log(f"digest: {type(ex).__name__}")
    return {"needs_you": need, "overnight": over, "running": running}


def _results(now):
    out, d0 = [], _day0(now)
    try:
        import luke_workbench
        fn = getattr(luke_workbench, "today_results", None)
        if fn:
            out += list(fn(d0) or [])
    except ImportError:
        pass
    except Exception as e:  # noqa: BLE001
        log(f"workbench results: {type(e).__name__}")
    try:                                   # 1.3 item 15: scheduled runs of the last 24 hours, the running ones included
        import luke_triggers
        for r in luke_triggers.runs(now - 86400) or []:
            t = float(r.get("ended") or r.get("started") or 0)
            pub = luke_triggers.public_run(r) if hasattr(luke_triggers, "public_run") else dict(r, alive=False)
            st = r.get("state") or ""
            line = r.get("line") or r.get("summary") or ""
            if st == "running" and not line:
                line = f"{r.get('name') or 'The project'}'s scheduled run is working."
            elif st == "needs_you" and not r.get("line"):
                line = f"{r.get('name') or 'The project'}'s scheduled run is waiting for your yes."
            out.append({"kind": "schedule", "id": r.get("id") or "", "name": r.get("name") or "", "t": t,
                        "state": st, "state_word": RUN_WORDS.get(st, st.capitalize()), "line": line,
                        "term": r.get("term") or "", "alive": bool(pub.get("alive")),
                        "actions": ["open"] if pub.get("alive") else []})
    except Exception as e:  # noqa: BLE001
        log(f"schedule results: {type(e).__name__}")
    return sorted(out, key=lambda r: -float(r.get("t") or 0))[:10]


def _since(now):
    """1.3.1 item 23: the "since you left" block (luke_since), or None."""
    import luke_since
    return luke_since.block(now)


RUN_WORDS = {"running": "Working", "needs_you": "Needs you", "finished": "Finished", "stopped": "Stopped",
             "missed": "Missed", "failed": "Failed"}


def _privacy(provider):
    if not _leaves(provider):
        return "Stays on this PC."
    if provider not in ("claude_code", "anthropic_api"):      # the brief is then worded on this PC, without the model
        return "Stays on this PC: the spoken brief is put together here, not by the model."
    return "For the spoken brief, subjects, senders and event titles go to Claude; message bodies never."


def _gather(jobs):
    """Run the parts side by side; each gets PART_S seconds. -> {name: result or the exception}."""
    out = {}
    ex = cf.ThreadPoolExecutor(max_workers=max(1, len(jobs)), thread_name_prefix="luke-today")
    try:
        futs = {name: ex.submit(fn) for name, fn in jobs.items()}
        end = time.time() + PART_S
        for name, f in futs.items():
            try:
                out[name] = f.result(timeout=max(0.1, end - time.time()))
            except Exception as e:  # noqa: BLE001
                out[name] = e
    finally:
        ex.shutdown(wait=False)
    return out


# ---------------------------------------------------------------- the document
def build(now=None, fresh=False):
    """The Today document (cached 60 s; fresh=True rebuilds when the copy is older than 15 s)."""
    t = _now(now)
    day = time.strftime("%Y-%m-%d", time.localtime(t))
    with _LOCK:
        doc, age = _CACHE["doc"], time.time() - _CACHE["t"]
        if doc and _CACHE["day"] == day and now is None and (age < (FRESH_MIN_S if fresh else CACHE_S)):
            return doc
    mails = [c for c in _conns("mail") if _flag(c, "in_today")]
    days = _mail_days(t)
    jobs = {"calendar": lambda: _calendar(t), "tasks": lambda: _tasks(t), "projects": lambda: _projects(t),
            "results": lambda: _results(t), "since": lambda: _since(t)}
    if now is None:                                    # 1.3.1 item 24: unpushed, uncommitted, a full disk (read-only)
        jobs["care"] = _care
    for c in mails:
        jobs["mail:" + c["id"]] = (lambda c=c: _mail_one(c, days))
    got = _gather(jobs)
    cal, nx = got["calendar"] if not isinstance(got["calendar"], Exception) else (
        {"items": [], "errors": [c.get("name") or "Calendar" for c in _conns("calendar") if _flag(c, "in_today")]}, None)
    allm, merr = [], []
    for c in mails:
        r = got.get("mail:" + c["id"])
        if isinstance(r, Exception):
            merr.append(c.get("name") or "Mail")
            log(f"mail {c['id']}: {type(r).__name__}")
        else:
            allm += r
    allm.sort(key=lambda m: -m["t"])
    counts = {k: sum(1 for m in allm if m["tier"] == k) for k in ("person", "direct", "cc", "fyi")}
    by_conn = {c["id"]: {k: sum(1 for m in allm if m["tier"] == k and m["conn_id"] == c["id"]) for k in ("cc", "fyi")} for c in mails}
    shown = [m for m in allm if m["tier"] in ("person", "direct")][:MAX_MAIL]
    tasks = got["tasks"] if not isinstance(got["tasks"], Exception) else {"overdue": [], "today": [], "later": 0, "done_today": 0}
    projects = got["projects"] if not isinstance(got["projects"], Exception) else {"needs_you": [], "overnight": [], "running": []}
    results = got["results"] if not isinstance(got["results"], Exception) else []
    since = got.get("since") if isinstance(got.get("since"), dict) else None
    prov = _provider()
    bad = set(cal["errors"]) | set(merr)
    sources = []
    for kind in ("calendar", "mail"):
        for c in _conns(kind):
            if _flag(c, "in_today"):
                nm = c.get("name") or kind.title()
                sources.append({"kind": kind, "name": nm, "in_brief": _flag(c, "in_brief"),
                                "policy": c.get("policy") if c.get("policy") in ("allowed", "never") else "allowed",
                                "ok": nm not in bad, "id": c["id"]})
    d = dt.datetime.fromtimestamp(t)
    doc = {"v": 1, "t": t, "date": d.strftime("%Y-%m-%d"),
           "day_label": f"{d.strftime('%A')} {d.day} {d.strftime('%B')}", "fresh_t": time.time(),
           "next": nx, "calendar": cal, "mail": {"items": shown, "counts": counts, "errors": merr, "by_conn": by_conn},
           "tasks": tasks, "projects": projects, "results": results, "sources": sources, "privacy": _privacy(prov),
           "since": since,
           "care": got["care"] if isinstance(got.get("care"), dict) else {"items": [], "lines": []}}
    if now is None:
        with _LOCK:
            _CACHE.update(t=time.time(), doc=doc, day=day)
    return doc


def public(doc):
    """The document as the page and the phone get it (internal connection ids taken out)."""
    def strip(x):
        if isinstance(x, dict):
            return {k: strip(v) for k, v in x.items() if k not in ("conn_id", "by_conn")}
        if isinstance(x, list):
            return [strip(v) for v in x]
        return x
    out = strip(doc)
    for s in out.get("sources") or []:
        s.pop("id", None)
    return out


# ---------------------------------------------------------------- the brief
_NUM_RE = re.compile(r"\d{1,2}:\d{2}|\d+")


def _nums(text):
    return _NUM_RE.findall(str(text or ""))


def _in_words(s):
    """'in 25 minutes' | 'in 1 hour' | 'in 2 hours and 10 minutes' (digits: luke_say speaks them)."""
    m = max(0, int(round(s / 60)))
    if m < 60:
        return f"in {m} minute{'s' if m != 1 else ''}"
    h, r = divmod(m, 60)
    out = f"in {h} hour{'s' if h != 1 else ''}"
    return out + (f" and {r} minute{'s' if r != 1 else ''}" if r else "")


def _key_words(text, n=2):
    ws = [w for w in re.findall(r"[A-Za-z][A-Za-z'’-]{3,}", str(text or ""))
          if w.lower() not in ("that", "this", "with", "from", "about", "your", "have", "will", "call", "email")]
    return ws[:n] or [str(text or "")[:20]]


def _clip(s, n):
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def _fact(text, must=False, keys=(), conn_ids=(), items=()):
    return {"text": text, "must": bool(must), "keys": [k for k in keys if k], "nums": _nums(text), "_conns": list(conn_ids),
            "_items": [i for i in items if i]}


def _since_unsaid(doc):
    """The doc's "since you left" block while it has not been said (checked now: the doc may be a minute old)."""
    sb = doc.get("since") if isinstance(doc.get("since"), dict) else None
    if not sb or not sb.get("items"):
        return None
    try:
        import luke_since
        return None if luke_since.acked(sb.get("key")) else sb
    except Exception:  # noqa: BLE001
        return None


def facts_of(doc, now=None, skip=(), since=False):
    """The brief's facts in their fixed order, with the connections each came from (internal). `skip`: connection ids
    left out of the brief entirely (in_brief off). `since`: open with the "since you left" block when it is unsaid."""
    t = float(doc.get("t") or _now(now)) if now is None else float(now)
    skip = set(skip or ())
    out = []
    tops = (doc.get("tasks") or {}).get("top") or []
    if tops:                                           # 1.3.1 item 22: the brief opens with his top three for the day
        import luke_tasks
        out.append(_fact(luke_tasks.top_line([_clip(x["text"], 60) for x in tops[:3]]), True, _key_words(tops[0]["text"], 1)))
    top_ids = {x.get("id") for x in tops}
    sb = _since_unsaid(doc) if since else None
    for it in (sb or {}).get("items") or []:          # 1.3.1 item 23: facts written by luke_since, worded here
        out.append(_fact(it["text"], bool(it.get("must")), [it.get("name") or ""], (), [it.get("id")]))
    covered = {it.get("name") for it in (sb or {}).get("items") or []}
    items = [i for i in (doc.get("calendar") or {}).get("items") or [] if i.get("conn_id") not in skip]
    nx = doc.get("next")
    if nx and nx.get("conn_id") in skip:
        nx = next(({"title": i["title"], "start": i["start"], "start_hm": i["start_hm"], "end_hm": i["end_hm"], "where": i["where"],
                    "conn_id": i["conn_id"], "now": i["start"] <= t} for i in items if not i["all_day"] and i["end"] > t), None)
    if nx:
        where = f" at {nx['where']}" if nx.get("where") else ""
        if nx.get("now"):
            out.append(_fact(f"You're in {nx['title']} until {nx['end_hm']}{where}.", True, [nx["title"]], [nx.get("conn_id")],
                             [nx.get("id")]))
        else:
            out.append(_fact(f"Next: {nx['title']} at {nx['start_hm']}, {_in_words(nx['start'] - t)}{where}.", True,
                             [nx["title"]], [nx.get("conn_id")], [nx.get("id")]))
    by = {i["id"]: i for i in items}
    seen = set()
    for i in items:
        if i.get("past") or i.get("all_day"):
            continue
        for o in i.get("overlaps") or []:
            pair = tuple(sorted((i["id"], o)))
            if pair in seen or o not in by or by[o].get("past"):
                continue
            seen.add(pair)
            j = by[o]
            out.append(_fact(f"{i['title']} at {i['start_hm']} overlaps {j['title']} at {j['start_hm']}.", True,
                             [i["title"]], [i.get("conn_id"), j.get("conn_id")], [i.get("id"), j.get("id")]))
    mail = doc.get("mail") or {}
    mi = [m for m in mail.get("items") or [] if m.get("conn_id") not in skip]
    if mi:
        n = len(mi)
        out.append(_fact(f"{n} new email{'s' if n != 1 else ''} for you.", False, [], sorted({m.get("conn_id") for m in mi})))
        for m in mi[:4]:
            nm = m.get("from_name") or m.get("from_addr") or "Someone"
            out.append(_fact(f"{nm} wrote about {_clip(m.get('subject') or 'no subject', 60)}.", m["tier"] == "person",
                             [nm.split()[0]] if nm.split() else [], [m.get("conn_id")], [m.get("id")]))
    byc = {k: v for k, v in (mail.get("by_conn") or {}).items() if k not in skip}
    c = {k: sum(int(v.get(k) or 0) for v in byc.values()) for k in ("cc", "fyi")} if byc or "by_conn" in mail else (mail.get("counts") or {})
    bits = []
    if c.get("cc"):
        bits.append(f"{c['cc']} more in CC")
    if c.get("fyi"):
        bits.append(f"{c['fyi']} newsletter{'s' if c['fyi'] != 1 else ''} and notices")
    if bits:
        out.append(_fact("Also " + " and ".join(bits) + ".", False, [], sorted(k for k, v in byc.items() if v.get("cc") or v.get("fyi"))))
    tk = doc.get("tasks") or {}
    n = 0
    for x in tk.get("overdue") or []:
        if n >= 4:
            break
        if x.get("id") in top_ids:
            continue
        out.append(_fact(f"Overdue: {_clip(x['text'], 60)}, due {x.get('due_label') or x.get('due_hm')}.", True, _key_words(x["text"], 1)))
        n += 1
    for x in tk.get("today") or []:
        if n >= 4:
            break
        if x.get("id") in top_ids:
            continue
        out.append(_fact(f"At {x.get('due_hm')}: {_clip(x['text'], 60)}.", False, _key_words(x["text"], 1)))
        n += 1
    pr = doc.get("projects") or {}
    for p in pr.get("needs_you") or []:
        q = (p.get("questions") or [""])[0]
        txt = f"{p['name']} needs you" + (f": {_clip(q, 80)}" if q and not p.get("wait") else
                                          " to allow something" if p.get("wait") == "permission" else "") + "."
        out.append(_fact(txt, True, [p["name"]]))
    for p in [p for p in pr.get("overnight") or [] if p.get("name") not in covered][:3]:
        out.append(_fact(f"Since last time, {p['name']}: {p['did']}.", False, [p["name"]]))
    with _LOCK:
        last = float(_D.get("last_brief_t") or 0)
    n = 0
    for r in doc.get("results") or []:
        if n >= 3:
            break
        if r.get("kind") == "schedule":
            # 1.3 item 15: scheduled runs since the last brief; one waiting for a yes must be said
            if r.get("state") not in ("finished", "stopped", "missed", "failed", "needs_you") or float(r.get("t") or 0) <= last:
                continue
            out.append(_fact(_clip(r.get("line") or f"{r.get('name')}'s scheduled run: {r.get('state')}", 160).rstrip(".") + ".",
                             r.get("state") == "needs_you", [r.get("name") or ""]))
        else:
            out.append(_fact(f"{r.get('name') or 'A job'}: {_clip(r.get('line') or 'result ready', 80)}.", False, [r.get("name") or ""]))
        n += 1
    return out


def _conn_flags():
    try:
        import luke_connect
        return {c["id"]: c for c in luke_connect.conns() if c.get("id")}
    except Exception:  # noqa: BLE001
        return {}


def _waits(doc):
    tk, pr = doc.get("tasks") or {}, doc.get("projects") or {}
    return bool(tk.get("overdue") or tk.get("today") or pr.get("needs_you"))


def render_plain(doc, facts):
    """The brief as spoken sentences, at most 80 words; facts that need not be said go first when it is too long."""
    if not facts:
        return EMPTY_DAY
    keep = list(facts)
    tail = [] if _waits(doc) else [NOTHING_ELSE]

    def words(fs):
        return sum(len(f["text"].split()) for f in fs) + sum(len(x.split()) for x in tail)
    while words(keep) > MAX_WORDS and any(not f["must"] for f in keep):
        i = max(i for i, f in enumerate(keep) if not f["must"])
        keep.pop(i)
    text = " ".join([f["text"] for f in keep] + tail)
    ws = text.split()
    if len(ws) > MAX_WORDS:
        text = " ".join(ws[:MAX_WORDS]).rstrip(",;:") + ("" if ws[MAX_WORDS - 1].endswith(".") else ".")
    return text


def brief(doc, provider=None, since=False):
    """-> {facts (what the model may be handed), plain, use_model, withheld (connection names), since_key}. `since`:
    the page's brief opens with the unsaid "since you left" block (its key is acked when the brief is given)."""
    provider = provider or _provider()
    flags = _conn_flags()
    every = facts_of(doc, skip={cid for cid, c in flags.items() if _flag(c, "in_brief") is False}, since=since)
    sb = _since_unsaid(doc) if since else None
    leaves = _leaves(provider)
    shown, withheld, must_out = [], [], False
    for f in every:
        cs = [flags.get(c) for c in f["_conns"] if c]
        if leaves and any(c is not None and c.get("policy") == "never" for c in cs):
            for c in cs:
                if c is not None and c.get("policy") == "never" and (c.get("name") or "") not in withheld:
                    withheld.append(c.get("name") or "")
            must_out = must_out or f["must"]
            continue
        shown.append(f)
    plain = render_plain(doc, every)
    # what may be resent later (the page's history goes to the model on the next turn; a push passes through Google):
    # the plain brief without the facts from connections set to never leave this PC
    never = [f for f in every if any((flags.get(c) or {}).get("policy") == "never" for c in f["_conns"] if c)]
    safe = render_plain(doc, [f for f in every if f not in never]) if never else plain
    facts = [{"id": f"F{i + 1}", "text": f["text"], "must": f["must"], "keys": f["keys"], "nums": f["nums"]}
             for i, f in enumerate(shown)]
    # the user's decision: subjects, senders and event titles may go to Claude for the brief; to no other service
    use = bool(facts) and not must_out and (provider in CLAUDE_PROVIDERS or (not leaves and provider != "local"))
    names = {c.get("name") or "" for f in shown for c in (flags.get(x) for x in f["_conns"] if x) if c}
    return {"facts": facts, "plain": plain, "safe_plain": safe, "use_model": use, "withheld": withheld,
            "date": doc.get("date") or "", "sources": sorted(n for n in names if n),
            "items": [i for f in shown for i in f.get("_items") or []][:40],
            "since_key": (sb or {}).get("key") or ""}


CLAUDE_PROVIDERS = ("claude_code", "anthropic_api")


# ---------------------------------------------------------------- checking a model's wording
_UNITS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen "
                                     "fourteen fifteen sixteen seventeen eighteen nineteen".split())}
_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60}
_WORD_NUM_RE = re.compile(r"(?i)\b(twenty|thirty|forty|fifty|sixty)(?:[\s-]+(one|two|three|four|five|six|seven|eight|nine))?\b"
                          r"|\b(" + "|".join(k for k in _UNITS if k != "one") + r")\b")


def _reply_nums(reply):
    """Every number and time in a reply: digits, H:MM (with am/pm read), and number words two..sixty."""
    out = []
    for m in re.finditer(r"(?i)\b(\d{1,2}):(\d{2})\s*([ap])\.?m?\.?\b|\b(\d{1,2}):(\d{2})\b|\b(\d+)\s*([ap])\.?m\b|\d+", reply):
        if m.group(1):
            h = int(m.group(1)) % 12 + (12 if m.group(3).lower() == "p" else 0)
            out.append(("time", f"{h:02d}:{m.group(2)}", m.group(0)))
        elif m.group(4):
            out.append(("time", f"{int(m.group(4)):02d}:{m.group(5)}", m.group(0)))
        elif m.group(6):
            h = int(m.group(6)) % 12 + (12 if m.group(7).lower() == "p" else 0)
            out.append(("hour", str(h), m.group(0)))
        else:
            out.append(("num", m.group(0), m.group(0)))
    for m in _WORD_NUM_RE.finditer(reply):
        if m.group(1):
            out.append(("num", str(_TENS[m.group(1).lower()] + (_UNITS[m.group(2).lower()] if m.group(2) else 0)), m.group(0)))
        else:
            out.append(("num", str(_UNITS[m.group(3).lower()]), m.group(0)))
    return out


def _allowed(facts, date=""):
    ok = set()
    for f in facts:
        for n in f.get("nums") or []:
            if ":" in n:
                h, mi = n.split(":")
                h = int(h)
                ok |= {f"{h:02d}:{mi}", str(h), str(h % 12 or 12), str(int(mi))}
            else:
                ok.add(str(int(n)))
    try:
        d = dt.date.fromisoformat(date) if date else dt.date.today()
        ok |= {str(d.day), str(d.year), str(d.month)}
    except ValueError:
        pass
    return ok


def check_reply(reply, b):
    """-> (ok, why). A model's brief passes only when it says nothing the facts do not."""
    reply = str(reply or "").strip()
    if not reply:
        return False, "empty"
    if "[[" in reply:
        return False, "an action line"
    if len(reply.split()) > MAX_WORDS:
        return False, "too long"
    facts = b.get("facts") or []
    ok = _allowed(facts, b.get("date") or "")
    for kind, val, raw in _reply_nums(reply):
        v = val if kind == "time" else str(int(val))
        if v not in ok and not (kind == "time" and v.lstrip("0") in ok):
            return False, f"“{raw}” is not in the facts"
    low = reply.lower()
    for f in facts:
        if f.get("must") and f.get("keys") and not any(k.lower() in low for k in f["keys"]):
            return False, f"left out: {f['text'][:60]}"
    return True, ""


def checked(reply, b):
    ok, why = check_reply(reply, b)
    return {"ok": ok, "why": why, "text": reply.strip() if ok else b.get("plain") or EMPTY_DAY}


def briefed(now=None):
    with _LOCK:
        _D["last_brief_t"] = _now(now)
        if _D["brief_due"]:
            _D["seq"] += 1
        _D["brief_due"] = 0.0
    _STORE.changed()
    _STORE.flush()
    return True


# ---------------------------------------------------------------- a brief at a set time
def _awake():
    fn = _PAGE.get("awake")
    if fn is not None:
        return bool(fn())
    srv = sys.modules.get("luke_server")
    if srv is None or not hasattr(srv, "_PAGE"):
        m = sys.modules.get("__main__")
        srv = m if hasattr(m, "_PAGE") else None
    try:
        return bool(srv) and time.time() - float(srv._PAGE["awake"]) < 60
    except Exception:  # noqa: BLE001
        return False


def pending():
    """True while a brief is set for a time (the watcher thread keeps looking)."""
    try:
        p = luke_prefs.load()
    except Exception:  # noqa: BLE001
        return False
    return bool(p.get("brief_morning") or p.get("brief_evening") or _D["brief_due"])


def _to_phone(now):
    """The brief as a feed line and a push (no window in use, or quiet)."""
    try:
        doc = build(now if now is not None else None)
        b = brief(doc, "local")
        plain, safe = b["plain"], b.get("safe_plain") or b["plain"]
    except Exception as e:  # noqa: BLE001
        log(f"brief: {type(e).__name__}")
        return False
    try:
        import luke_phone
        f = luke_phone.add_feed({"kind": "event", "event": "brief", "text": plain})   # the feed is read over the tailnet
        if f:
            import luke_phone_push            # a push passes through Google: never a fact from a never-leaves connection
            luke_phone_push._queue_push("brief", dict(f, text=safe, body=safe if safe.strip() else "Your brief is ready."))
    except Exception as e:  # noqa: BLE001
        log(f"brief feed: {type(e).__name__}")
    return True


def brief_tick(now=None):
    """Called by the watcher every few seconds. -> "page" | "phone" | "" (what was done)."""
    t = _now(now)
    with _LOCK:
        due = _D["brief_due"]
    if due and t - due > BRIEF_WAIT_S:              # the page never took it
        with _LOCK:
            _D["brief_due"] = 0.0
            _D["seq"] += 1
        _STORE.changed()
        _to_phone(None)
        return "phone"
    try:
        p = luke_prefs.load()
    except Exception:  # noqa: BLE001
        return ""
    day = time.strftime("%Y-%m-%d", time.localtime(t))
    d0 = _day0(t)
    for slot in SLOTS:
        hm = p.get("brief_" + slot) or ""
        if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", hm):
            continue
        at = d0 + int(hm[:2]) * 3600 + int(hm[3:]) * 60
        key = f"{day}:{slot}"
        with _LOCK:
            if key in _D["brief_said"] or t < at:
                continue
            _D["brief_said"][key] = t
            for k in sorted(_D["brief_said"])[:-14]:
                _D["brief_said"].pop(k, None)
        _STORE.changed()
        _STORE.flush()
        if t - at > BRIEF_LATE_S:
            log(f"{slot} brief skipped: {int((t - at) // 60)} minutes late")
            continue
        quiet = luke_quiet.check(t, "brief")
        if _awake() and quiet.get("speak"):
            with _LOCK:
                _D["brief_due"] = t
                _D["seq"] += 1
            return "page"
        _to_phone(now)
        return "phone"
    return ""


# ---------------------------------------------------------------- routes (luke_brain dispatches /brain/today*)
def page_get(q):
    fresh = (q.get("fresh") or [""])[0] in ("1", "true")
    doc = build(fresh=fresh)
    out = public(doc)
    if (q.get("brief") or [""])[0] in ("1", "true"):
        b = brief(doc, since=True)
        bid = uuid.uuid4().hex[:12]
        with _LOCK:                           # /check reads these same facts, never a rebuilt copy whose minutes moved
            _BRIEFS[bid] = (time.time(), b)
            for k in [k for k, (t0, _b) in _BRIEFS.items() if time.time() - t0 > BRIEF_KEEP_S]:
                _BRIEFS.pop(k, None)
            _LAST_BRIEF.update(t=time.time(), sources=b.get("sources") or [], items=b.get("items") or [],
                               since=b.get("since_key") or "")
        out["brief"] = {k: v for k, v in b.items() if k not in ("sources", "items")}
        out["brief"]["id"] = bid
    if isinstance(out.get("since"), dict):     # said already? (the cached doc may be older than the ack)
        try:
            import luke_since
            out["since"]["acked"] = luke_since.acked(out["since"].get("key"))
        except Exception:  # noqa: BLE001
            pass
    return out


_BRIEFS = {}
BRIEF_KEEP_S = 300
_LAST_BRIEF = {"t": 0.0, "sources": [], "items": []}


def last_brief_sources(max_age_s=300):
    """The connection names and item ids the latest brief's facts came from (the relay records them as sent out)."""
    with _LOCK:
        if time.time() - float(_LAST_BRIEF.get("t") or 0) > max_age_s:
            return [], []
        return list(_LAST_BRIEF.get("sources") or []), list(_LAST_BRIEF.get("items") or [])


def _since_said(bid):
    """1.3.1 item 23: the brief with id `bid` (else the latest, within 300 s) was given: its "since you left" block is
    never said again."""
    with _LOCK:
        hit = _BRIEFS.get(bid) if bid else None
        if hit:
            key = (hit[1] or {}).get("since_key") or ""
        else:
            key = _LAST_BRIEF.get("since") or "" if time.time() - float(_LAST_BRIEF.get("t") or 0) <= BRIEF_KEEP_S else ""
    if key:
        try:
            import luke_since
            luke_since.ack(key)
        except Exception as e:  # noqa: BLE001
            log(f"since ack: {type(e).__name__}")


def page_post(path, d):
    if path == "/brain/today/check":
        with _LOCK:
            hit = _BRIEFS.get(str(d.get("id") or ""))
        b = hit[1] if hit else brief(build(), since=True)
        return checked(str(d.get("reply") or "")[:4000], b)
    if path == "/brain/today/briefed":
        _since_said(str(d.get("id") or ""))
        return {"ok": briefed()}
    return {"ok": False, "error": "not_found"}


def phone_get(fresh=False):
    """GET /phone/today[?fresh=1]: the phone's pull to refresh rebuilds a copy older than 15 s (FRESH_MIN_S)."""
    doc = build(fresh=bool(fresh))
    out = public(doc)
    out["brief"] = {"plain": brief(doc, "local")["plain"]}
    return out
