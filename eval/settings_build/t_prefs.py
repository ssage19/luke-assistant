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
check(pub["loosens"] == {"channelEnter": True} and set(pub["applies"]) == set(LP.DEFAULTS)
      and pub["choices"]["provider"] == list(LP.PROVIDERS), "public view")       # 2026-12-18 (changed on purpose)
(TMP / "old.json").write_text("{ broken")
check(LP.load() == LP.DEFAULTS, "an unreadable file gives the defaults")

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
