package app.luke.phone.ui

import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.graphics.vector.PathParser
import androidx.compose.ui.unit.dp

/**
 * Lucide icons (ISC licence, https://lucide.dev; credit in assets/licenses/Lucide-LICENSE.txt), copied from the SVG
 * sources on a 24 x 24 grid with a 2 px round stroke. Drawn with `Icon(..., tint = …)`, so the colour is the caller's.
 * Circles and rounded rectangles of the SVG are written here as the equivalent path commands.
 */
object Lucide {
    private fun circle(cx: Float, cy: Float, r: Float) = "M${cx - r},$cy a$r,$r 0 1,0 ${2 * r},0 a$r,$r 0 1,0 ${-2 * r},0"
    private fun rect(x: Float, y: Float, w: Float, h: Float, r: Float) =
        "M${x + r},$y h${w - 2 * r} a$r,$r 0 0 1 $r,$r v${h - 2 * r} a$r,$r 0 0 1 ${-r},$r h${-(w - 2 * r)} " +
            "a$r,$r 0 0 1 ${-r},${-r} v${-(h - 2 * r)} a$r,$r 0 0 1 $r,${-r} z"

    private fun icon(name: String, vararg d: String): ImageVector {
        val b = ImageVector.Builder(name, 24.dp, 24.dp, 24f, 24f)
        d.forEach {
            b.addPath(
                PathParser().parsePathString(it).toNodes(), fill = null, stroke = SolidColor(Color.Black),
                strokeLineWidth = 2f, strokeLineCap = StrokeCap.Round, strokeLineJoin = StrokeJoin.Round,
            )
        }
        return b.build()
    }

    val messageCircle by lazy {
        icon("message-circle", "M2.992 16.342a2 2 0 0 1 .094 1.167l-1.065 3.29a1 1 0 0 0 1.236 1.168l3.413-.998a2 2 0 0 1 1.099.092 10 10 0 1 0-4.777-4.719")
    }
    val layoutList by lazy {
        icon("layout-list", rect(3f, 3f, 7f, 7f, 1f), rect(3f, 14f, 7f, 7f, 1f), "M14 4h7", "M14 9h7", "M14 15h7", "M14 20h7")
    }
    val terminal by lazy { icon("square-terminal", "m7 11 2-2-2-2", "M11 13h4", rect(3f, 3f, 18f, 18f, 2f)) }
    val settings by lazy {
        icon("settings",
            "M9.671 4.136a2.34 2.34 0 0 1 4.659 0 2.34 2.34 0 0 0 3.319 1.915 2.34 2.34 0 0 1 2.33 4.033 2.34 2.34 0 0 0 0 3.831 " +
                "2.34 2.34 0 0 1-2.33 4.033 2.34 2.34 0 0 0-3.319 1.915 2.34 2.34 0 0 1-4.659 0 2.34 2.34 0 0 0-3.32-1.915 2.34 2.34 0 0 1" +
                "-2.33-4.033 2.34 2.34 0 0 0 0-3.831A2.34 2.34 0 0 1 6.35 6.051a2.34 2.34 0 0 0 3.319-1.915",
            circle(12f, 12f, 3f))
    }
    val mic by lazy { icon("mic", "M12 19v3", "M19 10v2a7 7 0 0 1-14 0v-2", rect(9f, 2f, 6f, 13f, 3f)) }
    val square by lazy { icon("square", rect(3f, 3f, 18f, 18f, 2f)) }
    val arrowUp by lazy { icon("arrow-up", "m5 12 7-7 7 7", "M12 19V5") }
    val chevronRight by lazy { icon("chevron-right", "m9 18 6-6-6-6") }
    val chevronDown by lazy { icon("chevron-down", "m6 9 6 6 6-6") }
    val chevronLeft by lazy { icon("chevron-left", "m15 18-6-6 6-6") }
    val plus by lazy { icon("plus", "M5 12h14", "M12 5v14") }
    val paperclip by lazy {
        icon("paperclip", "m16 6-8.414 8.586a2 2 0 0 0 2.829 2.829l8.414-8.586a4 4 0 1 0-5.657-5.657l-8.379 8.551a6 6 0 1 0 8.485 8.485l8.379-8.551")
    }
    val image by lazy { icon("image", rect(3f, 3f, 18f, 18f, 2f), circle(9f, 9f, 2f), "m21 15-3.086-3.086a2 2 0 0 0-2.828 0L6 21") }
    val camera by lazy { icon("camera", "M14.5 4h-5L7 7H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-3l-2.5-3z", circle(12f, 13f, 3f)) }
    val x by lazy { icon("x", "M18 6 6 18", "m6 6 12 12") }
    val ellipsis by lazy { icon("ellipsis", circle(12f, 12f, 1f), circle(19f, 12f, 1f), circle(5f, 12f, 1f)) }
    val lock by lazy { icon("lock", rect(3f, 11f, 18f, 11f, 2f), "M7 11V7a5 5 0 0 1 10 0v4") }
    val refresh by lazy {
        icon("refresh-cw", "M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8", "M21 3v5h-5",
            "M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16", "M8 16H3v5")
    }
    val check by lazy { icon("check", "M20 6 9 17l-5-5") }
    val power by lazy { icon("power", "M12 2v10", "M18.4 6.6a9 9 0 1 1-12.77.04") }
    val volume by lazy {
        icon("volume-2",
            "M11 4.702a.705.705 0 0 0-1.203-.498L6.413 7.587A1.4 1.4 0 0 1 5.416 8H3a1 1 0 0 0-1 1v6a1 1 0 0 0 1 1h2.416a1.4 1.4 0 0 1 .997.413l3.383 3.384A.705.705 0 0 0 11 19.298z",
            "M16 9a5 5 0 0 1 0 6", "M19.364 18.364a9 9 0 0 0 0-12.728")
    }
    val calendarDays by lazy {
        icon("calendar-days", "M8 2v4", "M16 2v4", rect(3f, 4f, 18f, 18f, 2f), "M3 10h18", "M8 14h.01", "M12 14h.01", "M16 14h.01",
            "M8 18h.01", "M12 18h.01", "M16 18h.01")
    }
    val monitorUp by lazy { icon("monitor-up", "m9 10 3-3 3 3", "M12 13V7", rect(2f, 3f, 20f, 14f, 2f), "M12 17v4", "M8 21h8") }
    val smartphone by lazy { icon("smartphone", rect(5f, 2f, 14f, 20f, 2f), "M12 18h.01") }
    private const val FOLDER =
        "M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z"
    val folder by lazy { icon("folder", FOLDER) }
    val folderPlus by lazy { icon("folder-plus", "M12 10v6", "M9 13h6", FOLDER) }
    val gitCompare by lazy {
        icon("git-compare", circle(18f, 18f, 3f), circle(6f, 6f, 3f), "M13 6h3a2 2 0 0 1 2 2v7", "M11 18H8a2 2 0 0 1-2-2V9")
    }
}
