"""Email for Luke's connections (1.2.2, 2026-12-20): IMAP, read only. The mailbox is opened read-only (EXAMINE) and
messages are fetched with BODY.PEEK, so nothing is marked read, moved or deleted. Works with Gmail (an app
password), iCloud, Fastmail, Outlook.com where IMAP passwords are allowed, and local bridges such as Proton Mail
Bridge (plain or STARTTLS on 127.0.0.1 only).

    search(cfg, secret, text=, sender=, since_days=, unread=, limit=) -> [{id, date, from, subject, snippet, unread}]
    read(cfg, secret, uid) -> {id, date, from, to, subject, text}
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

TIMEOUT = 25
MAX_LIST = 25
PEEK_BYTES = 200_000
LOOPBACK = ("127.0.0.1", "localhost", "::1")


def problem(cfg):
    cfg = cfg or {}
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
    return ""


def _connect(cfg, secret):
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
    folder = cfg.get("folder") or "INBOX"
    typ, _ = m.select(_quote(folder), readonly=True)
    if typ != "OK":
        m.logout()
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
    when = ""
    try:
        d = email.utils.parsedate_to_datetime(msg.get("Date"))
        when = d.astimezone().strftime("%a %d %b %Y %H:%M") if d else ""
    except (TypeError, ValueError, IndexError):
        pass
    return {"id": uid.decode() if isinstance(uid, bytes) else str(uid), "date": when, "from": _decode(msg.get("From"))[:160],
            "to": _decode(msg.get("To"))[:200], "subject": _decode(msg.get("Subject"))[:200],
            "unread": "\\Seen" not in flags, "text": _plain(msg, room)}


def search(cfg, secret, text="", sender="", since_days=14, unread=False, limit=10):
    limit = max(1, min(int(limit or 10), MAX_LIST))
    m = _connect(cfg, secret)
    try:
        crit = _criteria(text, sender, since_days, unread)
        charset = "UTF-8" if any(ord(ch) > 127 for ch in " ".join(crit)) else None
        typ, data = m.uid("SEARCH", charset, *crit) if charset else m.uid("SEARCH", *crit)
        uids = (data[0] or b"").split() if typ == "OK" and data else []
        out = []
        for uid in reversed(uids[-limit:]):              # newest first
            one = _fetch(m, uid, 400)
            if one:
                one["snippet"] = re.sub(r"\s+", " ", one.pop("text"))[:300]
                one.pop("to", None)
                out.append(one)
        return out
    finally:
        try:
            m.logout()
        except (OSError, imaplib.IMAP4.error):
            pass


def read(cfg, secret, uid, room=8000):
    if not re.fullmatch(r"\d{1,12}", str(uid or "")):
        raise ValueError("not a message id")
    m = _connect(cfg, secret)
    try:
        one = _fetch(m, str(uid).encode(), room)
        if not one:
            raise ValueError("that message is not there any more")
        return one
    finally:
        try:
            m.logout()
        except (OSError, imaplib.IMAP4.error):
            pass


def test(cfg, secret):
    why = problem(cfg)
    if why:
        return False, why
    try:
        m = _connect(cfg, secret)
        try:
            typ, data = m.uid("SEARCH", "UNSEEN")
            n = len((data[0] or b"").split()) if typ == "OK" and data else 0
        finally:
            m.logout()
    except imaplib.IMAP4.error as e:
        msg = str(e)
        if re.search(r"(?i)auth|login|credential|password|invalid", msg):
            return False, "The mail server refused the user name or password. Gmail and iCloud need an app password."
        return False, f"The mail server said: {msg[:140]}"
    except (OSError, socket.timeout, ssl.SSLError) as e:
        return False, f"Couldn't reach the mail server ({type(e).__name__})."
    return True, f"Connected. {n} unread in {cfg.get('folder') or 'INBOX'}."
