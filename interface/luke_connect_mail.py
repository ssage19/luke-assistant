"""Email for Luke's connections (1.2.2, 2026-12-20; scope 1.3): IMAP, read only. The mailbox is opened read-only
(EXAMINE) and messages are fetched with BODY.PEEK, so nothing is marked read, moved or deleted. Works with Gmail (an app
password), iCloud, Fastmail, Outlook.com where IMAP passwords are allowed, and local bridges such as Proton Mail
Bridge (plain or STARTTLS on 127.0.0.1 only).

What Luke may read (cfg, 1.3): `folders` (one or more; a cfg stored before 1.3 has one `folder`), `block` (senders he
never shows: a full address, "@domain" or a word of the name or address) and `max_age_days` (0 = any age). `sent`
names the sent folder (only its headers are ever read, by Today). Message ids are "<folder index>.<uid>"; a bare uid
is folder 0.

    search(cfg, secret, text=, sender=, since_days=, unread=, limit=) -> [{id, date, from, subject, snippet, unread}]
    read(cfg, secret, id) -> {id, date, from, to, subject, text}
    headers(cfg, secret, since_days=, limit=) -> header fields only, for Today (luke_today); never a body
    sent_addresses(cfg, secret, limit=) -> {addresses the user has written to} (To/Cc of the sent folder)
    discover(address) -> the server, port, security and user name for an address (luke_mail_discover, 1.3.1)
"""
import datetime as dt
import email
import email.header
import email.policy
import email.utils
import html
import imaplib
import re
import socket
import ssl
import time

TIMEOUT = 25
MAX_LIST = 25
MAX_FOLDERS = 8
PEEK_BYTES = 200_000
LOOPBACK = ("127.0.0.1", "localhost", "::1")
OUTSIDE = "outside what you allowed Luke to read"
_CTRL = re.compile(r"[\x00-\x1f\x7f-\x9f]")


def folders(cfg):
    """The folders Luke reads, in the order given (a legacy single `folder` too); INBOX when none."""
    cfg = cfg or {}
    f = cfg.get("folders")
    if isinstance(f, list):
        out = [x.strip() for x in f if isinstance(x, str) and x.strip()]
    elif isinstance(cfg.get("folder"), str) and cfg["folder"].strip():
        out = [cfg["folder"].strip()]
    else:
        out = []
    return out[:MAX_FOLDERS] or ["INBOX"]


def _cloud(cfg):
    """A signed-in Microsoft or Google account (1.3.1): its readers (luke_connect_cloud), else None for IMAP."""
    if isinstance(cfg, dict) and cfg.get("how") in ("microsoft", "google"):
        import luke_connect_cloud
        return luke_connect_cloud
    return None


def problem(cfg):
    cfg = cfg or {}
    if _cloud(cfg):
        return _cloud(cfg).problem(cfg)
    if not (cfg.get("host") or "").strip():
        return "Enter the mail server, for example imap.gmail.com."
    if not (cfg.get("user") or "").strip():
        return "Enter the account's user name (usually the email address)."
    if cfg.get("tls") == "none" and cfg.get("host", "").strip().lower() not in LOOPBACK:
        return "A connection without encryption is only allowed to this PC (a local mail bridge)."
    try:
        p = int(cfg.get("port") or 993)
        if not 1 <= p <= 65535:
            raise ValueError
    except (TypeError, ValueError):
        return "The port must be a number."
    for f in folders(cfg) + ([cfg["sent"]] if isinstance(cfg.get("sent"), str) and cfg["sent"].strip() else []):
        if len(f) > 100 or _CTRL.search(f):
            return "A folder name is at most 100 characters, on one line."
    return ""


def _login(cfg, secret):
    host = cfg["host"].strip()
    tls = cfg.get("tls") or "ssl"
    port = int(cfg.get("port") or (993 if tls == "ssl" else 143))
    ctx = ssl.create_default_context()
    if tls == "ssl":
        m = imaplib.IMAP4_SSL(host, port, ssl_context=ctx, timeout=TIMEOUT)
    else:
        m = imaplib.IMAP4(host, port, timeout=TIMEOUT)
        if tls == "starttls":
            m.starttls(ssl_context=ctx)
    m.login(cfg["user"].strip(), secret or "")
    return m


def _select(m, folder):
    """Open one folder read-only (EXAMINE). -> True, or False when the server has no such folder."""
    try:
        typ, _ = m.select(_quote(folder), readonly=True)
    except imaplib.IMAP4.error:
        return False
    return typ == "OK"


def _logout(m):
    try:
        m.logout()
    except (OSError, imaplib.IMAP4.error):
        pass


def _connect(cfg, secret, folder=None):
    """Log in and open one folder (the first of the cfg's when none is named)."""
    m = _login(cfg, secret)
    folder = folder or folders(cfg)[0]
    if not _select(m, folder):
        _logout(m)
        raise imaplib.IMAP4.error(f"no folder named {folder}")
    return m


