import io, sys, wave, numpy as np
sys.path.insert(0, "D:/LUKE/interface")
from pathlib import Path
from piper import PiperVoice
from piper.config import SynthesisConfig
m = next(Path("D:/LUKE/interface/voice").rglob("*alan*.onnx"))
v = PiperVoice.load(str(m))
for ss in (0.0, 0.05, 0.12, 0.25):
    for text in ("Done. Anything else?", "Yes. It's on D."):
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            v.synthesize_wav(text, wf, syn_config=SynthesisConfig(length_scale=1/1.1, sentence_silence=ss))
        with wave.open(io.BytesIO(buf.getvalue())) as w:
            sr = w.getframerate(); x = np.abs(np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.int32))
        loud = np.nonzero(x > max(60, int(x.max() * 10 ** (-45 / 20))))[0]
        print(ss, repr(text), "longest quiet inside %.3f s" % (np.diff(loud).max() / sr))
