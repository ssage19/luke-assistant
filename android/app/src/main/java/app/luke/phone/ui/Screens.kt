package app.luke.phone.ui

import android.Manifest
import android.content.pm.PackageManager
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.AnimatedVisibilityScope
import androidx.compose.animation.BoundsTransform
import androidx.compose.animation.EnterTransition
import androidx.compose.animation.ExitTransition
import androidx.compose.animation.ExperimentalSharedTransitionApi
import androidx.compose.animation.SharedTransitionLayout
import androidx.compose.animation.SharedTransitionScope
import androidx.compose.animation.animateContentSize
import androidx.compose.animation.core.CubicBezierEasing
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.slideInVertically
import androidx.compose.animation.slideOutVertically
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.WindowInsetsSides
import androidx.compose.foundation.layout.displayCutout
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.isImeVisible
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.only
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.border
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.ui.geometry.Offset
import app.luke.phone.cards.Fold
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.compositionLocalOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.input.nestedscroll.nestedScroll
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.role
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.em
import androidx.compose.ui.unit.sp
import androidx.core.content.ContextCompat
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.compose.currentStateAsState
import app.luke.phone.BuildConfig
import app.luke.phone.Conn
import app.luke.phone.Graph
import app.luke.phone.LukeViewModel
import app.luke.phone.Mic
import app.luke.phone.Screen
import app.luke.phone.api.FeedItem
import app.luke.phone.cards.Answers
import app.luke.phone.cards.Cards
import app.luke.phone.cards.PairLink
import app.luke.phone.api.LukeApi
import app.luke.phone.api.Project
import app.luke.phone.api.Status
import app.luke.phone.push.Push
import app.luke.phone.send.SendFlow
import app.luke.phone.store.Appearance
import app.luke.phone.store.VoiceOut
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive

// ============================================================================ root: top bar, screens, tab bar

/** The sheet curve of the brief: cubic-bezier(0.32, 0.72, 0, 1). */
val SheetEasing = CubicBezierEasing(0.32f, 0.72f, 0f, 1f)

@OptIn(ExperimentalSharedTransitionApi::class)
val LocalShared = compositionLocalOf<SharedTransitionScope?> { null }
val LocalAnim = compositionLocalOf<AnimatedVisibilityScope?> { null }

/**
 * A session row and the session view it opens are one element: the row grows into the view (and shrinks back),
 * a shared-bounds transition of 0.3 s. Nothing under reduced motion.
 */
@OptIn(ExperimentalSharedTransitionApi::class)
@Composable
fun Modifier.sharedSession(id: String?): Modifier {
    val s = LocalShared.current; val a = LocalAnim.current
    if (s == null || a == null || id.isNullOrBlank() || Motion.reduced) return this
    return with(s) {
        this@sharedSession.sharedBounds(
            rememberSharedContentState("session-$id"), a,
            boundsTransform = BoundsTransform { _, _ -> tween(300, easing = SheetEasing) },
        )
    }
}

/** Grouped screens sit on the grouped background; the conversation on the plain one. */
private fun screenBg(s: Screen): Color = when (s) {
    Screen.HOME, Screen.SESSION, Screen.DIFF -> C.bg
    else -> C.grouped
}

@OptIn(ExperimentalLayoutApi::class, ExperimentalSharedTransitionApi::class)
@Composable
fun LukeRoot(vm: LukeViewModel) {
    val imeOpen = WindowInsets.isImeVisible
    val under = if (vm.screen == Screen.ANSWER) Screen.BOARD else vm.screen
    Column(
        Modifier.fillMaxSize().background(screenBg(under)).imePadding()
            .windowInsetsPadding(WindowInsets.displayCutout.only(WindowInsetsSides.Horizontal)),
    ) {
        TopBar(vm)
        Box(Modifier.weight(1f).fillMaxWidth()) {
            SharedTransitionLayout {
                AnimatedContent(
                    targetState = under,
                    transitionSpec = {
                        // Tabs change every few seconds: at most a 0.15 s fade. Rare entrances (pairing) get more.
                        if (Motion.reduced) EnterTransition.None togetherWith ExitTransition.None
                        else if (initialState == Screen.PAIR) (fadeIn(tween(Motion.SHEET)) + slideInVertically(tween(Motion.SHEET, easing = SheetEasing)) { it / 12 }) togetherWith fadeOut(tween(Motion.FAST))
                        else if ((initialState == Screen.SESSIONS && targetState == Screen.SESSION) || (initialState == Screen.SESSION && targetState == Screen.SESSIONS))
                            fadeIn(tween(300)) togetherWith fadeOut(tween(300))
                        else fadeIn(tween(Motion.FAST)) togetherWith fadeOut(tween(Motion.FAST))
                    },
                    label = "screen",
                ) { s ->
                    CompositionLocalProvider(LocalShared provides this@SharedTransitionLayout, LocalAnim provides this) {
                        Box(Modifier.fillMaxSize().background(screenBg(s))) {
                            when (s) {
                                Screen.PAIR -> PairScreen(vm)
                                Screen.HOME -> HomeScreen(vm)
                                Screen.BOARD, Screen.ANSWER -> BoardScreen(vm)
                                Screen.SESSIONS -> SessionsScreen(vm)
                                Screen.SESSION -> SessionScreen(vm)
                                Screen.SETTINGS -> SettingsScreen(vm)
                                Screen.CHANGES -> ChangesScreen(vm)
                                Screen.DIFF -> DiffScreen(vm)
                                Screen.NEW_TASK -> NewTaskScreen(vm)
                                Screen.TODAY -> TodayScreen(vm)
                                Screen.RECORD -> RecordScreen(vm)
                            }
                        }
                    }
                }
            }
            // The answer flow is a sheet over the dimmed board: the rest of the screen steps back until it is done.
            val answering = vm.screen == Screen.ANSWER
            Scrim(answering, onTap = null)
            Sheet(answering, Modifier.align(Alignment.BottomCenter), under = C.grouped) { AnswerSheet(vm) }
        }
        // While typing the tabs step aside, so the conversation keeps its room above the keyboard.
        if (vm.screen !in setOf(Screen.PAIR, Screen.ANSWER, Screen.SESSION, Screen.DIFF) && !imeOpen) Tabs(vm)
        else Spacer(Modifier.fillMaxWidth().navigationBarsPadding())
    }
    if (vm.screen == Screen.BOARD || vm.screen == Screen.SETTINGS || vm.screen == Screen.SESSIONS || vm.screen == Screen.TODAY) BackHandler { vm.screen = Screen.HOME }
    if (vm.screen == Screen.RECORD) BackHandler { vm.screen = Screen.SETTINGS }
    if (vm.screen == Screen.SESSION) BackHandler { vm.closeSession() }
    if (vm.screen == Screen.CHANGES) BackHandler { vm.closeChanges() }
    if (vm.screen == Screen.DIFF) BackHandler { vm.backToChanges() }
    if (vm.screen == Screen.NEW_TASK) BackHandler { vm.openSessions() }
    if (vm.screen == Screen.ANSWER) BackHandler {
        if (vm.send is SendFlow.State.Confirm) vm.backToEdit() else vm.closeAnswer()
    }
}

