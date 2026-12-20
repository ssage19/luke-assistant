"""Luke's second family of voices: Kokoro (Apache 2.0), run on this PC's CPU through sherpa-onnx.

Added 2026-12-13 beside the Piper voices because the user asked for clearer, better-pronounced speech with a composed
British manner. These are Kokoro's own stock voices; none is a copy of a real person's voice, and a blend is a weighted
average of two stock voices. See eval\\tts_bench for the first measurements and eval\\speech_build\\tts for the study
the following came from (applied 2026-12-13; checks in eval\\speech_build\\apply\\server):

  * No dropped words. sherpa-onnx 2.x no longer falls back to espeak for Kokoro: a word missing from its lexicon is
    skipped without a sound ("Luke", "sessions", every numeral). The sounds of each sentence now come from misaki, the
    text-to-phoneme step Kokoro was trained with, and are handed to the same engine. If misaki cannot be loaded, or
    fails on a sentence, the lexicon is used as before and a line is logged, with the words that will not be said.
  * A request can be abandoned: samples(..., alive=callable) stops before, between and inside sentences.
  * Two blends of the stock British voices (voice\\kokoro\\voices-luke.bin) are offered when that file is sound.
  * 12 threads instead of 8 (LUKE_KOKORO_THREADS).

Nothing here uses the graphics card.
"""
import io
import os
import re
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
try:
    THREADS = max(1, int(os.environ.get("LUKE_KOKORO_THREADS") or 12))     # measured: 8 -> 12 is 25-30% less time a sentence; 24 is worse
except ValueError:
    THREADS = 12
# name shown in Settings -> (speaker number in the model, British or American pronunciation)
VOICES = {
    "kokoro-george (British)": (26, "gb"),
    "kokoro-lewis (British)": (27, "gb"),
    "kokoro-daniel (British)": (24, "gb"),
    "kokoro-fable (British)": (25, "gb"),
    "kokoro-michael (American)": (16, "us"),
    "kokoro-onyx (American)": (17, "us"),
}
# Blends live in voices-luke.bin, in the places of stock voices Luke never uses (made by eval\speech_build\tts\make_blends.py;
# the recipe is in voice\kokoro\voices-luke.json). name -> (speaker number, accent, the stock voice to use if the file is unusable)
BLENDS = {
    "kokoro-george+daniel (British blend)": (53, "gb", "kokoro-george (British)"),      # George 60%, Daniel 40%
    "kokoro-george+fable (British blend)": (52, "gb", "kokoro-george (British)"),       # George 50%, Fable 50%
}
_ROW = 510 * 256 * 4                 # bytes of one voice in the file
_LOCK = threading.Lock()             # one sentence at a time
_G2P_LOCK = threading.Lock()
_TTS = {}
_G2P = {}
_LEX = {}
_SAID = set()
STATE = {"g2p": None, "blends": None, "threads": THREADS, "last": "", "fallbacks": 0}      # what is in use, for /voices and the log


def _log(*a):
    try:
        print(time.strftime("%H:%M:%S"), "kokoro:", *a, file=sys.stderr, flush=True)
    except Exception:  # noqa: BLE001
        pass


def available():
    return sherpa_onnx is not None and (DIR / "model.onnx").exists()


def blends_ok():
    """The blend file is used only if it is the stock file with nothing but the unused places changed."""
    if STATE["blends"] is None:
        try:
            stock = DIR / "voices.bin"
            ok = BLEND_FILE.exists() and BLEND_FILE.stat().st_size == stock.stat().st_size
            if ok:
                a, b = np.memmap(stock, dtype=np.uint8, mode="r"), np.memmap(BLEND_FILE, dtype=np.uint8, mode="r")
                for sid, _ in VOICES.values():                       # the stock voices Luke offers must be untouched in it
                    ok = ok and bool(np.array_equal(a[sid * _ROW:(sid + 1) * _ROW], b[sid * _ROW:(sid + 1) * _ROW]))
                for sid, _, _ in BLENDS.values():                    # and each blend must really be there
                    ok = ok and not bool(np.array_equal(a[sid * _ROW:(sid + 1) * _ROW], b[sid * _ROW:(sid + 1) * _ROW]))
                del a, b
            if BLEND_FILE.exists() and not ok:
                _log("voices-luke.bin does not match the stock voices file; the blends are not offered")
            STATE["blends"] = bool(ok)
        except Exception as e:  # noqa: BLE001
            _log("the blends are not offered:", e)
            STATE["blends"] = False
    return STATE["blends"]


