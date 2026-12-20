package app.luke.phone.ui

import android.provider.Settings
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.em
import androidx.compose.ui.unit.sp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import app.luke.phone.store.Appearance

/**
 * Tokens of docs/design.md (the Apple-style brief, 2026-12-18). Dark by default; Settings > Appearance chooses Dark,
 * System (follow the phone) or Light. `C.dark` is snapshot state, so every colour read in composition follows it.
 * Coloured *text* uses the `…Text` variants, which reach 4.5:1 on the cell and grouped backgrounds in both schemes.
 */
object C {
    var dark by mutableStateOf(false)
        internal set

    private fun p(light: Long, dark: Long) = if (this.dark) Color(dark) else Color(light)

    val bg get() = p(0xFFFFFFFF, 0xFF000000)                 // window background
    val bg2 get() = p(0xFFF2F2F7, 0xFF1C1C1E)                // secondary background, bars
    val grouped get() = p(0xFFF2F2F7, 0xFF000000)            // behind grouped lists
    val cell get() = p(0xFFFFFFFF, 0xFF1C1C1E)               // rows and cards in grouped lists
    val cell2 get() = p(0xFFF2F2F7, 0xFF2C2C2E)              // a block inside a cell (code, quotes)
    val label get() = p(0xFF000000, 0xFFFFFFFF)
    val label2 get() = p(0xBA3C3C43, 0x99EBEBF5)             // rgba(60,60,67,.73) / rgba(235,235,245,.6)
    val label3 get() = p(0x4D3C3C43, 0x4DEBEBF5)             // disabled only, never text that must be read
    val placeholder get() = p(0xC23C3C43, 0x99EBEBF5)
    val separator get() = p(0x4A3C3C43, 0x99545458)
    val fill get() = p(0x33787880, 0x5C787880)
    val fill2 get() = p(0x1F787880, 0x3D787880)
    /** The voice line's own cyan: the line, the core emblem, the wordmark's cap line, the selected tab, row indicators. */
    val core get() = p(0xFF0A8FA3, 0xFF45E0F5)               // graphics: >= 3:1 (light 3.84 on white, 3.44 on grouped)
    /** Cyan as text (the selected tab's word): light 4.74:1 on the bar, 5.04 on white; dark the core itself. */
    val coreText get() = p(0xFF087A8B, 0xFF45E0F5)
    /** The line's amber while the microphone records (the user's move). */
    val listen get() = p(0xFFB86E00, 0xFFFF9F0A)
    /** The wordmark's tiles: deep blue in both schemes, with a lighter edge. */
    val tile get() = Color(0xFF0D2F63)
    val tileEdge get() = Color(0xFF2F6AB8)
    val accent get() = p(0xFF007AFF, 0xFF0A84FF)             // focus, the voice line, icons, selection
    val accentFill get() = p(0xFF0071EC, 0xFF0974DF)         // prominent button (white text)
    val accentText get() = p(0xFF0062CE, 0xFF3F9EFF)         // blue text and links
    /** Your messages' bubble (2026-12-19, the PC's message style): the accent at 10 % light, 20 % dark. */
    val accentTint get() = if (dark) Color(0x330A84FF) else Color(0x1A007AFF)
    val green get() = p(0xFF34C759, 0xFF30D158)
    val greenText get() = p(0xFF1F7A35, 0xFF30D158)
    val orange get() = p(0xFFFF9500, 0xFFFF9F0A)
    val orangeText get() = p(0xFFA15C00, 0xFFFF9F0A)
    val red get() = p(0xFFFF3B30, 0xFFFF453A)
    val redText get() = p(0xFFC4170C, 0xFFFF453A)
    val purple get() = p(0xFFAF52DE, 0xFFBF5AF2)
    val purpleText get() = p(0xFF8A2FB6, 0xFFBF5AF2)
    /** Fill of a tinted button: the system fill in light; in dark the accent at 12 %, which keeps blue text above 4.5:1. */
    val tint get() = if (dark) Color(0x1F0A84FF) else Color(0x1F787880)
    val switchOff get() = p(0xFFE9E9EB, 0xFF39393D)
    val scrim get() = Color.Black.copy(alpha = if (dark) .45f else .38f)

    /** A soft wash of a status colour behind a card that needs you (text on it stays `label`). */
    fun wash(c: Color) = c.copy(alpha = if (dark) .09f else .10f)      // dark: .09 keeps red text on a red wash at 4.5:1
}

