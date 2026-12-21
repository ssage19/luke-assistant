"""Web Push for the web phone app (2026-12-18): what the browser on the phone is told without asking, with no Firebase
project of the user's own.

- VAPID (RFC 8292): one P-256 key pair, made once into interface/phone/vapid.json (git-ignored folder; this Windows user
  only). Every push carries `Authorization: vapid t=<ES256 JWT for the push service's origin>, k=<public key>`.
- Encryption (RFC 8291, `Content-Encoding: aes128gcm`, RFC 8188 with one record): an ephemeral P-256 key per message,
  ECDH with the browser's `p256dh`, HKDF with its `auth` secret, AES-128-GCM.
- Subscriptions live per device in luke_phone.json (`webpush: {endpoint, p256dh, auth, t}`), beside the FCM token. A 404
  or 410 from the push service clears it, as UNREGISTERED clears an FCM token.
- Endpoints: https only, port 443, a name (never an IP literal) under a known push service (`PUSH_HOSTS`, more through
  LUKE_WEBPUSH_HOSTS), and every address it resolves to must be public; the connection goes to the address that was
  checked (no second lookup), so a push can never be aimed into the LAN or at this PC.
- Content follows Luke's push setting: "full" carries the title and one clipped line; "ping" carries only kind and seq,
  and the phone shows a line with no text from the PC.
Never logged: endpoints (only their host and last 6 characters), keys, the payload.

Everything of luke_phone it uses it reads through P (set by luke_phone when it imports this one)."""
import base64
import hashlib
import hmac
import ipaddress
import json
import os
import re
import socket
import ssl
import struct
import threading
import time
from collections import deque
from pathlib import Path
from urllib.parse import urlparse

P = None                                   # the luke_phone module (set by it when it imports this one)

HERE = Path(__file__).resolve().parent
KEY_FILE = Path(os.environ.get("LUKE_VAPID_FILE") or (HERE / "phone" / "vapid.json"))
SUB_DEFAULT = "mailto:luke@example.com"    # the VAPID contact; vapid.json may name another ("sub")
PUSH_HOSTS = (".googleapis.com", ".push.apple.com", ".push.services.mozilla.com", ".notify.windows.com")
TTL_S = 3600
JWT_LIFE_S = 12 * 3600
RECORD = 4096
PAYLOAD_MAX = 3000                         # well under the 4096 bytes every push service takes
ENDPOINT_MAX = 2048

_KEY = {"priv": None, "pub": b"", "sub": SUB_DEFAULT, "error": ""}
_JWT = {}                                  # audience -> (jwt, exp)
_Q = deque()
_EV = threading.Event()
_THREAD = {"t": None}
_LOCK = threading.Lock()


