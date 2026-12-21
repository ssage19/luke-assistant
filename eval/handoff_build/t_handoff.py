"""Hand-off between phone and desk (1.3), offline: POST /phone/handoff through the real phone listener
(webapp_build/standin.py, a port of its own), what /stats and the page's /phonelink/handoff routes see, taking it once,
the 30-minute expiry, the restart snapshot, removal with the last phone, and "Take this with me" (a feed line and a
push of kind handoff; the ping form carries no text). Nothing reaches the running Luke, a push service or the network.

    interface\\server-venv\\Scripts\\python.exe eval\\handoff_build\\t_handoff.py
"""
import http.client
import io
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "eval" / "webapp_build"))
import standin  # noqa: E402

PORT = 18776
F = standin.F
standin.CHANS.append({"id": "host:hy1", "name": "Heron Yard", "cwd": F + "\\Heron Yard", "hosted": True, "state": "input",
                      "session": "b7", "term": "hy1"})
P = standin.start(PORT)                                  # puts interface/ on sys.path too

import luke_phone_push  # noqa: E402
import luke_term  # noqa: E402
import luke_timeline  # noqa: E402
import luke_webpush  # noqa: E402

ok, fails = 0, []


def check(cond, what):
    global ok
    if cond:
        ok += 1
        print("ok   " + what)
    else:
        fails.append(what)
        print("FAIL " + what)


def call(method, path, body=None, token=None):
    c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=10)
    hdr = {"Content-Type": "application/json"}
    if token:
        hdr["Authorization"] = "Bearer " + token
    c.request(method, path, body=json.dumps(body) if body is not None else None, headers=hdr)
    r = c.getresponse()
    raw = r.read()
    try:
        return r.status, json.loads(raw or b"{}")
    except ValueError:
        return r.status, {}


# a stand-in page request for the /phonelink/ routes (the key check is luke_term's own, tested elsewhere)
OUT = []
luke_term.check = lambda h, path: True
luke_term._json = lambda h, body, code=200: OUT.append((code, body))


class FakeH:
    def __init__(self, body=None):
        raw = json.dumps(body or {}).encode()
        self.headers = {"Content-Type": "application/json", "Content-Length": str(len(raw))}
        self.rfile = io.BytesIO(raw)


def page(method, path, body=None):
    OUT.clear()
    if method == "GET":
        P.page_get(FakeH(), path, {})
    else:
        P.page_post(FakeH(body), path)
    return OUT[-1] if OUT else (None, None)


PUSHED = []
real_queue = P._queue_push
P._queue_push = lambda kind, it: PUSHED.append((kind, dict(it)))

# ------------------------------------------------------------------ pairing
st, b = call("POST", "/phone/pair", {"code": P.make_code()["code"], "device_name": "Robin's phone"})
TOK = b.get("token")
check(st == 200 and TOK, "paired a stand-in phone")
check(P.stats_part().get("handoff") == 0, "/stats phone.handoff is 0 with nothing waiting")
check(P.PREFS_DEFAULT.get("handoff") is True, "push pref handoff defaults to on")
st, b = call("GET", "/phone/prefs", token=TOK)
check(st == 200 and b.get("handoff") is True, "GET /phone/prefs lists handoff")

# ------------------------------------------------------------------ validation
st, b = call("POST", "/phone/handoff", {"to": "pc"})
check(st == 401, "unpaired: refused")
st, b = call("POST", "/phone/handoff", {"to": "pc", "session_id": "host:nope", "project_id": "zzzz"}, TOK)
check(st == 404 and b.get("error") == "not_found", f"unknown ids: 404 not_found ({st}, {b})")
st, b = call("POST", "/phone/handoff", {"to": "pc", "session_id": "ch1"}, TOK)
check(st == 404, "a linked window that is not Luke's own session: not a session to hand off")
st, b = call("POST", "/phone/handoff", {"to": "phone", "project_id": "b7c8d9e0"}, TOK)
check(st == 400, "a phone cannot hand off to the phone")
check(P.stats_part().get("handoff") == 0, "nothing waits after the refusals")

# a project only
st, b = call("POST", "/phone/handoff", {"to": "pc", "project_id": "a1b2c3d4"}, TOK)
check(st == 200 and b.get("ok") and isinstance(b.get("seq"), int), f"a board row by its id: accepted ({st}, {b})")
s1 = b.get("seq")
check(P.stats_part()["handoff"] == s1, "/stats phone.handoff carries its seq")
code, body = page("GET", "/phonelink/handoff")
h = body.get("handoff") or {}
check(code == 200 and h.get("to") == "pc" and h.get("name") == "Kestrel Forge" and h.get("session_id") == "" and h.get("project_id") == "a1b2c3d4",
      f"GET /phonelink/handoff gives it ({h})")
