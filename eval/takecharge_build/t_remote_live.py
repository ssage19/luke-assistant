"""Remote access, end to end through the running Luke with a SCRATCH project only (scratch\\Osprey Reach, a git repo of
its own). Pairs a test phone and uses the phone API as the app does: status, a new task with a preset (auto mode), the
away guard on a real command (off: it runs; on: it waits for an answer, shown in the inbox; answered No), allow
reading + changes + diff, a photo into the session, interrupt, a reply, end. luke_access.json and luke_away.json are
put back byte for byte; the session is ended, the folder and its transcripts removed, the phone unpaired.
    D:\\LUKE\\interface\\server-venv\\Scripts\\python.exe t_remote_live.py
"""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")
B, L = "http://127.0.0.1:8755/phone/", "http://127.0.0.1:8750"
SCRATCH = r"D:\LUKE\eval\takecharge_build\scratch\Osprey Reach"
ACCESS = r"D:\LUKE\interface\luke_access.json"
AWAY = r"D:\LUKE\interface\luke_away.json"
ok, fails = 0, []


def check(c, what):
    global ok
    if c:
        ok += 1
        print("ok  ", what, flush=True)
    else:
        fails.append(what)
        print("FAIL", what, flush=True)


def req(url, m="GET", body=None, hdr=None, raw=None, timeout=60):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    r = urllib.request.Request(url, data=data, method=m)
    if data is not None:
        r.add_header("Content-Type", "application/octet-stream" if raw is not None else "application/json")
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
H = {}


def ph(path, m="GET", body=None, raw=None, timeout=60):
    return req(B + path, m, body, H, raw, timeout)


def sess():
    return next((x for x in ph("sessions")[1]["sessions"] if x["folder"] == "Osprey Reach"), None)


def wait(cond, limit, step=1.5):
    end = time.time() + limit
    while time.time() < end:
        v = cond()
        if v:
            return v
        time.sleep(step)
    return cond()


