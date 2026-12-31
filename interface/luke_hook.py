"""The one command Luke's Claude Code hooks run (install_session_events.py, or install_session_events.ps1 on Windows,
puts it in the settings).

Claude Code hands a hook the whole event on standard input: what the user typed, what the session answered, the
full input of a tool (a whole file for Write, a command line with whatever is in it). Luke needs almost none of
that, and whatever is posted to port 8750 is read by whichever program holds that port, which is Luke only while
Luke is running. So the event is cut down HERE, before anything is sent:

  sent:      session id, event name, folder, the transcript's file name, tool name, notification type, helper id,
             source, reason, error type, how many of its own jobs are still going, and for a permission request
             the program's name or the file's name (brief()).
  never sent: the prompt, the reply, messages, tool input, command lines, file contents, paths of files.

It prints nothing, decides nothing, never fails (exit 0 whatever happens) and gives up after about a second.
Only the standard library, and little of it, so that it starts quickly.
"""
import sys

PORT = 8750
MAX_IN = 64_000_000
KEEP = ("session_id", "hook_event_name", "cwd", "tool_name", "notification_type", "agent_id", "source", "reason", "error")
AGENT_TASKS = ("subagent", "workflow", "teammate", "cloud session")     # work that ends and wakes the session again
_WORD = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-+"
_SUB = "abcdefghijklmnopqrstuvwxyz0123456789:-"
# programs whose first argument is the name of what they do ("git push", "npm run"), never a value
_TWO = {"git", "npm", "pnpm", "yarn", "npx", "docker", "cargo", "pip", "pip3", "dotnet", "kubectl", "gh", "go", "uv",
        "make", "poetry", "conda", "winget", "choco", "terraform", "gradle", "mvn"}


def _plain(s, n):
    out = []
    for ch in s:
        if ch not in _WORD or len(out) >= n:
            break
        out.append(ch)
    return "".join(out)


def _close(s, i):
    """The place just after the bracket, backtick or quote that closes the one at i, whatever is inside; -1: none does."""
    want, L = [], len(s)
    while i < L:
        c = s[i]
        if want and c == want[-1]:
            want.pop()
            if not want:
                return i + 1
        elif c == "\\" and want and want[-1] != "'":
            i += 1
        elif want and want[-1] == "'":
            pass
        elif c in "({" and (not want or want[-1] != '"' or s[i - 1] == "$"):
            want.append(")" if c == "(" else "}")
        elif c in "`\"" or c == "'" and (not want or want[-1] != '"'):
            want.append(c)
        i += 1
    return -1


def _commands(s):
    """The commands of a command line, each the first few words as (word, was any of it quoted), split at ; & | and new
    lines outside quotes. A word may be made of pieces ('a'b"c"); what is in brackets or backticks is one piece, "$()", never
    looked into. It ends at a quote or bracket that is never closed: that word is None."""
    out, word, quoted, i, L = [], None, False, 0, len(s)
    while i < L:
        c = s[i]
        if c in " \t\r" or c in ";&|\n":
            if word is not None and len(out) < 8:
                out.append((word, quoted))
            word, quoted = None, False
            if c in ";&|\n" and out:
                yield out
                out = []
            i += 1
            continue
        start, word = word is None and not out, word or ""
        if c in "`({" and not start or s.startswith("$(", i):
            i = _close(s, i + (c == "$"))
            if i < 0:
                out.append((None, True))
                yield out
                return
            word += "$()"
        elif c == '"' and _sets(word) and any(x in s[i:] for x in ("$(", "${", "`")):
            i, quoted = _close(s, i), True                # NAME="$(cat "a b")": the inner quotes do not end it
            if i < 0:
                out.append((None, True))
                yield out
                return
        elif c in "\"'":
            j, quoted = i + 1, True
            while j < L and s[j] != c:
                j += 2 if s[j] == "\\" and c == '"' and s[j + 1:j + 2] == '"' else 1
            if j >= L:
                out.append((None, True))
                yield out
                return
            word += s[i + 1:j]
            i = j + 1
        elif c == "\\" and s[i + 1:i + 2] in (" ", '"', "'", "\n"):
            word += s[i + 1] if s[i + 1] != "\n" else ""
            i += 2
        else:
            word += c
            i += 1
    if word is not None:
        out.append((word, quoted))
    if out:
        yield out


def _sets(w):
    """Is this word NAME=value? The value is never shown."""
    name = (w or "").split("=", 1)[0]
    return w is not None and "=" in w and name.replace("_", "a").rstrip("+").isalnum() and not name[0].isdigit()


