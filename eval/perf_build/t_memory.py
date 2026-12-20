"""Speech models nobody uses are let go (luke_memory, 2026-12-18). Offline, with stand-in caches.
    python t_memory.py
"""
import sys
from pathlib import Path

IFACE = next(p for p in Path(__file__).resolve().parents if (p / "interface" / "luke_server.py").exists()) / "interface"
sys.path.insert(0, str(IFACE))
import luke_memory as M  # noqa: E402

ok = bad = 0


def check(c, what):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    if not c:
        print("FAIL", what)


piper, whisper, kokoro = {"alan": object()}, {"base.en": object(), "small.en": object()}, {"gb": object()}
M.manage("piper", piper)
M.manage("whisper", whisper)
M.manage("kokoro", kokoro)
t0 = 1_000_000.0
M.touch("whisper", "small.en"); M._USED[("whisper", "small.en")] = t0
M.touch("whisper", "base.en"); M._USED[("whisper", "base.en")] = t0 + 600
M._USED[("piper", "alan")] = t0
M._USED[("kokoro", "gb")] = t0
check(M.sweep(t0 + 300) == [], "nothing idle long enough: nothing released")
out = M.sweep(t0 + M.IDLE_S + 10)
check(out == [("whisper", "small.en")] and "small.en" not in whisper and "base.en" in whisper,
      f"the idle extra model is released, the most recent one kept ({out})")
check("alan" in piper and "gb" in kokoro, "the only model of its kind is never released, however idle")
piper["amy"] = object()
M.touch("piper", "amy")
M._USED[("piper", "amy")] = t0 + 5000
out = M.sweep(t0 + 5000 + M.IDLE_S + 10)
check(out == [("piper", "alan")] and list(piper) == ["amy"], f"both idle: the older voice goes, the most recent stays ({out})")
piper["alan"] = object()
M.touch("piper", "alan")
M._USED[("piper", "alan")] = t0 + 5000 + M.IDLE_S + 20
out = M.sweep(t0 + 5000 + 2 * M.IDLE_S + 30)
check(out == [("piper", "amy")] and list(piper) == ["alan"], f"after switching back, the other voice goes ({out})")
held = whisper["base.en"]
whisper["small.en"] = object()
M._USED[("whisper", "small.en")] = t0 + 9e6
M._USED[("whisper", "base.en")] = t0
M.sweep(t0 + 9e6 + 10)
check("base.en" not in whisper and held is not None, "a model a caller still holds stays alive for that caller (only the cache lets go)")
check(M.status()["released"] == 4, f"released count ({M.status()})")
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
