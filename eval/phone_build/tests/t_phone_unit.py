"""luke_phone against a stand-in server module, on a port of its own (18755) with a temporary device file.
Nothing real is touched: the board, channels, session_send, the recogniser, the voice and Claude are stubs.
    server-venv\\Scripts\\python.exe t_phone_unit.py
"""
import base64
import hashlib
import io
import json
import math
import os
import socket
import struct
import sys
import tempfile
import time
import types
import urllib.error
import urllib.request
import wave

TMP = tempfile.mkdtemp(prefix="luke_phone_t_")
os.environ["LUKE_PHONE_FILE"] = os.path.join(TMP, "luke_phone.json")
os.environ["LUKE_PHONE_PORT"] = "18755"
os.environ["LUKE_FCM_KEY"] = os.path.join(TMP, "no-key.json")
IFACE = next(p for p in __import__("pathlib").Path(__file__).resolve().parents if (p / "interface" / "luke_server.py").exists()) / "interface"
sys.path.insert(0, str(IFACE))
import luke_phone as P          # noqa: E402
import luke_projects            # noqa: E402

LOGF = os.path.join(TMP, "phone.log")
P.LOG_FILE = type(P.LOG_FILE)(LOGF)
B = "http://127.0.0.1:18755/phone/"
PROFILE = "PRIVATE-PROFILE-TEXT about Mr Test and his secret hobby"

# ------------------------------------------------------------------ stand-ins
# Stand-in folders are written the way this system writes paths (the suites also run on Linux and macOS).
F, SEP = (r"D:\stand\in", "\\") if os.name == "nt" else ("/stand/in", "/")
ROWS = [
    {"id": "a1b2c3d4", "sid": "a1b2c3d4-0000-0000-0000-000000000001", "name": "Yarrow Panel", "folder": F + SEP + r"Yarrow Panel", "state": "needs_you",
     "wait": "", "wait_sure": False, "wants": "", "age_s": 30, "wait_s": 0, "purpose": "p", "standing": "s",
     "questions": ["Do you approve the four fixes?"], "ask_id": "9f2e01aa", "linked": True, "finished": None, "chan_id": "ch1", "chans": 1},
    {"id": "b7c8d9e0", "sid": "b7", "name": "Open Weights", "folder": F + SEP + r"Open Weights", "state": "needs_you", "wait": "", "wait_sure": False,
     "wants": "", "age_s": 240, "wait_s": 0, "purpose": "", "standing": "", "questions": ["Which?"], "ask_id": "1c4d77b2", "linked": False,
     "finished": None},
    {"id": "c3d4e5f6", "sid": "c3", "name": "The Anchored", "folder": F + SEP + r"The Anchored", "state": "needs_you", "wait": "permission",
     "wait_sure": True, "wants": "npm run build", "age_s": 38, "wait_s": 38, "purpose": "", "standing": "", "questions": ["perm"],
     "ask_id": "77aa0f19", "linked": True, "finished": None},
    {"id": "d4e5f6a7", "sid": "d4", "name": "Hosted Prompt", "folder": F + SEP + r"Hosted Prompt", "state": "running", "wait": "", "wait_sure": False,
     "wants": "", "age_s": 5, "wait_s": 0, "purpose": "", "standing": "", "questions": [], "ask_id": "", "linked": True, "finished": None},
    {"id": "e5f6a7b8", "sid": "e5", "name": "Hosted Ready", "folder": F + SEP + r"Hosted Ready", "state": "done", "wait": "", "wait_sure": False,
     "wants": "", "age_s": 600, "wait_s": 0, "purpose": "", "standing": "", "questions": [], "ask_id": "", "linked": True,
     "finished": {"id": "fin1", "ran_s": 840, "age_s": 30, "away": True}},
    {"id": "f6a7b8c9", "sid": "f6", "name": "Two Linked", "folder": F + SEP + r"Two Linked", "state": "done", "wait": "", "wait_sure": False,
     "wants": "", "age_s": 5400, "wait_s": 0, "purpose": "", "standing": "", "questions": [], "ask_id": "", "linked": True, "finished": None},
]
CHANS = [
    {"id": "ch1", "name": "Yarrow Panel", "cwd": F + SEP + r"Yarrow Panel", "session": ""},
    {"id": "ch3", "name": "The Anchored", "cwd": F + SEP + r"The Anchored", "session": ""},
    {"id": "host:aaa", "name": "Hosted Prompt", "cwd": F + SEP + r"Hosted Prompt", "hosted": True, "state": "prompt", "session": ""},
    {"id": "host:bbb", "name": "Hosted Ready", "cwd": F + SEP + r"Hosted Ready", "hosted": True, "state": "input", "session": "e5"},
    {"id": "ch6a", "name": "Two Linked", "cwd": F + SEP + r"Two Linked"}, {"id": "ch6b", "name": "Two Linked", "cwd": F + SEP + r"Two Linked"},
]
CALLS = {"send": [], "start": [], "stt": 0, "claude_msgs": None}
REPLY = {"text": "Yarrow Panel wants approval. [[do: start_session | Yarrow Panel]]"}

