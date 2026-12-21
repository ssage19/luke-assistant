"""Safety net for t_live_reminders.py: at a fixed time, drop any waiting instruction naming Wren Mill, so a scheduled
tell can never fire on the trial (firing posts a kind-"luke" line to the phone feed, which the paired physical phone's
app would show as a notification). Usage: watchdog.py <epoch deadline>
"""
import json
import sys
import time

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from common_live import SCRATCH, page_key, unwhen_wren  # noqa: E402

deadline = float(sys.argv[1])
while time.time() < deadline:
    time.sleep(1)
res = {"t": time.time()}
try:
    res["dropped"] = unwhen_wren(page_key(), "watchdog: drop the Wren Mill test instruction")
except Exception as e:  # noqa: BLE001
    res["error"] = f"{type(e).__name__}: {e}"
(SCRATCH / "watchdog_result.json").write_text(json.dumps(res, default=str), encoding="utf-8")