def _b64(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode("ascii")


def _unb64(s):
    s = str(s or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_\-]*={0,2}", s):
        raise ValueError("not base64url")
    return base64.urlsafe_b64decode(s.rstrip("=") + "=" * (-len(s.rstrip("=")) % 4))


def _log(line):
    if P is not None:
        P.log(line)


# ------------------------------------------------------------------------------------------------ the VAPID key
def _write_restricted(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(text, encoding="utf-8")
    try:
        import luke_persist
        luke_persist.restrict(tmp)                 # this Windows user only; the rename keeps the file's rights
    except Exception:  # noqa: BLE001
        pass
    os.replace(tmp, path)


def keys():
    """(private key, raw public key 65 bytes). Made once and kept in KEY_FILE. None, b"" when it cannot be had."""
    with _LOCK:
        if _KEY["priv"] is not None:
            return _KEY["priv"], _KEY["pub"]
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import ec
        try:
            d = json.loads(KEY_FILE.read_text(encoding="utf-8-sig"))
            priv = ec.derive_private_key(int.from_bytes(_unb64(d["private"]), "big"), ec.SECP256R1())
            sub = str(d.get("sub") or SUB_DEFAULT)
        except FileNotFoundError:
            priv, sub = ec.generate_private_key(ec.SECP256R1()), SUB_DEFAULT
            raw = priv.private_numbers().private_value.to_bytes(32, "big")
            pub = priv.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
            try:
                _write_restricted(KEY_FILE, json.dumps({"private": _b64(raw), "public": _b64(pub), "sub": sub,
                                                        "made": round(time.time())}, indent=1))
                _log("webpush: VAPID key made")
            except OSError as e:
                _KEY["error"] = f"the key could not be saved ({type(e).__name__})"
                _log("webpush: " + _KEY["error"])
                return None, b""
        except (OSError, ValueError, KeyError, TypeError) as e:
            _KEY["error"] = f"{KEY_FILE.name} could not be used ({type(e).__name__})"
            _log("webpush: " + _KEY["error"])
            return None, b""
        if not re.fullmatch(r"(mailto:[^\s@]+@[^\s@]+|https://\S+)", sub):
            sub = SUB_DEFAULT
        _KEY.update(priv=priv, sub=sub, error="",
                    pub=priv.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint))
        return _KEY["priv"], _KEY["pub"]


def public_key():
    """The application server key the browser subscribes with (base64url, 65 bytes uncompressed), or ""."""
    _, pub = keys()
    return _b64(pub) if pub else ""


def ready():
    return bool(public_key())


# ------------------------------------------------------------------------------------------------ RFC 8292: VAPID
def audience(endpoint):
    u = urlparse(endpoint)
    return f"{u.scheme}://{u.hostname}" + (f":{u.port}" if u.port and u.port != 443 else "")


def vapid_jwt(aud, now=None):
    priv, _ = keys()
    if priv is None:
        return ""
    now = int(now or time.time())
    got = _JWT.get(aud)
    if got and got[1] - now > 3600:
        return got[0]
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
    head = _b64(json.dumps({"typ": "JWT", "alg": "ES256"}, separators=(",", ":")).encode())
    exp = now + JWT_LIFE_S
    body = _b64(json.dumps({"aud": aud, "exp": exp, "sub": _KEY["sub"]}, separators=(",", ":")).encode())
    r, s = decode_dss_signature(priv.sign(f"{head}.{body}".encode(), ec.ECDSA(hashes.SHA256())))
    jwt = f"{head}.{body}.{_b64(r.to_bytes(32, 'big') + s.to_bytes(32, 'big'))}"
    _JWT[aud] = (jwt, exp)
    return jwt


def vapid_header(endpoint):
    jwt = vapid_jwt(audience(endpoint))
    return f"vapid t={jwt}, k={_b64(_KEY['pub'])}" if jwt else ""


# ------------------------------------------------------------------------------------------------ RFC 8291: the payload
def _hkdf(salt, ikm, info, n):
    prk = hmac.new(salt, ikm, hashlib.sha256).digest()
    return hmac.new(prk, info + b"\x01", hashlib.sha256).digest()[:n]


def encrypt(plain, p256dh, auth, salt=None, server_key=None):
    """One aes128gcm record for the subscriber's keys (p256dh: 65-byte point, auth: 16 bytes, both base64url)."""
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    ua_pub = _unb64(p256dh)
    secret = _unb64(auth)
    ua = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), ua_pub)
    as_priv = server_key or ec.generate_private_key(ec.SECP256R1())
    as_pub = as_priv.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    shared = as_priv.exchange(ec.ECDH(), ua)
    ikm = _hkdf(secret, shared, b"WebPush: info\x00" + ua_pub + as_pub, 32)
    salt = salt or os.urandom(16)
    cek = _hkdf(salt, ikm, b"Content-Encoding: aes128gcm\x00", 16)
    nonce = _hkdf(salt, ikm, b"Content-Encoding: nonce\x00", 12)
    if len(plain) + 17 > RECORD:
        raise ValueError("payload too large")
    body = AESGCM(cek).encrypt(nonce, plain + b"\x02", None)     # 0x02: the last (only) record, no padding
    return salt + struct.pack(">I", RECORD) + bytes([len(as_pub)]) + as_pub + body


# ------------------------------------------------------------------------------------------------ where a push may go
def _hosts():
    extra = tuple("." + h.strip().lstrip(".").lower() for h in (os.environ.get("LUKE_WEBPUSH_HOSTS") or "").split(",") if h.strip())
    return PUSH_HOSTS + extra


def endpoint_ok(url):
    """(ok, why) for a subscription's endpoint, before anything is stored or sent."""
    if not isinstance(url, str) or not url or len(url) > ENDPOINT_MAX or any(c.isspace() for c in url):
        return False, "not an address"
    try:
        u = urlparse(url)
        port = u.port
    except ValueError:
        return False, "not an address"
    if u.scheme != "https":
        return False, "https only"
    if u.username or u.password or not u.hostname:
        return False, "not an address"
    if port not in (None, 443):
        return False, "port 443 only"
    host = u.hostname.lower().rstrip(".")
    try:
        ipaddress.ip_address(host)
        return False, "a numeric address is not a push service"
    except ValueError:
        pass
    if host == "localhost" or host.endswith((".localhost", ".local", ".lan", ".home", ".internal", ".arpa")) or "." not in host:
        return False, "a local name is not a push service"
    if not any(host.endswith(h) for h in _hosts()):
        return False, "not a known push service"
    return True, ""


