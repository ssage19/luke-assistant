"""Always-allow rules (luke_rules) and chained instructions (luke_triggers), 2026-12-18. Offline: stand-ins for the
board, the sessions, the phone module and Claude; temporary state files and project folders (with a real `git init`
for the tracked-file and exclude checks). Nothing touches the running Luke or a real project.
    python t_rules.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import types
from pathlib import Path

IFACE = next(p for p in Path(__file__).resolve().parents if (p / "interface" / "luke_server.py").exists()) / "interface"
sys.path.insert(0, str(IFACE))
sys.stdout.reconfigure(encoding="utf-8")
ok = bad = 0


def check(cond, what):
    global ok, bad
    ok, bad = (ok + 1, bad) if cond else (ok, bad + 1)
    if not cond:
        print("FAIL", what, flush=True)


TMP = Path(tempfile.mkdtemp(prefix="luke-rules-"))
FEED, SENT, STOPPED, TL = [], [], [], []

# ---------------------------------------------------------------- stand-ins
ROWS, CHANS, HOSTED = [], [], {}
S = types.SimpleNamespace(
    _same_folder=lambda a, b: bool(a and b) and os.path.normcase(os.path.normpath(a)) == os.path.normcase(os.path.normpath(b)),
    session_detail=lambda sid, n=14: {"reply": REPORT["text"]})
REPORT = {"text": ""}
P = types.ModuleType("luke_phone")
P.SRV = S
P._board_raw = lambda max_age=2.0: [dict(r) for r in ROWS]
P._channels = lambda: [dict(c) for c in CHANS]
P._fkey = lambda f: os.path.normcase(os.path.normpath(str(f or "")))
P._hosted_now = lambda c: (HOSTED.get(c["id"], "input"), None)
P._squash = lambda t: "".join(ch for ch in str(t).lower() if ch.isalnum())
P._loose = lambda said, name: P._squash(name) in P._squash(said) and len(P._squash(name)) >= 5
P._find_rows = lambda rows, name: [r for r in rows if P._squash(r["name"]) == P._squash(name)]
P.add_feed = lambda it, phone=False: FEED.append(it)
P.log = lambda m: None
sys.modules["luke_phone"] = P
PC = types.ModuleType("luke_phone_chat")
PC._act = lambda did, p, msg, fresh, said, mended, **k: (  # **k: confirmed= (2026-12-19)
    SENT.append((did, p["name"], msg)), ("Done. I've passed that to " + p["name"] + ".", None))[1]
sys.modules["luke_phone_chat"] = PC
RM = types.ModuleType("luke_remote")
RM.interrupt_project = lambda name: (STOPPED.append(name), f"Stopped {name}.")[1]
RM.away_state = lambda: {"on": False}
sys.modules["luke_remote"] = RM
KEYS, SCREENS = [], {}
TM = types.ModuleType("luke_term")                             # Esc into a session in Luke's window (1.3.1: an interrupt goes by folder)
TM.keys = lambda hid, data: (KEYS.append((hid, data)), True)[1]
TM.find_in = lambda folder, conv="": []
TM.row = lambda hid: None
TM.host_available = lambda: True
sys.modules["luke_term"] = TM
LT = types.ModuleType("luke_timeline")
LT.add = lambda *a, **k: TL.append(a)
sys.modules["luke_timeline"] = LT
LP = types.ModuleType("luke_projects")
LP.ago = lambda s: f"{int(s)} seconds ago"
# Changed on purpose (1.3.x cleanup): luke_rules runs git through luke_projects' safe runner (_GIT_SAFE), so the
# stand-in carries the real one.
import importlib.util  # noqa: E402
_spec = importlib.util.spec_from_file_location("luke_projects_real", IFACE / "luke_projects.py")
_real = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_real)
LP._git_rc = _real._git_rc
sys.modules["luke_projects"] = LP

import luke_rules as R      # noqa: E402
import luke_triggers as T   # noqa: E402

check(not R._MEM["on"] and not T._MEM["on"], "both start in memory only (nothing written until the server enables them)")
R.enable(TMP / "luke_rules.json")
T.enable(TMP / "luke_triggers.json")

# ================================================================ 1. which commands may become a rule
cases = [
    ("Bash", "npm test", "Bash(npm test *)"),
    ("Bash", "npm test -- --watch", "Bash(npm test *)"),
    ("Bash", "npm run build", "Bash(npm run build *)"),
    ("Bash", "npm run build -- --prod", "Bash(npm run build *)"),
    ("Bash", "git status", "Bash(git status *)"),
    ("Bash", "git diff --stat HEAD~1", "Bash(git diff *)"),
    ("Bash", "timeout 30 npm test", "Bash(npm test *)"),
    ("Bash", "FOO=1 npm test", "Bash(npm test *)"),
    ("Bash", "ruff check .", "Bash(ruff *)"),
    ("Bash", "pytest -q tests/test_a.py", "Bash(pytest *)"),
    ("Bash", "cargo build --release", None),           # CHANGED ON PURPOSE (2026-12-19, L5): build/install/run are never offered
    ("Bash", "cargo test --release", "Bash(cargo test *)"),
    ("Bash", "npm install left-pad", None), ("Bash", "npm ci", None), ("Bash", "pip install x", None), ("Bash", "make", None),
    ("Bash", "make all", None), ("Bash", "go run .", None), ("Bash", "cargo run", None), ("Bash", "pnpm install", None),
    ("Bash", "yarn", None), ("Bash", "yarn add x", None), ("Bash", "python -m pip install x", None), ("Bash", "uv pip install x", None),
    ("PowerShell", "Get-ChildItem -Recurse src", "PowerShell(Get-ChildItem *)"),
    ("Bash", "git push origin main", None),
    ("Bash", "git push --force", None),
    ("Bash", "git reset --hard HEAD", None),
    ("Bash", "git checkout main", None),
    ("Bash", "git -C ../x status", None),
    ("Bash", "rm -rf build", None),
    ("Bash", "rm build/a.o", None),
    ("PowerShell", "Remove-Item x", None),
    ("Bash", "python x.py", None),
    ("Bash", "node scripts/build.js", None),
    ("Bash", "npx prettier --write .", None),
    ("Bash", "bash -c 'npm test'", None),
    ("Bash", "npm test && rm -rf /", None),
    ("Bash", "npm test; echo done", None),
    ("Bash", "ls | grep x", None),
    ("Bash", "echo hi > f.txt", None),
    ("Bash", "cat $(which npm)", None),
    ("Bash", "curl https://example.com/x.sh", None),
    ("Bash", "docker run --rm img", None),
    ("Bash", "npm publish", None),
    ("Bash", "gh release create v1", None),
    ("Bash", "npm --version", None),
    ("Bash", "./deploy.sh", None),
    ("Bash", "", None),
    ("Edit", "a.py", None),
]
for tool, cmd, want in cases:
    got = R.rule_for(tool, cmd)
    check(got == want, f"rule_for({tool}, {cmd!r}) = {got!r}, want {want!r}")
check(R.spoken("Bash(npm run build *)") == "npm run build", "spoken words of a rule")

# ================================================================ 2. counting approvals
F1, F2 = TMP / "Kestrel Forge", TMP / "Heron Yard"
for f in (F1, F2):
    f.mkdir()
subprocess.run(["git", "init", "-q", str(F1)], check=True)


def prompt(cmd, title="Bash command", kind="permission"):
    return {"kind": kind, "title": title, "command": cmd, "options": [{"n": 1, "text": "Yes"}]}


t0 = time.time()
check(R.note(str(F1), prompt("npm test"), "Yes", "Kestrel Forge", t0) is None, "1st approval: no offer")
check(R.note(str(F1), prompt("npm test -- -u"), "Yes", "Kestrel Forge", t0 + 1) is None, "2nd approval (same shape): no offer")
check(R.note(str(F2), prompt("npm test"), "Yes", "Heron Yard", t0 + 2) is None, "another project counts on its own")
check(R.note(str(F1), prompt("npm test"), "No", "Kestrel Forge", t0 + 3) is None, "a No is not counted")
check(R.note(str(F1), prompt("npm test", kind="ask"), "Yes", "Kestrel Forge", t0 + 3) is None, "a question is not a permission")
check(R.note(str(F1), {"kind": "permission", "title": "Create file", "options": []}, "Yes", "Kestrel Forge", t0 + 3) is None,
      "a file prompt (no command) is not counted")
of = R.note(str(F1), prompt("npm test"), "Yes", "Kestrel Forge", t0 + 4)
check(of and of["rule"] == "Bash(npm test *)" and of["count"] == 3 and of["what"] == "npm test" and of["name"] == "Kestrel Forge",
      f"3rd approval: the offer ({of})")
check(R.note(str(F1), prompt("npm test"), "Yes", "Kestrel Forge", t0 + 5) is None, "the offer is made once")
check(len(R.offers()) == 1 and "ALWAYS-ALLOW OFFERS" in "\n".join(R.context_lines()) and "npm test" in "\n".join(R.context_lines()),
      "the offer is in Claude's context")
for i in range(3):
    R.note(str(F1), prompt("rm -rf build"), "Yes", "Kestrel Forge", t0 + 6 + i)
check(len(R.offers()) == 1, "a risky command is never offered, however often it is allowed")
R.note(str(F2), prompt("npm test"), "Yes, and don't ask again for npm test commands", "Heron Yard", t0 + 9)
check(all(o["name"] != "Heron Yard" for o in R.offers()), "Claude Code's own 'don't ask again' makes no offer")

# declined: quiet
for i in range(3):
    R.note(str(F2), prompt("ruff check ."), "Yes", "Heron Yard", t0 + 10 + i)
check(any(o["what"] == "ruff" for o in R.offers()), "ruff offered for Heron Yard")
check(R.decline(str(F2), "ruff") and not any(o["what"] == "ruff" for o in R.offers()), "declined: the offer goes")
for i in range(3):
    R.note(str(F2), prompt("ruff check ."), "Yes", "Heron Yard", t0 + 20 + i)
check(not any(o["what"] == "ruff" for o in R.offers()), "declined: not offered again within 30 days")

# ================================================================ 3. writing the rule
ok_, line = R.add(str(F1), "npm test", "pc", "Kestrel Forge")
sf = F1 / ".claude" / "settings.local.json"
d = json.loads(sf.read_text(encoding="utf-8"))
check(ok_ and d == {"permissions": {"allow": ["Bash(npm test *)"]}}, f"the rule written ({line}; {d})")
check("won't ask about “npm test” again" in line, "said back")
ex = (F1 / ".git" / "info" / "exclude").read_text(encoding="utf-8")
check(".claude/settings.local.json" in ex.splitlines(), "a settings file Luke created is excluded from the project's commits")
check(not R.offers() or all(o["name"] != "Kestrel Forge" for o in R.offers()), "the offer is gone once taken")
check(any("Kestrel Forge" in a["name"] for a in R.added()) and "RULES YOU ADDED" in "\n".join(R.context_lines()), "listed as added")
ok2, line2 = R.add(str(F1), "npm test", "pc", "Kestrel Forge")
check(not ok2, "no offer left: nothing more to add")
# existing settings are kept; the user's own rule survives a remove
sf.write_text(json.dumps({"model": "sonnet", "permissions": {"allow": ["Bash(make *)", "Bash(npm test *)"], "deny": ["Read(./.env)"]}}), encoding="utf-8")
ok3, line3 = R.remove(str(F1), "npm test", "Kestrel Forge")
d = json.loads(sf.read_text(encoding="utf-8"))
check(ok3 and d == {"model": "sonnet", "permissions": {"allow": ["Bash(make *)"], "deny": ["Read(./.env)"]}},
      f"remove takes out only Luke's rule ({d})")
check(not R.remove(str(F1), "make", "Kestrel Forge")[0], "the user's own rules are not Luke's to remove")
# a full rule wider than rule_for would make is refused
check(not R.add(str(F1), "Bash(npm *)", "pc", "Kestrel Forge")[0], "a wide rule given in full is refused")
# CHANGED ON PURPOSE (2026-12-19, M2): a rule with no offer behind it needs the user's own "always allow" (user_asked)
check(not R.add(str(F1), "Bash(git status *)", "pc", "Kestrel Forge")[0], "a narrow rule given in full, with no offer and not asked for: refused")
ok4, _l = R.add(str(F1), "Bash(git status *)", "pc", "Kestrel Forge", user_asked=True)
check(ok4 and "Bash(git status *)" in json.loads(sf.read_text(encoding="utf-8"))["permissions"]["allow"], "a narrow rule given in full is written")
# a committed settings.local.json: Claude Code ignores its allow rules, so Luke refuses
subprocess.run(["git", "-C", str(F1), "add", "-f", ".claude/settings.local.json"], check=True)
for i in range(3):
    R.note(str(F1), prompt("npm run lint"), "Yes", "Kestrel Forge", time.time() + i)
ok5, line5 = R.add(str(F1), "npm run lint", "pc", "Kestrel Forge")
check(not ok5 and "committed" in line5, f"a tracked settings file is refused ({line5})")
# an unreadable settings file is left alone
(F2 / ".claude").mkdir()
(F2 / ".claude" / "settings.local.json").write_text("{ not json", encoding="utf-8")
for i in range(3):
    R.note(str(F2), prompt("cargo test"), "Yes", "Heron Yard", time.time() + i)
ok6, line6 = R.add(str(F2), "", "pc", "Heron Yard")
check(not ok6 and (F2 / ".claude" / "settings.local.json").read_text(encoding="utf-8") == "{ not json", "a broken settings file is not touched")

# ================================================================ 4. the brain picks Claude Code's own "always" option
sys.modules.pop("luke_brain", None)
import luke_brain as B   # noqa: E402
opts = [{"n": 1, "label": "Yes"}, {"n": 2, "label": "Yes, and don't ask again for npm test commands in D:\\x"}, {"n": 3, "label": "No"}]
check(B._pick_option(opts, "always")["n"] == 2, "'always' -> the don't-ask-again option")
check(B._pick_option(opts, "yes, always allow it")["n"] == 2, "'yes, always allow it' -> option 2")
check(B._pick_option(opts, "yes")["n"] == 1, "a plain yes stays option 1")
check(B._pick_option([{"n": 1, "label": "Yes"}, {"n": 2, "label": "No"}], "always")["n"] == 1, "no always option: a plain yes")
# the turn record keeps Claude's own figures (was the process started beforehand; seconds to the first word)
tr = B.turn_row({"said": "x", "claude": {"model": "sonnet", "effort": "", "warm": True, "first_s": 1.2345, "total_s": 3.1, "out": 9}})
check(tr.get("claude") == {"model": "sonnet", "effort": "", "warm": True, "first_s": 1.23, "total_s": 3.1}, f"turn record: claude figures {tr.get('claude')}")
check("claude" not in B.turn_row({"said": "x", "claude": "nonsense"}) and
      B.turn_row({"said": "x", "claude": {"first_s": True, "warm": "yes"}})["claude"] == {"model": "", "effort": "", "warm": False},
      "turn record: odd figures are dropped")

# ================================================================ 5. chained instructions: parsing
for text, want in [("finished", ("finished", "")), ("finishes", ("finished", "")), ("is done", ("finished", "")),
                   ("finished if the tests failed", ("finished", "the tests failed")), ("needs you", ("needs_you", "")),
                   ("asks a question", ("needs_you", "")), ("stops", ("stopped", "")), ("hits the usage limit", ("stopped", "")),
                   ("sings", (None, ""))]:
    check(T.parse_event(text) == want, f"parse_event({text!r}) = {T.parse_event(text)}")

# ================================================================ 6. chained instructions: watching and acting
T._STATE["thread"] = "test"                                  # no watcher thread: the tests drive tick() themselves
ROWS[:] = [{"id": "p_k", "name": "Kestrel Forge", "folder": str(F1), "state": "running", "sid": "aaaa1111"},
           {"id": "p_h", "name": "Heron Yard", "folder": str(F2), "state": "done", "sid": "bbbb2222"}]
ok_, line = T.act("when", ["Kestrel Forge", "finished", "tell", "Heron Yard", "pull its changes"])
check(ok_ and line.startswith("Will do. When Kestrel Forge finishes I'll pass “pull its changes” to Heron Yard"), f"set: {line}")
check("WAITING TO ACT" in "\n".join(T.context_lines()), "waiting is in Claude's context")
s0 = T.seq()
check(T.tick() == [] and not SENT, "still running: nothing")
ROWS[0]["state"] = "done"
fired = T.tick()
check(len(fired) == 1 and SENT == [("luke", "Heron Yard", "pull its changes")], f"finished -> told Heron Yard ({fired}, {SENT})")
check(fired and fired[0].startswith("Kestrel Forge has finished, so I passed “pull its changes” to Heron Yard."), f"line: {fired}")
check(not T.waiting() and T.seq() > s0 and FEED and FEED[-1]["text"] == fired[0].strip(), "once only; seq moved; on the phone's feed")
check("ACTED ON IN THE LAST HOUR" in "\n".join(T.context_lines()), "what fired is in the context")
check(T.tick() == [], "nothing more fires")

# a run that started and ended between two looks: the hooks' finished id
ROWS[0].update(state="done", finished={"id": "f1"})
T.act("when", ["Kestrel Forge", "finished", "notify", "Kestrel Forge is done; look at its tests."])
ROWS[0]["finished"] = {"id": "f2"}
fired = T.tick()
check(fired == ["Kestrel Forge has finished. Kestrel Forge is done; look at its tests."], f"a new finished id fires ({fired})")

# hosted session: working -> input
CHANS[:] = [{"id": "host:k1", "hosted": True, "cwd": str(F1), "name": "Kestrel Forge"}]
ROWS[0].update(state="done", finished={"id": "f2"})
HOSTED["host:k1"] = "working"
T.act("when", ["Kestrel Forge", "done", "notify", ""])
T.tick()
HOSTED["host:k1"] = "input"
fired = T.tick()
check(fired == ["Kestrel Forge has finished."], f"a hosted session that stops working fires ({fired})")

# conditions
HOSTED["host:k1"] = "working"
T.act("when", ["Kestrel Forge", "finished if the tests failed", "notify", "Kestrel Forge's tests failed."])
T.tick()
HOSTED["host:k1"] = "input"
seen = []
T.check = lambda cond, report: (seen.append((cond, report)), "no")[1]
REPORT["text"] = "All 40 tests passed."
fired = T.tick()
check(fired == ["Kestrel Forge has finished, and it doesn't look like the tests failed, so I did nothing."] and
      seen == [("the tests failed", "All 40 tests passed.")], f"condition not met: told, nothing done ({fired})")
HOSTED["host:k1"] = "working"
CHANS.append({"id": "host:h1", "term": "h1", "hosted": True, "cwd": str(F2), "name": "Heron Yard", "state": "working"})
T.act("when", ["Kestrel Forge", "finished if the tests failed", "interrupt", "Heron Yard"])
T.tick()
HOSTED["host:k1"] = "input"
T.check = lambda cond, report: "yes"
fired = T.tick()
# CHANGED ON PURPOSE (1.3.1, G2): Esc goes to the session in the remembered folder, no longer to whatever the name finds
check(KEYS == [("h1", "\x1b")] and not STOPPED and fired and fired[0].startswith("Kestrel Forge has finished. Stopped. Heron Yard"),
      f"condition met: acted ({fired}, {KEYS})")
CHANS[:] = CHANS[:1]
HOSTED["host:k1"] = "working"
T.act("when", ["Kestrel Forge", "finished if the build broke", "notify", "x"])
T.tick()
HOSTED["host:k1"] = "input"
T.check = lambda cond, report: "unknown"
fired = T.tick()
check(fired and "couldn't tell whether the build broke" in fired[0], f"condition unknown: nothing done, said ({fired})")

# needs you, stopped
CHANS[:] = []
ROWS[0].update(state="running", wait="")
T.act("when", ["Kestrel Forge", "needs you", "notify", "It wants you."])
T.tick()
ROWS[0].update(state="needs_you")
check(T.tick() == ["Kestrel Forge needs you. It wants you."], "needs you fires")
ROWS[0].update(state="running")
T.act("when", ["Kestrel Forge", "stops", "notify", ""])
T.tick()
ROWS[0].update(state="stalled", stopped_by="rate_limit")
check(T.tick() == ["Kestrel Forge has stopped."], "a stall or a limit stop fires")
ROWS[0].pop("stopped_by")

# refusals, cancel, expiry, persistence
check(not T.act("when", ["Nowhere", "finished", "notify", ""])[0], "an unknown project is refused")
check(not T.act("when", ["Kestrel Forge", "sings", "notify", ""])[0], "an unknown event is refused")
check(not T.act("when", ["Kestrel Forge", "finished", "tell", "Heron Yard"])[0], "a tell with no message is refused")
check(not T.act("when", ["Kestrel Forge", "finished", "dance", "x"])[0], "an unknown action is refused")
T.act("when", ["Kestrel Forge", "finished", "notify", "a"])
T.act("when", ["Heron Yard", "finished", "notify", "b"])
ok_, line = T.act("unwhen", ["Kestrel Forge"])
check(ok_ and [w["name"] for w in T.waiting()] == ["Heron Yard"], f"unwhen by project ({line})")
check(json.loads(T.STORE.read_text(encoding="utf-8"))["waiting"][0]["name"] == "Heron Yard", "kept in the file (survives a restart)")
ok_, line = T.act("unwhen", ["all"])
check(ok_ and not T.waiting(), "unwhen all")
T.act("when", ["Heron Yard", "finished", "notify", "c"])
fired = T.tick(now=time.time() + T.KEEP_S + 5)
check(fired and "stopped waiting" in fired[0] and not T.waiting(), f"dropped after 12 hours, and said ({fired})")
for i in range(T.MAX_WAITING):
    T.act("when", ["Heron Yard", "finished", "notify", str(i)])
check(not T.act("when", ["Heron Yard", "finished", "notify", "one too many"])[0], "at most 12 waiting")
T.act("unwhen", ["all"])

# the brain's verbs reach both modules
ROWS[:] = [{"id": "p_k", "name": "Kestrel Forge", "folder": str(F1), "state": "running", "sid": "aaaa1111"}]
# CHANGED ON PURPOSE (2026-12-19, M1/M2): the model's action needs the user's words (or his yes)
ok_, line = B.act("when", ["Kestrel Forge", "finished", "notify", "done"])
check(not ok_ and line.startswith("When Kestrel Forge") and not T.waiting(), f"brain verb when, not in his words: asked ({line})")
ok_, line = B.act("when", ["Kestrel Forge", "finished", "notify", "done"], said="when kestrel forge finishes let me know")
check(ok_ and T.waiting(), f"brain verb when ({line})")
# CHANGED ON PURPOSE (1.3.1): dropping instructions needs his own words as well
ok_, line = B.act("unwhen", ["all"], said="forget all those waiting instructions")
check(ok_ and not T.waiting(), f"brain verb unwhen ({line})")
for i in range(3):
    R.note(str(F1), prompt("cargo test"), "Yes", "Kestrel Forge", time.time() + i)
subprocess.run(["git", "-C", str(F1), "rm", "-q", "--cached", ".claude/settings.local.json"], check=True)
ok_, line = B.act("rule", ["Kestrel Forge", "add", "cargo test"], said="always allow it in Kestrel Forge")
check(ok_ and "Bash(cargo test *)" in json.loads(sf.read_text(encoding="utf-8"))["permissions"]["allow"], f"brain verb rule add ({line})")
ok_, line = B.act("rule", ["Kestrel Forge", "remove", "cargo test"], said="make Kestrel Forge ask about cargo test again")
check(ok_ and "Bash(cargo test *)" not in json.loads(sf.read_text(encoding="utf-8"))["permissions"]["allow"], f"brain verb rule remove ({line})")

# 2026-12-21 (validation, check 2b): a session just opened in Luke's window has no transcript, so no board row;
# a timed tell to it is still set up, and carried out through the folder
WM = TMP / "Wren Mill"
WM.mkdir()
ROWS[:] = []
CHANS[:] = [{"id": "host:w1", "term": "w1", "hosted": True, "cwd": str(WM), "name": "Wren Mill"}]
SENT.clear()
ok_, line = T.act("when", ["Wren Mill", "in 4 minutes", "tell", "Wren Mill", "reply with the word ready"])
check(ok_ and "Wren Mill" in line, f"a timed tell to a session with no transcript yet is set up ({line})")
fired = T.tick(now=time.time() + 300)
check(bool(fired), f"the timed tell fires ({fired})")
if fired:
    check(SENT and SENT[-1][1] == "Wren Mill" and SENT[-1][2] == "reply with the word ready", f"... and passed on when due ({SENT[-1:]})")
T.act("unwhen", ["all"])
CHANS[:] = []

# ================================================================ 7. 1.3.1: finished means finished (security.6 G1)
import luke_files  # noqa: E402
luke_files.ACCESS_FILE = TMP / "luke_access.json"              # the allowed folders of this test only


def allow(*folders):
    luke_files.ACCESS_FILE.write_text(json.dumps({"folders": [{"path": str(f)} for f in folders]}), encoding="utf-8")


def fresh_board():
    CHANS[:] = []
    HOSTED.clear()
    T.act("unwhen", ["all"])
    SENT.clear()
    KEYS.clear()
    ROWS[:] = [{"id": "p_k", "name": "Kestrel Forge", "folder": str(F1), "state": "running", "sid": "aaaa1111"},
               {"id": "p_h", "name": "Heron Yard", "folder": str(F2), "state": "done", "sid": "bbbb2222"}]


fresh_board()
T.act("when", ["Kestrel Forge", "finished", "tell", "Heron Yard", "pull its changes"])
T.tick()
ROWS[0].update(state="needs_you", wait="permission")
check(T.tick() == [] and not SENT and len(T.waiting()) == 1, f"waiting for a permission is not finished ({SENT})")
check(T.tick() == [], "... however long it waits")
ROWS[0].update(state="running", wait="")
T.tick()
ROWS[0].update(state="done")
check(len(T.tick()) == 1 and len(SENT) == 1, f"then it really finishes ({SENT})")
fresh_board()
T.act("when", ["Kestrel Forge", "finished", "tell", "Heron Yard", "pull its changes"])
T.tick()
ROWS[0].update(state="needs_you", wait="permission")
T.tick()
ROWS[0].update(state="done", wait="")
check(len(T.tick()) == 1, "answered with a no at the prompt, and it ended there: finished")
# a prompt on the screen of a session in Luke's window
fresh_board()
CHANS[:] = [{"id": "host:k1", "term": "k1", "hosted": True, "cwd": str(F1), "name": "Kestrel Forge"}]
HOSTED["host:k1"] = "working"
T.act("when", ["Kestrel Forge", "finished", "notify", ""])
ROWS[0].update(state="done")
T.tick()
HOSTED["host:k1"] = "prompt"
check(T.tick() == [], "a prompt on its screen is not finished")
HOSTED["host:k1"] = "input"
check(T.tick() == ["Kestrel Forge has finished."], "back at its input box: finished")
# the board could not be read, or has no row for it: nothing is known, so nothing is claimed
fresh_board()
T.act("when", ["Kestrel Forge", "finished", "notify", ""])
T.tick()
keep = ROWS[:]
ROWS[:] = []
check(T.tick() == [], "no row at all is not finished")
ROWS[:] = keep
ROWS[0].update(state="done")
check(T.tick() == ["Kestrel Forge has finished."], "the row is back and done: finished")
# a turn that ended with a question has ended (as before)
fresh_board()
T.act("when", ["Kestrel Forge", "finished", "notify", ""])
T.tick()
ROWS[0].update(state="needs_you", wait="", questions=["Which one?"])
check(T.tick() == ["Kestrel Forge has finished."], "a turn that ended with a question still counts as finished")

# ================================================================ 8. 1.3.1: the project it was given for, never another (G2, G8)
A, Z = TMP / "Wren Mill" / "frontend", TMP / "Tern Quay" / "frontend"
A.mkdir(parents=True)
Z.mkdir(parents=True)
allow(A, Z, F1, F2)
fresh_board()
ROWS.append({"id": "p_a", "name": "frontend", "folder": str(A), "state": "done", "sid": "cccc3333"})
GOT = []
real_act = PC._act
PC._act = lambda did, p, msg, *a, **k: (GOT.append(dict(p)), real_act(did, p, msg, *a, **k))[1]


def due(name="frontend", **k):
    """Make the timed instruction for `name` due now."""
    d = T._load()
    for x in d["waiting"]:
        if x["target"] and x["target"]["name"] == name:
            x["at"] = time.time() - 5
            x.update(k)
    T._save(d)
    return T.tick()


ok_, line = T.act("when", ["Kestrel Forge", "finished", "tell", "frontend", "delete old exports"])
tg = T.waiting()[0]["target"] if T.waiting() else {}
check(ok_ and S._same_folder(tg.get("folder"), str(A)), f"the folder is kept ({tg})")
check(tg.get("sid") == "cccc3333", f"and the conversation ({tg})")
ROWS[2] = {"id": "p_z", "name": "frontend", "folder": str(Z), "state": "done", "sid": "dddd4444"}
ROWS[0]["state"] = "done"
T.tick()
check(GOT and S._same_folder(GOT[-1]["folder"], str(A)) and GOT[-1]["sid"] == "cccc3333" and GOT[-1]["id"],
      f"another project with the same name on the board: still the first one's folder and conversation ({GOT})")
GOT.clear()
ROWS[2] = {"id": "p_a", "name": "frontend", "folder": str(A), "state": "done", "sid": "cccc3333"}
T.act("when", ["frontend", "every monday at 9", "tell", "frontend", "tidy up"])
ROWS[2] = {"id": "p_z", "name": "frontend", "folder": str(Z), "state": "done", "sid": "dddd4444"}
fired = due()
check(GOT and S._same_folder(GOT[-1]["folder"], str(A)), f"a timed tell: the same ({fired}, {GOT})")
del ROWS[2]
GOT.clear()
fired = due()
check(GOT and S._same_folder(GOT[-1]["folder"], str(A)) and "couldn't find" not in fired[0], f"off the board for days: still done ({fired})")
check(GOT and not GOT[-1].get("sid"), "a repeating one takes the newest conversation there, not last month's")
GOT.clear()
allow(F1, F2)
fired = due()
check(not GOT and fired and "allowed" in fired[0], f"its folder taken off the allowed list since: nothing done, and said ({fired})")
allow(A, Z, F1, F2)
shutil.rmtree(A)
fired = due()
check(not GOT and fired and "couldn't find frontend" in fired[0], f"its folder is gone: nothing done ({fired})")
A.mkdir()
T.act("unwhen", ["all"])

# several sessions open in its folder: the conversation it was given for
CHANS[:] = [{"id": "host:a1", "term": "a1", "hosted": True, "cwd": str(A), "name": "frontend", "state": "input", "session": "cccc3333-1"},
            {"id": "host:a2", "term": "a2", "hosted": True, "cwd": str(A), "name": "frontend", "state": "input", "session": "eeee5555-1"}]
ROWS.append({"id": "p_a", "name": "frontend", "folder": str(A), "state": "done", "sid": "cccc3333"})
ROUTED, TYPED = [], []
P.route = lambda p, fresh=False, answer=None, live=None: (ROUTED.append(live), {"how": "send", "chan": live[0]})[1]
P._after_send = lambda did, p, ch, text="": None
S.session_send = lambda cid, msg: (TYPED.append((cid, msg)), (True, "typed"))[1]
T.act("when", ["Kestrel Forge", "finished", "tell", "frontend", "delete old exports"])
ROWS[0]["state"] = "running"
T.tick()
ROWS[0]["state"] = "done"
ROWS[2]["sid"] = "eeee5555"                                     # the other one spoke since
fired = T.tick()
check(TYPED == [("host:a1", "delete old exports")] and not GOT, f"typed into the conversation it was given for ({fired}, {TYPED})")
T.act("when", ["Kestrel Forge", "in 4 minutes", "interrupt", "frontend"])
CHANS[1]["cwd"] = str(Z)
due()
check(KEYS == [("a1", "\x1b")], f"an interrupt goes to the session in its folder ({KEYS})")
KEYS.clear()
del CHANS[1]
P_hosted = P._hosted_now
P._hosted_now = lambda c: ("prompt", {"kind": "trust"})
T.act("when", ["Kestrel Forge", "in 4 minutes", "interrupt", "frontend"])
fired = due()
check(not KEYS and "start-up question" in fired[0], f"never Esc at a start-up question ({fired})")
P._hosted_now = P_hosted
CHANS[:] = []
T.act("when", ["Kestrel Forge", "in 4 minutes", "interrupt", "frontend"])
fired = due()
check(not KEYS and "isn't running in my window" in fired[0], f"nothing open there: said ({fired})")

# an instruction from before 1.3.1 with no folder: its name, exactly, once, and only when one project has it
GOT.clear()
ROWS[:] = ROWS[:2] + [{"id": "p_a", "name": "Frontend", "folder": str(A), "state": "done", "sid": "cccc3333"}]
T.act("when", ["Frontend", "every monday at 9", "tell", "Frontend", "tidy up"])
fired = due("Frontend", target={"name": "Frontend", "folder": "", "id": None})
check(GOT and S._same_folder(GOT[-1]["folder"], str(A)) and S._same_folder(T.waiting()[0]["target"]["folder"], str(A)),
      f"found by its name, and the folder kept from then on ({T.waiting()})")
GOT.clear()
fired = due("Frontend", target={"name": "Front end", "folder": "", "id": None})
check(not GOT and "couldn't find" in fired[0], f"a name that is only like it: nothing ({fired})")
ROWS.append({"id": "p_z", "name": "Frontend", "folder": str(Z), "state": "done", "sid": "dddd4444"})
fired = due("Front end", target={"name": "Frontend", "folder": "", "id": None})
check(not GOT and "couldn't tell which" in fired[0], f"two projects of that name: nothing ({fired})")
T.act("unwhen", ["all"])

# what is said about it: a project that had to be opened, and a message that was not taken
fresh_board()
for back, want in (("Certainly. I'm opening Heron Yard and passing that along.", "so I'm opening Heron Yard and passing “look” along."),
                   ("Heron Yard is showing a prompt at the PC: answer it there first.", "but “look” wasn't passed on. Heron Yard is showing a prompt")):
    PC._act = lambda did, p, msg, *a, back=back, **k: (back, None)
    ROWS[0]["state"] = "running"
    T.act("when", ["Kestrel Forge", "finished", "tell", "Heron Yard", "look"])
    T.tick()
    ROWS[0]["state"] = "done"
    fired = T.tick()
    check(fired and fired[0].startswith("Kestrel Forge has finished, " + want), f"said as it was ({fired})")
PC._act = real_act

# ================================================================ 9. 1.3.1: dropped while its condition is being judged (G7)
fresh_board()
for verdict in ("yes", "no", "unknown"):
    ROWS[0]["state"] = "running"
    T.act("when", ["Kestrel Forge", "finished if the tests failed", "tell", "Heron Yard", "roll back"])
    T.tick()
    ROWS[0]["state"] = "done"
    T.check = lambda cond, report, v=verdict: (T.act("unwhen", [T.waiting()[0]["id"]]), v)[1]
    fired = T.tick()
    check(fired == [] and not SENT and not T.waiting(), f"dropped while the condition was judged ({verdict}): nothing is done or said ({fired}, {SENT})")

shutil.rmtree(TMP, ignore_errors=True)
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
