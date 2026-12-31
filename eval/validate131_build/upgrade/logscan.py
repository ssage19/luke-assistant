"""Every log line the trial wrote since a snapshot (its recorded log sizes), with tracebacks and error-like lines
picked out. Usage: logscan.py <snap label> <out label> -> scratch/logs_<out label>.json"""
import re
import sys

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import LOGS, dump, load, out  # noqa: E402

ERR = re.compile(r"Traceback|\bError\b|Exception|error:|failed", re.I)
start = load(f"snap_{sys.argv[1]}.json")["logs"]
res = {}
for k, p in LOGS.items():
    if not p.exists():
        res[k] = {"lines": 0}
        continue
    with open(p, "rb") as f:
        size = p.stat().st_size
        off = start.get(k, 0)
        rotated = off > size
        f.seek(0 if rotated else off)
        lines = f.read().decode("utf-8", "replace").splitlines()
    res[k] = {"lines": len(lines), "rotated": rotated, "tracebacks": sum(1 for ln in lines if "Traceback" in ln),
              "error_like": [ln[:300] for ln in lines if ERR.search(ln)][:80]}
dump(f"logs_{sys.argv[2]}.json", res)
for k, v in res.items():
    out(f"{k}: {v['lines']} new lines, tracebacks {v.get('tracebacks', 0)}")
    for ln in v.get("error_like", [])[:40]:
        out("   ", ln)
