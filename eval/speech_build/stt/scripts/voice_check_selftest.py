"""Builds a stand-in "recording" folder from a stock synthetic voice so that voice_check.py analyse can be tried
without anyone's real voice. The folder is clearly named synthetic."""
import json
import sys
from pathlib import Path

import soundfile as sf

sys.path.insert(0, str(Path(__file__).parent))
import capture_sim as C
from common import ROOT

sys.path.insert(0, str(ROOT))
import voice_check as V

out = ROOT / "voice_check_data" / "SYNTHETIC_selftest_kokoro-lewis"
out.mkdir(parents=True, exist_ok=True)
say = {r["say"]: r for r in C.ROWS if r["voice"] == "kokoro-lewis"}
alias = {"Luke, what's the status of Osprey Bay Models?": "Luke, what's the status of Osprey Bay Models?"}
for i, line in enumerate(V.LINES):
    r = say[line]
    x, _, _ = C.stream(r, level=0.03, noise="fan", noise_rms=0.004, lead=1.5, tail=2.0)
    sf.write(str(out / f"{i:02d}.wav"), x, 16000, subtype="PCM_16")
(out / "lines.json").write_text(json.dumps(V.LINES, indent=1), encoding="utf-8")
print(out)
