"""Mail and calendars of a signed-in Microsoft or Google account (1.3.1; the sign-in is luke_oauth.py). Read only, and
narrower than IMAP: only the Inbox's headers (sender, recipients, subject, date, read or not) are ever asked for, never
a body, a preview or an attachment, and only the main calendar's events with their title, time and place, never their
description.

    Microsoft  Graph v1.0 with Mail.ReadBasic (it cannot return a body) and Calendars.Read; every request names its
               fields ($select) so nothing else comes back.
    Google     Gmail API with gmail.metadata (headers only; it refuses a search query, so sender and words are matched
               here on the headers) and Calendar API with calendar.readonly; `fields=` keeps descriptions out.

luke_connect_mail and luke_connect_cal hand a cfg with how "microsoft" or "google" here; a cfg is
{how, grant (the luke_oauth sign-in), user (the account's address), block, max_age_days}. Every function has the shape
of its IMAP / iCal twin, so Today, fetch, the tools and calendar_events read these exactly as they read the others.
"""
import concurrent.futures as cf
import datetime as dt
import re
import time
import urllib.parse

HOWS = ("microsoft", "google")
HEADERS_ONLY = ("(Luke reads only the sender, recipients, subject and date of mail from this account, never the message "
                "itself.)")
OUTSIDE = "outside what you allowed Luke to read"
MS_SELECT = "id,subject,from,toRecipients,ccRecipients,receivedDateTime,isRead,parentFolderId"
GMAIL_HEADERS = ["From", "To", "Cc", "Date", "Subject", "List-Id", "List-Unsubscribe", "Precedence", "Auto-Submitted"]
MS_ID_RE = re.compile(r"[A-Za-z0-9_=+/-]{8,512}")
GMAIL_ID_RE = re.compile(r"[0-9a-f]{6,32}")
MAX_LOOK = 100
_CTRL = re.compile(r"[\x00-\x1f\x7f-\x9f]")
_INBOX = {}                     # grant -> Microsoft's Inbox folder id


def signed(cfg):
    return isinstance(cfg, dict) and cfg.get("how") in HOWS


def problem(cfg):
    import luke_oauth
    gid = str((cfg or {}).get("grant") or "")
    if not luke_oauth.GID_RE.fullmatch(gid) or not luke_oauth.grant(gid):
        return "That sign-in is gone. Sign in again."
    return ""


def _api(what):
    import luke_oauth
    return luke_oauth.endpoint(None, what)


def _get(cfg, url, params=None, headers=None):
    import luke_oauth
    return luke_oauth.api_get(cfg["grant"], url, params, headers)


def _clean(s, n):
    return _CTRL.sub(" ", str(s or "")).strip()[:n]


def _age_days(cfg, since_days):
    import luke_connect_mail as M
    age = M._max_age(cfg)
    since_days = int(since_days or 0)
    if age:
        since_days = min(since_days, age) if since_days else age
    return since_days


def _when(ts):
    return dt.datetime.fromtimestamp(ts).astimezone().strftime("%a %d %b %Y %H:%M") if ts else ""


def _match(one, text, sender):
    hay = (one.get("subject", "") + " " + one.get("from", "")).lower()
    if sender and sender.lower().strip() not in one.get("from", "").lower():
        return False
    words = [w for w in re.findall(r"\w+", (text or "").lower()) if len(w) > 1]
    return all(w in hay for w in words)


def _addr_list(xs):
    out = []
    for x in xs or []:
        a = str(((x or {}).get("emailAddress") or {}).get("address") or "").strip().lower()
        if "@" in a and len(a) <= 200 and a not in out:
            out.append(a)
    return out


# ---------------------------------------------------------------- Microsoft mail (Graph, Mail.ReadBasic)
def _ms_ts(s):
    try:
        return dt.datetime.strptime(str(s)[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=dt.timezone.utc).timestamp()
    except ValueError:
        return 0.0


def _ms_one(m):
    fr = (m.get("from") or {}).get("emailAddress") or {}
    name, addr = _clean(fr.get("name"), 80), _clean(fr.get("address"), 200).lower()
    ts = _ms_ts(m.get("receivedDateTime"))
    return {"id": str(m.get("id") or ""), "t": ts, "date": _when(ts), "from": (f"{name} <{addr}>" if name and addr else name or addr)[:160],
            "from_name": name or addr[:80], "from_addr": addr, "to": _addr_list(m.get("toRecipients")),
            "cc": _addr_list(m.get("ccRecipients")), "subject": _clean(m.get("subject"), 200), "unread": m.get("isRead") is False,
            "list": False, "auto": False, "folder": str(m.get("parentFolderId") or "")}


def _ms_list(cfg, folder, since_days, unread=False, want=50, select=MS_SELECT):
    """Messages of one well-known folder, newest first, at most `want` (pages followed on Graph's own host only)."""
    since = since_days or 3650
    cut = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=since)).strftime("%Y-%m-%dT%H:%M:%SZ")
    flt = [f"receivedDateTime ge {cut}"] + (["isRead eq false"] if unread else [])
    url = _api("microsoft") + f"/me/mailFolders/{folder}/messages"
    params = {"$select": select, "$top": str(min(50, want)), "$orderby": "receivedDateTime desc", "$filter": " and ".join(flt)}
    out = []
    while url and len(out) < want:
        d = _get(cfg, url, params)
        out += [m for m in d.get("value") or [] if isinstance(m, dict)]
        url, params = d.get("@odata.nextLink"), None
        if url and not str(url).startswith(_api("microsoft") + "/"):
            break
    return out[:want]


