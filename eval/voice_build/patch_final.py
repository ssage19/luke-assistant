"""Last small changes. Page: "restore listening defaults" has its own line under the Settings row. luke_tune.py: when the
bar is what changes, the lead-in line no longer says the start is still cut."""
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


patch(r"D:\LUKE\interface\ui\index.html", [
    ('''<span id="tuneState">two minutes · stays on this PC</span><span class="tunedef" id="tuneDef" style="display:none">restore listening defaults</span></div></div>''',
     '''<span id="tuneState">two minutes · stays on this PC</span></div><div class="tunedef" id="tuneDef" style="display:none">restore listening defaults</div></div>'''),
    ('''  .tunedef{cursor:pointer; color:var(--glow)} .tunedef:hover{text-decoration:underline}''',
     '''  .tunedef{cursor:pointer; color:var(--glow); font:400 9.5px var(--mono); letter-spacing:.1em; text-transform:uppercase; margin-top:7px} .tunedef:hover{text-decoration:underline}'''),
])
patch(r"D:\LUKE\interface\luke_tune.py", [
    ('''             "The start of what you say is kept whole: no change." if not cut_now else f"The start is cut in {cut_now} of {n} lines, and keeping more sound does not help: no change.",''',
     '''             "The start of what you say is kept whole: no change." if not cut_now
             else "Keeping more sound before the first word is not what was missing: no change." if cut_best < cut_now
             else f"The start is cut in {cut_now} of {n} lines, and keeping more sound does not help: no change.",'''),
])
print("ok")
