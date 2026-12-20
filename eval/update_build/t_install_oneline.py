"""The one-line installers, install.ps1 (Windows) and install.sh's download mode (Linux, macOS, Git Bash), against a
stand-in GitHub on 127.0.0.1 (2026-12-19). The package they download holds a stub install.bat / install.sh, so the
"set up" step only prints; nothing is installed on this PC, and every folder is a temporary one.
    python t_install_oneline.py
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "interface" / "luke_server.py").exists())
sys.path.insert(0, str(HERE))
from fakegh import FakeGitHub  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
ok = bad = 0


def check(c, what, extra=""):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    print(("ok   " if c else "FAIL ") + what + ("" if c else f"   [{str(extra)[-900:]}]"), flush=True)


TMP = Path(tempfile.mkdtemp(prefix="luke-oneline-"))
GH = FakeGitHub().start()
PKG = {"interface/luke_server.py": b"# stub\n", "interface/setup.py": b"# stub\n",
       "install.bat": b"@echo off\r\necho STUB INSTALLER RAN %*\r\n",
       "install.sh": b"#!/bin/sh\necho \"STUB INSTALLER RAN $*\"\n", "README.md": b"hi\n"}
GH.publish("1.2.0", PKG)
ENV = dict(os.environ, LUKE_INSTALL_API=GH.base, PYTHONIOENCODING="utf-8")
for k in ("LUKE_DIR", "LUKE_GIT", "LUKE_DRY_RUN", "LUKE_YES", "LUKE_VERSION"):
    ENV.pop(k, None)


def ps(args, env=None, stdin_script=False):
    if stdin_script:                                       # exactly as `irm … | iex` runs it: the text, no file
        cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command",
               f"Get-Content -Raw -LiteralPath '{ROOT / 'install.ps1'}' | Invoke-Expression"]
    else:
        cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ROOT / "install.ps1"), *args]
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180,
                       env=env or ENV, stdin=subprocess.DEVNULL, cwd=str(TMP))
    return p.returncode, p.stdout + p.stderr


def find_bash():
    if os.name != "nt":
        return shutil.which("bash") or shutil.which("sh")
    for c in (r"C:\Program Files\Git\bin\bash.exe", r"C:\Program Files\Git\usr\bin\bash.exe"):
        if Path(c).exists():
            return c
    return None                                            # never System32\bash.exe (WSL): another file system


def sh(args, env=None):
    bash = find_bash()
    # piped, as `curl … | bash -s -- args`: the script comes on stdin, so $0 is "bash" and there is no folder beside it
    p = subprocess.run([bash, "-s", "--", *args], input=(ROOT / "install.sh").read_text(encoding="utf-8"),
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180,
                       env=env or ENV, cwd=str(TMP))
    return p.returncode, p.stdout + p.stderr


def posix(p):
    s = str(p)
    if os.name == "nt" and len(s) > 1 and s[1] == ":":
        return "/" + s[0].lower() + s[2:].replace("\\", "/")
    return s


# ---------------------------------------------------------------- install.ps1
if os.name == "nt":
    d = TMP / "ps-dry" / "LUKE"
    code, out = ps(["-Dir", str(d), "-DryRun"])
    check(code == 0 and "checksum matches" in out and "would unpack" in out and "[dry run] done" in out and not d.exists(),
          "install.ps1 -DryRun: finds 1.2.0, downloads and checks it, changes nothing", out)
    check("LUKE 1.2.0" in out and "1. Finding" in out and "2. Downloading" in out and "3. Unpacking" in out and "4. Setting" in out,
          "  ... every step said in plain words", out)
    d = TMP / "ps-real" / "LUKE"
    code, out = ps(["-Dir", str(d), "-Yes"])
    check(code == 0 and (d / "interface" / "luke_server.py").is_file() and (d / "VERSION").read_text().strip() == "1.2.0",
          "install.ps1: unpacked into the chosen folder", out)
    check("STUB INSTALLER RAN --yes" in out, "  ... and ran that folder's install.bat (with --yes)", out)
    inst = (d / "interface" / "update" / "installed.json")
    check(inst.is_file() and '"1.2.0"' in inst.read_text(encoding="utf-8-sig") and "interface/luke_server.py" in inst.read_text(encoding="utf-8-sig"),
          "  ... and recorded the release's files for later updates", inst.read_text(encoding="utf-8-sig") if inst.exists() else "")
    check(not any(p.name.startswith(".luke-unpack") for p in d.parent.iterdir()), "  ... no unpacking folder left behind")
    code, out = ps(["-Dir", str(d)])
    check(code == 0 and "already" in out and "STUB INSTALLER RAN" in out, "run again: says he is installed and repairs", out)
    e = dict(ENV, LUKE_DIR=str(TMP / "ps-iex" / "LUKE"), LUKE_DRY_RUN="1")
    code, out = ps([], env=e, stdin_script=True)
    check("checksum matches" in out and "[dry run] done" in out and "ps-iex" in out, "as `irm | iex` (no file, choices from the environment)", out)
    GH.publish("1.2.0", PKG, sha="0" * 64)
    d = TMP / "ps-bad" / "LUKE"
    code, out = ps(["-Dir", str(d), "-Yes"])
    check(code != 0 and "does not match its published checksum" in out and not d.exists(), "a checksum mismatch: refused, nothing installed", out)
    GH.publish("1.2.0", PKG, extra={"luke-1.2.0/../../evil.txt": b"x"})
    code, out = ps(["-Dir", str(d), "-Yes"])
    check(code != 0 and "unsafe entry" in out and not d.exists() and not (TMP / "evil.txt").exists(), "an entry outside the folder: refused", out)
    GH.publish("1.2.0", PKG, url_of=lambda n: f"{GH.base}/other/repo/releases/download/v1.2.0/{n}")
    code, out = ps(["-Dir", str(d), "-Yes"])
    check(code != 0 and "Refused" in out and not d.exists(), "a download address that is not the repository's release: refused", out)
    GH.publish("1.2.0", PKG)
    GH.status = 404
    code, out = ps(["-Dir", str(d), "-Yes"])
    check(code != 0 and "private" in out and "git clone" in out and not d.exists(), "a private repository: says so, suggests git", out)
    GH.status = 200
    full = TMP / "ps-full"
    full.mkdir()
    (full / "mine.txt").write_text("keep")
    code, out = ps(["-Dir", str(full), "-Yes"])
    check(code != 0 and "already holds other files" in out and (full / "mine.txt").read_text() == "keep", "a folder with other files: refused", out)
    e = dict(ENV, LUKE_INSTALL_API="https://example.com")
    code, out = ps(["-Dir", str(d), "-DryRun"], env=e)
    check(code != 0 and "tests" in out, "the test stand-in address is refused unless it is 127.0.0.1", out)
else:
    print("skip install.ps1: Windows only")

# ---------------------------------------------------------------- install.sh, download mode
bash = find_bash()
if bash:
    d = TMP / "sh-dry" / "luke"
    code, out = sh(["--dir", posix(d), "--dry-run"])
    check(code == 0 and "checksum matches" in out and "would unpack" in out and "[dry run] done" in out and not d.exists(),
          "install.sh (piped) --dry-run: downloads, checks, changes nothing", out)
    d = TMP / "sh-real" / "luke"
    code, out = sh(["--dir", posix(d), "--yes"])
    check(code == 0 and (d / "interface" / "luke_server.py").is_file() and "STUB INSTALLER RAN --yes" in out,
          "install.sh (piped): unpacked and ran that folder's install.sh", out)
    inst = d / "interface" / "update" / "installed.json"
    check(inst.is_file() and '"interface/luke_server.py"' in inst.read_text(), "  ... recorded the release's files", inst.read_text() if inst.exists() else "")
    GH.publish("1.2.0", PKG, sha="0" * 64)
    d = TMP / "sh-bad" / "luke"
    code, out = sh(["--dir", posix(d), "--yes"])
    check(code != 0 and "does not match its published checksum" in out and not d.exists(), "install.sh: a checksum mismatch is refused", out)
    GH.publish("1.2.0", PKG, extra={"luke-1.2.0/../../evil.txt": b"x"})
    code, out = sh(["--dir", posix(d), "--yes"])
    check(code != 0 and "unsafe entry" in out and not d.exists(), "install.sh: an entry outside the folder is refused", out)
    GH.publish("1.2.0", PKG)
    GH.status = 404
    code, out = sh(["--dir", posix(d), "--yes"])
    check(code != 0 and "private" in out and not d.exists(), "install.sh: a private repository is said plainly", out)
    GH.status = 200
    code, out = sh(["--dir", posix(d), "--dry-run"], env=dict(ENV, LUKE_INSTALL_API="https://example.com"))
    check(code != 0 and "tests only" in out, "install.sh: the test address must be 127.0.0.1", out)
else:
    print("skip install.sh download mode: no bash here")

GH.stop()
shutil.rmtree(TMP, ignore_errors=True)
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
