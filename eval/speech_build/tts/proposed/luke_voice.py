"""PROPOSED replacement for interface\\luke_voice.py (written by the speech study, 2026-12-13; not installed).

What changes against the current file, each measured in eval\\speech_build\\tts:
  1. No dropped words. sherpa-onnx 2.x no longer falls back to espeak for Kokoro: any word missing from its lexicon is
     silently skipped ("Luke", "sessions", "items", every numeral...). Phonemes now come from misaki, the text-to-phoneme
     step Kokoro was trained with, and are handed to sherpa-onnx as GenerationConfig.phoneme_codepoints.
     If misaki is not installed the old lexicon path is used, exactly as before.
  2. A request can be abandoned: samples(..., alive=callable) stops between and inside sentences when alive() is False.
  3. Blends of the stock British voices (voice\\kokoro\\voices-luke.bin, made by make_blends.py) are offered as extra voices.
  4. Optional: the same voices on the graphics card through a helper process (luke_voice_gpu_worker.py). Used only when
     it is ready; any failure falls back to the CPU engine for that sentence and the helper is not asked again for a while.
  5. Leading silence is trimmed and the pause after a sentence is set here, so every voice starts at once.

Stock voices only: none is a copy of a real person's voice, and a blend is an average of two stock voices.
"""
import io
import json
import os
import subprocess
import sys
import threading
import time
import wave
from pathlib import Path

import numpy as np

try:
    import sherpa_onnx
except Exception:  # noqa: BLE001
    sherpa_onnx = None

HERE = Path(__file__).resolve().parent
DIR = Path(os.environ.get("LUKE_KOKORO_DIR") or HERE / "voice" / "kokoro" / "kokoro-multi-lang-v1_0")
BLEND_FILE = Path(os.environ.get("LUKE_KOKORO_BLENDS") or HERE / "voice" / "kokoro" / "voices-luke.bin")
THREADS = int(os.environ.get("LUKE_KOKORO_THREADS") or 8)
# name shown in Settings -> (speaker number in the model, accent, the same voice as the PyTorch package names it)
VOICES = {
    "kokoro-george (British)": (26, "gb", "bm_george"),
    "kokoro-lewis (British)": (27, "gb", "bm_lewis"),
    "kokoro-daniel (British)": (24, "gb", "bm_daniel"),
    "kokoro-fable (British)": (25, "gb", "bm_fable"),
    "kokoro-michael (American)": (16, "us", "am_michael"),
    "kokoro-onyx (American)": (17, "us", "am_onyx"),
}
# blends live in voices-luke.bin in the slots make_blends.py wrote them to (see blends.json beside it)
BLENDS = {
    "kokoro-george+daniel (British blend)": (53, "gb", "bm_george*0.6+bm_daniel*0.4"),
    "kokoro-george+fable (British blend)": (52, "gb", "bm_george*0.5+bm_fable*0.5"),
}
_LOCK = threading.Lock()
_TTS = {}
_G2P = {}
STATE = {"g2p": None, "gpu": None, "gpu_why": "", "last": ""}      # what is in use, for /voices or the log


def available():
    return sherpa_onnx is not None and (DIR / "model.onnx").exists()


def names():
    if not available():
        return []
    return list(VOICES) + (list(BLENDS) if BLEND_FILE.exists() else [])


def _spec(voice):
    return VOICES.get(voice) or BLENDS[voice]


def _engine(accent, blends):
    key = (accent, blends)
    if key not in _TTS:
        k = sherpa_onnx.OfflineTtsKokoroModelConfig(
            model=str(DIR / "model.onnx"), voices=str(BLEND_FILE if blends else DIR / "voices.bin"), tokens=str(DIR / "tokens.txt"),
            lexicon=str(DIR / f"lexicon-{accent}-en.txt"))
        cfg = sherpa_onnx.OfflineTtsConfig(model=sherpa_onnx.OfflineTtsModelConfig(kokoro=k, num_threads=THREADS, provider="cpu"), max_num_sentences=1)
        _TTS[key] = sherpa_onnx.OfflineTts(cfg)
    return _TTS[key]


def _g2p(accent):
    """misaki for this accent, or None if it is not installed (then sherpa-onnx's lexicon is used, as before)."""
    if accent not in _G2P:
        try:
            from misaki import en, espeak
            _G2P[accent] = en.G2P(trf=False, british=accent == "gb", fallback=espeak.EspeakFallback(british=accent == "gb"))
            STATE["g2p"] = "misaki"
        except Exception as e:  # noqa: BLE001
            _G2P[accent] = None
            STATE["g2p"] = f"lexicon only ({type(e).__name__})"
    return _G2P[accent]


def warm(voice="kokoro-george (British)"):
    """Load everything a first sentence needs (call from a background thread at start-up or when the voice is chosen)."""
    try:
        samples("Ready.", voice)
    except Exception as e:  # noqa: BLE001
        print("kokoro warm-up:", e, file=sys.stderr)


def trim(x, sr, lead=0.02, tail=0.10, floor_db=-45.0):
    """Cut silence at both ends, keep `lead` s before the first sound and exactly `tail` s after the last."""
    if not len(x):
        return x
    thr = (np.abs(x).max() + 1e-9) * 10 ** (floor_db / 20)
    loud = np.nonzero(np.abs(x) > thr)[0]
    if not len(loud):
        return x[:0]
    a = max(0, loud[0] - int(sr * lead))
    b = min(len(x), loud[-1] + int(sr * 0.03))
    return np.concatenate([x[a:b], np.zeros(int(sr * tail), dtype=np.float32)])


