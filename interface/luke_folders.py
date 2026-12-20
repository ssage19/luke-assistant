"""The folder check for luke_server.py: which real folder a spoken name means, from an index of folder names
on the fixed drives (names only, nothing is opened or read).

Moved out of luke_server.py on 2026-12-17 without change; luke_server re-exports every name here."""
import os
import re
import threading
import time
from pathlib import Path


# ---------------------------------------------------------------- folder check (read-only, names only)
# Lets the assistant verify that a folder the user mentions really exists, instead of guessing.
# It reads folder NAMES and counts only: no file contents, and nothing is ever written.
SKIP_DIRS = {"windows", "program files", "program files (x86)", "programdata", "users", "recovery",
             "perflogs", "system volume information", "config.msi", "documents and settings",
             "msocache", "node_modules", "onedrivetemp"}
STOP_WORDS = {"the", "of", "my", "a", "an", "and", "in", "on", "at", "to", "for", "our", "is", "it"}
_FS = {"t": 0.0, "dirs": []}
_FS_LOCK = threading.Lock()


def name_tokens(name):
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", name)
    return {t for t in re.split(r"[^a-z0-9]+", spaced.lower()) if t and t not in STOP_WORDS}


def _scan(root, depth, out):
    try:
        with os.scandir(root) as it:
            for e in it:
                try:
                    if not e.is_dir(follow_symlinks=False):
                        continue
                except OSError:
                    continue
                if e.name.startswith((".", "$")) or e.name.lower() in SKIP_DIRS:
                    continue
                out.append(e.path)
                if depth > 1:
                    _scan(e.path, depth - 1, out)
    except OSError:
        pass


def dir_index():
    """Folders two levels deep on C: and D:, plus Desktop/Documents/Downloads (cached 10 minutes)."""
    with _FS_LOCK:
        if _FS["dirs"] and time.time() - _FS["t"] < 600:
            return _FS["dirs"]
        out = []
        home = str(Path.home())
        # Windows: two levels of C: and D:. Linux and macOS: two levels of the home folder (the root is all system).
        for drive in (("C:\\", "D:\\") if os.name == "nt" else (home,)):
            _scan(drive, 2, out)
        for sub in ("Desktop", "Documents", "Downloads"):
            _scan(os.path.join(home, sub), 1, out)
        _FS["dirs"] = [(d, name_tokens(os.path.basename(d))) for d in dict.fromkeys(out)]
        _FS["t"] = time.time()
        return _FS["dirs"]


def describe_dir(path):
    try:
        names, newest = [], 0.0
        with os.scandir(path) as it:
            for e in it:
                try:
                    newest = max(newest, e.stat(follow_symlinks=False).st_mtime)
                    names.append(e.name + (os.sep if e.is_dir(follow_symlinks=False) else ""))
                except OSError:
                    continue
        names.sort(key=lambda n: (not n.endswith("\\"), n.lower()))
        shown = [n for n in names if not n.startswith(".")]   # tool folders like .git say nothing about the project
        return {"count": len(names), "items": shown[:20],
                "changed_s": round(time.time() - newest) if newest else None}
    except OSError:
        return {}


# Where an explicit path starts: a drive on Windows; on Linux and macOS a "/" or "~/" that begins a word (never the
# middle of "and/or" or a web address).
PATH_START = re.compile(r"(?<![A-Za-z])[A-Za-z]:[\\/]") if os.name == "nt" else re.compile(r"(?:^|(?<=[\s\"'(]))~?/(?=[^\s/])")


def fs_check(q):
    """Which real folders does this request refer to? Explicit paths are tested; names are matched by word."""
    res = {"paths": [], "matches": []}
    starts = [m.start() for m in PATH_START.finditer(q)]
    for i, st in enumerate(starts):
        # Folder names may contain spaces: take the longest run of following words that really exists.
        chunk = re.split(r"[\"'<>|?*\n]", q[st:starts[i + 1] if i + 1 < len(starts) else len(q)])[0]
        words = chunk.split()
        fp = Path(os.path.expanduser(words[0].rstrip(".,;:!?)")))
        for k in range(min(len(words), 8), 1, -1):
            cand = Path(os.path.expanduser(" ".join(words[:k]).rstrip(".,;:!?)")))
            if cand.exists():
                fp = cand
                break
        res["paths"].append({"path": str(fp), "exists": fp.exists(), **(describe_dir(fp) if fp.is_dir() else {})})
    qt = name_tokens(q)
    scored = []
    for path, toks in dir_index():
        hit = toks & qt
        if not hit:
            continue
        cover = len(hit) / len(toks)
        if len(hit) >= 2 or (cover == 1 and max(len(t) for t in hit) >= 4):
            scored.append((cover, len(hit), -path.count(os.sep), path, sorted(hit)))
    scored.sort(reverse=True)
    for cover, _n, _d, path, hit in scored[:4]:
        res["matches"].append({"path": path, "matched": hit, "exact": cover == 1.0, **describe_dir(path)})
    return res
