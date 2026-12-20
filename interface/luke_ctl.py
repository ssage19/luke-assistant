"""Start, stop and look at Luke, the same way on Windows, Linux and macOS (2026-12-18).

    luke_ctl.py start      start his server (if it is not answering yet) and open his page
    luke_ctl.py stop       stop his server (:8750) and the local model server (:8080), found by PORT
    luke_ctl.py restart    stop, then start
    luke_ctl.py status     is he answering, and which processes hold his ports
    luke_ctl.py uninstall  remove Luke (luke_uninstall.py: --dry-run, --yes, --delete-data; asks before anything)

    start also installs an update that was downloaded and verified while he ran (luke_update.at_start; skipped with
    LUKE_NO_UPDATE_AT_START=1).

    start options:  --foreground  run the server in this terminal (Ctrl+C stops it)
                    --hidden      no console window (Windows; elsewhere the server always runs without one)
                    --no-open     do not open the page

The wrappers call this: interface/luke.sh on Linux and macOS, luke.ps1 and stop_luke.ps1 on Windows. Run it with
server-venv's Python (it has psutil); without psutil, stop falls back to lsof on Linux and macOS.

Stopping is by port, never by name: other Python programs, sessions and GPU jobs share this machine. A process is
stopped only when it is listening on one of Luke's two ports AND it is the program that belongs there (a Python running
luke_server.py on 8750, llama-server on 8080); anything else on those ports is named and left alone. The session host
(:8751) is not stopped: sessions in Luke's window carry on across a restart, as they always have.
In the background on Linux and macOS the server writes interface/logs/luke-server.log itself (LUKE_LOG_FILE=1).
"""
import argparse
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import luke_platform as P  # noqa: E402

PORT = 8750
MODEL_PORT = 8080
URL = f"http://127.0.0.1:{PORT}"
SERVER = HERE / "luke_server.py"


def up(url=URL, timeout=2):
    try:
        with urllib.request.urlopen(url + "/health", timeout=timeout) as r:
            return r.status == 200
    except Exception:  # noqa: BLE001
        return False


# ---------------------------------------------------------------- who holds a port
def listeners(port):
    """[pid] of the processes listening on 127.0.0.1/any address at `port` (this user's, where the system limits it)."""
    try:
        import psutil
    except ImportError:
        psutil = None
    if psutil is not None:
        try:
            return sorted({c.pid for c in psutil.net_connections(kind="tcp")
                           if c.pid and c.status == psutil.CONN_LISTEN and c.laddr and c.laddr.port == port})
        except (psutil.AccessDenied, PermissionError):
            pass                                          # macOS: the system-wide table needs root; ask each process
        found = set()
        for p in psutil.process_iter(["pid"]):
            try:
                for c in p.net_connections(kind="tcp"):
                    if c.status == psutil.CONN_LISTEN and c.laddr and c.laddr.port == port:
                        found.add(p.pid)
            except (psutil.Error, PermissionError, OSError):
                continue
        return sorted(found)
    if not P.WINDOWS and shutil.which("lsof"):
        r = subprocess.run(["lsof", "-nP", "-t", f"-iTCP:{port}", "-sTCP:LISTEN"], capture_output=True, text=True)
        return sorted({int(x) for x in r.stdout.split() if x.isdigit()})
    return []


def describe(pid):
    """(name, command line) of a process, as far as it can be read."""
    try:
        import psutil
        p = psutil.Process(pid)
        try:
            cmd = p.cmdline()
        except psutil.Error:
            cmd = []
        return (p.name() or ""), cmd
    except Exception:  # noqa: BLE001
        if not P.WINDOWS:
            r = subprocess.run(["ps", "-o", "comm=", "-o", "args=", "-p", str(pid)], capture_output=True, text=True)
            line = r.stdout.strip()
            if line:
                name, _, args = line.partition(" ")
                return os.path.basename(name), args.split()
        return "", []


def belongs(port, name, cmd):
    """Is this the program that belongs on Luke's port? Only those are ever stopped."""
    low = name.lower()
    if port == MODEL_PORT:
        return low.startswith("llama-server")
    if not low.startswith("python"):                      # python, pythonw, python3, python3.11, Python (macOS)
        return False
    # Windows keeps its old rule (any python on 8750, as stop_luke.ps1 had it); elsewhere it must be luke_server.py.
    return P.WINDOWS or any(Path(a).name == "luke_server.py" for a in cmd)


def stop(ports=(PORT, MODEL_PORT), quiet=False):
    """-> how many processes were stopped."""
    n = 0
    for port in ports:
        for pid in listeners(port):
            if pid == os.getpid():
                continue
            name, cmd = describe(pid)
            if not belongs(port, name, cmd):
                if not quiet:
                    print(f"left alone: {name or 'pid ' + str(pid)} on :{port} is not Luke's")
                continue
            try:
                import psutil
                proc = psutil.Process(pid)
                if P.WINDOWS:
                    proc.kill()                           # as Stop-Process -Force did
                else:
                    proc.terminate()                      # SIGTERM first; SIGKILL only if it will not go
                    try:
                        proc.wait(timeout=8)
                    except psutil.TimeoutExpired:
                        proc.kill()
            except ImportError:
                import signal
                os.kill(pid, signal.SIGTERM)
            except Exception as e:  # noqa: BLE001
                print(f"could not stop {name} on :{port} ({type(e).__name__})")
                continue
            n += 1
            if not quiet:
                print(f"stopped {name} on :{port}")
    return n