def ms_headers(cfg, since_days=2, limit=60):
    import luke_connect_mail as M
    block = (cfg or {}).get("block") or []
    out = []
    for m in _ms_list(cfg, "inbox", _age_days(cfg, since_days), want=min(200, max(1, int(limit or 60)))):
        one = _ms_one(m)
        if one["id"] and not M.blocked(one["from"], block):
            one.pop("folder", None)
            out.append(one)
    out.sort(key=lambda x: -x["t"])
    return out[:limit]


def ms_search(cfg, text="", sender="", since_days=14, unread=False, limit=10):
    import luke_connect_mail as M
    limit = max(1, min(int(limit or 10), M.MAX_LIST))
    block = (cfg or {}).get("block") or []
    out = []
    for m in _ms_list(cfg, "inbox", _age_days(cfg, since_days), unread=unread, want=MAX_LOOK):
        one = _ms_one(m)
        if not one["id"] or M.blocked(one["from"], block) or not _match(one, text, sender):
            continue
        out.append({"id": one["id"], "date": one["date"], "from": one["from"], "subject": one["subject"], "snippet": "",
                    "unread": one["unread"]})
        if len(out) >= limit:
            break
    return out


def _ms_inbox(cfg):
    gid = cfg["grant"]
    if gid not in _INBOX:
        _INBOX[gid] = str(_get(cfg, _api("microsoft") + "/me/mailFolders/inbox", {"$select": "id"}).get("id") or "")
    return _INBOX[gid]


def ms_read(cfg, mid, room=8000):
    import luke_connect_mail as M
    mid = str(mid or "").strip()
    if not MS_ID_RE.fullmatch(mid):
        raise ValueError("not a message id")
    m = _get(cfg, _api("microsoft") + "/me/messages/" + urllib.parse.quote(mid, safe=""), {"$select": MS_SELECT})
    one = _ms_one(m)
    if one["folder"] != _ms_inbox(cfg) or M.blocked(one["from"], (cfg or {}).get("block") or []) or _old(cfg, one["t"]):
        raise ValueError(OUTSIDE)
    return {"id": one["id"], "date": one["date"], "from": one["from"], "to": ", ".join(one["to"])[:200], "subject": one["subject"],
            "unread": one["unread"], "text": HEADERS_ONLY}


def ms_sent(cfg, limit=300):
    out = set()
    for m in _ms_list(cfg, "sentitems", 0, want=min(300, max(1, int(limit or 300))), select="toRecipients,ccRecipients"):
        out.update(_addr_list(m.get("toRecipients")) + _addr_list(m.get("ccRecipients")))
    return out


def ms_mail_test(cfg):
    d = _get(cfg, _api("microsoft") + "/me/mailFolders/inbox", {"$select": "id,unreadItemCount"})
    n = int(d.get("unreadItemCount") or 0)
    return f"Connected. {n} unread in the Inbox. Luke reads only who sent what, never the messages themselves."


# ---------------------------------------------------------------- Google mail (Gmail API, gmail.metadata)
def _hdr(msg, name):
    for h in ((msg.get("payload") or {}).get("headers") or []):
        if isinstance(h, dict) and str(h.get("name") or "").lower() == name.lower():
            return str(h.get("value") or "")
    return ""


def _gm_one(m):
    import email.utils

    import luke_connect_mail as M
    frm = _clean(M._decode(_hdr(m, "From")), 160)
    name, addr = email.utils.parseaddr(frm)
    try:
        ts = int(m.get("internalDate") or 0) / 1000.0
    except (TypeError, ValueError):
        ts = 0.0
    prec, auto = _hdr(m, "Precedence").strip().lower(), _hdr(m, "Auto-Submitted").strip().lower()
    labels = [str(x) for x in m.get("labelIds") or []]
    return {"id": str(m.get("id") or ""), "t": ts, "date": _when(ts), "from": frm, "from_name": _clean(M._decode(name), 80) or addr[:80],
            "from_addr": (addr or "").strip().lower()[:200], "to": M._addrs(_hdr(m, "To")), "cc": M._addrs(_hdr(m, "Cc")),
            "subject": _clean(M._decode(_hdr(m, "Subject")), 200), "unread": "UNREAD" in labels,
            "list": bool(_hdr(m, "List-Id") or _hdr(m, "List-Unsubscribe")) or prec in ("bulk", "list", "junk"),
            "auto": bool(auto) and auto != "no", "labels": labels}


