"""The user's list and reminders (1.3): "remind me at five to call the garage", "add printer paper to my list",
"I've called the garage", "snooze that", "every weekday at 8:30 remind me about stand-up notes".

The model writes [[do: remind | when | text]] or [[do: task | add|done|drop|snooze|undo | …]]; luke_brain gates them on
the user's own words (ask_first) and calls this module. The server owns every time: luke_when reads the words, this
module keeps the list, and the one watcher thread in luke_triggers calls tick() every few seconds while a reminder is
waiting. A reminder that comes due is said aloud unless it is quiet hours, a calendar event is on, or spoken reminders
are off (luke_quiet); it is always a card on the page, a line in the phone's feed and a push to the phone. Reminders
that came due while Luke was not running are said once, together ("While I was off: …").

State: interface\\luke_tasks.json (git-ignored), memory only until the server's enable(); written through
luke_persist.Store and flushed at once after every change the user can see.

    task    {"id": "t"+8 hex, "text", "kind": "task"|"reminder", "due": epoch|None, "due_hm", "due_label",
             "every": rule|None, "state": "open"|"done"|"dropped", "overdue", "snoozed_until", "created", "done_t",
             "origin": "pc"|"phone"|"settings", "fired_t"}
    fired   {"seq", "t", "id", "text", "line": "Reminder: call the garage.", "speak", "why_quiet", "missed", "said"}
"""
import re
import secrets
import sys
import threading
import time

import luke_persist
import luke_quiet  # noqa: F401  (registers the quiet-hours checks in luke_prefs)
import luke_when

MAX_TASKS = 500
MAX_OPEN = 300
KEEP_DONE_S = 30 * 86400
CHANGES_KEEP = 50
FIRED_KEEP = 60
UNDO_S = 600
REF_S = 600
OVERDUE_S = 3600
_LOCK = threading.RLock()
_D = {"v": 1, "seq": 0, "tasks": [], "changes": [], "fired": [], "last_ref": {}}
_FLAGS = {"on": False, "caught_up": False}
ORIGINS = ("pc", "phone", "settings", "trigger", "schedule", "system")


def _snapshot():
    with _LOCK:
        return {k: _D[k] for k in ("v", "seq", "tasks", "changes", "fired", "last_ref")}


_STORE = luke_persist.Store("tasks", _snapshot)


def enable(path):
    """Start keeping the list in `path` (the server, once, at start). Takes back what the file holds."""
    data = _STORE.enable(path)
    with _LOCK:
        if isinstance(data, dict):
            _D["seq"] = int(data.get("seq") or 0) if str(data.get("seq") or 0).isdigit() else 0
            _D["tasks"] = [t for t in data.get("tasks") or [] if isinstance(t, dict) and t.get("id") and t.get("text")][-MAX_TASKS:]
            _D["changes"] = [c for c in data.get("changes") or [] if isinstance(c, dict)][-CHANGES_KEEP:]
            _D["fired"] = [f for f in data.get("fired") or [] if isinstance(f, dict)][-FIRED_KEEP:]
            _D["last_ref"] = data.get("last_ref") if isinstance(data.get("last_ref"), dict) else {}
        _FLAGS["on"] = True
    return True


def disable():
    """For tests: back to memory only, empty."""
    _STORE.disable()
    with _LOCK:
        _D.update(v=1, seq=0, tasks=[], changes=[], fired=[], last_ref={})
        _FLAGS.update(on=False, caught_up=False)


def _changed(flush=True):
    """Something the user can see changed: the seq moves and the file is written now."""
    _D["seq"] = int(_D.get("seq") or 0) + 1
    _STORE.changed()
    if flush:
        _STORE.flush()


def log(msg):
    try:
        import luke_phone
        luke_phone.log("tasks: " + msg)
    except Exception:  # noqa: BLE001
        pass


# ---------------------------------------------------------------- what the user sees
def _now():
    return time.time()


