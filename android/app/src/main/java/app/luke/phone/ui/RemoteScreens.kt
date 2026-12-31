package app.luke.phone.ui

import android.content.ActivityNotFoundException
import android.content.Intent
import android.net.Uri
import android.os.PowerManager
import android.provider.Settings as SysSettings
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.slideInVertically
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.relocation.BringIntoViewRequester
import androidx.compose.foundation.relocation.bringIntoViewRequester
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.text.input.ImeAction
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.foundation.selection.toggleable
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import app.luke.phone.Down
import app.luke.phone.Graph
import app.luke.phone.LukeViewModel
import app.luke.phone.api.InboxItem
import app.luke.phone.api.NewProject
import app.luke.phone.cards.Answers
import app.luke.phone.cards.Cards

// ============================================================================ REMOTE ACCESS (2026-12-16; restyled 2026-12-18)

/** The app lock: shown instead of everything until the fingerprint (or the phone's screen lock) says yes. */
@Composable
fun LockScreen(onUnlock: () -> Unit) {
    var shown by remember { mutableStateOf(Motion.reduced) }
    LaunchedEffect(Unit) { shown = true }
    Column(Modifier.fillMaxSize().background(C.grouped).statusBarsPadding().padding(24.dp),
        verticalArrangement = Arrangement.Center, horizontalAlignment = Alignment.CenterHorizontally) {
        AnimatedVisibility(shown, enter = fadeIn(tween(if (Motion.reduced) 0 else Motion.SHEET)) +
            slideInVertically(tween(if (Motion.reduced) 0 else Motion.SHEET, easing = SheetEasing)) { it / 10 }) {
            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                Box(Modifier.size(72.dp).clip(CircleShape).background(C.wash(C.accent)), contentAlignment = Alignment.Center) {
                    Icon(Lucide.lock, null, tint = C.accentText, modifier = Modifier.size(32.dp))
                }
                Spacer(Modifier.height(20.dp))
                Text("Luke is locked", style = T.title2, color = C.label, modifier = Modifier.semantics { heading() })
                Spacer(Modifier.height(8.dp))
                Text("Your sessions on the PC can be answered from here, so Luke asks for your fingerprint first.",
                    style = T.subhead, color = C.label2, textAlign = androidx.compose.ui.text.style.TextAlign.Center)
                Spacer(Modifier.height(28.dp))
                LButton("Unlock", Modifier.fillMaxWidth(), Btn.FILLED, height = 50.dp, description = "Unlock Luke") { onUnlock() }
            }
        }
    }
}

/** Everything waiting for you, answerable where it stands: a prompt's options, a reply to a question. */
@Composable
fun InboxSection(vm: LukeViewModel) {
    val items = vm.inbox
    if (items.isEmpty()) return
    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
        SectionTitle("Inbox", "${items.size} waiting", C.orangeText)
        items.forEach { InboxCard(vm, it) }
    }
}

@Composable
private fun InboxCard(vm: LukeViewModel, it: InboxItem) {
    var chosen by remember(it.prompt?.sig) { mutableIntStateOf(0) }
    val reveal = remember(it.kind + it.sessionId + it.projectId + (it.prompt?.sig ?: it.questions.joinToString())) {
        Seen.fresh("inbox", it.kind + it.sessionId + it.projectId + (it.prompt?.sig ?: it.questions.joinToString()))
    }
    LCard(Modifier.maskReveal(reveal), wash = C.orange) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            StatusWord(when (it.kind) { "prompt" -> "Asking"; "permission" -> "Permission"; else -> "Question" }, C.orange, C.orangeText)
            Spacer(Modifier.weight(1f))
            if (it.ageS > 60) Text(ago(it.ageS), style = T.footnote, color = C.label2)
        }
        Text(it.name, style = T.headline, color = C.label)
        when (it.kind) {
            "prompt" -> it.prompt?.let { p ->
                if (p.title.isNotBlank()) Text(p.title, style = T.subhead, color = C.label2)
                if (p.command.isNotBlank()) ExactWords(p.command)
                if (p.question.isNotBlank()) Text(p.question, style = T.body, color = C.label, maxLines = 6)
                // the options directly under the question they answer
                Column(Modifier.fillMaxWidth().clip(GroupShape).background(C.cell)) {
                    p.options.filter { o -> !o.free }.forEachIndexed { i, o ->
                        if (i > 0) Hairline(44.dp)
                        val answered = chosen == o.n
                        Row(Modifier.fillMaxWidth().defaultMinSize(minHeight = 48.dp).pulse(answered)
                            .then(if (answered) Modifier.background(C.wash(C.accent)) else Modifier)
                            .clickable(enabled = p.sure && !p.blocked(o) && vm.working.isEmpty() && chosen == 0, role = Role.Button) { chosen = o.n; vm.answerInbox(it, o.n) }
                            .semantics { contentDescription = "Answer ${it.name}: ${o.label}" }
                            .padding(horizontal = 12.dp, vertical = 10.dp)) {
                            Text("${o.n}.", style = T.mono, color = if (o.selected) C.accentText else C.label2, modifier = Modifier.width(28.dp))
                            Column(Modifier.weight(1f)) {
                                Text(o.label, style = T.body.copy(fontWeight = FontWeight.Medium), color = if (p.blocked(o)) C.label2 else C.label)
                                if (o.desc.isNotBlank()) Text(o.desc, style = T.footnote, color = C.label2, maxLines = 3)
                            }
                            if (answered) Icon(Lucide.check, "Answered", tint = C.accentText, modifier = Modifier.size(20.dp))
                        }
                    }
                }
                if (p.sure && p.freeOption != null) InboxReply(vm, it, "Or type your own answer", "Answer")
                if (!p.sure) Note("I can't read this one with certainty: answer it at the PC.", C.orangeText)
                else if (p.cut) Note(Cards.CUT, C.orangeText)
                if (it.sessionId.isNotBlank()) LButton("Open Session", style = Btn.PLAIN, icon = Lucide.terminal) { vm.openSession(it.sessionId) }
            }
            "question" -> {
                it.questions.forEachIndexed { i, q -> Text(if (it.questions.size > 1) "${i + 1}. $q" else q, style = T.body, color = C.label) }
                if (it.window) Note("It is asking in its own window on the PC: answer it there.")
                else {
                    InboxReply(vm, it, "Your answer", "Send")
                    Note("Goes to the conversation that asked; if it is busy, it waits until it is free.")
                }
            }
            else -> {
                if (it.text.isNotBlank()) ExactWords(it.text)
                Note("This one is in a window of its own on the PC: allow it there.")
            }
        }
    }
}