/** What Luke is doing right now, for the voice line and the state word. */
private fun signalOf(vm: LukeViewModel, speaking: Boolean): Sig {
    val l = vm.live
    return when {
        vm.mic == Mic.RECORDING -> Sig.LISTENING
        vm.mic == Mic.SENDING || l?.state == "listening" -> Sig.THINKING
        l != null && l.state == "error" -> Sig.ERROR
        l != null && l.state != "done" && l.text.isBlank() -> Sig.THINKING
        l != null && l.state != "done" -> Sig.WRITING
        speaking -> Sig.SPEAKING
        vm.screen != Screen.PAIR && vm.conn == Conn.OFFLINE -> Sig.ERROR
        else -> Sig.IDLE
    }
}

/** His name, the connection word, the state word, and the voice line under them. */
@Composable
private fun TopBar(vm: LukeViewModel) {
    // Is a reply being played? Polled three times a second, only while the app is on screen.
    val life by LocalLifecycleOwner.current.lifecycle.currentStateAsState()
    val onScreen = life.isAtLeast(Lifecycle.State.RESUMED)
    var speaking by remember { mutableStateOf(false) }
    LaunchedEffect(onScreen, vm.screen == Screen.PAIR) {
        if (!onScreen || vm.screen == Screen.PAIR) { speaking = false; return@LaunchedEffect }
        while (isActive) { speaking = vm.speakingNow(); delay(330) }
    }
    val sig = signalOf(vm, speaking)
    val (word, dot, ink) = when {
        vm.screen == Screen.PAIR -> Triple("Not paired", C.label2, C.label2)
        vm.conn == Conn.ONLINE -> Triple("Online", C.green, C.label2)
        vm.conn == Conn.OFFLINE -> Triple("Offline", C.red, C.redText)
        else -> Triple("Connecting", C.label2, C.label2)
    }
    // (2026-12-19) The logo alone on the left (no core emblem beside it), and on the right only what is unusual: an
    // "Away" chip while away mode is on, and the connection when it is not online. No "n need you" (the tab badges say
    // it), no provider / focus line. The state word is for TalkBack; the voice line shows the state on screen.
    val act = when {
        sig == Sig.ERROR && vm.live?.state == "error" -> "Failed"
        sig == Sig.ERROR -> ""
        sig != Sig.IDLE -> sig.word()
        else -> ""
    }
    val away = vm.screen != Screen.PAIR && vm.status?.away?.on == true
    // (2026-12-19, motion 9) reading back up the conversation compacts the bar: the row 48 -> 36 dp, the logo 30 -> 22
    val compact = Header.compact && vm.screen == Screen.HOME
    val k by androidx.compose.animation.core.animateFloatAsState(if (compact) 1f else 0f,
        if (Motion.reduced) tween(0) else tween(250, easing = SheetEasing), label = "compact")
    Column(Modifier.fillMaxWidth().background(C.bg2)) {
        Spacer(Modifier.statusBarsPadding())
        Row(
            Modifier.fillMaxWidth().height(48.dp - 12.dp * k).padding(horizontal = 16.dp)
                .semantics(mergeDescendants = true) {
                    liveRegion = LiveRegionMode.Polite
                    contentDescription = "Luke, ${word.lowercase()}" + (if (away) ", away mode on" else "") + if (act.isNotBlank()) ", ${act.lowercase()}" else ""
                },
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Wordmark(Modifier.graphicsLayer {
                transformOrigin = androidx.compose.ui.graphics.TransformOrigin(0f, .5f)
                val s = 1f - .27f * k; scaleX = s; scaleY = s
            })
            Spacer(Modifier.weight(1f))
            if (away) {
                // light: on white under the tint, so the word keeps 4.5:1 on the grey bar (4.78:1)
                Box(Modifier.clip(CircleShape).background(if (C.dark) Color.Transparent else Color.White)
                    .background(C.orange.copy(alpha = if (C.dark) .18f else .10f)).padding(horizontal = 10.dp, vertical = 4.dp)) {
                    Text("Away", style = T.caption, color = C.orangeText)
                }
            }
            if (vm.conn != Conn.ONLINE || vm.screen == Screen.PAIR) {
                if (away) Spacer(Modifier.width(10.dp))
                StatusWord(word, dot, ink)
            }
        }
        VoiceLine(sig, vm::micLevel, Modifier.fillMaxWidth().height(16.dp).padding(horizontal = 16.dp))
        Spacer(Modifier.height(2.dp))
        Box(Modifier.fillMaxWidth().height(0.5.dp).background(C.separator))
        // the one-line banner: a toast, or why Luke cannot be reached
        val toast = vm.note
        val offline = vm.conn == Conn.OFFLINE && vm.screen != Screen.PAIR && vm.connNote.isNotBlank()
        AnimatedVisibility(toast.isNotBlank() || offline,
            enter = fadeIn(tween(if (Motion.reduced) 0 else Motion.FAST)), exit = fadeOut(tween(if (Motion.reduced) 0 else Motion.FAST))) {
            Box(Modifier.background(screenBg(vm.screen)).semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite }) {
                Banner(if (toast.isNotBlank()) toast else vm.connNote, error = toast.isBlank())
            }
        }
    }
}

/** The bottom tab bar: five places, each an icon with its word under it. Tabs navigate, never act. (1.3: Today is the
 *  second; a tab of its own keeps the conversation calm, and the Luke tab stays the one the app opens on.) */
@Composable
private fun Tabs(vm: LukeViewModel) {
    val need = vm.board.count { it.status.hot }
    val tabs = listOf(
        Triple(Screen.HOME, "Luke", Lucide.messageCircle), Triple(Screen.TODAY, "Today", Lucide.calendarDays), Triple(Screen.BOARD, "Projects", Lucide.layoutList),
        Triple(Screen.SESSIONS, "Sessions", Lucide.terminal), Triple(Screen.SETTINGS, "Settings", Lucide.settings),
    )
    val litIndex = when (vm.screen) {
        Screen.HOME -> 0; Screen.TODAY -> 1; Screen.BOARD, Screen.ANSWER -> 2; Screen.SESSIONS, Screen.SESSION, Screen.NEW_TASK -> 3
        Screen.SETTINGS, Screen.RECORD -> 4
        else -> -1
    }
    Column(Modifier.fillMaxWidth().background(C.bg2)) {
        Box(Modifier.fillMaxWidth().height(0.5.dp).background(C.separator))
        // (2026-12-19, motion 1) the selected tab's marker slides from tab to tab
        TabMarker(litIndex, tabs.size, inset = 4f)
        Row(Modifier.fillMaxWidth().padding(start = 4.dp, end = 4.dp, top = 1.dp, bottom = 4.dp)) {
            tabs.forEach { (s, t, ic) ->
                val lit = vm.screen == s || (s == Screen.SESSIONS && vm.screen in setOf(Screen.SESSION, Screen.NEW_TASK)) ||
                    (s == Screen.BOARD && vm.screen == Screen.ANSWER) || (s == Screen.SETTINGS && vm.screen == Screen.RECORD)
                val count = if (s == Screen.BOARD) need else if (s == Screen.SESSIONS) vm.sessions.count { it.needsYou } else 0
                val ink = if (lit) C.coreText else C.label2           // the selected tab in the line's cyan (4.74:1 light)
                Column(
                    Modifier.weight(1f).height(56.dp).clip(RoundedCornerShape(12.dp))
                        .clickable(role = Role.Tab) {
                            when (s) { Screen.SESSIONS -> vm.openSessions(); Screen.TODAY -> vm.openToday(); else -> vm.screen = s }
                            if (s == Screen.BOARD) vm.refreshBoard()
                        }
                        .semantics(mergeDescendants = true) {
                            selected = lit
                            contentDescription = t + if (count > 0) ", $count need you" else ""
                        },
                    horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.Center,
                ) {
                    Box {
                        Icon(ic, null, tint = ink, modifier = Modifier.size(24.dp))
                        // (2026-12-19, motion 2) springs in when the count goes up
                        BadgePill(count, Modifier.align(Alignment.TopEnd).padding(start = 18.dp))
                    }
                    Spacer(Modifier.height(2.dp))
                    Text(t, style = T.caption, color = ink)
                }
            }
        }
        Spacer(Modifier.navigationBarsPadding())
    }
}

