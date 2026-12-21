"""Read-only file access for Luke, limited to folders the user has allowed.

Nothing here writes to, moves or deletes anything outside luke_access.json. A file is only ever read when it
sits inside an allowed folder, and files that look like credentials are refused even there.
"""
import json
import os
import re
import threading
import time
from collections import deque
from pathlib import Path

HERE = Path(__file__).parent
ACCESS_FILE = HERE / "luke_access.json"
HARD_LIMIT = 40_000                     # characters of file text handed over in one answer, whatever is asked
MAX_FILES, MAX_DEPTH = 8000, 7

# Never readable, allowed folder or not.
# .git (2026-12-19): its config can hold credentials in remote URLs, and its hooks and objects are no one's reading
SECRET_DIRS = {".ssh", ".gnupg", ".aws", ".azure", ".kube", ".docker", ".claude", ".password-store", "appdata", ".git"}
SECRET_FILE = re.compile(r"(^\.env($|\.)|\.pem$|\.key$|\.pfx$|\.p12$|\.kdbx$|\.keystore$|^id_(rsa|dsa|ecdsa|ed25519)|^\.netrc$|^\.npmrc$|^\.pypirc$"
                         r"|secret|credential|passw(or)?d|api[-_]?key|(^|[._-])tokens?([._-]|$))", re.I)
# Folders that may not be allowed at all (too broad, or system-owned), named by their first part under the drive or root.
NEVER_ALLOW = ("windows", "program files", "program files (x86)", "programdata")
# Where users' own folders live: one of these with a single name under it (a whole home) is too broad as well.
HOMES = ("users",)
# Linux and macOS (2026-12-18): their system folders, and /home/<name> besides /Users/<name>. A home's .config, .local
# and (macOS) Library hold tokens and app data, as AppData does on Windows: never readable.
HOME_PRIVATE = ()
if os.name != "nt":
    NEVER_ALLOW = NEVER_ALLOW + ("bin", "boot", "dev", "etc", "lib", "lib32", "lib64", "libx32", "proc", "run", "sbin",
                                 "sys", "usr", "var", "snap", "system", "library", "private", "cores", "applications")
    HOMES = ("users", "home")
    HOME_PRIVATE = (".config", ".local", "library")
# Not worth walking: tool output, dependencies, caches.
SKIP_WALK = {".git", "node_modules", "__pycache__", ".venv", "venv", "server-venv", "aider-venv", ".vs", ".idea", "obj",
             "binaries", "intermediate", "saved", "deriveddatacache", ".godot", ".next", "site-packages", ".mypy_cache",
             ".pytest_cache", "$recycle.bin", "system volume information"}
# Words in a request that say what to do, not which file.
GENERIC = {"read", "open", "look", "show", "tell", "say", "says", "summarize", "summarise", "summary", "review", "explain", "walk",
           "through", "please", "what", "whats", "inside", "contents", "content", "file", "files", "folder", "folders", "directory",
           "doc", "document", "luke", "hey", "me", "it", "this", "that", "the", "of", "my", "a", "an", "and", "in", "on", "at",
           "to", "for", "our", "is", "does", "can", "you", "i", "from", "with", "about", "now", "again", "good", "then", "go",
           "over", "into", "up", "there", "here", "which", "one", "have", "has", "do", "we", "us", "its", "s", "d", "c", "drive"}

_LOCK = threading.Lock()
_INDEX = {}        # root -> (time, entries)
_LAST_USED = {}    # root -> time a file in it was last read


def tokens(text):
    """Lower-case words of a name or a request: 'HarborOfStone_v2.md' -> {'harbor','of','stone','v2','md'}."""
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text)
    return {t for t in re.split(r"[^a-z0-9]+", text.lower()) if t}


def _load():
    try:
        return [Path(x["path"]) for x in json.loads(ACCESS_FILE.read_text(encoding="utf-8")).get("folders", [])]
    except (OSError, ValueError, KeyError, TypeError):
        return []


def allowed():
    return [str(p) for p in _load() if p.is_dir()]


def _save(paths):
    ACCESS_FILE.write_text(json.dumps({"folders": [{"path": str(p)} for p in paths]}, indent=1), encoding="utf-8")


def in_secret_dir(p):
    parts = Path(p).parts
    if any(part.lower() in SECRET_DIRS for part in parts):
        return True
    if HOME_PRIVATE:
        home = Path.home().parts
        if len(parts) > len(home) and parts[:len(home)] == home and parts[len(home)].lower() in HOME_PRIVATE:
            return True
    return False


