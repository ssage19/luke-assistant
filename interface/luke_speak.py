"""Luke's speech out, for luke_server.py: Piper and Kokoro voices, the words given to them (luke_say), the
silence kept around each piece, and the cancel / warm requests of the page's windows.

Moved out of luke_server.py on 2026-12-17 without change; luke_server re-exports every name here, so `luke_server.synth_wav`
and the rest still work. Values that stay in luke_server (CONFIG, DEFAULT_VOICE, the voice cache and its lock) and its
optional imports (Piper, numpy, luke_say, each None or missing when not installed) are read through SRV, which
luke_server sets when it imports this module."""
import io
import sys
import threading
import time
import wave

import luke_memory
import luke_voice
import luke_watchdog

SRV = None                                   # the luke_server module (set by it when it imports this one)


def get_voice(name):
    if name not in SRV._VOICES:
        SRV._VOICES[name] = SRV.PiperVoice.load(str(SRV.MODELS / f"{name}.onnx"))
    luke_memory.touch("piper", name)                 # unused voices are let go after a while (luke_memory)
    return SRV._VOICES[name]


_SPEAK_LIVE = {}            # window id -> lowest generation of speech that window still wants
_SPEAK_LIVE_LOCK = threading.Lock()
_SPEECH_SAID = set()        # problems already written to the log, so each is logged once
_WARMING = set()


def speech_log(key, *a):
    if key not in _SPEECH_SAID:
        _SPEECH_SAID.add(key)
        print(time.strftime("%H:%M:%S"), "speech:", *a, file=sys.stderr, flush=True)


def speak_cancel(page, gen):
    """The window has dropped everything it asked for before generation `gen` (he was interrupted, or the window closed)."""
    page = str(page)[:40]
    with _SPEAK_LIVE_LOCK:
        if len(_SPEAK_LIVE) > 200:
            _SPEAK_LIVE.clear()
        _SPEAK_LIVE[page] = max(int(gen), _SPEAK_LIVE.get(page, 0))
        return _SPEAK_LIVE[page]


def speak_alive(page, gen):
    """-> a callable that says whether this request is still wanted (None when the caller gave no window id)."""
    if not page or gen is None:
        return None
    try:
        page, gen = str(page)[:40], int(gen)
    except (TypeError, ValueError):
        return None
    return lambda: _SPEAK_LIVE.get(page, 0) <= gen


def say_text(text):
    """What the voice is given for this text: numbers, units, times, paths, file names and names as words (luke_say).
    The text on screen is never changed. If the normaliser is missing or fails, the text is spoken as written."""
    if SRV.luke_say is None:
        return text
    try:
        return SRV.luke_say.spoken(text)
    except Exception as e:  # noqa: BLE001
        speech_log("say:" + type(e).__name__, "the normaliser failed on a text, which is spoken as written:", type(e).__name__, e)
        return text


def _pause_for(text):
    """Which pause follows this piece, from how it ends: a comma is a breath, a colon a beat, a question leaves room."""
    last = text.rstrip().rstrip("\"'”’)]*_ ")[-1:]
    return "clause" if last and last in ",;—–-" else "colon" if last == ":" else "question" if last == "?" else "sentence"


def _trim_wav(data, clause, lead=0.02):
    """Start at the first sound; end with a pause that fits how the piece ends (`clause` is a key of SPEECH_PAUSE, or
    True/False as before: a clause 0.06 s, a colon 0.18 s, a sentence 0.25 s, a question 0.35 s).
    Measured before: Piper Alan gave 0.22 s of silence before and 0.25-0.28 s after every piece, so two pieces were
    0.47-0.50 s apart even at a comma, and every reply started 0.2 s later than it had to. Any trouble: the audio as it was."""
    try:
        with wave.open(io.BytesIO(data)) as w:
            sr, ch, sw = w.getframerate(), w.getnchannels(), w.getsampwidth()
            raw = w.readframes(w.getnframes())
        if sw != 2 or ch != 1 or not raw:
            return data
        x = SRV.np.frombuffer(raw, dtype=SRV.np.int16)
        mag = SRV.np.abs(x.astype(SRV.np.int32))
        thr = max(60, int(mag.max() * 10 ** (-45 / 20)))
        loud = SRV.np.nonzero(mag > thr)[0]
        if not len(loud):
            return data
        a = max(0, int(loud[0]) - int(sr * lead))
        b = min(len(x), int(loud[-1]) + int(sr * 0.03))
        pause = SPEECH_PAUSE.get(clause if isinstance(clause, str) else ("clause" if clause else "sentence"), SPEECH_PAUSE["sentence"])
        y = SRV.np.concatenate([x[a:b], SRV.np.zeros(int(sr * pause), dtype=SRV.np.int16)])
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
            w.writeframes(y.tobytes())
        return buf.getvalue()
    except Exception as e:  # noqa: BLE001
        speech_log("trim:" + type(e).__name__, "silence could not be trimmed; the audio is sent as made:", type(e).__name__, e)
        return data