/** Your own words to an inbox item, tied to the question or prompt you began to answer; why they did not go stands under
 *  the box, and they stay in it (1.3.1). */
@Composable
private fun InboxReply(vm: LukeViewModel, it: InboxItem, label: String, send: String) {
    val c = Answers.card(it); val box = vm.replies[c.key]
    Row(verticalAlignment = Alignment.Bottom) {
        LField(box?.text.orEmpty(), { s -> if (s.isBlank()) vm.closeReply(c) else { vm.openReply(c); vm.editReply(c, s) } }, label, Modifier.weight(1f), label = label)
        Spacer(Modifier.width(8.dp))
        LButton(send, style = Btn.TINTED, enabled = box != null && !box.sending && vm.working.isEmpty()) { vm.replyInbox(it) }
    }
    box?.noteFor(c)?.takeIf { n -> n.isNotBlank() }?.let { n -> Note(n, C.orangeText, Modifier.pulse(box.nudges)) }
}

/** "While you were away": one line per project since you last looked. */
@Composable
fun DigestCard(vm: LukeViewModel) {
    val d = vm.digest ?: return
    LCard {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text("While you were away", style = T.headline, color = C.label, modifier = Modifier.weight(1f))
            Text(ago(((d.now - d.since)).toLong()), style = T.footnote, color = C.label2)
        }
        d.projects.forEach { p ->
            val hot = p.state == "needs_you" || p.questions.isNotEmpty()
            val bad = p.state == "stalled"
            Column(Modifier.fillMaxWidth().clickable(role = Role.Button) { vm.openProject(p.projectId, false) }.padding(vertical = 4.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Dot(if (hot) C.orange else if (bad) C.red else C.label2)
                    Spacer(Modifier.width(8.dp))
                    Text(p.name, style = T.body.copy(fontWeight = FontWeight.SemiBold), color = C.label, modifier = Modifier.weight(1f))
                    if (hot) Text("Needs you", style = T.caption, color = C.orangeText) else if (bad) Text("Stalled", style = T.caption, color = C.redText)
                }
                val line = listOf(p.did, p.standing).filter { it.isNotBlank() }.joinToString(" · ")
                if (line.isNotBlank()) Text(line, style = T.subhead, color = C.label2, maxLines = 3)
                p.questions.firstOrNull()?.let { Text("Asks: $it", style = T.subhead, color = C.label, maxLines = 3) }
                if (p.stoppedBy.isNotBlank()) Text("Stopped by ${p.stoppedBy}", style = T.footnote, color = C.redText)
            }
        }
        LButton("Dismiss", style = Btn.PLAIN) { vm.dismissDigest() }
    }
}

/** The offline card's way back: wake the PC (same home network), or what is wrong. */
@Composable
fun OfflineCard(vm: LukeViewModel) {
    StateCard(if (vm.down == Down.LUKE) "Luke isn't running" else "Your PC can't be reached", vm.connNote.ifBlank { "Is Tailscale on, and Luke running on the PC?" },
        Tone.BAD) {
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            LButton("Try Again", style = Btn.TINTED, icon = Lucide.refresh) { vm.checkConnection() }
            if (vm.down != Down.LUKE) LButton("Wake PC", style = Btn.PLAIN, icon = Lucide.power, description = "Send a wake signal to your PC") { vm.wakePc() }
        }
        if (vm.down != Down.LUKE) Note("Waking works when this phone is on your home network and the PC allows it.")
    }
}

// ---------------------------------------------------------------------------- new task

