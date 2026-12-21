package app.luke.phone.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Text
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.unit.dp
import app.luke.phone.Conn
import app.luke.phone.LukeViewModel
import app.luke.phone.api.TaskItem
import app.luke.phone.api.TodayDoc
import app.luke.phone.cards.Day
import kotlinx.coroutines.delay

// ============================================================================ TODAY (1.3, 2026-12-21)
// The day in one place, built on the PC (luke_today.py): what is next (counted down from the PC's clock), the calendar
// with its overlaps, your list, mail from people, projects that need you, what happened while you were away, results.
// A tab of its own (the second): it holds a lot, and the Luke tab stays the calm conversation the app opens on.
// Pull down to read a fresh copy (the PC rebuilds one at most every 15 s). There is no voice for arbitrary text on the
// phone, so the brief is shown ("Show Brief"), not spoken.

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun TodayScreen(vm: LukeViewModel) {
    val d = vm.today
    var now by remember { mutableLongStateOf(System.currentTimeMillis()) }
    LaunchedEffect(d) { while (true) { delay(30_000); now = System.currentTimeMillis() } }      // the countdown, twice a minute
    PullToRefreshBox(isRefreshing = vm.todayLoading && d != null, onRefresh = { vm.refreshToday(true) }, modifier = Modifier.fillMaxSize()) {
        Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp), verticalArrangement = Arrangement.spacedBy(22.dp)) {
            Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                Text("Today", style = T.largeTitle, color = C.label, modifier = Modifier.semantics { heading() })
                if (d != null && d.dayLabel.isNotBlank()) Text(d.dayLabel, style = T.subhead, color = C.label2)
            }
            when {
                d == null && vm.conn == Conn.OFFLINE -> StateCard("Today unavailable", vm.connNote.ifBlank { "Luke cannot be reached." }, Tone.BAD) {
                    LButton("Try Again", style = Btn.TINTED, icon = Lucide.refresh) { vm.refreshToday(false) }
                }
                d == null -> SkeletonRows(3, "Reading your day")
                else -> TodayBody(vm, d, now)
            }
        }
    }
}