# seconds of quiet after a piece, by how it ends: mid-sentence, at a colon before a list, at a sentence end, after a question
SPEECH_PAUSE = {"clause": 0.06, "colon": 0.18, "sentence": 0.25, "question": 0.35}
SPEECH_LEAD = {"first": 0.08, "next": 0.02}            # quiet kept before the first sound: a little more for the first piece of a reply


def _silent_wav(seconds=0.05, sr=22050):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(b"\0\0" * int(sr * seconds))
    return buf.getvalue()


def piper_names():
    return {p.stem for p in SRV.MODELS.glob("*.onnx")}


def synth_wav(text, voice, rate=None, alive=None, said=None, first=False):
    """-> WAV bytes, or b"" when the request was abandoned (`alive()` is False) or there is nothing to say.
    `said`: the text already turned into words by say_text(), when the caller has it.
    `first`: the first piece of a reply, which keeps a slightly longer lead-in (an output that has been silent may
    take a moment to open)."""
    clause = _pause_for(text)
    lead = SPEECH_LEAD["first" if first else "next"]
    if said is None:
        said = say_text(text)
    if not said.strip() or (alive and not alive()):
        return b""
    scale = rate or SRV.CONFIG["speech"]["length_scale"]
    # The Kokoro voices and their blends. After a failure the watchdog (1.3.1) sets Kokoro aside until it has loaded it
    # again: meanwhile Piper speaks at once, rather than after another failed try on every sentence.
    if luke_voice.known(voice) and luke_voice.available() and (luke_watchdog.usable("kokoro") or SRV.PiperVoice is None):
        try:
            data = luke_voice.wav(said, voice, scale, alive)
            return _trim_wav(data, clause, lead) if data else b""
        except Exception as e:  # noqa: BLE001
            luke_watchdog.report("kokoro", e)
            if SRV.PiperVoice is None:
                raise
            speech_log("kokoro:" + type(e).__name__, f"{voice} failed, {SRV.DEFAULT_VOICE} speaks instead:", type(e).__name__, e)
    if voice not in piper_names():
        voice = SRV.DEFAULT_VOICE
    buf = io.BytesIO()
    sc = None
    if SRV.SynthesisConfig:
        sc = SRV.SynthesisConfig(length_scale=scale, sentence_silence=SRV.CONFIG["speech"]["sentence_silence"])
    with SRV._SYNTH_LOCK:
        if alive and not alive():                                    # abandoned while it waited for its turn
            return b""
        with wave.open(buf, "wb") as wf:
            if sc:
                get_voice(voice).synthesize_wav(said, wf, syn_config=sc)
            else:
                get_voice(voice).synthesize_wav(said, wf)
    return _trim_wav(buf.getvalue(), clause, lead)


def warm_voice(voice):
    """Load what this voice needs for its first sentence, in the background. -> what the page is told."""
    kokoro = luke_voice.known(voice) and luke_voice.available()
    if not kokoro and voice not in piper_names():
        voice = SRV.DEFAULT_VOICE
    ready = luke_voice.ready(voice) if kokoro else voice in SRV._VOICES
    if not ready and voice not in _WARMING and (kokoro or SRV.PiperVoice):
        _WARMING.add(voice)

        def work():
            t = time.time()
            try:
                if kokoro:
                    luke_voice.warm(voice)
                else:
                    get_voice(voice)
                print(f"voice warmed: {voice} ({time.time() - t:.1f} s)")
            except Exception as e:  # noqa: BLE001
                print(f"voice warm-up failed for {voice}: {e}", file=sys.stderr)
            finally:
                _WARMING.discard(voice)
        threading.Thread(target=work, daemon=True).start()
    return {"ok": True, "voice": voice, "engine": "kokoro" if kokoro else "piper", "ready": bool(ready), "loading": voice in _WARMING}


def speech_state():
    return {"normaliser": SRV.luke_say is not None, "cancel": True, "warm": True, "pause": SPEECH_PAUSE,
            "kokoro": dict(luke_voice.STATE, available=luke_voice.available())}
