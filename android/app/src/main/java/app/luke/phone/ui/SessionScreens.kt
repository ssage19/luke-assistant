package app.luke.phone.ui

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.EnterTransition
import androidx.compose.animation.ExitTransition
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.slideInVertically
import androidx.compose.animation.slideOutVertically
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectHorizontalDragGestures
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import app.luke.phone.Graph
import app.luke.phone.LukeViewModel
import app.luke.phone.api.PromptCard
import app.luke.phone.api.PromptOption
import app.luke.phone.api.SessionMsg
import app.luke.phone.api.SessionRow
import app.luke.phone.cards.Cards
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

// ============================================================================ SESSIONS (2026-12-16; restyled 2026-12-18)
// The open sessions, and one session's conversation with a box to type into it. What is typed there goes in as written,
// at once. A prompt Claude Code shows (a question from the session, a permission) is drawn the way the CLI draws it and
// answered with a tap on its option, which presses that number in the session, as a key would.

private data class StateLook(val word: String, val dot: Color, val ink: Color)

private fun stateWord(state: String, needs: Boolean): StateLook = when {
    state == "prompt" -> StateLook("Asking you", C.orange, C.orangeText)
    needs -> StateLook("Waiting for you", C.orange, C.orangeText)
    state == "working" -> StateLook("Working", C.green, C.greenText)
    state == "input" -> StateLook("Ready", C.label2, C.label2)
    else -> StateLook("Open in a window", C.label2, C.label2)
}

@Composable
fun SessionsScreen(vm: LukeViewModel) {
    val ctx = LocalContext.current
    val rows = vm.sessions
    var filter by rememberSaveable { mutableStateOf("") }
    val recentIds = remember(rows.size) { Graph.settings(ctx).recentSessions.map { it.first } }
    val recent = recentIds.mapNotNull { id -> rows.firstOrNull { it.id == id } }.take(3)
    val shown = if (filter.isBlank()) rows
        else rows.mapNotNull { r -> fuzzy(filter, r.name)?.let { r to it } ?: fuzzy(filter, r.folder)?.let { r to it + 1 } }.sortedBy { it.second }.map { it.first }
    LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
        item {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text("Sessions", style = T.largeTitle, color = C.label, modifier = Modifier.weight(1f).semantics { heading() })
                LButton("New Task", style = Btn.PLAIN, icon = Lucide.plus, description = "Start new work in a project") { vm.openNewTask() }
            }
        }
        // (2026-12-19) the inbox group left this screen: the Luke tab's cards and Projects show the same questions
        if (rows.size >= 4) item {
            LField(filter, { filter = it }, "Filter sessions", Modifier.fillMaxWidth(), singleLine = true, description = "Filter sessions by name")
        }
        if (rows.isEmpty()) item {
            if (!vm.sessionsLoaded) SkeletonRows(3, "Loading sessions")
            else StateCard("Nothing open", "No Claude session is open on the PC. Ask Luke to open a project, and it shows here.", Tone.GOOD)
        }
        if (filter.isBlank() && recent.isNotEmpty() && rows.size > 1) item(key = "recent") {
            Group(header = "Recent") {
                recent.forEachIndexed { i, r ->
                    androidx.compose.foundation.layout.Column(Modifier.reveal("sessions", i)) { if (i > 0) Hairline(); SessionRowItem(vm, r, shared = false) }
                }
            }
        }
        if (shown.isNotEmpty()) item(key = "all") {
            Group(header = if (filter.isNotBlank()) "${shown.size} of ${rows.size}" else if (recent.isNotEmpty() && rows.size > 1) "Open on the PC" else "") {
                // (2026-12-19) rows glide to their new places as the filter or the states change (motion 4); the first
                // list fades up row by row (8)
                shown.forEachIndexed { i, r ->
                    androidx.compose.runtime.key(r.id) {
                        androidx.compose.foundation.layout.Column(Modifier.animatePlacement(i).reveal("sessions", i + recent.size)) {
                            if (i > 0) Hairline(); SessionRowItem(vm, r, shared = true)
                        }
                    }
                }
            }
        } else if (rows.isNotEmpty()) item { Note("No session matches “$filter”.", modifier = Modifier.padding(start = 16.dp)) }
    }
}

