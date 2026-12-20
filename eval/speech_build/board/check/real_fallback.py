"""Run the board's no-Claude question finder on real end-of-turn reports from real transcripts. Read-only, no Claude call.

usage: real_fallback.py <transcript.jsonl> [how many asking reports] [MB of tail to read]
"""
import json, os, sys
sys.path.insert(0, r"D:\LUKE\interface")
import luke_projects as P

f = sys.argv[1]
want = int(sys.argv[2]) if len(sys.argv) > 2 else 5
mb = int(sys.argv[3]) if len(sys.argv) > 3 else 40
size = os.path.getsize(f)
with open(f, "rb") as fh:
    fh.seek(max(0, size - mb * 1_000_000))
    data = fh.read().decode("utf-8", "ignore")
turns = []          # (assistant text that ended a turn, i.e. the next real record is the user's own text)
last_text = None
ended = False
for ln in data.split("\n")[1:]:
    if '"type":"assistant"' not in ln and '"type":"user"' not in ln:
        continue
    try:
        j = json.loads(ln)
    except ValueError:
        continue
    if j.get("isSidechain") or j.get("type") not in ("user", "assistant"):
        continue
    c = (j.get("message") or {}).get("content")
    blocks = [{"type": "text", "text": c}] if isinstance(c, str) else (c or [])
    if j["type"] == "assistant":
        txt = " ".join(b.get("text", "") for b in blocks if b.get("type") == "text").strip()
        uses = [b for b in blocks if b.get("type") == "tool_use"]
        if txt:
            last_text, ended = txt, not uses
        elif uses:
            ended = False
    else:
        own = any(b.get("type") == "text" for b in blocks) and not any(b.get("type") == "tool_result" for b in blocks)
        if own and last_text and ended:
            turns.append(last_text)
            last_text = None
if last_text and ended:
    turns.append(last_text)
asking = [t for t in turns if P.asks_user(t)]
print(f"{len(turns)} end-of-turn reports in the last {mb} MB, {len(asking)} judged as asking")
for t in asking[-want:]:
    print("=" * 100)
    print("REPORT TAIL:", t[-1700:])
    print("-" * 60)
    for i, q in enumerate(P.raw_questions(t.replace("**", "").replace("`", "")), 1):
        print(f"  Q{i}: {q}")
