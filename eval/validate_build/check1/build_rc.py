"""Build the 1.3.0 release candidate package WITHOUT touching D:\\LUKE's history or VERSION.

1. clone D:\\LUKE into scratch/rc_repo (a throwaway repository)
2. copy D:\\LUKE's working tree over it (tracked + untracked-not-ignored files, as `git ls-files -co --exclude-standard`
   lists them; eval/validate_build/ left out), set VERSION to 1.3.0, commit IN THE CLONE only
3. run the clone's scripts/release.py --package-only (it signs with ~/.luke/luke-update-signing.key, as a release does)
4. check the signature against the TRIAL's luke_update.SIGNING_KEYS and write scratch/rc.json
"""
import json
import shutil
import subprocess
import sys

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import REPO_SRC, SCRATCH, TIFACE, dump, out, sha  # noqa: E402

RC = SCRATCH / "rc_repo"
VER = "1.3.0"


def git(*a, cwd):
    r = subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise SystemExit(f"git {' '.join(a)} failed: {r.stderr[-400:]}")
    return r.stdout


def main():
    if RC.exists():
        subprocess.run(["cmd", "/c", "rmdir", "/s", "/q", str(RC)])
    head = git("rev-parse", "HEAD", cwd=REPO_SRC).strip()
    status = git("status", "--porcelain", cwd=REPO_SRC)
    # D:\LUKE has core.autocrlf=false in its own .git/config (the published releases are LF); this PC's system git
    # config says true, and git archive converts on output: without this the RC would be a CRLF package (seen on run 1).
    git("-c", "core.autocrlf=false", "clone", "--quiet", "--no-hardlinks", str(REPO_SRC), str(RC), cwd=SCRATCH)
    git("config", "core.autocrlf", "false", cwd=RC)
    files = [f for f in git("ls-files", "-co", "--exclude-standard", "-z", cwd=REPO_SRC).split("\0") if f]
    deleted = [f for f in git("ls-files", "-d", "-z", cwd=REPO_SRC).split("\0") if f]
    copied = 0
    for f in files:
        if f.startswith("eval/validate_build/"):
            continue
        src, dst = REPO_SRC / f, RC / f
        if not src.is_file():
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        copied += 1
    for f in deleted:
        (RC / f).unlink(missing_ok=True)
    # Releases are cut from the PUBLIC tree (scripts/publish/build_public.py: EXCLUDE, CLAUDE.md = CLAUDE.public.md; and,
    # per the sync notes, docs/ROADMAP.md and CLAUDE.history.md are never synced). Run 2 forgot this and installed the
    # private CLAUDE.md, the roadmap and the real-use bench into the trial (local only; rolled back).
    import fnmatch
    import importlib.util
    spec = importlib.util.spec_from_file_location("bp", REPO_SRC / "scripts" / "publish" / "build_public.py")
    bp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bp)
    pats = list(bp.EXCLUDE) + ["docs/ROADMAP.md", "CLAUDE.history.md"]
    tracked = [f for f in git("ls-files", "-z", cwd=RC).split("\0") if f] + \
              [p.relative_to(RC).as_posix() for p in RC.rglob("*") if p.is_file() and ".git" not in p.relative_to(RC).parts]
    left_out = sorted({f for f in tracked if any(fnmatch.fnmatchcase(f, p) for p in pats)})
    for f in left_out:
        (RC / f).unlink(missing_ok=True)
    shutil.copyfile(REPO_SRC / "scripts" / "publish" / "CLAUDE.public.md", RC / "CLAUDE.md")
    out(f"public tree: left out {len(left_out)} files: {', '.join(left_out)}")
    (RC / "VERSION").write_text(VER + "\n", encoding="utf-8", newline="\n")
    git("add", "-A", cwd=RC)
    git("-c", "user.name=validate", "-c", "user.email=validate@example.invalid", "commit", "-q", "-m",
        f"RC {VER} (working tree of D:\\LUKE at {head[:8]}, validation only)", cwd=RC)
    py = str(REPO_SRC / "interface" / "server-venv" / "Scripts" / "python.exe")
    r = subprocess.run([py, "scripts/release.py", "--package-only"], cwd=RC, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    out(r.stdout.strip())
    if r.returncode:
        raise SystemExit("release.py failed: " + r.stderr[-800:])
    dist = RC / "dist"
    names = ["luke-1.3.0.zip", "luke-1.3.0.zip.sha256", "manifest.json", "manifest.json.sig"]
    missing = [n for n in names if not (dist / n).is_file()]
    if missing:
        raise SystemExit(f"missing from dist: {missing}")
    # the trial's own updater decides whether it trusts the signature
    sys.path.insert(0, str(TIFACE))
    import luke_update as TU
    raw = (dist / "manifest.json").read_bytes()
    sig = bytes.fromhex((dist / "manifest.json.sig").read_text().strip())
    trusted = TU.signed_ok(raw, sig)
    man = json.loads(raw)
    import zipfile
    with zipfile.ZipFile(dist / "luke-1.3.0.zip") as z:
        zl = z.namelist()
    ver_in_zip = None
    with zipfile.ZipFile(dist / "luke-1.3.0.zip") as z:
        ver_in_zip = z.read("luke-1.3.0/VERSION").decode().strip()
    rec = {"src_head": head, "src_status_sha": __import__("hashlib").sha256(status.encode()).hexdigest(),
           "src_status_lines": len(status.splitlines()), "copied": copied, "deleted": deleted,
           "manifest": {k: man.get(k) for k in ("name", "version", "zip", "sha256", "size", "min_updater", "repo")},
           "signed_by_trusted_key": trusted, "zip_entries": len(zl), "version_in_zip": ver_in_zip,
           "hashes": {n: sha(dist / n) for n in names},
           "requirements_same_as_trial": sha(RC / "interface" / "requirements.txt") == sha(TIFACE / "requirements.txt")}
    dump("rc.json", rec)
    out(json.dumps({k: v for k, v in rec.items() if k != "hashes"}, indent=1))
    if not trusted or ver_in_zip != VER:
        raise SystemExit("RC is not usable (signature or version)")


if __name__ == "__main__":
    main()
