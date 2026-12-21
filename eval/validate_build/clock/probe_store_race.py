"""Probe for a finding of t_clock.py: luke_persist.Store.flush() can run on its own timer thread and on the caller's
thread at once (luke_tasks.tick does changed() then flush()); both write <file>.tmp and os.replace it, outside the lock.
This hammers that pattern on a scratch file and counts the failed writes Store reports.
    python probe_store_race.py
"""
import io
import contextlib
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
IFACE = next(p for p in HERE.parents if (p / "interface" / "luke_server.py").exists()) / "interface"
sys.path.insert(0, str(IFACE))
import luke_persist  # noqa: E402

d = HERE / "scratch" / f"store-race-{os.getpid()}"
d.mkdir(parents=True, exist_ok=True)
data = {"n": 0}
st = luke_persist.Store("probe", lambda: dict(data, pad="x" * 20000), every=0.002)
st.enable(d / "state.json")
buf = io.StringIO()
fails = 0
with contextlib.redirect_stdout(buf):
    for i in range(3000):
        data["n"] = i
        st.changed()                 # a timer flush in 2 ms ...
        time.sleep(0.0019)
        if not st.flush():           # ... and the caller's own flush at about the same moment
            fails += 1
        st._warned = False           # count every failure, not only the first
time.sleep(0.05)
st.flush()
st.disable()
final = (d / "state.json").read_text(encoding="utf-8")
warned = buf.getvalue().count("could not be written")
last = "2999" if '"n":2999' in final else "NOT the last value"
print(f"3000 overlapping flushes: {fails} returned False, {warned} 'could not be written' lines; final file holds n={last}")
for p in d.iterdir():
    p.unlink()
d.rmdir()