def _quote(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def _words(s):
    return re.sub(r"[\r\n\"\\]", " ", str(s or "")).strip()[:120]


def _criteria(text, sender, since_days, unread):
    c = []
    if since_days:
        c += ["SINCE", (dt.date.today() - dt.timedelta(days=int(since_days))).strftime("%d-%b-%Y")]
    if sender:
        c += ["FROM", _quote(_words(sender))]
    if text:
        c += ["TEXT", _quote(_words(text))]
    if unread:
        c += ["UNSEEN"]
    return c or ["ALL"]


def _decode(v):
    try:
        return str(email.header.make_header(email.header.decode_header(v or ""))).strip()
    except Exception:  # noqa: BLE001
        return str(v or "").strip()


def blocked(sender, block):
    """True when a From header matches one of the user's "never show mail from" entries: a full address (equal), an
    "@domain" (the address ends with it, or with a subdomain of it), or a word found in the name or the address.
    Case does not matter."""
    if not block:
        return False
    name, addr = email.utils.parseaddr(sender or "")
    addr, hay = addr.lower(), (name + " " + addr + " " + (sender or "")).lower()
    for b in block:
        b = str(b or "").strip().lower()
        if not b:
            continue
        if b.startswith("@"):
            dom = b[1:]
            if dom and (addr.endswith(b) or addr.endswith("." + dom)):
                return True
        elif "@" in b:
            if addr == b:
                return True
        elif re.search(r"(?<![\w])" + re.escape(b) + r"(?![\w])", hay):
            return True
    return False


def _plain(msg, room):
    """The readable text of a message: its text/plain part, else its HTML with the tags taken out."""
    part = msg.get_body(preferencelist=("plain", "html")) if msg.is_multipart() else msg
    if part is None:
        return ""
    try:
        body = part.get_content()
    except (LookupError, KeyError, ValueError):
        payload = part.get_payload(decode=True) or b""
        body = payload.decode("utf-8", "replace")
    if not isinstance(body, str):
        return ""
    if part.get_content_type() == "text/html":
        body = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", body)
        body = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</tr>", "\n", body)
        body = html.unescape(re.sub(r"<[^>]+>", " ", body))
    body = re.sub(r"[ \t ]+", " ", body)
    body = re.sub(r"\n\s*\n\s*\n+", "\n\n", body).strip()
    return body[:room]


def _fetch(m, uid, room):
    typ, data = m.uid("FETCH", uid, f"(FLAGS BODY.PEEK[]<0.{PEEK_BYTES}>)")
    if typ != "OK" or not data or not isinstance(data[0], tuple):
        return None
    meta, raw = data[0]
    msg = email.message_from_bytes(raw, policy=email.policy.default)
    flags = meta.decode("ascii", "replace") if isinstance(meta, bytes) else str(meta)
    when, ts = "", 0.0
    try:
        d = email.utils.parsedate_to_datetime(msg.get("Date"))
        if d:
            when, ts = d.astimezone().strftime("%a %d %b %Y %H:%M"), d.timestamp()
    except (TypeError, ValueError, IndexError):
        pass
    return {"id": uid.decode() if isinstance(uid, bytes) else str(uid), "date": when, "ts": ts,
            "from": _decode(msg.get("From"))[:160], "to": _decode(msg.get("To"))[:200], "subject": _decode(msg.get("Subject"))[:200],
            "unread": "\\Seen" not in flags, "text": _plain(msg, room)}


def _max_age(cfg):
    try:
        n = int((cfg or {}).get("max_age_days") or 0)
    except (TypeError, ValueError):
        return 0
    return max(0, min(3650, n))


def _too_old(one, cfg):
    age = _max_age(cfg)
    return bool(age and one.get("ts") and one["ts"] < time.time() - age * 86400)


def search(cfg, secret, text="", sender="", since_days=14, unread=False, limit=10):
    """Every folder the user allowed, newest first across them; blocked senders and mail older than max_age_days left out."""
    if _cloud(cfg):
        return _cloud(cfg).mail(cfg["how"])["search"](cfg, text=text, sender=sender, since_days=since_days, unread=unread, limit=limit)
    limit = max(1, min(int(limit or 10), MAX_LIST))
    age = _max_age(cfg)
    if age:
        since_days = min(int(since_days), age) if since_days else age
    block = (cfg or {}).get("block") or []
    fl = folders(cfg)
    m = _login(cfg, secret)
    try:
        crit = _criteria(text, sender, since_days, unread)
        charset = "UTF-8" if any(ord(ch) > 127 for ch in " ".join(crit)) else None
        out, opened = [], 0
        for fi, folder in enumerate(fl):
            if not _select(m, folder):
                continue
            opened += 1
            typ, data = m.uid("SEARCH", charset, *crit) if charset else m.uid("SEARCH", *crit)
            uids = (data[0] or b"").split() if typ == "OK" and data else []
            got, looked = 0, 0
            for uid in reversed(uids):                  # newest first
                if got >= limit or looked >= limit * 3:
                    break
                looked += 1
                one = _fetch(m, uid, 400)
                if not one or blocked(one["from"], block) or _too_old(one, cfg):
                    continue
                one["id"] = f"{fi}.{one['id']}"
                one["snippet"] = re.sub(r"\s+", " ", one.pop("text"))[:300]
                one.pop("to", None)
                out.append(one)
                got += 1
        if not opened:
            raise imaplib.IMAP4.error("no folder named " + ", ".join(fl))
        out.sort(key=lambda x: -x["ts"])
        out = out[:limit]
        for one in out:
            one.pop("ts", None)
        return out
    finally:
        _logout(m)


def parse_id(mid, cfg):
    """'<folder index>.<uid>' (or a bare uid = folder 0) -> (folder index, uid). ValueError for anything else."""
    s = str(mid or "").strip()
    m = re.fullmatch(r"(?:(\d{1,2})\.)?(\d{1,12})", s)
    if not m:
        raise ValueError("not a message id")
    fi = int(m.group(1) or 0)
    if fi >= len(folders(cfg)):
        raise ValueError("not a message id")
    return fi, m.group(2)


def read(cfg, secret, mid, room=8000):
    if _cloud(cfg):                       # a signed-in account: its headers only, never the message (1.3.1)
        return _cloud(cfg).mail(cfg["how"])["read"](cfg, mid, room)
    fi, uid = parse_id(mid, cfg)
    m = _connect(cfg, secret, folders(cfg)[fi])
    try:
        one = _fetch(m, uid.encode(), room)
        if not one:
            raise ValueError("that message is not there any more")
        if blocked(one["from"], (cfg or {}).get("block") or []) or _too_old(one, cfg):
            raise ValueError(OUTSIDE)
        one["id"] = f"{fi}.{uid}"
        one.pop("ts", None)
        return one
    finally:
        _logout(m)


# ---------------------------------------------------------------- headers only (Today, 1.3)
HEAD_FIELDS = "FROM TO CC DATE SUBJECT LIST-ID LIST-UNSUBSCRIBE PRECEDENCE AUTO-SUBMITTED"
MAX_HEADERS = 200
_UID_RE = re.compile(rb"UID (\d+)")
_FLAGS_RE = re.compile(rb"FLAGS \(([^)]*)\)")


def _addrs(*values):
    """Lowercase addresses of one or more To/Cc headers."""
    out = []
    for _, a in email.utils.getaddresses([str(v) for v in values if v]):
        a = (a or "").strip().lower()
        if "@" in a and len(a) <= 200 and a not in out:
            out.append(a)
    return out


def _head_fetch(m, uids, fields):
    """UID FETCH of header fields only (BODY.PEEK, nothing marked read) for a few uids at a time -> [(uid, flags, raw)]."""
    out = []
    for i in range(0, len(uids), 25):
        part = b",".join(uids[i:i + 25]).decode()
        typ, data = m.uid("FETCH", part, f"(UID FLAGS BODY.PEEK[HEADER.FIELDS ({fields})])")
        if typ != "OK" or not data:
            continue
        for x in data:
            if not isinstance(x, tuple) or len(x) < 2:
                continue
            meta = x[0] if isinstance(x[0], bytes) else str(x[0]).encode()
            mu = _UID_RE.search(meta)
            if not mu:
                continue
            mf = _FLAGS_RE.search(meta)
            out.append((mu.group(1).decode(), (mf.group(1) if mf else b"").decode("ascii", "replace"), x[1] or b""))
    return out


def _search_since(m, since_days):
    crit = ["SINCE", (dt.date.today() - dt.timedelta(days=int(since_days))).strftime("%d-%b-%Y")] if since_days else ["ALL"]
    typ, data = m.uid("SEARCH", *crit)
    return (data[0] or b"").split() if typ == "OK" and data else []


def headers(cfg, secret, since_days=2, limit=60):
    """The headers of recent mail in the folders the user allowed (never a body): From, To, Cc, Date, Subject and the
    list/automatic markers. Blocked senders and mail older than max_age_days are left out. Newest first, at most `limit`.
    -> [{"id": "<folder index>.<uid>", "t", "date", "from", "from_name", "from_addr", "to", "cc", "subject", "unread",
         "list", "auto"}]"""
    if _cloud(cfg):
        return _cloud(cfg).mail(cfg["how"])["headers"](cfg, since_days=since_days, limit=limit)
    limit = max(1, min(int(limit or 60), MAX_HEADERS))
    age = _max_age(cfg)
    since_days = int(since_days or 0)
    if age:
        since_days = min(since_days, age) if since_days else age
    block = (cfg or {}).get("block") or []
    fl = folders(cfg)
    m = _login(cfg, secret)
    try:
        out, opened = [], 0
        for fi, folder in enumerate(fl):
            if not _select(m, folder):
                continue
            opened += 1
            uids = _search_since(m, since_days)[-limit:]
            for uid, flags, raw in _head_fetch(m, uids, HEAD_FIELDS):
                msg = email.message_from_bytes(raw, policy=email.policy.compat32)
                frm = _decode(msg.get("From"))[:160]
                if blocked(frm, block):
                    continue
                name, addr = email.utils.parseaddr(frm)
                ts, when = 0.0, ""
                try:
                    d = email.utils.parsedate_to_datetime(msg.get("Date"))
                    if d:
                        ts, when = d.timestamp(), d.astimezone().strftime("%a %d %b %Y %H:%M")
                except (TypeError, ValueError, IndexError):
                    pass
                one = {"t": ts}
                if _too_old(one, cfg):
                    continue
                prec = str(msg.get("Precedence") or "").strip().lower()
                auto = str(msg.get("Auto-Submitted") or "").strip().lower()
                out.append({"id": f"{fi}.{uid}", "t": ts, "date": when, "from": frm, "from_name": _decode(name)[:80] or addr[:80],
                            "from_addr": (addr or "").strip().lower()[:200],
                            "to": _addrs(msg.get("To")), "cc": _addrs(msg.get("Cc")),
                            "subject": _CTRL.sub(" ", _decode(msg.get("Subject")))[:200], "unread": "\\Seen" not in flags,
                            "list": bool(msg.get("List-Id") or msg.get("List-Unsubscribe")) or prec in ("bulk", "list", "junk"),
                            "auto": bool(auto) and auto != "no"})
        if not opened:
            raise imaplib.IMAP4.error("no folder named " + ", ".join(fl))
        out.sort(key=lambda x: -x["t"])
        return out[:limit]
    finally:
        _logout(m)


def sent_addresses(cfg, secret, limit=300):
    """Everyone the user has written to: the lowercase addresses in To and Cc of the newest `limit` messages in the
    `sent` folder (headers only). An empty set when no sent folder is named."""
    if _cloud(cfg):                       # a signed-in account: its own Sent folder, To and Cc only (1.3.1)
        return _cloud(cfg).mail(cfg["how"])["sent"](cfg, limit=limit)
    sent = (cfg or {}).get("sent")
    if not isinstance(sent, str) or not sent.strip():
        return set()
    limit = max(1, min(int(limit or 300), 1000))
    m = _login(cfg, secret)
    try:
        if not _select(m, sent.strip()):
            raise imaplib.IMAP4.error(f"no folder named {sent.strip()}")
        uids = _search_since(m, 0)[-limit:]
        out = set()
        for _uid, _flags, raw in _head_fetch(m, uids, "TO CC"):
            msg = email.message_from_bytes(raw, policy=email.policy.compat32)
            out.update(_addrs(msg.get("To"), msg.get("Cc")))
        return out
    finally:
        _logout(m)


def discover(address):
    """The IMAP server for an email address, from the address alone (1.3.1): luke_mail_discover.discover()."""
    import luke_mail_discover
    return luke_mail_discover.discover(address)


def test(cfg, secret):
    if _cloud(cfg):
        return _cloud(cfg).mail_test(cfg)
    why = problem(cfg)
    if why:
        return False, why
    fl = folders(cfg)
    sent = (cfg.get("sent") or "").strip() if isinstance(cfg.get("sent"), str) else ""
    counts = []
    try:
        m = _login(cfg, secret)
        try:
            for f in fl + ([sent] if sent else []):
                if not _select(m, f):
                    return False, f"There is no folder named “{f}” on that account."
                if f in fl and f not in [c[0] for c in counts]:
                    typ, data = m.uid("SEARCH", "UNSEEN")
                    counts.append((f, len((data[0] or b"").split()) if typ == "OK" and data else 0))
        finally:
            _logout(m)
    except imaplib.IMAP4.error as e:
        msg = str(e)
        if re.search(r"(?i)auth|login|credential|password|invalid", msg):
            return False, "The mail server refused the user name or password. Gmail, iCloud and Yahoo need an app password."
        return False, f"The mail server said: {msg[:140]}"
    except (OSError, socket.timeout, ssl.SSLError) as e:
        return False, f"Couldn't reach the mail server ({type(e).__name__})."
    return True, "Connected. " + ", ".join((f"{n} unread in {f}" if i == 0 else f"{n} in {f}") for i, (f, n) in enumerate(counts)) + "."
