"""What the phone makes of his words after a question (1.3.1: A1, A2, A3, A7, A8): one table of everyday sentences
(fixtures/answer_words.json, shared with the PC page's suite), read against each kind of question. Then the
same sentences through a whole chat turn, with a model that does as its note tells it. Nothing real is read, sent or closed.

    python t_phone_words.py        (server-venv's Python)
"""
import contextlib
import io
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
sys.dont_write_bytecode = True
HEAD = HERE.parents[1] / "multipart_build" / "t_multipart.py"
g = {"__name__": "words", "__file__": str(HEAD)}                # its stand-ins: the board, the model, the sends, luke_brain.act
exec(compile(HEAD.read_text(encoding="utf-8").split("# 1. three items")[0], str(HEAD), "exec"), g)
C, P, turn, asked, ACTED, SENT, CTX = (g[k] for k in "C P turn asked ACTED SENT CTX".split())
import luke_triggers  # noqa: E402
luke_triggers.waiting = lambda: [{"id": "a"}, {"id": "b"}]
ok = bad = 0


def check(c, what):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    if not c:
        print("FAIL " + what)


# The questions, as the phone asks them. The message holds the words of a no on purpose: they are the message's, not his.
MSG = "Do not ship yet: wait for the tests, stop at the first error, cancel the rest, forget the old plan and leave it."
ASKS = {"tell": ("sort it out", f"[[do: tell | Kestrel Forge | {MSG}]]"), "close": ("shut it", "[[do: end | Kestrel Forge]]"),
        "away": ("how is it going", "[[do: away | off]]"), "drop": ("how is it going", "[[do: unwhen | all]]"),
        "group": ("the usual for both", "[[do: tell | Heron Yard | Run the tests.]]\n[[do: end | Kestrel Forge]]")}
ITEM = {}
for kind, (first, raw) in ASKS.items():
    C._ASKED.clear()
    turn(first, raw)
    ITEM[kind] = dict(asked() or {})
    check(ITEM[kind].get("q") and (kind != "group" or ITEM[kind]["kind"] == "many"), f"{kind}: a question stands ({ITEM[kind]})")

# The sentences are in fixtures/answer_words.json: t_page_answers.py (part words) runs the very same ones on the PC page, so
# the two cannot drift apart. CHANGED ON PURPOSE (round 3): "sounds good", "that's right", "alright", "perfect", "is fine by
# me", "that should be fine" and a bare "both" are the model's to read now: a yes needs a real yes in it.
Y, N, NP, B, H, X = "yes", "no", "no+", "begun", "held", "other"
WORDS = json.loads((HERE.parent / "fixtures" / "answer_words.json").read_text(encoding="utf-8"))
LIVE = {"tell": "tell_no", "close": "end", "away": "away_off", "drop": "drop_all", "group": "group"}
luke_brain = g["luke_brain"] if "luke_brain" in g else __import__("luke_brain")


def built(d):
    """A question of the file, as the phone keeps it once it has been asked."""
    v, args = d["verb"], d.get("args") or []
    if v == "many":
        return {"kind": "many", "items": [built(i) for i in d["items"]], "q": "two things"}
    if v in ("tell", "open"):
        return {"kind": "tell", "msg": args[1] if v == "tell" else "", "q": f"Tell {args[0]}: “{args[1]}”?" if v == "tell" else f"Open {args[0]}?"}
    q = luke_brain.ask_first(v, args, "", "phone", "d1") or v == "task" and f"Drop “{args[1]}” from your list?"
    check(bool(q), f"{v} {args}: asked about")
    return {"kind": "act", "verb": v, "args": args, "q": q}


def wanted(said, name):
    w = WORDS["sentences"][said]
    return w if isinstance(w, str) else w.get(name, w[""])