def too_broad(p):
    """A drive or root, a system folder, or a whole home folder: never allowed (and never asked for)."""
    p = Path(p)
    top = p.parts[1].lower() if len(p.parts) > 1 else ""
    whole_root_home = HOME_PRIVATE and len(p.parts) == 2 and top == "root"          # /root is root's whole home
    return p.parent == p or top in NEVER_ALLOW or (top in HOMES and len(p.parts) <= 3) or bool(whole_root_home)


def is_secret(p):
    """A file that must never be read: it sits in a credentials folder, or its name looks like a key or password store."""
    return in_secret_dir(p) or bool(SECRET_FILE.search(Path(p).name))


def allow(path):
    """Add a folder to the allowed list. Returns (ok, message)."""
    try:
        p = Path(path).resolve(strict=True)
    except OSError:
        return False, "that folder does not exist"
    if not p.is_dir():
        return False, "that is a file, not a folder"
    if p.parent == p:
        return False, "a whole drive is too much to hand over; choose a folder on it"
    if too_broad(p) or in_secret_dir(p):
        return False, "that folder is off limits"
    with _LOCK:
        cur = [x for x in _load() if x.is_dir()]
        if not any(x == p for x in cur):
            # a parent that is already allowed covers it; a new parent replaces its children
            if not any(_within(p, x) for x in cur):
                cur = [x for x in cur if not _within(x, p)] + [p]
                _save(cur)
    return True, str(p)


def revoke(path):
    with _LOCK:
        cur = _load()
        keep = [x for x in cur if str(x).lower() != str(path).lower()]
        _save(keep)
        _INDEX.pop(str(path), None)
    return len(keep) != len(cur)


def _within(p, root):
    try:
        Path(p).relative_to(root)
        return True
    except ValueError:
        return False


def root_of(path):
    """The allowed folder that contains `path` (after resolving links), or None."""
    try:
        p = Path(path).resolve()
    except OSError:
        return None
    for r in _load():
        if _within(p, r):
            return r
    return None


def _index(root):
    """Every readable file and folder under an allowed root: (relative path, is_dir, size, mtime, depth). Cached 60 s."""
    key = str(root)
    hit = _INDEX.get(key)
    if hit and time.time() - hit[0] < 60:
        return hit[1]
    out, stack = [], deque([(Path(root), 0)])       # breadth first, so the top of a big project is always covered
    while stack and len(out) < MAX_FILES:
        d, depth = stack.popleft()
        try:
            with os.scandir(d) as it:
                for e in it:
                    try:
                        name = e.name
                        if e.is_symlink():
                            continue
                        rel = str(Path(e.path).relative_to(root))
                        if e.is_dir(follow_symlinks=False):
                            if name.lower() in SKIP_WALK or name.lower() in SECRET_DIRS:
                                continue
                            out.append((rel, True, 0, e.stat().st_mtime, depth))
                            if depth + 1 < MAX_DEPTH:
                                stack.append((Path(e.path), depth + 1))
                        elif not SECRET_FILE.search(name):
                            st = e.stat()
                            out.append((rel, False, st.st_size, st.st_mtime, depth))
                    except OSError:
                        continue
        except OSError:
            continue
    _INDEX[key] = (time.time(), out)
    return out


def read_text(path, limit=HARD_LIMIT):
    """The text of one file inside an allowed folder. Returns a dict with either 'text' or 'error'."""
    limit = max(500, min(int(limit or HARD_LIMIT), HARD_LIMIT))
    root = root_of(path)
    if root is None:
        return {"path": str(path), "error": "it is not inside a folder you have allowed"}
    p = Path(path).resolve()
    if is_secret(p):
        return {"path": str(p), "error": "it looks like a credentials file, which is never read"}
    if not p.is_file():
        return {"path": str(p), "error": "there is no such file"}
    try:
        size = p.stat().st_size
        with open(p, "rb") as fh:
            raw = fh.read(limit * 4 + 4)
    except OSError as e:
        return {"path": str(p), "error": f"it could not be opened ({e.__class__.__name__})"}
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        text = raw.decode("utf-16", "replace")
    elif b"\0" in raw[:8192]:
        return {"path": str(p), "size": size, "error": "it is not a plain-text file (it looks like a binary format such as an image, PDF or Office document)"}
    else:
        text = raw.decode("utf-8-sig", "replace")
    text = text.replace("\r\n", "\n")
    total = len(text) if len(raw) >= size else None      # None: longer than what was read
    _LAST_USED[str(root)] = time.time()
    return {"path": str(p), "size": size, "changed_s": round(time.time() - p.stat().st_mtime),
            "text": text[:limit], "truncated": len(text) > limit or total is None, "chars": total}


