"""Hearing study, recommendation 4: the six lexicon lines for "Luke", "what's", "that's" (three in each accent's file).
They matter only when misaki is unavailable and Kokoro falls back to its lexicon. Appends once; the originals are in
eval\\speech_build\\apply\\backups.   python add_lexicon_lines.py
"""
from pathlib import Path

DIR = Path(r"D:\LUKE\interface\voice\kokoro\kokoro-multi-lang-v1_0")
ADD = {
    "lexicon-us-en.txt": ["luke l ˈ u k", "what's w ˌ ʌ t s", "that's ð ˌ æ t s"],
    "lexicon-gb-en.txt": ["luke l ˈ u ː k", "what's w ˌ ɒ t s", "that's ð ˌ æ t s"],
}
for name, lines in ADD.items():
    f = DIR / name
    raw = f.read_bytes()
    text = raw.decode("utf-8")
    have = {line.split(" ", 1)[0] for line in text.splitlines()}
    new = [line for line in lines if line.split(" ", 1)[0] not in have]
    if new:
        with open(f, "ab") as out:
            out.write((("" if raw.endswith(b"\n") else "\n") + "\n".join(new) + "\n").encode("utf-8"))
    print(name, "added", len(new), "of", len(lines))