def _gm_get(cfg, mid, heads=GMAIL_HEADERS):
    return _get(cfg, _api("gmail") + "/users/me/messages/" + urllib.parse.quote(mid, safe=""),
                {"format": "metadata", "metadataHeaders": list(heads)})


def _gm_ids(cfg, label, unread=False, want=50):
    """Message ids under a label, newest first. gmail.metadata refuses `q`, so only labels narrow the list."""
    ids, token = [], None
    while len(ids) < want:
        params = {"labelIds": [label] + (["UNREAD"] if unread else []), "maxResults": str(min(100, want - len(ids)))}
        if token:
            params["pageToken"] = token
        d = _get(cfg, _api("gmail") + "/users/me/messages", params)
        ids += [str(x.get("id")) for x in d.get("messages") or [] if isinstance(x, dict) and GMAIL_ID_RE.fullmatch(str(x.get("id") or ""))]
        token = d.get("nextPageToken")
        if not token:
            break
    return ids[:want]


def _gm_many(cfg, ids, heads=GMAIL_HEADERS):
    if not ids:
        return []
    with cf.ThreadPoolExecutor(max_workers=6) as ex:
        return [m for m in ex.map(lambda i: _gm_get(cfg, i, heads), ids) if isinstance(m, dict)]


def _old(cfg, ts):
    import luke_connect_mail as M
    age = M._max_age(cfg)
    return bool(age and ts and ts < time.time() - age * 86400)


def gm_headers(cfg, since_days=2, limit=60):
    import luke_connect_mail as M
    since = _age_days(cfg, since_days)
    cut = time.time() - since * 86400 if since else 0
    block = (cfg or {}).get("block") or []
    out = []
    for m in _gm_many(cfg, _gm_ids(cfg, "INBOX", want=min(200, max(1, int(limit or 60))))):
        one = _gm_one(m)
        if not one["id"] or (cut and one["t"] < cut) or M.blocked(one["from"], block):
            continue
        one.pop("labels", None)
        out.append(one)
    out.sort(key=lambda x: -x["t"])
    return out[:limit]


def gm_search(cfg, text="", sender="", since_days=14, unread=False, limit=10):
    import luke_connect_mail as M
    limit = max(1, min(int(limit or 10), M.MAX_LIST))
    since = _age_days(cfg, since_days)
    cut = time.time() - since * 86400 if since else 0
    block = (cfg or {}).get("block") or []
    out = []
    looked = 0
    ids = _gm_ids(cfg, "INBOX", unread=unread, want=MAX_LOOK)
    for i in range(0, len(ids), 20):
        batch = sorted((_gm_one(m) for m in _gm_many(cfg, ids[i:i + 20])), key=lambda x: -x["t"])
        looked += len(batch)
        for one in batch:
            if not one["id"] or (cut and one["t"] < cut) or M.blocked(one["from"], block) or not _match(one, text, sender):
                continue
            out.append({"id": one["id"], "date": one["date"], "from": one["from"], "subject": one["subject"], "snippet": "",
                        "unread": one["unread"]})
        if len(out) >= limit or (batch and cut and batch[-1]["t"] < cut):
            break
    return out[:limit]


def gm_read(cfg, mid, room=8000):
    import luke_connect_mail as M
    mid = str(mid or "").strip()
    if not GMAIL_ID_RE.fullmatch(mid):
        raise ValueError("not a message id")
    one = _gm_one(_gm_get(cfg, mid))
    if "INBOX" not in one["labels"] or M.blocked(one["from"], (cfg or {}).get("block") or []) or _old(cfg, one["t"]):
        raise ValueError(OUTSIDE)
    return {"id": one["id"], "date": one["date"], "from": one["from"], "to": ", ".join(one["to"])[:200], "subject": one["subject"],
            "unread": one["unread"], "text": HEADERS_ONLY}


def gm_sent(cfg, limit=300):
    out = set()
    for m in _gm_many(cfg, _gm_ids(cfg, "SENT", want=min(100, max(1, int(limit or 100)))), heads=("To", "Cc")):
        one = _gm_one(m)
        out.update(one["to"] + one["cc"])
    return out


def gm_mail_test(cfg):
    d = _get(cfg, _api("gmail") + "/users/me/labels/INBOX")
    n = int(d.get("messagesUnread") or 0)
    return f"Connected. {n} unread in the Inbox. Luke reads only who sent what, never the messages themselves."


