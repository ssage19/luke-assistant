"""Is Luke healthy on this PC? One command that looks at everything he depends on and says what to do about anything
that is not right (2026-12-17).

    python interface/doctor.py            the report (python3 on Linux and macOS)
    python interface/doctor.py --verify   also compare every model file with its checksum (reads ~1.2 GB)
    python interface/doctor.py --json     the same as JSON (for scripts)
    python interface/doctor.py --report   Markdown for a bug report: the same checks, the update state and the last log
                                          lines, with your home folder, user and computer names, the name in your
                                          profile, project names and folders, emails, IP addresses and tailnet names
                                          replaced by <…> (Settings > Advanced > Copy Diagnostics runs this)

Read-only: it starts nothing, changes nothing and sends nothing anywhere. It does not ask Luke's server for /stats (that
would count as a window in use); it only fetches his page to see that he answers. Standard library only, so it runs
with any Python 3.9+, including when the server's own environment is broken. Exit status 1 when anything FAILs.
"""
import argparse
import json
import os
import re
import shlex
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import luke_platform as P  # noqa: E402  (what differs between Windows, Linux and macOS)
import setup as S  # noqa: E402  (models, checksums, profile lookup: one list for setup and doctor)

PORTS = {8750: "Luke's page and server", 8751: "the session host", 8755: "the phone API"}
IMPORTS = ["numpy", "psutil", "sherpa_onnx", "faster_whisper", "piper", "soundfile", "winpty" if P.WINDOWS else "ptyprocess",
           "pyte", "cryptography", "misaki", "phonemizer", "espeakng_loader"]
NOWIN = P.NO_WINDOW                                  # CREATE_NO_WINDOW on Windows, 0 elsewhere
WIN = P.WINDOWS
SETUP = "py -3.11 interface\\setup.py" if WIN else "python3.11 interface/setup.py"
START = "interface\\luke.ps1 (or the desktop shortcut)" if WIN else "interface/luke.sh"
STOP = "interface\\stop_luke.ps1" if WIN else "interface/luke.sh stop"
EVENTS_INSTALLER = "interface\\install_session_events.ps1" if WIN else "python3 interface/install_session_events.py"
GUARD_INSTALLER = ("py interface\\install_away_guard.py" if WIN else
                   "interface/server-venv/bin/python interface/install_away_guard.py")


def ipath(*parts):
    """A path under interface/, written the way this system writes paths."""
    sep = "\\" if WIN else "/"
    return sep.join(("interface",) + parts)


def who_holds(port):
    return f"netstat -ano | findstr :{port}" if WIN else f"lsof -nP -iTCP:{port} -sTCP:LISTEN"


class Report:
    def __init__(self):
        self.rows = []

    def add(self, level, what, detail="", fix=""):
        self.rows.append({"level": level, "what": what, "detail": detail, "fix": fix})

    def ok(self, what, detail=""):
        self.add("ok", what, detail)

    def warn(self, what, detail="", fix=""):
        self.add("warn", what, detail, fix)

    def fail(self, what, detail="", fix=""):
        self.add("FAIL", what, detail, fix)

    def info(self, what, detail=""):
        self.add("info", what, detail)


def run(cmd, timeout=30):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, creationflags=NOWIN,
                           encoding="utf-8", errors="replace")
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except (OSError, subprocess.TimeoutExpired) as e:
        return -1, f"{type(e).__name__}: {e}"


