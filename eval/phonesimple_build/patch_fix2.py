"""Android (2026-12-19): the Away chip's tint at 10 % in light (4.5:1 for its word); "You" over your bubble only for TalkBack,
as in the web app."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from patchlib import Patch  # noqa: E402

p = Patch(os.path.join(HERE, "..", "..", "android", "app", "src", "main", "java", "app", "luke", "phone", "ui", "Screens.kt"))
p.rep("""C.orange.copy(alpha = if (C.dark) .18f else .16f)""", """C.orange.copy(alpha = if (C.dark) .18f else .10f)""")
p.rep("""        "you" -> Box(Modifier.semantics(mergeDescendants = true) { }) {
            YouBubble({ Who(if (it.via == "phone") "You" else "You · on the PC", C.label2, it.t, phone = if (it.via == "phone") false else null, mine = true) }) {""",
      """        "you" -> Box(Modifier.semantics(mergeDescendants = true) { contentDescription = (if (it.via == "phone") "You: " else "You, on the PC: ") + it.text }) {
            YouBubble({ Who(if (it.via == "phone") "" else "on the PC", C.label2, it.t, phone = if (it.via == "phone") false else null, mine = true) }) {""")
p.save()
print("fix2")