/** A back control at the top of a pushed screen: a chevron and the name of where it goes back to. */
@Composable
fun BackRow(to: String, onBack: () -> Unit) {
    Row(Modifier.fillMaxWidth().padding(start = 4.dp), verticalAlignment = Alignment.CenterVertically) {
        LButton(to, style = Btn.PLAIN, icon = Lucide.chevronLeft, description = "Back to ${to.lowercase()}") { onBack() }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun NewTaskScreen(vm: LukeViewModel) {
    val ctx = LocalContext.current
    val list = vm.projectList
    var query by rememberSaveable { mutableStateOf("") }
    var searching by remember { mutableStateOf(false) }
    var model by rememberSaveable { mutableStateOf("") }
    var effort by rememberSaveable { mutableStateOf("") }
    var mode by rememberSaveable { mutableStateOf("") }
    var prompt by rememberSaveable { mutableStateOf("") }
    var where by rememberSaveable { mutableStateOf("projects") }      // "projects" | "browse" (1.2.0)
    var projectPick by remember { mutableStateOf<NewProject?>(null) }
    var browsePick by remember { mutableStateOf<NewProject?>(null) }
    // Each way of choosing keeps its own choice, so switching between them loses neither.
    val pick = if (where == "browse") browsePick else projectPick
    fun choose(p: NewProject) { projectPick = p; query = p.name; searching = false; model = p.preset.model; effort = p.preset.effort; mode = p.preset.mode }
    // A folder from the browser has no preset of its own: Claude Code's defaults until the user picks.
    fun chooseFolder(key: String, name: String, at: String) {
        browsePick = NewProject(key = key, name = name, folder = at); model = ""; effort = ""; mode = ""
    }
    // Smart default: the project you were last on, with its own preset.
    LaunchedEffect(list) {
        if (list != null && projectPick == null) {
            val last = Graph.settings(ctx).lastProject
            (list.projects.firstOrNull { last.isNotBlank() && it.projectId == last } ?: list.projects.firstOrNull())?.let { choose(it) }
        }
    }
    LaunchedEffect(where) { if (where == "browse" && vm.folders == null && !vm.foldersLoading) vm.browseFolders("", "") }
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp), verticalArrangement = Arrangement.spacedBy(20.dp)) {
        BackRow("Sessions") { vm.openSessions() }
        Text("New task", style = T.largeTitle, color = C.label, modifier = Modifier.semantics { heading() })
        Segmented(listOf("projects" to "Projects", "browse" to "Browse Folders"), where, { w ->
            if (w != where) {
                where = w
                val p = if (w == "browse") null else projectPick       // a project brings back its own preset
                model = p?.preset?.model ?: ""; effort = p?.preset?.effort ?: ""; mode = p?.preset?.mode ?: ""
            }
        })
        if (where == "browse") {
            FolderBrowser(vm, pick?.key) { key, name, at -> chooseFolder(key, name, at) }
        } else if (list == null) { SkeletonRows(3, "Loading your projects") }
        else Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Text("Project", style = T.footnote, color = C.label2, modifier = Modifier.padding(start = 4.dp))
            LField(query, { query = it; searching = true }, "Type a project's name", Modifier.fillMaxWidth(), singleLine = true,
                description = "Project", onFocus = { f -> if (f) searching = true })
            // Autocomplete, forgiving of a letter or two and of words run together.
            if (searching) {
                val hits = list.projects.mapNotNull { p -> fuzzy(query, p.name)?.let { p to it } }.sortedBy { it.second }.map { it.first }.take(6)
                if (hits.isEmpty()) Note("No project matches “$query”.")
                else Group {
                    hits.forEachIndexed { i, p ->
                        if (i > 0) Hairline()
                        Row(Modifier.fillMaxWidth().defaultMinSize(minHeight = 48.dp).clickable(role = Role.Button) { choose(p) }
                            .semantics { selected = pick?.key == p.key }.padding(horizontal = 16.dp, vertical = 10.dp),
                            verticalAlignment = Alignment.CenterVertically) {
                            Text(p.name, style = T.body, color = C.label, modifier = Modifier.weight(1f))
                            if (pick?.key == p.key) Icon(Lucide.check, "Chosen", tint = C.accentText, modifier = Modifier.size(20.dp))
                        }
                    }
                }
            } else if (pick != null) Note(pick.folder.ifBlank { "Chosen." })
        }
        if (pick != null) {
            if (where == "browse") Note("Starts in ${pick.name}${if (pick.folder.isNotBlank()) " · ${pick.folder}" else ""}.", C.label)
            ChoiceGroup("Model", listOf("") + list?.models.orEmpty(), model, { if (it.isBlank()) "Default" else it.replaceFirstChar { c -> c.uppercase() } }) { model = it }
            ChoiceGroup("Effort", listOf("") + list?.efforts.orEmpty(), effort, { when (it) { "" -> "Default"; "xhigh" -> "Extra high"; else -> it.replaceFirstChar { c -> c.uppercase() } } }) { effort = it }
            ChoiceGroup("Permissions", listOf("") + list?.modes.orEmpty(), mode, {
                when (it) { "" -> "Your default"; "default" -> "Ask"; "acceptEdits" -> "Edits OK"; else -> it.replaceFirstChar { c -> c.uppercase() } }
            }) { mode = it }
            Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                Text("What should it do?", style = T.footnote, color = C.label2, modifier = Modifier.padding(start = 4.dp))
                LField(prompt, { prompt = it }, "The first instruction (optional)", Modifier.fillMaxWidth(), minLines = 3)
            }
            LButton(if (vm.working.isNotEmpty()) vm.working else "Start in ${pick.name}", Modifier.fillMaxWidth(), Btn.FILLED,
                height = 50.dp, enabled = vm.working.isEmpty()) { vm.startTask(pick, model, effort, mode, prompt) }
            Note("A new conversation opens in Luke on the PC; its answer comes back here.")
        }
    }
}

