"""The 1.3.x cleanup pass: helpers folded into one, a phone line that told the wrong place, dead code gone.

    python t_cleanup.py        (server-venv's Python)

1. luke_persist.write_json is the one atomic JSON write (the stores that wrote their own now call it).
2. luke_events.same_key is the one key check (events and channel keys); a key with a non-ASCII character is refused
   instead of raising (hmac.compare_digest raises TypeError on such a str). A pairing code of non-ASCII digits too.
3. luke_rules' git calls go through luke_projects' runner, so a project's own git config cannot start a program.
4. The phone's permission line says where it can be allowed: Sessions for a session in Luke's window, the PC otherwise.
5. Retired code stays gone (luke_workbench._size_words, the page's howToLink).
Everything is written under this folder's scratch\\ and removed afterwards.
"""
import json
import os
import re
import shutil
import sys
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRATCH = HERE / "scratch" / "cleanup"
shutil.rmtree(SCRATCH, ignore_errors=True)
SCRATCH.mkdir(parents=True)
os.environ["LUKE_PHONE_FILE"] = str(SCRATCH / "luke_phone.json")
os.environ["LUKE_PHONE_PORT"] = "18755"
os.environ["LUKE_FCM_KEY"] = str(SCRATCH / "no-key.json")
IFACE = next(p for p in HERE.parents if (p / "interface" / "luke_server.py").exists()) / "interface"
sys.path.insert(0, str(IFACE))
import luke_persist  # noqa: E402

ok, fails = 0, []


def check(c, what, got=None):
    global ok
    if c:
        ok += 1
        print("ok   " + what)
    else:
        fails.append(what)
        print("FAIL " + what + ("" if got is None else f"  (got {str(got)[:300]!r})"))


print("== 1 one atomic JSON write")
f = SCRATCH / "store.json"
luke_persist.write_json(f, {"name": "Heron Yard ✓"}, ascii=False)
check(json.loads(f.read_text(encoding="utf-8")) == {"name": "Heron Yard ✓"} and "✓" in f.read_text(encoding="utf-8"), "ascii=False keeps the text as written")
luke_persist.write_json(f, {"name": "Heron Yard ✓"})
check("\\u2713" in f.read_text(encoding="utf-8"), "the default escapes like json.dumps")
luke_persist.write_json(f, {"a": 1}, indent=None, private=True)
check(f.read_text(encoding="utf-8") == '{"a": 1}' and not list(SCRATCH.glob("*.tmp")), "indent=None is one line; no temporary file is left")
try:
    luke_persist.write_json(SCRATCH / "no-such-folder" / "x.json", {})
    check(False, "a write that cannot happen raises OSError (as the code it replaced)")
except OSError:
    check(True, "a write that cannot happen raises OSError (as the code it replaced)")
FOLDED = ["luke_brain.py", "luke_presets.py", "luke_prefs.py", "luke_rules.py", "luke_triggers.py", "luke_remote.py", "luke_projects.py", "luke_learn.py"]
for name in FOLDED:
    src = (IFACE / name).read_text(encoding="utf-8")
    # luke_rules keeps its own write for a project's .claude\settings.local.json (two-space indent, a final line break,
    # a temporary name of its own beside the user's file): that one is the project's format, not Luke's.
    hand = re.findall(r"tmp = (\w+)\.with_\w+\([^)]*\)\n\s*tmp\.write_text\(json\.dumps", src)
    check("luke_persist.write_json(" in src and [h for h in hand if h != "p"] == [], f"{name} writes its JSON through luke_persist.write_json", hand)
import luke_presets  # noqa: E402
luke_presets.FILE = SCRATCH / "luke_presets.json"
luke_presets._save([{"folder": "D:\\Work\\Kestrel Forge"}])
check(json.loads(luke_presets.FILE.read_text(encoding="utf-8")) == {"folders": [{"folder": "D:\\Work\\Kestrel Forge"}]}, "luke_presets saves through it")
import luke_prefs  # noqa: E402
old_store = luke_prefs.STORE
luke_prefs.STORE = SCRATCH / "luke_prefs.json"
luke_prefs._MEM["on"] = True
try:
    luke_prefs._save({"provider": "claude_code"})
    check(json.loads(luke_prefs.STORE.read_text(encoding="utf-8")) == {"provider": "claude_code"}, "luke_prefs saves through it")
finally:
    luke_prefs._MEM["on"] = False
    luke_prefs.STORE = old_store

print("\n== 2 one key check")
import luke_events  # noqa: E402
import luke_channels  # noqa: E402
K = "a" * 64
check(luke_events.same_key(K, K) and not luke_events.same_key("b" * 64, K), "the right key passes, a wrong one does not")
check(not luke_events.same_key("", "") and not luke_events.same_key(None, ""), "nothing passes while no key is in force")
try:
    check(luke_events.same_key("ä" * 64, K) is False, "a key with a non-ASCII character is refused, not an error")
except TypeError as e:
    check(False, "a key with a non-ASCII character is refused, not an error", e)
