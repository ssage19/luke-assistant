"""Luke takes charge, end to end through the running Luke and real Claude (2026-12-16). Scratch project only.
A `claude -p` run plants a code word in scratch\\Tern Quay. A test phone is paired; the phone chat asks, in the user's
loose spelling, for the project to be opened and asked something. Luke must do it at once (no card, no echo), the
session's answer must come back to the phone, and the sessions routes must show it and type into it. Then everything
is closed, unpaired and removed.
    D:\\LUKE\\interface\\server-venv\\Scripts\\python.exe t_takecharge_live.py
"""
import json
import os
import shutil
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request

B = "http://127.0.0.1:8755/phone/"
L = "http://127.0.0.1:8750"
SCRATCH = r"D:\LUKE\eval\takecharge_build\scratch\Tern Quay"
WORD = "MARLINSPIKE-4"
ok, fails = 0, []


def check(c, what):
    global ok
    if c:
        ok += 1
        print("ok  ", what, flush=True)
    else:
        fails.append(what)
        print("FAIL", what, flush=True)


def req(url, m="GET", body=None, hdr=None, timeout=60):
    r = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None, method=m)
    if body is not None:
        r.add_header("Content-Type", "application/json")
    for k, v in (hdr or {}).items():
        r.add_header(k, v)
    try:
        with urllib.request.urlopen(r, timeout=timeout) as x:
            b = x.read()
            return x.status, (json.loads(b) if b else {})
    except urllib.error.HTTPError as e:
        b = e.read()
        return e.code, (json.loads(b) if b else {})


KEY = req(L + "/term/key")[1]["key"]


def page(path, body=None):
    return req(L + path, "POST" if body is not None else "GET", body, {"X-Luke-Key": KEY})[1]


def proj_dirs():
    base = os.path.expanduser(r"~\.claude\projects")
    return [os.path.join(base, d) for d in os.listdir(base) if d.lower().endswith("tern-quay")]


def transcripts():
    out = {}
    for d in proj_dirs():
        for fn in os.listdir(d):
            if fn.endswith(".jsonl"):
                out[fn[:-6]] = open(os.path.join(d, fn), encoding="utf-8").read()
    return out


tok, H = None, {}
try:
    os.makedirs(os.path.join(SCRATCH, ".claude"), exist_ok=True)
    with open(os.path.join(SCRATCH, ".claude", "settings.local.json"), "w") as fh:
        json.dump({"permissions": {"defaultMode": "default"}, "model": "haiku"}, fh)
    claude = shutil.which("claude") or shutil.which("claude.cmd")
    r = subprocess.run([claude, "-p", f"Remember this code word for later: {WORD}. Reply with just: noted"], cwd=SCRATCH,
                       capture_output=True, text=True, timeout=180, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    check(r.returncode == 0 and "noted" in r.stdout.lower(), "planted the code word")
    conv = next(iter(transcripts()))

    code = page("/phonelink/code", {})["code"]
    s, pr = req(B + "pair", "POST", {"code": code, "device_name": "take-charge test", "app_version": "test"})
    tok = pr["token"]
    H = {"Authorization": "Bearer " + tok}
    end = time.time() + 60
    while time.time() < end and not any(p["folder"] == "Tern Quay" for p in req(B + "board", hdr=H)[1]["projects"]):
        time.sleep(2)
    check(any(p["folder"] == "Tern Quay" for p in req(B + "board", hdr=H)[1]["projects"]), "scratch project on the board")
    seq0 = req(B + "feed?since=0", hdr=H)[1]["seq"]

    # one chat turn, the user's loose spelling, real Claude
    said = "can you open the TernQuay project and ask it what code word I gave it earlier"
    s, t = req(B + "chat", "POST", {"text": said, "speak": False}, H)
    tid, txt, st = t["turn"], "", {}
    end = time.time() + 120
    while time.time() < end:
        st = req(B + f"turn?id={tid}&after=0", hdr=H)[1]
        if st["state"] in ("done", "error"):
            txt = st["text"]
            break
        time.sleep(0.5)
    print("    Luke said:", repr(txt))
    check(st.get("state") == "done" and st.get("offer") is None, "no review card")
    check(txt.startswith("Certainly. I'm opening Tern Quay") and "“" not in txt and len(txt) < 80, "a short line, no echo of the request")
    hosted = [x for x in page("/term/state")["sessions"] if x["folder"].endswith("Tern Quay")]
    check(len(hosted) == 1 and (hosted[0].get("conv") or "").lower() == conv.lower(), "the project's own conversation was reopened")

    # the answer comes back to the phone
    reply, end = None, time.time() + 150
    while time.time() < end and not reply:
        time.sleep(3)
        for i in req(B + f"feed?since={seq0}", hdr=H)[1]["items"]:
            if i.get("event") == "reply" and i.get("name") == "Tern Quay":
                reply = i
    print("    reply:", reply and reply["text"])
    check(reply is not None and WORD in reply["text"], "the session's answer came back to the phone, with the code word")
    check(transcripts().get(conv, "").count(WORD) >= 2, "it was the original conversation that answered")

    # the sessions screen's routes
    rows = req(B + "sessions", hdr=H)[1]["sessions"]
    mine = [x for x in rows if x["folder"] == "Tern Quay"]
    check(len(mine) == 1 and mine[0]["hosted"], "listed under sessions")
    sid = mine[0]["id"] if mine else ""
    s, v = req(B + "session?id=" + urllib.parse.quote(sid, safe=""), hdr=H)
    check(s == 200 and v["messages"] and v["messages"][-1]["role"] == "assistant" and WORD in v["messages"][-1]["text"],
          "its conversation is readable on the phone")
    s, r = req(B + "session/send", "POST", {"id": sid, "text": "Reply with just the word typed."}, H)
    check(s == 200 and r.get("ok"), f"typed into it from the session view ({s} {r})")
    end, got = time.time() + 90, False
    while time.time() < end and not got:
        time.sleep(3)
        ms = req(B + "session?id=" + urllib.parse.quote(sid, safe=""), hdr=H)[1].get("messages") or []
        got = len(ms) >= 2 and ms[-2]["text"].startswith("Reply with just the word typed") and ms[-1]["role"] == "assistant"
    check(got, "the session answered what was typed")
finally:
    for x in page("/term/state")["sessions"]:
        if x["folder"].endswith("Tern Quay"):
            print("close:", page("/term/close", {"id": x["id"]}))
            time.sleep(8)
            print("forget:", page("/term/forget", {"id": x["id"]}))
    if tok:
        check(req(B + "unpair", "POST", {}, H)[0] == 200, "unpaired")
    time.sleep(1)
    for d in proj_dirs():
        shutil.rmtree(d, ignore_errors=True)
    shutil.rmtree(os.path.dirname(SCRATCH), ignore_errors=True)
    print("scratch removed:", not os.path.exists(SCRATCH) and not proj_dirs())
print(f"\n{ok} passed, {len(fails)} failed")
for x in fails:
    print("  -", x)
