"""Calendars for Luke's connections (1.2.2, 2026-12-20): a calendar's private iCal link (Google, Outlook, iCloud,
Fastmail…) or a CalDAV calendar, read only. Events are read straight from the PC; nothing goes through a service of
Luke's. Recurring events are expanded with dateutil (already in requirements.txt).

    events(cfg, secret, start, end) -> [{start, end, all_day, title, where, note}]   (start/end: aware datetimes)
"""
import base64
import datetime as dt
import re
import ssl
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover
    ZoneInfo = None

MAX_BYTES = 6 * 1024 * 1024
MAX_EVENTS = 400
LOCAL = dt.datetime.now().astimezone().tzinfo

# Outlook writes Windows zone names; the common ones mapped to IANA names (anything else is read as this PC's zone)
WINDOWS_TZ = {
    "pacific standard time": "America/Los_Angeles", "mountain standard time": "America/Denver",
    "central standard time": "America/Chicago", "eastern standard time": "America/New_York",
    "us mountain standard time": "America/Phoenix", "alaskan standard time": "America/Anchorage",
    "hawaiian standard time": "Pacific/Honolulu", "atlantic standard time": "America/Halifax",
    "gmt standard time": "Europe/London", "greenwich standard time": "Atlantic/Reykjavik",
    "w. europe standard time": "Europe/Berlin", "romance standard time": "Europe/Paris",
    "central europe standard time": "Europe/Budapest", "central european standard time": "Europe/Warsaw",
    "e. europe standard time": "Europe/Bucharest", "fle standard time": "Europe/Helsinki",
    "russian standard time": "Europe/Moscow", "india standard time": "Asia/Kolkata", "china standard time": "Asia/Shanghai",
    "tokyo standard time": "Asia/Tokyo", "korea standard time": "Asia/Seoul", "singapore standard time": "Asia/Singapore",
    "aus eastern standard time": "Australia/Sydney", "new zealand standard time": "Pacific/Auckland",
    "utc": "UTC", "coordinated universal time": "UTC",
}


def _zone(name):
    if not name or ZoneInfo is None:
        return LOCAL
    name = name.strip().strip('"')
    for cand in (name, WINDOWS_TZ.get(name.lower(), ""), name.split("/", 1)[-1] if name.startswith("/") else ""):
        if cand:
            try:
                return ZoneInfo(cand)
            except Exception:  # noqa: BLE001
                continue
    return LOCAL


# ---------- parsing ----------
def _unfold(text):
    return re.sub(r"\r?\n[ \t]", "", text.replace("\r\n", "\n")).split("\n")


def _prop(line):
    """'DTSTART;TZID=Europe/London:20261221T090000' -> ('DTSTART', {'TZID': 'Europe/London'}, '20261221T090000')."""
    head, _, value = line.partition(":")
    # a colon inside a quoted parameter (TZID="a:b") belongs to the head
    while head.count('"') % 2 and ":" in value:
        more, _, value = value.partition(":")
        head += ":" + more
    parts = head.split(";")
    params = {}
    for p in parts[1:]:
        k, _, v = p.partition("=")
        params[k.upper()] = v.strip('"')
    return parts[0].upper(), params, value


def _text(v):
    return (v.replace("\\n", "\n").replace("\\N", "\n").replace("\\,", ",").replace("\\;", ";").replace("\\\\", "\\")).strip()


def _when(value, params):
    """-> (datetime aware, all_day)."""
    value = value.strip()
    if params.get("VALUE") == "DATE" or re.fullmatch(r"\d{8}", value):
        d = dt.datetime.strptime(value[:8], "%Y%m%d")
        return d.replace(tzinfo=LOCAL), True
    m = re.fullmatch(r"(\d{8}T\d{6})(Z?)", value)
    if not m:
        raise ValueError("bad date")
    d = dt.datetime.strptime(m.group(1), "%Y%m%dT%H%M%S")
    if m.group(2):
        return d.replace(tzinfo=dt.timezone.utc), False
    return d.replace(tzinfo=_zone(params.get("TZID"))), False


