# Final check: print the last real assistant texts of a session transcript (read-only), ascii-safe.
import glob, json, os, sys
sid, n, width = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
root = os.path.expanduser(r"~\.claude\projects")
hits = glob.glob(os.path.join(root, "*", sid + "*.jsonl"))
print("file:", hits)
out = []
for line in open(hits[0], encoding="utf-8", errors="replace"):
    try:
        o = json.loads(line)
    except ValueError:
        continue
    if o.get("type") not in ("assistant", "user") or o.get("isSidechain"):
        continue
    c = (o.get("message") or {}).get("content")
    if isinstance(c, str):
        txt = c
    else:
        txt = "\n".join(b.get("text", "") for b in (c or []) if isinstance(b, dict) and b.get("type") == "text")
    if txt.strip():
        out.append((o["type"], o.get("timestamp", ""), txt))
for role, ts, txt in out[-n:]:
    print("=====", role, ts, len(txt))
    t = txt if len(txt) <= width else txt[: width // 2] + "\n ...[cut]... \n" + txt[-width // 2:]
    print(t.encode("ascii", "replace").decode())