S = types.ModuleType("fake_srv")
S._PAGE = {"awake": 0.0, "seen": 0.0}
S._MODEL = {"mode": "claude", "status": "ready"}
S.MODES = {"fast": {}, "deep": {}}
S.CONFIG = {"systemPrompt": "You are Luke.", "profile": {"text": PROFILE, "address": "Mr. Test"}, "params": {}}
S.DEFAULT_VOICE = "en_GB-alan-medium"
S.board_may_use_claude = lambda: False
S.channels_live = lambda: [dict(c) for c in CHANS]
S._same_folder = lambda a, b: bool(a and b) and os.path.normcase(os.path.normpath(a)) == os.path.normcase(os.path.normpath(b))
S._norm = lambda t: "".join(ch for ch in str(t).lower() if ch.isalnum())


def _mentions(text, name):
    return S._norm(name) in S._norm(text)


S._mentions = _mentions
S.load_notes = lambda: [{"text": "my bike is blue"}]
S.port_open = lambda: False
S.pick_startup_mode = lambda: "claude"


def session_send(to, text):
    CALLS["send"].append((to, text))
    return True, "x"


S.session_send = session_send
S.session_start = lambda *a, **k: CALLS["start"].append(a)


def transcribe(b):
    CALLS["stt"] += 1
    return {"text": "what needs me"}


S.transcribe = transcribe


def synth_wav(text, voice, rate=None, alive=None, said=None, first=False):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(b"\0\0" * 1600)
    return buf.getvalue()


S.synth_wav = synth_wav
luke_projects.board = lambda hours=24, use_claude=False: {"projects": [dict(r) for r in ROWS]}

fake_claude = types.ModuleType("luke_claude")
fake_claude.DEFAULT_MODEL = "sonnet"


def reply(messages, model, max_out, holder, effort=""):
    CALLS["claude_msgs"] = messages
    time.sleep(0.2)
    for i in range(0, len(REPLY["text"]), 7):
        yield "text", REPLY["text"][i:i + 7]
    yield "done", {}


fake_claude.reply = reply
sys.modules["luke_claude"] = fake_claude

assert P.start(S), P._STATE
time.sleep(0.3)

# ------------------------------------------------------------------ helpers
ok = 0
fails = []


def check(c, what):
    global ok
    if c:
        ok += 1
    else:
        fails.append(what)
        print("FAIL:", what)


def call(m, p, body=None, tok=None, raw=None, ct="application/json", hdr=None):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    r = urllib.request.Request(p if p.startswith("http") else B + p, data=data, method=m)
    if data is not None:
        r.add_header("Content-Type", ct)
    if tok:
        r.add_header("Authorization", "Bearer " + tok)
    for k, v in (hdr or {}).items():
        r.add_header(k, v)
    try:
        with urllib.request.urlopen(r, timeout=40) as resp:
            b = resp.read()
            return resp.status, (json.loads(b) if b and resp.headers.get_content_type() == "application/json" else b)
    except urllib.error.HTTPError as e:
        b = e.read()
        try:
            return e.code, (json.loads(b) if b else b)
        except ValueError:
            return e.code, b


def pair(name="t"):
    code = P.make_code()["code"]
    s, r = call("POST", "pair", {"code": code, "device_name": name, "app_version": "1.0"})
    assert s == 200, (s, r)
    return r["token"], r["device_id"]


def wait_turn(tok, t):
    txt, got, r = "", 0, None
    for _ in range(60):
        s, r = call("GET", f"turn?id={t}&after={got}", tok=tok)
        txt += r["text"]
        got = r["length"] or got
        if r["state"] in ("done", "error"):
            break
        time.sleep(0.1)
    return txt, r


def tone(sec=1.0, rate=16000, ch=1):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(ch); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes(b"".join(struct.pack("<h", int(6000 * math.sin(i / 8))) for i in range(int(rate * sec))) * ch)
    return buf.getvalue()


