"""One engine, one process: time to turn a finished utterance into text. usage: latency2.py <engine key> <threads>
Run several of these one after another (see run_latency.sh) so that no engine's idle threads disturb another's."""
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from common import ROOT, SET, degrade, manifest, read_wav
import bench as B

key, threads = sys.argv[1], int(sys.argv[2])


def load_pct():
    try:
        return int(subprocess.run(["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_Processor).LoadPercentage"],
                                  capture_output=True, text=True, timeout=30).stdout.strip().splitlines()[0])
    except Exception:  # noqa: BLE001
        return None


rows = manifest()[::7]
xs = [degrade(read_wav(SET / "clean" / r["file"]), "room20", r["file"], lead=0.3, tail=1.0) for r in rows]
f = B.build(key, threads)
f(xs[0]); f(xs[1])
before = load_pct()
t = []
for x in xs:
    a = time.perf_counter(); f(x); t.append((time.perf_counter() - a) * 1000)
res = dict(engine=key, threads=threads, cpu_load_pct=before, clips=len(xs), audio_s_median=round(float(np.median([len(x) for x in xs])) / 16000, 2),
           median_ms=round(float(np.median(t))), p95_ms=round(float(np.percentile(t, 95))), worst_ms=round(max(t)), at=time.strftime("%H:%M:%S"))
print(json.dumps(res), flush=True)
with open(ROOT / "results" / "latency_runs.jsonl", "a", encoding="utf-8") as fh:
    fh.write(json.dumps(res) + "\n")
