"""Calendars for Luke's connections (1.2.2, 2026-12-20): a calendar's private iCal link (Google, Outlook, iCloud,
Fastmail…) or a CalDAV calendar, read only. Events are read straight from the PC; nothing goes through a service of
Luke's. Recurring events are expanded with dateutil (already in requirements.txt).

    events(cfg, secret, start, end) -> [{start, end, all_day, title, where, note}]   (start/end: aware datetimes)
"""
import base64
import datetime as dt
import ipaddress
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


def _loopback(url):
    return (urllib.parse.urlsplit(url).hostname or "") in ("127.0.0.1", "localhost", "::1")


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


# ---------- recognising a pasted link (1.3.1, roadmap item 32) ----------
# Where each provider keeps the private link (eval/setup_research/facts.json: the menu paths are from each provider's
# own help pages; the link shapes are only partly confirmed there, so anything else is read as a plain calendar link).
CAL_PROVIDERS = {
    "google": {"name": "Google Calendar", "where": "Settings › your calendar › Integrate calendar › Secret address in iCal format.",
               "help_url": "https://support.google.com/calendar/answer/37648", "page": "https://calendar.google.com/calendar/r/settings"},
    "outlook": {"name": "Outlook", "where": "Settings › Calendar › Shared calendars › Publish a calendar, then copy the ICS link.",
                "help_url": "https://support.microsoft.com/en-us/office/share-your-calendar-in-outlook-com-7ecef8ae-139c-40d9-bae2-a23977ee58d5",
                "page": "https://outlook.live.com/calendar/0/options/calendar/SharedCalendars"},
    "icloud": {"name": "iCloud Calendar", "where": "The calendar’s info › Public Calendar › Share Link (or Copy on iCloud.com).",
               "help_url": "https://support.apple.com/guide/icloud/share-a-calendar-mm6b1a9479/icloud", "page": "https://www.icloud.com/calendar/"},
    "fastmail": {"name": "Fastmail", "where": "Settings › Calendars › edit the calendar › Publish, with full event details.",
                 "help_url": "https://www.fastmail.com/help/articles/360060590793/calendar-sharing-via-public-url/", "page": ""},
    "proton": {"name": "Proton Calendar", "where": "Settings › Calendars › the calendar › Share with anyone › Create link › Full view.",
               "help_url": "https://proton.me/support/share-calendar-via-link", "page": ""},
    "ics": {"name": "Calendar link", "where": "", "help_url": "", "page": ""},
}


def recognise(url):
    """A pasted calendar link -> {ok, url (https), provider, name, secret, note, error?, where, help_url}. Nothing is
    fetched here. A link that cannot work (an http address, Outlook's web-view link, Google's page link) has ok False
    and says which link to copy instead."""
    raw = (url or "").strip()
    u = normal_url(raw)
    why = url_problem(raw)
    parts = urllib.parse.urlsplit(u) if not why else None
    host = ((parts.hostname if parts else "") or "").lower()
    path = (parts.path if parts else "") or ""
    key, note, err, secret = "ics", "", "", False
    if host == "calendar.google.com":
        key = "google"
        if "/calendar/ical/" not in path:
            err = "That's the link to the calendar's page. Copy the “Secret address in iCal format” instead."
        elif "/public/" in path:
            note = "This is the public address: it shows events only if the calendar is public. The secret address always works."
        else:
            secret = "/private-" in path
    elif host in ("outlook.office365.com", "outlook.live.com", "outlook.office.com") and "/owa/calendar/" in path:
        key = "outlook"
        if path.lower().endswith((".html", ".htm")):
            err = "That's the link for viewing in a browser. Copy the ICS link from the same place instead."
        else:
            note = "Publish it with “Can view all details”, or Luke sees only when you're busy."
    elif re.fullmatch(r"p\d+-caldav\.icloud\.com", host) and path.startswith("/published/"):
        key, note = "icloud", "Anyone with this link can see the whole calendar, so keep it to yourself."
    elif host == "user.fm" and path.startswith("/calendar/v1-"):
        key = "fastmail"
    elif host == "calendar.proton.me" and "/api/calendar/v1/url/" in path:
        key, note = "proton", "Proton may take up to eight hours to show changes through a link."
    p = CAL_PROVIDERS[key]
    out = {"ok": not (why or err), "url": u if not why else "", "provider": key, "name": p["name"], "secret": secret,
           "note": note, "where": p["where"], "help_url": p["help_url"]}
    if why or err:
        out["error"] = why or err
    return out


