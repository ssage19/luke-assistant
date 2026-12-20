"""New projects from the phone: "Where new projects go" and a small folder browser (2026-12-20, 1.2.0).

The user chooses parent folders on the PC (Settings > Phones > "Where new projects go"; luke_prefs `project_roots`).
The phone may then, only under those:
  - browse two levels of folders (names only: never files, never hidden, system, private or junctioned folders),
  - pick one as the folder for a new task (the folder gets the same kind of key luke_remote.projects() hands out, so
    POST /phone/new is unchanged and still never receives a path),
  - create a new folder (one name, at most two levels under a root), with `git init` in it, and start a task there.

Every path the phone sends is (root key, relative path of at most one folder name, new name): each part is checked
to be an existing, plain child of the one before it, so `..`, separators, links and junctions never get through.

    GET  /phone/folders?root=<key>&path=<name>     -> {roots, root, path, entries:[{name, key, git, kids}], can_create}
    POST /phone/folder/new {root, path, name, git} -> {ok, key, name, git}
    page: GET /phonelink/roots, POST /phonelink/roots {add|remove: path}
"""
import os
import re
import stat
import subprocess
import time
from pathlib import Path

import luke_platform as P

MAX_DEPTH = 2            # folders a root's children and grandchildren; a new folder lands at depth 1 or 2
MAX_ENTRIES = 200
MAX_ROOTS = 8
SKIP = {"node_modules", "__pycache__", ".git", "$recycle.bin", "system volume information", "appdata", "library",
        "venv", ".venv", "server-venv", "site-packages", "windowsapps", "recovery", "config.msi", "msocache"}
NAME_BAD = re.compile(r'[<>:"/\\|?*\x00-\x1f\x7f]')
RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}


class Refused(Exception):
    pass


def _fkey(folder):
    return os.path.normcase(os.path.normpath(str(folder or "")))


# ------------------------------------------------------------------------------------------------ the roots
def _files():
    import luke_files
    return luke_files


def root_problem(p):
    """Why a folder can't be a place for new projects, or ""."""
    F = _files()
    p = Path(os.path.expanduser(str(p)))
    if not p.is_absolute():
        return "write the whole path, starting with its drive"
    try:
        p = p.resolve(strict=True)
    except OSError:
        return "that folder does not exist"
    if not p.is_dir():
        return "that is a file, not a folder"
    top = p.parts[1].lower() if len(p.parts) > 1 else ""
    if top in F.NEVER_ALLOW:
        return "that is one of the system's own folders"
    if top in F.HOMES and len(p.parts) == 2:
        return "that holds every user's home folder; choose your own folder or one inside it"
    if F.in_secret_dir(p) or (p.parent != p and _private_name(p.name)):
        return "that folder is private"
    return ""


def roots():
    import luke_prefs
    out = []
    for r in luke_prefs.get("project_roots") or []:
        if isinstance(r, str) and os.path.isdir(r) and not root_problem(r):
            out.append(str(Path(r)))
    return out[:MAX_ROOTS]


def set_roots(add=None, remove=None):
    """-> (ok, message, roots). The page's Settings list; a parent and its child are both fine to keep."""
    import luke_prefs
    cur = [str(Path(r)) for r in (luke_prefs.get("project_roots") or []) if isinstance(r, str)]
    if add:
        why = root_problem(add)
        if why:
            return False, why, roots()
        p = str(Path(os.path.expanduser(add)).resolve())
        if not any(_fkey(p) == _fkey(x) for x in cur):
            if len(cur) >= MAX_ROOTS:
                return False, f"that is the limit of {MAX_ROOTS} places", roots()
            cur.append(p)
    if remove:
        cur = [x for x in cur if _fkey(x) != _fkey(remove)]
    ok, msg = luke_prefs.set("project_roots", cur)
    return ok, msg or "", roots()


def _root_by_key(k):
    import luke_remote as R
    for r in roots():
        if R._key(r) == k:
            return r
    return None


# ------------------------------------------------------------------------------------------------ browsing
def _private_name(name):
    F = _files()
    n = name.lower()
    return n.startswith((".", "$", "~")) or n in SKIP or n in F.SECRET_DIRS or n in (F.HOME_PRIVATE or ())


def _plain_dir(p):
    """A real folder: not a link, junction or other reparse point, not hidden or system on Windows."""
    try:
        st = os.lstat(p)
    except OSError:
        return False
    if not stat.S_ISDIR(st.st_mode):
        return False
    attrs = getattr(st, "st_file_attributes", 0)
    if attrs & (0x400 | 0x2 | 0x4):            # reparse point (junction, symlink), hidden, system
        return False
    return True


def _child(parent, name):
    """parent / name when name is one plain, visible child folder of parent; else Refused."""
    if not isinstance(name, str) or not name or name in (".", "..") or NAME_BAD.search(name) or _private_name(name):
        raise Refused("That folder isn't one I can show.")
    p = Path(parent) / name
    if p.parent != Path(parent) or not _plain_dir(p):
        raise Refused("That folder isn't one I can show.")
    return p


