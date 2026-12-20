"""Applies the speech changes to interface\\luke_server.py (original in ..\\backups\\luke_server.py.before-speech-apply).
Each replacement must match exactly once.   python patch_server.py
"""
from pathlib import Path

F = Path(r"D:\LUKE\interface\luke_server.py")
s = F.read_text(encoding="utf-8")
n = 0


def rep(old, new):
    global s, n
    assert s.count(old) == 1, (s.count(old), old[:80])
    s = s.replace(old, new)
    n += 1


# ---- the list of routes at the top
rep('  POST /speak {text,voice}-> audio/wav via the piper-tts Python API (voice cached in memory)\n',
    '  POST /speak {text,voice,rate,page,gen} -> audio/wav (Piper or Kokoro); 204 when that window has dropped the request\n'
    '  POST /speak_cancel {page,gen} -> that window no longer wants speech it asked for before generation `gen`\n'
    '  POST /speak_warm {voice}      -> load that voice in the background so its first sentence does not wait\n')

# ---- imports
rep('import luke_projects\nimport luke_stt\n',
    'import luke_projects\n'
    'try:\n'
    '    import luke_say                      # numbers, units, paths and names into words, for the voice only\n'
    'except Exception as _e:  # noqa: BLE001\n'
    '    luke_say = None\n'
    '    print("luke_say could not be loaded; text is spoken as written:", _e, file=sys.stderr)\n'
    'import luke_stt\n')

# ---- shorter pause inside Piper's audio; the pause at the end of a piece is set by _trim_wav
rep('    "speech": {"length_scale": 1.0, "sentence_silence": 0.25},', '    "speech": {"length_scale": 1.0, "sentence_silence": 0.12},')

# ---- synth_wav and what it needs
OLD_SYNTH = s[s.index('def synth_wav(text, voice, rate=None):'):s.index('    return buf.getvalue()\n', s.index('def synth_wav(text, voice, rate=None):')) + len('    return buf.getvalue()\n')]
assert 14 <= OLD_SYNTH.count("\n") <= 17 and "\ndef " not in OLD_SYNTH, OLD_SYNTH.count("\n")
NEW_SYNTH = r'''_SPEAK_LIVE = {}            # window id -> lowest generation of speech that window still wants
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
    if luke_say is None:
        return text
    try:
        return luke_say.spoken(text)
    except Exception as e:  # noqa: BLE001
        speech_log("say:" + type(e).__name__, "the normaliser failed on a text, which is spoken as written:", type(e).__name__, e)
        return text


def _trim_wav(data, clause, lead=0.02):
    """Start at the first sound; end with a pause that fits how the piece ends (a clause: 0.06 s, a sentence: 0.25 s).
    Measured before: Piper Alan gave 0.22 s of silence before and 0.25-0.28 s after every piece, so two pieces were
    0.47-0.50 s apart even at a comma, and every reply started 0.2 s later than it had to. Any trouble: the audio as it was."""
    try:
        with wave.open(io.BytesIO(data)) as w:
            sr, ch, sw = w.getframerate(), w.getnchannels(), w.getsampwidth()
            raw = w.readframes(w.getnframes())
        if sw != 2 or ch != 1 or not raw:
            return data
        x = np.frombuffer(raw, dtype=np.int16)
        mag = np.abs(x.astype(np.int32))
        thr = max(60, int(mag.max() * 10 ** (-45 / 20)))
        loud = np.nonzero(mag > thr)[0]
        if not len(loud):
            return data
        a = max(0, int(loud[0]) - int(sr * lead))
        b = min(len(x), int(loud[-1]) + int(sr * 0.03))
        y = np.concatenate([x[a:b], np.zeros(int(sr * (SPEECH_PAUSE["clause"] if clause else SPEECH_PAUSE["sentence"])), dtype=np.int16)])
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
            w.writeframes(y.tobytes())
        return buf.getvalue()
    except Exception as e:  # noqa: BLE001
        speech_log("trim:" + type(e).__name__, "silence could not be trimmed; the audio is sent as made:", type(e).__name__, e)
        return data


SPEECH_PAUSE = {"clause": 0.06, "sentence": 0.25}      # seconds of quiet after a piece that ends mid-sentence / at a sentence end


def _silent_wav(seconds=0.05, sr=22050):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(b"\0\0" * int(sr * seconds))
    return buf.getvalue()


def piper_names():
    return {p.stem for p in MODELS.glob("*.onnx")}


def synth_wav(text, voice, rate=None, alive=None, said=None):
    """-> WAV bytes, or b"" when the request was abandoned (`alive()` is False) or there is nothing to say.
    `said`: the text already turned into words by say_text(), when the caller has it."""
    clause = text.rstrip()[-1:] in ",;:—–-"                        # the piece stops mid-sentence: only a breath after it
    if said is None:
        said = say_text(text)
    if not said.strip() or (alive and not alive()):
        return b""
    scale = rate or CONFIG["speech"]["length_scale"]
    if luke_voice.known(voice) and luke_voice.available():           # the Kokoro voices and their blends
        try:
            data = luke_voice.wav(said, voice, scale, alive)
            return _trim_wav(data, clause) if data else b""
        except Exception as e:  # noqa: BLE001
            if PiperVoice is None:
                raise
            speech_log("kokoro:" + type(e).__name__, f"{voice} failed, {DEFAULT_VOICE} speaks instead:", type(e).__name__, e)
    if voice not in piper_names():
        voice = DEFAULT_VOICE
    buf = io.BytesIO()
    sc = None
    if SynthesisConfig:
        sc = SynthesisConfig(length_scale=scale, sentence_silence=CONFIG["speech"]["sentence_silence"])
    with _SYNTH_LOCK:
        if alive and not alive():                                    # abandoned while it waited for its turn
            return b""
        with wave.open(buf, "wb") as wf:
            if sc:
                get_voice(voice).synthesize_wav(said, wf, syn_config=sc)
            else:
                get_voice(voice).synthesize_wav(said, wf)
    return _trim_wav(buf.getvalue(), clause)


def warm_voice(voice):
    """Load what this voice needs for its first sentence, in the background. -> what the page is told."""
    kokoro = luke_voice.known(voice) and luke_voice.available()
    if not kokoro and voice not in piper_names():
        voice = DEFAULT_VOICE
    ready = luke_voice.ready(voice) if kokoro else voice in _VOICES
    if not ready and voice not in _WARMING and (kokoro or PiperVoice):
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
    return {"normaliser": luke_say is not None, "cancel": True, "warm": True, "pause": SPEECH_PAUSE,
            "kokoro": dict(luke_voice.STATE, available=luke_voice.available())}
'''
rep(OLD_SYNTH, NEW_SYNTH)