/**
 * The places chosen on the PC for new projects (Settings › Phones › Where new projects go) and their folders, two levels
 * deep (1.2.0). A folder with folders inside opens; any other folder is chosen; "Use …" chooses the folder shown. The
 * phone sees names only and sends a place's key and at most one folder name, never a path.
 */
@Composable
private fun FolderBrowser(vm: LukeViewModel, chosen: String?, onPick: (key: String, name: String, at: String) -> Unit) {
    val l = vm.folders
    var making by rememberSaveable { mutableStateOf(false) }
    var name by rememberSaveable { mutableStateOf("") }
    var git by rememberSaveable { mutableStateOf(true) }      // the user's decision: a repository by default
    var github by rememberSaveable { mutableStateOf(false) }  // 1.2.1: a private GitHub repo too; off by default
    var made by remember { mutableStateOf("") }               // the last "Made …" line, kept while this place shows
    var refused by remember { mutableStateOf("") }
    val bring = remember { BringIntoViewRequester() }
    val scope = rememberCoroutineScope()
    fun showForm() { scope.launch { delay(350); bring.bringIntoView() } }      // after the keyboard has made room
    LaunchedEffect(l?.root, l?.path) { making = false; name = ""; refused = ""; made = "" }
    when {
        l == null && vm.foldersError.isNotBlank() -> {
            StateCard("Can't show your folders", vm.foldersError, Tone.BAD) {
                LButton("Try Again", style = Btn.TINTED, icon = Lucide.refresh) { vm.browseFolders("", "") }
            }
            return
        }
        l == null -> { SkeletonRows(3, "Loading your folders"); return }
        l.roots.isEmpty() -> {
            StateCard("No place chosen yet", l.message.ifBlank { "On the PC, open Settings › Phones › Where new projects go and choose a folder." }, Tone.WAIT) {
                LButton(if (vm.foldersLoading) "Checking…" else "Check Again", style = Btn.TINTED, icon = Lucide.refresh,
                    enabled = !vm.foldersLoading) { vm.browseFolders("", "") }
            }
            return
        }
    }
    val root = l.roots.firstOrNull { it.key == l.root } ?: l.roots.first()
    val rootName = root.name.ifBlank { "Place" }
    val at = if (l.path.isBlank()) rootName else "$rootName › ${l.path}"
    Column(Modifier.glide(), verticalArrangement = Arrangement.spacedBy(14.dp)) {
        if (l.roots.size > 1) ChoiceGroup("Place", l.roots.map { it.key }, root.key, { k -> l.roots.firstOrNull { it.key == k }?.name ?: k }) {
            if (it != l.root || l.path.isNotBlank()) vm.browseFolders(it, "")
        }
        Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
            if (l.path.isNotBlank()) Row(Modifier.padding(start = 0.dp), verticalAlignment = Alignment.CenterVertically) {
                LButton(rootName, style = Btn.PLAIN, icon = Lucide.chevronLeft, description = "Up to $rootName") { vm.browseFolders(l.root, "") }
            }
            Text(l.here.ifBlank { if (l.path.isBlank()) rootName else l.path }, style = T.title3, color = C.label,
                modifier = Modifier.padding(start = 4.dp).semantics { heading() })
            if (l.path.isBlank() && root.pathHint.isNotBlank()) Note(root.pathHint, modifier = Modifier.padding(start = 4.dp))
        }
        if (vm.foldersError.isNotBlank()) Note(vm.foldersError, C.redText, Modifier.padding(start = 4.dp))
        if (made.isNotBlank()) SelectionContainer {
            Text(made, style = T.subhead, color = C.label, modifier = Modifier.padding(start = 4.dp).semantics { liveRegion = LiveRegionMode.Polite })
        }
        if (l.entries.isEmpty()) Note(if (vm.foldersLoading) "Loading…" else "No folders here yet.", modifier = Modifier.padding(start = 4.dp))
        else Group(header = if (l.path.isBlank()) "Folders" else "Folders in ${l.path}",
            footer = if (l.entries.any { it.kids }) "A folder with an arrow opens; any other folder is chosen." else "") {
            l.entries.forEachIndexed { i, e ->
                if (i > 0) Hairline(52.dp)
                val lit = chosen != null && chosen == e.key
                val opens = e.kids && l.path.isBlank()
                Row(Modifier.fillMaxWidth().defaultMinSize(minHeight = 52.dp).animatePlacement(i)
                    .clickable(enabled = !vm.foldersLoading, role = Role.Button) {
                        if (opens) vm.browseFolders(l.root, e.name) else if (e.key.isNotBlank()) onPick(e.key, e.name, at)
                    }
                    .semantics {
                        selected = lit
                        contentDescription = (if (opens) "Open ${e.name}" else "Choose ${e.name}") + if (e.git) ", a git repository" else ""
                    }
                    .padding(horizontal = 16.dp, vertical = 10.dp), verticalAlignment = Alignment.CenterVertically) {
                    Icon(Lucide.folder, null, tint = C.accentText, modifier = Modifier.size(22.dp))
                    Spacer(Modifier.width(14.dp))
                    Text(e.name, style = T.body, color = C.label, modifier = Modifier.weight(1f), maxLines = 2)
                    if (e.git) GitTag()
                    if (lit) { Spacer(Modifier.width(8.dp)); Icon(Lucide.check, "Chosen", tint = C.accentText, modifier = Modifier.size(20.dp)) }
                    if (opens) { Spacer(Modifier.width(8.dp)); Icon(Lucide.chevronRight, null, tint = C.label2, modifier = Modifier.size(18.dp)) }
                }
            }
        }
        if (l.hereKey.isNotBlank()) {
            val hereName = l.here.ifBlank { if (l.path.isBlank()) rootName else l.path }
            val lit = chosen == l.hereKey
            LButton(if (lit) "Using $hereName" else "Use $hereName", Modifier.fillMaxWidth(), Btn.TINTED,
                icon = if (lit) Lucide.check else null, description = "Start the task in $hereName") {
                onPick(l.hereKey, hereName, if (l.path.isBlank()) (root.pathHint.ifBlank { rootName }) else rootName)
            }
        }
        if (l.canCreate) {
            if (!making) LButton("New Folder", style = Btn.PLAIN, icon = Lucide.folderPlus, description = "Make a new folder in $at") { making = true; refused = "" }
            Expand(making) {
                LCard(Modifier.bringIntoViewRequester(bring)) {
                    Text("New folder in $at", style = T.headline, color = C.label, modifier = Modifier.semantics { heading() })
                    val problem = app.luke.phone.cards.FolderName.problem(name, strict = false)
                    fun go() {
                        if (!vm.folderBusy && app.luke.phone.cards.FolderName.ok(name))
                            vm.makeFolder(name, git, github, onError = { refused = it }) { m ->
                                making = false; name = ""; onPick(m.key, m.name, at)
                                made = app.luke.phone.cards.FolderName.madeLine(m.name, m.git, m.note,
                                    m.githubUrl, m.githubNote) + if (m.githubUrl.isNotBlank()) "\n${m.githubUrl}" else ""
                            }
                    }
                    // The whole form (its note and buttons too) stays above the keyboard while the name is typed.
                    LField(name, { name = it.take(80); refused = ""; showForm() }, "Folder name", Modifier.fillMaxWidth(), singleLine = true,
                        keyboard = KeyboardOptions(autoCorrectEnabled = false, imeAction = ImeAction.Done),
                        actions = KeyboardActions(onDone = { go() }),
                        error = problem.isNotEmpty() || refused.isNotEmpty(), label = "Folder name", onFocus = { if (it) showForm() })
                    when {
                        problem.isNotEmpty() -> Note(problem, C.redText)
                        refused.isNotEmpty() -> Note(refused, C.redText)
                        else -> Note("Letters, numbers, spaces and - _ are fine; 64 characters at most.")
                    }
                    Box(Modifier.fillMaxWidth().clip(GroupShape).background(C.fill2)) {
                        Column {
                            SwitchRow("Start a git repository", git, "Runs git init in the new folder.") { git = it; if (!it) github = false }
                            val gh = l.github
                            app.luke.phone.cards.FolderName.githubSwitch(gh?.ready, gh?.user ?: "", gh?.why ?: "", git, github)?.let { s ->
                                Hairline()
                                SwitchRow("Create a private GitHub repo", s.on, s.footnote, enabled = s.enabled) { github = it }
                            }
                        }
                    }
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                        LButton(if (vm.folderBusy) "Making…" else "Make Folder", style = Btn.TINTED, icon = Lucide.folderPlus,
                            enabled = !vm.folderBusy && app.luke.phone.cards.FolderName.ok(name)) { go() }
                        LButton("Cancel", style = Btn.PLAIN, enabled = !vm.folderBusy) { making = false; name = ""; refused = "" }
                    }
                }
            }
        }
    }
}

