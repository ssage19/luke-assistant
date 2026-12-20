"""Adds POST /session_event and the "events" sequence in /stats to luke_server.py. Run once; refuses to run twice."""
import sys
from pathlib import Path

P = Path(r"D:\LUKE\interface\luke_server.py")
s = P.read_bytes().decode("utf-8")
assert s.count("\r\n") == s.count("\n")
s = s.replace("\r\n", "\n")
if "session_event" in s:
    sys.exit("already patched")


def rep(old, new, count=1):
    global s
    if s.count(old) != count:
        sys.exit(f"expected {count} of {old!r}, found {s.count(old)}")
    s = s.replace(old, new)


rep("import luke_files\n", "import luke_events\nimport luke_files\n")
rep('"ui": ui_version(), "wake": wake_state(), "talk": talk_state()}',
    '"ui": ui_version(), "wake": wake_state(), "talk": talk_state(), "events": luke_events.seq_state()}')
rep('''    def do_POST(self):
        if not self._local(): return self._send(403, b"forbidden", "text/plain")
''', '''    def _session_event(self):
        """A Claude Code session saying what it is doing (luke_events; the hooks install_session_events.ps1 adds).
        Only from this machine and never from a web page. The answer is always empty: a hook must be handed nothing
        it could act on. Nothing here can fail loudly."""
        code = 204
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if not self._local() or self.client_address[0] not in ("127.0.0.1", "::1") or self.headers.get("Origin") is not None:
                code = 403
                self.close_connection = True
            elif n > 0:
                raw = self.rfile.read(min(n, luke_events.MAX_BODY + 1))
                left = n - len(raw)
                if left > 8_000_000:
                    self.close_connection = True               # not worth reading: the first part has what is needed
                else:
                    while left > 0:
                        chunk = self.rfile.read(min(left, 65536))
                        if not chunk:
                            break
                        left -= len(chunk)
                luke_events.note(luke_events.parse(raw))
        except Exception as e:  # noqa: BLE001
            print(f"session event: {type(e).__name__}: {e}")
            self.close_connection = True
        try:
            self.send_response(code)
            self.send_header("Content-Length", "0")
            self.end_headers()
        except OSError:
            pass

    def do_POST(self):
        if self.path.split("?", 1)[0] == "/session_event": return self._session_event()
        if not self._local(): return self._send(403, b"forbidden", "text/plain")
''')
P.write_bytes(s.replace("\n", "\r\n").encode("utf-8"))
print("patched", P)
