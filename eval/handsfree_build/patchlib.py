"""Read a CRLF file as LF text, change it by exact replacement, write it back as CRLF."""
import sys
from pathlib import Path


class Patch:
    def __init__(self, path, marker=None):
        self.p = Path(path)
        raw = self.p.read_bytes().decode("utf-8")
        self.crlf = "\r\n" in raw
        self.s = raw.replace("\r\n", "\n")
        self.n = 0
        if marker and marker in self.s:
            sys.exit(f"{self.p.name}: already patched ({marker})")

    def rep(self, old, new, count=1):
        got = self.s.count(old)
        if got != count:
            sys.exit(f"{self.p.name}: expected {count} of {old[:110]!r}, found {got}")
        self.s = self.s.replace(old, new)
        self.n += 1

    def between(self, start, end, new):
        a = self.s.index(start)
        b = self.s.index(end, a)
        self.s = self.s[:a] + new + self.s[b:]
        self.n += 1

    def save(self):
        out = self.s.replace("\n", "\r\n") if self.crlf else self.s
        self.p.write_bytes(out.encode("utf-8"))
        print(f"{self.p.name}: {self.n} changes")