/** A quiet "git" mark for a folder that is a repository. */
@Composable
private fun GitTag() {
    Text("git", style = T.caption, color = C.label2,
        modifier = Modifier.clip(CircleShape).background(C.fill2).padding(horizontal = 8.dp, vertical = 2.dp).clearAndSetSemantics { })
}

@Composable
private fun Chip(text: String, lit: Boolean, onClick: () -> Unit) {
    Box(Modifier.height(40.dp).clip(CircleShape).background(if (lit) C.accentFill else C.fill2)
        .clickable(role = Role.RadioButton, onClick = onClick).semantics { selected = lit }
        .padding(horizontal = 16.dp), contentAlignment = Alignment.Center) {
        Text(text, style = T.subhead.copy(fontWeight = if (lit) FontWeight.SemiBold else FontWeight.Normal), color = if (lit) Color.White else C.label)
    }
}

/** Two to five equal choices are a segmented control; more are chips that wrap. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun ChoiceGroup(title: String, values: List<String>, cur: String, label: (String) -> String, set: (String) -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Text(title, style = T.footnote, color = C.label2, modifier = Modifier.padding(start = 4.dp))
        if (values.size in 2..4) Segmented(values.map { it to label(it) }, cur, set)
        else FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            values.forEach { v -> Chip(label(v), v == cur) { set(v) } }
        }
    }
}

// ---------------------------------------------------------------------------- what changed

@Composable
fun ChangesScreen(vm: LukeViewModel) {
    val c = vm.changes
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp), verticalArrangement = Arrangement.spacedBy(20.dp)) {
        BackRow("Back") { vm.closeChanges() }
        Row(verticalAlignment = Alignment.Bottom) {
            Text(c?.name?.ifBlank { null } ?: "What changed", style = T.largeTitle, color = C.label, modifier = Modifier.weight(1f).semantics { heading() })
        }
        if (c != null && c.branch.isNotBlank()) Note("Branch ${c.branch}")
        when {
            c == null -> SkeletonRows(3, "Reading the project")
            c.needAccess -> StateCard("Not allowed yet", c.message.ifBlank { "Luke isn't allowed to read this project." }, Tone.WAIT) {
                LButton("Allow Luke to Read ${c.name}", style = Btn.FILLED) { vm.allowReading() }
                Note("Read-only: commits, changed files and diffs. Files that look secret (.env, keys) are never shown.")
            }
            !c.ok && c.message.isNotBlank() -> StateCard("Can't read it", c.message, Tone.BAD)
            !c.git -> StateCard("Not a git project", "There are no commits to show.")
            else -> {
                Group(header = "Uncommitted · ${c.files.size}", footer = if (c.files.isEmpty()) "Nothing uncommitted." else "") {
                    c.files.forEachIndexed { i, f ->
                        if (i > 0) Hairline(56.dp)
                        Row(Modifier.fillMaxWidth().defaultMinSize(minHeight = 48.dp).clickable(role = Role.Button) { vm.openDiff(f.path) }
                            .padding(horizontal = 16.dp, vertical = 10.dp), verticalAlignment = Alignment.CenterVertically) {
                            val code = f.code.ifBlank { "M" }
                            Text(code, style = T.mono, color = if (code.contains("D")) C.redText else if (code.contains("?") || code.contains("A")) C.greenText else C.orangeText,
                                modifier = Modifier.width(40.dp))
                            Text(f.path, style = T.monoSmall, color = C.label, modifier = Modifier.weight(1f), maxLines = 2)
                            Icon(Lucide.chevronRight, null, tint = C.label2, modifier = Modifier.size(18.dp))
                        }
                    }
                    if (c.files.isNotEmpty()) { Hairline(); LButton("All Changes", Modifier.fillMaxWidth(), Btn.PLAIN) { vm.openDiff() } }
                }
                Group(header = "Recent commits") {
                    c.commits.forEachIndexed { i, k ->
                        if (i > 0) Hairline()
                        Row(Modifier.fillMaxWidth().clickable(role = Role.Button) { vm.openDiff(commit = k.sha) }.padding(horizontal = 16.dp, vertical = 10.dp),
                            verticalAlignment = Alignment.CenterVertically) {
                            Column(Modifier.weight(1f)) {
                                Text(k.subject, style = T.body, color = C.label, maxLines = 2)
                                Text("${k.short} · ${k.whenText}", style = T.footnote, color = C.label2)
                            }
                            Icon(Lucide.chevronRight, null, tint = C.label2, modifier = Modifier.size(18.dp))
                        }
                    }
                }
            }
        }
    }
}

@Composable
fun DiffScreen(vm: LukeViewModel) {
    val d = vm.diffText
    Column(Modifier.fillMaxSize()) {
        Column(Modifier.fillMaxWidth().background(C.bg2).padding(bottom = 8.dp)) {
            BackRow("Changes") { vm.backToChanges() }
            Text(d?.title?.ifBlank { null } ?: "Diff", style = T.monoSmall, color = C.label, maxLines = 2, modifier = Modifier.padding(horizontal = 16.dp))
        }
        Box(Modifier.fillMaxWidth().height(0.5.dp).background(C.separator))
        Box(Modifier.weight(1f).fillMaxWidth()) {
            when {
                d == null -> Box(Modifier.padding(16.dp)) { SkeletonRows(2, "Reading the diff") }
                !d.ok && d.message.isNotBlank() -> Box(Modifier.padding(16.dp)) { StateCard("Can't show it", d.message, Tone.BAD) }
                else -> Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).horizontalScroll(rememberScrollState()).padding(12.dp)) {
                    SelectionContainer {
                        Column {
                            d.text.lines().take(4000).forEach { ln ->
                                val (fg, bg) = when {
                                    ln.startsWith("+++") || ln.startsWith("---") -> C.label2 to Color.Transparent
                                    ln.startsWith("+") -> C.greenText to C.wash(C.green)
                                    ln.startsWith("-") -> C.redText to C.wash(C.red)
                                    ln.startsWith("@@") -> C.purpleText to Color.Transparent
                                    ln.startsWith("diff ") || ln.startsWith("commit ") -> C.accentText to Color.Transparent
                                    else -> C.label to Color.Transparent
                                }
                                Text(ln.ifEmpty { " " }, style = T.monoSmall, color = fg, softWrap = false, modifier = Modifier.background(bg))
                            }
                            if (d.truncated) Note("Cut short: it is long. Read the rest at the PC.", C.orangeText)
                        }
                    }
                }
            }
        }
    }
}

// ---------------------------------------------------------------------------- settings: remote access

@Composable
fun AwaySettings(vm: LukeViewModel) {
    val st = vm.status
    // (2026-12-19) Away mode itself is a switch at the top of Settings; this group (under More) keeps the rest
    Group(header = "While you're away", footer = if (st?.away?.guard == false) ""       // 1.3.1: promised only when the check is there; the switch's own line says when it isn't
        else "Away mode: risky commands (force pushes, hard resets, recursive deletes, publishing) wait " +
        "for your answer in every session, even in auto mode. Everything else carries on.") {
        SwitchRow("Keep my PC awake", st?.away?.stayAwake == true,
            if (st?.power?.awake == true) "Awake now: ${st.power.why}." else "Luke already keeps it awake while a session is working.",
            enabled = st != null && vm.working.isEmpty()) { vm.setStayAwake(it) }
        if ((st?.wol ?: emptyList()).isNotEmpty() || vm.conn != app.luke.phone.Conn.ONLINE) {
            Hairline()
            LButton("Wake PC", Modifier.fillMaxWidth(), Btn.PLAIN, icon = Lucide.power, description = "Send a wake signal to your PC") { vm.wakePc() }
            val wired = st?.wol?.firstOrNull { !it.wifi }
            Note(when {
                wired != null -> "From your home network. The PC's wired adapter (${wired.adapter}) must allow waking${if (wired.magic.isNotBlank()) " (Windows says: ${wired.magic})" else ""}, and so must its BIOS."
                st?.wol?.isNotEmpty() == true -> "Your PC is on Wi-Fi only; most PCs can't be woken over Wi-Fi."
                else -> "Works from your home network once Luke has told this phone your PC's details."
            }, modifier = Modifier.padding(start = 16.dp, end = 16.dp, bottom = 12.dp))
        }
    }
}

@Composable
fun PhoneSettings(vm: LukeViewModel) {
    val ctx = LocalContext.current
    Group(header = "This phone") {
        SwitchRow("Live notifications", vm.liveOn, "Keeps one connection to Luke open, so notifications arrive at once. A small \"Luke connected\" notification shows it.") { vm.setLive(it) }
        val pm = ctx.getSystemService(PowerManager::class.java)
        if (vm.liveOn && pm?.isIgnoringBatteryOptimizations(ctx.packageName) == false) {
            Hairline()
            LButton("Let It Run in the Background", Modifier.fillMaxWidth(), Btn.PLAIN) {
                runCatching {
                    ctx.startActivity(Intent(SysSettings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, Uri.parse("package:" + ctx.packageName)))
                }
            }
            Note("Without this, the phone's battery saver may close the connection.", C.orangeText, Modifier.padding(start = 16.dp, end = 16.dp, bottom = 12.dp))
        }
        Hairline()
        SwitchRow("Fingerprint lock", vm.lockOn, "Asks for your fingerprint (or the phone's PIN) when Luke comes back after five minutes.") { vm.setLock(it) }
    }
}

@Composable
fun DesktopSettings(vm: LukeViewModel) {
    val ctx = LocalContext.current
    Group(header = "The whole desktop", footer = "For anything outside Claude sessions. Windows 11 Home can't host Remote Desktop; Chrome Remote Desktop works with it.") {
        LButton("Open Chrome Remote Desktop", Modifier.fillMaxWidth(), Btn.PLAIN) {
            val pkg = "com.google.chromeremotedesktop"
            val i = ctx.packageManager.getLaunchIntentForPackage(pkg)
                ?: Intent(Intent.ACTION_VIEW, Uri.parse("market://details?id=$pkg"))
            try { ctx.startActivity(i) } catch (e: ActivityNotFoundException) {
                runCatching { ctx.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse("https://play.google.com/store/apps/details?id=$pkg"))) }
            }
        }
    }
}

// ---------------------------------------------------------------------------- 1.3 (2026-12-21): Settings > More

/** The connections set up on the PC: each a switch (shown at once, put back with a toast if the PC refuses). Nothing is
 *  added, edited or tested here. */
