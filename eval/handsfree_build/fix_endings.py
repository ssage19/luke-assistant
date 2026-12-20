"""Puts line endings back the way the originals had them: claude_luke.ps1 was LF; CLAUDE.md had a mix that the patch
library made uniform, so the two changes are applied again to the original bytes."""
from pathlib import Path

B = Path(r"D:\LUKE\eval\handsfree_build\backups")
ps = Path(r"D:\LUKE\interface\channel\claude_luke.ps1")
ps.write_bytes(ps.read_bytes().replace(b"\r\n", b"\n"))

cur = Path(r"D:\LUKE\CLAUDE.md").read_bytes()
orig = (B / "CLAUDE.md.before-handsfree").read_bytes()
mark = b"\r\n\r\n## Hands-free sessions"
tail = cur[cur.index(mark):]
head_old = b"## Messages into Claude Code sessions (verified 2026-12-13)"
note = b'Changed on 2026-12-14 ("Hands-free sessions", at the end): what is opened, when he asks, and what "linked" waits for.'
i = orig.index(head_old) + len(head_old)
eol = b"\r\n" if orig[i:i + 2] == b"\r\n" else b"\n"
new = orig[:i] + eol + note + orig[i:]
new = new.rstrip(b"\r\n") + tail
assert new.count(note) == 1 and new.count(b"## Hands-free sessions") == 1
Path(r"D:\LUKE\CLAUDE.md").write_bytes(new)
print("CLAUDE.md: crlf", new.count(b"\r\n"), "bare lf", new.count(b"\n") - new.count(b"\r\n"), "| original bare lf", orig.count(b"\n") - orig.count(b"\r\n"))
print("claude_luke.ps1: crlf", ps.read_bytes().count(b"\r\n"))