@Composable
private fun SessionRowItem(vm: LukeViewModel, r: SessionRow, shared: Boolean) {
    val look = stateWord(r.state, r.needsYou)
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
        if (needs) StatusWord(look.word, look.dot, look.ink) else Text(look.word, style = T.footnote, color = C.label2)
        Spacer(Modifier.width(6.dp))
        Icon(Lucide.chevronRight, null, tint = C.label2, modifier = Modifier.size(18.dp))
    }
}

@Composable
fun SessionScreen(vm: LukeViewModel) {
    val v = vm.session
    val row = vm.sessions.firstOrNull { it.id == vm.sessionId }
    val name = v?.name?.ifBlank { null } ?: row?.name ?: "Session"
    val state = v?.state ?: row?.state ?: "open"
    val prompt = v?.prompt
    val needs = (v?.questions?.isNotEmpty() == true) || state == "prompt"
    var text by rememberSaveable(vm.sessionId) { mutableStateOf("") }
    val focus = remember { FocusRequester() }
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    var askEnd by remember(vm.sessionId) { mutableStateOf(false) }
    // Shown at once: what you typed ("Sending…") and the option you chose ("Answered"), corrected if the server says no.
    var pending by remember(vm.sessionId) { mutableStateOf<String?>(null) }
    var pendingFailed by remember(vm.sessionId) { mutableStateOf(false) }
    var chosen by remember(vm.sessionId, prompt?.sig) { mutableIntStateOf(0) }
    var hidePrompt by remember(vm.sessionId, prompt?.sig) { mutableStateOf(false) }
    LaunchedEffect(vm.sessionId, name) {
        vm.sessionId?.let { Graph.settings(ctx).noteRecent(it, name) }
        row?.projectId?.takeIf { it.isNotBlank() }?.let { Graph.settings(ctx).lastProject = it }
    }
    LaunchedEffect(vm.sessionError) { if (vm.sessionError.isNotBlank()) { chosen = 0; if (pending != null) pendingFailed = true } }
    fun send(bytes: ByteArray?, fname: String) {
        if (bytes == null) { vm.toast("That file couldn't be read."); return }
        vm.upload(bytes, fname, text) { ok -> if (ok) text = "" }
    }
    val pickPhoto = rememberLauncherForActivityResult(ActivityResultContracts.PickVisualMedia()) { uri ->
        if (uri != null) scope.launch { val b = withContext(Dispatchers.IO) { readPhoto(ctx, uri) }; send(b, "photo") }
    }
    // 1.2.1: a picture taken now, by the phone's camera app, into a file of ours it may write through a FileProvider.
    var shotPath by rememberSaveable(vm.sessionId) { mutableStateOf("") }
    val takePhoto = rememberLauncherForActivityResult(ActivityResultContracts.TakePicture()) { ok ->
        val f = shotPath.takeIf { it.isNotBlank() }?.let { java.io.File(it) }
        shotPath = ""
        if (f != null) scope.launch {
            val b = if (ok && f.length() > 0) withContext(Dispatchers.IO) { readPhoto(ctx, android.net.Uri.fromFile(f)) } else null
            withContext(Dispatchers.IO) { f.delete() }
            if (ok) send(b, "photo")
        }
    }
    fun shoot() {
        val f = runCatching { cameraFile(ctx) }.getOrNull() ?: run { vm.toast("The phone has no room for a photo."); return }
        val uri = androidx.core.content.FileProvider.getUriForFile(ctx, ctx.packageName + ".files", f)
        shotPath = f.absolutePath
        try { takePhoto.launch(uri) } catch (_: android.content.ActivityNotFoundException) {
            shotPath = ""; f.delete(); vm.toast("This phone has no camera app.")
        }
    }
    // 1.2.1: any kind Luke takes, from the phone or from a cloud provider in the picker (Google Drive among them).
    val pickFile = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) scope.launch {
            val p = withContext(Dispatchers.IO) { readDocument(ctx, uri) }
            if (p.problem.isNotBlank()) vm.toast(p.problem) else send(p.bytes, p.name)
        }
    }
    val list = rememberLazyListState()
    val msgs = v?.messages ?: emptyList()
    LaunchedEffect(msgs.size, pending) {
        val p = pending ?: return@LaunchedEffect
        if (msgs.any { it.role == "user" && it.text.trim().contains(p.trim()) }) { pending = null; pendingFailed = false }
    }
    val count = msgs.size + (if (pending != null) 1 else 0)
    LaunchedEffect(count, msgs.lastOrNull()?.text?.length) { if (count > 0) list.scrollToItem(count - 1 + (if (msgs.size >= vm.sessionN && vm.sessionN < 200) 1 else 0)) }

    // What the box at the bottom does: type into the session, or answer its question in your own words.
    val free = prompt?.takeIf { it.sure }?.freeOption
    val atPrompt = state == "prompt" && prompt != null
    val canType = !atPrompt || free != null
    val staged = atPrompt && !hidePrompt

    Column(Modifier.fillMaxSize().sharedSession(vm.sessionId).background(C.bg)) {
        // navigation bar of the session: back, its name and state, its actions (one plain, the rest under More)
        Column(Modifier.fillMaxWidth().background(C.bg2)) {
            Row(Modifier.fillMaxWidth().padding(horizontal = 4.dp, vertical = 2.dp), verticalAlignment = Alignment.CenterVertically) {
                LButton("Sessions", style = Btn.PLAIN, icon = Lucide.chevronLeft, description = "Back to the sessions") { vm.closeSession() }
                Spacer(Modifier.weight(1f))
                val pid = row?.projectId ?: ""
                if (state == "working") LButton("Stop", style = Btn.DESTRUCTIVE, icon = Lucide.square, description = "Stop what $name is doing (Esc)") { vm.interruptSession() }
                else if (pid.isNotBlank()) LButton("Changes", style = Btn.PLAIN, icon = Lucide.gitCompare, description = "What changed in $name") { vm.openChanges(pid) }
                val more = buildList {
                    if (state == "working" && pid.isNotBlank()) add("Changes" to { vm.openChanges(pid) })
                    // 1.3: hand it to the PC with what is in the box (never sent: it waits in the PC's box)
                    val sid = vm.sessionId.orEmpty()
                    if (sid.startsWith("host:") || pid.isNotBlank()) add("Continue on PC" to {
                        if (sid.startsWith("host:")) vm.handoff(sessionId = sid, draft = text) else vm.handoff(projectId = pid, draft = text)
                    })
                    if (row?.hosted != false) add("End Session…" to { askEnd = true })
                }
                MoreMenu(more, "More actions for $name")
            }
            Column(Modifier.padding(start = 16.dp, end = 16.dp, bottom = 10.dp)) {
                Text(name, style = T.title3, color = C.label, maxLines = 1, modifier = Modifier.semantics { heading() })
                // (2026-12-19) the summary line carries the state; at a prompt the card below says it, so nothing here
                val gone = vm.sessionError.startsWith("That session")
                val sum = Cards.summary(row?.let { r -> r.copy(state = state, questions = v?.questions ?: r.questions) } ?: v?.let {
                    SessionRow(id = it.id, name = it.name, folder = it.folder, state = it.state, questions = it.questions)
                }, prompt, vm.board, vm.sessions, gone)
                if (sum.isNotBlank() && !atPrompt) Box(Modifier.padding(top = 4.dp)) { LongLine(sum, T.subhead, C.label2) }
            }
            if (askEnd) Column(Modifier.fillMaxWidth().padding(horizontal = 16.dp).padding(bottom = 12.dp).clip(GroupShape).background(C.cell).padding(12.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("End $name? Claude Code closes; the conversation is kept and can be reopened.", style = T.subhead, color = C.label)
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    LButton("Cancel", Modifier.weight(1f), Btn.TINTED) { askEnd = false }
                    LButton("End Session", Modifier.weight(1f), Btn.DESTRUCTIVE) { askEnd = false; vm.endSession() }
                }
            }
            Box(Modifier.fillMaxWidth().height(0.5.dp).background(C.separator))
        }
        var drag by remember { mutableStateOf(0f) }
        Box(Modifier.weight(1f).fillMaxWidth().pointerInput(vm.sessionId) {
            // swipe sideways to the next or previous open session
            detectHorizontalDragGestures(onDragStart = { drag = 0f }, onHorizontalDrag = { _, dx -> drag += dx },
                onDragEnd = { if (kotlin.math.abs(drag) > 140.dp.toPx()) vm.stepSession(if (drag < 0) 1 else -1); drag = 0f })
        }) {
            LazyColumn(Modifier.fillMaxSize(), state = list, contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(18.dp)) {
                if (msgs.size >= vm.sessionN && vm.sessionN < 200) item { LButton("Load Earlier", Modifier.fillMaxWidth(), Btn.PLAIN) { vm.loadEarlier() } }
                if (v == null) item { SkeletonRows(2, "Reading the conversation") }
                else if (msgs.isEmpty() && prompt == null && pending == null) item { StateCard("Nothing said yet", "Type below to start it off.", Tone.GOOD) }
                items(msgs.size) { i -> MsgLine(msgs[i]) }
                pending?.let { p -> item(key = "pending") {
                    Column(Modifier.semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite }) {
                        Row { Text("You", style = T.caption, color = C.label2); Spacer(Modifier.width(8.dp))
                            Text(if (pendingFailed) "Not sent" else "Sending…", style = T.caption.copy(fontWeight = FontWeight.Normal),
                                color = if (pendingFailed) C.redText else C.label2) }
                        Spacer(Modifier.height(4.dp)); Text(p, style = T.body, color = C.label)
                    }
                } }
                if (state == "working") item { StatusWord("Claude is working…", C.purple, C.purpleText) }
                if (atPrompt && hidePrompt) item { Spacer(Modifier.height(8.dp)) }
            }
            // Stage the focus: while Claude Code asks, the conversation dims and the question sits over it, its
            // options under it. A tap on the dimmed part hides the card to read; "Show the question" brings it back.
            Scrim(staged, onTap = { hidePrompt = true }, description = "Hide the question to read the conversation")
            Sheet(staged, Modifier.align(Alignment.BottomCenter), rise = 3) {
                if (prompt != null) {
                    val reveal = remember(prompt.sig) { Seen.fresh("prompt", prompt.sig) }
                    PromptBlock(prompt, vm.sessionBusy, chosen, Modifier.maskReveal(reveal),
                        onPick = { o -> if (o.free) runCatching { focus.requestFocus() } else { chosen = o.n; vm.answerPrompt(prompt.sig, o.n) { ok -> if (!ok) chosen = 0 } } })
                }
            }
            if (atPrompt && hidePrompt) LButton("Show the Question", Modifier.align(Alignment.BottomCenter).padding(bottom = 8.dp), Btn.TINTED) { hidePrompt = false }
        }
        // pinned: the box to type into the session never scrolls away
        Column(Modifier.fillMaxWidth().background(C.bg2)) {
            Box(Modifier.fillMaxWidth().height(0.5.dp).background(C.separator))
            Column(Modifier.fillMaxWidth().padding(10.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                if (vm.sessionError.isNotBlank()) Note(vm.sessionError, C.redText)
                val hint = when {
                    free != null -> "Or type your own answer"
                    atPrompt -> "Choose an answer above"
                    else -> "Write to $name"
                }
                Row(verticalAlignment = Alignment.Bottom) {
                    if (!atPrompt) {
                        AttachMenu(enabled = !vm.sessionBusy, name = name,
                            camera = { shoot() },
                            photo = { pickPhoto.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly)) },
                            file = { pickFile.launch(app.luke.phone.cards.Attach.PICKER_TYPES) })
                        Spacer(Modifier.width(4.dp))
                    }
                    LField(text, { text = it }, hint, Modifier.weight(1f).focusRequester(focus), minLines = 1,
                        enabled = !vm.sessionBusy && canType,
                        description = if (free != null) "Your own answer to $name's question" else "Message to $name")
                    Spacer(Modifier.width(8.dp))
                    if (free != null) LButton("Answer", style = Btn.FILLED, enabled = text.isNotBlank() && !vm.sessionBusy,
                        description = "Answer $name with what you typed") {
                        if (prompt != null) { chosen = free.n; vm.answerPrompt(prompt.sig, free.n, text) { ok -> if (ok) text = "" else chosen = 0 } }
                    } else LIconButton(Lucide.arrowUp, "Send to $name", tint = Color.White, fill = C.accentFill,
                        enabled = text.isNotBlank() && !vm.sessionBusy && canType) {
                        val t = text
                        pending = t; pendingFailed = false
                        vm.sendToSession(t) { ok -> if (ok) text = "" else pendingFailed = true }
                    }
                }
                Note(if (state == "working") "It is working: what you send waits until it is free." else if (free != null) "Your words answer the question above." else "Goes straight in, as typed.")
            }
            Spacer(Modifier.navigationBarsPadding())
        }
    }
}