check(set(h) == set(P.HANDOFF_KEYS), "the record has exactly the contract's keys")

# a hosted session with a draft: control characters out, clipped to 2000
draft = "Please\x07 merge\x1b[31m it\u0085 now.\r\nThen tell me." + "x" * 2500
st, b = call("POST", "/phone/handoff", {"to": "pc", "session_id": "host:hy1", "draft": draft}, TOK)
check(st == 200 and b.get("seq") == s1 + 1, "a live hosted session: accepted, the seq moves on")
check(P.stats_part()["handoff"] == s1 + 1, "/stats phone.handoff moves to the newest")
h = page("GET", "/phonelink/handoff")[1]["handoff"]
d = h["draft"]
check(len(d) <= 2000, f"the draft is clipped to 2000 ({len(d)})")
check(not any(ord(ch) < 32 and ch not in "\n\t" for ch in d) and "\x1b" not in d and "\u0085" not in d and "\r" not in d,
      "control characters are taken out of the draft")
check(d.startswith("Please merge[31m it now.\nThen tell me."), f"the words are kept ({d[:40]!r})")
check(h["session_id"] == "host:hy1" and h["name"] == "Heron Yard" and h["project_id"] == "b7c8d9e0",
      f"session resolved with its project ({h['session_id']}, {h['name']}, {h['project_id']})")
check(h["device"] == b.get("device_id", h["device"]) and h["device"].startswith("d_"), "the record names the device")
acts = [e for e in luke_timeline.actions() if e.get("action") == "handoff"]
check(acts and acts[0].get("who") == "phone" and "Heron Yard" in acts[0].get("line", ""), "the record (ledger) has a handoff entry from the phone")

# ------------------------------------------------------------------ taking it
code, body = page("POST", "/phonelink/handoff/take", {"seq": s1})
check(code == 200 and body.get("ok") is False, "taking an older seq does nothing")
code, body = page("POST", "/phonelink/handoff/take", {"seq": True})
check(body.get("ok") is False, "a seq that is not a number is refused")
code, body = page("POST", "/phonelink/handoff/take", {"seq": s1 + 1})
check(body.get("ok") is True, "take with its seq: ok")
check(P.stats_part()["handoff"] == 0 and page("GET", "/phonelink/handoff")[1]["handoff"] is None, "taken: /stats is 0 and nothing waits")
code, body = page("POST", "/phonelink/handoff/take", {"seq": s1 + 1})
check(body.get("ok") is False, "taken once only")

# ------------------------------------------------------------------ expiry
st, b = call("POST", "/phone/handoff", {"to": "pc", "project_id": "a1b2c3d4", "draft": "later"}, TOK)
s3 = b.get("seq")
check(P.stats_part()["handoff"] == s3, "a new one waits")
P._HANDOFF["pc"]["t"] -= P.HANDOFF_S - 60
check(P.stats_part()["handoff"] == s3, "still there at 29 minutes")
P._HANDOFF["pc"]["t"] -= 120
check(P.stats_part()["handoff"] == 0 and P.handoff_pending() is None, "gone at 31 minutes")
check(page("POST", "/phonelink/handoff/take", {"seq": s3})[1]["ok"] is False, "an expired one cannot be taken")

# ------------------------------------------------------------------ restart
st, b = call("POST", "/phone/handoff", {"to": "pc", "session_id": "host:hy1", "draft": "carry this"}, TOK)
s4 = b.get("seq")
snap = json.loads(json.dumps(P._snapshot()))
check(snap.get("handoff", {}).get("pc", {}).get("seq") == s4, "the snapshot keeps the hand-off (key handoff)")
P._HANDOFF.update(n=0, pc=None, phone=None)
check(P.stats_part()["handoff"] == 0, "(a fresh start knows nothing)")
P._handoff_restore(snap["handoff"])
check(P.stats_part()["handoff"] == s4 and P.handoff_pending()["draft"] == "carry this", "after a restart it is waiting again, with its draft")
check(P._HANDOFF["n"] >= s4, "the seq counter carries on past the saved one")
old = json.loads(json.dumps(snap))
old["handoff"]["pc"]["t"] -= P.HANDOFF_S + 5
P._HANDOFF.update(n=0, pc=None, phone=None)
P._handoff_restore(old["handoff"])
check(P.stats_part()["handoff"] == 0, "an expired one is not taken back after a restart")
P._handoff_restore(snap["handoff"])
# through the real file: _restore() reads luke_phone_state.json beside the device file
path = P.DB_FILE.with_name("luke_phone_state.json")
P._STORE.enable(path)
P._STORE.flush()
check(path.exists() and json.loads(path.read_text(encoding="utf-8")).get("handoff", {}).get("pc", {}).get("seq") == s4,
      "written to luke_phone_state.json")