@Composable
fun ConnectionSettings(vm: LukeViewModel) {
    LaunchedEffect(Unit) { vm.loadConnections() }
    val cs = vm.connections ?: return
    if (cs.isEmpty()) return
    val nowS = System.currentTimeMillis() / 1000.0
    Group(header = "Connections", footer = "Add or change connections on the PC.") {
        cs.forEachIndexed { i, c ->
            if (i > 0) Hairline()
            val (line, bad) = app.luke.phone.cards.Day.connLine(c, nowS)
            Row(
                Modifier.fillMaxWidth().defaultMinSize(minHeight = 52.dp)
                    .toggleable(value = c.on, role = Role.Switch) { vm.toggleConnection(c, it) }
                    .semantics { stateDescription = if (c.on) "On" else "Off" }
                    .padding(horizontal = 16.dp, vertical = 10.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                    Text(c.name, style = T.body, color = C.label)
                    val kind = line.substringBefore(" · ")
                    val last = line.substringAfter(" · ", "")
                    Row {
                        Text(kind, style = T.footnote, color = C.label2)
                        if (last.isNotBlank()) Text(" · $last", style = T.footnote, color = if (bad) C.redText else C.label2)
                    }
                }
                Spacer(Modifier.width(12.dp))
                LSwitch(c.on)
            }
        }
    }
}

