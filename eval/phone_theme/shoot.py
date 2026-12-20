"""Screenshot every screen of the LUKE app on MY emulator (emulator-5590) against the mock server on 8766.
    python shoot.py <shots_dir>
Never touches the physical phone or the real Luke (8755)."""
import os
import subprocess
import sys
import time

os.environ["SHOTS"] = sys.argv[1]
sys.path.insert(0, os.path.dirname(__file__))
import emu  # noqa: E402

emu.SHOTS = sys.argv[1]
A = emu.adb


def tap_any(*names):
    for _ in range(8):
        for n in names:
            if emu.find(n):
                return emu.tap(n, 1)
        time.sleep(1)
    print("not found:", names)
    return False


def shot(n):
    time.sleep(1.2)
    with open(os.path.join(emu.SHOTS, n + ".png"), "wb") as f:
        f.write(A("exec-out", "screencap", "-p", out=True))
    print("shot", n, flush=True)


A("shell", "am", "force-stop", "app.luke.phone")
A("shell", "pm", "clear", "app.luke.phone")
A("shell", "pm", "grant", "app.luke.phone", "android.permission.POST_NOTIFICATIONS")
A("shell", "pm", "grant", "app.luke.phone", "android.permission.RECORD_AUDIO")
A("shell", "am", "start", "-n", "app.luke.phone/.MainActivity")
time.sleep(5)
shot("1_pair_empty")
tap_any("Luke's address", "tailnet.ts.net"); time.sleep(0.5); emu.typ("http://10.0.2.2:8766")
A("shell", "input", "keyevent", "KEYCODE_BACK")
tap_any("Six-digit pairing code", "000000"); time.sleep(0.5); emu.typ("123456")
A("shell", "input", "keyevent", "KEYCODE_BACK")
shot("1_pair_filled")
emu.tap("PAIR")
time.sleep(6)
shot("2_chat_home")
tap_any("Message to Luke", "Write to Luke"); time.sleep(0.5); emu.typ("Tell Yarrow Panel to go ahead with option two")
A("shell", "input", "keyevent", "KEYCODE_BACK")
time.sleep(0.5)
emu.tap("SEND")
time.sleep(1.0)
shot("3_chat_thinking")
time.sleep(5)
shot("3_chat_offer")
emu.tap("REVIEW")
time.sleep(2)
shot("4_answer_draft")
emu.tap("REVIEW")
time.sleep(3)
shot("5_review_card")
emu.tap("CANCEL")
time.sleep(3)
shot("6_board")
A("shell", "input", "swipe", "540", "1800", "540", "600", "400")
shot("6_board_scrolled")
emu.tap("SETTINGS")
time.sleep(2)
shot("7_settings")
A("shell", "input", "swipe", "540", "1800", "540", "600", "400")
shot("7_settings_scrolled")
# hold to talk: hold the mic for 3 s in the background and shoot while it is held
A("shell", "input", "keyevent", "KEYCODE_BACK")   # Settings -> back -> the conversation
time.sleep(2)
b = emu.find("HOLD TO TALK")
if b:
    x, y = (b[0] + b[2]) // 2, (b[1] + b[3]) // 2
    p = subprocess.Popen([emu.ADB, *emu.DEV, "shell", "input", "swipe", str(x), str(y), str(x), str(y), "3500"])
    time.sleep(1.0)
    shot("8_mic_recording")
    p.wait()
    time.sleep(0.6)
    shot("8_mic_after")



