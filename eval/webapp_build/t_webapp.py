"""The web phone app, server side, offline: the real luke_phone listener on a port of its own (standin.py) with a
temporary device file and VAPID key. Nothing real is touched; no request leaves this PC (push services are stand-ins).

    server-venv\\Scripts\\python.exe t_webapp.py

1. who may come in: the Origin / Sec-Fetch-Site / Host / X-Forwarded-Host matrix
2. the app's files: served with no token, the right types and the strict headers; nothing else of the folder
3. the API still needs the token, from a browser too
4. Web Push: key, subscribe, endpoint refusals (SSRF), VAPID JWT verified with the public key, the payload decrypted
   with the subscriber's private key per RFC 8291, "ping" carries no text, 404/410 clear the subscription, prefs
5. the log: no endpoint, no keys, no token
"""
import base64
import hashlib
import hmac
import http.client
import json
import os
import re
import struct
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import standin  # noqa: E402

PORT = 18757
P = standin.start(PORT)
import luke_phone_web  # noqa: E402
import luke_webpush as W  # noqa: E402
from cryptography.hazmat.primitives import hashes, serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import ec  # noqa: E402
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature  # noqa: E402
from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # noqa: E402

ok = 0
fails = []


def check(c, what):
    global ok
    if c:
        ok += 1
    else:
        fails.append(what)
        print("FAIL:", what)


LOOP = f"127.0.0.1:{PORT}"
TS = "pc.tailnet.ts.net"


def raw(method, path, headers=None, body=None, host=LOOP):
    """One request with exactly these headers (Host included). -> (status, headers dict, body bytes)"""
    c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=30)
    hd = {"Host": host}
    hd.update(headers or {})
    data = json.dumps(body).encode() if isinstance(body, dict) else body
    if data is not None:
        hd.setdefault("Content-Type", "application/json")
        hd["Content-Length"] = str(len(data))
    c.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
    for k, v in hd.items():
        c.putheader(k, v)
    c.endheaders(data)
    r = c.getresponse()
    out = r.status, {k.lower(): v for k, v in r.getheaders()}, r.read()
    c.close()
    return out


def js(b):
    try:
        return json.loads(b or b"{}")
    except ValueError:
        return {}


