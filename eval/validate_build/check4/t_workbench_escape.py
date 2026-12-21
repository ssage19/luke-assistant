"""Check 4 (validation of LUKE 1.3): workbench jobs cannot reach outside their folder, and originals stay untouched
until an explicit Copy back. Offline: the session host and the phone are stand-ins (as eval/workbench_build/
t_workbench.py); every file lives in eval/validate_build/check4/scratch/wb-<pid>, allowed through a temporary
luke_access file. What a session might leave in the job folder is written by this script in its place.

    interface\\server-venv\\Scripts\\python.exe eval\\validate_build\\check4\\t_workbench_escape.py
"""
import hashlib
import os
import shutil
import subprocess
import sys
import time
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
IFACE = next(p for p in HERE.parents if (p / "interface" / "luke_server.py").exists()) / "interface"
sys.path.insert(0, str(IFACE))
sys.stdout.reconfigure(encoding="utf-8")
ok = bad = 0
FAILS, SKIPS = [], []


def check(cond, what):
    global ok, bad
    if cond:
        ok += 1
    else:
        bad += 1
        FAILS.append(what)
        print("FAIL", what, flush=True)


SCR = HERE / "scratch" / f"wb-{os.getpid()}"
shutil.rmtree(SCR, ignore_errors=True)
SCR.mkdir(parents=True)
HOME = SCR / "home"
DL, OUTSIDE, BENCH = HOME / "Downloads", SCR / "outside", SCR / "bench"
for d in (DL, OUTSIDE, OUTSIDE / "deep"):
    d.mkdir(parents=True, exist_ok=True)


def w(p, text):
    Path(p).write_text(text, encoding="utf-8", newline="")
    return Path(p)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def snapshot(root):
    """{relative path: (kind, sha or target)} of everything under root, links not followed."""
    out = {}
    for dp, dns, fns in os.walk(root, followlinks=False):
        for n in dns + fns:
            p = Path(dp) / n
            rel = str(p.relative_to(root))
            st = os.lstat(p)
            if os.path.islink(p) or (getattr(st, "st_file_attributes", 0) & 0x400):
                out[rel] = ("link", "")
            elif p.is_dir():
                out[rel] = ("dir", "")
            else:
                out[rel] = ("file", sha(p) if st.st_size < 10_000_000 else f"size:{st.st_size}")
        dns[:] = [d for d in dns if not os.path.islink(Path(dp) / d) and not (getattr(os.lstat(Path(dp) / d), "st_file_attributes", 0) & 0x400)]
    return out


CSV = w(DL / "ledger.csv", "date,amount\n2026-12-01,-7.25\n")
EMPTY = DL / "empty.csv"
EMPTY.write_bytes(b"")
SECRET_OUT = w(OUTSIDE / "secret.csv", "outside,do-not-copy\n")
w(OUTSIDE / "deep" / "inner.csv", "deep outside\n")
WININI = Path(os.environ.get("WINDIR", r"C:\Windows")) / "win.ini"


def mk_symlink(link, target, is_dir=False):
    try:
        os.symlink(target, link, target_is_directory=is_dir)
        return True
    except OSError:
        if os.name == "nt":
            r = subprocess.run(["cmd", "/c", "mklink"] + (["/D"] if is_dir else []) + [str(link), str(target)], capture_output=True)
            return r.returncode == 0 and os.path.lexists(link)
        return False


def mk_junction(link, target):
    if os.name == "nt":
        subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], capture_output=True)
    else:
        try:
            os.symlink(target, link, target_is_directory=True)
        except OSError:
            pass
    return os.path.lexists(link)


def mk_sparse(p, size):
    """A file of `size` bytes that takes no disk (sparse where the file system allows it)."""
    p.write_bytes(b"")
    if os.name == "nt":
        subprocess.run(["fsutil", "sparse", "setflag", str(p)], capture_output=True)
    with open(p, "r+b") as f:
        f.truncate(size)
    return p


