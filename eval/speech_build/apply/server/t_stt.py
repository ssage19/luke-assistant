"""The installed interface\\luke_stt.py: the repeated-name repair and the thread count, in this process.
Same clips and conditions as the hearing study's scripts\\stutter.py (the "names at 2.5 (now)" rows with 0.6 s and
1.0 s of quiet before the first word, where the repeats were found). Stock synthesized voices only.

  eval\\speech_build\\stt\\venv\\Scripts\\python.exe t_stt.py        (that environment has the study's scoring helpers)

Clips whose raw text had the name repeated are saved to stutter_clips\\ for the test through the running server.
"""
import json
import re
import sys
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, r"D:\LUKE\eval\speech_build\stt\scripts")
sys.path.insert(0, r"D:\LUKE\interface")
sys.stdout.reconfigure(encoding="utf-8")
from common import NAMES, SET, degrade, manifest, norm, read_wav

import luke_stt

ok = []


def check(name, cond, detail=""):
    ok.append(bool(cond))
    print(("PASS " if cond else "FAIL ") + name + (("  | " + str(detail)) if detail != "" else ""), flush=True)


REAL = luke_stt._REPEAT
fix = lambda t: REAL.sub(r"\1", t)
CASES = [("Luke Luke Luke go to sleep", "Luke go to sleep"), ("Luke, Luke, Luke, go to sleep.", "Luke, go to sleep."),
         ("Luke Luke Luke Luke go to sleep", "Luke go to sleep"), ("Hey Luke, Luke, stop.", "Hey Luke, stop."), ("luke. Luke brief me", "luke brief me"),
         ("Luke, go to sleep.", "Luke, go to sleep."), ("Tell Luke Luke is here.", "Tell Luke Luke is here."), ("Luke Lukewarm water is fine.", "Luke Lukewarm water is fine."),
         ("Luke, Lucas called.", "Luke, Lucas called."), ("", ""), ("Luke", "Luke"), ("Luke Luke", "Luke")]
bad = [(a, fix(a), b) for a, b in CASES if fix(a) != b]
check(f"the repair on {len(CASES)} written cases", not bad, bad)
check("recogniser threads", luke_stt.THREADS == 4, luke_stt.THREADS)
check("names are still favoured at 2.5", luke_stt.FAVOUR == 2.5)

STUT = re.compile(r"\b(luke\W+){2,}", re.I)
ROWS = [r for r in manifest() if r["kind"] in ("cmd", "num", "ask") and r["ref"].startswith("luke")][::2]
OUT = HERE / "stutter_clips"
OUT.mkdir(exist_ok=True)
saved = []
res = {}
for lead in (0.3, 0.6, 1.0):
    st = st2 = ex = ex2 = 0
    for r in ROWS:
        x = degrade(read_wav(SET / "clean" / r["file"]), "clean", r["file"], lead=lead, tail=1.0)
        luke_stt._REPEAT = re.compile(r"(?!)()")               # what the engine wrote
        raw = luke_stt.text(x, NAMES)
        luke_stt._REPEAT = REAL                                 # what the installed module returns
        got = luke_stt.text(x, NAMES)
        assert got == fix(raw), (raw, got)
        st += bool(STUT.search(raw)); st2 += bool(STUT.search(got))
        ex += norm(raw) == norm(r["ref"]); ex2 += norm(got) == norm(r["ref"])
        if STUT.search(raw):
            name = f"lead{lead}__{r['file']}"
            with wave.open(str(OUT / name), "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
                w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())
            saved.append({"file": name, "ref": r["ref"], "raw": raw, "repaired": got})
            if len(saved) <= 8:
                print(f"      {raw!r} -> {got!r}")
    k = len(ROWS)
    res[lead] = dict(n=k, repeated_before=st, repeated_after=st2, exact_before=ex, exact_after=ex2)
    print(f"   {lead:.1f} s of quiet before: name repeated in {st}/{k} before, {st2}/{k} after; exactly right {ex}/{k} before, {ex2}/{k} after", flush=True)
(OUT / "clips.json").write_text(json.dumps(saved, indent=1), encoding="utf-8")
(HERE / "t_stt_result.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
tot = sum(v["repeated_before"] for v in res.values())
check("the engine still repeats the name on some of these clips (so the repair is being exercised)", tot > 0, f"{tot} clips")
LEADING = re.compile(r"^\W*(luke\W+){2,}", re.I)
left = [c for c in saved if STUT.search(c["repaired"])]
check("no text begins with the repeated name after the repair", not any(LEADING.search(c["repaired"]) for c in saved))
check("what the measured repair does not cover: a name repeated at the END of the text (left as the engine wrote it)", len(left) <= 1,
      [c["repaired"] for c in left])
check("exact commands do not get worse", all(v["exact_after"] >= v["exact_before"] for v in res.values()))
print(f"\n{sum(ok)} of {len(ok)} pass")
sys.exit(0 if all(ok) else 1)
