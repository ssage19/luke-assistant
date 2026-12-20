"""Adds (or removes) Luke's away guard to Claude Code's user settings (~/.claude/settings.json): one PreToolUse hook
for Bash and PowerShell that runs luke_guard.py. While away mode is off it answers nothing, so sessions behave exactly
as before. Nothing else in the file changes: the file is read as JSON, the entry is added, and the result is written
only if putting the file back without the entry gives the original bytes; a backup is kept beside it.

    Windows:        interface\\server-venv\\Scripts\\python.exe interface\\install_away_guard.py   install
    Linux, macOS:   interface/server-venv/bin/python interface/install_away_guard.py           install
    ... --remove  take it out again; --print  show what would be written; --settings PATH  another settings file (tests)

The entry runs the Python server-venv was made from, with -I -S -B, on luke_guard.py (exec form: no shell between,
the same on every system).
"""
import json
import os
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import luke_platform  # noqa: E402

GUARD = HERE / "luke_guard.py"
MARK = "luke_guard.py"


def base_python():
    """The Python server-venv was made from (pyvenv.cfg 'home'), as the session-events hook uses."""
    exe = luke_platform.base_python()
    if exe:
        return exe
    raise SystemExit("could not find the base Python in server-venv/pyvenv.cfg (run interface/setup.py first)")


def dump(obj):
    return json.dumps(obj, indent=2, ensure_ascii=False)


def is_ours(entry):
    return any(MARK in " ".join([str(h.get("command") or "")] + [str(a) for a in (h.get("args") or [])])
               for h in (entry.get("hooks") or []) if isinstance(h, dict))


def main():
    args = sys.argv[1:]
    path = Path(args[args.index("--settings") + 1]) if "--settings" in args else Path.home() / ".claude" / "settings.json"
    raw = path.read_text(encoding="utf-8") if path.exists() else "{}"
    try:
        cur = json.loads(raw)
    except ValueError:
        raise SystemExit(f"{path} is not JSON I can read; nothing was changed")
    nl = "\r\n" if "\r\n" in raw else "\n"
    trail = raw[len(raw.rstrip()):]
    had_hooks = "hooks" in cur
    hooks = cur.setdefault("hooks", {}) if "--remove" not in args else cur.get("hooks", {})
    pre = hooks.get("PreToolUse", []) if isinstance(hooks, dict) else []
    kept = [e for e in pre if not is_ours(e)]
    if "--remove" in args:
        if len(kept) == len(pre):
            print("the away guard is not installed")
            return
        if kept:
            hooks["PreToolUse"] = kept
        else:
            hooks.pop("PreToolUse", None)
        if not hooks:
            cur.pop("hooks", None)             # nothing of anyone's is left under "hooks" (as the session-events installer does)
        new = dump(cur).replace("\n", nl) + trail
    else:
        if len(kept) != len(pre):
            print("the away guard is already installed")
            return
        entry = {"matcher": "Bash|PowerShell", "hooks": [{"type": "command", "command": base_python(),
                                                           "args": ["-I", "-S", "-B", str(GUARD)], "timeout": 5}]}
        hooks["PreToolUse"] = pre + [entry]
        new = dump(cur).replace("\n", nl) + trail
        # proof: taking the entry out again must give the file exactly as it was
        back = json.loads(new)
        back["hooks"]["PreToolUse"] = [e for e in back["hooks"]["PreToolUse"] if not is_ours(e)]
        if not back["hooks"]["PreToolUse"]:
            del back["hooks"]["PreToolUse"]
        if not had_hooks and not back["hooks"]:
            del back["hooks"]                  # the file had no "hooks" at all: taking the entry out leaves none either
        if raw.strip() and dump(back).replace("\n", nl) + trail != raw:
            raise SystemExit("writing the entry would also reformat other parts of the settings file; nothing was changed")
    if "--print" in args:
        print(new)
        return
    if path.exists():
        shutil.copyfile(path, path.with_name(path.name + f".before-away-guard-{time.strftime('%Y%m%d-%H%M%S')}"))
    tmp = path.with_suffix(".tmp")
    tmp.write_text(new, encoding="utf-8", newline="")
    os.replace(tmp, path)
    print(("removed the away guard from " if "--remove" in args else "installed the away guard in ") + str(path))


if __name__ == "__main__":
    main()