// ============================================================================ PAIR

@Composable
fun PairScreen(vm: LukeViewModel) {
    var url by rememberSaveable { mutableStateOf(vm.pairPrefill?.base ?: vm.baseUrl) }
    var code by rememberSaveable { mutableStateOf(vm.pairPrefill?.code ?: "") }
    // the QR code's luke-pair:// link fills both in (2026-12-18), opened from the camera or pasted into the address
    LaunchedEffect(vm.pairPrefill) { vm.pairPrefill?.let { p -> p.base?.let { url = it }; code = p.code } }
    fun takeLink(s: String): Boolean {
        val p = PairLink.parse(s) ?: return false
        if (p.base != null) url = p.base
        code = p.code
        return true
    }
    // (2026-12-19) paired with the keyboard up: the focus is let go with this screen, so it does not pass on to Luke's
    // message box (on the emulator, after key events, the keyboard stayed open over the conversation)
    val focusManager = androidx.compose.ui.platform.LocalFocusManager.current
    androidx.compose.runtime.DisposableEffect(Unit) { onDispose { focusManager.clearFocus(force = true) } }
    var urlDone by rememberSaveable { mutableStateOf(false) }       // checked once the field is left
    var codeDone by rememberSaveable { mutableStateOf(false) }
    val norm = LukeApi.normalizeBaseUrl(url)
    val removed = vm.pairError.startsWith("Unpaired") || vm.pairError.startsWith("This phone was removed")
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp), verticalArrangement = Arrangement.spacedBy(20.dp)) {
        Text("Pair this phone", style = T.largeTitle, color = C.label, modifier = Modifier.semantics { heading() })
        if (removed) StateCard("Not paired", vm.pairError, Tone.WAIT)
        Group(header = "Three steps") {
            listOf(
                "On the PC, open Luke's Settings and choose Pair a Phone. A six-digit code shows for five minutes.",
                "Make sure Tailscale is on, on the PC and on this phone.",
                "Scan the QR code beside the code with this phone's camera (choose \"Show the Android app's code\" on the PC), or enter the PC's tailnet address and the code below.",
            ).forEachIndexed { i, s ->
                if (i > 0) Hairline(52.dp)
                Row(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 12.dp)) {
                    Box(Modifier.size(24.dp).clip(CircleShape).background(C.fill2), contentAlignment = Alignment.Center) {
                        Text("${i + 1}", style = T.footnote.copy(fontWeight = FontWeight.SemiBold), color = C.label)
                    }
                    Spacer(Modifier.width(12.dp))
                    Text(s, style = T.subhead, color = C.label, modifier = Modifier.weight(1f))
                }
            }
        }
        Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
            val urlBad = urlDone && url.isNotBlank() && norm == null
            // (2026-12-19, motion 7) "Luke's address" is the field's own label: large inside it, small above the words once typed
            LField(url, { if (!(it.contains("pair") && takeLink(it))) url = it.trim() }, "https://my-pc.tailnet.ts.net", style = T.mono, singleLine = true, error = urlBad,
                description = "Luke's address", onFocus = { f -> if (!f && url.isNotBlank()) urlDone = true }, label = "Luke's address",
                keyboard = KeyboardOptions(keyboardType = KeyboardType.Uri, imeAction = ImeAction.Next))
            when {
                url.isBlank() -> Note("The https address that tailscale serve shows on the PC.")
                norm == null -> if (urlDone) Note("That isn't an address. It looks like https://my-pc.tailnet.ts.net", C.redText)
                norm.startsWith("http://") && !LukeApi.isTailnetOrLocal(norm) ->
                    Note("Plain http to an address outside your tailnet. Use the PC's https ts.net address or its 100.x address.", C.orangeText)
                else -> Note("Will use $norm")
            }
        }
        Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Text("Pairing code", style = T.footnote, color = C.label2, modifier = Modifier.padding(start = 4.dp))
            val codeBad = codeDone && code.isNotEmpty() && code.length < 6
            // (2026-12-19, motion 5) six boxes: a digit moves on, Backspace goes back, a pasted code or the link fills them all
            OtpBoxes(code, { c -> code = c; if (c.length == 6) codeDone = true }, error = codeBad,
                onDone = { codeDone = true; if (code.length == 6 && norm != null) vm.pair(url, code) },
                onLeave = { if (code.isNotEmpty()) codeDone = true })
            Note(when {
                codeBad -> "Six digits: ${code.length} so far."
                code.length == 6 -> "Six digits. Ready."
                else -> "Digits only, six of them."
            }, if (codeBad) C.redText else C.label2)
        }
        LButton(if (vm.pairBusy) "Pairing…" else "Pair", Modifier.fillMaxWidth(), Btn.FILLED, height = 50.dp,
            enabled = !vm.pairBusy && code.length == 6 && norm != null) { vm.pair(url, code) }
        if (vm.pairError.isNotBlank() && !removed) {
            Row(Modifier.fillMaxWidth().clip(GroupShape).background(C.wash(C.red)).padding(14.dp)
                .semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite }) {
                Text("Not paired", style = T.caption, color = C.redText); Spacer(Modifier.width(10.dp))
                Text(vm.pairError, style = T.subhead, color = C.label)
            }
        }
        Group(header = "What goes where", footer = if (Push.configured()) "Push is set up in this build." else
            "Push isn't set up in this build (no google-services.json). The app checks while it is open and about every 15 minutes in the background.") {
            GroupRow {
                Text("Everything — conversation, projects, answers, voice — goes straight to your PC over Tailscale. " +
                    "Only push text (a project's name and question) passes through Google's Firebase.", style = T.subhead, color = C.label)
            }
        }
    }
}

// ============================================================================ HOME (conversation)

