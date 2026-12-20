"""luke_tune.py: a name the page accepts ("Wook", "Look" as the first word) is not a word error; the engine is changed
only on a clear margin (5 words and 8 points)."""
from pathlib import Path

P = Path(r"D:\LUKE\interface\luke_tune.py")
s = P.read_bytes().decode("utf-8")


def rep(old, new, count=1):
    global s
    assert s.count(old) == count, (old[:70], s.count(old))
    s = s.replace(old, new)


rep('''def name_first(text):''', '''def heard_words(text):
    """norm() of what a recogniser wrote, with a first word the page takes for his name ("Wook", "Look") written as the name."""
    w = norm(text)
    k = 1 if w[:1] == ["hey"] else 0
    if len(w) > k and w[k] in WAKE:
        w[k] = "luke"
    return w


def name_first(text):''')
rep("a, b = edits(norm(r[\"text\"]), norm(text))", "a, b = edits(norm(r[\"text\"]), heard_words(text))", 2)
rep('''            if (o["wer"] + 0.05 <= c["wer"] and c["errors"] - o["errors"] >= 3 and o["name_kept"] >= c["name_kept"]''',
    '''            # a dozen read lines are thin evidence for changing the engine: it takes a clear margin (5 words and 8 points)
            if (o["wer"] + 0.08 <= c["wer"] and c["errors"] - o["errors"] >= 5 and o["name_kept"] >= c["name_kept"]''')
P.write_bytes(s.encode("utf-8"))
print("ok")