def _listing(folder):
    out = []
    try:
        with os.scandir(folder) as it:
            for e in it:
                if len(out) >= MAX_ENTRIES:
                    break
                if _private_name(e.name) or not _plain_dir(e.path):
                    continue
                out.append(e.name)
    except OSError:
        pass
    return sorted(out, key=str.lower)


def _has_kids(folder):
    try:
        with os.scandir(folder) as it:
            return any(not _private_name(e.name) and _plain_dir(e.path) for e in it)
    except OSError:
        return False


def _register(folder):
    import luke_remote as R
    k = R._key(str(folder))
    with R._LOCK:
        R._KEYS[k] = str(folder)
    return k


def _resolve(root_key, path):
    root = _root_by_key(str(root_key or ""))
    if not root:
        raise Refused("That place isn't on your list any more. Choose it again on the PC: Settings › Phones.")
    parts = [x for x in str(path or "").split("/") if x]
    if len(parts) > MAX_DEPTH - 1:
        raise Refused("That is deeper than I browse from the phone.")
    here = Path(root)
    for name in parts:
        here = _child(here, name)
    return root, parts, here


def browse(root_key=None, path=""):
    import luke_remote as R
    rs = roots()
    out = {"roots": [{"key": R._key(r), "name": Path(r).name or r, "path_hint": _hint(r)} for r in rs]}
    if not rs:
        out.update({"root": "", "path": "", "entries": [], "can_create": False,
                    "message": "Choose where new projects go on the PC first: Settings › Phones › Where new projects go."})
        return out
    root, parts, here = _resolve(root_key or R._key(rs[0]), path)
    depth = len(parts)
    entries = []
    for name in _listing(here):
        f = here / name
        entries.append({"name": name, "key": _register(f), "git": (f / ".git").exists(),
                        "kids": depth + 1 < MAX_DEPTH and _has_kids(f)})
    out.update({"root": R._key(root), "path": "/".join(parts), "here": (Path(root).name or root) + "".join("/" + x for x in parts),
                "here_key": _register(here) if depth else "", "entries": entries,
                "can_create": depth < MAX_DEPTH})
    if not depth and _files().too_broad(here):
        out["here_key"] = ""                     # a drive or a whole home is never a project folder itself
    return out


def _hint(r):
    """A short form of a root for the phone: its drive and last name, never the whole path."""
    p = Path(r)
    if p.parent == p:
        return str(p)
    return (p.anchor or "/") + ("…/" if len(p.parts) > 2 else "") + p.name


# ------------------------------------------------------------------------------------------------ a new folder
def name_problem(name):
    n = (name or "").strip()
    if not n:
        return "Give the folder a name."
    if len(n) > 64:
        return "That name is too long (64 characters at most)."
    if NAME_BAD.search(n):
        return 'A folder name can\'t hold < > : " / \\ | ? * .'
    if n.startswith((".", "$", "~", "-")) or n.endswith((".", " ")):
        return "A folder name can't start with . $ ~ - or end with a dot or a space."
    if n.split(".")[0].lower() in RESERVED:
        return "Windows keeps that name for itself."
    return ""


def git_init(folder):
    """git init -q in a new folder; -> (ok, note). git missing is not an error."""
    try:
        r = subprocess.run(["git", "init", "-q"], cwd=str(folder), capture_output=True, text=True, timeout=30,
                           creationflags=P.NO_WINDOW)
    except FileNotFoundError:
        return False, "git isn't installed, so it is a plain folder"
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, f"git init did not run ({type(e).__name__})"
    return r.returncode == 0, "" if r.returncode == 0 else "git init did not finish"


def create(root_key, path, name, git=True):
    """-> {ok, key, name, git, note}; Refused with a message for the phone."""
    why = name_problem(name)
    if why:
        raise Refused(why)
    root, parts, here = _resolve(root_key, path)
    if len(parts) >= MAX_DEPTH:
        raise Refused("That is deeper than I create folders from the phone.")
    name = name.strip()
    target = here / name
    if target.parent != here:
        raise Refused("That name isn't a single folder.")
    if _private_name(name):
        raise Refused("That name is one I keep hidden; choose another.")
    if os.path.lexists(target):
        raise Refused(f"{name} exists already there. Pick it from the list instead.")
    try:
        target.mkdir()
    except FileExistsError:
        raise Refused(f"{name} exists already there.")
    except OSError as e:
        raise Refused(f"I couldn't make it: {e.strerror or type(e).__name__}.")
    did_git, note = git_init(target) if git else (False, "")
    return {"ok": True, "key": _register(target), "name": name, "git": did_git, "note": note, "t": time.time()}


def _validate_roots(value):
    """luke_prefs check for project_roots, however it is set (page, voice, a hand-edited call)."""
    if not isinstance(value, list) or len(value) > MAX_ROOTS or not all(isinstance(x, str) for x in value):
        return False, f"project_roots is a list of at most {MAX_ROOTS} folder paths."
    for x in value:
        why = root_problem(x)
        if why:
            return False, f"{x}: {why}."
    return True, ""


def register():
    import luke_prefs
    luke_prefs.VALIDATORS["project_roots"] = _validate_roots
