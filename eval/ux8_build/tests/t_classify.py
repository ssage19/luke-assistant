"""Checks luke_console.classify on real saved screens and on altered copies."""
import sys, glob
IFACE = next(p for p in __import__("pathlib").Path(__file__).resolve().parents if (p / "interface" / "luke_server.py").exists()) / "interface"
sys.path.insert(0, str(IFACE))
from luke_console import classify
R = __import__("pathlib").Path(__file__).resolve().parent / "fixtures"     # real screens saved on 2026-12-14 (a scratch project)
warn = (R / "t1_window_at_prompt.txt").read_text(encoding="utf-8")
after = (R / "t1_window_after_enter.txt").read_text(encoding="utf-8")
ok = fail = 0
def check(name, text, want):
    global ok, fail
    got = classify(text)
    if got == want: ok += 1
    else: fail += 1; print("FAIL", name, "got", got, "want", want)
check("real warning", warn, "warning")
check("real after enter", after, "other")
check("empty", "\n\n  \n", "empty")
check("option 2 selected", warn.replace("❯ 1. I am using", "  1. I am using").replace("    2. Exit", "  ❯ 2. Exit"), "other")
check("another channel", warn.replace("Channels: server:luke", "Channels: server:luke, plugin:evil"), "other")
check("extra line below", warn + "\n  Do you trust the files in this folder?", "other")
check("extra line inside", warn.replace("Channels: server:luke", "Channels: server:luke\n  Yes, allow all edits"), "other")
check("reworded text", warn.replace("local channel development only", "testing only"), "other")
check("no footer", warn.replace("Enter to confirm · Esc to cancel", ""), "other")
check("history above is fine", "PS D:/x> something\nWindows PowerShell\n" + warn, "warning")
check("two warnings", warn + "\n" + warn, "other")
check("narrow wrap", warn.replace("Do not use this option to run\n  channels", "Do not use\n  this option to run channels"), "warning")
check("trust prompt", "Do you trust the files in this folder?\n ❯ 1. Yes, proceed\n   2. No, exit\n Enter to confirm · Esc to exit", "other")
check("resume prompt", "Resume this conversation?\n❯ 1. Yes\n  2. No", "other")
check("permission prompt", "Bash command\n  rm -rf x\nDo you want to proceed?\n❯ 1. Yes\n  2. No", "other")
MORE = R.parents[2] / "handsfree_build" / "accept" / "run"        # every saved screen, where they exist (not in git)
for f in glob.glob(str(R / "*.txt")) + glob.glob(str(MORE / "*.txt")):
    if f.endswith("t1_window_at_prompt.txt"): continue
    t = open(f, encoding="utf-8", errors="replace").read()
    if classify(t) == "warning": print("NOTE warning in", f)
print(f"{ok} passed, {fail} failed")
