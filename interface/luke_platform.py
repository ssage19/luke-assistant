"""What differs between Windows, Linux and macOS, in one place (2026-12-18).

Luke was built on Windows; everything here keeps Windows doing exactly what it did and gives Linux and macOS the
nearest equivalent, or a clear "not on this system" when there is none. Standard library only (setup.py and doctor.py
run before anything is installed). Nothing here starts a program the caller did not ask for.

  WINDOWS / MAC / LINUX       which system this is
  NO_WINDOW                   creationflags for a console program the server starts (0 off Windows)
  venv_python(gui)            the environment's Python: Scripts\\python(w).exe or bin/python
  base_python()               the Python that environment was made from (pyvenv.cfg "home"), for hooks
  restrict(path)              this user only: icacls on Windows, chmod 600 (files) / 700 (folders) elsewhere
  write_private(path, text)   a secret file, private before any content goes in
  detached()                  Popen arguments for a process that outlives the one starting it
  refuse_session_in(path)     True for folders no session is started in (system folders)
  notify(title, body, tag)    one quiet desktop notification (WinRT toast, notify-send, osascript)
  computer_name()             this machine's name
  app_browser()               a Chromium-family browser that can open the page as an app window, or ""
"""
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

WINDOWS = os.name == "nt"
MAC = sys.platform == "darwin"
LINUX = sys.platform.startswith("linux")
SYSTEM = "Windows" if WINDOWS else "macOS" if MAC else "Linux" if LINUX else sys.platform
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
HERE = Path(__file__).resolve().parent
VENV = HERE / "server-venv"

# Folders, right under the drive or the root, that a session is never started in.
NO_SESSION_IN_WINDOWS = ("windows", "program files", "program files (x86)", "programdata")
NO_SESSION_IN_POSIX = ("bin", "boot", "dev", "etc", "lib", "lib32", "lib64", "libx32", "proc", "run", "sbin", "sys",
                       "usr", "var", "snap", "system", "library", "private", "cores", "applications")


def venv_python(venv=VENV, gui=False):
    """The environment's own Python. gui=True: the one with no console (pythonw.exe) on Windows; elsewhere the same."""
    venv = Path(venv)
    if WINDOWS:
        return venv / "Scripts" / ("pythonw.exe" if gui else "python.exe")
    return venv / "bin" / "python"


def venv_home(venv=VENV):
    """The folder the environment was made from (pyvenv.cfg's "home"), or ""."""
    try:
        for line in (Path(venv) / "pyvenv.cfg").read_text(encoding="utf-8").splitlines():
            k, _, v = line.partition("=")
            if k.strip().lower() == "home":
                return v.strip()
    except OSError:
        pass
    return ""


def base_python(venv=VENV):
    """The Python the environment was made from, as an absolute path, or "". It starts faster than a venv's launcher
    on Windows, and with -I -S it needs nothing from the environment."""
    home = venv_home(venv)
    if not home:
        return ""
    names = ("python.exe",) if WINDOWS else ("python3", "python3.11", "python")
    for n in names:
        p = Path(home) / n
        if p.is_file():
            return str(p)
    return ""


def _icacls(path):
    user = os.environ.get("USERNAME") or ""
    dom = os.environ.get("USERDOMAIN") or ""
    who = f"{dom}\\{user}" if dom and user else user
    if not who:
        return False
    try:
        r = subprocess.run(["icacls", str(path), "/inheritance:r", "/grant:r", f"{who}:F"], capture_output=True,
                           timeout=10, creationflags=NO_WINDOW)
        return r.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def restrict(path):
    """Only this user may read (or change) path. True when that is so."""
    if WINDOWS:
        return _icacls(path)
    try:
        os.chmod(path, 0o700 if Path(path).is_dir() else 0o600)
        return True
    except OSError:
        return False


