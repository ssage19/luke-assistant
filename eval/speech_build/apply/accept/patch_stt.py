"""Acceptance check, 2026-12-14: the name boost also writes over the quiet AFTER a very short phrase.
Seen through the running server: "Luke, yes." -> "Luke, yes. Luke Luke Luke Luke."; "Luke, send it." -> "Luke send it. Luke send it."
Adds a repair for those two shapes to luke_stt.text(). Fail-safe: any error gives the text as the recogniser wrote it."""
import io
p = r"D:\LUKE\interface\luke_stt.py"
s = io.open(p, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"

old_ret = "        return _REPEAT.sub(r\"\\1\", stream.result.text.strip())"
assert s.count(old_ret) == 1, s.count(old_ret)
s = s.replace(old_ret, "        return _repair(stream.result.text.strip())")

anchor = "def model_folder():"
assert s.count(anchor) == 1
new = r'''# The same boost writes over the quiet AFTER a very short phrase as well (measured 2026-12-14 through the running server,
# eval\speech_build\apply\accept\probe_double.py: "Luke, yes." came back as "Luke, yes. Luke Luke Luke Luke." and
# "Luke, send it." as "Luke send it. Luke send it."). Two repairs, both only for these exact shapes:
# a run of two or more names at the very END is dropped, and a text that is one phrase BEGINNING with the name written
# two or three times over is written once. "Thanks, Luke." and "no, no" are not touched.
_TAIL = re.compile(r"\s*(?:\bluke\b(?![\w'’\-])\W*){2,}$", re.I)
_WORDS = re.compile(r"[A-Za-z0-9'’]+")


def _repair(t):
    """The recogniser's text with the name written over leading or trailing quiet removed. Never raises."""
    try:
        out = _REPEAT.sub(r"\1", t)
        cut = _TAIL.sub("", out).rstrip(" ,;:-")
        if _WORDS.search(cut):
            out = cut
        ws = [(m.group(0).lower().replace("’", "'"), m.start()) for m in _WORDS.finditer(out)]
        for k in (3, 2):
            n = len(ws) // k
            if len(ws) % k == 0 and n >= 2 and (ws[0][0] == "luke" or (ws[0][0] == "hey" and ws[1][0] == "luke")):
                unit = [w for w, _ in ws[:n]]
                if all([w for w, _ in ws[i * n:(i + 1) * n]] == unit for i in range(1, k)):
                    out = out[:ws[n][1]].rstrip()
                    break
        return out
    except Exception as e:  # noqa: BLE001
        print("[stt] the repeated-name repair failed; the text is used as written:", type(e).__name__, e, flush=True)
        return t


'''.replace("\n", nl)
s = s.replace(anchor, new + anchor)
io.open(p, "w", encoding="utf-8", newline="").write(s)
print("patched", p)