@Composable
private fun TodayBody(vm: LukeViewModel, d: TodayDoc, now: Long) {
    var i = 0
    // the brief: shown, not spoken (the phone speaks only Luke's replies)
    if (d.brief.plain.isNotBlank()) {
        var open by rememberSaveable { mutableStateOf(false) }
        Column(Modifier.reveal("today", i++), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            LButton(if (open) "Hide Brief" else "Show Brief", style = Btn.PLAIN, description = if (open) "Hide the brief" else "Show the brief") { open = !open }
            Expand(open) {
                Text(d.brief.plain, style = T.body, color = C.label, modifier = Modifier.fillMaxWidth().clip(GroupShape).background(C.cell).padding(14.dp))
            }
        }
    }
    d.next?.let { n ->
        Group(header = "Next", modifier = Modifier.reveal("today", i++)) {
            GroupRow {
                Text(n.title, style = T.headline, color = C.label)
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(Day.hm(n), style = T.subhead, color = C.label2)
                    val left = Day.until(n, d.t, vm.todayAt, now)
                    if (left.isNotBlank()) { Spacer(Modifier.width(10.dp)); Text(left, style = T.subhead.copy(fontWeight = FontWeight.SemiBold), color = C.coreText,
                        modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite }) }
                    if (n.where.isNotBlank()) { Spacer(Modifier.width(10.dp)); Text(n.where, style = T.subhead, color = C.label2) }
                }
            }
        }
    }
    val cal = d.calendar.items
    val hasCal = d.sources.any { it.kind == "calendar" }
    if (cal.isNotEmpty() || d.calendar.errors.isNotEmpty() || hasCal) Group(header = "Calendar", modifier = Modifier.reveal("today", i++)) {
        if (cal.isEmpty() && d.calendar.errors.isEmpty()) GroupRow { Text("Nothing on the calendar today.", style = T.subhead, color = C.label2) }
        cal.forEachIndexed { k, e ->
            if (k > 0) Hairline()
            Row(Modifier.fillMaxWidth().alpha(if (e.past) .55f else 1f).padding(horizontal = 16.dp, vertical = 12.dp), verticalAlignment = Alignment.Top) {
                Text(Day.hm(e), style = T.subhead, color = C.label2, modifier = Modifier.width(96.dp))
                Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                    Text(e.title, style = T.body, color = C.label)
                    if (e.where.isNotBlank()) Text(e.where, style = T.footnote, color = C.label2)
                    val ov = Day.overlaps(e, cal)
                    if (ov.isNotEmpty()) Text("Overlaps " + ov.joinToString(", "), style = T.footnote, color = C.orangeText)
                }
                if (e.now) Text("Now", style = T.caption, color = C.greenText)
            }
        }
        d.calendar.errors.forEach { n -> Hairline(); GroupRow { Text("Couldn't read $n.", style = T.footnote, color = C.redText) } }
    }
    YourList(vm, d, Modifier.reveal("today", i++))
    val mail = d.mail
    val more = Day.mailMore(mail.counts.cc, mail.counts.fyi)
    if (mail.items.isNotEmpty() || mail.errors.isNotEmpty() || more.isNotBlank()) Group(header = "Mail", footer = more, modifier = Modifier.reveal("today", i++)) {
        if (mail.items.isEmpty() && mail.errors.isEmpty()) GroupRow { Text("Nothing from people today.", style = T.subhead, color = C.label2) }
        mail.items.forEachIndexed { k, m ->
            if (k > 0) Hairline()
            Row(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 12.dp), verticalAlignment = Alignment.Top) {
                Text(listOf(m.fromName.ifBlank { m.fromAddr }, m.subject).filter { it.isNotBlank() }.joinToString(" · "),
                    style = T.body, color = C.label, modifier = Modifier.weight(1f))
                Spacer(Modifier.width(8.dp))
                Text(m.dateHm, style = T.footnote, color = C.label2)
            }
        }
        mail.errors.forEach { n -> Hairline(); GroupRow { Text("Couldn't read $n.", style = T.footnote, color = C.redText) } }
    }
    val need = d.projects.needsYou
    if (need.isNotEmpty()) Group(header = "Needs you", modifier = Modifier.reveal("today", i++)) {
        need.forEachIndexed { k, p ->
            if (k > 0) Hairline()
            Row(Modifier.fillMaxWidth().heightIn(min = 52.dp).clickable(role = Role.Button, onClickLabel = "Show ${p.name}") { vm.openProject(p.id, false) }
                .padding(horizontal = 16.dp, vertical = 10.dp), verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                    Text(p.name, style = T.headline, color = C.label)
                    Text(if (p.wait == "permission") "Waiting for permission" else p.questions.firstOrNull { app.luke.phone.cards.Cards.isQuestion(it) } ?: "Needs you",
                        style = T.subhead, color = C.label2, maxLines = 2)
                }
                IconSwap(Lucide.chevronRight, C.label2, size = 18.dp)
            }
        }
    }
    val night = d.projects.overnight
    if (night.isNotEmpty()) Group(header = "While you were away", modifier = Modifier.reveal("today", i++)) {
        night.forEachIndexed { k, p ->
            if (k > 0) Hairline()
            GroupRow { Text(p.name, style = T.headline, color = C.label); if (p.did.isNotBlank()) LongLine(p.did, T.subhead, C.label2, maxChars = 140) }
        }
    }
    Results(vm, d, Modifier.reveal("today", i++))
    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
        if (d.privacy.isNotBlank()) Note(d.privacy, modifier = Modifier.padding(horizontal = 16.dp))
        Row(Modifier.padding(start = 6.dp), verticalAlignment = Alignment.CenterVertically) {
            Note("Updated " + clock(if (d.t > 0) d.t else vm.todayAt / 1000.0), modifier = Modifier.padding(start = 10.dp))
            LButton("Refresh", style = Btn.PLAIN, icon = Lucide.refresh, description = "Read today again") { vm.refreshToday(true) }
        }
    }
}

/** Your list: the open tasks, each with a check button (done) and ✕ (drop); an Add field; the last change with Undo. */
@Composable
private fun YourList(vm: LukeViewModel, d: TodayDoc, modifier: Modifier) {
    val all = vm.tasks?.tasks ?: (d.tasks.overdue + d.tasks.today)
    val open = all.filter { it.state == "open" }.sortedBy { it.due ?: 9e12 }
    val doneToday = if (vm.tasks != null) all.count { it.state == "done" } else d.tasks.doneToday
    var text by rememberSaveable { mutableStateOf("") }
    Column(modifier, verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Group(header = "Your list") {
            open.take(30).forEachIndexed { k, t ->
                if (k > 0) Hairline(56.dp)
                TaskRow(vm, t)
            }
            if (open.isNotEmpty()) Hairline()
            Row(Modifier.fillMaxWidth().padding(10.dp), verticalAlignment = Alignment.Bottom, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                fun add() { if (text.isNotBlank()) { val t = text; vm.addTask(t) { ok -> if (ok) text = "" } } }
                LField(text, { text = it }, "Add to your list", Modifier.weight(1f), singleLine = true, label = "Add to your list",
                    description = "Add to your list. Say when in the words, like “call the garage at five”.",
                    keyboard = KeyboardOptions(imeAction = ImeAction.Done), actions = KeyboardActions(onDone = { add() }))
                LButton("Add", style = Btn.FILLED, enabled = text.isNotBlank()) { add() }
            }
        }
        vm.taskLine?.let { (line, change) ->
            Row(Modifier.fillMaxWidth().padding(start = 16.dp).semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite },
                verticalAlignment = Alignment.CenterVertically) {
                Text(line, style = T.footnote, color = C.label2, modifier = Modifier.weight(1f))
                if (change.isNotBlank()) LButton("Undo", style = Btn.PLAIN, description = "Undo: $line") { vm.undoTask(change) }
            }
        }
        Note("Say when in the words, like “call the garage at five”." + if (doneToday > 0) " Done today: $doneToday." else "",
            modifier = Modifier.padding(horizontal = 16.dp))
    }
}

