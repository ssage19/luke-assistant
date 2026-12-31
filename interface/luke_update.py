"""Luke keeps himself up to date from his GitHub releases (2026-12-19).

    python interface/luke_update.py status          what is installed, what is available, what is staged
    python interface/luke_update.py check           ask GitHub now (and download + verify a newer release)
    python interface/luke_update.py apply [--start] install what is staged (Luke must not be running; --start: start
                                                    him afterwards). The server runs this, detached, when he is idle.
    python interface/luke_update.py rollback [--start]   put back the version before the last update

Routes (Luke's page only, wired like /setup/*: luke_term.check = loopback, his Origin, the per-start X-Luke-Key):
    GET  /update/state         version, install kind, auto, the latest release, what is staged, the last result
    GET  /update/diagnostics   doctor.py --report (Markdown, personal details taken out) for "Copy Diagnostics"
    POST /update/check         ask GitHub now                         POST /update/auto {on}   the switch
    POST /update/apply         install the newer version now          POST /update/rollback    back to the one before
    POST /update/seen          the "Updated to …" line has been shown

How an update travels (every step can stop it; nothing is half applied):
 1. check: GET https://api.github.com/repos/<REPO>/releases/latest (ETag, so an unchanged answer costs nothing), at most
    every six hours and on demand. A private repository answers 404: that is said plainly and nothing else happens.
 2. stage: the release must carry luke-<v>.zip, luke-<v>.zip.sha256, manifest.json and (since 1.1.2) manifest.json.sig,
    an Ed25519 signature of the manifest's exact bytes by a key in SIGNING_KEYS (luke_sign; scripts/release.py signs
    with a key kept only on the release PC), so a release published by anyone else is refused.
    Their download addresses must be that repository's own release assets (https only; redirects only to GitHub's
    download hosts), sizes are capped, the zip's SHA-256 must equal both the .sha256 file and the manifest, and the
    manifest must name this version and an updater this one understands. The zip is unpacked by luke_archive's
    safe_extract (nothing outside the folder, no links) into interface/update/staged/<v>/tree and checked again (its
    VERSION, its server). A git checkout instead fetches the release tag from its origin (which must be this repository).
 3. apply, only while Luke is idle (no turn, speech or voice check for five minutes and no session prompt open) or at
    the next `luke_ctl.py start`: a detached helper stops Luke by port (luke_ctl; the session host keeps running),
    copies the release's files over the install one by one (each through a temporary file and one rename), keeping
    every file it replaces or removes in interface/update/backup/<from>-to-<to>-<time>/, runs pip when
    interface/requirements.txt changed and rebuilds the page. Any error puts every file back from that backup (also
    after a crash: the backup's record says "applying" until it is done, and recover() finishes the rollback). Then
    Luke is started again and the page says "Updated to X — what's new" once. A git checkout is fast-forwarded to the
    release tag only when its tracked files are clean, it is on main/master or detached, and the tag is ahead of it.
 4. never touched: the profile, interface/*.json and *.key (settings, memories, devices, secrets), host/, phone/,
    logs/, voice_check/, claude_work/, the venv, models/, tools/, .git (PROTECT). Only files the release itself holds
    are written; files an older release held and this one does not are removed (interface/update/installed.json).
 5. rollback: puts the files of the backup back (pip again if requirements changed) and skips that version for the
    automatic updates; "Install now" still offers it.

Standard library only (luke_platform, luke_archive), so it runs before anything is installed and when the venv is broken.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import luke_platform as P  # noqa: E402

REPO = "ssage19/luke-assistant"
API = "https://api.github.com"
ASSET_BASE = "https://github.com"
DOWNLOAD_HOSTS = ("github.com", "objects.githubusercontent.com", "release-assets.githubusercontent.com",
                  "github-releases.githubusercontent.com", "codeload.github.com")
TEST_HTTP_HOSTS = set()             # tests only: hosts a stand-in may use over plain http (never set by Luke)
UPDATER = 1                         # a manifest whose min_updater is higher needs the installer run again by hand
# Ed25519 public keys (hex) whose signature on manifest.json is accepted (scripts/release.py --new-signing-key). A new
# key is added here one release BEFORE it signs anything, so copies that update in between already know it.
SIGNING_KEYS = ("7961c4df8d60444628617866c2b4ae586e37f48a9551f5df2939f5ca4d0f2639",)
CHECK_EVERY_S = 6 * 3600
IDLE_S = 300
MAX_ZIP = 300 * 1024 * 1024
MAX_SMALL = 1024 * 1024
UA = "luke-updater/1"
KEEP_BACKUPS = 2

ROOT = HERE.parent
_LOCK = threading.RLock()
ACT = {"t": time.time()}            # the last thing a person did with Luke (touch(): turns, speech, voice check)
PROMPTS = None                      # callable -> sessions at a prompt; default: luke_term.stats_part()["prompts"]
FAIL_AFTER = None                   # tests: raise after this many files are written (proves the rollback)
RUNNERS = {}                        # tests: "pip" / "page" -> callable(root) -> (ok, text), instead of the real steps

PROTECT = [re.compile(p) for p in (
    r"^\.git(/|$)", r"^\.luke(/|$)", r"(^|/)[^/]*Assistant Profile[^/]*\.md$", r"^interface/[^/]+\.(json|key)$",
    r"^interface/(host|phone|logs|voice_check|claude_work|server-venv|aider-venv|update|workspace)(/|$)",
    r"^(models|tools|imagelab|dist)(/|$)", r"^interface/voice/(?!.*\.py$)", r"^interface/channel/node_modules(/|$)",
    r"^interface/channel/luke\.mcp\.json$", r"(^|/)__pycache__(/|$)", r"(^|/)[^/]*venv[^/]*(/|$)",
    r"\.(gguf|onnx|jks|keystore|p12|pfx)$", r"(^|/)\.env(\.|$)")]


class UpdateError(Exception):
    pass


def set_root(root):
    """Point the updater at another install (the tests' temporary ones)."""
    global ROOT
    ROOT = Path(root).resolve()


def udir():
    return ROOT / "interface" / "update"


def protected(rel):
    rel = rel.replace("\\", "/")
    return any(p.search(rel) for p in PROTECT)


def log(line):
    try:
        d = ROOT / "interface" / "logs"
        d.mkdir(parents=True, exist_ok=True)
        with open(d / "update.log", "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + line + "\n")
    except OSError:
        pass


def _ledger(line, result="ok"):
    """The record (1.3): one line in this install's logs/timeline.jsonl (the helper runs while Luke is stopped, so it
    appends to the file itself). Never raises."""
    try:
        import secrets as _s
        d = ROOT / "interface" / "logs"
        d.mkdir(parents=True, exist_ok=True)
        e = {"id": "a" + _s.token_hex(5), "t": round(time.time(), 1), "kind": "act", "action": "update", "line": line[:140],
             "who": "system", "said": "", "folder": "", "name": "", "result": result, "undo": None, "undone": False}
        with open(d / "timeline.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
    except Exception:  # noqa: BLE001
        pass


# ---------------------------------------------------------------- versions and state
def vtuple(s):
    m = re.fullmatch(r"v?(\d{1,4})\.(\d{1,4})\.(\d{1,6})", str(s or "").strip())
    return tuple(int(x) for x in m.groups()) if m else None


def current_version():
    try:
        return (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    except OSError:
        return "0.0.0"


def install_kind():
    """'git' for a clone (updated by fast-forward), else 'release' (updated from the zip)."""
    return "git" if (ROOT / ".git").exists() else "release"


DEFAULT = {"auto": True, "last_check": 0, "etag": "", "release": None, "error": "", "staged": None, "applying": None,
           "last": None, "previous": None, "just_updated": None, "skip": "", "failed": "", "stage_tried": 0}


def load():
    try:
        d = json.loads((udir() / "state.json").read_text(encoding="utf-8"))
        return {**DEFAULT, **(d if isinstance(d, dict) else {})}
    except (OSError, ValueError):
        return dict(DEFAULT)


def save(st):
    udir().mkdir(parents=True, exist_ok=True)
    tmp = udir() / "state.json.tmp"
    tmp.write_text(json.dumps(st, indent=1), encoding="utf-8")
    os.replace(tmp, udir() / "state.json")


def update_state(**kw):
    with _LOCK:
        st = load()
        st.update(kw)
        save(st)
        return st


# ---------------------------------------------------------------- the network, narrowly
def _host_ok(u, hosts):
    if u.username or u.password or not u.hostname:
        return False
    if u.scheme == "https":
        return u.hostname.lower() in hosts
    return u.scheme == "http" and u.hostname.lower() in TEST_HTTP_HOSTS


def asset_prefix(tag):
    return f"{ASSET_BASE}/{REPO}/releases/download/{tag}/"


def asset_url_ok(url, tag):
    """Only this repository's own release assets, for this tag; https (a stand-in in the tests may use http)."""
    u = urllib.parse.urlsplit(url or "")
    base = urllib.parse.urlsplit(ASSET_BASE)
    if not _host_ok(u, (base.hostname or "",)) or u.scheme != base.scheme or u.port != base.port:
        return False
    if u.query or u.fragment or ".." in u.path or "%" in u.path:
        return False
    return url.startswith(asset_prefix(tag)) and "/" not in url[len(asset_prefix(tag)):]


class _Redirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        u = urllib.parse.urlsplit(newurl)
        if not _host_ok(u, DOWNLOAD_HOSTS):
            raise UpdateError(f"refused: a download was sent on to {u.hostname or newurl[:60]}, which is not GitHub")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_OPENER = urllib.request.build_opener(_Redirects)


def _open(url, headers=None, timeout=30):
    return _OPENER.open(urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})}), timeout=timeout)