/** Attach a photo or a file: a labelled button with the three choices under it. */
@Composable
private fun AttachMenu(enabled: Boolean, name: String, camera: () -> Unit, photo: () -> Unit, file: () -> Unit) {
    var open by remember { mutableStateOf(false) }
    Box {
        LIconButton(Lucide.paperclip, "Attach a photo or a file for $name", tint = C.accentText, enabled = enabled) { open = true }
        DropdownMenu(open, onDismissRequest = { open = false }, containerColor = C.cell) {
            DropdownMenuItem(text = { Text("Take Photo", style = T.body, color = C.label) },
                leadingIcon = { Icon(Lucide.camera, null, tint = C.accentText) }, onClick = { open = false; camera() })
            DropdownMenuItem(text = { Text("Photo Library", style = T.body, color = C.label) },
                leadingIcon = { Icon(Lucide.image, null, tint = C.accentText) }, onClick = { open = false; photo() })
            DropdownMenuItem(text = { Text("File", style = T.body, color = C.label) },
                leadingIcon = { Icon(Lucide.paperclip, null, tint = C.accentText) }, onClick = { open = false; file() })
        }
    }
}

@Composable
private fun MsgLine(m: SessionMsg) {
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
            Text("CLAUDE", style = T.caption.copy(letterSpacing = androidx.compose.ui.unit.TextUnit(0.08f, androidx.compose.ui.unit.TextUnitType.Em)), color = C.accentText)
            Spacer(Modifier.height(4.dp))
            Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                blocks(m.text).forEach { (code, body) ->
                    if (code) Box(Modifier.fillMaxWidth().clip(ControlShape).background(C.cell2).horizontalScroll(rememberScrollState()).padding(10.dp)) {
                        SelectionContainer { Text(body, style = T.monoSmall, color = C.label, softWrap = false) }
                    } else SelectionContainer { Text(markdown(body), style = T.body, color = C.label) }
                }
            }
        }
    }
}

