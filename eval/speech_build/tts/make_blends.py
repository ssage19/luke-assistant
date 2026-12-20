"""Blends of Kokoro's stock British male voices, written as a voices file sherpa-onnx can load.

A Kokoro voice is a table of style vectors (one row per utterance length); a blend is a weighted average of two stock
tables. Nothing here is taken from a recording of anyone: the inputs are the four stock voices shipped with the model.

  venv\\Scripts\\python.exe make_blends.py       -> models\\kokoro-blends\\voices-luke.bin and the speaker numbers of the blends
"""
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SRC = Path(r"D:\LUKE\interface\voice\kokoro\kokoro-multi-lang-v1_0\voices.bin")
OUT = HERE / "models" / "kokoro-blends"
STOCK = {"george": 26, "lewis": 27, "daniel": 24, "fable": 25}
BLENDS = {                       # name -> {stock voice: weight}
    "george60-daniel40": {"george": 0.6, "daniel": 0.4},
    "george50-fable50": {"george": 0.5, "fable": 0.5},
    "george70-lewis30": {"george": 0.7, "lewis": 0.3},
    "daniel50-fable50": {"daniel": 0.5, "fable": 0.5},
}


def main():
    raw = np.fromfile(SRC, dtype=np.float32)
    per = 510 * 256
    n = raw.size // per
    assert n * per == raw.size, raw.size
    v = raw.reshape(n, 510, 256).copy()
    print("stock speakers in the file:", n)
    # The file must keep its size (the model states how many speakers it has), so each blend takes the place of a
    # non-English stock voice Luke never uses (the last ones in the table).
    slots = {}
    for i, (name, mix) in enumerate(BLENDS.items()):
        sid = n - 1 - i
        tot = sum(mix.values())
        v[sid] = sum(v[STOCK[k]] * (w / tot) for k, w in mix.items())
        slots[name] = sid
    OUT.mkdir(parents=True, exist_ok=True)
    v.astype(np.float32).tofile(OUT / "voices-luke.bin")
    (OUT / "blends.json").write_text(json.dumps({"slots": slots, "recipes": BLENDS, "stock": STOCK}, indent=1), encoding="utf-8")
    print(slots)


if __name__ == "__main__":
    main()
