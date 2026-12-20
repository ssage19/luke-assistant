"""Writes samples\\listen.html: every measured voice with its five sample sentences, so they can be compared by ear.
The page is a local file; nothing is uploaded.   venv\\Scripts\\python.exe make_listen.py
"""
import html
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
S = HERE / "samples"
rows = json.loads((HERE / "results" / "voices.json").read_text(encoding="utf-8"))
SHORT = ["piper-alan", "kokoro-torch-gpu-george", "kokoro-torch-gpu-blend-george60-daniel40", "kokoro-torch-gpu-lewis"]
NOTE = {
    "piper-alan": "Piper Alan: the voice LUKE uses now. The deepest of the set.",
    "kokoro-torch-gpu-george": "Kokoro George (stock British voice), with the dropped-word fault fixed.",
    "kokoro-torch-gpu-blend-george60-daniel40": "Kokoro George 60% + Daniel 40%: a blend of two stock voices; a little quicker and crisper than George.",
    "kokoro-torch-gpu-lewis": "Kokoro Lewis (stock British voice): the deepest Kokoro voice.",
}


def block(r, big=False):
    lab = r["label"]
    if not (S / f"{lab}__all.wav").exists():
        return ""
    head = html.escape(NOTE.get(lab, lab))
    facts = (f"words wrong: {r['wrong_clean_pct']}% clean, {r['wrong_far_pct']}% across a room · {r['words_per_min']} words a minute · "
             f"pitch about {r['pitch_hz']} Hz · {r['sentence_s_median']} s to make a sentence (machine busy)")
    each = "".join(f'<audio controls preload="none" src="{lab}__s{i}.wav"></audio>' for i in range(1, 6) if (S / f"{lab}__s{i}.wav").exists())
    return (f'<section class="{"short" if big else ""}"><h3>{head}</h3><p>{html.escape(facts)}</p>'
            f'<p><b>All five:</b> <audio controls preload="none" src="{lab}__all.wav"></audio></p><details><summary>sentence by sentence</summary>{each}</details>'
            f'<p class="f">{lab}__all.wav</p></section>')


by = {r["label"]: r for r in rows}
page = ('<!doctype html><meta charset="utf-8"><title>LUKE voices</title><style>body{font:15px/1.5 system-ui;max-width:860px;margin:30px auto;padding:0 16px;'
        'background:#0b1016;color:#d8e6f0}section{border:1px solid #24313d;padding:10px 16px;margin:12px 0;border-radius:6px}.short{border-color:#49b6ff}'
        'h3{margin:4px 0}p{margin:6px 0}.f{color:#7b8c99;font:12px monospace}audio{height:32px;vertical-align:middle}details audio{display:block;margin:4px 0}</style>'
        '<h1>LUKE: voices to listen to</h1><p>Stock voices only; none is a copy of a real person, and a blend is an average of two stock voices. '
        'Numbers were measured by machine on 2026-12-13; which one sounds right is for you to say.</p><h2>Short list</h2>'
        + "".join(block(by[k], True) for k in SHORT if k in by) + "<h2>Everything else that was measured</h2>"
        + "".join(block(r) for r in rows if r["label"] not in SHORT))
(S / "listen.html").write_text(page, encoding="utf-8")
print("wrote", S / "listen.html")
