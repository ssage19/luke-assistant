"""Opening a session from the phone, through the real running Luke (8750 + 8755), with a SCRATCH project only.
A `claude -p` run plants a code word in scratch\\Tern Quay and ends, so the project is on the board and not open. A test
device is paired, the installed app's two calls (send/prepare, send) are made exactly as the app makes them, and the
answer must come from the reopened conversation. Then the hosted session is closed, the device unpaired, and the
scratch folder and its transcripts removed. Never touches a real project.
    D:\\LUKE\\interface\\server-venv\\Scripts\\python.exe t_open_live.py
"""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request

B = "http://127.0.0.1:8755/phone/"
L = "http://127.0.0.1:8750"
SCRATCH = r"D:\LUKE\eval\phone_open_build\scratch\Tern Quay"
WORD = "HALYARD-7"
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
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(url, data=data, method=m)
    if data is not None:
        r.add_header("Content-Type", "application/json")
    for k, v in (hdr or {}).items():
        r.add_header(k, v)
    try:
        with urllib.request.urlopen(r, timeout=timeout) as resp:
            b = resp.read()
            return resp.status, (json.loads(b) if b else {})
    except urllib.error.HTTPError as e:
        b = e.read()
        return e.code, (json.loads(b) if b else {})


KEY = req(L + "/term/key")[1]["key"]


def page(path, body=None):
    return req(L + path, "POST" if body is not None else "GET", body, {"X-Luke-Key": KEY})[1]


def phone(path, m="GET", body=None, tok=None, timeout=60):
    return req(B + path, m, body, {"Authorization": "Bearer " + tok} if tok else {}, timeout)


def proj_dir():
    base = os.path.expanduser(r"~\.claude\projects")
    return [os.path.join(base, d) for d in os.listdir(base) if d.lower().endswith("tern-quay")]


def transcripts():
    out = {}
    for d in proj_dir():
        for fn in os.listdir(d):
            if fn.endswith(".jsonl"):
                out[fn[:-6]] = open(os.path.join(d, fn), encoding="utf-8").read()
    return out


tok, hid = None, None
try:
    # ------------------------------------------------------------ a closed conversation that knows a code word
    os.makedirs(os.path.join(SCRATCH, ".claude"), exist_ok=True)
    with open(os.path.join(SCRATCH, ".claude", "settings.local.json"), "w") as fh:
        json.dump({"permissions": {"defaultMode": "default"}, "model": "haiku"}, fh)
    claude = shutil.which("claude") or shutil.which("claude.cmd")
    r = subprocess.run([claude, "-p", f"Remember this code word for later: {WORD}. Reply with just: noted"], cwd=SCRATCH,
                       capture_output=True, text=True, timeout=180, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    check(r.returncode == 0 and "noted" in r.stdout.lower(), f"planted the code word ({r.stdout.strip()[:40]!r})")
    first = dict(transcripts())
    check(len(first) == 1, "one conversation in the scratch project")
    conv = next(iter(first))

    # ------------------------------------------------------------ pair a test device
    code = page("/phonelink/code", {})["code"]
    s, pr = phone("pair", "POST", {"code": code, "device_name": "open test", "app_version": "test"})
    check(s == 200, "paired a test device")
    tok = pr["token"]

    row = None
    end = time.time() + 60
    while time.time() < end:
        row = next((p for p in phone("board", tok=tok)[1]["projects"] if p["folder"] == "Tern Quay"), None)
        if row:
            break
        time.sleep(2)
    check(row is not None, "scratch project on the phone's board")
    check(row and row["can_send"] and row["opens"] == "open" and not row["linked"], f"closed row is sendable through an open: {row and row['send_note']}")

    # ------------------------------------------------------------ the installed app's two calls
    msg = "What was the code word I gave you? Reply with just the code word."
    s, p = phone("send/prepare", "POST", {"project_id": row["id"], "ask_id": row["ask_id"], "text": msg}, tok)
    check(s == 200 and "REOPENS IT FIRST" in p["target"]["folder"] and p["target"]["opens"] == "resume" and conv[:8] in p["target"]["note"],
          f"review: reopens {conv[:8]} ({p.get('target', {}).get('folder')})")
    check(not any(x["folder"].endswith("Tern Quay") for x in page("/term/state")["sessions"]), "prepare opened nothing")
    t0 = time.time()
    s, res = phone("send", "POST", {"confirm_id": p["confirm_id"], "text": msg}, tok, timeout=40)
    took = time.time() - t0
    check(s == 200 and res.get("ok"), f"SEND: {s} {res} after {took:.1f}s")
    mine = [x for x in page("/term/state")["sessions"] if x["folder"].endswith("Tern Quay")]
    hid = mine[0]["id"] if mine else None
    check(len(mine) == 1 and (mine[0].get("conv") or "").lower() == conv.lower(), f"one hosted session, the same conversation ({mine and mine[0].get('conv')})")

    # ------------------------------------------------------------ the answer comes from the reopened conversation
    seen = False
    end = time.time() + 90
    while time.time() < end and not seen:
        time.sleep(2)
        t = transcripts().get(conv, "")
        seen = msg in t and t.count(WORD) >= 2
    check(seen, "the message is in the ORIGINAL conversation and it answered with the code word")
    check(set(transcripts()) == {conv}, "no new conversation was made")
    f = phone("feed?since=0", tok=tok)[1]["items"]
    ev = [i.get("event") for i in f if i.get("name") == "Tern Quay"]
    check(ev[-2:] == ["opened", "sent"], f"feed: {ev}")

    # ------------------------------------------------------------ now it is open: a second message goes straight in
    row2 = next((p for p in phone("board", tok=tok)[1]["projects"] if p["folder"] == "Tern Quay"), None)
    check(row2 and row2["can_send"] and row2["opens"] == "", "after opening: a plain sendable row")
    s, p = phone("send/prepare", "POST", {"project_id": row2["id"], "text": "Reply with just the word again."}, tok)
    check(s == 200 and p["target"]["folder"] == "Tern Quay", "plain review card")
    # (not sent: it may still be working on the first message)
finally:
    if hid:
        print("close:", page("/term/close", {"id": hid}))
        time.sleep(8)
        print("forget:", page("/term/forget", {"id": hid}))
    if tok:
        check(phone("unpair", "POST", {}, tok)[0] == 200, "unpaired")
    time.sleep(1)
    for d in proj_dir():
        shutil.rmtree(d, ignore_errors=True)
    shutil.rmtree(os.path.dirname(SCRATCH), ignore_errors=True)
    print("scratch removed:", not os.path.exists(SCRATCH) and not proj_dir())
print(f"\n{ok} passed, {len(fails)} failed")
for x in fails:
    print("  -", x)
