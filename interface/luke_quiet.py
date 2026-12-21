"""When Luke may say something aloud that nobody asked for (1.3): a reminder, a brief, a nudge.

    check(now=None, kind="reminder") -> {"speak": bool, "why": "" | "quiet hours" | "during <event title>"}
    in_event(now=None) -> the title of a timed calendar event happening now, or ""

Quiet hours come from the prefs quiet_on / quiet_from / quiet_to ("22:00" to "07:00" by default; a window that
crosses midnight works; from == to means none). An event is a timed (not all-day) event from a calendar connection
that is switched on (luke_connect.calendar_events). Outside both he may speak; inside, the page shows a card and the
phone gets the push instead. Nothing here raises: any failure means "may speak".
"""
import datetime as dt
import re
import time

import luke_prefs

HM_RE = re.compile(r"^(?:|([01]\d|2[0-3]):[0-5]\d)$")


def _hm_ok(v):
    if isinstance(v, str) and HM_RE.match(v):
        return True, ""
    return False, "A time is written as HH:MM, for example 22:00."


luke_prefs.VALIDATORS.setdefault("quiet_from", _hm_ok)
luke_prefs.VALIDATORS.setdefault("quiet_to", _hm_ok)


def _mins(hm):
    try:
        h, m = (int(x) for x in str(hm).split(":"))
        return h * 60 + m
    except (TypeError, ValueError):
        return None


def in_quiet_hours(now=None, prefs=None):
    p = prefs or luke_prefs.load()
    if not p.get("quiet_on"):
        return False
    a, b = _mins(p.get("quiet_from")), _mins(p.get("quiet_to"))
    if a is None or b is None or a == b:
        return False
    d = dt.datetime.fromtimestamp(time.time() if now is None else float(now))
    t = d.hour * 60 + d.minute
    return a <= t < b if a < b else (t >= a or t < b)


def in_event(now=None):
    """The title of a timed event happening now on a calendar that is switched on, else ""."""
    try:
        import luke_connect
        t = time.time() if now is None else float(now)
        here = dt.datetime.fromtimestamp(t).astimezone()
        for e in luke_connect.calendar_events(here - dt.timedelta(hours=12), here + dt.timedelta(minutes=1), purpose="quiet"):
            if e.get("all_day"):
                continue
            s, f = e.get("start"), e.get("end")
            if s is not None and f is not None and s <= here < f:
                return str(e.get("title") or "an event")
    except Exception:  # noqa: BLE001
        pass
    return ""


def check(now=None, kind="reminder"):
    try:
        if in_quiet_hours(now):
            return {"speak": False, "why": "quiet hours"}
        ev = in_event(now)
        if ev:
            return {"speak": False, "why": f"during {ev}"}
    except Exception:  # noqa: BLE001
        pass
    return {"speak": True, "why": ""}
