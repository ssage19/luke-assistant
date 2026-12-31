"""LUKE on the phone: the /phone/ API of android/API.md on a listener of its own (127.0.0.1:8755).

The listener serves /phone/... and nothing else (404 for any other path). A browser is let in only from Luke's own
origin (the web app at /phone/app/, 2026-12-18; the rule is in luke_phone_web.py); any other request carrying Origin or
Sec-Fetch-Site gets 403. It is meant to be published on the tailnet only:
    tailscale serve --bg --https=443 http://127.0.0.1:8755
It never binds anything but loopback.

What the phone may do (android/API.md is the contract): pair; read the board (a filtered copy of
luke_projects.board()), the feed, sessions, Today, tasks, the record, workbench jobs and schedules; talk to Luke (a
chat turn with the PC's provider: its actions go through luke_phone_chat._act, which carries out a message only when
the phone user's own words named the project and most of the message is his, and otherwise asks "Tell X: …? Reply yes
to do it."; an answer keeps the prompt or question it was about, and is not passed on once that has changed;
luke_phone_chat.read_answer reads his yes or no to it; his profile goes along only to a model on this PC, or to Claude
with sharing on; sleep, voice, clear, brief and set are refused); hear his reply in the PC's voice; send to a session
(route(): the conversation that asked, else what is open in the folder, queued while busy, opened first when nothing
is; hosted sessions only, never command-like text); answer a prompt on a session in Luke's window only when the screen
is read `sure` and its `sig` still matches, never a yes to a command too long to show (phone_session_answer); quick actions in luke_remote (interrupt, end,
allow a folder, new task from a preset, upload into .luke_phone, away mode). The two-step send (prepare -> confirm_id
-> send with the identical text, 120 s) remains for the answer sheet. Never: whole paths, file contents, a
`!`/`/slash` command, a session in a window of its own pressed from the phone.

Devices live in interface/luke_phone.json (sha256 of the token only). Log: logs/phone.log (device id, route, status,
sizes, never tokens, codes, text or recordings). Push: Web Push always (luke_webpush), and Firebase Cloud Messaging
HTTP v1 only when interface/phone/firebase-service-account.json exists (or LUKE_FCM_KEY names one);
settings.push_content "full" puts the line in the push, "ping" sends only {kind, seq, ping} and the app fetches the
feed itself.

The page side (Settings > Phones, the conversation lines) talks to /phonelink/... on 8750 (luke_term.check: Luke's own
page with its per-launch key), handled by page_get / page_post in luke_phone_http.py.

Parts of this module live in their own since 2026-12-17, unchanged: luke_phone_chat.py (a chat turn),
luke_phone_push.py (push and the board watcher), luke_phone_http.py (the routes). Every name in them is still an
attribute of this module, and they read everything of this module through it at call time (their P).
"""
import hashlib
import hmac
import io
import json
import os
import re
import secrets
import sys
import threading
import time
import wave
from collections import deque
from pathlib import Path

import luke_persist

HERE = Path(__file__).resolve().parent
DB_FILE = Path(os.environ.get("LUKE_PHONE_FILE") or (HERE / "luke_phone.json"))
FCM_KEY = Path(os.environ.get("LUKE_FCM_KEY") or (HERE / "phone" / "firebase-service-account.json"))
LOG_FILE = HERE / "logs" / "phone.log"
BIND = "127.0.0.1"                       # never anything else: tailscale serve publishes it on the tailnet
PORT = int(os.environ.get("LUKE_PHONE_PORT") or 8755)
API = 1
SRV = None                               # the luke_server module (set by it)

CODE_TTL = 300
CODE_TRIES = 5
CONFIRM_TTL = 120
TURN_KEEP_S = 600
FEED_KEEP = 500
JSON_MAX = 8192
VOICE_MAX = 1024 * 1024
VOICE_MAX_S = 30.0
TEXT_MAX = 2000
PUSH_BODY = 200
FILES_LINE = "(a reply about files — open Luke on the PC to see it)"
PREFS_DEFAULT = {"needs_you": True, "permission": True, "finished": True, "luke": False, "reminder": True, "brief": True,
                 "handoff": True, "result": True}
FINISH_MIN_S = 180                       # as the page: "X has finished." only for a run of three minutes or more
OLD_AT_START = {"needs_you": 900, "permission": 900, "finished": 300}    # already this old when first seen: never pushed
LIMITS = {"read": 240, "chat": 20, "voice": 10, "speak": 20, "prepare": 20, "send": 10, "small": 10, "act": 30}
OPEN_PER_HOUR = 6                        # sessions one phone may open in an hour
OPEN_WAIT_S = 300                        # how long a message waits for a session the phone opened to reach its input box
NEW_RE = re.compile(r"\b(?:new|fresh|another|second|separate|clean|empty|blank|from scratch)\b", re.I)    # the page's NEW_RE

_LOCK = threading.RLock()
_COND = threading.Condition(_LOCK)
_DB = {"devices": [], "settings": {"push_content": "full"}, "told": {}, "aliases": {}}
_PAIR = {"code": None, "t": 0.0, "bad": 0, "last": None}      # last: {name, t} of the most recent pairing
_FEED = []                               # {seq, t, kind, ..., _src}
_SEQ = {"n": 0, "phone": 0}              # phone: items the page should show (from the phone, or sent from it)
_TURNS = {}
_CONFIRMS = {}
_SHOWN = {}                              # device -> {project_id: ask_id}: the questions it was last shown, "" for a run that finished (note_shown, note_told)
_SHOWN_T = {}                            # device -> when /phone/board last showed it all of them
_INTENTS = {}                            # device -> {project_id, text, fresh, t}: what its last chat turn offered
_FOCUS = {}                              # device -> {project_id, t}: the project its conversation is about
_OPENED = {}                             # folder key -> {hid, t, did}: the session the phone last opened there
_GUESS = {}                              # device -> {project_id, said, t}: a card Luke filled in by guessing the project
_WATCHERS = {}                           # (device, folder key) -> {tok, t}: waiting for a session's answer
_LAST_REPLY = {}                         # device -> {project_id, name, text, t}: the last answer brought to the phone
_GOING = {}                              # (project_id, text) -> t: messages waiting for a session the phone opened
_RATE = {}
_SEEN_LINES = deque(maxlen=400)          # page lines already taken (role, t, hash)
_PAGE_PREFS = {"voice": "", "rate": None, "claudeModel": "", "claudeEffort": "", "length": "brief", "share": False}
_BOARD = {"t": 0.0, "rows": []}
_DIRTY = {"t": 0.0, "pending": False}
_STATE = {"srv": None, "error": "", "watch": False}
_HANDOFF = {"n": 0, "pc": None, "phone": None}   # 1.3: the newest hand-off each way (see "hand-off" below)

# Sections of this module that live in their own since 2026-12-17 (see the top). They read this module as P.
import luke_phone_chat   # noqa: E402  a chat turn from the phone
import luke_phone_push   # noqa: E402  push (FCM HTTP v1) and what happened on the board
import luke_phone_http   # noqa: E402  the phone's /phone/ routes and the page's /phonelink/ routes
import luke_webpush      # noqa: E402  Web Push (VAPID) for the web phone app (2026-12-18)
luke_phone_chat.P = luke_phone_push.P = luke_phone_http.P = luke_webpush.P = sys.modules[__name__]
from luke_phone_chat import (_about, _about_block, _act, _alias_hit, ALIAS_RE, _allow_prompt, _context, DO_RE, _find_rows,  # noqa: E402,F401
                             GENERIC, _guess_words, _history, _learn_alias, LENGTH, _loose, luke_projects_ago,  # noqa: E402,F401
                             _model_ready, _NAME_SKIP, _named, NEW_SESSION_RE, OPEN_VERBS, _persona, PHONE_NOTE, _run_turn,  # noqa: E402,F401
                             split_actions, _squash, start_turn, _stream_local, turn_part)  # noqa: E402,F401
from luke_phone_push import (_access_token, _announce_prompt, _b64, board_events, _FCM, _fcm_key, fcm_message, FCM_SCOPE,  # noqa: E402,F401
                             _post, push_configured, _PUSH_EV, _push_luke, _pusher, _PUSHQ, _queue_push, _RECENT_PUSH,  # noqa: E402,F401
                             _scan_hosted, TOKEN_HOSTS, _watch)  # noqa: E402,F401
from luke_phone_http import (Handler, page_get, page_post, reply_gist, _Server)  # noqa: E402,F401


# ------------------------------------------------------------------------------------------------ store and log
def log(line):
    try:
        LOG_FILE.parent.mkdir(exist_ok=True)
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + line.replace("\n", " ")[:400] + "\n")
    except OSError:
        pass


