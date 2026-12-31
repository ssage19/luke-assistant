"""A request in several parts from the phone (1.3.1): up to six actions in one reply, each checked on its own against
the user's own words, the questions put as one ("These need your yes:"), one yes carrying them all out, a reply that
drew on a connection still asking about exactly one action, and the outcome as one line per part.
Everything around the turn is a stand-in: the model's reply, the board, the session send, luke_brain.act. Nothing real
is read, sent or written.
    D:\\LUKE\\interface\\server-venv\\Scripts\\python.exe t_multipart.py
"""
import re
import sys
import time
import types

IFACE = next(p for p in __import__("pathlib").Path(__file__).resolve().parents if (p / "interface" / "luke_server.py").exists()) / "interface"
sys.path.insert(0, str(IFACE))
sys.stdout.reconfigure(encoding="utf-8")
import luke_phone as P  # noqa: E402
import luke_phone_chat as C  # noqa: E402
import luke_brain  # noqa: E402
import luke_connect  # noqa: E402
import luke_providers  # noqa: E402

ok = bad = 0


def check(c, what):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    print(("ok   " if c else "FAIL ") + what)


sq = lambda t: re.sub(r"[^a-z0-9]+", "", str(t or "").lower())      # noqa: E731
ROWS = [{"id": "p1", "name": "Heron Yard", "folder": r"D:\scratch\Heron Yard"},
        {"id": "p2", "name": "Kestrel Forge", "folder": r"D:\scratch\Kestrel Forge"},
        {"id": "p3", "name": "Wren Mill", "folder": r"D:\scratch\Wren Mill"}]
SENT, ACTED, FEED = [], [], []
STATE = {"raw": "", "cinfo": {}}
P.SRV = types.SimpleNamespace(
    provider=lambda: "openai_api", _norm=sq, _mentions=lambda said, name: bool(sq(name)) and sq(name) in sq(said),
    session_send=lambda cid, msg: (SENT.append((cid, msg)) or (True, "")),
    add_note=lambda t: ACTED.append(("note", t)) or True, forget_note=lambda match=None: ("x", None), MODEL_PORT=0, AUTH={})
P._board_raw = lambda *a, **k: ROWS
P.route = lambda p, fresh=False, **k: {"how": "chan", "chan": {"id": "host:" + p["id"], "name": p["name"]}}
P._after_send = lambda *a, **k: None
P.add_feed = lambda item, phone=False: FEED.append(item)
P.log = lambda line: None
C._model_ready = lambda: "api"
C._history = lambda: []
C._persona = lambda *a: "system"
C._about_block = lambda said, did: ""
C._allow_prompt = lambda *a, **k: None
SHOWN = []                                       # the prompts a turn's context describes (2026-12-21: luke_brain.context fills them in)
CTX = []
luke_brain.context = lambda origin, said, prompts=None: ("" if prompts is None else prompts.extend(SHOWN)) or ""
luke_brain.log_turn = lambda row: None
SIGS = []
luke_brain.act = lambda verb, args, origin="pc", did="pc", said=None, confirmed=False, asked_yes=False, sig=None: (
    SIGS.append(sig) or ACTED.append((verb, list(args), confirmed)) or (True, f"Added “{args[1] if len(args) > 1 else args[0]}” to your list."))
luke_providers.reply = lambda prov, msgs, n, holder: CTX.append(msgs[-1]["content"]) or iter([("text", STATE["raw"]), ("done", {})])
luke_providers.leaves_pc = lambda prov: True
luke_providers.model_of = lambda prov: "stand-in"
luke_connect.augment = lambda messages, prov, chat_once=None, said="": (messages, dict(STATE["cinfo"]))


def turn(said, raw, cinfo=None, did="d1"):
    SENT.clear()
    ACTED.clear()
    FEED.clear()
    STATE["raw"], STATE["cinfo"] = raw, cinfo or {}
    tid = "t_test" + str(time.time())
    P._TURNS[tid] = {"device": did, "t": time.time(), "state": "thinking", "text": "", "error": "", "offer": None, "busy": True, "mended": False}
    C._run_turn_inner(tid, said)
    t = P._TURNS[tid]
    return t["text"], t


