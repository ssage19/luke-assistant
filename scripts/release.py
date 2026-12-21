"""Prepare a release of LUKE (2026-12-17). Run from anywhere:

    python scripts\\release.py            checks, tests, the signed phone app, the notes; prints the publish command
    python scripts\\release.py --publish  ... and creates the GitHub release (tag vX.Y.Z on the current commit, APK attached)
    python scripts\\release.py --package-only   only the PC package in dist\\ (luke-<v>.zip, .sha256, manifest.json)

Every release carries the PC package (2026-12-19): luke-<v>.zip (git archive of the tagged commit: tracked files only),
luke-<v>.zip.sha256 and manifest.json. The one-line installers and Luke's updater (interface/luke_update.py) refuse a
release without them, and check the zip against both before unpacking.

Since 1.1.2 (2026-12-20) the manifest is also signed: manifest.json.sig is the Ed25519 signature (hex) of manifest.json's
exact bytes, made with the key in ~/.luke/luke-update-signing.key (32-byte seed, hex; this user only; never in a
repository). Luke's updater checks it against the public keys in interface/luke_update.py SIGNING_KEYS and refuses an
unsigned or wrongly signed release, so a release someone else manages to publish on the repository is not installed.
`--new-signing-key` creates the key once and prints the public key to put in SIGNING_KEYS. Back it up with the
release key: without it, installed copies can only be updated by running the installer again.

Checks before anything is built: VERSION is X.Y.Z, CHANGELOG.md's newest entry is that version, the working tree is
clean (a release is a commit), the tag does not exist yet, and the page is up to date with its sources. Then the
offline tests and a signed release APK (android\\build.ps1 -Release, which needs the release key on this PC). The notes
are the CHANGELOG entry plus the APK's SHA-256. Nothing is pushed or published without --publish.
"""
import argparse
import hashlib
import os
import json
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "interface"))
import luke_sign  # noqa: E402

SIGNING_KEY = Path(os.environ.get("LUKE_SIGNING_KEY") or Path.home() / ".luke" / "luke-update-signing.key")


def load_seed(path=None):
    p = Path(path or SIGNING_KEY)
    try:
        seed = bytes.fromhex(p.read_text(encoding="ascii").strip())
    except (OSError, ValueError):
        return None
    return seed if len(seed) == 32 else None


def new_signing_key(path=None):
    p = Path(path or SIGNING_KEY)
    if p.exists():
        die(f"{p} exists already: a new key would stop installed copies from updating. Delete it by hand only if you mean that.")
    import secrets
    import luke_platform
    p.parent.mkdir(parents=True, exist_ok=True)
    seed = secrets.token_bytes(32)
    luke_platform.write_private(p, seed.hex() + "\n")
    return luke_sign.public_key(seed).hex()


def sh(cmd, **kw):
    print("  $ " + " ".join(str(c) for c in cmd), flush=True)
    return subprocess.run(cmd, cwd=ROOT, **kw)


def die(msg):
    raise SystemExit("release: " + msg)


MIN_UPDATER = 1          # interface/luke_update.py UPDATER: raise both when the package's layout changes incompatibly
REPO = "ssage19/luke-assistant"


