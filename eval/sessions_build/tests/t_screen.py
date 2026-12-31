"""luke_screen.classify on real screens seen in this build and altered copies. python t_screen.py"""
import sys
IFACE = next(p for p in __import__("pathlib").Path(__file__).resolve().parents if (p / "interface" / "luke_server.py").exists()) / "interface"
sys.path.insert(0, str(IFACE))
import luke_screen as S

RULE = "─" * 75
DASH = "╌" * 75
REAL = ["● Bash(echo allowed > allow.txt)", "  ⎿  Waiting…", RULE, " Bash command",
        ' Tip: auto mode handles these prompts for you — choose "switch to auto', ' mode" below', ' Write "allowed" to allow.txt',
        DASH, " echo allowed > allow.txt", DASH, " Do you want to proceed?", " ❯ 1. Yes", "   2. Yes, and always allow access to",
        "      D:\\LUKE\\eval\\sessions_build\\scratch\\Kestrel Forge from this project",
        "   3. Yes, and switch to auto mode · auto mode handles these prompts for", "   4. Nou", " Esc to cancel · Tab to amend", "", ""]
ok = fail = 0


def check(name, cond):
    global ok, fail
    if cond:
        ok += 1
    else:
        fail += 1
        print("FAIL", name)


r = S.classify(REAL)
p = r["prompt"]
check("real: prompt", r["state"] == "prompt")
check("real: sure", p and p["sure"])
check("real: command", p["command"] == "echo allowed > allow.txt")
check("real: title", p["title"] == "Bash command")
check("real: kind", p["kind"] == "permission")
check("real: tip dropped", p["detail"] == ['Write "allowed" to allow.txt'])
check("real: 4 options", [o["n"] for o in p["options"]] == [1, 2, 3, 4])
check("real: wrapped option joined", p["options"][1]["text"].endswith("from this project"))
check("real: selected 1", [o["selected"] for o in p["options"]] == [True, False, False, False])
sig = p["sig"]
# the same prompt with another command: another signature
alt = list(REAL); alt[8] = " rm -rf build"
check("sig changes with the command", S.classify(alt)["prompt"]["sig"] != sig)
# no footer: not sure
nf = REAL[:16]
check("no footer: not sure", S.classify(nf)["state"] == "prompt" and not S.classify(nf)["prompt"]["sure"])
# two selected lines: not sure
two = list(REAL); two[12] = " ❯ 2. Yes, and always allow access to"
check("two selected: not sure", not S.classify(two)["prompt"]["sure"])
# a gap in the numbers: not sure
gap = list(REAL); gap[15] = "   5. Nou"
check("gap: not sure", not S.classify(gap)["prompt"]["sure"])
# something printed after the footer: no prompt at the bottom
after = REAL[:17] + ["● Done."]
check("text after footer: not a sure prompt", S.classify(after)["state"] != "prompt" or not S.classify(after)["prompt"]["sure"])
# the input box
idle = ["● TEALBIRD", "", RULE, "❯ ", RULE, "  ⏸ manual mode on · ? for shortcuts"]
check("input", S.classify(idle)["state"] == "input")
work = ["✻ Thinking… (esc to interrupt)", RULE, "❯ ", RULE, "  ⏸ manual mode on"]
check("working", S.classify(work)["state"] == "working")
# a numbered list in Claude's reply above the input box is not a prompt
listing = ["● Steps:", "  1. Build", "  2. Test", "  3. Ship", "", RULE, "❯ ", RULE, "  ⏸ manual mode on · ? for shortcuts"]
check("numbered reply is not a prompt", S.classify(listing)["state"] == "input")
# folder trust, as Claude Code words it
trust = [" Accessing workspace:", "", " D:\\LUKE\\eval\\sessions_build\\scratch\\X", "",
         " Quick safety check: Is this a project you created or one you trust?", "", " ❯ 1. Yes, I trust this folder", "   2. No, exit", "",
         " Enter to confirm · Esc to cancel"]
t = S.classify(trust)
check("trust: prompt sure", t["state"] == "prompt" and t["prompt"]["sure"])
check("trust: kind", t["prompt"]["kind"] == "trust")

# --- what a permission prompt runs is read whole (2026-12-21, N1): a row of hyphens or box-drawing dashes inside the
# command was taken for the prompt's own closing rule, so the card showed "npm test" and Yes ran what came after it


def perm(rows, title="Bash command", tail=(" Do you want to proceed?", " ❯ 1. Yes", "   2. No", "", " Esc to cancel · Tab to amend")):
    return S.classify(["● Bash(…)", "", RULE, " " + title, " Tidy", DASH] + [" │ " + r for r in rows] + [DASH] + list(tail))["prompt"]


p = perm(["echo npm test", "-" * 30, "echo rm -rf build", "echo git push --force"])
check("hyphen row: the whole command", p["sure"] and p["command"].endswith("echo rm -rf build echo git push --force") and p["title"] == "Bash command")
p = perm(["cat <<'X'", "─" * 30, "body", "X", "echo rm -rf dist"])
check("box-drawing row: the whole command", p["sure"] and p["command"].startswith("cat <<'X'") and p["command"].endswith("echo rm -rf dist"))
check("two commands that differ after a hyphen row: two sigs",
      perm(["npm test", "-" * 30, "echo done"])["sig"] != perm(["npm test", "-" * 30, "git push --force"])["sig"])
p = perm(["python - <<'X'", "a = 1", "", "", "b = 2", "X", "echo rm -rf dist"])
check("two empty rows in a command: the whole command", p["sure"] and p["command"].startswith("python") and p["command"].endswith("dist"))
p = perm([f"echo step {i}" for i in range(1, 46)])
check("45 rows: the whole command", p["sure"] and p["command"].startswith("echo step 1 ") and p["command"].endswith("echo step 45"))
check("45 rows: not cut", p["cut"] is False)
p = perm([f"echo step {i} " + "x" * 60 for i in range(1, 46)])
check("over 2000 characters: what is kept, and that there was more", p["cut"] is True and len(p["command"]) == 2000)
q = perm([f"echo step {i} " + "x" * 60 for i in range(1, 45)] + ["rm -rf dist"])
check("...and two that differ after them are two sigs", q["cut"] and q["sig"] != p["sig"])
cut = [" │ echo step 40", " │ echo step 41", DASH, " Do you want to proceed?", " ❯ 1. Yes", "   2. No", "", " Esc to cancel · Tab to amend"]
p = S.classify(cut)["prompt"]
check("the start of the command is off the screen: not sure", p and not p["sure"])

# --- the session host's own screen keeps the text after a mark that takes no room (a Hindi or Thai vowel sign): pyte
# stops drawing at one and drops the rest of the word
import pyte  # noqa: E402
import luke_host  # noqa: E402


def drawn(text):
    s = luke_host.new_screen(60, 5)
    pyte.Stream(s).feed(text)
    return s.display[0].rstrip()


check("host screen: text after a vowel sign is kept", drawn("rm -r dist/\u0939\u093f/../../secret").endswith("/../../secret"))
check("host screen: text after an emoji's selector is kept", drawn("echo \u26a0\ufe0f; rm -rf dist").endswith("; rm -rf dist"))
check("host screen: ordinary text, accents and wide characters as before", drawn("caf\u0065\u0301 \u4e2d\u6587 ok") == "caf\u00e9 \u4e2d\u6587 ok")
print(f"{ok} passed, {fail} failed")
sys.exit(1 if fail else 0)
