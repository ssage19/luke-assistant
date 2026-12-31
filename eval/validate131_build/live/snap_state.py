"""Hash the trial's state files and count its log lines (nothing is printed but names, hashes and counts).

  python snap_state.py <name>        -> scratch/state_<name>.json
  python snap_state.py --diff a b    -> what changed between two snapshots
"""
import hashlib
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRATCH = HERE / "scratch"
SCRATCH.mkdir(exist_ok=True)
TIFACE = Path(os.environ["LOCALAPPDATA"]) / "LUKE" / "interface"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def lines(p):
    try:
        with open(p, encoding="utf-8", errors="replace") as f:
            return sum(1 for _ in f)
    except FileNotFoundError:
        return 0


def snap():
    out = {"files": {}, "logs": {}}
    for p in sorted(TIFACE.glob("*.json")) + sorted(TIFACE.glob("*.key")):
        out["files"][p.name] = sha(p)
    for p in sorted((TIFACE / "logs").glob("*.jsonl")):
        out["logs"][p.name] = lines(p)
    return out


if sys.argv[1] == "--diff":
    a = json.loads((SCRATCH / f"state_{sys.argv[2]}.json").read_text(encoding="utf-8"))
    b = json.loads((SCRATCH / f"state_{sys.argv[3]}.json").read_text(encoding="utf-8"))
    d = {"changed": [k for k in b["files"] if k in a["files"] and a["files"][k] != b["files"][k]],
         "added": [k for k in b["files"] if k not in a["files"]],
         "removed": [k for k in a["files"] if k not in b["files"]],
         "log_lines": {k: [a["logs"].get(k, 0), b["logs"].get(k, 0)] for k in b["logs"] if a["logs"].get(k, 0) != b["logs"].get(k, 0)}}
    print(json.dumps(d, indent=1))
else:
    s = snap()
    (SCRATCH / f"state_{sys.argv[1]}.json").write_text(json.dumps(s, indent=1), encoding="utf-8")
    print(json.dumps({"files": len(s["files"]), "logs": s["logs"]}))
