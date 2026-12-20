"""The phone's go-ahead at a prompt (2026-12-16): _allow_prompt with stand-ins for the session list, the screen and the
key press (nothing real is read or pressed).
    D:\\LUKE\\interface\\server-venv\\Scripts\\python.exe t_phone_allow.py
"""
import sys
IFACE = next(p for p in __import__("pathlib").Path(__file__).resolve().parents if (p / "interface" / "luke_server.py").exists()) / "interface"
sys.path.insert(0, str(IFACE))
import luke_phone as P

ok = bad = 0


def check(c, what):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    print(("ok   " if c else "FAIL ") + what)


PROMPT = {"sure": True, "sig": "s1", "options": [{"n": 1, "text": "Yes"}, {"n": 2, "text": "Yes, and don't ask again"}, {"n": 3, "text": "No"}]}
CH = {"id": "host:aa", "term": "aa", "hosted": True, "state": "prompt", "name": "The Anchored"}
screen = {"state": "prompt", "prompt": PROMPT}
pressed = []
P._channels = lambda: [CH]
P._pick_open = lambda p, live: (CH if p["name"] == "The Anchored" else None, 1)
P._hosted_now = lambda c: (screen["state"], screen["prompt"])
P.phone_session_answer = lambda dev, d, watch=True: (pressed.append((dev["device_id"], d)) or (200, {"ok": True}))
row = {"id": "p2", "name": "The Anchored"}

said = "You cannot give the anchor the permission, whatever it's asking for, just tell it to proceed."
line = P._allow_prompt("d1", row, "Proceed.", said)
check(line == "Done. I've allowed The Anchored to go ahead." and pressed == [("d1", {"id": "host:aa", "sig": "s1", "n": 1})],
      f"the user's sentence presses Yes ({line!r}, {pressed})")
for s, m in [("tell it to go ahead", "Go ahead."), ("approve it", "Approved."), ("proceed", "Proceed.")]:
    pressed.clear()
    check(P._allow_prompt("d1", row, m, s) and pressed, f"go-ahead: {s!r}")
for s, m in [("what is it asking for?", "What are you asking for?"), ("tell it to push the commits", "Push the 47 commits to main."),
             ("does it need my permission?", "Do you need permission?")]:
    pressed.clear()
    check(P._allow_prompt("d1", row, m, s) is None and not pressed, f"not a go-ahead: {s!r}")
pressed.clear()
screen["state"], screen["prompt"] = "input", None
check(P._allow_prompt("d1", row, "Proceed.", "tell it to proceed") is None and not pressed, "no prompt open: a normal tell")
screen["state"], screen["prompt"] = "prompt", dict(PROMPT, sure=False)
check(P._allow_prompt("d1", row, "Proceed.", "tell it to proceed") is None and not pressed, "a prompt not read with certainty: nothing pressed")
screen["prompt"] = dict(PROMPT, options=[{"n": 1, "text": "Reword our set lines"}, {"n": 2, "text": "Change the style block"}])
check(P._allow_prompt("d1", row, "Proceed.", "tell it to proceed") is None and not pressed, "a question with no Yes: left for the user")
screen["prompt"] = PROMPT
check(P._allow_prompt("d1", {"id": "p1", "name": "Yarrow Panel"}, "Proceed.", "tell it to proceed") is None, "a project with nothing open in Luke")
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
