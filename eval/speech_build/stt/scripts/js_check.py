"""Is the Python port of vadFeed the same as the page's? Runs the page's own function (cut out of ui/index.html, in
Node) and the port on the same streams and compares every utterance's length and loud-block count."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import capture_sim as C
from common import IFACE, ROOT

html = IFACE / "ui" / "index.html"
same = total = 0
for j, r in enumerate(C.ROWS[::12]):
    x, _, _ = C.stream(r, level=(0.08, 0.03, 0.015)[j % 3], noise=("room", "fan")[j % 2], noise_rms=(0.002, 0.006)[j % 2],
                       gap=(0, 0.6)[j % 2] if r["kind"] == "cmd" else 0, name_db=(0, -12)[j % 2] if r["kind"] == "cmd" else 0)
    for spk in (0, 1):
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "a.f32"
            f.write_bytes(x.astype("<f4").tobytes())
            js = json.loads(subprocess.run(["node", str(Path(__file__).parent / "vad_js_check.js"), str(html), str(f), str(spk)],
                                           capture_output=True, text=True, check=True).stdout)
        py = [u for u in C.run_page(x, speaking=(lambda b, v: True) if spk else None) if u["kept"]]
        a = [(u["len"], u["voiced"], bool(u["barge"])) for u in js]
        b = [(u["last"] - u["first"] + 1, u["voiced"], bool(u["barge"])) for u in py]
        total += 1; same += a == b
        if a != b:
            print("DIFFERENT", r["file"], spk, a, b)
print(f"port against the page's own vadFeed: {same} of {total} streams give identical utterances (length, loud blocks, interruption flag)")
(ROOT / "results" / "js_check.json").write_text(json.dumps(dict(identical=same, streams=total)), encoding="utf-8")