/**
 * A prompt as the CLI draws it: header, question, numbered options with ❯ on the marked one, descriptions under.
 * The option you tap shows "Answered" at once and pulses; if the session refuses, it goes back.
 */
@Composable
private fun PromptBlock(p: PromptCard, busy: Boolean, chosen: Int, modifier: Modifier = Modifier, onPick: (PromptOption) -> Unit) {
    val ask = p.kind == "ask"
    Column(
        modifier.fillMaxWidth().heightIn(max = 560.dp).padding(8.dp).clip(CardShape).background(C.cell)
            .border(0.5.dp, C.separator, CardShape)      // keeps the card's edge on a dimmed black background
            .verticalScroll(rememberScrollState()).padding(16.dp)
            .semantics { liveRegion = LiveRegionMode.Polite },
        verticalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        StatusWord(if (ask) "Claude is asking" else if (p.kind == "permission") "Permission" else "Claude Code is asking", C.orange, C.orangeText)
        if (p.title.isNotBlank()) Text(p.title, style = if (ask) T.subhead else T.headline, color = if (ask) C.label2 else C.label)
        if (p.command.isNotBlank()) ExactWords(p.command)
        p.detail.forEach { Text(it, style = T.subhead, color = C.label2) }
        if (p.question.isNotBlank()) Text(markdown(p.question), style = T.headline, color = C.label)
        Column(Modifier.fillMaxWidth().clip(GroupShape).background(C.cell2)) {
            p.options.forEachIndexed { i, o ->
                if (i > 0) Hairline(48.dp)
                OptionRow(o, enabled = p.sure && !p.blocked(o) && !busy && chosen == 0, answered = chosen == o.n, dim = p.blocked(o)) { onPick(o) }
            }
        }
        if (!p.sure) Note("I can't read this one with certainty, so it is answered at the PC.", C.orangeText)
        else if (chosen != 0) Note("Answered. Waiting for the session…")
        else if (p.cut) Note(Cards.CUT, C.orangeText)                      // 1.3.1: No can still be chosen
        else if (p.freeOption != null) Note("Tap an answer, or type your own below.")
    }
}

