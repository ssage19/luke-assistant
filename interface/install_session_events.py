"""Lets every Claude Code session tell Luke what it is doing, the moment it happens: started, working, waiting for your
permission, finished, closed. Luke's board then shows it at once instead of working it out from the transcript later.
The same installer for Windows, Linux and macOS (2026-12-18); on Windows install_session_events.ps1 does the same job
and writes the same entries, so either one recognises and refreshes what the other wrote.

    python install_session_events.py              add (or refresh) Luke's entries in your Claude Code settings
    python install_session_events.py --what-if    show what would change; change nothing
    python install_session_events.py --remove     take Luke's entries out again and leave everything else as it was
    other switches: --settings-path <file> (another settings file; tests), --port <n> (Luke's port),
                    --print (Luke's entries as JSON; changes nothing), --python <file> (the Python the hook runs)

What it adds: under "hooks" in ~/.claude/settings.json, one entry for each of SessionStart, UserPromptSubmit,
PermissionRequest, Notification, Stop, StopFailure and SessionEnd. Each runs one small command, Luke's own
interface/luke_hook.py, which cuts the event down (no prompt, no reply, no command line, no file contents) and posts
the few plain fields Luke uses to 127.0.0.1:<port> on this machine. The command prints nothing, always reports success
and gives up after about a second; all but SessionEnd run in the background.

    Windows:       cmd.exe /d /c "<python.exe> -I -S -B <luke_hook.py> LUKE-session-events/2 <url> >NUL 2>&1 & exit /b 0"
    Linux, macOS:  /bin/sh -c "'<python3>' -I -S -B '<luke_hook.py>' LUKE-session-events/2 <url> >/dev/null 2>&1; exit 0"

<python> is the Python server-venv was made from (pyvenv.cfg "home"): it starts faster than the environment's own
launcher, and with -I -S -B it needs nothing from it. Luke's entries are recognised by the words LUKE-session-events
together with /session_event in their command.

Every other setting and every hook of your own is left exactly as it is: the file is edited as text, only at the
places Luke's entries go, and before anything is written the result is proved: taking Luke's entries out of it again
must give back the settings as they were. A copy of the file is saved beside it first (settings.json.luke-backup-<time>).
Sessions that are already open may need to be closed and started again before they report. Standard library only.
"""
import argparse
import json
import os
import re
import shlex
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import luke_platform  # noqa: E402

MARK = "LUKE-session-events"
ROUTE = "/session_event"
EVENTS = ("SessionStart", "UserPromptSubmit", "PermissionRequest", "Notification", "Stop", "StopFailure", "SessionEnd")
NOTICES = "permission_prompt|idle_prompt|elicitation_dialog|elicitation_url_dialog|agent_needs_input"
WIN_BAD = re.compile(r'[\s&|<>^%"()!;,=]')        # what cmd.exe could misread in an unquoted path (as the .ps1 refuses)


class Refused(Exception):
    """Nothing was changed, for the reason given."""


# ---------------------------------------------------------------- the command
def hook_python(override=None):
    if override:
        p = Path(override)
        if not p.is_absolute() or not p.is_file():
            raise Refused(f"{override} is not a Python program I can find")
        return str(p)
    py = luke_platform.base_python()
    if py:
        return py
    venv_py = luke_platform.venv_python()
    if venv_py.is_file():
        return str(venv_py)
    raise Refused("The Python that Luke runs on (interface/server-venv) was not found. Run interface/setup.py first.")


def command_for(port, python, hook=None, windows=None):
    """(command, args) of one entry: exec form, the same shape Claude Code is given on every system."""
    windows = luke_platform.WINDOWS if windows is None else windows
    hook = str(hook or HERE / "luke_hook.py")
    url = f"http://127.0.0.1:{int(port)}{ROUTE}"
    if windows:
        cmd_exe = str(Path(os.environ.get("SystemRoot") or r"C:\Windows") / "System32" / "cmd.exe")
        for p in (python, hook):
            if WIN_BAD.search(p):
                raise Refused(f"The path '{p}' has a space or a character the hook command cannot carry.")
        return cmd_exe, ["/d", "/c", f"{python} -I -S -B {hook} {MARK}/2 {url} >NUL 2>&1 & exit /b 0"]
    for p in (python, hook):
        if any(ord(c) < 32 for c in p):
            raise Refused(f"The path {p!r} holds a control character.")
    return "/bin/sh", ["-c", f"{shlex.quote(python)} -I -S -B {shlex.quote(hook)} {MARK}/2 {url} >/dev/null 2>&1; exit 0"]


