"""Real test of the Enter press: opens ONE window through Luke's real /session_start in a scratch folder of this test,
watches /session_started, the foreground window and the new window's state, reads its screen at the end, and closes
it by process id (only a process running in the scratch folder). Writes everything to tests/run/<name>.json.

    python t_enter_real.py <scratch folder name> [--keep]
"""
import ctypes
import json
import os
import sys
import time
import urllib.request
from ctypes import wintypes
from pathlib import Path

import psutil

SCRATCH = Path(r"D:\LUKE\eval\ux8_build\scratch")
name = sys.argv[1]
folder = SCRATCH / name
folder.mkdir(parents=True, exist_ok=True)
OUT = Path(__file__).parent / "run"
OUT.mkdir(exist_ok=True)
u32 = ctypes.WinDLL("user32", use_last_error=True)
u32.GetForegroundWindow.restype = wintypes.HWND


def post(path, body):
    r = urllib.request.Request("http://127.0.0.1:8750" + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(r, timeout=20).read())


def get(path):
    return json.loads(urllib.request.urlopen("http://127.0.0.1:8750" + path, timeout=20).read())


def fg():
    h = u32.GetForegroundWindow()
    pid = wintypes.DWORD()
    u32.GetWindowThreadProcessId(h, ctypes.byref(pid))
    buf = ctypes.create_unicode_buffer(200)
    u32.GetWindowTextW(h, buf, 200)
    try:
        pn = psutil.Process(pid.value).name()
    except Exception:
        pn = "?"
    return {"hwnd": int(h or 0), "proc": pn, "title": buf.value[:50]}


def wins_of(pids):
    out = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(h, l):
        pid = wintypes.DWORD()
        u32.GetWindowThreadProcessId(h, ctypes.byref(pid))
        if pid.value in pids and u32.IsWindowVisible(h):
            buf = ctypes.create_unicode_buffer(200)
            u32.GetWindowTextW(h, buf, 200)
            out.append({"hwnd": int(h), "pid": pid.value, "title": buf.value[:60], "iconic": bool(u32.IsIconic(h))})
        return True
    u32.EnumWindows(cb, 0)
    return out


log = {"folder": str(folder), "fg_before": fg(), "polls": []}
t0 = time.time()
d = post("/session_start", {"folder": str(folder), "fresh": True})
log["start"] = d
print("start:", json.dumps(d)[:300])
tag, pid = d.get("tag"), d.get("pid")
fg_changes = []
last_fg = log["fg_before"]["hwnd"]
end = time.time() + 70
linked_at = None
while time.time() < end and tag:
    s = get("/session_started?tag=" + tag)
    f = fg()
    if f["hwnd"] != last_fg:
        fg_changes.append({"t": round(time.time() - t0, 2), **f})
        last_fg = f["hwnd"]
    kids = []
    try:
        kids = [pid] + [c.pid for c in psutil.Process(pid).children(recursive=True)]
    except Exception:
        pass
    row = {"t": round(time.time() - t0, 2), "screen": s.get("screen"), "entered": s.get("entered"), "waiting": s.get("waiting"),
           "linked": bool(s.get("linked")), "exited": s.get("exited"), "wins": wins_of(set(kids))}
    log["polls"].append(row)
    print(json.dumps(row)[:260])
    if s.get("linked") and not linked_at:
        linked_at = time.time()
    if s.get("exited") or (linked_at and time.time() - linked_at > 3):
        break
    time.sleep(0.5)
log["fg_changes"] = fg_changes
log["fg_after"] = fg()
try:
    created = psutil.Process(pid).create_time()
    import subprocess
    r = subprocess.run([sys.executable, r"D:\LUKE\interface\luke_console.py", "read", str(pid), repr(created)], capture_output=True, timeout=20)
    log["screen_end"] = r.stdout.decode("utf-8", "replace")
except Exception as e:
    log["screen_end"] = f"(could not read: {e})"
(OUT / f"{name}.json").write_text(json.dumps(log, indent=1, ensure_ascii=False), encoding="utf-8")
print("fg changes:", fg_changes)
print(log["screen_end"][-1500:])
if "--keep" not in sys.argv:
    p = psutil.Process(pid)
    if os.path.normcase(p.cwd()).startswith(os.path.normcase(str(SCRATCH))):
        for c in p.children(recursive=True):
            try:
                c.kill()
            except psutil.Error:
                pass
        p.kill()
        print("closed", pid)
