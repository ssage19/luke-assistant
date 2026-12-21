"""Compare the CPU runs (scratch/mon_*.json): overall and split by whether the wake-phrase listener was running
(it opens the microphone and runs a recogniser whenever no Luke window is in use; that, not the version, decides most
of the idle CPU). -> scratch/compare.json"""
import json
import statistics
import sys

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import SCRATCH, dump, out  # noqa: E402


def stats(v):
    return {"n": len(v), "mean": round(statistics.mean(v), 2) if v else None,
            "median": round(statistics.median(v), 2) if v else None, "max": max(v) if v else None}


res = {}
for f in sorted(SCRATCH.glob("mon_*.json")):
    d = json.loads(f.read_text(encoding="utf-8"))
    ss = [s for s in d["samples"][1:] if s.get("cpu_core_pct") is not None]
    r = {"version": "1.3.0" if "rc" in d["label"] else "1.2.2", "all": stats([s["cpu_core_pct"] for s in ss]),
         "rss_mb": d["rss_first_last"], "page_down": d["page_down_samples"],
         "error_lines": {k: len(v) for k, v in d["error_lines"].items()}}
    for w in (True, False):
        v = [s["cpu_core_pct"] for s in ss if s.get("wake_listening") is w]
        if v:
            r[f"wake_{w}"] = stats(v)
    res[d["label"]] = r
dump("compare.json", res)
out(json.dumps(res, indent=1))
