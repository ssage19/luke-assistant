import sys, time, subprocess
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from common import *
import engines as E
def mem(): return int(subprocess.run(["nvidia-smi","--query-gpu=memory.used","--format=csv,noheader,nounits"],capture_output=True,text=True).stdout.strip())
rows=[r for r in manifest()][::12]
xs=[degrade(read_wav(SET/"clean"/r["file"]),"room20",r["file"]) for r in rows]
import numpy as np
for name in sys.argv[1:]:
    m0=mem(); t=time.perf_counter()
    path = E.CUR/name if (E.CUR/name/"model.bin").exists() else E.M/"fw"/name
    f=E.whisper(path, device="cuda", compute="float16"); ld=time.perf_counter()-t
    f(xs[0]); ts=[]
    for x in xs:
        a=time.perf_counter(); h=f(x); ts.append((time.perf_counter()-a)*1000)
    print(name, "load s", round(ld,1), "GPU MiB added", mem()-m0, "ms median", round(np.median(ts)), "max", round(max(ts)), "| last:", h, flush=True)
    del f
