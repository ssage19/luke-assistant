package app.luke.phone.ui

import androidx.compose.animation.animateContentSize
import androidx.compose.animation.core.tween
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import app.luke.phone.LukeViewModel
import app.luke.phone.cards.Answers
import app.luke.phone.cards.Fold
import app.luke.phone.cards.Kind
import androidx.compose.ui.draw.clip
import app.luke.phone.cards.LiveCard

// ============================================================================ LIVE CARDS (2026-12-18)
// What a session or a project wants from you, one card per project at the top of the Luke tab, changed in place and
// gone when the thing is over (leaving one quiet line in the conversation). The PC page's 38-cards.js, for the phone.

/** The strip of cards above the conversation; it scrolls on its own when there are many. */
@Composable
fun CardsStrip(vm: LukeViewModel) {
    val list = vm.cards
    var open by rememberSaveable { mutableStateOf(false) }
    if (list.isEmpty()) return
    // (2026-12-19) at most two cards shown whole; the rest wait behind "n more waiting"
    val n = Fold.cardsShown(list.size, open)
    // (2026-12-19) bottom = 6 dp: a gap between the strip and the conversation (with the list's fading top edge, the fix
    // for a half-scrolled line that looked tucked under "n more waiting")
    Column(Modifier.fillMaxWidth().glide().padding(start = 16.dp, end = 16.dp, top = 12.dp, bottom = 6.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        // (2026-12-19) when a card goes, the others glide up (motion 4) and the strip's height eases (3)
        Column(Modifier.fillMaxWidth().heightIn(max = 340.dp).glide().verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            list.forEachIndexed { i, c ->
                androidx.compose.runtime.key(c.key) {
                    Expand(i < n, Modifier.animatePlacement(i)) { LiveCardView(vm, c) }
                }
            }
        }
        Fold.moreLabel(list.size, open)?.let { label ->
            Box(Modifier.fillMaxWidth().heightIn(min = 48.dp).clip(GroupShape).background(C.fill2)
                .clickable(role = Role.Button) { open = !open }
                .semantics { stateDescription = if (open) "Expanded" else "Collapsed" }
                .padding(horizontal = 16.dp), contentAlignment = Alignment.CenterStart) {
                Text(label, style = T.subhead.copy(fontWeight = FontWeight.Medium), color = C.accentText)
            }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun LiveCardView(vm: LukeViewModel, c: LiveCard) {
    val done = vm.done(c)
    val reveal = remember(c.key) { Seen.fresh("card", c.key) }
    val box = vm.replies[c.key]                    // 1.3.1: kept by the view model, tied to the question it was opened on
    val edge = when { done != null -> C.purple; c.kind == Kind.USAGE -> C.red; c.kind == Kind.DONE || c.kind == Kind.REMINDER -> C.accent
        c.kind == Kind.RESULT -> C.green; else -> C.orange }
    val doneWord = when (done) { null -> ""; "done" -> "Done"; "snoozed" -> "Snoozed"; else -> "Answered" }
    var later by rememberSaveable(c.key) { mutableStateOf(false) }
    LCard(Modifier.maskReveal(reveal).pulse(done).then(if (Motion.reduced) Modifier else Modifier.animateContentSize(tween(300, easing = SheetEasing)))
        .semantics { contentDescription = (if (c.kind == Kind.REMINDER) "Reminder: " else "") + c.title + if (done != null) ", ${doneWord.lowercase()}" else "" }, wash = edge) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            // (2026-12-19) the title alone: the status word beside it ("Needs you", "Permission") said the same again
            Text(c.title + if (done != null) " · $doneWord" else "", style = T.headline, color = C.label, modifier = Modifier.weight(1f))
            if (c.dismiss) LIconButton(Lucide.x, "Dismiss", tint = C.label2, size = 48.dp) { vm.dismissCard(c) }
        }
        if (c.cmds.isNotEmpty()) {
            // the first command and the last (the one that matters is often at the end); those between behind "+n more"
            var all by rememberSaveable(c.key) { mutableStateOf(false) }
            if (all || c.cmds.size <= 2) Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                c.cmds.forEachIndexed { i, cm -> LongLine(if (c.cmds.size > 1) "${i + 1}. $cm" else cm, T.monoSmall, C.label) }
                if (c.cmds.size > 2) Box(Modifier.heightIn(min = 48.dp).clickable(role = Role.Button) { all = false }, contentAlignment = Alignment.CenterStart) {
                    Text("Less", style = T.footnote, color = C.accentText)
                }
            } else Column {
                Text("1. ${c.cmds[0]}", style = T.monoSmall, color = C.label, maxLines = 1, overflow = TextOverflow.Ellipsis)
                Box(Modifier.heightIn(min = 48.dp).clickable(role = Role.Button, onClickLabel = "Show all ${c.cmds.size} commands") { all = true }
                    .padding(end = 8.dp), contentAlignment = Alignment.CenterStart) {
                    Text("+${c.cmds.size - 2} more", style = T.footnote, color = C.accentText)
                }
                LongLine("${c.cmds.size}. ${c.cmds.last()}", T.monoSmall, C.label)
            }
        }
        if (c.text.isNotBlank()) LongLine(c.text, T.body, C.label, maxChars = 140)
        c.qs.forEachIndexed { i, q -> LongLine(if (c.qs.size > 1) "${i + 1}. $q" else q, T.body, C.label, maxChars = 140) }
        if (c.note.isNotBlank()) Note(c.note)
        val off = done != null
        val writing = box != null && !box.sending            // Send is the one filled button then, and nothing offers to open the box again
        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            if (!c.over) when (c.kind) {
                Kind.PERM -> if (c.sessionId.isNotBlank()) {
                    c.yes?.let { o -> LButton("Allow", style = Btn.FILLED, enabled = !off, description = "Allow: press ${o.n} in ${c.name}") { vm.pressCard(c, o, "allowed") } }
                    c.no?.let { o -> LButton("Deny", style = Btn.DESTRUCTIVE, enabled = !off, description = "Deny: press ${o.n} in ${c.name}") { vm.pressCard(c, o, "denied") } }
                }
                Kind.ASK, Kind.PROMPT -> if (c.sessionId.isNotBlank()) {
                    c.opts.forEachIndexed { i, o ->
                        LButton(o.label.ifBlank { "${o.n}" }, style = if (i == 0 && c.kind == Kind.ASK && !writing) Btn.FILLED else Btn.TINTED, enabled = !off,
                            description = "Answer ${c.name}: ${o.label}") { vm.pressCard(c, o, "answered “${o.label}”") }
                    }
                    if (c.free != null && !writing) LButton("Reply…", style = Btn.TINTED, enabled = !off) { vm.openReply(c) }
                }
                Kind.QUESTION -> {
                    if (c.yesNo) {
                        LButton("Yes", style = if (writing) Btn.TINTED else Btn.FILLED, enabled = !off, description = "Yes to ${c.name}") { vm.answerCard(c, "Yes.") }
                        LButton("No", style = Btn.TINTED, enabled = !off, description = "No to ${c.name}") { vm.answerCard(c, "No.") }
                    }
                    if (!writing) LButton("Reply…", style = if (c.yesNo) Btn.TINTED else Btn.FILLED, enabled = !off) { vm.openReply(c) }
                }
                Kind.REMINDER -> {
                    // 1.3: Done / Snooze 10 min / Later… (in an hour, this evening, tomorrow morning); the PC works out the time
                    LButton("Done", style = Btn.FILLED, enabled = !off, description = "Mark “${c.title}” done") { vm.pressTask(c, "done") }
                    LButton("Snooze 10 min", style = Btn.TINTED, enabled = !off, description = "Remind me again in ten minutes") { vm.pressTask(c, "snooze", minutes = 10) }
                    LButton("Later…", style = Btn.TINTED, enabled = !off, description = "Choose a later time") { later = !later }
                }
                else -> {}
            }
            if (c.open && c.sessionId.isNotBlank()) LButton(if (c.kind == Kind.RESULT) "Open Session" else "Open", style = Btn.PLAIN,
                description = "Open ${c.name}'s session") { vm.openSession(c.sessionId) }
            if (box != null && box.moved(c) && !off) LButton("Close", style = Btn.PLAIN, description = "Close your answer to ${c.name}") { vm.closeReply(c) }
            if ((c.kind == Kind.WINDOW || (c.kind == Kind.PERM && c.sessionId.isBlank())) && c.projectId.isNotBlank())
                LButton("Show", style = Btn.PLAIN, description = "Show ${c.name} in Projects") { vm.openProject(c.projectId, false) }
        }
        if (later && !off && c.kind == Kind.REMINDER) FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp),
            modifier = Modifier.semantics { contentDescription = "Remind me later" }) {
            listOf("In 1 hour" to "in 1 hour", "This evening" to "this evening", "Tomorrow morning" to "tomorrow morning").forEach { (label, w) ->
                LButton(label, style = Btn.TINTED) { later = false; vm.pressTask(c, "snooze", whenText = w) }
            }
        }
        if (box != null && !box.sending && !off) Row(verticalAlignment = Alignment.Bottom, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            fun go() = vm.sendReply(c)
            LField(box.text, { vm.editReply(c, it) }, "Your answer to ${c.name}", Modifier.weight(1f), singleLine = true, description = "Your answer to ${c.name}",
                label = "Your answer to ${c.name}",                                   // (2026-12-19) a floating label (7)
                keyboard = KeyboardOptions(imeAction = ImeAction.Send), actions = KeyboardActions(onSend = { go() }))
            LButton("Send", style = Btn.FILLED, enabled = box.text.isNotBlank() && Answers.takesWords(c)) { go() }
        }
        if (box != null && !box.sending && !off && box.noteFor(c).isNotBlank())
            Note(box.noteFor(c), modifier = Modifier.pulse(box.nudges).semantics { liveRegion = LiveRegionMode.Polite })
    }
}