# ---------------------------------------------------------------- the checks
def check_python(r):
    vpy = S.venv_python()
    if not vpy.exists():
        r.fail("Python environment", f"{vpy} is missing", SETUP)
        return False
    cfg = S.VENV / "pyvenv.cfg"
    home = ""
    try:
        m = re.search(r"(?m)^home\s*=\s*(.+)$", cfg.read_text(encoding="utf-8"))
        home = m.group(1).strip() if m else ""
    except OSError:
        pass
    if home and not Path(home).exists():
        r.fail("Python environment", f"it was made from {home}, which is gone (Python was moved or uninstalled)",
               f"delete {ipath('server-venv')}, then: {SETUP}")
        return False
    code, out = run([str(vpy), "-c", "import importlib,sys\n" + "".join(
        f"\ntry:\n importlib.import_module({m!r})\nexcept Exception as e:\n print('MISSING', {m!r}, type(e).__name__)" for m in IMPORTS)
        + "\nprint('PY', sys.version.split()[0])"], timeout=120)
    missing = re.findall(r"MISSING (\S+) (\S+)", out)
    ver = (re.search(r"PY (\S+)", out) or [None, "?"])[1]
    if code != 0 and not missing:
        r.fail("Python environment", f"its Python does not run ({out.strip()[-200:]})", SETUP)
        return False
    if missing:
        r.fail("Python packages", ", ".join(f"{m} ({e})" for m, e in missing), SETUP)
        return False
    r.ok("Python environment", f"server-venv, Python {ver}, {len(IMPORTS)} key packages load")
    return True


def check_models(r, deep):
    for m in S.MODELS:
        st = S.state_of(m, HERE, deep=deep)
        name = m["what"].split(":")[0]
        if st == "ok":
            r.ok(f"model: {name}", "checksums match" if deep else "present, sizes right")
        elif m.get("extra"):
            if st == "wrong":
                r.warn(f"model: {name}", "an optional voice's files are not the expected ones", SETUP + " --all-voices")
        else:
            r.fail(f"model: {name}", "missing" if st == "missing" else "files differ from the published ones",
                   SETUP)


def check_profile(r):
    p = S.find_profile()
    if not p:
        r.warn("your profile", "no '* Assistant Profile.md' found: Luke will call you \"sir\"", SETUP + " (it asks your name)")
        return
    try:
        text = p.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        r.fail("your profile", f"{p.name} cannot be read ({type(e).__name__})", "save it as UTF-8 text")
        return
    r.ok("your profile", p.name + ("" if re.search(r"(?i)address", text) else " (it says nothing about how to address you)"))


def _provider():
    try:
        d = json.loads((HERE / "luke_prefs.json").read_text(encoding="utf-8"))
        return d.get("provider") or "claude_code"
    except (OSError, ValueError, AttributeError):
        return "claude_code"


CLAUDE_FIX = ("install it with Anthropic's installer (" + ("irm https://claude.ai/install.ps1 | iex" if WIN else
              "curl -fsSL https://claude.ai/install.sh | bash") + "), or from Luke's Settings > Model")


def check_tools(r):
    v = S.tool_version("claude")
    if not v and (Path.home() / ".local" / "bin" / ("claude.exe" if WIN else "claude")).is_file():
        v = "in ~/.local/bin (not on PATH)"
    if not v and _provider() not in ("claude_code", "anthropic_api"):
        r.warn("Claude Code", "not installed: Luke answers with another provider, but the sessions he manages are Claude Code's",
               CLAUDE_FIX)
    elif not v:
        r.fail("Claude Code", "the `claude` program is not on PATH: Luke cannot answer", CLAUDE_FIX)
    else:
        r.ok("Claude Code", v)
    n = S.tool_version("node")
    if not n:
        r.warn("Node.js", "not found: sessions opened in a window (not Luke's own pane) cannot link to him", "install Node.js 20 or newer")
    else:
        r.ok("Node.js", n)


def _listening(port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.4):
            return True
    except OSError:
        return False


def luke_answers():
    """Fetch the page (never /stats). -> True when what answers on 8750 is Luke."""
    try:
        req = urllib.request.Request("http://127.0.0.1:8750/", headers={"User-Agent": "luke-doctor/1"})
        with urllib.request.urlopen(req, timeout=3) as resp:
            head = resp.read(4096).decode("utf-8", "replace")
        return "LUKE" in head
    except Exception:  # noqa: BLE001
        return False


def check_running(r):
    up = luke_answers()
    if up:
        r.ok("Luke is running", "http://127.0.0.1:8750")
    elif _listening(8750):
        r.fail("port 8750", "another program holds Luke's port", "close it, or find it with: " + who_holds(8750))
    else:
        r.info("Luke is not running", "start him with " + START)
    for port, what in PORTS.items():
        if port == 8750:
            continue
        if _listening(port) and not up:
            r.warn(f"port {port}", f"{what}'s port is taken while Luke is down", who_holds(port))
    return up


