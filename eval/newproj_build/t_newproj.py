"""New projects from the phone (1.2.0, 2026-12-20): luke_newproj's places, browsing and New Folder, offline.
A temp folder stands in for "Where new projects go"; prefs stay in memory (luke_prefs is not enabled here)."""
import os
import shutil
import subprocess
import sys
from pathlib import Path

IFACE = next(p / "interface" for p in Path(__file__).resolve().parents if (p / "interface" / "luke_newproj.py").is_file())
sys.path.insert(0, str(IFACE))
import luke_newproj as N  # noqa: E402
import luke_prefs  # noqa: E402
import luke_remote as R  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
ok = bad = 0
WIN = os.name == "nt"


def check(c, what, extra=""):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    print(("ok   " if c else "FAIL ") + what + ("" if c else f"   [{str(extra)[-400:]}]"), flush=True)


def refused(fn, *a, want=""):
    try:
        fn(*a)
        return False, "not refused"
    except N.Refused as e:
        return (want.lower() in str(e).lower()), str(e)


N.register()
# not the system temp folder: it is under AppData, which is private (and refused as a place, rightly)
TMP = (Path(__file__).resolve().parent / "scratch" / f"run-{os.getpid()}").resolve()
TMP.mkdir(parents=True, exist_ok=True)
ROOT = TMP / "Projects"
for d in ("Alpha", "Beta/inner", "Beta/inner/deeper", ".hidden", "node_modules", "AppData", "Gamma"):
    (ROOT / d).mkdir(parents=True, exist_ok=True)
(ROOT / "Alpha" / ".git").mkdir()
(ROOT / "notes.txt").write_text("a file, never listed")
OUTSIDE = TMP / "Outside"
(OUTSIDE / "secret-project").mkdir(parents=True)
junction = ROOT / "Jump"
if WIN:
    subprocess.run(["cmd", "/c", "mklink", "/J", str(junction), str(OUTSIDE)], capture_output=True)
else:
    os.symlink(OUTSIDE, junction)

# ---------------------------------------------------------------- the places
check(N.browse()["entries"] == [] and "Settings" in N.browse()["message"], "with no place chosen, nothing is browsable and it says where to choose one")
sysdir = "C:\\Windows" if WIN else "/usr"
check("system" in N.root_problem(sysdir), "a system folder can't be a place", N.root_problem(sysdir))
if WIN:
    check("every user" in N.root_problem("C:\\Users"), "the Users folder itself can't be a place", N.root_problem("C:\\Users"))
    check(N.root_problem(os.environ.get("SystemDrive", "C:") + "\\") == "", "a drive root can be a place (the user adds it on purpose)")
check("whole path" in N.root_problem("Projects"), "a relative path is refused")
check("does not exist" in N.root_problem(str(TMP / "nope")), "a missing folder is refused")
check("file" in N.root_problem(str(ROOT / "notes.txt")), "a file is refused")
check("private" in N.root_problem(str(Path.home() / ".ssh")), "a private folder (.ssh) is refused")
okk, msg, roots = N.set_roots(add=str(ROOT))
check(okk and roots == [str(ROOT)], "a place is added", (okk, msg, roots))
okk, msg, roots = N.set_roots(add=str(ROOT))
check(okk and roots == [str(ROOT)], "adding the same place again keeps one", roots)
okk2, msg2 = luke_prefs.set("project_roots", [sysdir])
check(not okk2 and "system" in msg2, "the pref itself refuses a system folder however it is set (voice, a direct call)", msg2)
okk2, msg2 = luke_prefs.set("project_roots", "not a list")
check(not okk2, "the pref refuses a value that is not a list", msg2)

