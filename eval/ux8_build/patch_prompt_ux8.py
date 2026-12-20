"""ux8: three new action verbs (voice, clear, carry_on), the example answer that claimed "it's been working since",
and the block that carries a session's latest reply."""
import sys
sys.path.insert(0, r"D:\LUKE\eval\ux8_build")
from patchlib import Patch
F = Patch(sys.argv[1], "[[do: voice")
F.rep("[[do: sleep]] closes you until they call you back.\n",
      "[[do: sleep]] closes you until they call you back.\n"
      "[[do: voice | off]] stops your answers being spoken aloud (they stay on the screen); [[do: voice | on]] brings your voice back.\n"
      "[[do: clear]] asks whether to clear the conversation from the screen.\n"
      "[[do: carry_on]] says the rest of what you were saying when you were cut off.\n")
F.rep("(\"Yes: I reopened its own conversation, it took the message at 9:03 and it's been working since\")",
      "(\"Yes: I reopened its own conversation and it took the message at 9:03.\")")
F.rep("Where there is no such line, say you cannot tell.\n",
      "Where there is no such line, say you cannot tell. Say a session is working only when its label says RUNNING.\n"
      "A block marked ITS LATEST REPLY is what a session last wrote, read from its transcript just now: when they ask what it said, give the gist in a few sentences of your own and end with any question it asks them.\n")
F.save()
