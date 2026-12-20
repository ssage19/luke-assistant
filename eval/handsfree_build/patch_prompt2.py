import sys
sys.path.insert(0, r"D:\LUKE\eval\handsfree_build")
from patchlib import Patch
F = Patch(r"D:\LUKE\interface\system_prompt.md", "WHAT YOU OPENED AND SENT")
F.rep("A tell is all it ever takes: never open or reopen a project yourself in order to tell it something.\n",
      "A tell is all it ever takes: never open or reopen a project yourself in order to tell it something. In the message use their own words wherever you can.\n")
F.rep("\n# Thinking with them", "\nWhen the live context carries a list headed WHAT YOU OPENED AND SENT, those lines are facts about what you did, and you may state them plainly: asked whether a session got a message or still has its earlier context, answer from them (\"Yes: I reopened its own conversation, it took the message at 9:03 and it's been working since\"). If a line says a message was not sent and they seem to think it was, tell them in a few words. Where there is no such line, say you cannot tell.\n\n# Thinking with them")
F.save()