# ---- _send can carry extra headers
rep('    def _send(self, code, body, ctype="application/octet-stream"):\n'
    '        self.send_response(code)\n'
    '        self.send_header("Content-Type", ctype)\n'
    '        self.send_header("Content-Length", str(len(body)))\n',
    '    def _send(self, code, body, ctype="application/octet-stream", extra=None):\n'
    '        self.send_response(code)\n'
    '        self.send_header("Content-Type", ctype)\n'
    '        self.send_header("Content-Length", str(len(body)))\n'
    '        for k, v in (extra or {}).items():\n'
    '            self.send_header(k, v)\n')

# ---- /voices
rep('            return self._json({"voices": sorted(p.stem for p in MODELS.glob("*.onnx")) + luke_voice.names(), "default": DEFAULT_VOICE})',
    '            return self._json({"voices": sorted(p.stem for p in MODELS.glob("*.onnx")) + luke_voice.names(), "default": DEFAULT_VOICE,\n'
    '                               "speech": speech_state()})')

# ---- the POST routes
OLD_POST = '''        if self.path.split("?", 1)[0] != "/speak":
            return self._send(404, b"not found", "text/plain")
        try:
            n = int(self.headers.get("Content-Length", 0))
            data = json.loads(self.rfile.read(n) or b"{}")
            text = (data.get("text") or "").strip()[:2000]
            voice = data.get("voice") or DEFAULT_VOICE
            rate = data.get("rate")
            if not text:
                return self._send(400, b"no text", "text/plain")
            if PiperVoice is None and voice not in luke_voice.VOICES:
                return self._send(500, b"piper-tts not installed", "text/plain")
            self._send(200, synth_wav(text, voice, rate), "audio/wav")
        except Exception as e:  # noqa: BLE001
            self._send(500, f"tts error: {e}".encode(), "text/plain")
'''
NEW_POST = '''        if self.path.split("?", 1)[0] == "/speak_cancel":
            # {page, gen}: this window wants nothing it asked for before generation `gen`. Any content type (sendBeacon works).
            live = 0
            try:
                n = int(self.headers.get("Content-Length", 0))
                data = json.loads(self.rfile.read(n) or b"{}") if 0 < n <= 400 else {}
                if isinstance(data, dict) and data.get("page"):
                    live = speak_cancel(data.get("page"), int(data.get("gen") or 0))
            except (ValueError, TypeError):
                pass
            return self._json({"ok": True, "gen": live})
        if self.path.split("?", 1)[0] == "/speak_warm":
            # {voice}: load it now, in the background; answers at once. Makes no sound and no audio.
            try:
                n = int(self.headers.get("Content-Length", 0))
                data = json.loads(self.rfile.read(n) or b"{}") if 0 < n <= 400 else {}
                voice = str((data.get("voice") if isinstance(data, dict) else "") or DEFAULT_VOICE)[:80]
                return self._json(warm_voice(voice))
            except Exception as e:  # noqa: BLE001
                return self._json({"ok": False, "error": str(e)[:200]})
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
            if PiperVoice is None and not luke_voice.known(voice):
                return self._send(500, b"piper-tts not installed", "text/plain")
            alive = speak_alive(data.get("page"), data.get("gen"))     # None for a caller that gives no window id: never abandoned
            said = say_text(text)
            t = time.time()
            audio = synth_wav(text, voice, rate, alive, said)
            if not audio:
                if alive is not None:
                    return self._send(204, b"", "text/plain")          # abandoned, or nothing in it to say: no audio
                audio = _silent_wav()                                  # an older page expects a WAV whatever happens
            self._send(200, audio, "audio/wav", {"X-Luke-Spoken": urllib.parse.quote(said[:900]),
                                                 "X-Luke-Synth-Ms": str(round((time.time() - t) * 1000))})
        except Exception as e:  # noqa: BLE001
            self._send(500, f"tts error: {e}".encode(), "text/plain")
'''
rep(OLD_POST, NEW_POST)
rep('import urllib.request\n', 'import urllib.parse\nimport urllib.request\n')

# ---- start-up: misaki is loaded in the background so a Kokoro voice's first sentence does not wait for it
rep('        except Exception as e: print(f"voice preload failed: {e}", file=sys.stderr)\n',
    '        except Exception as e: print(f"voice preload failed: {e}", file=sys.stderr)\n'
    '    if luke_voice.available():\n'
    '        threading.Thread(target=luke_voice.prepare, daemon=True).start()     # misaki (Kokoro\'s text-to-sounds step); the lexicon is used if it fails\n'
    '    print("speech text: " + ("numbers, units, paths and names are worded by luke_say" if luke_say else "spoken as written (luke_say missing)"))\n')

F.write_text(s, encoding="utf-8", newline="\n")
print(n, "replacements written")
