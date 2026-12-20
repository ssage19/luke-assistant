"""Put back the backslashes a shell turned into control characters in CLAUDE.md and README.md (\\b, \\f, \\t, \\n in paths)."""
import re
from pathlib import Path

for f in [Path(r"D:\LUKE\CLAUDE.md"), Path(r"D:\LUKE\interface\README.md")]:
    raw = f.read_bytes()
    t = raw.decode("utf-8")
    t2 = t.replace("\x08", "\\b").replace("\x0c", "\\f")
    t2 = re.sub(r"(?<=\S)\t", r"\\t", t2)                       # a tab inside a line was a "\t" in a path
    t2 = re.sub(r"`ui\r?\nightdesk\.html`", r"`ui\\nightdesk.html`", t2)
    if t2 != t:
        f.write_bytes(t2.encode("utf-8"))
        print(f, "fixed", sum(1 for a, b in zip(t, t2) if a != b) or "(lengths differ)")
