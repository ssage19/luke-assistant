"""Server-side settings (luke_prefs, 2026-12-18). Offline, temporary files only.
    python t_prefs.py
"""
import json
import os
import sys
import tempfile
import types
from pathlib import Path

IFACE = next(p for p in Path(__file__).resolve().parents if (p / "interface" / "luke_server.py").exists()) / "interface"
sys.path.insert(0, str(IFACE))
ok = bad = 0


def check(c, what):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    if not c:
        print("FAIL", what)


import luke_prefs as LP  # noqa: E402

check(not LP._MEM["on"] and LP.load() == LP.DEFAULTS and LP.DEFAULTS["provider"] == "claude_code"
      and {"channelEnter": False, "ruleOffers": True}.items() <= LP.load().items(),
      "defaults, memory only before enable()")       # 2026-12-18 (changed on purpose): provider, models, setup added
ok_, _ = LP.set("ruleOffers", False)
check(ok_ and LP.get("ruleOffers") is False and not LP.STORE.exists() or LP.STORE.parent != Path(tempfile.gettempdir()),
      "set before enable stays in memory")
check(not LP.set("nonsense", True)[0] and not LP.set("ruleOffers", "yes")[0], "unknown keys and wrong types refused")

srv = types.ModuleType("luke_server")
srv.CONFIG = {"channelEnter": 0}
srv.CHANNEL_ENTER = False
srv.log = lambda m: None
sys.modules["luke_server"] = srv

TMP = Path(tempfile.mkdtemp(prefix="luke-prefs-"))
# a new install: no marker -> channel Enter off
LP._MEM.update(on=False, d=None)
LP.enable(TMP / "new.json", legacy_marker=TMP / "nothing-here.json")
check(json.loads((TMP / "new.json").read_text())["channelEnter"] is False, "new install: channel Enter off")
check(srv.CHANNEL_ENTER is False and srv.CONFIG["channelEnter"] == 0, "…and the server is told")
# an install from before: the marker exists -> kept on (Windows only)
(TMP / "luke_state.json").write_text("{}")
LP.enable(TMP / "old.json", legacy_marker=TMP / "luke_state.json")
check(json.loads((TMP / "old.json").read_text())["channelEnter"] is True, "older install: channel Enter kept on")
check(srv.CHANNEL_ENTER is (os.name == "nt"), "…applied only on Windows")
ok_, _ = LP.set("channelEnter", False)
check(ok_ and srv.CHANNEL_ENTER is False and json.loads((TMP / "old.json").read_text())["channelEnter"] is False, "switched off live and saved")
LP.enable(TMP / "old.json", legacy_marker=TMP / "luke_state.json")
check(LP.get("channelEnter") is False, "an existing prefs file is never reset by the marker")
pub = LP.public()
# changed on purpose (1.3.1, settings by voice wider): quiet hours off, waking for schedules, local tools loosen too
check(pub["loosens"] == {"channelEnter": True, "quiet_on": False, "wake_for_schedule": True, "connect_local_tools": True}
      and set(pub["applies"]) == set(LP.DEFAULTS)
      and pub["choices"]["provider"] == list(LP.PROVIDERS), "public view")       # 2026-12-18 (changed on purpose)
# changed on purpose (1.3.1 audit, K2): an unreadable file used to give the defaults, so Claude began to answer (and
# learning came on) for someone who had chosen a model on this PC. A running Luke now keeps what he last read.
(TMP / "old.json").write_text("{ broken")
check(LP.get("channelEnter") is False and LP.get("provider") == "claude_code", "a file damaged while he runs: the last good settings stay")

