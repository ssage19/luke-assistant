"""MCP servers as Luke's connections (1.2.2, 2026-12-20): a Model Context Protocol server you run on this PC (stdio),
started by Luke with the command you gave. Luke lists its tools and offers the model only those the server marks as
read-only (annotations.readOnlyHint), plus any you have marked yourself in Settings. Luke cannot see inside a
server: a server you add is trusted to do what it says.

    Client(cmd, args, env).tools() / .call(name, arguments)       pool: get(conn) keeps one client per connection

A connection whose cfg has a `url` instead of a `command` is a hosted server (1.3.1): luke_connect_mcp_remote.Client,
Streamable HTTP with the MCP sign-in, behind the same pool and the same read-only rule.
"""
import json
import os
import shlex
import subprocess
import threading
import time

import luke_platform

PROTOCOL = "2025-06-18"
TIMEOUT = 30
IDLE_S = 600
MAX_OUT = 40_000


class McpError(Exception):
    pass


def split_command(cmd):
    """'npx -y @scope/server --root "D:\\Notes"' -> [program, args...] (Windows rules on Windows)."""
    cmd = (cmd or "").strip()
    if not cmd:
        return []
    if luke_platform.WINDOWS:
        import ctypes
        from ctypes import wintypes
        argc = ctypes.c_int()
        f = ctypes.windll.shell32.CommandLineToArgvW
        f.restype = ctypes.POINTER(wintypes.LPWSTR)
        argv = f(cmd, ctypes.byref(argc))
        try:
            return [argv[i] for i in range(argc.value)]
        finally:
            ctypes.windll.kernel32.LocalFree(argv)
    return shlex.split(cmd)


def problem(cfg):
    if (cfg or {}).get("url"):
        import luke_connect_mcp_remote
        return luke_connect_mcp_remote.url_problem(cfg["url"])
    argv = split_command((cfg or {}).get("command") or "")
    if not argv:
        return "Enter the command that starts the MCP server."
    return ""


class Client:
    def __init__(self, argv, env=None):
        import shutil
        prog = shutil.which(argv[0]) or argv[0]
        self.proc = subprocess.Popen([prog] + argv[1:], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                     env={**os.environ, **(env or {})}, creationflags=luke_platform.NO_WINDOW,
                                     cwd=os.path.expanduser("~"))
        self.lock = threading.Lock()
        self.n = 0
        self.used = time.time()
        self._lines = []
        self._cv = threading.Condition()
        threading.Thread(target=self._reader, daemon=True).start()
        res = self._rpc("initialize", {"protocolVersion": PROTOCOL, "capabilities": {},
                                       "clientInfo": {"name": "LUKE", "version": "1"}})
        self.info = res.get("serverInfo") or {}
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def _reader(self):
        for raw in self.proc.stdout:
            try:
                m = json.loads(raw)
            except ValueError:
                continue
            with self._cv:
                self._lines.append(m)
                self._cv.notify_all()
        with self._cv:
            self._cv.notify_all()

    def _send(self, obj):
        self.proc.stdin.write((json.dumps(obj) + "\n").encode("utf-8"))
        self.proc.stdin.flush()

    def _rpc(self, method, params, timeout=TIMEOUT):
        with self.lock:
            self.n += 1
            mid = self.n
            try:
                self._send({"jsonrpc": "2.0", "id": mid, "method": method, "params": params})
            except OSError as e:
                raise McpError("the server is not running") from e
            end = time.time() + timeout
            with self._cv:
                while True:
                    for i, m in enumerate(self._lines):
                        if m.get("id") == mid and ("result" in m or "error" in m):
                            self._lines.pop(i)
                            self.used = time.time()
                            if "error" in m:
                                raise McpError(str((m["error"] or {}).get("message") or "error")[:200])
                            return m["result"] or {}
                    # requests from the server (sampling, roots…) are not supported: answer them with an error
                    for i, m in enumerate(self._lines):
                        if "method" in m and "id" in m:
                            self._lines.pop(i)
                            try:
                                self._send({"jsonrpc": "2.0", "id": m["id"], "error": {"code": -32601, "message": "not supported"}})
                            except OSError:
                                pass
                            break
                    self._lines = [m for m in self._lines if "id" in m]   # drop notifications
                    if self.proc.poll() is not None:
                        raise McpError("the server stopped")
                    left = end - time.time()
                    if left <= 0:
                        raise McpError("the server did not answer in time")
                    self._cv.wait(min(left, 0.5))

    def tools(self):
        out, cursor = [], None
        for _ in range(10):
            res = self._rpc("tools/list", {"cursor": cursor} if cursor else {})
            out += [t for t in res.get("tools") or [] if isinstance(t, dict) and t.get("name")]
            cursor = res.get("nextCursor")
            if not cursor:
                break
        return out

    def call(self, name, arguments):
        return result_text(self._rpc("tools/call", {"name": name, "arguments": arguments or {}}, timeout=60))

    def dead(self):
        return self.proc.poll() is not None

    def close(self):
        try:
            self.proc.stdin.close()
        except OSError:
            pass
        try:
            self.proc.terminate()
            self.proc.wait(3)
        except (OSError, subprocess.TimeoutExpired):
            try:
                self.proc.kill()
            except OSError:
                pass


