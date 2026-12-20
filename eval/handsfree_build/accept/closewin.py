"""closewin.py <shell pid> : closes a window THIS TEST opened (its children first), by process id only.
Refuses any process that is not running in the scratch folder."""
import os
import sys
import time

import psutil

SCRATCH = os.path.normcase(r"D:\LUKE\eval\handsfree_build\scratch")
pid = int(sys.argv[1])
try:
    p = psutil.Process(pid)
except psutil.NoSuchProcess:
    print("already gone:", pid)
    sys.exit(0)
cwd = os.path.normcase(p.cwd())
if not (cwd + os.sep).startswith(SCRATCH + os.sep):
    sys.exit(f"refused: {pid} runs in {p.cwd()}")
kids = p.children(recursive=True)
for c in kids:
    try:
        print("  closing child", c.pid, c.name())
        c.kill()
    except psutil.Error:
        pass
try:
    p.kill()
    print("closed", pid, p.name())
except psutil.Error as e:
    print("could not close", pid, e)
time.sleep(1)
print("still there:", [x.pid for x in [p] + kids if x.is_running()])
