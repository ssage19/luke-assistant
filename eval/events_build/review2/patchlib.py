"""Small helper for the review-2 patch scripts: exact, counted replacements that keep a file's line endings."""
import sys


def patch(path, pairs):
    raw = open(path, "rb").read().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for i, (old, new, *cnt) in enumerate(pairs):
        want = cnt[0] if cnt else 1
        n = s.count(old)
        if n != want:
            sys.exit(f"{path}: pair {i}: found {n}, wanted {want}: {old[:90]!r}")
        s = s.replace(old, new)
    if crlf:
        s = s.replace("\n", "\r\n")
    open(path, "wb").write(s.encode("utf-8"))
    print(f"{path}: {len(pairs)} replacements")