# ---------------------------------------------------------------- starting
def server_python(hidden=False):
    py = P.venv_python(gui=hidden)
    if py.exists():
        return str(py)
    print(f"note: {py} is missing (run interface/setup.py); using {sys.executable}")
    return sys.executable


def console_argv(py, script):
    """Windows: PowerShell running `& '<python>' '<script>'` and staying open after it ends, as luke.ps1 started the
    server before. Single quotes, doubled inside: PowerShell expands nothing in them ($, backticks). PowerShell also
    takes the typographic single quotes (U+2018..U+201B) as quotes, so those are doubled as well."""
    def q(s):
        return "'" + "".join(c * 2 if c in "'‘’‚‛" else c for c in str(s)) + "'"
    return ["powershell", "-NoExit", "-Command", f"& {q(py)} {q(script)}"]


def start(foreground=False, hidden=False, open_page=True, wait_s=30):
    if up():
        print(f"LUKE server already running on :{PORT}")
    else:
        if os.environ.get("LUKE_NO_UPDATE_AT_START") != "1":
            try:                                           # a downloaded update is installed now, before he starts
                import luke_update
                luke_update.at_start()
            except Exception as e:  # noqa: BLE001
                print(f"update: skipped ({type(e).__name__}: {e})")
        py = server_python(hidden)
        if foreground:
            print(f"Starting LUKE server in this terminal ({URL}); Ctrl+C stops it.")
            if open_page:
                print("Open the page yourself once it says it is ready: " + URL)
            return subprocess.call([py, str(SERVER)], cwd=str(HERE))
        print("Starting LUKE server...")
        env = dict(os.environ)
        argv = [py, str(SERVER)]
        if P.WINDOWS:
            if hidden:                                     # as luke_app.pyw: pythonw, no console at all
                kw = {"creationflags": P.NO_WINDOW | 0x00000008, "close_fds": True}
            else:                                          # as luke.ps1 always did: a PowerShell console you can watch,
                argv = console_argv(py, SERVER)            # which stays open after the server ends (-NoExit)
                kw = {"creationflags": getattr(subprocess, "CREATE_NEW_CONSOLE", 0x10)}
        else:
            env["LUKE_LOG_FILE"] = "1"                     # the server keeps interface/logs/luke-server.log itself
            kw = dict(P.detached(), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.Popen(argv, cwd=str(HERE), env=env, **kw)
        end = time.time() + wait_s
        while time.time() < end and not up():
            time.sleep(1)
        if not up():
            where = "its window" if P.WINDOWS and not hidden else str(HERE / "logs" / "luke-server.log")
            print(f"LUKE server didn't come up — check {where}.")
            return 1
    if open_page:
        how = P.open_page(URL, app=not P.WINDOWS)
        if not how:
            print("Could not open a browser here; open the page yourself.")
    print(f"\nLUKE is live:  {URL}")
    print("Stop LUKE:  " + (r"interface\stop_luke.ps1" if P.WINDOWS else "interface/luke.sh stop")
          + "   (stops only his own processes, found by port)")
    return 0


def status():
    print(f"page {URL}: " + ("answering" if up() else "not answering"))
    for port, what in ((PORT, "Luke's server"), (8751, "the session host"), (8755, "the phone API"), (MODEL_PORT, "the local model server")):
        pids = listeners(port)
        shown = ", ".join(f"{describe(p)[0] or '?'} (pid {p})" for p in pids) or "nobody"
        print(f"  :{port:<5} {what:24} {shown}")
    return 0 if up() else 3


def main(argv=None):
    ap = argparse.ArgumentParser(description="Start, stop or look at Luke (found by port, never by name).")
    if argv is None:
        argv = sys.argv[1:]
    if argv[:1] == ["uninstall"]:                          # luke_uninstall.py has its own options (--dry-run, ...)
        import luke_uninstall
        return luke_uninstall.main(argv[1:])
    ap.add_argument("action", choices=("start", "stop", "restart", "status", "uninstall"))
    ap.add_argument("--foreground", action="store_true", help="start: run the server in this terminal")
    ap.add_argument("--hidden", action="store_true", help="start: no console window (Windows)")
    ap.add_argument("--no-open", action="store_true", help="start: do not open the page")
    ap.add_argument("--ports", help=argparse.SUPPRESS)              # tests: stop these ports instead of 8750,8080
    a = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass
    ports = tuple(int(x) for x in a.ports.split(",")) if a.ports else (PORT, MODEL_PORT)
    if a.action == "status":
        return status()
    if a.action in ("stop", "restart"):
        n = stop(ports)
        if a.action == "stop":
            if not n:
                print("nothing of Luke's was running")
            return 0
        end = time.time() + 10
        while time.time() < end and up(timeout=0.5):
            time.sleep(0.3)
    return start(foreground=a.foreground, hidden=a.hidden, open_page=not a.no_open)


if __name__ == "__main__":
    sys.exit(main() or 0)
