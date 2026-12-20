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


def _tokens(s, n=6):
    """The first few words of a command line; a quoted word is one word."""
    out, i, L = [], 0, len(s)
    while i < L and len(out) < n:
        while i < L and s[i] in " \t\r\n":
            i += 1
        if i >= L:
            break
        if s[i] in "\"'":
            q = s[i]
            j = s.find(q, i + 1)
            j = L if j < 0 else j
            out.append(s[i + 1:j])
            i = j + 1
        else:
            j = i
            while j < L and s[j] not in " \t\r\n":
                j += 1
            out.append(s[i:j])
            i = j
    return out


def _program(cmd, depth=0):
    toks = _tokens(cmd[:4000])
    while toks and "=" in toks[0] and not toks[0].startswith(("/", "\\", ".")) and "\\" not in toks[0] and "/" not in toks[0].split("=", 1)[0]:
        toks = toks[1:]                                  # NAME=value before the program: the value is not shown
    if not toks:
        return ""
    name = toks[0].replace("\\", "/").rstrip("/").rsplit("/", 1)[-1]
    if name.lower().endswith(".exe"):
        name = name[:-4]
    name = _plain(name, 40)
    if not name:
        return ""
    if name == "cd" and depth == 0:                      # "cd somewhere && npm run build": what it runs is the second part
        for sep in ("&&", ";"):
            k = cmd.find(sep)
            if 0 < k < 2000:
                rest = _program(cmd[k + len(sep):], 1)
                if rest:
                    return rest
        return "cd"
    if name.lower() in _TWO and len(toks) > 1:
        sub = toks[1]
        if 0 < len(sub) <= 24 and sub[0].isalpha() and all(c in _SUB for c in sub):
            return name + " " + sub
    return name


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
