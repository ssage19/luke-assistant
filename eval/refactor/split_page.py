"""One-time split of interface\\ui\\index.html (until now built by 14 stacked patch scripts) into source files under
interface\\ui\\src\\: page.html (the markup, with @@CSS@@ and @@JS@@ where the joined files go), css\\NN-*.css and
js\\NN-*.js in load order. Cut by whole lines at the page's own section headings; nothing inside a line is changed.
It writes nothing unless joining the pieces gives back today's page byte for byte.
    D:\\LUKE\\interface\\server-venv\\Scripts\\python.exe split_page.py [--write]
"""
import sys
from pathlib import Path

UI = Path(r"D:\LUKE\interface\ui")
SRC = UI / "src"
data = (UI / "index.html").read_bytes()
parts = data.split(b"\n")
lines = [p + b"\n" for p in parts[:-1]] + ([parts[-1]] if parts[-1] else [])      # lines[0] is line 1; ends kept (CRLF)


def L(n):
    return lines[n - 1]


assert L(11).strip() == b"<style>" and L(898).strip() == b"</style>", "the stylesheet moved"
assert L(1056).strip() == b"<script>" and L(4319).strip() == b"</script>", "the script moved"
init = max(i for i in range(1057, 4319) if L(i).strip() == b"termInit();")         # the start-up calls at the end

CSS = [("00-theme", 12), ("01-plate", 119), ("02-frame-header", 147), ("03-conversation", 227), ("04-desk-board", 330),
       ("05-over-the-page", 449), ("06-settings", 529), ("07-widths", 595), ("08-motion", 622), ("09-sessions-pane", 632),
       ("10-palette-panels-phone", 738)]
JS = [("01-state", 1057), ("02-helpers-memory-alerts", 1085), ("03-boot", 1132), ("04-render", 1192), ("05-monitor", 1235),
      ("06-board-needs-you", 1293), ("07-project-look", 1537), ("08-model", 1556), ("09-live-context", 1591),
      ("10-files", 1644), ("11-tell", 1705), ("12-brain", 1741), ("13-open-session", 1913), ("14-sleep", 2123),
      ("15-notes", 2137), ("16-briefing-ack", 2240), ("17-speech-out", 2296), ("18-chat", 2380), ("19-commands", 2408),
      ("20-microphone", 2588), ("21-hold-talk-vocab", 2870), ("22-visualizer-input", 3041), ("23-tune-voice", 3082),
      ("24-settings", 3242), ("25-ux8", 3345), ("26-sessions-pane", 3568), ("27-palette-panels", 3881), ("28-start", 4211),
      ("29-phone", 4218), ("30-inbox", 4275), ("99-init", init)]


def cut(spec, end):
    out = {}
    for k, (name, a) in enumerate(spec):
        b = spec[k + 1][1] if k + 1 < len(spec) else end
        assert a < b, (name, a, b)
        out[name] = b"".join(lines[a - 1:b - 1])
    return out


css = cut(CSS, 898)
js = cut(JS, 4319)
eol = b"\r\n" if L(1).endswith(b"\r\n") else b"\n"
page = b"".join(lines[:11]) + b"@@CSS@@" + eol + b"".join(lines[897:1056]) + b"@@JS@@" + eol + b"".join(lines[4318:])

rebuilt = page.replace(b"@@CSS@@" + eol, b"".join(css.values()), 1).replace(b"@@JS@@" + eol, b"".join(js.values()), 1)
print("pieces:", len(css), "css,", len(js), "js; identical when joined:", rebuilt == data)
for n, b in list(css.items()) + list(js.items()):
    print(f"   {n:28} {b.count(10):5} lines {len(b) // 1024:4} KB")
if rebuilt != data:
    sys.exit("not identical: nothing written")
if "--write" in sys.argv:
    (SRC / "css").mkdir(parents=True, exist_ok=True)
    (SRC / "js").mkdir(parents=True, exist_ok=True)
    (SRC / "page.html").write_bytes(page)
    for n, b in css.items():
        (SRC / "css" / f"{n}.css").write_bytes(b)
    for n, b in js.items():
        (SRC / "js" / f"{n}.js").write_bytes(b)
    print("written to", SRC)