def new_group(event, command, args):
    h = {"type": "command", "command": command, "args": list(args)}
    if event == "SessionEnd":
        h["timeout"] = 1                    # a session that is closing cannot leave it running
    else:
        h["async"] = True
        h["timeout"] = 2
    g = {}
    if event == "Notification":
        g["matcher"] = NOTICES
    g["hooks"] = [h]
    return g


# ---------------------------------------------------------------- writing JSON (as install_session_events.ps1 does)
def json_str(s):
    out = ['"']
    for ch in s:
        n = ord(ch)
        if ch == '"':
            out.append('\\"')
        elif ch == "\\":
            out.append("\\\\")
        elif n < 32:
            out.append("\\u%04x" % n)
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


def fmt(v, indent, unit, nl):
    """nl empty: on one line. Otherwise each nested line starts with indent plus one unit per level."""
    if isinstance(v, str):
        return json_str(v)
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    inner = indent + unit
    if isinstance(v, dict):
        parts = [json_str(str(k)) + ": " + fmt(x, inner, unit, nl) for k, x in v.items()]
        if not nl:
            return "{" + ", ".join(parts) + "}"
        return "{" + nl + inner + ("," + nl + inner).join(parts) + nl + indent + "}"
    parts = [fmt(x, inner, unit, nl) for x in v]
    short = ", ".join(parts)
    if not nl or (len(short) < 60 and "{" not in short):
        return "[" + short + "]"
    return "[" + nl + inner + ("," + nl + inner).join(parts) + nl + indent + "]"


# ---------------------------------------------------------------- reading JSON as text, so nothing else moves
def skip_ws(t, i):
    while i < len(t) and t[i] in " \t\r\n":
        i += 1
    return i


def skip_string(t, i):
    i += 1
    while i < len(t):
        c = t[i]
        if c == "\\":
            i += 2
            continue
        if c == '"':
            return i + 1
        i += 1
    raise ValueError("a text value is not closed")


def skip_value(t, i):
    if i >= len(t):
        raise ValueError("the file ends too soon")
    c = t[i]
    if c == '"':
        return skip_string(t, i)
    if c in "{[":
        depth = 0
        while i < len(t):
            c = t[i]
            if c == '"':
                i = skip_string(t, i)
                continue
            if c in "{[":
                depth += 1
            elif c in "}]":
                depth -= 1
                if depth == 0:
                    return i + 1
            i += 1
        raise ValueError("a bracket is not closed")
    s = i
    while i < len(t) and t[i] not in ",}] \t\r\n":
        i += 1
    if i == s:
        raise ValueError(f"a value is missing at character {i}")
    return i


def get_items(t, open_at):
    """The members of the object or list that opens at open_at: (index of its closing bracket, [member])."""
    is_obj = t[open_at] == "{"
    close_ch = "}" if is_obj else "]"
    items = []
    i = skip_ws(t, open_at + 1)
    if i < len(t) and t[i] == close_ch:
        return i, items
    while True:
        if i >= len(t):
            raise ValueError("the file ends too soon")
        start, key = i, None
        if is_obj:
            if t[i] != '"':
                raise ValueError(f"a name was expected at character {i}")
            ke = skip_string(t, i)
            key = t[i + 1:ke - 1]
            i = skip_ws(t, ke)
            if i >= len(t) or t[i] != ":":
                raise ValueError(f"a colon was expected at character {i}")
            i = skip_ws(t, i + 1)
        vs = i
        e = skip_value(t, i)
        items.append({"key": key, "start": start, "val": vs, "end": e})
        i = skip_ws(t, e)
        if i < len(t) and t[i] == ",":
            i = skip_ws(t, i + 1)
            continue
        if i < len(t) and t[i] == close_ch:
            return i, items
        raise ValueError(f"a comma or a closing bracket was expected at character {i}")


def find_key(items, name):
    return next((k for k, it in enumerate(items) if it["key"] == name), -1)


def line_indent(t, i):
    ls = t.rfind("\n", 0, i) + 1 if i > 0 else 0
    j = ls
    while j < len(t) and t[j] in " \t":
        j += 1
    return t[ls:j], j == i


def remove_item_at(t, open_at, close, items, idx):
    """Takes member idx out of the container that opens at open_at, with the comma and space that belonged to it."""
    it = items[idx]
    if len(items) == 1:
        return t[:open_at + 1] + t[close:]
    if idx > 0:
        frm = items[idx - 1]["end"]
        return t[:frm] + t[it["end"]:]
    return t[:it["start"]] + t[items[1]["start"]:]