def public(t, now=None):
    now = _now() if now is None else now
    due = t.get("due")
    return {"id": t["id"], "text": t["text"], "kind": t.get("kind") or "task", "due": due,
            "due_hm": time.strftime("%H:%M", time.localtime(due)) if due else "",
            "due_label": luke_when.label(due, now) if due else "",
            "every": t.get("every"), "state": t.get("state") or "open", "overdue": _overdue(t, now),
            "snoozed_until": t.get("snoozed_until"), "created": t.get("created"), "done_t": t.get("done_t"),
            "origin": t.get("origin") or "pc", "fired_t": t.get("fired_t"), "top": t.get("top") or ""}


def _overdue(t, now):
    return (t.get("state") == "open" and not t.get("every") and bool(t.get("due")) and now - float(t["due"]) > OVERDUE_S)


def seq():
    with _LOCK:
        return int(_D.get("seq") or 0)


def list_open():
    with _LOCK:
        now = _now()
        return [public(t, now) for t in _D["tasks"] if t.get("state") == "open"]


def stats_part():
    with _LOCK:
        now = _now()
        op = [t for t in _D["tasks"] if t.get("state") == "open"]
        return {"seq": int(_D.get("seq") or 0), "open": len(op), "due": sum(1 for t in op if t.get("fired_t")),
                "overdue": sum(1 for t in op if _overdue(t, now))}


def pending():
    """True while a reminder is waiting to come due (the watcher thread keeps running for it)."""
    with _LOCK:
        return any(t.get("state") == "open" and t.get("due") and t.get("fired_due") != t.get("due") for t in _D["tasks"])


def next_due():
    with _LOCK:
        ds = [float(t["due"]) for t in _D["tasks"] if t.get("state") == "open" and t.get("due") and t.get("fired_due") != t.get("due")]
    return min(ds) if ds else None


def fired(since=0):
    with _LOCK:
        return [dict(f) for f in _D["fired"] if int(f.get("seq") or 0) > since]


def context_lines():
    """What Claude is shown about the list (luke_brain.context)."""
    with _LOCK:
        now = _now()
        op = sorted((t for t in _D["tasks"] if t.get("state") == "open"), key=lambda t: t.get("created") or 0)
    out = []
    if not op:
        return ["YOUR LIST: empty (no open tasks or reminders)."]

    def one(t):
        bits = [t["id"]]
        if t.get("every"):
            bits.append(t["every"].get("label") or "repeating")
            if t.get("due"):
                bits.append("next " + luke_when.label(t["due"], now))
        elif t.get("due"):
            bits.append(("was due " if t["due"] < now else "due ") + luke_when.label(t["due"], now))
        if t.get("fired_t"):
            bits.append("reminded, not done yet")
        return f"“{t['text']}” ({', '.join(bits)})"
    out.append("YOUR LIST (open tasks, oldest first; mark one done with [[do: task | done | its words or id]]): " +
               "; ".join(one(t) for t in op[:12]) + (f"; and {len(op) - 12} more" if len(op) > 12 else "") + ".")
    rep = [t for t in op if t.get("every")]
    if rep:
        out.append("REMINDERS SET (repeating): " + "; ".join(f"{t['every'].get('label')}: “{t['text']}”" for t in rep[:8]) + ".")
    return out


# ---------------------------------------------------------------- finding one
_STOP = {"the", "a", "an", "to", "my", "of", "and", "for", "about", "that", "this", "it", "on", "in", "at", "with",
         "list", "task", "reminder", "remind", "me", "please", "done", "off", "tick", "mark"}


def _words(s):
    return [w for w in re.findall(r"[a-z0-9]+", str(s or "").lower()) if w not in _STOP and len(w) >= 3]


def _get(tid):
    return next((t for t in _D["tasks"] if t["id"] == tid), None)


def _last_ref(now=None):
    now = _now() if now is None else now
    r = _D.get("last_ref") or {}
    if r.get("task_id") and now - float(r.get("t") or 0) < REF_S:
        t = _get(r["task_id"])
        if t:
            return t
    return None


def _touch(t, now=None):
    _D["last_ref"] = {"task_id": t["id"], "t": round(_now() if now is None else now, 1)}