def names():
    if not available():
        return []
    return list(VOICES) + (list(BLENDS) if blends_ok() else [])


def known(voice):
    return voice in VOICES or voice in BLENDS


def _spec(voice):
    """-> (speaker number, accent, the stock speaker to use if the blend file turns out to be unusable)"""
    if voice in BLENDS:
        sid, accent, stock = BLENDS[voice]
        return sid, accent, VOICES[stock][0]
    sid, accent = VOICES[voice]
    return sid, accent, sid


def _make(accent, blend):
    k = sherpa_onnx.OfflineTtsKokoroModelConfig(
        model=str(DIR / "model.onnx"), voices=str(BLEND_FILE if blend else DIR / "voices.bin"), tokens=str(DIR / "tokens.txt"),
        lexicon=str(DIR / f"lexicon-{accent}-en.txt"), data_dir=str(DIR / "espeak-ng-data"), dict_dir=str(DIR / "dict"),
        lang="en-gb" if accent == "gb" else "en-us")
    cfg = sherpa_onnx.OfflineTtsConfig(model=sherpa_onnx.OfflineTtsModelConfig(kokoro=k, num_threads=THREADS, provider="cpu"), max_num_sentences=1)
    return sherpa_onnx.OfflineTts(cfg)


def _engine(accent):
    """-> (engine, whether it holds the blends). One engine an accent: the blend file is the stock file with four unused
    places replaced (checked in blends_ok), so the British stock voices are served from it too and nothing is loaded twice."""
    if accent not in _TTS:
        blend = accent == "gb" and blends_ok()
        t = time.time()
        try:
            tts = _make(accent, blend)
        except Exception as e:  # noqa: BLE001
            if not blend:
                raise
            _log("the engine would not load voices-luke.bin; the stock voices file is used and the blends speak as George:", type(e).__name__, e)
            STATE["blends"], blend = False, False
            tts = _make(accent, False)
        _TTS[accent] = (tts, blend)
        _log(f"engine ready ({accent}{', with blends' if blend else ''}, {THREADS} threads, {time.time() - t:.1f} s)")
    try:
        import luke_memory
        luke_memory.touch("kokoro", accent)
    except Exception:  # noqa: BLE001
        pass
    return _TTS[accent]


def _g2p(accent):
    """misaki for this accent, or None when it cannot be used (then sherpa-onnx's lexicon is used, as before)."""
    with _G2P_LOCK:
        if accent not in _G2P:
            t = time.time()
            try:
                from misaki import en, espeak
                g = en.G2P(trf=False, british=accent == "gb", fallback=espeak.EspeakFallback(british=accent == "gb"))
                ph, _ = g("Luke is ready.")
                if not ph:
                    raise RuntimeError("no phonemes came back")
                _G2P[accent] = g
                STATE["g2p"] = "misaki"
                _log(f"misaki ready ({accent}, {time.time() - t:.1f} s)")
            except Exception as e:  # noqa: BLE001
                _G2P[accent] = None
                STATE["g2p"] = f"lexicon only ({type(e).__name__}: {str(e)[:120]})"
                _log("misaki could not be loaded; the lexicon is used and some words will not be spoken:", type(e).__name__, e)
        return _G2P[accent]


def prepare(accent="gb"):
    """Load misaki ahead of the first sentence (7-10 s). Call from a background thread at start-up."""
    if available():
        _g2p(accent)


def warm(voice="kokoro-george (British)"):
    """Load everything a first sentence in this voice needs. Call from a background thread."""
    try:
        if available() and known(voice):
            samples("Ready.", voice)
            return True
    except Exception as e:  # noqa: BLE001
        _log("warm-up failed:", type(e).__name__, e)
    return False


def ready(voice):
    """Would a sentence in this voice start without loading anything?"""
    if not (available() and known(voice)):
        return False
    accent = _spec(voice)[1]
    return accent in _TTS and accent in _G2P


def _unsaid(text, accent):
    """Words the lexicon does not hold (sherpa-onnx skips them in silence). Only used when misaki is not."""
    try:
        if accent not in _LEX:
            with open(DIR / f"lexicon-{accent}-en.txt", encoding="utf-8") as f:
                _LEX[accent] = {line.split(" ", 1)[0] for line in f}
        return [w for w in re.findall(r"[A-Za-z][A-Za-z']*|\d+", text) if w.lower() not in _LEX[accent] and w not in _LEX[accent]]
    except Exception:  # noqa: BLE001
        return []


