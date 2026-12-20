"""The Android app's live cards, answers, summary lines, header status, Settings > Model and the pairing link
(2026-12-18), on MY emulator only (emulator-5590), against mock_cards.py on 8766; never Luke's ports.

    python shoot_cards.py <dark|light>

Starts mock_cards.py itself (and stops it by the pid it started). Screens go to eval/phoneux_build/shots/android/.
Pairing goes through the luke-pair:// link (adb `am start -d`), as a camera scanning the PC's QR code would open it.
"""
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "redesign_build"))
LOOK = sys.argv[1] if len(sys.argv) > 1 else "dark"
sys.argv = [sys.argv[0], LOOK, "-"]
import shoot_android as S  # noqa: E402

S.SHOTS = os.path.join(HERE, "shots", "android")
os.makedirs(S.SHOTS, exist_ok=True)
S.APK = os.path.join(HERE, "..", "..", "android", "LUKE-debug.apk")
ok = bad = 0


def check(c, what):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    print(("ok   " if c else "FAIL ") + what, flush=True)


def shot(name, wait=1.5):
    time.sleep(wait)
    raw = S.adb("exec-out", "screencap", "-p", out=True)
    with open(os.path.join(S.SHOTS, f"{name}-{LOOK}.png"), "wb") as f:
        f.write(raw)
    print("shot", name, LOOK, flush=True)


def texts():
    return " | ".join((t or d) for t, d, _ in S.nodes())


def main():
    S.check_device()
    log = open(os.path.join(HERE, "shots", f"mock-{LOOK}.log"), "w", encoding="utf-8")
    mock = subprocess.Popen([sys.executable, os.path.join(HERE, "mock_cards.py"), "--port", "8766", "--code", "123456"],
                            stdout=log, stderr=subprocess.STDOUT)
    try:
        time.sleep(2)
        S.adb("install", "-r", S.APK)
        S.adb("shell", "cmd", "uimode", "night", "no")
        S.adb("shell", "am", "force-stop", "app.luke.phone")
        S.adb("shell", "pm", "clear", "app.luke.phone")
        S.adb("shell", "pm", "grant", "app.luke.phone", "android.permission.POST_NOTIFICATIONS")
        S.adb("shell", "pm", "grant", "app.luke.phone", "android.permission.RECORD_AUDIO")
        # the QR code's link opens the app and pairs it (the address and the code come from the link)
        S.adb("shell", "am", "start", "-a", "android.intent.action.VIEW", "-d", "luke-pair://10.0.2.2:8766?code=123456", "app.luke.phone")
        time.sleep(8)
        t = texts()
        if "Message to Luke" not in t and "Hold to talk" not in t:
            # seen on this emulator after a reinstall: the first request failed (ProtocolException) although the mock
            # answered 200; the link has filled in the address and the code, so Pair is pressed once more
            print("note: the first pairing attempt failed:", [x for x in t.split(" | ") if "reach" in x or "paired" in x.lower()][:2], flush=True)
            check("10.0.2.2:8766" in t and "123456" in t.replace(" ", ""), "the link filled in the address and the code")
            for _ in range(3):
                S.tap("Pair", exact_only=True); time.sleep(8)
                t = texts()
                if "Message to Luke" in t or "Hold to talk" in t:
                    break
        check("Message to Luke" in t or "Hold to talk" in t, "the luke-pair:// link paired the app (the Luke tab is shown)")
        if LOOK == "light":
            S.tab("Settings"); time.sleep(2); S.tap("Light", exact_only=True); time.sleep(1.5); S.tab("Luke"); time.sleep(2)
        time.sleep(8)                              # the board and the sessions are read every 8 s
        t = texts()
        check("Heron Pass wants to run three commands" in t, "permission card: “… wants to run three commands”")
        check("Allow" in t and "Deny" in t, "Allow / Deny")
        check("via Claude" in t and "About Kestrel Forge" in t, "header: via Claude · Away · About Kestrel Forge")
        shot("luke-cards")
        S.tap("Allow", exact_only=True)
        time.sleep(0.3)
        check("answered" in texts().lower(), "Allow: “Answered” at once")
        shot("luke-answered", wait=0.1)
        time.sleep(12)
        check("Heron Pass — allowed" in texts(), "the card went and left a quiet line")
        shot("luke-after-allow")
        seen = texts()
        for _ in range(4):                          # the strip scrolls on its own: the cards below the first two
            S.adb("shell", "input", "swipe", "540", "1150", "540", "450", "300"); time.sleep(0.8)
            seen += texts()
        check("Kestrel Forge is asking" in seen, "the session's question is a card, its options as buttons")
        check("Your Claude account is near its usage limit" in seen, "the usage card")
        shot("luke-cards-scrolled")
        S.tab("Projects"); time.sleep(3)
        t = texts()
        for _ in range(3):
            if "Yes to Kestrel Forge" in t:
                break
            S.adb("shell", "input", "swipe", "540", "1700", "540", "900", "400"); time.sleep(1)
            t = texts()
        check("Yes to Kestrel Forge" in t and "No to Kestrel Forge" in t, "Projects: Yes / No / Reply… on a yes-or-no question")
        shot("projects-yesno")
        S.tab("Sessions"); time.sleep(4)
        t = texts()
        for _ in range(4):                          # the open sessions sit under the inbox
            if "Kestrel Forge, asking you" in t:
                break
            S.adb("shell", "input", "swipe", "540", "1700", "540", "800", "400"); time.sleep(1)
            t = texts()
        check("Asking you: Kestrel Forge is ready to tag" in t or "Asking you:" in t, "Sessions: one line each (“Asking you: …”)")
        check("Working" in t, "Sessions: “Working · …”")
        shot("sessions-summary")
        S.tap("Kestrel Forge, asking you"); time.sleep(3)
        shot("session-summary")
        S.adb("shell", "input", "keyevent", "KEYCODE_BACK"); time.sleep(1)
        S.tab("Settings"); time.sleep(2)
        S.adb("shell", "input", "swipe", "540", "1700", "540", "900", "400"); time.sleep(1)
        t = texts()
        check("Claude (your account)" in t and "Sonnet" in t, "Settings: the model, read-only")
        shot("settings-model")
        S.tab("Luke"); time.sleep(2)
        for _ in range(3):                          # to the top of the conversation
            S.adb("shell", "input", "swipe", "540", "1350", "540", "1700", "200"); time.sleep(0.5)
        t = texts()
        check("Show earlier (" in t, "Show earlier over yesterday's lines")
        S.tap("Show earlier (", tries=3); time.sleep(1)
        check("An old question from two days ago" in texts(), "Show earlier shows them")
        check("from your phone" in t, "the phone icon on a line from the phone")
        shot("luke-history")
    finally:
        mock.terminate()
        log.close()
    print(f"\n{ok} passed, {bad} failed")


if __name__ == "__main__":
    main()
