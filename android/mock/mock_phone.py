"""Stand-in for Luke's /phone/ API (API.md), standard library only. For testing the Android app.

    python mock_phone.py [--port 8765] [--host 127.0.0.1] [--code 123456] [--tick 0]

The pairing code is printed at start (or fixed with --code). From the Android emulator the PC is http://10.0.2.2:8765.
--tick N adds a stand-in event to the feed every N seconds (0 = off). Nothing here touches Luke or port 8750.
"""
import argparse
import hashlib
import io
import json
import math
import secrets
import struct
import threading
import time
import wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

LOCK = threading.Condition()
STATE = {
    "code": None, "code_t": 0.0, "code_bad": 0,
    "devices": {},          # sha256(token) -> {device_id, name, fcm, prefs}
    "feed": [], "seq": 0,
    "turns": {},            # id -> {text, start, state, offer, device}
    "confirms": {},         # id -> {device, project_id, text, t, used}
    "rate": {},             # (key, bucket) -> [times]
    "log": [],              # what a real server would log (no text, no tokens)
}
CODE_TTL = 300
CONFIRM_TTL = 120

NOW = time.time()
STALE = {"error": "stale", "message": "That question has changed. Look at it again before you answer."}
PROJECTS = [
    {"id": "a1b2c3d4", "name": "Yarrow Panel", "folder": "Yarrow Panel", "state": "needs_you", "wait": "", "wait_sure": False,
     "wants": "", "age_s": 1920, "wait_s": 0,
     "purpose": "Checking the Yarrow Panel controller module and its two board variants.",
     "standing": "Both versions pass every check; four small fixes are proposed.",
     "questions": ["Do you approve the four fixes, so it can make them and rebuild both versions?"],
     "ask_id": "9f2e01aa", "linked": True, "finished": None},
    {"id": "b7c8d9e0", "name": "OspreyBayModels", "folder": "OspreyBayModels", "state": "needs_you", "wait": "",
     "wait_sure": False, "wants": "", "age_s": 240, "wait_s": 0,
     "purpose": "Improving Luke's interface: session fixes, Enter-to-start.",
     "standing": "The three designs are ready for a choice.",
     "questions": ["Should the chosen design be shown to you before it is applied?",
                   "Which direction do you prefer: Signal, Plate or Lattice?",
                   "May it replace the current stylesheet in one step, keeping a backup?"],
     "ask_id": "1c4d77b2", "linked": False, "finished": None},
    {"id": "c3d4e5f6", "name": "The Anchored", "folder": "The Anchored", "state": "needs_you", "wait": "permission",
     "wait_sure": True, "wants": "npm run build -- --release", "age_s": 38, "wait_s": 38,
     "purpose": "Preparing the release build.", "standing": "Waiting for permission to run the release build.",
     "questions": ["Claude needs your permission to run npm run build -- --release"],
     "ask_id": "77aa0f19", "linked": True, "finished": None},
    {"id": "d4e5f6a7", "name": "Night Desk", "folder": "Night Desk", "state": "running", "wait": "", "wait_sure": False,
     "wants": "", "age_s": 12, "wait_s": 0, "purpose": "Building the serif page variant.",
     "standing": "Still building; two of five panels are done.", "questions": [], "ask_id": "", "linked": True,
     "finished": None},
    {"id": "e5f6a7b8", "name": "Parts Ledger", "folder": "Parts Ledger", "state": "done", "wait": "", "wait_sure": False,
     "wants": "", "age_s": 600, "wait_s": 0, "purpose": "Importing the parts list from the supplier sheet.",
     "standing": "Finished: 214 parts imported, 3 duplicates merged.", "questions": [], "ask_id": "", "linked": False,
     "finished": {"ran_s": 840, "age_s": 600}},
    {"id": "f6a7b8c9", "name": "Voice Bench", "folder": "Voice Bench", "state": "stalled", "wait": "", "wait_sure": False,
     "wants": "", "age_s": 5400, "wait_s": 0, "purpose": "Comparing voices on Luke's lines.",
     "standing": "Stopped by the usage limit.", "questions": [], "ask_id": "", "linked": False, "finished": None},
]


def _can_send(p):
    if p["wait"] == "permission":
        return False, "Waiting for permission: allow it at the PC."
    if p["wait"] == "window":
        return False, "It is asking in its own window: answer it there."
    if not p["linked"]:
        return False, "Not linked to Luke: answer it in its window on the PC."
    return True, ""