/** System type (the platform's Roboto) at the brief's scale. Monospace only for commands, paths and exact words. */
object T {
    private val sans = FontFamily.Default
    val largeTitle = TextStyle(fontFamily = sans, fontWeight = FontWeight.Bold, fontSize = 34.sp, lineHeight = 41.sp, letterSpacing = (-0.01).em)
    val title2 = TextStyle(fontFamily = sans, fontWeight = FontWeight.Bold, fontSize = 22.sp, lineHeight = 28.sp)
    val title3 = TextStyle(fontFamily = sans, fontWeight = FontWeight.SemiBold, fontSize = 20.sp, lineHeight = 25.sp)
    val headline = TextStyle(fontFamily = sans, fontWeight = FontWeight.SemiBold, fontSize = 17.sp, lineHeight = 22.sp)
    val body = TextStyle(fontFamily = sans, fontSize = 17.sp, lineHeight = 22.sp)
    val subhead = TextStyle(fontFamily = sans, fontSize = 15.sp, lineHeight = 20.sp)
    val footnote = TextStyle(fontFamily = sans, fontSize = 13.sp, lineHeight = 18.sp)
    val caption = TextStyle(fontFamily = sans, fontWeight = FontWeight.Medium, fontSize = 12.sp, lineHeight = 16.sp)
    val button = TextStyle(fontFamily = sans, fontWeight = FontWeight.SemiBold, fontSize = 17.sp, lineHeight = 22.sp)
    val mono = TextStyle(fontFamily = FontFamily.Monospace, fontSize = 15.sp, lineHeight = 20.sp)
    val monoSmall = TextStyle(fontFamily = FontFamily.Monospace, fontSize = 13.sp, lineHeight = 18.sp)
}

/**
 * Motion is off when the phone's animator duration scale is 0 ("Remove animations"): state then changes at once and
 * the words carry it. Read at start and every time the app comes back to the screen.
 */
object Motion {
    var reduced by mutableStateOf(false)
        internal set
    const val FAST = 150
    const val PULSE = 200
    const val ICON = 180
    const val REVEAL = 250
    const val SHEET = 350
}

/** The chosen appearance (Settings > Appearance); MainActivity reads it from the store before the first frame. */
object Look {
    var mode by mutableStateOf(Appearance.DARK)
    fun dark(systemDark: Boolean) = when (mode) { Appearance.DARK -> true; Appearance.LIGHT -> false; Appearance.SYSTEM -> systemDark }
}

@Composable
fun LukeTheme(content: @Composable () -> Unit) {
    val dark = Look.dark(isSystemInDarkTheme())
    // MainActivity sets C.dark before the first frame; this keeps it in step when the choice or the phone changes.
    SideEffect { if (C.dark != dark) C.dark = dark }
    val ctx = LocalContext.current
    val owner = LocalLifecycleOwner.current
    DisposableEffect(owner) {
        fun read() {
            Motion.reduced = runCatching { Settings.Global.getFloat(ctx.contentResolver, Settings.Global.ANIMATOR_DURATION_SCALE, 1f) }
                .getOrDefault(1f) == 0f
        }
        read()
        val obs = LifecycleEventObserver { _, e -> if (e == Lifecycle.Event.ON_RESUME) read() }
        owner.lifecycle.addObserver(obs)
        onDispose { owner.lifecycle.removeObserver(obs) }
    }
    val scheme = if (dark) darkColorScheme(
        primary = C.accentFill, onPrimary = Color.White, secondary = C.orange, tertiary = C.purple,
        background = C.bg, onBackground = C.label, surface = C.cell, onSurface = C.label,
        surfaceVariant = C.bg2, onSurfaceVariant = C.label2, error = C.red, outline = C.separator, outlineVariant = C.separator,
    ) else lightColorScheme(
        primary = C.accentFill, onPrimary = Color.White, secondary = C.orange, tertiary = C.purple,
        background = C.bg, onBackground = C.label, surface = C.cell, onSurface = C.label,
        surfaceVariant = C.bg2, onSurfaceVariant = C.label2, error = C.red, outline = C.separator, outlineVariant = C.separator,
    )
    MaterialTheme(
        colorScheme = scheme,
        typography = MaterialTheme.typography.copy(bodyLarge = T.body, bodyMedium = T.subhead, labelLarge = T.button),
        content = content,
    )
}
