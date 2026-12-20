"""One-off patch: wires luke_projects, luke_vocab, the talk key and the autolink flag into luke_server.py.
Run once with the server venv's python. Each replacement must match exactly once, or nothing is written."""
from pathlib import Path

F = Path(r"D:\LUKE\interface\luke_server.py")
src = F.read_text(encoding="utf-8")
assert "luke_projects" not in src, "already patched"
EDITS = []


def rep(old, new):
    EDITS.append((old, new))


# ---- imports
rep("import luke_files\nimport luke_stt\nimport luke_voice\nimport luke_wake\n",
    "import luke_files\nimport luke_projects\nimport luke_stt\nimport luke_vocab\nimport luke_voice\nimport luke_wake\n")

# ---- autolink flag in CONFIG
rep('''CONFIG["channelLauncher"] = str(HERE / "channel" / "claude_luke.ps1")
''', '''CONFIG["channelLauncher"] = str(HERE / "channel" / "claude_luke.ps1")

# ---------------------------------------------------------------- is typing "claude" in PowerShell linked to Luke?
AUTOLINK_MARK = "# >>> BEGIN LUKE AUTOLINK"        # first line of the block install_autolink.ps1 adds to a PowerShell profile
_AUTOLINK = {"t": 0.0, "on": False, "profiles": []}


def _documents_dirs():
    """The user's Documents folder as Windows has it (it may have been moved into OneDrive), then the usual place."""
    out = []
    if os.name == "nt":
        try:
            import ctypes
            buf = ctypes.create_unicode_buffer(520)
            if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf) == 0 and buf.value:      # 5: My Documents
                out.append(Path(buf.value))
        except Exception:  # noqa: BLE001
            pass
    home = Path.home() / "Documents"
    if not any(str(p).lower() == str(home).lower() for p in out):
        out.append(home)
    return out


def autolink_state():
    """Which PowerShell profiles carry Luke's block (only looked for, never changed). Checked at most once a minute."""
    if time.time() - _AUTOLINK["t"] > 60:
        found = []
        for docs in _documents_dirs():
            for sub in ("WindowsPowerShell", "PowerShell"):
                for fname in ("Microsoft.PowerShell_profile.ps1", "profile.ps1"):
                    f = docs / sub / fname
                    try:
                        with open(f, "rb") as fh:
                            raw = fh.read(400_000)
                    except OSError:
                        continue
                    if AUTOLINK_MARK.encode("utf-8") in raw or AUTOLINK_MARK.encode("utf-16-le") in raw:
                        found.append(str(f))
        _AUTOLINK.update(t=time.time(), on=bool(found), profiles=found)
    return _AUTOLINK


def refresh_config():
    """The parts of CONFIG that can change while the server runs."""
    CONFIG["profile"] = load_profile()
    a = autolink_state()
    CONFIG["autolink"] = a["on"]
    CONFIG["autolinkProfiles"] = list(a["profiles"])
    return CONFIG
''')

# ---- stt_names: the user's own words come straight after his name and the commands
rep('''        names = ["Luke", "wake up", "go to sleep", "brief me", "deep mode", "fast mode", "README", "send it"]
''', '''        names = ["Luke", "wake up", "go to sleep", "brief me", "deep mode", "fast mode", "README", "send it"]
        try:
            names += luke_vocab.hotwords()[:VOCAB_NAMES]      # the user's own words: before project names, so the cap never drops them
        except Exception as e:  # noqa: BLE001
            print("vocab:", e, file=sys.stderr)
''')
rep('''_NAMES = {"t": 0.0, "list": []}
''', '''_NAMES = {"t": 0.0, "list": []}
VOCAB_NAMES = 30      # of the 48 favoured names, at most this many come from the user's vocabulary (8 are Luke and his commands)
''')

