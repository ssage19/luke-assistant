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
# CHANGED ON PURPOSE (2026-12-21, F1): a go-ahead presses only a prompt this turn's context described (its sig)
SEEN = [{"project": "The Anchored", "name": "The Anchored", "session_id": "host:aa", "sig": "s1"}]

said = "You cannot give the anchor the permission, whatever it's asking for, just tell it to proceed."
import luke_phone_chat as C  # noqa: E402
line = P._allow_prompt("d1", row, "Proceed.", said, SEEN)
# CHANGED ON PURPOSE (2026-12-21, A1): a real sentence, misheard ("You can now give..."). It says "cannot", so it is asked
# about once instead of pressed; his yes to that presses it.
check(line and "Reply yes" in line and "The Anchored" in line and not pressed and C._ASKED.get("d1", {}).get("verb") == "answer",
      f"the user's sentence, with a no in it: asked once ({line!r}, {pressed})")
C._ASKED.clear()
for s in ("You can now give the anchor the permission, whatever it's asking for, just tell it to proceed.", "yes, allow it", "tell the anchored yes",
          "allow the anchored to go ahead", "give it permission please", "let the anchored proceed", "approve the anchored's request"):
    pressed.clear()
    line = P._allow_prompt("d1", row, "Proceed.", s, SEEN)
    check(line == "Done. I've allowed The Anchored to go ahead." and pressed == [("d1", {"id": "host:aa", "sig": "s1", "n": 1})], f"a go-ahead: {s!r} ({line!r})")
for s, m in [("tell it to go ahead", "Go ahead."), ("approve it", "Approved."), ("proceed", "Proceed.")]:
    pressed.clear()
    check(P._allow_prompt("d1", row, m, s, SEEN) and pressed, f"go-ahead: {s!r}")
for s, m in [("what is it asking for?", "What are you asking for?"), ("tell it to push the commits", "Push the 47 commits to main."),
             ("does it need my permission?", "Do you need permission?")]:
    pressed.clear()
    check(P._allow_prompt("d1", row, m, s, SEEN) is None and not pressed, f"not a go-ahead: {s!r}")
pressed.clear()
screen["state"], screen["prompt"] = "input", None
check(P._allow_prompt("d1", row, "Proceed.", "tell it to proceed", SEEN) is None and not pressed, "no prompt open: a normal tell")
screen["state"], screen["prompt"] = "prompt", dict(PROMPT, sure=False)
check(P._allow_prompt("d1", row, "Proceed.", "tell it to proceed", SEEN) is None and not pressed, "a prompt not read with certainty: nothing pressed")
screen["prompt"] = dict(PROMPT, options=[{"n": 1, "text": "Reword our set lines"}, {"n": 2, "text": "Change the style block"}])
check(P._allow_prompt("d1", row, "Proceed.", "tell it to proceed", SEEN) is None and not pressed, "a question with no Yes: left for the user")
screen["prompt"] = PROMPT
check(P._allow_prompt("d1", {"id": "p1", "name": "Yarrow Panel"}, "Proceed.", "tell it to proceed", SEEN) is None, "a project with nothing open in Luke")

# another prompt came up while Luke was answering, or none was up when he was asked: nothing pressed, and what it asks now
screen["prompt"] = dict(PROMPT, sig="s9", command="rm -r build", question="Do you want to proceed?")
for seen in (SEEN, []):
    pressed.clear()
    line = P._allow_prompt("d1", row, "Proceed.", "tell it to proceed", seen)
    check(not pressed and line and "has changed" in line and "rm -r build" in line, f"a prompt he was not shown: not pressed ({line!r})")

# only a chat turn may press (F1): a typed reply, or a chained instruction firing, goes the ordinary way and is refused there
import luke_phone_chat  # noqa: E402
luke_phone_chat._named = lambda *a: True
P.route = lambda p, fresh=False, **k: {"how": "refuse", "why": ("permission_wait", "It is showing a prompt.")}
screen["prompt"] = PROMPT
for text in ("Go ahead.", "Yes, go ahead", "Proceed", "Approve both"):
    pressed.clear()
    line, _o = P._act("d1", row, text, False, "The Anchored " + text, False)
    check(not pressed and line == "It is showing a prompt.", f"typed reply {text!r}: no key pressed ({line!r})")
