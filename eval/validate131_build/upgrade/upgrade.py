"""Upgrade the trial install to the 1.3.1 RC exactly as "Install Now" does (adapted from check1/upgrade.py): check, stage
(download + signature + checksum + unpack, all by the TRIAL's own, unmodified luke_update.py), clear skip/failed, then
launch() the trial's detached helper `luke_update.py apply --start`, which stops Luke by port, applies with its journal
and backup, and starts him again.

The ONLY difference from a real update: in THIS process the trial's luke_update module is pointed at a stand-in GitHub
on 127.0.0.1 (eval/update_build/fakegh.py) through the module globals its own tests use (API, ASSET_BASE,
TEST_HTTP_HOSTS). Nothing in the trial's files is changed; the signing keys are the trial's own SIGNING_KEYS (the RC is
signed with the real release key). Usage: upgrade.py -> scratch/upgrade_<n>.json
"""
import json
import sys
import time

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import REPO_SRC, SCRATCH, TIFACE, VER, dump, out, trial_version, up  # noqa: E402

sys.path.insert(0, str(TIFACE))
import luke_update as TU  # noqa: E402  (the trial's)
import luke_sign  # noqa: E402,F401  (the trial's; cached before fakegh imports one)
assert TU.__file__.lower().startswith(str(TIFACE).lower()), TU.__file__

sys.path.append(str(REPO_SRC / "eval" / "update_build"))
from fakegh import REPO, FakeGitHub  # noqa: E402

DIST = SCRATCH / "rc_repo" / "dist"


def serve():
    fg = FakeGitHub().start()
    names = [f"luke-{VER}.zip", f"luke-{VER}.zip.sha256", "manifest.json", "manifest.json.sig"]
    fg.assets = {n: (DIST / n).read_bytes() for n in names}
    tag = "v" + VER
    notes = json.loads(fg.assets["manifest.json"])["notes"]
    fg.release = {"tag_name": tag, "name": f"LUKE {VER}", "body": notes, "draft": False, "prerelease": False,
                  "published_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                  "html_url": f"{fg.base}/{REPO}/releases/tag/{tag}",
                  "assets": [{"name": n, "browser_download_url": f"{fg.base}/{REPO}/releases/download/{tag}/{n}",
                              "size": len(b)} for n, b in fg.assets.items()]}
    fg.etag = '"rc-' + str(int(time.time())) + '"'
    return fg


def main():
    rec = {"t0": time.time(), "from": trial_version()}
    out("trial version before:", rec["from"])
    st0 = TU.load()
    ap, last = st0.get("applying") or {}, st0.get("last") or {}
    stale = bool(ap) and (last.get("t") or 0) > (ap.get("t") or 0)
    rec["stale_applying_seen"] = ap if stale else None
    if ap and not stale and time.time() - ap.get("t", 0) < 900:
        raise SystemExit(f"refusing: an apply is already in progress: {st0['applying']}")
    rec["idle_reason_in_this_process"] = TU.idle_reason()
    fg = serve()
    TU.API = fg.base
    TU.ASSET_BASE = fg.base
    TU.TEST_HTTP_HOSTS.add("127.0.0.1")
    # the running server's background tick returns at once while `applying` is fresh: no second helper can race ours
    TU.update_state(applying={"action": "validate-stage", "t": time.time()})
    try:
        st = TU.check(force=True, stage_too=False)
        rec["check_error"] = st.get("error")
        rec["release_seen"] = (st.get("release") or {}).get("version")
        if st.get("error") or rec["release_seen"] != VER:
            raise SystemExit(f"check did not see {VER}: {st.get('error')}")
        sg = TU.stage(st)
        rec["staged"] = {k: sg.get(k) for k in ("version", "tag", "sha256")}
        tree = TU.udir() / "staged" / VER / "tree"
        rec["staged_tree_version"] = (tree / "VERSION").read_text(encoding="utf-8").strip()
        TU.update_state(skip="", failed="")
    except BaseException:
        TU.update_state(applying=None)
        fg.stop()
        raise
    rec["hits"] = [h[0] for h in fg.hits]
    fg.stop()
    out("staged:", rec["staged"], "hits:", rec["hits"])
    t_launch = time.time()
    TU.launch("apply")
    rec["launched"] = t_launch
    down_at = up_again = None
    end = time.time() + 600
    while time.time() < end:
        u = up()
        if not u and down_at is None:
            down_at = time.time()
        if down_at and u and trial_version() == VER:
            up_again = time.time()
            break
        if u and down_at is None and time.time() - t_launch > 90:
            break                                   # Luke never went down: the helper did not run
        time.sleep(0.5)
    st = TU.load()
    rec.update(down_at=down_at, up_again=up_again, downtime_s=(up_again - down_at) if down_at and up_again else None,
               to=trial_version(), last=st.get("last"), previous=st.get("previous"), applying=st.get("applying"),
               staged_after=st.get("staged"))
    try:
        rec["update_log_tail"] = (TIFACE / "logs" / "update.log").read_text(encoding="utf-8").splitlines()[-10:]
    except OSError:
        pass
    # check() above recorded the stand-in's release and ETag: put those two back to "never checked", so the trial's next
    # check asks the real GitHub afresh (left behind after both the 1.3.0 and the 1.3.1 validation)
    TU.update_state(release=None, etag="")
    n = len(list(SCRATCH.glob("upgrade_*.json"))) + 1
    dump(f"upgrade_{n}.json", rec)
    out(json.dumps({k: v for k, v in rec.items() if k != "hits"}, indent=1, default=str))
    if rec["to"] != VER or not up_again:
        raise SystemExit("UPGRADE DID NOT COMPLETE")


if __name__ == "__main__":
    main()