# ---- a prefs file that cannot be read at start: set aside, nobody answers, the wizard opens, learning is off
PRIVATE = dict(LP.DEFAULTS, provider="local", local_model="qwen", learn=False, setup="done")
for n, broken in enumerate((b"", b"\0" * 300, json.dumps(PRIVATE).encode()[:120], b"[1, 2]")):
    d = TMP / f"bad{n}"
    d.mkdir()
    f = d / "luke_prefs.json"
    f.write_bytes(broken)
    LP.enable(f, legacy_marker=TMP / "luke_state.json")
    kept = [p for p in d.iterdir() if p.name != f.name]
    check(len(kept) == 1 and kept[0].read_bytes() == broken and kept[0].suffix == ".json" and "bad" in kept[0].name,
          f"damaged file {n}: kept beside it as it was, under a name git and the updater leave alone")
    check((LP.get("provider"), LP.get("setup"), LP.get("learn")) == ("", "open", False) and LP.unchosen(),
          f"damaged file {n}: nobody answers, setup opens, learning off, and why")
    LP.enable(f, legacy_marker=TMP / "luke_state.json")
    check(LP.get("provider") == "" and len(list(d.iterdir())) == 2, f"damaged file {n}: the same after another start, one copy only")
    LP.put(setup="done")
    check(LP.get("setup") == "open", f"damaged file {n}: setup is not done while nobody is chosen")
    check(LP.set("learn", True)[0] and LP.get("provider") == "", f"damaged file {n}: another setting changes, still nobody chosen")
    LP.put(provider="local", setup="done")
    check((LP.get("provider"), LP.get("setup"), LP.unchosen()) == ("local", "done", ""), f"damaged file {n}: choosing ends it")
check(not LP.set("provider", "")[0], "nobody is not something that can be chosen")

# ---- a provider this version does not know (after going back to an older version): kept, and nobody answers
f = TMP / "newer.json"
f.write_text(json.dumps(dict(LP.DEFAULTS, provider="somebody_new", learn=True, setup="done")))
LP.enable(f, legacy_marker=TMP / "luke_state.json")
check((LP.get("provider"), LP.get("setup")) == ("", "open") and "newer" in LP.unchosen(), "an unknown provider: nobody answers, setup opens")
LP.set("ruleOffers", False)
check(json.loads(f.read_text())["provider"] == "somebody_new", "…and its name survives another setting being saved")
LP.put(provider="local")
check((LP.get("provider"), LP.get("setup"), LP.get("learn")) == ("local", "done", True), "…until he chooses; the rest of his settings stand")

# ---- a file from before the provider was a setting, and one saved by Notepad (a marker in front), are read as today
f = TMP / "early.json"
f.write_text(json.dumps({"channelEnter": True, "ruleOffers": False}))
LP.enable(f, legacy_marker=TMP / "luke_state.json")
check((LP.get("provider"), LP.get("ruleOffers"), LP.get("setup"), LP.unchosen()) == ("claude_code", False, "", ""), "no provider in the file: as before")
f = TMP / "notepad.json"
f.write_bytes(b"\xef\xbb\xbf" + json.dumps(PRIVATE).encode())
LP.enable(f, legacy_marker=TMP / "luke_state.json")
check(LP.get("provider") == "local" and LP.get("setup") == "done", "a byte-order mark is not damage")

# ---- a good file another program holds for a moment: nothing is saved over it, and it is read again afterwards
f = TMP / "held.json"
f.write_text(json.dumps(PRIVATE))
real_read = Path.read_text


def held(self, *a, **k):
    if self.name == "held.json":
        raise PermissionError(13, "held")
    return real_read(self, *a, **k)


Path.read_text = held
try:
    LP.enable(f, legacy_marker=TMP / "luke_state.json")
    check((LP.get("provider"), LP.get("learn")) == ("", False), "a held file: nobody answers meanwhile")
    ok_, why = LP.set("ruleOffers", False)
    check(not ok_ and why, "…and a change is refused, with a reason")
finally:
    Path.read_text = real_read
check(json.loads(f.read_text()) == PRIVATE and LP.get("provider") == "local", "…the file is untouched and read again once it is free")

# luke_rules asks luke_prefs before offering
import luke_rules as R  # noqa: E402
R.enable(TMP / "rules.json")
LP.enable(TMP / "p2.json")
LP.set("ruleOffers", False)
pr = {"kind": "permission", "title": "Bash command", "command": "npm test"}
for i in range(3):
    of = R.note(str(TMP), pr, "Yes", "Kestrel Forge", 1000 + i)
check(of is None and not R.offers(), "offers switched off: none made")
LP.set("ruleOffers", True)
for i in range(3):
    of = R.note(str(TMP / "x"), pr, "Yes", "Heron Yard", 2000 + i)
check(of and of["rule"] == "Bash(npm test *)", "offers on: made as before")
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
