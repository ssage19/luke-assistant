"""The sound-alike hint (interface\\luke_soundalike.py) on what the recogniser still writes with names favoured the new way:
does it point at the right project when the name was missed, and how often does it point at one in ordinary sentences?
    ..\\..\\interface\\server-venv\\Scripts\\python.exe sound_bench.py
"""
import json

from common import *  # noqa: F401,F403
import bench as B
import luke_soundalike as SA

CACHE = HERE / "decoded_names_fixed.json"
if CACHE.exists():
    rows = json.loads(CACHE.read_text(encoding="utf-8"))
else:
    h = B.CONFIGS["commands as today, names fixed"]
    rows = [{"kind": k, "text": t, "name": n, "voice": v, "cond": c, "out": B.decode(x, h)} for k, t, n, v, c, x in B.DATA]
    CACHE.write_text(json.dumps(rows, ensure_ascii=False, indent=0), encoding="utf-8")
# real transcripts seen on the PC, and words he says every day that must not point anywhere
REAL = [("name", "is there anything I need to do for the anger?", "The Anchored")]
EVERYDAY = ["what time is it?", "go to sleep", "tell it to proceed", "what's the weather like?", "read me the last answer",
            "remember to buy milk", "how is the machine holding up?", "send it", "brief me", "what did it say?",
            "the answer was wrong", "insert a row", "put the panel back", "carry on", "what happened today?",
            "is there anything waiting on me?", "you can tell it to turn on confirm production file for both boards."]
for t in EVERYDAY:
    REAL.append(("decoy", t, None))
rows += [{"kind": k, "text": t, "name": n, "voice": "-", "cond": "real", "out": t} for k, t, n in REAL]

for th in (0.2, 0.25, 0.3, 0.35, 0.4):
    SA.MAX_SCORE = th
    rec = rec_n = wrong = false_dec = dec_n = 0
    shown = []
    for r in rows:
        hs = SA.hints(r["out"], B.names)
        if r["kind"] == "name":
            if squash(r["name"]) in squash(r["out"]):
                continue
            rec_n += 1
            if any(n == r["name"] for _, n in hs):
                rec += 1
            elif hs:
                wrong += 1
        else:
            dec_n += 1
            if hs:
                false_dec += 1
                shown.append(f"{r['out']!r} -> {hs}")
    print(f"threshold {th:.2f}: missed names recovered {rec}/{rec_n} (pointed elsewhere {wrong}) | ordinary sentences with a hint {false_dec}/{dec_n}")
    for s in shown[:5]:
        print("      ", s)
SA.MAX_SCORE = 0.30
print("tonight's sentence:", SA.hints("is there anything I need to do for the anger?", B.names))