def _load():
    try:
        d = json.loads(DB_FILE.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return
    except (OSError, ValueError) as e:
        log(f"store: {DB_FILE.name} could not be read ({type(e).__name__}); starting with no phones")
        return
    if not isinstance(d, dict):
        return
    with _LOCK:
        _DB["devices"] = [x for x in d.get("devices") or [] if isinstance(x, dict) and re.fullmatch(r"[0-9a-f]{64}", str(x.get("hash") or ""))]
        st = d.get("settings") if isinstance(d.get("settings"), dict) else {}
        _DB["settings"] = {"push_content": "ping" if st.get("push_content") == "ping" else "full"}
        _DB["told"] = {str(k): float(v) for k, v in (d.get("told") or {}).items() if isinstance(v, (int, float))}
        al = d.get("aliases") if isinstance(d.get("aliases"), dict) else {}
        _DB["aliases"] = {str(k)[:400]: [w for w in v if isinstance(w, str) and re.fullmatch(r"[a-z][a-z0-9'-]{2,30}", w)][:8]
                          for k, v in al.items() if isinstance(v, list)}


def _save():
    with _LOCK:
        cutoff = time.time() - 7 * 86400
        told = sorted(((k, v) for k, v in _DB["told"].items() if v > cutoff), key=lambda kv: -kv[1])[:600]
        _DB["told"] = dict(told)
        body = json.dumps({"devices": _DB["devices"], "settings": _DB["settings"], "told": _DB["told"],
                           "aliases": _DB.get("aliases") or {}}, indent=1)
        _DIRTY["pending"] = False
        _DIRTY["t"] = time.time()
        tmp = DB_FILE.with_suffix(".tmp")
        new = not DB_FILE.exists()
        try:
            tmp.write_text(body, encoding="utf-8")
            if os.name != "nt":                    # chmod 600 before the rename, or each save would undo it
                import luke_platform
                luke_platform.restrict(tmp)
            os.replace(tmp, DB_FILE)
        except OSError as e:
            log(f"store: could not write ({type(e).__name__})")
            return
    if new:
        try:
            import luke_term
            luke_term._restrict(DB_FILE)           # this user only (icacls on Windows, chmod 600 elsewhere)
        except Exception:  # noqa: BLE001
            pass


def _save_soon():
    """last_seen changes on every request; it is written at most once a minute."""
    with _LOCK:
        _DIRTY["pending"] = True
        if time.time() - _DIRTY["t"] > 60:
            _save()


def _hash(token):
    return hashlib.sha256(token.encode("utf-8", "replace")).hexdigest()


def _device_by_token(token):
    if not token or len(token) > 200:
        return None
    h = _hash(token)
    with _LOCK:
        for d in _DB["devices"]:
            if hmac.compare_digest(d["hash"], h):
                return d
    return None


def devices_public():
    with _LOCK:
        return [{"device_id": d["device_id"], "name": d.get("name") or "phone", "created": d.get("created"),
                 "last_seen": d.get("last_seen"), "push": bool(d.get("fcm") or d.get("webpush"))} for d in _DB["devices"]]


def remove_device(device_id, why="removed at the PC"):
    with _LOCK:
        before = len(_DB["devices"])
        _DB["devices"] = [d for d in _DB["devices"] if d["device_id"] != device_id]
        gone = len(_DB["devices"]) != before
        for k in [k for k, c in _CONFIRMS.items() if c["device"] == device_id]:
            del _CONFIRMS[k]
        _SHOWN.pop(device_id, None)
        _SHOWN_T.pop(device_id, None)
        if gone:
            _save()
            if not _DB["devices"]:
                _FEED.clear()                       # nobody left to read the conversation: do not keep it
                _WATCHERS.clear()
                _HANDOFF["pc"] = _HANDOFF["phone"] = None
                _STORE.remove()
    if gone:
        log(f"{device_id} revoked ({why})")
    return gone


def _clean(s, n):
    s = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", " ", str(s or ""))
    return s.strip()[:n]


# ------------------------------------------------------------------------------------------------ pairing
def make_code():
    with _LOCK:
        _PAIR.update(code=f"{secrets.randbelow(1000000):06d}", t=time.time(), bad=0)
        log("pair: code made")
        return {"code": _PAIR["code"], "expires_in": CODE_TTL}


def cancel_code():
    with _LOCK:
        if _PAIR["code"]:
            log("pair: code cancelled")
        _PAIR["code"] = None


def pair_state():
    with _LOCK:
        live = bool(_PAIR["code"]) and time.time() - _PAIR["t"] < CODE_TTL
        if _PAIR["code"] and not live:
            _PAIR["code"] = None
        return {"active": live, "code": _PAIR["code"] if live else "", "expires_in": round(CODE_TTL - (time.time() - _PAIR["t"])) if live else 0,
                "tries_left": CODE_TRIES - _PAIR["bad"] if live else 0, "last": _PAIR["last"],
                "links": pair_links(_PAIR["code"]) if live else None}


# ------------------------------------------------------------------------------------------------ the pairing QR code (2026-12-18)
_SERVE = {"t": 0.0, "addr": ""}
SERVE_TTL = 60
_HOST_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?)+(?::\d{1,5})?$")


def parse_serve_status(text):
    """The https address `tailscale serve` publishes the phone listener on, from `tailscale serve status --json` or its
    plain text, or "". Only an address whose handler proxies to this listener (127.0.0.1:<PORT>) counts."""
    want = (f"127.0.0.1:{PORT}", f"localhost:{PORT}")
    try:
        d = json.loads(text)
    except (ValueError, TypeError):
        d = None
    if isinstance(d, dict):
        for hp, conf in (d.get("Web") or {}).items():
            hs = (conf or {}).get("Handlers") or {}
            if any(any(w in str((v or {}).get("Proxy") or "") for w in want) for v in hs.values()):
                host = str(hp).lower()
                host = host[:-4] if host.endswith(":443") else host
                if _HOST_RE.match(host):
                    return "https://" + host
        return ""
    cur = ""
    for line in str(text or "").splitlines():
        m = re.match(r"^\s*(https://[^\s/]+)", line)
        if m:
            cur = m.group(1).lower()
            continue
        if cur and any(w in line for w in want) and "proxy" in line.lower():
            host = cur[8:]
            host = host[:-4] if host.endswith(":443") else host
            return "https://" + host if _HOST_RE.match(host) else ""
    return ""


def serve_address(cached_only=False):
    """Luke's phone address on the tailnet (for the pairing QR code): LUKE_PHONE_ADDRESS when set, else asked of
    `tailscale serve status` at most once a minute (never while a lock is held); "" when unknown."""
    env = (os.environ.get("LUKE_PHONE_ADDRESS") or "").strip().rstrip("/").lower()
    if env:
        return env if re.match(r"^https://", env) and _HOST_RE.match(env[8:]) else ""
    if cached_only or time.time() - _SERVE["t"] < SERVE_TTL:
        return _SERVE["addr"]
    addr = ""
    try:
        import shutil
        import subprocess
        import luke_platform
        exe = shutil.which("tailscale") or next((c for c in (
            os.path.join(os.environ.get("ProgramFiles") or r"C:\Program Files", "Tailscale", "tailscale.exe"),
            "/Applications/Tailscale.app/Contents/MacOS/Tailscale", "/usr/local/bin/tailscale", "/usr/bin/tailscale")
            if os.path.exists(c)), "")
        if exe:
            for args in (["serve", "status", "--json"], ["serve", "status"]):
                r = subprocess.run([exe] + args, capture_output=True, text=True, timeout=6, creationflags=luke_platform.NO_WINDOW)
                addr = parse_serve_status(r.stdout or "")
                if addr:
                    break
    except Exception as e:  # noqa: BLE001
        log(f"pair: tailscale serve status not read ({type(e).__name__})")
    _SERVE.update(t=time.time(), addr=addr)
    return addr


def pair_links(code, addr=None):
    """What the QR code on the PC holds. With the address: the web app's link (opening it pairs the browser) and the
    Android app's luke-pair:// link. Without it: the code alone (it is typed, the address too)."""
    addr = serve_address(cached_only=True) if addr is None else addr
    code = re.sub(r"\D", "", str(code or ""))[:6]
    if not addr or len(code) != 6:
        return {"address": addr or "", "web": "", "app": "", "qr": code}
    host = addr[8:]
    web, app = f"{addr}/phone/app/#pair={code}", f"luke-pair://{host}?code={code}"
    return {"address": addr, "web": web, "app": app, "qr": web}


def pair(data):
    """-> (status, body)"""
    with _LOCK:
        if not _PAIR["code"] or time.time() - _PAIR["t"] > CODE_TTL:
            _PAIR["code"] = None
            return 410, {"error": "no_code", "message": "No pairing code is open. Press PAIR A PHONE in Luke's Settings on the PC."}
        code = str(data.get("code") or "").strip()
        if not (len(code) == 6 and code.isascii() and code.isdigit() and hmac.compare_digest(code, _PAIR["code"])):   # "٣" is a digit too: compare_digest would raise
            _PAIR["bad"] += 1
            log(f"pair: wrong code ({_PAIR['bad']})")
            if _PAIR["bad"] >= CODE_TRIES:
                _PAIR["code"] = None
                log("pair: locked; the code was destroyed")
                return 429, {"error": "locked", "message": "Too many wrong codes. Make a new code on the PC."}
            return 403, {"error": "bad_code", "tries_left": CODE_TRIES - _PAIR["bad"], "message": "That code is not right."}
        _PAIR["code"] = None
        token = secrets.token_urlsafe(32)
        dev = {"hash": _hash(token), "device_id": "d_" + secrets.token_hex(6), "name": _clean(data.get("device_name"), 60) or "phone",
               "app_version": _clean(data.get("app_version"), 20), "created": round(time.time()), "last_seen": round(time.time()),
               "fcm": "", "prefs": dict(PREFS_DEFAULT)}
        _DB["devices"].append(dev)
        _PAIR["last"] = {"name": dev["name"], "t": round(time.time())}
        _save()
    log(f"{dev['device_id']} paired as \"{dev['name']}\"")
    return 200, {"token": token, "device_id": dev["device_id"], "server_name": "LUKE", "api": API}


# ------------------------------------------------------------------------------------------------ rate limits
def rate_ok(key, bucket, n, per=60.0):
    now = time.time()
    with _LOCK:
        q = [t for t in _RATE.get((key, bucket), []) if now - t < per]
        ok = len(q) < n
        if ok:
            q.append(now)
        _RATE[(key, bucket)] = q
        if len(_RATE) > 2000:
            for k in [k for k, v in _RATE.items() if not v or now - v[-1] > 900]:
                del _RATE[k]
        return ok


# ------------------------------------------------------------------------------------------------ the feed
def add_feed(item, phone=False):
    """One line of the conversation. phone=True: the page should show it too (it came from the phone)."""
    with _COND:
        if not _DB["devices"]:
            return None                           # no phone paired: nothing is kept
        _SEQ["n"] += 1
        it = {k: v for k, v in item.items() if v is not None}
        it["text"] = _clean(it.get("text"), TEXT_MAX)
        it.update(seq=_SEQ["n"], t=round(time.time(), 1))
        if phone:
            it["_phone"] = True
            _SEQ["phone"] = _SEQ["n"]
        _FEED.append(it)
        del _FEED[:-FEED_KEEP]
        _COND.notify_all()
    _STORE.changed()
    return it