def board_rows():
    out = []
    for p in PROJECTS:
        ok, why = _can_send(p)
        out.append(dict(p, can_send=ok, send_note=why))
    return out


def add_feed(item):
    with LOCK:
        STATE["seq"] += 1
        item = dict(item, seq=STATE["seq"], t=round(time.time(), 1))
        STATE["feed"].append(item)
        STATE["feed"] = STATE["feed"][-500:]
        LOCK.notify_all()
    return item


def log(dev, what):
    STATE["log"].append(f"{time.strftime('%H:%M:%S')} {dev} {what}")
    print("log:", STATE["log"][-1], flush=True)


def rate_ok(key, bucket, n, per=60.0):
    now = time.time()
    with LOCK:
        q = [t for t in STATE["rate"].get((key, bucket), []) if now - t < per]
        if len(q) >= n:
            STATE["rate"][(key, bucket)] = q
            return False
        q.append(now)
        STATE["rate"][(key, bucket)] = q
    return True


def new_code():
    STATE["code"] = f"{secrets.randbelow(1000000):06d}"
    STATE["code_t"] = time.time()
    STATE["code_bad"] = 0
    print(f"\n  PAIRING CODE: {STATE['code']}  (valid {CODE_TTL // 60} minutes)\n", flush=True)


REPLIES = {
    "need": "Two things are waiting on you: Yarrow Panel wants your approval for four fixes, and OspreyBayModels has three "
            "questions about the new look. The Anchored is waiting for permission to run its release build; that has to "
            "be allowed at the PC.",
    "status": "Night Desk is still building, Parts Ledger finished ten minutes ago, and Voice Bench stopped at the usage limit.",
    "default": "I'm here, sir. Everything on the board is as it was a minute ago. Ask me what needs you, or tell a project something.",
}


def reply_for(text):
    low = text.lower()
    offer = None
    if low.startswith("tell "):
        for p in PROJECTS:
            if p["name"].lower() in low:
                msg = text[low.index(p["name"].lower()) + len(p["name"]):].strip(" ,:")
                for lead in ("to ", "that "):
                    if msg.lower().startswith(lead):
                        msg = msg[len(lead):]
                offer = {"project_id": p["id"], "name": p["name"], "text": msg or "go ahead"}
                return f"To {p['name']}: “{offer['text']}”. Confirm it on your phone to send.", offer
    if "need" in low or "waiting" in low:
        return REPLIES["need"], None
    if "status" in low or "how" in low or "board" in low:
        return REPLIES["status"], None
    return REPLIES["default"], None


def wav_tone(seconds=0.6, hz=440):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
        frames = b"".join(struct.pack("<h", int(6000 * math.sin(2 * math.pi * hz * i / 16000)))
                          for i in range(int(16000 * seconds)))
        w.writeframes(frames)
    return buf.getvalue()