# ---------------------------------------------------------------- browsing
b = N.browse()
names = [e["name"] for e in b["entries"]]
check(names == ["Alpha", "Beta", "Gamma"], "the place lists only plain, visible folders (no files, hidden, node_modules, AppData, links)", names)
alpha = next(e for e in b["entries"] if e["name"] == "Alpha")
beta = next(e for e in b["entries"] if e["name"] == "Beta")
check(alpha["git"] and not beta["git"], "a folder with .git is marked as a repository")
check(beta["kids"] and not alpha["kids"], "a folder with subfolders can be opened; one without can't", (alpha, beta))
check(R._KEYS.get(alpha["key"]) == str(ROOT / "Alpha"), "each listed folder gets a key /phone/new accepts (no path travels)")
check(b["can_create"] and b["root"] == R._key(str(ROOT)) and "path_hint" in b["roots"][0], "the place can take a new folder; roots carry a key and a short hint")
check(str(TMP) not in str(b["roots"]), "the phone is never told the place's whole path", b["roots"])
b2 = N.browse(b["root"], "Beta")
check([e["name"] for e in b2["entries"]] == ["inner"] and not b2["entries"][0]["kids"] and b2["here_key"],
      "one level down: its folders, none opens further (two levels at most), and the folder itself can be chosen", b2)
r = refused(N.browse, b["root"], "Beta/inner", want="deeper")
check(r[0], "a third level is refused", r[1])
for bad_path in ("..", "../Outside", "Beta/..", "Jump", ".hidden", "node_modules", "notes.txt", "C:\\Windows", "/etc", "Nope"):
    r = refused(N.browse, b["root"], bad_path)
    check(r[0], f"a path that is not a plain child is refused: {bad_path!r}", r[1])
r = refused(N.browse, "0123456789ab", "")
check(r[0] and "Settings" in r[1], "an unknown place key is refused", r[1])
if WIN or os.name != "nt":
    top = N.browse()
    check(top["here_key"] == "" or not N._files().too_broad(ROOT), "a place that is too broad is never itself a project folder")

# ---------------------------------------------------------------- New Folder
for nm, want in (("", "name"), ("a/b", "can't hold"), ("a\\b", "can't hold"), ("..", "start"), (".env", "start"),
                 ("CON", "Windows keeps"), ("lpt1.txt", "Windows keeps"), ("trail.", "end"), ("x" * 65, "too long"),
                 ("node_modules", "hidden"), ("Alpha", "exists"), ("bad:name", "can't hold"), ("-rf", "start")):
    r = refused(N.create, b["root"], "", nm, False, want=want)
    check(r[0], f"a bad name is refused: {nm[:20]!r}", r[1])
made = N.create(b["root"], "", "Heron Yard", True)
f = ROOT / "Heron Yard"
has_git = shutil.which("git") is not None
check(made["ok"] and f.is_dir() and R._KEYS.get(made["key"]) == str(f), "a new folder is made in the place and gets a /phone/new key", made)
check(made["git"] == has_git and (f / ".git").is_dir() == has_git, "  ... with git init in it" + ("" if has_git else " (git missing: a plain folder, said)"), made)
made2 = N.create(b["root"], "Beta", "Kestrel Forge", False)
check(made2["ok"] and (ROOT / "Beta" / "Kestrel Forge").is_dir() and not (ROOT / "Beta" / "Kestrel Forge" / ".git").exists(),
      "a new folder one level down, without git when asked", made2)
r = refused(N.create, b["root"], "Beta/inner", "Too Deep", False, want="deeper")
check(r[0] and not (ROOT / "Beta" / "inner" / "Too Deep").exists(), "no folder is made three levels down", r[1])
r = refused(N.create, b["root"], "Jump", "Escape", False)
check(r[0] and not (OUTSIDE / "Escape").exists(), "no folder is made through a junction or link", r[1])
r = refused(N.create, b["root"], "..", "Escape", False)
check(r[0] and not (TMP / "Escape").exists(), "no folder is made above the place", r[1])

okk, msg, roots = N.set_roots(remove=str(ROOT))
gone = N.browse(b["root"], "")
check(okk and roots == [] and gone["entries"] == [] and "Settings" in gone["message"], "a removed place can't be browsed any more", gone)

if WIN and junction.exists():
    os.rmdir(junction)
shutil.rmtree(TMP, ignore_errors=True)
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
