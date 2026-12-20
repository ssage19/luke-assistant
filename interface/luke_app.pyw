"""Opens Luke as a desktop app: starts his server if it is not running, then brings his window to the front.

Run by the Luke shortcut (no console window). The model itself loads when the window appears.
On Linux and macOS (python3 luke_app.pyw, or a launcher of your own pointing at it) it starts the server in the
background the same way and opens the page as an app window when a Chromium-family browser is there, else in the
default browser (luke_desktop.show).
"""
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import luke_desktop  # noqa: E402
import luke_platform  # noqa: E402


def up():
    try:
        with urllib.request.urlopen(luke_desktop.URL + "/health", timeout=1.5) as r:
            return r.status == 200
    except Exception:  # noqa: BLE001
        return False


if not up():
    if luke_platform.WINDOWS:
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)
        subprocess.Popen([str(HERE / "server-venv" / "Scripts" / "pythonw.exe"), str(HERE / "luke_server.py")], cwd=str(HERE),
                         creationflags=flags, close_fds=True)
    else:
        import os
        py = luke_platform.venv_python()
        subprocess.Popen([str(py if py.exists() else sys.executable), str(HERE / "luke_server.py")], cwd=str(HERE),
                         env=dict(os.environ, LUKE_LOG_FILE="1"), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, **luke_platform.detached())
    for _ in range(60):
        if up():
            break
        time.sleep(0.5)
luke_desktop.show()
