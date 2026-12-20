"""install.bat / install.sh --dry-run (2026-12-18): what each says it would do, with Python and Claude Code present or
(pretended) missing. Nothing is installed, started or changed: the dry run only prints.
    python t_install_dry.py
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "interface" / "luke_server.py").exists())
sys.stdout.reconfigure(encoding="utf-8")
ok = bad = 0


def check(c, what, extra=""):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    print(("ok   " if c else "FAIL ") + what + ("" if c else f"   [{str(extra)[-600:]}]"), flush=True)


def run(args, pretend=""):
    env = dict(os.environ, LUKE_INSTALL_PRETEND=pretend)
    if os.name == "nt":
        cmd = ["cmd.exe", "/d", "/c", str(ROOT / "install.bat")] + args
    else:
        cmd = ["sh", str(ROOT / "install.sh")] + args
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=120, env=env, cwd=str(ROOT), stdin=subprocess.DEVNULL)
    return p.returncode, p.stdout + p.stderr


before = sorted(x.name for x in (ROOT / "interface").iterdir())
code, out = run(["--dry-run"], "python claude")
check(code == 0 and "[dry run] done: nothing was changed." in out, "dry run, both missing: finishes, says nothing changed", out)
if os.name == "nt":
    check("winget install -e --id Python.Python.3.11" in out, "Python missing: says it would install it with winget", out)
    check("irm https://claude.ai/install.ps1 | iex" in out, "Claude Code missing: Anthropic's official PowerShell installer", out)
    check('setup.py" --no-profile' in out and "install_desktop.ps1" in out and "luke_ctl.py\" start" in out,
          "then setup.py (the wizard asks the name), the shortcut, and starting Luke", out)
else:
    check("curl -fsSL https://claude.ai/install.sh | bash" in out, "Claude Code missing: Anthropic's official installer", out)
    check("setup.py --no-profile" in out and "luke.sh start" in out, "then setup.py and starting Luke", out)
check(out.count("would ask") == 2, "asks before installing either (never silently)", out)
code, out = run(["--dry-run"])
check(code == 0 and "would ask" not in out or "not found" in out, "nothing pretended: what is there is reported as found", out)
check(sorted(x.name for x in (ROOT / "interface").iterdir()) == before, "nothing was created in interface/")
code, out = run(["--help"])
check(code == 0 and "--dry-run" in out, "--help")
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