luke_events._KEY["v"], luke_channels._CHAN_KEY["v"] = K, "c" * 64
check(luke_events.key_ok(K) and not luke_events.key_ok("ä"), "luke_events.key_ok uses it")
check(luke_channels.channel_key_ok("c" * 64) and not luke_channels.channel_key_ok("ä"), "luke_channels.channel_key_ok uses it")
luke_events._KEY["v"], luke_channels._CHAN_KEY["v"] = "", ""
import luke_phone as P  # noqa: E402
P.LOG_FILE = SCRATCH / "phone.log"
P._PAIR.update(code="123456", t=__import__("time").time())
try:
    code, body = P.pair({"code": "١٢٣٤٥٦", "device_name": "Robin's phone", "app_version": "web-1"})
    check(code in (400, 401, 403) and body.get("error"), "a pairing code of non-ASCII digits is a wrong code, not an error", (code, body))
except TypeError as e:
    check(False, "a pairing code of non-ASCII digits is a wrong code, not an error", e)

print("\n== 3 luke_rules' git calls are the safe runner's")
import luke_projects  # noqa: E402
import luke_rules  # noqa: E402
seen = []
real_run = luke_projects.subprocess.run


def spy(argv, **kw):
    seen.append(argv)
    return types.SimpleNamespace(returncode=1, stdout="", stderr="")


luke_projects.subprocess.run = spy
try:
    r = luke_rules._git(SCRATCH, "rev-parse", "--show-toplevel")
finally:
    luke_projects.subprocess.run = real_run
check(seen and seen[0][:3] == ["git", "-C", str(SCRATCH)] and f"core.hooksPath={os.devnull}" in seen[0] and "core.fsmonitor=false" in seen[0],
      "git runs with _GIT_SAFE (no hooks, no fsmonitor)", seen[:1])
check(r is not None and r.returncode == 1 and r.stdout == "", "the answer keeps .returncode and .stdout")
luke_projects.subprocess.run = lambda *a, **k: (_ for _ in ()).throw(OSError("no git"))
try:
    check(luke_rules._git(SCRATCH, "status") is None, "no git: None, as before")
finally:
    luke_projects.subprocess.run = real_run

print("\n== 4 where a permission can be allowed")
import luke_phone_push  # noqa: E402
FOLD = "D:\\Work\\Heron Yard" if os.name == "nt" else "/work/Heron Yard"
P.SRV = types.SimpleNamespace(_same_folder=lambda a, b: os.path.normcase(str(a)) == os.path.normcase(str(b)), channels_live=lambda: [])
row = {"id": "h1", "name": "Heron Yard", "folder": FOLD, "state": "needs_you", "wait": "permission", "wait_sure": True,
       "wants": "npm test", "wait_s": 1, "ask_id": "q1", "questions": []}
ev = luke_phone_push.board_events([row], hosted=[FOLD])
check(len(ev) == 1 and ev[0][1]["text"].endswith("You can allow it in Sessions or at the PC.") and "Sessions" in ev[0][1]["body"],
      "a session in Luke's window: Sessions or the PC", ev)
ev = luke_phone_push.board_events([dict(row, ask_id="q2")], hosted=[])
check(len(ev) == 1 and ev[0][1]["text"].endswith("Allow it at the PC.") and "Sessions" not in ev[0][1]["body"],
      "a session in a window of its own: at the PC", ev)
P.SRV.channels_live = lambda: [{"hosted": True, "cwd": FOLD}]
ev = luke_phone_push.board_events([dict(row, ask_id="q3")])
check(len(ev) == 1 and "Sessions" in ev[0][1]["text"], "without `hosted` the open sessions are looked up", ev)

print("\n== 5 retired code stays gone")
check("_size_words" not in (IFACE / "luke_workbench.py").read_text(encoding="utf-8"), "luke_workbench._size_words (never called) is gone")
page = (IFACE / "ui" / "index.html").read_text(encoding="utf-8")
check("howToLink" not in page and "howToLink" not in (IFACE / "ui" / "src" / "js" / "11-tell.js").read_text(encoding="utf-8"),
      "the page's howToLink (never called since sessions open by themselves) is gone")

print("\n== 6 a burst of connections is queued, not refused")
# 1.3.1 RC validation: with http.server's queue of 5, Windows refused connections when several pages loaded at once.
import socket  # noqa: E402
import luke_server  # noqa: E402
quiet = luke_server.QuietServer(("127.0.0.1", 0), luke_server.Handler)       # listening, nothing accepted yet: a busy moment
held, refused = [], 0
for _ in range(40):
    try:
        held.append(socket.create_connection(quiet.server_address, timeout=3))
    except OSError:
        refused += 1
        if refused == 3:
            break
for s in held:
    s.close()
quiet.server_close()
check(not refused and len(held) == 40, "forty connections wait while the server is busy", (len(held), refused))

shutil.rmtree(SCRATCH, ignore_errors=True)
print(f"\n{ok} passed, {len(fails)} failed")
for f in fails:
    print("  FAIL", f)
sys.exit(1 if fails else 0)