/** Feed events a live card covers: not drawn as lines (2026-12-18). */
private val COVERED = setOf("needs_you", "permission", "asking", "limit", "reminder")     // 1.3: a reminder is a card too
/** 1.3: a brief, a hand-off from the PC and a scheduled run's result are Luke's own lines (a workbench result is a card). */
private val LUKE_EVENTS = setOf("brief", "handoff", "result")
private fun lukeEvent(it: FeedItem) = it.kind == "event" && it.event in LUKE_EVENTS

/** A line of the conversation: a feed item, or a quiet line a card left behind. */
private data class HomeRow(val key: String, val t: Double, val item: FeedItem?, val quiet: String?)

/** Three or more quiet lines in a row, shown as one closed row (2026-12-19). */
private data class QuietRun(val rows: List<HomeRow>)

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun HomeScreen(vm: LukeViewModel) {
    val ctx = LocalContext.current
    var text by rememberSaveable { mutableStateOf("") }
    // What you just typed, shown at once with "Sending…" until the conversation has it (or the turn failed).
    var pending by remember { mutableStateOf<String?>(null) }
    var pendingAt by remember { mutableLongStateOf(0L) }
    val list = rememberLazyListState()
    // A session asking, a permission, a question and the usage limit are live cards above (2026-12-18), never feed lines.
    val lines = vm.feed.filter { it.kind != "event" || (it.event != "answered" && it.event !in COVERED && !(it.event == "result" && it.jobId.isNotBlank())) }
    var earlierOpen by rememberSaveable { mutableStateOf(false) }
    val dayStart = remember { java.util.Calendar.getInstance().apply { set(java.util.Calendar.HOUR_OF_DAY, 0); set(java.util.Calendar.MINUTE, 0)
        set(java.util.Calendar.SECOND, 0); set(java.util.Calendar.MILLISECOND, 0) }.timeInMillis / 1000.0 }
    val rows = (lines.map { HomeRow("f${it.seq}", it.t, it, null) } + vm.quiet.map { (t, s) -> HomeRow("q$t$s", t / 1000.0, null, s) })
        .sortedBy { it.t }
    val older = rows.filter { it.t > 0 && it.t < dayStart }
    val shown = (if (earlierOpen) older else emptyList()) + rows.filter { it.t <= 0 || it.t >= dayStart }
    val liveRaw = vm.live
    // Once the finished reply is in the feed, the live block keeps only its send offer (if any).
    val inFeed = liveRaw != null && liveRaw.turn.isNotEmpty() && lines.any { it.kind == "luke" && it.turn == liveRaw.turn }
    val live = if (inFeed && liveRaw?.offer == null) null else liveRaw
    // (2026-12-19) the PC's message style: runs of three or more quiet lines fold into one row; older long replies fold
    val isQuiet = { r: HomeRow -> r.item == null || (r.item.kind != "you" && r.item.kind != "luke" && !lukeEvent(r.item)) }
    val runs = Fold.quietRuns(shown.map(isQuiet))
    val openRuns = remember { mutableStateListOf<String>() }
    val openReplies = remember { mutableStateListOf<String>() }
    val display = buildList<Any> {
        var i = 0
        while (i < shown.size) {
            val run = runs.firstOrNull { it.first == i }
            if (run != null) { add(QuietRun(shown.subList(run.first, run.last + 1))); i = run.last + 1 } else { add(shown[i]); i++ }
        }
    }
    val replies = shown.mapNotNull { r -> r.item?.takeIf { it.kind == "luke" }?.let { r.key to it.text } }
    val folded = Fold.folded(replies, openReplies.toSet(), newerLive = live != null && !inFeed && live.state != "listening")
    val firstMsg = display.indexOfFirst { it is HomeRow && !isQuiet(it) }

    LaunchedEffect(lines.size, pending) {
        val p = pending ?: return@LaunchedEffect
        if (lines.any { it.kind == "you" && it.text.trim() == p.trim() && it.t * 1000 >= pendingAt - 60_000 }) pending = null
    }
    LaunchedEffect(live == null, pending) {
        if (pending != null && live == null) { delay(30_000); pending = null }
    }
    if (lines.isNotEmpty()) Seen.prime("feed", lines.map { it.seq.toString() })
    // to the newest line when one arrives (not when "Show earlier" opens the older ones)
    LaunchedEffect(shown.lastOrNull()?.key, display.size, live?.text?.length, live?.offer, pending) {
        // the items of the LazyColumn below, counted as it lays them out
        val n = (if (older.isNotEmpty()) 1 else 0) + (if (rows.isEmpty() && live == null && pending == null) 1 else 0) +
            (if (vm.digest != null) 1 else 0) + (if (vm.conn == Conn.OFFLINE && rows.isNotEmpty()) 1 else 0) +
            display.size + (if (pending != null) 1 else 0) + (if (live != null) 1 else 0)
        if (n > 0) list.animateScrollToItem(n - 1)
    }
    var micGranted by remember {
        mutableStateOf(ContextCompat.checkSelfPermission(ctx, Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED)
    }
    val micAsk = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { ok ->
        micGranted = ok
        vm.toast(if (ok) "Microphone allowed. Hold the button and speak." else "Without the microphone you can still type to Luke.")
    }

    // (2026-12-19, motion 9) the header compacts while you read back up (you scrolled by hand and are not at the end);
    // it returns at the newest line or when you leave this tab. Only your own drags count (nested scroll is not
    // dispatched for the list's own scroll to a new line), so opening the tab never compacts it.
    val touched = remember { mutableStateOf(false) }
    val dragWatch = remember {
        object : androidx.compose.ui.input.nestedscroll.NestedScrollConnection {
            override fun onPreScroll(available: Offset, source: androidx.compose.ui.input.nestedscroll.NestedScrollSource): Offset {
                if (available.y != 0f) touched.value = true
                return Offset.Zero
            }
        }
    }
    LaunchedEffect(list) {
        androidx.compose.runtime.snapshotFlow { touched.value to list.canScrollForward }.collect { (t, more) ->
            if (!more) touched.value = false
            Header.compact = t && more
        }
    }
    androidx.compose.runtime.DisposableEffect(Unit) { onDispose { Header.compact = false } }
    Column(Modifier.fillMaxSize()) {
        CardsStrip(vm)
        // (2026-12-19, the bug seen in phonesimple_build's luke-bottom-dark.png) a line scrolled half out of the list was
        // cut flush against the "n more waiting" row above, so it looked tucked under it. The list now fades out over
        // its top 20 dp while anything is scrolled above (and the strip keeps a gap under it, CardsStrip).
        val fadeTop = list.canScrollBackward
        LazyColumn(Modifier.weight(1f).fillMaxWidth()
            .nestedScroll(dragWatch)
            .graphicsLayer { compositingStrategy = if (fadeTop) androidx.compose.ui.graphics.CompositingStrategy.Offscreen else androidx.compose.ui.graphics.CompositingStrategy.Auto }
            .drawWithContent {
                drawContent()
                if (fadeTop) drawRect(androidx.compose.ui.graphics.Brush.verticalGradient(0f to Color.Transparent, 1f to Color.Black,
                    startY = 0f, endY = 20.dp.toPx()), size = Size(size.width, 20.dp.toPx()), blendMode = androidx.compose.ui.graphics.BlendMode.DstIn)
            }, state = list, contentPadding = PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(18.dp)) {
            if (older.isNotEmpty()) item(key = "earlier") { ShowEarlier(older.size, earlierOpen) { earlierOpen = !earlierOpen } }
            if (rows.isEmpty() && live == null && pending == null) item {
                when (vm.conn) {
                    Conn.OFFLINE -> OfflineCard(vm)
                    Conn.UNKNOWN -> Note("Reaching Luke on your PC…")
                    Conn.ONLINE -> Note("Nothing said yet.")                 // (2026-12-19) quiet: no instructions
                }
            }
            if (vm.digest != null) item(key = "digest") { DigestCard(vm) }
            if (vm.conn == Conn.OFFLINE && rows.isNotEmpty()) item(key = "offline") { OfflineCard(vm) }
            itemsIndexed(display, key = { _, d -> if (d is QuietRun) "run:" + d.rows.first().key else (d as HomeRow).key }) { idx, d ->
                // (2026-12-19, motion 3) lines that open above ("Show earlier") or grow (a fold) push the rest smoothly
                Box(if (Motion.reduced) Modifier else Modifier.animateItem(fadeInSpec = tween(Motion.FAST),
                    placementSpec = tween(300, easing = SheetEasing), fadeOutSpec = null)) {
                    when (d) {
                        is QuietRun -> {
                            val k = d.rows.first().key
                            QuietFold(d.rows.size, d.rows.last().t, k in openRuns, { if (k in openRuns) openRuns.remove(k) else openRuns.add(k) }) {
                                d.rows.forEach { r -> if (r.item != null) FeedLine(r.item, vm) else QuietLine(r.quiet.orEmpty(), r.t) }
                            }
                        }
                        is HomeRow -> Box(if (idx > firstMsg && firstMsg >= 0 && !isQuiet(d)) Modifier.messageRule() else Modifier) {
                            if (d.item != null) FeedLine(d.item, vm, folded = d.key in folded, onUnfold = { openReplies.add(d.key) },
                                onRefold = if (d.key in openReplies) ({ openReplies.remove(d.key) }) else null)
                            else QuietLine(d.quiet.orEmpty(), d.t)
                        }
                    }
                }
            }
            pending?.let { p -> item(key = "pending") { Box(if (firstMsg >= 0) Modifier.messageRule() else Modifier) { PendingLine(p, failed = live?.state == "error", error = live?.error ?: "") } } }
            if (live != null) item(key = "live") { Box(if (firstMsg >= 0 || pending != null) Modifier.messageRule() else Modifier) { LiveLine(vm, textShown = inFeed) } }
        }
        Composer(vm, text, { text = it }, micGranted, onSent = { pending = it; pendingAt = System.currentTimeMillis() }) {
            micAsk.launch(Manifest.permission.RECORD_AUDIO)
        }
    }
}

/** "LUKE  6:36 AM" over a message, or the time alone over yours (right-aligned); the phone icon on a line from or to this phone. */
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
        // (2026-12-19, motion 3) the run opens and closes with its height
        Expand(open) {
            Column(Modifier.fillMaxWidth().drawBehind { drawRect(rule, size = Size(1.dp.toPx(), size.height)) }.padding(start = 12.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp)) { lines() }
        }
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
        "you" -> Box(Modifier.semantics(mergeDescendants = true) { contentDescription = (if (it.via == "phone") "You: " else "You, on the PC: ") + it.text }) {
            YouBubble({ Who(if (it.via == "phone") "" else "on the PC", C.label2, it.t, phone = if (it.via == "phone") false else null, mine = true) }) {
                Text(it.text, style = T.body, color = C.label)
            }
        }
        "luke" -> {
            val claude = it.via == "claude"
            LukeRail {
                // (2026-12-19, motion 3) "Show all" / "Show less" glide to the reply's new height
                Column(Modifier.fillMaxWidth().glide().semantics(mergeDescendants = true) { }) {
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
        else -> if (lukeEvent(it)) {
            // 1.3: the brief, "Continue X on your phone" and a scheduled run's result are Luke's lines, with Open Session
            LukeRail {
                Column(Modifier.fillMaxWidth().semantics(mergeDescendants = true) { }) {
                    Who("Luke", C.accentText, it.t)
                    Spacer(Modifier.height(4.dp))
                    Text(it.text, style = T.body, color = C.label)
                }
                val sid = if (it.event == "handoff") it.sessionId else if (it.event == "result" && it.runId.isNotBlank()) vm.runSession(it.runId) else ""
                if (sid.isNotBlank()) LButton("Open Session", Modifier.padding(top = 6.dp), Btn.PLAIN, icon = Lucide.terminal,
                    description = "Open ${it.name.ifBlank { "that" }} session") { vm.openSession(sid) }
                else if (it.event == "handoff" && it.projectId.isNotBlank()) LButton("Show Project", Modifier.padding(top = 6.dp), Btn.PLAIN) {
                    vm.openProject(it.projectId, false)
                }
            }
        } else {
            // What was done (sent, opened, finished, stalled, away…): one quiet line; long ones cut to one line with More.
            val who = when (it.event) {
                "finished" -> "Done"; "stalled" -> "Stalled"; "sent" -> "Sent to Claude"; "not_sent" -> "Not sent"
                "away" -> "Away mode"; "opened" -> "Opened"; "waiting" -> "Waiting"; "missed" -> "Missed"
                "task", "connection", "schedule", "folder" -> ""              // (1.3) the line says it
                else -> it.event.replaceFirstChar { c -> c.uppercase() }.replace('_', ' ')
            }
            QuietLine(if (who.isBlank()) it.text else "$who · ${it.text}", it.t)
        }
    }
}

@Composable
private fun LiveLine(vm: LukeViewModel, textShown: Boolean) {
    val l = vm.live ?: return
    Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        if (l.state == "listening") Box(Modifier.semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite }) {
            YouBubble({ Text("You", style = T.caption, color = C.label2) }) { Text("Heard. Sending your voice…", style = T.body, color = C.label2) }
        }
        if (l.heard.isNotBlank()) YouBubble({ Text("You · heard", style = T.caption, color = C.label2) }) {
            Text("“${l.heard}”", style = T.body, color = C.label)
        }
        if (!textShown && l.state != "listening") LukeRail {
            val err = l.state == "error"
            Column(Modifier.fillMaxWidth().semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite }) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text("LUKE", style = T.caption.copy(letterSpacing = 0.08.em), color = if (err) C.redText else C.accentText)
                    Spacer(Modifier.width(8.dp))
                    when {
                        err -> Text("Failed", style = T.caption.copy(fontWeight = FontWeight.Normal), color = C.redText)
                        l.text.isBlank() -> Text("Thinking…", style = T.caption.copy(fontWeight = FontWeight.Normal), color = C.label2)
                        l.state != "done" -> Text("Writing…", style = T.caption.copy(fontWeight = FontWeight.Normal), color = C.label2)
                    }
                }
                Spacer(Modifier.height(4.dp))
                when {
                    err -> Text(l.error.ifBlank { "Something went wrong. Try again." }, style = T.body, color = C.label)
                    l.text.isBlank() -> Text("…", style = T.body, color = C.label2)
                    else -> Text(l.text, style = T.body, color = C.label)
                }
            }
        }
        l.offer?.let { o ->
            // A send Luke offers: your move. The words go to Claude, so they are shown exactly, in mono.
            LCard(wash = C.orange) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    StatusWord("Message to send", C.orange, C.orangeText); Spacer(Modifier.weight(1f))
                    StatusWord("Claude session", C.purple, C.purpleText)
                }
                Text(o.name, style = T.headline, color = C.label)
                ExactWords(o.text)
                Note("Nothing is sent until you review it and choose Send.")
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                    LButton("Review", Modifier.weight(1f), Btn.FILLED, description = "Review the message to ${o.name}") { vm.startFromOffer(o) }
                    LButton("Dismiss", style = Btn.PLAIN) { vm.dismissLive() }
                }
            }
        }
        if (l.offer == null && (l.state == "error" || l.state == "done")) Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            if (l.state == "done" && vm.voiceOut != VoiceOut.OFF) LButton("Stop Voice", style = Btn.PLAIN, icon = Lucide.volume) { vm.stopSpeaking() }
            LButton("Dismiss", style = Btn.PLAIN) { vm.dismissLive() }
        }
    }
}

