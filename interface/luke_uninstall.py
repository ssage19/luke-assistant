"""Remove Luke from this computer (2026-12-19).

    uninstall.bat / uninstall.sh                 (they run this with the Python Luke's environment was made from)
    python interface/luke_uninstall.py [--dry-run] [--yes] [--delete-data] [--keep-program]
    python interface/luke_ctl.py uninstall ...   the same

What it does, in order, saying each step:
 1. stops Luke by port, as luke_ctl does (his server on 8750, the local model server on 8080), and the session host
    on 8751 (the sessions open in Luke's window close; Claude Code keeps their conversations);
 2. takes out what Luke added outside his folder, and only that: his entries in Claude Code's settings
    (install_session_events.py --remove, install_away_guard.py --remove), the auto-link block in the PowerShell
    profiles (install_autolink.ps1 -Remove), the Desktop / Start / Startup shortcuts (install_desktop.ps1 -Remove) and
    the notification name LUKE.Assistant under HKCU\\Software\\Classes\\AppUserModelId (Windows);
 3. your data — the profile, settings, memories, notes, paired phones, voice-check recordings, keys kept in a file —
    is MOVED to a dated folder in your home folder ("LUKE backup <date>") unless you say to delete it (asked; the
    default is keep). Keys kept in the system's credential store stay there when you keep your data, and are removed
    when you delete it;
 4. removes the program: a release install's whole folder; for a git checkout only what setup made (the environment,
    logs, the update folder), never your source tree (--keep-program does the same for a release). In a git checkout
    the downloaded models, voices and tools (DOWNLOADS: they can be large, slow to fetch again, and models/ may hold
    files of your own) are kept unless you say yes when asked, or pass --delete-downloads (1.1.2).

It never deletes anything outside the install folder except the entries listed in step 2. --dry-run says all of it and
changes nothing. Standard library only (it must run after the environment is gone).
"""
import argparse
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import luke_platform as P  # noqa: E402

ROOT = HERE.parent
DATA_GLOBS = ["*Assistant Profile*.md", "interface/*.json", "interface/phone", "interface/voice_check",
              "interface/channel/luke.mcp.json"]
DATA_SKIP = {"interface/channel/luke.mcp.json"}            # written by the server at start: not yours, just removed
MADE_BY_SETUP = ["interface/server-venv", "interface/aider-venv", "interface/logs", "interface/update",
                 "interface/host", "interface/claude_work", "interface/workspace", "interface/channel/node_modules",
                 "interface/luke_events.key", "interface/luke_model.key", "interface/channel/luke_channel.key", "dist"]
DOWNLOADS = ["models", "tools", "interface/voice"]       # in a git checkout: only with a yes (interface/voice: not its .py)
AUMID = r"HKCU\Software\Classes\AppUserModelId\LUKE.Assistant"


def say(line=""):
    print(line, flush=True)


def is_install(root):
    return (root / "interface" / "luke_server.py").is_file() and (root / "VERSION").is_file()


def refuse_root(root):
    """A folder this must never empty: a drive or file-system root, the home folder, or a folder that is not Luke."""
    r = root.resolve()
    if r.parent == r or r == Path.home().resolve() or len(r.parts) < 2:
        return "that is a drive, the file-system root or your home folder"
    if not is_install(r):
        return "that folder does not hold Luke (no VERSION and interface/luke_server.py)"
    return ""


def data_items(root):
    out = []
    for g in DATA_GLOBS:
        for p in sorted(root.glob(g)):
            rel = p.relative_to(root).as_posix()
            if rel in DATA_SKIP:
                continue
            if p.is_file() or (p.is_dir() and any(p.rglob("*"))):
                out.append(p)
    return out


def ask(q, default, yes):
    if yes:
        return default
    try:
        a = input(f"{q} [{'Y/n' if default else 'y/N'}] ").strip().lower()
    except EOFError:
        return default
    return default if not a else a in ("y", "yes")


def run(argv, dry, what, **kw):
    if dry:
        say(f"   [dry run] would run: {' '.join(str(a) for a in argv)}")
        return True
    try:
        r = subprocess.run([str(a) for a in argv], capture_output=True, text=True, timeout=120,
                           creationflags=P.NO_WINDOW, **kw)
    except (OSError, subprocess.TimeoutExpired) as e:
        say(f"   {what}: could not run ({type(e).__name__})")
        return False
    out = ((r.stdout or "") + (r.stderr or "")).strip().splitlines()
    for ln in out[-4:]:
        say("   " + ln)
    if r.returncode:
        say(f"   {what}: did not finish (exit {r.returncode}); the rest goes on")
    return r.returncode == 0


