"""Rebuild base.html from Luke's live page. The live page is only READ, never written.

    python make_base.py                 # reads D:\\LUKE\\interface\\ui\\index.html
    python make_base.py --src some.html # or any other copy of the page

What it changes, and nothing else:
  1. stub.js is put first in <head> (right after the charset line), inline, so the page is one file.
  2. The page's own <style> block is wrapped in <!-- THEME START --> ... <!-- THEME END -->.
  3. href="/fonts/fonts.css" becomes href="fonts/fonts.css" (a file:// page has no server root), and
     fonts/fonts.css next to this script is rewritten with relative URLs.
  4. The <link rel="icon" href="/luke.ico"> line is dropped (the data: icon after it stays).
It also writes current.css: the live stylesheet as it is now, as a starting point for a theme.
"""
import argparse, re, shutil, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIVE = Path(r"D:\LUKE\interface\ui\index.html")
START, END = "<!-- THEME START -->", "<!-- THEME END -->"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=str(LIVE))
    ap.add_argument("--out", default=str(HERE / "base.html"))
    a = ap.parse_args()
    src = Path(a.src)
    page = src.read_text(encoding="utf-8")
    stub = (HERE / "stub.js").read_text(encoding="utf-8")
    if "</script" in stub.lower():
        sys.exit("stub.js must not contain a closing script tag")

    styles = list(re.finditer(r"<style>.*?</style>", page, flags=re.S))
    if len(styles) != 1:
        sys.exit(f"expected exactly one <style> block in the page, found {len(styles)}")
    m = styles[0]
    css = m.group(0)[len("<style>"):-len("</style>")]
    page = page[:m.start()] + START + "\n" + m.group(0) + "\n" + END + page[m.end():]

    page, n = re.subn(r'<link rel="icon" href="/luke\.ico">\s*\n', "", page)
    page, k = re.subn(r'href="/fonts/fonts\.css"', 'href="fonts/fonts.css"', page)
    if k != 1:
        sys.exit("the fonts.css link was not found as expected")
    left = re.findall(r'(?:src|href)="/[^"/][^"]*"', page)
    if left:
        print("warning: absolute paths left in the markup:", left)

    head = re.search(r"<meta charset=[^>]*>\s*\n", page)
    if not head:
        sys.exit("no charset line to put the stub after")
    tag = '<script id="luke-theme-stub">\n' + stub + "\n</script>\n"
    page = page[:head.end()] + tag + page[head.end():]

    Path(a.out).write_text(page, encoding="utf-8", newline="\n")
    (HERE / "current.css").write_text(css.strip("\n") + "\n", encoding="utf-8", newline="\n")

    # fonts: copy what the live page ships (once), and make the @font-face URLs relative
    live_fonts, fonts = src.parent / "fonts", HERE / "fonts"
    if live_fonts.is_dir():
        fonts.mkdir(exist_ok=True)
        for f in live_fonts.iterdir():
            if f.is_file() and not (fonts / f.name).exists():
                shutil.copy2(f, fonts / f.name)
        fc = (live_fonts / "fonts.css").read_text(encoding="utf-8")
        (fonts / "fonts.css").write_text(fc.replace("url('/fonts/", "url('"), encoding="utf-8", newline="\n")
    print(f"wrote {a.out} ({len(page):,} bytes) from {src}; style block {len(css):,} bytes -> current.css")


if __name__ == "__main__":
    main()