# What survives a restart of Luke (2026-12-17): the feed (so the phone's conversation and its seq carry on) and the
# watches for a session's answer to a phone message. Kept in luke_phone_state.json beside luke_phone.json, this Windows
# user only; dropped with the feed when the last phone is removed.
def _snapshot():
    with _LOCK:
        watch = [{k: w[k] for k in ("did", "p", "chan", "sent", "t0")} for w in _WATCHERS.values() if w.get("did")]
        return {"v": 1, "seq": dict(_SEQ), "feed": list(_FEED), "watch": watch,
                "handoff": {"n": _HANDOFF["n"], "pc": _HANDOFF["pc"], "phone": _HANDOFF["phone"]}}


_STORE = luke_persist.Store("phone feed", _snapshot)


def _restore():
    """At start, with a phone paired: take back the feed and restart the answer watches still within their time."""
    data = _STORE.enable(DB_FILE.with_name("luke_phone_state.json"))
    if not isinstance(data, dict):
        return 0, 0
    feed = [i for i in data.get("feed") or [] if isinstance(i, dict) and isinstance(i.get("seq"), int)][-FEED_KEEP:]
    seq = data.get("seq") if isinstance(data.get("seq"), dict) else {}
    with _COND:
        _FEED[:0] = [i for i in feed if not _FEED or i["seq"] < _FEED[0]["seq"]]
        for k in ("n", "phone"):
            if isinstance(seq.get(k), int):
                _SEQ[k] = max(_SEQ[k], seq[k])
    _handoff_restore(data.get("handoff"))
    devs ={d["device_id"] for d in _DB["devices"]}
    n = 0
    for w in data.get("watch") or []:
        if not isinstance(w, dict) or w.get("did") not in devs or not isinstance(w.get("p"), dict) or not w["p"].get("id"):
            continue
        if not luke_persist.fresh(w.get("t0"), REPLY_WATCH_S):
            continue
        _watch_reply(w["did"], w["p"], w.get("chan") if isinstance(w.get("chan"), dict) else {}, str(w.get("sent") or ""),
                     t0=float(w["t0"]), grace=90.0)
        n += 1
    return len(feed), n


def _public(it):
    return {k: v for k, v in it.items() if not k.startswith("_")}


# ------------------------------------------------------------------------------------------------ hand-off (1.3)
# "Continue on the PC" from the phone: the session (a hosted one, "host:<id>") or the project, and an unsent draft, wait
# here until Luke's window is in front; the page then opens that session, puts the draft into the message box (never
# sends it) and takes it. "Take this with me" from the PC: one feed line and a push to the phone. Kept in
# luke_phone_state.json ("handoff") with the feed; one each way; gone after HANDOFF_S, or with the last phone.
HANDOFF_S = 1800
HANDOFF_KEYS = ("seq", "to", "t", "session_id", "project_id", "name", "folder", "draft", "device")


def _handoff_target(sid, pid):
    """(session_id, row, channel) for a live hosted session id or a board row id; (None, None, None) when neither is."""
    sid, pid = str(sid or "")[:80], str(pid or "")[:40]
    c = None
    if sid.startswith("host:"):
        c = next((x for x in _channels() if x.get("id") == sid and x.get("hosted")), None)
    row = None
    if pid:
        row = next((r for r in _board_raw() if r.get("id") == pid), None)
    if c is not None and row is None:
        row = _row_for_folder(c.get("cwd"))
    if c is None and row is None:
        return None, None, None
    if c is None and row is not None:               # the project's own hosted session, when one is open
        c = next((x for x in _channels() if x.get("hosted") and _same(x.get("cwd"), row.get("folder"))), None)
    return (c["id"] if c else ""), row, c


def _handoff_live(rec, now=None):
    return bool(rec) and not rec.get("taken") and luke_persist.fresh(rec.get("t"), HANDOFF_S, now)


def _handoff_public(rec):
    return {k: rec.get(k) for k in HANDOFF_KEYS} if rec else None


def _handoff_restore(data):
    if not isinstance(data, dict):
        return
    with _LOCK:
        if isinstance(data.get("n"), int):
            _HANDOFF["n"] = max(_HANDOFF["n"], data["n"])
        for k in ("pc", "phone"):
            r = data.get(k)
            if isinstance(r, dict) and isinstance(r.get("seq"), int) and _handoff_live(r):
                _HANDOFF[k] = {**{x: r.get(x) for x in HANDOFF_KEYS}, "taken": False}


def _handoff_make(to, sid, row, c, draft, device):
    name = (row or {}).get("name") or (c or {}).get("name") or Path((c or {}).get("cwd") or "").name
    folder = (row or {}).get("folder") or (c or {}).get("cwd") or ""
    with _LOCK:
        _HANDOFF["n"] += 1
        rec = {"seq": _HANDOFF["n"], "to": to, "t": round(time.time(), 1), "session_id": sid, "project_id": (row or {}).get("id") or "",
               "name": _clean(name, 120), "folder": str(folder)[:600], "draft": draft, "device": device, "taken": False}
        _HANDOFF[to] = rec
    _STORE.changed()
    _STORE.flush()
    return rec


def handoff_from_phone(dev, d):
    """POST /phone/handoff {to:"pc", session_id?, project_id?, draft?} -> (code, body)."""
    if str(d.get("to") or "pc") != "pc":
        return 400, {"error": "bad_request", "message": "A phone hands off to the PC only."}
    import luke_screen
    draft = luke_screen.clean_typed(d.get("draft")).strip()[:TEXT_MAX]
    sid, row, c = _handoff_target(d.get("session_id"), d.get("project_id"))
    if sid is None:
        return 404, {"error": "not_found", "message": "That session or project is not here any more."}
    rec = _handoff_make("pc", sid, row, c, draft, dev["device_id"])
    log(f"{dev['device_id']} handoff to the PC: {rec['name']}" + (f" ({len(draft)} characters of draft)" if draft else ""))
    _ledger_handoff(f"Continued {rec['name']} on the PC from your phone.", "phone", rec)
    return 200, {"ok": True, "seq": rec["seq"]}


def handoff_pending():
    """The hand-off waiting for the PC, or None (expired or taken ones are not)."""
    with _LOCK:
        rec = _HANDOFF["pc"]
        return _handoff_public(rec) if _handoff_live(rec) else None


def handoff_take(seq):
    with _LOCK:
        rec = _HANDOFF["pc"]
        if not _handoff_live(rec) or rec.get("seq") != seq:
            return False
        rec["taken"] = True
    _STORE.changed()
    _STORE.flush()
    log(f"handoff {seq} taken by the PC")
    return True


def handoff_to_phone(d):
    """POST /phonelink/handoff {to:"phone", session_id?, project_id?} -> (code, body): one feed line and a push."""
    if str(d.get("to") or "phone") != "phone":
        return 400, {"ok": False, "error": "bad_request", "text": "The PC hands off to the phone only."}
    with _LOCK:
        paired = bool(_DB["devices"])
    if not paired:
        return 409, {"ok": False, "error": "no_phone", "text": "No phone is paired."}
    sid, row, c = _handoff_target(d.get("session_id"), d.get("project_id"))
    if sid is None:
        return 404, {"ok": False, "error": "not_found", "text": "That session is not open any more."}
    rec = _handoff_make("phone", sid, row, c, "", "pc")
    text = f"Continue {rec['name']} on your phone."
    it = add_feed({"kind": "event", "event": "handoff", "to": "phone", "session_id": sid, "project_id": rec["project_id"],
                   "name": rec["name"], "text": text})
    if it:
        _queue_push("handoff", it)
    log(f"handoff to the phone: {rec['name']}")
    _ledger_handoff(f"Sent {rec['name']} to your phone.", "pc", rec)
    return 200, {"ok": True, "seq": rec["seq"], "text": "Sent to your phone."}


def _ledger_handoff(line, who, rec):
    try:
        import luke_timeline
        luke_timeline.record("handoff", line, who=who, folder=rec.get("folder") or "", name=rec.get("name") or "", ref=str(rec["seq"]))
    except Exception as e:  # noqa: BLE001
        log(f"handoff: not recorded ({type(e).__name__})")


def feed_since(since, wait=0):
    end = time.time() + wait
    with _COND:
        while wait and _SEQ["n"] <= since and time.time() < end:
            _COND.wait(max(0.05, end - time.time()))
        items = [_public(i) for i in _FEED if i["seq"] > since] if since else [_public(i) for i in _FEED[-50:]]
        return {"seq": _SEQ["n"], "items": items[-200:]}


def page_lines(items):
    """Lines the PC page has shown (its own conversation). Replies built from files are replaced by one line."""
    took = 0
    for m in (items or [])[:20]:
        if not isinstance(m, dict) or m.get("role") not in ("user", "assistant") or not isinstance(m.get("text"), str):
            continue
        text = m["text"].strip()
        if not text:
            continue
        key = (m["role"], str(m.get("t") or ""), hashlib.sha1(text.encode("utf-8", "replace")).hexdigest()[:12])
        with _LOCK:
            if key in _SEEN_LINES:
                continue
            _SEEN_LINES.append(key)
        if m["role"] == "user":
            it = add_feed({"kind": "you", "text": text, "via": "pc"})
        else:
            it = add_feed({"kind": "luke", "text": FILES_LINE if m.get("fx") else text, **({"_files": True} if m.get("fx") else {})})
            if it and not m.get("fx") and not _window_in_use():
                _push_luke(it)
        took += 1 if it else 0
    return took


def page_feed(since):
    """What the page should add to its conversation: phone turns and sends."""
    with _LOCK:
        return {"seq": _SEQ["phone"], "items": [_public(i) for i in _FEED if i.get("_phone") and i["seq"] > since][-30:]}


def page_prefs(d):
    with _LOCK:
        for k in ("voice", "claudeModel", "claudeEffort", "length"):
            if isinstance(d.get(k), str):
                _PAGE_PREFS[k] = d[k][:60]
        if isinstance(d.get("rate"), (int, float)) and 0.3 < float(d["rate"]) < 3:
            _PAGE_PREFS["rate"] = float(d["rate"])
        if isinstance(d.get("share"), bool):
            _PAGE_PREFS["share"] = d["share"]


def _window_in_use():
    try:
        return time.time() - SRV._PAGE["awake"] < 12
    except Exception:  # noqa: BLE001
        return False


