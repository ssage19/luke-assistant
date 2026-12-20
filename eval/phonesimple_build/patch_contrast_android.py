"""eval/redesign_build/contrast_android.py (2026-12-19): the message style's pairs and the Away chip."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from patchlib import Patch  # noqa: E402

p = Patch(os.path.join(HERE, "..", "redesign_build", "contrast_android.py"))
p.rep("""            ("purpleText on bg2 (state word, speaking)", "purpleText", T["bg2"]), ("white on a wordmark tile", "#ffffff", "#0d2f63"),
        ]""", """            ("purpleText on bg2 (state word, speaking)", "purpleText", T["bg2"]), ("white on a wordmark tile", "#ffffff", "#0d2f63"),
            # the PC's message style and the simpler header (2026-12-19)
            ("label in your bubble (accent tint over bg)", "label", over(T["bubble"], T["bg"])),
            ("label2 over your bubble (time) on bg", "label2", T["bg"]),
            ("LUKE label (accentText) on bg", "accentText", T["bg"]),
            ("updates row: label on fill2 over bg", "label", over(T["fill2"], T["bg"])),
            ("updates row: Show (accentText) on fill2 over bg", "accentText", over(T["fill2"], T["bg"])),
            ("n more waiting (accentText) on fill2 over bg", "accentText", over(T["fill2"], T["bg"])),
            ("Away chip (orangeText) on its tint over bg2", "orangeText", over(T["away"], T["bg2"])),
        ]""")
p.rep("""            ("tile edge on bg2", "#2f6ab8", T["bg2"]),
        ]""", """            ("tile edge on bg2", "#2f6ab8", T["bg2"]),
            ("Luke's rail, top (accent) on bg", "accent", T["bg"]), ("Luke's rail, bottom (75 % core) on bg", "railEnd", T["bg"]),
        ]""")
p.rep("""             core="#0a8fa3", coreText="#087a8b", listen="#b86e00")
DARK""", """             core="#0a8fa3", coreText="#087a8b", listen="#b86e00",
             bubble=((0, 122, 255), .10), away=((255, 149, 0), .10), railEnd="#088aba")
DARK""")
p.rep("""            core="#45e0f5", coreText="#45e0f5", listen="#ff9f0a")
""", """            core="#45e0f5", coreText="#45e0f5", listen="#ff9f0a",
            bubble=((10, 132, 255), .20), away=((255, 159, 10), .18), railEnd="#36c9f7")
""")
p.save()
print("contrast_android patched")