@Composable
private fun OptionRow(o: PromptOption, enabled: Boolean, answered: Boolean, dim: Boolean = false, onClick: () -> Unit) {
    val lit = o.selected
    Row(
        Modifier.fillMaxWidth().defaultMinSize(minHeight = 52.dp).pulse(answered)
            .then(if (answered) Modifier.background(C.wash(C.accent)) else Modifier)
            .clickable(enabled = enabled, role = Role.Button, onClick = onClick)
            .semantics {
                selected = lit
                contentDescription = "Option ${o.n}: ${o.label}. ${o.desc}"
                if (answered) stateDescription = "Answered"
            }
            .padding(horizontal = 12.dp, vertical = 12.dp),
        verticalAlignment = Alignment.Top,
    ) {
        Text(if (lit) "❯" else " ", style = T.mono, color = C.accentText, modifier = Modifier.width(16.dp))
        Text("${o.n}.", style = T.mono, color = if (lit) C.accentText else C.label2, modifier = Modifier.width(28.dp))
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Text(o.label, style = T.body.copy(fontWeight = FontWeight.Medium), color = if (o.chat || dim) C.label2 else C.label)
            if (o.desc.isNotBlank()) Text(o.desc, style = T.footnote, color = C.label2)
        }
        if (answered) { Spacer(Modifier.width(8.dp)); Icon(Lucide.check, "Answered", tint = C.accentText, modifier = Modifier.size(20.dp)) }
    }
}

