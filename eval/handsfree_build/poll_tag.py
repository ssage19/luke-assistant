"""Waits for a channel in the scratch folder to link and prints its tag and conversation."""
import os
import sys
import time

sys.path.insert(0, r"D:\LUKE\eval\handsfree_build")
from luke_http import get, in_scratch  # noqa: E402

end = time.time() + 70
while time.time() < end:
    rows = [(c["name"], c["tag"], c["session"][:8]) for c in get("/channels")["channels"] if in_scratch(c["cwd"] + os.sep)]
    if rows:
        print(rows)
        break
    time.sleep(1.5)
else:
    print("never linked")