def stop_luke(root, dry):
    py = P.venv_python(root / "interface" / "server-venv")
    ctl = root / "interface" / "luke_ctl.py"
    say("1. Stopping Luke (found by port: his server, the local model server, the session host)")
    if not py.exists():
        say("   his environment is gone already; nothing of his can be running from it")
        return
    run([py, ctl, "stop"], dry, "stop")
    code = ("import sys; sys.path.insert(0, sys.argv[1]); import luke_ctl as C, psutil\n"
            "for pid in C.listeners(8751):\n"
            "    p = psutil.Process(pid)\n"
            "    cmd = ' '.join(p.cmdline())\n"
            "    if 'luke_host.py' in cmd and p.name().lower().startswith('python'): p.kill(); print('stopped the session host')\n"
            "    else: print('left alone: something else on :8751')\n")
    run([py, "-c", code, str(root / "interface")], dry, "session host")


def remove_outside(root, dry, settings=None, system=True):
    say("2. Taking out what Luke added outside his folder")
    base = P.base_python(root / "interface" / "server-venv") or sys.executable
    extra = ["--settings-path", str(settings)] if settings else []
    run([base, root / "interface" / "install_session_events.py", "--remove", *extra], dry, "session events hooks")
    extra = ["--settings", str(settings)] if settings else []
    run([base, root / "interface" / "install_away_guard.py", "--remove", *extra], dry, "away guard hook")
    if not system:
        say("   (shortcuts, the PowerShell profile and the registry are left alone in this run)")
        return
    if P.WINDOWS:
        ps = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File"]
        run(ps + [root / "interface" / "install_autolink.ps1", "-Remove"], dry, "PowerShell auto-link")
        run(ps + [root / "interface" / "install_desktop.ps1", "-Remove"], dry, "shortcuts")
        run(["reg", "delete", AUMID, "/f"], dry, "notification name")
    else:
        for rc in (".bashrc", ".zshrc", ".profile", ".bash_profile"):
            p = Path.home() / rc
            try:
                if "luke_autolink.sh" in p.read_text(encoding="utf-8", errors="replace"):
                    say(f"   ~/{rc} sources Luke's luke_autolink.sh: take that line out by hand (it does nothing once Luke is gone)")
            except OSError:
                pass
    say("   if you published the phone API with Tailscale:  tailscale serve --https=443 off")


def forget_keys(root, dry):
    py = P.venv_python(root / "interface" / "server-venv")
    if not py.exists():
        return
    code = ("import sys; sys.path.insert(0, sys.argv[1]); import luke_secrets as S\n"
            "for n in S.NAMES:\n"
            "    try: S.forget(n)\n"
            "    except Exception: pass\n"
            "print('keys removed from the credential store')\n")
    run([py, "-c", code, str(root / "interface")], dry, "credential store")


def move_data(root, items, dest, dry):
    for p in items:
        rel = p.relative_to(root)
        if dry:
            say(f"   [dry run] would move {rel} -> {dest / rel}")
            continue
        (dest / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(p), str(dest / rel))
    if not dry:
        say(f"   moved {len(items)} item(s) to {dest}")


def _rm(p, dry, root):
    rel = p.relative_to(root)
    if dry:
        say(f"   [dry run] would delete {rel}")
        return
    if p.is_dir() and not p.is_symlink():
        shutil.rmtree(p, ignore_errors=True)
    else:
        try:
            p.unlink()
        except OSError:
            pass


def _download_items(root):
    out = []
    for rel in DOWNLOADS:
        p = root / rel
        if rel == "interface/voice":
            out += [q for q in sorted(p.iterdir()) if q.suffix != ".py" and q.name != "__pycache__"] if p.is_dir() else []
        elif p.exists() and (p.is_file() or any(p.iterdir())):
            out.append(p)
    return out


def _size(paths):
    n = 0
    for p in paths:
        try:
            n += p.stat().st_size if p.is_file() else sum(f.stat().st_size for f in p.rglob("*") if f.is_file())
        except OSError:
            pass
    return n


def _gb(n):
    return f"{n / 1e9:.1f} GB" if n >= 1e8 else f"{n / 1e6:.0f} MB"


