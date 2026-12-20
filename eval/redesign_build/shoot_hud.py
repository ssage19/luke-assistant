"""The Android app after the four HUD-character changes (2026-12-18): every screen and the top bar in each state, in one
appearance chosen in the app's own Settings > Appearance (the phone itself stays LIGHT; the pairing shot is always dark, so "dark" also shows that Dark is the
default on a light phone). On emulator-5590 only, against mock_plus.py on 8766; never Luke's ports.

    python shoot_hud.py <dark|light> <mock_pid_file>
"""
import os
import subprocess
import sys
import time

from PIL import Image

LOOK = sys.argv[1]
PIDFILE = sys.argv[2]
sys.argv = [sys.argv[0], LOOK, PIDFILE]
import shoot_android as S  # noqa: E402

BAR_H = 290          # status bar + wordmark row + the 28 dp band, at 1080 x 2400


def grab():
    raw = S.adb("exec-out", "screencap", "-p", out=True)
    p = os.path.join(S.SHOTS, "_tmp.png")
    with open(p, "wb") as f:
        f.write(raw)
    return Image.open(p).convert("RGB")


def save_bar(img, state):
    img.crop((0, 0, img.width, BAR_H)).save(os.path.join(S.SHOTS, f"bar-{state}-{LOOK}.png"))
    print("bar", state, LOOK, flush=True)


def violet_dot(img):
    """The emblem's dot turns violet while he speaks: any clearly violet pixel in the emblem's square."""
    for x in range(290, 420, 2):
        for y in range(90, 170, 2):
            r, g, b = img.getpixel((x, y))
            if r > 140 and b > 170 and g < 130 and r - g > 60:
                return True
    return False


def main():
    S.check_device()
    S.adb("shell", "settings", "put", "global", "animator_duration_scale", "1")
    S.adb("install", "-r", S.APK)
    S.adb("shell", "cmd", "uimode", "night", "no")                       # the phone is light in both runs
    S.adb("shell", "am", "force-stop", "app.luke.phone")
    S.adb("shell", "pm", "clear", "app.luke.phone")
    S.adb("shell", "pm", "grant", "app.luke.phone", "android.permission.POST_NOTIFICATIONS")
    S.adb("shell", "pm", "grant", "app.luke.phone", "android.permission.RECORD_AUDIO")
    S.adb("shell", "am", "start", "-n", "app.luke.phone/.MainActivity")
    time.sleep(5)
    S.tap("Luke's address"); time.sleep(0.5); S.typ("http://10.0.2.2:8766")
    S.tap("Six-digit pairing code"); time.sleep(0.5); S.typ("123")
    S.adb("shell", "input", "keyevent", "KEYCODE_BACK")
    S.shot("pairing")
    S.tap("Six-digit pairing code"); time.sleep(0.5); S.typ("456")
    S.adb("shell", "input", "keyevent", "KEYCODE_BACK"); time.sleep(0.5)
    S.tap("Pair", exact_only=True)
    time.sleep(6)
    S.shot("conversation")
    # settings: the Appearance row, and Luke's voice on so a reply is spoken
    S.tab("Settings"); time.sleep(2)
    if LOOK == "light":                     # chosen in the app's own setting, as the user would (applies at once)
        S.tap("Light", exact_only=True); time.sleep(1.5)
    S.shot("settings", wait=0.5)
    img = grab()
    top, bottom = S.find("Appearance"), S.find("Dark is Luke's look")
    if top and bottom:
        img.crop((0, max(0, top[1] - 20), img.width, bottom[3] + 20)).save(os.path.join(S.SHOTS, f"appearance-row-{LOOK}.png"))
        print("appearance row", LOOK, flush=True)
    S.tap("Luke's voice", exact_only=True); time.sleep(0.5)
    S.adb("shell", "input", "swipe", "540", "1900", "540", "700", "400")
    S.shot("settings-more")
    S.tab("Luke"); time.sleep(2.5)
    save_bar(grab(), "idle")
    S.tap("Message to Luke"); time.sleep(0.4); S.typ("What needs me")
    S.adb("shell", "input", "keyevent", "KEYCODE_BACK"); time.sleep(0.4)
    S.tap("Send to Luke")
    time.sleep(0.25)
    save_bar(grab(), "thinking")
    time.sleep(0.9)
    save_bar(grab(), "writing")
    end = time.time() + 12
    while time.time() < end:
        img = grab()
        if violet_dot(img):
            save_bar(img, "speaking")
            break
        time.sleep(0.15)
    else:
        print("speaking not caught", flush=True)
    time.sleep(2)
    b = S.find("Hold to talk to Luke")
    if b:
        x, y = (b[0] + b[2]) // 2, (b[1] + b[3]) // 2
        p = subprocess.Popen([S.ADB, *S.DEV, "shell", "input", "swipe", str(x), str(y), str(x), str(y), "3000"])
        time.sleep(1.4)
        save_bar(grab(), "listening")
        S.shot("talk-listening", wait=0.1)
        p.wait()
    time.sleep(4)
    S.tap("Message to Luke"); time.sleep(0.4); S.typ("Tell Kestrel Forge to go ahead with option two")
    S.adb("shell", "input", "keyevent", "KEYCODE_BACK"); time.sleep(0.4)
    S.tap("Send to Luke")
    time.sleep(6)
    S.shot("conversation-offer")
    S.tab("Projects")
    S.shot("projects", wait=3)
    S.tab("Sessions")
    S.shot("sessions", wait=3)
    S.tap("Kestrel Forge, asking you")
    S.shot("session-prompt", wait=3)
    S.adb("shell", "input", "keyevent", "KEYCODE_BACK"); time.sleep(1)
    S.tap("New Task")
    S.shot("new-task", wait=3)
    S.adb("shell", "input", "keyevent", "KEYCODE_BACK"); time.sleep(1)
    S.tab("Luke")
    pid = int(open(PIDFILE).read().strip())
    subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True)
    time.sleep(1)
    S.tab("Projects"); time.sleep(12)
    S.tab("Luke")
    S.shot("offline", wait=4)


if __name__ == "__main__":
    main()
