"""Why does the current engine sometimes write "Luke Luke Luke Luke go to sleep"?

Varies the silence before the first word (the page's pre-roll is about 0.3 s) and how strongly names are favoured.
"""
import json
import re
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from common import NAMES, ROOT, SET, WAKE, degrade, edits, first_word, manifest, norm, read_wav
import engines as E

ROWS = [r for r in manifest() if r["kind"] in ("cmd", "num", "ask") and r["ref"].startswith("luke")][::2]
FOLLOW = [r for r in manifest() if r["kind"] == "follow"]
CONF = {
    "no names, greedy": dict(names=None),
    "names at 1.5": dict(score=1.5),
    "names at 2.0": dict(score=2.0),
    "names at 2.5 (now)": dict(score=2.5),
    "names at 2.5, without 'Luke' in the list": dict(score=2.5, names=[n for n in NAMES if n != "Luke"]),
    "names at 2.5, 'Luke' only": dict(score=2.5, names=["Luke"]),
}
STUT = re.compile(r"\b(luke\W+){2,}", re.I)


def dedupe(t):
    """What a one-line repair on the server would do: "Luke Luke Luke go" -> "Luke go"."""
    return re.sub(r"^\W*((?:hey\W+)?luke)(?:\W+luke)+\b", r"\1", t, flags=re.I)


def main():
    res = {}
    for cn, kw in CONF.items():
        f = E.transducer(E.CUR / "parakeet-tdt-0.6b-v2-int8", threads=4, **kw)
        for cond in ("clean", "fan15"):
            for lead in (0.0, 0.1, 0.3, 0.6, 1.0):
                st = name = ex = ex2 = 0
                for r in ROWS:
                    x = degrade(read_wav(SET / "clean" / r["file"]), cond, r["file"], lead=lead, tail=1.0)
                    t = f(x)
                    st += bool(STUT.search(t)); name += first_word(t) in WAKE
                    ex += norm(t) == norm(r["ref"]); ex2 += norm(dedupe(t)) == norm(r["ref"])
                k = len(ROWS)
                res[f"{cn} | {cond} | {lead}s before"] = dict(n=k, stutter=round(100 * st / k, 1), name=round(100 * name / k, 1),
                                                              exact=round(100 * ex / k, 1), exact_after_repair=round(100 * ex2 / k, 1))
                print(f"{cn:42s} {cond:6s} lead {lead:3.1f}s  stutter {100*st/k:5.1f}%  name {100*name/k:5.1f}%  exact {100*ex/k:5.1f}%  exact after repair {100*ex2/k:5.1f}%", flush=True)
        # phrases with no name: does favouring names put a "Luke" where none was said?
        ghost = ex = 0
        for r in FOLLOW:
            x = degrade(read_wav(SET / "clean" / r["file"]), "fan15", r["file"], lead=0.3, tail=1.0)
            t = f(x)
            ghost += "luke" in t.lower(); ex += norm(t) == norm(r["ref"])
        res[f"{cn} | no-name phrases, fan15"] = dict(n=len(FOLLOW), luke_invented=ghost, exact=round(100 * ex / len(FOLLOW), 1))
        print(f"{cn:42s} no-name phrases: 'Luke' invented in {ghost}/{len(FOLLOW)}, exact {100*ex/len(FOLLOW):.1f}%", flush=True)
    (ROOT / "results" / "stutter.json").write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