def _program(cmd):
    moved = False
    for words in _commands(cmd[:4000]):
        if (words[0][0] or "").startswith("$"):          # PowerShell's $env:X = "...": what it is set to is not shown
            continue
        while words and _sets(words[0][0]):
            words = words[1:]
        if not words:
            continue
        word, quoted = words[0]
        if word is None:
            return ""
        name = word.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1]
        if name.lower().endswith(".exe"):
            name = name[:-4]
        if quoted and _plain(name, 40) != name:          # quoted words, not a program's name
            return ""
        name = _plain(name, 40)
        if not name:
            return ""
        if name == "cd" and not moved:                   # "cd somewhere && npm run build": what it runs is the second part
            moved = True
            continue
        if name.lower() in _TWO and len(words) > 1:
            sub = words[1][0] or ""
            if 0 < len(sub) <= 24 and sub[0].isalpha() and all(c in _SUB for c in sub):
                return name + " " + sub
        return name
    return "cd" if moved else ""


def brief(tool, tin):
    """What a permission request is for, in a word or two that cannot hold a secret: the program's name (never its
    arguments), a file's name (never its folder), a web address's host. "" when there is nothing safe to show."""
    try:
        if not isinstance(tin, dict):
            return ""
        v = tin.get("command")
        if isinstance(v, str) and v.strip():
            p = _program(v)
            return (p + " …") if p and len(v.strip()) > len(p) else p
        for k in ("file_path", "notebook_path", "path"):
            v = tin.get(k)
            if isinstance(v, str) and v.strip():
                return _plain(v.strip().replace("\\", "/").rstrip("/").rsplit("/", 1)[-1], 60)
        v = tin.get("url")
        if isinstance(v, str) and "://" in v:
            host = v.split("://", 1)[1]
            for stop in "/?#":
                host = host.split(stop, 1)[0]
            host = host.rsplit("@", 1)[-1].split(":", 1)[0]
            return _plain(host, 60)
    except Exception:  # noqa: BLE001
        pass
    return ""


def reduce(ev):
    """The few plain fields Luke uses, or None. Nothing the user typed and nothing a tool was given gets through."""
    if not isinstance(ev, dict):
        return None
    out = {}
    for k in KEEP:
        v = ev.get(k)
        if isinstance(v, str) and v:
            out[k] = v[:400]
    if not out.get("session_id") or not out.get("hook_event_name"):
        return None
    tp = ev.get("transcript_path")
    if isinstance(tp, str) and tp:
        out["transcript_path"] = tp.replace("\\", "/").rsplit("/", 1)[-1][:120]      # the file's name is all that is kept
    name = out["hook_event_name"]
    if name == "PermissionRequest":
        out["luke_wants"] = brief(out.get("tool_name", ""), ev.get("tool_input"))
    elif name == "Notification" and not out.get("notification_type"):
        m = ev.get("message")                             # an older Claude Code names no type: only "is it about permission?" is passed on
        out["luke_permission"] = isinstance(m, str) and "permission" in m.lower()
    elif name == "Stop":
        agents = other = 0
        tasks = ev.get("background_tasks")
        for t in tasks if isinstance(tasks, list) else []:
            kind = t.get("type") if isinstance(t, dict) else ""
            if isinstance(kind, str) and kind.lower() in AGENT_TASKS:
                agents += 1
            else:
                other += 1
        out["luke_bg"] = {"agents": min(agents, 99), "other": min(other, 99)}
    return out


def _key_header():
    """The key Luke made at his start (luke_events.key beside this file, readable by this user only). Luke takes an
    event only with it, so another user's program on this PC cannot put a made-up wait on his board."""
    try:
        import os                                         # already loaded by the interpreter itself: costs nothing
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "luke_events.key"), encoding="ascii") as f:
            k = f.read(200).strip()
        if len(k) == 64 and all(c in "0123456789abcdef" for c in k):
            return "X-Luke-Key: " + k + "\r\n"
    except Exception:  # noqa: BLE001
        pass
    return ""


def main(argv):
    try:
        import json
        import socket
        port = PORT
        for a in argv[1:]:                                # "http://127.0.0.1:<port>/session_event" as the installer writes it
            if a.startswith("http://127.0.0.1:") and a.endswith("/session_event"):
                port = int(a[len("http://127.0.0.1:"):-len("/session_event")])
        raw = sys.stdin.buffer.read(MAX_IN)
        out = reduce(json.loads(raw.decode("utf-8", "replace")))
        if not out or not 0 < port < 65536:
            return
        body = json.dumps(out).encode("utf-8")
        head = ("POST /session_event HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nUser-Agent: LUKE-session-events/2\r\n"
                "Content-Type: application/json\r\nContent-Length: %d\r\n%sConnection: close\r\n\r\n"
                % (port, len(body), _key_header())).encode("ascii")
        s = socket.create_connection(("127.0.0.1", port), timeout=0.25)
        try:
            s.settimeout(0.5)
            s.sendall(head + body)
            s.recv(64)
        finally:
            s.close()
    except BaseException:  # noqa: BLE001  nothing a hook does may ever be seen or felt by the session
        pass


if __name__ == "__main__":
    main(sys.argv)
    try:
        sys.stdout.flush()
    except BaseException:  # noqa: BLE001
        pass
    import os
    os._exit(0)