# ------------------------------------------------------------------------------------------------ the board, as the phone sees it
BOARD_LAB = {"needs_you": "NEEDS YOU", "running": "RUNNING", "done": "DONE", "stalled": "STALLED", "idle": "QUIET"}


def _board_raw(max_age=2.0):
    with _LOCK:
        if time.time() - _BOARD["t"] < max_age:
            return _BOARD["rows"]
    import luke_projects
    try:
        rows = luke_projects.board(24, SRV.board_may_use_claude()).get("projects") or []
    except Exception as e:  # noqa: BLE001
        log(f"board: {type(e).__name__}")
        rows = []
    with _LOCK:
        _BOARD.update(t=time.time(), rows=rows)
    return rows


def _channels():
    try:
        return SRV.channels_live()
    except Exception:  # noqa: BLE001
        return []


def target_of(row, live=None):
    """The page's rule: only a channel whose folder is the project's folder, exactly one, never by a shared name.
    -> (channel, None) or (None, (error, message))."""
    if row.get("wait") == "permission":
        return None, ("permission_wait", "Waiting for permission: allow it at the PC.")
    if row.get("wait") == "window":
        return None, ("not_linked", "It is asking in its own window: answer it there.")
    folder = row.get("folder") or ""
    live = _channels() if live is None else live
    mine = [c for c in live if folder and SRV._same_folder(c.get("cwd"), folder)]
    if not mine:
        return None, ("not_linked", "Not linked to Luke: answer it at the PC.")
    sid = str(row.get("sid") or "").lower()
    if len(mine) > 1:                         # several open: the one holding the row's own conversation, if exactly one does
        same = [c for c in mine if sid and str(c.get("session") or "").lower()
                and (sid.startswith(str(c["session"]).lower()) or str(c["session"]).lower().startswith(sid))]
        if len(same) != 1:
            return None, ("several_sessions", "More than one session is linked in that folder: answer it at the PC.")
        mine = same
    c = mine[0]
    conv = str(c.get("session") or "").lower()
    if sid and conv and not (conv.startswith(sid) or sid.startswith(conv)):
        return None, ("not_linked", "A different conversation is linked in that folder: answer it at the PC.")
    if c.get("hosted"):
        st = c.get("state")
        if st == "prompt":
            return None, ("permission_wait", "It is showing a prompt: answer it at the PC.")
        if st != "input":
            return None, ("not_ready", "It is busy right now. Try again when it is waiting for you.")
    return c, None


def _hosted_ok():
    try:
        return bool(SRV.CONFIG.get("sessionsHosted"))
    except Exception:  # noqa: BLE001
        return False


def may_open(row, why):
    """A project with no session Luke can type into may be opened from the phone, after a review, as a row click on
    the PC opens it: in Luke's session host only; never for a permission wait or a question asked in its own window."""
    return bool(why and why[0] == "not_linked" and row.get("wait") not in ("permission", "window") and row.get("folder")
                and _hosted_ok())


def open_plan(row, fresh, has_text):
    """What opening the project would do, worked out exactly as the PC would (luke_server.session_start, dry: nothing
    is opened). -> ({mode, session, opens, note}, None) or (None, (error, message))."""
    name = row.get("name") or ""
    try:
        ok, det = SRV.session_start(row.get("folder") or "", session=str(row.get("sid") or ""), fresh=bool(fresh), dry=True)
    except Exception as e:  # noqa: BLE001
        log(f"open plan: {type(e).__name__}")
        return None, ("cannot_open", "I could not work out what to open there.")
    if not ok:
        return None, ("cannot_open", f"I can't open {name}: {det}.")
    if det.get("already"):
        return None, ("not_ready", f"{name} is already being opened. Try again in a moment.")
    mode, sid = det.get("mode") or "", str(det.get("session") or "")
    then = " and pass this in when it is ready" if has_text else ""
    if mode == "resume":
        return {"mode": mode, "session": sid, "opens": "resume",
                "note": f"{name} is not open on the PC. Luke will reopen its last conversation ({sid[:8]}){then}."}, None
    if mode == "fork":
        return {"mode": mode, "session": sid, "opens": "copy",
                "note": f"{name}'s conversation ({sid[:8]}) is open in a window on the PC that Luke cannot type into. Luke will "
                        f"open a linked copy of it beside that window{then}; the original is left as it is."}, None
    if mode == "new":
        return {"mode": mode, "session": "", "opens": "new", "note": f"Luke will start a new conversation in {name}{then}."}, None
    return None, ("not_linked", f"{name} is open in a window of its own on the PC: answer it there.")


# ------------------------------------------------------------------------------------------------ where a message goes
# One rule for the review card (prepare/send) and for messages a chat turn sends straight (2026-12-15, "seamless").
# A message that answers a project's open question goes only to the conversation that asked (target_of, as before).
# Any other message goes to what is open in the project's folder: the session the phone opened there, else the one
# open session; a session in Luke's window that is busy takes it as soon as it is back at its input box; with nothing
# open, the project is opened first (open_plan: its last conversation, or a new one when asked).
SEND_WAIT_S = 25                         # the app gives up on an answer after 35 s
FOCUS_S = 900                            # a phone conversation stays "about" a project this long
REPLY_WATCH_S = 1800                     # how long a session's answer to a phone message is waited for


def _fkey(folder):
    return os.path.normcase(os.path.normpath(str(folder or "")))


def _same(a, b):
    try:
        return bool(SRV._same_folder(a, b))
    except Exception:  # noqa: BLE001
        return False


def answering(p):
    """A project asking the user something: a message to it is an answer, for the conversation that asked."""
    return bool(p.get("questions")) and p.get("state") == "needs_you"


def _pick_open(p, live):
    """The one open session a message for p goes to (None only when nothing is open there). Several open: the one the
    phone last opened or sent to, else one of Luke's own (he can type into those), the most recently started."""
    mine = [c for c in live if _same(c.get("cwd"), p.get("folder"))]
    if not mine:
        return None, 0
    with _LOCK:
        opened = _OPENED.get(_fkey(p.get("folder")))
    pick = [c for c in mine if opened and (c.get("term") == opened["hid"] or c.get("id") == opened.get("chan"))]
    if not pick:
        hosted = [c for c in mine if c.get("hosted")]
        pick = sorted(hosted or mine, key=lambda c: c.get("connected_s") if isinstance(c.get("connected_s"), (int, float)) else 1e9)
    return pick[0], len(mine)


def route(p, fresh=False, answer=None, live=None):
    """-> {"how": "send", "chan"} | {"how": "wait", "hid", "chan"} | {"how": "open", "plan", "fresh"} | {"how": "refuse", "why"}"""
    name = p.get("name") or ""
    live = _channels() if live is None else live
    if p.get("wait") == "permission":
        return {"how": "refuse", "why": ("permission_wait", f"{name} is waiting for permission: allow it at the PC.")}
    if fresh:
        if not _hosted_ok() or not p.get("folder"):
            return {"how": "refuse", "why": ("cannot_open", "A new conversation can't be started from the phone right now.")}
        plan, w = open_plan(p, True, True)
        return {"how": "open", "plan": plan, "fresh": True} if plan else {"how": "refuse", "why": w}
    if answering(p) if answer is None else answer:
        c, why = target_of(p, live)
        if c is not None:
            return {"how": "send", "chan": c}
        if not may_open(p, why):
            return {"how": "refuse", "why": why}
        plan, w = open_plan(p, False, True)
        return {"how": "open", "plan": plan, "fresh": False} if plan else {"how": "refuse", "why": w}
    if p.get("wait") == "window":
        return {"how": "refuse", "why": ("not_linked", f"{name} is asking in its own window on the PC: answer it there.")}
    c, n = _pick_open(p, live)
    if n and c is None:
        return {"how": "refuse", "why": ("several_sessions", f"More than one session is open in {name}: send it from the PC.")}
    if c is not None:
        if c.get("hosted"):
            st = c.get("state")
            if st == "prompt":
                return {"how": "refuse", "why": ("permission_wait", f"{name} is showing a prompt at the PC: answer it there first.")}
            if st != "input":
                return {"how": "wait", "hid": c["term"], "chan": c}
        return {"how": "send", "chan": c}
    if not _hosted_ok() or not p.get("folder"):
        return {"how": "refuse", "why": ("not_linked", f"{name} is not open, and I can't open it from the phone right now.")}
    plan, w = open_plan(p, False, True)
    return {"how": "open", "plan": plan, "fresh": False} if plan else {"how": "refuse", "why": w}


def _reach(p, live):
    """route() without planning an open (cheap, for the board and the model's context) -> (word, note).
    word: send | wait | open | '' (cannot)."""
    if p.get("wait") == "permission":
        return "", "Waiting for permission: allow it at the PC."
    if answering(p):
        c, why = target_of(p, live)
        if c is not None:
            return "send", ""
        return ("open", "Not open on the PC: sending opens it in Luke first.") if may_open(p, why) else ("", why[1])
    if p.get("wait") == "window":
        return "", "It is asking in its own window: answer it there."
    c, n = _pick_open(p, live)
    if n and c is None:
        return "", "More than one session is open in that folder: send it from the PC."
    if c is not None:
        if c.get("hosted") and c.get("state") == "prompt":
            return "", "It is showing a prompt: answer it at the PC."
        if c.get("hosted") and c.get("state") != "input":
            return "wait", "Busy: a message goes in as soon as it finishes."
        return "send", ""
    if _hosted_ok() and p.get("folder"):
        return "open", "Not open on the PC: sending opens it in Luke first."
    return "", "Not open, and it can't be opened from the phone right now."


STALE = {"error": "stale", "message": "That question has changed. Look at it again before you answer."}


def stale_reply(did, p, ask_id=None):
    """Is this reply for a question that is not the one the project asks now? ask_id: what the reply says it answers; "" says
    it answers none (it is about a run that finished) and always goes. An older app says nothing (None): then it is refused
    only while another question stands than the one that device was last shown."""
    now = p.get("ask_id") or ""
    if ask_id is not None:
        return bool(ask_id) and ask_id != now
    with _LOCK:
        shown = _SHOWN.get(did, {}).get(p.get("id")) or ""
    return bool(shown and now) and shown != now