def yes(text, did="d1"):
    SENT.clear()
    ACTED.clear()
    return C._answer_asked(did, text)


def asked(did="d1"):
    return C._ASKED.get(did)


# 1. three items for his list, in his words: all three done, one line each
C._ASKED.clear()
text, t = turn("add milk, eggs and bread to my list",
               "[[do: task | add | milk]]\n[[do: task | add | eggs]]\n[[do: task | add | bread]]")
check([a[1][1] for a in ACTED] == ["milk", "eggs", "bread"], f"three list items added ({ACTED})")
check(text.count("\n- ") + text.startswith("- ") == 3 and "milk" in text and "bread" in text, f"one line per part ({text!r})")
check(not asked(), "nothing asked")
check(t["state"] == "done" and not t["busy"], "the turn is done")

# 2. two reminders, his words
text, _ = turn("remind me at 5 to call the garage and tomorrow at 9 to ring the dentist",
               "[[do: remind | at 5 | call the garage]]\n[[do: remind | tomorrow at 9 | ring the dentist]]")
check([a[0] for a in ACTED] == ["remind", "remind"], f"two reminders set ({ACTED})")

# 3. two tells, both projects named by him: both sent, no question
text, _ = turn("tell heron yard and kestrel forge to run the tests",
               "[[do: tell | Heron Yard | Run the tests.]]\n[[do: tell | Kestrel Forge | Run the tests.]]")
check(SENT == [("host:p1", "Run the tests."), ("host:p2", "Run the tests.")], f"both told ({SENT})")
check("Heron Yard" in text and "Kestrel Forge" in text and text.count("- ") == 2, f"a line for each ({text!r})")
check(not asked(), "nothing asked")

# 4. two tells he did not name: one question for both, one yes sends both
text, _ = turn("do the usual for both of them",
               "[[do: tell | Heron Yard | Run the tests.]]\n[[do: tell | Kestrel Forge | Run the tests.]]")
check(not SENT, "nothing sent before his yes")
a = asked()
check(a and a["kind"] == "many" and len(a["items"]) == 2, f"one question holding both ({a})")
check(text.startswith("These need your yes:") and "Tell Heron Yard" in text and "Tell Kestrel Forge" in text and "Reply yes" in text,
      f"the question lists both ({text!r})")
line = yes("yes")
check(SENT == [("host:p1", "Run the tests."), ("host:p2", "Run the tests.")], f"one yes sends both ({SENT})")
check(line and line.count("- ") == 2, f"the outcome, one line each ({line!r})")

# 5. a no leaves them all
turn("do the usual for both of them", "[[do: tell | Heron Yard | Run the tests.]]\n[[do: tell | Kestrel Forge | Run the tests.]]")
line = yes("no")
check(not SENT and line == "Understood. Nothing was done.", f"a no leaves both ({line!r})")

# 6. one part his words, one not: the first done, the other asked on its own (one question, as before)
C._ASKED.clear()
text, _ = turn("tell heron yard to run the tests and sort out the other one",
               "[[do: tell | Heron Yard | Run the tests.]]\n[[do: tell | Kestrel Forge | Bump the version.]]")
check(SENT == [("host:p1", "Run the tests.")], f"the named one sent ({SENT})")
a = asked()
check(a and a["kind"] == "tell" and a["msg"] == "Bump the version.", f"the other asked alone ({a})")
check("Reply yes to do it." in text and "Done. I've passed that to Heron Yard." in text, f"both said, part by part ({text!r})")

# 7. seven parts: six done, the rest left and said
C._ASKED.clear()
items = ["oil", "flour", "rice", "lentils", "salt", "tea", "jam"]
text, _ = turn("add " + ", ".join(items) + " to my list", "\n".join(f"[[do: task | add | {i}]]" for i in items))
check([a[1][1] for a in ACTED] == items[:6], f"the first six only ({[a[1][1] for a in ACTED]})")
check("more than 6 things" in text and "left the rest" in text, f"the rest left, and said ({text[-80:]!r})")