_SPLIT = re.compile(r"(?<=[.!?…;:])[\"')\]]?\s+(?=\S)")


_ENDS = re.compile(r"[.!?…][\"')\]”’]*$")


def _sentences(text, limit=280):
    """Sentences, one at a time (clauses after ; or : are joined while short), cut at a comma or a space when one alone
    is too long for the model (510 sounds)."""
    out = []
    for s in _SPLIT.split(text.strip()):
        while len(s) > limit:
            cut = s.rfind(", ", limit // 3, limit)
            if cut < 0:
                cut = s.rfind(" ", limit // 3, limit)
            cut = cut + 1 if cut > 0 else limit
            out.append(s[:cut].strip())
            s = s[cut:].strip()
        if s and out and len(out[-1]) + len(s) < 120 and not _ENDS.search(out[-1]):   # a finished sentence stays on its own, so a pause can follow it
            out[-1] += " " + s
        elif s:
            out.append(s)
    return out


# Quiet added between two sentences of one piece. Made together, "Done. Anything else?" had 0.04 s between the sentences
# (measured through /speak), where two pieces are about 0.3 s apart. Each sentence is now made on its own; it carries
# some quiet of its own at each end, and this is added to it. Measured, not listened to.
SENTENCE_GAP = 0.16


def samples(text, voice, speed=1.0, alive=None):
    """-> (float32 samples, sample rate). `alive`: optional callable; when it returns False the work is abandoned and
    (empty array, rate) comes back."""
    sid, accent, stock_sid = _spec(voice)
    none = np.zeros(0, dtype=np.float32), 24000
    if alive and not alive():
        return none
    with _LOCK:
        if alive and not alive():                         # abandoned while it waited for its turn
            return none
        tts, has_blends = _engine(accent)
        if not has_blends:
            sid = stock_sid
        g2p = _g2p(accent)
        cb = (lambda s, p: 1 if alive() else 0) if alive else None
        parts, sr, ended = [], 24000, False
        if g2p is not None:
            try:
                for i, sent in enumerate(_sentences(text)):
                    if alive and not alive():
                        return none
                    ph, _ = g2p(sent)
                    if not ph or not ph.strip():
                        continue
                    cfg = sherpa_onnx.GenerationConfig()
                    cfg.sid, cfg.speed = sid, float(speed)
                    cfg.phoneme_codepoints = [[ord(c) for c in ph]]
                    audio = tts.generate(sent, cfg, callback=cb) if cb else tts.generate(sent, cfg)
                    x = np.asarray(audio.samples, dtype=np.float32)
                    sr = audio.sample_rate
                    if not len(x):
                        raise RuntimeError("no sound came back for: " + sent[:60])
                    if parts and ended:                       # after a finished sentence: about the same gap as between two pieces
                        parts.append(np.zeros(int(sr * SENTENCE_GAP), dtype=np.float32))
                    parts.append(x)
                    ended = bool(_ENDS.search(sent))
                if alive and not alive():
                    return none
                STATE["last"] = "misaki"
                return (np.concatenate(parts) if parts else none[0]), sr
            except Exception as e:  # noqa: BLE001
                if alive and not alive():
                    return none
                STATE["fallbacks"] += 1
                _log("the phoneme path failed on this text; the lexicon is used for it:", type(e).__name__, str(e)[:160])
        gone = [w for w in _unsaid(text, accent) if w.lower() not in _SAID]
        if gone:
            _SAID.update(w.lower() for w in gone)
            _log("not in the lexicon, so not spoken:", ", ".join(gone[:20]))
        audio = tts.generate(text, sid=sid, speed=float(speed), callback=cb)
        STATE["last"] = "lexicon"
        if alive and not alive():
            return none
    return np.asarray(audio.samples, dtype=np.float32), audio.sample_rate


def wav(text, voice, length_scale=None, alive=None):
    """A WAV file's bytes (b"" if abandoned or silent). `length_scale` follows Piper's meaning (larger = slower), so the
    page's setting works for both. The silence at either end is set by the server (luke_server._trim_wav)."""
    x, sr = samples(text, voice, 1.0 / float(length_scale or 1.0), alive)
    if not len(x):
        return b""
    x = np.concatenate([x, np.zeros(int(sr * 0.12), dtype=np.float32)])       # a breath between sentences, as before
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())
    return buf.getvalue()