def note_shown(did, rows):
    """The board as this device has just read it."""
    with _LOCK:
        _SHOWN[did], _SHOWN_T[did] = {r["id"]: r["ask_id"] for r in rows if r.get("ask_id")}, time.time()


def note_told(did, items):
    """What a notification, the feed or the inbox has told this device since: the question it names, or that a session
    finished or answered (no question). A line older than its last look at the board says nothing new."""
    with _LOCK:
        for it in items or []:
            if it.get("project_id") and (it.get("event") in ("needs_you", "finished", "reply") or it.get("kind") == "question") \
                    and float(it.get("t") or time.time()) + 0.1 >= _SHOWN_T.get(did, 0):
                _SHOWN.setdefault(did, {})[it["project_id"]] = str(it.get("ask_id") or "")


def board_rows():
    live = _channels()
    out = []
    for p in _board_raw():
        word, note = _reach(p, live)
        fin = p.get("finished")
        out.append({"id": p.get("id") or "", "name": p.get("name") or "", "folder": Path(p.get("folder") or p.get("name") or "").name,
                    "state": p.get("state") or "idle", "wait": p.get("wait") or "", "wait_sure": bool(p.get("wait_sure")),
                    "wants": p.get("wants") or "", "age_s": p.get("age_s") or 0, "wait_s": p.get("wait_s") or 0,
                    "purpose": p.get("purpose") or "", "standing": p.get("standing") or "",
                    "questions": list(p.get("questions") or []), "ask_id": p.get("ask_id") or "", "linked": bool(p.get("linked")),
                    "can_send": bool(word), "opens": "open" if word == "open" else "", "send_note": note,
                    "finished": {"ran_s": fin.get("ran_s") or 0, "age_s": fin.get("age_s") or 0} if isinstance(fin, dict) else None})
    return out


def _row(project_id, fresh=True):
    for p in _board_raw(0.0 if fresh else 2.0):
        if p.get("id") == project_id:
            return p
    return None


# ------------------------------------------------------------------------------------------------ two-step send (the review card)
def _intent_fresh(did, project_id, text):
    """True when this phone's last chat turn asked for a NEW conversation for exactly this project and text."""
    with _LOCK:
        it = _INTENTS.get(did)
        return bool(it and it["project_id"] == project_id and it["text"] == text and time.time() - it["t"] < 600 and it["fresh"])


def _card_folder(p, word):
    """The installed app shows target.folder under the name: the one place on its review card that can say what SEND
    will do (newer apps read `opens` and `note`)."""
    f = Path(p.get("folder") or "").name
    say = {"resume": "NOT OPEN: SEND REOPENS IT FIRST", "new": "SEND STARTS A NEW CONVERSATION",
           "copy": "OPEN IN ANOTHER WINDOW: SEND OPENS A LINKED COPY", "wait": "BUSY: IT GOES IN WHEN IT FINISHES"}.get(word, "")
    return f"{f} · {say}" if say else f


def prepare(dev, d):
    text = str(d.get("text") or "").strip()[:TEXT_MAX]
    want = str(d.get("open") or "")                       # a newer app may ask: "open" | "new"; the installed one never does
    if not text and not want:
        return 400, {"error": "empty", "message": "There is nothing to send."}
    p = _row(str(d.get("project_id") or ""))
    if not p:
        return 404, {"error": "unknown_project", "message": "That project is not on the board."}
    ask = str(d.get("ask_id") or "")
    if ask and ask != (p.get("ask_id") or ""):
        return 409, dict(STALE)
    fresh = want == "new" or (bool(text) and _intent_fresh(dev["device_id"], p["id"], text))
    dec = route(p, fresh)
    if dec["how"] == "refuse":
        why = dec["why"]
        return 409, {"error": why[0], "message": why[1] if why[0] != "permission_wait" else "Allow it at the PC."}
    if dec["how"] != "open" and not text:
        return 400, {"error": "empty", "message": f"{p.get('name')} is already open. There is nothing to send."}
    with _LOCK:
        if (p["id"], text) in _GOING:
            return 409, {"error": "used", "message": f"That message is already waiting for {p.get('name')}."}
    entry = {"device": dev["device_id"], "project_id": p["id"], "chan": None, "text": text, "t": time.time(), "used": False,
             "name": p.get("name") or "", "fresh": fresh, "ask_id": ask}
    target = {"project_id": p["id"], "name": p.get("name") or "", "folder": Path(p.get("folder") or "").name}
    if dec["how"] == "open":
        plan = dec["plan"]
        entry["open"] = {"mode": plan["mode"], "session": plan["session"]}
        target.update(folder=_card_folder(p, plan["opens"]), opens=plan["opens"], note=plan["note"])
    elif dec["how"] == "wait":
        entry["hid"] = dec["hid"]
        target.update(folder=_card_folder(p, "wait"), note=f"{p.get('name')} is busy. Your message goes in as soon as it finishes.")
    else:
        entry["chan"] = dec["chan"]["id"]
    qs = p.get("questions") or []
    target["question"] = qs[0] if qs and not fresh else ""
    cid = "c_" + secrets.token_hex(12)
    with _LOCK:
        now = time.time()
        for k in [k for k, v in _CONFIRMS.items() if now - v["t"] > CONFIRM_TTL * 3]:
            del _CONFIRMS[k]
        _CONFIRMS[cid] = entry
    return 200, {"confirm_id": cid, "expires_in": CONFIRM_TTL, "target": target, "text": text}


def send(dev, d):
    with _LOCK:
        c = _CONFIRMS.get(str(d.get("confirm_id") or ""))
        if not c or c["device"] != dev["device_id"]:
            return 410, {"error": "expired", "message": "That confirmation has expired. Review it again."}
        if c["used"]:
            return 409, {"error": "used", "message": "That confirmation was already used."}
        c["used"] = True                          # consumed by the first attempt, whatever the result
    if time.time() - c["t"] > CONFIRM_TTL:
        return 410, {"error": "expired", "message": "That confirmation has expired. Review it again."}
    if not isinstance(d.get("text"), str) or d["text"] != c["text"]:
        log(f"{dev['device_id']} send: {c['name']} refused (text differs from the review)")
        return 409, {"error": "mismatch", "message": "The text changed after review. Review it again."}
    p = _row(c["project_id"])
    if not p:
        return 409, {"error": "not_linked", "message": "That project is no longer on the board."}
    if c.get("ask_id") and c["ask_id"] != (p.get("ask_id") or ""):       # it changed between the review and SEND
        return 409, dict(STALE)
    did = dev["device_id"]
    if c.get("open"):
        return _send_opening(dev, c, p)
    dec = route(p, c.get("fresh"))
    if dec["how"] == "refuse":
        return 409, {"error": dec["why"][0], "message": dec["why"][1]}
    hid = c.get("hid")
    if dec["how"] == "wait" and hid and dec["hid"] == hid:
        return _deliver_sync(did, p, hid, c["text"])
    if dec["how"] == "send" and (dec["chan"]["id"] == c.get("chan") or (hid and dec["chan"].get("term") == hid)):
        ch = dec["chan"]
        ok, detail = SRV.session_send(ch["id"], c["text"])
        log(f"{did} send: {c['name']} {len(c['text'])} characters {'ok' if ok else 'failed'}")
        if not ok:
            if "confirm" in str(detail):
                return 502, {"error": "no_ack", "message": "The session did not confirm it received the message."}
            return 409, {"error": "not_linked", "message": str(detail)[:200]}
        with _LOCK:
            _BOARD["t"] = 0.0
        add_feed({"kind": "event", "event": "sent", "project_id": p["id"], "name": p.get("name") or "",
                  "text": f"Sent from your phone to {p.get('name')}: “{c['text']}”"}, phone=True)
        _after_send(did, p, ch, c["text"])
        return 200, {"ok": True, "name": p.get("name") or ""}
    return 409, {"error": "not_linked", "message": "The session in that folder changed. Review it again."}


# ------------------------------------------------------------------------------------------------ opening, delivering, answers
def _do_open(did, p, fresh, expect=None, announce=True):
    """Open the project's session now, as a row click on the PC opens it. -> ({term, how, name, mode}, None) | (None, why)."""
    name = p.get("name") or ""
    plan, why = open_plan(p, fresh, False)
    if why:
        return None, why
    if expect and (plan["mode"], plan["session"]) != tuple(expect):
        return None, ("stale", f"Something changed in {name} on the PC since you reviewed it. Review it again.")
    if not rate_ok(did, "open", OPEN_PER_HOUR, 3600.0):
        return None, ("slow_down", f"That is {OPEN_PER_HOUR} sessions opened from the phone this hour. Open it at the PC.")
    ok, det = SRV.session_start(p["folder"], session=plan["session"], fresh=bool(fresh), fork_ok=plan["mode"] == "fork")
    if not ok:
        return None, ("cannot_open", f"I couldn't open {name}: {det}.")
    if det.get("needs_ok"):
        return None, ("cannot_open", f"I couldn't open {name}: it needs an answer at the PC.")
    if not det.get("hosted"):
        log(f"{did} open: {name} opened in a window, not in Luke ({det.get('mode')})")
        add_feed({"kind": "event", "event": "opened", "project_id": p["id"], "name": name,
                  "text": f"{name} opened in a window on the PC (Luke's session host would not start), so nothing was passed in."}, phone=True)
        return None, ("cannot_open", f"{name} opened in a window on the PC instead of in Luke, so nothing was passed in.")
    sid = str(det.get("session") or plan["session"] or "")
    how = {"resume": f"reopening its conversation {sid[:8]}", "fork": f"a linked copy of conversation {sid[:8]}"}.get(det.get("mode"), "a new conversation")
    log(f"{did} open: {name} ({det.get('mode')}{', already opening' if det.get('already') else ''})")
    with _LOCK:
        _OPENED[_fkey(p["folder"])] = {"hid": det["term"], "t": time.time(), "did": did}
        _FOCUS[did] = {"project_id": p["id"], "t": time.time()}
        _BOARD["t"] = 0.0
    if announce:
        add_feed({"kind": "event", "event": "opened", "project_id": p["id"], "name": name,
                  "text": f"Opened {name} from your phone ({how})."}, phone=True)
    return {"term": det["term"], "how": how, "name": name, "mode": det.get("mode")}, None