def free_busy_only(evs):
    """True when every event read has no title or is only "Busy"/"Free": a link published without details."""
    return bool(evs) and all(re.fullmatch(r"(?i)\s*(busy|free|tentative|out of office|\(no title\)|)\s*", e.get("title") or "") for e in evs)


def _inside(url):
    """Does this address name this PC or a machine on a home network? (names are not looked up)"""
    host = (urllib.parse.urlsplit(url).hostname or "").lower()
    if host == "localhost":
        return True
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    return not ip.is_global


class _CheckedHops(urllib.request.HTTPRedirectHandler):
    """A redirect is followed (calendars move between hosts), but each new address passes the pasted one's check:
    https, or plain http only when both ends are this PC. A public link never leads to an address inside this network."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if req.get_method() == "GET":
            if not _https_or_loopback(newurl) or (newurl.lower().startswith("http:") and not _loopback(req.full_url)):
                raise ValueError("the link leads on to an address that isn't secure; it must be https")
            if _inside(newurl) and not _inside(req.full_url):
                raise ValueError("the link leads on to an address inside your own network, so I stopped there")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _open(req, timeout=25):
    return urllib.request.build_opener(_CheckedHops, urllib.request.HTTPSHandler(context=ssl.create_default_context())).open(req, timeout=timeout)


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
    if how in ("microsoft", "google"):    # a signed-in account (1.3.1): titles, times and places only
        import luke_connect_cloud
        return luke_connect_cloud.events(cfg, start, end)
    url = (cfg or {}).get("url") or ""
    if url_problem(url):
        raise ValueError(url_problem(url))
    text = _caldav(url, cfg.get("user") or "", secret or "", start, end) if how == "caldav" else _ics(url)
    return expand(parse(text), start, end)


def _err(e):
    if isinstance(e, urllib.error.HTTPError):
        return {401: "The calendar refused the user name or password.", 403: "The calendar refused access.",
                404: "Nothing was found at that address."}.get(e.code, f"The calendar answered {e.code}.")
    return f"Couldn't read the calendar ({str(e)[:120] or type(e).__name__})."


def _connected(n):
    return f"Connected. {n} event{'s' if n != 1 else ''} in the next seven days."


def test(cfg, secret):
    """-> (ok, sentence)."""
    if (cfg or {}).get("how") in ("microsoft", "google"):
        import luke_connect_cloud
        return luke_connect_cloud.cal_test(cfg)
    now = dt.datetime.now().astimezone()
    try:
        evs = events(cfg, secret, now, now + dt.timedelta(days=7))
    except (OSError, ValueError, ET.ParseError) as e:          # HTTPError is an OSError
        return False, _err(e)
    return True, _connected(len(evs))


BUSY_FIX = {"outlook": "Publish it again with “Can view all details”.", "fastmail": "Switch its link to full event details.",
            "proton": "Make a Full view link instead."}


def check_link(url):
    """POST /connect/callink: recognise a pasted link and read it once now (nothing is saved). -> recognise()'s answer
    plus `test` (the sentence a saved connection's test gives) or `error`; a link that shows only busy times says so."""
    r = recognise(url)
    if not r["ok"]:
        return r
    now = dt.datetime.now().astimezone()
    try:
        evs = events({"how": "ics", "url": r["url"]}, "", now, now + dt.timedelta(days=30))
    except (OSError, ValueError, ET.ParseError) as e:
        r.update(ok=False, error=_err(e))
        if isinstance(e, urllib.error.HTTPError) and e.code in (401, 403, 404) and r["provider"] != "ics":
            r["error"] += " The link may have been reset; copy it again."
        return r
    week = now + dt.timedelta(days=7)
    r["test"] = _connected(sum(1 for e in evs if e["start"] < week))
    if free_busy_only(evs):
        r["note"] = ("This link shows only when you're busy, not what the events are. " + BUSY_FIX.get(r["provider"], "")).strip()
    return r
