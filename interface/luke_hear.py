"""Luke's hearing, for luke_server.py: the speech recognisers (Parakeet, Whisper), the names they favour, the
user's corrections (luke_vocab), and the work behind "Tune to my voice" (/voice_check, analysed by luke_tune).

Moved out of luke_server.py on 2026-12-17 without change; luke_server re-exports every name here. Values that stay in
luke_server (CONFIG, the recogniser list, the loaded models and their lock) and its optional imports (faster-whisper,
numpy, luke_tune, each None or missing when not installed) are read through SRV, which luke_server sets when it imports
this module."""
import io
import re
import sys
import threading
import time
import wave

import luke_brain
import luke_phone
import luke_stt
import luke_vocab

SRV = None                                   # the luke_server module (set by it when it imports this one)


# ---------------------------------------------------------------- speech to text (local)
STT_PROMPT = "Luke, what's the status? Hey Luke, open the report. Luke, stop."
# A bold "**Heading:**" in the profile is a name worth favouring unless it is one of the usual section headings.
PROFILE_HEADING = re.compile(
    r"\b(role|name|location|education|background|about|what|domain|earlier|history|work|job|career|company|co-?founders?|"
    r"products?|funding|business|explored|interests?|hobb(?:y|ies)|\w*writing|local ai|family|wife|husband|partner|spouse|"
    r"child(?:ren)?|kids?|parents?|brothers?|sisters?|pets?|home|house|cars?|vehicles?|machines?|computers?|hardware|"
    r"tools?|setup|contact|goals?|preferences?)\b", re.I)


