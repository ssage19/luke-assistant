"""The Android app for "Motion on the phone apps" (2026-12-19), on MY emulator only (emulator-5590; redesign_build's
shoot_android.check_device stops on anything else), against eval/phonesimple_build/mock_simple.py on 8766; never Luke's
ports, never a physical phone.

    python shoot_android.py <label> <dark|light> [apk] [frames]

Screens: pairing (the six boxes), Luke (bottom and read back up: the compact header), Projects, Sessions, Settings and
Settings with More open. With "frames": the animator duration scale is set to 10 for a moment and screencaps are taken
in a row while the tab marker moves and while the answer sheet springs open (frames-tab/, frames-sheet/); the scale is
put back to 1 afterwards. Writes shots/android-<label>/ (git-ignored).
"""
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "redesign_build"))
LABEL = sys.argv[1] if len(sys.argv) > 1 else "after"
LOOK = sys.argv[2] if len(sys.argv) > 2 else "dark"
APK = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] != "frames" else os.path.join(HERE, "..", "..", "android", "LUKE-debug.apk")
FRAMES = "frames" in sys.argv[2:]
sys.argv = [sys.argv[0], LOOK, "-"]
import shoot_android as S  # noqa: E402

S.SHOTS = os.path.join(HERE, "shots", "android-" + LABEL)
os.makedirs(S.SHOTS, exist_ok=True)


def texts():
    return " | ".join((t or d) for t, d, _ in S.nodes())


def swipe(y0, y1, n=1, ms=250):
    for _ in range(n):
        S.adb("shell", "input", "swipe", "540", str(y0), "540", str(y1), str(ms)); time.sleep(0.6)


def front():
    """Google's own sign-in screens came up on this emulator after the pairing (not Luke's): back out of them and bring
    Luke to the front again."""
    for _ in range(4):
        top = S.adb("shell", "dumpsys", "activity", "activities", out=True).decode("utf-8", "replace")
        line = next((ln for ln in top.splitlines() if "topResumedActivity" in ln), "")
        if "app.luke.phone" in line:
            return
        if "com.google.android" in line:
            S.adb("shell", "input", "keyevent", "KEYCODE_BACK"); time.sleep(1.5)
        else:
            S.adb("shell", "am", "start", "-n", "app.luke.phone/.MainActivity"); time.sleep(4)


def burst(name, n):
    d = os.path.join(S.SHOTS, "frames-" + name + "-" + LOOK)
    os.makedirs(d, exist_ok=True)
    for i in range(n):
        with open(os.path.join(d, f"{i:02d}.png"), "wb") as f:
            f.write(S.adb("exec-out", "screencap", "-p", out=True))


def main():
    S.check_device()
    log = open(os.path.join(S.SHOTS, "mock.log"), "w", encoding="utf-8")
    mock = subprocess.Popen([sys.executable, os.path.join(HERE, "..", "phonesimple_build", "mock_simple.py"), "--port", "8766", "--code", "123456"],
                            stdout=log, stderr=subprocess.STDOUT)
    try:
        time.sleep(2)
        S.adb("install", "-r", APK)
        S.adb("shell", "settings", "put", "global", "animator_duration_scale", "1")
        S.adb("shell", "cmd", "uimode", "night", "no")
        S.adb("shell", "am", "force-stop", "app.luke.phone")
        S.adb("shell", "pm", "clear", "app.luke.phone")
        S.adb("shell", "pm", "grant", "app.luke.phone", "android.permission.POST_NOTIFICATIONS")
        S.adb("shell", "pm", "grant", "app.luke.phone", "android.permission.RECORD_AUDIO")
        S.adb("shell", "am", "start", "-n", "app.luke.phone/.MainActivity")
        time.sleep(6)
        # the pairing screen: type into the six boxes
        S.tap("Digit 1 of 6"); time.sleep(0.8)
        S.typ("1234"); time.sleep(1)
        S.shot("pair-typing")
        S.adb("shell", "input", "keyevent", "KEYCODE_DEL"); time.sleep(0.5)
        S.adb("shell", "input", "keyevent", "KEYCODE_DEL"); time.sleep(0.8)
        S.shot("pair-backspace")
        # the QR code's link fills the boxes (and the address)
        S.adb("shell", "am", "start", "-a", "android.intent.action.VIEW", "-d", "luke-pair://10.0.2.2:8766?code=123456", "app.luke.phone")
        time.sleep(4)
        S.adb("shell", "input", "keyevent", "KEYCODE_BACK"); time.sleep(1)       # the keyboard away
        S.shot("pair-link")
        for _ in range(3):
            t = texts()
            if "Message to Luke" in t or "Hold to talk" in t or "Talk to Luke" in t:
                break
            S.tap("Pair", exact_only=True); time.sleep(8)
        time.sleep(2)
        # The key events above (DEL, BACK) took the emulator out of touch mode, so Android gave the message box the focus
        # and the keyboard came up (a test artefact: a finger on the soft keyboard stays in touch mode). The app is
        # started again (it stays paired) with a tap first, in touch mode. Never BACK here: on the Luke tab it leaves
        # the app.
        S.adb("shell", "input", "tap", "540", "200"); time.sleep(0.5)                  # the header: touch mode again
        S.adb("shell", "am", "force-stop", "app.luke.phone"); time.sleep(1)
        S.adb("shell", "am", "start", "-n", "app.luke.phone/.MainActivity"); time.sleep(5)
        front()
        if LOOK == "light":
            S.tab("Settings"); time.sleep(2); S.tap("Light", exact_only=True); time.sleep(1.5)
        S.tab("Luke"); time.sleep(10)
        front()
        S.shot("luke-bottom")
        swipe(1350, 1950, 3)
        S.shot("luke-readback")                     # the header compact while reading back up
        swipe(1350, 1950, 6)
        S.shot("luke-top")
        S.tab("Projects"); time.sleep(3)
        S.shot("projects")
        S.tab("Sessions"); time.sleep(4)
        S.shot("sessions")
        S.tab("Settings"); time.sleep(2)
        S.shot("settings")
        S.tap("More", exact_only=True); time.sleep(1.5)
        S.shot("settings-more")
        if FRAMES:
            S.adb("shell", "settings", "put", "global", "animator_duration_scale", "10")
            time.sleep(1)
            S.tab("Projects"); burst("tab", 10)
            time.sleep(3)
            # the session view's question sheet (the mock's Kestrel Forge session is asking): it rises on the spring
            S.tab("Sessions"); time.sleep(4)
            b = S.find("Kestrel Forge")
            if b:
                S.adb("shell", "input", "tap", str((b[0] + b[2]) // 2), str((b[1] + b[3]) // 2))
                burst("sheet", 14)
            S.adb("shell", "settings", "put", "global", "animator_duration_scale", "1")
            time.sleep(2)
            S.shot("sheet-open")
    finally:
        S.adb("shell", "settings", "put", "global", "animator_duration_scale", "1")
        mock.terminate()
        log.close()


if __name__ == "__main__":
    main()
