"""Review 2, luke_server.py: /stats says whether the hooks are installed (so the page can say, once, that sessions
opened earlier have not reported yet); an unfinished voice-check run is cleared at the next start."""
import sys
sys.path.insert(0, r"D:\LUKE\eval\events_build\review2")
from patchlib import patch

P = r"D:\LUKE\interface\luke_server.py"
patch(P, [
    ("""            "ui": ui_version(), "wake": wake_state(), "talk": talk_state(), "events": luke_events.seq_state()}
""",
     """            "ui": ui_version(), "wake": wake_state(), "talk": talk_state(), "events": events_state()}
"""),
    ("""# ---------------------------------------------------------------- "Tune to my voice" (luke_tune): everything stays on this PC
""",
     """# ---------------------------------------------------------------- session events: are the hooks installed?
_HOOKS = {"t": 0.0, "on": False}


def events_state():
    \"\"\"luke_events.seq_state() plus `hooks`: Luke's entries are in the user's Claude Code settings. Only the settings
    file is looked at (never the stored login), only for Luke's own marker, at most once a minute. The page uses it
    for one line: installed, but no session has reported yet.\"\"\"
    st = luke_events.seq_state()
    now = time.time()
    if now - _HOOKS["t"] > 60:
        on = False
        try:
            f = Path.home() / ".claude" / "settings.json"
            if f.is_file() and f.stat().st_size < 4_000_000:
                on = "LUKE-session-events" in f.read_text(encoding="utf-8", errors="ignore")
        except Exception:  # noqa: BLE001
            on = False
        _HOOKS.update(t=now, on=on)
    st["hooks"] = bool(_HOOKS["on"])
    return st


# ---------------------------------------------------------------- "Tune to my voice" (luke_tune): everything stays on this PC
"""),
    ("""                if what == "start": return self._json({"ok": True, "run": luke_tune.new_run()})
""",
     """                if what == "start":
                    busy = [k for k, j in _TUNE["jobs"].items() if j["state"] == "working"]
                    return self._json({"ok": True, "run": luke_tune.new_run(keep=busy)})
"""),
])