/**
 * The sticky action bar (2026-12-19): one row, the message box and one round button beside it. With nothing typed the
 * button is the talk button (hold to talk); once there is text it is the send arrow. No caption: the button's name says
 * it, and the box says what is happening while you hold it ("Listening… let go to send").
 */
@Composable
private fun Composer(vm: LukeViewModel, text: String, setText: (String) -> Unit, micGranted: Boolean, onSent: (String) -> Unit, askMic: () -> Unit) {
    val recording = vm.mic == Mic.RECORDING
    val sending = vm.mic == Mic.SENDING
    val blocked = vm.busy && !recording
    fun sendNow() { if (text.isNotBlank() && !vm.busy) { onSent(text.trim()); vm.say(text); setText("") } }
    val hint = when {
        recording && vm.tapTalk -> "Listening… tap to send"
        recording -> "Listening… let go to send"
        sending -> "Heard. Sending…"
        else -> "Message Luke"
    }
    Column(Modifier.fillMaxWidth().background(C.bg2)) {
        Box(Modifier.fillMaxWidth().height(0.5.dp).background(C.separator))
        Row(Modifier.fillMaxWidth().padding(start = 12.dp, end = 12.dp, top = 10.dp, bottom = 10.dp),
            verticalAlignment = Alignment.Bottom, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            LField(text, setText, hint, Modifier.weight(1f), description = "Message to Luke",
                keyboard = KeyboardOptions(imeAction = ImeAction.Send), actions = KeyboardActions(onSend = { sendNow() }))
            if (text.isNotBlank() && !recording) {
                LIconButton(Lucide.arrowUp, "Send to Luke", tint = Color.White, fill = C.accentFill, enabled = !vm.busy, size = 52.dp) { sendNow() }
            } else Box(
                Modifier.size(52.dp).clip(CircleShape)
                    .background(if (recording) C.red else if (blocked) C.fill else C.accentFill, CircleShape)
                    .semantics {
                        role = Role.Button
                        contentDescription = if (micGranted) "Hold to talk to Luke" else "Hold to talk to Luke (allow the microphone first)"
                        stateDescription = when { recording -> "Listening"; sending -> "Heard, sending"; blocked -> "Busy"; else -> "Ready" }
                    }
                    .pointerInput(micGranted) {
                        detectTapGestures(onPress = {
                            if (vm.tapTalk) { vm.stopTapTalk(); return@detectTapGestures }      // opened from the widget's Talk
                            if (!micGranted) { askMic(); return@detectTapGestures }   // asked only on the first hold
                            if (vm.micDown()) {
                                tryAwaitRelease()
                                vm.micUp()
                            }
                        })
                    },
                contentAlignment = Alignment.Center,
            ) { IconSwap(if (recording) Lucide.square else Lucide.mic, if (blocked) C.label2 else Color.White, size = 26.dp) }
        }
    }
}

