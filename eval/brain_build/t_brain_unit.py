"""luke_brain on stand-ins: option picking, the answer / end / away / alias actions, the context's prompt lines, the turn
record and the friction count. Temp files only; nothing real is read, pressed or written.
    D:\\LUKE\\interface\\server-venv\\Scripts\\python.exe t_brain_unit.py
"""
import json
import sys
import tempfile
import time
from pathlib import Path

IFACE = next(p for p in __import__("pathlib").Path(__file__).resolve().parents if (p / "interface" / "luke_server.py").exists()) / "interface"
sys.path.insert(0, str(IFACE))
sys.stdout.reconfigure(encoding="utf-8")
import luke_brain as B  # noqa: E402

ok = bad = 0


def check(c, what, extra=None):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    print(("ok   " if c else "FAIL ") + what + ("" if c or extra is None else f"   [{extra}]"))


tmp = Path(tempfile.mkdtemp())
B.MEM_FILE = tmp / "luke_brain.json"
B.TURNS = tmp / "logs" / "turns.jsonl"

PERM = {"kind": "permission", "title": "Bash command", "command": "git push origin main", "question": "Do you want to proceed?", "sure": True,
        "sig": "s1", "options": [{"n": 1, "label": "Yes", "text": "Yes"}, {"n": 2, "label": "Yes, and don't ask again", "text": "Yes, and don't ask again"},
                                 {"n": 3, "label": "No", "text": "No"}]}
ASK = {"kind": "ask", "title": "☐ Style block", "question": "How should we resolve it?", "sure": True, "sig": "s2",
       "options": [{"n": 1, "label": "Reword our set lines"}, {"n": 2, "label": "Change the style block"},
                   {"n": 3, "label": "Type something.", "free": True}, {"n": 4, "label": "Chat about this", "chat": True}]}


class FakeP:
    BOARD_LAB = {"needs_you": "NEEDS YOU", "running": "RUNNING", "done": "DONE"}
    _DB = {"aliases": {}}
    screen = {"aa": ("prompt", PERM), "bb": ("input", None)}
    pressed = []

    class SRV:
        @staticmethod
        def _same_folder(a, b):
            return str(a).lower() == str(b).lower()

    @staticmethod
    def _board_raw():
        return [{"id": "p1", "name": "The Anchored", "folder": r"D:\x\The Anchored", "state": "needs_you", "wait": "permission", "age_s": 60},
                {"id": "p2", "name": "Yarrow Panel", "folder": r"D:\x\Yarrow Panel", "state": "done", "age_s": 240, "purpose": "A controller."}]

    @staticmethod
    def _channels():
        return [{"id": "host:aa", "term": "aa", "name": "The Anchored", "cwd": r"D:\x\The Anchored", "hosted": True, "state": "prompt"},
                {"id": "host:bb", "term": "bb", "name": "Yarrow Panel", "cwd": r"D:\x\Yarrow Panel", "hosted": True, "state": "input"}]

    @staticmethod
    def _hosted_now(c):
        return FakeP.screen[c["term"]]

    @staticmethod
    def _find_rows(rows, name):
        return [r for r in rows if r["name"].lower() == str(name).lower()]

    @staticmethod
    def _squash(t):
        return "".join(ch for ch in str(t).lower() if ch.isalnum())

    @staticmethod
    def _loose(said, name):
        return False

    @staticmethod
    def _reach(p, live):
        return ("send", "") if p["name"] == "Yarrow Panel" else ("", "It is showing a prompt: answer it at the PC.")

    @staticmethod
    def _fkey(f):
        return str(f).lower()

    @staticmethod
    def phone_session_answer(dev, d, watch=True):
        FakeP.pressed.append(d)
        return 200, {"ok": True}

    @staticmethod
    def log(m):
        pass


FakeP.SRV.__name__ = "luke_server"            # the turn record is written only under the real server
B._P = lambda: FakeP
import luke_projects  # noqa: E402
luke_projects.ago = lambda s: f"{int(s)}s ago"

# options
o = PERM["options"]
check(B._pick_option(o, "1")["n"] == 1 and B._pick_option(o, "yes")["n"] == 1 and B._pick_option(o, "allow")["n"] == 1, "yes / allow / 1 -> option 1")
check(B._pick_option(o, "no")["n"] == 3 and B._pick_option(o, "deny")["n"] == 3, "no / deny -> the No option")
check(B._pick_option(ASK["options"], "change the style")["n"] == 2, "a choice by its words")
check(B._pick_option(o, "maybe") is None, "unclear words choose nothing")

# context
c = B.context("pc")
check("AT A PERMISSION PROMPT" in c and "`git push origin main`" in c and "1. Yes · 2. Yes, and don't ask again · 3. No" in c, "the prompt and its choices are in the context")
check("Yarrow Panel: ready for a message." in c and "For: \"A controller.\"" in c, "the other session and the board's lines")
FakeP.screen["aa"] = ("prompt", ASK)
c = B.context("pc")
check("A QUESTION FOR THE USER" in c and "3. Type something. (the user types the answer)" in c and "Chat about this" not in c, "a question tool prompt: choices, typed option marked, chat left out")