# ------------------------------------------------------------------ 1. the mock's contract, against the real code
check(call("GET", "hello")[1]["paired"] is False, "hello")
check(call("GET", "board")[0] == 401, "board needs token")
check(call("GET", "http://127.0.0.1:18755/board")[0] == 404, "other routes 404")
check(call("GET", "http://127.0.0.1:18755/")[0] == 404, "root 404")
check(call("GET", "phone/../board".replace("phone/", ""))[0] in (401, 404), "dotdot")
check(call("GET", "hello", hdr={"Origin": "http://x"})[0] == 403, "origin refused")
check(call("GET", "hello", hdr={"Origin": "null"})[0] == 403, "origin null refused")
check(call("GET", "hello", hdr={"Sec-Fetch-Site": "cross-site"})[0] == 403, "sec-fetch refused")
code = P.make_code()["code"]
bad = "000000" if code != "000000" else "111111"
s, r = call("POST", "pair", {"code": bad}); check(s == 403 and r["tries_left"] == 4, "bad code")
s, r = call("POST", "pair", {"code": code, "device_name": "t"}); check(s == 200 and len(r["token"]) == 43 and r["api"] == 1, "pair")
tok, did = r["token"], r["device_id"]
s, r = call("POST", "pair", {"code": code, "device_name": "t2"}); check(s == 410 and r["error"] == "no_code", "code single use")
check(call("GET", "hello", tok=tok)[1]["paired"], "paired")
st, bd = call("GET", "board", tok=tok); b = bd["projects"]
check(len(b) == 6 and all("sid" not in p and "chan_id" not in p and "chans" not in p for p in b), "board: no ids")
check(all("\\" not in p["folder"] and "/" not in p["folder"] for p in b), "no paths")
check(PROFILE not in json.dumps(bd) and F not in json.dumps(bd), "board: no profile, no full path")
byid = {p["id"]: p for p in b}
check(byid["a1b2c3d4"]["can_send"] is True, "can_send linked one channel")
check(byid["b7c8d9e0"]["can_send"] is False and byid["b7c8d9e0"]["send_note"], "unlinked not sendable")
check(byid["c3d4e5f6"]["can_send"] is False, "permission wait not sendable")
check(byid["d4e5f6a7"]["can_send"] is False, "hosted at a prompt not sendable")
check(byid["e5f6a7b8"]["can_send"] is True, "hosted at input sendable")
check(byid["f6a7b8c9"]["can_send"] is True, "two channels: he picks one (changed on purpose 2026-12-16)")
check(set(byid["e5f6a7b8"]["finished"]) == {"ran_s", "age_s"}, "finished shape")

REPLY["text"] = "[[do: tell | Yarrow Panel | go ahead with option two]]"
s, r = call("POST", "chat", {"text": "tell Yarrow Panel to go ahead with option two"}, tok); check(s == 202, "chat"); t = r["turn"]
txt, r = wait_turn(tok, t)
# Changed on purpose (2026-12-16, "Luke takes charge"): a message to a named, open project goes straight, no card, no echo.
check(r["offer"] is None and txt == "Done. I've passed that to Yarrow Panel.", f"sent straight {r}")
check("[[" not in txt, "action hidden")
check(CALLS["send"] == [("ch1", "go ahead with option two")] and not CALLS["start"], "delivered once, nothing opened")
CALLS["send"].clear()