P._HANDOFF.update(n=0, pc=None, phone=None)
P._restore()
check(P.stats_part()["handoff"] == s4, "_restore() takes it back from the file")

# ------------------------------------------------------------------ to the phone
PUSHED.clear()
seq0 = P.feed_since(0)["seq"]
code, body = page("POST", "/phonelink/handoff", {"to": "phone", "session_id": "host:hy1"})
check(code == 200 and body.get("ok") and body.get("text") == "Sent to your phone.", f"Take this with me: ok ({code}, {body})")
items = [i for i in P.feed_since(seq0)["items"] if i.get("event") == "handoff"]
it = items[-1] if items else {}
check(it.get("kind") == "event" and it.get("to") == "phone" and it.get("session_id") == "host:hy1" and it.get("project_id") == "b7c8d9e0"
      and it.get("name") == "Heron Yard" and it.get("text") == "Continue Heron Yard on your phone.", f"feed event handoff ({it})")
check(P.page_feed(0)["items"] == [] or all(i.get("event") != "handoff" for i in P.page_feed(0)["items"]),
      "the event is not echoed to the PC page (phone=False)")
check(PUSHED and PUSHED[-1][0] == "handoff" and PUSHED[-1][1].get("session_id") == "host:hy1", "a push of kind handoff is queued")
check(P.stats_part()["handoff"] == s4, "the to-phone record does not replace the one waiting for the PC")
acts = [e for e in luke_timeline.actions() if e.get("action") == "handoff"]
check(acts and acts[0].get("who") == "pc" and "phone" in acts[0].get("line", ""), "the record has the PC's hand-off")
code, body = page("POST", "/phonelink/handoff", {"to": "phone", "session_id": "host:gone"})
check(code == 404 and body.get("ok") is False, "a session that is not open: 404")
code, body = page("POST", "/phonelink/handoff", {"to": "pc", "session_id": "host:hy1"})
check(code == 400, "the PC hands off to the phone only")

# the push bodies
fit = dict(it, seq=it.get("seq") or 1)
full = luke_phone_push.fcm_message("tok", "handoff", fit, "full")["message"]
check(full["data"]["title"] == "Continue on your phone" and full["data"]["session_id"] == "host:hy1"
      and "Heron Yard" in full["data"]["body"] and full["android"]["priority"] == "normal", f"FCM: title, session and line ({full['data']})")
ping = luke_phone_push.fcm_message("tok", "handoff", fit, "ping")["message"]["data"]
check(set(ping) == {"kind", "seq", "ping"} and ping["kind"] == "handoff", f"FCM ping: kind and seq only ({ping})")
wp = luke_webpush.payload("handoff", fit, "full")
check(wp["title"] == "Continue on your phone" and wp["session_id"] == "host:hy1" and "options" not in wp, f"Web Push payload ({wp})")
wpp = luke_webpush.payload("handoff", fit, "ping")
check(set(wpp) == {"kind", "seq", "ping"} and "Heron" not in json.dumps(wpp), "Web Push ping carries no text")
# prefs: a phone that turned handoff off gets no push (the real queue)
P._queue_push = real_queue
with P._LOCK:
    for dv in P._DB["devices"]:
        dv["webpush"] = {"endpoint": "https://fcm.googleapis.com/fcm/send/x", "p256dh": "x", "auth": "x"}
        dv["prefs"] = dict(P.PREFS_DEFAULT, handoff=False)
n_off = luke_webpush.queue("handoff", fit, "full")
with P._LOCK:
    for dv in P._DB["devices"]:
        dv["prefs"] = dict(P.PREFS_DEFAULT)
n_on = luke_webpush.queue("handoff", fit, "full")
check(n_off == 0 and n_on == 1, f"the handoff push follows the phone's pref (off {n_off}, on {n_on})")
with P._LOCK:
    for dv in P._DB["devices"]:
        dv.pop("webpush", None)
luke_webpush._Q.clear()

# ------------------------------------------------------------------ the last phone goes
did = P._DB["devices"][0]["device_id"]
P.remove_device(did, "test")
check(P.stats_part()["handoff"] == 0 and P._HANDOFF["pc"] is None and P._HANDOFF["phone"] is None, "removed with the last phone")
check(not path.exists(), "and the state file goes with it")
code, body = page("POST", "/phonelink/handoff", {"to": "phone", "session_id": "host:hy1"})
check(code == 409 and body.get("error") == "no_phone", "Take this with me with no phone paired: 409 no_phone")
P._STORE.disable()

print(f"\n{ok} passed, {len(fails)} failed")
sys.exit(1 if fails else 0)
