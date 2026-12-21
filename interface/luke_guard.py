"""Luke's away guard: a Claude Code PreToolUse hook for Bash and PowerShell (installed by install_away_guard.py).

While away mode is on (interface\\luke_away.json, switched from the phone or Luke's window), a command that could do
lasting damage is sent to the permission prompt even in auto mode ({"permissionDecision": "ask"}): the session waits,
the prompt shows on the phone, and the user answers it there or at the PC. Everything else, and everything while away
mode is off, gets no answer from this hook at all, so the session's own permission rules decide as before.
Standard library only; run as  python -I -S -B luke_guard.py  so nothing from the project folder is ever loaded.
Never fails closed by accident: any error prints nothing and exits 0.
"""
import json
import os
import re
import sys

AWAY = os.path.join(os.path.dirname(os.path.abspath(__file__)), "luke_away.json")
LOGS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")     # the record (1.3): timeline.jsonl

RISKY = [
    (r"\bgit\s+push\b[^\n;&|]*(?:\s-f\b|--force\b|--force-with-lease\b|--delete\b|\s:\S)", "a force push or a deleted remote branch"),
    (r"\bgit\s+reset\s+[^\n;&|]*--hard\b", "a hard reset (throws away changes)"),
    (r"\bgit\s+clean\s+[^\n;&|]*-[a-z]*f", "git clean (deletes untracked files)"),
    (r"\bgit\s+branch\s+[^\n;&|]*-D\b", "a forced branch delete"),
    (r"\bgit\s+(?:checkout|restore)\s+(?:--\s+)?\.(?:\s|$)", "discarding all uncommitted changes"),
    (r"\bgit\s+filter-(?:branch|repo)\b|\bgit\s+rebase\b[^\n;&|]*\s(?:main|master)\b", "rewriting history"),
    (r"\brm\s+(?:-[a-zA-Z]*[rR][a-zA-Z]*\s|--recursive\b)", "a recursive delete"),
    (r"\bRemove-Item\b[^\n;|]*-Recurse\b|\b(?:rd|rmdir)\s+/s\b|\bdel\s+[^\n]*?/s\b", "a recursive delete"),
    (r"\b(?:npm|pnpm|yarn)\s+publish\b|\btwine\s+upload\b|\bcargo\s+publish\b|\bgh\s+release\s+create\b|\bvsce\s+publish\b",
     "publishing a package or release"),
    (r"\bgh\s+repo\s+(?:delete|archive|edit\s[^\n]*--visibility)\b", "changing or deleting a GitHub repository"),
    (r"\bDROP\s+(?:TABLE|DATABASE|SCHEMA)\b|\bTRUNCATE\s+TABLE\b", "dropping database data"),
    (r"\b(?:curl|wget|iwr|irm|Invoke-WebRequest|Invoke-RestMethod)\b[^\n]*\|\s*(?:sh|bash|iex|Invoke-Expression)\b",
     "running a script straight from the internet"),
    (r"\bshutdown(?:\.exe)?\s+[/-][srhpf]\b|\b(?:Stop-Computer|Restart-Computer|Clear-Disk|Format-Volume|diskpart)\b|\bformat\s+[A-Za-z]:",
     "shutting down or formatting a drive"),
]


def main():
    try:
        raw = sys.stdin.read()
    except Exception:  # noqa: BLE001
        return
    try:
        with open(AWAY, encoding="utf-8") as fh:
            if not json.load(fh).get("on"):
                return
    except (OSError, ValueError):
        return
    try:
        ev = json.loads(raw or "{}")
    except ValueError:
        return
    if ev.get("tool_name") not in ("Bash", "PowerShell"):
        return
    cmd = str((ev.get("tool_input") or {}).get("command") or "")
    for pat, what in RISKY:
        if re.search(pat, cmd, re.I if "DROP" not in pat else 0):
            sys.stdout.write(json.dumps({"hookSpecificOutput": {
                "hookEventName": "PreToolUse", "permissionDecision": "ask",
                "permissionDecisionReason": f"Luke's away mode: this is {what}, so it waits for your answer."}}))
            sys.stdout.flush()
            _ledger(cmd, str(ev.get("cwd") or ""))
            return


SUBCOMMANDS = ("git", "npm", "pnpm", "yarn", "cargo", "gh", "docker", "pip", "uv", "dotnet", "go", "kubectl", "terraform")


def brief(cmd):
    """The program and, for git and the like, its subcommand: "git push". Never the rest of the command line."""
    words = re.findall(r"[^\s\"'`;&|()<>]+", cmd)
    for i, w in enumerate(words):
        if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", w):           # FOO=bar before the program
            continue
        prog = re.split(r"[\\/]", w)[-1]
        prog = re.sub(r"(?i)\.(exe|cmd|bat|ps1)$", "", prog)[:30]
        nxt = words[i + 1] if i + 1 < len(words) else ""
        if prog.lower() in SUBCOMMANDS and re.fullmatch(r"[a-z][a-z-]{0,20}", nxt):
            return f"{prog} {nxt}"
        return prog
    return "a command"


def _ledger(cmd, cwd):
    """The record (1.3): one line in logs\\timeline.jsonl beside this file. Never fails the hook."""
    try:
        import secrets
        import time
        name = os.path.basename(os.path.normpath(cwd)) if cwd else ""
        line = f"Away mode held “{brief(cmd)}”" + (f" in {name}" if name else "") + " for your yes"
        e = {"t": round(time.time(), 1), "kind": "act", "action": "guard", "id": "a" + secrets.token_hex(5),
             "line": line[:140], "who": "system", "said": "", "folder": cwd[:400], "name": name[:80], "result": "asked",
             "undo": None, "undone": False}
        os.makedirs(LOGS, exist_ok=True)
        with open(os.path.join(LOGS, "timeline.jsonl"), "a", encoding="utf-8") as fh:
            fh.write(json.dumps(e, ensure_ascii=False) + "\n")
    except Exception:  # noqa: BLE001
        pass


if __name__ == "__main__":
    try:
        main()
    except Exception:  # noqa: BLE001
        pass
    sys.exit(0)
