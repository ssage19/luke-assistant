"""closewin.py <pid>: closes a window this test opened, by process id, only if it runs in ux8_build\scratch."""
import os, sys, psutil
SCR = os.path.normcase(r"D:\LUKE\eval\ux8_build\scratch")
p = psutil.Process(int(sys.argv[1]))
if not os.path.normcase(p.cwd()).startswith(SCR): sys.exit("refused: " + p.cwd())
for c in p.children(recursive=True): c.kill()
p.kill(); print("closed", p.pid)