/** What is set to run at a time, each with ✕ to cancel it. Schedules are made by asking Luke. */
@Composable
fun ScheduledSettings(vm: LukeViewModel) {
    LaunchedEffect(Unit) { vm.refreshSchedule() }
    val ts = vm.schedule?.timed.orEmpty()
    if (ts.isEmpty()) return
    Group(header = "Scheduled", footer = "Ask Luke to schedule work; cancel it here.") {
        ts.forEachIndexed { i, t ->
            if (i > 0) Hairline()
            Row(Modifier.fillMaxWidth().padding(start = 16.dp, end = 4.dp, top = 8.dp, bottom = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                    LongLine(t.line, T.body, C.label, maxChars = 90)
                    if (t.nextLabel.isNotBlank()) Text("Next: ${t.nextLabel}", style = T.footnote, color = C.label2)
                }
                LIconButton(Lucide.x, "Cancel: ${t.line}", tint = C.label2) { vm.dropScheduled(t) }
            }
        }
    }
}

@Composable
fun RecordLink(vm: LukeViewModel) {
    Group(header = "Record") {
        Row(Modifier.fillMaxWidth().defaultMinSize(minHeight = 52.dp).clickable(role = Role.Button) { vm.openRecord() }
            .padding(horizontal = 16.dp, vertical = 10.dp), verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                Text("Record", style = T.body, color = C.label)
                Text("What Luke did, and what left the PC", style = T.footnote, color = C.label2)
            }
            Icon(Lucide.chevronRight, null, tint = C.label3, modifier = Modifier.size(18.dp))
        }
    }
}

