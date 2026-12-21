"""Today's Record (1.3): the action ledger (luke_timeline.actions) and what left this PC (luke_egress), for the page,
the phone and the doctor; and Undo for an entry of the ledger.

An entry can be undone when it carries an `undo` ({kind, ref}), is not undone already, and is at most UNDO_DAYS old.
Each kind is undone by the module that made it: rule -> luke_rules.remove, memory -> luke_learn.forget, trigger ->
luke_triggers.drop, task -> luke_tasks.undo, away -> luke_remote.set_away (back to what it was), connection ->
luke_connect.set_flags (back to the flags it had, kept in ref as JSON). An undo is written as an "undone" line for the
entry and a new entry "Undid: …".
"""
import json
import time

UNDO_DAYS = 30
TABS = ("actions", "sent")


def _tl():
    import luke_timeline
    return luke_timeline


def undo(entry_id, who="pc"):
    """-> (ok, line to show)."""
    T = _tl()
    e = T.get(str(entry_id or "")[:12])
    if not e:
        return False, "I can't find that in the record."
    if e.get("undone"):
        return False, "That has already been undone."
    u = e.get("undo")
    if not u:
        return False, "That can't be undone from here."
    if time.time() - float(e.get("t") or 0) > UNDO_DAYS * 86400:
        return False, "That's too long ago to undo."
    kind, ref = u["kind"], u["ref"]
    try:
        ok, why = _undo_one(kind, ref, e)
    except Exception as ex:  # noqa: BLE001
        ok, why = False, f"That didn't work ({type(ex).__name__})."
    if not ok:
        return False, why or "That couldn't be undone."
    T.mark_undone(e["id"])
    line = "Undid: " + (e.get("line") or e.get("action") or "that")
    T.record(e["action"], line, who=who if who in T.WHO else "pc", said="", folder=e.get("folder") or "",
             name=e.get("name") or "", result="ok", ref=e["id"])
    return True, line


def _undo_one(kind, ref, e):
    if kind == "rule":
        import luke_rules
        folder, _, rule = ref.partition("|")
        return luke_rules.remove(folder, rule, e.get("name") or "", record=False)
    if kind == "memory":
        import luke_learn
        gone, _ = luke_learn.forget(note_id=ref, record=False)
        return bool(gone), ("" if gone else "That memory is already gone.")
    if kind == "trigger":
        import luke_triggers
        return (True, "") if luke_triggers.drop(ref) else (False, "That instruction has already fired or gone.")
    if kind == "task":
        import luke_tasks
        ok, line, _t = luke_tasks.undo(ref, "pc", record=False)
        return ok, line
    if kind == "away":
        import luke_remote
        luke_remote.set_away(on=(ref == "on"), who="pc", record=False)
        return True, ""
    if kind == "connection":
        import luke_connect
        try:
            d = json.loads(ref)
        except ValueError:
            return False, "I can't read what that connection was set to."
        cid = str(d.pop("id", "") or "") if isinstance(d, dict) else ""
        flags = {k: v for k, v in (d if isinstance(d, dict) else {}).items() if k in luke_connect.FLAG_TYPES}
        if not cid or not flags:
            return False, "I can't read what that connection was set to."
        r = luke_connect.set_flags_ex(cid, flags, record=False)
        return bool(r.get("ok")), r.get("error") or ""
    return False, "That can't be undone from here."


# ---------------------------------------------------------------- what the page and the phone are shown
def _days(q):
    try:
        return max(1, min(30, int((q.get("days") or ["1"])[0])))
    except ValueError:
        return 1


def _limit(q):
    try:
        return max(1, min(500, int((q.get("limit") or ["200"])[0])))
    except ValueError:
        return 200


def _with_labels(e, now):
    import luke_when
    return dict(e, t_hm=time.strftime("%H:%M", time.localtime(e["t"])), t_label=luke_when.label(e["t"], now))


def today():
    import luke_egress
    T = _tl()
    now = time.time()
    s = luke_egress.today_summary(now)
    n = sum(1 for e in T.actions(T.day_start(now), 100000) if not e["line"].startswith("Undid:"))
    return {"actions": n, "sent": s["sent"], "left_pc": s["left_pc"], "since_hm": s["since_hm"]}


def view(q, phone=False):
    """GET /brain/record and /phone/ledger: {"tab", "days", "items", "today"}."""
    import luke_egress
    tab = (q.get("tab") or ["actions"])[0]
    tab = tab if tab in TABS else "actions"
    days, limit = _days(q), _limit(q)
    now = time.time()
    since = _tl().day_start(now) - (days - 1) * 86400
    if tab == "actions":
        items = [_with_labels(e, now) for e in _tl().actions(since, limit)]
        if phone:                       # read only there: no Undo
            items = [dict(e, undo=None, can_undo=False) for e in items]
        else:
            items = [dict(e, can_undo=bool(e.get("undo")) and not e["undone"]
                          and now - e["t"] <= UNDO_DAYS * 86400) for e in items]
    else:
        items = [_with_labels(e, now) for e in luke_egress.list(since, limit)]
    return {"tab": tab, "days": days, "items": items, "today": today()}


def page_get(q):
    return view(q)


def page_post(path, d):
    if path == "/brain/record/undo":
        ok, line = undo(str(d.get("id") or ""), "pc")
        return {"ok": ok, "text": line}
    return {"ok": False, "error": "not_found"}


def report_counts(now=None):
    """doctor.py --report: counts only. {"actions": {"today", "7d"}, "sent": {"today": {purpose: n}, "7d": {...}}}."""
    import luke_egress
    T = _tl()
    now = now or time.time()
    return {"actions": {"today": len(T.actions(T.day_start(now), 100000)), "7d": len(T.actions(now - 7 * 86400, 100000))},
            "sent": {"today": luke_egress.counts(max(0.0, (now - T.day_start(now)) / 86400), now),
                     "7d": luke_egress.counts(7, now)}}
