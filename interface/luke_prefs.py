"""Server-side settings the user can change from the page or by voice (2026-12-18). The page keeps its own settings in
the browser (`luke.settings`); these live here because the server acts on them.

    channelEnter  Press Enter on Claude Code's "Loading development channels" warning in a window Luke opened (Windows,
                  the older window + channel path). Off for new installs: it presses a key in a Claude Code prompt on
                  the user's behalf. An install from before this file existed keeps it on (the user approved it then).
    ruleOffers    Offer to turn a command allowed three times into an always-allow rule (luke_rules). The rule is still
                  written only after a yes.
    provider      Who answers for Luke (2026-12-18, docs/setup-contract.md): "claude_code" (the Claude account through
                  Claude Code's own sign-in; the default, and what every earlier install had), "anthropic_api",
                  "openai_api", "gemini_api" (a key the user pasted, kept in the OS credential store: luke_secrets),
                  "openai_codex" / "gemini_cli" (refused by luke_setup unless their makers' terms allow it),
                  "openai_compatible" (OpenRouter, Ollama, LM Studio or a custom base URL) or "local" (a GGUF model
                  on this PC through llama-server). luke_setup registers the checks and the switch below.
    local_model   The local model in use: a model id from /setup/state (the GGUF file's name without ".gguf"), or "".
    local_path    A GGUF file used in place from a folder the user scanned (POST /setup/local/scan), or "".
    openai_model, gemini_model   The model for those APIs ("" = luke_providers' default).
    compat_kind, compat_base, compat_model   The OpenAI-compatible server: openrouter | ollama | lmstudio | custom,
                  its base URL (ending before /chat/completions) and the model.
    learn         Learn lasting facts about the user from their own words to Luke (luke_learn.py; 2026-12-19). On by
                  default; off = only what they ask him to remember ("Only when I ask").
    project_roots Folders under which the phone may browse, create a new project folder and start a task there
                  (luke_newproj.py; 1.2.0). Empty by default: nothing is browsable until the user adds a place on the PC.
                  Each entry is checked by luke_newproj.root_problem (never a system folder or the Users folder itself).
    quiet_on, quiet_from, quiet_to   Quiet hours (1.3, luke_quiet): no reminder is spoken between these times ("HH:MM",
                  a window may cross midnight); the card and the phone's push still come.
    speak_reminders   Say reminders aloud (1.3, luke_tasks); off = card and push only.
    brief_morning, brief_evening   When Luke gives the brief by himself (1.3, luke_today): "HH:MM", or "" = off. With a
                  window in use he says it; otherwise it goes to the phone's feed and push.
    workbench_root   Where workbench jobs are made (1.3, luke_workbench): an absolute folder, or "" = ~/LUKE Workbench.
    wake_for_schedule   Wake the PC for scheduled work (1.3, luke_power.schedule_wake; Windows only): a wake timer two
                  minutes before the next timed instruction. Needs wake timers allowed in Windows' power options.
    setup         The first-run wizard: "" not decided yet (decided once at the first start: an existing install with a
                  profile and a working provider counts as done), "done", or "open" (shown until POST /setup/done).

State: `interface\\luke_prefs.json` (git-ignored), memory only until the server's `enable()`.
"""
import json
import os
import sys
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
STORE = HERE / "luke_prefs.json"
DEFAULTS = {"channelEnter": False, "ruleOffers": True, "provider": "claude_code", "local_model": "", "local_path": "",
            "openai_model": "", "gemini_model": "", "compat_kind": "", "compat_base": "", "compat_model": "", "setup": "",
            "learn": True, "project_roots": [],
            "connect_mode": "auto", "connect_local_tools": False,
            "quiet_on": True, "quiet_from": "22:00", "quiet_to": "07:00", "speak_reminders": True,
            "brief_morning": "", "brief_evening": "", "workbench_root": "", "wake_for_schedule": False}
PROVIDERS = ("claude_code", "anthropic_api", "openai_api", "openai_codex", "gemini_api", "gemini_cli", "openai_compatible", "local")
CHOICES = {"provider": PROVIDERS, "setup": ("", "done", "open"),
           "compat_kind": ("", "openrouter", "ollama", "lmstudio", "custom"),
           "connect_mode": ("auto", "fetch", "tools")}     # keys whose value must be one of these