# answer. CHANGED ON PURPOSE (2026-12-19, M2): the model's answer needs the user's words naming the project, or confirmed
FakeP.screen["aa"] = ("prompt", PERM)
FakeP.pressed.clear()
okk, line = B.act("answer", ["The Anchored", "1"])
check(not okk and not FakeP.pressed and line.startswith("Answer The Anchored"), f"not in his words: asked, nothing pressed ({line})")
okk, line = B.act("answer", ["The Anchored", "1"], said="yes, let the anchored go ahead")
check(okk and len(FakeP.pressed) == 1, f"his words name it: pressed ({line})")
FakeP.pressed.clear()
okk, line = B.act("answer", ["The Anchored", "1"], confirmed=True)
check(okk and FakeP.pressed == [{"id": "host:aa", "sig": "s1", "n": 1}] and line == "Done. I chose “Yes” for The Anchored.", f"answer 1 pressed ({line})")
FakeP.pressed.clear()
okk, line = B.act("answer", ["The Anchored", "no"], confirmed=True)
check(okk and FakeP.pressed[0]["n"] == 3 and line == "Done. I told The Anchored no.", f"answer no ({line})")
FakeP.screen["aa"] = ("prompt", ASK)
FakeP.pressed.clear()
okk, line = B.act("answer", ["The Anchored", "keep both, but shorter"], confirmed=True)
check(okk and FakeP.pressed == [{"id": "host:aa", "sig": "s2", "n": 3, "text": "keep both, but shorter"}], f"their own words go to the typed option ({FakeP.pressed})")
FakeP.screen["aa"] = ("prompt", dict(PERM, sure=False))
FakeP.pressed.clear()
okk, line = B.act("answer", ["The Anchored", "1"], confirmed=True)
check(not okk and not FakeP.pressed and "certainty" in line, "a prompt not read with certainty: nothing pressed")
FakeP.screen["aa"] = ("working", None)
okk, line = B.act("answer", ["The Anchored", "1"], confirmed=True)
check(not okk and "isn't asking" in line, "no prompt: nothing pressed")
okk, line = B.act("answer", ["Heron Yard", "1"], confirmed=True)
check(not okk and "isn't open" in line, "a project not open in his window")

# alias and memory
check(B.act("alias", ["the controller", "Yarrow Panel"])[0] and B.aliases().get("the controller") == "Yarrow Panel", "alias learned")
check("THE USER'S OWN NAMES FOR PROJECTS: \"the controller\" = Yarrow Panel" in B.context("pc"), "alias in the context")
check(B.forget("alias", "the controller") and "the controller" not in B.aliases(), "alias forgotten")
check(not B.learn_alias("it", "Yarrow Panel"), "'it' is never an alias")

# sounds like a project (2026-12-16 20:03: "the anger" for The Anchored)
c = B.context("pc", "is there anything I need to do for the anger?")
check("SOUNDS LIKE" in c and "\"the anger\" sounds like The Anchored" in c, "a misheard name: the sounds-like line points at The Anchored")
check("SOUNDS LIKE" not in B.context("pc", "what time is it?"), "an everyday sentence: no sounds-like line")
check("SOUNDS LIKE" not in B.context("pc", "tell The Anchored to proceed"), "the name said outright: no line")
import luke_soundalike  # noqa: E402
_h = luke_soundalike._hints
luke_soundalike._hints = lambda *a: (_ for _ in ()).throw(RuntimeError("no eSpeak"))
c = B.context("pc", "is there anything I need to do for the anger?")
check("SOUNDS LIKE" not in c and "PROJECTS" in c, "eSpeak failing: no line, the context is still built")
luke_soundalike._hints = _h

# turns and friction
now = time.time()
for i, (said, reply) in enumerate([("tell the answer to proceed", "To The Anchored: “Proceed.” Send it?"),
                                   ("tell the anchored to proceed", "Done."),
                                   ("what time is it", "Four."),
                                   ("open heron yard", "Which folder?"),
                                   ("the one in scratch", "Opening."),
                                   ("send it to yarrow panel", "Done."),
                                   ("no, I meant the anchored", "Done.")]):
    B.log_turn({"said": said, "reply": reply, "actions": []})
rows = [json.loads(x) for x in B.TURNS.read_text(encoding="utf-8").splitlines()]
check(len(rows) == 7 and rows[0]["said"] == "tell the answer to proceed", "turns written to the local record")
f = B.friction(7)
kinds = {x["said"]: x["kind"] for x in f["flagged"]}
check(kinds.get("tell the answer to proceed") == "repeated", "said twice -> repeated")
check(kinds.get("open heron yard") == "asked back", "he asked back -> asked back")
check(kinds.get("send it to yarrow panel") == "corrected", "'no, I meant…' -> corrected")
check("what time is it" not in kinds, "a fine turn is not flagged")

# turn timing (2026-12-17): only whole milliseconds of the known parts are kept
row = B.turn_row({"said": "x", "timing": {"listen": 768, "stt": 310.6, "prep": 140, "model": 2100, "voice": 420, "total": 3739,
                                          "spoken": True, "evil": 5, "stt2": "9", "voice_bad": -3}})
check(row["timing"] == {"listen": 768, "stt": 310, "prep": 140, "model": 2100, "voice": 420, "total": 3739, "spoken": True},
      "timing: known parts kept as whole ms", row.get("timing"))
row = B.turn_row({"said": "x", "timing": {"model": -5, "total": 9e9, "stt": True, "prep": "12"}})
check("timing" not in row, "timing: negative, huge, true/false and text values are dropped", row.get("timing"))
check("timing" not in B.turn_row({"said": "x", "timing": "fast"}), "timing: not an object -> none")
s = B.timing_summary([{"timing": {"total": v}} for v in (1000, 2000, 3000, 4000, 9000)] + [{"said": "untimed"}])
check(s == {"total": {"n": 5, "median": 3000, "p90": 9000}}, "timing summary: median and 90th percentile", s)
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
