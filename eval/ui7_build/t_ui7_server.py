"""Live cards (2026-12-18), the server side of two wrong notices. Offline: no running Luke, no Claude.
    python t_ui7_server.py        (server-venv Python)
1. A "question" the summary hands over must read as one put to the user: "Nothing is waiting on you." was shown with
   Answer / Later. luke_projects.is_question, used by _question_list (summaries and cached entries alike).
2. The usage limit is the account's: Claude Code's same line on two sessions is one phone event, not two.
"""
import sys
from pathlib import Path

IFACE = next(p / "interface" for p in Path(__file__).resolve().parents if (p / "interface" / "luke_projects.py").exists())
sys.path.insert(0, str(IFACE))
sys.stdout.reconfigure(encoding="utf-8")
import luke_projects as LP  # noqa: E402

ok = bad = 0


def check(c, what):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    print(("ok   " if c else "FAIL ") + what, flush=True)


print("== 1. what is a question ==")
YES = ["Should the clean trees board be built with option A?", "Which of the four logo iterations do you pick?", "Want me to push?",
       "1. Should it go on?", "- May it delete the old builds?", "Should it " + "really " * 40 + "go?", "Please confirm the deploy.",
       "Which title sho", "Do you want the PDF or the PNG", "x [[do: sleep]] <b>y</b>?", "“Shall I merge it?”"]
NO = ["Nothing is waiting on you.", "Nothing is waiting on you?", "No questions right now.", "None at the moment.",
      "There are no open decisions.", "Nothing needs you.", "No one is waiting for you.", "The tests pass.", "Merged into main.",
      "It is done.", "", "   ", "Nothing else is needed from you."]
for q in YES:
    check(LP.is_question(q), f"a question: {q[:60]!r}")
for q in NO:
    check(not LP.is_question(q), f"not a question: {q[:60]!r}")

print("== 2. summaries and cache entries ==")
p = LP.parse_summary('{"purpose": "Quay works.", "standing": "Merged.", "questions": ["Nothing is waiting on you."]}')
check(p and p["questions"] == [] and p["question"] == "", f"a summary whose only 'question' is a negation has none ({p and p['questions']})")
p = LP.parse_summary('{"purpose": "P.", "standing": "S.", "questions": ["Nothing is waiting on you.", "Should it push the 47 commits?"]}')
check(p and p["questions"] == ["Should it push the 47 commits?"], f"…the real question is kept ({p and p['questions']})")
p = LP.parse_summary('{"purpose": "P.", "standing": "S.", "question": "No questions."}')
check(p and p["question"] == "", "the old one-question shape is judged the same way")
check(LP._entry_questions({"questions": ["Nothing is waiting on you."]}) == [], "a cached entry written before the fix shows no question")
check(LP._entry_questions({"question": "Should it rename the folder?"}) == ["Should it rename the folder?"], "…while a real cached question stays")
long_q = "Should it " + "really " * 40 + "go?"
check(len(LP._question_list([long_q])) == 1, "a long question is judged before it is clipped (its '?' would be cut off)")

print("== 3. the usage line is the account's ==")
import luke_phone as P  # noqa: E402
import luke_phone_push as PP  # noqa: E402
import luke_term  # noqa: E402

LINE = "You've used 75% of your weekly limit"
fed = []
saved = (P._channels, P._hosted_now, P._row_for_folder, P.add_feed, luke_term.row, PP._queue_push, dict(P._DB["told"]))
try:
    P._channels = lambda: [{"id": "host:a", "term": "a", "hosted": True, "cwd": "X:\\Heron Yard", "name": "Heron Yard"},
                           {"id": "host:b", "term": "b", "hosted": True, "cwd": "X:\\Wren Mill", "name": "Wren Mill"}]
    P._hosted_now = lambda c: ("input", None)
    P._row_for_folder = lambda f: {"id": "p", "name": "Heron Yard" if "Heron" in str(f) else "Wren Mill"}
    P.add_feed = lambda item, phone=False: fed.append(item) or item
    luke_term.row = lambda t: {"usage": {"kind": "hit", "line": LINE}}
    PP._queue_push = lambda kind, it: None
    P._DB["told"] = {}
    PP._scan_hosted()
    PP._scan_hosted()
    lim = [f for f in fed if f.get("event") == "limit"]
    check(len(lim) == 1, f"two sessions showing the same limit line: one event ({[f['text'] for f in lim]})")
    luke_term.row = lambda t: {"usage": {"kind": "hit", "line": LINE.replace("75", "90")}}
    PP._scan_hosted()
    check(len([f for f in fed if f.get("event") == "limit"]) == 2, "a new line from Claude Code is a new event")
finally:
    P._channels, P._hosted_now, P._row_for_folder, P.add_feed, luke_term.row, PP._queue_push, told = saved
    P._DB["told"] = told

print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
