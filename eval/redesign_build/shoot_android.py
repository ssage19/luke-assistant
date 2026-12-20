"""Screenshots of the redesigned Android app on MY emulator only (emulator-5590), against mock_plus.py on 8766.

    python shoot_android.py <light|dark> <mock_pid_file>

Never any other device: every adb call carries -s emulator-5590, and the script stops if that serial is not an
emulator. Never touches Luke (8750/8751/8755). The offline shot stops the mock (its pid is read from the file, a
process this run started) and starts it again.
"""
import os
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

ADB = os.path.join(os.environ["LOCALAPPDATA"], r"Android\Sdk\platform-tools\adb.exe")
SERIAL = "emulator-5590"
DEV = ["-s", SERIAL]
HERE = os.path.dirname(os.path.abspath(__file__))
SHOTS = os.path.join(HERE, "phone_shots", "android")
APK = os.path.join(HERE, "..", "..", "android", "LUKE-debug.apk")
SCHEME = sys.argv[1]
PIDFILE = sys.argv[2]
assert SERIAL.startswith("emulator-")


def adb(*a, out=False):
    r = subprocess.run([ADB, *DEV, *a], capture_output=True)
    return r.stdout if out else r.returncode


def check_device():
    model = adb("shell", "getprop", "ro.product.model", out=True).decode().strip()
    if "sdk_gphone" not in model and "Emulator" not in model:
        raise SystemExit(f"{SERIAL} is not an emulator ({model!r}); stopping")


def nodes():
    adb("shell", "uiautomator", "dump", "/sdcard/ui.xml")
    x = adb("exec-out", "cat", "/sdcard/ui.xml", out=True).decode("utf-8", "replace")
    root = ET.fromstring(x[x.find("<"):])
    out = []
    for n in root.iter("node"):
        b = re.findall(r"\d+", n.get("bounds", ""))
        if len(b) == 4:
            out.append((n.get("text") or "", n.get("content-desc") or "", [int(v) for v in b]))
    return out


def find(t, exact_only=False):
    t = t.lower()
    ns = nodes()
    for text, desc, b in ns:
        if t == text.lower().strip() or t == desc.lower().strip():
            return b
    if exact_only:
        return None
    for text, desc, b in ns:
        if t in text.lower() or t in desc.lower():
            return b
    return None


def tap(t, tries=10, exact_only=False):
    for _ in range(tries):
        b = find(t, exact_only)
        if b:
            adb("shell", "input", "tap", str((b[0] + b[2]) // 2), str((b[1] + b[3]) // 2))
            return True
        time.sleep(1)
    print("not found:", t, flush=True)
    return False


def tab(t):
    """Tap the tab bar item called t: the lowest node on screen with exactly that text or description."""
    for _ in range(8):
        hits = [b for text, desc, b in nodes() if t.lower() in (text.lower().strip(), desc.lower().strip())]
        if hits:
            b = max(hits, key=lambda b: b[1])
            adb("shell", "input", "tap", str((b[0] + b[2]) // 2), str((b[1] + b[3]) // 2))
            return True
        time.sleep(1)
    print("tab not found:", t, flush=True)
    return False


def typ(s):
    s = s.replace(" ", "%s").replace("'", "\\'").replace("?", "\\?").replace("&", "\\&")
    adb("shell", "input", "text", s)


def shot(n, wait=1.5):
    time.sleep(wait)
    os.makedirs(SHOTS, exist_ok=True)
    with open(os.path.join(SHOTS, f"{n}-{SCHEME}.png"), "wb") as f:
        f.write(adb("exec-out", "screencap", "-p", out=True))
    print("shot", n, SCHEME, flush=True)


def main():
    check_device()
    adb("install", "-r", APK)
    adb("shell", "cmd", "uimode", "night", "yes" if SCHEME == "dark" else "no")
    adb("shell", "am", "force-stop", "app.luke.phone")
    adb("shell", "pm", "clear", "app.luke.phone")
    adb("shell", "pm", "grant", "app.luke.phone", "android.permission.POST_NOTIFICATIONS")
    adb("shell", "pm", "grant", "app.luke.phone", "android.permission.RECORD_AUDIO")
    adb("shell", "am", "start", "-n", "app.luke.phone/.MainActivity")
    time.sleep(5)
    tap("Luke's address"); time.sleep(0.5); typ("http://10.0.2.2:8766")
    tap("Six-digit pairing code"); time.sleep(0.5); typ("123")
    adb("shell", "input", "keyevent", "KEYCODE_BACK")
    shot("pairing")
    tap("Six-digit pairing code"); time.sleep(0.5); typ("456")
    adb("shell", "input", "keyevent", "KEYCODE_BACK")
    time.sleep(0.5)
    tap("Pair", exact_only=True)
    time.sleep(6)
    shot("conversation")
    tap("Message to Luke"); time.sleep(0.4); typ("Tell Kestrel Forge to go ahead with option two")
    adb("shell", "input", "keyevent", "KEYCODE_BACK"); time.sleep(0.4)
    tap("Send to Luke")
    shot("conversation-sending", wait=0.3)
    time.sleep(6)
    shot("conversation-offer")
    tap("Review the message", tries=4)
    time.sleep(2)
    shot("answer-sheet")
    adb("shell", "input", "keyevent", "KEYCODE_BACK")
    time.sleep(1.5)
    tab("Projects")
    shot("projects", wait=3)
    tab("Sessions")
    shot("sessions", wait=3)
    tap("Kestrel Forge, asking you")
    shot("session-prompt", wait=3)
    adb("shell", "input", "keyevent", "KEYCODE_BACK")
    time.sleep(1)
    tap("New Task")
    shot("new-task", wait=3)
    adb("shell", "input", "keyevent", "KEYCODE_BACK")
    time.sleep(1)
    tab("Settings")
    shot("settings", wait=2)
    adb("shell", "input", "swipe", "540", "1900", "540", "700", "400")
    shot("settings-more")
    tab("Luke")
    # offline: stop the mock this run started, look, start it again
    pid = int(open(PIDFILE).read().strip())
    subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True)
    time.sleep(1)
    tab("Projects")
    time.sleep(12)
    tab("Luke")
    shot("offline", wait=4)


if __name__ == "__main__":
    main()
