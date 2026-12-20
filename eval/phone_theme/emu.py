"""Drive the LUKE app on the emulator (emulator-5590 only, never a physical device).
    python emu.py dump                 -> visible texts
    python emu.py tap "TEXT"           -> tap the first node whose text/desc contains TEXT (case-insensitive)
    python emu.py type "TEXT"          -> type into the focused field
    python emu.py shot NAME            -> shots/NAME.png
    python emu.py key BACK|ENTER
    python emu.py fill "HINT" "TEXT"   -> tap a field whose text/hint contains HINT, clear it, type TEXT
"""
import os
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

ADB = os.path.join(os.environ["LOCALAPPDATA"], r"Android\Sdk\platform-tools\adb.exe")
DEV = ["-s", "emulator-5590"]
SHOTS = os.environ.get("SHOTS", r"D:\LUKE\eval\phone_theme\shots_after")


def adb(*a, out=False):
    r = subprocess.run([ADB, *DEV, *a], capture_output=True)
    return r.stdout if out else r.returncode


def nodes():
    adb("shell", "uiautomator", "dump", "/sdcard/ui.xml")
    x = adb("exec-out", "cat", "/sdcard/ui.xml", out=True).decode("utf-8", "replace")
    root = ET.fromstring(x[x.find("<"):])
    out = []
    for n in root.iter("node"):
        b = re.findall(r"\d+", n.get("bounds", ""))
        if len(b) == 4:
            out.append((n.get("text") or "", n.get("content-desc") or "", n.get("hint") or "", [int(v) for v in b], n))
    return out


def find(t):
    t = t.lower()
    ns = nodes()
    for text, desc, hint, b, n in ns:
        if t == text.lower().strip() or t == desc.lower().strip():
            return b
    for text, desc, hint, b, n in ns:
        if t in text.lower() or t in desc.lower() or t in hint.lower():
            return b
    return None


def tap(t, tries=10):
    for _ in range(tries):
        b = find(t)
        if b:
            adb("shell", "input", "tap", str((b[0] + b[2]) // 2), str((b[1] + b[3]) // 2))
            return True
        time.sleep(1)
    print("not found:", t)
    return False


def typ(s):
    s = s.replace(" ", "%s").replace("'", "\\'").replace("?", "\\?").replace("&", "\\&").replace("(", "\\(").replace(")", "\\)")
    adb("shell", "input", "text", s)


def main():
    cmd = sys.argv[1]
    if cmd == "dump":
        for text, desc, hint, b, n in nodes():
            if text or desc:
                print(repr(text[:90]), repr(desc[:40]), b)
    elif cmd == "tap":
        sys.exit(0 if tap(sys.argv[2]) else 1)
    elif cmd == "type":
        typ(sys.argv[2])
    elif cmd == "fill":
        if not tap(sys.argv[2]):
            sys.exit(1)
        time.sleep(0.4)
        adb("shell", "input", "keyevent", "KEYCODE_MOVE_END")
        for _ in range(60):
            adb("shell", "input", "keyevent", "KEYCODE_DEL")
        typ(sys.argv[3])
    elif cmd == "shot":
        with open(os.path.join(SHOTS, sys.argv[2] + ".png"), "wb") as f:
            f.write(adb("exec-out", "screencap", "-p", out=True))
    elif cmd == "key":
        adb("shell", "input", "keyevent", "KEYCODE_" + sys.argv[2])


if __name__ == "__main__":
    main()

