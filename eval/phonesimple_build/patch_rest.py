"""Android (2026-12-19): Projects and Sessions one line per row, two cards then "n more waiting", the session view's
summary only when no prompt card says it, Settings with the everyday few on top and the rest under More."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from patchlib import Patch  # noqa: E402

UI = os.path.join(HERE, "..", "..", "android", "app", "src", "main", "java", "app", "luke", "phone", "ui")

# ---------------------------------------------------------------- Projects
p = Patch(os.path.join(UI, "Screens.kt"))
p.rep("""        item {
            SectionTitle("Work in progress",
                listOfNotNull(if (need > 0) "$need need you" else null, if (perm > 0) "$perm permission" else null,
                    if (run > 0) "$run running" else null).joinToString(" · "))
        }""", """        // (2026-12-19) the title alone: the counts beside it said what the tab badge says
        item { Text("Projects", style = T.largeTitle, color = C.label, modifier = Modifier.semantics { heading() }) }""")
p.rep("""    val need = b.count { it.status == Status.NEEDS_YOU }
    val perm = b.count { it.status == Status.PERMISSION }
    val run = b.count { it.status == Status.RUNNING }
    val list = rememberLazyListState()""", """    val list = rememberLazyListState()""")
p.rep("""    var open by remember(p.id) { mutableStateOf(focused || p.status.hot) }""",
      """    var open by remember(p.id) { mutableStateOf(focused) }       // (2026-12-19) closed by default: one line per row""")
p.rep("""            verticalAlignment = Alignment.Top,
        ) {
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(p.name, style = T.headline, color = C.label, modifier = Modifier.weight(1f), maxLines = 2, overflow = TextOverflow.Ellipsis)
                    Spacer(Modifier.width(8.dp))
                    StatusTag(p)
                }
                if (p.purpose.isNotBlank()) Text(p.purpose, style = T.subhead, color = C.label2, maxLines = if (open) 6 else 2, overflow = TextOverflow.Ellipsis)
                val meta = listOfNotNull(
                    ago(if (s == Status.PERMISSION && p.waitS > 0) p.waitS else p.ageS),
                    if (p.linked) "Linked" else "Not linked",
                    if (qs > 0) "$qs question" + (if (qs > 1) "s" else "") else null,
                ).joinToString(" · ")
                Text(meta, style = T.footnote, color = if (qs > 0) C.orangeText else C.label2)
            }
            Spacer(Modifier.width(6.dp))
            Box(Modifier.size(24.dp), contentAlignment = Alignment.Center) { IconSwap(if (open) Lucide.chevronDown else Lucide.chevronRight, C.label2, size = 18.dp) }
        }
        if (open) {
            if (p.standing.isNotBlank()) Text(p.standing, style = T.subhead, color = C.label)""", """            verticalAlignment = Alignment.CenterVertically,
        ) {
            // (2026-12-19) one line: the name and its state; a coloured badge only when it needs you
            Text(p.name, style = T.headline, color = C.label, modifier = Modifier.weight(1f), maxLines = 1, overflow = TextOverflow.Ellipsis)
            Spacer(Modifier.width(8.dp))
            if (s.hot) StatusTag(p) else Text(s.word(), style = T.footnote, color = C.label2)
            Spacer(Modifier.width(6.dp))
            Box(Modifier.size(24.dp), contentAlignment = Alignment.Center) { IconSwap(if (open) Lucide.chevronDown else Lucide.chevronRight, C.label2, size = 18.dp) }
        }
        if (open) {
            if (p.purpose.isNotBlank()) Text(p.purpose, style = T.subhead, color = C.label2)
            if (p.standing.isNotBlank()) Text(p.standing, style = T.subhead, color = C.label)
            val meta = listOfNotNull(
                ago(if (s == Status.PERMISSION && p.waitS > 0) p.waitS else p.ageS),
                if (p.linked) "Linked" else "Not linked",
            ).joinToString(" · ")
            Text(meta, style = T.footnote, color = C.label2)""")