/** The markdown Claude writes, enough to read like the CLI: **bold**, `code`, headings, bullets, fenced blocks. */
private fun markdown(src: String): AnnotatedString = buildAnnotatedString {
    val code = SpanStyle(fontFamily = FontFamily.Monospace, background = C.fill2)
    var fence = false
    val lines = src.replace("\r\n", "\n").split("\n")
    lines.forEachIndexed { idx, raw ->
        val ln = raw.trimEnd()
        if (ln.trimStart().startsWith("```")) { fence = !fence; return@forEachIndexed }
        if (fence) {
            withStyle(code) { append(ln) }
        } else {
            val h = Regex("^\\s{0,3}#{1,6}\\s+(.*)$").find(ln)
            val b = Regex("^(\\s*)[-*+]\\s+(.*)$").find(ln)
            when {
                h != null -> withStyle(SpanStyle(fontWeight = FontWeight.Bold)) { inline(h.groupValues[1], code) }
                b != null -> { append(b.groupValues[1]); append("• "); inline(b.groupValues[2], code) }
                else -> inline(ln, code)
            }
        }
        if (idx < lines.size - 1) append("\n")
    }
}

private fun AnnotatedString.Builder.inline(s: String, code: SpanStyle) {
    var i = 0
    val re = Regex("\\*\\*(.+?)\\*\\*|`([^`]+)`")
    for (m in re.findAll(s)) {
        if (m.range.first > i) append(s.substring(i, m.range.first))
        if (m.groupValues[1].isNotEmpty()) withStyle(SpanStyle(fontWeight = FontWeight.Bold)) { append(m.groupValues[1]) }
        else withStyle(code) { append(m.groupValues[2]) }
        i = m.range.last + 1
    }
    if (i < s.length) append(s.substring(i))
}


/** Claude's text cut into prose and fenced code: (is code, text). */
private fun blocks(src: String): List<Pair<Boolean, String>> {
    val out = mutableListOf<Pair<Boolean, String>>()
    val cur = StringBuilder()
    var code = false
    for (ln in src.replace("\r\n", "\n").split("\n")) {
        if (ln.trimStart().startsWith("```")) {
            if (cur.isNotBlank()) out.add(code to cur.toString().trimEnd('\n'))
            cur.clear(); code = !code; continue
        }
        cur.append(ln).append('\n')
    }
    if (cur.isNotBlank()) out.add(code to cur.toString().trimEnd('\n'))
    return out
}

/** A photo from the phone, made small enough to send quickly: at most 2048 px on its long side, JPEG 85. */
private fun readPhoto(ctx: android.content.Context, uri: android.net.Uri): ByteArray? = runCatching {
    val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
    ctx.contentResolver.openInputStream(uri)?.use { BitmapFactory.decodeStream(it, null, bounds) }
    var sample = 1
    while (maxOf(bounds.outWidth, bounds.outHeight) / sample > 2048) sample *= 2
    val bmp = ctx.contentResolver.openInputStream(uri)?.use { BitmapFactory.decodeStream(it, null, BitmapFactory.Options().apply { inSampleSize = sample }) }
        ?: return@runCatching null
    java.io.ByteArrayOutputStream().also { bmp.compress(Bitmap.CompressFormat.JPEG, 85, it) }.toByteArray()
}.getOrNull()

