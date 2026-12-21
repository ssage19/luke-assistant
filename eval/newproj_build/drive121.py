"""One step on MY emulator (emulator-5590 only, through redesign_build/shoot_android.py), for driving the 1.2.1 screens
by hand against mock_newproj.py on 8766:

    python drive121.py texts | tap <words> | tapx <words> | tab <name> | type <text> | key <code> | shot <name>
                       | swipe <y0> <y1> | xy <x> <y>
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "redesign_build"))
cmd, args = sys.argv[1], sys.argv[2:]
sys.argv = [sys.argv[0], "dark", "-"]
import shoot_android as S  # noqa: E402

S.SHOTS = os.path.join(HERE, "shots")
S.check_device()
if cmd == "texts":
    for t, d, b in S.nodes():
        if t or d:
            print(repr(t), repr(d), b)
elif cmd == "tap":
    S.tap(" ".join(args), tries=3)
elif cmd == "tapx":
    S.tap(" ".join(args), tries=3, exact_only=True)
elif cmd == "tab":
    S.tab(args[0])
elif cmd == "type":
    S.typ(" ".join(args))
elif cmd == "key":
    S.adb("shell", "input", "keyevent", *args)
elif cmd == "shot":
    S.shot(args[0], wait=0.3)
elif cmd == "swipe":
    S.adb("shell", "input", "swipe", "540", args[0], "540", args[1], "300")
elif cmd == "xy":
    S.adb("shell", "input", "tap", args[0], args[1])