# ---------------------------------------------------------------- Settings: the everyday few, then More
a = p.s.index("/** Grouped, the common things first. Everything applies as it changes: there is no Save. */")
b = p.s.index("        DesktopSettings(vm)\n")
p.s = p.s[:a] + '''/**
 * (2026-12-19) The everyday few on top: Appearance, Notifications, Speak replies, Away. Everything else (which kinds
 * notify, the model, this phone, the connection, the whole desktop, pairing) waits under one "More", closed.
 * Everything applies as it changes: there is no Save.
 */
@Composable
fun SettingsScreen(vm: LukeViewModel) {
    var confirmUnpair by remember { mutableStateOf(false) }
    var more by rememberSaveable { mutableStateOf(false) }
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp), verticalArrangement = Arrangement.spacedBy(24.dp)) {
        Text("Settings", style = T.largeTitle, color = C.label, modifier = Modifier.semantics { heading() })

        val sctx = LocalContext.current
        Group(header = "Appearance") {
            Box(Modifier.padding(8.dp)) {
                Segmented(Appearance.entries.map { it.name to it.label }, Look.mode.name, { k ->
                    val a = Appearance.valueOf(k)
                    Look.mode = a                                    // applies at once (no Save), and before the next start
                    Graph.settings(sctx).appearance = a
                })
            }
        }

        Group {
            // one switch for the two that matter most (a project needs you, a permission waits); the others under More
            val notifyOn = vm.notifyOn["needs_you"] == true || vm.notifyOn["permission"] == true
            SwitchRow("Notifications", notifyOn) { on -> vm.setNotify("needs_you", on); vm.setNotify("permission", on) }
            Hairline()
            SwitchRow("Speak replies", vm.voiceOut != VoiceOut.OFF) { on ->
                vm.setVoice(if (on) VoiceOut.entries.firstOrNull { it != VoiceOut.OFF && it.name.contains("LUKE") } ?: VoiceOut.entries.last() else VoiceOut.OFF)
            }
            Hairline()
            val st = vm.status
            SwitchRow("Away mode", st?.away?.on == true, "Risky commands ask you first.", enabled = st != null && vm.working.isEmpty()) { vm.setAway(it) }
        }

        // More: closed until asked
        Row(
            Modifier.fillMaxWidth().heightIn(min = 48.dp).clip(GroupShape).background(C.cell)
                .clickable(role = Role.Button, onClickLabel = if (more) "Show less" else "Show more") { more = !more }
                .semantics(mergeDescendants = true) { stateDescription = if (more) "Expanded" else "Collapsed" }
                .padding(horizontal = 16.dp, vertical = 12.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text("More", style = T.body, color = C.label, modifier = Modifier.weight(1f))
            IconSwap(if (more) Lucide.chevronDown else Lucide.chevronRight, C.label2, size = 18.dp)
        }
        if (!more) return@Column

        Group(header = "Speak replies with") {
            Box(Modifier.padding(8.dp)) {
                Segmented(VoiceOut.entries.map { it.name to it.label }, vm.voiceOut.name, { k -> vm.setVoice(VoiceOut.valueOf(k)) })
            }
        }

        Group(header = "Notify me when", footer = if (Push.configured()) "Push via Firebase is set up." else
            "Push isn't set up in this build: the app checks while open and about every 15 minutes.") {
            listOf(
                Triple("needs_you", "A project needs you", ""),
                Triple("permission", "A permission waits", ""),
                Triple("finished", "A long run has finished", ""),
                Triple("luke", "Luke says something", ""),
            ).forEachIndexed { i, (k, t, f) ->
                if (i > 0) Hairline()
                SwitchRow(t, vm.notifyOn[k] == true, f) { vm.setNotify(k, it) }
            }
        }

        // the model Luke thinks with (2026-12-18): shown here, changed only on the PC
        val prov = vm.status?.provider
        Group(header = "Model", footer = "Change it on the PC, in Luke's Settings, then Model.") {
            GroupRow {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text("Luke thinks with", style = T.body, color = C.label, modifier = Modifier.weight(1f))
                    Text(prov?.label?.ifBlank { null } ?: "—", style = T.body, color = C.label2)
                }
            }
            Hairline()
            GroupRow {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text("Model", style = T.body, color = C.label, modifier = Modifier.weight(1f))
                    Text(if (prov == null) "—" else prov.model.ifBlank { "Its default" }, style = T.body, color = C.label2)
                }
            }
        }

        AwaySettings(vm)
        PhoneSettings(vm)

        Group(header = "Connection", footer = if (vm.conn == Conn.OFFLINE) vm.connNote else "") {
            GroupRow {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text("Status", style = T.body, color = C.label, modifier = Modifier.weight(1f))
                    when (vm.conn) {
                        Conn.ONLINE -> StatusWord("Online", C.green, C.greenText)
                        Conn.OFFLINE -> StatusWord("Offline", C.red, C.redText)
                        Conn.UNKNOWN -> StatusWord("Connecting", C.label2, C.label2)
                    }
                }
            }
            Hairline()
            GroupRow { Text("Address", style = T.footnote, color = C.label2); Text(vm.baseUrl, style = T.mono, color = C.label) }
            Hairline()
            GroupRow { Text("This phone", style = T.footnote, color = C.label2); Text(vm.deviceId.ifBlank { "—" }, style = T.mono, color = C.label) }
            Hairline()
            LButton("Check Connection", Modifier.fillMaxWidth(), Btn.PLAIN, icon = Lucide.refresh) { vm.checkConnection() }
        }

''' + p.s[b:]
p.save()