def _is_link(p):
    """A symlink or (Windows) a junction or any other reparse point."""
    try:
        st = os.lstat(p)
    except OSError:
        return True
    if os.path.islink(p):
        return True
    return bool(getattr(st, "st_file_attributes", 0) & 0x400)      # FILE_ATTRIBUTE_REPARSE_POINT


def _plain_file(p):
    """A regular file reached without a link anywhere on the way (its real path is the one written), inside an allowed
    folder, and not a secret. -> the Path, or None."""
    try:
        ab = Path(os.path.abspath(p))
        real = ab.resolve(strict=True)
    except OSError:
        return None
    if os.path.normcase(str(real)) != os.path.normcase(str(ab)) or _is_link(ab):
        return None                                              # a link or junction somewhere on the way
    if root_of(real) is None or in_secret_dir(real) or is_secret(real) or not real.is_file():
        return None
    try:
        if os.stat(real).st_nlink > 1:
            return None          # a hard link: its other name may be outside every allowed folder (2026-12-21)
    except OSError:
        return None
    return real


def find_files(refs, limit=20, skip=()):
    """The files the user named, for a workbench job (1.3 item 14). -> (found [Path], missing [ref], ambiguous {ref: [Path]}).

    A ref is an absolute path (used only inside an allowed folder, never a secret, a link or a junction), a file name
    ("statement-oct.csv"), a stem ("statement-oct"), a relative path ending ("Downloads/budget.csv"), or a glob of names
    together with a folder word that names exactly one folder ("Downloads/*.csv", "*.csv in Downloads"). A name that
    matches more than one file is ambiguous: never guessed. `skip`: folders never searched (the workbench itself)."""
    import fnmatch
    found, missing, amb = [], [], {}
    skip = [Path(s) for s in skip if s]
    roots = [Path(r) for r in allowed()]

    def skipped(p):
        return any(_within(p, s) for s in skip)

    def add(p):
        if p not in found:
            found.append(p)

    for ref in refs or []:
        ref = str(ref or "").strip().strip("\"'“”‘’").strip()
        if not ref:
            continue
        if Path(ref).is_absolute():
            p = _plain_file(ref)
            if p is None or skipped(p):
                missing.append(ref)
            else:
                add(p)
            continue
        folder_word, pat = "", ref
        m = re.match(r"^(.*?)\s+(?:in|from|inside)\s+(?:my\s+|the\s+)?(.+)$", ref, re.I)
        if "*" in ref and m and "*" in m.group(1):
            pat, folder_word = m.group(1).strip(), m.group(2).strip()
        parts = [x for x in re.split(r"[\\/]+", pat) if x]
        if len(parts) > 1 and not folder_word and "*" in parts[-1]:
            folder_word, parts = "/".join(parts[:-1]), parts[-1:]
        if "*" in pat:
            if not folder_word:
                amb[ref] = []                                    # a glob with no folder: which folder?
                continue
            fw = folder_word.lower().replace("\\", "/").strip("/")
            dirs = []
            for r in roots:
                if r.name.lower() == fw.split("/")[-1] and r.as_posix().lower().endswith(fw):
                    dirs.append(r)
                for rel, is_dir, *_ in _index(r):
                    if is_dir and ("/" + Path(rel).as_posix().lower()).endswith("/" + fw):
                        dirs.append(r / rel)
            dirs = [d for d in dirs if not skipped(d) and not in_secret_dir(d)]
            dirs = list(dict.fromkeys(dirs))
            if len(dirs) > 1:
                amb[ref] = dirs[:8]
                continue
            if not dirs:
                missing.append(ref)
                continue
            got = 0
            try:
                names = sorted(os.listdir(dirs[0]))
            except OSError:
                names = []
            for n in names:
                if fnmatch.fnmatch(n.lower(), parts[-1].lower()):
                    p = _plain_file(dirs[0] / n)
                    if p is not None and got < limit:
                        add(p)
                        got += 1
            if not got:
                missing.append(ref)
            continue
        want = [x.lower() for x in parts]
        hits = []
        for r in roots:
            for rel, is_dir, *_ in _index(r):
                if is_dir:
                    continue
                rp = [x.lower() for x in Path(rel).parts]
                name = rp[-1]
                last = want[-1]
                if not (name == last or (("." not in last or Path(last).suffix == "") and Path(name).stem == last)):
                    continue
                if len(want) > 1 and rp[-len(want):-1] != want[:-1] and not (Path(r).name.lower() == want[0] and rp[:-1] == want[1:-1]):
                    continue
                full = r / rel
                if skipped(full):
                    continue
                p = _plain_file(full)
                if p is not None and p not in hits:
                    hits.append(p)
        if len(hits) == 1:
            add(hits[0])
        elif hits:
            amb[ref] = hits[:8]
        else:
            missing.append(ref)
    return found, missing, amb