pressed.clear()
line, _o = P._act("d1", row, "Proceed.", False, "tell the anchored to proceed", False, seen=SEEN)
check(len(pressed) == 1 and line.startswith("Done."), f"a chat turn's go-ahead still presses ({line!r})")

# (A1) a no, or words that are part of a message, press nothing whatever the model made of them
C._named = lambda *a: True
C.close_words = lambda *a: True
screen["prompt"] = dict(PROMPT, command="git push --force", question="Do you want to proceed?")
for said, msg in [("don't allow that, tell the anchored to use a dry run first", "Use a dry run first."), ("do not approve it, tell the anchored no", "No."),
                  ("don't let the anchored go ahead", "Don't go ahead."), ("tell the anchored not to go ahead", "Don't go ahead."),
                  ("tell the anchored I don't approve", "I don't approve."), ("tell the anchored it may not continue", "Don't continue."),
                  ("tell the anchored to stop, I never allow force pushes", "Stop."),
                  ("tell the anchored to continue with the tests once that is refused", "Continue with the tests."),
                  ("tell the anchored to allow guests to sign up", "Allow guests to sign up."),
                  ("tell the anchored to accept cookies by default", "Accept cookies by default.")]:
    for m in (msg, "Go ahead."):                            # and when the model turns his no into a go-ahead
        pressed.clear()
        C._ASKED.clear()
        line, _o = P._act("d1", row, m, False, said, False, seen=SEEN)
        check(not pressed and line and "Done" not in line, f"{said!r} as {m!r}: no key pressed ({line!r})")
for s in ("should i allow it", "is the anchored allowed", "are you sure it should proceed", "do you want to proceed", "can i approve it",
          "is it ok to proceed", "has the anchored permission", "do i need to approve it", "allow it if the tests pass", "allow it later", "allow nothing",
          "you allowed the anchored to push", "you've approved it"):
    pressed.clear()
    C._ASKED.clear()
    line, _o = P._act("d1", row, "Go ahead.", False, s, False, seen=SEEN)
    check(not pressed, f"{s!r}: a question or a condition presses nothing ({line!r})")
for s in ("approve the force push", "let it push", "allow the push for the anchored"):
    pressed.clear()
    line, _o = P._act("d1", row, "Go ahead.", False, s, False, seen=SEEN)
    check((len(pressed) == 1) == (s != "let it push"), f"{s!r}, in the prompt's own words ({line!r})")
# (round 3) a session's own question, with choices, is not a permission: no go-ahead presses one of them
screen["prompt"] = dict(PROMPT, kind="ask", title="", command="", question="Should I delete the old branch, or keep it and rename it?",
                        options=[{"n": 1, "text": "Yes, delete it"}, {"n": 2, "text": "No, keep it"}])
for said, m in [("tell the anchored ok, keep the old branch", "OK, keep the old branch."), ("ok tell the anchored to keep it", "OK, keep it."),
                ("tell the anchored yes, rename it", "Yes, rename it."), ("tell the anchored to go ahead", "Go ahead.")]:
    pressed.clear()
    C._ASKED.clear()
    line, _o = P._act("d1", row, m, False, said, False, seen=SEEN)
    check(not pressed and "Done" not in line, f"{said!r} to its own question: no key pressed ({line!r})")
screen["prompt"] = PROMPT
for said, m in [("tell the anchored i'm good thanks", "I'm good, thanks."), ("tell the anchored ok, i'm good", "OK, I'm good."), ("tell the anchored to keep going", "Keep going.")]:
    pressed.clear()
    C._ASKED.clear()
    line, _o = P._act("d1", row, m, False, said, False, seen=SEEN)
    check(not pressed, f"{said!r}: how he feels, or keep going, allows nothing ({line!r})")
# the model writes an answer although his words refuse
import luke_brain  # noqa: E402
luke_brain._find_hosted = lambda name: (CH, "")
for said, args, want in [("don't allow that", ["The Anchored", "yes"], True), ("don't allow that", ["The Anchored", "1"], True),
                         ("don't allow that", ["The Anchored", "no"], False), ("allow it and don't ask again", ["The Anchored", "always"], False),
                         ("yes, allow it", ["The Anchored", "yes"], False)]:
    check(C._against({"verb": "answer", "args": args}, said) is want, f"{said!r}, answer {args[1]}: {'against his words' if want else 'as he said'}")
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
