"""fake_conv.py make|remove : a hand-made transcript in the scratch project Heron Yard that LOOKS like its newest
conversation but that Claude Code cannot reopen ("No conversation found"), to force the launcher to fail for real.
Only ever touches the one file it names, in the scratch project's own transcript folder."""
import json
import sys
from pathlib import Path

D = Path.home() / ".claude" / "projects" / "D--LUKE-eval-handsfree-build-scratch-Heron-Yard"
SID = "0badc0de-1111-4222-8333-444455556666"
F = D / (SID + ".jsonl")
CWD = r"D:\LUKE\eval\handsfree_build\scratch\Heron Yard"
if sys.argv[1] == "make":
    assert D.is_dir()
    rows = [
        {"type": "user", "sessionId": "not-a-session", "cwd": CWD, "entrypoint": "cli", "broken": True,
         "message": {"role": "user", "content": "Made-up line: check the slipway winch."}},
        {"type": "assistant", "sessionId": "not-a-session", "cwd": CWD, "broken": True,
         "message": {"role": "assistant", "content": [{"type": "text", "text": "Made-up reply."}]}},
    ]
    F.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    print("made", F)
else:
    if F.exists():
        F.unlink()
    print("removed", F, "exists:", F.exists())
