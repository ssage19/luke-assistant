"""Install the CUT / RULE theme into the live page.
- replaces only the contents of the page's one <style> block with work\\theme.css (minus its @font-face rules)
- applies patches.SCRIPT_PATCHES to the page script
- copies the IBM Plex Sans fonts and adds their @font-face rules to ui\\fonts\\fonts.css
    python install.py"""
import sys as _retired; _retired.exit("Retired 2026-12-16: Luke's page is built from interface\\ui\\src by interface\\ui\\build_page.py; the stylesheet is src\\css\\*.css. Kept as history only.")  # noqa: E702
import re, shutil, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import patches
UI = Path(r"D:\LUKE\interface\ui")
page_p, fonts_css = UI / "index.html", UI / "fonts" / "fonts.css"
NL = "\n"

css = (HERE / "work" / "theme.css").read_text(encoding="utf-8")
faces = re.findall(r"@font-face\{[^}]*\}", css)
assert len(faces) == 4, faces
for f in faces:
    css = css.replace(f + NL, "")
assert "@font-face" not in css

page = page_p.read_text(encoding="utf-8")
blocks = list(re.finditer(r"<style>.*?</style>", page, flags=re.S))
assert len(blocks) == 1, len(blocks)
m = blocks[0]
page = page[:m.start()] + "<style>" + NL + css.strip(NL) + NL + "</style>" + page[m.end():]
if "draw._k=idleKey" not in page:          # a re-run only refreshes the stylesheet
    page = patches.apply(page)
page_p.write_text(page, encoding="utf-8", newline=NL)

src = HERE / "work" / "fonts"
for f in src.iterdir():
    name = "IBMPlexSans-LICENSE.txt" if f.name == "LICENSE.txt" else f.name
    shutil.copy2(f, UI / "fonts" / name)
fc = fonts_css.read_text(encoding="utf-8")
if "IBM Plex Sans'" not in fc:
    add = "/* IBM Plex Sans (SIL OFL 1.1, IBMPlexSans-LICENSE.txt): body text of the CUT / RULE theme */" + NL
    add += NL.join(f.replace("url('fonts/", "url('/fonts/") for f in faces) + NL
    fonts_css.write_text(fc.rstrip(NL) + NL + add, encoding="utf-8", newline=NL)
print("installed:", len(css), "bytes of CSS;", len(patches.SCRIPT_PATCHES), "script patches")
