"""Adds GET /session_events (what the sessions have reported, for looking at by hand) to luke_server.py."""
import sys
from pathlib import Path

P = Path(r"D:\LUKE\interface\luke_server.py")
s = P.read_bytes().decode("utf-8")
assert s.count("\r\n") == s.count("\n")
s = s.replace("\r\n", "\n")
if '"/session_events"' in s:
    sys.exit("already patched")
old = '''        if path == "/vocab": return self._json(vocab_state())
'''
assert s.count(old) == 1
s = s.replace(old, old + '''        if path == "/session_events": return self._json(luke_events.table_state())      # what the sessions themselves have reported
''')
P.write_bytes(s.replace("\n", "\r\n").encode("utf-8"))
print("patched", P)
