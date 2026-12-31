"""Settings by voice, wider (1.3.1), the server side: luke_prefs.check() (set()'s checks, nothing saved) and
POST /brain/prefs {key, value, check: true}, which the page asks before it reads a change back. Offline; luke_prefs stays
in memory (enable() is never called), so no file on this PC is written.
    python t_prefs_check.py
"""
import io
import json
import os
import sys
from pathlib import Path

IFACE = next(p for p in Path(__file__).resolve().parents if (p / "interface" / "luke_server.py").exists()) / "interface"
sys.path.insert(0, str(IFACE))
sys.stdout.reconfigure(encoding="utf-8")
ok = bad = 0


def check(c, what):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    print(("ok   " if c else "FAIL ") + what, flush=True)


import luke_prefs as LP  # noqa: E402
import luke_quiet  # noqa: E402,F401   registers the HH:MM checks for quiet_from / quiet_to
import luke_today  # noqa: E402,F401   …and for brief_morning / brief_evening
import luke_workbench  # noqa: E402,F401   the workbench folder's check

check(not LP._MEM["on"], "memory only: nothing is written")
before = LP.load()
check(LP.check("quiet_from", "21:30") == (True, ""), "a good time passes")
check(not LP.check("quiet_from", "9pm")[0] and "HH:MM" in LP.check("quiet_from", "9pm")[1], "a time not as HH:MM is refused, with why")
check(LP.check("brief_morning", "") == (True, ""), "an empty brief time (off) passes")
check(not LP.check("quiet_on", "off")[0], "a switch takes true/false only")
check(not LP.check("connect_mode", "everything")[0] and LP.check("connect_mode", "tools")[0], "connect_mode: one of its choices")
check(not LP.check("warp_drive", True)[0], "an unknown key is refused")
check(LP.check("workbench_root", "")[0], "the default workbench folder passes")
check(not LP.check("workbench_root", "Heron Yard")[0], "a workbench folder that is not a whole path is refused")
root = "C:\\" if os.name == "nt" else "/"
check(not LP.check("workbench_root", root)[0], f"a drive root as the workbench is refused ({LP.check('workbench_root', root)[1]})")
good = str(IFACE.parent / "eval" / "settings_more_build" / "scratch" / "bench")
check(LP.check("workbench_root", good)[0], "a whole folder path passes")
check(LP.load() == before, "check() changed nothing")
# set() uses the same checks
check(not LP.set("quiet_to", "25:00")[0] and LP.get("quiet_to") == before["quiet_to"], "set() refuses what check() refuses")
check(LP.set("quiet_to", "06:30")[0] and LP.get("quiet_to") == "06:30", "…and takes what it passes")
LP.set("quiet_to", before["quiet_to"])
pub = LP.public()
check(pub["applies"]["wake_for_schedule"] is (os.name == "nt") and pub["loosens"].get("quiet_on") is False
      and pub["loosens"].get("connect_local_tools") is True and pub["loosens"].get("wake_for_schedule") is True,
      "public(): waking for schedules applies on Windows only; what loosens")

# the route: POST /brain/prefs {check: true} answers without saving
import luke_term  # noqa: E402
import luke_brain  # noqa: E402

luke_term.check = lambda h, path: True
luke_term._json = lambda h, d, code=200: (code, d)


class H:
    def __init__(self, body):
        raw = json.dumps(body).encode()
        self.headers = {"Content-Type": "application/json", "Content-Length": str(len(raw))}
        self.rfile = io.BytesIO(raw)


code, d = luke_brain.page_post(H({"key": "quiet_from", "value": "7pm", "check": True}), "/brain/prefs")
check(code == 200 and d == {"ok": False, "error": luke_quiet._hm_ok("7pm")[1]}, f"check route: refused, with why, and no prefs sent back ({d})")
code, d = luke_brain.page_post(H({"key": "quiet_from", "value": "19:00", "check": True}), "/brain/prefs")
check(d == {"ok": True, "error": ""} and LP.get("quiet_from") == before["quiet_from"], "check route: a good value passes and is not saved")
code, d = luke_brain.page_post(H({"key": "quiet_from", "value": "19:00"}), "/brain/prefs")
check(d.get("ok") is True and LP.get("quiet_from") == "19:00" and "prefs" in d, "without check: saved, as before")
LP.set("quiet_from", before["quiet_from"])
code, d = luke_brain.page_post(H({"key": "quiet_from", "value": "19:00", "check": "yes"}), "/brain/prefs")
check(LP.get("quiet_from") == "19:00", "only check: true (the JSON value) means a check")
LP.set("quiet_from", before["quiet_from"])
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