// ============================================================================ PROJECTS (the board)

@Composable
fun BoardScreen(vm: LukeViewModel) {
    val b = vm.board
    val list = rememberLazyListState()
    LaunchedEffect(vm.focusProject, b.size) {
        val i = b.indexOfFirst { it.id == vm.focusProject }
        if (i >= 0) list.animateScrollToItem(1)
    }
    if (b.isNotEmpty()) Seen.prime("q", b.flatMap { p -> p.questions.indices.map { "${p.id}:${p.askId}:$it" } })
    LazyColumn(Modifier.fillMaxSize(), state = list, contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        // (2026-12-19) the title alone: the counts beside it said what the tab badge says
        item { Text("Projects", style = T.largeTitle, color = C.label, modifier = Modifier.semantics { heading() }) }
        if (b.isEmpty()) item {
            when {
                vm.conn == Conn.OFFLINE -> StateCard("Projects unavailable", vm.connNote.ifBlank { "Luke cannot be reached." }, Tone.BAD) {
                    LButton("Try Again", style = Btn.TINTED, icon = Lucide.refresh) { vm.checkConnection() }
                }
                !vm.boardLoaded -> SkeletonRows(4, "Loading projects")
                else -> StateCard("Nothing in progress", "No projects in the last day.")
            }
        } else item(key = "group") {
            Group {
                b.forEachIndexed { i, p ->
                    // (2026-12-19) a row that changes place glides there (motion 4); the first list fades up row by row (8)
                    androidx.compose.runtime.key(p.id) {
                        Column(Modifier.animatePlacement(i).reveal("board", i)) {
                            if (i > 0) Hairline()
                            ProjectRow(p, vm, focused = vm.focusProject == p.id)
                        }
                    }
                }
            }
        }
    }
}

/** What a message to this project will do, said before you write it. */
private fun costLine(p: Project): String = when {
    p.status == Status.PERMISSION -> "Read only here: allow it at the PC or in its session."
    !p.canSend -> p.sendNote.ifBlank { "Answer it at the PC." }
    p.opens == "open" -> "Not open on the PC: sending reopens its conversation first."
    p.status == Status.RUNNING -> "It is working: your answer waits until it is free."
    else -> "Goes straight in."
}