def _read_capped(r, cap):
    body = r.read(cap + 1)
    if len(body) > cap:
        raise UpdateError("refused: an answer from GitHub was larger than it may be")
    return body


def _say_http(e):
    if isinstance(e, urllib.error.HTTPError):
        if e.code == 404:
            return ("I can't see Luke's releases on GitHub (github.com/" + REPO + "): the repository is private for now, "
                    "or has no release yet. Updates will work once it is public. Nothing is wrong with this install.")
        if e.code in (403, 429) and (e.headers.get("X-RateLimit-Remaining") == "0" or e.code == 429):
            return "GitHub's limit on update checks from this address was reached; I'll try again in a few hours."
        return f"GitHub answered {e.code} to the update check; I'll try again later."
    if isinstance(e, UpdateError):
        return str(e)
    return "I couldn't reach GitHub to check for updates (no connection?); I'll try again later."


# ---------------------------------------------------------------- 1. check
def _parse_release(d):
    if not isinstance(d, dict) or d.get("draft") or d.get("prerelease"):
        return None
    tag = str(d.get("tag_name") or "")[:40]
    if not vtuple(tag):
        return None
    assets = {}
    for a in d.get("assets") or []:
        if isinstance(a, dict) and isinstance(a.get("name"), str):
            assets[a["name"][:120]] = {"url": str(a.get("browser_download_url") or "")[:400], "size": int(a.get("size") or 0)}
    return {"tag": tag, "version": ".".join(map(str, vtuple(tag))), "name": str(d.get("name") or tag)[:120],
            "notes": str(d.get("body") or "")[:20000], "published": str(d.get("published_at") or "")[:40],
            "url": str(d.get("html_url") or "")[:300], "assets": assets}