def check_log(r):
    log = HERE / "logs" / "luke-server.log"
    try:
        text = log.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return
    last = text.rfind("--- started ")
    since = text[last:] if last >= 0 else text
    when = since[len("--- started "):len("--- started ") + 19] if last >= 0 else "the start of the log"
    tb = since.count("Traceback (most recent call last)")
    benign = len(re.findall(r"ConnectionAbortedError|ConnectionResetError|BrokenPipeError", since))
    if tb > benign:
        r.warn("server log", f"{tb} errors since {when} (of which {benign} were a window closing mid-reply)",
               f"look in {ipath('logs', 'luke-server.log')}, or attach it to a bug report")
    else:
        r.ok("server log", f"no errors since {when}")


def _settings():
    p = Path.home() / ".claude" / "settings.json"
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        return None


def hook_commands(settings, mark):
    """Every command string of a hook entry whose command or arguments hold `mark`."""
    out = []
    for groups in ((settings or {}).get("hooks") or {}).values():
        for g in groups if isinstance(groups, list) else []:
            for h in (g or {}).get("hooks") or []:
                if not isinstance(h, dict):
                    continue
                line = " ".join([str(h.get("command") or "")] + [str(a) for a in h.get("args") or []])
                if mark in line:
                    out.append(line)
    return out


def paths_in(line):
    """Paths of programs and scripts named in a hook command line: Windows paths (C:\\...\\x.exe, ...\\x.py) and, for the
    entries written on Linux and macOS (/bin/sh -c "'/usr/bin/python3' -I -S -B '/.../luke_hook.py' ..."), every
    absolute POSIX path that is a word of its own (quoted or not; /dev/null and the URL's path are not)."""
    win = re.findall(r"[A-Za-z]:\\[^\"<>|*?\r\n]*?\.(?:exe|py)\b", line)
    if win:
        return win
    try:
        words = shlex.split(line)
    except ValueError:
        words = line.split()
    return [w for w in words if w.startswith("/") and not w.startswith("/dev/")]


def check_hooks(r):
    st = _settings()
    if st is None:
        r.fail("Claude Code settings", "~/.claude/settings.json is not valid JSON: Claude Code ignores it too", "fix the file by hand")
        return
    for mark, what, installer in (("LUKE-session-events", "session events (the board hears from sessions)", EVENTS_INSTALLER),
                                  ("luke_guard.py", "the away guard", GUARD_INSTALLER)):
        lines = hook_commands(st, mark)
        if not lines:
            r.info(f"hooks: {what}", f"not installed ({installer} installs them)")
            continue
        bad = sorted({p for ln in lines for p in paths_in(ln) if not Path(p).exists()})
        other = sorted({p for ln in lines for p in paths_in(ln) if p.lower().endswith(".py") and Path(p).resolve().parent != HERE})
        if bad:
            r.fail(f"hooks: {what}", "they run something that is gone: " + ", ".join(bad) + " (they fail silently)",
                   f"run {installer} again")
        elif other:
            r.warn(f"hooks: {what}", "they run a copy of Luke in another folder: " + ", ".join(other), f"run {installer} again from this folder")
        else:
            r.ok(f"hooks: {what}", f"{len(lines)} {'entry' if len(lines) == 1 else 'entries'}")
    key = HERE / "luke_events.key"
    if hook_commands(st, "LUKE-session-events") and luke_answers() and not key.exists():
        r.warn("session events key", "Luke was started before this version: the key on session events is not on yet",
               f"restart Luke ({STOP}, then start him)")


def check_page(r):
    try:
        sys.path.insert(0, str(HERE / "ui"))
        import build_page
        fresh = build_page.build()
        now = (HERE / "ui" / "index.html").read_bytes()
    except Exception as e:  # noqa: BLE001
        r.warn("page", f"could not be checked ({type(e).__name__})")
        return
    if fresh == now:
        r.ok("page", "index.html matches its sources")
    else:
        r.fail("page", f"index.html is out of date with {ipath('ui', 'src')}", "python " + ipath("ui", "build_page.py"))


