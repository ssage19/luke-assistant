"""The page treats anything said over Luke's voice or thinking with fewer than 25 "loud" blocks as "be quiet and
listen", and throws the words away. How many real orders fall under that bar? (No recogniser needed: the rule only
counts loud blocks.)"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import capture_sim as C
from common import RATE, ROOT
from vadport import BLOCK

STOPS = {"Luke, stop.", "Stop.", "Never mind."}          # these are handled by words (STOP_RE), not by length
ROWS = [r for r in C.ROWS if r["say"] not in STOPS and r["say"] != "Luke, wake up."]
res = {}
for mode in ("speaking", "busy"):
    for name, kw in {"close 0.08, quiet room": dict(level=0.08, noise_rms=0.002), "normal 0.03, quiet room": dict(level=0.03, noise_rms=0.002),
                     "normal 0.03, fan 0.006": dict(level=0.03, noise="fan", noise_rms=0.006), "close 0.08, fan 0.006": dict(level=0.08, noise="fan", noise_rms=0.006),
                     "across the room 0.02, fan 0.004": dict(level=0.02, noise="fan", noise_rms=0.004, reverb=True)}.items():
        by = {}
        for r in ROWS:
            x, s0, s1 = C.stream(r, **kw)
            f = (lambda b, v: True)
            utts = [u for u in C.run_page(x, speaking=f if mode == "speaking" else None, busy=f if mode == "busy" else None) if u["last"] * BLOCK > s0 - RATE]
            kept = [u for u in utts if u["kept"]]
            lost = (not kept) or kept[0]["voiced"] < 25
            by.setdefault(r["kind"], []).append(lost)
            by.setdefault("len<=1.5s" if r["dur"] <= 1.5 else ("len 1.5-2.5s" if r["dur"] <= 2.5 else "len>2.5s"), []).append(lost)
        row = {k: f"{sum(v)}/{len(v)} ({100 * sum(v) / len(v):.0f}%)" for k, v in sorted(by.items())}
        tot = sum(sum(v) for k, v in by.items() if k in ("cmd", "follow", "ask", "num")); n = sum(len(v) for k, v in by.items() if k in ("cmd", "follow", "ask", "num"))
        row["all"] = f"{tot}/{n} ({100 * tot / n:.0f}%)"
        res[f"over his {'voice' if mode == 'speaking' else 'thinking'} | {name}"] = row
        print(f"over his {'voice   ' if mode == 'speaking' else 'thinking'} | {name:34s} thrown away: {json.dumps(row)}", flush=True)
(ROOT / "results" / "short_rule.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
