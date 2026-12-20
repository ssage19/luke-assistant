"""PROPOSED replacements for the speech parts of interface\\luke_server.py (speech study, 2026-12-13; not applied).

Paste-in plan:
  * top of luke_server.py:      import luke_say            (copy eval\\speech_build\\tts\\luke_say.py to interface\\)
  * replace synth_wav()         with the one below (it needs _trim_wav and speak_alive, also below)
  * in do_POST, before the /speak branch, add the /speak_cancel branch shown in HANDLER_LINES
  * in the /speak branch read "page" and "gen" and answer 204 when the request was abandoned (HANDLER_LINES)
  * CONFIG["speech"]["sentence_silence"]: 0.25 -> 0.12 (the pause after the last sentence is now set by _trim_wav)

This file runs on its own for the test (speak_server_test.py): MODELS, CONFIG, get_voice, luke_voice are passed in or stubbed.
"""
import io
import threading
import wave

import numpy as np

_SYNTH_LOCK = threading.Lock()
_SPEAK_LIVE = {}            # window id -> lowest generation of speech that window still wants
_SPEAK_LIVE_LOCK = threading.Lock()


def speak_cancel(page, gen):
    """The window has dropped everything it asked for before generation `gen`."""
    with _SPEAK_LIVE_LOCK:
        if len(_SPEAK_LIVE) > 200:
            _SPEAK_LIVE.clear()
        _SPEAK_LIVE[str(page)[:40]] = max(int(gen), _SPEAK_LIVE.get(str(page)[:40], 0))


def speak_alive(page, gen):
    """-> a callable that says whether this request is still wanted (None when the caller gave no window id)."""
    if not page or gen is None:
        return None
    page, gen = str(page)[:40], int(gen)
    return lambda: _SPEAK_LIVE.get(page, 0) <= gen


def _trim_wav(data, clause, lead=0.02):
    """Start at the first sound; end with a pause that fits how the piece ends (a clause: 0.06 s, a sentence: 0.25 s).
    Measured before: Piper Alan gives 0.22 s of silence before and 0.25-0.28 s after every piece, so two pieces were
    0.47-0.50 s apart even at a comma, and every reply started 0.2 s later than it had to."""
    with wave.open(io.BytesIO(data)) as w:
        sr, ch, sw = w.getframerate(), w.getnchannels(), w.getsampwidth()
        raw = w.readframes(w.getnframes())
    if sw != 2 or ch != 1 or not raw:
        return data
    x = np.frombuffer(raw, dtype=np.int16)
    thr = max(60, int(np.abs(x).max() * 10 ** (-45 / 20)))
    loud = np.nonzero(np.abs(x) > thr)[0]
    if not len(loud):
        return data
    a = max(0, int(loud[0]) - int(sr * lead))
    b = min(len(x), int(loud[-1]) + int(sr * 0.03))
    tail = 0.06 if clause else 0.25
    y = np.concatenate([x[a:b], np.zeros(int(sr * tail), dtype=np.int16)])
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(y.tobytes())
    return buf.getvalue()


def make_synth_wav(luke_say, luke_voice, get_voice, piper_names, SynthesisConfig, CONFIG, DEFAULT_VOICE):
    """In luke_server.py this is simply the body of synth_wav(); the factory is only here so the test can run it."""

    def synth_wav(text, voice, rate=None, alive=None):
        """-> WAV bytes, or b"" when the request was abandoned (the window was interrupted) or there is nothing to say."""
        clause = text.rstrip()[-1:] in ",;:—–-"                        # the piece stops mid-sentence: only a breath after it
        text = luke_say.spoken(text)                                   # numbers, units, paths, names, symbols -> words
        if not text or (alive and not alive()):
            return b""
        kokoro = set(luke_voice.VOICES) | set(getattr(luke_voice, "BLENDS", {}))
        if voice in kokoro and luke_voice.available():
            data = luke_voice.wav(text, voice, rate or CONFIG["speech"]["length_scale"], alive)
            return _trim_wav(data, clause) if data else b""
        if voice not in piper_names():
            voice = DEFAULT_VOICE
        buf = io.BytesIO()
        sc = SynthesisConfig(length_scale=rate or CONFIG["speech"]["length_scale"], sentence_silence=CONFIG["speech"]["sentence_silence"]) if SynthesisConfig else None
        with _SYNTH_LOCK:
            if alive and not alive():                                  # abandoned while it waited for its turn
                return b""
            with wave.open(buf, "wb") as wf:
                if sc:
                    get_voice(voice).synthesize_wav(text, wf, syn_config=sc)
                else:
                    get_voice(voice).synthesize_wav(text, wf)
        return _trim_wav(buf.getvalue(), clause)
    return synth_wav


HANDLER_LINES = '''
        if self.path.split("?", 1)[0] == "/speak_cancel":
            try:
                n = int(self.headers.get("Content-Length", 0))
                data = json.loads(self.rfile.read(n) or b"{}") if n <= 400 else {}
                speak_cancel(data.get("page") or "", int(data.get("gen") or 0))
            except (ValueError, TypeError):
                pass
            return self._json({"ok": True})
        if self.path.split("?", 1)[0] != "/speak":
            return self._send(404, b"not found", "text/plain")
        try:
            n = int(self.headers.get("Content-Length", 0))
            data = json.loads(self.rfile.read(n) or b"{}")
            text = (data.get("text") or "").strip()[:2000]
            voice = data.get("voice") or DEFAULT_VOICE
            rate = data.get("rate")
            if not text:
                return self._send(400, b"no text", "text/plain")
            if PiperVoice is None and voice not in luke_voice.VOICES and voice not in luke_voice.BLENDS:
                return self._send(500, b"piper-tts not installed", "text/plain")
            audio = synth_wav(text, voice, rate, speak_alive(data.get("page"), data.get("gen")))
            if not audio:
                return self._send(204, b"", "text/plain")          # abandoned: the window no longer wants it
            self._send(200, audio, "audio/wav")
        except Exception as e:  # noqa: BLE001
            self._send(500, f"tts error: {e}".encode(), "text/plain")
'''
