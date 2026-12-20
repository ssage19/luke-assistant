"""Wire luke_phone into luke_server.py. Run once; refuses if already applied."""
from pathlib import Path

P = Path(r"D:\LUKE\interface\luke_server.py")
s = P.read_text(encoding="utf-8")
assert "luke_phone" not in s, "already patched"


def rep(old, new, count=1):
    global s
    assert s.count(old) == count, (old, s.count(old))
    s = s.replace(old, new)


rep("""  POST /session_exit {tag, code, secs} -> the launcher, when Claude Code ends in a window Luke opened
""", """  POST /session_exit {tag, code, secs} -> the launcher, when Claude Code ends in a window Luke opened
  GET/POST /phonelink/... -> Settings > Phones and the conversation lines for the phone (luke_phone.py; Luke's page only)
  The phone's own API (/phone/...) is NOT served here: luke_phone.py runs it on its own listener, 127.0.0.1:8755.
""")
rep("""import luke_timeline      # what happened in each project, one line each
""", """import luke_timeline      # what happened in each project, one line each
import luke_phone         # the phone app's API on its own listener (127.0.0.1:8755) and Settings > Phones
""")
rep("""        if path.startswith("/term/"): return luke_term.handle_get(self, path, q)      # sessions inside Luke's window
""", """        if path.startswith("/term/"): return luke_term.handle_get(self, path, q)      # sessions inside Luke's window
        if path.startswith("/phonelink/"): return luke_phone.page_get(self, path, q)  # Settings > Phones (Luke's page only)
        if path.startswith("/phone/") or path == "/phone": return self._send(404, b"", "text/plain")    # the phone API lives on 8755 only
""")
rep("""            if self.headers.get("Referer"): page_seen((q.get("v") or ["awake"])[0])      # a browser page is asking, not a script
            return self._json(read_stats())
""", """            if self.headers.get("Referer"): page_seen((q.get("v") or ["awake"])[0])      # a browser page is asking, not a script
            st = read_stats()
            try: st["phone"] = luke_phone.stats_part()
            except Exception: pass  # noqa: BLE001,E701
            return self._json(st)
""")
rep("""        if self.path.split("?", 1)[0].startswith("/term/"): return luke_term.handle_post(self, self.path.split("?", 1)[0])
""", """        if self.path.split("?", 1)[0].startswith("/term/"): return luke_term.handle_post(self, self.path.split("?", 1)[0])
        if self.path.split("?", 1)[0].startswith("/phonelink/"): return luke_phone.page_post(self, self.path.split("?", 1)[0])
        if self.path.split("?", 1)[0].startswith("/phone/"): return self._send(404, b"", "text/plain")
""")
rep("""    srv = QuietServer(("127.0.0.1", PORT), Handler)
""", """    try: luke_phone.start(sys.modules[__name__])   # the phone API on 127.0.0.1:8755 (publish with tailscale serve)
    except Exception as e: print(f"phone: did not start ({type(e).__name__}: {e})", file=sys.stderr)  # noqa: BLE001,E701
    srv = QuietServer(("127.0.0.1", PORT), Handler)
""")
P.write_text(s, encoding="utf-8")
print("patched")