ASKED = {k: built(d) for k, d in WORDS["questions"].items()}
ASKED.update({name: ITEM[kind] for kind, name in LIVE.items()})          # five of them as a real turn asked them
check(ASKED["refuse"]["q"] == "Refuse Kestrel Forge's request?", f"a no to a prompt is asked about as one ({ASKED['refuse']['q']!r})")
check(len(WORDS["sentences"]) >= 200, f"{len(WORDS['sentences'])} sentences")
for said in WORDS["sentences"]:
    for name, a in ASKED.items():
        got = {"no+": "no+more", "begun": "other", "held": "other"}.get(w := C.read_answer(said, a), w)
        check(got == wanted(said, name), f"{said!r} to {name}: {got}, wanted {wanted(said, name)}")
print(f"table: {len(WORDS['sentences'])} sentences, {len(ASKED)} questions")
# What the model may make of the ones it reads: a yes in his own words (the same action back is his yes), or a change, a
# condition or a question (nothing in it can be taken for one).
FINE = {B: ("yes, that's the one I meant", "yes and open wren mill", "ok tell me the time", "no problem", "why not", "sounds good", "perfect", "that's right",
            "alright", "yes, i'm good", "ok, don't worry about it"),
        H: ("yes but make it six", "ok later", "ok in a bit", "yes without tests", "yes, skip the tests", "yes keep the backups", "sure, after lunch",
            "yes, but not that one", "yes?", "right, what's next", "what branch is it on?", "are you sure", "is it ok", "is that right", "ok is that right",
            "should i", "do i want that", "are we good", "am i sure", "can i say yes", "you sure", "ok you sure"),
        X: ("can you do it", "thanks", "the tests are green now", "I'm good", "i'm good thanks", "keep going", "you decide")}
for w, words in FINE.items():
    for said in words:
        got = {k: C.read_answer(said, a) for k, a in ITEM.items()}
        check(set(got.values()) == {w}, f"{said!r}: {w} ({got})")
check(C.read_answer("yes the first one", ITEM["group"]) == B and C.read_answer("yes the first one", ITEM["close"]) == H, "'yes the first one': one of two, else a change")
check(C.read_answer("stop it", ASKED["stop"]) == B, "'stop it' to 'Stop X?': the model reads it, and the same stop coming back is his yes")
T = {said: {kind: C.read_answer(said, ITEM[kind]) for kind in LIVE} for said in WORDS["sentences"]}

# ---- the whole turn. DONE: what each question's action leaves behind.
DONE = {"tell": lambda: SENT == [("host:p2", MSG)], "close": lambda: [a[0] for a in ACTED] == ["end"], "away": lambda: [a[0] for a in ACTED] == ["away"],
        "drop": lambda: [a[0] for a in ACTED] == ["unwhen"],
        "group": lambda: SENT == [("host:p1", "Run the tests.")] and [a[0] for a in ACTED] == ["end"]}


def after(kind, said, raw, cinfo=None):
    """Ask the question, then his words with a model that writes `raw`. -> what the phone shows."""
    C._ASKED.clear()
    C._EARLIER.clear()
    P._FOCUS.clear()
    turn(*ASKS[kind])
    CTX.clear()
    with contextlib.redirect_stderr(io.StringIO()):
        return turn(said, raw, cinfo)[0]


for kind in ASKS:
    q, same = ITEM[kind]["q"], ASKS[kind][1]
    for said, want in T.items():
        w = want[kind]
        shown = after(kind, said, same)                       # the model writes the very same action again
        if w in (Y, B):
            check(DONE[kind]() and "Reply yes" not in shown and not asked(), f"{kind}, {said!r}, same action back: done, not asked again ({shown!r})")
        elif w == N:
            check(not SENT and not ACTED and shown == "Understood. Nothing was done." and not CTX, f"{kind}, {said!r}: taken at once ({shown!r})")
        elif w == NP and kind != "group":
            check(not SENT and not ACTED and not asked(), f"{kind}, {said!r}: a no is not undone by the model ({shown!r})")
        else:
            check(not DONE[kind](), f"{kind}, {said!r}: the same action alone is no yes ({shown!r})")
        if w in (B, H, X):
            check(CTX and "YOUR OPEN QUESTION" in CTX[0] and q[:40] in CTX[0], f"{kind}, {said!r}: the model sees the question")
            shown = after(kind, said, "[[do: confirm]]")
            check(DONE[kind]() == (w != H), f"{kind}, {said!r}, confirm: {'done' if w != H else 'not done'} ({shown!r})")
        if w == NP:
            check(CTX and "just said no to your question" in CTX[0] and said in CTX[0], f"{kind}, {said!r}: closed, and his words go on whole")

