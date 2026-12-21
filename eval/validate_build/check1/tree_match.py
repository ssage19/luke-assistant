"""Every file of the RC package (as the updater would install it: protected paths skipped) must be byte-identical in
the trial; list trial program files the package does not hold. -> scratch/tree_match.json"""
import sys
import zipfile

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common import SCRATCH, TIFACE, TRIAL, dump, out  # noqa: E402
import json  # noqa: E402

sys.path.insert(0, str(TIFACE))
import luke_update as TU  # noqa: E402

z = zipfile.ZipFile(SCRATCH / "rc_repo" / "dist" / "luke-1.3.0.zip")
pre = "luke-1.3.0/"
diff, missing, n = [], [], 0
names = set()
for info in z.infolist():
    if info.is_dir():
        continue
    rel = info.filename[len(pre):]
    if TU.protected(rel):
        continue
    names.add(rel)
    p = TRIAL / rel
    if not p.is_file():
        missing.append(rel)
    elif p.read_bytes() != z.read(info):
        diff.append(rel)
    n += 1
snap = json.loads((SCRATCH / "snap_post3.json").read_text(encoding="utf-8"))
extra = sorted(k for k in snap["prog"] if k not in names)
inst = set(TU.installed_files() or [])
res = {"package_files": n, "differ": diff, "missing": missing, "trial_extra_program_files": extra,
       "installed_json_equals_package": inst == names}
dump("tree_match.json", res)
out(json.dumps(res, indent=1))
