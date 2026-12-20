import glob, json, os, sys
sid = sys.argv[1]
f = glob.glob(os.path.join(os.path.expanduser("~/.claude/projects"), "*", sid + "*.jsonl"))[0]
out = []
for line in open(f, encoding="utf-8", errors="replace"):
    try: o = json.loads(line)
    except ValueError: continue
    if o.get("type") != "user" or o.get("isSidechain"): continue
    c = (o.get("message") or {}).get("content")
    if isinstance(c, str) and not c.startswith("<") and len(c) < 3000: out.append(c)
for c in out[-int(sys.argv[2]):]:
    print("--", c[:700].encode("ascii", "replace").decode())
