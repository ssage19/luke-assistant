"""Adds (or removes) Luke's away guard to Claude Code's user settings (~/.claude/settings.json): one PreToolUse hook
for Bash and PowerShell that runs luke_guard.py. While away mode is off it answers nothing, so sessions behave exactly
as before. Nothing else in the file changes: it is edited as text, only where the entry goes, and before anything is
written the result is proved (taking the entry out of it again gives the settings back). A backup is kept beside it.

    Windows:        interface\\server-venv\\Scripts\\python.exe interface\\install_away_guard.py   install
    Linux, macOS:   interface/server-venv/bin/python interface/install_away_guard.py           install
    ... --remove  take it out again; --print  show what would be written; --settings PATH  another settings file (tests)

The entry runs the Python server-venv was made from, with -I -S -B, on luke_guard.py (exec form: no shell between,
the same on every system). An entry that is no longer right (the guard or Python has moved, or it runs another copy of
Luke) is replaced, and that is said: each copy's guard reads only its own away switch.
"""
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import install_session_events as SE  # noqa: E402  (the same text editing for both installers)
import luke_platform  # noqa: E402

GUARD = HERE / "luke_guard.py"
MARK = "luke_guard.py"
EVENT = "PreToolUse"


def base_python():
    """The Python server-venv was made from (pyvenv.cfg 'home'), as the session-events hook uses."""
    exe = luke_platform.base_python()
    if exe:
        return exe
    raise SystemExit("could not find the base Python in server-venv/pyvenv.cfg (run interface/setup.py first)")


def new_entry():
    return {"matcher": "Bash|PowerShell", "hooks": [{"type": "command", "command": base_python(),
                                                      "args": ["-I", "-S", "-B", str(GUARD)], "timeout": 5}]}


def _runs_guard(hook):
    return isinstance(hook, dict) and MARK in " ".join([str(hook.get("command") or "")] + [str(a) for a in hook.get("args") or []])


def ours(settings):
    """Every entry that runs a luke_guard.py: [(the group it is in, the hook)]."""
    hooks = settings.get("hooks") if isinstance(settings, dict) else None
    groups = hooks.get(EVENT) if isinstance(hooks, dict) else None
    return [(g, h) for g in (groups if isinstance(groups, list) else []) if isinstance(g, dict)
            for h in (g.get("hooks") if isinstance(g.get("hooks"), list) else []) if _runs_guard(h)]


def take_out(t):
    """The settings text without the guard's hooks. Only the hook itself goes; a group, a list or "hooks" goes with it
    when it held nothing else. -> (text, how many)."""
    n = 0
    while True:
        top = SE.skip_ws(t, 0)
        if top >= len(t) or t[top] != "{":
            raise ValueError("the settings are not a JSON object")
        rclose, root = SE.get_items(t, top)
        hi = SE.find_key(root, "hooks")
        if hi < 0 or t[root[hi]["val"]] != "{":
            return t, n
        hclose, events = SE.get_items(t, root[hi]["val"])
        ei = SE.find_key(events, EVENT)
        if ei < 0 or t[events[ei]["val"]] != "[":
            return t, n
        gclose, groups = SE.get_items(t, events[ei]["val"])
        cut = None
        for g, group in enumerate(groups):
            if t[group["val"]] != "{":
                continue
            _c, members = SE.get_items(t, group["val"])
            li = SE.find_key(members, "hooks")
            if li < 0 or t[members[li]["val"]] != "[":
                continue
            lclose, hooks = SE.get_items(t, members[li]["val"])
            x = next((x for x, h in enumerate(hooks) if _runs_guard(json.loads(t[h["val"]:h["end"]]))), None)
            if x is None:
                continue
            if len(hooks) > 1:                                   # hooks of yours in the same group
                cut = (members[li]["val"], lclose, hooks, x)
            elif len(groups) > 1:
                cut = (events[ei]["val"], gclose, groups, g)
            elif len(events) > 1:
                cut = (root[hi]["val"], hclose, events, ei)
            else:
                cut = (top, rclose, root, hi)
            break
        if cut is None:
            return t, n
        t = SE.remove_item_at(t, *cut)
        n += 1


