"""Android Screens.kt (2026-12-19): the conversation in the PC's message style (bubble, rail, hairline, folds)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from patchlib import Patch  # noqa: E402

p = Patch(os.path.join(HERE, "..", "..", "android", "app", "src", "main", "java", "app", "luke", "phone", "ui", "Screens.kt"))
p.rep("""private data class HomeRow(val key: String, val t: Double, val item: FeedItem?, val quiet: String?)
""", """private data class HomeRow(val key: String, val t: Double, val item: FeedItem?, val quiet: String?)

/** Three or more quiet lines in a row, shown as one closed row (2026-12-19). */
private data class QuietRun(val rows: List<HomeRow>)
""")
a = p.s.index('/** "You  6:36 AM" over a message; the phone icon on a line from (or to) this phone. */')
b = p.s.index('@Composable\nprivate fun LiveLine(')
p.s = p.s[:a] + '''/** "LUKE  6:36 AM" over a message, or the time alone over yours (right-aligned); the phone icon on a line from or to this phone. */
@Composable
private fun Who(who: String, color: Color, t: Double, phone: Boolean? = null, mine: Boolean = false) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        if (who.isNotBlank()) Text(if (mine) who else who.uppercase(), style = if (mine) T.caption else T.caption.copy(letterSpacing = 0.08.em), color = color)
        if (phone != null) { if (who.isNotBlank()) Spacer(Modifier.width(6.dp)); PhoneMark(to = phone) }
        if (t > 0) { Spacer(Modifier.width(8.dp)); Text(clock(t), style = T.caption.copy(fontWeight = FontWeight.Normal), color = C.label2) }
    }
}

/**
 * The PC's message style (2026-12-19, 07-messages.css). [YouBubble]: your words in a tinted bubble on the right, corners
 * 18/18/6/18. [LukeRail]: Luke's on a 3 dp rail on the left, blue into his cyan, under a small blue uppercase "LUKE".
 * [Modifier.messageRule]: a blue hairline between two messages, fading out at both ends (a faint glow in dark).
 */
@Composable
private fun YouBubble(head: @Composable () -> Unit, content: @Composable ColumnScope.() -> Unit) {
    Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.End) {
        head()
        Spacer(Modifier.height(4.dp))
        val shape = RoundedCornerShape(topStart = 18.dp, topEnd = 18.dp, bottomEnd = 6.dp, bottomStart = 18.dp)
        Box(Modifier.fillMaxWidth(0.82f), contentAlignment = Alignment.CenterEnd) {
            Column(Modifier.clip(shape).background(C.accentTint).border(1.dp, C.accent.copy(alpha = .22f), shape)
                .padding(horizontal = 14.dp, vertical = 9.dp), content = content)
        }
    }
}

@Composable
private fun LukeRail(content: @Composable ColumnScope.() -> Unit) {
    val top = C.accent
    val bottom = androidx.compose.ui.graphics.lerp(C.accent, C.core, .75f)
    Column(Modifier.fillMaxWidth().drawBehind {
        val w = 3.dp.toPx(); val inset = 3.dp.toPx()
        drawRoundRect(androidx.compose.ui.graphics.Brush.verticalGradient(listOf(top, bottom), startY = inset, endY = size.height - inset),
            topLeft = Offset(0f, inset), size = Size(w, (size.height - 2 * inset).coerceAtLeast(0f)),
            cornerRadius = androidx.compose.ui.geometry.CornerRadius(w / 1.5f))
    }.padding(start = 16.dp), content = content)
}

@Composable
private fun Modifier.messageRule(): Modifier {
    val c = C.accent.copy(alpha = .6f)
    val glow = C.dark
    return this.drawBehind {
        val y = -9.dp.toPx()
        val brush = androidx.compose.ui.graphics.Brush.horizontalGradient(0f to Color.Transparent, .18f to c, .82f to c, 1f to Color.Transparent)
        if (glow) drawRect(androidx.compose.ui.graphics.Brush.horizontalGradient(0f to Color.Transparent, .18f to c.copy(alpha = .18f),
            .82f to c.copy(alpha = .18f), 1f to Color.Transparent), topLeft = Offset(0f, y - 3.dp.toPx()), size = Size(size.width, 6.dp.toPx()))
        drawRect(brush, topLeft = Offset(0f, y), size = Size(size.width, 1.dp.toPx().coerceAtLeast(1f)))
    }
}

/** "n updates from your sessions · latest h:mm · Show": a run of quiet lines, closed until asked (2026-12-19). */
@Composable
private fun QuietFold(n: Int, t: Double, open: Boolean, toggle: () -> Unit, lines: @Composable () -> Unit) {
    val rule = C.separator
    Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Row(
            Modifier.fillMaxWidth().heightIn(min = 48.dp).clip(ControlShape).background(C.fill2)
                .clickable(role = Role.Button, onClickLabel = if (open) "Hide them" else "Show them") { toggle() }
                .semantics(mergeDescendants = true) { stateDescription = if (open) "Expanded" else "Collapsed" }
                .padding(horizontal = 12.dp, vertical = 6.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Box(Modifier.size(6.dp).clip(CircleShape).background(C.accent))
            Spacer(Modifier.width(8.dp))
            Text(Fold.foldLabel(n), style = T.footnote.copy(fontWeight = FontWeight.Medium), color = C.label)
            Spacer(Modifier.width(8.dp))
            Text(if (t > 0) "latest ${clock(t)}" else "", style = T.footnote, color = C.label2, modifier = Modifier.weight(1f), maxLines = 1)
            Text(if (open) "Hide" else "Show", style = T.footnote.copy(fontWeight = FontWeight.Medium), color = C.accentText)
        }
        if (open) Column(Modifier.fillMaxWidth().drawBehind { drawRect(rule, size = Size(1.dp.toPx(), size.height)) }.padding(start = 12.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)) { lines() }
    }
}

@Composable
private fun PendingLine(text: String, failed: Boolean, error: String) {
    Column(Modifier.fillMaxWidth().semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite }) {
        YouBubble({ Text(if (failed) "Not sent" else "Sending…", style = T.caption.copy(fontWeight = FontWeight.Normal), color = if (failed) C.redText else C.label2) }) {
            Text(text, style = T.body, color = C.label)
        }
        if (failed && error.isNotBlank()) Note(error, C.redText)
    }
}

@Composable
private fun FeedLine(it: FeedItem, vm: LukeViewModel, folded: Boolean = false, onUnfold: () -> Unit = {}, onRefold: (() -> Unit)? = null) {
    when (it.kind) {
        "you" -> Box(Modifier.semantics(mergeDescendants = true) { }) {
            YouBubble({ Who(if (it.via == "phone") "You" else "You · on the PC", C.label2, it.t, phone = if (it.via == "phone") false else null, mine = true) }) {
                Text(it.text, style = T.body, color = C.label)
            }
        }
        "luke" -> {
            val claude = it.via == "claude"
            LukeRail {
                Column(Modifier.fillMaxWidth().semantics(mergeDescendants = true) { }) {
                    Who(if (claude) "Luke · via Claude" else "Luke", if (claude) C.purpleText else C.accentText, it.t, phone = if (it.turn.isNotBlank()) true else null)
                    Spacer(Modifier.height(4.dp))
                    if (folded) {
                        // an older long reply: its first lines, fading out, and "Show all"
                        val fadeTo = C.bg
                        Box {
                            Text(it.text, style = T.body, color = C.label, maxLines = 6, overflow = TextOverflow.Clip)
                            Box(Modifier.matchParentSize().drawBehind {
                                drawRect(androidx.compose.ui.graphics.Brush.verticalGradient(.55f to Color.Transparent, 1f to fadeTo))
                            })
                        }
                    } else Text(it.text, style = T.body, color = C.label)
                }
                if (folded) LButton("Show all", Modifier.padding(top = 4.dp), Btn.TINTED, description = "Show all of Luke's reply") { onUnfold() }
                else if (onRefold != null) LButton("Show less", Modifier.padding(top = 4.dp), Btn.PLAIN) { onRefold() }
                if (it.event == "reply" && it.projectId.isNotEmpty()) LButton("Open Session", Modifier.padding(top = 6.dp), Btn.PLAIN,
                    icon = Lucide.terminal, description = "Read ${it.name}'s whole answer and reply to it") { vm.openSessionFor(it.projectId, it.name) }
            }
        }
        else -> {
            // What was done (sent, opened, finished, stalled, away…): one quiet line; long ones cut to one line with More.
            val who = when (it.event) {
                "finished" -> "Done"; "stalled" -> "Stalled"; "sent" -> "Sent to Claude"; "not_sent" -> "Not sent"
                "away" -> "Away mode"; "opened" -> "Opened"; "waiting" -> "Waiting"
                else -> it.event.replaceFirstChar { c -> c.uppercase() }.replace('_', ' ')
            }
            QuietLine("$who · ${it.text}", it.t)
        }
    }
}

''' + p.s[b:]
p.rep("""        if (l.state == "listening") Column(Modifier.semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite }) {
            Text("You", style = T.caption, color = C.label2)
            Spacer(Modifier.height(4.dp))
            Text("Heard. Sending your voice…", style = T.body, color = C.label2)
        }
        if (l.heard.isNotBlank()) Column(Modifier.fillMaxWidth()) {
            Text("You · heard", style = T.caption, color = C.label2)
            Spacer(Modifier.height(4.dp))
            Text("“${l.heard}”", style = T.body, color = C.label)
        }
        if (!textShown && l.state != "listening") {
            val err = l.state == "error"
            Column(Modifier.fillMaxWidth().semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite }) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text("Luke", style = T.caption, color = if (err) C.redText else C.accentText)""", """        if (l.state == "listening") Box(Modifier.semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite }) {
            YouBubble({ Text("You", style = T.caption, color = C.label2) }) { Text("Heard. Sending your voice…", style = T.body, color = C.label2) }
        }
        if (l.heard.isNotBlank()) YouBubble({ Text("You · heard", style = T.caption, color = C.label2) }) {
            Text("“${l.heard}”", style = T.body, color = C.label)
        }
        if (!textShown && l.state != "listening") LukeRail {
            val err = l.state == "error"
            Column(Modifier.fillMaxWidth().semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite }) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text("LUKE", style = T.caption.copy(letterSpacing = 0.08.em), color = if (err) C.redText else C.accentText)""")
p.save()
print("home patched")