# ---------------------------------------------------------------- Away: the main switch is on top now; under More only the rest
r = Patch(os.path.join(UI, "RemoteScreens.kt"))
r.rep("""    Group(header = "While you're away") {
        SwitchRow("Away mode", st?.away?.on == true, "Risky commands (force pushes, hard resets, recursive deletes, publishing) wait for " +
            "your answer in every session, even in auto mode. Everything else carries on.", enabled = st != null && vm.working.isEmpty()) { vm.setAway(it) }
        Hairline()
        SwitchRow(""", """    // (2026-12-19) Away mode itself is a switch at the top of Settings; this group (under More) keeps the rest
    Group(header = "While you're away", footer = "Away mode: risky commands (force pushes, hard resets, recursive deletes, publishing) wait " +
        "for your answer in every session, even in auto mode. Everything else carries on.") {
        SwitchRow(""")
r.save()

# ---------------------------------------------------------------- Sessions
s = Patch(os.path.join(UI, "SessionScreens.kt"))
s.rep("""                LButton("New Task", style = Btn.FILLED, icon = Lucide.plus, description = "Start new work in a project") { vm.openNewTask() }
            }
        }
        item { InboxSection(vm) }""", """                LButton("New Task", style = Btn.PLAIN, icon = Lucide.plus, description = "Start new work in a project") { vm.openNewTask() }
            }
        }
        // (2026-12-19) the inbox group left this screen: the Luke tab's cards and Projects show the same questions""")
s.rep("""            Group(header = if (filter.isBlank()) "${rows.size} open" else "${shown.size} of ${rows.size}") {""",
      """            Group(header = if (filter.isNotBlank()) "${shown.size} of ${rows.size}" else if (recent.isNotEmpty() && rows.size > 1) "Open on the PC" else "") {""")
