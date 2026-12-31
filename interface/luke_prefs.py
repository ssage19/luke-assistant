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
    oauth_google_client, oauth_microsoft_client, oauth_microsoft_tenant   The sign-in apps Luke uses for Sign In With
                  Google / Microsoft (luke_oauth, 1.3.1; docs/oauth-setup.md). Empty by default: no buttons, the app
                  password and calendar-link ways only. The tenant is common, consumers or organizations.
    setup         The first-run wizard: "" not decided yet (decided once at the first start: an existing install with a
                  profile and a working provider counts as done), "done", or "open" (shown until POST /setup/done).

State: `interface\\luke_prefs.json` (git-ignored), memory only until the server's `enable()`.

A file that cannot be read (1.3.1) never turns into the defaults: they would send the words of someone who chose a
model on this PC to Claude, and switch learning on. It is copied to luke_prefs.bad-<time>.json, and until the user
chooses again `provider` is "" (nobody: no reply, no check, no summary is asked of anyone), `setup` is "open" and
`learn` is off. A provider this version does not know (after going back to an older one) also reads as "", with its
name kept in the file. A missing file is still a new install, or one from before this file existed (`enable`).
"""
import json
import os
import shutil
import sys
import threading
import time
from pathlib import Path

import luke_persist

HERE = Path(__file__).resolve().parent
STORE = HERE / "luke_prefs.json"
DEFAULTS = {"channelEnter": False, "ruleOffers": True, "provider": "claude_code", "local_model": "", "local_path": "",
            "openai_model": "", "gemini_model": "", "compat_kind": "", "compat_base": "", "compat_model": "", "setup": "",
            "learn": True, "project_roots": [],
            "connect_mode": "auto", "connect_local_tools": False,
            "quiet_on": True, "quiet_from": "22:00", "quiet_to": "07:00", "speak_reminders": True,
            "brief_morning": "", "brief_evening": "", "workbench_root": "", "wake_for_schedule": False,
            "oauth_google_client": "", "oauth_microsoft_client": "", "oauth_microsoft_tenant": "common"}
PROVIDERS = ("claude_code", "anthropic_api", "openai_api", "openai_codex", "gemini_api", "gemini_cli", "openai_compatible", "local")
CHOICES = {"provider": PROVIDERS, "setup": ("", "done", "open"),
           "compat_kind": ("", "openrouter", "ollama", "lmstudio", "custom"),
           "connect_mode": ("auto", "fetch", "tools"),
           "oauth_microsoft_tenant": ("common", "consumers", "organizations")}     # keys whose value must be one of these
# setting -> the value that loosens safety (read back first when set by voice; the page's SET_REG says the same, and
# also reads back narrower quiet hours and any new workbench folder)
LOOSENS = {"channelEnter": True, "quiet_on": False, "wake_for_schedule": True, "connect_local_tools": True}
VALIDATORS = {}                           # key -> fn(value) -> (ok, message): a check beyond the type (luke_setup's)


def _client_check(provider):
    def chk(v):
        import luke_oauth
        why = luke_oauth.valid_client(provider, v)
        return (not why), why
    return chk


VALIDATORS["oauth_google_client"] = _client_check("google")         # the sign-in apps' IDs (luke_oauth, 1.3.1)
VALIDATORS["oauth_microsoft_client"] = _client_check("microsoft")
LISTENERS = []                            # fn(key, old, new), called after a value changed (luke_setup switches the provider)
_LOCK = threading.RLock()
_MEM = {"on": False, "d": None, "last": None}       # last: (path, settings) as last read or written, for a file damaged or held since
# what stands in for a file that could not be read: nobody answers, the wizard opens, nothing is learned
UNREAD = dict(DEFAULTS, provider="", setup="open", learn=False)


def enable(path=None, legacy_marker=None):
    """Start keeping prefs in the file. `legacy_marker`: a file whose presence means this install predates the prefs
    file, so behaviour the user already had stays as it was (channelEnter on)."""
    global STORE
    if path:
        STORE = Path(path)
    _MEM.update(on=True, last=None)
    _, why = _read()
    if why == "bad":
        try:
            kept = _set_aside()
            _save(dict(UNREAD))
            print(f"settings: {STORE.name} could not be read; it is kept as {kept}. Nobody answers until a model is chosen")
        except OSError as e:                 # it stays as it is, and is not saved over
            print(f"settings: {STORE.name} could not be read, nor set aside ({type(e).__name__})", file=sys.stderr)
    elif why == "missing":
        d = dict(DEFAULTS)
        if legacy_marker and Path(legacy_marker).exists():
            d["channelEnter"] = True     # setup stays "": luke_setup decides once whether this install is set up already
        else:
            d["setup"] = "open"          # a new install: the first-run wizard is shown
        _save(d)
    _apply(load())


def _read():
    """The file's own dict -> (dict, ""), or (None, "missing" | "bad" | "held") (held: another program has it open)."""
    for n in range(4):
        try:
            d = json.loads(STORE.read_text(encoding="utf-8-sig"))      # -sig: Notepad puts a marker in front
        except FileNotFoundError:
            return None, "missing"
        except (ValueError, RecursionError):
            return None, "bad"
        except OSError:
            if n < 3:
                time.sleep(0.05)
            continue
        return (d, "") if isinstance(d, dict) else (None, "bad")
    return None, "held"


