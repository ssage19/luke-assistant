"""Adds the "add my calendar" / "connect my email" turns to the brain bench (eval/brain_build/cases.jsonl), once.
Run with any Python. Then: server-venv python eval/brain_build/bench.py guide-calendar guide-email guide-email-2 cal-question"""
import json
from pathlib import Path

CASES = Path(__file__).resolve().parents[1] / "brain_build" / "cases.jsonl"
NEW = [
    {"id": "guide-calendar", "said": "Luke, add my calendar", "expect": {"verb": "guide", "arg": "(?i)^calendar$"},
     "source": "1.3.1 item 33: the calendar form opened by voice"},
    {"id": "guide-email", "said": "connect my email", "expect": {"verb": "guide", "arg": "(?i)^e-?mail$"},
     "source": "1.3.1 item 33: the email form opened by voice"},
    {"id": "guide-email-2", "said": "can you hook up my gmail so you can see my inbox?", "expect": {"verb": "guide", "arg": "(?i)^e-?mail$"},
     "source": "1.3.1 item 33: the same, asked another way"},
    {"id": "guide-phone-3", "said": "set up Luke on my phone", "expect": {"verb": "guide", "arg": "(?i)^phone$"},
     "source": "1.3.1 item 33: the phone, worded as in the roadmap"},
    {"id": "cal-question", "said": "what's on my calendar tomorrow?", "expect": {"none_of": ["guide"]},
     "source": "1.3.1 item 33: a question about the calendar is not a setup"},
]
have = {json.loads(x)["id"] for x in CASES.read_text(encoding="utf-8").splitlines() if x.strip()}
add = [c for c in NEW if c["id"] not in have]
if add:
    text = CASES.read_text(encoding="utf-8")
    sep = "" if text.endswith("\n") else "\n"
    with open(CASES, "a", encoding="utf-8", newline="\n") as f:
        f.write(sep + "".join(json.dumps(c, ensure_ascii=False) + "\n" for c in add))
print(f"{len(add)} added, {len(NEW) - len(add)} there already")
