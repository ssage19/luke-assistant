"""Hypothesis: the model's pieces are SentencePiece BPE, so merging adjacent pieces in vocabulary order (lowest id first)
re-creates exactly how it spells a word. Checked against what the model emitted for every decoded sentence."""
from common import *  # noqa: F401,F403
import luke_stt as S

S._load()
rec = S._REC["rec"]
d = S.model_folder()
ID = {}
for line in (d / "tokens.txt").read_text(encoding="utf-8").splitlines():
    if line.strip():
        p, i = line.rsplit(" ", 1)
        ID[p] = int(i)


def bpe(word):
    parts = list("▁" + word)
    if any(c not in ID for c in parts):
        return None
    while True:
        best = None
        for k in range(len(parts) - 1):
            m = parts[k] + parts[k + 1]
            if m in ID and (best is None or ID[m] < ID[best[1]]):
                best = (k, m)
        if not best:
            return parts
        k, m = best
        parts[k:k + 2] = [m]


ok = bad = 0
seen = set()
names = board_names()
for kind, text, n, v, cond, x in items(names):
    if cond != "clean" or (text, v) in seen:
        continue
    seen.add((text, v))
    s = rec.create_stream()
    s.accept_waveform(16000, x)
    rec.decode_stream(s)
    toks = ["▁" + t[1:] if t.startswith(" ") else t for t in s.result.tokens]
    # split the emitted pieces into words at the ▁ marks; punctuation pieces stand alone
    words, cur = [], []
    for t in toks:
        if t.startswith("▁") and cur:
            words.append(cur); cur = []
        cur.append(t)
    if cur:
        words.append(cur)
    for w in words:
        body = [t for t in w if re.search(r"[A-Za-z']", t)]
        if not body or not body[0].startswith("▁") or len(body) != len(w):
            continue
        word = "".join(body)[1:]
        mine = bpe(word)
        if mine == body:
            ok += 1
        else:
            bad += 1
            print("differs:", word, "model:", " ".join(body), "| bpe:", " ".join(mine or ["-"]), "| greedy:", S.pieces(word))
print(f"BPE re-creates the model's spelling for {ok} of {ok + bad} words")
