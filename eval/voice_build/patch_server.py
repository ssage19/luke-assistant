"""Adds "Tune to my voice" to luke_server.py: the import, CONFIG["tune"], the helpers and the /voice_check routes."""
from pathlib import Path

P = Path(r"D:\LUKE\interface\luke_server.py")
s = P.read_bytes().decode("utf-8")
CRLF = "\r\n" in s
s = s.replace("\r\n", "\n")
assert "luke_tune" not in s, "already patched"


def rep(old, new, count=1):
    global s
    assert s.count(old) == count, (old[:60], s.count(old))
    s = s.replace(old, new)


rep("""import luke_stt
import luke_vocab
""", """import luke_stt
try:
    import luke_tune                     # "Tune to my voice": recordings and their analysis, on this PC only
except Exception as _e:  # noqa: BLE001
    luke_tune = None
    print("luke_tune could not be loaded; the voice check is not offered:", _e, file=sys.stderr)
import luke_vocab
""")

rep("""    "stt": {"local": bool(STT_MODEL), "model": STT_MODEL, "models": STT_MODELS, "label": STT_LABEL.get(STT_MODEL, STT_MODEL)},
""", """    "stt": {"local": bool(STT_MODEL), "model": STT_MODEL, "models": STT_MODELS, "label": STT_LABEL.get(STT_MODEL, STT_MODEL)},
    "tune": bool(luke_tune and STT_MODEL),      # the page offers "Tune to my voice" only when this is true
""")

rep("""# ---------------------------------------------------------------- briefing: what happened while you were away
""", '''# ---------------------------------------------------------------- "Tune to my voice" (luke_tune): everything stays on this PC
# The clips go to interface\\voice_check\\<run>\\ and are read back only by luke_tune.analyse(), which uses the
# recognisers in this process. Nothing here is handed to Claude, the model server or any other address.
_TUNE = {"lock": threading.Lock(), "jobs": {}}      # run -> {"state": working|done|error, "done", "of", "result", "error"}


def tune_lines():
    names = []
    try:
        names += [w for w in luke_vocab.words() if isinstance(w, str)]
    except Exception as e:  # noqa: BLE001
        print("vocab:", e, file=sys.stderr)
    try:
        names += [pr["name"] for pr in sorted(list_projects(), key=lambda x: x["age_s"])[:12]]
    except Exception as e:  # noqa: BLE001
        print("voice check: project names:", e, file=sys.stderr)
    return luke_tune.lines(names)


def tune_state():
    return {"ok": True, "lines": tune_lines(), "stored": luke_tune.stored(), "defaults": luke_tune.DEFAULTS,
            "busy": any(j["state"] == "working" for j in _TUNE["jobs"].values())}


def _tune_work(run, meta):
    job = _TUNE["jobs"][run]
    engines = [m for m in ("parakeet", "base.en", "small.en") if m in STT_MODELS]
    had = set(_STT)

    def progress(done, of):
        job.update(done=done, of=of)
    try:
        with _TUNE["lock"]:                                   # one analysis at a time
            job.update(state="done", result=luke_tune.analyse(run, meta, transcribe, engines, progress))
    except Exception as e:  # noqa: BLE001
        job.update(state="error", error=str(e)[:200])
        print(f"voice check: {type(e).__name__}: {e}")
    finally:
        with _STT_LOCK:                                       # a recogniser loaded only for the comparison is let go again
            for name in set(_STT) - had:
                _STT.pop(name, None)


def tune_finish(data):
    run = data.get("run") if isinstance(data, dict) else None
    if luke_tune._run_dir(run) is None:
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
        return {"ok": False, "error": "busy", "stored": luke_tune.stored()}
    n = luke_tune.delete(run) if run else luke_tune.delete()
    for k in ([run] if run else list(_TUNE["jobs"])):
        _TUNE["jobs"].pop(k, None)
    return {"ok": True, "removed": n, "stored": luke_tune.stored()}


# ---------------------------------------------------------------- briefing: what happened while you were away
''')

rep("""        if path == "/session_events": return self._json(luke_events.table_state())      # what the sessions themselves have reported
""", """        if path == "/session_events": return self._json(luke_events.table_state())      # what the sessions themselves have reported
        if path == "/voice_check":
            if not luke_tune: return self._send(404, b"not found", "text/plain")
            try:
                run = (q.get("run") or [""])[0][:40]
                return self._json(tune_result(run) if run else tune_state())
            except Exception as e:  # noqa: BLE001
                print("voice check:", e, file=sys.stderr)
                return self._json({"ok": False, "state": "error", "error": "the voice check could not be read"})
""")

rep("""        if self.path.split("?", 1)[0] == "/model":
            try:
                n = int(self.headers.get("Content-Length", 0))
                mode = (json.loads""", """        if self.path.split("?", 1)[0].startswith("/voice_check"):
            # "Tune to my voice". /voice_check/start -> {run}; /voice_check/clip?run=&i= (a WAV) ; /voice_check/finish {run, lines,
            # settings} starts the analysis; /voice_check/delete {run?} removes one run or every recording. All of it local.
            if not luke_tune: return self._send(404, b"not found", "text/plain")
            what = self.path.split("?", 1)[0][len("/voice_check"):].strip("/")
            try:
                n = int(self.headers.get("Content-Length", 0))
                if what == "clip":
                    if n <= 44 or n > luke_tune.MAX_CLIP_BYTES: return self._send(400, b"bad audio length", "text/plain")
                    qs = parse_qs(urlparse(self.path).query)
                    ok, why = luke_tune.save_clip((qs.get("run") or [""])[0][:40], int((qs.get("i") or ["-1"])[0][:3]), self.rfile.read(n))
                    return self._json({"ok": ok, "error": why})
                if n > 60000: return self._send(413, b"too large", "text/plain")
                data = json.loads(self.rfile.read(n) or b"{}") if n > 0 else {}
                if what == "start": return self._json({"ok": True, "run": luke_tune.new_run()})
                if what == "finish": return self._json(tune_finish(data))
                if what == "delete": return self._json(tune_delete(data))
                return self._send(404, b"not found", "text/plain")
            except Exception as e:  # noqa: BLE001
                print(f"voice check: {type(e).__name__}: {e}")
                return self._json({"ok": False, "error": "the voice check could not do that"})
        if self.path.split("?", 1)[0] == "/model":
            try:
                n = int(self.headers.get("Content-Length", 0))
                mode = (json.loads""")

P.write_bytes((s.replace("\n", "\r\n") if CRLF else s).encode("utf-8"))
print("patched", len(s))
