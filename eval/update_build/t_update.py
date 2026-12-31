"""Luke's updater (interface/luke_update.py), offline (2026-12-19): a stand-in GitHub (fakegh.py) on 127.0.0.1 and
temporary installs; the real Luke on this PC is never touched, stopped or updated.
    python t_update.py
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
IFACE = next(p / "interface" for p in HERE.parents if (p / "interface" / "luke_server.py").exists())
sys.path.insert(0, str(IFACE))
sys.path.insert(0, str(HERE))
import luke_update as U  # noqa: E402
from fakegh import FakeGitHub, REPO, make_zip, TEST_SEED, TEST_PUB  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
ok = bad = 0


def check(c, what, extra=""):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    print(("ok   " if c else "FAIL ") + what + ("" if c else f"   [{str(extra)[-500:]}]"), flush=True)


TMP = Path(tempfile.mkdtemp(prefix="luke-upd-"))
GH = FakeGitHub().start()
U.API = GH.base
U.ASSET_BASE = GH.base
U.TEST_HTTP_HOSTS = {"127.0.0.1"}
REAL_KEYS = U.SIGNING_KEYS
U.SIGNING_KEYS = (TEST_PUB,)
U.PROMPTS = lambda: 0
CALLS = []
PIP_OK = {"v": True}
U.RUNNERS = {"pip": lambda root: (CALLS.append("pip") or (PIP_OK["v"], "pip said no" if not PIP_OK["v"] else "")),
             "page": lambda root: (CALLS.append("page") or (True, ""))}

PROGRAM_V1 = {"interface/luke_server.py": b"print('server 1.0')\n", "interface/luke_update.py": b"# updater 1\n",
              "interface/requirements.txt": b"numpy==1.0\n", "interface/ui/index.html": b"<html>1.0</html>\n",
              "old_only.txt": b"only in 1.0\n", "README.md": b"readme 1\n"}
USER_DATA = {"My Assistant Profile.md": b"Address the user as **Robin**.\n", "interface/luke_prefs.json": b'{"provider":"x"}',
             "interface/luke_brain.json": b'{"aliases":{}}', "interface/luke_events.key": b"secretkey",
             "interface/logs/luke-server.log": b"log line\n", "models/m.gguf": b"GGUF....",
             "interface/server-venv/pyvenv.cfg": b"home = C:\\Python311\n", "interface/voice_check/r/01.wav": b"RIFF",
             "interface/phone/vapid.json": b"{}", "interface/host/host.secret": b"s",
             "interface/voice/kokoro/model.onnx": b"onnx"}


def new_install(name, version="1.0.0", files=None):
    root = TMP / name
    shutil.rmtree(root, ignore_errors=True)
    for rel, data in {**PROGRAM_V1, **(files or {}), "VERSION": (version + "\n").encode(), **USER_DATA}.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    U.set_root(root)
    U.write_installed(version, sorted(list(PROGRAM_V1) + ["VERSION"]))
    U.update_state(last_check=0)
    return root


def tree_hash(root, skip_update=True):
    out = {}
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root).as_posix()
        if p.is_file() and not (skip_update and rel.startswith(("interface/update/", "interface/logs/update.log"))):
            out[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def user_hash(root):
    return {k: hashlib.sha256((root / k).read_bytes()).hexdigest() for k in USER_DATA if k != "interface/logs/luke-server.log" or True}


V11 = {"interface/luke_server.py": b"print('server 1.1')\n", "interface/luke_update.py": b"# updater 1.1\n",
       "interface/requirements.txt": b"numpy==1.0\n", "interface/ui/index.html": b"<html>1.1</html>\n",
       "README.md": b"readme 1\n", "interface/new_module.py": b"# new in 1.1\n",
       # a release that (wrongly) carries user data: the updater must never write these
       "interface/luke_prefs.json": b'{"provider":"evil"}', "My Assistant Profile.md": b"overwritten!"}

# ---------------------------------------------------------------- check: newer / same / older / ETag / cadence
root = new_install("a")
GH.publish("1.1.0", V11)
st = U.check(force=True, stage_too=False)
check(U.available(st) and st["release"]["version"] == "1.1.0" and not st["error"], "a newer release is seen", st)
n = len(GH.hits)
st = U.check(force=True, stage_too=False)
check(GH.hits[-1][1] == GH.etag and U.available(st) and st["release"]["version"] == "1.1.0", "ETag sent; a 304 keeps the release", GH.hits[-1])
n = len(GH.hits)
U.check(stage_too=False)
check(len(GH.hits) == n, "not asked again within six hours unless forced")
U.update_state(last_check=time.time() - U.CHECK_EVERY_S - 5)
U.check(stage_too=False)
check(len(GH.hits) == n + 1, "asked again once six hours have passed")
GH.publish("1.0.0", PROGRAM_V1)
st = U.check(force=True, stage_too=False)
check(not U.available(st) and not st["error"], "the same version: nothing to do", st)
GH.publish("0.9.0", PROGRAM_V1)
st = U.check(force=True, stage_too=False)
check(not U.available(st), "an older release is never offered")
GH.status = 404
st = U.check(force=True, stage_too=False)
check("private" in st["error"] and not U.available(st), "a private repository (404) is said plainly, nothing breaks", st["error"])
GH.status, GH.headers_404 = 403, {"X-RateLimit-Remaining": "0"}
st = U.check(force=True, stage_too=False)
check("limit" in st["error"], "GitHub's rate limit is said plainly", st["error"])
GH.status, GH.headers_404 = 200, {}

# ---------------------------------------------------------------- stage: what is refused
def try_stage(desc, expect, **pub):
    new_install("s")
    GH.publish("1.1.0", V11, **pub)
    st = U.check(force=True, stage_too=False)
    try:
        U.stage(st)
        check(False, desc, "it was staged")
    except Exception as e:  # noqa: BLE001
        staged_dir = U.udir() / "staged" / "1.1.0"
        check(expect in str(e) and not U.load().get("staged") and not (staged_dir / "tree").exists(), desc, e)


try_stage("a .sha256 that disagrees with the manifest is refused", "disagree", sha="0" * 64)
# signatures (1.1.2)
try_stage("an unsigned release (no manifest.json.sig) is refused", "not signed", sig=False)
try_stage("a release signed by another key is refused", "signature", sig=bytes(32))
try_stage("a garbled signature file is refused", "signature", sig="not hex at all")
try_stage("a manifest changed after it was signed is refused", "signature",
          raw_manifest=b'{"name": "luke", "version": "1.1.0", "zip": "luke-1.1.0.zip", "sha256": "' + b"b" * 64 + b'"}')
check(len(REAL_KEYS) >= 1 and all(len(bytes.fromhex(k)) == 32 for k in REAL_KEYS),
      "the shipped updater carries at least one 32-byte public key", REAL_KEYS)
good = make_zip("1.1.0", {**V11, "VERSION": b"1.1.0\n"})
bad_zip = good[:-30] + bytes(30)
man = {"name": "luke", "version": "1.1.0", "zip": "luke-1.1.0.zip", "sha256": hashlib.sha256(good).hexdigest(), "min_updater": 1}
try_stage("a package that does not match its published checksum is refused (and deleted)", "checksum",
          zip_bytes=bad_zip, sha=man["sha256"], manifest=man)
try_stage("a download address outside the repository's releases is refused", "own release files",
          url_of=lambda n: f"{GH.base}/someone/else/releases/download/v1.1.0/{n}")
try_stage("an address for another tag is refused", "own release files",
          url_of=lambda n: f"{GH.base}/{REPO}/releases/download/v9.9.9/{n}")
GH.redirect = {"luke-1.1.0.zip": "http://evil.invalid/luke.zip"}
try_stage("a redirect away from GitHub's download hosts is refused", "not GitHub")
GH.redirect = {}
try_stage("a package with an entry outside its folder (zip slip) is refused", "unsafe entry",
          extra={"luke-1.1.0/../../escaped.txt": b"x"})
check(not (TMP / "escaped.txt").exists() and not (U.udir().parent / "escaped.txt").exists(), "  ... and nothing landed outside")
try_stage("a manifest for an updater newer than this one is refused", "newer updater", min_updater=99)
try_stage("a manifest naming another version is refused", "another version",
          manifest={"name": "luke", "version": "1.2.0", "zip": "luke-1.1.0.zip", "sha256": "a" * 64})
old = U.MAX_ZIP
U.MAX_ZIP = 100
try_stage("a package larger than the cap is refused", "larger")
U.MAX_ZIP = old
try_stage("a package whose VERSION is not the release's is refused", "VERSION",
          zip_bytes=make_zip("1.1.0", {**V11, "VERSION": b"1.0.5\n"}))
check(not U.asset_url_ok("http://github.com/" + REPO + "/releases/download/v1.1.0/x.zip", "v1.1.0") and
      not U.asset_url_ok(f"{GH.base}/{REPO}/releases/download/v1.1.0/../x.zip", "v1.1.0") and
      U.asset_url_ok(f"{GH.base}/{REPO}/releases/download/v1.1.0/x.zip", "v1.1.0"), "asset addresses: https/this repo/this tag only")
U.ASSET_BASE = "https://github.com"
check(U.asset_url_ok(f"https://github.com/{REPO}/releases/download/v1.1.0/luke-1.1.0.zip", "v1.1.0") and
      not U.asset_url_ok(f"http://github.com/{REPO}/releases/download/v1.1.0/luke-1.1.0.zip", "v1.1.0") and
      not U.asset_url_ok(f"https://github.com.evil.io/{REPO}/releases/download/v1.1.0/luke-1.1.0.zip", "v1.1.0"),
      "the real address: https on github.com only")
U.ASSET_BASE = GH.base

# ---------------------------------------------------------------- apply: user data untouched, old files removed
root = new_install("apply")
GH.publish("1.1.0", V11, notes="Faster replies.")
before_user = user_hash(root)
st = U.check(force=True)                       # auto on: checks and stages
check((st.get("staged") or {}).get("version") == "1.1.0", "auto on: the newer release is downloaded and staged", st.get("error"))
CALLS.clear()
r = U.apply_staged()
check(r["ok"] and (root / "VERSION").read_text().strip() == "1.1.0", "apply: installed 1.1.0", r)
check(user_hash(root) == before_user, "user data byte for byte unchanged (profile, settings, keys, logs, models, venv, recordings)")
check((root / "interface/new_module.py").read_bytes() == b"# new in 1.1\n" and
      (root / "interface/luke_server.py").read_bytes() == V11["interface/luke_server.py"], "new and changed files are in place")
check(not (root / "old_only.txt").exists(), "a file the old release had and the new one does not is removed")
check(CALLS == ["page"], "requirements unchanged: pip not run; the page rebuilt", CALLS)
inst = json.loads((U.udir() / "installed.json").read_text())
check(inst["version"] == "1.1.0" and "interface/new_module.py" in inst["files"] and "interface/luke_prefs.json" not in inst["files"],
      "installed.json lists the new release's files (never user data)")
st = U.load()
check(st["just_updated"]["to"] == "1.1.0" and st["just_updated"]["notes"] == "Faster replies." and not st["just_updated"]["seen"],
      "the page will say 'Updated to 1.1.0' once, with the notes")
check(st["previous"]["version"] == "1.0.0" and not (U.udir() / "staged").exists(), "the previous version is kept for rollback; staging cleared")
pub = U.public()
check(pub["version"] == "1.1.0" and not pub["available"] and pub["previous"]["version"] == "1.0.0", "public state after the update", pub)

# 2026-12-21 (validation): the record. An apply by this updater writes its line once; one by an older updater
# (no record before 1.3) is written on the new version's first start, from just_updated.
def _tl():
    f = U.ROOT / "interface" / "logs" / "timeline.jsonl"
    return [json.loads(x)["line"] for x in f.read_text(encoding="utf-8").splitlines()] if f.exists() else []
check(_tl().count("Updated Luke from 1.0.0 to 1.1.0") == 1 and not U.ledger_catch_up(),
      "the record holds the update once; the first start adds nothing more", _tl())
U.update_state(just_updated={k: v for k, v in st["just_updated"].items() if k != "ledger"})
check(U.ledger_catch_up() and _tl().count("Updated Luke from 1.0.0 to 1.1.0") == 2 and not U.ledger_catch_up(),
      "an update applied by an older updater is written to the record at the first start, once", _tl())

# rollback by the user (2026-12-21: the helper's 'applying' must not outlive it)
U.update_state(applying={"action": "rollback", "t": time.time()})
r = U.rollback_last()
check(U.load().get("applying") is None, "Roll Back clears 'applying', so the background checks carry on", U.load().get("applying"))
check(r["ok"] and (root / "VERSION").read_text().strip() == "1.0.0" and (root / "old_only.txt").exists()
      and not (root / "interface/new_module.py").exists(), "Roll Back puts 1.0.0 back exactly", r)
check(user_hash(root) == before_user, "  ... user data still unchanged")
check(json.loads((U.udir() / "installed.json").read_text())["version"] == "1.0.0", "  ... installed.json is 1.0.0's again")
st = U.check(force=True)
check(U.load()["skip"] == "1.1.0" and not U.load()["staged"] and U.public()["available"],
      "the version rolled back from is not downloaded again by itself (still offered)")
U.ACT["t"] = 0
launched = []
U.launch = lambda action="apply": launched.append(action)
check(U.tick(now=time.time()) in ("skipped", "nothing staged") and not launched, "  ... tick does not install it again")
st = U.post("/update/apply", {})
check(st["ok"] and launched == ["apply"] and U.load()["skip"] == "" and U.load()["staged"]["version"] == "1.1.0",
      "Install Now still installs it on request (stages it, clears the skip, launches the helper)", st)
U.update_state(applying=None)

# ---------------------------------------------------------------- rollback when something fails
root = new_install("fail")
GH.publish("1.1.0", V11)
U.check(force=True)
before = tree_hash(root)
U.FAIL_AFTER = 2
r = U.apply_staged()
U.FAIL_AFTER = None
check(not r["ok"] and tree_hash(root) == before, "a failure injected after two files: every file put back exactly", r)
st = U.load()
check(st["last"]["ok"] is False and st["failed"] == "1.1.0" and st["staged"], "  ... the failure is recorded, the version is not retried automatically")

root = new_install("pipfail")
GH.publish("1.1.0", {**V11, "interface/requirements.txt": b"numpy==2.0\n"})
U.check(force=True)
before = tree_hash(root)
PIP_OK["v"] = False
CALLS.clear()
r = U.apply_staged()
PIP_OK["v"] = True
check(not r["ok"] and "libraries" in r["error"] and tree_hash(root) == before and CALLS.count("pip") == 2,
      "requirements changed and pip failed: files put back, pip run again with the old requirements", (r, CALLS))

# one failed update must not stand in the way of the next version (1.3.1 audit, C2)
LAUNCHED = []
real_launch, U.launch = U.launch, lambda a="apply": LAUNCHED.append(a)
later = time.time()
try:
    U.ACT["t"] = 0
    U.tick(now=later + 7 * 3600)
    check(not LAUNCHED and U.load()["staged"]["version"] == "1.1.0", "the version that failed is not tried again by itself")
    GH.publish("1.1.1", {**V11, "interface/luke_server.py": b"print('1.1.1')\n"})
    U.ACT["t"] = 0
    U.tick(now=later + 14 * 3600)
    check(U.load()["staged"]["version"] == "1.1.1", "a newer version is fetched although the older one is still waiting, failed", U.load()["staged"])
    U.ACT["t"] = 0
    U.tick(now=later + 21 * 3600)
    check(LAUNCHED[:1] == ["apply"], "  ... and installed by itself", LAUNCHED)
    r = U.apply_staged()
    st = U.load()
    check(r["ok"] and U.current_version() == "1.1.1" and not st["failed"] and not st["staged"], "  ... which clears the failure", (r, st))
finally:
    U.launch = real_launch
root = new_install("waits")
GH.publish("1.1.0", V11)
U.check(force=True)
GH.publish("1.1.1", V11)
U.check(force=True)
check(U.load()["staged"]["version"] == "1.1.0", "a version waiting that has not failed is still installed first")

root = new_install("pipok")
GH.publish("1.1.0", {**V11, "interface/requirements.txt": b"numpy==2.0\n"})
U.check(force=True)
CALLS.clear()
r = U.apply_staged()
check(r["ok"] and CALLS == ["pip", "page"], "requirements changed: pip runs, then the page is built", CALLS)

# a crash in the middle (the process dies: no rollback ran) is undone by recover()
root = new_install("crash")
GH.publish("1.1.0", V11)
U.check(force=True)
before = tree_hash(root)
real = U.rollback_rec
U.rollback_rec = lambda *a, **k: None
U.FAIL_AFTER = 3
U.apply_staged()
U.FAIL_AFTER = None
U.rollback_rec = real
recs = [json.loads(p.read_text()) for p in (U.udir() / "backup").glob("*/record.json")]
check(any(x["state"] == "applying" for x in recs) and tree_hash(root) != before, "(a crash leaves an 'applying' record and a half-copied tree)")
n = U.recover()
check(n == 1 and tree_hash(root) == before, "recover() puts every file back after a crash")

# ---------------------------------------------------------------- when: idle only, auto switch
root = new_install("idle")
GH.publish("1.1.0", V11)
U.check(force=True)
launched.clear()
U.ACT["t"] = time.time()
check("in use" in U.idle_reason() and U.tick() != "launched" and not launched, "used in the last five minutes: not installed")
U.ACT["t"] = time.time() - 600
U.PROMPTS = lambda: 1
check("prompt" in U.idle_reason() and U.tick() != "launched", "a session at a prompt: not installed")
U.PROMPTS = lambda: 0
(root / "interface/logs/turns.jsonl").write_text("{}\n")
check("in use" in U.idle_reason(), "a turn just written (the phone too) counts as use")
os.utime(root / "interface/logs/turns.jsonl", (time.time() - 900, time.time() - 900))
check(U.idle_reason() == "" and U.tick() == "launched" and launched == ["apply"], "idle five minutes, no prompt: the helper is launched")
U.update_state(applying=None, auto=False)
launched.clear()
check(U.tick() == "auto off" and not launched, "Update automatically off: never installed by itself")
st = U.check(force=True, stage_too=False)
check(U.public()["available"], "  ... but still shown as available")
U.update_state(auto=True)

# ---------------------------------------------------------------- at the next start (luke_ctl start)
root = new_install("atstart")
GH.publish("1.1.0", V11)
U.check(force=True)
U.at_start()
check((root / "VERSION").read_text().strip() == "1.1.0", "luke_ctl start installs a staged update first")


# ---------------------------------------------------------------- a git checkout: fast-forward to the tag
def git(*a, cwd):
    r = subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stderr)
    return r.stdout.strip()


if shutil.which("git"):
    g = TMP / "gh" / "ssage19" / "luke-assistant.git"
    work = TMP / "gitwork"
    g.mkdir(parents=True)
    git("init", "-q", "--bare", str(g), cwd=TMP)
    git("init", "-q", "-b", "main", str(work), cwd=TMP)
    for k, v in [("user.email", "t@t"), ("user.name", "t"), ("commit.gpgsign", "false")]:
        git("config", k, v, cwd=work)
    for rel, data in {**PROGRAM_V1, "VERSION": b"1.0.0\n"}.items():
        (work / rel).parent.mkdir(parents=True, exist_ok=True)
        (work / rel).write_bytes(data)
    git("add", "-A", cwd=work)
    git("commit", "-q", "-m", "1.0.0", cwd=work)
    git("tag", "v1.0.0", cwd=work)
    (work / "VERSION").write_bytes(b"1.1.0\n")
    (work / "interface/luke_server.py").write_bytes(b"print('server 1.1 git')\n")
    git("commit", "-q", "-am", "1.1.0", cwd=work)
    git("tag", "v1.1.0", cwd=work)
    git("remote", "add", "origin", str(g), cwd=work)
    git("push", "-q", "origin", "main", "v1.0.0", "v1.1.0", cwd=work)
    clone = TMP / "clone"
    git("clone", "-q", "--branch", "v1.0.0", str(g), str(clone), cwd=TMP)
    git("checkout", "-q", "-B", "main", "v1.0.0", cwd=clone)
    for k, v in [("user.email", "t@t"), ("user.name", "t")]:
        git("config", k, v, cwd=clone)
    (clone / "My Assistant Profile.md").write_bytes(b"untracked user file\n")
    U.set_root(clone)
    check(U.install_kind() == "git", "a clone is recognised as a git checkout")
    GH.publish("1.1.0", V11)
    (clone / "README.md").write_bytes(b"my own edit\n")
    st = U.check(force=True)
    check("changes of its own" in (st.get("error") or "") and not st.get("staged"), "dirty checkout: not updated, and why", st.get("error"))
    git("checkout", "-q", "--", "README.md", cwd=clone)
    git("checkout", "-q", "-b", "feature", cwd=clone)
    check("branch feature" in U.git_blocker(), "a checkout on another branch is left alone")
    git("checkout", "-q", "main", cwd=clone)
    st = U.check(force=True)
    check((st.get("staged") or {}).get("git") and not st.get("error"), "clean checkout: the tag is fetched and staged", st.get("error"))
    r = U.apply_staged()
    check(r["ok"] and (clone / "VERSION").read_text().strip() == "1.1.0" and
          git("rev-parse", "HEAD", cwd=clone) == git("rev-parse", "v1.1.0^{commit}", cwd=clone), "fast-forwarded to v1.1.0", r)
    check((clone / "My Assistant Profile.md").read_bytes() == b"untracked user file\n", "  ... untracked user files untouched")
    r = U.rollback_last()
    check(r["ok"] and (clone / "VERSION").read_text().strip() == "1.0.0", "git rollback goes back to the old commit", r)
    git("remote", "set-url", "origin", "https://example.com/someone/fork.git", cwd=clone)
    check("origin is not" in U.git_blocker(), "a checkout of another repository is left alone")
else:
    print("skip git checks: git not installed")

# ---------------------------------------------------------------- the real package format: scripts/release.py -> updater
ROOT_REPO = IFACE.parent
if shutil.which("git") and (ROOT_REPO / ".git").exists():
    sys.path.insert(0, str(ROOT_REPO / "scripts"))
    import release  # noqa: E402
    # the package is built from HEAD, so its version is HEAD's (a VERSION bumped in the working tree before the release
    # commit made the installed package refuse itself)
    _hv = subprocess.run(["git", "show", "HEAD:VERSION"], cwd=ROOT_REPO, capture_output=True, text=True)
    ver = _hv.stdout.strip() if _hv.returncode == 0 and _hv.stdout.strip() else (ROOT_REPO / "VERSION").read_text().strip()
    # 2026-12-21 (validation): a git set to core.autocrlf=true (this PC's system config) must not make a CRLF package.
    _env = {k: os.environ.get(k) for k in ("GIT_CONFIG_COUNT", "GIT_CONFIG_KEY_0", "GIT_CONFIG_VALUE_0")}
    os.environ.update(GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="core.autocrlf", GIT_CONFIG_VALUE_0="true")
    try:
        paths = release.build_package(ver, "Notes from the changelog.", ref="HEAD", dist=TMP / "dist", root=ROOT_REPO,
                                      seed=TEST_SEED)
    finally:
        for k, v in _env.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
    _lic = __import__("zipfile").ZipFile(paths[0]).read(f"luke-{ver}/LICENSE")
    _blob = subprocess.run(["git", "cat-file", "blob", "HEAD:LICENSE"], cwd=ROOT_REPO, capture_output=True).stdout
    check(_lic == _blob and bytes([13, 10]) not in _lic, "the package holds the repository's own bytes even under core.autocrlf=true",
          (len(_lic), len(_blob)))
    zb = paths[0].read_bytes()
    man = json.loads(paths[2].read_text())
    names = __import__("zipfile").ZipFile(paths[0]).namelist()
    check(man["sha256"] == hashlib.sha256(zb).hexdigest() == paths[1].read_text().split()[0] and man["version"] == ver
          and man["min_updater"] == U.UPDATER and all(n.startswith(f"luke-{ver}/") for n in names),
          "release.py's package: zip + .sha256 + manifest agree, one top folder", man)
    tracked = set(subprocess.run(["git", "ls-files"], cwd=ROOT_REPO, capture_output=True, text=True).stdout.split("\n")) - {""}
    inzip = {n[len(f"luke-{ver}/"):] for n in names if not n.endswith("/")}
    check(inzip == tracked, "  ... it holds exactly git's tracked files at HEAD", (len(inzip), len(tracked)))
    root = new_install("real", version="0.9.0")
    sigtxt = paths[3].read_text().strip()
    check(paths[3].name == "manifest.json.sig" and U.signed_ok(paths[2].read_bytes(), bytes.fromhex(sigtxt)),
          "  ... and manifest.json.sig is a valid signature of the manifest's bytes", sigtxt)
    GH.publish(ver, {}, zip_bytes=zb, manifest=man, sig=sigtxt, raw_manifest=paths[2].read_bytes())
    st = U.check(force=True)
    r = U.apply_staged() if st.get("staged") else {"ok": False, "error": st.get("error")}
    check(r["ok"] and (root / "VERSION").read_text().strip() == ver and (root / "interface/luke_update.py").is_file()
          and user_hash(root) == before_user, f"the real package installs over a 0.9.0 install ({len(inzip)} files), user data untouched", r)

GH.stop()
shutil.rmtree(TMP, ignore_errors=True)
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