def _carry(fn):
    """The record (1.3): a delivery made later is still the doing of whoever asked for it."""
    try:
        import luke_timeline
        return luke_timeline.carry(fn)
    except Exception:  # noqa: BLE001
        return fn


def _moved_on(p):
    """p as it was when an answer to its question was queued. True when that question no longer stands: it asks another
    one, or it was answered (the user has written there since)."""
    if not answering(p) or not p.get("ask_id"):
        return False
    now = _row(p.get("id")) or _row_for_folder(p.get("folder"))
    if not now or (now.get("ask_id") or "") == p["ask_id"]:
        return False
    return bool(now.get("ask_id")) or (now.get("turn") or "") != (p.get("turn") or "")


def _deliver_loop(did, p, hid, text, done):
    """Type `text` into the hosted session `hid` once it is at its input box (up to OPEN_WAIT_S). An answer whose question
    has changed by then is not typed: it would answer the new one."""
    import luke_term
    name, key = p.get("name") or "", (p["id"], text)
    end, told, result = time.time() + OPEN_WAIT_S, False, "timeout"
    try:
        while time.time() < end:
            r = luke_term.row(hid)
            if not r or not r.get("alive"):
                result = "closed"
                break
            st = r.get("state")
            if st == "input":
                if _moved_on(p):
                    result = "moved_on"
                    break
                ok, det = SRV.session_send("host:" + hid, text)
                result = "sent" if ok else "failed: " + str(det)[:120]
                break
            if st == "prompt" and not told:
                told = True
                add_feed({"kind": "event", "event": "waiting", "project_id": p["id"], "name": name,
                          "text": f"{name} is showing one of Claude Code's own prompts on the PC. Your message goes in once it is answered there."},
                         phone=True)
            time.sleep(0.4)
    except Exception as e:  # noqa: BLE001
        result = f"failed: {type(e).__name__}"
    finally:
        with _LOCK:
            _GOING.pop(key, None)
            _BOARD["t"] = 0.0
        log(f"{did} send after wait: {name} {len(text)} characters {result.split(':')[0]}")
        if result == "sent":
            add_feed({"kind": "event", "event": "sent", "project_id": p["id"], "name": name,
                      "text": f"Sent from your phone to {name}: “{text}”"}, phone=True)
            try:
                _after_send(did, p, {"term": hid}, text)
            except Exception as e:  # noqa: BLE001
                log(f"after send: {type(e).__name__}")
        else:
            why = {"closed": "it closed before it was ready", "timeout": "it was not ready within five minutes",
                   "moved_on": "its question has changed since"}.get(result, "it did not take it")
            add_feed({"kind": "event", "event": "not_sent", "project_id": p["id"], "name": name,
                      "text": f"Not sent to {name}: {why}. The message was “{text}”"}, phone=True)
        done["result"] = result
        done["ev"].set()


def _deliver_later(did, p, hid, text):
    """Start delivering in the background. -> the done holder (or None when the same text is already waiting)."""
    key = (p["id"], text)
    with _LOCK:
        if key in _GOING:
            return None
        _GOING[key] = time.time()
    done = {"ev": threading.Event(), "result": None}
    threading.Thread(target=_carry(_deliver_loop), args=(did, p, hid, text, done), daemon=True, name="phone-deliver").start()
    return done


def _deliver_sync(did, p, hid, text):
    """For the review card: deliver, waiting up to SEND_WAIT_S for the answer the app shows."""
    name = p.get("name") or ""
    done = _deliver_later(did, p, hid, text)
    if done is None:
        return 409, {"error": "used", "message": f"That message is already waiting for {name}."}
    done["ev"].wait(SEND_WAIT_S)
    r = done["result"]
    if r == "sent":
        return 200, {"ok": True, "name": name}
    if r is None:                        # not ready yet: the thread carries on, and the conversation says how it ended
        return 502, {"error": "no_ack", "message": f"{name} isn't ready for it yet. Your message goes in as soon as it is, "
                                                   f"and the conversation will say so. Don't send it again."}
    return 409, {"error": "not_linked", "message": f"The message was not sent to {name}: "
                 + {"closed": "it closed before it was ready.", "moved_on": "its question has changed since."}.get(r, "it did not take it.")}


def _send_opening(dev, c, p):
    did = dev["device_id"]
    with _LOCK:
        if (p["id"], c["text"]) in _GOING:
            return 409, {"error": "used", "message": f"That message is already waiting for {p.get('name')} to open."}
    info, why = _do_open(did, p, c.get("fresh"), (c["open"]["mode"], c["open"]["session"]))
    if why:
        return (429 if why[0] == "slow_down" else 409), {"error": why[0], "message": why[1]}
    if not c["text"]:
        return 200, {"ok": True, "name": info["name"], "opened": info["mode"]}
    code, body = _deliver_sync(did, p, info["term"], c["text"])
    if code == 200:
        body["opened"] = info["mode"]
    return code, body


def _after_send(did, p, chan, text=""):
    """A message from the phone reached a session: it is what the conversation is about now (and the session the next
    message for that project goes to), a guessed name the user confirmed is learned, and the answer is brought back."""
    with _LOCK:
        _FOCUS[did] = {"project_id": p["id"], "t": time.time()}
        if chan and (chan.get("term") or chan.get("id")):
            _OPENED[_fkey(p.get("folder"))] = {"hid": chan.get("term") or "", "chan": chan.get("id") or "", "t": time.time(), "did": did}
    _learn_alias(did, p)
    _watch_reply(did, p, chan, text)


def _conv_file(conv):
    conv = str(conv or "").lower()
    if not re.fullmatch(r"[0-9a-f-]{8,36}", conv):
        return None
    try:
        cands = [f for f in SRV.CLAUDE_PROJECTS.glob(f"*/{conv}*.jsonl")]
    except Exception:  # noqa: BLE001
        return None
    return max(cands, key=lambda f: f.stat().st_mtime) if cands else None


def _small(d, keys):
    return {k: d[k] for k in keys if isinstance(d.get(k), (str, int, float, bool))}


def _watch_reply(did, p, chan, text="", t0=None, grace=0.0):
    """Bring the session's answer to `text` back to the phone. t0/grace: a watch taken back after a restart keeps its
    start time, and gives the session host `grace` seconds to be reachable again before a missing session ends it."""
    key = (did, _fkey(p.get("folder")))
    p, chan = _small(p, ("id", "name", "folder", "label")), _small(chan or {}, ("term", "session", "id", "cwd"))
    t0 = time.time() - (10 if text else 0) if t0 is None else t0
    with _LOCK:
        tok = (_WATCHERS.get(key, {}).get("tok") or 0) + 1
        _WATCHERS[key] = {"tok": tok, "t": time.time(), "did": did, "p": p, "chan": chan, "sent": str(text or "")[:4000], "t0": t0}
    _STORE.changed()
    threading.Thread(target=_reply_loop, args=(did, p, chan, key, tok, text, t0, grace), daemon=True, name="phone-reply").start()


def _event_state(conv):
    try:
        import luke_events
        for r in luke_events.table_state()["sessions"]:
            if str(r.get("id") or "").lower().startswith(conv[:8].lower()):
                return r.get("state")
    except Exception:  # noqa: BLE001
        pass
    return None


def _flat(t):
    return " ".join(str(t or "").split()).lower()


def _answer_after(msgs, sent):
    """The session's answer to `sent`: its text after the last line of the user's that holds what was sent. None while
    there is none yet. Without `sent`, the last answer, if the transcript ends with one."""
    if not sent:
        last = msgs[-1] if msgs else None
        return last["text"] if last and last.get("role") == "assistant" and str(last.get("text") or "").strip() else None
    want = _flat(sent)[:60]
    for i in range(len(msgs) - 1, -1, -1):
        if msgs[i].get("role") == "user" and want and want in _flat(msgs[i].get("text")):
            after = [m["text"] for m in msgs[i + 1:] if m.get("role") == "assistant" and str(m.get("text") or "").strip()]
            if after and msgs[-1].get("role") == "assistant":
                return "\n\n".join(after)
            return None
    return None


def _reply_loop(did, p, chan, key, tok, sent="", t0=None, grace=0.0):
    """Wait for the session to finish its turn, then post what it said (summed up) to the phone. A prompt it shows on
    the way is said once. Ends quietly when a newer message to the same project starts its own watch."""
    import luke_term
    name = p.get("name") or ""
    if t0 is None:
        t0 = time.time() - (10 if sent else 0)                            # with the text sent, the transcript itself says what is new
    grace_until = time.time() + grace
    hid, conv = chan.get("term"), str(chan.get("session") or "")
    told, f = None, None
    try:
        while time.time() - t0 < REPLY_WATCH_S:
            time.sleep(2.0)
            with _LOCK:
                if _WATCHERS.get(key, {}).get("tok") != tok:
                    return
            st = None
            if hid:
                r = luke_term.row(hid)
                if not r or not r.get("alive"):
                    if time.time() < grace_until:                   # just restarted: the host's list is not in yet
                        continue
                    return
                st, conv = r.get("state"), str(r.get("conv") or conv)
                pr = r.get("prompt") or {}
                if st in ("unknown", "prompt"):
                    st2, pr2 = _hosted_now({"hosted": True, "term": hid, "state": st})
                    if st2 == "prompt" and pr2:
                        st, pr = st2, pr2
                if st == "prompt":
                    sig = pr.get("sig") or "?"
                    if told != sig and pr.get("sure"):
                        told = sig
                        _announce_prompt({"id": "host:" + hid, "term": hid, "cwd": p.get("folder"), "name": name}, pr, p)
                        continue
                    if told != sig:
                        told = sig
                        if pr.get("kind") == "ask":
                            line = f"{name} is asking: {_clean(str(pr.get('question') or '').split(chr(10))[0], 220)}"
                        else:
                            what = pr.get("command") or pr.get("title") or pr.get("question") or "one of Claude Code's prompts"
                            line = f"{name} is waiting for your answer: {_clean(what, 160)}"
                        it = add_feed({"kind": "event", "event": "asking", "project_id": p["id"], "name": name,
                                       "text": line}, phone=True)
                        if it:
                            _push_luke(it)
                    continue
            f = f or _conv_file(conv)
            if not f:
                continue
            try:
                mt = f.stat().st_mtime
            except OSError:
                continue
            if mt <= t0 or time.time() - mt < 3:
                continue                                  # nothing new yet, or still being written
            if hid:
                if st != "input":
                    continue
            else:
                ev = _event_state(conv)
                if ev in ("working", "permission", "asking", "started") or (ev is None and time.time() - mt < 20):
                    continue
            ans = _answer_after(SRV.tail_messages(f), sent)
            if not ans:
                continue
            _post_reply(did, p, ans)
            return
    except Exception as e:  # noqa: BLE001
        log(f"reply watch: {name} {type(e).__name__}")
    finally:
        with _LOCK:
            if _WATCHERS.get(key, {}).get("tok") == tok:
                _WATCHERS.pop(key, None)
        _STORE.changed()