s, r = call("POST", "send/prepare", {"project_id": "c3d4e5f6", "text": "allow"}, tok); check(s == 409 and r["error"] == "permission_wait", "perm refused")
s, r = call("POST", "send/prepare", {"project_id": "d4e5f6a7", "text": "1"}, tok); check(s == 409 and r["error"] == "permission_wait", "hosted prompt refused")
s, r = call("POST", "send/prepare", {"project_id": "b7c8d9e0", "text": "x"}, tok); check(s == 409 and r["error"] == "not_linked", "unlinked refused")
s, r = call("POST", "send/prepare", {"project_id": "f6a7b8c9", "text": "x"}, tok); check(s == 200 and r["target"]["name"] == "Two Linked", "two linked: a card for the one he picks (changed on purpose 2026-12-16)")
s, r = call("POST", "send/prepare", {"project_id": "a1b2c3d4", "ask_id": "old", "text": "x"}, tok); check(s == 409 and r["error"] == "stale", "stale")
s, r = call("POST", "send/prepare", {"project_id": "a1b2c3d4", "text": "   "}, tok); check(s == 400 and r["error"] == "empty", "empty")
s, r = call("POST", "send/prepare", {"project_id": "zzzz", "text": "x"}, tok); check(s == 404, "unknown project")
s, r = call("POST", "send", {"confirm_id": "c_nope", "text": "x"}, tok); check(s == 410, "no confirm")
s, p = call("POST", "send/prepare", {"project_id": "a1b2c3d4", "ask_id": "9f2e01aa", "text": "  Yes.  "}, tok)
check(s == 200 and p["text"] == "Yes." and p["expires_in"] == 120 and p["target"]["folder"] == "Yarrow Panel" and p["target"]["question"], "prepare")
s, r = call("POST", "send", {"confirm_id": p["confirm_id"], "text": "Yes!"}, tok); check(s == 409 and r["error"] == "mismatch", "mismatch")
s, r = call("POST", "send", {"confirm_id": p["confirm_id"], "text": "Yes."}, tok); check(s == 409 and r["error"] == "used", "used once")
check(not CALLS["send"], "nothing sent after mismatch")
s, p = call("POST", "send/prepare", {"project_id": "a1b2c3d4", "ask_id": "9f2e01aa", "text": "Yes."}, tok)
tok2, did2 = pair("other")
s, r = call("POST", "send", {"confirm_id": p["confirm_id"], "text": "Yes."}, tok2); check(s == 410, "other device's confirm refused")
s, r = call("POST", "send", {"confirm_id": p["confirm_id"], "text": "Yes."}, tok); check(s == 200 and r["ok"] and r["name"] == "Yarrow Panel", "send")
check(CALLS["send"] == [("ch1", "Yes.")], f"delivered by channel id {CALLS['send']}")
s, r = call("POST", "send", {"confirm_id": p["confirm_id"], "text": "Yes."}, tok); check(s == 409 and r["error"] == "used", "reused confirm refused")
s, p = call("POST", "send/prepare", {"project_id": "e5f6a7b8", "text": "hosted hello"}, tok)
s, r = call("POST", "send", {"confirm_id": p["confirm_id"], "text": "hosted hello"}, tok); check(s == 200 and CALLS["send"][-1] == ("host:bbb", "hosted hello"), "hosted send")
# expiry
s, p = call("POST", "send/prepare", {"project_id": "a1b2c3d4", "text": "late"}, tok)
P._CONFIRMS[p["confirm_id"]]["t"] -= 121
s, r = call("POST", "send", {"confirm_id": p["confirm_id"], "text": "late"}, tok); check(s == 410 and r["error"] == "expired", "expired")
# the target changed between prepare and send: becomes a permission wait
s, p = call("POST", "send/prepare", {"project_id": "a1b2c3d4", "text": "later"}, tok)
ROWS[0]["wait"] = "permission"; P._BOARD["t"] = 0
s, r = call("POST", "send", {"confirm_id": p["confirm_id"], "text": "later"}, tok); check(s == 409 and r["error"] == "permission_wait", "send refuses a new permission wait")
ROWS[0]["wait"] = ""; P._BOARD["t"] = 0
# a different conversation linked in that folder
CHANS[0]["session"] = "ffffffff-different"; P._BOARD["t"] = 0
s, r = call("POST", "send/prepare", {"project_id": "a1b2c3d4", "text": "x"}, tok); check(s == 409 and r["error"] == "not_linked", "other conversation refused")
CHANS[0]["session"] = ""
n_sent = len(CALLS["send"])
f = call("GET", "feed?since=0", tok=tok)[1]; check(any(i.get("event") == "sent" for i in f["items"]), "feed sent")
check(all(not any(k.startswith("_") for k in i) for i in f["items"]), "feed: no internal fields")

s, r = call("POST", "voice", tok=tok, raw=tone(), ct="audio/wav"); check(s == 200 and r["turn"] and r["heard"] == "what needs me", f"voice {s} {r}")
check(not os.listdir(TMP) or all(not x.endswith(".wav") for x in os.listdir(TMP)), "no recording written")
wait_turn(tok, r["turn"])
s, w = call("GET", f"speak?turn={r['turn']}", tok=tok); check(s == 200 and w[:4] == b"RIFF", "speak")
s, w = call("GET", "speak?turn=t_nope", tok=tok); check(s == 404, "speak unknown")
s, r = call("POST", "voice", tok=tok, raw=b"RIFF" + b"\0" * 100, ct="audio/wav"); check(s == 400, "voice: not a wav")
s, r = call("POST", "voice", tok=tok, raw=tone(0.5, 44100), ct="audio/wav"); check(s == 400, "voice: wrong rate")
s, r = call("POST", "voice", tok=tok, raw=b"\0" * (1024 * 1024 + 10), ct="audio/wav"); check(s == 413, "voice: too large")
check(call("POST", "fcm_token", {"token": "abcdefghij123"}, tok)[0] == 200, "fcm")
check(call("POST", "fcm_token", {"token": "bad token <>"}, tok)[0] == 400, "fcm token checked")
s, r = call("POST", "prefs", {"luke": True, "finished": "no"}, tok); check(s == 200 and r["luke"] is True and r["finished"] is True, "prefs")
check(call("GET", "prefs", tok=tok)[1]["luke"] is True, "prefs kept")
check(call("POST", "chat", {"text": "x" * 9000}, tok)[0] == 413, "8 KB body")