def _public_addrs(host):
    """Every address the name resolves to, only if all of them are public. [] otherwise."""
    try:
        infos = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    except OSError:
        return []
    addrs = []
    for fam, _, _, _, sa in infos:
        ip = ipaddress.ip_address(sa[0].split("%")[0])
        if not ip.is_global or ip.is_multicast:
            return []
        addrs.append((fam, sa))
    return addrs


def _post(url, body, headers, timeout=15):
    """POST to a push service, connecting to an address that was checked to be public (the TLS name is the host's)."""
    u = urlparse(url)
    host = u.hostname.lower().rstrip(".")
    addrs = _public_addrs(host)
    if not addrs:
        return 0, b"refused: the push service's name does not resolve to public addresses only"
    fam, sa = addrs[0]
    raw = socket.socket(fam, socket.SOCK_STREAM)
    raw.settimeout(timeout)
    try:
        raw.connect(sa)
        s = ssl.create_default_context().wrap_socket(raw, server_hostname=host)
    except OSError:
        raw.close()
        raise
    try:
        path = (u.path or "/") + (("?" + u.query) if u.query else "")
        head = [f"POST {path} HTTP/1.1", f"Host: {host}", f"Content-Length: {len(body)}", "Connection: close"]
        head += [f"{k}: {v}" for k, v in headers.items()]
        s.sendall(("\r\n".join(head) + "\r\n\r\n").encode("latin-1") + body)
        data = b""
        while len(data) < 65536:
            chunk = s.recv(8192)
            if not chunk:
                break
            data += chunk
        m = re.match(rb"HTTP/1\.[01] (\d{3})", data)
        return (int(m.group(1)) if m else 0), data.split(b"\r\n\r\n", 1)[-1][:4096]
    finally:
        s.close()


# ------------------------------------------------------------------------------------------------ subscriptions
def _tail(endpoint):
    return f"{urlparse(endpoint).hostname or '?'} …{endpoint[-6:]}"


def subscribe(dev, d):
    """POST /phone/webpush/subscribe {endpoint, keys:{p256dh, auth}} -> (status, body)."""
    endpoint = d.get("endpoint")
    k = d.get("keys") if isinstance(d.get("keys"), dict) else {}
    ok, why = endpoint_ok(endpoint)
    if not ok:
        _log(f"{dev['device_id']} webpush refused: {why}")
        return 400, {"error": "bad_endpoint", "message": f"That push address cannot be used ({why})."}
    try:
        from cryptography.hazmat.primitives.asymmetric import ec
        p256dh, auth = _unb64(k.get("p256dh")), _unb64(k.get("auth"))
        if len(p256dh) != 65 or p256dh[0] != 4 or len(auth) != 16:
            raise ValueError("sizes")
        ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), p256dh)
    except (ValueError, TypeError):
        return 400, {"error": "bad_keys", "message": "Those are not the browser's push keys."}
    if not ready():
        return 503, {"error": "no_key", "message": "Luke has no push key: " + (_KEY["error"] or "unknown reason")}
    with P._LOCK:
        dev["webpush"] = {"endpoint": endpoint, "p256dh": _b64(p256dh), "auth": _b64(auth), "t": round(time.time())}
        P._save()
    _log(f"{dev['device_id']} webpush set ({_tail(endpoint)})")
    return 200, {"ok": True}


def unsubscribe(dev):
    with P._LOCK:
        had = bool(dev.get("webpush"))
        dev.pop("webpush", None)
        P._save()
    if had:
        _log(f"{dev['device_id']} webpush cleared (by the phone)")
    return 200, {"ok": True}


# ------------------------------------------------------------------------------------------------ sending
TITLES = {"needs_you": "{name} needs you", "permission": "{name}: permission", "finished": "{name} has finished", "luke": "Luke",
          "reminder": "Reminder", "brief": "Your brief", "handoff": "Continue on your phone", "result": "{name}: result ready"}