/** A new, empty file for the camera app to write into (1.2.1): in the cache, under the FileProvider's `camera/` path.
 *  Shots older than a day (left behind by a crash) are cleared first. */
private fun cameraFile(ctx: android.content.Context): java.io.File {
    val dir = java.io.File(ctx.cacheDir, "camera").apply { mkdirs() }
    dir.listFiles()?.filter { System.currentTimeMillis() - it.lastModified() > 86_400_000L }?.forEach { it.delete() }
    return java.io.File.createTempFile("shot-", ".jpg", dir)
}

/** A file read for sending: its bytes and the name to send under, or [problem] to say instead. */
private class Picked(val bytes: ByteArray? = null, val name: String = "file", val problem: String = "")

/**
 * Reads a document from the picker (1.2.1). Its name is the provider's DISPLAY_NAME (a Drive id is not a name). A
 * virtual document (a Google Doc, Sheet or Slides, which has no bytes of its own) is exported in the form
 * [app.luke.phone.cards.Attach.exportType] picks. Never more than 12 MB is read.
 */
private fun readDocument(ctx: android.content.Context, uri: android.net.Uri): Picked {
    val cr = ctx.contentResolver
    val A = app.luke.phone.cards.Attach
    return try {
        var display: String? = null; var size = -1L; var flags = 0
        cr.query(uri, null, null, null, null)?.use { c ->
            if (c.moveToFirst()) {
                c.getColumnIndex(android.provider.OpenableColumns.DISPLAY_NAME).takeIf { it >= 0 && !c.isNull(it) }?.let { display = c.getString(it) }
                c.getColumnIndex(android.provider.OpenableColumns.SIZE).takeIf { it >= 0 && !c.isNull(it) }?.let { size = c.getLong(it) }
                c.getColumnIndex(android.provider.DocumentsContract.Document.COLUMN_FLAGS).takeIf { it >= 0 && !c.isNull(it) }?.let { flags = c.getInt(it) }
            }
        }
        val type = cr.getType(uri)
        val virtual = android.provider.DocumentsContract.isDocumentUri(ctx, uri) &&
            flags and android.provider.DocumentsContract.Document.FLAG_VIRTUAL_DOCUMENT != 0
        if (virtual) {
            val ex = A.exportType(cr.getStreamTypes(uri, "*/*")?.toList().orEmpty(), type)
                ?: return Picked(problem = "That document can't be sent: its app offers no PDF, Office or text copy of it.")
            val bytes = cr.openTypedAssetFileDescriptor(uri, ex, null)?.use { fd -> fd.createInputStream().use { readCapped(it) } }
                ?: return Picked(problem = "That file couldn't be read.")
            if (A.tooBig(bytes.size.toLong())) Picked(problem = A.TOO_BIG) else Picked(bytes, A.uploadName(display, ex, exported = true))
        } else {
            if (A.tooBig(size)) return Picked(problem = A.TOO_BIG)
            val bytes = cr.openInputStream(uri)?.use { readCapped(it) } ?: return Picked(problem = "That file couldn't be read.")
            if (A.tooBig(bytes.size.toLong())) Picked(problem = A.TOO_BIG) else Picked(bytes, A.uploadName(display, type))
        }
    } catch (e: Exception) {
        if (e is kotlinx.coroutines.CancellationException) throw e
        Picked(problem = "That file couldn't be read.")
    }
}

/** At most one byte over the cap, so a size the provider did not report is still caught without reading it all. */
private fun readCapped(input: java.io.InputStream): ByteArray {
    val out = java.io.ByteArrayOutputStream()
    val buf = ByteArray(64 * 1024)
    val limit = app.luke.phone.cards.Attach.MAX_BYTES + 1
    while (out.size() < limit) {
        val n = input.read(buf, 0, minOf(buf.size, limit - out.size()))
        if (n < 0) break
        out.write(buf, 0, n)
    }
    return out.toByteArray()
}