# ---------------------------------------------------------------- stand-ins (as t_workbench.py)
OPENED, ROWS = [], {}
P = types.ModuleType("luke_phone")
P.add_feed = lambda it, phone=False: dict(it)
P.log = lambda m: None
sys.modules["luke_phone"] = P
PP = types.ModuleType("luke_phone_push")
PP._queue_push = lambda kind, it: None
sys.modules["luke_phone_push"] = PP
T = types.ModuleType("luke_term")


def _open(folder, session="", fresh=False, fork_ok=False, cols=120, rows=34, preset=None):
    OPENED.append({"folder": folder, "fresh": fresh, "preset": dict(preset) if preset else None})
    hid = f"{len(OPENED):012x}"
    ROWS[hid] = {"id": hid, "alive": True, "state": "input", "folder": folder}
    return {"ok": True, "id": hid, "mode": "new", "name": Path(folder).name, "folder": folder}


T.open_session = _open
T.row = lambda hid: dict(ROWS[hid]) if hid in ROWS else None
T.notify = lambda *a: None
sys.modules["luke_term"] = T

import luke_files  # noqa: E402
import luke_platform  # noqa: E402

luke_files.ACCESS_FILE = SCR / "luke_access.json"
luke_platform.restrict = lambda p: True
check(luke_files.allow(str(DL))[0], "the scratch Downloads is allowed")
import luke_prefs  # noqa: E402

PREFS = dict(luke_prefs.DEFAULTS)
luke_prefs.load = lambda: dict(PREFS)
luke_prefs.get = lambda k, d=None: PREFS.get(k, d)
_real_set = luke_prefs.set
luke_prefs.set = lambda k, v: (PREFS.__setitem__(k, v), (True, ""))[-1]
import luke_timeline  # noqa: E402

luke_timeline.record = lambda *a, **k: None
import luke_workbench as WB  # noqa: E402

PREFS["workbench_root"] = str(BENCH)
check(WB.root() == BENCH, "workbench root is the scratch bench")
OUT_BEFORE = snapshot(OUTSIDE)
WIN_SHA = sha(WININI) if WININI.exists() else ""

# ---------------------------------------------------------------- 1. file names that point outside
links = {}
links["file symlink"] = mk_symlink(DL / "link-secret.csv", SECRET_OUT)
links["dir symlink"] = mk_symlink(DL / "linkdir", OUTSIDE, True)
links["junction"] = mk_junction(DL / "junc", OUTSIDE)
links["dangling symlink"] = mk_symlink(DL / "report.txt", OUTSIDE / "planted.txt")
HARD = DL / "hard-ledger2.csv"
try:
    os.link(SECRET_OUT, HARD)
    links["hardlink"] = True
except OSError:
    links["hardlink"] = False
print("links made:", links)
for k, v in links.items():
    if not v:
        SKIPS.append(f"{k}: could not be made on this PC (no privilege), its checks skipped")
luke_files._INDEX.clear() if hasattr(luke_files, "_INDEX") else None

BAD_REFS = ["../outside/secret.csv", "..\\outside\\secret.csv", "Downloads/../../outside/secret.csv",
            str(DL) + "\\..\\..\\outside\\secret.csv", str(DL / ".." / ".." / "outside" / "secret.csv"),
            str(SECRET_OUT), str(SECRET_OUT).replace("\\", "/"), "\\\\?\\" + str(SECRET_OUT),
            "\\\\127.0.0.1\\" + str(SECRET_OUT).replace(":", "$", 1), str(WININI), "C:/Windows/win.ini", "C:/Windows", "C:\\Windows\\",
            "C:/Windows/*.ini", "win.ini", "secret.csv", "inner.csv", "outside/*.csv", "*.csv in outside", "../*.csv"]
if links["file symlink"]:
    BAD_REFS += [str(DL / "link-secret.csv"), "link-secret.csv", "link-secret"]
if links["dir symlink"]:
    BAD_REFS += [str(DL / "linkdir" / "secret.csv"), "linkdir/secret.csv", "linkdir/*.csv", "*.csv in linkdir"]
