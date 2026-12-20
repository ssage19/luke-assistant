"""The top bar (his name, the core dot, the voice line) in each state, light and dark, on emulator-5590 only, against
mock_plus.py on 8766. Also checks that an answer the server refuses loses its optimistic "Answered".

    python shoot_bar.py <light|dark>
"""
import os
import subprocess
import sys
import time

from PIL import Image

SCHEME = sys.argv[1]
sys.argv = [sys.argv[0], SCHEME, "unused"]
import shoot_android as S  # noqa: E402

BAR_H = 262          # status bar + name row + voice line, at 1080 x 2400


def grab():
    raw = S.adb("exec-out", "screencap", "-p", out=True)
    p = os.path.join(S.SHOTS, "_tmp.png")
    with open(p, "wb") as f:
        f.write(raw)
    return Image.open(p).convert("RGB")


def save_bar(img, state):
    out = os.path.join(S.SHOTS, f"bar-{state}-{SCHEME}.png")
    img.crop((0, 0, img.width, BAR_H)).save(out)
    print("bar", state, SCHEME, flush=True)


def dot_colour(img):
    """The core dot sits right of the name; return its most saturated pixel."""
    best, bs = None, -1
    for x in range(170, 260):
        for y in range(100, 150):
            r, g, b = img.getpixel((x, y))
            s = max(r, g, b) - min(r, g, b)
            if s > bs:
                best, bs = (r, g, b), s
    return best


def main():
    S.check_device()
    S.adb("shell", "settings", "put", "global", "animator_duration_scale", "1")
    S.adb("install", "-r", S.APK)
    S.adb("shell", "cmd", "uimode", "night", "yes" if SCHEME == "dark" else "no")
    S.adb("shell", "am", "force-stop", "app.luke.phone")
    S.adb("shell", "pm", "clear", "app.luke.phone")
    S.adb("shell", "pm", "grant", "app.luke.phone", "android.permission.POST_NOTIFICATIONS")
    S.adb("shell", "pm", "grant", "app.luke.phone", "android.permission.RECORD_AUDIO")
    S.adb("shell", "am", "start", "-n", "app.luke.phone/.MainActivity")
    time.sleep(5)
    S.tap("Luke's address"); time.sleep(0.5); S.typ("http://10.0.2.2:8766")
    S.tap("Six-digit pairing code"); time.sleep(0.5); S.typ("123456")
    S.adb("shell", "input", "keyevent", "KEYCODE_BACK"); time.sleep(0.5)
    S.tap("Pair", exact_only=True)
    time.sleep(6)
    # Luke's voice on, so a reply is spoken (the mock sends a short tone)
    S.tab("Settings"); time.sleep(1.5)
    S.tap("Luke's voice", exact_only=True); time.sleep(0.5)
    S.tab("Luke"); time.sleep(2)
    save_bar(grab(), "idle")
    # thinking: the mock thinks for 0.8 s before it writes
    S.tap("Message to Luke"); time.sleep(0.4); S.typ("What needs me")
    S.adb("shell", "input", "keyevent", "KEYCODE_BACK"); time.sleep(0.4)
    S.tap("Send to Luke")
    time.sleep(0.25)
    save_bar(grab(), "thinking")
    time.sleep(0.9)
    save_bar(grab(), "writing")
    # speaking: watch the core dot turn violet
    end = time.time() + 12
    while time.time() < end:
        img = grab()
        r, g, b = dot_colour(img)
        if r > 150 and b > 180 and g < 140:
            save_bar(img, "speaking")
            break
        time.sleep(0.15)
    else:
        print("speaking not caught (the emulator may have no audio output)", flush=True)
    time.sleep(2)
    # listening: hold the talk button for 3 s
    b = S.find("Hold to talk to Luke")
    if b:
        x, y = (b[0] + b[2]) // 2, (b[1] + b[3]) // 2
        p = subprocess.Popen([S.ADB, *S.DEV, "shell", "input", "swipe", str(x), str(y), str(x), str(y), "3000"])
        time.sleep(1.4)
        save_bar(grab(), "listening")
        S.shot("talk-listening", wait=0.1)
        p.wait()
        S.shot("talk-heard", wait=0.15)
    time.sleep(4)
    # an answer the server refuses (the mock has no answer route): "Answered" must go back
    S.tab("Sessions"); time.sleep(3)
    S.tap("Kestrel Forge, asking you"); time.sleep(3)
    S.tap("Option 2")
    time.sleep(0.2)
    seen = any(t == "Answered. Waiting for the session…" for t, d, _ in S.nodes())
    time.sleep(2.5)
    after = any(t == "Answered. Waiting for the session…" for t, d, _ in S.nodes())
    print(f"optimistic Answered shown: {seen}; still shown after the refusal: {after}", flush=True)
    S.shot("answer-refused")


if __name__ == "__main__":
    main()
