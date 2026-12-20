"""luke_tune.py: "OspreyBayModels" and "osprey bay models" are the same words; the engine sentence says so when another
engine did a little better. luke_server.py: project names are shown the way they are said ("Osprey Bay Models")."""
from pathlib import Path


def patch(path, pairs):
    p = Path(path)
    b = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in b
    s = b.replace("\r\n", "\n")
    for old, new in pairs:
        assert s.count(old) == 1, (old[:70], s.count(old))
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))


patch(r"D:\LUKE\interface\luke_tune.py", [
    ('''def heard_words(text):
    """norm() of what a recogniser wrote, with a first word the page takes for his name ("Wook", "Look") written as the name."""
    w = norm(text)
    k = 1 if w[:1] == ["hey"] else 0
    if len(w) > k and w[k] in WAKE:
        w[k] = "luke"
    return w
''', '''def heard_words(text, ref=()):
    """norm() of what a recogniser wrote, with a first word the page takes for his name ("Wook", "Look") written as the
    name, and words run together or apart the way the line has them ("OspreyBayModels" for "osprey bay models")."""
    w = norm(text)
    k = 1 if w[:1] == ["hey"] else 0
    if len(w) > k and w[k] in WAKE:
        w[k] = "luke"
    ref = list(ref)
    for n in (4, 3, 2):
        joined = {"".join(ref[i:i + n]): ref[i:i + n] for i in range(len(ref) - n + 1)}
        out, i = [], 0
        while i < len(w):
            if w[i] in joined and w[i] not in ref:                       # one word written for several
                out += joined[w[i]]
                i += 1
            elif "".join(w[i:i + n]) in ref and len(w[i:i + n]) == n and not all(x in ref for x in w[i:i + n]):   # several for one
                out.append("".join(w[i:i + n]))
                i += n
            else:
                out.append(w[i])
                i += 1
        w = out
    return w
'''),
    ('''                a, b = edits(norm(r["text"]), heard_words(text))
                tot["errors"] += a; tot["words"] += b; tot["exact"] += a == 0; tot["ms"].append(ms)''',
     '''                a, b = edits(norm(r["text"]), heard_words(text, norm(r["text"])))
                tot["errors"] += a; tot["words"] += b; tot["exact"] += a == 0; tot["ms"].append(ms)'''),
    ('''                a, b = edits(norm(r["text"]), heard_words(text))
                tot["errors"] += a; tot["words"] += b
''', '''                a, b = edits(norm(r["text"]), heard_words(text, norm(r["text"])))
                tot["errors"] += a; tot["words"] += b
'''),
    ('''            item("stt", "Voice input", cur_engine, cur_engine,
                 f"The engine I use now hears you as well as any I have ({c['errors']} of {c['words']} words wrong): no change.", others + ".")''',
     '''            ok = [e for e in engines if e in eng and e != cur_engine and not eng[e].get("error")]
            top = min(ok, key=lambda e: eng[e]["errors"]) if ok else None
            say = (f"{ENGINE_NAMES.get(top, top)} did a little better on these lines ({eng[top]['errors']} words wrong against {c['errors']}), not by enough to change engines: no change."
                   if top and eng[top]["errors"] < c["errors"] and eng[top]["name_kept"] >= c["name_kept"]
                   else f"The engine I use now hears you as well as any I have ({c['errors']} of {c['words']} words wrong): no change.")
            item("stt", "Voice input", cur_engine, cur_engine, say, others + ".")'''),
])
patch(r"D:\LUKE\interface\luke_server.py", [
    ('''        names += [pr["name"] for pr in sorted(list_projects(), key=lambda x: x["age_s"])[:12]]''',
     '''        names += [re.sub(r"([a-z0-9])([A-Z])", r"\\1 \\2", pr["name"]) for pr in sorted(list_projects(), key=lambda x: x["age_s"])[:12]]   # as it is said'''),
])
print("ok")
