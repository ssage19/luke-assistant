"""Offline build: base.html + work\\theme.css -> work\\themed.html, then the script patches.
Also work\\themed-forced.html: every :hover / :focus-visible rule also answers to the classes .fh / .ff
(the stub states "forced" and "forced-settings" put those classes on one control of each kind).
    python build.py"""
import subprocess, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import patches
BASE = Path(r"D:\LUKE\eval\theme_build\base")
WORK = HERE / "work"
NL = "\n"


def build(css_path, out):
    subprocess.run([sys.executable, str(BASE / "build_theme.py"), str(css_path), "-o", str(out)], check=True)
    out.write_text(patches.apply(out.read_text(encoding="utf-8")), encoding="utf-8", newline=NL)
    print("patched", out)


build(WORK / "theme.css", WORK / "themed.html")
css = (WORK / "theme.css").read_text(encoding="utf-8")
(WORK / "theme-forced.css").write_text(css.replace(":hover", ".fh").replace(":focus-visible", ".ff"), encoding="utf-8", newline=NL)
build(WORK / "theme-forced.css", WORK / "themed-forced.html")