class H(BaseHTTPRequestHandler):
    server_version = "LukePhoneMock/1"
    protocol_version = "HTTP/1.1"   # every answer has Content-Length

    def log_message(self, fmt, *a):
        pass

    def _out(self, code, obj=None, ctype="application/json; charset=utf-8", raw=None):
        body = raw if raw is not None else (b"" if obj is None else json.dumps(obj).encode())
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        dev = getattr(self, "_dev", None)
        log(dev["device_id"] if dev else "-", f"{self.command} {urlparse(self.path).path} {code} {len(body)}B")

    def _body(self, limit=8192):
        n = int(self.headers.get("Content-Length") or 0)
        if n > limit:
            return None
        return self.rfile.read(n) if n else b""

    def _json_body(self):
        b = self._body()
        if b is None:
            return None
        try:
            v = json.loads(b or b"{}")
            return v if isinstance(v, dict) else {}
        except ValueError:
            return {}

    def _auth(self):
        h = self.headers.get("Authorization") or ""
        if not h.startswith("Bearer "):
            return None
        return STATE["devices"].get(hashlib.sha256(h[7:].strip().encode()).hexdigest())

    def _gate(self):
        if self.headers.get("Origin"):
            self._out(403, {"error": "origin"}); return False
        p = urlparse(self.path).path
        if not p.startswith("/phone/"):
            self._out(404, raw=b"", ctype="text/plain"); return False
        return True

    # ------------------------------------------------------------------ GET
    def do_GET(self):
        if not self._gate():
            return
        u = urlparse(self.path)
        q = parse_qs(u.query)
        self._dev = self._auth()
        if u.path == "/phone/hello":
            return self._out(200, {"name": "LUKE", "api": 1, "paired": bool(self._dev)})
        if not self._dev:
            return self._out(401, {"error": "unpaired"})
        if not rate_ok(self._dev["device_id"], "read", 240):
            return self._out(429, {"error": "slow_down", "retry_s": 5})
        if u.path == "/phone/board":
            return self._out(200, {"updated": time.time(), "projects": board_rows()})
        if u.path == "/phone/feed":
            since = int((q.get("since") or ["0"])[0] or 0)
            wait = min(25, max(0, int((q.get("wait") or ["0"])[0] or 0)))
            end = time.time() + wait
            with LOCK:
                while wait and STATE["seq"] <= since and time.time() < end:
                    LOCK.wait(end - time.time())
                items = [i for i in STATE["feed"] if i["seq"] > since] if since else STATE["feed"][-50:]
                return self._out(200, {"seq": STATE["seq"], "items": items})
        if u.path == "/phone/turn":
            tid = (q.get("id") or [""])[0]
            after = int((q.get("after") or ["0"])[0] or 0)
            t = STATE["turns"].get(tid)
            if not t or t["device"] != self._dev["device_id"]:
                return self._out(404, {"error": "unknown_turn"})
            el = time.time() - t["start"]
            full = t["text"]
            if el < 0.8:
                return self._out(200, {"turn": tid, "state": "thinking", "text": "", "length": 0, "error": "", "offer": None})
            shown = min(len(full), int((el - 0.8) * 120))
            done = shown >= len(full)
            if done and not t.get("logged"):
                t["logged"] = True
                add_feed({"kind": "luke", "text": full, "turn": tid})
            return self._out(200, {"turn": tid, "state": "done" if done else "writing", "text": full[after:shown],
                                   "length": shown, "error": "", "offer": t["offer"] if done else None})
        if u.path == "/phone/speak":
            if not rate_ok(self._dev["device_id"], "speak", 20):
                return self._out(429, {"error": "slow_down", "retry_s": 10})
            tid = (q.get("turn") or [""])[0]
            if tid not in STATE["turns"]:
                return self._out(404, {"error": "unknown_turn"})
            return self._out(200, raw=wav_tone(), ctype="audio/wav")
        if u.path == "/phone/prefs":
            return self._out(200, self._dev["prefs"])
        return self._out(404, raw=b"", ctype="text/plain")

    # ------------------------------------------------------------------ POST
    def do_POST(self):
        if urlparse(self.path).path == "/mock/event" and self.client_address[0] == "127.0.0.1" and not self.headers.get("Origin"):
            # Test hook, not part of the API: put one item in the feed, e.g. {"kind":"event","event":"needs_you",...}
            d = self._json_body() or {}
            return self._out(200, add_feed({k: v for k, v in d.items() if k in ("kind", "event", "project_id", "name", "text", "ask_id")}))
        if not self._gate():
            return
        u = urlparse(self.path)
        self._dev = self._auth()
        if u.path == "/phone/pair":
            peer = self.client_address[0]
            if not rate_ok(peer, "pair", 10, 600):
                return self._out(429, {"error": "locked"})
            d = self._json_body()
            if d is None:
                return self._out(413, {"error": "too_large"})
            if not STATE["code"] or time.time() - STATE["code_t"] > CODE_TTL:
                return self._out(410, {"error": "no_code"})
            if not secrets.compare_digest(str(d.get("code") or ""), STATE["code"]):
                STATE["code_bad"] += 1
                log("-", f"pair: wrong code ({STATE['code_bad']})")
                if STATE["code_bad"] >= 5:
                    STATE["code"] = None
                    return self._out(429, {"error": "locked"})
                return self._out(403, {"error": "bad_code", "tries_left": 5 - STATE["code_bad"]})
            if not STATE.get("fixed"):
                STATE["code"] = None
            token = secrets.token_urlsafe(32)
            dev = {"device_id": "d_" + secrets.token_hex(4), "name": str(d.get("device_name") or "phone")[:60],
                   "fcm": "", "prefs": {"needs_you": True, "permission": True, "finished": True, "luke": False}}
            STATE["devices"][hashlib.sha256(token.encode()).hexdigest()] = dev
            log(dev["device_id"], f"paired as {dev['name']}")
            return self._out(200, {"token": token, "device_id": dev["device_id"], "server_name": "LUKE", "api": 1})
        if not self._dev:
            return self._out(401, {"error": "unpaired"})
        did = self._dev["device_id"]
        if u.path == "/phone/voice":
            if not rate_ok(did, "voice", 10):
                return self._out(429, {"error": "slow_down", "retry_s": 10})
            b = self._body(1024 * 1024)
            if b is None:
                return self._out(413, {"error": "too_large"})
            if len(b) < 44 or b[:4] != b"RIFF":
                return self._out(200, {"heard": "", "turn": None})
            heard = "what needs me"
            return self._out(200, {"heard": heard, "turn": self._start_turn(heard)})
        d = self._json_body()
        if d is None:
            return self._out(413, {"error": "too_large"})
        if u.path == "/phone/chat":
            if not rate_ok(did, "chat", 20):
                return self._out(429, {"error": "slow_down", "retry_s": 10})
            text = str(d.get("text") or "").strip()[:2000]
            if not text:
                return self._out(400, {"error": "empty"})
            return self._out(202, {"turn": self._start_turn(text)})
        if u.path == "/phone/send/prepare":
            if not rate_ok(did, "prepare", 20):
                return self._out(429, {"error": "slow_down", "retry_s": 10})
            text = str(d.get("text") or "").strip()[:2000]
            p = next((p for p in PROJECTS if p["id"] == d.get("project_id")), None)
            if not text:
                return self._out(400, {"error": "empty", "message": "There is nothing to send."})
            if not p:
                return self._out(404, {"error": "unknown_project", "message": "That project is not on the board."})
            if p["wait"] == "permission":
                return self._out(409, {"error": "permission_wait", "message": "Allow it at the PC."})
            ok, why = _can_send(p)
            if not ok:
                return self._out(409, {"error": "not_linked", "message": why})
            if d.get("ask_id") and p["ask_id"] and d["ask_id"] != p["ask_id"]:
                return self._out(409, STALE)
            cid = "c_" + secrets.token_hex(8)
            STATE["confirms"][cid] = {"device": did, "project_id": p["id"], "text": text, "t": time.time(), "used": False}
            return self._out(200, {"confirm_id": cid, "expires_in": CONFIRM_TTL,
                                   "target": {"project_id": p["id"], "name": p["name"], "folder": p["folder"],
                                              "question": p["questions"][0] if p["questions"] else ""},
                                   "text": text})
        if u.path == "/phone/send":
            if not rate_ok(did, "send", 10):
                return self._out(429, {"error": "slow_down", "retry_s": 10})
            c = STATE["confirms"].get(str(d.get("confirm_id") or ""))
            if not c or c["device"] != did:
                return self._out(410, {"error": "expired"})
            if c["used"]:
                return self._out(409, {"error": "used"})
            c["used"] = True
            if time.time() - c["t"] > CONFIRM_TTL:
                return self._out(410, {"error": "expired"})
            if d.get("text") != c["text"]:
                return self._out(409, {"error": "mismatch"})
            p = next(p for p in PROJECTS if p["id"] == c["project_id"])
            if p["wait"] == "permission":
                return self._out(409, {"error": "permission_wait"})
            log(did, f"send: {p['name']} {len(c['text'])} characters ok")
            add_feed({"kind": "event", "event": "sent", "project_id": p["id"], "name": p["name"],
                      "text": f"Sent from your phone to {p['name']}: “{c['text']}”"})
            if p["state"] == "needs_you":
                p["state"], p["questions"], p["ask_id"], p["standing"] = "running", [], "", "Working on your answer."
            return self._out(200, {"ok": True, "name": p["name"]})
        if u.path == "/phone/reply":                       # an answer to a project's question, with the question it was given to (1.3.1)
            p = next((p for p in PROJECTS if p["id"] == d.get("project_id")), None)
            text = " ".join(str(d.get("text") or "").split())[:2000]
            if not p:
                return self._out(404, {"error": "unknown_project", "message": "That project is not on the board."})
            if not text:
                return self._out(400, {"error": "empty", "message": "There is nothing to send."})
            if d.get("ask_id") and d["ask_id"] != p["ask_id"]:
                return self._out(409, STALE)
            if p["wait"] == "permission":                  # a typed reply never answers a prompt: it goes nowhere, and says so
                return self._out(409, {"error": "not_sent", "message": f"{p['name']} is showing a prompt: answer that first. Nothing was sent."})
            add_feed({"kind": "you", "text": f"To {p['name']}: {text}", "via": "phone"})
            if p["state"] == "needs_you":
                p["state"], p["questions"], p["ask_id"], p["standing"] = "running", [], "", "Working on your answer."
            return self._out(200, {"ok": True, "text": f"Done. I've passed that to {p['name']}."})
        if u.path == "/phone/away":                        # guard: is the check that holds risky commands there (1.3.1)
            on = bool(d.get("on"))
            return self._out(200, {"on": on, "t": time.time(), "stay_awake": bool(d.get("stay_awake")), "ok": True, "guard": False,
                                   "text": "Away mode is on, but the check that holds risky commands isn't set up on this PC." if on else "Away mode is off."})
        if u.path == "/phone/fcm_token":
            self._dev["fcm"] = str(d.get("token") or "")[:4096]
            log(did, f"fcm token ...{self._dev['fcm'][-6:]}")
            return self._out(200, {"ok": True})
        if u.path == "/phone/prefs":
            for k in ("needs_you", "permission", "finished", "luke"):
                if isinstance(d.get(k), bool):
                    self._dev["prefs"][k] = d[k]
            return self._out(200, self._dev["prefs"])
        if u.path == "/phone/unpair":
            STATE["devices"] = {k: v for k, v in STATE["devices"].items() if v is not self._dev}
            log(did, "unpaired")
            return self._out(200, {"ok": True})
        return self._out(404, raw=b"", ctype="text/plain")

    def _start_turn(self, text):
        add_feed({"kind": "you", "text": text, "via": "phone"})
        reply, offer = reply_for(text)
        tid = "t_" + secrets.token_hex(4)
        STATE["turns"][tid] = {"text": reply, "start": time.time(), "offer": offer, "device": self._dev["device_id"]}
        return tid


