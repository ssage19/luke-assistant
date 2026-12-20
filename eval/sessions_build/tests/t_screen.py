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
print(f"{ok} passed, {fail} failed")
sys.exit(1 if fail else 0)