def _stored():
    """The settings as they would be saved: an unknown provider keeps its name here -> (settings, why it was not read)."""
    if not _MEM["on"]:
        return dict(DEFAULTS, **(_MEM["d"] or {})), ""
    d, why = _read()
    if d is None:
        if why == "missing":
            return dict(DEFAULTS), why
        last = _MEM.get("last")
        if last and last[0] == str(STORE):   # held for a moment: what he last read is right, and may be saved over it
            return dict(last[1]), "" if why == "held" else why
        return dict(UNREAD), why
    out = {k: (d[k] if isinstance(d.get(k), type(v)) and (k not in CHOICES or d[k] in CHOICES[k]) else v)
           for k, v in DEFAULTS.items()}
    if "provider" in d:
        out["provider"] = d["provider"]
    _MEM["last"] = (str(STORE), dict(out))
    return out, ""


def _view(d):
    """What everything else sees: a provider that is not one of ours is nobody, and setup is then open."""
    return d if d.get("provider") in PROVIDERS else dict(d, provider="", setup="open")


def _set_aside():
    """Keep the unreadable file beside itself, under a name that is still git-ignored and left alone by updates."""
    to = STORE.with_name(f"{STORE.stem}.bad-{time.strftime('%Y%m%d-%H%M%S')}.json")
    shutil.copyfile(STORE, to)               # a copy: until the new file is written, the bad one still says "do not guess"
    return to.name


def _to_change():
    """_stored() for a change about to be saved. OSError when the file is held (it may be fine: never saved over)."""
    d, why = _stored()
    if why == "held":
        raise PermissionError(f"{STORE.name} is in use")
    if why == "bad":
        _set_aside()
    return d


def load():
    with _LOCK:
        return _view(_stored()[0])


def unchosen():
    """"" when somebody is chosen to answer, else a sentence saying why nobody is (1.3.1)."""
    with _LOCK:
        d, _ = _stored()
    if d.get("provider") in PROVIDERS:
        return ""
    if d.get("provider"):
        return ("My settings name a service this version of me doesn't know, perhaps from a newer version, so nobody is "
                "answering. Choose who answers in Settings, Model.")
    return "I couldn't read my settings file, so I don't know who you chose to answer. Choose in Settings, Model."


def _save(d):
    if not _MEM["on"]:
        _MEM["d"] = dict(d)
        return
    luke_persist.write_json(STORE, d)
    _MEM["last"] = (str(STORE), dict(d))


def get(key):
    return load().get(key, DEFAULTS.get(key))


def check(key, value):
    """set()'s checks without saving anything -> (ok, message). The page asks this before it reads a change back to
    the user (settings by voice, 1.3.1), so he is never asked about a value that would then be refused."""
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
    return True, ""


def set(key, value):
    """-> (ok, message). Only known keys, only values of the default's type (check())."""
    ok, why = check(key, value)
    if not ok:
        return False, why
    try:
        with _LOCK:
            d = _to_change()
            old = _view(d).get(key)
            d[key] = value
            _save(d)
    except OSError as e:
        print(f"settings: {key} was not saved ({type(e).__name__})", file=sys.stderr)
        return False, "I couldn't save that: my settings file can't be written just now. Try again in a moment."
    _apply(d)
    if old != value:
        for fn in list(LISTENERS):
            try:
                fn(key, old, value)
            except Exception as e:  # noqa: BLE001
                print(f"prefs: {key} changed, but a listener failed ({type(e).__name__}: {e})", file=sys.stderr)
    return True, ""


def put(**kw):
    """Several values at once, no checks and no listeners (luke_setup's own writes, already checked). OSError when the
    file cannot be read or written just now."""
    with _LOCK:
        d = _to_change()
        d.update({k: v for k, v in kw.items() if k in DEFAULTS and isinstance(v, type(DEFAULTS[k]))})
        _save(d)
    _apply(d)


def raw():
    """What the file itself holds, no defaults filled in ({} when unreadable). Tells "never decided" from a value."""
    if not _MEM["on"]:
        return dict(_MEM["d"] or {})
    return _read()[0] or {}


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
            "applies": {k: (os.name == "nt" if k in ("channelEnter", "wake_for_schedule") else True) for k in DEFAULTS},
            "choices": {k: list(v) for k, v in CHOICES.items()}}