def _find(ref, states=("open",)):
    ref = str(ref or "").strip()
    pool = [t for t in _D["tasks"] if t.get("state") in states]
    if re.fullmatch(r"t[0-9a-f]{8}", ref):
        return [t for t in pool if t["id"] == ref]
    if not ref or re.fullmatch(r"(?i)(?:it|that|this|that one|this one|the reminder|the task|that reminder|that task)", ref):
        t = _last_ref()
        return [t] if t and t in pool else []
    want = _words(ref)
    if not want:
        return []
    scored = []
    for t in pool:
        have = _words(t["text"])
        hit = sum(1 for w in want if w in have or any(len(w) >= 5 and len(h) >= 5 and h[:5] == w[:5] for h in have))
        if hit and hit * 2 >= len(want):
            scored.append((hit / max(len(want), len(have)), hit, t))
    if not scored:
        return []
    best = max(s[1] for s in scored)
    top = [s for s in scored if s[1] == best]
    if len(top) > 1:
        bestr = max(s[0] for s in top)
        top = [s for s in top if s[0] == bestr]
    return [s[2] for s in top]


def find(ref):
    with _LOCK:
        return [public(t) for t in _find(ref)]


def is_last_ref(tid):
    with _LOCK:
        t = _last_ref()
        return bool(t and t["id"] == tid)


# ---------------------------------------------------------------- changes
def _record(op, t, before, origin):
    cid = "c" + secrets.token_hex(4)
    _D["changes"] = (_D["changes"] + [{"id": cid, "t": round(_now(), 1), "task_id": t["id"], "op": op,
                                       "before": dict(before) if before else None, "origin": origin}])[-CHANGES_KEEP:]
    return cid


def _prune(now):
    keep = [t for t in _D["tasks"] if t.get("state") == "open" or now - float(t.get("done_t") or t.get("created") or now) < KEEP_DONE_S]
    _D["tasks"] = keep[-MAX_TASKS:]


def _clean(text):
    try:
        import luke_screen
        text = luke_screen.clean_typed(str(text or ""))
    except Exception:  # noqa: BLE001
        text = str(text or "")
    text = re.sub(r"\s+", " ", text).strip().strip(" .,;:")
    return text[:300]


def _feed_change(line, t, op, origin):
    """A change made at the PC: a quiet line on the phone (its own changes it already shows)."""
    if origin == "phone":
        return
    try:
        import luke_phone
        luke_phone.add_feed({"kind": "event", "event": "task", "task_id": t["id"], "text": line, "op": op})
    except Exception:  # noqa: BLE001
        pass


def _ledger(line, t, op, origin, cid):
    """The record (1.3): every change to the list, with Undo (the change id). Never raises."""
    try:
        import luke_timeline
        action = "remind" if op == "add" and t.get("kind") == "reminder" else "task"
        luke_timeline.record(action, line, who=origin if origin in luke_timeline.WHO else "pc",
                             undo={"kind": "task", "ref": cid} if cid and op != "undo" else None, ref=t.get("id") or "")
    except Exception:  # noqa: BLE001
        pass


def _after(line, t, op, origin, cid="", record=True):
    if record:
        _ledger(line, t, op, origin, cid)
    _feed_change(line, t, op, origin)
    if t.get("due") and t.get("state") == "open":
        try:
            import luke_triggers
            luke_triggers.start()
        except Exception:  # noqa: BLE001
            pass


