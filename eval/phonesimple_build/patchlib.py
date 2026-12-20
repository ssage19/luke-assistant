"""Exact-text patches that keep a file's line ends (CRLF or LF) as they were. Used for the 2026-12-19 phone changes."""


class Patch:
    def __init__(self, path):
        self.path = path
        raw = open(path, encoding="utf-8", newline="").read()
        self.crlf = "\r\n" in raw
        self.s = raw.replace("\r\n", "\n")

    def rep(self, a, b, cnt=1):
        n = self.s.count(a)
        assert n == cnt, (self.path, n, a[:80])
        self.s = self.s.replace(a, b)

    def cut_from(self, marker, new_tail):
        i = self.s.index(marker)
        self.s = self.s[:i] + new_tail

    def save(self):
        out = self.s.replace("\n", "\r\n") if self.crlf else self.s
        open(self.path, "w", encoding="utf-8", newline="").write(out)