def parse(text):
    """The VEVENTs of an iCalendar text, as dicts (unexpanded)."""
    out, cur = [], None
    for line in _unfold(text):
        if not line:
            continue
        up = line.upper()
        if up == "BEGIN:VEVENT":
            cur = {"exdates": [], "rdates": []}
            continue
        if up == "END:VEVENT":
            if cur is not None and "start" in cur:
                out.append(cur)
            cur = None
            continue
        if cur is None or up.startswith(("BEGIN:", "END:")):
            if up.startswith("BEGIN:") and cur is not None:   # VALARM inside an event: skip its lines
                cur["_skip"] = up[6:]
            elif up.startswith("END:") and cur is not None and cur.get("_skip") == up[4:]:
                cur.pop("_skip", None)
            continue
        if cur.get("_skip"):
            continue
        name, params, value = _prop(line)
        try:
            if name == "DTSTART":
                cur["start"], cur["all_day"] = _when(value, params)
            elif name == "DTEND":
                cur["end"], _ = _when(value, params)
            elif name == "DURATION":
                cur["duration"] = _duration(value)
            elif name == "SUMMARY":
                cur["title"] = _text(value)
            elif name == "LOCATION":
                cur["where"] = _text(value)
            elif name == "DESCRIPTION":
                cur["note"] = _text(value)
            elif name == "UID":
                cur["uid"] = value.strip()
            elif name == "RRULE":
                cur["rrule"] = value.strip()
            elif name == "EXDATE":
                for v in value.split(","):
                    cur["exdates"].append(_when(v, params)[0])
            elif name == "RDATE" and params.get("VALUE", "DATE-TIME") != "PERIOD":
                for v in value.split(","):
                    cur["rdates"].append(_when(v, params)[0])
            elif name == "RECURRENCE-ID":
                cur["recurrence_id"], _ = _when(value, params)
            elif name == "STATUS":
                cur["status"] = value.strip().upper()
        except ValueError:
            continue
    return out


def _duration(v):
    m = re.fullmatch(r"([+-])?P(?:(\d+)W)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", v.strip())
    if not m:
        raise ValueError("bad duration")
    sign = -1 if m.group(1) == "-" else 1
    w, d, h, mi, s = (int(x or 0) for x in m.groups()[1:])
    return sign * dt.timedelta(weeks=w, days=d, hours=h, minutes=mi, seconds=s)


def expand(vevents, start, end):
    """Every occurrence overlapping [start, end), sorted, with moved/cancelled instances applied."""
    from dateutil.rrule import rrulestr
    overrides = {}
    for e in vevents:
        if e.get("recurrence_id") and e.get("uid"):
            overrides[(e["uid"], e["recurrence_id"])] = e
    out = []
    for e in vevents:
        if e.get("recurrence_id"):
            continue
        s0 = e["start"]
        length = (e["end"] - s0) if e.get("end") else e.get("duration") or (dt.timedelta(days=1) if e.get("all_day") else dt.timedelta(0))
        starts = [s0]
        if e.get("rrule"):
            try:
                rule = e["rrule"]
                if s0.tzinfo is not None:      # dateutil wants UNTIL in UTC when DTSTART is aware
                    rule = re.sub(r"UNTIL=(\d{8})(;|$)", lambda m: f"UNTIL={m.group(1)}T235959Z{m.group(2)}", rule)
                    rule = re.sub(r"UNTIL=(\d{8}T\d{6})(;|$)", lambda m: f"UNTIL={m.group(1)}Z{m.group(2)}", rule)
                rr = rrulestr(rule, dtstart=s0)
                starts = rr.between(start - length - dt.timedelta(seconds=1), end, inc=True)[:MAX_EVENTS]
            except (ValueError, TypeError):
                starts = [s0]
        starts += [d for d in e.get("rdates") or [] if d not in starts]
        ex = set(e.get("exdates") or [])
        for s in starts:
            if s in ex:
                continue
            inst = overrides.get((e.get("uid"), s))
            if inst:
                if inst.get("status") == "CANCELLED":
                    continue
                si = inst["start"]
                li = (inst["end"] - si) if inst.get("end") else inst.get("duration") or length
                src, s, ln = inst, si, li
            else:
                src, ln = e, length
            if src.get("status") == "CANCELLED":
                continue
            fin = s + ln
            if s >= end or not (fin > start or (ln == dt.timedelta(0) and s >= start)):
                continue
            out.append({"start": s, "end": fin, "all_day": bool(e.get("all_day")), "title": src.get("title") or "(no title)",
                        "where": src.get("where") or "", "note": (src.get("note") or "")[:400]})
            if len(out) >= MAX_EVENTS:
                break
    out.sort(key=lambda x: x["start"])
    return out