def check_phone(r):
    try:
        d = json.loads((HERE / "luke_phone.json").read_text(encoding="utf-8-sig"))
        n = len([x for x in d.get("devices") or [] if isinstance(x, dict)])
    except (OSError, ValueError, AttributeError):
        n = 0
    if not n:
        r.info("phone", "none paired")
        return
    ts = shutil.which("tailscale") or next((c for c in TAILSCALE if Path(c).exists()), "")
    if not ts:
        r.fail("phone", f"{n} paired, but Tailscale is not installed: the phone cannot reach this PC", "install Tailscale (tailscale.com/download)")
        return
    code, out = run([ts, "serve", "status"], timeout=15)
    if "127.0.0.1:8755" in out:
        r.ok("phone", f"{n} paired; tailscale serve publishes the phone API")
    else:
        r.fail("phone", f"{n} paired, but tailscale serve is not publishing port 8755",
               "tailscale serve --bg --https=443 http://127.0.0.1:8755")
    push = (HERE / "phone" / "firebase-service-account.json").exists() or os.environ.get("LUKE_FCM_KEY")
    r.info("phone push", "configured" if push else "not configured: the app checks while open and every 15 minutes")
    web = len([x for x in d.get("devices") or [] if isinstance(x, dict) and x.get("webpush")])
    r.info("web app push", f"{web} browser(s) subscribed (Web Push, no setup needed)" if web
           else "no browser subscribed: the web app at /phone/app/ turns it on in its Settings")


TAILSCALE = ((os.path.join(os.environ.get("ProgramFiles") or r"C:\Program Files", "Tailscale", "tailscale.exe"),) if WIN else
             ("/Applications/Tailscale.app/Contents/MacOS/Tailscale", "/usr/local/bin/tailscale", "/usr/bin/tailscale"))


def check_platform(r):
    """What this system offers of the things that differ between Windows, Linux and macOS."""
    if WIN:
        r.ok("system", "Windows: every feature is available here (waking the PC for scheduled work needs wake timers "
             "allowed in Windows' power options)")
        return
    r.info("system", f"{P.SYSTEM}: Windows-only parts are off here: the global hotkeys (Ctrl+Alt+L, Ctrl+Alt+Space), "
           "terminal windows with Luke's channel and its Enter press (sessions run in Luke's own window instead), "
           "waking the PC for scheduled work, "
           "and the PowerShell auto-link (interface/channel/luke_autolink.sh is the bash/zsh one)")
    tool = "caffeinate" if P.MAC else "systemd-inhibit"
    if shutil.which(tool):
        r.ok("keeping the machine awake", tool)
    else:
        r.info("keeping the machine awake", f"{tool} is not here: the machine may sleep while a session works")
    if P.MAC or shutil.which("notify-send"):
        r.ok("desktop notifications", "osascript" if P.MAC else "notify-send")
    else:
        r.info("desktop notifications", "notify-send is not installed: none are shown", "install libnotify-bin (Debian, Ubuntu) or libnotify")


LABEL = {"claude_code": "your Claude account (Claude Code)", "anthropic_api": "an Anthropic API key",
         "openai_api": "an OpenAI API key", "gemini_api": "a Gemini API key", "openai_compatible": "an OpenAI-compatible server",
         "local": "a model on this PC (llama-server)", "openai_codex": "ChatGPT through Codex CLI", "gemini_cli": "Gemini CLI"}


def check_provider(r):
    """Who answers for Luke (luke_prefs "provider", 2026-12-18), and whether it can answer now. Read-only: keys are only
    looked up (never shown), and nothing is sent to any provider."""
    prov = _provider()
    try:
        import luke_prefs
        import luke_secrets
        import luke_setup
        if (HERE / "luke_prefs.json").exists():
            luke_prefs.STORE = HERE / "luke_prefs.json"
            luke_prefs._MEM["on"] = True              # read the file; enable() would also write one when missing
        why = luke_setup.provider_ready(prov)
    except Exception as e:  # noqa: BLE001
        r.warn("provider", f"{LABEL.get(prov, prov)}; could not be checked ({type(e).__name__})")
        return
    if not why:
        r.ok("provider", LABEL.get(prov, prov) + " - ready")
    elif "key is stored" in why and luke_secrets.where() != "keyring" and os.environ.get("LUKE_NO_KEYRING") != "1":
        r.info("provider", f"{LABEL.get(prov, prov)}: this Python cannot read the credential store, so the key "
               f"cannot be checked here (run doctor with {ipath('server-venv')}'s Python)")
    else:
        r.fail("provider", f"{LABEL.get(prov, prov)}: {why}", "Luke's Settings > Model (or Run setup again)")


