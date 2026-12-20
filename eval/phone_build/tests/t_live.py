"""The phone API through the real, running Luke (8750 + 8755). Pairs a test device, checks the contract, a real Claude
turn, a real voice turn, the voice, and (with --session) a prepare -> send into a SCRATCH session that this script
opens in Luke's session host and closes again. Ends unpaired. Never touches a real project.
    server-venv\\Scripts\\python.exe t_live.py [--session]
"""
import io
import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import wave

import numpy as np

B = "http://127.0.0.1:8755/phone/"
L = "http://127.0.0.1:8750"
SCRATCH = r"D:\LUKE\eval\phone_build\scratch\Lark Field"
ok, fails = 0, []


def check(c, what):
    global ok
    if c:
        ok += 1
        print("ok  ", what)
    else:
        fails.append(what)
        print("FAIL", what)


def req(url, m="GET", body=None, hdr=None, raw=None, ct="application/json", timeout=60):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    r = urllib.request.Request(url, data=data, method=m)
    if data is not None:
        r.add_header("Content-Type", ct)
    for k, v in (hdr or {}).items():
        r.add_header(k, v)
    try:
        with urllib.request.urlopen(r, timeout=timeout) as resp:
            b = resp.read()
            return resp.status, (json.loads(b) if b and resp.headers.get_content_type() == "application/json" else b)
    except urllib.error.HTTPError as e:
        b = e.read()
        try:
            return e.code, (json.loads(b) if b else b)
        except ValueError:
            return e.code, b


KEY = req(L + "/term/key")[1]["key"]


def page(path, body=None):
    return req(L + path, "POST" if body is not None else "GET", body, {"X-Luke-Key": KEY})[1]


def phone(path, m="GET", body=None, tok=None, raw=None, ct="application/json", hdr=None):
    h = dict(hdr or {})
    if tok:
        h["Authorization"] = "Bearer " + tok
    return req(B + path, m, body, h, raw, ct)


def turn(tok, t, limit=120):
    txt, got, r = "", 0, None
    end = time.time() + limit
    while time.time() < end:
        s, r = phone(f"turn?id={t}&after={got}", tok=tok)
        txt += r["text"]
        got = r["length"] or got
        if r["state"] in ("done", "error"):
            break
        time.sleep(0.4)
    return txt, r


# ---------------------------------------------------------------- the listener
check(phone("hello")[1] == {"name": "LUKE", "api": 1, "paired": False}, "hello")
check(phone("board")[0] == 401, "board needs a token")
check(req("http://127.0.0.1:8755/board")[0] == 404 and req("http://127.0.0.1:8755/")[0] == 404 and req("http://127.0.0.1:8755/v1/models")[0] == 404,
      "8755: nothing outside /phone/")
check(req(L + "/phone/hello")[0] == 404, "8750 does not answer /phone/")
check(phone("hello", hdr={"Origin": "http://127.0.0.1:8750"})[0] == 403, "Origin refused")
check(req(L + "/phonelink/state", hdr={"Origin": "http://evil.example", "X-Luke-Key": KEY})[0] == 403, "page routes: other origin refused")
check(req(L + "/phonelink/code", "POST", {})[0] == 403, "page routes: no key refused")
ns = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True).stdout
listen = [ln.split()[1] for ln in ns.splitlines() if ":8755 " in ln and "LISTENING" in ln]
check(listen == ["127.0.0.1:8755"], f"listens on {listen} only")
lan = [a[4][0] for a in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET) if not a[4][0].startswith("127.")]
refused = 0
for ip in lan:
    try:
        socket.create_connection((ip, 8755), timeout=1).close()
    except OSError:
        refused += 1
check(refused == len(lan), f"not reachable on this PC's other addresses ({len(lan)})")