s.rep("""    val look = stateWord(r.state, r.needsYou)
    val sum = Cards.summary(r, null, vm.board, vm.sessions)
    Row(
        Modifier.fillMaxWidth().then(if (shared) Modifier.sharedSession(r.id) else Modifier).background(C.cell)
            .clickable(role = Role.Button) { vm.openSession(r.id) }
            .semantics(mergeDescendants = true) { contentDescription = "${r.name}, ${look.word.lowercase()}. $sum. Open the session." }
            .padding(start = 16.dp, end = 12.dp, top = 12.dp, bottom = 12.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(r.name, style = T.headline, color = C.label, modifier = Modifier.weight(1f), maxLines = 1)
                Spacer(Modifier.width(8.dp))
                StatusWord(look.word, look.dot, look.ink)
            }
            // one line: what it is doing and whether it needs you (2026-12-18, the PC's terminal summary line)
            if (sum.isNotBlank()) Text(sum, style = T.subhead, color = if (r.needsYou) C.label else C.label2, maxLines = 2,
                overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis)
            val meta = listOfNotNull(if (r.hosted) "In Luke" else "In its own window", r.folder.takeIf { it.isNotBlank() && it != r.name }).joinToString(" · ")
            Text(meta, style = T.footnote, color = C.label2, maxLines = 1)
        }""", """    val look = stateWord(r.state, r.needsYou)
    val needs = r.needsYou || r.state == "prompt"
    // (2026-12-19) one line: the name and its state (a badge only when it needs you); the summary is in the session view
    Row(
        Modifier.fillMaxWidth().then(if (shared) Modifier.sharedSession(r.id) else Modifier).background(C.cell)
            .clickable(role = Role.Button) { vm.openSession(r.id) }
            .semantics(mergeDescendants = true) { contentDescription = "${r.name}, ${look.word.lowercase()}. Open the session." }
            .heightIn(min = 52.dp).padding(start = 16.dp, end = 12.dp, top = 12.dp, bottom = 12.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Text(r.name, style = T.headline, color = C.label, modifier = Modifier.weight(1f), maxLines = 1,
            overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis)
        Spacer(Modifier.width(8.dp))
        if (needs) StatusWord(look.word, look.dot, look.ink) else Text(look.word, style = T.footnote, color = C.label2)""")
s.rep("""                Text(name, style = T.title3, color = C.label, maxLines = 1, modifier = Modifier.semantics { heading() })
                val look = stateWord(state, needs)
                StatusWord(look.word, look.dot, look.ink)
                val gone""", """                Text(name, style = T.title3, color = C.label, maxLines = 1, modifier = Modifier.semantics { heading() })
                // (2026-12-19) the summary line carries the state; at a prompt the card below says it, so nothing here
                val gone""")
s.rep("""                if (sum.isNotBlank()) Box(Modifier.padding(top = 4.dp)) { LongLine(sum, T.subhead, C.label2) }""",
      """                if (sum.isNotBlank() && !atPrompt) Box(Modifier.padding(top = 4.dp)) { LongLine(sum, T.subhead, C.label2) }""")
# Claude's messages on the rail, yours in a bubble (the PC's message style)
s.rep("""private fun MsgLine(m: SessionMsg) {
    if (m.role == "user") {
        Column(Modifier.fillMaxWidth()) {
            Text(if (m.answer) "You answered" else "You", style = T.caption, color = if (m.answer) C.orangeText else C.label2)
            Spacer(Modifier.height(4.dp))
            SelectionContainer { Text(markdown(m.text), style = T.body, color = C.label) }
        }
    } else {
        Column(Modifier.fillMaxWidth()) {
            Text("Claude", style = T.caption, color = C.purpleText)""", """private fun MsgLine(m: SessionMsg) {
    if (m.role == "user") {
        // (2026-12-19) yours: a tinted bubble on the right
        Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.End) {
            if (m.answer) { Text("You answered", style = T.caption, color = C.orangeText); Spacer(Modifier.height(4.dp)) }
            val shape = RoundedCornerShape(topStart = 18.dp, topEnd = 18.dp, bottomEnd = 6.dp, bottomStart = 18.dp)
            Box(Modifier.fillMaxWidth(0.82f), contentAlignment = Alignment.CenterEnd) {
                Box(Modifier.clip(shape).background(C.accentTint).border(1.dp, C.accent.copy(alpha = .22f), shape).padding(horizontal = 14.dp, vertical = 9.dp)) {
                    SelectionContainer { Text(markdown(m.text), style = T.body, color = C.label) }
                }
            }
        }
    } else {
        // (2026-12-19) Claude's: on the rail, under a small uppercase label
        val top = C.accent
        val bottom = androidx.compose.ui.graphics.lerp(C.accent, C.core, .75f)
        Column(Modifier.fillMaxWidth().drawBehind {
            val w = 3.dp.toPx(); val inset = 3.dp.toPx()
            drawRoundRect(androidx.compose.ui.graphics.Brush.verticalGradient(listOf(top, bottom)), topLeft = androidx.compose.ui.geometry.Offset(0f, inset),
                size = androidx.compose.ui.geometry.Size(w, (size.height - 2 * inset).coerceAtLeast(0f)), cornerRadius = androidx.compose.ui.geometry.CornerRadius(w / 1.5f))
        }.padding(start = 16.dp)) {
            Text("CLAUDE", style = T.caption.copy(letterSpacing = androidx.compose.ui.unit.TextUnit(0.08f, androidx.compose.ui.unit.TextUnitType.Em)), color = C.accentText)""")