def remove_program(root, dry, keep_program, delete_downloads=False):
    git = (root / ".git").exists()
    if git or keep_program:
        say("4. Removing what setup made (" + ("a git checkout: your source tree stays" if git else "--keep-program") + ")")
        for rel in MADE_BY_SETUP:
            p = root / rel
            if p.exists():
                _rm(p, dry, root)
        dl = _download_items(root)
        if dl and delete_downloads:
            for p in dl:
                _rm(p, dry, root)
        elif dl:
            say(f"   kept the downloaded models, voices and tools ({_gb(_size(dl))}): "
                + ", ".join(p.relative_to(root).as_posix() for p in dl))
        for p in root.rglob("__pycache__"):
            _rm(p, dry, root)
        return False
    say(f"4. Removing Luke's folder {root}")
    if dry:
        say(f"   [dry run] would delete {root} and everything in it")
        return False
    os.chdir(Path.home())
    for p in sorted(root.iterdir()):
        if p.name.lower() in ("uninstall.bat",):
            continue                                     # cmd.exe is still reading it; removed by the step below
        _rm(p, False, root)
    if P.WINDOWS:
        # the .bat that runs this, and the folder itself, once cmd.exe has let go of them
        # one command line, as written: a list would make Python escape the inner quotes, which cmd.exe does not read
        subprocess.Popen(f'cmd.exe /d /c ping -n 3 127.0.0.1 >NUL & rmdir /s /q "{root}"',
                         **P.detached(), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        shutil.rmtree(root, ignore_errors=True)
    return True


def main(argv=None):
    ap = argparse.ArgumentParser(description="Remove Luke from this computer (says each step; --dry-run changes nothing).")
    ap.add_argument("--dry-run", action="store_true", help="say what would be done; change nothing")
    ap.add_argument("--yes", "-y", action="store_true", help="do not ask (your data is kept unless --delete-data)")
    ap.add_argument("--delete-data", action="store_true", help="delete the profile, settings and memories instead of keeping them")
    ap.add_argument("--keep-program", action="store_true", help="remove only what setup made, keep the program files")
    ap.add_argument("--delete-downloads", action="store_true",
                    help="in a git checkout or with --keep-program, also delete the downloaded models, voices and tools")
    ap.add_argument("--root", help=argparse.SUPPRESS)                 # tests: another install folder
    ap.add_argument("--backup-to", help=argparse.SUPPRESS)            # tests: where the data goes
    ap.add_argument("--claude-settings", help=argparse.SUPPRESS)      # tests: another ~/.claude/settings.json
    ap.add_argument("--no-system", action="store_true", help=argparse.SUPPRESS)   # tests: no ports, shortcuts, registry
    a = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass
    root = Path(a.root).resolve() if a.root else ROOT
    why = refuse_root(root)
    if why:
        say(f"Stopped: {root}: {why}.")
        return 2
    dry = a.dry_run
    ver = (root / "VERSION").read_text(encoding="utf-8").strip()
    say(("[dry run] Nothing will be changed; each step says what it would do.\n" if dry else "")
        + f"Removing Luke {ver} from {root}")
    items = data_items(root)
    if items:
        say("Your data here: " + ", ".join(p.relative_to(root).as_posix() for p in items))
    keep = not a.delete_data
    if items and not a.delete_data and not a.yes and not dry:
        keep = ask("Keep your profile, settings and memories (moved to a backup folder in your home folder)?", True, False)
    del_dl = a.delete_downloads
    dl = _download_items(root) if ((root / ".git").exists() or a.keep_program) else []
    if dl and not del_dl and not a.yes and not dry:
        del_dl = ask(f"Also delete the downloaded models, voices and tools ({_gb(_size(dl))})? Setup can fetch them again, "
                     "but it takes a while, and anything of your own in models/ goes too.", False, False)
    if not dry and not a.yes and not ask("Remove Luke now?", False, False):
        say("Nothing was changed.")
        return 1
    say()
    if not a.no_system:
        stop_luke(root, dry)
    else:
        say("1. Stopping Luke: skipped in this run")
    remove_outside(root, dry, a.claude_settings, system=not a.no_system)
    say("3. Your data")
    if not items:
        say("   none")
    elif keep:
        dest = Path(a.backup_to) if a.backup_to else Path.home() / f"LUKE backup {time.strftime('%Y-%m-%d %H%M%S')}"
        move_data(root, items, dest, dry)
        if not a.no_system:
            say("   keys in the system's credential store (service LUKE) are left there; your backup still works with them")
    else:
        if not a.no_system:
            forget_keys(root, dry)
        for p in items:
            _rm(p, dry, root)
    whole = remove_program(root, dry, a.keep_program, del_dl)
    say()
    say("[dry run] done: nothing was changed." if dry else
        ("Luke is removed." + (" His folder disappears in a moment." if whole and P.WINDOWS else "")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
