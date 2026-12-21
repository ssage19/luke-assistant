"""1.3 on the Android app, on MY emulator only (emulator-5590; redesign_build's check_device stops on anything else),
against mock_13.py on 8766; never Luke's ports, never a physical phone.

    python shoot_13.py <dark|light>

Pairs through the luke-pair:// link, then: the Luke tab (a reminder card, a result card, the brief and a hand-off as
Luke's lines), Done on the reminder, Today (top and scrolled), Settings > More (connections, scheduled, record), the
Record (actions and sent out), a session's More menu (Continue on PC). Writes shots/<scheme>/ (git-ignored).
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "redesign_build"))
LOOK = sys.argv[1] if len(sys.argv) > 1 else "dark"
sys.argv = [sys.argv[0], LOOK, "-"]
import shoot_android as S  # noqa: E402

S.SHOTS = os.path.join(HERE, "shots", LOOK)
os.makedirs(S.SHOTS, exist_ok=True)
seen = []


def has(t):
    return any(t.lower() in (x or "").lower() or t.lower() in (d or "").lower() for x, d, _ in S.nodes())


def expect(t, what):
    for _ in range(8):
        if has(t):
            seen.append(("ok", what)); print("ok:", what, flush=True); return True
        time.sleep(1)
    seen.append(("FAIL", what)); print("FAIL:", what, flush=True); return False


def swipe_up(n=1):
    for _ in range(n):
        S.adb("shell", "input", "swipe", "540", "1800", "540", "700", "350"); time.sleep(0.8)


def main():
    S.check_device()
    S.adb("install", "-r", S.APK)
    S.adb("shell", "cmd", "uimode", "night", "yes" if LOOK == "dark" else "no")
    S.adb("shell", "am", "force-stop", "app.luke.phone")
    S.adb("shell", "pm", "clear", "app.luke.phone")
    S.adb("shell", "pm", "grant", "app.luke.phone", "android.permission.POST_NOTIFICATIONS")
    S.adb("shell", "am", "start", "-a", "android.intent.action.VIEW", "-d", "luke-pair://10.0.2.2:8766?code=123456", "app.luke.phone")
    time.sleep(9)
    S.tab("Luke")                            # make sure the Luke tab is shown (a tap, which also puts us in touch mode)
    S.tap("more waiting", tries=4)           # the reminder sorts after the permission and the question (the PC's order)
    time.sleep(1)
    S.adb("shell", "input", "swipe", "540", "1050", "540", "350", "400"); time.sleep(1)     # the strip scrolls on its own
    expect("Call the garage", "a reminder card on the Luke tab")
    expect("Snooze 10 min", "its Snooze 10 min")
    S.shot("luke-cards")
    expect("Budget is done", "a workbench result card")
    swipe_up(2)
    expect("Continue Kestrel Forge on your phone.", "a hand-off as Luke's line")
    S.shot("luke-lines")
    S.tap("Mark “Call the garage” done")
    S.shot("reminder-done", wait=0.6)
    S.tab("Today")
    expect("Stand-up", "Today: next")
    expect("Overlaps Dentist", "Today: the overlap")
    S.shot("today-top")
    swipe_up(2)
    expect("Your list", "Today: your list")
    S.shot("today-list")
    swipe_up(3)
    S.shot("today-bottom")
    S.tab("Settings")
    time.sleep(1)
    S.tap("More", exact_only=True)
    time.sleep(1)
    swipe_up(1)
    expect("Work mail", "Settings: connections")
    expect("couldn't read", "Settings: a connection that could not be read")
    S.shot("settings-connections")
    swipe_up(1)
    expect("Tomorrow 02:00", "Settings: scheduled")
    S.shot("settings-more")
    S.tap("What Luke did, and what left the PC")
    expect("Today Luke did two things for you", "Record: the header sentence")
    S.shot("record-actions")
    S.tap("Sent out", exact_only=True)
    expect("1,234 characters", "Record: sent out")
    S.shot("record-sent")
    S.tab("Sessions")
    S.tap("Kestrel Forge")
    time.sleep(2)
    S.tap("More actions for Kestrel Forge")
    expect("Continue on PC", "a session's More menu: Continue on PC")
    S.shot("session-more")
    print(f"{sum(1 for s, _ in seen if s == 'ok')} ok, {sum(1 for s, _ in seen if s != 'ok')} failed", flush=True)


if __name__ == "__main__":
    main()
