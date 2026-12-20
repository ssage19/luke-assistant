"""Android (2026-12-19): small fixes after patch_rest.py (Settings' More as a block, Speak replies' switch, an import)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from patchlib import Patch  # noqa: E402

UI = os.path.join(HERE, "..", "..", "android", "app", "src", "main", "java", "app", "luke", "phone", "ui")
p = Patch(os.path.join(UI, "Screens.kt"))
p.rep("""                vm.setVoice(if (on) VoiceOut.entries.firstOrNull { it != VoiceOut.OFF && it.name.contains("LUKE") } ?: VoiceOut.entries.last() else VoiceOut.OFF)""",
      """                vm.setVoice(if (on) VoiceOut.LUKE else VoiceOut.OFF)      // the phone voice stays a choice under More""")
p.rep("""        if (!more) return@Column
""", """        if (more) {
""")
p.rep("""        Text("Luke phone ${BuildConfig.VERSION_NAME} · Icons: Lucide (ISC), see assets/licenses", style = T.footnote, color = C.label2,
            modifier = Modifier.padding(start = 4.dp))
    }
}""", """        Text("Luke phone ${BuildConfig.VERSION_NAME} · Icons: Lucide (ISC), see assets/licenses", style = T.footnote, color = C.label2,
            modifier = Modifier.padding(start = 4.dp))
        }
    }
}""")
p.save()
s = Patch(os.path.join(UI, "SessionScreens.kt"))
s.rep("""import androidx.compose.ui.draw.clip
""", """import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
""")
s.save()
print("fixed")