LOOSENS = {"channelEnter": True}          # setting -> the value that loosens safety (asks first when set by voice)
VALIDATORS = {}                           # key -> fn(value) -> (ok, message): a check beyond the type (luke_setup's)
LISTENERS = []                            # fn(key, old, new), called after a value changed (luke_setup switches the provider)
_LOCK = threading.RLock()
_MEM = {"on": False, "d": None}


def enable(path=None, legacy_marker=None):
    """Start keeping prefs in the file. `legacy_marker`: a file whose presence means this install predates the prefs
    file, so behaviour the user already had stays as it was (channelEnter on)."""
    global STORE
    if path:
        STORE = Path(path)
    _MEM["on"] = True
    if not STORE.exists():
        d = dict(DEFAULTS)
        if legacy_marker and Path(legacy_marker).exists():
            d["channelEnter"] = True     # setup stays "": luke_setup decides once whether this install is set up already
        else:
            d["setup"] = "open"          # a new install: the first-run wizard is shown
        _save(d)
    _apply(load())


def load():
    with _LOCK:
        if not _MEM["on"]:
            return dict(DEFAULTS, **(_MEM["d"] or {}))
        try:
            d = json.loads(STORE.read_text(encoding="utf-8"))
            return {k: (d[k] if isinstance(d.get(k), type(v)) and (k not in CHOICES or d[k] in CHOICES[k]) else v)
                    for k, v in DEFAULTS.items()}
        except (OSError, ValueError):
            return dict(DEFAULTS)


def _save(d):
    if not _MEM["on"]:
        _MEM["d"] = dict(d)
        return
    tmp = STORE.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, indent=1), encoding="utf-8")
    os.replace(tmp, STORE)


def get(key):
    return load().get(key, DEFAULTS.get(key))


def set(key, value):
    """-> (ok, message). Only known keys, only values of the default's type."""
    if key not in DEFAULTS:
        return False, f"I don't have a setting called {key}."
    if not isinstance(value, type(DEFAULTS[key])):
        return False, f"{key} takes {type(DEFAULTS[key]).__name__} values."
    if key in CHOICES and value not in CHOICES[key]:
        return False, f"{key} is one of: " + ", ".join(c for c in CHOICES[key] if c) + "."
    if isinstance(value, str) and len(value) > 1000:
        return False, f"{key} is too long."
    if key in VALIDATORS:
        try:
            ok, why = VALIDATORS[key](value)
        except Exception as e:  # noqa: BLE001
            ok, why = False, f"{key} could not be checked ({type(e).__name__})."
        if not ok:
            return False, why
    with _LOCK:
        d = load()
        old = d.get(key)
        d[key] = value
        _save(d)
    _apply(d)
    if old != value:
        for fn in list(LISTENERS):
            try:
                fn(key, old, value)
            except Exception as e:  # noqa: BLE001
                print(f"prefs: {key} changed, but a listener failed ({type(e).__name__}: {e})", file=sys.stderr)
    return True, ""


def put(**kw):
    """Several values at once, no checks and no listeners (luke_setup's own writes, already checked)."""
    with _LOCK:
        d = load()
        d.update({k: v for k, v in kw.items() if k in DEFAULTS and isinstance(v, type(DEFAULTS[k]))})
        _save(d)
    _apply(d)


def raw():
    """What the file itself holds, no defaults filled in ({} when unreadable). Tells "never decided" from a value."""
    if not _MEM["on"]:
        return dict(_MEM["d"] or {})
    try:
        d = json.loads(STORE.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _apply(d):
    """Push the values into the running server where code reads them."""
    srv = sys.modules.get("luke_server") or sys.modules.get("__main__")
    if srv is not None and hasattr(srv, "CONFIG"):
        on = bool(d.get("channelEnter")) and os.name == "nt" and not os.environ.get("LUKE_NO_CHANNEL_ENTER")
        srv.CHANNEL_ENTER = on
        srv.CONFIG["channelEnter"] = 1 if on else 0


def public():
    """What the page shows: every pref with its value, whether it applies on this system, and what loosens safety."""
    d = load()
    return {"prefs": d, "loosens": LOOSENS,
            "applies": {k: (os.name == "nt" if k == "channelEnter" else True) for k in DEFAULTS},
            "choices": {k: list(v) for k, v in CHOICES.items()}}
