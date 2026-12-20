"""Checks for the two fixes made during the acceptance check. No Claude call, no file written by luke_projects."""
import re, subprocess, sys, tempfile, os
from pathlib import Path
sys.path.insert(0, r"D:\LUKE\interface")
import luke_projects as P

ok = bad = 0
def check(name, cond, got=None):
    global ok, bad
    ok += bool(cond); bad += not cond
    print(("PASS  " if cond else "FAIL  ") + name + ("" if cond else f"   got: {got!r}"))

# 1. a heading and a path line with no full stop are not glued onto the first question (shape of a real report)
t = ("- Board of the nine seen places: `D:\\X\\lead.png`\n\n**Waiting on you**\n- The death to the back letting go of the sword: yes or no? It clears seven.\n"
     "- The plates: close as a stated limit, or re-make three pieces (a Tripo spend)?\n- The laptop: the new engine and the build tools.")
q = P._fallback({"asks": [], "latest": "", "last": t}, "needs_you", [])["questions"]
check("heading and path not glued on", q == ["The death to the back letting go of the sword: yes or no?", "The plates: close as a stated limit, or re-make three pieces (a Tripo spend)?"], q)
# 2. decoration before a question is dropped
t = "Done.\n\n`★ Insight ─────────────`\n- A note about it.\n`─────────────────────`\nShould I start the fresh autoroute? If you restart, tell me once you're back."
q = P._fallback({"asks": [], "latest": "", "last": t}, "needs_you", [])["questions"]
check("box rule not part of the question", q == ["Should I start the fresh autoroute?"], q)
# 3. a heading ending in a colon over a list is not itself a question
t = "All built.\n\nNeeds your approval:\n- Push the branch now?\n- Tag the release?"
q = P.raw_questions(t)
check("colon heading is not a question", q == ["Push the branch now?", "Tag the release?"], q)
# 4. prose in one paragraph is unchanged
q = P.raw_questions("It is built. Should I push it now? And should I tag the release?")
check("plain prose unchanged", q == ["Should I push it now?", "And should I tag the release?"], q)
# 5. a wrapped line inside a sentence is not a boundary
q = P.raw_questions("It is built. Should I push\nthe branch now?")
check("single line break inside a sentence is kept together", q == ["Should I push the branch now?"], q)

# 6. the page's sameQ, taken from the live page
html = Path(r"D:\LUKE\interface\ui\index.html").read_text(encoding="utf-8")
src = "\n".join(re.search(r"^" + re.escape(n) + r".*$", html, re.M).group(0) for n in ("const squash=", "const Q_SMALL=", "const qWords=", "function sameQ("))
js = src + """
const out=[sameQ('Should it also rename the repository on the server?','Should it also delete the repository on the server?'),
 sameQ('Should the death to the back release the sword, yes or no?','Should the death to the back release the sword?'),
 sameQ('Should it delete the repository on the server?','Should it also delete the repository on the server?'),
 sameQ('Should it delete the old branch?','Should it rename the old branch?')];
console.log(JSON.stringify(out));
"""
fd, tmp = tempfile.mkstemp(suffix=".js"); os.write(fd, js.encode("utf-8")); os.close(fd)
r = subprocess.run(["node", tmp], capture_output=True, text=True); os.unlink(tmp)
check("sameQ: one changed word is a new question; fewer words is the same", r.stdout.strip() == "[false,true,true,false]", r.stdout + r.stderr)
print(f"\n{ok} of {ok + bad} checks passed")