SUMMARY_PROMPT = ("You turn a report from a Claude Code session into a message for its owner's phone. If it asks the user "
                  "something or waits on their decision, give that question word for word (choices numbered like 1) and 2)), "
                  "after at most one short sentence of what it did. Otherwise one or two short sentences: what it did or found. "
                  "Plain words: no markdown, no file lists, no preamble.")


def _phone_summary(name, text, purpose="summary"):
    t = str(text or "").strip()
    if len(t) <= 420:
        return t
    clipped = t if len(t) <= 6000 else t[:1500] + "\n[...]\n" + t[-4000:]
    try:
        if SRV.pick_startup_mode() == "claude":
            import luke_claude
            out = ""
            msgs = [{"role": "system", "content": SUMMARY_PROMPT}, {"role": "user", "content": f"Report from the {name} session:\n\n{clipped}"}]
            for k, v in luke_claude.reply(msgs, "haiku", 260, {}, "low"):
                if k == "text":
                    out += v
                elif k in ("done", "error"):
                    break
            out = out.strip()
            _egress(purpose, "haiku", msgs)
            if out:
                return out[:900]
    except Exception as e:  # noqa: BLE001
        log(f"reply summary: {type(e).__name__}")
    return t[:320].rstrip() + " … " + t[-240:].lstrip()


def _egress(purpose, model, msgs):
    """What left this PC (1.3, luke_egress): counts only. Never raises."""
    try:
        import luke_egress
        luke_egress.record(purpose, luke_egress.claude_provider(), model=model, origin="system",
                           chars=luke_egress.chars_of(msgs))
    except Exception:  # noqa: BLE001
        pass


def _plain(t):
    """Markdown a session writes (bold, code marks, headings) read as plain words on the phone."""
    t = re.sub(r"\*\*(.+?)\*\*|__(.+?)__", lambda m: m.group(1) or m.group(2), str(t or ""))
    t = re.sub(r"`([^`\n]+)`", r"\1", t)
    return re.sub(r"(?m)^\s{0,3}#{1,6}\s+", "", t).strip()


def _post_reply(did, p, text):
    name = p.get("name") or ""
    summary = _plain(_phone_summary(name, text))
    it = add_feed({"kind": "luke", "event": "reply", "project_id": p["id"], "name": name, "text": f"{name}: {summary}"}, phone=True)
    with _LOCK:
        _LAST_REPLY[did] = {"project_id": p["id"], "name": name, "text": str(text)[-6000:], "t": time.time()}
        _FOCUS[did] = {"project_id": p["id"], "t": time.time()}         # "have it …" now means this session
    if it:
        _push_luke(it)
    log(f"{did} reply: {name} {len(str(text))} characters, {len(summary)} on the phone")


# ------------------------------------------------------------------------------------------------ the sessions themselves, on the phone
# GET /phone/sessions, GET /phone/session?id=, POST /phone/session/send (2026-12-16): the open sessions (Luke's own and
# the windows linked to him), a session's recent conversation (what was asked and what it answered, never tool traffic
# or file contents), and typing into it from the phone. What the user types there goes in as written, straight away.
SESSION_MSGS = 40


def _hosted_now(c):
    """(state, prompt) of a hosted session, its screen read now with this server's luke_screen when the session host's
    own reading is "unknown" or a prompt (the host loads luke_screen once at its start: before 2026-12-16 it did not
    know Claude Code's question tool, and a prompt's `sig` must be the one this server will check before pressing)."""
    st = c.get("state") or "unknown"
    if not c.get("hosted") or st not in ("unknown", "prompt"):
        return st, None
    try:
        import luke_term
        _lines, res = luke_term.screen(c.get("term"))
    except Exception as e:  # noqa: BLE001
        log(f"screen: {type(e).__name__}")
        return st, None
    if res.get("state") == "unknown":
        return st, None
    return res.get("state"), res.get("prompt")


def _prompt_card(p):
    """What the phone shows of a prompt, the way the CLI shows it: the header, the question, every numbered option with
    its description, which one is marked, which are "Type something" and "Chat about this". The command is all that was
    read (luke_screen keeps 2000 characters); cut: there was more, so no client offers to allow it from the card."""
    if not p:
        return None
    opts = [{"n": int(o.get("n") or 0), "label": _clean(o.get("label") or o.get("text"), 200), "desc": _clean(o.get("desc"), 400),
             "selected": bool(o.get("selected")), "free": bool(o.get("free")), "chat": bool(o.get("chat"))}
            for o in (p.get("options") or [])][:12]
    q = "\n".join(_clean(x, 600) for x in str(p.get("question") or "").split("\n"))[:1200]
    return {"kind": p.get("kind") or "question", "title": _clean(p.get("title"), 200), "question": q,
            "command": _clean(p.get("command"), 2000), "cut": bool(p.get("cut")), "detail": [_clean(d, 300) for d in (p.get("detail") or [])][:4],
            "options": opts, "sig": str(p.get("sig") or ""), "sure": bool(p.get("sure"))}


def _session_conv(c):
    conv = str(c.get("session") or "")
    if c.get("hosted"):
        try:
            import luke_term
            conv = str((luke_term.row(c.get("term")) or {}).get("conv") or conv)
        except Exception:  # noqa: BLE001
            pass
    return conv


