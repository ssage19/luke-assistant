"""Insert the 1.3 section (section13_web.py) into eval/webapp_build/t_webapp_page.py and expect the one refused toggle."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from section13_web import SECTION  # noqa: E402

T = HERE.parent / "webapp_build" / "t_webapp_page.py"
s = T.read_text(encoding="utf-8")
if "1.3 (2026-12-21)" in s:
    raise SystemExit("already applied")
anchor = "\n    # ---------------------------------------------------------------- service worker registered for /phone/app/"
assert s.count(anchor) == 1
s = s.replace(anchor, SECTION.rstrip("\n") + "\n" + anchor, 1)
old = 'EXPECTED = ["status of 410", "status of 409", "status of 409", "status of 409"]'
assert s.count(old) == 1
s = s.replace(old, old[:-1] + ', "status of 500"]     # + a refused connection toggle (1.3)', 1)
T.write_text(s, encoding="utf-8", newline="")
print("ok")