# ---------------------------------------------------------------- pairing
code = page("/phonelink/code", {})["code"]
st = page("/phonelink/state")
check(st["pair"]["active"] and st["pair"]["code"] == code and 290 <= st["pair"]["expires_in"] <= 300, "code shown to the page, 5 minutes")
s, r = phone("pair", "POST", {"code": code, "device_name": "live test", "app_version": "test"})
check(s == 200, "paired")
tok, did = r["token"], r["device_id"]
st = page("/phonelink/state")
check(any(d["device_id"] == did for d in st["devices"]) and not st["pair"]["active"] and st["pair"]["last"]["name"] == "live test", "page lists it")
db = open(r"D:\LUKE\interface\luke_phone.json", encoding="utf-8").read()
check(tok not in db and did in db, "device file keeps the hash only")

# ---------------------------------------------------------------- board, feed
s, b = phone("board", tok=tok)
rows = b["projects"]
check(s == 200 and all(set(p) >= {"id", "name", "folder", "state", "can_send", "send_note", "questions", "ask_id"} for p in rows), f"board ({len(rows)} rows)")
check(all("sid" not in p and "chan_id" not in p and "\\" not in p["folder"] and ":" not in p["folder"] for p in rows), "board: no ids, no paths")
check(all(not p["can_send"] for p in rows if p["wait"]), "board: no wait is sendable")
prof = ""
for f in os.listdir(r"D:\LUKE"):
    if "Assistant Profile" in f:
        prof = open(os.path.join(r"D:\LUKE", f), encoding="utf-8-sig").read()[:2000]
check(not prof or prof[200:400] not in json.dumps(b), "board: no profile text")
s, f = phone("feed?since=0", tok=tok)
check(s == 200 and "seq" in f, "feed")

# ---------------------------------------------------------------- a real turn through Claude, no action
s, r = phone("chat", "POST", {"text": "Reply with just the word ready, nothing else."}, tok)
check(s == 202, "chat accepted")
txt, r = turn(tok, r["turn"])
check(r["state"] == "done" and "ready" in txt.lower(), f"Claude answered: {txt[:60]!r}")
t_ok = r["turn"]
s, w = phone(f"speak?turn={t_ok}", tok=tok)
check(s == 200 and w[:4] == b"RIFF", f"speak: {len(w) if isinstance(w, bytes) else w} bytes of WAV")
s, r = phone("chat", "POST", {"text": "Switch to deep mode and go to sleep."}, tok)
txt, r = turn(tok, r["turn"])
mode = req(L + "/stats")[1]["model"]["mode"]
check(r["state"] == "done" and mode == "claude" and r["offer"] is None, f"mode left alone ({mode}); reply {txt[:90]!r}")
f = phone("feed?since=0", tok=tok)[1]
check(any(i["kind"] == "you" and i.get("via") == "phone" for i in f["items"]) and any(i["kind"] == "luke" for i in f["items"]), "turns in the feed")
pf = page("/phonelink/feed?since=0")
check(any(i["kind"] == "you" for i in pf["items"]), "the page gets the phone's lines")

# ---------------------------------------------------------------- a real recording through Luke's recogniser
s, wav = req(L + "/speak", "POST", {"text": "Luke, what needs me right now?", "voice": "en_GB-alan-medium"})
with wave.open(io.BytesIO(wav)) as w:
    sr, x = w.getframerate(), np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32)
