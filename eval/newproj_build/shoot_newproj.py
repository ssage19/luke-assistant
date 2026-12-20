"""Screens of the Android app's folder browser and New Folder (1.2.0) on MY emulator only (emulator-5590; the shared
helper's check_device stops on anything else, and every adb call carries -s emulator-5590), against mock_newproj.py on
8766; never Luke's ports.

    python shoot_newproj.py [dark|light] [apk]

Writes shots/<screen>-<look>.png (git-ignored): browse-empty, browse-top, browse-down, newfolder-error,
newfolder-refused, made-folder, made-folder-bottom.
"""
import os
import subprocess
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "redesign_build"))
LOOK = sys.argv[1] if len(sys.argv) > 1 else "dark"
APK = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "..", "..", "android", "LUKE-debug.apk")
sys.argv = [sys.argv[0], LOOK, "-"]
import shoot_android as S  # noqa: E402

S.SHOTS = os.path.join(HERE, "shots")
os.makedirs(S.SHOTS, exist_ok=True)
MOCK = "http://127.0.0.1:8766"


def texts():
    return " | ".join((t or d) for t, d, _ in S.nodes())


def swipe(y0, y1, n=1):
    for _ in range(n):
        S.adb("shell", "input", "swipe", "540", str(y0), "540", str(y1), "250"); time.sleep(0.6)


def clear_field(n=20):
    S.adb("shell", "input", "keyevent", "KEYCODE_MOVE_END")
    S.adb("shell", "input", "keyevent", *(["67"] * n))


def main():
    S.check_device()
    log = open(os.path.join(S.SHOTS, "mock.log"), "w", encoding="utf-8")
    mock = subprocess.Popen([sys.executable, os.path.join(HERE, "mock_newproj.py"), "--port", "8766", "--code", "123456", "--empty"],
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
        S.tab("Sessions"); time.sleep(3)
        S.tap("Start new work in a project"); time.sleep(3)
        S.tap("Browse Folders", exact_only=True); time.sleep(3)
        S.shot("browse-empty")
        urllib.request.urlopen(MOCK + "/mock/roots?on=1").read()
        S.tap("Check Again"); time.sleep(3)
        S.shot("browse-top")
        S.tap("Open Experiments"); time.sleep(3)
        S.shot("browse-down")
        S.tap("Make a new folder in"); time.sleep(1.5)
        S.tap("Folder name", exact_only=True); time.sleep(1)
        S.typ("CON"); time.sleep(1)
        S.shot("newfolder-error")
        clear_field(); S.typ("Sound Sketch"); time.sleep(1)
        S.tap("Make Folder", exact_only=True); time.sleep(2.5)
        S.shot("newfolder-refused")
        clear_field(); S.typ("Wren Mill"); time.sleep(1)
        S.tap("Make Folder", exact_only=True); time.sleep(3)
        S.shot("made-folder")
        swipe(1700, 700, 2)
        S.shot("made-folder-bottom")
        print(texts(), flush=True)
    finally:
        mock.terminate()
        log.close()


if __name__ == "__main__":
    main()
