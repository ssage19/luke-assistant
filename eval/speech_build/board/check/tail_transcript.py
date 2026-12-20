"""Print the last records of a Claude Code transcript (role, kind, text) so the board can be compared with it. Read-only."""
import json, sys, os, time
f = sys.argv[1]
n = int(sys.argv[2]) if len(sys.argv) > 2 else 8
size = os.path.getsize(f)
with open(f, "rb") as fh:
    fh.seek(max(0, size - 600_000))
    data = fh.read().decode("utf-8", "ignore")
lines = data.split("\n")[1:]
recs = []
for ln in lines:
    try:
        j = json.loads(ln)
    except ValueError:
        continue
    if j.get("type") not in ("user", "assistant"):
        continue
    c = (j.get("message") or {}).get("content")
    if isinstance(c, str):
        recs.append((j["type"], "text", c, j.get("timestamp"), j.get("isSidechain")))
        continue
    for b in c or []:
        t = b.get("type")
        if t == "text":
            recs.append((j["type"], "text", b.get("text", ""), j.get("timestamp"), j.get("isSidechain")))
        elif t == "tool_use":
            recs.append((j["type"], "tool_use:" + str(b.get("name")), json.dumps(b.get("input"), ensure_ascii=False)[:1500] if b.get("name") in ("AskUserQuestion", "ExitPlanMode") else json.dumps(b.get("input"), ensure_ascii=False)[:160], j.get("timestamp"), j.get("isSidechain")))
        elif t == "tool_result":
            recs.append((j["type"], "tool_result", "", j.get("timestamp"), j.get("isSidechain")))
print("file mtime age s:", round(time.time() - os.path.getmtime(f)))
for r in recs[-n:]:
    txt = r[2] if r[1] != "text" or r[0] == "user" and len(r[2]) < 600 else r[2][-2600:]
    print(f"--- {r[0]} {r[1]} {r[3]} side={r[4]}\n{txt}\n")