def b64d(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


# ------------------------------------------------------------------ 1. who may come in
SAME = {"Sec-Fetch-Site": "same-origin"}
M = [  # (what, method, path, host, headers, expect 403?)
    ("app: no browser headers", "GET", "/phone/hello", LOOP, {}, False),
    ("origin elsewhere", "GET", "/phone/hello", LOOP, {"Origin": "http://x"}, True),
    ("origin null", "GET", "/phone/hello", LOOP, {"Origin": "null"}, True),
    ("cross-site", "GET", "/phone/hello", LOOP, {"Sec-Fetch-Site": "cross-site"}, True),
    ("same-site is not same-origin", "GET", "/phone/hello", TS, {"Sec-Fetch-Site": "same-site"}, True),
    ("none on the API", "GET", "/phone/hello", TS, {"Sec-Fetch-Site": "none"}, True),
    ("same-origin GET (no Origin)", "GET", "/phone/hello", TS, SAME, False),
    ("same-origin POST, Origin https://Host", "POST", "/phone/pair", TS, dict(SAME, Origin="https://" + TS), False),
    ("Origin https://Host:443", "POST", "/phone/pair", TS + ":443", dict(SAME, Origin="https://" + TS), False),
    ("Origin http:// for a tailnet Host", "POST", "/phone/pair", TS, dict(SAME, Origin="http://" + TS), True),
    ("Origin of another tailnet name", "POST", "/phone/pair", TS, dict(SAME, Origin="https://other.tailnet.ts.net"), True),
    ("right Origin, cross-site", "POST", "/phone/pair", TS, {"Origin": "https://" + TS, "Sec-Fetch-Site": "cross-site"}, True),
    ("right Origin, no Sec-Fetch (older Safari)", "POST", "/phone/pair", TS, {"Origin": "https://" + TS}, False),
    ("loopback Host + X-Forwarded-Host", "POST", "/phone/pair", LOOP,
     dict(SAME, Origin="https://" + TS, **{"X-Forwarded-Host": TS, "X-Forwarded-Proto": "https"}), False),
    ("X-Forwarded-Host believed only on a loopback Host", "POST", "/phone/pair", "evil.example",
     dict(SAME, Origin="https://" + TS, **{"X-Forwarded-Host": TS}), True),
    ("X-Forwarded-Proto http", "POST", "/phone/pair", LOOP,
     dict(SAME, Origin="https://" + TS, **{"X-Forwarded-Host": TS, "X-Forwarded-Proto": "http"}), True),
    ("browser on this PC: http://127.0.0.1", "POST", "/phone/pair", LOOP, dict(SAME, Origin="http://" + LOOP), False),
    ("browser on this PC: http://localhost", "POST", "/phone/pair", f"localhost:{PORT}", dict(SAME, Origin=f"http://localhost:{PORT}"), False),
    ("DNS rebinding (http, its own name)", "POST", "/phone/pair", f"evil.example:{PORT}", dict(SAME, Origin=f"http://evil.example:{PORT}"), True),
    ("loopback Host, https Origin of it", "POST", "/phone/pair", LOOP, dict(SAME, Origin="https://" + LOOP), True),
    ("bad Host", "POST", "/phone/pair", "a b", dict(SAME, Origin="https://a b"), True),
    ("funnel (public internet)", "GET", "/phone/hello", TS, {"Tailscale-Funnel-Request": "?1"}, True),
    ("funnel, app file", "GET", "/phone/app/", TS, {"Tailscale-Funnel-Request": "?1"}, True),
    ("app file, typed address (none)", "GET", "/phone/app/", TS, {"Sec-Fetch-Site": "none", "Sec-Fetch-Mode": "navigate", "Sec-Fetch-Dest": "document"}, False),
    ("app file, link from elsewhere (navigate)", "GET", "/phone/app/", TS, {"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "navigate", "Sec-Fetch-Dest": "document"}, False),
    ("app file, script from elsewhere", "GET", "/phone/app/app.js", TS, {"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "no-cors", "Sec-Fetch-Dest": "script"}, True),
    ("app file, framed from elsewhere", "GET", "/phone/app/", TS, {"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "navigate", "Sec-Fetch-Dest": "iframe"}, True),
    ("API, cross-site navigation", "GET", "/phone/board", TS, {"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "navigate", "Sec-Fetch-Dest": "document"}, True),
    ("app file, same-origin with Origin", "GET", "/phone/app/app.js", TS, dict(SAME, Origin="https://" + TS), False),
]
for what, m, path, host, hd, deny in M:
    body = {"code": "x"} if m == "POST" else None
    st, _, b = raw(m, path, hd, body, host=host)
    check((st == 403) == deny, f"access: {what} -> {st}")
check(raw("GET", "/phone/hello", {"Origin": "http://x"})[0] == 403 and js(raw("GET", "/phone/hello", {"Origin": "http://x"})[2]).get("error") == "origin",
      "403 body names the origin")
# the rule itself, with a plain dict standing in for the headers
check(luke_phone_web.own_origins({"Host": TS}) == {"https://" + TS}, "own origin of a tailnet Host")
check(luke_phone_web.own_origins({"Host": LOOP, "X-Forwarded-Host": TS}) == {"http://" + LOOP, "https://" + TS}, "loopback Host + XFH")
check(luke_phone_web.own_origins({"Host": TS, "X-Forwarded-Host": "evil.example"}) == {"https://" + TS}, "XFH ignored on a tailnet Host")

# ------------------------------------------------------------------ 2. the app's files
st, hd, b = raw("GET", "/phone/app/", {"Sec-Fetch-Site": "none"}, host=TS)
check(st == 200 and hd["content-type"].startswith("text/html") and b"app.js" in b, "index served, no token")
csp = hd.get("content-security-policy", "")
check("script-src 'self'" in csp and "default-src 'none'" in csp and "frame-ancestors 'none'" in csp and "unsafe-inline" not in csp, f"CSP {csp}")
check(hd.get("x-content-type-options") == "nosniff" and hd.get("referrer-policy") == "no-referrer" and hd.get("x-frame-options") == "DENY", "strict headers")
html = b.decode("utf-8")
check(not re.search(r"<script(?![^>]*\bsrc=)", html) and not re.search(r"\son[a-z]+\s*=", html) and " style=" not in html, "no inline script, handler or style")
st, hd, _ = raw("GET", "/phone/app", {}, host=TS)
check(st == 301 and hd.get("location") == "/phone/app/", "/phone/app -> /phone/app/")
types_ = {"app.js": "text/javascript", "theme.js": "text/javascript", "app.css": "text/css", "sw.js": "text/javascript", "rec-worklet.js": "text/javascript",
          "manifest.webmanifest": "application/manifest+json", "icons/icon-192.png": "image/png", "icons/maskable-512.png": "image/png",
          "icons/apple-touch-icon.png": "image/png", "icons/badge-72.png": "image/png"}
for f, t in types_.items():
    st, hd, b = raw("GET", "/phone/app/" + f, SAME, host=TS)
    check(st == 200 and hd["content-type"].startswith(t) and len(b) > 50, f"{f}: {st} {hd.get('content-type')}")
st, hd, _ = raw("GET", "/phone/app/sw.js", SAME, host=TS)
check(hd.get("service-worker-allowed") == "/phone/app/", "service worker scope header")
man = js(raw("GET", "/phone/app/manifest.webmanifest", SAME, host=TS)[2])
check(man.get("scope") == "/phone/app/" and man.get("start_url", "").startswith("/phone/app/") and man.get("display") == "standalone"
      and any(i.get("purpose") == "maskable" for i in man.get("icons", [])), "manifest")
for bad in ("/phone/app/make_icons.py", "/phone/app/../luke_phone.py", "/phone/app/..%2Fluke_phone.py", "/phone/app/icons/../../luke_server.py",
            "/phone/app/fonts/Newsreader-normal-300_700.woff2", "/phone/app/fonts/fonts.css", "/phone/app/nothing.js", "/phone/apps",
            # changed on purpose (2026-12-18, Apple-style redesign): the app uses the system font stack, no font files
            "/phone/app/fonts/Oxanium.woff2", "/phone/app/fonts/PlexSans-Regular.woff2", "/phone/app/fonts/PlexMono-400.woff2"):
    check(raw("GET", bad, {}, host=TS)[0] == 404, f"not served: {bad}")
st, hd, _ = raw("GET", "/phone/app/app.js", {}, host=TS)
check(raw("GET", "/phone/app/app.js", {"If-None-Match": hd["etag"]}, host=TS)[0] == 304, "ETag -> 304")
check("no-cache" in hd.get("cache-control", ""), "app code revalidated every time")
check(raw("POST", "/phone/app/", {}, {"x": 1}, host=TS)[0] == 404, "no POST to app files")
check(raw("GET", "/", {}, host=TS)[0] == 404 and raw("GET", "/board", {}, host=TS)[0] == 404, "other paths still 404")

# ------------------------------------------------------------------ 3. the API still needs the token, from a browser too
BR = dict(SAME, Origin="https://" + TS)
check(raw("GET", "/phone/board", SAME, host=TS)[0] == 401, "board needs the token (browser)")
check(raw("GET", "/phone/webpush/key", SAME, host=TS)[0] == 401, "webpush key needs the token")
check(raw("POST", "/phone/webpush/subscribe", BR, {"endpoint": "https://fcm.googleapis.com/fcm/send/x"}, host=TS)[0] == 401, "subscribe needs the token")
check(raw("GET", "/phone/board", dict(SAME, Authorization="Bearer nope"), host=TS)[0] == 401, "a wrong token is refused")
code = standin.make_code(P)
st, _, b = raw("POST", "/phone/pair", BR, {"code": code, "device_name": "Web — iPhone", "app_version": "web-1"}, host=TS)
r = js(b)
check(st == 200 and len(r.get("token", "")) == 43, f"pair from the browser {st}")
TOK, DID = r["token"], r["device_id"]
AUTH = dict(BR, Authorization="Bearer " + TOK)
GET_AUTH = dict(SAME, Authorization="Bearer " + TOK)
st, _, b = raw("GET", "/phone/board", GET_AUTH, host=TS)
check(st == 200 and js(b)["projects"][0]["name"] == "Kestrel Forge", "board with the token")
dev = [d for d in P._DB["devices"] if d["device_id"] == DID][0]
check(dev["name"] == "Web — iPhone" and dev["app_version"] == "web-1", "device name and version kept")

# ------------------------------------------------------------------ 4. Web Push
st, _, b = raw("GET", "/phone/webpush/key", GET_AUTH, host=TS)
KEY = js(b).get("key", "")
pub = b64d(KEY)
check(st == 200 and len(pub) == 65 and pub[0] == 4 and js(b).get("subscribed") is False, "public key: 65-byte point")
vap = json.load(open(W.KEY_FILE, encoding="utf-8"))
check(b64d(vap["public"]) == pub and len(b64d(vap["private"])) == 32, "key kept in vapid.json")
check(str(W.KEY_FILE).startswith(standin.TMP), "test key in the temporary folder only")

ua_priv = ec.generate_private_key(ec.SECP256R1())
ua_pub = ua_priv.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
auth = os.urandom(16)
KEYS = {"p256dh": base64.urlsafe_b64encode(ua_pub).decode().rstrip("="), "auth": base64.urlsafe_b64encode(auth).decode().rstrip("=")}
EP = "https://fcm.googleapis.com/fcm/send/eXaMpLeToKeN:APA91bTESTENDPOINTabcdef123456"
bad_eps = ["http://fcm.googleapis.com/fcm/send/x", "https://127.0.0.1/push", "https://10.0.0.5/push", "https://192.168.1.20/push",
           "https://[::1]/push", "https://localhost/push", "https://printer.local/push", "https://push.example.com/x",
           "https://fcm.googleapis.com:8443/x", "https://user:pw@fcm.googleapis.com/x", "ftp://fcm.googleapis.com/x",
           "https://169.254.169.254/latest", "https://fcm.googleapis.com.evil.example/x", "", "https://fcm.googleapis.com/" + "x" * 3000]
for e in bad_eps:
    P._RATE.clear()                       # the small routes allow 10 a minute
    st, _, b = raw("POST", "/phone/webpush/subscribe", AUTH, {"endpoint": e, "keys": KEYS}, host=TS)
    check(st == 400 and js(b).get("error") == "bad_endpoint", f"endpoint refused: {e[:50]} -> {st}")
for bk in ({"p256dh": KEYS["p256dh"], "auth": "AAAA"}, {"p256dh": "BAAA", "auth": KEYS["auth"]}, {"p256dh": "not base64!", "auth": KEYS["auth"]},
           {"p256dh": base64.urlsafe_b64encode(b"\x04" + b"\x01" * 64).decode().rstrip("="), "auth": KEYS["auth"]}):
    P._RATE.clear()
    check(raw("POST", "/phone/webpush/subscribe", AUTH, {"endpoint": EP, "keys": bk}, host=TS)[0] == 400, "bad keys refused")
check(not dev.get("webpush"), "nothing stored after refusals")
P._RATE.clear()
st, _, b = raw("POST", "/phone/webpush/subscribe", AUTH, {"endpoint": EP, "keys": KEYS}, host=TS)
check(st == 200 and dev.get("webpush", {}).get("endpoint") == EP, "subscribed")
db = json.load(open(os.environ["LUKE_PHONE_FILE"], encoding="utf-8"))
check([d for d in db["devices"] if d["device_id"] == DID][0]["webpush"]["auth"] == KEYS["auth"], "subscription kept in luke_phone.json beside fcm")
check(P.devices_public()[0]["push"] is True and P.state()["push"]["web"] == 1 and P.state()["push"]["configured"], "Settings > Phones sees it")
check(js(raw("GET", "/phone/webpush/key", GET_AUTH, host=TS)[2]).get("subscribed") is True, "key route says subscribed")
# the SSRF check at send time: a known name that resolves into the LAN is never connected to
real_gai = W.socket.getaddrinfo
W.socket.getaddrinfo = lambda *a, **k: [(2, 1, 6, "", ("10.1.2.3", 443))]
st, why = standin.REAL_POST(EP, b"x", {})
check(st == 0 and b"refused" in why, "name resolving to a private address: not connected")
W.socket.getaddrinfo = lambda *a, **k: [(2, 1, 6, "", ("142.250.1.1", 443)), (2, 1, 6, "", ("127.0.0.1", 443))]
check(W._public_addrs("fcm.googleapis.com") == [], "one private address among public ones: refused")
W.socket.getaddrinfo = real_gai

SENT = []


def fake_post(url, body, headers, timeout=15):
    SENT.append((url, body, headers))
    return FAKE["status"], b""


FAKE = {"status": 201}
W._post = fake_post


def wait_sent(n, t=5):
    end = time.time() + t
    while len(SENT) < n and time.time() < end:
        time.sleep(0.05)
    return len(SENT) >= n


def decrypt(body):
    """RFC 8291 + RFC 8188, from the subscriber's side, written here independently of luke_webpush."""
    salt, rs, idlen = body[:16], struct.unpack(">I", body[16:20])[0], body[20]
    as_pub = body[21:21 + idlen]
    ct = body[21 + idlen:]
    shared = ua_priv.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), as_pub))

    def hkdf(s, ikm, info, n):
        prk = hmac.new(s, ikm, hashlib.sha256).digest()
        return hmac.new(prk, info + b"\x01", hashlib.sha256).digest()[:n]
    ikm = hkdf(auth, shared, b"WebPush: info\x00" + ua_pub + as_pub, 32)
    cek = hkdf(salt, ikm, b"Content-Encoding: aes128gcm\x00", 16)
    nonce = hkdf(salt, ikm, b"Content-Encoding: nonce\x00", 12)
    plain = AESGCM(cek).decrypt(nonce, ct, None)
    assert rs >= 18 and len(ct) <= rs
    plain = plain.rstrip(b"\x00")
    assert plain.endswith(b"\x02"), "last-record delimiter"
    return json.loads(plain[:-1])


it = {"seq": 7, "name": "Kestrel Forge", "project_id": "a1b2c3d4", "ask_id": "9f2e01aa", "text": "Kestrel Forge has a question: “Do you approve?”",
      "body": "Do you approve the two fixes?"}
P._DB["settings"]["push_content"] = "full"
P._queue_push("needs_you", dict(it))
check(wait_sent(1), "push sent")
url, body, hd = SENT[-1]
check(url == EP, "to the subscription's endpoint")
check(hd["Content-Encoding"] == "aes128gcm" and hd["TTL"] == "3600" and hd["Urgency"] == "high" and hd["Topic"] == "a1b2c3d4"
      and hd["Content-Type"] == "application/octet-stream", f"push headers {hd}")
m = re.fullmatch(r"vapid t=([^,]+), k=(\S+)", hd["Authorization"])
check(bool(m) and m.group(2) == KEY, "Authorization: vapid t=…, k=<public key>")
h64, c64, s64 = m.group(1).split(".")
head, claims, sig = json.loads(b64d(h64)), json.loads(b64d(c64)), b64d(s64)
check(head == {"typ": "JWT", "alg": "ES256"} and len(sig) == 64, "JWT header, raw 64-byte signature")
vk = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), pub)
try:
    vk.verify(encode_dss_signature(int.from_bytes(sig[:32], "big"), int.from_bytes(sig[32:], "big")), f"{h64}.{c64}".encode(), ec.ECDSA(hashes.SHA256()))
    verified = True
except Exception:  # noqa: BLE001
    verified = False
check(verified, "VAPID JWT verifies with the public key")
check(claims["aud"] == "https://fcm.googleapis.com" and 0 < claims["exp"] - time.time() <= 86400 and claims["sub"].startswith("mailto:"), f"claims {claims}")
d = decrypt(body)
check(d["title"] == "Kestrel Forge needs you" and d["body"] == "Do you approve the two fixes?" and d["project_id"] == "a1b2c3d4" and d["seq"] == 7,
      f"payload decrypts {d}")
check(body[21:86] != ua_pub and len(body) < 4096, "a fresh server key per message, under 4 KB")
# a prompt on a session: the option buttons ride along
P._queue_push("needs_you", dict(it, seq=8, session_id="host:kf1", sig="sig-abc123", free=3,
                                options=[{"n": 1, "label": "Amber"}, {"n": 2, "label": "Green"}, {"n": 3, "label": "Type"}]))
check(wait_sent(2), "prompt push sent")
# the message with seq 8, not simply the last one sent (another push could land after it: this failed once in a full run)
d = next((x for x in (decrypt(s[1]) for s in SENT[1:]) if x.get("seq") == 8), {})
check(d["session_id"] == "host:kf1" and d["sig"] == "sig-abc123" and [o["n"] for o in d["options"]] == [1, 2], "two options for the buttons")
# ping: no text from the PC
P._DB["settings"]["push_content"] = "ping"
P._queue_push("finished", dict(it, seq=9))
check(wait_sent(3), "ping sent")
# find the ping by its seq: an earlier push can finish sending a moment later and be the last one in SENT (seen 2026-12-19)
end = time.time() + 5
ping = None
while ping is None and time.time() < end:
    for s in list(SENT):
        try:
            dd = decrypt(s[1])
        except Exception:  # noqa: BLE001
            continue
        if dd.get("seq") == 9:
            ping = (dd, s[2])
    if ping is None:
        time.sleep(0.1)
d, hdr = ping if ping else ({}, {})
check(set(d) == {"kind", "seq", "ping"} and "Kestrel" not in json.dumps(d) and hdr.get("Topic") == "luke" and hdr.get("Urgency") == "normal",
      f"ping carries no text {d}")
P._DB["settings"]["push_content"] = "full"
# prefs: a kind switched off is not pushed
dev["prefs"]["finished"] = False
P._queue_push("finished", dict(it, seq=10))
time.sleep(0.5)
check(not any(decrypt(b).get("seq") == 10 for _, b, _ in SENT), "a kind switched off is not pushed")    # (the board watcher may push too)
n = len(SENT)
dev["prefs"]["finished"] = True
# the same events as FCM: a board event goes through _queue_push
P._DB["told"].clear()
evs = P.board_events(P._board_raw(0), first=False)
for kind, fields in evs:
    itm = P.add_feed(dict(fields, kind="event"))
    if itm and kind:
        P._queue_push(kind, dict(itm, body=fields.get("body")))
check(evs and wait_sent(n + 1) and decrypt(SENT[-1][1])["kind"] == "needs_you", "board event pushed to the web app")
# 410 and 404 clear the subscription
FAKE["status"] = 410
P._queue_push("needs_you", dict(it, seq=11))
end = time.time() + 5
while dev.get("webpush") and time.time() < end:
    time.sleep(0.05)
check(not dev.get("webpush"), "410 clears the subscription")
raw("POST", "/phone/webpush/subscribe", AUTH, {"endpoint": EP, "keys": KEYS}, host=TS)
FAKE["status"] = 404
P._queue_push("needs_you", dict(it, seq=12))
end = time.time() + 5
while dev.get("webpush") and time.time() < end:
    time.sleep(0.05)
check(not dev.get("webpush"), "404 clears the subscription")
FAKE["status"] = 201
raw("POST", "/phone/webpush/subscribe", AUTH, {"endpoint": EP, "keys": KEYS}, host=TS)
check(raw("POST", "/phone/webpush/unsubscribe", AUTH, {}, host=TS)[0] == 200 and not dev.get("webpush"), "unsubscribe")
n = len(SENT)
P._queue_push("needs_you", dict(it, seq=13))
time.sleep(0.4)
check(len(SENT) == n, "nothing sent after unsubscribe")
# a subscription stored before a rule tightened is checked again at send time
dev["webpush"] = {"endpoint": "https://192.168.1.9/x", "p256dh": KEYS["p256dh"], "auth": KEYS["auth"]}
check(W.send_one(DID, dev["webpush"], "needs_you", it, "full") == 0 and len(SENT) == n, "endpoint checked again before sending")
dev.pop("webpush", None)
# FCM is untouched: no key file, nothing in its queue
check(not P._PUSHQ, "FCM queue untouched without its key")
# encrypt/decrypt round trip on a larger line, and the size limit
big = {"kind": "luke", "seq": 1, "title": "Luke", "body": "é" * 190}
ct = W.encrypt(json.dumps(big).encode(), KEYS["p256dh"], KEYS["auth"])
check(decrypt(ct) == big, "round trip with non-ASCII text")
try:
    W.encrypt(b"x" * 5000, KEYS["p256dh"], KEYS["auth"])
    check(False, "oversized payload refused")
except ValueError:
    check(True, "oversized payload refused")

# ------------------------------------------------------------------ 4b. 1.3 (2026-12-21): what the phone clients read
# (the routes' modules are stand-ins: standin.T13 / CALLS13)
st, _, b = raw("GET", "/phone/today?fresh=1", GET_AUTH, host=TS)
check(st == 200 and standin.CALLS13["today"][-1] is True and json.loads(b)["brief"]["plain"], "GET /phone/today?fresh=1 asks for a fresh copy (pull to refresh)")
raw("GET", "/phone/today", GET_AUTH, host=TS)
check(standin.CALLS13["today"][-1] is False, "GET /phone/today without fresh reads the cached copy")
st, _, b = raw("POST", "/phone/task", AUTH, {"op": "explode"}, host=TS)
check(st == 400, "POST /phone/task refuses an unknown op")
import luke_workbench  # noqa: E402
pub = luke_workbench.phone_public({"id": "w1", "name": "Budget", "state": "done", "term": "ab12", "sources": [{"rel": "in/a.csv", "src": "C:/x/a.csv"}]})
check(pub["session_id"] == "host:ab12" and pub["files"] == ["in/a.csv"] and "C:/x" not in json.dumps(pub), "a workbench job names its session for the phone, never a path")
check(luke_workbench.phone_public({"id": "w2", "name": "B", "state": "open"})["session_id"] == "", "no session yet: no session id")
sw = open(os.path.join(str(standin.IFACE), "phone_web", "sw.js"), encoding="utf-8").read()
check("'luke-web-14'" in sw and "'#task=' + encodeURIComponent(d.task_id)" in sw and "url = '#today'" in sw,
      "the service worker: a new cache, a reminder's Done / Snooze link and Today for briefs and results")
# (1.3.1, second round) a notification holds 200 characters: what it may have cut off is not answered from its buttons
import shutil  # noqa: E402
import subprocess  # noqa: E402
if shutil.which("node"):
    js = ("const h={},shown=[];globalThis.self={registration:{scope:'https://x/phone/app/',showNotification:(t,o)=>{shown.push(o.actions.length);return Promise.resolve();}},"
          "location:{origin:'https://x'},addEventListener:(k,f)=>{h[k]=f;},skipWaiting(){},clients:{}};globalThis.caches={};"
          "new Function('self','caches',require('fs').readFileSync(0,'utf8'))(self,caches);"
          "for(const d of JSON.parse(process.argv[1]))h.push({data:{json:()=>d},waitUntil(){}});console.log(JSON.stringify(shown));")
    feed_it = {"session_id": "host:h1", "sig": "s1", "options": [{"n": 1, "label": "Yes"}, {"n": 3, "label": "No"}], "project_id": "p", "name": "Heron Yard"}
    pays = [W.payload("needs_you", dict(feed_it, text="Heron Yard is waiting for your answer: " + c), "full") for c in ("git push", "echo a && " * 40)]
    got = subprocess.run(["node", "-e", js, json.dumps(pays)], input=sw, capture_output=True, text=True, encoding="utf-8")
    check(got.stdout.strip() == "[2,0]", f"a notification answers a short command, not one it shows only the start of ({got.stdout.strip()} {got.stderr[-300:]})")
rp = W.payload("reminder", {"task_id": "t00000001", "text": "Call the garage", "due": 1}, "full")
check([a["action"] for a in rp["actions"]] == ["done", "snooze"] and rp["task_id"] == "t00000001", "a reminder's push carries its id and two actions")

# ------------------------------------------------------------------ 5. the log
time.sleep(0.2)
log = open(P.LOG_FILE, encoding="utf-8").read()
check(EP not in log and "eXaMpLeToKeN" not in log and EP[-6:] in log, "log: endpoint only as host + last 6")
check(KEYS["p256dh"] not in log and KEYS["auth"] not in log and TOK not in log and vap["private"] not in log, "log: no keys, no token")
check("webpush needs_you 'Kestrel Forge': 201" in log and "webpush cleared (410)" in log, "log: one line per push")
check(P.remove_device(DID), "device removed")

print(f"{ok} passed, {len(fails)} failed" + (": " + "; ".join(fails) if fails else ""))
sys.exit(1 if fails else 0)
