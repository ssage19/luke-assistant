"""Notes folders for Luke's connections (1.2.2, 2026-12-20): a folder of notes or documents (an Obsidian vault, a
folder of Markdown or text) that Luke searches when a request needs it. Read only; the same rules as reading files:
never a drive, a system folder or a whole home folder, never a credentials folder or a file that looks like a key.

    search(cfg, query, limit) -> [{id, name, snippet, score}]     read(cfg, rel) -> {id, name, text}
"""
import os
import re
import threading
import time
from pathlib import Path

import luke_files

EXTS = {".md", ".markdown", ".txt", ".org", ".rst", ".adoc", ".tex", ".csv"}
MAX_FILES = 6000
MAX_DEPTH = 8
MAX_FILE_BYTES = 400_000
CACHE_S = 120
STOP = {"the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "my", "me", "i", "is", "it", "what", "whats", "what's",
        "do", "does", "did", "about", "with", "from", "notes", "note", "find", "search", "look", "show", "tell", "say", "says",
        "in", "any", "anything", "there", "that", "this", "where", "when", "which", "who", "have", "has", "had", "luke", "please"}
_LOCK = threading.Lock()
_CACHE = {}          # folder -> (time, [(rel, path, mtime, size)])


def problem(cfg):
    path = (cfg or {}).get("path") or ""
    if not path.strip():
        return "Choose a folder."
    try:
        p = Path(path).expanduser().resolve(strict=True)
    except OSError:
        return "That folder doesn't exist."
    if not p.is_dir():
        return "That is a file, not a folder."
    if p.parent == p or luke_files.too_broad(p):
        return "That folder is too broad. Choose the folder that holds your notes."
    if luke_files.in_secret_dir(p):
        return "That folder is off limits (it holds credentials or private app data)."
    return ""


def _root(cfg):
    return Path(cfg["path"]).expanduser().resolve(strict=True)


def _files(root):
    key = str(root)
    with _LOCK:
        hit = _CACHE.get(key)
        if hit and time.time() - hit[0] < CACHE_S:
            return hit[1]
    out = []
    base_depth = len(root.parts)
    for d, dirs, names in os.walk(root, followlinks=False):
        dp = Path(d)
        if len(dp.parts) - base_depth >= MAX_DEPTH:
            dirs[:] = []
        dirs[:] = [x for x in dirs if not x.startswith(".") and x.lower() not in luke_files.SKIP_WALK
                   and x.lower() not in luke_files.SECRET_DIRS and not os.path.islink(os.path.join(d, x))]
        for n in names:
            p = dp / n
            if p.suffix.lower() not in EXTS or luke_files.is_secret(p) or p.is_symlink():
                continue
            try:
                st = p.stat()
            except OSError:
                continue
            if st.st_size > MAX_FILE_BYTES:
                continue
            out.append((p.relative_to(root).as_posix(), p, st.st_mtime, st.st_size))
            if len(out) >= MAX_FILES:
                break
        if len(out) >= MAX_FILES:
            break
    with _LOCK:
        _CACHE[key] = (time.time(), out)
    return out


def terms(query):
    words = re.findall(r"[\w'’-]+", (query or "").lower())
    return [w for w in words if len(w) > 1 and w not in STOP][:12]


def _read(p, room):
    try:
        return p.read_text(encoding="utf-8", errors="replace")[:room]
    except OSError:
        return ""


def search(cfg, query, limit=5):
    root = _root(cfg)
    ts = terms(query)
    if not ts:
        return []
    found = []
    for rel, p, mtime, _ in _files(root):
        name = rel.lower()
        score = sum(3 for t in ts if t in name)
        text = _read(p, MAX_FILE_BYTES)
        low = text.lower()
        hits = [low.count(t) for t in ts]
        score += sum(min(h, 5) for h in hits) + 2 * sum(1 for h in hits if h)
        if not score:
            continue
        first = min((low.find(t) for t in ts if t in low), default=0)
        a = max(0, first - 120)
        snippet = re.sub(r"\s+", " ", text[a:a + 360]).strip()
        found.append({"id": rel, "name": rel, "snippet": snippet, "score": score, "t": mtime})
    found.sort(key=lambda x: (-x["score"], -x["t"]))
    for f in found:
        f.pop("t", None)
    return found[:max(1, min(int(limit or 5), 20))]


def read(cfg, rel, room=12000):
    root = _root(cfg)
    rel = str(rel or "").replace("\\", "/").lstrip("/")
    if not rel or ".." in rel.split("/") or ":" in rel or Path(rel).is_absolute():
        raise ValueError("not a note in this folder")
    p = (root / rel).resolve()
    try:
        p.relative_to(root)
    except ValueError:
        raise ValueError("not a note in this folder") from None
    if not p.is_file() or p.suffix.lower() not in EXTS or luke_files.is_secret(p):
        raise ValueError("not a note in this folder")
    return {"id": rel, "name": rel, "text": _read(p, room)}


def test(cfg, _secret=None):
    why = problem(cfg)
    if why:
        return False, why
    n = len(_files(_root(cfg)))
    return True, f"Connected. {n} note{'s' if n != 1 else ''} found."
