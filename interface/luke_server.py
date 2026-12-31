"""LUKE backend: serves the HUD, speech in and out, system health, live Claude sessions, and the model switch.

Routes:
  GET  /                 -> ui/index.html
  GET  /<file>           -> static file from ui/
  GET  /config           -> pre-defined efficient settings + throttle thresholds
  GET  /stats            -> live CPU/RAM/swap/GPU/VRAM/temp/disk + load state + throttle recommendation
  GET  /voices           -> installed Piper voices
  GET  /sessions         -> recent Claude Code sessions (live), newest first
  POST /speak {text,voice,rate,page,gen} -> audio/wav (Piper or Kokoro); 204 when that window has dropped the request
  POST /speak_cancel {page,gen} -> that window no longer wants speech it asked for before generation `gen`
  POST /speak_warm {voice}      -> load that voice in the background so its first sentence does not wait
  GET  /health           -> "ok"
  POST /v1/chat/completions, GET /v1/models -> relayed to the model server with its password added
  POST /sleep            -> close his window, release the model, go back to listening for "Luke, wake up"
  POST /wake_listen {on} -> switch background listening for the wake phrase on or off
  POST /model {mode}     -> switch the model server between "fast" and "deep" (state is reported in /stats)
  GET  /fs_lookup?q=     -> folder check + the file the request means, read if it is inside an allowed folder
  GET/POST /access       -> folders Luke may read (read-only); POST {path, allow}
  GET/POST /memory       -> lasting notes; POST {text} or {forget} / {forget_match}
  GET  /briefing?hours=  -> what the Claude sessions did while you were away
  GET  /channels         -> Claude sessions that have Luke's channel attached (can receive a message)
  POST /session_send {to, text} -> hand the user's message to one of those sessions
  GET  /channel/poll     -> used by channel/luke_channel.mjs inside each such session
  GET  /session_target?q= -> which real folder a spoken name means (for starting a session there)
  POST /session_start {folder, session, fresh, fork_ok, dry} -> open a terminal in that folder running Claude Code linked to
                      Luke: the conversation the board row shows (by id), a linked copy when it is open in a window
                      Luke cannot reach, a new one only when asked for or when there is none (luke_sessions.plan)
  GET  /session_started?tag= -> has the session opened by that call linked yet, or has its window given up
  POST /session_exit {tag, code, secs} -> the launcher, when Claude Code ends in a window Luke opened
  GET/POST /phonelink/... -> Settings > Phones and the conversation lines for the phone (luke_phone.py; Luke's page only)
  The phone's own API (/phone/...) is NOT served here: luke_phone.py runs it on its own listener, 127.0.0.1:8755.

Run with the server venv (has psutil + piper-tts):
  server-venv\Scripts\python.exe luke_server.py
"""
import errno
import http.client
import json
import os
import re
import secrets
import select
import socket
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
import wave
from urllib.parse import urlparse, parse_qs
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import luke_claude
import luke_csp           # the Content-Security-Policy: script-src 'self' plus the page's own inline-script hashes
import luke_desktop
import luke_events
import luke_files
import luke_platform      # what differs between Windows, Linux and macOS (2026-12-18)
import luke_projects
import luke_term          # sessions inside Luke's window (the session host, luke_host.py)
import luke_timeline      # what happened in each project, one line each
import luke_brain         # one picture of the work and one pair of hands, for the page and the phone (2026-12-16)
import luke_phone         # the phone app's API on its own listener (127.0.0.1:8755) and Settings > Phones
import luke_prefs         # server-side settings, the chosen provider among them
import luke_providers     # Luke's brain from OpenAI, Google or an OpenAI-compatible server (2026-12-18)
import luke_connect       # connections: mail, calendars, notes, MCP servers for the model (1.2.2): /connect/*
import luke_setup         # first-run setup and the provider switch: /setup/* (2026-12-18)
import luke_update        # updates from the GitHub releases, diagnostics: /update/* (2026-12-19)
try:
    import luke_say                      # numbers, units, paths and names into words, for the voice only
except Exception as _e:  # noqa: BLE001
    luke_say = None
    print("luke_say could not be loaded; text is spoken as written:", _e, file=sys.stderr)
import luke_stt
try:
    import luke_tune                     # "Tune to my voice": recordings and their analysis, on this PC only
except Exception as _e:  # noqa: BLE001
    luke_tune = None
    print("luke_tune could not be loaded; the voice check is not offered:", _e, file=sys.stderr)
import luke_voice
import luke_wake

try:
    import psutil
except ImportError:
    psutil = None
try:
    from piper import PiperVoice, SynthesisConfig
except ImportError:
    try:
        from piper_tts import PiperVoice, SynthesisConfig
    except ImportError:
        PiperVoice = None
        SynthesisConfig = None
os.environ.setdefault("HF_HUB_OFFLINE", "1")   # speech-to-text loads from disk only
try:
    import numpy as np
    from faster_whisper import WhisperModel
except ImportError:
    WhisperModel = None
# Sections of this file that live in their own modules since 2026-12-17, unchanged. Every name in them is still an
# attribute of this module (other modules and the tests use luke_server.synth_wav, .session_start ...). What they need
# from here (CONFIG and the like) they read through their SRV, set below.
import luke_speak         # speech out: Piper/Kokoro synthesis, trimming, cancel and warm
import luke_hear          # speech in: recognisers, favoured names, corrections, the voice check
import luke_transcripts   # Claude Code transcripts: tails, gists, sessions, projects, the briefing
import luke_launch        # starting a Claude Code session: in Luke's window or a terminal with his channel
import luke_channels      # the channel's key (the names it re-exports are imported below)
luke_speak.SRV = luke_hear.SRV = luke_transcripts.SRV = luke_launch.SRV = sys.modules[__name__]
from luke_speak import (get_voice, _pause_for, piper_names, say_text, _silent_wav, speak_alive, speak_cancel,  # noqa: E402,F401
                        _SPEAK_LIVE, _SPEAK_LIVE_LOCK, SPEECH_LEAD, speech_log, SPEECH_PAUSE, _SPEECH_SAID, speech_state,  # noqa: E402,F401
                        synth_wav, _trim_wav, warm_voice, _WARMING)  # noqa: E402,F401
from luke_hear import (get_stt, _NAMES, stt_names, stt_projects, STT_PROMPT, stt_prompt, transcribe, _TUNE, tune_delete,  # noqa: E402,F401
                       tune_finish, tune_lines, tune_result, tune_state, _tune_work, vocab_change, vocab_fixed,  # noqa: E402,F401
                       VOCAB_NAMES, VOCAB_SENTENCE, vocab_state)  # noqa: E402,F401
from luke_transcripts import (ASKS_YOU, briefing, list_projects, NOISE, NOT_A_REQUEST, _PROJ_CACHE, read_sessions, session_cwd,  # noqa: E402,F401
                              session_detail, session_gist, tail_messages)  # noqa: E402,F401
# the folder check (names only, read-only)
from luke_folders import (describe_dir, dir_index, _FS, fs_check, _FS_LOCK, name_tokens, _scan, SKIP_DIRS, STOP_WORDS)  # noqa: E402,F401
# messages into Claude Code sessions (channels and the sessions in Luke's window)
from luke_channels import (_CH, _CH_ACKED, _CH_COND, CH_LIVE_S, channel_poll, channels_live, _mentions, _norm, _same_folder,  # noqa: E402,F401
                           session_send)  # noqa: E402,F401
from luke_launch import (_at_startup_prompt, _console_log, _console_python, _created_at, _hosted_started,  # noqa: E402,F401
                         INHERITED_FROM_CLAUDE, NO_SESSION_IN, project_activity, session_exit, session_plan,  # noqa: E402,F401
                         session_start, session_started, session_target, _shell_alive, _start_in_progress, _STARTS,  # noqa: E402,F401
                         STARTS_KEEP_S, _STARTS_LOCK, _watch_console)  # noqa: E402,F401

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent              # the LUKE folder: interface/, models/, tools/, eval/ and the user's profile live in it
UI_DIR = HERE / "ui"
MODELS = HERE / "voice" / "models"
SYSTEM_PROMPT = (HERE / "system_prompt.md").read_text(encoding="utf-8") if (HERE / "system_prompt.md").exists() else ""
CLAUDE_PROJECTS = Path.home() / ".claude" / "projects"
STT_DIR = HERE / "voice" / "stt"
# Whisper model for voice input, in order of preference; the first one found on disk is used.
STT_MODELS = [m for m in ("base.en", "small.en") if (STT_DIR / m / "model.bin").exists()]   # fast, then more accurate
if luke_stt.available():
    STT_MODELS.insert(0, "parakeet")          # the default: far more accurate on real voices than Whisper base.en, and as fast
STT_MODEL = STT_MODELS[0] if STT_MODELS else None
STT_LABEL = {"parakeet": "Parakeet", "base.en": "Whisper base.en", "small.en": "Whisper small.en"}
_STT = {}  # model name -> loaded model
_STT_LOCK = threading.Lock()

PORT = 8750
NAME = "LUKE"
DEFAULT_VOICE = "en_GB-alan-medium"  # user's pick; swap in the gear (ryan, joe, norman)
START = time.time()
_VOICES = {}  # name -> loaded PiperVoice
_SYNTH_LOCK = threading.Lock()
_TAIL_CACHE = {}  # path -> (mtime, messages)

THRESH = {
    # Tuned for a gaming laptop: 83-87C GPU under inference is normal, not trouble.
    "ram_elevated": 92, "ram_critical": 96,
    "vram_elevated": 98, "vram_critical": 100,
    "cpu_elevated": 94, "cpu_critical": 99,
    "gputemp_elevated": 88, "gputemp_critical": 93,
}
CONFIG = {
    "name": NAME, "subtitle": "LOCAL UNIFIED KNOWLEDGE EXECUTIVE",
    "apiBase": "/v1", "model": "qwen4", "ctx": 32768,
    "voice": DEFAULT_VOICE, "systemPrompt": SYSTEM_PROMPT,
    "params": {"temperature": 0.7, "top_p": 0.95, "max_tokens": 4096,
               "chat_template_kwargs": {"enable_thinking": False}},
    # length_scale here is only a fallback; the UI sends a per-request rate. Keep sentence pauses short.
    "speech": {"length_scale": 1.0, "sentence_silence": 0.12},      # Piper: measured 0.59 s between two sentences of one piece (Alan); 0.25 gave 0.70 s
    "thresholds": THRESH, "statsIntervalMs": 2000, "sessionsIntervalMs": 5000,
    "wakeWord": "luke",
    "stt": {"local": bool(STT_MODEL), "model": STT_MODEL, "models": STT_MODELS, "label": STT_LABEL.get(STT_MODEL, STT_MODEL)},
    "tune": bool(luke_tune and STT_MODEL),      # the page offers "Tune to my voice" only when this is true
    # Agentic integrations — scaffolding for the future; off until wired.
    "integrations": {"github": {"enabled": False, "status": "planned"},
                     "mcp": {"enabled": False, "status": "planned"},
                     "tools": {"enabled": False, "status": "planned"}},
}
def load_profile():
    """The user's profile document (\"... Assistant Profile.md\" in the LUKE folder), and how it says to address them."""
    for folder in (ROOT, HERE):
        for f in sorted(folder.glob("*Assistant Profile*.md")):
            try:
                text = f.read_text(encoding="utf-8-sig").strip()[:24000]
            except OSError:
                continue
            m = re.search(r"address (?:the user|him|her|them|me) as\s+\*\*(.+?)\*\*", text, re.I) or \
                re.search(r"address (?:the user|him|her|them|me) as\s+([A-Z][\w.]*(?:\s+[A-Z]\w*)*)", text)
            return {"file": f.name, "text": text, "address": m.group(1).strip().rstrip(".") if m else ""}
    return {"file": "", "text": "", "address": ""}