def stt_prompt():
    """Example phrasing plus the names of your recent projects, so they are spelled as you say them."""
    names = []
    for pr in sorted(SRV.list_projects(), key=lambda x: x["age_s"])[:10]:
        n = re.sub(r"[-_]+", " ", re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", pr["name"])).strip()
        if n and n not in names:
            names.append(n)
    return STT_PROMPT + (" We were working on " + ", ".join(names) + "." if names else "")


_NAMES = {"t": 0.0, "list": []}
VOCAB_NAMES = 30      # of the 48 favoured names, at most this many come from the user's vocabulary (8 are Luke and his commands)


def stt_names():
    """Words Parakeet should prefer when the sound is close: Luke's name and commands, project names, profile terms."""
    if time.time() - _NAMES["t"] > 300:
        # "Luke" once only: listing it three ways ("Luke,", "Hey Luke") made short noisy clips come out as "Luke Luke Luke".
        names = ["Luke", "wake up", "go to sleep", "brief me", "README", "send it", "proceed"]
        try:
            names += luke_vocab.hotwords()[:VOCAB_NAMES]      # the user's own words: before project names, so the cap never drops them
        except Exception as e:  # noqa: BLE001
            print("vocab:", e, file=sys.stderr)
        projects = []
        try:                                                   # the board's projects first, then the user's own names for them
            projects += [r["name"] for r in luke_phone._board_raw()[:12] if re.fullmatch(r"[A-Za-z][A-Za-z ]{2,30}", r.get("name") or "")
                         and r["name"].lower() != "luke"]     # Luke's own folder: his name is favoured as tuned, once
            projects += [k for k in luke_brain.aliases() if re.fullmatch(r"[a-z][a-z ']{2,30}", k)][:10]
        except Exception as e:  # noqa: BLE001
            print("names:", e, file=sys.stderr)
        projects += [n for n in (pr["name"].replace("-", " ") for pr in SRV.list_projects()[:20])
                     if re.fullmatch(r"[A-Za-z][A-Za-z ]{2,30}", n) and len(n.split()) <= 4 and n.lower() != "luke"]   # real names, not "REC_20261207_183257"
        names += projects
        prof = SRV.CONFIG.get("profile") or {}
        names += [m.strip(" :") for m in re.findall(r"\*\*([A-Z][\w\- ]{2,28}?):?\*\*", prof.get("text", ""))
                  if len(m.split()) <= 3 and not PROFILE_HEADING.search(m)]
        seen, out = set(), []
        for n in names:
            if n and n.lower() not in seen:
                seen.add(n.lower()); out.append(n)
        keep = {n.lower() for n in out[:48]}
        _NAMES.update(t=time.time(), list=out[:48], projects=list(dict.fromkeys(p for p in projects if p.lower() in keep)))
    return _NAMES["list"]


def stt_projects():
    """The project names (and the user's names for them) among stt_names(): luke_stt spells these the model's way."""
    stt_names()
    return _NAMES.get("projects", [])


def get_stt(name=None):
    name = name if name in SRV.STT_MODELS and name != "parakeet" else next((m for m in SRV.STT_MODELS if m != "parakeet"), None)
    if name not in SRV._STT:
        SRV._STT[name] = SRV.WhisperModel(str(SRV.STT_DIR / name), device="cpu", compute_type="int8", cpu_threads=8)
    import luke_memory
    luke_memory.touch("whisper", name)
    return SRV._STT[name]


def vocab_fixed(res):
    """Apply the corrections the user has taught Luke to a transcription result. When something changed, "fixed" lists
    the corrections used and "raw" is the text as the engine wrote it. The wake listener does not come through here."""
    try:
        new, used = luke_vocab.apply(res.get("text") or "")
    except Exception as e:  # noqa: BLE001
        print("vocab:", e, file=sys.stderr)
        return res
    if used and new != res["text"]:
        res["raw"] = res["text"]
        res["text"] = new
        res["fixed"] = [{"heard": f["heard"], "meant": f["meant"]} for f in used]
    return res


def vocab_state():
    return {"words": luke_vocab.words(), "fixes": luke_vocab.fixes(), "projects": project_names()}


def project_names():
    """The board's project names the recogniser already favours (stt_projects), without the user's own names for them:
    shown read-only in Settings > "Names he should always get right" (2026-12-19)."""
    try:
        own = {k.lower() for k in luke_brain.aliases()}
        return [n for n in stt_projects() if n.lower() not in own][:24]
    except Exception as e:  # noqa: BLE001
        print("names:", e, file=sys.stderr)
        return []


VOCAB_SENTENCE = 400      # longest sentence accepted for a correction


def vocab_change(data):
    """One change to the vocabulary: {"add": w} | {"remove": w} | {"learn": {"heard", "meant"}} | {"forget_fix": heard}."""
    res = {"ok": False}
    if not isinstance(data, dict):
        res["error"] = "expected a JSON object"
    elif "add" in data:
        res.update(luke_vocab.add_word(data["add"]))
    elif "remove" in data:
        if isinstance(data["remove"], str) and len(data["remove"]) <= 200:
            res.update(ok=True, removed=luke_vocab.remove_word(data["remove"]))
        else:
            res["error"] = "not a word"
    elif "learn" in data:
        pair = data["learn"] if isinstance(data["learn"], dict) else {}
        heard, meant = pair.get("heard"), pair.get("meant")
        if not (isinstance(heard, str) and isinstance(meant, str) and heard.strip() and meant.strip()):
            res["error"] = "learn needs heard and meant, both text"
        elif len(heard) > VOCAB_SENTENCE or len(meant) > VOCAB_SENTENCE:
            res["error"] = "too long"
        else:
            res.update(ok=True, learned=luke_vocab.learn(heard, meant))
    elif "forget_fix" in data or "forget" in data:
        heard = data.get("forget_fix", data.get("forget"))
        if isinstance(heard, str) and len(heard) <= 200:
            res.update(ok=True, removed=luke_vocab.forget_fix(heard))
        else:
            res["error"] = "not a correction"
    else:
        res["error"] = "nothing to do"
    if res["ok"]:
        _NAMES["t"] = 0.0                 # the favoured names are rebuilt on the next thing heard
    res.update(vocab_state())
    return res


def transcribe(wav_bytes, name=None):
    """16 kHz mono 16-bit WAV in, text out. Runs entirely on this machine."""
    with wave.open(io.BytesIO(wav_bytes)) as w:
        if (w.getframerate(), w.getnchannels(), w.getsampwidth()) != (16000, 1, 2):
            raise ValueError("expected 16 kHz mono 16-bit audio")
        pcm = SRV.np.frombuffer(w.readframes(w.getnframes()), dtype=SRV.np.int16).astype(SRV.np.float32) / 32768.0
    t = time.time()
    if (name or SRV.STT_MODEL) == "parakeet" and "parakeet" in SRV.STT_MODELS:
        loud = float(SRV.np.sqrt(SRV.np.mean(pcm * pcm))) if len(pcm) else 0.0
        heard_info = {}
        text = luke_stt.text(pcm, stt_names(), heard_info, stt_projects()) if loud > 0.0015 and len(pcm) >= 3200 else ""     # nothing there: do not ask
        res = {"text": text, "audio_s": round(len(pcm) / 16000, 2), "ms": round((time.time() - t) * 1000), "engine": "parakeet"}
        if heard_info.get("repaired"):
            res["repaired"] = True                  # the recogniser's text was mended (a phrase written twice over, a run of names)
        return vocab_fixed(res)
    with SRV._STT_LOCK:
        # vad_filter drops the non-speech parts, which is what stops Whisper inventing words from noise.
        # The example prompt shows Whisper how he is addressed, so it writes "Luke, stop." rather than
        # "Look, it's stopped." (Measured: the `hotwords` option made base.en drop the name entirely.)
        segments, info = get_stt(name).transcribe(pcm, language="en", beam_size=1, vad_filter=True,
                                              vad_parameters={"min_silence_duration_ms": 300},
                                              condition_on_previous_text=False, without_timestamps=True,
                                              initial_prompt=stt_prompt())
        text = " ".join(seg.text.strip() for seg in segments if seg.no_speech_prob < 0.6).strip()
    spoken = getattr(info, "duration_after_vad", None)
    if spoken is not None and spoken < 0.25:
        text = ""
    return vocab_fixed({"text": text, "audio_s": round(len(pcm) / 16000, 2), "ms": round((time.time() - t) * 1000), "engine": name or "whisper"})


# ---------------------------------------------------------------- "Tune to my voice" (luke_tune): everything stays on this PC
# The clips go to interface\voice_check\<run>\ and are read back only by luke_tune.analyse(), which uses the
# recognisers in this process. Nothing here is handed to Claude, the model server or any other address.
_TUNE = {"lock": threading.Lock(), "jobs": {}}      # run -> {"state": working|done|error, "done", "of", "result", "error"}


def tune_lines():
    names = []
    try:
        names += [w for w in luke_vocab.words() if isinstance(w, str)]
    except Exception as e:  # noqa: BLE001
        print("vocab:", e, file=sys.stderr)
    try:
        names += [re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", pr["name"]) for pr in sorted(SRV.list_projects(), key=lambda x: x["age_s"])[:12]]   # as it is said
    except Exception as e:  # noqa: BLE001
        print("voice check: project names:", e, file=sys.stderr)
    return SRV.luke_tune.lines(names)


def tune_state():
    return {"ok": True, "lines": tune_lines(), "stored": SRV.luke_tune.stored(), "defaults": SRV.luke_tune.DEFAULTS,
            "busy": any(j["state"] == "working" for j in _TUNE["jobs"].values())}


def _tune_work(run, meta):
    job = _TUNE["jobs"][run]
    engines = [m for m in ("parakeet", "base.en", "small.en") if m in SRV.STT_MODELS]
    had = set(SRV._STT)

    def progress(done, of):
        job.update(done=done, of=of)
    try:
        with _TUNE["lock"]:                                   # one analysis at a time
            job.update(state="done", result=SRV.luke_tune.analyse(run, meta, transcribe, engines, progress))
    except Exception as e:  # noqa: BLE001
        job.update(state="error", error=str(e)[:200])
        print(f"voice check: {type(e).__name__}: {e}")
    finally:
        with SRV._STT_LOCK:                                       # a recogniser loaded only for the comparison is let go again
            for name in set(SRV._STT) - had:
                SRV._STT.pop(name, None)


def tune_finish(data):
    run = data.get("run") if isinstance(data, dict) else None
    if SRV.luke_tune._run_dir(run) is None:
        return {"ok": False, "error": "unknown run"}
    if run not in _TUNE["jobs"] or _TUNE["jobs"][run]["state"] == "error":
        if any(j["state"] == "working" for j in _TUNE["jobs"].values()):
            return {"ok": False, "error": "busy"}
        for old in [k for k in _TUNE["jobs"] if k != run][:-3]:
            _TUNE["jobs"].pop(old, None)
        _TUNE["jobs"][run] = {"state": "working", "done": 0, "of": 0}
        threading.Thread(target=_tune_work, args=(run, data), daemon=True).start()
    return {"ok": True}


def tune_result(run):
    job = _TUNE["jobs"].get(run)
    if job is None:
        return {"state": "unknown"}
    out = {"state": job["state"], "done": job.get("done", 0), "of": job.get("of", 0)}
    if job["state"] == "done":
        r = job["result"]            # what the panel shows: the sentences and the settings. The transcripts stay in the run folder.
        out["result"] = {k: r[k] for k in ("run", "lines_read", "voice", "current", "recommend", "changed", "items", "now", "best", "echo")}
        out["result"]["engines"] = {k: {x: v[x] for x in ("errors", "words", "wer", "name_kept", "named", "ms") if x in v} for k, v in r["engines"].items()}
    elif job["state"] == "error":
        out["error"] = job.get("error", "")
    return out


def tune_delete(data):
    run = data.get("run") if isinstance(data, dict) else None
    if any(j["state"] == "working" for j in _TUNE["jobs"].values()):
        return {"ok": False, "error": "busy", "stored": SRV.luke_tune.stored()}
    n = SRV.luke_tune.delete(run) if run else SRV.luke_tune.delete()
    for k in ([run] if run else list(_TUNE["jobs"])):
        _TUNE["jobs"].pop(k, None)
    return {"ok": True, "removed": n, "stored": SRV.luke_tune.stored()}
