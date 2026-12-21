"""One real Claude reply through Luke's connections (1.2.2): a scratch notes folder is the only connection; Claude Code
(Haiku) gets Luke's MCP bridge and must answer from the note. Uses the Claude subscription once. Removes its scratch.

    interface\\server-venv\\Scripts\\python.exe eval\\connect_build\\live_claude.py
"""
import os
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
IFACE = HERE.parents[1] / "interface"
sys.path.insert(0, str(IFACE))
S = HERE / "scratch" / "live"
shutil.rmtree(S, ignore_errors=True)
(S / "Vault").mkdir(parents=True)
(S / "Vault" / "Garden.md").write_text("# Garden\nThe tomato seeds came from Farrow & Sons; the code word for the shed lock is MARIGOLD.\n",
                                       encoding="utf-8")
os.environ["LUKE_CONNECT_STORE"] = str(S / "connections.json")
import luke_claude  # noqa: E402
import luke_connect as C  # noqa: E402

r = C.save_conn({"kind": "notes", "name": "Vault", "cfg": {"path": str(S / "Vault")}})
print("saved:", r["ok"], r.get("test"))
msgs = [{"role": "system", "content": "You are Luke, a concise assistant. Answer in one sentence."},
        {"role": "user", "content": "What's the code word for the shed lock in my notes?"}]
out, info = C.augment(msgs, "claude_code")
print("how:", info["how"], "sources:", info["sources"], "allowed:", (info["claude_tools"] or {}).get("allowed"))
t0 = time.time()
text = ""
for kind, val in luke_claude.reply(out, "haiku", 400, {}, "", tools=info["claude_tools"]):
    if kind == "text":
        text += val
    elif kind == "error":
        print("ERROR:", val)
    elif kind == "done":
        print("done:", {k: val[k] for k in ("model", "first_s", "total_s")})
print("reply:", text.strip())
print("PASS" if "MARIGOLD" in text.upper() else "FAIL", f"({time.time() - t0:.1f}s)")
log = IFACE / "logs" / "connect.log"
print("log tail:", log.read_text(encoding="utf-8").strip().splitlines()[-2:] if log.exists() else "none")
luke_claude.drop() if hasattr(luke_claude, "drop") else None
shutil.rmtree(S, ignore_errors=True)
