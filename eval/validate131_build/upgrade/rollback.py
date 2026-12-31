"""Roll the trial back the way a user does (adapted from check1/rollback.py): Settings > Updates > Roll Back = POST
/update/rollback with the page's key, which launches the trial's helper `luke_update.py rollback --start`. Waits until
Luke answers again on the old version. Usage: rollback.py <expected version>  -> scratch/rollback_<n>.json
"""
import json
import sys
import time

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import SCRATCH, TIFACE, dump, out, page_key, post, trial_version, up  # noqa: E402


def main(want):
    n = len(list(SCRATCH.glob("rollback_*.json"))) + 1
    rec = {"from": trial_version()}
    s, d = post("/update/rollback", {}, page_key())
    rec["answer"] = {"status": s, **d}
    out("rollback answer:", rec["answer"])
    if not d.get("ok"):
        dump(f"rollback_{n}.json", rec)
        raise SystemExit("rollback refused")
    t0 = time.time()
    down_at = up_again = None
    while time.time() - t0 < 600:
        u = up()
        if not u and down_at is None:
            down_at = time.time()
        if down_at and u and trial_version() == want:
            up_again = time.time()
            break
        if u and down_at is None and time.time() - t0 > 90:
            break
        time.sleep(0.5)
    st = json.loads((TIFACE / "update" / "state.json").read_text(encoding="utf-8"))
    rec.update(to=trial_version(), downtime_s=(up_again - down_at) if down_at and up_again else None,
               last=st.get("last"), skip=st.get("skip"), previous=st.get("previous"), applying=st.get("applying"),
               update_log_tail=(TIFACE / "logs" / "update.log").read_text(encoding="utf-8").splitlines()[-8:])
    dump(f"rollback_{n}.json", rec)
    out(json.dumps(rec, indent=1, default=str))
    if rec["to"] != want or not up_again:
        raise SystemExit("ROLLBACK DID NOT COMPLETE")


if __name__ == "__main__":
    main(sys.argv[1])
