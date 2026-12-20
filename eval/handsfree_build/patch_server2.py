import sys
sys.path.insert(0, r"D:\LUKE\eval\handsfree_build")
from patchlib import Patch

G = Patch(r"D:\LUKE\interface\luke_server.py", "no folder was named")
G.rep('''    the caller has an answer for the conversation that asked, so a folder with nothing to reopen is refused.
    """
    try:''', '''    the caller has an answer for the conversation that asked, so a folder with nothing to reopen is refused.
    """
    if not isinstance(folder, str) or not folder.strip() or not Path(folder.strip()).is_absolute():
        return False, "no folder was named"          # an empty name would otherwise mean the server's own folder
    try:''')
G.save()