def check(force=False, now=None, stage_too=None):
    """Ask GitHub for the newest release (no more than every six hours unless force). -> the state."""
    now = now or time.time()
    st = load()
    if not force and now - (st.get("last_check") or 0) < CHECK_EVERY_S:
        return st
    hdr = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    if st.get("etag") and st.get("release"):
        hdr["If-None-Match"] = st["etag"]
    rel, etag, err = st.get("release"), st.get("etag") or "", ""
    try:
        with _open(f"{API}/repos/{REPO}/releases/latest", hdr) as r:
            d = json.loads(_read_capped(r, MAX_SMALL))
            rel, etag = _parse_release(d), r.headers.get("ETag") or ""
            if rel is None:
                err = "GitHub's newest release of Luke has no version number I understand."
    except urllib.error.HTTPError as e:
        if e.code != 304:
            err = _say_http(e)
            if e.code == 404:
                rel, etag = None, ""
    except Exception as e:  # noqa: BLE001
        err = _say_http(e)
    st = update_state(last_check=now, release=rel, etag=etag, error=err)
    log(f"check: {'error: ' + err if err else ('latest ' + rel['version'] if rel else 'no release')}")
    if (stage_too if stage_too is not None else st.get("auto")) and not err:
        st = maybe_stage(st, now, force=True)
    return st


def maybe_stage(st, now=None, force=False):
    """Download and verify a newer release in the background (automatic updates). A version rolled back from or that
    failed to install is not fetched again by itself; a failed download is tried again after an hour. One that failed
    stays staged (Install Now can try it again) but does not keep a newer version from being fetched (1.3.1)."""
    now = now or time.time()
    waiting = (st.get("staged") or {}).get("version")
    if not available(st) or (waiting and waiting not in (st.get("skip"), st.get("failed"))):
        return st
    v = st["release"]["version"]
    if v in (st.get("skip"), st.get("failed")) or (not force and now - (st.get("stage_tried") or 0) < 3600):
        return st
    update_state(stage_tried=now)
    try:
        stage(st)
    except Exception as e:  # noqa: BLE001
        update_state(error=_say_http(e))
        log(f"stage failed: {e}")
    return load()


def available(st=None):
    st = st or load()
    rel = st.get("release")
    cur, new = vtuple(current_version()), vtuple((rel or {}).get("version"))
    return bool(cur and new and new > cur)


# ---------------------------------------------------------------- 2. stage (download, verify, unpack)
def _fetch_asset(rel, name, cap):
    a = rel["assets"].get(name)
    if not a:
        raise UpdateError(f"the release {rel['tag']} has no {name}: it can't be installed automatically")
    if not asset_url_ok(a["url"], rel["tag"]):
        raise UpdateError(f"refused: {name} is not one of {REPO}'s own release files")
    if a["size"] and a["size"] > cap:
        raise UpdateError(f"refused: {name} is larger than an update may be")
    return a


def signed_ok(raw, sig):
    """manifest.json's exact bytes carry a valid signature by one of SIGNING_KEYS (luke_sign, standard library)."""
    import luke_sign
    return any(luke_sign.verify(bytes.fromhex(k), raw, sig) for k in SIGNING_KEYS)


def _small(rel, name):
    a = _fetch_asset(rel, name, 64 * 1024)
    with _open(a["url"], timeout=60) as r:
        return _read_capped(r, 64 * 1024)


def _download(url, dest, cap, want_sha):
    part = dest.with_name(dest.name + ".part")
    h, n = hashlib.sha256(), 0
    with _open(url, timeout=60) as r, open(part, "wb") as out:
        for block in iter(lambda: r.read(1 << 20), b""):
            n += len(block)
            if n > cap:
                out.close()
                part.unlink(missing_ok=True)
                raise UpdateError("refused: the download is larger than an update may be")
            out.write(block)
            h.update(block)
    if h.hexdigest() != want_sha:
        part.unlink(missing_ok=True)
        raise UpdateError("refused: the download did not match its published checksum; it was deleted")
    os.replace(part, dest)
    return n


def stage(st=None):
    """Download and verify the newer release, ready to apply. -> the staged record."""
    st = st or load()
    rel = st.get("release")
    if not available(st):
        raise UpdateError("there is no newer version to install")
    v = rel["version"]
    if (st.get("staged") or {}).get("version") == v and _staged_ok(st["staged"]):
        return st["staged"]
    if install_kind() == "git":
        sg = _stage_git(rel)
    else:
        sg = _stage_zip(rel)
    update_state(staged=sg, error="")
    log(f"staged {v} ({'git' if sg.get('git') else 'release zip'})")
    return sg


def _staged_ok(sg):
    if sg.get("git"):
        return True
    return (udir() / "staged" / sg["version"] / "tree" / "VERSION").is_file()


