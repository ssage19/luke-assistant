"""Screens of the Android app for "Simpler phone apps and the message style" (2026-12-19), on MY emulator only
(emulator-5590; shoot_android.check_device stops on anything else), against mock_simple.py on 8766; never Luke's ports.

    python shoot_android.py <label> <dark|light> [apk]

Luke (top and bottom of the conversation), Projects, Sessions, one session, Settings (top and bottom).
Writes shots/android-<label>/<screen>-<look>.png (git-ignored).
"""
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "redesign_build"))
LABEL = sys.argv[1] if len(sys.argv) > 1 else "after"
LOOK = sys.argv[2] if len(sys.argv) > 2 else "dark"
APK = sys.argv[3] if len(sys.argv) > 3 else os.path.join(HERE, "..", "..", "android", "LUKE-debug.apk")
sys.argv = [sys.argv[0], LOOK, "-"]
import shoot_android as S  # noqa: E402

S.SHOTS = os.path.join(HERE, "shots", "android-" + LABEL)
os.makedirs(S.SHOTS, exist_ok=True)


def texts():
    return " | ".join((t or d) for t, d, _ in S.nodes())


def swipe(y0, y1, n=1):
    for _ in range(n):
        S.adb("shell", "input", "swipe", "540", str(y0), "540", str(y1), "250"); time.sleep(0.6)


def main():
    S.check_device()
    log = open(os.path.join(S.SHOTS, "mock.log"), "w", encoding="utf-8")
    mock = subprocess.Popen([sys.executable, os.path.join(HERE, "mock_simple.py"), "--port", "8766", "--code", "123456"],
                            stdout=log, stderr=subprocess.STDOUT)
    try:
        time.sleep(2)
        S.adb("install", "-r", APK)
        S.adb("shell", "cmd", "uimode", "night", "no")
        S.adb("shell", "am", "force-stop", "app.luke.phone")
        S.adb("shell", "pm", "clear", "app.luke.phone")
        S.adb("shell", "pm", "grant", "app.luke.phone", "android.permission.POST_NOTIFICATIONS")
        S.adb("shell", "pm", "grant", "app.luke.phone", "android.permission.RECORD_AUDIO")
        S.adb("shell", "am", "start", "-a", "android.intent.action.VIEW", "-d", "luke-pair://10.0.2.2:8766?code=123456", "app.luke.phone")
        time.sleep(8)
        for _ in range(3):
            t = texts()
            if "Message to Luke" in t or "Hold to talk" in t or "Talk to Luke" in t:
                break
            S.tap("Pair", exact_only=True); time.sleep(8)
        if LOOK == "light":
            S.tab("Settings"); time.sleep(2); S.tap("Light", exact_only=True); time.sleep(1.5)
        S.tab("Luke"); time.sleep(10)
        S.shot("luke-bottom")
        swipe(1350, 1950, 8)
        S.shot("luke-top")
        S.tab("Projects"); time.sleep(3)
        S.shot("projects")
        S.tab("Sessions"); time.sleep(4)
        S.shot("sessions")
        S.tap("Kestrel Forge"); time.sleep(3)
        S.shot("session")
        S.adb("shell", "input", "keyevent", "KEYCODE_BACK"); time.sleep(1)
        S.tab("Settings"); time.sleep(2)
        S.shot("settings")
        swipe(1900, 500, 4)
        S.shot("settings-bottom")
    finally:
        mock.terminate()
        log.close()


if __name__ == "__main__":
    main()