# ------------------------------------------------------------------ 2. a chat turn runs no action
CALLS["send"].clear(); CALLS["start"].clear()
REPLY["text"] = "Opening it now. [[do: start_session | Yarrow Panel]] [[do: mode | deep]] [[do: sleep]]"   # 2026-12-16: remember works from the phone now; mode is gone
s, r = call("POST", "chat", {"text": "open Yarrow Panel and switch to deep mode"}, tok)
txt, r = wait_turn(tok, r["turn"])
check(r["state"] == "done" and "[[" not in txt and "done at the PC" in txt and r["offer"] is None, f"PC-only actions refused {txt!r}")
check(not CALLS["send"] and not CALLS["start"] and S._MODEL["mode"] == "claude", "no action carried out")
sysmsg = CALLS["claude_msgs"][0]["content"]; last = CALLS["claude_msgs"][-1]["content"]
check(PROFILE not in json.dumps(CALLS["claude_msgs"]) and "Mr. Test" in sysmsg, "profile guard: only the address goes to Claude")
check("PHONE" in last and "[The user says:]" in last and "Yarrow Panel" in last and F not in last, "phone note + board context, no paths")
P.SRV.may_share_profile = lambda share, prov=None: bool(share)      # the server's rule with Claude answering (the real one: t_phone_profile)
P._PAGE_PREFS["share"] = True
s, r = call("POST", "chat", {"text": "hi"}, tok); wait_turn(tok, r["turn"])
check(PROFILE in CALLS["claude_msgs"][0]["content"], "share on: profile goes (the user's own setting)")
P._PAGE_PREFS["share"] = False
REPLY["text"] = "[[do: tell | Nowhere Project | hello]]"
s, r = call("POST", "chat", {"text": "tell nowhere hello"}, tok); txt, r = wait_turn(tok, r["turn"])
check(r["offer"] is None and "couldn’t find" in txt, "tell to unknown project: no offer")
# busy: one turn at a time
REPLY["text"] = "x" * 400
s1, r1 = call("POST", "chat", {"text": "one"}, tok); s2, r2 = call("POST", "chat", {"text": "two"}, tok)
check(s1 == 202 and s2 == 409 and r2["error"] == "busy", "one turn at a time")
wait_turn(tok, r1["turn"])
check(call("GET", f"turn?id={r1['turn']}", tok=tok2)[0] == 404, "turns are per device")

# ------------------------------------------------------------------ 3. the feed: page lines, redaction, long poll
P.page_lines([{"role": "user", "text": "read my notes file", "t": 1}, {"role": "assistant", "text": "SECRET FILE CONTENT", "t": 2, "fx": 1}])
P.page_lines([{"role": "assistant", "text": "SECRET FILE CONTENT", "t": 2, "fx": 1}])          # posted twice: taken once
f = call("GET", "feed?since=0", tok=tok)[1]
check("SECRET FILE CONTENT" not in json.dumps(f) and sum(1 for i in f["items"] if i["text"] == P.FILES_LINE) == 1, "file reply redacted, once")
seq = f["seq"]; t0 = time.time()
import threading  # noqa: E402
threading.Timer(0.6, lambda: P.add_feed({"kind": "luke", "text": "later"})).start()
s, r = call("GET", f"feed?since={seq}&wait=5", tok=tok)
check(s == 200 and 0.4 < time.time() - t0 < 3 and r["items"][-1]["text"] == "later", "long poll wakes")
t0 = time.time(); s, r = call("GET", f"feed?since={r['seq']}&wait=1", tok=tok); check(s == 200 and not r["items"] and time.time() - t0 >= 0.9, "long poll times out")
pf = P.page_feed(0); check(all(i["kind"] in ("you", "luke", "event") for i in pf["items"]) and not any(i["text"] == "later" for i in pf["items"]), "page feed: phone items only")