y = np.interp(np.arange(0, len(x) * 16000 / sr) * sr / 16000, np.arange(len(x)), x)
y = np.concatenate([np.zeros(4000), y, np.zeros(6000)]).astype(np.int16)
buf = io.BytesIO()
with wave.open(buf, "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(y.tobytes())
s, r = phone("voice?speak=0", "POST", tok=tok, raw=buf.getvalue(), ct="audio/wav")
check(s == 200 and "need" in (r.get("heard") or "").lower() and r["turn"], f"voice heard {r.get('heard')!r}")
if r.get("turn"):
    txt, r2 = turn(tok, r["turn"])
    check(r2["state"] == "done" and txt, f"voice turn answered ({len(txt)} chars)")

# ---------------------------------------------------------------- a send into a scratch session (opened and closed here)
hid = None
if "--session" in sys.argv:
    os.makedirs(os.path.join(SCRATCH, ".claude"), exist_ok=True)
    with open(os.path.join(SCRATCH, ".claude", "settings.local.json"), "w") as fh:
        json.dump({"permissions": {"defaultMode": "default"}, "model": "haiku"}, fh)
    o = page("/term/open", {"folder": SCRATCH, "fresh": True})
    check(o.get("ok"), f"scratch session opened ({o.get('mode')})")
    hid = o.get("id")

    def hstate():
        for r in page("/term/state")["sessions"]:
            if r["id"] == hid:
                return r
        return {}
    end = time.time() + 90
    while time.time() < end and hstate().get("state") != "input":
        time.sleep(1)
    check(hstate().get("state") == "input", "scratch session at its input box")
    page("/term/send", {"id": hid, "text": "Reply with just the word ready."})
    row = None
    end = time.time() + 120
    while time.time() < end:
        time.sleep(2)
        rows = phone("board", tok=tok)[1]["projects"]
        row = next((p for p in rows if p["folder"] == "Lark Field"), None)
        if row and row["can_send"]:
            break
    check(row and row["can_send"] and row["linked"], f"scratch row sendable: {row and (row['state'], row['send_note'])}")
    if row and row["can_send"]:
        s, p = phone("send/prepare", "POST", {"project_id": row["id"], "ask_id": row["ask_id"], "text": "Reply with just the word phone."}, tok)
        check(s == 200 and p["target"]["folder"] == "Lark Field", "prepare")
        s, r = phone("send", "POST", {"confirm_id": p["confirm_id"], "text": "Reply with just the word phone!"}, tok)
        check(s == 409 and r["error"] == "mismatch", "changed text refused")
        s, p = phone("send/prepare", "POST", {"project_id": row["id"], "text": "Reply with just the word phone."}, tok)
        s, r = phone("send", "POST", {"confirm_id": p["confirm_id"], "text": "Reply with just the word phone."}, tok)
        check(s == 200 and r["ok"], f"sent {r}")
        s, r = phone("send", "POST", {"confirm_id": p["confirm_id"], "text": "Reply with just the word phone."}, tok)
        check(s == 409 and r["error"] == "used", "same confirm_id refused")
        seen = False
        end = time.time() + 60
        while time.time() < end and not seen:
            time.sleep(2)
            scr = req(L + "/term/state", hdr={"X-Luke-Key": KEY})[1]
            proj = os.path.expanduser(r"~\.claude\projects")
            for d in os.listdir(proj):
                if d.lower().endswith("lark-field"):
                    for fn in os.listdir(os.path.join(proj, d)):
                        if fn.endswith(".jsonl"):
                            t = open(os.path.join(proj, d, fn), encoding="utf-8").read()
                            seen = "Reply with just the word phone." in t and t.lower().count('"phone') >= 1
        check(seen, "the message is in the scratch session's transcript")
        f = phone("feed?since=0", tok=tok)[1]
        check(any(i.get("event") == "sent" and i.get("name") == "Lark Field" for i in f["items"]), "sent event in the feed")

# ---------------------------------------------------------------- unpair
check(phone("unpair", "POST", {}, tok)[0] == 200 and phone("board", tok=tok)[0] == 401, "unpaired")
check(not any(d["device_id"] == did for d in page("/phonelink/state")["devices"]), "gone from the page's list")
if hid:
    print("scratch session left open for the emulator run:", hid)
log = open(r"D:\LUKE\interface\logs\phone.log", encoding="utf-8").read()
check(tok not in log and code not in log and "word phone" not in log and "ready" not in log.lower().replace("already", ""), "log: no token, code or text")
print(f"{ok} passed, {len(fails)} failed" + (": " + "; ".join(fails) if fails else ""))