CONFIG["profile"] = load_profile()

PROFILE_TEMPLATE = """# My Assistant Profile

Luke reads this before every reply. Keep it short and true; edit it whenever you like.
It never leaves this PC unless you switch on "Share my profile with Claude" in Luke's Settings.

Address the user as **{address}**.

## Work
- What I do:
- What I'm building right now:

## How I like answers
- Short and spoken, unless I ask for more.
"""
ADDRESS_RE = re.compile(r"^[^\W\d_][\w .'’-]{0,38}$")
_ADDR_LINE = re.compile(r"(address (?:the user|him|her|them|me) as\s+)\*\*(.+?)\*\*", re.I)


def save_address(address):
    """What the user wants to be called (Luke's first-run question, or "call me …"), written into their profile: the
    "Address the user as **…**" line is replaced, or added after the title; a profile is made from the setup template
    when there is none. -> (True, the profile as load_profile gives it) or (False, an error line)."""
    address = " ".join(str(address or "").split()).strip(" .,!")
    if not ADDRESS_RE.match(address):
        return False, "That doesn't look like a name I can use."
    prof = load_profile()
    path = ROOT / "My Assistant Profile.md"
    if prof.get("file"):
        path = next((d / prof["file"] for d in (ROOT, HERE) if (d / prof["file"]).exists()), path)
    try:
        if path.exists():
            text = path.read_text(encoding="utf-8-sig")
            if _ADDR_LINE.search(text):
                text = _ADDR_LINE.sub(lambda m: m.group(1) + "**" + address + "**", text, count=1)
            else:
                head, _, rest = text.partition("\n")
                text = head + "\n\nAddress the user as **" + address + "**.\n" + rest
        else:
            text = PROFILE_TEMPLATE.format(address=address)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)
    except OSError as e:
        return False, f"I couldn't save that ({type(e).__name__})."
    CONFIG["profile"] = load_profile()
    print(f"profile: the form of address was set ({len(address)} characters)")
    return True, CONFIG["profile"]


CONFIG["channelLauncher"] = str(HERE / "channel" / "claude_luke.ps1")
CONFIG["updates"] = 1            # /update/* (luke_update.py): Settings > Updates and Copy Diagnostics (2026-12-19)
CONFIG["handsfree"] = 1         # /session_start reopens the right conversation and /session_started reports the link
# Luke confirms Claude Code's "Loading development channels" warning in a window he opened himself (the user allowed
# it on 2026-12-14). luke_console.py decides from that console's own screen and types into that console only.
# LUKE_NO_CHANNEL_ENTER=1 switches it off; the page then says the window is waiting, as before.
CHANNEL_ENTER = os.name == "nt" and not os.environ.get("LUKE_NO_CHANNEL_ENTER")
CONFIG["channelEnter"] = 1 if CHANNEL_ENTER else 0
# Sessions Luke opens run in his own window (luke_host.py owns their terminals) unless LUKE_NO_HOST=1 or pywinpty is
# missing; then the old way (a terminal window with his channel) is used.
CONFIG["sessionsHosted"] = 1 if luke_term.host_available() else 0
CONFIG["platform"] = luke_platform.SYSTEM          # "Windows" | "Linux" | "macOS": a few lines of the page differ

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
        if os.name != "nt":                         # Linux, macOS: a shell start-up file that sources luke_autolink.sh
            for fname in (".bashrc", ".zshrc", ".bash_profile", ".profile", ".zprofile"):
                f = Path.home() / fname
                try:
                    with open(f, "rb") as fh:
                        if re.search(rb"(?m)^\s*(?:source|\.)\s+\S*luke_autolink\.sh", fh.read(400_000)):
                            found.append(str(f))
                except OSError:
                    continue
        for docs in (_documents_dirs() if os.name == "nt" else []):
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
    try:
        apply_provider_config()
    except NameError:
        pass                                   # called before the model section below is defined
    a = autolink_state()
    CONFIG["autolink"] = a["on"]
    CONFIG["autolinkProfiles"] = list(a["profiles"])
    return CONFIG
MIME = {".html": "text/html", ".css": "text/css", ".js": "application/javascript",
        ".json": "application/json", ".svg": "image/svg+xml", ".ico": "image/x-icon", ".woff2": "font/woff2", ".wav": "audio/wav"}