# ------------------------------------------------------------------ 4. board events: once only, prefs, push body
P._DB["told"].clear()
ev = P.board_events(ROWS, first=True)
kinds = sorted(k for k, _ in ev)
check("needs_you" in kinds and "permission" in kinds and "finished" in kinds, f"events {kinds}")
check(P.board_events(ROWS) == [], "never the same event twice")
ROWS[0]["ask_id"] = "newask1"
ev2 = P.board_events(ROWS); check(len(ev2) == 1 and ev2[0][0] == "needs_you", "new ask_id -> one new event")
old = dict(ROWS[1], ask_id="oldone", age_s=5000)
check(P.board_events([old], first=True) == [], "already old at start: quiet")
it = {"seq": 7, "name": "Yarrow Panel", "project_id": "a1b2c3d4", "ask_id": "q", "text": "Yarrow Panel has a question: “" + "w" * 400 + "”"}
m = P.fcm_message("TOK", "needs_you", dict(it, body="Q" * 400), "full")["message"]
check(m["android"]["priority"] == "high" and len(m["data"]["body"]) == 200 and m["data"]["seq"] == "7" and m["data"]["title"] == "Yarrow Panel needs you", "push full")
m = P.fcm_message("TOK", "finished", it, "ping")["message"]
check(set(m["data"]) == {"kind", "seq", "ping"} and "Yarrow" not in json.dumps(m) and m["android"]["priority"] == "normal", "push ping carries no text")
P._PUSHQ.clear(); P._queue_push("needs_you", dict(it, seq=1)); check(not P._PUSHQ, "no key file: nothing queued")

# JWT for Google's token endpoint, signed with a stand-in key, checked with its public half
from cryptography.hazmat.primitives import hashes, serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import padding, rsa  # noqa: E402
k = rsa.generate_private_key(public_exponent=65537, key_size=2048)
pem = k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode()
keyf = os.path.join(TMP, "sa.json")
json.dump({"type": "service_account", "project_id": "luke-test", "private_key_id": "kid1", "private_key": pem,
           "client_email": "x@luke-test.iam.gserviceaccount.com", "token_uri": "https://oauth2.googleapis.com/token"}, open(keyf, "w"))
P.FCM_KEY = type(P.FCM_KEY)(keyf)
seen = {}


def fake_post(url, body, headers, timeout=15):
    seen.setdefault("urls", []).append(url)
    if "oauth2" in url:
        seen["form"] = body
        return 200, json.dumps({"access_token": "ya29.TESTACCESS", "expires_in": 3599}).encode()
    seen["msg"] = json.loads(body); seen["auth"] = headers["Authorization"]
    return 404, json.dumps({"error": {"status": "NOT_FOUND", "details": [{"errorCode": "UNREGISTERED"}]}}).encode()


P._post = fake_post
check(P._access_token() == "ya29.TESTACCESS", "access token")
from urllib.parse import parse_qs  # noqa: E402
form = parse_qs(seen["form"]); jwt = form["assertion"][0].split(".")
pad = lambda x: x + "=" * (-len(x) % 4)  # noqa: E731
claims = json.loads(base64.urlsafe_b64decode(pad(jwt[1])))
k.public_key().verify(base64.urlsafe_b64decode(pad(jwt[2])), (jwt[0] + "." + jwt[1]).encode(), padding.PKCS1v15(), hashes.SHA256())
check(form["grant_type"][0] == "urn:ietf:params:oauth:grant-type:jwt-bearer" and claims["scope"] == P.FCM_SCOPE and claims["aud"] == "https://oauth2.googleapis.com/token"
      and claims["exp"] - claims["iat"] == 3600, "JWT claims + signature")
json.dump({"project_id": "x", "private_key": pem, "client_email": "e", "token_uri": "https://evil.example/token"}, open(keyf, "w"))
P._FCM["key"] = None; os.utime(keyf, (time.time() + 5, time.time() + 5))
check(P._fcm_key() is None, "token address other than Google's refused")
json.dump({"type": "service_account", "project_id": "luke-test", "private_key": pem, "client_email": "x@y", "token_uri": "https://oauth2.googleapis.com/token"}, open(keyf, "w"))
os.utime(keyf, (time.time() + 10, time.time() + 10)); P._FCM["key"] = None
P._DB["devices"][0]["prefs"]["needs_you"] = True
P._queue_push("needs_you", dict(it, seq=9, body="the question"))
for _ in range(50):
    if seen.get("msg"):
        break
    time.sleep(0.1)