# ---------- fetching ----------
def _https_or_loopback(url):
    u = urllib.parse.urlsplit(url)
    if u.scheme == "https":
        return True
    return u.scheme == "http" and (u.hostname or "") in ("127.0.0.1", "localhost", "::1")


def normal_url(url):
    url = (url or "").strip()
    if url.lower().startswith("webcal://"):
        url = "https://" + url[9:]
    return url


def url_problem(url):
    url = normal_url(url)
    if not url:
        return "Paste the calendar's address."
    if not _https_or_loopback(url):
        return "The address must start with https:// (or webcal://)."
    return ""


def _open(req, timeout=25):
    ctx = ssl.create_default_context()
    return urllib.request.urlopen(req, timeout=timeout, context=ctx) if req.full_url.startswith("https") else urllib.request.urlopen(req, timeout=timeout)


def _read(resp):
    data = resp.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("the calendar is larger than 6 MB")
    return data.decode("utf-8", "replace")


def _ics(url):
    req = urllib.request.Request(normal_url(url), headers={"User-Agent": "LUKE-calendar/1", "Accept": "text/calendar, */*"})
    with _open(req) as r:
        text = _read(r)
    if "BEGIN:VCALENDAR" not in text.upper():
        raise ValueError("that address did not return a calendar")
    return text


def _caldav(url, user, secret, start, end):
    fmt = "%Y%m%dT%H%M%SZ"
    body = ('<?xml version="1.0" encoding="utf-8"?><C:calendar-query xmlns:D="DAV:" xmlns:C="urn:ietf:params:xml:ns:caldav">'
            '<D:prop><C:calendar-data/></D:prop><C:filter><C:comp-filter name="VCALENDAR"><C:comp-filter name="VEVENT">'
            f'<C:time-range start="{start.astimezone(dt.timezone.utc).strftime(fmt)}" end="{end.astimezone(dt.timezone.utc).strftime(fmt)}"/>'
            '</C:comp-filter></C:comp-filter></C:filter></C:calendar-query>').encode("utf-8")
    headers = {"User-Agent": "LUKE-calendar/1", "Depth": "1", "Content-Type": "application/xml; charset=utf-8"}
    if user:
        headers["Authorization"] = "Basic " + base64.b64encode(f"{user}:{secret}".encode("utf-8")).decode("ascii")
    req = urllib.request.Request(normal_url(url), data=body, headers=headers, method="REPORT")
    with _open(req) as r:
        xml = _read(r)
    root = ET.fromstring(xml)
    texts = [el.text or "" for el in root.iter("{urn:ietf:params:xml:ns:caldav}calendar-data")]
    return "\n".join(texts)


def events(cfg, secret, start, end):
    how = (cfg or {}).get("how") or "ics"
    url = (cfg or {}).get("url") or ""
    if url_problem(url):
        raise ValueError(url_problem(url))
    text = _caldav(url, cfg.get("user") or "", secret or "", start, end) if how == "caldav" else _ics(url)
    return expand(parse(text), start, end)


def test(cfg, secret):
    """-> (ok, sentence)."""
    now = dt.datetime.now().astimezone()
    try:
        evs = events(cfg, secret, now, now + dt.timedelta(days=7))
    except urllib.error.HTTPError as e:
        return False, {401: "The calendar refused the user name or password.", 403: "The calendar refused access.",
                       404: "Nothing was found at that address."}.get(e.code, f"The calendar answered {e.code}.")
    except (OSError, ValueError, ET.ParseError) as e:
        return False, f"Couldn't read the calendar ({str(e)[:120] or type(e).__name__})."
    n = len(evs)
    return True, f"Connected. {n} event{'s' if n != 1 else ''} in the next seven days."
