"""The uninstaller (interface/luke_uninstall.py, uninstall.bat / uninstall.sh), on temporary installs only
(2026-12-19). --no-system keeps it away from this PC's ports, shortcuts, PowerShell profile and registry, and
--claude-settings points it at a stand-in ~/.claude/settings.json. The real Luke is never stopped or touched.
    python t_uninstall.py
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "interface" / "luke_server.py").exists())
IFACE = ROOT / "interface"
sys.stdout.reconfigure(encoding="utf-8")
ok = bad = 0


def check(c, what, extra=""):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    print(("ok   " if c else "FAIL ") + what + ("" if c else f"   [{str(extra)[-900:]}]"), flush=True)


TMP = Path(tempfile.mkdtemp(prefix="luke-uninst-"))
COPY = ["luke_uninstall.py", "luke_platform.py", "install_session_events.py", "install_away_guard.py", "luke_ctl.py"]
DATA = {"My Assistant Profile.md": b"Address the user as **Robin**.\n", "interface/luke_prefs.json": b'{"a":1}',
        "interface/luke_brain.json": b'{"aliases":{"x":"y"}}', "interface/phone/vapid.json": b'{"k":1}',
        "interface/voice_check/2026/01.wav": b"RIFF...."}
MADE = {"interface/server-venv/pyvenv.cfg": b"home = /nowhere\n", "models/m.gguf": b"GGUF", "tools/llama/x.exe": b"MZ",
        "interface/logs/luke-server.log": b"log\n", "interface/update/state.json": b"{}", "interface/voice/kokoro/m.onnx": b"x",
        "interface/luke_events.key": b"k"}
SOURCE = {"VERSION": b"1.0.0\n", "interface/luke_server.py": b"# server\n", "interface/voice/__init__.py": b"",
          "README.md": b"readme\n", "uninstall.bat": b"@echo off\r\n"}
HOOKS = {"hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": "someone-elses-hook"}]}]}, "theme": "dark"}


def make(name, git=False):
    root = TMP / name / "LUKE"
    for rel, data in {**SOURCE, **DATA, **MADE}.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    for f in COPY:
        shutil.copy2(IFACE / f, root / "interface" / f)
    if git:
        (root / ".git").mkdir()
        (root / ".git" / "HEAD").write_text("ref: refs/heads/main\n")
    (TMP / name / "sibling.txt").write_text("outside: never touched")
    s = TMP / name / "settings.json"
    s.write_text(json.dumps(HOOKS, indent=2), encoding="utf-8")
    # Luke's real entries, written by his own installers into the stand-in settings
    r = subprocess.run([sys.executable, str(IFACE / "install_session_events.py"), "--settings-path", str(s), "--python",
                        sys.executable], capture_output=True, text=True)
    assert r.returncode == 0 and "LUKE-session-events" in s.read_text(encoding="utf-8"), r.stdout + r.stderr
    d = json.loads(s.read_text(encoding="utf-8"))           # the away guard's entry, in the shape its installer writes
    d["hooks"].setdefault("PreToolUse", []).append({"matcher": "Bash|PowerShell", "hooks": [
        {"type": "command", "command": sys.executable, "args": ["-I", "-S", "-B", str(IFACE / "luke_guard.py")], "timeout": 5}]})
    s.write_text(json.dumps(d, indent=2), encoding="utf-8")
    return root, s


def tree(p):
    return {x.relative_to(p).as_posix(): hashlib.sha256(x.read_bytes()).hexdigest() for x in sorted(p.rglob("*")) if x.is_file() and "__pycache__" not in x.parts}


def run(root, *args):
    p = subprocess.run([sys.executable, str(root / "interface" / "luke_uninstall.py"), "--root", str(root), "--no-system", *args],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
                       stdin=subprocess.DEVNULL, env=dict(os.environ, PYTHONIOENCODING="utf-8"), cwd=str(TMP))
    return p.returncode, p.stdout + p.stderr


def gone(p, wait=10):
    end = time.time() + wait
    while time.time() < end and p.exists():
        time.sleep(0.3)
    return not p.exists()


# ---------------------------------------------------------------- dry run: says everything, changes nothing
root, s = make("dry")
before, sbefore = tree(TMP / "dry"), s.read_bytes()
code, out = run(root, "--dry-run", "--claude-settings", str(s), "--backup-to", str(TMP / "dry-backup"))
check(code == 0 and tree(TMP / "dry") == before and s.read_bytes() == sbefore and not (TMP / "dry-backup").exists(),
      "--dry-run changes nothing (folder, settings, no backup made)", out)
check(all(w in out for w in ("1. Stopping", "2. Taking out", "3. Your data", "4. Removing", "would move", "would delete")),
      "  ... and says every step", out)
check("My Assistant Profile.md" in out and "interface/luke_prefs.json" in out, "  ... naming your data", out)

# ---------------------------------------------------------------- a release install: keep data (the default)
root, s = make("rel")
code, out = run(root, "--yes", "--claude-settings", str(s), "--backup-to", str(TMP / "rel-backup"))
check(code == 0, "uninstall --yes finishes", out)
check(gone(root), "a release install's folder is removed entirely", out)
b = TMP / "rel-backup"
check(all((b / rel).is_file() and (b / rel).read_bytes() == data for rel, data in DATA.items()),
      "your profile, settings, memories, phones and recordings are in the backup folder, byte for byte", sorted(tree(b)) if b.exists() else "")
check(not (b / "models").exists() and not (b / "interface" / "server-venv").exists(), "  ... and nothing else (no models, no venv)")
check((TMP / "rel" / "sibling.txt").read_text() == "outside: never touched", "a file beside the install folder is untouched")
st = json.loads(s.read_text(encoding="utf-8"))
txt = json.dumps(st)
check("LUKE-session-events" not in txt and "luke_guard.py" not in txt and "someone-elses-hook" in txt and st.get("theme") == "dark",
      "Claude Code settings: Luke's hook entries gone, someone else's entry and other settings kept", txt)

# ---------------------------------------------------------------- --delete-data
root, s = make("del")
code, out = run(root, "--yes", "--delete-data", "--claude-settings", str(s), "--backup-to", str(TMP / "del-backup"))
check(code == 0 and gone(root) and not (TMP / "del-backup").exists(), "--delete-data: folder removed, no backup made", out)

# ---------------------------------------------------------------- a git checkout: the source tree stays
root, s = make("git", git=True)
code, out = run(root, "--yes", "--claude-settings", str(s), "--backup-to", str(TMP / "git-backup"))
left = tree(root) if root.exists() else {}
check(code == 0 and "interface/luke_server.py" in left and "README.md" in left and ".git/HEAD" in left
      and "interface/voice/__init__.py" in left, "a git checkout: source files and .git stay", sorted(left))
# changed on purpose (2026-12-20, 1.1.2): models, tools and voices stay in a git checkout unless asked
check(not any(k.startswith(("interface/server-venv/", "interface/logs/", "interface/update/")) for k in left)
      and "interface/luke_events.key" not in left,
      "  ... what setup made is removed (venv, logs, update, keys)", sorted(left))
check("models/m.gguf" in left and "tools/llama/x.exe" in left and "interface/voice/kokoro/m.onnx" in left
      and "kept the downloaded models" in out,
      "  ... the downloaded models, tools and voices are kept (and it says so) without a yes", out)
check(all((TMP / "git-backup" / rel).is_file() for rel in DATA) and "interface/luke_prefs.json" not in left,
      "  ... your data moved to the backup", sorted(left))
root, s = make("git2", git=True)
code, out = run(root, "--yes", "--delete-downloads", "--claude-settings", str(s), "--backup-to", str(TMP / "git2-backup"))
left = tree(root) if root.exists() else {}
check(code == 0 and not any(k.startswith(("models/", "tools/")) for k in left) and "interface/voice/kokoro/m.onnx" not in left
      and "interface/voice/__init__.py" in left and "interface/luke_server.py" in left,
      "--delete-downloads in a git checkout removes models, tools and voices, never the voice code or the source", sorted(left))
root, s = make("git3", git=True)
code, out = run(root, "--dry-run", "--claude-settings", str(s))
check(code == 0 and "kept the downloaded models" in out and (root / "models" / "m.gguf").is_file(),
      "a dry run in a git checkout says the downloads would be kept", out)

# ---------------------------------------------------------------- refusals
p = subprocess.run([sys.executable, str(IFACE / "luke_uninstall.py"), "--root", str(TMP / "rel"), "--yes", "--no-system"],
                   capture_output=True, text=True, encoding="utf-8", errors="replace")
code, out = p.returncode, p.stdout + p.stderr
check(code == 2 and "does not hold Luke" in out, "a folder that is not Luke is refused", out)
home_like = TMP / "home"
home_like.mkdir()
code, out = subprocess.run([sys.executable, str(IFACE / "luke_uninstall.py"), "--root", str(Path.home()), "--dry-run", "--no-system"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace").returncode, ""
check(code == 2, "the home folder itself is refused")
root, s = make("no")
p = subprocess.run([sys.executable, str(root / "interface" / "luke_uninstall.py"), "--root", str(root), "--no-system",
                    "--claude-settings", str(s)], input="n\nn\n", capture_output=True, text=True, encoding="utf-8", errors="replace")
check(p.returncode == 1 and "Nothing was changed" in p.stdout and root.exists() and "luke_guard.py" in s.read_text(encoding="utf-8"),
      "answering no: nothing is changed", p.stdout)

# ---------------------------------------------------------------- the wrappers
if os.name == "nt":
    root, s = make("bat")
    shutil.copy2(ROOT / "uninstall.bat", root / "uninstall.bat")
    p = subprocess.run(["cmd.exe", "/d", "/c", str(root / "uninstall.bat"), "--dry-run", "--no-system", "--claude-settings", str(s)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120, stdin=subprocess.DEVNULL)
    check(p.returncode == 0 and "[dry run] done" in p.stdout and root.exists(), "uninstall.bat --dry-run runs the uninstaller", p.stdout + p.stderr)
sh = shutil.which("sh") if os.name != "nt" else (r"C:\Program Files\Git\bin\sh.exe" if Path(r"C:\Program Files\Git\bin\sh.exe").exists() else None)
if sh:
    root, s = make("sh")
    shutil.copy2(ROOT / "uninstall.sh", root / "uninstall.sh")
    p = subprocess.run([sh, str(root / "uninstall.sh").replace("\\", "/"), "--dry-run", "--no-system", "--claude-settings", str(s)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120, stdin=subprocess.DEVNULL)
    check(p.returncode == 0 and "[dry run] done" in p.stdout and root.exists(), "uninstall.sh --dry-run runs the uninstaller", p.stdout + p.stderr)

shutil.rmtree(TMP, ignore_errors=True)
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
