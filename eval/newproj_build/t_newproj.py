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

# ---------------------------------------------------------------- GitHub (1.2.1): gh is a stand-in, nothing reaches GitHub
GH_CALLS = []
GH = {"auth": (0, "github.com\n  \u2713 Logged in to github.com account robin-example (keyring)\n  - Active account: true\n"),
      "create": (0, "\u2713 Created repository robin-example/Osprey-Bank on GitHub\n  https://github.com/robin-example/Osprey-Bank\n")}


def fake_gh(args, cwd=None, timeout=60):
    GH_CALLS.append((list(args), cwd))
    return GH["auth"] if args[:2] == ["auth", "status"] else GH["create"]


real_run, real_exe = N._run_gh, N._gh_exe
N._run_gh, N._gh_exe = fake_gh, (lambda: "gh")
st = N.github_state(force=True)
check(st == {"ready": True, "user": "robin-example", "why": ""}, "a signed-in gh: ready, with the account", st)
check("--active" in GH_CALLS[-1][0], "only the active account is asked about (a signed-out second account does not count)")
GH["auth"] = (1, "github.com\n  X Failed to log in to github.com account old-one (default)\n")
check(not N.github_state(force=True)["ready"] and "gh auth login" in N.github_state()["why"], "not signed in: not ready, says how")
GH["auth"] = (1, "unknown flag: --active")
st = N.github_state(force=True)
check(not st["ready"], "an older gh without --active and no good account: not ready", st)
GH["auth"] = (0, "github.com\n  \u2713 Logged in to github.com account robin-example (keyring)\n  - Active account: true\n")
N._gh_exe = lambda: ""
check(not N.github_state(force=True)["ready"] and "Install the GitHub CLI" in N.github_state()["why"], "gh missing: says to install it")
N._gh_exe = lambda: "gh"
N.github_state(force=True)
check(N.repo_name("Osprey Bank") == "Osprey-Bank" and N.repo_name("Wren Mill (v2)!") == "Wren-Mill-v2" and N.repo_name("...") == "project",
      "folder names become GitHub repository names")
check(N.browse(b["root"], "")["github"]["user"] == "robin-example", "/phone/folders says whether GitHub is ready")
GH_CALLS.clear()
made = N.create(b["root"], "", "Osprey Bank", True, True)
create_call = next((c for c in GH_CALLS if c[0][:2] == ["repo", "create"]), None)
if has_git:
    check(made["github_url"] == "https://github.com/robin-example/Osprey-Bank" and "Osprey-Bank" in made["github_note"],
          "with the switch on: a private repo is made and its address given (and its GitHub name said)", made)
    check(create_call and create_call[0] == ["repo", "create", "Osprey-Bank", "--private", "--source", str(ROOT / "Osprey Bank"), "--remote", "origin"],
          "  ... gh repo create <name> --private --source <the folder> --remote origin (never public, nothing pushed)", create_call)
GH_CALLS.clear()
made = N.create(b["root"], "", "No Hub", True, False)
check(not made["github_url"] and not any(c[0][:2] == ["repo", "create"] for c in GH_CALLS), "with the switch off (the default): GitHub is never asked")
made = N.create(b["root"], "", "No Git", False, True)
check(not made["github_url"] and "without git" in made["github_note"] and not (ROOT / "No Git" / ".git").exists(),
      "GitHub without git: refused with a note, the folder still made")
GH["create"] = (1, "GraphQL: Name already exists on this account (createRepository)")
made = N.create(b["root"], "", "Dup Repo", True, True)
if has_git:
    check((ROOT / "Dup Repo").is_dir() and not made["github_url"] and "already have a GitHub repository called Dup-Repo" in made["github_note"],
          "GitHub refusing: the folder is still made and the reason is said", made)
N._run_gh, N._gh_exe = real_run, real_exe
N._GH["v"] = None

# ---------------------------------------------------------------- what the phone may upload (1.2.1)
U = R._upload_kind
check(U("x.jpg", b"\xff\xd8\xff\xe0rest") == (".jpg", "photo") and U("x", b"\x89PNGrest")[0] == ".png"
      and U("x", b"GIF89arest")[0] == ".gif" and U("x", b"RIFF\x00\x00\x00\x00WEBPVP8 ")[0] == ".webp" and U("x", b"%PDF-1.7")[0] == ".pdf",
      "images (jpg, png, gif, webp) and PDFs by their bytes")
check(U("Report.docx", b"PK\x03\x04rest") == (".docx", "Word document") and U("Sheet.XLSX", b"PK\x03\x04")[0] == ".xlsx"
      and U("deck.pptx", b"PK\x03\x04")[0] == ".pptx" and U("photo.exe", b"PK\x03\x04") == (".zip", "zip archive"),
      "Office files by name; any other zip is kept as .zip, never under the name it claims")
check(U("notes.md", b"# hi") == (".md", "text file") and U("data.csv", b"a,b") [0] == ".csv" and U("run.bat", b"echo hi")[0] == ".txt",
      "text keeps a known text extension; anything else (a .bat) is saved as .txt")
check(U("x.bin", b"\x00\xff\xfe\x80") == (None, None) and U("evil.exe", b"MZ\x90\x00\xff\xfe") == (None, None), "other binaries are refused")

okk, msg, roots = N.set_roots(remove=str(ROOT))
gone = N.browse(b["root"], "")
check(okk and roots == [] and gone["entries"] == [] and "Settings" in gone["message"], "a removed place can't be browsed any more", gone)

if WIN and junction.exists():
    os.rmdir(junction)
shutil.rmtree(TMP, ignore_errors=True)
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