# 8. a reply that drew on a connection: exactly one action, asked, whatever his words
C._ASKED.clear()
text, _ = turn("add milk and eggs to my list", "[[do: task | add | milk]]\n[[do: task | add | eggs]]", cinfo={"sources": ["Mail"]})
check(not ACTED and not SENT, f"nothing done ({ACTED})")
a = asked()
check(a and a["kind"] == "act" and a["verb"] == "task" and a["args"][1] == "milk", f"the first one asked ({a})")
check("left the rest" in text, f"the rest left ({text!r})")
text, _ = turn("tell heron yard and kestrel forge to run the tests",
               "[[do: tell | Heron Yard | Run the tests.]]\n[[do: tell | Kestrel Forge | Run the tests.]]", cinfo={"sources": ["Mail"]})
check(not SENT and asked() and asked()["kind"] == "tell" and asked()["project_id"] == "p1", f"a tell from what it read: one, asked ({asked()})")

# 9. one tell on its own: the old reply, exactly ("Done. I've passed that to X.")
C._ASKED.clear()
text, _ = turn("tell heron yard to run the tests", "Sure.\n[[do: tell | Heron Yard | Run the tests.]]")
check(text == "Done. I've passed that to Heron Yard." and SENT == [("host:p1", "Run the tests.")], f"one tell as before ({text!r})")

# 10. a part he cannot have: a project that does not exist is said, the rest still done
text, _ = turn("tell heron yard and tern quay to run the tests",
               "[[do: tell | Heron Yard | Run the tests.]]\n[[do: tell | Tern Quay | Run the tests.]]")
check(SENT == [("host:p1", "Run the tests.")] and "couldn’t find one project called Tern Quay" in text, f"what was left, and why ({text!r})")

# 11. one task his own, one not: asked alone; the many-question only for two or more
C._ASKED.clear()
text, _ = turn("add milk to my list", "[[do: task | add | milk]]\n[[do: task | add | caviar]]")
check([a[1][1] for a in ACTED] == ["milk"], f"his own item added ({ACTED})")
a = asked()
check(a and a["kind"] == "act" and a["args"][1] == "caviar" and "Reply yes to do it." in text, f"the other asked ({a}, {text!r})")
check(C._GATHER == {}, "nothing left gathering after the turn")


# 12. a no in any wording, and a yes that changes something (2026-12-21, B3): only a plain yes carries the question out
Q_END = "[[do: end | Kestrel Forge]]"
for words in ("yes", "Yes, proceed", "yes, perceive", "yes please, Luke", "go ahead and do it", "ok", "sure", "yes, close it",
              "yes, close Kestrel Forge", "do it", "yes that's fine", "yep go ahead please", "Yes."):
    C._ASKED.clear()
    turn("shut it", Q_END)
    line = yes(words)
    check([a[0] for a in ACTED] == ["end"], f"plain yes {words!r}: done ({line!r})")
for words in ("no", "ok never mind", "no thanks", "yeah no", "actually no", "ok, don’t", "Don’t", "not now", "hold on", "ok forget that", "nah", "actually no, leave it", "ok wait"):
    C._ASKED.clear()
    turn("shut it", Q_END)
    line = yes(words)
    check(not ACTED and line == "Understood. Nothing was done.", f"a no {words!r}: nothing done ({line!r})")
for words in ("yes but make it six", "sure, but tomorrow", "ok later", "yes, but not that one", "sure, not that one", "yes, at six instead",
              "ok tell me the time", "right, what's next", "yes and open wren mill", "yes?", "sure, after lunch", "ok when it's done", "not that one", "ok stop heron yard"):
    C._ASKED.clear()
    turn("shut it", Q_END)
    line = yes(words)
    check(not ACTED and line is None and not asked(), f"{words!r}: not a yes, a new turn ({line!r})")
for words in ("yes but make it six", "ok later", "sure, not that one"):
    C._ASKED.clear()
    turn("pass it on", "[[do: tell | Kestrel Forge | Delete the old logs.]]")
    check(yes(words) is None and not SENT, f"a tell and {words!r}: nothing sent")
