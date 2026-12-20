"""Acceptance check, 2026-12-14: "Luke, brief me" came back from the recogniser as "breathe me" / "breeze me" for 3 of 8
stock-voice clips said over his voice, and was then sent to the model as a question. Both spellings now start the briefing."""
import sys as _retired; _retired.exit("Retired 2026-12-16: Luke's page is built from interface\\ui\\src by interface\\ui\\build_page.py. This patch script is kept as history only.")  # noqa: E702
import io
p = r"D:\LUKE\interface\ui\index.html"
s = io.open(p, encoding="utf-8", newline="").read()
old = "const BRIEF_RE=/^(?:please\\s+)?(?:brief me|"
assert s.count(old) == 1, s.count(old)
s = s.replace(old, "const BRIEF_RE=/^(?:please\\s+)?(?:(?:brief|breathe|breeze) me|")      # the last two are how the recogniser has written "brief me"
io.open(p, "w", encoding="utf-8", newline="").write(s)
print("patched")