def ticker(every):
    lines = [
        {"kind": "event", "event": "finished", "project_id": "d4e5f6a7", "name": "Night Desk", "text": "Night Desk has finished."},
        {"kind": "event", "event": "needs_you", "project_id": "a1b2c3d4", "name": "Yarrow Panel",
         "text": "Yarrow Panel has a question: “Do you approve the four fixes?”", "ask_id": "9f2e01aa"},
        {"kind": "event", "event": "permission", "project_id": "c3d4e5f6", "name": "The Anchored",
         "text": "The Anchored is waiting for permission to run npm run build. Allow it at the PC."},
        {"kind": "luke", "text": "Good evening, sir. Nothing new on the board."},
    ]
    i = 0
    while True:
        time.sleep(every)
        add_feed(lines[i % len(lines)])
        i += 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--code", default="")
    ap.add_argument("--tick", type=float, default=0)
    a = ap.parse_args()
    if a.port in (8750, 8751, 8755, 8080):
        raise SystemExit("8750, 8751, 8755 and 8080 belong to Luke (page, session host, phone API, model); pick another")
    add_feed({"kind": "luke", "text": "Good evening, sir. Yarrow Panel and OspreyBayModels are waiting on you."})
    add_feed({"kind": "event", "event": "needs_you", "project_id": "a1b2c3d4", "name": "Yarrow Panel",
              "text": "Yarrow Panel has a question: “Do you approve the four fixes?”", "ask_id": "9f2e01aa"})
    add_feed({"kind": "event", "event": "permission", "project_id": "c3d4e5f6", "name": "The Anchored",
              "text": "The Anchored is waiting for permission to run its release build. Allow it at the PC."})
    if a.code:
        STATE["code"], STATE["code_t"], STATE["fixed"] = a.code, time.time() + 10 ** 7, True   # fixed: reusable, never expires (tests)
        print(f"  PAIRING CODE: {a.code} (fixed)", flush=True)
    else:
        new_code()
    if a.tick:
        threading.Thread(target=ticker, args=(a.tick,), daemon=True).start()
    srv = ThreadingHTTPServer((a.host, a.port), H)
    print(f"mock Luke phone API on http://{a.host}:{a.port}/phone/  (emulator: http://10.0.2.2:{a.port})", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