time.sleep(0.3)
check(seen.get("msg", {}).get("message", {}).get("data", {}).get("body") == "the question" and seen["auth"] == "Bearer ya29.TESTACCESS"
      and "projects/luke-test/messages:send" in seen["urls"][-1], "push sent through HTTP v1")
check(not [d for d in P._DB["devices"] if d["device_id"] == did][0]["fcm"], "UNREGISTERED clears the token")

# ------------------------------------------------------------------ 4b. a body nobody read never becomes the next request (2026-12-21, S1)
# The proxy may put another phone's request on the same connection. An early answer that left its body unread had that
# body read as the start of the next request: here "unpair", carried out with the next phone's own token.
PRE = b"POST /phone/unpair HTTP/1.1\r\nX-Pad: "


def rawreq(m, path, body=b"", token="", extra="", cl=True):
    return (f"{m} {path} HTTP/1.1\r\nHost: x\r\n" + (f"Content-Length: {len(body)}\r\n" if cl and body else "")
            + (f"Authorization: Bearer {token}\r\n" if token else "") + extra + "\r\n").encode() + body


def rd(s):
    b = b""
    while b"\r\n\r\n" not in b:
        d = s.recv(65536)
        if not d:
            return 0, b""
        b += d
    h, body = b.split(b"\r\n\r\n", 1)
    n = int(h.lower().split(b"content-length:")[1].split(b"\r\n")[0])
    while len(body) < n:
        d = s.recv(65536)
        if not d:
            break
        body += d
    return int(h.split()[1]), body


def twice(first):
    """`first`, then another phone's hello on the same connection -> (first's status, its body, the hello's status or 0)."""
    s = socket.create_connection(("127.0.0.1", 18755), 5)
    s.settimeout(5)
    try:
        s.sendall(first)
        st, body = rd(s)
        try:
            s.sendall(rawreq("GET", "/phone/hello", token=tok))
            nxt = rd(s)[0]
        except OSError:
            nxt = 0
        return st, body, nxt
    finally:
        s.close()


removed, real_remove = [], P.remove_device
P.remove_device = lambda did_, why="": removed.append(did_) or True
allow, deny = P.rate_ok, set()
P.rate_ok = lambda key, bucket, *a: bucket not in deny
CK = "Transfer-Encoding: chunked\r\n"
for name, first, no, want in (
        ("no token", rawreq("POST", "/phone/chat", PRE), (), 401),
        ("unknown /phone path", rawreq("POST", "/phone/nope", PRE), (), 404),
        ("outside /phone", rawreq("POST", "/zzz", PRE), (), 404),
        ("pair, limited", rawreq("POST", "/phone/pair", PRE), ("pair",), 429),
        ("voice, limited", rawreq("POST", "/phone/voice", PRE, tok), ("voice",), 429),
        ("upload, limited", rawreq("POST", "/phone/session/upload", PRE, tok), ("send",), 429),
        ("hello with a body", rawreq("GET", "/phone/hello", PRE), (), 200),
        ("web app with a body", rawreq("GET", "/phone/app/", PRE), (), 200),
        ("web app limited, with a body", rawreq("GET", "/phone/app/", PRE), ("static",), 429),
        ("board with a body, no token", rawreq("GET", "/phone/board", PRE), (), 401),
        ("board with a body, paired", rawreq("GET", "/phone/board", PRE, tok), (), 200),
        ("unknown GET with a body", rawreq("GET", "/phone/nope", PRE), (), 404),
        ("another site", rawreq("POST", "/phone/chat", PRE, extra="Origin: https://evil.example\r\n"), (), 403),
        ("too large", rawreq("POST", "/phone/chat", PRE + b"x" * 9000, tok), (), 413),
        ("chunked", rawreq("POST", "/phone/chat", b"24\r\n" + PRE + b"\r\n0\r\n\r\n", tok, CK, False), (), 413),
        ("chunked, no token", rawreq("POST", "/phone/chat", b"24\r\n" + PRE + b"\r\n0\r\n\r\n", "", CK, False), (), 401),
        ("gzip, chunked", rawreq("POST", "/phone/chat", PRE, tok, "Transfer-Encoding: gzip, chunked\r\n", False), (), 413)):
    deny.clear(); deny.update(no); removed.clear()
    st, body, nxt = twice(first)
    deny.clear()
    check(st == want and nxt == 0 and not removed, f"unread body, {name}: answered {st}, then closed (next {nxt}, unpaired {removed})")