def _session_msgs(f, n=SESSION_MSGS):
    """The user's lines and the session's answers, newest last, paragraphs kept (luke_server.tail_messages flattens them)."""
    try:
        st = f.stat()
        with open(f, "rb") as fh:
            fh.seek(max(0, st.st_size - 1_500_000))
            chunk = fh.read().decode("utf-8", "ignore")
    except OSError:
        return []
    noise = getattr(SRV, "NOISE", ())
    out = []
    for line in chunk.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            j = json.loads(line)
        except ValueError:
            continue
        if j.get("type") not in ("user", "assistant") or j.get("isSidechain") or j.get("isMeta"):
            continue
        tr = j.get("toolUseResult")
        if j.get("type") == "user" and isinstance(tr, dict) and isinstance(tr.get("answers"), dict) and tr["answers"]:
            # an answer to the session's question tool, shown as the CLI shows it ("Which colour? → Green")
            txt = "\n".join(f"{_clean(q, 300)} → {_clean(a, 600)}" for q, a in list(tr["answers"].items())[:6])
            if out and out[-1]["role"] == "user" and out[-1].get("answer") and out[-1]["text"] == txt:
                continue
            out.append({"role": "user", "text": txt, "answer": True})
            continue
        c = (j.get("message") or {}).get("content")
        parts = [c] if isinstance(c, str) else [b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") == "text"] \
            if isinstance(c, list) else []
        txt = "\n\n".join(t.strip() for t in parts if t and t.strip() and t.strip()[0] != "<" and not t.strip().startswith(noise))
        if not txt:
            continue
        if out and out[-1]["role"] == j["type"] and not out[-1].get("answer"):
            out[-1]["text"] += "\n\n" + txt
        else:
            out.append({"role": j["type"], "text": txt})
    for m in out:
        m["text"] = m["text"][-6000:]
    return out[-n:]


def _row_for_folder(folder):
    return next((r for r in _board_raw() if _same(r.get("folder"), folder)), None)


def phone_sessions():
    out = []
    for c in _channels():
        row = _row_for_folder(c.get("cwd")) or {}
        st, pr = _hosted_now(c) if c.get("hosted") else ("open", None)
        out.append({"id": c["id"], "name": row.get("name") or c.get("name") or Path(c.get("cwd") or "").name,
                    "folder": Path(c.get("cwd") or "").name, "state": st or "open", "hosted": bool(c.get("hosted")),
                    "conv": _session_conv(c)[:8], "since_s": c.get("connected_s") or 0, "prompt": _prompt_card(pr),
                    "project_id": row.get("id") or "", "questions": list(row.get("questions") or [])[:6]})
    order = {"prompt": 0, "input": 1, "open": 2, "working": 3}
    out.sort(key=lambda r: (0 if r["questions"] else 1, order.get(r["state"], 4), r["name"].lower()))
    return out


def phone_session(sid, n=SESSION_MSGS):
    c = next((x for x in _channels() if x["id"] == sid), None)
    if not c:
        return 404, {"error": "not_found", "message": "That session is not open any more."}
    row = next((r for r in phone_sessions() if r["id"] == sid), None) or {"id": sid}
    f = _conv_file(_session_conv(c))
    row["messages"] = _session_msgs(f, n) if f else []
    return 200, row


def phone_session_send(dev, d):
    did, sid = dev["device_id"], str(d.get("id") or "")
    import luke_screen
    text = luke_screen.clean_typed(d.get("text")).strip()[:TEXT_MAX]
    if not text:
        return 400, {"error": "empty", "message": "There is nothing to send."}
    c = next((x for x in _channels() if x["id"] == sid), None)
    if not c:
        return 404, {"error": "not_found", "message": "That session is not open any more."}
    row = _row_for_folder(c.get("cwd")) or {"id": "f:" + _fkey(c.get("cwd")), "name": c.get("name") or "", "folder": c.get("cwd")}
    name = row.get("name") or ""
    if c.get("hosted") and luke_screen.command_like(text):         # "!" or "/command": only at the PC, in its tab (2026-12-19)
        return 409, {"error": "command", "message": "Not sent: " + luke_screen.command_like(text) + " at the PC."}
    if c.get("hosted"):
        st, _pr = _hosted_now(c)
        if st == "prompt":
            return 409, {"error": "prompt", "message": f"{name} is asking you something: choose an answer above."}
        if st != "input":
            if _deliver_later(did, row, c["term"], text) is None:
                return 409, {"error": "used", "message": "That is already waiting to go in."}
            log(f"{did} session send: {name} {len(text)} characters queued")
            return 200, {"ok": True, "name": name, "queued": True}
    ok, detail = SRV.session_send(c["id"], text)
    log(f"{did} session send: {name} {len(text)} characters {'ok' if ok else 'failed'}")
    if not ok:
        return 409, {"error": "not_linked", "message": str(detail)[:200]}
    with _LOCK:
        _BOARD["t"] = 0.0
    _after_send(did, row, c, text)
    return 200, {"ok": True, "name": name}


def phone_session_answer(dev, d, watch=True):
    """POST /phone/session/answer {id, sig, n, text?}: choose option n of the prompt on a session's screen, as a key press
    in the CLI would (the user asked for the phone to work like the CLI, 2026-12-16). The screen is read again first
    and nothing is pressed unless it is still exactly the prompt the phone showed (`sig`) and was read with certainty.
    "Type something" takes `text`: its number, the words, Enter (what the CLI takes, seen in a scratch session)."""
    did, sid = dev["device_id"], str(d.get("id") or "")
    c = next((x for x in _channels() if x["id"] == sid), None)
    if not c:
        return 404, {"error": "not_found", "message": "That session is not open any more."}
    if not c.get("hosted"):
        return 409, {"error": "not_hosted", "message": "That session is in a window of its own: answer it there."}
    import luke_term
    _lines, res = luke_term.screen(c["term"])
    p = res.get("prompt")
    if res.get("state") != "prompt" or not p:
        return 409, {"error": "gone", "message": "That question is no longer on its screen."}
    if not p.get("sure"):
        return 409, {"error": "unsure", "message": "I can't read that prompt with certainty: answer it at the PC."}
    if str(d.get("sig") or "") != p.get("sig"):
        return 409, {"error": "changed", "message": "The question on its screen has changed. Look again."}
    try:
        n = int(d.get("n"))
    except (TypeError, ValueError):
        return 400, {"error": "no_option", "message": "No option was chosen."}
    opt = next((o for o in p.get("options") or [] if o.get("n") == n), None)
    if not opt:
        return 400, {"error": "no_option", "message": "That option is not on the question."}
    if p.get("cut") and did != "pc" and not re.match(r"no\b", str(opt.get("label") or opt.get("text") or ""), re.I):
        # an older app shows the start of it with Allow beside it, and so did Luke in the conversation (1.3.1)
        return 409, {"error": "too_long", "message": "That command is too long to show whole on the phone: allow it at the PC."}
    import luke_screen
    text = " ".join(luke_screen.clean_typed(d.get("text")).split())[:TEXT_MAX]     # no ESC among the typed keys
    row = _row_for_folder(c.get("cwd")) or {"id": "f:" + _fkey(c.get("cwd")), "name": c.get("name") or "", "folder": c.get("cwd")}
    name = row.get("name") or ""
    if opt.get("free"):
        if not text:
            return 400, {"error": "empty", "message": "Type your answer first."}
        ok = luke_term.keys(c["term"], str(n))
        time.sleep(0.5)
        _l2, r2 = luke_term.screen(c["term"])                # the cursor must be on that option before anything is typed
        p2 = r2.get("prompt") or {}
        on = next((o for o in p2.get("options") or [] if o.get("n") == n), {})
        if not ok or r2.get("state") != "prompt" or not on.get("selected"):
            return 409, {"error": "changed", "message": "The question changed before I could type your answer."}
        ok = luke_term.keys(c["term"], text) and (time.sleep(0.3) is None) and luke_term.keys(c["term"], "\r")
    elif not p.get("numbered", True):
        # an unnumbered list (the folder-trust question): move the ❯ with the arrow keys, check it is there, then Enter
        cur = next((o["n"] for o in p.get("options") or [] if o.get("selected")), 1)
        ok = True
        for _ in range(abs(n - cur)):
            ok = ok and luke_term.keys(c["term"], "\x1b[B" if n > cur else "\x1b[A")
            time.sleep(0.15)
        _l2, r2 = luke_term.screen(c["term"])
        on = next((o for o in (r2.get("prompt") or {}).get("options") or [] if o.get("n") == n), {})
        if not ok or r2.get("state") != "prompt" or not on.get("selected"):
            return 409, {"error": "changed", "message": "The question changed before I could answer it."}
        ok = luke_term.keys(c["term"], "\r")
    else:
        ok = luke_term.keys(c["term"], str(n))
    if not ok:
        return 502, {"error": "host", "message": "My session host did not take the key."}
    log(f"{did} answered: {name} option {n}{' with typed words' if opt.get('free') else ''}")
    try:
        import luke_timeline
        luke_timeline.add(c.get("cwd") or "", "perm", ("Answered: " if did in ("pc", "luke") else "Answered from the phone: ")
                          + f"“{_clean(text or opt.get('label'), 80)}”", name, who="pc" if did == "pc" else None)
    except Exception:  # noqa: BLE001
        pass
    offer = None
    try:                                                     # the always-allow count (luke_rules, 2026-12-18)
        import luke_rules
        offer = luke_rules.note(c.get("cwd") or "", p, opt.get("label") or opt.get("text") or "", name)
        if offer and did != "pc":
            add_feed({"kind": "luke", "text": f"That's {offer['count']} times you've allowed “{offer['what']}” in {name}. "
                                              "Say “always allow it” and it won't ask again."})
    except Exception as e:  # noqa: BLE001
        log(f"rules: {type(e).__name__}")
    cleared, end = False, time.time() + 3
    while time.time() < end and not cleared:
        time.sleep(0.3)
        _l3, r3 = luke_term.screen(c["term"])
        cleared = r3.get("state") != "prompt" or (r3.get("prompt") or {}).get("sig") != p.get("sig")
    with _LOCK:
        _BOARD["t"] = 0.0
        _FOCUS[did] = {"project_id": row.get("id"), "t": time.time()}
    if watch:
        _watch_reply(did, row, c, "")                       # its next answer comes back to the phone as usual
    return 200, {"ok": True, "name": name, "cleared": cleared, "chose": text or opt.get("label") or "", "offer": offer}


# ------------------------------------------------------------------------------------------------ voice in and out
def wav_check(b):
    """16 kHz mono 16-bit PCM, at most 30 s. -> (ok, why)"""
    try:
        with wave.open(io.BytesIO(b)) as w:
            if (w.getframerate(), w.getnchannels(), w.getsampwidth()) != (16000, 1, 2):
                return False, "expected 16 kHz mono 16-bit audio"
            if w.getnframes() / 16000.0 > VOICE_MAX_S + 0.5:
                return False, "longer than 30 seconds"
    except (wave.Error, EOFError, ValueError):
        return False, "not a WAV recording"
    return True, ""


def speak_wav(dev, tid):
    t = _TURNS.get(tid)
    if not t or t["device"] != dev["device_id"] or t["state"] != "done":
        return None
    text = (t["text"] or "").strip()[:2000]
    if not text:
        return b""
    voice = _PAGE_PREFS.get("voice") or SRV.DEFAULT_VOICE
    return SRV.synth_wav(text, voice, _PAGE_PREFS.get("rate"), first=True) or b""


def start(srv_module):
    """Start the phone listener (127.0.0.1:PORT), the board watcher and the push sender. Never raises."""
    global SRV
    SRV = srv_module
    _load()
    if os.environ.get("LUKE_NO_PHONE"):
        _STATE["error"] = "switched off (LUKE_NO_PHONE)"
        return False
    try:
        s = _Server((BIND, PORT), Handler)
    except OSError as e:
        _STATE["error"] = f"port {PORT} is taken ({e.strerror or e})"
        log("listener: " + _STATE["error"])
        print("phone: " + _STATE["error"], file=sys.stderr)
        return False
    _STATE["srv"] = s
    threading.Thread(target=s.serve_forever, daemon=True, name="phone-listener").start()
    threading.Thread(target=_watch, daemon=True, name="phone-watch").start()
    threading.Thread(target=_pusher, daemon=True, name="phone-push").start()
    try:
        import luke_power
        luke_power.start()
    except Exception as e:  # noqa: BLE001
        log(f"power: not started ({type(e).__name__})")
    if _DB["devices"]:
        try:
            lines, watches = _restore()
            if lines or watches:
                log(f"restart: {lines} feed lines and {watches} answer watches taken back")
        except Exception as e:  # noqa: BLE001
            log(f"restart: state not taken back ({type(e).__name__})")
    else:
        _STORE.enable(DB_FILE.with_name("luke_phone_state.json"))
        _STORE.remove()                            # no phone: nothing of an old conversation is kept
    log(f"listener up on {BIND}:{PORT}; FCM push {'configured' if push_configured() else 'not configured'}; web app at /phone/app/")
    print(f"phone: /phone/ API on http://{BIND}:{PORT} (publish with: tailscale serve --bg --https=443 http://127.0.0.1:{PORT}); "
          f"web app at /phone/app/ (Web Push needs no setup); FCM push {'on' if push_configured() else 'off (no service-account file)'}")
    return True


def stats_part():
    with _LOCK:
        ho = _HANDOFF["pc"]
        return {"seq": _SEQ["phone"], "paired": len(_DB["devices"]), "up": _STATE["srv"] is not None,
                "handoff": ho["seq"] if _handoff_live(ho) else 0}


def state():
    """For Settings > Phones."""
    with _LOCK:
        return {"up": _STATE["srv"] is not None, "error": _STATE["error"], "port": PORT, "devices": devices_public(),
                "pair": pair_state(), "push": {"configured": push_configured() or any(d.get("webpush") for d in _DB["devices"]),
                                               "fcm": push_configured(), "web": sum(1 for d in _DB["devices"] if d.get("webpush")),
                                               "content": _DB["settings"]["push_content"], "error": _FCM["error"]}}