def add_item(t, open_at, close, items, key, value, unit, nl):
    """Adds a member after the last one of the container that opens at open_at. key is None for a list."""
    lead = "" if key is None else json_str(key) + ": "
    if items:
        last = items[-1]
        ind, own_line = line_indent(t, last["start"])
        if nl and own_line:
            ins = "," + nl + ind + lead + fmt(value, ind, unit, nl)
        else:
            ins = ", " + lead + fmt(value, "", unit, "")
        return t[:last["end"]] + ins + t[last["end"]:]
    if not nl:
        return t[:open_at + 1] + lead + fmt(value, "", unit, "") + t[close:]
    base = line_indent(t, open_at)[0]
    inner = nl + base + unit + lead + fmt(value, base + unit, unit, nl) + nl + base
    return t[:open_at + 1] + inner + t[close:]


def is_lukes(piece):
    return MARK in piece and ROUTE in piece


def remove_luke(t):
    """Takes out every entry of Luke's, and a list or "hooks" object that held nothing else. -> (text, how many)."""
    removed = 0
    while True:
        top = skip_ws(t, 0)
        if top >= len(t) or t[top] != "{":
            raise ValueError("the settings are not a JSON object")
        rclose, root = get_items(t, top)
        hi = find_key(root, "hooks")
        if hi < 0:
            break
        h = root[hi]
        if t[h["val"]] != "{":
            break
        hclose, hs = get_items(t, h["val"])
        found = False
        for e, ev in enumerate(hs):
            if found:
                break
            if t[ev["val"]] != "[":
                continue
            gclose, gs = get_items(t, ev["val"])
            for g, gi in enumerate(gs):
                if found:
                    break
                if t[gi["val"]] != "{" or not is_lukes(t[gi["start"]:gi["end"]]):
                    continue
                goclose, go = get_items(t, gi["val"])
                li = find_key(go, "hooks")
                if li < 0 or t[go[li]["val"]] != "[":
                    continue
                lclose, ls = get_items(t, go[li]["val"])
                for x, one in enumerate(ls):
                    if not is_lukes(t[one["start"]:one["end"]]):
                        continue
                    found = True
                    removed += 1
                    if len(ls) > 1:                                    # the group has hooks of yours too
                        t = remove_item_at(t, go[li]["val"], lclose, ls, x)
                    elif len(gs) > 1:
                        t = remove_item_at(t, ev["val"], gclose, gs, g)
                    elif len(hs) > 1:
                        t = remove_item_at(t, h["val"], hclose, hs, e)
                    else:
                        t = remove_item_at(t, top, rclose, root, hi)
                    break
        if not found:
            break
    return t, removed


def add_luke(t, unit, nl, command, args):
    top = skip_ws(t, 0)
    rclose, root = get_items(t, top)
    if find_key(root, "hooks") < 0:
        t = add_item(t, top, rclose, root, "hooks", {}, unit, nl)
    for e in EVENTS:
        rclose, root = get_items(t, top)
        h = root[find_key(root, "hooks")]
        if t[h["val"]] != "{":
            raise ValueError('"hooks" in the settings is not an object')
        hclose, hs = get_items(t, h["val"])
        ei = find_key(hs, e)
        if ei < 0:
            t = add_item(t, h["val"], hclose, hs, e, [new_group(e, command, args)], unit, nl)
            continue
        ev = hs[ei]
        if t[ev["val"]] != "[":
            raise ValueError(f'"{e}" under hooks in the settings is not a list')
        gclose, gs = get_items(t, ev["val"])
        t = add_item(t, ev["val"], gclose, gs, None, new_group(e, command, args), unit, nl)
    return t


def canon(t, no_empty_hooks=False):
    """The settings as data, for comparing: what they say, not how they are spaced."""
    o = json.loads(t)
    if no_empty_hooks and isinstance(o, dict) and isinstance(o.get("hooks"), dict):
        h = o["hooks"]
        for k in [k for k, v in h.items() if isinstance(v, list) and not v]:
            del h[k]
        if not h:
            del o["hooks"]
    return json.dumps(o, ensure_ascii=False)


def is_current(t, removed, command, args):
    """Luke's entries are there, entry for entry as this installer would write them."""
    if removed != len(EVENTS):
        return False
    o = json.loads(t)
    hooks = o.get("hooks") if isinstance(o, dict) else None
    if not isinstance(hooks, dict):
        return False
    for e in EVENTS:
        want = json.dumps(new_group(e, command, args))
        if sum(1 for g in hooks.get(e) or [] if json.dumps(g) == want) != 1:
            return False
    return True