# ---- transcribe: learned corrections
rep('''        text = luke_stt.text(pcm, stt_names()) if loud > 0.0015 and len(pcm) >= 3200 else ""     # nothing there: do not ask
        return {"text": text, "audio_s": round(len(pcm) / 16000, 2), "ms": round((time.time() - t) * 1000), "engine": "parakeet"}
''', '''        text = luke_stt.text(pcm, stt_names()) if loud > 0.0015 and len(pcm) >= 3200 else ""     # nothing there: do not ask
        return vocab_fixed({"text": text, "audio_s": round(len(pcm) / 16000, 2), "ms": round((time.time() - t) * 1000), "engine": "parakeet"})
''')
rep('''    return {"text": text, "audio_s": round(len(pcm) / 16000, 2), "ms": round((time.time() - t) * 1000), "engine": name or "whisper"}
''', '''    return vocab_fixed({"text": text, "audio_s": round(len(pcm) / 16000, 2), "ms": round((time.time() - t) * 1000), "engine": name or "whisper"})
''')
rep('''def transcribe(wav_bytes, name=None):
    """16 kHz mono 16-bit WAV in, text out. Runs entirely on this machine."""
''', '''def vocab_fixed(res):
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
    return {"words": luke_vocab.words(), "fixes": luke_vocab.fixes()}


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
''')

# ---- /stats carries the talk key's counter
rep('''            "ui": ui_version(), "wake": wake_state()}
''', '''            "ui": ui_version(), "wake": wake_state(), "talk": talk_state()}
''')

# ---- talk key, board helpers, project look: placed before the briefing section
rep('''# ---------------------------------------------------------------- briefing: what happened while you were away
''', '''# ---------------------------------------------------------------- the "talk now" key
_TALK = {"seq": 0, "t": 0.0}                                  # seq goes up by one each time the key is pressed
TALK_KEY = {"hotkey": "", "ok": False, "error": ""}           # as luke_desktop.STATUS, for the second key
DEFAULT_TALK_HOTKEY = "ctrl+alt+space"


def talk_now():
    """The talk key was pressed: bring Luke's window forward (never tuck it away) and tell the page to listen."""
    _TALK["seq"] += 1
    _TALK["t"] = time.time()
    luke_desktop.show()


def talk_state():
    return {"seq": _TALK["seq"], "age_s": round(time.time() - _TALK["t"], 1) if _TALK["t"] else None}


# ---------------------------------------------------------------- the project board, and a look inside a project
def board_may_use_claude():
    """Summaries are written by Claude only while Luke's mind is Claude (ready, or asleep with Claude Code usable)."""
    if _MODEL["mode"] != "claude":
        return False
    return _MODEL["status"] == "ready" or (_MODEL["status"] == "asleep" and luke_claude.available())


def _hours(q, default):
    try:
        return float((q.get("hours") or [default])[0])
    except (TypeError, ValueError):
        return float(default)


def project_look(name):
    """Git state and recent files of the project or folder named, if the user has allowed reading there.

    The folder is never guessed: an existing folder path, a project with exactly that name, or what session_target()
    is sure of. An existing folder that is not allowed comes back as {"need_access": folder}, and nothing in it is read.
    """
    name = " ".join(str(name or "").split()).strip('"')[:400]
    folder, suggest = None, []
    if name:
        try:
            p = Path(name)
            if p.is_absolute() and p.is_dir():
                folder = str(p)
        except (OSError, ValueError):
            pass
        if not folder:
            want = _norm(name)
            same = {}
            for pr in list_projects():
                if want and _norm(pr["name"]) == want and pr.get("cwd") and Path(pr["cwd"]).is_dir():
                    same.setdefault(os.path.normcase(pr["cwd"]), pr["cwd"])
            if len(same) == 1:
                folder = next(iter(same.values()))
            elif len(same) > 1:
                suggest = sorted(same.values())[:3]          # two projects share the name: say which, do not choose
            else:
                t = session_target(name)
                folder, suggest = t["folder"], t["suggest"]
    if not folder:
        shown = luke_projects._one_line(name)[:120]
        return {"ok": False, "reason": "not_found", "name": shown, "suggest": suggest,
                "message": "I could not find a project or folder by that name" if name else "no project or folder was named",
                "text": luke_projects.look_text({"ok": False, "folder": shown, "reason": "not_found"})}
    snap = luke_projects.look(folder)
    res = dict(snap, name=Path(snap.get("folder") or folder).name or folder, text=luke_projects.look_text(snap))
    if not snap.get("ok") and snap.get("reason") == "not_allowed":
        res["need_access"] = snap.get("folder") or folder
    return res


# ---------------------------------------------------------------- briefing: what happened while you were away
''')