def build_package(ver, notes, ref="HEAD", dist=None, date=None, root=ROOT, seed=None):
    """The PC package of a release, made from git's tracked files only (git archive: nothing ignored, nothing local):
    luke-<ver>.zip (one top folder luke-<ver>/), luke-<ver>.zip.sha256 ("<hex>  luke-<ver>.zip"), and manifest.json
    {name, version, date, notes, zip, sha256, size, min_updater, repo}, which the updater and install.ps1/install.sh
    check before they unpack anything; with `seed`, also manifest.json.sig (Ed25519 over manifest.json's bytes, hex).
    -> [the paths]."""
    dist = Path(dist or root / "dist")
    dist.mkdir(parents=True, exist_ok=True)
    zname = f"luke-{ver}.zip"
    zpath = dist / zname
    # core.autocrlf pinned (2026-12-21): with this PC's system setting (true) the archive came out CRLF and an update
    # rewrote every file; the package is always the repository's own bytes (.gitattributes still applies).
    r = subprocess.run(["git", "-c", "core.autocrlf=false", "-c", "core.eol=lf", "archive", "--format=zip", f"--prefix=luke-{ver}/", "-o", str(zpath), ref], cwd=root,
                       capture_output=True, text=True)
    if r.returncode:
        die("git archive failed: " + r.stderr.strip()[-300:])
    digest = hashlib.sha256(zpath.read_bytes()).hexdigest()
    sha = dist / (zname + ".sha256")
    sha.write_text(f"{digest}  {zname}\n", encoding="ascii", newline="\n")
    man = dist / "manifest.json"
    man.write_text(json.dumps({"name": "luke", "version": ver, "date": date or time.strftime("%Y-%m-%d"), "notes": notes,
                               "zip": zname, "sha256": digest, "size": zpath.stat().st_size, "min_updater": MIN_UPDATER,
                               "repo": REPO}, indent=1) + "\n", encoding="utf-8", newline="\n")
    out = [zpath, sha, man]
    if seed:
        sig = dist / "manifest.json.sig"
        sig.write_text(luke_sign.sign(seed, man.read_bytes()).hex() + "\n", encoding="ascii", newline="\n")
        out.append(sig)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--publish", action="store_true", help="create the GitHub release with gh (pushes the tag)")
    ap.add_argument("--skip-tests", action="store_true")
    ap.add_argument("--package-only", action="store_true",
                    help="only build dist/luke-<v>.zip, its .sha256 and manifest.json from HEAD (no checks, no APK)")
    ap.add_argument("--new-signing-key", action="store_true",
                    help="create the update-signing key in ~/.luke (once) and print its public key")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if a.new_signing_key:
        print("public key (put it in interface/luke_update.py SIGNING_KEYS):", new_signing_key())
        print(f"private key: {SIGNING_KEY}  (back it up with the release key; never commit it)")
        return
    seed = load_seed()

    ver = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"\d+\.\d+\.\d+", ver):
        die(f"VERSION is {ver!r}, not X.Y.Z")
    log = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    m = re.search(r"(?m)^## (\d+\.\d+\.\d+)[^\n]*\n(.*?)(?=^## |\Z)", log, re.S)
    if not m or m.group(1) != ver:
        die(f"CHANGELOG.md's newest entry is {m.group(1) if m else 'missing'}, VERSION is {ver}: add the entry first")
    notes = m.group(2).strip()
    if a.package_only:
        if not seed:
            print(f"note: no signing key at {SIGNING_KEY}: the package is unsigned and Luke's updater will refuse it")
        for p in build_package(ver, notes, seed=seed):
            print(f"built {p.relative_to(ROOT)} ({p.stat().st_size:,} bytes)")
        return
    tag = "v" + ver
    if not seed:
        die(f"no update-signing key at {SIGNING_KEY}: installed copies refuse an unsigned release "
            "(create one with --new-signing-key, once, and put its public key in luke_update.py)")
    import luke_update
    if luke_sign.public_key(seed).hex() not in luke_update.SIGNING_KEYS:
        die("the signing key's public half is not in interface/luke_update.py SIGNING_KEYS: installed copies would refuse it")
    if subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout.strip():
        die("the working tree has changes: commit them first (a release is a commit)")
    if subprocess.run(["git", "rev-parse", "-q", "--verify", f"refs/tags/{tag}"], cwd=ROOT, capture_output=True).returncode == 0:
        die(f"tag {tag} exists already: raise VERSION")
    if sh([sys.executable, "interface/ui/build_page.py", "--check"]).returncode:
        die("the page is out of date with its sources")
    if not a.skip_tests and sh([sys.executable, "tests/run.py"]).returncode:
        die("the offline tests failed")
    if sh(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "android/build.ps1", "-Release", "-NoTests"]).returncode:
        die("the signed app did not build")
    apk = ROOT / "android" / "LUKE-release.apk"
    digest = hashlib.sha256(apk.read_bytes()).hexdigest()
    dist = ROOT / "dist"                                   # git-ignored
    dist.mkdir(exist_ok=True)
    asset = dist / f"LUKE-{ver}.apk"
    asset.write_bytes(apk.read_bytes())
    package = build_package(ver, notes, seed=seed)
    pdigest = package[1].read_text(encoding="ascii").split()[0]
    body = (f"{notes}\n\n---\n**PC:** `luke-{ver}.zip`, SHA-256 `{pdigest}`. New install (Windows, PowerShell): "
            f"`irm https://raw.githubusercontent.com/{REPO}/main/install.ps1 | iex`; Linux and macOS: "
            f"`curl -fsSL https://raw.githubusercontent.com/{REPO}/main/install.sh | bash`. An installed Luke updates "
            "itself (Settings > Updates).\n\n"
            f"**Phone app:** `LUKE-{ver}.apk`, SHA-256 `{digest}`. It cannot install over a debug build: "
            "uninstall that first and pair again.\n")
    nf = dist / f"release-notes-{ver}.md"
    nf.write_text(body, encoding="utf-8")
    cmd = ["gh", "release", "create", tag, str(asset), *[str(p) for p in package], "--target", "HEAD",
           "--title", f"LUKE {ver}", "--notes-file", str(nf)]
    print(f"\nready: {tag}, {asset.name} ({asset.stat().st_size / 1e6:.1f} MB, sha256 {digest[:16]}…), notes in {nf.name}")
    if not a.publish:
        print("publish with:  python scripts\\release.py --publish   (or: " + " ".join(cmd[:2]) + " … )")
        return
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    cmd[cmd.index("HEAD")] = head
    if sh(cmd).returncode:
        die("gh release create failed")


if __name__ == "__main__":
    main()
