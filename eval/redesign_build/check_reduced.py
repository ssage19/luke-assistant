"""With the emulator's animations off (animator_duration_scale 0): pair afresh with the mock, open a session, answer its
prompt (the mock has no answer route, so the server says no) and shoot the optimistic "Answered" and its correction.
Then turn the animations back on. emulator-5590 only."""
import sys
import time

sys.argv = [sys.argv[0], "light", "unused"]
import shoot_android as S  # noqa: E402

S.check_device()
S.adb("shell", "settings", "put", "global", "animator_duration_scale", "0")
S.adb("shell", "cmd", "uimode", "night", "no")
S.adb("shell", "am", "force-stop", "app.luke.phone")
S.adb("shell", "pm", "clear", "app.luke.phone")
S.adb("shell", "pm", "grant", "app.luke.phone", "android.permission.POST_NOTIFICATIONS")
S.adb("shell", "am", "start", "-n", "app.luke.phone/.MainActivity")
time.sleep(5)
S.tap("Luke's address"); time.sleep(0.5); S.typ("http://10.0.2.2:8766")
S.tap("Six-digit pairing code"); time.sleep(0.5); S.typ("123456")
S.adb("shell", "input", "keyevent", "KEYCODE_BACK"); time.sleep(0.5)
S.tap("Pair", exact_only=True)
time.sleep(5)
S.tab("Sessions")
time.sleep(3)
S.tap("Kestrel Forge, asking you")
S.shot("reduced-session-prompt", wait=2)
S.tap("Option 2")
S.shot("reduced-answered-optimistic", wait=0.15)
S.shot("reduced-answer-refused", wait=3)
S.adb("shell", "settings", "put", "global", "animator_duration_scale", "1")
print("animations back on", flush=True)