@Composable
private fun TaskRow(vm: LukeViewModel, t: TaskItem) {
    val busy = vm.taskBusy[t.id]
    val sub = t.every?.label?.takeIf { it.isNotBlank() }?.replaceFirstChar { it.uppercase() } ?: t.dueLabel
    Row(Modifier.fillMaxWidth().heightIn(min = 52.dp).padding(start = 4.dp, end = 4.dp), verticalAlignment = Alignment.CenterVertically) {
        // the check button: a ring that fills green once you tap it (optimistic; it comes back if Luke refuses)
        Box(Modifier.size(48.dp).clip(CircleShape)
            .toggleable(value = busy == "done", enabled = busy == null, role = Role.Checkbox) { vm.taskOp(t, "done") }
            .semantics { contentDescription = "Mark “${t.text}” done"; stateDescription = if (busy == "done") "Done" else "Open" },
            contentAlignment = Alignment.Center) {
            Box(Modifier.size(22.dp).clip(CircleShape)
                .then(if (busy == "done") Modifier.background(C.green) else Modifier.border(1.5.dp, C.label2, CircleShape)))
        }
        Column(Modifier.weight(1f).padding(vertical = 8.dp), verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Text(t.text, style = T.body, color = if (busy == "done") C.label2 else C.label,
                textDecoration = if (busy == "done") TextDecoration.LineThrough else null)
            if (sub.isNotBlank()) Text((if (t.overdue) "Overdue · " else "") + sub, style = T.footnote, color = if (t.overdue) C.redText else C.label2)
        }
        LIconButton(Lucide.x, "Drop “${t.text}”", tint = C.label2, enabled = busy == null) { vm.taskOp(t, "drop") }
    }
}

/** Results: workbench jobs with their state words, and scheduled runs (Open Session while one is open). Copy back is at
 *  the PC: it writes into your folders after showing every write. */
@Composable
private fun Results(vm: LukeViewModel, d: TodayDoc, modifier: Modifier) {
    val nowS = System.currentTimeMillis() / 1000.0
    data class R(val name: String, val word: String, val tone: Int, val line: String, val note: String, val sid: String)
    val rows = mutableListOf<R>()
    val jobs = vm.jobs
    if (jobs != null) jobs.filter { it.state == "working" || it.state == "open" || nowS - it.created < 3 * 86400 }.take(6).forEach { j ->
        val (w, tone) = Day.jobWord(j.state)
        val made = j.result?.let { it.new.isNotEmpty() || it.changed.isNotEmpty() } == true
        rows += R(j.name.ifBlank { "A job" }, w, tone, j.summary.ifBlank { j.line }, if (j.state == "done" && made) "Copy back at the PC." else "", j.sessionId)
    } else d.results.filter { it.kind == "workbench" }.forEach { r ->
        rows += R(r.name, "Done", 1, r.line, if ("copy_back" in r.actions) "Copy back at the PC." else "", "")
    }
    d.results.filter { it.kind == "schedule" }.forEach { r ->
        rows += R(r.name.ifBlank { "A scheduled run" }, r.stateWord.ifBlank { r.state.replaceFirstChar { it.uppercase() } }, Day.runTone(r.state), r.line, "",
            if (r.alive && r.term.isNotBlank()) "host:${r.term}" else "")
    }
    if (rows.isEmpty()) return
    Group(header = "Results", modifier = modifier) {
        rows.forEachIndexed { k, r ->
            if (k > 0) Hairline()
            GroupRow {
                Row(verticalAlignment = Alignment.Top) {
                    Text(r.name, style = T.headline, color = C.label, modifier = Modifier.weight(1f))
                    Spacer(Modifier.width(8.dp))
                    Text(r.word, style = T.caption, color = when (r.tone) { 1 -> C.greenText; -1 -> C.redText; 2 -> C.orangeText; else -> C.label2 })
                }
                if (r.line.isNotBlank()) Text(r.line, style = T.subhead, color = C.label2)
                if (r.note.isNotBlank()) Note(r.note)
                if (r.sid.isNotBlank() && vm.sessions.any { it.id == r.sid })
                    LButton("Open Session", style = Btn.PLAIN, icon = Lucide.terminal, description = "Open ${r.name}'s session") { vm.openSession(r.sid) }
            }
        }
    }
}