# ---------------------------------------------------------------- telemetry
def read_gpu():
    import subprocess
    try:
        q = "name,utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw,power.limit"
        out = subprocess.run(["nvidia-smi", f"--query-gpu={q}", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=4,
                             # this server has no console of its own, so without this flag every reading would
                             # flash a console window on the desktop
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout.strip().splitlines()
        if not out:
            return {}
        p = [x.strip() for x in out[0].split(",")]
        def num(x):
            try: return float(x)
            except ValueError: return None
        used, total = num(p[2]), num(p[3])
        return {"name": p[0], "util": num(p[1]), "vram_used": used, "vram_total": total,
                "vram_pct": round(used / total * 100, 1) if used and total else None,
                "temp": num(p[4]), "power": num(p[5]), "power_limit": num(p[6])}
    except Exception:
        return {}


_LOAD = {"level": 0, "cand": 0, "since": 0.0, "reasons": []}


def settle(raw, reasons):
    """Report a new load level only after it has held: 12s to step up, 25s to step down.

    A reading that hovers on a threshold would otherwise flip the state every few seconds.
    """
    now = time.time()
    if raw > 0:
        _LOAD["reasons"] = reasons
    if raw == _LOAD["level"]:
        _LOAD["cand"], _LOAD["since"] = raw, now
    else:
        if raw != _LOAD["cand"]:
            _LOAD["cand"], _LOAD["since"] = raw, now
        if now - _LOAD["since"] >= (12 if raw > _LOAD["level"] else 25):
            _LOAD["level"] = raw
    lvl = _LOAD["level"]
    return lvl, (reasons if raw > 0 else _LOAD["reasons"]) if lvl > 0 else []


def ui_version():
    """Changes whenever the page file changes, so an open window can tell it is out of date and reload itself."""
    try:
        return int((UI_DIR / "index.html").stat().st_mtime)
    except OSError:
        return 0


def read_stats():
    cpu = psutil.cpu_percent(interval=None) if psutil else None
    ram, swap, disks, procs = {}, {}, [], None
    if psutil:
        vm = psutil.virtual_memory()
        ram = {"used_gb": round(vm.used / 1e9, 1), "total_gb": round(vm.total / 1e9, 1), "pct": vm.percent}
        sm = psutil.swap_memory()
        swap = {"used_gb": round(sm.used / 1e9, 1), "total_gb": round(sm.total / 1e9, 1), "pct": sm.percent}
        procs = len(psutil.pids())
        for d in (("C:\\", "D:\\") if os.name == "nt" else ("/",)):
            try:
                du = psutil.disk_usage(d)
                disks.append({"drive": d[0], "free_gb": round(du.free / 1e9, 0), "total_gb": round(du.total / 1e9, 0), "pct": du.percent})
            except Exception:
                pass
    gpu = read_gpu()

    reasons, level = [], 0
    def bump(e, c, label):
        nonlocal level
        if c: level = max(level, 2); reasons.append(label + " critical")
        elif e: level = max(level, 1); reasons.append(label + " high")
    if ram: bump(ram["pct"] >= THRESH["ram_elevated"], ram["pct"] >= THRESH["ram_critical"], "RAM")
    # CPU is shown but NOT a throttle trigger: MoE expert offload spikes it to ~100% during every
    # generation, which is the model working normally, not a problem. RAM/VRAM/temp are the real signals.
    if gpu.get("vram_pct") is not None: bump(gpu["vram_pct"] >= THRESH["vram_elevated"], gpu["vram_pct"] >= THRESH["vram_critical"], "VRAM")
    if gpu.get("temp") is not None: bump(gpu["temp"] >= THRESH["gputemp_elevated"], gpu["temp"] >= THRESH["gputemp_critical"], "GPU temp")
    level, reasons = settle(level, reasons)
    state = ["nominal", "elevated", "critical"][level]
    # Keep voice ON through "elevated" — only silence it when load is genuinely critical.
    recommend = [{"max_tokens": 1024, "voice": True, "defer": False},
                 {"max_tokens": 768, "voice": True, "defer": False},
                 {"max_tokens": 256, "voice": False, "defer": True}][level]

    # While a switch is in progress the loader thread is already watching the port; don't probe it twice.
    model_up = False
    if _MODEL["mode"] in ("claude", "api"):
        model_up = _MODEL["status"] == "ready"
    elif _MODEL["status"] not in ("loading", "stopping"):
        model_up = port_open() and model_health()
        if _MODEL["status"] == "ready" and not model_up:
            _MODEL.update(status="down", since=time.time())
        elif _MODEL["status"] in ("down", "error", "asleep", "off") and model_up:
            adopt_running()

    return {"cpu": cpu, "ram": ram, "swap": swap, "gpu": gpu, "disks": disks, "procs": procs,
            "uptime_s": round(time.time() - START), "state": state, "reasons": reasons,
            "recommend": recommend, "model_up": model_up, "model": model_state(), "psutil": bool(psutil),
            "ui": ui_version(), "wake": wake_state(), "talk": talk_state(), "events": events_state(), "term": luke_term.stats_part(),
            "rules": _part("luke_rules", lambda m: {"seq": m.seq()}), "triggers": _part("luke_triggers", lambda m: m.stats_part()),
            "learn": _part("luke_learn", lambda m: m.stats_part()), "tasks": _part("luke_tasks", lambda m: m.stats_part()),
            "today": _part("luke_today", lambda m: m.stats_part())}


def _part(mod, f):
    """A small piece of /stats from an optional module; {} when it is missing or fails."""
    try:
        return f(__import__(mod))
    except Exception:  # noqa: BLE001
        return {}


# ---------------------------------------------------------------- model server: fast / deep
# Luke's server owns the model process, so the page can swap models. Only the entries in MODES, or a GGUF model the
# setup knows (luke_setup: one under models/, or the one file chosen from a scanned folder), can be started: the page
# sends a mode name or a model id, never a command.
LLAMA = ROOT / "tools" / "llama.cpp" / "b13171" / "bin" / "llama-server.exe"      # the build this PC has had; any newer one is found


def llama_bin():
    """The llama-server to run: the newest under tools/llama.cpp (luke_setup downloads one there), else LLAMA."""
    exe, _ = luke_setup.llama_server()
    return exe or LLAMA
MODEL_DIR = ROOT / "models"
MODEL_PORT = 8080
STATE_FILE = HERE / "luke_state.json"
LOG_DIR = HERE / "logs"
MODES = {
    # The older FAST / DEEP pair (only with LUKE_LOCAL_MODELS=1, or when their file is chosen in Settings > Model).
    # The stock Qwen3 template is supplied alongside, since some GGUF files ship a stripped one.
    "fast": {"label": "FAST", "name": "Qwen3-14B", "alias": "qwen3-14b", "ctx": 16384,
             "args": ["--chat-template-file", str(HERE / "qwen3.chat_template.jinja")],
             "path": str(MODEL_DIR / "Qwen3-14B-GGUF" / "Qwen3-14B-Q4_K_M.gguf"),
             "blurb": "Quick answers. Lives entirely on the graphics card, so it stays quick when memory is full."},
    "deep": {"label": "DEEP", "name": "Qwen3-30B-A3B", "alias": "qwen3-30b", "ctx": 32768, "args": ["-ncmoe", "26"],
             "path": str(MODEL_DIR / "Qwen3-30B-A3B-Instruct-2507-GGUF" / "Qwen3-30B-A3B-Instruct-2507-Q4_K_M.gguf"),
             "blurb": "The larger model, for harder questions. Keeps much of itself in system memory and slows down when memory is tight."},
}


def _local_modes_override():
    """interface/luke_local_modes.json (git-ignored, never shipped): this PC's own files or settings for FAST and DEEP,
    e.g. {"fast": {"name": "...", "path": "models/x/y.gguf"}}. A relative path is under Luke's folder."""
    try:
        d = json.loads((HERE / "luke_local_modes.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    for k, v in (d.items() if isinstance(d, dict) else ()):
        if k in MODES and isinstance(v, dict):
            v = {f: x for f, x in v.items() if f in ("label", "name", "alias", "ctx", "args", "path", "blurb")}
            if isinstance(v.get("path"), str) and not Path(v["path"]).is_absolute():
                v["path"] = str(ROOT / v["path"])
            MODES[k].update(v)


_local_modes_override()
DEFAULT_MODE = "fast"
# status: asleep (not loaded; loads when a page appears) · loading · ready · down (stopped unexpectedly) ·
#         error (would not load) · off (stopped on request; stays off until a mode is chosen)
_MODEL = {"mode": None, "status": "asleep", "error": "", "since": time.time(), "own": False}
_PAGE = {"seen": 0.0, "awake": 0.0}   # seen: a Luke window exists (keeps the model loaded). awake: one is in use (no need to listen for the wake phrase)
IDLE_RELEASE_S = 600           # with no page open for this long, the model is unloaded to free the GPU and memory
_SWITCH_LOCK = threading.Lock()
CONFIG["modes"] = [{"key": k, "label": m["label"], "name": m["name"], "blurb": m["blurb"]} for k, m in MODES.items()]
# A third mind that is not on this machine: Claude, through Claude Code's own sign-in (see luke_claude.py).
CLAUDE_MODE = {"label": "CLAUDE", "name": "Claude (your subscription)",
               "blurb": "Anthropic's Claude, through this PC's Claude Code sign-in. What you say in this mode leaves the PC."}
if luke_claude.available():
    CONFIG["modes"].append({"key": "claude", **CLAUDE_MODE, "cloud": True})
    CONFIG["claude"] = {"models": luke_claude.MODELS, "efforts": luke_claude.EFFORTS, "default": luke_claude.DEFAULT_MODEL}
# Claude only (the user's choice, 2026-12-16): FAST and DEEP are no longer offered, chosen or loaded. Their files and code
# stay; LUKE_LOCAL_MODELS=1 in the environment brings the choice back.
LOCAL_MODELS_ENV = os.environ.get("LUKE_LOCAL_MODELS") == "1"
_ALL_MODES = list(CONFIG["modes"])
# 2026-12-18: "Claude only" became "the provider is not local" (docs/setup-contract.md). The provider is chosen in the
# first-run wizard or Settings > Model (luke_prefs "provider"); every earlier install is "claude_code".
# CLAUDE_ONLY is kept as a name for older callers; claude_only() is what is read now.
CLAUDE_ONLY = not LOCAL_MODELS_ENV


def provider():
    return luke_prefs.get("provider")


def claude_only():
    """No local model is offered or loaded: the provider is not "local" (LUKE_LOCAL_MODELS=1 still offers FAST/DEEP)."""
    return provider() != "local" and not LOCAL_MODELS_ENV


def remote_mode(prov=None):
    """The mode a provider other than local runs in: "claude" (claude -p) or "api" (luke_providers)."""
    prov = prov or provider()
    return "claude" if prov in luke_providers.CLAUDE_PROVIDERS else "api"


def local_spec(mode):
    """What to start for a local mode: a MODES entry (fast, deep), or a GGUF model by id ("local:<id>") or the file
    chosen from a scanned folder ("local:path"). None when it is not something this server may start."""
    if mode in MODES:
        return dict(MODES[mode], key=mode)
    if not isinstance(mode, str) or not mode.startswith("local:"):
        return None
    mid = mode[6:]
    if mid == "path":
        p = luke_prefs.get("local_path")
        path = Path(p) if p and Path(p).is_file() else None
    else:
        path = luke_setup.model_path(mid)
    if not path:
        return None
    for k, m in MODES.items():                     # FAST and DEEP keep their own settings when chosen by file
        try:
            if Path(m["path"]).resolve() == path.resolve():
                return dict(m, key=mode)
        except OSError:
            pass
    stem = luke_setup._model_id(path)
    alias = re.sub(r"[^a-z0-9.-]+", "-", stem.lower()).strip("-")[:60] or "local"
    return {"label": "LOCAL", "name": stem, "alias": alias, "ctx": 8192, "args": [], "path": str(path), "key": mode,
            "blurb": "A model on this PC."}


def is_local_mode(mode):
    return local_spec(mode) is not None


def local_mode():
    """The local mode the preferences name: the scanned file, else the chosen model, else FAST/DEEP as before."""
    p = luke_prefs.load()
    if p.get("local_path") and Path(p["local_path"]).is_file():
        return "local:path"
    if p.get("local_model") and luke_setup.model_path(p["local_model"]):
        return "local:" + p["local_model"]
    saved = load_state().get("mode")
    return saved if is_local_mode(saved) else DEFAULT_MODE


def apply_provider_config():
    """CONFIG's provider part, for the page: which provider, whether it is Claude only, and the modes offered."""
    prov = provider()
    CONFIG["provider"] = prov
    CONFIG["providerLabel"] = {"claude_code": "Claude (your account)", "anthropic_api": "Claude (API key)",
                               "openai_api": "OpenAI (API key)", "gemini_api": "Gemini (API key)",
                               "openai_compatible": "OpenAI-compatible server", "local": "A model on this PC",
                               "": "Nobody yet"}.get(prov, prov)
    CONFIG["claudeOnly"] = claude_only()
    CONFIG["modes"] = [] if claude_only() else [m for m in _ALL_MODES if m["key"] != "claude" or prov != "local"]
    if prov == "local":
        lm = local_mode()
        spec = local_spec(lm)
        if spec and lm not in MODES:
            CONFIG["modes"] = [{"key": lm, "label": "LOCAL", "name": spec["name"], "blurb": spec["blurb"]}] + \
                [m for m in CONFIG["modes"] if m["key"] in MODES and LOCAL_MODELS_ENV]
    CONFIG["localModel"] = luke_prefs.get("local_model") or ""


def pick_startup_mode():
    """Which mind Luke wakes up with: the provider's (2026-12-18).

    Claude (claude_code, anthropic_api) and the other APIs load nothing on this machine, so waking Luke never takes
    memory or the processor. A local model loads only when the provider is "local", and is let go again when he sleeps.
    """
    if provider() == "local":
        return local_mode()
    return remote_mode()


def load_state():
    try:
        d = json.loads(STATE_FILE.read_text(encoding="utf-8-sig"))   # -sig: Notepad and PowerShell add a marker when you edit it
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def save_state(**kw):
    d = load_state()
    d.update(kw)
    STATE_FILE.write_text(json.dumps(d, indent=1), encoding="utf-8")


def port_open():
    """Is anything listening on the model port? (A refused connection on Windows otherwise takes two seconds.)"""
    try:
        with socket.create_connection(("127.0.0.1", MODEL_PORT), timeout=0.25):
            return True
    except OSError:
        return False


# The model server only answers requests that carry this key. It is made once, kept in a file beside this script,
# handed to the model server through its environment (so it never shows in a process list), and added to requests
# here. The page never receives it: its requests come through this server, which is same-origin only.
KEY_FILE = HERE / "luke_model.key"


def model_key():
    try:
        k = KEY_FILE.read_text(encoding="utf-8-sig").strip()
    except OSError:
        k = ""
    if len(k) < 24:
        k = secrets.token_urlsafe(32)
        KEY_FILE.write_text(k, encoding="utf-8")
    return k


MODEL_KEY = model_key()
AUTH = {"Authorization": "Bearer " + MODEL_KEY}


def _model_get(path, timeout):
    req = urllib.request.Request(f"http://127.0.0.1:{MODEL_PORT}{path}", headers=AUTH)
    return urllib.request.urlopen(req, timeout=timeout)


def model_health():
    try:
        with _model_get("/health", 2) as r:
            return r.status == 200
    except Exception:  # noqa: BLE001
        return False


def served_alias():
    try:
        with _model_get("/v1/models", 3) as r:
            return json.loads(r.read())["data"][0]["id"]
    except Exception:  # noqa: BLE001
        return None


RELAYED = {("POST", "/v1/chat/completions"), ("GET", "/v1/models")}


def relay_to_model(handler, method):
    """Pass one request from the page to the model server with the key added, streaming the answer back as it comes."""
    body = None
    if method == "POST":
        n = int(handler.headers.get("Content-Length", 0))
        if n > 8_000_000:
            return handler._send(413, b"request too large", "text/plain")
        body = handler.rfile.read(n)
    if _MODEL["mode"] in ("claude", "api"):
        return claude_relay(handler, method, body)
    if not port_open():
        return handler._send(502, b"the model is not loaded", "text/plain")
    lead = b""
    if method == "POST" and handler.path.split("?", 1)[0] == "/v1/chat/completions" and luke_connect.conns(True):
        try:
            req = json.loads(body or b"{}")
            url = f"http://127.0.0.1:{MODEL_PORT}/v1/chat/completions"
            msgs, cinfo = luke_connect.augment(req.get("messages") or [], "local",
                                               chat_once=lambda m, t: luke_providers.chat_once("local", m, t, url=url, headers=AUTH, timeout=300))
            if cinfo.get("sources"):
                req["messages"] = msgs
                body = json.dumps(req).encode("utf-8")
                if req.get("stream"):
                    lead = b"data: " + json.dumps({"luke": {"sources": cinfo["sources"], "how": cinfo.get("how")}}).encode("utf-8") + b"\n\n"
        except (ValueError, TypeError, AttributeError):
            pass
    conn = http.client.HTTPConnection("127.0.0.1", MODEL_PORT, timeout=900)
    try:
        conn.request(method, handler.path.split("?", 1)[0], body=body, headers={"Content-Type": "application/json", **AUTH})
    except OSError:
        conn.close()
        return handler._send(502, b"the model server is not answering", "text/plain")

    # If the page gives up (STOP, or you talked over him), hang up on the model too, so it stops working on a reply
    # nobody is waiting for — even while it is still reading the prompt and has sent nothing yet.
    done = threading.Event()

    def watch_page():
        sock = handler.connection
        while not done.is_set():
            try:
                if select.select([sock], [], [], 0.5)[0]:
                    if sock.recv(1, socket.MSG_PEEK) == b"":
                        break                  # the page closed its end
                    time.sleep(0.2)
            except (OSError, ValueError):
                break
        if not done.is_set() and conn.sock:
            try: conn.sock.shutdown(socket.SHUT_RDWR)
            except OSError: pass
            try: conn.sock.close()
            except OSError: pass

    threading.Thread(target=watch_page, daemon=True).start()
    try:
        r = conn.getresponse()
        handler.send_response(r.status)
        handler.send_header("Content-Type", r.getheader("Content-Type") or "application/json")
        handler.send_header("Cache-Control", "no-store")
        handler.end_headers()
        if lead and r.status == 200:
            handler.wfile.write(lead)
        while True:
            chunk = r.read1(8192)              # returns as soon as the model has sent anything
            if not chunk:
                break
            handler.wfile.write(chunk)
    except (OSError, http.client.HTTPException, ValueError):
        pass                                   # one side went away mid-reply
    finally:
        done.set()
        conn.close()


def may_share_profile(share, prov=None):
    """The switch says "Share my profile with Claude", so that is all it covers (1.3.1): it counts while Claude answers
    (his account or an Anthropic key), and never for another service. The PC's replies, warming and the record use this;
    the phone's instructions (luke_phone_chat._persona) are to ask it too."""
    return bool(share) and (provider() if prov is None else prov) in luke_providers.CLAUDE_PROVIDERS


def withhold_profile(messages, opt, prov=None):
    """The profile stays on this PC unless sharing is switched on and Claude answers (may_share_profile). The page leaves
    it out; this is the guarantee. Used for every reply and for warming the next one, so both see the very same
    instructions."""
    prof = CONFIG.get("profile") or {}
    if prof.get("text") and not may_share_profile(opt.get("share"), prov):
        for m in messages:
            if isinstance(m, dict) and isinstance(m.get("content"), str) and prof["text"] in m["content"]:
                m["content"] = m["content"].replace(prof["text"], "(The profile is kept on the user's PC and is not shared in this mode.)"
                                                    + (f" Address the user as {prof['address']}, never as 'sir'." if prof.get("address") else ""))
                print("claude: the page included the profile; it was withheld", file=sys.stderr)
    return messages


def claude_warm(system, opt):
    """POST /brain/warm: start a waiting Claude process for these instructions (when the window opens or wakes, or the
    model changes). Only in Claude mode, only while it is ready."""
    if _MODEL.get("mode") != "claude" or _MODEL.get("status") != "ready" or not isinstance(system, str) or len(system) > 200_000:
        return False
    msgs = withhold_profile([{"role": "system", "content": system}], opt if isinstance(opt, dict) else {})
    return luke_claude.warm(luke_claude.render(msgs + [{"role": "user", "content": "x"}])[0], (opt or {}).get("model"),
                            (opt or {}).get("effort") or "")


def claude_relay(handler, method, body):
    """The same two requests, answered by Claude through Claude Code, or (2026-12-18) by another provider through
    luke_providers, in the shape the page already reads. The profile is withheld whenever the words leave the PC."""
    prov = provider()
    if not prov:                               # his settings could not be read (luke_prefs): nothing is sent to anyone until he chooses
        return handler._send(502, luke_prefs.unchosen().encode("utf-8"), "text/plain; charset=utf-8")
    if _MODEL["status"] != "ready":
        return handler._send(502, b"Claude mode is not on" if _MODEL["mode"] == "claude" else b"the model is not ready", "text/plain")
    api = _MODEL["mode"] == "api"
    if method == "GET":
        return handler._json({"object": "list", "data": [{"id": "claude" if not api else (luke_providers.model_of(prov) or prov),
                                                          "object": "model"}]})
    try:
        req = json.loads(body or b"{}")
        messages = req["messages"]
        opt = req.get("claude") or {}
        limit = int(req.get("max_tokens") or 4096)
    except (ValueError, KeyError, TypeError, AttributeError):
        return handler._send(400, b"bad request", "text/plain")
    if not api or luke_providers.leaves_pc(prov):
        withhold_profile(messages, opt, prov)
    messages, cinfo = luke_connect.augment(messages, prov, chat_once=(lambda m, t: luke_providers.chat_once(prov, m, t)) if api else None)
    try:                                       # what left this PC (1.3): counts, names and ids only (luke_egress)
        import luke_egress
        sys_text = messages[0]["content"] if messages and isinstance(messages[0], dict) and isinstance(messages[0].get("content"), str) else ""
        is_brief = (handler.headers.get("X-Luke-Purpose") or "").strip().lower() == "brief"
        b_src, b_items = [], []
        if is_brief:                           # the brief's facts came from Today, not from augment: name them too
            try:
                import luke_today
                b_src, b_items = luke_today.last_brief_sources()
            except Exception:  # noqa: BLE001
                pass
        luke_egress.record("brief" if is_brief else "reply", prov,
                           model=(luke_providers.model_of(prov) if api else str(opt.get("model") or "")), origin="pc",
                           chars=luke_egress.chars_of(messages),
                           sources=list(cinfo.get("sources") or []) + b_src + (["memory"] if "# What you know about the user" in sys_text else []),
                           items=list(cinfo.get("items") or []) + b_items, profile=may_share_profile(opt.get("share"), prov), withheld=cinfo.get("withheld") or [])
    except Exception as e: print(f"egress: not recorded ({type(e).__name__})", file=sys.stderr)  # noqa: BLE001,E701
    holder, done, started, complete = {}, threading.Event(), False, False
    stop_fn = luke_providers.stop if api else luke_claude.stop

    def watch_page():                          # STOP, or the user spoke over him: end the Claude process too
        sock = handler.connection
        while not done.is_set():
            try:
                if select.select([sock], [], [], 0.5)[0]:
                    if sock.recv(1, socket.MSG_PEEK) == b"":
                        break
                    time.sleep(0.2)
            except (OSError, ValueError):
                break
        if not done.is_set():
            stop_fn(holder)

    def chunk(obj):
        handler.wfile.write(b"data: " + json.dumps(obj).encode("utf-8") + b"\n\n")

    threading.Thread(target=watch_page, daemon=True).start()
    try:
        gen = luke_providers.reply(prov, messages, limit, holder) if api else \
            luke_claude.reply(messages, opt.get("model"), limit, holder, opt.get("effort") or "",
                              **({"tools": cinfo["claude_tools"]} if cinfo.get("claude_tools") else {}))
        for kind, val in gen:
            if kind == "error":
                print("claude:", val, file=sys.stderr)
                if not started:
                    complete = True
                    return handler._send(502, val.encode("utf-8"), "text/plain; charset=utf-8")
                chunk({"error": {"message": val}})
                break
            if not started:
                started = True
                handler.send_response(200)
                handler.send_header("Content-Type", "text/event-stream; charset=utf-8")
                handler.send_header("Cache-Control", "no-store")
                handler.end_headers()
                if cinfo.get("sources"):          # the page asks before any action in a reply built on a connection
                    chunk({"luke": {"sources": cinfo["sources"], "how": cinfo.get("how")}})
            if kind == "text":
                chunk({"choices": [{"index": 0, "delta": {"content": val}}]})
            else:
                complete = True
                print(f"{'claude' if not api else prov}: {val['model']} effort={val['effort'] or 'default'} first word {val['first_s']}s, {val['out']} tokens in {val['total_s']}s"
                      f"{' (process was waiting)' if val['warm'] else ''}{' (ended at the reply-length setting)' if val['cut'] else ''}")
                chunk({"choices": [{"index": 0, "delta": {}, "finish_reason": "length" if val["cut"] else "stop"}],
                       "timings": {"predicted_n": val["out"], "predicted_per_second": val["per_s"], "prompt_n": val["in"] or None, "cache_n": 0},
                       "claude": {"model": val["model"], "effort": val["effort"], "warm": val["warm"], "cut": val["cut"]}})
                handler.wfile.write(b"data: [DONE]\n\n")
    except OSError:
        pass                                   # the page went away mid-reply
    finally:
        done.set()
        if not complete:
            stop_fn(holder)


def use_claude(prev):
    """Make Claude the mind in use. A model this server loaded is released: its memory does nothing while Claude answers.

    If Claude Code is not signed in with a subscription, Luke stays on (or goes back to) a local model and says why.
    """
    with _SWITCH_LOCK:
        mode = remote_mode()
        problem = luke_claude.why_not() if mode == "claude" else luke_providers.why_not(provider())
        if not problem:
            if _MODEL.get("own"):
                procs = model_procs()
                for pr in procs:
                    try: pr.terminate()
                    except psutil.Error: pass
                if procs:
                    psutil.wait_procs(procs, timeout=20)
            set_mode_config(mode)
            _MODEL.update(mode=mode, status="ready", error="", since=time.time(), own=False)
            save_state(mode=mode)
            print("model: " + ("Claude, through Claude Code" + (" with your API key" if provider() == "anthropic_api" else "'s sign-in")
                               if mode == "claude" else f"{provider()} ({luke_providers.model_of(provider()) or 'no model chosen'})"))
            return
    print("model: the chosen provider is not available:", problem, file=sys.stderr)
    if provider() and not claude_only() and port_open() and model_health():
        adopt_running()                        # a local model is already up: stay with it
    else:
        set_mode_config(mode)
        _MODEL.update(mode=mode, status="error", since=time.time())
    _MODEL["error"] = problem + ("" if _MODEL["status"] == "ready" or claude_only() else " Or choose FAST or DEEP to use a model on this PC.")


def provider_changed(old, new):
    """luke_setup switched the provider (wizard, Settings > Model, or by voice). Take effect at once: a waiting Claude
    process was already dropped; a local model this server started is let go when the new one is remote; the new mind
    is brought up when a window is in use (a local model only then: it takes the graphics card), else it waits asleep."""
    apply_provider_config()
    mode = pick_startup_mode()
    in_use = time.time() - _PAGE["awake"] < 90
    if mode in ("claude", "api"):
        prev = _MODEL["mode"]
        if in_use:
            _MODEL.update(mode=mode, status="loading", error="", since=time.time())
            set_mode_config(mode)
            threading.Thread(target=use_claude, args=(prev,), daemon=True).start()   # also releases our local model
        else:
            for pr in (model_procs() if _MODEL.get("own") else []):
                try: pr.terminate()
                except psutil.Error: pass
            set_mode_config(mode)
            _MODEL.update(mode=mode, status="asleep", error="", since=time.time())
    elif in_use:
        _MODEL["prev"] = _MODEL["mode"]
        _MODEL.update(mode=mode, status="loading", error="", since=time.time())
        set_mode_config(mode)
        threading.Thread(target=switch_model, args=(mode,), daemon=True).start()
    else:
        set_mode_config(mode)
        _MODEL.update(mode=mode, status="asleep", error="", since=time.time())


def model_procs():
    """llama-server processes serving on the model port (and only those: other ports are someone else's)."""
    found = []
    for pr in psutil.process_iter(["name", "cmdline"]) if psutil else []:
        try:
            cmd = pr.info["cmdline"] or []
            if (pr.info["name"] or "").lower().startswith("llama-server") and "--port" in cmd and cmd[cmd.index("--port") + 1] == str(MODEL_PORT):
                found.append(pr)
        except (psutil.Error, IndexError):
            continue
    return found


def set_mode_config(mode):
    CONFIG["mode"] = mode
    spec = local_spec(mode)
    if spec:
        CONFIG["model"], CONFIG["ctx"] = spec["alias"], spec["ctx"]
    elif mode == "claude":
        CONFIG["model"], CONFIG["ctx"] = "claude", luke_claude.CTX
    elif mode == "api":
        CONFIG["model"], CONFIG["ctx"] = luke_providers.model_of(provider()) or provider(), 128000


def model_state():
    m = CLAUDE_MODE if _MODEL["mode"] == "claude" else \
        {"label": "API", "name": CONFIG.get("providerLabel")} if _MODEL["mode"] == "api" else (local_spec(_MODEL["mode"]) or {})
    return {"mode": _MODEL["mode"], "status": _MODEL["status"], "error": _MODEL["error"], "label": m.get("label"),
            "name": m.get("name") or CONFIG["model"], "alias": CONFIG["model"], "ctx": CONFIG["ctx"],
            "for_s": round(time.time() - _MODEL["since"])}


def adopt_running():
    """A model server is already up (started by hand, or left over from last time): use it as it is."""
    alias = served_alias()
    mode = next((k for k, m in MODES.items() if m["alias"] == alias), None)
    if not mode and provider() == "local":
        lm = local_mode()
        mode = lm if (local_spec(lm) or {}).get("alias") == alias else None
    # One this server started earlier (before a restart of Luke) is still ours, and may be released when idle.
    # One started by hand is left alone.
    ours = load_state().get("model_pid")
    _MODEL.update(mode=mode, status="ready", error="", since=time.time(), own=any(pr.pid == ours for pr in model_procs()))
    if mode:
        set_mode_config(mode)
    elif alias:
        CONFIG["model"] = alias


def _bring_up(mode):
    m = local_spec(mode)
    if not m:
        raise RuntimeError("that model is not on this PC")
    exe = llama_bin()
    if not Path(exe).exists():
        raise RuntimeError("llama-server is not downloaded yet (Settings, Model)")
    procs = model_procs()
    for pr in procs:
        try: pr.terminate()
        except psutil.Error: pass
    if procs:
        psutil.wait_procs(procs, timeout=20)
        time.sleep(1.5)                      # let the graphics card hand its memory back
    LOG_DIR.mkdir(exist_ok=True)
    log = open(LOG_DIR / f"model-{re.sub(r'[^A-Za-z0-9.-]+', '_', mode)[:60]}.log", "w", encoding="utf-8", errors="replace")
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    proc = subprocess.Popen([str(exe), "-m", m["path"], "--alias", m["alias"], "-ngl", "99", *m["args"], "-c", str(m["ctx"]),
                             "--host", "127.0.0.1", "--port", str(MODEL_PORT), "--jinja", "--webui"],
                            stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, creationflags=flags,
                            env=dict(os.environ, LLAMA_API_KEY=MODEL_KEY))
    t0 = time.time()
    while not model_health():
        if proc.poll() is not None:
            raise RuntimeError("the model stopped while loading (details in logs/model-*.log)")
        if time.time() - t0 > 300:
            proc.terminate()
            raise RuntimeError("the model took more than five minutes to load")
        time.sleep(0.5)
    save_state(model_pid=proc.pid)
    return round(time.time() - t0, 1)


def switch_model(mode):
    """Stop whatever is serving and bring up `mode`. If that fails, go back to what was running before."""
    with _SWITCH_LOCK:
        prev = _MODEL.get("prev") or _MODEL["mode"]
        _MODEL.pop("prev", None)
        luke_claude.drop()
        _MODEL.update(mode=mode, status="loading", error="", since=time.time())
        set_mode_config(mode)
        try:
            took = _bring_up(mode)
            _MODEL.update(status="ready", since=time.time(), load_s=took, own=True)
            save_state(mode=mode)
            print(f"model: {mode} ready in {took}s")
        except Exception as e:  # noqa: BLE001
            print(f"model: {mode} failed: {e}", file=sys.stderr)
            if is_local_mode(prev) and prev != mode:
                set_mode_config(prev)
                _MODEL.update(mode=prev, status="loading", error=str(e))
                try:
                    _bring_up(prev)
                    _MODEL.update(status="ready", since=time.time(), own=True)
                    return
                except Exception as e2:  # noqa: BLE001
                    e = e2
            if prev in ("claude", "api") and prev == remote_mode() and not (
                    luke_claude.why_not() if prev == "claude" else luke_providers.why_not(provider())):
                set_mode_config(prev)
                _MODEL.update(mode=prev, status="ready", error=str(e), since=time.time(), own=False)
                return
            _MODEL.update(status="error", error=str(e), since=time.time())


def ensure_model():
    """At start-up: keep a model server that is already running. Otherwise nothing is loaded until a page opens."""
    if pick_startup_mode() in ("claude", "api"):
        set_mode_config(pick_startup_mode())
        _MODEL.update(mode=pick_startup_mode(), status="asleep", since=time.time())
        ours = load_state().get("model_pid")
        for pr in [pr for pr in model_procs() if pr.pid == ours]:
            try:
                pr.terminate()
                print("model: released the local model left running from last time")
            except psutil.Error:
                pass
        print(f"model: Luke starts with {provider() or 'nobody chosen to answer'}; nothing is loaded on this machine")
    elif port_open() and model_health():
        adopt_running()
        print(f"model: using the server already on :{MODEL_PORT} ({CONFIG['model']})")
    else:
        set_mode_config(pick_startup_mode())
        _MODEL.update(mode=CONFIG["mode"], status="asleep", since=time.time())
        print("model: not loaded yet; it loads when Luke is opened")


def stop_model(status):
    """Unload the model and leave it in `status` ('asleep' or 'off')."""
    with _SWITCH_LOCK:
        _MODEL.update(status="stopping")       # so a status poll in the next second does not mistake it for a crash
        luke_claude.drop()
        procs = [] if _MODEL["mode"] in ("claude", "api") else model_procs()      # with a remote provider a local server is someone else's
        for pr in procs:
            try: pr.terminate()
            except psutil.Error: pass
        if procs:
            psutil.wait_procs(procs, timeout=20)
        _MODEL.update(status=status, error="", since=time.time(), own=False)


def page_seen(view="awake"):
    """A Luke page asked for stats. view: 'awake' (in use), 'hidden' (tucked away, microphone off) or 'asleep'.

    Only a window in use loads the model. A hidden one keeps it loaded; a sleeping one counts for nothing.
    """
    if view == "asleep":
        return
    _PAGE["seen"] = time.time()
    if view == "hidden":
        return
    _PAGE["awake"] = time.time()
    if _MODEL["status"] in ("asleep", "down") and not _SWITCH_LOCK.locked():
        mode = pick_startup_mode()
        if mode in ("claude", "api"):
            prev = _MODEL["mode"]
            _MODEL.update(mode=mode, status="loading", error="", since=time.time())
            set_mode_config(mode)
            threading.Thread(target=use_claude, args=(prev,), daemon=True).start()
        elif psutil and Path(llama_bin()).exists() and is_local_mode(mode):
            _MODEL.update(mode=mode, status="loading", error="", since=time.time())
            set_mode_config(mode)
            threading.Thread(target=switch_model, args=(mode,), daemon=True).start()


def model_keeper():
    """Release the model once no page has been open for a while. Only a model this server started is ever released."""
    while True:
        time.sleep(15)
        try:
            if _MODEL["status"] == "ready" and _MODEL.get("own") and time.time() - _PAGE["seen"] > IDLE_RELEASE_S \
                    and time.time() - _MODEL["since"] > IDLE_RELEASE_S:
                print("model: no page open for a while; releasing it")
                stop_model("asleep")
            if _MODEL["mode"] in ("claude", "api") and time.time() - _PAGE["seen"] > 120:
                luke_claude.drop()                 # no window: do not keep a Claude process waiting
                if _MODEL["status"] == "ready" and time.time() - _PAGE["seen"] > IDLE_RELEASE_S:
                    _MODEL.update(status="asleep", since=time.time())
            elif _MODEL["mode"] == "claude" and luke_claude.refresh():
                pass                               # a window is open: the waiting process was renewed before it aged out
        except Exception as e:  # noqa: BLE001
            print("model keeper:", e, file=sys.stderr)


# ---------------------------------------------------------------- asleep and awake
# While no Luke window is in use, the server listens (if switched on) for "Luke, wake up" and then brings his window
# up. "Luke, go to sleep" closes the window and releases the model. See luke_wake.py for what is and is not heard.
_WAKE = {"on": True, "seq": 0, "hold": 0.0}
# Shows Whisper how the name is written. It deliberately does not contain "wake up": with the phrase in the prompt
# Whisper wrote "Luke, wait up" as "Luke, wake up" (4 of 4 voices); without it, 0 of 4, and still 24 of 24 real ones.
WAKE_PROMPT = "Hey Luke. Luke, stop. Luke, what's the status?"
CHIME = UI_DIR / "chime.wav"


def wake_transcribe(audio):
    """Text of one short utterance, plus how unsure the engine was (worst no-speech probability, worst log-probability).

    The wake phrase stays on Whisper base.en with its example prompt: measured on 48 synthesized wake phrases it
    caught 47 with no false wakes, against 29 (no name list) and 43 with one false wake (names favoured) for Parakeet,
    whose weak spot is a lone "Luke" at the start of a short phrase. Parakeet is used only if Whisper is missing.
    """
    if not (WhisperModel and any(m != "parakeet" for m in STT_MODELS)):
        return luke_stt.text(audio), 0.0, 0.0
    with _STT_LOCK:
        segments, info = get_stt().transcribe(audio, language="en", beam_size=1, vad_filter=True,
                                              vad_parameters={"min_silence_duration_ms": 300},
                                              condition_on_previous_text=False, without_timestamps=True,
                                              initial_prompt=WAKE_PROMPT)
        segs = list(segments)
    if not segs or (getattr(info, "duration_after_vad", 1.0) or 0) < 0.3:
        return "", 1.0, -9.0
    return " ".join(x.text.strip() for x in segs), max(x.no_speech_prob for x in segs), min(x.avg_logprob for x in segs)


def wake_should_listen():
    now = time.time()
    return _WAKE["on"] and bool(STT_MODEL) and now > _WAKE["hold"] and now - _PAGE["awake"] > 8 and now - START > 4


def make_chime():
    """A soft two-note chime, written once: the sound that says 'I heard you'."""
    if CHIME.exists():
        return
    rate, out = 22050, []
    for freq, start in ((660.0, 0.0), (990.0, 0.13)):
        n = int(rate * 0.34)
        tone = np.sin(2 * np.pi * freq * np.arange(n) / rate) * np.exp(-np.arange(n) / (rate * 0.11)) * 0.32
        buf = np.zeros(int(rate * (start + 0.34)))
        buf[int(rate * start):int(rate * start) + n] = tone
        out.append(buf)
    mix = np.zeros(max(len(x) for x in out))
    for x in out:
        mix[:len(x)] += x
    with wave.open(str(CHIME), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes((np.clip(mix, -1, 1) * 32767).astype(np.int16).tobytes())


def on_wake():
    """The wake phrase was heard: chime, bring his window up, and let any sleeping page know."""
    _WAKE["seq"] += 1
    _WAKE["hold"] = time.time() + 25          # give the window time to open before listening again
    print("wake: heard the wake phrase")
    try:
        if os.name == "nt":
            import winsound
            winsound.PlaySound(str(CHIME), winsound.SND_FILENAME | winsound.SND_ASYNC)
        else:                                 # macOS: afplay; Linux: PulseAudio/PipeWire's paplay, or ALSA's aplay
            import shutil
            import subprocess
            player = shutil.which("afplay") or shutil.which("paplay") or shutil.which("aplay")
            if player:
                subprocess.Popen([player, str(CHIME)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, close_fds=True)
    except Exception:  # noqa: BLE001
        pass
    try:
        luke_desktop.show()
    except Exception as e:  # noqa: BLE001
        print("wake: could not open the window:", e, file=sys.stderr)


def wake_state():
    st = luke_wake.STATE
    return {"on": _WAKE["on"], "available": bool(st["available"] and STT_MODEL), "listening": st["listening"],
            "error": st["error"], "seq": _WAKE["seq"]}


def go_to_sleep():
    """Close his own window (never a browser tab), release the model, and start listening for the wake phrase again."""
    _PAGE["awake"] = 0.0
    _WAKE["hold"] = time.time() + 2
    closed = 0
    try:
        closed = luke_desktop.close_app_windows()
    except Exception as e:  # noqa: BLE001
        print("sleep: could not close the window:", e, file=sys.stderr)
    if _MODEL["status"] == "ready" and (_MODEL.get("own") or _MODEL["mode"] in ("claude", "api")):
        threading.Thread(target=stop_model, args=("asleep",), daemon=True).start()
    print(f"sleep: window closed={closed}")
    return {"closed": closed > 0, "wake": wake_state()}


# ---------------------------------------------------------------- lasting notes ("remember that ...")
# Kept by luke_learn (2026-12-19): the same file, entries now carry kind / source ("you" | "learned") / from / used.
import luke_learn  # noqa: E402
MEM_FILE = luke_learn.MEM_FILE


def load_notes():
    return luke_learn.load()


def add_note(text):
    return luke_learn.add(text, source="you")[2]


def forget_note(note_id=None, match=None):
    """Remove one note, by id or by the words used to describe it. Returns (removed text or None, remaining notes)."""
    return luke_learn.forget(note_id, match)


# ---------------------------------------------------------------- the "talk now" key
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
    """Summaries are written by Claude only while Luke's mind is Claude and a window of his is in use: not while he is
    asleep, and not for a page that is tucked away or left open in a tab nobody is looking at."""
    return _MODEL["mode"] == "claude" and _MODEL["status"] == "ready" and time.time() - _PAGE["awake"] < 60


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
        pth = Path(snap.get("folder") or folder)
        # The same places luke_files.allow() refuses: asking the user to allow one of them would only fail.
        if luke_files.too_broad(pth) or luke_files.in_secret_dir(pth):
            res.update(reason="off_limits", message="that folder is off limits")
        else:
            res["need_access"] = str(pth)
    return res


# ---------------------------------------------------------------- session events: are the hooks installed?
_HOOKS = {"t": 0.0, "on": False}


def events_state():
    """luke_events.seq_state() plus `hooks`: Luke's entries are in the user's Claude Code settings. Only the settings
    file is looked at (never the stored login), only for Luke's own marker, at most once a minute. The page uses it
    for one line: installed, but no session has reported yet."""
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


# ---------------------------------------------------------------- http
class Handler(BaseHTTPRequestHandler):
    def _cors(self):
        pass  # same-origin only: no cross-origin headers are sent

    # Sent on every answer of this server: no other site may show Luke's pages in a frame (clickjacking), and the page
    # may not change its base address, embed plugins or submit forms anywhere. Scripts (luke_csp.py): a page from ui\
    # may run only Luke's own files and its own inline scripts (by hash); every other answer runs none.
    FRAME_HEADERS = (("X-Frame-Options", "DENY"), ("Content-Security-Policy", luke_csp.NOT_A_PAGE))
    _page_csp = None

    def end_headers(self):
        page, self._page_csp = self._page_csp, None
        for k, v in self.FRAME_HEADERS:
            self.send_header(k, page if page and k == "Content-Security-Policy" else v)
        super().end_headers()

    def _local(self):
        """Accept only requests addressed to this machine and coming from this page. A browser's request made by
        another site (an <img>, a no-cors fetch, a form) carries Sec-Fetch-Site other than same-origin / none and is
        refused for every route (2026-12-19); programs on this PC (curl, the channel program, the hooks) send none."""
        host = (self.headers.get("Host") or "").split(":")[0]
        origin = self.headers.get("Origin")
        ok_origin = origin in (None, f"http://127.0.0.1:{PORT}", f"http://localhost:{PORT}")
        site = self.headers.get("Sec-Fetch-Site")
        ok_site = site is None or site in ("same-origin", "none")
        return host in ("127.0.0.1", "localhost") and ok_origin and ok_site

    def _send(self, code, body, ctype="application/octet-stream", extra=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self._cors(); self.end_headers(); self.wfile.write(body)

    def _json(self, obj):
        self._send(200, json.dumps(obj).encode(), "application/json")

    def do_OPTIONS(self):
        self.send_response(204); self._cors(); self.end_headers()

    def log_message(self, *a):
        pass

    def do_GET(self):
        if not self._local(): return self._send(403, b"forbidden", "text/plain")
        u = urlparse(self.path)
        path, q = u.path, parse_qs(u.query)
        if path == "/health":                         # "ok"; with ?parts=1 the watchdog's view of each part (1.3.1)
            if q.get("parts"):
                import luke_watchdog
                return self._json(luke_watchdog.health())
            return self._send(200, b"ok", "text/plain")
        if path.startswith("/term/"): return luke_term.handle_get(self, path, q)      # sessions inside Luke's window
        if path.startswith("/phonelink/"): return luke_phone.page_get(self, path, q)  # noqa: E701
        if path.startswith("/setup/"): return luke_setup.page_get(self, path, q)      # first-run setup and providers (luke_setup.py)
        if path.startswith("/connect/"): return luke_connect.page_get(self, path, q)  # Settings > Connections (luke_connect.py)
        if path.startswith("/update/"): return luke_update.page_get(self, path, q)    # updates and diagnostics (luke_update.py)
        if path.startswith("/brain/"): return luke_brain.page_get(self, path, q)      # what Luke knows and does (luke_brain.py)  # Settings > Phones (Luke's page only)
        if path.startswith("/phone/") or path == "/phone": return self._send(404, b"", "text/plain")    # the phone API lives on 8755 only
        if ("GET", path) in RELAYED: return relay_to_model(self, "GET")
        if path == "/projects": return self._json({"projects": list_projects()})
        if path == "/fs_check": return self._json(fs_check((q.get("q") or [""])[0][:600]))
        if path == "/fs_lookup":
            text = (q.get("q") or [""])[0][:600]
            fs = fs_check(text)
            try: budget = int((q.get("budget") or ["20000"])[0])
            except ValueError: budget = 20000
            return self._json({"fs": fs, "lookup": luke_files.lookup(text, fs, budget), "allowed": luke_files.allowed()})
        if path == "/access": return self._json({"folders": luke_files.allowed()})
        if path == "/memory": return self._json({"notes": load_notes()})
        if path == "/channels": return self._json({"channels": channels_live()})
        if path == "/project_activity": return self._json(project_activity((q.get("name") or [""])[0][:200]))
        if path == "/session_target": return self._json(session_target((q.get("q") or [""])[0][:400]))
        if path == "/session_started": return self._json(session_started((q.get("tag") or [""])[0][:40]))
        if path == "/channel/poll":
            cid, cwd = (q.get("id") or [""])[0][:64], (q.get("cwd") or [""])[0][:400]
            if not luke_channels.channel_key_ok(self.headers.get("X-Luke-Key")) or self.headers.get("Origin") is not None \
                    or self.client_address[0] not in ("127.0.0.1", "::1"):
                return self._send(403, b"forbidden", "text/plain")      # only the channel program, which holds the key
            if not cid or not cwd: return self._send(400, b"id and cwd are required", "text/plain")
            sock = self.connection

            def alive():
                try:
                    return not (select.select([sock], [], [], 0)[0] and sock.recv(1, socket.MSG_PEEK) == b"")
                except (OSError, ValueError):
                    return False

            acks = [a for a in (q.get("ack") or [""])[0].split(",") if a][:50]
            got = channel_poll(cid, cwd, (q.get("pid") or [""])[0][:12], acks, alive, (q.get("tag") or [""])[0][:40])
            if got is None:
                return                                  # the session went away while we were waiting
            try:
                return self._json(got)
            except OSError:
                return
        if path == "/briefing": return self._json(briefing((q.get("hours") or ["16"])[0]))
        if path == "/board": return self._json(luke_projects.board(_hours(q, 24), board_may_use_claude()))      # never waits for Claude
        if path == "/needs_you": return self._json({"needs_you": luke_projects.needs_you(_hours(q, 24), board_may_use_claude())})
        if path == "/project_look": return self._json(project_look((q.get("name") or [""])[0][:400]))
        if path == "/vocab": return self._json(vocab_state())
        if path == "/session_events": return self._json(luke_events.table_state())      # what the sessions themselves have reported
        if path == "/voice_check":
            if not luke_tune: return self._send(404, b"not found", "text/plain")
            try:
                run = (q.get("run") or [""])[0][:40]
                return self._json(tune_result(run) if run else tune_state())
            except Exception as e:  # noqa: BLE001
                print("voice check:", e, file=sys.stderr)
                return self._json({"ok": False, "state": "error", "error": "the voice check could not be read"})
        if path == "/session_detail": return self._json(session_detail((q.get("id") or [""])[0]))
        if path == "/config":
            return self._json(refresh_config())
        if path == "/stats":
            if self.headers.get("Referer"): page_seen((q.get("v") or ["awake"])[0])      # a browser page is asking, not a script
            st = read_stats()
            try: st["phone"] = luke_phone.stats_part()
            except Exception: pass  # noqa: BLE001,E701
            return self._json(st)
        if path == "/sessions": return self._json(read_sessions())
        if path == "/voices":
            return self._json({"voices": sorted(p.stem for p in MODELS.glob("*.onnx")) + luke_voice.names(), "default": DEFAULT_VOICE,
                               "speech": speech_state()})
        rel = "index.html" if path in ("/", "") else path.lstrip("/")
        fp = (UI_DIR / rel).resolve()
        if not fp.is_relative_to(UI_DIR.resolve()) or not fp.is_file():       # not a string prefix: "ui-old" is not "ui"
            return self._send(404, b"not found", "text/plain")
        body = fp.read_bytes()
        if fp.suffix == ".html":
            self._page_csp = luke_csp.for_page(body)        # this page's own inline scripts, and nothing injected
        self._send(200, body, MIME.get(fp.suffix, "application/octet-stream"))

    def _client_error(self):
        """POST /client_error: an error in Luke's own page (00-errors.js), written to this log. Small, local, plain text."""
        try:
            n = int(self.headers.get("Content-Length", 0))
            d = json.loads(self.rfile.read(n) if 0 < n <= 4000 else b"{}")
            clip = lambda x, k: " ".join(str(x or "").split())[:k]  # noqa: E731
            print(f"page {clip(d.get('kind'), 10)}: {clip(d.get('msg'), 300)} at {clip(d.get('src'), 80)}:{int(d.get('line') or 0)}"
                  f":{int(d.get('col') or 0)} | {clip(d.get('stack'), 600)}", file=sys.stderr)
        except (ValueError, TypeError):
            pass
        return self._send(204, b"", "text/plain")

    def _session_exit(self):
        """The launcher of a window Luke opened, saying Claude Code has ended there. This machine only, never a web
        page; the answer is always empty."""
        code = 204
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if not self._local() or self.client_address[0] not in ("127.0.0.1", "::1") or self.headers.get("Origin") is not None or n > 400:
                code = 403
                self.close_connection = True
            elif n > 0:
                data = json.loads(self.rfile.read(n) or b"{}")
                if isinstance(data, dict):
                    session_exit(str(data.get("tag") or "")[:40], data.get("code"), data.get("secs"))
        except Exception as e:  # noqa: BLE001
            print(f"session exit: {type(e).__name__}: {e}")
        try:
            self.send_response(code)
            self.send_header("Content-Length", "0")
            self.end_headers()
        except OSError:
            pass

    def _session_event(self):
        """A Claude Code session saying what it is doing (luke_events; the hooks install_session_events.ps1 adds).
        Only from this machine and never from a web page. The answer is always empty: a hook must be handed nothing
        it could act on. Nothing here can fail loudly."""
        code = 204
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if not self._local() or self.client_address[0] not in ("127.0.0.1", "::1") or self.headers.get("Origin") is not None:
                code = 403
                self.close_connection = True
            elif not luke_events.key_ok(self.headers.get("X-Luke-Key")):
                code = 403
                luke_events.STATS["bad"] += 1
                self.close_connection = True
            elif n > 0:
                raw = self.rfile.read(min(n, luke_events.MAX_BODY + 1))
                left = n - len(raw)
                if left > 8_000_000:
                    self.close_connection = True               # not worth reading: the first part has what is needed
                else:
                    while left > 0:
                        chunk = self.rfile.read(min(left, 65536))
                        if not chunk:
                            break
                        left -= len(chunk)
                ev = luke_events.parse(raw)
                luke_timeline.from_event(ev, luke_events.note(ev))
        except Exception as e:  # noqa: BLE001
            print(f"session event: {type(e).__name__}: {e}")
            self.close_connection = True
        try:
            self.send_response(code)
            self.send_header("Content-Length", "0")
            self.end_headers()
        except OSError:
            pass

    def do_POST(self):
        if self.path.split("?", 1)[0] == "/session_event": return self._session_event()
        if self.path.split("?", 1)[0] == "/session_exit": return self._session_exit()
        if not self._local(): return self._send(403, b"forbidden", "text/plain")
        if self.path.split("?", 1)[0].startswith("/term/"): return luke_term.handle_post(self, self.path.split("?", 1)[0])
        if self.path.split("?", 1)[0].startswith("/phonelink/"): return luke_phone.page_post(self, self.path.split("?", 1)[0])
        if self.path.split("?", 1)[0].startswith("/brain/"): return luke_brain.page_post(self, self.path.split("?", 1)[0])
        if self.path.split("?", 1)[0].startswith("/setup/"): return luke_setup.page_post(self, self.path.split("?", 1)[0])
        if self.path.split("?", 1)[0].startswith("/connect/"): return luke_connect.page_post(self, self.path.split("?", 1)[0])
        if self.path.split("?", 1)[0].startswith("/update/"): return luke_update.page_post(self, self.path.split("?", 1)[0])
        if self.path.split("?", 1)[0] in ("/v1/chat/completions", "/speak", "/transcribe") or self.path.startswith("/voice_check"):
            luke_update.touch()                       # someone is using Luke: no update is installed for five minutes
        if self.path.split("?", 1)[0].startswith("/phone/"): return self._send(404, b"", "text/plain")
        if ("POST", self.path.split("?", 1)[0]) in RELAYED: return relay_to_model(self, "POST")
        if self.path.split("?", 1)[0] == "/client_error": return self._client_error()
        if self.path.split("?", 1)[0] == "/transcribe":
            try:
                n = int(self.headers.get("Content-Length", 0))
                if not STT_MODEL:
                    return self._send(503, b"local speech-to-text is not installed", "text/plain")
                if n <= 44 or n > 2_000_000:   # at most about a minute of audio
                    return self._send(400, b"bad audio length", "text/plain")
                want = (parse_qs(urlparse(self.path).query).get("m") or [None])[0]
                return self._json(transcribe(self.rfile.read(n), want))
            except Exception as e:  # noqa: BLE001
                return self._send(500, f"transcribe error: {e}".encode(), "text/plain")
        if self.path.split("?", 1)[0].startswith("/voice_check"):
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
                if n > 60000:
                    self.close_connection = True
                    return self._send(413, b"too large", "text/plain")
                data = json.loads(self.rfile.read(n) or b"{}") if n > 0 else {}
                if what == "start":
                    busy = [k for k, j in _TUNE["jobs"].items() if j["state"] == "working"]
                    return self._json({"ok": True, "run": luke_tune.new_run(keep=busy)})
                if what == "finish": return self._json(tune_finish(data))
                if what == "delete": return self._json(tune_delete(data))
                return self._send(404, b"not found", "text/plain")
            except Exception as e:  # noqa: BLE001
                print(f"voice check: {type(e).__name__}: {e}")
                return self._json({"ok": False, "error": "the voice check could not do that"})
        if self.path.split("?", 1)[0] == "/model":
            try:
                n = int(self.headers.get("Content-Length", 0))
                mode = str(json.loads(self.rfile.read(n) or b"{}").get("mode") or "")
                mode = mode if mode.startswith("local:") else mode.lower()
            except ValueError:
                mode = ""
            if mode == "off":
                threading.Thread(target=stop_model, args=("off",), daemon=True).start()
                _MODEL.update(status="stopping", error="", since=time.time())
                return self._json(model_state())
            if mode == "claude" and luke_claude.available():
                if _MODEL["status"] != "loading" and not (_MODEL["mode"] == "claude" and _MODEL["status"] == "ready"):
                    prev = _MODEL["mode"]
                    _MODEL.update(mode="claude", status="loading", error="", since=time.time())
                    set_mode_config("claude")
                    threading.Thread(target=use_claude, args=(prev,), daemon=True).start()
                return self._json(model_state())
            if mode == "api" and remote_mode() == "api":
                if _MODEL["status"] != "loading" and not (_MODEL["mode"] == "api" and _MODEL["status"] == "ready"):
                    prev = _MODEL["mode"]
                    _MODEL.update(mode="api", status="loading", error="", since=time.time())
                    set_mode_config("api")
                    threading.Thread(target=use_claude, args=(prev,), daemon=True).start()
                return self._json(model_state())
            if mode.startswith("local:"):
                mode = "local:" + mode[6:]
            if not is_local_mode(mode) or claude_only() or (mode in MODES and not LOCAL_MODELS_ENV and mode != local_mode()):
                return self._send(400, b"unknown mode", "text/plain")
            busy = _MODEL["status"] == "loading"
            same = _MODEL["mode"] == mode and _MODEL["status"] == "ready" and model_health()
            if not busy and not same:
                _MODEL["prev"] = _MODEL["mode"]                                           # what to go back to if this one will not load
                _MODEL.update(mode=mode, status="loading", error="", since=time.time())   # visible at once, before the thread starts
                set_mode_config(mode)
                threading.Thread(target=switch_model, args=(mode,), daemon=True).start()
            return self._json(model_state())
        if self.path.split("?", 1)[0] == "/sleep":
            return self._json(go_to_sleep())
        if self.path.split("?", 1)[0] == "/wake_listen":
            try:
                n = int(self.headers.get("Content-Length", 0))
                on = bool(json.loads(self.rfile.read(n) or b"{}").get("on")) if n <= 200 else True
            except ValueError:
                on = True
            _WAKE["on"] = on
            save_state(wake_listen=on)
            return self._json(wake_state())
        if self.path.split("?", 1)[0] == "/session_start":
            try:
                n = int(self.headers.get("Content-Length", 0))
                data = json.loads(self.rfile.read(n) or b"{}") if n <= 4000 else {}
            except ValueError:
                data = {}
            ok, detail = session_start(data.get("folder") or "", bool(data.get("resume")), str(data.get("session") or ""),
                                       data.get("fresh") if isinstance(data.get("fresh"), bool) else None, bool(data.get("dry")),
                                       bool(data.get("context")), data.get("fork_ok") is True)
            if not ok:
                return self._json({"ok": False, "folder": None, "message": detail})
            return self._json(dict(detail, ok=True, message=None))
        if self.path.split("?", 1)[0] == "/session_send":
            try:
                n = int(self.headers.get("Content-Length", 0))
                data = json.loads(self.rfile.read(n) or b"{}") if n <= 8000 else {}
            except ValueError:
                data = {}
            with luke_timeline.acting("pc", str(data.get("said") or "")[:600]):     # the record (1.3): the page's tell, in his words
                ok, detail = session_send(str(data.get("to") or ""), data.get("text"))
            return self._json({"ok": ok, "name": detail if ok else None, "message": None if ok else detail})
        if self.path.split("?", 1)[0] == "/vocab":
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
            try:
                n = int(self.headers.get("Content-Length", 0))
                data = json.loads(self.rfile.read(n) or b"{}") if n <= 4000 else {}
            except ValueError:
                data = {}
            if self.path.startswith("/memory"):
                if data.get("forget") or data.get("forget_match"):
                    removed, notes = forget_note(data.get("forget"), data.get("forget_match"))
                    return self._json({"removed": removed, "notes": notes})
                return self._json({"notes": add_note(data.get("text") or "")})
            path = str(data.get("path") or "")[:400]
            if data.get("allow") is False:
                luke_files.revoke(path)
                return self._json({"ok": True, "folders": luke_files.allowed()})
            ok, msg = luke_files.allow(path)
            return self._json({"ok": ok, "message": msg, "folders": luke_files.allowed()})
        if self.path.split("?", 1)[0] == "/speak_cancel":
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
            audio = synth_wav(text, voice, rate, alive, said, first=data.get("first") is True)
            if not audio:
                if alive is not None:
                    return self._send(204, b"", "text/plain")          # abandoned, or nothing in it to say: no audio
                audio = _silent_wav()                                  # an older page expects a WAV whatever happens
            self._send(200, audio, "audio/wav", {"X-Luke-Spoken": urllib.parse.quote(said[:900]),
                                                 "X-Luke-Synth-Ms": str(round((time.time() - t) * 1000))})
        except ConnectionError:
            return                       # the page dropped this request (an interruption, a new turn): nobody is there to answer
        except Exception as e:  # noqa: BLE001
            try:
                self._send(500, f"tts error: {e}".encode(), "text/plain")
            except ConnectionError:
                pass


class QuietServer(ThreadingHTTPServer):
    """A window that drops a request (it aborts its /speak requests on every interruption) is not worth a traceback."""
    request_queue_size = 128             # the default 5 filled when several pages loaded at once: Windows refused the rest
    # On Windows SO_REUSEADDR lets a second Luke take the port of one that is running (1.3.1 audit, C3). Elsewhere it does
    # not, and a quick restart needs it.
    allow_reuse_address = os.name != "nt"

    def handle_error(self, request, client_address):
        if isinstance(sys.exc_info()[1], ConnectionError):
            return
        super().handle_error(request, client_address)


def take_port():
    """The page's port, before anything is loaded, opened or started: a second start of Luke must end here, not after its
    reminders, its copy of the list and its microphone have begun (1.3.1 audit, C3). Connections wait until main() is
    ready to answer them."""
    try:
        return QuietServer(("127.0.0.1", PORT), Handler)
    except OSError as e:
        if e.errno not in (errno.EADDRINUSE, errno.EACCES) and getattr(e, "winerror", 0) not in (10048, 10013):
            raise
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=2) as r:
            up = r.read(20).strip() == b"ok"
    except Exception:  # noqa: BLE001
        up = False
    print(f"{NAME} is already running on port {PORT}; this second start ends here." if up else
          f"Port {PORT} is already in use: {NAME} may still be starting, or another program holds it. This start ends here.")
    raise SystemExit(0)


def main():
    global IDLE_RELEASE_S
    try: IDLE_RELEASE_S = max(30, int(load_state().get("release_after_s") or IDLE_RELEASE_S))   # optional override in luke_state.json
    except (TypeError, ValueError): pass
    # started without a console (pythonw), or in the background by luke_ctl.py on Linux and macOS: keep a log instead
    if sys.stdout is None or sys.stderr is None or os.environ.get("LUKE_LOG_FILE") == "1":
        LOG_DIR.mkdir(exist_ok=True)
        sys.stdout = sys.stderr = open(LOG_DIR / "luke-server.log", "a", encoding="utf-8", buffering=1)
        srv = take_port()
        print(f"--- started {time.strftime('%Y-%m-%d %H:%M:%S')}")
    else:
        srv = take_port()
    if psutil is None: print("WARNING: psutil missing — run with server-venv.", file=sys.stderr)
    if PiperVoice is None: print("WARNING: piper-tts missing — voice disabled.", file=sys.stderr)
    if psutil: psutil.cpu_percent(interval=None)
    if PiperVoice:
        try: get_voice(DEFAULT_VOICE); print(f"voice preloaded: {DEFAULT_VOICE}")
        except Exception as e: print(f"voice preload failed: {e}", file=sys.stderr)
    if luke_voice.available():
        threading.Thread(target=luke_voice.prepare, daemon=True).start()     # misaki (Kokoro's text-to-sounds step); the lexicon is used if it fails
    print("speech text: " + ("numbers, units, paths and names are worded by luke_say" if luke_say else "spoken as written (luke_say missing)"))
    threading.Thread(target=dir_index, daemon=True).start()
    try:                                      # the chosen provider (luke_prefs) before the model is chosen from it
        luke_prefs.enable(HERE / "luke_prefs.json", legacy_marker=HERE / "luke_state.json")
        luke_setup.enable(sys.modules[__name__])
    except Exception as e: print(f"setup: {type(e).__name__}: {e}", file=sys.stderr)  # noqa: BLE001,E701
    apply_provider_config()
    print(f"provider: {provider() or 'nobody chosen (the settings file could not be read)'}")
    threading.Thread(target=ensure_model, daemon=True).start()
    threading.Thread(target=model_keeper, daemon=True).start()
    _WAKE["on"] = bool(load_state().get("wake_listen", True))
    try: make_chime()
    except Exception as e: print("chime:", e, file=sys.stderr)  # noqa: BLE001,E701
    luke_wake.start(wake_transcribe, wake_should_listen, on_wake)
    print("wake phrase: " + ("listening when no window is in use" if _WAKE["on"] and luke_wake.STATE["available"] else
                             "off" if luke_wake.STATE["available"] else "unavailable: " + luke_wake.STATE["error"]))
    try:
        (HERE / "channel" / "luke.mcp.json").write_text(json.dumps({"mcpServers": {"luke": {"command": "node", "args": [str(HERE / "channel" / "luke_channel.mjs")]}}}, indent=2), encoding="utf-8")
    except OSError:
        pass
    luke_desktop.start_hotkey(load_state().get("hotkey") or "ctrl+alt+l")
    CONFIG["desktop"] = luke_desktop.STATUS
    print(f"hotkey: {luke_desktop.STATUS['hotkey']} " + ("ready" if luke_desktop.STATUS["ok"] else "unavailable: " + luke_desktop.STATUS["error"]))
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
    if STT_MODEL == "parakeet":
        threading.Thread(target=lambda: luke_stt.text(np.zeros(8000, dtype=np.float32)), daemon=True).start()     # load it now, not on the first word
        if WhisperModel and any(m != "parakeet" for m in STT_MODELS):
            threading.Thread(target=get_stt, daemon=True).start()       # the wake listener's engine, ready before it is needed
        print("voice input: Parakeet on this machine (private)")
    elif WhisperModel and STT_MODEL:
        threading.Thread(target=get_stt, daemon=True).start()
        print(f"voice input: Whisper {STT_MODEL} on this machine (private)")
    try:                                      # what the sessions last reported, kept across a restart of Luke
        luke_events.make_key(HERE / "luke_events.key")
        luke_channels.make_channel_key()      # channel/luke_channel.key, read by channel/luke_channel.mjs
        n = luke_events.keep_in(HERE / "luke_events_state.json")
        if n: print(f"session events: {n} sessions taken back from before the restart")
    except Exception as e: print(f"session events: not kept ({type(e).__name__}: {e})", file=sys.stderr)  # noqa: BLE001,E701
    try:                                      # 1.3.1: pasted calendar links leave luke_connections.json for the credential store
        n = luke_connect.migrate_links()
        if n: print(f"connections: {n} calendar link(s) moved to the credential store")
    except Exception as e: print(f"connections: calendar links not moved ({type(e).__name__})", file=sys.stderr)  # noqa: BLE001,E701
    luke_term.SRV, luke_term.PORT = sys.modules[__name__], PORT
    luke_term.start_watch()                  # the session host's state, if it is running (it is started when needed)
    try:                                      # always-allow counts; chained instructions still waiting from before a restart
        import luke_rules
        import luke_triggers
        luke_rules.enable(HERE / "luke_rules.json")
        try:                                  # the record (1.3): the action ledger and what left this PC, in logs/
            luke_timeline.enable(HERE / "logs" / "timeline.jsonl")
            import luke_egress
            luke_egress.enable(HERE / "logs" / "egress.jsonl")
        except Exception as e: print(f"record: off ({type(e).__name__}: {e})", file=sys.stderr)  # noqa: BLE001,E701
        luke_prefs.enable(HERE / "luke_prefs.json", legacy_marker=HERE / "luke_state.json")    # an older install keeps what it had
        luke_triggers.enable(HERE / "luke_triggers.json")
        try:                                  # the list and reminders (1.3)
            import luke_tasks
            luke_tasks.enable(HERE / "luke_tasks.json")
            import luke_today                 # the Today page and the brief at a set time (1.3)
            luke_today.enable(HERE / "luke_today.json")
            import luke_care                  # 1.3.1: the once-a-day care card's day (unpushed, uncommitted, disk)
            luke_care.enable(HERE / "luke_care.json")
            import luke_workbench             # workbench jobs (1.3): copies of your files, worked on in a folder of Luke's own
            luke_workbench.enable(HERE / "luke_workbench.json")
        except Exception as e: print(f"reminders: off ({type(e).__name__}: {e})", file=sys.stderr)  # noqa: BLE001,E701
        import luke_memory                    # speech models unused for 15 minutes are let go (never the ones in use)
        luke_memory.manage("piper", _VOICES)
        luke_memory.manage("whisper", _STT)
        luke_memory.manage("kokoro", luke_voice._TTS)
        luke_memory.start()
        if luke_triggers.waiting(): print(f"waiting to act: {len(luke_triggers.waiting())} instruction(s) kept from before")
    except Exception as e: print(f"chained instructions: off ({type(e).__name__}: {e})", file=sys.stderr)  # noqa: BLE001,E701
    print("sessions in Luke's window: " + ("ready (session host on 127.0.0.1:%d)" % luke_term.HOST_PORT if CONFIG["sessionsHosted"] else "off"))
    try:
        luke_learn.enable(HERE / "luke_learn_state.json")      # Luke learns from what you say (luke_learn.py)
        luke_learn.start()
    except Exception as e: print(f"learning: off ({type(e).__name__}: {e})", file=sys.stderr)  # noqa: BLE001,E701
    try:
        import luke_newproj                                    # 1.2.0: "Where new projects go" (phone folder browser)
        luke_newproj.register()
    except Exception as e: print(f"new projects from the phone: off ({type(e).__name__}: {e})", file=sys.stderr)  # noqa: BLE001,E701
    try: luke_update.start(sys.modules[__name__])  # updates: checked every six hours, installed when he is idle
    except Exception as e: print(f"updates: off ({type(e).__name__}: {e})", file=sys.stderr)  # noqa: BLE001,E701
    try: luke_phone.start(sys.modules[__name__])   # the phone API on 127.0.0.1:8755 (publish with tailscale serve)
    except Exception as e: print(f"phone: did not start ({type(e).__name__}: {e})", file=sys.stderr)  # noqa: BLE001,E701
    try:                                      # what came due while Luke was off is said once (after the phone, for its feed)
        import luke_tasks
        import luke_triggers
        luke_tasks.catch_up()
        luke_triggers.catch_up()
        luke_triggers.start()
    except Exception as e: print(f"reminders: catch-up failed ({type(e).__name__}: {e})", file=sys.stderr)  # noqa: BLE001,E701
    try:                                      # 1.3.1: parts that stop silently are started again (luke_watchdog, /health?parts=1)
        import luke_watchdog
        luke_watchdog.standard(sys.modules[__name__])
        luke_watchdog.start()
    except Exception as e: print(f"watchdog: off ({type(e).__name__}: {e})", file=sys.stderr)  # noqa: BLE001,E701
    if claude_only():
        print(f"{NAME} HUD:  http://127.0.0.1:{PORT}")
    else:
        print(f"{NAME} HUD:  http://127.0.0.1:{PORT}  | model server on :{MODEL_PORT}, password in {KEY_FILE.name}")
    try: srv.serve_forever()
    except KeyboardInterrupt: srv.shutdown()


if __name__ == "__main__":
    main()
