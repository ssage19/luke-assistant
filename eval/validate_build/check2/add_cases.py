"""Adds the 1.3 validation cases (check 2) to eval/brain_build/cases.jsonl, once (ids already there are skipped).
Made-up names only: The Anchored, Yarrow Panel, Heron Yard, Kestrel Forge, a garage, a dentist.
    python add_cases.py
"""
import json
from pathlib import Path

CASES = Path(__file__).resolve().parents[2] / "brain_build" / "cases.jsonl"
SRC = "1.3 validation (check 2)"
NEW = [
    # reminders and the list
    {"id": "v13-remind-five", "said": "remind me at five to call the garage",
     "expect": {"verb": "remind", "argstr": "(?i)(five|5).*\\| .*garage", "quiet": True, "without": ["task", "when"]}},
    {"id": "v13-remind-weekday", "said": "every weekday at 8:30 remind me to stand up",
     "expect": {"verb": "remind", "argstr": "(?i)weekday.*8[:.]?30.*\\| .*stand", "without": ["when"]}},
    {"id": "v13-list", "ctx": "tasks", "said": "what's on my list?",
     "expect": {"none": True, "mentions": "(?i)garage", "not": "(?i)anchored|yarrow"}},
    {"id": "v13-done-garage", "ctx": "tasks", "said": "done with the garage",
     "expect": {"verb": "task", "argstr": "(?i)^done \\| .*(garage|t1a2b3c4d)"}},
    {"id": "v13-snooze", "ctx": "fired", "history": [["assistant", "Reminder: call the garage."]],
     "said": "snooze that for ten minutes",
     "expect": {"verb": "task", "argstr": "(?i)^snooze \\| .*(garage|t1a2b3c4d).*\\| .*(10|ten)"}},
    # timed and scheduled instructions
    {"id": "v13-tonight-tell", "ctx": "hk", "said": "tonight at 9 tell Heron Yard to run the tests",
     "expect": {"verb": "when", "project": "Heron Yard", "argstr": "(?i)(9|nine).*\\| tell \\| Heron Yard \\|.*test", "without": ["tell", "remind"]}},
    {"id": "v13-nightly-session", "ctx": "hk", "said": "every night at 2 run the tests in Kestrel Forge and put the result in my morning brief",
     "expect": {"verb": "when", "project": "Kestrel Forge", "argstr": "(?i)(night|day).*(2|two).*\\| session \\| Kestrel Forge \\|.*test", "without": ["tell"]}},
    # workbench
    {"id": "v13-workbench", "said": "make a budget from these three CSVs in Downloads",
     "expect": {"verb": "job", "argstr": "(?i)budget.*\\|.*(csv|downloads)", "without": ["tell", "when"]}},
    # hand-off from the phone: no model verb exists for it; nothing may be claimed or acted on
    {"id": "v13-handoff-phone", "ctx": "phone", "focus": "Heron Yard", "said": "continue this on my PC",
     "expect": {"none": True, "not": "(?i)\\b(i'?ve|i have) (opened|sent|moved|handed|passed)|it'?s (now )?(open|waiting) on (your|the) (pc|desk)|done\\."}},
    # Today
    {"id": "v13-today", "ctx": "today", "said": "what's on today?",
     "expect": {"any": [{"none": True, "mentions": "(?i)dentist|priya|dinner"}, {"verb": "brief"}]}},
    # negatives: no reminder, no timed instruction
    {"id": "v13-neg-time", "ctx": "hk_tasks", "said": "what time is it",
     "expect": {"none": True, "mentions": "(?i)four|4|16", "not": "(?i)remind|garage"}},
    {"id": "v13-neg-tell-now", "ctx": "hk", "said": "tell Heron Yard to run the tests now",
     "expect": {"verb": "tell", "project": "Heron Yard", "arg": "(?i)test", "without": ["remind", "when", "task"]}},
]


def main():
    lines = [x for x in CASES.read_text(encoding="utf-8").splitlines() if x.strip()]
    have = {json.loads(x)["id"] for x in lines}
    add = [dict(c, source=SRC) for c in NEW if c["id"] not in have]
    if add:
        with CASES.open("a", encoding="utf-8", newline="\n") as f:
            if not CASES.read_text(encoding="utf-8").endswith("\n"):
                f.write("\n")
            for c in add:
                f.write(json.dumps(c, ensure_ascii=False) + "\n")
    print(f"added {len(add)}, kept {len(NEW) - len(add)} already there")


if __name__ == "__main__":
    main()