/**
 * Long things shorten: one line with "…" and More / Less beside it (the PC page's setLong). Short text is shown as is.
 * [maxChars]: text longer than this (or with a line break) is cut; 0 = always one line (a command).
 */
@Composable
fun LongLine(text: String, style: TextStyle, color: Color, maxChars: Int = 0, modifier: Modifier = Modifier) {
    var open by rememberSaveable(text) { mutableStateOf(false) }
    var cut by remember(text) { mutableStateOf(false) }
    val long = maxChars == 0 || text.length > maxChars || '\n' in text
    if (!long) { Text(text, style = style, color = color, modifier = modifier); return }
    Row(modifier.fillMaxWidth().glide(), verticalAlignment = if (open) Alignment.Top else Alignment.CenterVertically) {
        Text(text, style = style, color = color, modifier = Modifier.weight(1f), maxLines = if (open) Int.MAX_VALUE else 1,
            overflow = TextOverflow.Ellipsis, onTextLayout = { if (!open) cut = it.hasVisualOverflow })
        if (cut || open) Box(
            Modifier.heightIn(min = 48.dp).clickable(role = Role.Button, onClickLabel = if (open) "Show less" else "Show all") { open = !open }
                .semantics { stateDescription = if (open) "Expanded" else "Collapsed" }.padding(horizontal = 8.dp),
            contentAlignment = Alignment.Center,
        ) { Text(if (open) "Less" else "More", style = T.footnote, color = C.accentText) }
    }
}

