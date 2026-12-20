"""TEST: luke_console.py against stand-in prompts (fake_prompt.js) in console windows this test opens in its own
scratch folder. Checks that it presses Enter at the channel warning only, into that console only, once, and never
for a window whose creation time does not match. Every window is closed by process id at the end.
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import psutil

HERE = Path(__file__).parent
SCR = Path(r"D:\LUKE\eval\ux8_build\scratch\fake")
SCR.mkdir(parents=True, exist_ok=True)
HELPER = r"D:\LUKE\interface\luke_console.py"
BASE_PY = r"C:\Python311\python.exe"
warn = open(r"D:\LUKE\eval\handsfree_build\accept\run\t1_window_at_prompt.txt", encoding="utf-8").read()
screens = {
    "warning": warn,
    "option2": warn.replace("❯ 1. I am using", "  1. I am using").replace("    2. Exit", "  ❯ 2. Exit"),
    "resume": "\n Resume this conversation?\n\n ❯ 1. Yes, resume it\n   2. No, start fresh\n\n Enter to confirm · Esc to cancel\n",
    "trust": "\n Do you trust the files in this folder?\n\n ❯ 1. Yes, proceed\n   2. No, exit\n\n Enter to confirm · Esc to exit\n",
}
opened = []


def open_fake(kind, tag=""):
    sf = SCR / f"{kind}{tag}.screen.txt"
    kl = SCR / f"{kind}{tag}.keys.txt"
    sf.write_text(screens[kind], encoding="utf-8")
    if kl.exists():
        kl.unlink()
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 7
    p = subprocess.Popen(["powershell", "-NoProfile", "-Command", f"node '{HERE / 'fake_prompt.js'}' '{sf}' '{kl}'"], cwd=str(SCR),
                         creationflags=subprocess.CREATE_NEW_CONSOLE, startupinfo=si)
    opened.append(p.pid)
    return p.pid, psutil.Process(p.pid).create_time(), kl


def watch(pid, created, secs=10):
    r = subprocess.run([BASE_PY, "-I", "-B", HELPER, "watch", str(pid), repr(created), str(secs)], capture_output=True, timeout=secs + 20,
                       creationflags=0x00000008)
    return [json.loads(x) for x in r.stdout.decode().splitlines() if x.strip()]


def keys(kl):
    return kl.read_text(encoding="utf-8").strip() if kl.exists() else "(no log)"


res, ok, bad = {}, 0, 0


def check(name, cond, detail):
    global ok, bad
    if cond:
        ok += 1
    else:
        bad += 1
    print(("PASS " if cond else "FAIL ") + name, detail)


try:
    # 1. the warning, with a decoy showing the same warning in another window alongside
    pid, ct, kl = open_fake("warning")
    dpid, dct, dkl = open_fake("warning", "-decoy")
    dkl_name = dkl
    time.sleep(2.5)
    ev = watch(pid, ct)
    res["warning"] = ev
    pressed = [e for e in ev if e.get("ev") == "pressed"]
    time.sleep(0.5)
    check("presses at the warning", len(pressed) == 1 and pressed[0].get("sent"), ev)
    check("the key reached that console", keys(kl) == '"\\r"', keys(kl))
    check("nothing reached the decoy console", keys(dkl) == "", keys(dkl))
    check("shown after the press", any(e.get("ev") == "shown" for e in ev), "")
    # 2. wrong creation time: refused, nothing typed into the decoy
    ev = watch(dpid, dct + 5)
    res["wrong_created"] = ev
    check("refuses a window with another creation time", ev and ev[0].get("ev") == "refused", ev)
    check("decoy still untouched", keys(dkl) == "", keys(dkl))
    # 3. other prompts: nothing pressed
    for kind in ("option2", "resume", "trust"):
        pid, ct, kl = open_fake(kind)
        time.sleep(2.5)
        ev = watch(pid, ct, 6)
        res[kind] = ev
        check(f"{kind}: no press", not any(e.get("ev") == "pressed" for e in ev), [e for e in ev if e.get("ev") != "seen"])
        check(f"{kind}: no key typed", keys(kl) == "", keys(kl))
        check(f"{kind}: screen seen as other", any(e.get("screen") == "other" for e in ev), "")
        check(f"{kind}: window shown for him", any(e.get("ev") == "shown" for e in ev), "")
finally:
    for pid in opened:
        try:
            p = psutil.Process(pid)
            if os.path.normcase(p.cwd()).startswith(os.path.normcase(str(SCR))):
                for c in p.children(recursive=True):
                    c.kill()
                p.kill()
        except psutil.Error:
            pass
    (HERE / "run").mkdir(exist_ok=True)
    (HERE / "run" / "helper_fake.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
print(f"{ok} passed, {bad} failed")