def write_private(path, text, restrict_fn=None):
    """Write a secret so that no other user can read it at any moment (2026-12-19): a fresh temporary file beside
    `path` is created empty (POSIX: mode 600 from the start), made this user's only (icacls on Windows) BEFORE any
    content goes in, then filled and renamed over `path` (a rename keeps the temporary file's rights).
    -> True when written and private; False (and nothing left behind) when the rights could not be set."""
    import secrets as _s
    path = Path(path)
    tmp = path.with_name(path.name + ".new." + _s.token_hex(4))
    restrict_fn = restrict_fn or restrict
    try:
        fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
        os.close(fd)
        if not restrict_fn(tmp):
            raise OSError("could not make the file private to this user")
        with open(tmp, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        os.replace(tmp, path)
        return True
    except OSError:
        try:
            tmp.unlink()
        except OSError:
            pass
        return False


def detached():
    """Popen keyword arguments for a process that must outlive the one starting it and have no console of its own."""
    if WINDOWS:
        # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW
        return {"creationflags": 0x00000008 | 0x00000200 | NO_WINDOW, "close_fds": True}
    return {"start_new_session": True, "close_fds": True}


def refuse_session_in(p):
    """True for a drive or file-system root and for the system's own folders right under it."""
    p = Path(p)
    if p.parent == p:
        return True
    if len(p.parts) < 2:
        return False
    first = p.parts[1].lower()
    return first in (NO_SESSION_IN_WINDOWS if WINDOWS else NO_SESSION_IN_POSIX)


def computer_name():
    return os.environ.get("COMPUTERNAME") or platform.node() or ""


# ------------------------------------------------------------------------------------------- desktop notifications
TOAST_PS = r"""
$ErrorActionPreference = 'Stop'
$aumid = 'LUKE.Assistant'
$k = 'HKCU:\Software\Classes\AppUserModelId\' + $aumid
if (-not (Test-Path $k)) { New-Item -Path $k -Force | Out-Null }
New-ItemProperty -Path $k -Name DisplayName -Value 'LUKE' -PropertyType String -Force | Out-Null
if ($env:LUKE_TOAST_ICON) { New-ItemProperty -Path $k -Name IconUri -Value $env:LUKE_TOAST_ICON -PropertyType String -Force | Out-Null }
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null
$t = [System.Security.SecurityElement]::Escape($env:LUKE_TOAST_TITLE)
$b = [System.Security.SecurityElement]::Escape($env:LUKE_TOAST_BODY)
$xml = New-Object Windows.Data.Xml.Dom.XmlDocument
$xml.LoadXml("<toast><visual><binding template='ToastGeneric'><text>$t</text><text>$b</text></binding></visual><audio silent='true'/></toast>")
$n = New-Object Windows.UI.Notifications.ToastNotification $xml
$n.Tag = $env:LUKE_TOAST_TAG
$n.Group = 'luke'
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($aumid).Show($n)
"""

# macOS: the text never becomes part of the script. The script reads it from the environment (system attribute).
OSA_SCRIPT = ('display notification (system attribute "LUKE_TOAST_BODY") '
              'with title (system attribute "LUKE_TOAST_TITLE")')


def notify_command(title, body, tag="", icon=""):
    """(argv, extra environment) for one quiet notification on this system, or (None, None) when there is no way.
    The text goes in the environment (Windows, macOS) or as one argument (notify-send); never through a shell."""
    env = {"LUKE_TOAST_TITLE": title, "LUKE_TOAST_BODY": body, "LUKE_TOAST_TAG": tag, "LUKE_TOAST_ICON": icon}
    if WINDOWS:
        return ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", TOAST_PS], env
    if MAC:
        osa = shutil.which("osascript") or ("/usr/bin/osascript" if Path("/usr/bin/osascript").exists() else "")
        return ([osa, "-e", OSA_SCRIPT], env) if osa else (None, None)
    ns = shutil.which("notify-send")
    if not ns:
        return None, None
    argv = [ns, "--app-name=LUKE", "--urgency=low"]
    if icon and Path(icon).suffix.lower() in (".png", ".svg") and Path(icon).exists():
        argv.append("--icon=" + icon)
    # "--" ends the options: a title that begins with "-" is still only text.
    return argv + ["--", title or "LUKE", body], {}


def notify(title, body, tag="", icon=""):
    """Show it without waiting. -> True when a notifier was started."""
    argv, extra = notify_command(title, body, tag, icon)
    if not argv:
        return False
    try:
        subprocess.Popen(argv, env=dict(os.environ, **extra), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, creationflags=NO_WINDOW, close_fds=True)
        return True
    except OSError:
        return False


# ------------------------------------------------------------------------------------------- the page as an app window
_APP_BROWSERS_POSIX = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge",
                       "microsoft-edge-stable", "brave-browser", "brave")
_APP_BROWSERS_MAC = ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                     "/Applications/Chromium.app/Contents/MacOS/Chromium",
                     "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
                     "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser")


def app_browser():
    """A Chromium-family browser that opens a page as an app window (--app=), or "" (then the default browser)."""
    if WINDOWS:
        for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"), os.environ.get("LOCALAPPDATA")):
            if base:
                p = Path(base) / "Microsoft" / "Edge" / "Application" / "msedge.exe"
                if p.exists():
                    return str(p)
        return ""
    if MAC:
        for p in _APP_BROWSERS_MAC:
            if Path(p).exists():
                return p
        return ""
    for n in _APP_BROWSERS_POSIX:
        w = shutil.which(n)
        if w:
            return w
    return ""


def open_page(url, app=True):
    """Open url: as an app window when a Chromium-family browser is there, else in the default browser.
    -> "app" | "browser" | "" (nothing could open it)."""
    exe = app_browser() if app else ""
    if exe:
        try:
            subprocess.Popen([exe, f"--app={url}"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, **detached())
            return "app"
        except OSError:
            pass
    try:
        import webbrowser
        return "browser" if webbrowser.open(url) else ""
    except Exception:  # noqa: BLE001
        return ""
