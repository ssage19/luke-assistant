"""Put a theme's stylesheet into the offline page.

    python build_theme.py path\\to\\theme.css                 # writes themed.html beside theme.css
    python build_theme.py path\\to\\theme.css -o out.html     # or wherever you say
    python build_theme.py theme.css --base other_base.html

Everything between <!-- THEME START --> and <!-- THEME END --> in base.html is replaced by
<style> + theme.css + </style>. Nothing else in the page is touched, except that the link to
fonts/fonts.css is re-pointed so it still reaches base\\fonts from wherever the output is written.
URLs inside theme.css (your own @font-face files, say) are relative to the OUTPUT html file.
"""
import argparse, os, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
START, END = "<!-- THEME START -->", "<!-- THEME END -->"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("theme")
    ap.add_argument("-o", "--out")
    ap.add_argument("--base", default=str(HERE / "base.html"))
    a = ap.parse_args()
    theme = Path(a.theme).resolve()
    out = Path(a.out).resolve() if a.out else theme.parent / "themed.html"
    base = Path(a.base).resolve()
    page, css = base.read_text(encoding="utf-8"), theme.read_text(encoding="utf-8")
    if page.count(START) != 1 or page.count(END) != 1:
        sys.exit("base.html must contain exactly one THEME START and one THEME END marker")
    if "</style" in css.lower():
        sys.exit("theme.css must be plain CSS (no <style> tags)")
    i, j = page.index(START) + len(START), page.index(END)
    page = page[:i] + "\n<style>\n" + css.strip("\n") + "\n</style>\n" + page[j:]
    rel = os.path.relpath(base.parent / "fonts" / "fonts.css", out.parent).replace("\\", "/")
    if 'href="fonts/fonts.css"' not in page:
        sys.exit("the fonts.css link was not found in the base page")
    page = page.replace('href="fonts/fonts.css"', f'href="{rel}"')
    out.write_text(page, encoding="utf-8", newline="\n")
    print(f"wrote {out} ({len(page):,} bytes); theme {len(css):,} bytes; fonts via {rel}")


if __name__ == "__main__":
    main()