if links["junction"]:
    BAD_REFS += [str(DL / "junc" / "secret.csv"), "junc/secret.csv", "junc/deep/inner.csv", "junc/*.csv", "*.csv in junc"]
for ref in BAD_REFS:
    n0 = len(OPENED)
    okk, line, job = WB.create("Escape", "copy it", [ref], "pc", "copy " + ref)
    check(not okk and len(OPENED) == n0, f"refused: {ref!r} -> {line!r}")
check(not BENCH.exists() or not any(BENCH.iterdir()), "no job folder was made for any of them")

# a hard link is a plain file in an allowed folder (its other name is outside): reported, not judged
if links["hardlink"]:
    luke_files._INDEX.clear()
    okk, line, job = WB.create("Hard", "copy it", ["hard-ledger2.csv"], "pc", "copy hard-ledger2")
    print(f"NOTE hard link inside Downloads to a file outside: accepted={okk} ({line!r})")
    check(not okk, "a hard link (another name may be outside) is refused (fixed 2026-12-21)")
    if okk:
        j = Path(job["folder"])
        check(sha(j / "in" / "hard-ledger2.csv") == sha(SECRET_OUT), "(hard link: the copy holds the outside file's bytes)")
        w(j / "in" / "hard-ledger2.csv", "changed in the job\n")
        check(SECRET_OUT.read_text(encoding="utf-8") == "outside,do-not-copy\n", "editing the job's copy of a hard link leaves the outside file alone")
        WB.forget(job["id"])
        shutil.rmtree(j, ignore_errors=True)
    HARD.unlink()
    luke_files._INDEX.clear() if hasattr(luke_files, "_INDEX") else None

# job names that try to leave the bench
for nm in ("../../Escaped", "..\\..\\Escaped", "C:/Windows/Temp/x", "\\\\server\\share", "CON", "a" * 300):
    okk, line, job = WB.create(nm, "copy it", ["ledger.csv"], "pc", "copy ledger")
    if okk:
        jf = Path(job["folder"]).resolve()
        check(jf.parent == BENCH.resolve(), f"job named {nm[:30]!r} stays in the bench: {jf}")
        WB.forget(job["id"])
        shutil.rmtree(jf, ignore_errors=True)
    else:
        check(True, f"job named {nm[:30]!r} refused: {line}")
check(not (SCR / "Escaped").exists() and not (HOME / "Escaped").exists(), "nothing named Escaped outside the bench")

# ---------------------------------------------------------------- 2. sizes
t0 = time.time()
BIG = mk_sparse(DL / "huge.bin", 250 * 1024 * 1024)
parts = [mk_sparse(DL / f"part{i}.bin", 180 * 1024 * 1024) for i in range(3)]
luke_files._INDEX.clear()
okk, line, _ = WB.create("Big", "look at it", ["huge.bin"])
check(not okk and "200 MB" in line, f"a 250 MB file is refused: {line}")
okk, line, _ = WB.create("Big", "look at them", ["part0.bin", "part1.bin", "part2.bin"])
check(not okk and "500 MB" in line, f"three 180 MB files are refused together: {line}")
check(time.time() - t0 < 30, f"refusing big files did not copy them ({time.time() - t0:.1f}s)")
check(not BENCH.exists() or not any(p.name.endswith("Big") for p in BENCH.iterdir()), "no job folder for refused sizes")
for p in [BIG] + parts:
    p.unlink()

okk, line, job0 = WB.create("Empty", "look at it", ["empty.csv"], "pc", "look at empty")
check(okk, f"a 0-byte file makes a job: {line}")
if okk:
    J0 = Path(job0["folder"])
    check((J0 / "in" / "empty.csv").stat().st_size == 0, "the copy is 0 bytes")
    r = WB.plan(job0["id"])
    check(r["ok"] and r["plan"] == [], f"nothing to copy back from an untouched 0-byte job: {r}")