/** One project. Tapping its summary grows the row in place into its questions and actions (0.3 s). */
@Composable
private fun ProjectRow(p: Project, vm: LukeViewModel, focused: Boolean) {
    val ctx = LocalContext.current
    var open by remember(p.id) { mutableStateOf(focused) }       // (2026-12-19) closed by default: one line per row
    val s = p.status
    val qs = if (s == Status.NEEDS_YOU) p.questions.size else 0
    val core = C.core
    Column(
        Modifier.fillMaxWidth()
            .then(if (focused) Modifier.background(C.wash(C.core)) else Modifier)
            .drawBehind { if (open || focused) drawRect(core, size = Size(3.dp.toPx(), size.height)) }    // the cyan indicator
            .then(if (Motion.reduced) Modifier else Modifier.animateContentSize(tween(300, easing = SheetEasing)))
            .padding(start = 16.dp, end = 12.dp, top = 12.dp, bottom = 12.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        // The summary part opens and closes the row; the answer buttons below stay separate targets.
        Row(
            Modifier.fillMaxWidth()
                .clickable(onClickLabel = if (open) "Show less" else "Show more", role = Role.Button) { open = !open; Graph.settings(ctx).lastProject = p.id }
                .semantics(mergeDescendants = true) {
                    stateDescription = (if (open) "Expanded" else "Collapsed") + if (qs > 0) ", $qs question" + (if (qs > 1) "s" else "") else ""
                },
            verticalAlignment = Alignment.CenterVertically,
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
            Text(meta, style = T.footnote, color = C.label2)
            if (s == Status.PERMISSION) {
                Cards.splitCmds(p.wants).forEach { cm -> LongLine(cm, T.monoSmall, C.label) }
            } else if (s == Status.NEEDS_YOU && p.questions.isNotEmpty()) {
                p.questions.forEachIndexed { i, q ->
                    val key = "${p.id}:${p.askId}:$i"
                    val reveal = remember(key) { Seen.fresh("q", key) }
                    // The question and, directly under it, the button that answers it.
                    Column(Modifier.fillMaxWidth().maskReveal(reveal).clip(GroupShape).background(C.cell2).padding(12.dp),
                        verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Row {
                            if (p.questions.size > 1) { Text("${i + 1}.", style = T.body, color = C.orangeText); Spacer(Modifier.width(8.dp)) }
                            Text(q, style = T.body, color = C.label, modifier = Modifier.weight(1f))
                        }
                        if (vm.answered(p)) StatusWord("Answered", C.purple, C.purpleText)
                        else if (p.questions.size == 1 && Cards.isYesNo(q) && Cards.isQuestion(q)) Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            // Yes / No / Reply… on a yes-or-no question (2026-12-18): Yes and No go to the conversation that asked
                            LButton("Yes", style = Btn.FILLED, description = "Yes to ${p.name}") { vm.answerProject(p, "Yes.") }
                            LButton("No", style = Btn.TINTED, description = "No to ${p.name}") { vm.answerProject(p, "No.") }
                            if (p.answerable) LButton("Reply…", style = Btn.TINTED, description = "Answer ${p.name} in your own words") {
                                Graph.settings(ctx).lastProject = p.id
                                vm.startAnswer(p, q)
                            }
                        }
                        else if (p.answerable) LButton("Answer", style = Btn.TINTED, description = "Answer ${p.name}: $q") {
                            Graph.settings(ctx).lastProject = p.id
                            vm.startAnswer(p, q)
                        }
                    }
                }
            }
            if (s.hot || p.canSend) Note(costLine(p))
            if (s == Status.DONE && p.finished != null) Note("Ran ${p.finished.ranS / 60} min")
            if (p.canSend && p.opens.isEmpty()) LButton("Open Session", style = Btn.PLAIN, icon = Lucide.terminal,
                description = "Read and type into ${p.name}'s session") { vm.openSessionFor(p.id, p.name) }
            // 1.3: hand the project to the PC: it opens there when you are at your desk
            LButton("Continue on PC", style = Btn.PLAIN, icon = Lucide.monitorUp, description = "Continue ${p.name} on the PC") { vm.handoff(projectId = p.id) }
        }
    }
}

// ============================================================================ ANSWER + REVIEW (a sheet over the dimmed board)

@Composable
private fun AnswerSheet(vm: LukeViewModel) {
    Column(
        Modifier.fillMaxWidth().fillMaxHeight(.92f).clip(RoundedCornerShape(topStart = 22.dp, topEnd = 22.dp)).background(C.grouped)
            .navigationBarsPadding(),
    ) {
        Box(Modifier.fillMaxWidth().padding(top = 8.dp), contentAlignment = Alignment.Center) {
            Box(Modifier.width(36.dp).height(5.dp).clip(CircleShape).background(C.fill))
        }
        AnswerScreen(vm)
    }
}

@Composable
fun AnswerScreen(vm: LukeViewModel) {
    val st = vm.send
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
        when (st) {
            is SendFlow.State.Draft -> Draft(vm, st.project, st.question, st.text, busy = false, error = "")
            is SendFlow.State.Preparing -> Draft(vm, st.project, st.question, st.text, busy = true, error = "")
            is SendFlow.State.Failed -> if (st.project != null) Draft(vm, st.project, st.question, st.text, busy = false, error = st.message)
                else { StateCard("Not sent", st.message, Tone.BAD); LButton("Back", style = Btn.TINTED) { vm.closeAnswer() } }
            is SendFlow.State.Confirm -> ConfirmView(vm, st)
            is SendFlow.State.Sending -> {
                SheetTitle("Sending", "")
                StateCard("Sending", "Sending to ${st.prepared.target.name}…", Tone.GOOD)
            }
            is SendFlow.State.Sent -> {
                SheetTitle("Sent", "")
                LCard(Modifier.pulse(st.text)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Icon(Lucide.check, null, tint = C.greenText, modifier = Modifier.size(20.dp)); Spacer(Modifier.width(8.dp))
                        Text("Delivered to ${st.name}", style = T.headline, color = C.label)
                    }
                    ExactWords(st.text)
                    Note("The session confirmed it received the message.")
                }
                LButton("Done", Modifier.fillMaxWidth(), Btn.FILLED, height = 50.dp) { vm.closeAnswer() }
            }
            SendFlow.State.Idle -> { StateCard("Nothing to answer", "Open a question in Projects."); LButton("Back", style = Btn.TINTED) { vm.closeAnswer() } }
        }
    }
}

@Composable
private fun SheetTitle(title: String, step: String) {
    Row(Modifier.fillMaxWidth().semantics(mergeDescendants = true) { heading() }, verticalAlignment = Alignment.Bottom) {
        Text(title, style = T.title2, color = C.label, modifier = Modifier.weight(1f))
        if (step.isNotBlank()) Text(step, style = T.footnote, color = C.label2)
    }
}

@Composable
private fun TargetBlock(p: Project, question: String) {
    Group(header = "To") {
        GroupRow {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(p.name, style = T.headline, color = C.label, modifier = Modifier.weight(1f))
                StatusWord("Claude session", C.purple, C.purpleText)
            }
            if (p.folder.isNotBlank()) Text(p.folder, style = T.monoSmall, color = C.label2)
            if (question.isNotBlank()) Quote(question)
            Note(costLine(p))
        }
    }
}