def payload(kind, it, content):
    """The JSON the service worker gets. 'ping': kind and seq only (no text from the PC)."""
    if content == "ping":
        return {"kind": kind, "seq": int(it.get("seq") or 0), "ping": 1}
    name = P._clean(it.get("name"), 60)
    title = TITLES.get(kind, "Luke").format(name=name) if name or kind in ("reminder", "brief", "handoff") else "Luke"
    out = {"kind": kind, "seq": int(it.get("seq") or 0), "title": P._clean(title, 80),
           "body": P._clean(it.get("body") or it.get("text"), P.PUSH_BODY),
           "project_id": str(it.get("project_id") or "")[:40], "ask_id": str(it.get("ask_id") or "")[:40]}
    if kind == "reminder":                     # 1.3: the notification's buttons act on the task by its id
        out.update(task_id=str(it.get("task_id") or "")[:20], due=int(float(it.get("due") or 0)),
                   actions=[{"action": "done", "title": "Done"}, {"action": "snooze", "title": "Snooze 10 min"}]
                   if it.get("task_id") else [])
    if kind == "handoff":                      # 1.3: which session to open on the phone
        out.update(session_id=str(it.get("session_id") or "")[:80])
    if kind == "result":                       # 1.3: which workbench job (or scheduled run) it is
        out.update(job_id=str(it.get("job_id") or "")[:20], run_id=str(it.get("run_id") or "")[:20])
    if it.get("session_id") and it.get("sig"):
        out.update(session_id=str(it["session_id"])[:80], sig=str(it["sig"])[:80], free=int(it.get("free") or 0),
                   options=[{"n": int(o.get("n") or 0), "label": P._clean(o.get("label"), 40)} for o in (it.get("options") or [])[:2]])
    return out


def message(sub, kind, it, content):
    """(body bytes, headers) for one subscription."""
    data = json.dumps(payload(kind, it, content), ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(data) > PAYLOAD_MAX:
        data = json.dumps(payload(kind, it, "ping")).encode()
    topic = re.sub(r"[^A-Za-z0-9_-]", "", "luke" if content == "ping" else (it.get("project_id") or kind))[:32] or "luke"
    hdr = {"Content-Type": "application/octet-stream", "Content-Encoding": "aes128gcm", "TTL": str(TTL_S),
           "Urgency": "high" if kind in ("needs_you", "permission", "reminder") else "normal", "Topic": topic,
           "Authorization": vapid_header(sub["endpoint"])}
    return encrypt(data, sub["p256dh"], sub["auth"]), hdr


def queue(kind, it, content):
    """Called where FCM pushes are queued (luke_phone_push._queue_push): same events, same prefs, same content setting."""
    with P._LOCK:
        targets = [(d["device_id"], dict(d["webpush"])) for d in P._DB["devices"]
                   if isinstance(d.get("webpush"), dict) and d["webpush"].get("endpoint")
                   and dict(P.PREFS_DEFAULT, **(d.get("prefs") or {})).get(kind)]
    if not targets or not ready():
        return 0
    for did, sub in targets:
        _Q.append((did, sub, kind, dict(it), content))
    _start()
    _EV.set()
    return len(targets)


def _start():
    with _LOCK:
        if _THREAD["t"] is None or not _THREAD["t"].is_alive():
            _THREAD["t"] = threading.Thread(target=_sender, daemon=True, name="phone-webpush")
            _THREAD["t"].start()


def send_one(did, sub, kind, it, content):
    """One push. -> the push service's status (0 when it could not be reached)."""
    ok, why = endpoint_ok(sub.get("endpoint"))
    if not ok:
        _log(f"{did} webpush {kind}: not sent ({why})")
        return 0
    body, hdr = message(sub, kind, it, content)
    st, resp = _post(sub["endpoint"], body, hdr)
    _log(f"{did} webpush {kind} {P._clean(it.get('name'), 60)!r}: {st} ({_tail(sub['endpoint'])})")
    if st in (404, 410):
        with P._LOCK:
            for d in P._DB["devices"]:
                if d["device_id"] == did and isinstance(d.get("webpush"), dict) and d["webpush"].get("endpoint") == sub["endpoint"]:
                    d.pop("webpush", None)
            P._save()
        _log(f"{did} webpush cleared ({st})")
    elif st in (401, 403):
        _JWT.clear()
    return st


def _sender():
    while True:
        _EV.wait(30)
        _EV.clear()
        while _Q:
            did, sub, kind, it, content = _Q.popleft()
            try:
                send_one(did, sub, kind, it, content)
            except Exception as e:  # noqa: BLE001
                _log(f"{did} webpush {kind} failed: {type(e).__name__}")