def result_text(res):
    """A tools/call result -> the text handed to the model (text and embedded text resources; other content named)."""
    parts = []
    for c in res.get("content") or []:
        if isinstance(c, dict) and c.get("type") == "text":
            parts.append(str(c.get("text") or ""))
        elif isinstance(c, dict) and c.get("type") == "resource":
            r = c.get("resource") or {}
            if r.get("text"):
                parts.append(str(r["text"]))
        elif isinstance(c, dict):
            parts.append(f"[{c.get('type')} content left out]")
    if not parts and res.get("structuredContent") is not None:
        parts.append(json.dumps(res["structuredContent"])[:MAX_OUT])
    text = "\n".join(parts)[:MAX_OUT]
    if res.get("isError"):
        raise McpError(text[:300] or "the tool reported an error")
    return text


_POOL = {}
_PLOCK = threading.Lock()


def get(conn):
    """The running client for this connection (started on first use, restarted when its command or address changed)."""
    cfg = conn.get("cfg") or {}
    sig = json.dumps([cfg.get("command"), cfg.get("url"), bool(conn.get("auth"))], sort_keys=True)
    with _PLOCK:
        for cid, (c, s) in list(_POOL.items()):
            if time.time() - c.used > IDLE_S or c.dead():
                c.close()
                _POOL.pop(cid, None)
        hit = _POOL.get(conn["id"])
        if hit and hit[1] == sig:
            return hit[0]
        if hit:
            hit[0].close()
        if cfg.get("url"):
            import luke_connect_mcp_remote
            c = luke_connect_mcp_remote.Client(conn)
            _POOL[conn["id"]] = (c, sig)
            return c
        argv = split_command(cfg.get("command") or "")
        if not argv:
            raise McpError("no command")
        try:
            c = Client(argv)
        except OSError as e:
            raise McpError(f"couldn't start it ({e.strerror or type(e).__name__})") from e
        _POOL[conn["id"]] = (c, sig)
        return c


def drop(cid):
    with _PLOCK:
        hit = _POOL.pop(cid, None)
    if hit:
        hit[0].close()


def read_only(tool):
    return bool(((tool.get("annotations") or {}).get("readOnlyHint")) is True)


def test(conn):
    try:
        ts = get(conn).tools()
    except McpError as e:
        drop(conn["id"])
        if (conn.get("cfg") or {}).get("url"):
            return False, f"The server didn't answer properly: {e}.", []
        return False, f"The MCP server didn't start properly: {e}.", []
    seen = [{"name": t["name"][:80], "description": str(t.get("description") or "")[:240], "read_only": read_only(t),
             "schema": t.get("inputSchema") if isinstance(t.get("inputSchema"), dict) else {"type": "object", "properties": {}}}
            for t in ts[:80]]
    ro = sum(1 for t in seen if t["read_only"])
    return True, f"Connected. {len(seen)} tool{'s' if len(seen) != 1 else ''}, {ro} marked read-only.", seen