def put_in(t, entry, unit, nl):
    top = SE.skip_ws(t, 0)
    rclose, root = SE.get_items(t, top)
    if SE.find_key(root, "hooks") < 0:
        t = SE.add_item(t, top, rclose, root, "hooks", {}, unit, nl)
        rclose, root = SE.get_items(t, top)
    h = root[SE.find_key(root, "hooks")]
    if t[h["val"]] != "{":
        raise ValueError('"hooks" in the settings is not an object')
    hclose, events = SE.get_items(t, h["val"])
    ei = SE.find_key(events, EVENT)
    if ei < 0:
        return SE.add_item(t, h["val"], hclose, events, EVENT, [entry], unit, nl)
    if t[events[ei]["val"]] != "[":
        raise ValueError(f'"{EVENT}" under hooks in the settings is not a list')
    gclose, groups = SE.get_items(t, events[ei]["val"])
    return SE.add_item(t, events[ei]["val"], gclose, groups, None, entry, unit, nl)


def _write_new(path, data, like=None):
    """A new file, private from the start, then with the rights of `like` (Linux, macOS)."""
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(data)
    if like is not None and not luke_platform.WINDOWS:
        shutil.copymode(like, path)


def main():
    args = sys.argv[1:]
    remove = "--remove" in args
    path = Path(args[args.index("--settings") + 1]) if "--settings" in args else Path.home() / ".claude" / "settings.json"
    if path.is_symlink():
        path = path.resolve()                      # a link into a dotfiles folder stays a link: its file is the one changed
    raw = path.read_bytes() if path.exists() else b""
    bom = b"\xef\xbb\xbf" if raw.startswith(b"\xef\xbb\xbf") else b""
    said = ""
    try:
        text = raw[len(bom):].decode("utf-8")
        if not text.strip():
            text = "{}\n"
        was = ours(json.loads(text))
        clean, n = take_out(text)
        if remove:
            if not n:
                print("the away guard is not installed")
                return
            new = clean
        else:
            entry = new_entry()
            if n == len(was) == 1 and was[0][1] == entry["hooks"][0] and was[0][0].get("matcher") == entry["matcher"]:
                print("the away guard is already installed")
                return
            for _g, h in was:
                for p in re.findall(r"[^\"']*luke_guard\.py", " ".join([str(h.get("command") or "")] * (not h.get("args")) + [str(a) for a in h.get("args") or [] if MARK in str(a)])):
                    p = Path(p.strip())
                    if p.exists() and p.resolve() != GUARD:
                        said = f"\nIt ran the copy of Luke in {p.parent} before: that copy's away mode holds nothing any more."
            nl = "\r\n" if "\r\n" in text else "\n" if ("\n" in text or len(text.strip()) <= 2) else ""
            m = re.search(r'(?m)^([ \t]+)"', text)
            new = put_in(clean, entry, m.group(1) if m else "  ", nl)
            back, k = take_out(new)                # proof: taking the entry out again must give the settings back
            if k != 1 or SE.canon(back, True) != SE.canon(clean, True) or ours(json.loads(new)) != [(entry, entry["hooks"][0])]:
                raise SystemExit("the result did not check out; nothing was changed")
        json.loads(new)
    except (ValueError, IndexError, AttributeError) as e:
        raise SystemExit(f"{path} is not JSON I can change ({e}); nothing was changed")
    if "--print" in args:
        print(new)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    body, backup = bom + new.encode("utf-8"), None
    if path.exists():
        backup = path.with_name(path.name + f".before-away-guard-{time.strftime('%Y%m%d-%H%M%S')}")
        k = 1
        while backup.exists():
            k += 1
            backup = path.with_name(path.name + f".before-away-guard-{time.strftime('%Y%m%d-%H%M%S')}-{k}")
        _write_new(backup, raw, path)
    tmp = path.with_name(f"{path.name}.luke-tmp-{os.getpid()}")
    try:
        _write_new(tmp, body, path if backup else None)
        # Claude Code saves this file itself now and then: if it did so in the last moment, stop rather than lose that
        if (path.read_bytes() if path.exists() else b"") != raw:
            raise SystemExit(f"{path} changed while this was running; nothing was changed, run it again")
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)
    did = "removed the away guard from " if remove else "repaired the away guard in " if was else "installed the away guard in "
    print(did + str(path) + said + (f"\nThe settings as they were: {backup}" if backup else ""))
    if not remove and json.loads(new).get("disableAllHooks") is True:
        print('Note: "disableAllHooks" is on in these settings, so no hook runs, the away guard included.')


if __name__ == "__main__":
    main()
