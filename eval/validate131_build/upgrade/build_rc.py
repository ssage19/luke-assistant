"""Build the 1.3.1 release candidate package from D:\\LUKE commit 8a21452 WITHOUT touching D:\\LUKE (adapted from
eval/validate_build/check1/build_rc.py).

1. clone D:\\LUKE into scratch/rc_repo and check out 8a21452 (detached), core.autocrlf=false
2. make it the PUBLIC tree as a release is cut from (build_public.EXCLUDE + docs/ROADMAP.md + CLAUDE.history.md left out,
   CLAUDE.md = scripts/publish/CLAUDE.public.md), commit IN THE CLONE only
3. the page check release.py makes (build_page.py --check), then release.py --package-only (git archive with
   core.autocrlf=false, signs with ~/.luke/luke-update-signing.key). VERSION is already 1.3.1 and CHANGELOG's newest
   entry "## 1.3.1 — unreleased" passes release.py's check, so no dated entry is needed.
4. check: signature against the TRIAL's luke_update.SIGNING_KEYS, version in the zip, every zip entry byte-equal to the
   clone's git blob (no CRLF rewrite), no private file in it -> scratch/rc.json
"""
import fnmatch
import hashlib
import importlib.util
import json
import subprocess
import sys
import zipfile

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import REPO_SRC, SCRATCH, SRC_COMMIT, TIFACE, VER, dump, out, sha  # noqa: E402

RC = SCRATCH / "rc_repo"
PRIVATE = ("CLAUDE.history.md", "docs/ROADMAP.md", "scripts/publish/", "eval/brain_build/bench.py",
           "eval/brain_build/cases.jsonl", "eval/brain_build/friction.py", "eval/luke_bench/")


def git(*a, cwd, binary=False):
    r = subprocess.run(["git", *a], cwd=cwd, capture_output=True, **({} if binary else
                       dict(text=True, encoding="utf-8", errors="replace")))
    if r.returncode:
        raise SystemExit(f"git {' '.join(a)} failed: {(r.stderr or b'')[-400:]}")
    return r.stdout


def main():
    if RC.exists():
        subprocess.run(["cmd", "/c", "rmdir", "/s", "/q", str(RC)])
    full = git("rev-parse", SRC_COMMIT, cwd=REPO_SRC).strip()
    git("-c", "core.autocrlf=false", "clone", "--quiet", "--no-hardlinks", "--no-checkout", str(REPO_SRC), str(RC),
        cwd=SCRATCH)
    git("config", "core.autocrlf", "false", cwd=RC)
    git("checkout", "--quiet", "--detach", full, cwd=RC)
    assert (RC / "VERSION").read_text(encoding="utf-8").strip() == VER
    spec = importlib.util.spec_from_file_location("bp", RC / "scripts" / "publish" / "build_public.py")
    bp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bp)
    pats = list(bp.EXCLUDE) + ["docs/ROADMAP.md", "CLAUDE.history.md"]
    tracked = [f for f in git("ls-files", "-z", cwd=RC).split("\0") if f]
    left_out = sorted(f for f in tracked if any(fnmatch.fnmatchcase(f, p) for p in pats))
    git("rm", "-q", "--cached", "--", *left_out, cwd=RC)
    for f in left_out:
        (RC / f).unlink(missing_ok=True)
    public_md = git("show", f"{full}:scripts/publish/CLAUDE.public.md", cwd=RC, binary=True)   # left out above
    (RC / "CLAUDE.md").write_bytes(public_md)
    git("add", "-A", cwd=RC)
    git("-c", "user.name=validate", "-c", "user.email=validate@example.invalid", "commit", "-q", "-m",
        f"RC {VER} (public tree of D:\\LUKE {full[:8]}, validation only)", cwd=RC)
    out(f"public tree: left out {len(left_out)} files")
    py = str(REPO_SRC / "interface" / "server-venv" / "Scripts" / "python.exe")
    pc = subprocess.run([py, "interface/ui/build_page.py", "--check"], cwd=RC, capture_output=True, text=True,
                        encoding="utf-8", errors="replace")
    r = subprocess.run([py, "scripts/release.py", "--package-only"], cwd=RC, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    out(r.stdout.strip())
    if r.returncode:
        raise SystemExit("release.py failed: " + r.stderr[-800:])
    dist = RC / "dist"
    names = [f"luke-{VER}.zip", f"luke-{VER}.zip.sha256", "manifest.json", "manifest.json.sig"]
    missing = [n for n in names if not (dist / n).is_file()]
    if missing:
        raise SystemExit(f"missing from dist: {missing}")
    sys.path.insert(0, str(TIFACE))
    import luke_update as TU                                   # the trial's own updater decides trust
    assert TU.__file__.lower().startswith(str(TIFACE).lower()), TU.__file__
    raw = (dist / "manifest.json").read_bytes()
    sig = bytes.fromhex((dist / "manifest.json.sig").read_text().strip())
    trusted = TU.signed_ok(raw, sig)
    man = json.loads(raw)
    pre = f"luke-{VER}/"
    head = git("rev-parse", "HEAD", cwd=RC).strip()
    blob_mismatch, crlf_files, private_in = [], [], []
    with zipfile.ZipFile(dist / f"luke-{VER}.zip") as z:
        entries = [i for i in z.infolist() if not i.is_dir()]
        ver_in_zip = z.read(pre + "VERSION").decode().strip()
        for i in entries:
            rel = i.filename[len(pre):]
            data = z.read(i)
            blob = git("show", f"{head}:{rel}", cwd=RC, binary=True)
            if rel.lower().endswith((".bat", ".cmd")):       # .gitattributes: text eol=crlf, written CRLF on purpose
                blob = blob.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            if data != blob:
                blob_mismatch.append(rel)
            if any(rel == p or rel.startswith(p) for p in PRIVATE):
                private_in.append(rel)
            if b"\r\n" in data and b"\r\n" not in blob:
                crlf_files.append(rel)
        claude_md_public = z.read(pre + "CLAUDE.md") == public_md
    rec = {"src_commit": full, "rc_head": head, "left_out": left_out, "page_check_rc": pc.returncode,
           "page_check_out": (pc.stdout + pc.stderr).strip()[-300:],
           "manifest": {k: man.get(k) for k in ("name", "version", "date", "zip", "sha256", "size", "min_updater", "repo")},
           "notes_first_line": man.get("notes", "").splitlines()[:1],
           "signed_by_trusted_key": trusted, "zip_entries": len(entries), "version_in_zip": ver_in_zip,
           "zip_vs_git_blob_mismatch": blob_mismatch, "crlf_added": crlf_files, "private_files_in_zip": private_in,
           "claude_md_is_public": claude_md_public,
           "hashes": {n: sha(dist / n) for n in names},
           "requirements_same_as_trial": sha(RC / "interface" / "requirements.txt") == sha(TIFACE / "requirements.txt"),
           "requirements_sha": hashlib.sha256((RC / "interface" / "requirements.txt").read_bytes()).hexdigest()}
    dump("rc.json", rec)
    out(json.dumps({k: v for k, v in rec.items() if k not in ("hashes", "left_out")}, indent=1))
    if not trusted or ver_in_zip != VER or blob_mismatch or private_in or crlf_files or pc.returncode:
        raise SystemExit("RC is not usable (signature, version, bytes, private files or page check)")


if __name__ == "__main__":
    main()