C._ASKED.clear()
turn("halt it", "[[do: interrupt | Kestrel Forge]]")
yes("yes, stop it")
check([a[0] for a in ACTED] == ["interrupt"], "'yes, stop it' to 'Stop Kestrel Forge?' is a yes")
C._ASKED.clear()
turn("do the usual for both", "[[do: tell | Heron Yard | Run the tests.]]\n[[do: tell | Kestrel Forge | Run the tests.]]")
check(yes("yes, heron yard") is None and not SENT, "two questions and a yes to one of them: neither sent, a new turn")
# the new turn knows what "it" was: the question goes to the model, marked as not done
C._ASKED.clear()
turn("sort it out", "[[do: remind | at five | call the garage]]")
check(asked() and not ACTED, "a reminder he did not word: asked")
CTX.clear()
turn("yes but make it six", "Six it is.")
check(CTX and "call the garage" in CTX[-1] and "nothing was done" in CTX[-1].lower(), "the changed yes goes to the model with the question it was about")
CTX.clear()
turn("what's the time", "Four.")
check("nothing was done" not in CTX[-1].lower(), "no question open: no such line")

# 13. away off and dropping what waits, not in his words (B12): asked on the phone too; in his words: at once
import luke_triggers  # noqa: E402
luke_triggers.waiting = lambda: [{"id": "a"}, {"id": "b"}]
for raw, q in (("It is done. [[do: away | off]]", "Switch away mode off?"), ("It is done. [[do: unwhen | all]]", "Drop every instruction")):
    C._ASKED.clear()
    text, _ = turn("how is heron yard doing", raw)
    check(not ACTED and q in text and asked(), f"asked first ({text!r})")
    yes("yes")
    check(len(ACTED) == 1 and ACTED[0][2] is True, "his yes carries it out")
C._ASKED.clear()
turn("I'm back", "Welcome back. [[do: away | off]]")
check([a[0] for a in ACTED] == ["away"], "'I'm back': away mode off at once")
turn("I'm heading out", "[[do: away | on]]")
check([a[0] for a in ACTED] == ["away"], "away on: never asked")

# 14. the prompt a question was about (F1b): its sig is kept from the asking to the yes
P._channels = lambda: [{"id": "host:kf", "term": "kf", "hosted": True, "state": "prompt", "name": "Kestrel Forge", "cwd": ROWS[1]["folder"]}]
P.SRV._same_folder = lambda a, b: a == b
SHOWN[:] = [{"project": "Kestrel Forge", "name": "Kestrel Forge", "session_id": "host:kf", "sig": "FIRST"}]
C._ASKED.clear()
SIGS.clear()
text, _ = turn("go on then", "[[do: answer | Kestrel Forge | yes]]")
check(asked() and asked().get("sig") == "FIRST" and not ACTED, f"asked, with the prompt's sig ({asked()})")
SHOWN[:] = [dict(SHOWN[0], sig="SECOND")]
yes("yes")
check(SIGS == ["FIRST"], f"his yes answers the prompt he was asked about, not a newer one ({SIGS})")
SIGS.clear()
turn("tell kestrel forge yes", "[[do: answer | Kestrel Forge | yes]]")
check(SIGS == ["SECOND"], f"an answer in his own words carries the sig this turn described ({SIGS})")
SHOWN.clear()

# 15. a tell asked while a question stood: the project asked something else before his yes -> nothing sent
C._ASKED.clear()
ROWS[1].update(state="needs_you", questions=["Do you approve the two fixes?"], ask_id="OLD")
turn("sounds good", "[[do: tell | Kestrel Forge | Yes.]]")
check(asked() and not SENT, "asked first")
ROWS[1].update(questions=["Shall I delete the old branch?"], ask_id="NEW")
line = yes("yes")
check(not SENT and "Shall I delete the old branch?" in (line or ""), f"the question changed: not sent, and what it asks now ({line!r})")
turn("sounds good", "[[do: tell | Kestrel Forge | Yes.]]")
line = yes("yes")
check(SENT == [("host:p2", "Yes.")], f"the same question still standing: sent ({line!r})")
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