s.save()

# ---------------------------------------------------------------- Cards: two shown whole; the title alone; the first command
c = Patch(os.path.join(UI, "CardScreens.kt"))
c.rep("""    val list = vm.cards
    if (list.isEmpty()) return
    Column(
        Modifier.fillMaxWidth().heightIn(max = 360.dp).verticalScroll(rememberScrollState()).padding(start = 16.dp, end = 16.dp, top = 12.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp),
    ) { list.forEach { c -> LiveCardView(vm, c) } }""", """    val list = vm.cards
    var open by rememberSaveable { mutableStateOf(false) }
    if (list.isEmpty()) return
    // (2026-12-19) at most two cards shown whole; the rest wait behind "n more waiting"
    val n = Fold.cardsShown(list.size, open)
    Column(
        Modifier.fillMaxWidth().heightIn(max = 420.dp).verticalScroll(rememberScrollState()).padding(start = 16.dp, end = 16.dp, top = 12.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        list.take(n).forEach { c -> LiveCardView(vm, c) }
        Fold.moreLabel(list.size, open)?.let { label ->
            Box(Modifier.fillMaxWidth().heightIn(min = 48.dp).clip(GroupShape).background(C.fill2)
                .clickable(role = Role.Button) { open = !open }
                .semantics { stateDescription = if (open) "Expanded" else "Collapsed" }
                .padding(horizontal = 16.dp), contentAlignment = Alignment.CenterStart) {
                Text(label, style = T.subhead.copy(fontWeight = FontWeight.Medium), color = C.accentText)
            }
        }
    }""")
c.rep("""    val (word, dot, ink) = when (c.kind) {
        Kind.USAGE -> Triple(c.word, C.red, C.redText)
        Kind.DONE -> Triple(c.word, C.accent, C.accentText)
        else -> Triple(c.word, C.orange, C.orangeText)
    }
""", "")
c.rep("""            StatusWord(word, dot, ink); Spacer(Modifier.width(10.dp))
            Text(c.title""", """            // (2026-12-19) the title alone: the status word beside it ("Needs you", "Permission") said the same again
            Text(c.title""")
c.rep("""        if (c.cmds.isNotEmpty()) Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
            c.cmds.forEachIndexed { i, cm -> LongLine("${i + 1}. $cm", T.monoSmall, C.label) }
        }""", """        if (c.cmds.isNotEmpty()) {
            // the first command; the others behind "+n more" (2026-12-19)
            var all by rememberSaveable(c.key) { mutableStateOf(false) }
            Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                (if (all) c.cmds else c.cmds.take(1)).forEachIndexed { i, cm -> LongLine(if (c.cmds.size > 1) "${i + 1}. $cm" else cm, T.monoSmall, C.label) }
                if (c.cmds.size > 1) Box(Modifier.heightIn(min = 48.dp).clickable(role = Role.Button) { all = !all }.padding(end = 8.dp),
                    contentAlignment = Alignment.CenterStart) {
                    Text(if (all) "Less" else "+${c.cmds.size - 1} more", style = T.footnote, color = C.accentText)
                }
            }
        }""")
c.rep("""import app.luke.phone.cards.Kind
""", """import app.luke.phone.cards.Fold
import app.luke.phone.cards.Kind
import androidx.compose.ui.draw.clip
""")
c.save()
print("rest patched")