def add(text, when_text="", origin="pc", said="", due_at=None, top=""):
    """-> (ok, line, task|None, change id). due_at: a time the server worked out itself (the wrap-up's top three, 1.3.1);
    top: "YYYY-MM-DD", the day this is one of his top three for (the brief opens with them, luke_today)."""
    origin = origin if origin in ORIGINS else "pc"
    text, wt, now = _clean(text), " ".join(str(when_text or "").split())[:200], _now()
    due, every = None, None
    top = top if isinstance(top, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", top) else ""
    if due_at is not None:
        due, wt = float(due_at), ""
    if wt:
        r = luke_when.parse(wt, now)
        if not r["ok"]:
            if wt.lower() != text.lower():
                why = (r.get("why") or "").strip()
                if why and why not in ("There was no time in that.", "I couldn't find a time in that."):   # its own reason
                    return False, f"{why.rstrip('.')}: “{wt}”.", None, ""
                return False, f"I couldn't tell when: “{wt}”.", None, ""
        else:
            if wt.lower() == text.lower():
                text = _clean(r["rest"]) or text
            every = r["every"]
            due = luke_when.next_after(every, now) if every else r["at"]
    if not text:
        return False, "What should I put on your list?", None, ""
    if due is not None and due <= now:
        return False, f"{luke_when.label(due, now)} has already passed, so I didn't set it.", None, ""
    with _LOCK:
        _prune(now)
        if sum(1 for t in _D["tasks"] if t.get("state") == "open") >= MAX_OPEN:
            return False, "Your list is full. Mark a few things done first.", None, ""
        dup = next((t for t in _D["tasks"] if t.get("state") == "open" and t["text"].lower() == text.lower()
                    and t.get("due") == due and t.get("every") == every), None)
        if dup:
            _touch(dup, now)
            return True, f"That's already on your list: {text}.", public(dup, now), ""
        t = {"id": "t" + secrets.token_hex(4), "text": text, "kind": "reminder" if (due or every) else "task", "due": due,
             "every": every, "state": "open", "snoozed_until": None, "created": round(now, 1), "done_t": None,
             "origin": origin, "fired_t": None, "fired_due": None, "said": str(said or "")[:400]}
        if top:
            t["top"] = top
        _D["tasks"].append(t)
        _touch(t, now)
        cid = _record("add", t, None, origin)
        _changed()
        pub = public(t, now)
    if every:
        line = f"{every['label'][0].upper() + every['label'][1:]} I'll remind you: {text}."
    elif due:
        line = f"Reminder set: {luke_when.label(due, now)} — {text}."
    else:
        line = f"Added to your list: {text}."
    log(f"{origin} added {t['kind']}")
    _after(line, t, "add", origin, cid)
    return True, line, pub, cid


def _one(ref, verb):
    """-> (task, error line)."""
    hits = _find(ref)
    if not hits:
        return None, (f"I couldn't find “{str(ref).strip()}” on your list." if str(ref or "").strip() and
                      not re.fullmatch(r"(?i)it|that|this", str(ref).strip()) else f"Which one should I {verb}?")
    if len(hits) > 1:
        names = [f"“{t['text']}”" for t in hits[:3]]
        return None, "Which one: " + (", ".join(names[:-1]) + " or " + names[-1]) + "?"
    return hits[0], ""


def done(ref, origin="pc"):
    origin = origin if origin in ORIGINS else "pc"
    now = _now()
    with _LOCK:
        t, why = _one(ref, "mark done")
        if not t:
            return False, why, None
        before = dict(t)
        if t.get("every"):
            if t.get("fired_t"):
                t["fired_t"] = None                   # this occurrence is done; the next one is already set
            else:
                t["due"] = luke_when.next_after(t["every"], max(float(t.get("due") or now), now))
                t["fired_due"] = None
            line = f"Done: {t['text']}. Next: {luke_when.label(t['due'], now)}." if t.get("due") else f"Done: {t['text']}."
        else:
            t.update(state="done", done_t=round(now, 1), fired_t=None)
            line = f"Done: {t['text']}."
        _touch(t, now)
        cid = _record("done", t, before, origin)
        _changed()
        pub = public(t, now)
    _after(line, t, "done", origin, cid)
    return True, line, pub


def drop(ref, origin="pc"):
    origin = origin if origin in ORIGINS else "pc"
    now = _now()
    with _LOCK:
        t, why = _one(ref, "drop")
        if not t:
            return False, why, None
        before = dict(t)
        t.update(state="dropped", done_t=round(now, 1), fired_t=None)
        line = f"I've stopped reminding you: {t['text']}." if t.get("every") else f"Dropped from your list: {t['text']}."
        _touch(t, now)
        cid = _record("drop", t, before, origin)
        _changed()
        pub = public(t, now)
    _after(line, t, "drop", origin, cid)
    return True, line, pub


def snooze(ref, when_text="", minutes=0, origin="pc"):
    origin = origin if origin in ORIGINS else "pc"
    now = _now()
    wt = " ".join(str(when_text or "").split())[:200]
    if wt and re.fullmatch(r"\d{1,4}", wt):
        minutes, wt = int(wt), ""
    if wt:
        r = luke_when.parse(wt, now)
        if not r["ok"] or not r["at"]:
            return False, f"I couldn't tell until when: “{wt}”.", None
        at = r["at"]
    else:
        try:
            minutes = int(minutes or 10)
        except (TypeError, ValueError):
            minutes = 10
        at = now + max(1, min(minutes, 7 * 24 * 60)) * 60
    if at <= now:
        return False, "That time has already passed.", None
    with _LOCK:
        t, why = _one(ref, "snooze")
        if not t:
            return False, why, None
        before = dict(t)
        t.update(due=at, snoozed_until=at, fired_t=None, fired_due=None, kind="reminder")
        line = f"Snoozed: {luke_when.label(at, now)} — {t['text']}."
        _touch(t, now)
        cid = _record("snooze", t, before, origin)
        _changed()
        pub = public(t, now)
    _after(line, t, "snooze", origin, cid)
    return True, line, pub


def last_change(task_id):
    with _LOCK:
        return next((c["id"] for c in reversed(_D["changes"]) if c.get("task_id") == task_id), "")


def undo(change_id="", origin="pc", record=True):
    """record: write it in the record (1.3); the record's own Undo writes its line itself."""
    now = _now()
    with _LOCK:
        if change_id:
            c = next((x for x in _D["changes"] if x["id"] == change_id), None)
        else:
            c = next((x for x in reversed(_D["changes"]) if x.get("origin") == origin and now - float(x.get("t") or 0) < UNDO_S), None)
        if not c:
            return False, "There's nothing of mine to undo on your list.", None
        t = _get(c["task_id"])
        if c.get("before") is None:
            if t:
                _D["tasks"].remove(t)
            line = f"Undone: {t['text'] if t else 'that'} is off your list."
            pub = None
        else:
            b = dict(c["before"])
            if t:
                t.clear()
                t.update(b)
            else:
                _D["tasks"].append(b)
                t = b
            line = {"done": f"Undone: {t['text']} is back on your list.", "drop": f"Undone: {t['text']} is back on your list.",
                    "snooze": f"Undone: {t['text']} is back to {luke_when.label(t['due'], now) if t.get('due') else 'no time'}."
                    }.get(c["op"], f"Undone: {t['text']}.")
            _touch(t, now)
            pub = public(t, now)
        _D["changes"] = [x for x in _D["changes"] if x["id"] != c["id"]]
        _changed()
    try:
        import luke_timeline
        luke_timeline.mark_undone_ref("task", c["id"])
    except Exception:  # noqa: BLE001
        pass
    if t:
        _after(line, t, "undo", origin, record=record)
    return True, line, pub


# ---------------------------------------------------------------- coming due
def _speak_check(now):
    try:
        import luke_prefs
        if luke_prefs.get("speak_reminders") is False:
            return {"speak": False, "why": "spoken reminders are off"}
    except Exception:  # noqa: BLE001
        pass
    return luke_quiet.check(now, "reminder")


def _fire_item(tid, text, line, now, chk, missed=False):
    _D["seq"] = int(_D.get("seq") or 0) + 1
    it = {"seq": _D["seq"], "t": round(now, 1), "id": tid, "text": text, "line": line, "speak": bool(chk["speak"]),
          "why_quiet": chk["why"], "missed": missed, "said": False}
    _D["fired"] = (_D["fired"] + [it])[-FIRED_KEEP:]
    return it


def top_line(texts):
    """'Your top three for today: a, b and c.' (one or two when fewer were kept)."""
    texts = [x for x in texts if x]
    words = {1: "Your top one", 2: "Your top two", 3: "Your top three"}.get(len(texts), f"Your top {len(texts)}")
    body = texts[0] if len(texts) == 1 else ", ".join(texts[:-1]) + " and " + texts[-1]
    return f"{words} for today: {body}."


def _top_check(chk, now):
    """The morning brief already opened with them today: shown, not said again."""
    if not chk.get("speak"):
        return chk
    try:
        import luke_today
        day0 = time.mktime(time.localtime(now)[:3] + (0, 0, 0, 0, 0, -1))
        if float(luke_today._D.get("last_brief_t") or 0) >= day0:
            return {"speak": False, "why": "they were in your brief"}
    except Exception:  # noqa: BLE001
        pass
    return chk


def tick(now=None):
    """Reminders that have come due: one fired item each (said, shown, sent to the phone). -> [fired items]."""
    now = _now() if now is None else float(now)
    out, info = [], []

    def _due():
        return [t for t in _D["tasks"] if t.get("state") == "open" and t.get("due") and float(t["due"]) <= now
                and t.get("fired_due") != t.get("due")]
    with _LOCK:
        if not _due():
            return []
    chk = _speak_check(now)       # may read a calendar over the network: never while the list is locked
    with _LOCK:
        due = _due()
        if not due:
            return []
        tops = []
        for t in sorted(due, key=lambda t: t["due"]):
            when = float(t["due"])
            t["fired_due"], t["fired_t"] = t["due"], round(now, 1)
            if t.get("top") and not t.get("every"):
                tops.append((t, when))                # the wrap-up's top three (1.3.1): said once, together
                continue
            if t.get("every"):
                t["due"] = luke_when.next_after(t["every"], max(when, now))
            it = _fire_item(t["id"], t["text"], f"Reminder: {t['text']}.", now, chk)
            _touch(t, now)
            out.append(it)
            info.append((it, when, t))
        if tops:
            it = _fire_item(tops[0][0]["id"] if len(tops) == 1 else "", ", ".join(t["text"] for t, _w in tops),
                            top_line([t["text"] for t, _w in tops]), now, _top_check(chk, now))
            out.append(it)
            info.append((it, tops[0][1], tops[0][0]))
        _STORE.changed()
    _STORE.flush()
    for it, when, t in info:
        _announce(it, when, t)
    return out


def catch_up(now=None):
    """At start, once: reminders that came due while Luke was not running are said in one line ("While I was off: …").
    Repeating ones move on to their next time; one-offs stay open and overdue. -> [fired item] (one, or none)."""
    now = _now() if now is None else float(now)
    with _LOCK:
        if _FLAGS["caught_up"]:
            return []
        if not any(t.get("state") == "open" and t.get("due") and float(t["due"]) < now - 60
                   and t.get("fired_due") != t.get("due") for t in _D["tasks"]):
            _FLAGS["caught_up"] = True
            return []
    chk = _speak_check(now)       # outside the lock (a calendar read)
    with _LOCK:
        if _FLAGS["caught_up"]:
            return []
        _FLAGS["caught_up"] = True
        late = sorted((t for t in _D["tasks"] if t.get("state") == "open" and t.get("due") and float(t["due"]) < now - 60
                       and t.get("fired_due") != t.get("due")), key=lambda t: t["due"])
        if not late:
            return []
        parts = []
        for t in late:
            d = float(t["due"])
            when = time.strftime("%H:%M", time.localtime(d)) if time.localtime(d)[:3] == time.localtime(now)[:3] else luke_when.label(d, now)
            parts.append(f"{t['text']} ({when})")
            t["fired_due"], t["fired_t"] = t["due"], round(now, 1)
            if t.get("every"):
                t["due"] = luke_when.next_after(t["every"], now)
        line = "While I was off: " + ", ".join(parts[:8]) + (f", and {len(parts) - 8} more" if len(parts) > 8 else "") + "."
        it = _fire_item(late[0]["id"] if len(late) == 1 else "", ", ".join(t["text"] for t in late[:8]), line, now, chk, missed=True)
        _STORE.changed()
    _STORE.flush()
    try:
        import luke_phone
        f = luke_phone.add_feed({"kind": "event", "event": "missed", "text": line})
        if f:
            import luke_phone_push
            luke_phone_push._queue_push("reminder", dict(f, body=line, task_id="", due=0))
    except Exception as e:  # noqa: BLE001
        log(f"missed feed: {type(e).__name__}")
    log(f"missed while off: {len(late)}")
    return [it]


def ack(seq_n):
    """The page said a fired item aloud (a missed line is said only once)."""
    try:
        seq_n = int(seq_n)
    except (TypeError, ValueError):
        return False
    with _LOCK:
        hit = next((f for f in _D["fired"] if int(f.get("seq") or 0) == seq_n), None)
        if not hit or hit.get("said"):
            return bool(hit)
        hit["said"] = True
        _STORE.changed()
    _STORE.flush()
    return True


def _page_awake():
    srv = sys.modules.get("luke_server")
    if srv is None or not hasattr(srv, "_PAGE"):
        m = sys.modules.get("__main__")
        srv = m if hasattr(m, "_PAGE") else None
    try:
        return bool(srv) and time.time() - float(srv._PAGE["awake"]) < 60
    except Exception:  # noqa: BLE001
        return False


def _notify(key, title, body):
    try:
        import luke_term
        luke_term.notify(key, title, body)
    except Exception:  # noqa: BLE001
        pass


def _announce(it, when, t):
    """A reminder came due: the phone's feed and push, and a system notification when no Luke window is in use."""
    label = luke_when.label(when, it["t"])
    try:
        import luke_phone
        f = luke_phone.add_feed({"kind": "event", "event": "reminder", "task_id": it["id"], "text": it["text"],
                                 "due": when, "due_label": label, "line": it["line"]})
        if f:
            import luke_phone_push
            luke_phone_push._queue_push("reminder", dict(f, body=it["line"], task_id=it["id"], due=when))
    except Exception as e:  # noqa: BLE001
        log(f"reminder feed: {type(e).__name__}")
    if not _page_awake():
        _notify(f"rem:{it['id']}:{int(when)}", "Reminder", it["text"])


# ---------------------------------------------------------------- routes (gated by luke_brain / the phone handler)
def page_get(q):
    """GET /brain/tasks?since=N -> {seq, tasks (open + done today), fired (since N), unsaid (missed, not yet said)}."""
    try:
        since = int((q.get("since") or ["0"])[0] or 0)
    except (TypeError, ValueError):
        since = 0
    now = _now()
    day0 = time.mktime(time.localtime(now)[:3] + (0, 0, 0, 0, 0, -1))
    with _LOCK:
        ts = [public(t, now) for t in _D["tasks"] if t.get("state") == "open" or float(t.get("done_t") or 0) >= day0]
        fr = [dict(f) for f in _D["fired"] if int(f.get("seq") or 0) > since]
        uns = [dict(f) for f in _D["fired"] if f.get("missed") and not f.get("said")]
        r = _last_ref(now)
        return {"seq": int(_D.get("seq") or 0), "tasks": ts, "fired": fr, "unsaid": uns,
                "last_ref": r["id"] if r else ""}


def phone_get():
    """GET /phone/tasks -> {tasks, fired (the last ten)}."""
    now = _now()
    with _LOCK:
        day0 = time.mktime(time.localtime(now)[:3] + (0, 0, 0, 0, 0, -1))
        return {"seq": int(_D.get("seq") or 0),
                "tasks": [public(t, now) for t in _D["tasks"] if t.get("state") == "open" or float(t.get("done_t") or 0) >= day0],
                "fired": [dict(f) for f in _D["fired"][-10:]]}


def page_post(d, origin="pc"):
    """{op: add|done|snooze|drop|undo|ack, id?, text?, when?, minutes?, seq?} -> {ok, text, task?, change?}."""
    op = str(d.get("op") or "")
    ref = str(d.get("id") or d.get("text") or "")[:300]
    if op == "add":
        ok, line, task, cid = add(str(d.get("text") or "")[:600], str(d.get("when") or "")[:200], origin, str(d.get("said") or "")[:600])
        return {"ok": ok, "text": line, "task": task, "change": cid}
    if op == "ack":
        return {"ok": ack(d.get("seq")), "text": ""}
    if op == "undo":
        ok, line, task = undo(str(d.get("id") or "")[:12] if str(d.get("id") or "").startswith("c") else "", origin)
        return {"ok": ok, "text": line, "task": task}
    if op in ("done", "drop", "snooze"):
        if op == "snooze":
            ok, line, task = snooze(ref, str(d.get("when") or "")[:200], d.get("minutes") or 0, origin)
        else:
            ok, line, task = (done if op == "done" else drop)(ref, origin)
        return {"ok": ok, "text": line, "task": task, "change": last_change(task["id"]) if ok and task else ""}
    return {"ok": False, "text": "I don't know that one."}