def _stage_zip(rel):
    v = rel["version"]
    raw = _small(rel, "manifest.json")
    if "manifest.json.sig" not in rel["assets"]:
        raise UpdateError(f"refused: the release {rel['tag']} is not signed; run the installer again if you trust it")
    try:
        sig = bytes.fromhex(_small(rel, "manifest.json.sig").decode("ascii", "replace").strip())
    except ValueError:
        sig = b""
    if not signed_ok(raw, sig):
        raise UpdateError("refused: the release's signature is not Luke's (manifest.json.sig does not match)")
    try:
        man = json.loads(raw)
    except ValueError:
        raise UpdateError("refused: the release's manifest.json is not JSON")
    zname = f"luke-{v}.zip"
    want = str(man.get("sha256") or "").lower()
    if man.get("name", "luke") != "luke" or man.get("version") != v or man.get("zip", zname) != zname:
        raise UpdateError("refused: the release's manifest names another version or file")
    if not re.fullmatch(r"[0-9a-f]{64}", want):
        raise UpdateError("refused: the manifest has no SHA-256 for the package")
    if int(man.get("min_updater") or 1) > UPDATER:
        raise UpdateError(f"Luke {v} needs a newer updater: run the installer again to get it (your settings are kept)")
    sha_line = _small(rel, zname + ".sha256").decode("ascii", "replace").split()
    if not sha_line or sha_line[0].lower() != want:
        raise UpdateError("refused: the package's .sha256 file and its manifest disagree")
    a = _fetch_asset(rel, zname, MAX_ZIP)
    if man.get("size") and a["size"] and int(man["size"]) != a["size"]:
        raise UpdateError("refused: the package's size is not the one its manifest gives")
    base = udir() / "staged" / v
    shutil.rmtree(base, ignore_errors=True)
    base.mkdir(parents=True)
    try:
        return _unpack(rel, a, base, zname, want)
    except BaseException:
        shutil.rmtree(base, ignore_errors=True)
        raise


def _unpack(rel, a, base, zname, want):
    v, tag = rel["version"], rel["tag"]
    zpath = base / zname
    _download(a["url"], zpath, MAX_ZIP, want)
    import luke_archive
    tmp = base / "unpack"
    luke_archive.safe_extract(zpath, tmp)
    tops = [p for p in tmp.iterdir()]
    top = tops[0] if len(tops) == 1 and tops[0].is_dir() else tmp
    vfile = top / "VERSION"
    if not vfile.is_file() or vfile.read_text(encoding="utf-8").strip() != v:
        raise UpdateError("refused: the package's VERSION is not the release's")
    for need in ("interface/luke_server.py", "interface/luke_update.py", "interface/requirements.txt"):
        if not (top / need).is_file():
            raise UpdateError(f"refused: the package has no {need}")
    os.replace(top, base / "tree")
    shutil.rmtree(tmp, ignore_errors=True)
    zpath.unlink(missing_ok=True)
    return {"version": v, "tag": tag, "sha256": want, "notes": rel.get("notes", "")[:20000], "t": time.time()}


def _git(*args, timeout=120):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_SSH_COMMAND="ssh -o BatchMode=yes", GCM_INTERACTIVE="never")
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, timeout=timeout, env=env,
                       creationflags=P.NO_WINDOW)
    return r.returncode, (r.stdout or "").strip(), (r.stderr or "").strip()


def origin_ok():
    code, url, _ = _git("remote", "get-url", "origin", timeout=20)
    u = url.replace("\\", "/").lower().removesuffix(".git").rstrip("/")
    return code == 0 and u.endswith(REPO.lower()) and (u.endswith("/" + REPO.lower()) or u.endswith(":" + REPO.lower()))


def git_blocker():
    """Why this checkout cannot be fast-forwarded, or ''."""
    if not shutil.which("git"):
        return "git is not installed, so this checkout can't be updated"
    if not origin_ok():
        return "this checkout's origin is not Luke's repository; update it yourself"
    code, out, _ = _git("status", "--porcelain", "--untracked-files=no", timeout=60)
    if code != 0 or out:
        return "this checkout has changes of its own; commit or stash them and I'll update it"
    code, br, _ = _git("symbolic-ref", "-q", "--short", "HEAD", timeout=20)
    if code == 0 and br not in ("main", "master"):
        return f"this checkout is on the branch {br}; I only update main (or a release tag)"
    return ""


def _stage_git(rel):
    why = git_blocker()
    if why:
        raise UpdateError(why)
    tag = rel["tag"]
    code, _, err = _git("fetch", "--quiet", "--no-tags", "origin", f"+refs/tags/{tag}:refs/tags/{tag}", timeout=300)
    if code:
        raise UpdateError("git could not fetch the release: " + err[-200:])
    code, rev, _ = _git("rev-parse", "--verify", f"refs/tags/{tag}^{{commit}}")
    if code:
        raise UpdateError(f"the tag {tag} is not a commit")
    code, _, _ = _git("merge-base", "--is-ancestor", "HEAD", rev)
    if code:
        raise UpdateError("this checkout has commits the release doesn't have; update it yourself")
    return {"version": rel["version"], "tag": tag, "git": True, "rev": rev, "notes": rel.get("notes", "")[:20000],
            "t": time.time()}


# ---------------------------------------------------------------- 3. apply (Luke not running), with a full rollback
def _files(tree):
    out = []
    for p in tree.rglob("*"):
        if p.is_file() and not p.is_symlink():
            rel = p.relative_to(tree).as_posix()
            if not protected(rel):
                out.append(rel)
    return sorted(out)


