"""Second step of the trailing-quiet repair: a short phrase written two or three times over, with "to" or the name
written between the copies ("send it to send it send it", "Luke send it. Luke send it to Luke Luke Luke send it",
"Luke No. Luke Luke Luke. Luke No."), is written once. Replaces the k-fold test added by patch_stt.py."""
import io
p = r"D:\LUKE\interface\luke_stt.py"
s = io.open(p, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"
a = s.index("        ws = [(m.group(0).lower()")
b = s.index("        return out", a)
new = r'''        ws = [(m.group(0).lower().replace("’", "'"), m.start(), m.end()) for m in _WORDS.finditer(out)]
        lead = 2 if len(ws) > 2 and ws[0][0] == "hey" and ws[1][0] == "luke" else 1 if len(ws) > 1 and ws[0][0] == "luke" else 0
        body = [w for w, _, _ in ws[lead:]]
        for n in range(1 if lead else 2, 5):                # the phrase: one word only after his name, else two to four
            unit, i, copies, to = body[:n], n, 1, False
            if len(unit) < n or "luke" in unit or len(body) < 2 * n:
                continue
            while i < len(body):
                j = i
                while j < len(body) and body[j] in ("to", "luke") and body[j:j + n] != unit:
                    to = to or body[j] == "to"
                    j += 1
                if body[j:j + n] != unit:
                    break
                i, copies = j + n, copies + 1
            if i == len(body) and 2 <= copies <= 4 and not (n == 1 and to):
                end = ws[lead + n - 1][2]
                out = out[:end] + ("." if out[end:end + 1] in ".!?" or out.rstrip()[-1:] in ".!?" else "")
                break
'''.replace("\n", nl)
s = s[:a] + new + s[b:]
io.open(p, "w", encoding="utf-8", newline="").write(s)
print("patched")
