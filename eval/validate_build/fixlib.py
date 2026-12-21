"""Exact replacements that keep a file's own line ends (CRLF or LF). Used by the 2026-12-21 validation fixes."""
import sys


def sub(path, pairs):
    b = open(path, "rb").read()
    crlf = b.count(b"\r\n") * 2 > b.count(b"\n")
    s = b.decode("utf-8").replace("\r\n", "\n")
    for a, c in pairs:
        n = s.count(a)
        if n != 1:
            sys.exit(f"{path}: expected one match, found {n}: {a[:80]!r}")
        s = s.replace(a, c, 1)
    if crlf:
        s = s.replace("\n", "\r\n")
    open(path, "wb").write(s.encode("utf-8"))