def _copy_atomic(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + ".luke-update-tmp")
    shutil.copy2(src, tmp)
    os.replace(tmp, dst)


def _same(a, b):
    try:
        return a.stat().st_size == b.stat().st_size and a.read_bytes() == b.read_bytes()
    except OSError:
        return False


def _write_rec(bdir, rec):
    tmp = bdir / "record.json.tmp"
    tmp.write_text(json.dumps(rec, indent=1), encoding="utf-8")
    os.replace(tmp, bdir / "record.json")


def _journal(bdir, kind, rel):
    """One line per change, appended and flushed BEFORE the change: a crash can never leave a change unrecorded."""
    with open(bdir / "journal.txt", "a", encoding="utf-8") as f:
        f.write(f"{kind} {rel}\n")
        f.flush()
        os.fsync(f.fileno())


def _read_journal(bdir):
    try:
        lines = (bdir / "journal.txt").read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    return [(ln[0], ln[2:]) for ln in lines if len(ln) > 2 and ln[0] in "ARD" and ln[1] == " " and not protected(ln[2:])
            and ".." not in ln[2:].split("/")]


def installed_files():
    try:
        d = json.loads((udir() / "installed.json").read_text(encoding="utf-8-sig"))
        return d.get("files") if isinstance(d.get("files"), list) else None
    except (OSError, ValueError, AttributeError):
        return None


def write_installed(version, files):
    udir().mkdir(parents=True, exist_ok=True)
    tmp = udir() / "installed.json.tmp"
    tmp.write_text(json.dumps({"version": version, "files": files, "t": time.time()}), encoding="utf-8")
    os.replace(tmp, udir() / "installed.json")


def _run(argv, timeout):
    r = subprocess.run(argv, cwd=str(ROOT), capture_output=True, text=True, timeout=timeout, creationflags=P.NO_WINDOW)
    return r.returncode == 0, ((r.stdout or "") + (r.stderr or ""))[-1500:]


def run_pip():
    if "pip" in RUNNERS:
        return RUNNERS["pip"](ROOT)
    py = P.venv_python(ROOT / "interface" / "server-venv")
    if not py.exists():
        return False, f"{py} is missing: run interface/setup.py"
    return _run([str(py), "-m", "pip", "install", "--disable-pip-version-check", "-q", "-r",
                 str(ROOT / "interface" / "requirements.txt")], 1800)


def run_page():
    if "page" in RUNNERS:
        return RUNNERS["page"](ROOT)
    b = ROOT / "interface" / "ui" / "build_page.py"
    if not b.exists():
        return True, "no page builder"
    return _run([sys.executable, str(b)], 120)


def _new_backup(cur, v):
    bdir = udir() / "backup" / f"{cur}-to-{v}-{time.strftime('%Y%m%d-%H%M%S')}"
    (bdir / "files").mkdir(parents=True, exist_ok=False)
    return bdir


def rollback_rec(bdir, rec, why=""):
    """Put back everything a (finished or broken) apply changed, from its backup. Raises when a file cannot be put back."""
    if rec.get("kind") == "git":
        code, _, err = _git("reset", "--keep", rec["from_rev"], timeout=120)
        if code:
            raise UpdateError("git could not go back: " + err[-200:])
    else:
        for kind, rel in _read_journal(bdir):           # after a crash the journal knows more than the record
            lst = {"A": "added", "R": "replaced", "D": "removed"}[kind]
            if rel not in rec.setdefault(lst, []):
                rec[lst].append(rel)
        for rel in reversed(rec.get("added", [])):
            try:
                (ROOT / rel).unlink()
            except FileNotFoundError:
                pass
        for rel in rec.get("replaced", []) + rec.get("removed", []):
            src = bdir / "files" / rel
            if src.is_file():
                _copy_atomic(src, ROOT / rel)
        old = bdir / "installed.json"
        if old.is_file():
            _copy_atomic(old, udir() / "installed.json")
    if rec.get("pip_ran"):
        ok, out = run_pip()
        if not ok:
            log("rollback: pip with the old requirements failed: " + out[-300:])
    rec["state"] = "rolled back"
    rec["why"] = why[:300]
    _write_rec(bdir, rec)
    log(f"rolled back {rec.get('from')} <- {rec.get('to')}" + (f" ({why[:200]})" if why else ""))


