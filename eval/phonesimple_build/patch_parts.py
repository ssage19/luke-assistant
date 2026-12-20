"""Android Parts.kt (2026-12-19): the voice line without its tick ruler and in a thinner band; the core emblem and dot removed."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patchlib import Patch  # noqa: E402

UI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "android", "app", "src", "main", "java", "app", "luke", "phone", "ui")
p = Patch(os.path.join(UI, "Parts.kt"))
p.rep("""        // the ruler along the bottom: every 6 dp, every fifth 6 dp tall, the others 3 dp
        val base = h - 0.5.dp.toPx()
        val step = 6.dp.toPx(); var x = 0f; var k = 0
        while (x <= w) {
            drawLine(tick, Offset(x, base), Offset(x, base - (if (k % 5 == 0) 6f else 3f).dp.toPx()), 1.dp.toPx())
            x += step; k++
        }
        val mid = 11.dp.toPx()
        val room = 10.dp.toPx()
        val stroke = 2.dp.toPx()""", """        // (2026-12-19) no tick ruler any more, and a thinner band: the line alone, calm, is the signature
        val mid = h / 2f
        val room = (h / 2f - 2.dp.toPx()).coerceAtLeast(2f)
        val stroke = 1.75.dp.toPx()""")
p.rep("""    val tick = C.label2.copy(alpha = .45f)
""", "")
p.rep(""" * The signature, and the place the old HUD's character stays (docs/design.md): a 28 dp band under his name with a
 * line in its own cyan core colour over a ruler of ticks (every 6 dp, a taller one every fifth). Always gently alive:""",
      """ * The signature, and the place the old HUD's character stays (docs/design.md): a thin band (16 dp since 2026-12-19,
 * without the old tick ruler) under the logo with a line in its own cyan core colour. Always gently alive:""")
p.cut_from("/**\n * The animated core beside the wordmark", """// (2026-12-19) The animated core emblem that sat beside the logo, and the small core dot, were removed: one mark only.
// The voice line under the logo still shows thinking, listening and speaking by itself.
""")
p.save()
print("Parts.kt patched")
