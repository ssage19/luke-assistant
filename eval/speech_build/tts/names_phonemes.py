"""Pronunciation table check: how each name is turned into sounds as written, and with the respelling in luke_say.SAY.
Kokoro's phonemes come from misaki; Piper's from espeak-ng (through piper-tts). Read by eye; results\\names_phonemes.txt.

  venv\\Scripts\\python.exe names_phonemes.py
"""
import sys
from pathlib import Path

from misaki import en, espeak
from piper import PiperVoice

from luke_say import SAY

HERE = Path(__file__).resolve().parent
sys.stdout.reconfigure(encoding="utf-8")
g2p = en.G2P(trf=False, british=True, fallback=espeak.EspeakFallback(british=True))
alan = PiperVoice.load(r"D:\LUKE\interface\voice\models\en_GB-alan-medium.onnx")
EXTRA = ["Mr. Hale", "Mister Hale", "Stone Under Harbor", "Yarrow Panel", "Luke", "Claude", "Haiku", "Sonnet", "Opus", "Parakeet", "Piper", "Whisper",
         "Kokoro", "ko ko ro", "vee ram", "V RAM", "Kwen", "kai cad", "Jarvis", "gigabytes", "sessions", "luke server dot pie", "dot P Y"]


def kok(t):
    return g2p(t)[0]


def pip(t):
    return " ".join("".join(s) for s in alan.phonemize(t))


lines = [f"{'written':22} {'Kokoro (misaki)':28} {'Piper Alan (espeak)':28} | {'respelling':20} {'Kokoro':28} {'Piper Alan':28}"]
for k, v in SAY.items():
    lines.append(f"{k:22} {kok(k):28} {pip(k):28} | {v:20} {kok(v):28} {pip(v):28}")
lines.append("")
for k in EXTRA:
    lines.append(f"{k:22} {kok(k):28} {pip(k):28}")
(HERE / "results" / "names_phonemes.txt").write_text("\n".join(lines), encoding="utf-8")
print("\n".join(lines))