st, body, nxt = twice(rawreq("POST", "/phone/chat", b"y" * 50000))
check(st == 401 and b"not paired" in body, "a 401 to a 50 KB body can still be read")
t0 = time.time()
st, body, _n = twice(b"POST /phone/chat HTTP/1.1\r\nHost: x\r\nContent-Length: 4000\r\n\r\nabc")
check(st == 401 and time.time() - t0 < 4, "a body that never comes does not hold the listener")
P.rate_ok = allow
for name, first, want in (("GET", rawreq("GET", "/phone/board", token=tok), 200), ("GET, no token", rawreq("GET", "/phone/board"), 401),
                          ("POST whose body was read", rawreq("POST", "/phone/prefs", b"{}", tok), 200),
                          ("a refused POST whose body was read", rawreq("POST", "/phone/reply", b"{}", tok), 404),
                          ("POST with no body, no token", rawreq("POST", "/phone/chat", extra="Content-Length: 0\r\n"), 401)):
    st, body, nxt = twice(first)
    check(st == want and nxt == 200, f"the connection is kept: {name} ({st}, {nxt})")
P.remove_device = real_remove
P._RATE.clear()

# ------------------------------------------------------------------ 4c. a reply from an app that sends no ask_id (2026-12-21, F1)
CALLS["send"].clear()
was = dict(ROWS[0])
s, r = call("GET", "board", tok=tok)
ROWS[0].update(ask_id="NEWQ", questions=["Shall I delete the archive?"])
s, r = call("POST", "reply", {"project_id": ROWS[0]["id"], "text": "Yes"}, tok)
check(s == 409 and r["error"] == "stale" and r["message"] == "That question has changed. Look at it again before you answer." and not CALLS["send"],
      f"the question it last showed has changed: refused ({s} {r})")
s, r = call("GET", "board", tok=tok)
s, r = call("POST", "reply", {"project_id": ROWS[0]["id"], "text": "Yes"}, tok)
check(s == 200 and CALLS["send"], f"shown the new one: taken ({s} {r})")
ROWS[0].clear(); ROWS[0].update(was)
CALLS["send"].clear()

# ------------------------------------------------------------------ 5. pairing lockout, rate limits, revoke
code = P.make_code()["code"]
wrong = [c for c in ("000001", "000002", "000003", "000004", "000005", "000006") if c != code][:5]
res = [call("POST", "pair", {"code": c})[0] for c in wrong]
check(res == [403, 403, 403, 403, 429], f"lockout {res}")
check(call("POST", "pair", {"code": code})[0] in (410, 429), "right code after lockout refused")
check(not P.pair_state()["active"], "code destroyed")
res = [call("POST", "pair", {"code": "999999"})[0] for _ in range(6)]
check(429 in res, f"pair attempts per address limited {res}")
P._RATE.clear()
res = [call("POST", "fcm_token", {"token": "abc"}, tok2)[0] for _ in range(11)]
check(res[:10] == [200] * 10 and res[10] == 429, "small routes 10/min")
P._RATE.clear()
check(P.remove_device(did2) and call("GET", "board", tok=tok2)[0] == 401, "revoke -> 401")
check(call("POST", "unpair", {}, tok)[0] == 200 and call("GET", "board", tok=tok)[0] == 401, "unpair")
db = json.load(open(os.environ["LUKE_PHONE_FILE"]))
check(db["devices"] == [] and tok not in json.dumps(db), "device file: no devices, no token")

# ------------------------------------------------------------------ 6. the log, the bind
logtxt = open(LOGF, encoding="utf-8").read()
check(tok not in logtxt and tok2 not in logtxt and code not in logtxt.replace("code made", "") and "Yes." not in logtxt
      and "what needs me" not in logtxt and "go ahead" not in logtxt and "abcdefghij123" not in logtxt and "ya29" not in logtxt, "log: no tokens, codes, text")
check("/phone/board 200" in logtxt and did in logtxt, "log: one line per request")
check(P._STATE["srv"].server_address[0] == "127.0.0.1", "bound to loopback")
lan = [a[4][0] for a in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET) if not a[4][0].startswith("127.")]
refused = 0
for ip in lan:
    try:
        socket.create_connection((ip, 18755), timeout=1).close()
    except OSError:
        refused += 1
check(refused == len(lan), f"not reachable on {lan}")
print(f"{ok} passed, {len(fails)} failed" + (": " + "; ".join(fails) if fails else ""))
sys.exit(1 if fails else 0)
