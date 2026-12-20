"""How does Parakeet itself spell each project name mid-sentence (its own word pieces), with no names favoured?"""
from common import *  # noqa: F401,F403
import luke_stt as S

S._load()
rec = S._REC["rec"]
names = board_names()
print("board names:", names)
for n in names:
    for v in VOICES[:4] + VOICES[4:5]:
        x = synth(f"Is there anything I need to do for {spoken_name(n)}?", v)
        s = rec.create_stream()
        s.accept_waveform(16000, x)
        rec.decode_stream(s)
        print(f"{n:22} {v:26} {s.result.text!r:60} {' '.join(s.result.tokens)}")