OTHERS_WRITE = re.compile(r"(Authenticated Users|BUILTIN\\Users|\\Users|Everyone|INTERACTIVE):\S*\((?:F|M|W|WD|AD)\)", re.I)


def install_writable_by_others(paths=None):
    """-> [(folder, what)] for Luke's folders that other users of this PC may change (Windows: icacls lists a write
    right for Users / Authenticated Users / Everyone; elsewhere group or other write bits). Read-only (2026-12-19)."""
    out = []
    for p in paths or (ROOT, HERE, HERE / "channel"):
        if not Path(p).is_dir():
            continue
        if WIN:
            code, text = run(["icacls", str(p)], 15)
            hits = sorted({m.group(1) for m in OTHERS_WRITE.finditer(text or "")}) if code == 0 else []
            if hits:
                out.append((str(p), ", ".join(hits)))
        else:
            try:
                mode = os.stat(p).st_mode
            except OSError:
                continue
            if mode & 0o022:
                out.append((str(p), "group or others"))
    return out


def check_install_rights(r):
    """Luke runs code from his folder (the server, the hook, the channel program): anyone who may change it may run code
    as this user. Only reported; nothing is changed."""
    hits = install_writable_by_others()
    if not hits:
        r.ok("install folder rights", "only you (and administrators) can change Luke's folder")
        return
    fix = ("move Luke under your own user folder, or remove the write right of Users / Authenticated Users on that folder "
           "(icacls <folder> /remove:g \"Authenticated Users\" after making sure your own account keeps full control)" if WIN
           else "chmod go-w on those folders")
    r.warn("install folder rights", "other users of this PC may change: " + "; ".join(f"{p} ({w})" for p, w in hits), fix)


def check_disk(r):
    try:
        free = shutil.disk_usage(HERE).free
    except OSError:
        return
    if free < 2e9:
        r.warn("disk space", f"{free / 1e9:.1f} GB free on Luke's drive: logs and session transcripts need room", "free some space")
    else:
        r.ok("disk space", f"{free / 1e9:.0f} GB free")


def check_timing(r):
    """How long he takes, from the record of turns (median of the last 50 timed ones), when there is one."""
    try:
        import luke_brain
        rows = []
        for ln in luke_brain.TURNS.read_text(encoding="utf-8").splitlines()[-400:]:
            try:
                rows.append(json.loads(ln))
            except ValueError:
                pass
        s = luke_brain.timing_summary([x for x in rows if isinstance(x.get("timing"), dict)][-50:])
    except Exception:  # noqa: BLE001
        return
    if "total" in s:
        parts = ", ".join(f"{k} {v['median'] / 1000:.1f}s" for k, v in s.items() if k != "total")
        r.info("reply time", f"median {s['total']['median'] / 1000:.1f}s from you stopping to his first sound ({parts}; {s['total']['n']} turns)")


def check_update(r):
    try:
        import luke_update
        line, p = luke_update.summary()
    except Exception as e:  # noqa: BLE001
        r.warn("updates", f"the updater could not be read ({type(e).__name__})")
        return
    if p["last"] and not p["last"].get("ok"):
        r.warn("updates", line, "Settings > Updates > Check Now, or run the installer again")
    elif p["error"] and "private" not in p["error"]:
        r.warn("updates", line + "; " + p["error"])
    else:
        r.info("updates", line + (f"; {p['error']}" if p["error"] else ""))


# ---------------------------------------------------------------- the report for a bug (2026-12-19): nothing personal
KEEP_WORDS = {"luke", "claude", "python", "interface", "models", "tools", "windows", "linux", "macos", "server",
              "users", "home", "local", "appdata", "desktop", "documents", "downloads", "program files"}