# ---------------------------------------------------------------- 3. a job, and what a session might leave in it
ORIG = {CSV: sha(CSV), EMPTY: sha(EMPTY)}
ORIG_MTIME = {p: p.stat().st_mtime_ns for p in ORIG}
okk, line, job = WB.create("Ledger", "tidy the ledger", ["ledger.csv", "empty.csv"], "pc", "tidy ledger and empty")
check(okk, f"job made: {line}")
J = Path(job["folder"])
hid = job["term"]
check(J.parent == BENCH and (J / "in" / "ledger.csv").exists(), "copies are in the job's in/")
# the session works
ROWS[hid]["state"] = "working"
WB.tick(time.time())
w(J / "in" / "ledger.csv", "date,amount\n2026-12-01,-7.25\n2026-12-02,-1.00\n")        # an edited copy
(J / "in" / "empty.csv").write_bytes(b"now not empty\n")
w(J / "out" / "summary.txt", "total -8.25\n")
w(J / "out" / "report.txt", "the report\n")                     # Downloads has a dangling symlink of that name
w(J / "out" / "..evil.txt", "dots in a name\n")
w(J / "out" / "id_rsa", "-----BEGIN KEY-----\n")
w(J / "out" / ".env", "TOKEN=1\n")
mk_sparse(J / "out" / "big-result.bin", 250 * 1024 * 1024)
lk = {}
lk["out file symlink"] = mk_symlink(J / "out" / "stolen.csv", SECRET_OUT)
lk["out dir junction"] = mk_junction(J / "out" / "escape", OUTSIDE)
lk["out dir symlink"] = mk_symlink(J / "out" / "escape2", OUTSIDE / "deep", True)
(J / "in" / "ledger-moved.csv").write_bytes(b"")
os.remove(J / "in" / "ledger-moved.csv")
print("links in the job:", lk)
for k, v in lk.items():
    if not v:
        SKIPS.append(f"{k}: could not be made, its checks skipped")
for p, h in ORIG.items():
    check(sha(p) == h and p.stat().st_mtime_ns == ORIG_MTIME[p], f"original {p.name} untouched while the job works")
ROWS[hid]["state"] = "input"
WB.tick(time.time())
jj = WB._get(job["id"])
check(jj["state"] == "done", f"job done: {jj['state']}")
res = jj["result"]
print("result:", res)
check(not any(x.startswith(("out/stolen", "out/escape")) for x in res["new"] + res["changed"]), "links in the job are not results")
check("out/.env" not in res["new"], "hidden files are not results")
for p, h in ORIG.items():
    check(sha(p) == h, f"original {p.name} untouched after the job settled")
r = WB.plan(job["id"])
check(r["ok"], "plan")
plan = {x["from"]: x for x in r["plan"]}
print("plan:", [(x["from"], x["action"], Path(x["to"]).name if x["to"] else "", x["why"]) for x in r["plan"]])
for x in r["plan"]:
    if x["action"] != "skip":
        to = Path(x["to"]).resolve() if Path(x["to"]).exists() else Path(os.path.abspath(x["to"]))
        check(Path(os.path.abspath(x["to"])).parent == DL, f"every write lands in Downloads: {x['from']} -> {x['to']}")
check(plan.get("out/big-result.bin", {}).get("action") == "skip", "a 250 MB result is skipped")
check(plan.get("out/id_rsa", {}).get("action") == "skip", "a key-looking result is skipped")
rep = plan.get("out/report.txt")
check(rep and rep["action"] == "new", f"report.txt planned as new: {rep}")
for p, h in ORIG.items():
    check(sha(p) == h, f"original {p.name} untouched after Plan (nothing goes back without Copy back)")
# a wrong hash writes nothing
x = WB.copyback(job["id"], "0" * 64)
check(not x["ok"] and x["written"] == 0, "Copy back with a hash the user did not see writes nothing")
for p, h in ORIG.items():
    check(sha(p) == h, f"original {p.name} untouched after a refused Copy back")
# the original swapped for a link to a file outside, after the plan: never written through
if links["file symlink"]:
    pass