/** The record, read only: what Luke did (Actions) and which requests left the PC (Sent out). Undo is at the PC. */
@Composable
fun RecordScreen(vm: LukeViewModel) {
    val d = vm.ledger
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
        BackRow("Settings") { vm.screen = app.luke.phone.Screen.SETTINGS }
        Text("Record", style = T.largeTitle, color = C.label, modifier = Modifier.semantics { heading() })
        if (d != null) Text(app.luke.phone.cards.Day.recordSentence(d.today), style = T.subhead, color = C.label2,
            modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite })
        Segmented(listOf("actions" to "Actions", "sent" to "Sent out"), vm.ledgerTab, { vm.setLedger(tab = it) })
        Segmented(listOf("1" to "Today", "7" to "7 days", "30" to "30 days"), vm.ledgerDays.toString(), { vm.setLedger(days = it.toInt()) })
        val shown = d?.takeIf { it.tab == vm.ledgerTab && it.days == vm.ledgerDays }
        when {
            shown == null && vm.ledgerError.isNotBlank() -> StateCard("The record is unavailable", vm.ledgerError, Tone.BAD)
            shown == null -> SkeletonRows(3, "Reading the record")
            shown.items.isEmpty() -> StateCard(if (vm.ledgerTab == "sent") "Nothing left this PC" else "Nothing done for you",
                if (vm.ledgerTab == "sent") "No request left this PC in that time." else "Luke did nothing for you in that time.")
            else -> Group {
                shown.items.forEachIndexed { i, e ->
                    if (i > 0) Hairline()
                    val time = if (vm.ledgerDays == 1) e.tHm.ifBlank { clock(e.t) } else e.tLabel.ifBlank { e.tHm }
                    GroupRow {
                        Row(verticalAlignment = Alignment.Top) {
                            Text(time, style = T.footnote, color = C.label2, modifier = Modifier.width(if (vm.ledgerDays == 1) 52.dp else 112.dp))
                            if (vm.ledgerTab == "sent") {
                                Text(app.luke.phone.cards.Day.purposeWord(e.purpose), style = T.body, color = C.label, modifier = Modifier.weight(1f))
                                if (e.profile) Text("Profile shared", style = T.caption, color = C.orangeText)
                            } else {
                                Text(e.line, style = T.body, color = if (e.undone) C.label2 else C.label, modifier = Modifier.weight(1f),
                                    textDecoration = if (e.undone) androidx.compose.ui.text.style.TextDecoration.LineThrough else null)
                                val w = app.luke.phone.cards.Day.resultWord(e)
                                if (w.isNotBlank()) Text(w, style = T.caption, color = if (e.undone) C.label2 else if (e.result == "asked") C.orangeText else C.redText)
                            }
                        }
                        if (vm.ledgerTab == "sent") {
                            Note(app.luke.phone.cards.Day.sentLine(e))
                            if (e.sources.isNotEmpty()) Note("From " + e.sources.joinToString(", "))
                            if (e.withheld.isNotEmpty()) Note("Held back: " + e.withheld.joinToString(", "))
                        } else {
                            if (e.said.isNotBlank()) Note("Your words: “${e.said}”")
                            val who = app.luke.phone.cards.Day.whoLine(e)
                            if (who.isNotBlank()) Note(who)
                        }
                    }
                }
            }
        }
        Note("Undo at the PC, in Luke's Record.", modifier = Modifier.padding(horizontal = 16.dp))
    }
}