# ---------------------------------------------------------------- the file
def plan(raw_bytes, remove, command, args):
    """-> (new text or None when nothing is to change, message, bom). Raises Refused."""
    bom = raw_bytes.startswith(b"\xef\xbb\xbf")
    try:
        orig = raw_bytes[3 if bom else 0:].decode("utf-8")
    except UnicodeDecodeError:
        raise Refused("the settings file is not UTF-8 text") from None
    text = orig
    if not text.strip():
        if remove:
            return None, "Nothing of Luke's is in it.", bom
        text = "{}\n"
    try:
        canon(text)
        clean, removed = remove_luke(text)
    except ValueError as e:
        raise Refused(f"it could not be read as JSON ({e})") from None
    nl = "\r\n" if "\r\n" in text else "\n" if ("\n" in text or len(text.strip()) <= 2) else ""
    m = re.search(r'(?m)^([ \t]+)"', text)
    unit = m.group(1) if m else "  "
    if not remove and is_current(text, removed, command, args):
        return None, "Luke's session events are already installed. Nothing to change.", bom
    if remove:
        new, what = clean, f"take Luke's {removed} session-event entries out"
    else:
        try:
            new = add_luke(clean, unit, nl, command, args)
        except (ValueError, IndexError) as e:
            raise Refused(f"its hooks are in a form this cannot add to ({e})") from None
        what = f"add Luke's {len(EVENTS)} session-event entries"
        back, n = remove_luke(new)                 # proof before anything is written
        if n != len(EVENTS) or canon(back, True) != canon(clean, True):
            raise Refused("the result did not check out (removing Luke's entries again did not give the settings back)")
    try:
        canon(new)
    except ValueError as e:
        raise Refused(f"the result would not be valid JSON ({e})") from None
    if new == orig:
        return None, ("Nothing of Luke's is in it." if remove else
                      "Luke's session events are already installed. Nothing to change."), bom
    return new, what, bom


def main(argv=None):
    ap = argparse.ArgumentParser(description="Add (or remove) Luke's session-event hooks in Claude Code's settings.")
    ap.add_argument("--remove", action="store_true", help="take Luke's entries out again")
    ap.add_argument("--what-if", action="store_true", help="say what would change; change nothing")
    ap.add_argument("--print", action="store_true", help="print Luke's entries as JSON; change nothing")
    ap.add_argument("--settings-path", "--settings", help="another settings file (tests)")
    ap.add_argument("--port", type=int, default=8750, help="Luke's port (8750)")
    ap.add_argument("--python", help="the Python the hook runs (default: the one server-venv was made from)")
    a = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass
    path = Path(a.settings_path) if a.settings_path else Path.home() / ".claude" / "settings.json"
    if path.is_symlink():
        path = path.resolve()                      # a link into a dotfiles folder stays a link: its file is the one changed
    hook = HERE / "luke_hook.py"
    try:
        if a.remove:
            command, args = command_for(a.port, "python", hook)            # only the mark matters for taking them out
        else:
            if not hook.is_file():
                raise Refused("luke_hook.py was not found beside this script.")
            command, args = command_for(a.port, hook_python(a.python), hook)
        if a.print:
            print(fmt({"hooks": {e: [new_group(e, command, args)] for e in EVENTS}}, "", "  ", "\n"))
            return 0
        raw = path.read_bytes() if path.exists() else b""
        new, what, bom = plan(raw, a.remove, command, args)
    except Refused as e:
        print(f"{path}: {e}. Nothing was changed.", file=sys.stderr)
        return 1
    if new is None:
        print(f"{path}: {what}")
        return 0
    if a.what_if:
        print(f"Would {what} in {path}.")
        return 0
    path.parent.mkdir(parents=True, exist_ok=True)
    backup = None
    if path.exists():
        backup = Path(f"{path}.luke-backup-{time.strftime('%Y%m%d-%H%M%S')}")
        backup.write_bytes(raw)
        if not luke_platform.WINDOWS:
            shutil.copymode(path, backup)
    body = (b"\xef\xbb\xbf" if bom else b"") + new.encode("utf-8")
    tmp = Path(f"{path}.luke-tmp-{os.getpid()}")
    try:
        tmp.write_bytes(body)
        if path.exists():
            if not luke_platform.WINDOWS:
                shutil.copymode(path, tmp)                 # the settings keep their own permissions
            # Claude Code saves this file itself now and then: if it did so in the last moment, stop rather than lose that.
            if path.read_bytes() != raw:
                print(f"{path} changed while this was running. Nothing was changed; run it again.", file=sys.stderr)
                return 1
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()
    if path.read_bytes() != body:
        print(f"{path} does not hold what was written. Your copy: {backup}", file=sys.stderr)
        return 1
    if a.remove:
        print(f"Took Luke's session-event entries out of {path}.")
    else:
        print(f"Luke's session events are installed in {path} ({', '.join(EVENTS)}).")
        print("Sessions that are already open may need to be closed and started again before they report.")
        if re.search(r'"disableAllHooks"\s*:\s*true', new):
            print('Note: "disableAllHooks" is on in these settings, so no hook runs, Luke\'s included.')
        print(f"Remove:  {Path(sys.executable).name} {Path(__file__).resolve()} --remove")
    if backup:
        print(f"The settings as they were: {backup}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
