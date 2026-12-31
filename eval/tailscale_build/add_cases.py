"""Adds the "connect my phone" turns to the brain bench (eval/brain_build/cases.jsonl), once. Run with any Python."""
import json
from pathlib import Path

CASES = Path(__file__).resolve().parents[1] / "brain_build" / "cases.jsonl"
NEW = [
    {"id": "guide-phone", "said": "Luke, connect my phone", "expect": {"verb": "guide", "arg": "(?i)^phone$"},
     "source": "1.3.1 item 30/33: the guided Tailscale flow"},
    {"id": "guide-phone-2", "said": "how do I get you working on my phone?", "expect": {"verb": "guide", "arg": "(?i)^phone$"},
     "source": "1.3.1 item 30/33: the same, asked as a question"},
    {"id": "guide-not-tell", "said": "tell yarrow panel to check the phone mount drawing",
     "expect": {"verb": "tell", "project": "Yarrow Panel", "arg": "(?i)phone mount", "without": ["guide"]},
     "source": "1.3.1: a tell that mentions a phone is still a tell"},
]
have = {json.loads(x)["id"] for x in CASES.read_text(encoding="utf-8").splitlines() if x.strip()}
add = [c for c in NEW if c["id"] not in have]
if add:
    text = CASES.read_text(encoding="utf-8")
    sep = "" if text.endswith("\n") else "\n"
    with open(CASES, "a", encoding="utf-8", newline="\n") as f:
        f.write(sep + "".join(json.dumps(c, ensure_ascii=False) + "\n" for c in add))
print(f"{len(add)} added, {len(NEW) - len(add)} there already")