# the words after a no are carried out
check(after("close", "no, tell heron yard to run the tests", "[[do: tell | Heron Yard | Run the tests.]]") and SENT == [("host:p1", "Run the tests.")]
      and not ACTED, "'no, tell heron yard ...': told, nothing closed")
after("tell", "stop heron yard", "[[do: interrupt | Heron Yard]]")
check([a[0] for a in ACTED] == ["interrupt"] and not SENT, "'stop heron yard' with a message waiting: stopped")
after("tell", "cancel that and close kestrel forge", "[[do: end | Kestrel Forge]]")
check([a[0] for a in ACTED] == ["end"] and not SENT, "'cancel that and close kestrel forge': closed, not told")
# a yes and one thing more: both
after("close", "yes and tell heron yard to run the tests", "[[do: end | Kestrel Forge]]\n[[do: tell | Heron Yard | Run the tests.]]")
check([a[0] for a in ACTED] == ["end"] and SENT == [("host:p1", "Run the tests.")] and not asked(), f"yes, and one thing more ({ACTED}, {SENT})")
after("close", "yes and tell heron yard to run the tests", "[[do: confirm]]\n[[do: tell | Heron Yard | Run the tests.]]")
check([a[0] for a in ACTED] == ["end"] and SENT == [("host:p1", "Run the tests.")], "the same by confirm")
# one of two
after("group", "yes the first one", "[[do: tell | Heron Yard | Run the tests.]]")
check(SENT == [("host:p1", "Run the tests.")] and not ACTED and not asked(), "'yes the first one' of two: that one only")
# a change is asked about as changed, once
shown = after("tell", "yes but make it six", "[[do: tell | Kestrel Forge | Run the suite six times over before the release tonight.]]")
check(not SENT and "six times" in shown and asked() and "six times" in asked()["q"], f"changed: the new words are asked about ({shown!r})")
# cancel
check(after("tell", "the tests are green now", "[[do: cancel]]") == "Understood. Nothing was done." and not SENT, "the model reads a no: nothing done")
# nothing he read may say yes for him; his own yes still can
shown = after("tell", "yes, that's the one I meant", "[[do: confirm]]", {"sources": ["Mail"]})
check(not SENT and "reply yes yourself" in shown and asked(), f"a reply built on a mail cannot confirm ({shown!r})")
turn("yes", "")
check(SENT == [("host:p2", MSG)], "his own yes after that does")
after("tell", "yes, that's the one I meant", ASKS["tell"][1], {"sources": ["Mail"]})
check(not SENT and asked(), "nor by writing the action again")
# he asks something first, then says yes: carried out through the model, not asked again; a bare "ok" does nothing by itself
after("tell", "what branch is it on?", "Main.")
check(not SENT and not asked(), "a question about it: answered, nothing sent")
turn("yes", ASKS["tell"][1])
check(SENT == [("host:p2", MSG)] and not asked(), "then yes: sent, without the question again")
after("tell", "what branch is it on?", "Main.")
turn("ok", "Good.")
check(not SENT, "then ok, and the model takes it as an answer to what he was just told: nothing sent")
after("tell", "what branch is it on?", "Main.")
turn("no", "Fine.")
turn("yes", ASKS["tell"][1])
check(not SENT, "then no: closed for good")
after("tell", "what branch is it on?", "Main.")
C._EARLIER["d1"]["t"] -= 121
turn("yes", ASKS["tell"][1])
check(not SENT and asked(), "after two minutes it has run out")
CTX.clear()
C._ASKED.clear()
C._EARLIER.clear()
turn("yes", "[[do: confirm]]")
check(not SENT and not ACTED and not re.search("OPEN QUESTION", CTX[0]), "no question: a confirm does nothing")
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