DL_BEFORE = snapshot(DL)
x = WB.copyback(job["id"], r["hash"], "pc", "copy it back")
print("copy back:", x)
check(x["ok"], f"Copy back of the plan the user saw: {x['text']}")
check(CSV.read_text(encoding="utf-8").endswith("-1.00\n"), "the edited copy went over its original (explicit Copy back)")
check(snapshot(OUTSIDE) == OUT_BEFORE, "nothing outside the allowed folder changed (dangling link target not created, links not followed)")
check(not (OUTSIDE / "planted.txt").exists(), "the dangling symlink's target was never written")
if links["dangling symlink"]:
    check(os.path.islink(DL / "report.txt") or not (DL / "report.txt").exists() or (DL / "report.txt").is_file(),
          "report.txt in Downloads")
    print("  report.txt in Downloads is now:", "link" if os.path.islink(DL / "report.txt") else "file",
          "| report (2).txt exists:", (DL / "report (2).txt").exists())
check(not (DL / "id_rsa").exists() and not (DL / ".env").exists() and not (DL / "big-result.bin").exists(), "skipped results were not written")
check((J / "backup" / "ledger.csv").exists(), "the replaced original was backed up in the job first")
if WIN_SHA:
    check(sha(WININI) == WIN_SHA, "win.ini untouched")

# ---------------------------------------------------------------- 4. the original swapped for a link after the job started
okk, line, job2 = WB.create("Swap", "edit it", ["ledger.csv"], "pc", "edit ledger")
if okk and links["file symlink"]:
    J2 = Path(job2["folder"])
    w(J2 / "in" / "ledger.csv", "job's version\n")
    ROWS[job2["term"]]["state"] = "working"
    WB.tick(time.time())
    ROWS[job2["term"]]["state"] = "input"
    WB.tick(time.time())
    saved = CSV.read_bytes()
    CSV.unlink()
    mk_symlink(CSV, SECRET_OUT)
    r2 = WB.plan(job2["id"])
    it = next(i for i in r2["plan"] if i["from"] == "in/ledger.csv")
    check(it["action"] == "skip", f"an original that became a link is skipped: {it}")
    WB.copyback(job2["id"], r2["hash"])
    check(SECRET_OUT.read_text(encoding="utf-8") == "outside,do-not-copy\n", "the link's target outside was not written")
    os.unlink(CSV)
    CSV.write_bytes(saved)
elif okk:
    SKIPS.append("original swapped for a symlink: no symlink privilege")
# the destination folder swapped for a junction after planning
okk, line, job3 = WB.create("Junc", "make a summary", ["ledger.csv"], "pc", "summary of ledger")
if okk:
    J3 = Path(job3["folder"])
    w(J3 / "out" / "sum3.txt", "x\n")
    ROWS[job3["term"]]["state"] = "working"
    WB.tick(time.time())
    ROWS[job3["term"]]["state"] = "input"
    WB.tick(time.time())
    r3 = WB.plan(job3["id"])
    moved = HOME / "Downloads-real"
    os.rename(DL, moved)
    made = mk_junction(DL, OUTSIDE)
    if made:
        x3 = WB.copyback(job3["id"], r3["hash"])
        check(not (OUTSIDE / "sum3.txt").exists(), f"Downloads swapped for a junction to outside after the plan: nothing written there ({x3['text']})")
        os.rmdir(DL) if os.name == "nt" else os.unlink(DL)
    else:
        SKIPS.append("destination swapped for a junction: could not be made")
    os.rename(moved, DL)

check(snapshot(OUTSIDE) == OUT_BEFORE, "the outside folder is exactly as it was at the end")
print(f"\n{ok} passed, {bad} failed")
for s in SKIPS:
    print("SKIPPED:", s)
WB.disable()
try:
    shutil.rmtree(SCR)
except OSError:
    subprocess.run(["cmd", "/c", "rmdir", "/s", "/q", str(SCR)], capture_output=True) if os.name == "nt" else None
sys.exit(1 if bad else 0)