def _listing(folder, n=60):
    items = []
    try:
        with os.scandir(folder) as it:
            for e in it:
                if SECRET_FILE.search(e.name) or e.name.lower() in SECRET_DIRS:
                    continue
                try:
                    items.append((not e.is_dir(follow_symlinks=False), e.name.lower(), e.name + (os.sep if e.is_dir(follow_symlinks=False) else "")))
                except OSError:
                    continue
    except OSError:
        return {"path": str(folder), "items": [], "count": 0}
    items.sort()
    return {"path": str(folder), "items": [x[2] for x in items[:n]], "count": len(items)}


def lookup(q, fs=None, budget=HARD_LIMIT):
    """Work out which file or folder a spoken request means, and read it if it is inside an allowed folder.

    `fs` is the folder check already made for the same request (explicit paths and folders matched by name).
    Returns {need_access, files, listing, candidates, ambiguous, scope, missing}.
    """
    res = {"need_access": None, "files": [], "listing": None, "candidates": [], "ambiguous": False, "scope": [], "missing": None}
    fs = fs or {}
    ql, qt = q.lower(), tokens(q)
    scopes, used = [], set()                      # folders the request names, and the words that named them

    for x in fs.get("paths", []):
        p = Path(x["path"])
        if not x.get("exists"):
            continue
        used |= tokens(p.name)
        if p.is_file():
            if root_of(p):
                res["files"].append(read_text(p, budget))
                res["scope"] = [str(p.parent)]
                return res
            res["need_access"] = str(p.parent)
            return res
        if root_of(p):
            scopes.append(p)
        elif not res["need_access"]:
            res["need_access"] = str(p)
    for m in fs.get("matches", []):
        p = Path(m["path"])
        if root_of(p):
            scopes.append(p)
            used |= set(m.get("matched", []))
        elif m.get("exact") and not scopes and not res["need_access"]:
            res["need_access"] = str(p)
            used |= set(m.get("matched", []))
    named_folder = bool(scopes)
    if not scopes:
        if res["need_access"]:
            return res                              # the request names a real folder that has not been allowed
        scopes = sorted((Path(r) for r in allowed()), key=lambda r: -_LAST_USED.get(str(r), 0))
        if not scopes:
            return res
    res["need_access"] = None                       # an allowed folder was named: stay inside it
    res["scope"] = [str(s) for s in scopes]

    want = {t for t in qt - GENERIC - used if len(t) >= 2 and not (t.isdigit() and len(t) < 3)}
    scored = []
    for s in scopes:
        root = root_of(s)
        base = Path(s)
        for rel, is_dir, size, mtime, depth in _index(root):
            full = Path(root) / rel
            if base != Path(root) and not _within(full, base):
                continue
            name = full.name
            nt = tokens(Path(name).stem if not is_dir else name)
            if name.lower() in ql and len(name) >= 4:
                score = 100.0
            else:
                hit = want & nt
                if not hit or max(len(t) for t in hit) < 3:
                    continue
                score = 10.0 * len(hit) + 5.0 * len(hit) / max(1, len(nt)) + 2.0 * len(want & tokens(str(Path(rel).parent)))
            d = len(full.relative_to(base).parts) - 1
            scored.append((score - 0.6 * d - (0.3 if is_dir else 0), str(full), is_dir))
    scored.sort(key=lambda x: (-x[0], len(x[1])))

    if not scored:
        if want:
            res["missing"] = " ".join(sorted(want))
        if named_folder:
            # "look at <folder>" with no file named: show what is in it, and its README if it has one
            top = scopes[0]
            res["listing"] = _listing(top)
            if not want and top.is_dir():
                readme = next((top / n for n in sorted(os.listdir(top)) if n.lower().startswith("readme") and (top / n).is_file()), None)
                if readme:
                    res["files"].append(read_text(readme, budget // 2))
        return res

    best = scored[0]
    res["candidates"] = [x[1] for x in scored[:6]]
    res["ambiguous"] = len(scored) > 1 and scored[1][0] > best[0] - 0.25 and scored[1][2] == best[2]
    if res["ambiguous"]:
        return res
    if best[2]:
        res["listing"] = _listing(best[1])
    else:
        res["files"].append(read_text(best[1], budget))
    return res