PERSONAL_KEYS = {"folder", "folders", "cwd", "path", "paths", "dir", "label", "name", "project", "projects", "alias",
                 "aliases", "title", "allowed", "address", "user"}


def _strings(obj, key="", out=None):
    """Strings from Luke's own state files that could name the user's projects or folders."""
    out = out if out is not None else set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(k, str) and (re.match(r"^(?:[A-Za-z]:[\\/]|/|~)", k) or key in ("aliases", "alias")):
                out.add(k)
            _strings(v, str(k).lower(), out)
    elif isinstance(obj, list):
        for v in obj:
            _strings(v, key, out)
    elif isinstance(obj, str):
        if re.match(r"^(?:[A-Za-z]:[\\/]|/[^/\s]|~[\\/])", obj) or key in PERSONAL_KEYS:
            out.add(obj)
    return out


def personal(root=ROOT):
    """(path-like strings, words) that must not leave this PC in a report: home, Luke's folder, user and computer
    names, the name the profile gives, project folders and names from Luke's state files."""
    paths, words = set(), set()
    for p in (Path.home(), root, HERE):
        for s in (str(p), p.as_posix(), str(p).replace("\\", "\\\\")):
            paths.add(s)
    import getpass
    for v in (os.environ.get("USERNAME"), os.environ.get("USER"), os.environ.get("LOGNAME"), Path.home().name,
              os.environ.get("COMPUTERNAME"), P.computer_name()):
        if v:
            words.add(v)
    try:
        words.add(getpass.getuser())
    except Exception:  # noqa: BLE001
        pass
    try:
        prof = S.find_profile()
        if prof:
            text = prof.read_text(encoding="utf-8", errors="replace")
            for ln in text.splitlines():
                if re.search(r"(?i)address|name|call me", ln):
                    words.update(x.strip() for x in re.findall(r"\*\*([^*]{2,60})\*\*", ln))
                    m = re.search(r"(?i)\bname\s*[:=-]\s*(.{2,60})$", ln)
                    if m:
                        words.add(m.group(1).strip(" *._"))
    except Exception:  # noqa: BLE001
        pass
    for f in HERE.glob("*.json"):
        if f.name in ("luke_secrets.json",):
            continue
        try:
            found = _strings(json.loads(f.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            continue
        for s in found:
            s = s.strip()
            if len(s) > 300 or len(s) < 3:
                continue
            if re.match(r"^(?:[A-Za-z]:[\\/]|/|~)", s):
                paths.add(s)
                paths.add(s.replace("\\", "/"))
                base = re.split(r"[\\/]", s.rstrip("\\/"))[-1]
                if len(base) >= 3:
                    words.add(base)
            elif len(s) <= 60:
                words.add(s)
    words = {w for w in words if w and len(w) >= 3 and w.lower() not in KEEP_WORDS}
    return paths, words


def redact(text, paths=(), words=()):
    for p in sorted(paths, key=len, reverse=True):
        if len(p) >= 3:
            text = re.sub(re.escape(p), "<folder>", text, flags=re.I)
    text = re.sub(r"(?i)\b[A-Z]:\\(?:[^\\\s|\"'<>*?]+\\)+", r"<folder>\\", text)       # any other Windows folder
    text = re.sub(r"(?<![\w.<])/(?:home|Users|root|mnt|media|Volumes)(?:/[^/\s|\"'<>]+)+/", "<folder>/", text)
    text = re.sub(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", "<email>", text)
    text = re.sub(r"\b[\w-]+(?:\.[\w-]+)*\.ts\.net\b", "<tailnet>", text, flags=re.I)
    text = re.sub(r"\b(?!127\.0\.0\.1\b)(?!0\.0\.0\.0\b)(?:\d{1,3}\.){3}\d{1,3}\b", "<ip>", text)
    text = re.sub(r"(?i)\b(?:[0-9a-f]{1,4}:){4,7}[0-9a-f]{1,4}\b", "<ip>", text)
    text = re.sub(r"(?i)\b(?:[0-9a-f]{0,4}:){2,6}:[0-9a-f]{1,4}\b", lambda m: m.group(0) if m.group(0) == "::1" else "<ip>", text)
    for w in sorted(words, key=len, reverse=True):
        text = re.sub(r"(?<![\w])" + re.escape(w) + r"(?![\w])", "<name>", text, flags=re.I)
    return text


def report_md(r):
    import platform
    try:
        ver = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    except OSError:
        ver = "?"
    lines = ["## LUKE diagnostics", "",
             f"- LUKE {ver}, {'git checkout' if (ROOT / '.git').exists() else 'release install'}",
             f"- {P.SYSTEM} {platform.release()} ({platform.machine()}), Python {platform.python_version()}",
             f"- made {time.strftime('%Y-%m-%d %H:%M')} by `doctor.py --report`; personal details are replaced by <…>", "",
             "| | check | detail | fix |", "|---|---|---|---|"]
    for x in r.rows:
        cell = [x["level"], x["what"], x["detail"], x["fix"]]
        lines.append("| " + " | ".join(str(c).replace("|", "\\|").replace("\n", " ") for c in cell) + " |")
    for name, n in (("update.log", 12), ("luke-server.log", 25)):
        try:
            tail = (HERE / "logs" / name).read_text(encoding="utf-8", errors="replace").splitlines()[-n:]
        except OSError:
            continue
        if name == "luke-server.log":
            tail = [ln for ln in tail if re.search(r"(?i)error|warn|traceback|fail|exception", ln)][-12:]
        if tail:
            lines += ["", f"<details><summary>{name} (last lines)</summary>", "", "```", *[ln[:300] for ln in tail], "```", "</details>"]
    lines += record_md()
    paths, words = personal()
    return redact("\n".join(lines), paths, words) + "\n"


def record_md():
    """The record (1.3): counts only, never a line of it. Actions today / 7 days; requests that left this PC by purpose."""
    try:
        sys.path.insert(0, str(HERE))
        import luke_egress
        import luke_record
        import luke_timeline
        luke_timeline.enable(HERE / "logs" / "timeline.jsonl")       # read only here: nothing is written
        luke_egress.enable(HERE / "logs" / "egress.jsonl")
        c = luke_record.report_counts()
    except Exception as e:  # noqa: BLE001
        return ["", f"Record: couldn't be read ({type(e).__name__})."]

    def by(d):
        return ", ".join(f"{k} {v}" for k, v in sorted(d.items())) or "none"
    return ["", "Record (counts only):", "",
            f"- actions: {c['actions']['today']} today, {c['actions']['7d']} in 7 days",
            f"- requests that left this PC today: {sum(c['sent']['today'].values())} ({by(c['sent']['today'])})",
            f"- in 7 days: {sum(c['sent']['7d'].values())} ({by(c['sent']['7d'])})"]


def main():
    ap = argparse.ArgumentParser(description="Check Luke's health on this PC (read-only).")
    ap.add_argument("--verify", action="store_true", help="compare every model file with its checksum (slow)")
    ap.add_argument("--json", action="store_true", help="print JSON")
    ap.add_argument("--report", action="store_true", help="a Markdown report for a bug report, with personal details taken out")
    a = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass
    r = Report()
    t0 = time.time()
    check_python(r)
    check_models(r, a.verify)
    check_profile(r)
    check_tools(r)
    check_provider(r)
    check_platform(r)
    check_running(r)
    check_log(r)
    check_hooks(r)
    check_page(r)
    check_phone(r)
    check_disk(r)
    check_install_rights(r)
    check_timing(r)
    check_update(r)
    fails = sum(x["level"] == "FAIL" for x in r.rows)
    warns = sum(x["level"] == "warn" for x in r.rows)
    if a.report:
        print(report_md(r))
        sys.exit(0)
    if a.json:
        print(json.dumps({"rows": r.rows, "fails": fails, "warnings": warns, "root": str(ROOT)}, indent=1))
    else:
        print(f"Luke doctor — {ROOT}\n")
        for x in r.rows:
            print(f"{x['level']:5} {x['what']}" + (f" — {x['detail']}" if x["detail"] else ""))
            if x["fix"]:
                print(f"      fix: {x['fix']}")
        print(f"\n{'Healthy.' if not fails and not warns else f'{fails} to fix, {warns} to look at.'}  ({time.time() - t0:.1f} s)")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