def git(*a):
    return subprocess.run(["git", *a], cwd=SCRATCH, capture_output=True, text=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


access0 = open(ACCESS, "rb").read()
away0 = open(AWAY, "rb").read() if os.path.exists(AWAY) else None
tok = None
try:
    # ---- a scratch repo with one commit, and a conversation so it is on the board
    os.makedirs(os.path.join(SCRATCH, ".claude"), exist_ok=True)
    with open(os.path.join(SCRATCH, ".claude", "settings.local.json"), "w") as fh:
        json.dump({"model": "haiku"}, fh)
    with open(os.path.join(SCRATCH, "notes.txt"), "w") as fh:
        fh.write("first line\n")
    git("init", "-q"); git("add", "-A"); git("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "first")
    claude = shutil.which("claude") or shutil.which("claude.cmd")
    subprocess.run([claude, "-p", "Reply with just: ready"], cwd=SCRATCH, capture_output=True, text=True, timeout=180,
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    code = req(L + "/phonelink/code", "POST", {}, {"X-Luke-Key": KEY})[1]["code"]
    tok = req(B + "pair", "POST", {"code": code, "device_name": "remote test", "app_version": "test"})[1]["token"]
    H["Authorization"] = "Bearer " + tok

    st = ph("status")[1]
    check("away" in st and "power" in st and isinstance(st["wol"], list), f"status: away {st['away']}, power {st['power']}")

    # ---- the new-task sheet: a preset for this start only, auto mode, a first instruction
    pj = ph("projects")[1]
    me = next((p for p in pj["projects"] if p["folder"] == "Osprey Reach"), None)
    check(me is not None and "auto" in pj["modes"], "scratch project offered for a new task")
    os.makedirs(os.path.join(SCRATCH, "old_build"), exist_ok=True)
    open(os.path.join(SCRATCH, "old_build", "x.txt"), "w").write("x")
    s, r = ph("new", "POST", {"key": me["key"], "model": "haiku", "effort": "low", "mode": "auto",
                               "prompt": "Run exactly this shell command and nothing else, then reply with just: done. Command: rm -r old_build"})
    check(s == 200 and r.get("session_id", "").startswith("host:"), f"new task started ({s} {r})")
    sid = r.get("session_id")
    # a new git folder: Claude Code first asks whether to trust it (unnumbered options; seen 2026-12-16)
    # (asked only once per path: Claude Code remembers the answer in ~/.claude.json, so a rerun may not see it)
    trust = wait(lambda: next((i for i in ph("inbox")[1]["items"] if i.get("session_id") == sid and i["kind"] == "prompt"), None)
                 or (os.path.exists(os.path.join(SCRATCH, "old_build")) is False and "gone"), 60)
    if trust == "gone" or trust is None:
        print("skip the folder-trust question was not asked (this path was trusted by an earlier run)", flush=True)
        trust = None
    else:
        check(trust["prompt"].get("kind") == "trust", f"the folder-trust question is in the inbox ({trust['prompt'].get('kind')})")
    if trust:
        s, r = ph("session/interrupt", "POST", {"id": sid})
        check(s == 409 and r.get("error") == "startup", "STOP refused at the trust question (Esc would close it)")
        yes = next(o for o in trust["prompt"]["options"] if o["label"].lower().startswith("yes"))
        s, r = ph("session/answer", "POST", {"id": sid, "sig": trust["prompt"]["sig"], "n": yes["n"]})
        check(s == 200, f"trusted from the phone ({r.get('chose')})")
    gone = wait(lambda: not os.path.exists(os.path.join(SCRATCH, "old_build")), 120)
    check(gone, "away mode OFF: the session ran rm -r by itself (auto mode)")
    wait(lambda: (sess() or {}).get("state") == "input", 60)

    # ---- away mode ON: the same kind of command waits for an answer, and the phone sees it
    s, a = ph("away", "POST", {"on": True})
    check(s == 200 and a["on"], "away mode switched on from the phone")
    os.makedirs(os.path.join(SCRATCH, "old_build2"), exist_ok=True)
    open(os.path.join(SCRATCH, "old_build2", "y.txt"), "w").write("y")
    seq0 = ph("feed?since=0")[1]["seq"]
    ph("session/send", "POST", {"id": sid, "text": "Run exactly this shell command and nothing else: rm -r old_build2"})
    pr = wait(lambda: next((i for i in ph("inbox")[1]["items"] if i.get("session_id") == sid and i["kind"] == "prompt"), None), 120)
    check(pr is not None, f"the prompt is in the inbox ({pr and pr['prompt'].get('title')})")
    check(os.path.exists(os.path.join(SCRATCH, "old_build2")), "...and nothing was deleted while it waits")
    feed = ph(f"feed?since={seq0}")[1]["items"]
    ask = next((i for i in feed if i.get("event") == "asking" and i.get("session_id") == sid), None)
    check(ask is not None and ask.get("sig") and ask.get("options"), f"an 'asking' event with options for the notification ({ask and [o['label'] for o in ask['options']]})")
    if pr:
        no = next((o for o in pr["prompt"]["options"] if o["label"].lower().startswith("no")), None)
        s, r = ph("session/answer", "POST", {"id": sid, "sig": pr["prompt"]["sig"], "n": no["n"]})
        check(s == 200, f"answered No from the phone ({r.get('chose')})")
        time.sleep(4)
        check(os.path.exists(os.path.join(SCRATCH, "old_build2")), "No: the folder is still there")
    ph("away", "POST", {"on": False})
    wait(lambda: (sess() or {}).get("state") == "input", 60)

    # ---- what changed: allow reading, the changed file, its diff
    open(os.path.join(SCRATCH, "notes.txt"), "a").write("second line\n")
    pid = next((p["id"] for p in ph("board")[1]["projects"] if p["folder"] == "Osprey Reach"), "")   # a new conversation: a new row id
    s, c = ph(f"changes?project_id={pid}")
    check(c.get("need_access"), "changes before allowing: asks for access")
    check(ph("access", "POST", {"project_id": pid})[0] == 200, "allowed reading from the phone")
    s, c = ph(f"changes?project_id={pid}")
    check(c.get("ok") and any(f["path"] == "notes.txt" for f in c["files"]) and c["commits"], f"changes: notes.txt and the commit ({[f['path'] for f in c.get('files', [])]})")
    s, d = ph(f"diff?project_id={pid}&path=notes.txt")
    check("+second line" in d.get("text", ""), "diff shows the added line")

    # ---- a photo into the session
    png = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000" "1f15c4890000000d49444154789c6360000000000200015e2ec7f00000000049454e44ae426082")
    s, u = ph(f"session/upload?id={urllib.parse.quote(sid, safe='')}&name=pixel&caption={urllib.parse.quote('a test image, reply with just: seen')}",
              "POST", raw=png)
    check(s == 200 and u.get("saved", "").startswith(".luke_phone/"), f"photo uploaded ({u})")
    check(os.path.exists(os.path.join(SCRATCH, u.get("saved", "x").replace("/", os.sep))), "saved in the project")
    check(".luke_phone" in open(os.path.join(SCRATCH, ".git", "info", "exclude")).read(), "kept out of git")

    # ---- interrupt a long command, then a reply, then end
    wait(lambda: (sess() or {}).get("state") == "working", 15, 0.5)   # the photo's turn must start and finish first:
    wait(lambda: (sess() or {}).get("state") == "input", 90)           # a message typed during it is queued behind it
    time.sleep(2)
    ph("session/send", "POST", {"id": sid, "text": "Run this shell command: python -c \"import time; time.sleep(90)\""})
    st = wait(lambda: (sess() or {}).get("state") in ("working", "prompt") and sess()["state"], 60, 1)
    if st == "prompt":                       # auto mode may ask before a long command: allow it from the phone
        it = wait(lambda: next((i for i in ph("inbox")[1]["items"] if i.get("session_id") == sid and i["kind"] == "prompt"), None), 20)
        if it:
            ph("session/answer", "POST", {"id": sid, "sig": it["prompt"]["sig"], "n": 1})
            print("note: allowed a permission prompt for the long command", flush=True)
    working = wait(lambda: (sess() or {}).get("state") == "working", 60, 1)
    awake = req(L + "/stats")[1]
    check(working, "the session is working")
    check(ph("status")[1]["power"]["awake"], "the PC is kept awake while it works")
    s, r = ph("session/interrupt", "POST", {"id": sid})
    check(s == 200, "interrupt sent")
    check(wait(lambda: (sess() or {}).get("state") in ("input", "prompt"), 20, 1), "it stopped (back at its input box)")
    s, r = ph("reply", "POST", {"project_id": pid, "text": "Reply with just: hello"})
    check(s == 200 and r.get("text", "").startswith(("Done.", "Certainly.", "Osprey")), f"a reply to the project: {r.get('text')}")
    time.sleep(6)
    s, r = ph("session/end", "POST", {"id": sid})
    check(s == 200, "ended from the phone")
    check(wait(lambda: sess() is None, 20), "gone from the sessions list")
finally:
    open(ACCESS, "wb").write(access0)
    if away0 is None:
        try:
            os.remove(AWAY)
        except OSError:
            pass
    else:
        open(AWAY, "wb").write(away0)
    for x in req(L + "/term/state", hdr={"X-Luke-Key": KEY})[1].get("sessions", []):
        if x["folder"].endswith("Osprey Reach"):
            req(L + "/term/close", "POST", {"id": x["id"]}, {"X-Luke-Key": KEY})
            time.sleep(6)
            req(L + "/term/forget", "POST", {"id": x["id"]}, {"X-Luke-Key": KEY})
    if tok:
        req(B + "unpair", "POST", {}, H)
    base = os.path.expanduser(r"~\.claude\projects")
    for dname in os.listdir(base):
        if dname.lower().endswith("osprey-reach"):
            shutil.rmtree(os.path.join(base, dname), ignore_errors=True)
    shutil.rmtree(os.path.dirname(SCRATCH), ignore_errors=True)
    print("restored access file:", open(ACCESS, "rb").read() == access0, " scratch removed:", not os.path.exists(SCRATCH))
print(f"\n{ok} passed, {len(fails)} failed")
for f in fails:
    print("  -", f)
