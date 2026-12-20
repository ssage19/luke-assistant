"""Why a new task started from the phone did not reach its input box (t_remote_live.py, 2026-12-16 09:18): the same
steps (a git repo, a claude -p run, /phone/new with haiku/low/auto and a first instruction), printing the screen as
the server and the session host each read it. Scratch only; removed afterwards.
    D:\\LUKE\\interface\\server-venv\\Scripts\\python.exe probe_newtask.py
"""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, r"D:\LUKE\interface")
sys.stdout.reconfigure(encoding="utf-8")
import luke_term  # noqa: E402

B, L = "http://127.0.0.1:8755/phone/", "http://127.0.0.1:8750"
SCRATCH = r"D:\LUKE\eval\takecharge_build\scratch\Osprey Probe"


def req(url, m="GET", body=None, hdr=None):
    r = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None, method=m)
    if body is not None:
        r.add_header("Content-Type", "application/json")
    for k, v in (hdr or {}).items():
        r.add_header(k, v)
    try:
        with urllib.request.urlopen(r, timeout=60) as x:
            return x.status, json.loads(x.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


KEY = req(L + "/term/key")[1]["key"]
H, hid = {}, None
try:
    os.makedirs(os.path.join(SCRATCH, ".claude"), exist_ok=True)
    json.dump({"model": "haiku"}, open(os.path.join(SCRATCH, ".claude", "settings.local.json"), "w"))
    open(os.path.join(SCRATCH, "notes.txt"), "w").write("x\n")
    for a in (["init", "-q"], ["add", "-A"], ["-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "first"]):
        subprocess.run(["git", *a], cwd=SCRATCH, capture_output=True)
    subprocess.run([shutil.which("claude") or shutil.which("claude.cmd"), "-p", "Reply with just: ready"], cwd=SCRATCH,
                   capture_output=True, timeout=180)
    code = req(L + "/phonelink/code", "POST", {}, {"X-Luke-Key": KEY})[1]["code"]
    tok = req(B + "pair", "POST", {"code": code, "device_name": "probe", "app_version": "t"})[1]["token"]
    H["Authorization"] = "Bearer " + tok
    me = next(p for p in req(B + "projects", hdr=H)[1]["projects"] if p["folder"] == "Osprey Probe")
    s, r = req(B + "new", "POST", {"key": me["key"], "model": "haiku", "effort": "low", "mode": "auto",
                                   "prompt": "Reply with just: hello"}, H)
    print("new:", s, r)
    hid = r["session_id"].split(":", 1)[1]
    for i in range(16):
        time.sleep(3)
        lines, res = luke_term.screen(hid)
        host = next((x for x in (luke_term.host_req({"op": "list"}) or {}).get("sessions", []) if x["id"] == hid), {})
        print(f"--- {3 * i + 3}s server={res['state']} host={host.get('state')} first_typed={host.get('first_typed')}")
        if i in (1, 4, 10) or res["state"] not in ("unknown",):
            for ln in [x for x in lines if x.strip()][-14:]:
                print("   |" + ln.rstrip()[:150])
        if host.get("first_typed"):
            break
finally:
    if hid:
        print(luke_term.host_req({"op": "stop", "id": hid})); time.sleep(5); luke_term.host_req({"op": "forget", "id": hid})
    if H:
        req(B + "unpair", "POST", {}, H)
    base = os.path.expanduser(r"~\.claude\projects")
    for d in os.listdir(base):
        if d.lower().endswith("osprey-probe"):
            shutil.rmtree(os.path.join(base, d), ignore_errors=True)
    shutil.rmtree(SCRATCH, ignore_errors=True)