@Composable
private fun Draft(vm: LukeViewModel, p: Project, question: String, text: String, busy: Boolean, error: String) {
    SheetTitle("Answer", "Step 1 of 2")
    TargetBlock(p, question)
    LField(text, { vm.editAnswer(it) }, "Type the answer", Modifier.fillMaxWidth(), minLines = 4, enabled = !busy,
        description = "Your answer to ${p.name}", label = "Your answer")          // (2026-12-19) a floating label (7)
    if (error.isNotBlank()) Row(Modifier.fillMaxWidth().clip(GroupShape).background(C.wash(C.red)).padding(14.dp)) {
        Text("Not sent", style = T.caption, color = C.redText); Spacer(Modifier.width(10.dp)); Text(error, style = T.subhead, color = C.label)
    }
    if (error.isBlank() && SendFlow.changed(p, vm.board)) Note(Answers.CHANGED, C.orangeText)       // 1.3.1
    Note("Next you see exactly what will be sent, and to which session. Nothing is sent before you choose Send there.")
    Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
        LButton(if (busy) "Checking…" else "Review", Modifier.weight(1f), Btn.FILLED, height = 50.dp, enabled = !busy && text.isNotBlank() && p.answerable) { vm.review() }
        LButton("Cancel", style = Btn.PLAIN) { vm.closeAnswer() }
    }
}

@Composable
private fun ConfirmView(vm: LukeViewModel, st: SendFlow.State.Confirm) {
    var left by remember(st.prepared.confirmId) { mutableLongStateOf((st.until - System.currentTimeMillis()) / 1000) }
    var tapped by remember(st.prepared.confirmId) { mutableStateOf(false) }      // shows "Sending…" at once
    LaunchedEffect(st.prepared.confirmId) {
        while (left > 0) { delay(1000); left = (st.until - System.currentTimeMillis()) / 1000 }
    }
    val target = st.prepared.target
    val total = st.prepared.expiresIn.coerceAtLeast(1)
    SheetTitle("Review", "Step 2 of 2")
    LCard(wash = C.orange) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text("Send to", style = T.footnote, color = C.label2); Spacer(Modifier.width(8.dp))
            Text(target.name, style = T.headline, color = C.label, modifier = Modifier.weight(1f))
            StatusWord("Claude session", C.purple, C.purpleText)
        }
        if (target.folder.isNotBlank()) Text(target.folder, style = T.monoSmall, color = C.label2)
        if (st.question.isNotBlank()) { Text("Answering", style = T.footnote, color = C.label2); Quote(st.question, C.label3) }
        Text("Exactly what will be sent", style = T.footnote, color = C.label2)
        ExactWords(st.prepared.text, description = "Exact text that will be sent: ${st.prepared.text}")
        // time left on the server's confirmation
        val frac = (left.toFloat() / total).coerceIn(0f, 1f)
        Column(Modifier.semantics(mergeDescendants = true) { }) {
            Box(Modifier.fillMaxWidth().height(3.dp).clip(CircleShape).background(C.fill2)) {
                Box(Modifier.fillMaxWidth(frac).fillMaxHeight().clip(CircleShape).background(if (left > 15) C.accent else C.red))
            }
            Spacer(Modifier.height(6.dp))
            Text(if (left > 0) "Valid for ${left}s" else "Expired. Go back and review it again.",
                style = T.footnote, color = if (left > 15) C.label2 else C.redText)
        }
    }
    if (SendFlow.changed(st.project, vm.board)) Note(Answers.CHANGED, C.orangeText)       // 1.3.1 (and Luke refuses it)
    LButton(if (tapped) "Sending…" else "Send to ${target.name}", Modifier.fillMaxWidth(), Btn.FILLED, enabled = left > 0 && !tapped, height = 50.dp,
        description = "Send exactly this text to ${target.name}") {
        tapped = true
        vm.confirmSend(st.prepared.text)
    }
    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        LButton("Edit", Modifier.weight(1f), Btn.PLAIN) { vm.backToEdit() }
        LButton("Cancel", Modifier.weight(1f), Btn.PLAIN) { vm.closeAnswer() }
    }
}

// ============================================================================ SETTINGS

/**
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
        // (2026-12-19, motion 8) the first time Settings shows, its groups fade up one after another
        Group(header = "Appearance", modifier = Modifier.reveal("settings", 0)) {
            Box(Modifier.padding(8.dp)) {
                Segmented(Appearance.entries.map { it.name to it.label }, Look.mode.name, { k ->
                    val a = Appearance.valueOf(k)
                    Look.mode = a                                    // applies at once (no Save), and before the next start
                    Graph.settings(sctx).appearance = a
                })
            }
        }

        Group(modifier = Modifier.reveal("settings", 1)) {
            // one switch for the two that matter most (a project needs you, a permission waits); the others under More
            val notifyOn = vm.notifyOn["needs_you"] == true || vm.notifyOn["permission"] == true
            SwitchRow("Notifications", notifyOn) { on -> vm.setNotify("needs_you", on); vm.setNotify("permission", on) }
            Hairline()
            SwitchRow("Speak replies", vm.voiceOut != VoiceOut.OFF) { on ->
                vm.setVoice(if (on) VoiceOut.LUKE else VoiceOut.OFF)      // the phone voice stays a choice under More
            }
            Hairline()
            val st = vm.status
            SwitchRow("Away mode", st?.away?.on == true, st?.away?.line ?: "Risky commands ask you first.", enabled = st != null && vm.working.isEmpty()) { vm.setAway(it) }
        }

        // More: closed until asked
        Row(
            Modifier.reveal("settings", 2).fillMaxWidth().heightIn(min = 48.dp).clip(GroupShape).background(C.cell)
                .clickable(role = Role.Button, onClickLabel = if (more) "Show less" else "Show more") { more = !more }
                .semantics(mergeDescendants = true) { stateDescription = if (more) "Expanded" else "Collapsed" }
                .padding(horizontal = 16.dp, vertical = 12.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text("More", style = T.body, color = C.label, modifier = Modifier.weight(1f))
            IconSwap(if (more) Lucide.chevronDown else Lucide.chevronRight, C.label2, size = 18.dp)
        }
        // (2026-12-19, motion 3) More opens and closes with its height
        Expand(more) { Column(verticalArrangement = Arrangement.spacedBy(24.dp)) {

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
                Triple("reminder", "Reminders", ""),                                   // 1.3
                Triple("brief", "Morning and evening brief", ""),
                Triple("handoff", "Hand-off", "Something to continue on this phone"),
                Triple("result", "Results", "A workbench job or a scheduled run is done"),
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

        ConnectionSettings(vm)                                      // 1.3
        ScheduledSettings(vm)
        RecordLink(vm)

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

        DesktopSettings(vm)

        // Kept apart from everything else, smaller, and with a Cancel.
        Group(header = "Pairing", footer = "Unpairing deletes this phone's key here and tells Luke to forget it. You can also remove the phone in Luke's Settings on the PC.") {
            if (!confirmUnpair) LButton("Unpair This Phone", Modifier.fillMaxWidth(), Btn.DESTRUCTIVE) { confirmUnpair = true }
            else Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("Unpair this phone? You will need a new code from the PC to pair again.", style = T.subhead, color = C.label)
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    LButton("Cancel", Modifier.weight(1f), Btn.TINTED) { confirmUnpair = false }
                    LButton("Unpair", Modifier.weight(1f), Btn.DESTRUCTIVE) { vm.unpair() }
                }
            }
        }
        Text("Luke phone ${BuildConfig.VERSION_NAME} · Icons: Lucide (ISC), see assets/licenses", style = T.footnote, color = C.label2,
            modifier = Modifier.padding(start = 4.dp))
        } }
    }
}
