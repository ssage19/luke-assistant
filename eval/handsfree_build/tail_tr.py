"""tail_tr.py <transcript> [n]: the last few user/assistant texts of a scratch transcript (scratch project only)."""
import json, sys
p = sys.argv[1]
assert "handsfree-build-scratch" in p, "scratch transcripts only"
n = int(sys.argv[2]) if len(sys.argv) > 2 else 4
out = []
for line in open(p, encoding="utf-8", errors="ignore"):
    try:
        d = json.loads(line)
    except ValueError:
        continue
    if d.get("type") in ("user", "assistant") and isinstance(d.get("message"), dict):
        c = d["message"].get("content")
        if isinstance(c, list):
            c = " ".join(x.get("text", "") for x in c if isinstance(x, dict) and x.get("type") == "text")
        if c and str(c).strip():
            out.append((d["type"], " ".join(str(c).split())[:260]))
for t, c in out[-n:]:
    print(f"  {t:9} {c}")