# ---- GET routes
rep('''        if path == "/briefing": return self._json(briefing((q.get("hours") or ["16"])[0]))
''', '''        if path == "/briefing": return self._json(briefing((q.get("hours") or ["16"])[0]))
        if path == "/board": return self._json(luke_projects.board(_hours(q, 24), board_may_use_claude()))      # never waits for Claude
        if path == "/needs_you": return self._json({"needs_you": luke_projects.needs_you(_hours(q, 24), board_may_use_claude())})
        if path == "/project_look": return self._json(project_look((q.get("name") or [""])[0][:400]))
        if path == "/vocab": return self._json(vocab_state())
''')
rep('''        if path == "/config":
            CONFIG["profile"] = load_profile()
            return self._json(CONFIG)
''', '''        if path == "/config":
            return self._json(refresh_config())
''')

# ---- POST route
rep('''        if self.path.split("?", 1)[0] in ("/memory", "/access"):
''', '''        if self.path.split("?", 1)[0] == "/vocab":
            try:
                n = int(self.headers.get("Content-Length", 0))
            except ValueError:
                n = -1
            if n > 4096: return self._send(413, b"too large", "text/plain")
            if n <= 0: return self._send(400, b"a JSON body is required", "text/plain")
            try:
                data = json.loads(self.rfile.read(n).decode("utf-8"))
            except ValueError:
                return self._send(400, b"not JSON", "text/plain")
            if not isinstance(data, dict): return self._send(400, b"expected a JSON object", "text/plain")
            try:
                return self._json(vocab_change(data))
            except Exception as e:  # noqa: BLE001
                print("vocab:", e, file=sys.stderr)
                return self._send(500, b"the vocabulary could not be changed", "text/plain")
        if self.path.split("?", 1)[0] in ("/memory", "/access"):
''')

# ---- main(): second hotkey
rep('''    print(f"hotkey: {luke_desktop.STATUS['hotkey']} " + ("ready" if luke_desktop.STATUS["ok"] else "unavailable: " + luke_desktop.STATUS["error"]))
''', '''    print(f"hotkey: {luke_desktop.STATUS['hotkey']} " + ("ready" if luke_desktop.STATUS["ok"] else "unavailable: " + luke_desktop.STATUS["error"]))
    talk_spec = load_state().get("talk_hotkey", DEFAULT_TALK_HOTKEY)          # "" in luke_state.json switches it off
    talk_spec = talk_spec.strip() if isinstance(talk_spec, str) else DEFAULT_TALK_HOTKEY
    CONFIG["talkKey"] = TALK_KEY
    if talk_spec:
        luke_desktop.start_hotkey(talk_spec, on_press=talk_now, hk_id=2, status=TALK_KEY)
        print(f"talk hotkey: {TALK_KEY['hotkey']} " + ("ready" if TALK_KEY["ok"] else "unavailable: " + TALK_KEY["error"]))
    else:
        TALK_KEY["error"] = "switched off"
        print("talk hotkey: off")
    refresh_config()
''')

for old, new in EDITS:
    assert src.count(old) == 1, "expected exactly one match for: " + old[:70]
    src = src.replace(old, new)
F.write_text(src, encoding="utf-8", newline="\n")
print("patched", len(EDITS), "places")
