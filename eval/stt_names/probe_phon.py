"""Can eSpeak (already installed for the Kokoro voices) give phonemes fast enough to compare heard phrases with names?"""
import time

from common import *  # noqa: F401,F403
import espeakng_loader
from phonemizer.backend.espeak.wrapper import EspeakWrapper

EspeakWrapper.set_library(espeakng_loader.get_library_path())
EspeakWrapper.set_data_path(espeakng_loader.get_data_path())
from phonemizer.backend import EspeakBackend  # noqa: E402

t = time.time()
be = EspeakBackend("en-us", preserve_punctuation=False, with_stress=False)
print(f"load {1000 * (time.time() - t):.0f} ms")
words = ["the anchored", "the anger", "the answer", "yarrow panel", "your panel", "yellow", "your old panel", "yarrow pinion",
         "stone under harbor", "heron yard", "hair and yard", "the anchors", "kite brain", "the anchored game"]
t = time.time()
out = be.phonemize(words, strip=True)
print(f"{len(words)} phrases {1000 * (time.time() - t):.0f} ms")
for w, p in zip(words, out):
    print(f"{w:22} {p}")
t = time.time()
for w in words:
    be.phonemize([w], strip=True)
print(f"one at a time: {1000 * (time.time() - t) / len(words):.1f} ms each")