# ------------------------------------------------------------------ the graphics-card helper (optional)
class _Gpu:
    """One helper process; every call is serialised. Anything unexpected marks it down for RETRY_S and returns None."""
    RETRY_S = 300

    def __init__(self):
        self.p, self.lock, self.down_until, self.n = None, threading.Lock(), 0.0, 0
        self.python = os.environ.get("LUKE_VOICE_GPU_PYTHON") or ""
        self.script = os.environ.get("LUKE_VOICE_GPU_WORKER") or str(HERE / "luke_voice_gpu_worker.py")
        self.min_free = os.environ.get("LUKE_VOICE_GPU_MIN_FREE_MB") or "3000"
        self.extra = os.environ.get("LUKE_VOICE_GPU_ARGS", "").split()

    def configured(self):
        return bool(self.python) and Path(self.python).exists() and Path(self.script).exists()

    def start(self):
        """Blocking (the helper needs a while to load): call from a background thread."""
        if not self.configured() or time.time() < self.down_until:
            return False
        with self.lock:
            if self.p and self.p.poll() is None:
                return True
            try:
                flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
                self.p = subprocess.Popen([self.python, self.script, "--min-free-mb", self.min_free] + self.extra, stdin=subprocess.PIPE,
                                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=flags)
                first = json.loads(self.p.stdout.readline() or b"{}")
                if not first.get("ready"):
                    raise RuntimeError(first.get("why") or "the helper did not start")
                STATE["gpu"], STATE["gpu_why"] = True, f"{first.get('device')}, {first.get('used_mb')} MB in use"
                return True
            except Exception as e:  # noqa: BLE001
                self._down(str(e))
                return False

    def _down(self, why):
        STATE["gpu"], STATE["gpu_why"] = False, why[:200]
        self.down_until = time.time() + self.RETRY_S
        try:
            if self.p:
                self.p.kill()
        except Exception:  # noqa: BLE001
            pass
        self.p = None

    def ready(self):
        if self.p is not None and self.p.poll() is not None:      # it has stopped on its own (out of memory, closed from outside)
            self._down("the helper stopped")
        return self.p is not None and time.time() >= self.down_until

    def stop(self):
        with self.lock:
            try:
                if self.p and self.p.poll() is None:
                    self.p.stdin.write(b'{"quit": true}\n'); self.p.stdin.flush()
                    self.p.wait(timeout=5)
            except Exception:  # noqa: BLE001
                pass
            self._down("stopped"); self.down_until = 0.0; STATE["gpu"] = None

    def samples(self, text, spec, speed):
        if not self.ready():
            return None
        with self.lock:
            try:
                self.n += 1
                self.p.stdin.write(json.dumps({"id": self.n, "text": text, "voice": spec, "speed": speed}).encode("utf-8") + b"\n")
                self.p.stdin.flush()
                head = json.loads(self.p.stdout.readline() or b"{}")
                if head.get("id") != self.n or "error" in head or "n" not in head:
                    raise RuntimeError(head.get("error") or "no answer from the helper")
                raw = self.p.stdout.read(head["n"] * 2)
                if len(raw) != head["n"] * 2:
                    raise RuntimeError("the helper stopped mid-sentence")
                return np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0, int(head["sr"])
            except Exception as e:  # noqa: BLE001
                self._down(str(e))
                return None


GPU = _Gpu()


# ------------------------------------------------------------------ speaking
def samples(text, voice, speed=1.0, alive=None):
    """-> (float32 samples, sample rate). `alive`: optional callable; when it returns False the work is abandoned and
    (empty array, rate) comes back."""
    sid, accent, spec = _spec(voice)
    if alive and not alive():
        return np.zeros(0, dtype=np.float32), 24000
    got = GPU.samples(text, spec, float(speed)) if GPU.ready() else None
    if got is not None:
        STATE["last"] = "gpu"
        return got
    with _LOCK:
        if alive and not alive():                         # it was abandoned while waiting its turn
            return np.zeros(0, dtype=np.float32), 24000
        tts = _engine(accent, voice in BLENDS)
        g2p = _g2p(accent)
        cb = (lambda s, p: 1 if alive() else 0) if alive else None
        if g2p is not None:
            ph, _ = g2p(text)
            cfg = sherpa_onnx.GenerationConfig()
            cfg.sid, cfg.speed = sid, float(speed)
            cfg.phoneme_codepoints = [[ord(c) for c in ph]]
            audio = tts.generate(text, cfg, callback=cb) if cb else tts.generate(text, cfg)
        else:
            audio = tts.generate(text, sid=sid, speed=float(speed), callback=cb)
        STATE["last"] = "cpu"
    return np.asarray(audio.samples, dtype=np.float32), audio.sample_rate


def wav(text, voice, length_scale=None, alive=None):
    """A WAV file's bytes (b"" if abandoned). `length_scale` follows Piper's meaning (larger = slower)."""
    x, sr = samples(text, voice, 1.0 / float(length_scale or 1.0), alive)
    if not len(x):
        return b""
    x = trim(x, sr)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())
    return buf.getvalue()