# ---------------------------------------------------------------- calendars
def _local_day(s):
    d = dt.datetime.strptime(str(s)[:10], "%Y-%m-%d")
    return d.astimezone()


def _ms_dt(x):
    s = str((x or {}).get("dateTime") or "")
    m = re.match(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)", s)
    if not m:
        raise ValueError("bad time")
    return dt.datetime.strptime(m.group(1), "%Y-%m-%dT%H:%M:%S").replace(tzinfo=dt.timezone.utc)


def ms_events(cfg, start, end):
    url = _api("microsoft") + "/me/calendarView"
    params = {"startDateTime": start.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
              "endDateTime": end.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
              "$select": "subject,start,end,isAllDay,location,isCancelled", "$top": "200", "$orderby": "start/dateTime"}
    out, pages = [], 0
    while url and pages < 4:
        d = _get(cfg, url, params, headers={"Prefer": 'outlook.timezone="UTC"'})
        pages += 1
        for e in d.get("value") or []:
            if not isinstance(e, dict) or e.get("isCancelled"):
                continue
            try:
                if e.get("isAllDay"):
                    s, f = _local_day(_ms_dt(e.get("start")).strftime("%Y-%m-%d")), _local_day(_ms_dt(e.get("end")).strftime("%Y-%m-%d"))
                else:
                    s, f = _ms_dt(e.get("start")), _ms_dt(e.get("end"))
            except ValueError:
                continue
            out.append({"start": s, "end": f, "all_day": bool(e.get("isAllDay")), "title": _clean(e.get("subject"), 200) or "(no title)",
                        "where": _clean(((e.get("location") or {}).get("displayName")), 200), "note": ""})
        url, params = d.get("@odata.nextLink"), None
        if url and not str(url).startswith(_api("microsoft") + "/"):
            break
    out.sort(key=lambda x: x["start"])
    return out[:400]


def _g_dt(x):
    x = x or {}
    if x.get("date"):
        return _local_day(x["date"]), True
    s = str(x.get("dateTime") or "")
    try:
        return dt.datetime.fromisoformat(s.replace("Z", "+00:00")), False
    except ValueError as e:
        raise ValueError("bad time") from e


def gc_events(cfg, start, end):
    url = _api("gcal") + "/calendars/primary/events"
    base = {"timeMin": start.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "timeMax": end.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "singleEvents": "true", "orderBy": "startTime", "maxResults": "250",
            "fields": "items(summary,start,end,location,status),nextPageToken"}
    out, token, pages = [], None, 0
    while pages < 4:
        d = _get(cfg, url, dict(base, **({"pageToken": token} if token else {})))
        pages += 1
        for e in d.get("items") or []:
            if not isinstance(e, dict) or e.get("status") == "cancelled":
                continue
            try:
                s, day = _g_dt(e.get("start"))
                f, _ = _g_dt(e.get("end"))
            except ValueError:
                continue
            out.append({"start": s, "end": f, "all_day": day, "title": _clean(e.get("summary"), 200) or "(no title)",
                        "where": _clean(e.get("location"), 200), "note": ""})
        token = d.get("nextPageToken")
        if not token:
            break
    out.sort(key=lambda x: x["start"])
    return out[:400]


# ---------------------------------------------------------------- what luke_connect_mail / _cal call
def mail(how):
    return {"microsoft": {"headers": ms_headers, "search": ms_search, "read": ms_read, "sent": ms_sent, "test": ms_mail_test},
            "google": {"headers": gm_headers, "search": gm_search, "read": gm_read, "sent": gm_sent, "test": gm_mail_test}}[how]


def events(cfg, start, end):
    return (ms_events if cfg.get("how") == "microsoft" else gc_events)(cfg, start, end)


def _say(e):
    import luke_oauth
    if isinstance(e, luke_oauth.SignInNeeded):
        return str(e)
    if isinstance(e, ValueError) and str(e).startswith("refused"):
        return "Refused: that address isn't the provider's own."
    return f"Couldn't read it just now ({str(e)[:120] or type(e).__name__})."


def mail_test(cfg):
    why = problem(cfg)
    if why:
        return False, why
    try:
        return True, mail(cfg["how"])["test"](cfg)
    except Exception as e:  # noqa: BLE001
        return False, _say(e)


def cal_test(cfg):
    why = problem(cfg)
    if why:
        return False, why
    now = dt.datetime.now().astimezone()
    try:
        n = len(events(cfg, now, now + dt.timedelta(days=7)))
    except Exception as e:  # noqa: BLE001
        return False, _say(e)
    return True, f"Connected. {n} event{'s' if n != 1 else ''} in the next seven days."
