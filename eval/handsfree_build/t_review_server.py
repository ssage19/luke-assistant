"""Review fixes, server half. Dry plans (nothing opened) plus ONE real window in a scratch folder whose name holds a
typographic apostrophe: opened, asked for again (must not open twice), then closed by its own process id."""
import os
import subprocess
import sys
import time

import psutil

sys.path.insert(0, r"D:\LUKE\eval\handsfree_build")
from luke_http import post, get  # noqa: E402

ok = bad = 0


def check(name, cond, got=None):
    global ok, bad
    ok, bad = ok + bool(cond), bad + (not cond)
    print(("  ok   " if cond else "  FAIL ") + name + ("" if cond else f"   got: {got!r}"))


# 1. the user's real case, as a dry plan only (reads, opens nothing)
if "--real-plan" in sys.argv:
    r = post("/session_start", {"folder": r"D:\The Anchored", "session": "96814f46", "dry": True, "context": True})
    print("   plan:", {k: r.get(k) for k in ("mode", "session", "open", "needs_ok", "tag", "pid")})
    check("an open, unlinked conversation: a copy only with a yes (needs_ok), nothing opened",
          r.get("mode") != "fork" or (r.get("needs_ok") is True and not r.get("tag") and not r.get("pid")), r)

# 2. a folder with typographic apostrophes: nothing of its name is in the command line
F = "D:\\LUKE\\eval\\handsfree_build\\scratch\\Hale\u2019; Write-Output INJECTED; \u2019"
os.makedirs(F, exist_ok=True)
r = post("/session_start", {"folder": F, "fresh": True, "dry": True})
check("dry: the command holds no part of the folder's name", r.get("ok") and "INJECTED" not in r["command"] and "Hale" not in r["command"]
      and r["command"].startswith("$Host.UI.RawUI.WindowTitle = $env:LUKE_WINDOW_TITLE; & $env:LUKE_LAUNCHER"), r)
check("the title still names the folder", "INJECTED" in (r.get("title") or ""), r.get("title"))
# the command as PowerShell itself reads it: no statement but the two expected ones
ps = ("$e=$null;$t=$null;$a=[System.Management.Automation.Language.Parser]::ParseInput($env:CMD,[ref]$t,[ref]$e);"
      "'errors=' + $e.Count; 'statements=' + $a.EndBlock.Statements.Count; ($t | Where-Object { $_.Kind -eq 'Generic' -or $_.Kind -eq 'Identifier' } | ForEach-Object Text) -join ','")
out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], env=dict(os.environ, CMD=r["command"]), capture_output=True, text=True,
                     creationflags=subprocess.CREATE_NO_WINDOW).stdout.split()
print("   parsed:", out)
check("PowerShell parses it as two statements with no errors", "errors=0" in out and "statements=2" in out, out)

if "--open" in sys.argv:
    r1 = post("/session_start", {"folder": F, "fresh": True})
    print("   opened:", {k: r1.get(k) for k in ("ok", "mode", "tag", "pid", "message")})
    check("a real window opens in that folder", r1.get("ok") and r1.get("tag") and r1.get("pid"), r1)
    pid, tag = r1["pid"], r1["tag"]
    time.sleep(9)
    kids = [(c.pid, c.name()) for c in psutil.Process(pid).children(recursive=True)]
    print("   in the window:", kids)
    check("the launcher ran: Claude Code is running in it (not a parse error)", any(n.lower().startswith(("claude", "node")) for _, n in kids), kids)
    injected = subprocess.run([sys.executable, r"D:\LUKE\eval\handsfree_build\console_tool.py", "read", str(pid)], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout or ""
    check("nothing from the folder's name ran as a command", not any(l.strip() == "INJECTED" for l in injected.splitlines()), injected[-400:])
    s = get("/session_started?tag=" + tag)
    print("   started:", s)
    check("it is waiting at Claude Code's start-up prompt, not linked", s.get("waiting") is True and not s.get("linked") and not s.get("exited"), s)
    r2 = post("/session_start", {"folder": F, "fresh": True})
    check("asked for again while it is coming up: the same window, nothing new opened", r2.get("already") is True and r2.get("tag") == tag and not r2.get("pid"), r2)
    r3 = post("/session_start", {"folder": F, "fresh": True, "dry": True})
    check("... and the dry plan says so too", r3.get("already") is True and r3.get("tag") == tag, r3)
    # close OUR window, by process id only (its children first)
    p = psutil.Process(pid)
    for c in p.children(recursive=True):
        try: c.kill()
        except psutil.Error: pass
    try: p.kill()
    except psutil.Error: pass
    time.sleep(2.5)
    s = get("/session_started?tag=" + tag)
    print("   after closing:", s)
    check("a window closed before it linked is reported at once", bool(s.get("exited")) and not s.get("linked"), s)
    r4 = post("/session_start", {"folder": F, "fresh": True, "dry": True})
    check("after that a new request would open a window again", not r4.get("already"), r4)

print(f"\n{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