def _apply_tree(sg):
    v, cur = sg["version"], current_version()
    tree = udir() / "staged" / v / "tree"
    if not (tree / "VERSION").is_file():
        raise UpdateError("the staged update is missing; it will be downloaded again")
    new = _files(tree)
    old = installed_files()
    bdir = _new_backup(cur, v)
    if (udir() / "installed.json").is_file():
        shutil.copy2(udir() / "installed.json", bdir / "installed.json")
    req = "interface/requirements.txt"
    rec = {"kind": "release", "from": cur, "to": v, "state": "applying", "replaced": [], "added": [], "removed": [],
           "req_changed": not _same(tree / req, ROOT / req), "pip_ran": False, "t": time.time()}
    _write_rec(bdir, rec)
    n = 0
    try:
        for rel in new:
            src, dst = tree / rel, ROOT / rel
            if dst.exists():
                if _same(src, dst):
                    continue
                (bdir / "files" / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(dst, bdir / "files" / rel)
                rec["replaced"].append(rel)
            else:
                rec["added"].append(rel)
            _journal(bdir, "R" if rel in rec["replaced"][-1:] else "A", rel)    # on disk before the file changes
            _copy_atomic(src, dst)
            n += 1
            if FAIL_AFTER is not None and n >= FAIL_AFTER:
                raise UpdateError(f"stopped on purpose after {n} files (test)")
        for rel in sorted(set(old or []) - set(new)):
            p = ROOT / rel
            if protected(rel) or not p.is_file():
                continue
            (bdir / "files" / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, bdir / "files" / rel)
            rec["removed"].append(rel)
            _journal(bdir, "D", rel)
            p.unlink()
        _write_rec(bdir, rec)
        if rec["req_changed"]:
            rec["pip_ran"] = True
            _write_rec(bdir, rec)
            ok, out = run_pip()
            if not ok:
                raise UpdateError("installing the new version's libraries failed: " + out.strip()[-300:])
        ok, out = run_page()
        if not ok:
            raise UpdateError("the page did not build: " + out.strip()[-300:])
    except BaseException as e:  # noqa: BLE001  (also KeyboardInterrupt: never leave it half done)
        rollback_rec(bdir, rec, str(e))
        raise UpdateError(str(e) if isinstance(e, UpdateError) else f"{type(e).__name__}: {e}")
    rec["state"] = "applied"
    rec["files"] = n
    _write_rec(bdir, rec)
    write_installed(v, new)
    return bdir, rec


def _apply_git(sg):
    why = git_blocker()
    if why:
        raise UpdateError(why)
    cur = current_version()
    code, head, _ = _git("rev-parse", "HEAD")
    if code:
        raise UpdateError("git could not read this checkout")
    req = ROOT / "interface" / "requirements.txt"
    before = req.read_bytes() if req.exists() else b""
    bdir = _new_backup(cur, sg["version"])
    rec = {"kind": "git", "from": cur, "to": sg["version"], "state": "applying", "from_rev": head, "to_rev": sg["rev"],
           "pip_ran": False, "t": time.time()}
    _write_rec(bdir, rec)
    try:
        code, _, err = _git("merge", "--ff-only", "--quiet", sg["rev"], timeout=300)
        if code:
            raise UpdateError("git could not fast-forward: " + err[-200:])
        if (req.read_bytes() if req.exists() else b"") != before:
            rec["pip_ran"] = True
            _write_rec(bdir, rec)
            ok, out = run_pip()
            if not ok:
                raise UpdateError("installing the new version's libraries failed: " + out.strip()[-300:])
        ok, out = run_page()
        if not ok:
            raise UpdateError("the page did not build: " + out.strip()[-300:])
    except BaseException as e:  # noqa: BLE001
        rollback_rec(bdir, rec, str(e))
        raise UpdateError(str(e) if isinstance(e, UpdateError) else f"{type(e).__name__}: {e}")
    rec["state"] = "applied"
    _write_rec(bdir, rec)
    return bdir, rec


def _prune_backups():
    bs = sorted((p for p in (udir() / "backup").glob("*") if p.is_dir()), key=lambda p: p.stat().st_mtime)
    for p in bs[:-KEEP_BACKUPS]:
        shutil.rmtree(p, ignore_errors=True)


def recover():
    """An apply that was cut off (a crash, the power) is rolled back before anything else happens."""
    n = 0
    for rec_file in (udir() / "backup").glob("*/record.json"):
        try:
            rec = json.loads(rec_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if rec.get("state") == "applying":
            rollback_rec(rec_file.parent, rec, "an update was cut off; the files were put back")
            update_state(applying=None, last={"ok": False, "version": rec.get("to"), "from": rec.get("from"),
                                              "error": "the update was cut off and undone", "t": time.time()},
                         failed=rec.get("to") or "")
            n += 1
    return n


def apply_staged():
    """Install what is staged. Luke must not be running (the helper stops him first). -> {ok, version|error}."""
    with _LOCK:
        recover()
        st = load()
        sg = st.get("staged")
        if not sg:
            return {"ok": False, "error": "nothing is waiting to be installed"}
        cur = current_version()
        if not (vtuple(sg["version"]) and vtuple(cur) and vtuple(sg["version"]) > vtuple(cur)):
            update_state(staged=None, applying=None)
            return {"ok": False, "error": f"version {cur} is already installed"}
        log(f"apply {cur} -> {sg['version']}")
        try:
            bdir, rec = (_apply_git if sg.get("git") else _apply_tree)(sg)
        except Exception as e:  # noqa: BLE001
            msg = _say_http(e) if not isinstance(e, UpdateError) else str(e)
            update_state(applying=None, staged=None if "missing" in msg else sg, failed=sg["version"],
                         last={"ok": False, "version": sg["version"], "from": cur, "error": msg[:400], "t": time.time()})
            log("apply failed: " + msg)
            return {"ok": False, "error": msg}
        shutil.rmtree(udir() / "staged", ignore_errors=True)
        update_state(staged=None, applying=None, failed="", skip="",
                     previous={"version": cur, "backup": bdir.name},
                     last={"ok": True, "version": sg["version"], "from": cur, "t": time.time()},
                     just_updated={"from": cur, "to": sg["version"], "notes": sg.get("notes", ""), "t": time.time(),
                                   "seen": False, "ledger": True})
        _prune_backups()
        log(f"updated {cur} -> {sg['version']}")
        _ledger(f"Updated Luke from {cur} to {sg['version']}")
        return {"ok": True, "version": sg["version"], "from": cur}


def rollback_last():
    """Back to the version before the last update; that version is then skipped by the automatic updates."""
    with _LOCK:
        recover()
        bs = sorted((udir() / "backup").glob("*/record.json"), key=lambda p: p.stat().st_mtime, reverse=True)
        for f in bs:
            try:
                rec = json.loads(f.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if rec.get("state") != "applied":
                continue
            if rec.get("to") != current_version():
                return {"ok": False, "error": f"the last update was to {rec.get('to')}, but {current_version()} is installed"}
            try:
                rollback_rec(f.parent, rec, "rolled back by you")
            except Exception as e:  # noqa: BLE001
                return {"ok": False, "error": f"I couldn't put {rec.get('from')} back: {e}"}
            ok, out = run_page()
            if not ok:
                log("rollback: page build failed: " + out[-300:])
            _ledger(f"Went back from {rec.get('to')} to {rec.get('from')}")
            update_state(previous=None, skip=rec.get("to") or "", staged=None, just_updated=None, applying=None,
                         last={"ok": True, "version": rec.get("from"), "from": rec.get("to"), "rolled_back": True,
                               "t": time.time()})
            return {"ok": True, "version": rec.get("from"), "from": rec.get("to")}
        return {"ok": False, "error": "there is no earlier version to go back to"}


# ---------------------------------------------------------------- when (Luke idle), and how (a detached helper)
def touch(*_):
    ACT["t"] = time.time()


def _prompts_open():
    if PROMPTS is not None:
        return PROMPTS()
    try:
        import luke_term
        return int(luke_term.stats_part().get("prompts") or 0)
    except Exception:  # noqa: BLE001
        return 0


def idle_reason(now=None):
    """'' when an update may be installed now, else why not."""
    now = now or time.time()
    last = ACT["t"]
    try:
        last = max(last, (ROOT / "interface" / "logs" / "turns.jsonl").stat().st_mtime)
    except OSError:
        pass
    if now - last < IDLE_S:
        return "Luke was in use in the last five minutes"
    if _prompts_open():
        return "a session is waiting at a prompt"
    return ""


def launch(action="apply"):
    """Start the helper that stops Luke, applies (or rolls back) and starts him again. It outlives the server."""
    py = P.venv_python(ROOT / "interface" / "server-venv")
    py = str(py) if py.exists() else sys.executable
    argv = [py, str(ROOT / "interface" / "luke_update.py"), action, "--start", "--wait", "2"]
    kw = dict(P.detached(), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:                                       # out of any job the server runs in, so stopping the server cannot end it
        subprocess.Popen(argv, cwd=str(ROOT / "interface"),
                         **dict(kw, creationflags=kw.get("creationflags", 0) | (0x01000000 if P.WINDOWS else 0)))
    except OSError:                            # a job that forbids breaking away: the plain detached process
        subprocess.Popen(argv, cwd=str(ROOT / "interface"), **kw)
    update_state(applying={"action": action, "t": time.time()})
    log(f"helper started: {action}")


def tick(now=None):
    """One look by the background thread: check when due, stage, and launch the apply when Luke is idle."""
    now = now or time.time()
    st = load()
    if st.get("applying") and now - st["applying"].get("t", 0) < 900:
        return "applying"
    st = check(now=now)
    if not st.get("auto"):
        return "auto off"
    st = maybe_stage(st, now)
    sg = st.get("staged")
    if not sg:
        return "nothing staged"
    if sg["version"] in (st.get("skip"), st.get("failed")):
        return "skipped"
    why = idle_reason(now)
    if why:
        return why
    launch("apply")
    return "launched"


def start(srv=None):
    """Called once by the server: the background checker (first look two minutes after start)."""
    def loop():
        time.sleep(120)
        while True:
            try:
                tick()
            except Exception as e:  # noqa: BLE001
                log(f"tick: {type(e).__name__}: {e}")
            time.sleep(60)
    try:
        recover()
    except Exception as e:  # noqa: BLE001
        log(f"recover: {e}")
    ledger_catch_up()
    threading.Thread(target=loop, daemon=True, name="luke-update").start()


def ledger_catch_up():
    """An update applied by an older version's updater (before 1.3 there was no record) is written to the record on the
    new version's first start, from `just_updated`. -> True when a line was written."""
    try:
        with _LOCK:
            ju = load().get("just_updated")
            if not isinstance(ju, dict) or ju.get("ledger") or not ju.get("to"):
                return False
            _ledger(f"Updated Luke from {ju.get('from') or 'an earlier version'} to {ju['to']}")
            update_state(just_updated=dict(ju, ledger=True))
            return True
    except Exception as e:  # noqa: BLE001
        log(f"ledger catch-up: {type(e).__name__}")
        return False


def at_start():
    """luke_ctl.py start, before the server starts: finish a cut-off apply, and install what is staged (auto on)."""
    try:
        recover()
        st = load()
        sg = st.get("staged")
        if st.get("auto") and sg and sg["version"] not in (st.get("skip"), st.get("failed")):
            print(f"Installing the Luke {sg['version']} update before starting...")
            r = apply_staged()
            print(("Updated to " + r["version"]) if r["ok"] else ("The update was not installed: " + r["error"]))
    except Exception as e:  # noqa: BLE001
        print(f"update: {e}")


# ---------------------------------------------------------------- what the page and doctor see
def public(st=None):
    st = st or load()
    rel = st.get("release") or {}
    sg = st.get("staged")
    return {"version": current_version(), "install": install_kind(), "auto": bool(st.get("auto")), "repo": REPO,
            "last_check": st.get("last_check") or 0, "error": st.get("error") or "",
            "latest": {k: rel.get(k) for k in ("version", "name", "notes", "published", "url")} if rel else None,
            "available": available(st), "staged": {"version": sg["version"]} if sg else None,
            "applying": st.get("applying"), "last": st.get("last"), "previous": st.get("previous"),
            "just_updated": st.get("just_updated"), "skip": st.get("skip") or "", "failed": st.get("failed") or "",
            "blocked": git_blocker() if install_kind() == "git" and st.get("release") and available(st) else ""}


def summary():
    """One line for doctor.py."""
    st = load()
    p = public(st)
    when = time.strftime("%Y-%m-%d %H:%M", time.localtime(p["last_check"])) if p["last_check"] else "never"
    bits = [f"{p['version']} ({'git checkout' if p['install'] == 'git' else 'release install'})",
            f"automatic updates {'on' if p['auto'] else 'off'}", f"last checked {when}"]
    if p["available"]:
        bits.append(f"{p['latest']['version']} available" + (" and downloaded" if p["staged"] else ""))
    if p["last"] and not p["last"].get("ok"):
        bits.append(f"last update to {p['last'].get('version')} failed: {p['last'].get('error', '')[:120]}")
    return "; ".join(bits), p


def diagnostics():
    doc = ROOT / "interface" / "doctor.py"
    try:
        r = subprocess.run([sys.executable, str(doc), "--report"], capture_output=True, text=True, timeout=120,
                           encoding="utf-8", errors="replace", creationflags=P.NO_WINDOW,
                           env=dict(os.environ, PYTHONIOENCODING="utf-8"))
        text = r.stdout.strip()
        return {"ok": bool(text), "text": text, "error": "" if text else (r.stderr or "")[-300:]}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "text": "", "error": f"{type(e).__name__}: {e}"}


def page_get(h, path, q):
    import luke_term
    if not luke_term.check(h, path):
        return luke_term._deny(h)
    if path == "/update/state":
        return luke_term._json(h, public())
    if path == "/update/diagnostics":
        return luke_term._json(h, diagnostics())
    return luke_term._json(h, {"error": "not_found"}, 404)


def page_post(h, path):
    import luke_term
    if not luke_term.check(h, path) or "application/json" not in (h.headers.get("Content-Type") or ""):
        return luke_term._deny(h)
    try:
        n = int(h.headers.get("Content-Length") or 0)
    except ValueError:
        n = -1
    if n < 0 or n > 4000:
        return luke_term._json(h, {"ok": False, "error": "too large"}, 413)
    try:
        d = json.loads(h.rfile.read(n) or b"{}") if n else {}
    except ValueError:
        d = {}
    return luke_term._json(h, post(path, d if isinstance(d, dict) else {}))


def post(path, d):
    if path == "/update/check":
        st = check(force=True, stage_too=False)
        return {"ok": not st.get("error"), **public(st)}
    if path == "/update/auto":
        update_state(auto=bool(d.get("on")))
        return {"ok": True, **public()}
    if path == "/update/seen":
        st = load()
        if st.get("just_updated"):
            update_state(just_updated=dict(st["just_updated"], seen=True))
        return {"ok": True}
    if path == "/update/apply":
        st = load()
        if not available(st):
            return {"ok": False, "error": "there is no newer version to install", **public(st)}
        try:
            stage(st)
        except Exception as e:  # noqa: BLE001
            msg = _say_http(e)
            update_state(error=msg)
            return {"ok": False, "error": msg, **public()}
        update_state(skip="", failed="")
        launch("apply")
        return {"ok": True, "restarting": True, **public()}
    if path == "/update/rollback":
        if not load().get("previous"):
            return {"ok": False, "error": "there is no earlier version to go back to"}
        launch("rollback")
        return {"ok": True, "restarting": True}
    return {"ok": False, "error": "not_found"}


# ---------------------------------------------------------------- the helper (command line)
def _helper(action, start_after, wait):
    sys.path.insert(0, str(ROOT / "interface"))
    import luke_ctl
    time.sleep(wait)
    stopped = luke_ctl.stop(quiet=True)
    end = time.time() + 20
    while time.time() < end and luke_ctl.up(timeout=0.5):
        time.sleep(0.3)
    r = apply_staged() if action == "apply" else rollback_last()
    log(f"helper {action}: {r}")
    if start_after or stopped:
        luke_ctl.start(hidden=True, open_page=False)
    return r


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="Luke's updater (see the top of this file).")
    ap.add_argument("action", choices=("status", "check", "apply", "rollback"))
    ap.add_argument("--start", action="store_true", help="apply/rollback: stop Luke first and start him afterwards")
    ap.add_argument("--wait", type=float, default=0, help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass
    if a.action == "status":
        print(summary()[0])
        return 0
    if a.action == "check":
        st = check(force=True)
        print(st.get("error") or summary()[0])
        return 1 if st.get("error") else 0
    if a.start:
        r = _helper(a.action, True, a.wait)
    else:
        r = apply_staged() if a.action == "apply" else rollback_last()
    print(("done: " + str(r.get("version"))) if r.get("ok") else ("not done: " + r.get("error", "")))
    return 0 if r.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