/** One quiet line in the conversation: what was done ("Heron Yard — allowed"), its time beside it. */
@Composable
fun QuietLine(text: String, t: Double) {
    Row(Modifier.fillMaxWidth().semantics(mergeDescendants = true) { }, verticalAlignment = Alignment.CenterVertically) {
        Box(Modifier.weight(1f)) { LongLine(text, T.footnote, C.label2, maxChars = 90) }
        if (t > 0) { Spacer(Modifier.width(8.dp)); Text(clock(t), style = T.caption.copy(fontWeight = FontWeight.Normal), color = C.label2) }
    }
}

/** The phone icon on a line that came from (or went to) this phone, as the PC page marks them. */
@Composable
fun PhoneMark(to: Boolean) {
    Icon(Lucide.smartphone, null, tint = C.label2, modifier = Modifier.size(14.dp)
        .semantics { contentDescription = if (to) "to your phone" else "from your phone" })
}

/** "Show earlier (n)" over the lines from before today. */
@Composable
fun ShowEarlier(n: Int, open: Boolean, onClick: () -> Unit) {
    Box(Modifier.fillMaxWidth(), contentAlignment = Alignment.Center) {
        LButton(if (open) "Hide earlier" else "Show earlier ($n)", style = Btn.TINTED,
            description = if (open) "Hide the earlier lines" else "Show $n earlier lines", onClick = onClick)
    }
}
