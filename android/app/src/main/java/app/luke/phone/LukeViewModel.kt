package app.luke.phone

import android.app.Application
import android.os.Build
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateMapOf
import app.luke.phone.cards.Answers
import app.luke.phone.cards.Cards
import app.luke.phone.cards.Kind
import app.luke.phone.cards.LiveCard
import app.luke.phone.cards.PairLink
import app.luke.phone.cards.ReplyBox
import app.luke.phone.api.PromptOption
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import app.luke.phone.api.ApiException
import app.luke.phone.api.FeedItem
import app.luke.phone.api.LukeApi
import app.luke.phone.api.NotifyPrefs
import app.luke.phone.api.Offer
import app.luke.phone.api.Prepared
import app.luke.phone.api.Project
import app.luke.phone.api.SendResult
import app.luke.phone.api.SessionRow
import app.luke.phone.api.SessionView
import app.luke.phone.api.WolAdapter
import app.luke.phone.api.PcStatus
import app.luke.phone.api.NewProject
import app.luke.phone.api.ProjectList
import app.luke.phone.api.Digest
import app.luke.phone.api.DiffText
import app.luke.phone.api.Changes
import app.luke.phone.api.InboxItem
import app.luke.phone.api.FolderList
import app.luke.phone.api.FolderMade
import app.luke.phone.api.Connection
import app.luke.phone.api.Ledger
import app.luke.phone.api.ScheduleList
import app.luke.phone.api.TaskItem
import app.luke.phone.api.TaskList
import app.luke.phone.api.TimedItem
import app.luke.phone.api.TodayDoc
import app.luke.phone.api.WorkbenchJob
import app.luke.phone.audio.Recorder
import app.luke.phone.audio.Speaker
import app.luke.phone.notify.LiveService
import app.luke.phone.notify.PollWorker
import app.luke.phone.remote.Wol
import app.luke.phone.widget.LukeWidget
import kotlinx.serialization.builtins.ListSerializer
import app.luke.phone.push.Push
import app.luke.phone.send.SendApi
import app.luke.phone.send.SendFlow
import app.luke.phone.store.VoiceOut
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

enum class Screen { PAIR, HOME, TODAY, BOARD, SESSIONS, SESSION, ANSWER, SETTINGS, CHANGES, DIFF, NEW_TASK, RECORD }
/** Why Luke can't be reached: the PC (asleep, off, no Tailscale) or Luke himself (the PC answers, he does not). */
enum class Down { NONE, PC, LUKE }
enum class Conn { UNKNOWN, ONLINE, OFFLINE }
enum class Mic { IDLE, RECORDING, SENDING }

/** A reply being written. Hidden once the same turn has arrived in the feed. */
data class LiveTurn(val turn: String, val heard: String = "", val text: String = "", val state: String = "thinking",
                    val offer: Offer? = null, val error: String = "")

class LukeViewModel(app: Application) : AndroidViewModel(app) {
    private val ctx = app.applicationContext
    private val settings = Graph.settings(ctx)
    private val speaker = Speaker(ctx)
    private val recorder = Recorder()

    var screen by mutableStateOf(if (Graph.paired(ctx)) Screen.HOME else Screen.PAIR)
    var conn by mutableStateOf(Conn.UNKNOWN); private set
    var connNote by mutableStateOf(""); private set
    val feed = mutableStateListOf<FeedItem>()
    var board by mutableStateOf<List<Project>>(emptyList()); private set
    var boardLoaded by mutableStateOf(false); private set
    var focusProject by mutableStateOf<String?>(null)
    var live by mutableStateOf<LiveTurn?>(null); private set
    var mic by mutableStateOf(Mic.IDLE); private set
    var note by mutableStateOf(""); private set        // one-line toast under the header

    // Pairing
    var pairBusy by mutableStateOf(false); private set
    var pairError by mutableStateOf(""); private set
    var askNotifyPermission by mutableStateOf(false)

    // Settings mirrors
    var voiceOut by mutableStateOf(settings.voiceOut); private set
    var notifyOn by mutableStateOf(kinds.associateWith { settings.notify(it) }); private set

    // Confirm-before-send
    private val sendApi = object : SendApi {
        override fun prepareSend(projectId: String, askId: String, text: String): Prepared = api().prepareSend(projectId, askId, text)
        override fun send(p: Prepared): SendResult = api().send(p)
    }
    private val flow = SendFlow(sendApi)
    var send by mutableStateOf<SendFlow.State>(SendFlow.State.Idle); private set

    // Sessions on the phone: the list, and the one being read
    var sessions by mutableStateOf<List<SessionRow>>(emptyList()); private set
    var sessionsLoaded by mutableStateOf(false); private set
    var session by mutableStateOf<SessionView?>(null); private set
    var sessionId by mutableStateOf<String?>(null); private set
    var sessionBusy by mutableStateOf(false); private set
    var sessionError by mutableStateOf(""); private set
    private var sessionJob: Job? = null
    var sessionN by mutableStateOf(40); private set

    // Remote access (2026-12-16)
    var inbox by mutableStateOf<List<InboxItem>>(emptyList()); private set
    var changes by mutableStateOf<Changes?>(null); private set
    var changesFor by mutableStateOf(""); private set
    var diffText by mutableStateOf<DiffText?>(null); private set
    var digest by mutableStateOf<Digest?>(null); private set
    var projectList by mutableStateOf<ProjectList?>(null); private set
    var status by mutableStateOf<PcStatus?>(null); private set
    var down by mutableStateOf(Down.NONE); private set
    var locked by mutableStateOf(false)
    var liveOn by mutableStateOf(settings.live); private set
    var lockOn by mutableStateOf(settings.lock); private set
    var tapTalk by mutableStateOf(false); private set
    var working by mutableStateOf(""); private set           // a short "doing it" line for long actions

    // Live cards, answers, quiet lines, a pairing link (2026-12-18)
    var cards by mutableStateOf<List<LiveCard>>(emptyList()); private set
    private val pressed = mutableStateMapOf<String, Answers.Mark>()          // card key -> what was done ("allowed"), shown at once
    val replies = mutableStateMapOf<String, ReplyBox>()                      // card key -> your own words, until they have gone (1.3.1)
    val quiet = mutableStateListOf<Pair<Long, String>>().also { it.addAll(settings.quietLines) }
    var dismissed by mutableStateOf(settings.dismissedCards); private set
    var pairPrefill by mutableStateOf<PairLink.Parsed?>(null)
    private val cardGone = HashMap<String, Long>()
    private var lastCards = emptyMap<String, LiveCard>()

    // 1.3 (2026-12-21): the list and reminders, Today, workbench jobs, scheduled work, connections, the record
    var tasks by mutableStateOf<TaskList?>(null); private set
    var today by mutableStateOf<TodayDoc?>(null); private set
    var todayAt by mutableStateOf(0L); private set          // when the copy arrived (the countdown runs from the PC's clock)
    var todayLoading by mutableStateOf(false); private set
    private var todayFreshAt = 0L
    var jobs by mutableStateOf<List<WorkbenchJob>?>(null); private set
    var schedule by mutableStateOf<ScheduleList?>(null); private set
    var connections by mutableStateOf<List<Connection>?>(null); private set
    var ledger by mutableStateOf<Ledger?>(null); private set
    var ledgerTab by mutableStateOf("actions"); private set
    var ledgerDays by mutableStateOf(1); private set
    var ledgerError by mutableStateOf(""); private set
    var taskLine by mutableStateOf<Pair<String, String>?>(null); private set     // (what was done, change id for Undo)
    val taskBusy = mutableStateMapOf<String, String>()

    private var seq = 0L
    private var feedJob: Job? = null
    private var boardJob: Job? = null
    private var pendingOpen: Pair<String, Boolean>? = null

    val baseUrl: String get() = settings.baseUrl
    val deviceId: String get() = settings.deviceId

    private fun api(): LukeApi = Graph.api(ctx) ?: throw ApiException(401, "unpaired", "This phone is not paired.")

    // ---------------------------------------------------------------- foreground loops

    fun onForeground() {
        if (screen == Screen.PAIR) return
        if (feedJob?.isActive != true) feedJob = viewModelScope.launch(Dispatchers.IO) { feedLoop() }
        if (boardJob?.isActive != true) boardJob = viewModelScope.launch(Dispatchers.IO) { boardLoop() }
        if (screen == Screen.SESSIONS || screen == Screen.SESSION) startSessionLoop()
        speaker.prepare()
        LiveService.sync(ctx)
        val away = System.currentTimeMillis() - settings.lastSeen
        viewModelScope.launch(Dispatchers.IO) {
            refreshStatus()
            refreshInbox()
            if (settings.lastSeen > 0 && away > 30 * 60_000L) loadDigest(settings.lastSeen / 1000.0)
        }
    }

    fun onBackground() {
        settings.lastSeen = System.currentTimeMillis()
        feedJob?.cancel(); boardJob?.cancel(); sessionJob?.cancel()
        if (screen != Screen.PAIR && Graph.paired(ctx)) PollWorker.soon(ctx)
        if (mic == Mic.RECORDING) { recorder.cancel(); mic = Mic.IDLE }
    }

    private suspend fun feedLoop() {
        val longApi = Graph.api(ctx, readTimeoutMs = 40_000) ?: return
        var backoff = 1000L
        while (currentCoroutineContext().isActive) {
            try {
                val f = longApi.feed(seq, if (seq == 0L) 0 else 20)
                withContext(Dispatchers.Main) {
                    if (seq == 0L) feed.clear()
                    val known = feed.map { it.seq }.toHashSet()
                    val fresh = f.items.filter { it.seq !in known }
                    feed.addAll(fresh)
                    // 1.3: a reminder's card comes from the list itself; a result names its job or run
                    if (fresh.any { it.kind == "event" && it.event in setOf("reminder", "missed", "task") }) refreshTasks()
                    if (fresh.any { it.kind == "event" && it.event == "result" }) { refreshJobs(); refreshSchedule() }
                    while (feed.size > 300) feed.removeAt(0)
                    seq = maxOf(seq, f.seq)
                    online()
                    live?.let { l -> if (l.state == "done" && l.offer == null && feed.any { it.turn == l.turn && it.kind == "luke" }) live = null }
                    recomputeCards()
                }
                settings.notifiedSeq = maxOf(settings.notifiedSeq, f.seq)   // seen in the app: not notified again
                backoff = 1000L
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                if (handleError(e)) return
                delay(backoff); backoff = (backoff * 2).coerceAtMost(15_000)
            }
        }
    }

    private suspend fun boardLoop() {
        var n = 0
        while (currentCoroutineContext().isActive) {
            refreshBoardNow()
            // the Luke tab's cards are live: its sessions are read with the board (the Sessions screens loop on their own)
            if (screen != Screen.SESSIONS && screen != Screen.SESSION) refreshSessionsNow()
            if (n % 4 == 0) { refreshStatus(); refreshTasksNow() }       // 1.3: and the list (a reminder's card)
            if (n == 0 && jobs == null) refreshJobsNow()
            n++
            delay(8_000)
        }
    }

    // ---------------------------------------------------------------- live cards (2026-12-18)

    /** Rebuild the cards from what the app has. A card whose thing is over stays 2.5 s (as on the PC), then goes and
     *  leaves one quiet line. */
    fun recomputeCards() {
        val now = System.currentTimeMillis()
        val live = runCatching { Cards.model(sessions, board, feed.toList(), now, dismissed, tasks?.tasks.orEmpty(), jobs.orEmpty()) }.getOrDefault(emptyList())
        // 1.3.1: a mark belongs to the question it answered; a card that asks something new is live at once
        for (c in live) pressed[c.key]?.let { m ->
            if (!m.standsFor(Answers.about(c))) { pressed.remove(c.key); if (m.sent) addQuiet(m.line) else m.dropped = true }
        }
        val list = live + Answers.kept(lastCards, live.map { it.key }.toSet(), replies)
        val byKey = list.associateBy { it.key }
        for ((k, c) in lastCards) if (k !in byKey && k !in cardGone) {
            cardGone[k] = now
            viewModelScope.launch {
                delay(2_600)
                if (k !in modelKeys && cardGone.remove(k) != null) {
                    lastCards = lastCards - k
                    cards = cards.filter { it.key != k }
                    val what = pressed.remove(k)?.what
                    when {
                        c.over -> {}                                             // its title said it had gone
                        c.kind == Kind.REMINDER -> if (what != "snoozed") addQuiet("${c.name} — ${what ?: "cleared"}")
                        c.resolves -> addQuiet("${c.name} — ${what ?: if (c.kind == Kind.PERM) "permission answered" else "answered"}")
                        c.kind == Kind.DONE -> addQuiet("${c.name} — finished")
                    }
                }
            }
        }
        for (k in byKey.keys) cardGone.remove(k)
        lastCards = lastCards.filterKeys { it in cardGone } + byKey
        modelKeys = byKey.keys
        cards = (list + lastCards.filterKeys { it in cardGone }.values).sortedBy { it.kind.ordinal }
    }
    private var modelKeys = emptySet<String>()

    private fun addQuiet(text: String) {
        // after the newest line it follows, even when the phone's clock is a little behind the PC's (feed times are the PC's)
        val newest = ((feed.lastOrNull()?.t ?: 0.0) * 1000).toLong() + 1
        quiet.add(maxOf(System.currentTimeMillis(), newest) to text)
        while (quiet.size > 40) quiet.removeAt(0)
        settings.quietLines = quiet.toList()
    }

    private fun mark(c: LiveCard, what: String): Answers.Mark {
        val m = Answers.Mark(what, Answers.about(c), "${c.name} — $what")
        pressed[c.key] = m
        viewModelScope.launch { delay(60_000); unmark(c, m) }
        return m
    }

    /** Only its own mark: another question's may stand there by now. */
    private fun unmark(c: LiveCard, m: Answers.Mark) { if (pressed[c.key] === m) pressed.remove(c.key) }

    private fun sent(c: LiveCard, m: Answers.Mark) {
        m.sent = true
        if (m.dropped) addQuiet(m.line)
        if (replies[c.key]?.about == m.about) replies.remove(c.key)
    }

    /** What was done with this card ("allowed"), while it still asks the same thing; null: it can be answered. */
    fun done(c: LiveCard): String? = pressed[c.key]?.takeIf { it.standsFor(Answers.about(c)) }?.what
    fun answered(p: Project): Boolean = pressed[Cards.key(p.id, p.name)]?.standsFor(Answers.question(p.askId)) == true

    // Your own words to a card (1.3.1). The box belongs to the question it was opened on: when that changes it says so, once,
    // under the box; words not touched since go nowhere on the first Send. What you wrote stays until it has gone.
    fun openReply(c: LiveCard) { if (c.key !in replies) replies[c.key] = ReplyBox(Answers.about(c)) }
    fun editReply(c: LiveCard, text: String) { replies[c.key]?.let { replies[c.key] = it.edited(c, text, System.currentTimeMillis()) } }
    fun closeReply(c: LiveCard) {
        replies.remove(c.key); if (c.over) { pressed.remove(c.key); lastCards = lastCards - c.key }      // over already: it goes at once
        recomputeCards()
    }
    fun sendReply(c: LiveCard) {
        val r = replies[c.key] ?: return
        val t = r.text.trim()
        if (t.isEmpty() || r.sending || !Answers.takesWords(c) || done(c) != null) return
        if (r.moved(c)) { replies[c.key] = r.refused(c); return }
        replies[c.key] = r.copy(sending = true)
        if (c.kind == Kind.ASK && c.free != null) pressCard(c, c.free, "answered “${t.take(40)}”", t) else answerCard(c, t, boxed = true)
    }

    /** It did not go: the words are back in their box with why under it, and nowhere else unless the box has gone. */
    private fun replyBack(key: String, e: Exception, why: String) {
        val now = cards.firstOrNull { it.key == key } ?: inbox.map { Answers.card(it) }.firstOrNull { it.key == key }
        replies[key]?.let { if (it.sending) replies[key] = it.back(now, why, Answers.moved(e)) }
        if (now == null) toast(why)
        recomputeCards()
    }

    /** Allow / Deny / an option: pressed in that session, only while its screen shows the same prompt (sig). */
    fun pressCard(c: LiveCard, o: PromptOption, what: String, text: String = "") {
        if (c.sessionId.isBlank() || c.over || done(c) != null) return
        val m = mark(c, what)
        viewModelScope.launch(Dispatchers.IO) {
            val err = try { api().sessionAnswer(c.sessionId, c.sig, o.n, text); null }
                catch (e: CancellationException) { throw e } catch (e: Exception) { e }
            val boxed = text.isNotEmpty()
            val why = err?.let { if (boxed) Answers.why(it, c.name) else Answers.whyPress(it, c.name) }.orEmpty()
            val wait = err != null && Answers.moved(err)               // what it asks now comes first, then why
            withContext(Dispatchers.Main) { if (err == null) sent(c, m) else { unmark(c, m); if (!boxed) toast(why) else if (!wait) replyBack(c.key, err, why) } }
            refreshSessionsNow(); refreshInbox()
            if (err != null && boxed && wait) withContext(Dispatchers.Main) { replyBack(c.key, err, why) }
        }
    }

    /** Yes / No / your own words to a project's question: to the conversation that asked, as a reply, with the question it
     *  was given to ([LiveCard.askId]). A refusal shows Luke's words (under the box when [boxed]) and looks at the board again. */
    fun answerCard(c: LiveCard, text: String, boxed: Boolean = false) {
        if (c.projectId.isBlank() || text.isBlank() || c.over || done(c) != null) return
        val m = mark(c, "answered “${text.trim().removeSuffix(".").take(40)}”")
        viewModelScope.launch(Dispatchers.IO) {
            val r = try { api().reply(c.projectId, text.trim(), c.askId).text }
                catch (e: CancellationException) { throw e } catch (e: Exception) {
                    val why = Answers.why(e, c.name)
                    val wait = Answers.moved(e)
                    withContext(Dispatchers.Main) { unmark(c, m); if (!boxed) toast(why) else if (!wait) replyBack(c.key, e, why) }
                    refreshBoardNow(); refreshInbox()
                    if (boxed && wait) withContext(Dispatchers.Main) { replyBack(c.key, e, why) }
                    return@launch
                }
            withContext(Dispatchers.Main) { sent(c, m); if (r.isNotBlank()) toast(r) }
            delay(2_500); refreshBoardNow(); refreshInbox()
        }
    }

    fun answerProject(p: Project, text: String) =
        answerCard(LiveCard(key = Cards.key(p.id, p.name), kind = Kind.QUESTION, word = "", name = p.name, title = "", projectId = p.id, askId = p.askId), text)

    fun dismissCard(c: LiveCard) {
        dismissed = dismissed + c.dismissKey.ifBlank { c.key }
        settings.dismissedCards = dismissed
        if (c.kind == Kind.DONE) addQuiet("${c.name} — finished")
        lastCards = lastCards - c.key
        recomputeCards()
    }

    /** The QR code's luke-pair:// link (or one pasted): the address and the code are filled in and paired at once. */
    fun pairFromLink(link: String): Boolean {
        val p = PairLink.parse(link) ?: return false
        if (Graph.paired(ctx)) { toast("This phone is already paired. To pair it again, unpair it in Settings first."); return true }
        pairPrefill = p
        screen = Screen.PAIR
        if (p.base != null) pair(p.base, p.code)
        return true
    }

    fun refreshBoard() { viewModelScope.launch(Dispatchers.IO) { refreshBoardNow() } }

    private suspend fun refreshBoardNow() {
        try {
            val b = api().board()
            withContext(Dispatchers.Main) {
                board = b.projects.sortedWith(compareBy({ it.status.order }, { it.ageS }))
                boardLoaded = true
                online()
                recomputeCards()
                pendingOpen?.let { (id, answer) -> pendingOpen = null; openProject(id, answer) }
            }
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            handleError(e)
        }
    }

    private fun online() { conn = Conn.ONLINE; connNote = ""; down = Down.NONE }

    /** True when the phone has been unpaired and loops must stop. */
    private suspend fun handleError(e: Exception): Boolean = withContext(Dispatchers.Main) {
        android.util.Log.w("Luke", "request failed: ${e.javaClass.simpleName}: ${e.message}")
        if (e is ApiException && e.unpaired) {
            forget("This phone was removed on the PC, or Luke no longer knows it. Pair it again.")
            true
        } else {
            conn = Conn.OFFLINE
            // tailscale serve answers 502/503/504 when the PC is up but nothing listens behind it: Luke is not running
            down = if (e is ApiException && e.status in 502..504) Down.LUKE else if (e is ApiException) Down.NONE else Down.PC
            connNote = when (down) {
                Down.LUKE -> "Your PC is on, but Luke isn't running on it."
                Down.PC -> "Your PC can't be reached: it may be asleep or off, or Tailscale is off on one of them."
                else -> (e as? ApiException)?.message ?: "Cannot reach Luke."
            }
            false
        }
    }

    // ---------------------------------------------------------------- pairing

    fun pair(urlInput: String, code: String) {
        val base = LukeApi.normalizeBaseUrl(urlInput)
        if (base == null) { pairError = "That address is not usable."; return }
        if (code.filter { it.isDigit() }.length != 6) { pairError = "The code has six digits."; return }
        pairBusy = true; pairError = ""
        viewModelScope.launch(Dispatchers.IO) {
            val msg = try {
                val a = LukeApi(base, { null }, app.luke.phone.api.HttpTransport())
                val h = a.hello()
                if (h.api < 1) throw ApiException(0, "api", "That server does not speak the phone API.")
                val r = a.pair(code, Build.MODEL ?: "Android phone", BuildConfig.VERSION_NAME)
                Graph.tokens(ctx).set(r.token)
                settings.baseUrl = base
                settings.deviceId = r.deviceId
                null
            } catch (e: ApiException) {
                if (e.error == "bad_code" && e.triesLeft != null) "${e.message} ${e.triesLeft} tries left." else e.message
            } catch (e: Exception) {
                "Cannot reach $base. Check that Tailscale is on, on both devices, and that Luke is running. (${e.javaClass.simpleName})"
            }
            withContext(Dispatchers.Main) {
                pairBusy = false
                if (msg != null) { pairError = msg; return@withContext }
                seq = 0; feed.clear(); board = emptyList(); boardLoaded = false; pairPrefill = null
                screen = Screen.HOME
                askNotifyPermission = true
                PollWorker.schedule(ctx)
                Push.register(ctx)
                pushPrefs()
                onForeground()
            }
        }
    }

    fun unpair() {
        viewModelScope.launch(Dispatchers.IO) {
            runCatching { api().unpair() }
            withContext(Dispatchers.Main) { forget("Unpaired. Remove it on the PC too if it is still listed.") }
        }
    }

    private fun forget(why: String) {
        onBackground()
        Push.unregister(ctx)
        Graph.tokens(ctx).clear()
        settings.clearPairing()
        PollWorker.cancel(ctx)
        feed.clear(); board = emptyList(); live = null; seq = 0; status = null; cards = emptyList(); lastCards = emptyMap()
        tasks = null; today = null; jobs = null; schedule = null; connections = null; ledger = null; taskLine = null; taskBusy.clear(); pressed.clear(); replies.clear()
        flow.cancel(); send = flow.state
        pairError = why
        screen = Screen.PAIR
    }

    // ---------------------------------------------------------------- talking to Luke

    fun say(text: String) {
        val t = text.trim()
        if (t.isEmpty() || busy) return
        speaker.stop()
        live = LiveTurn(turn = "", state = "thinking")
        viewModelScope.launch(Dispatchers.IO) {
            try {
                val id = api().chat(t, voiceOut == VoiceOut.LUKE)
                followTurn(id, "")
            } catch (e: CancellationException) { throw e
            } catch (e: Exception) {
                withContext(Dispatchers.Main) { live = LiveTurn("", state = "error", error = errorText(e)) }
                handleError(e)
            }
        }
    }

    val busy: Boolean get() = live?.let { it.state != "done" && it.state != "error" } == true || mic != Mic.IDLE

    fun micDown(): Boolean {
        if (busy) return false
        speaker.stop()
        val ok = recorder.start()
        mic = if (ok) Mic.RECORDING else Mic.IDLE
        if (!ok) toast("The microphone could not be opened.")
        return ok
    }

    fun micUp() {
        if (mic != Mic.RECORDING) return
        val wav = recorder.stop()
        if (wav == null) { mic = Mic.IDLE; toast("Hold the button while you speak."); return }
        mic = Mic.SENDING
        live = LiveTurn("", state = "listening")
        viewModelScope.launch(Dispatchers.IO) {
            try {
                val r = api().voice(wav, voiceOut == VoiceOut.LUKE)
                withContext(Dispatchers.Main) { mic = Mic.IDLE }
                if (r.turn == null || r.heard.isBlank()) {
                    withContext(Dispatchers.Main) { live = LiveTurn("", state = "error", error = "Luke did not catch that.") }
                } else followTurn(r.turn, r.heard)
            } catch (e: CancellationException) { throw e
            } catch (e: Exception) {
                withContext(Dispatchers.Main) { mic = Mic.IDLE; live = LiveTurn("", state = "error", error = errorText(e)) }
                handleError(e)
            }
        }
    }

    private suspend fun followTurn(id: String, heard: String) {
        withContext(Dispatchers.Main) { live = LiveTurn(id, heard = heard) }
        var got = 0
        var text = ""
        val a = api()
        val until = System.currentTimeMillis() + 180_000
        var misses = 0
        while (System.currentTimeMillis() < until) {
            val p = try { a.turn(id, got) } catch (e: java.io.IOException) {
                if (++misses > 10) throw e
                delay(1000); continue
            }
            misses = 0
            text += p.text
            got = if (p.length > 0) p.length else text.length
            withContext(Dispatchers.Main) { live = LiveTurn(id, heard, text, p.state, p.offer, p.error) }
            if (p.done) {
                if (p.state == "done") speak(id, text)
                return
            }
            delay(400)
        }
        withContext(Dispatchers.Main) { live = LiveTurn(id, heard, text, "error", null, "Luke took too long.") }
    }

    private suspend fun speak(turn: String, text: String) {
        when (voiceOut) {
            VoiceOut.OFF -> {}
            VoiceOut.ANDROID -> withContext(Dispatchers.Main) { speaker.sayWithPhone(text) }
            VoiceOut.LUKE -> {
                val wav = runCatching { api().speak(turn) }.getOrNull()
                withContext(Dispatchers.Main) {
                    if (wav != null) runCatching { speaker.playWav(wav) }.onFailure { speaker.sayWithPhone(text) }
                    else speaker.sayWithPhone(text)
                }
            }
        }
    }

    fun stopSpeaking() = speaker.stop()

    /** For the signal line only: the microphone's loudness (0..1) while recording, and whether a reply is playing. */
    fun micLevel(): Float = recorder.level
    fun speakingNow(): Boolean = speaker.speaking()
    fun dismissLive() { live = null }

    // ---------------------------------------------------------------- sessions on the phone

    fun openSessions() {
        screen = Screen.SESSIONS; sessionId = null; session = null; sessionError = ""
        startSessionLoop()
    }

    fun openSession(id: String) {
        if (sessionId != id) session = null
        sessionId = id; sessionError = ""; screen = Screen.SESSION
        startSessionLoop()
        viewModelScope.launch(Dispatchers.IO) { refreshSessionsNow() }
    }

    /** From a board row or one of Luke's lines: the open session of that project, if there is one. */
    fun openSessionFor(projectId: String, name: String = "") {
        viewModelScope.launch(Dispatchers.IO) {
            val hit = try {
                api().sessions().sessions.also { l -> withContext(Dispatchers.Main) { sessions = l; sessionsLoaded = true } }
                    .firstOrNull { it.projectId == projectId }
            } catch (e: CancellationException) { throw e } catch (e: Exception) { handleError(e); return@launch }
            withContext(Dispatchers.Main) {
                if (hit != null) openSession(hit.id)
                else toast("${name.ifBlank { "That project" }} has no session open. Ask Luke to open it.")
            }
        }
    }

    fun closeSession() { openSessions() }

    private fun startSessionLoop() {
        if (sessionJob?.isActive == true) return
        sessionJob = viewModelScope.launch(Dispatchers.IO) {
            while (currentCoroutineContext().isActive && (screen == Screen.SESSIONS || screen == Screen.SESSION)) {
                refreshSessionsNow()
                delay(if (screen == Screen.SESSION) 2_500 else 5_000)
            }
        }
    }

    private suspend fun refreshSessionsNow() {
        val id = sessionId
        try {
            if (screen == Screen.SESSION && id != null) {
                val v = api().session(id)
                withContext(Dispatchers.Main) { if (sessionId == id) { session = v; if (sessionError.startsWith("That session")) sessionError = "" }; online() }
            } else {
                val l = api().sessions().sessions
                withContext(Dispatchers.Main) { sessions = l; sessionsLoaded = true; online(); recomputeCards() }
                refreshInbox()
            }
        } catch (e: CancellationException) {
            throw e
        } catch (e: ApiException) {
            if (e.status == 404 && id != null) withContext(Dispatchers.Main) { sessionError = e.message } else handleError(e)
        } catch (e: Exception) {
            handleError(e)
        }
    }

    /** What the user typed in a session's own view goes in as written, at once (no review: they are looking at it). */
    fun sendToSession(text: String, done: (Boolean) -> Unit) {
        val id = sessionId ?: return
        if (text.isBlank() || sessionBusy) return
        sessionBusy = true; sessionError = ""
        viewModelScope.launch(Dispatchers.IO) {
            val r = try {
                val s = api().sessionSend(id, text)
                if (s.queued) "QUEUED" else null
            } catch (e: CancellationException) { throw e } catch (e: ApiException) { e.message } catch (e: Exception) { "Could not reach Luke." }
            withContext(Dispatchers.Main) {
                sessionBusy = false
                if (r == "QUEUED") toast("It is busy. That goes in as soon as it finishes.")
                else if (r != null) sessionError = r
                done(r == null || r == "QUEUED")
            }
            refreshSessionsNow()
        }
    }

    /** Choose option [n] of the prompt the phone is showing (with [text] for "Type something"), like a key in the CLI. */
    fun answerPrompt(sig: String, n: Int, text: String = "", done: (Boolean) -> Unit = {}) {
        val id = sessionId ?: return
        if (sessionBusy) return
        sessionBusy = true; sessionError = ""
        viewModelScope.launch(Dispatchers.IO) {
            val r = try { api().sessionAnswer(id, sig, n, text); null }
                catch (e: CancellationException) { throw e } catch (e: ApiException) { e.message } catch (e: Exception) { "Could not reach Luke." }
            withContext(Dispatchers.Main) {
                sessionBusy = false
                if (r != null) sessionError = r
                done(r == null)
            }
            refreshSessionsNow()
        }
    }

    // ---------------------------------------------------------------- remote access (2026-12-16)

    private val wolJson = kotlinx.serialization.json.Json { ignoreUnknownKeys = true }

    /** Run [call] off the main thread; its line (or the error) is shown as a toast. */
    private fun act(doing: String, call: suspend () -> String?) {
        working = doing
        viewModelScope.launch(Dispatchers.IO) {
            val r = try { call() } catch (e: CancellationException) { throw e } catch (e: ApiException) { e.message } catch (e: Exception) { errorText(e) }
            withContext(Dispatchers.Main) { working = ""; if (!r.isNullOrBlank()) toast(r) }
        }
    }

    suspend fun refreshInbox() {
        try {
            val l = api().inbox().items
            withContext(Dispatchers.Main) { inbox = l }
            settings.needCount = l.size
            LukeWidget.updateAll(ctx)
        } catch (e: CancellationException) { throw e } catch (e: Exception) { }
    }

    suspend fun refreshStatus() {
        try {
            val st = api().status()
            withContext(Dispatchers.Main) { status = st }
            if (st.wol.isNotEmpty()) settings.wol = wolJson.encodeToString(ListSerializer(WolAdapter.serializer()), st.wol)
        } catch (e: CancellationException) { throw e } catch (e: Exception) { }
    }

    /** An option of a prompt shown in the inbox (no session view open). */
    fun answerInbox(item: InboxItem, n: Int) {
        val p = item.prompt ?: return
        act("Answering…") {
            val r = api().sessionAnswer(item.sessionId, p.sig, n)
            refreshInbox()
            "Answered ${item.name}: ${r.chose}"
        }
    }

    /** What you wrote to a question or a prompt in the inbox: the same way as on its card. */
    fun replyInbox(item: InboxItem) = sendReply(Answers.card(item))

    fun interruptSession() {
        val id = sessionId ?: return
        act("Stopping…") { api().interrupt(id); refreshSessionsNow(); "Stopped. It is waiting for you." }
    }

    fun endSession() {
        val id = sessionId ?: return
        act("Ending…") { val r = api().endSession(id); withContext(Dispatchers.Main) { openSessions() }; "${r.name.ifBlank { "The session" }} has ended." }
    }

    fun loadEarlier() { sessionN = (sessionN + 60).coerceAtMost(200); viewModelScope.launch(Dispatchers.IO) { refreshSessionsNow() } }

    /** Swipe between open sessions: the next (+1) or previous (-1) in the list. */
    fun stepSession(dir: Int) {
        val l = sessions; val i = l.indexOfFirst { it.id == sessionId }
        if (l.size < 2 || i < 0) return
        openSession(l[(i + dir + l.size) % l.size].id)
    }

    private var changesFrom = Screen.BOARD
    fun closeChanges() { screen = changesFrom }
    fun backToChanges() { screen = Screen.CHANGES }

    fun openChanges(projectId: String) {
        if (screen != Screen.CHANGES && screen != Screen.DIFF) changesFrom = screen
        changesFor = projectId; changes = null; screen = Screen.CHANGES
        viewModelScope.launch(Dispatchers.IO) {
            val c = try { api().changes(projectId) } catch (e: CancellationException) { throw e } catch (e: Exception) { Changes(message = errorText(e)) }
            withContext(Dispatchers.Main) { if (changesFor == projectId) changes = c }
        }
    }

    fun allowReading() {
        val pid = changesFor
        act("Allowing…") { api().allowReading(pid); withContext(Dispatchers.Main) { openChanges(pid) }; "Luke may read that project now." }
    }

    fun openDiff(path: String = "", commit: String = "") {
        val pid = changesFor
        diffText = null; screen = Screen.DIFF
        viewModelScope.launch(Dispatchers.IO) {
            val d = try { api().diff(pid, path, commit) } catch (e: CancellationException) { throw e } catch (e: Exception) { DiffText(message = errorText(e)) }
            withContext(Dispatchers.Main) { diffText = d }
        }
    }

    suspend fun loadDigest(since: Double) {
        try {
            val d = api().digest(since)
            withContext(Dispatchers.Main) { digest = if (d.projects.isEmpty()) null else d }
        } catch (e: CancellationException) { throw e } catch (e: Exception) { }
    }

    fun dismissDigest() { digest = null }

    fun openNewTask() {
        screen = Screen.NEW_TASK
        folders = null; foldersError = ""         // read the places again: one may have been chosen on the PC since
        if (projectList == null) viewModelScope.launch(Dispatchers.IO) {
            val l = try { api().projects() } catch (e: CancellationException) { throw e } catch (e: Exception) { null }
            withContext(Dispatchers.Main) { projectList = l ?: ProjectList() }
        }
    }

    // ---------------------------------------------------------------- new projects: browse and New Folder (1.2.0)
    var folders by mutableStateOf<FolderList?>(null); private set
    var foldersError by mutableStateOf(""); private set
    var foldersLoading by mutableStateOf(false); private set
    var folderBusy by mutableStateOf(false); private set
    private var foldersJob: Job? = null

    /** One level of a place chosen on the PC: [root] "" = the first place, [path] "" or one folder name. */
    fun browseFolders(root: String = folders?.root ?: "", path: String = "") {
        foldersJob?.cancel()
        foldersLoading = true; foldersError = ""
        foldersJob = viewModelScope.launch(Dispatchers.IO) {
            val r = try { api().folders(root, path) to "" }
                catch (e: CancellationException) { throw e } catch (e: ApiException) { null to e.message } catch (e: Exception) { null to errorText(e) }
            withContext(Dispatchers.Main) {
                foldersLoading = false
                if (r.first != null) folders = r.first else foldersError = r.second
            }
        }
    }

    /** Makes a folder where the browser stands; [onMade] gets it (on the main thread) so the task can start there. */
    fun makeFolder(name: String, git: Boolean, github: Boolean = false, onError: (String) -> Unit, onMade: (FolderMade) -> Unit) {
        val l = folders ?: return
        if (folderBusy) return
        folderBusy = true
        viewModelScope.launch(Dispatchers.IO) {
            val r = try { api().newFolder(l.root, l.path, name, git, github && git && l.github?.ready == true) to "" }
                catch (e: CancellationException) { throw e } catch (e: ApiException) { null to e.message } catch (e: Exception) { null to errorText(e) }
            withContext(Dispatchers.Main) {
                folderBusy = false
                val m = r.first
                if (m != null && m.key.isNotBlank()) {
                    onMade(m)
                    toast(app.luke.phone.cards.FolderName.madeLine(m.name, m.git, m.note, m.githubUrl, m.githubNote))
                    browseFolders(l.root, l.path)
                } else onError(r.second.ifBlank { "Luke couldn't make that folder." })
            }
        }
    }

    fun startTask(p: NewProject, model: String, effort: String, mode: String, prompt: String) {
        act("Starting…") {
            val r = api().newTask(p.key, model, effort, mode, prompt)
            withContext(Dispatchers.Main) { projectList = null; if (r.sessionId.isNotBlank()) openSession(r.sessionId) else openSessions() }
            "Started a new conversation in ${r.name}."
        }
    }

    fun setAway(on: Boolean) = act(if (on) "Turning away mode on…" else "Turning away mode off…") {
        val r = api().setAway(on = on); refreshStatus()
        withContext(Dispatchers.Main) { status = status?.copy(away = r) }        // 1.3.1: the switch and the line under it say it: no toast as well
        null
    }

    fun setStayAwake(on: Boolean) = act("Saving…") {
        api().setAway(stayAwake = on); refreshStatus(); if (on) "Your PC will stay awake while you're away." else "Your PC may sleep as usual."
    }

    /** Wake-on-LAN from the phone: works on the same home network as the PC. */
    fun wakePc() {
        val list = runCatching { wolJson.decodeFromString(ListSerializer(WolAdapter.serializer()), settings.wol) }.getOrNull().orEmpty()
        if (list.isEmpty()) { toast("I don't know your PC's network details yet. Open Luke once while the PC is on."); return }
        act("Waking your PC…") {
            val n = Wol.wake(list)
            if (n > 0) "Wake signal sent. If your PC allows it, it should be up in a moment." else "I couldn't send the wake signal."
        }
    }

    fun setLive(on: Boolean) { settings.live = on; liveOn = on; LiveService.sync(ctx) }
    fun setLock(on: Boolean) { settings.lock = on; lockOn = on }

    /** A photo or file from the phone into the open session, with what you typed as its caption. */
    fun upload(bytes: ByteArray, name: String, caption: String, done: (Boolean) -> Unit) {
        val id = sessionId ?: return
        sessionBusy = true
        viewModelScope.launch(Dispatchers.IO) {
            val r = try { api().upload(id, name, caption, bytes); null }
                catch (e: CancellationException) { throw e } catch (e: ApiException) { e.message } catch (e: Exception) { errorText(e) }
            withContext(Dispatchers.Main) { sessionBusy = false; if (r != null) sessionError = r else toast("Sent to the session."); done(r == null) }
            refreshSessionsNow()
        }
    }

    /** TALK on the widget: open listening; a tap on the button sends it. */
    fun startTapTalk() { if (micDown()) tapTalk = true }
    fun stopTapTalk() { tapTalk = false; micUp() }

    // ---------------------------------------------------------------- board, answers, sends

    fun openProject(id: String, answer: Boolean) {
        val p = board.firstOrNull { it.id == id }
        if (p == null) {
            if (!boardLoaded) { pendingOpen = id to answer; screen = Screen.BOARD; return }
            screen = Screen.BOARD; toast("That project is no longer on the board."); return
        }
        focusProject = id
        if (answer && p.answerable && p.questions.isNotEmpty()) startAnswer(p, p.questions.first())
        else screen = Screen.BOARD
    }

    fun startAnswer(p: Project, question: String, text: String = "") {
        flow.start(p, question, text)
        send = flow.state
        screen = Screen.ANSWER
    }

    fun startFromOffer(o: Offer) {
        val p = board.firstOrNull { it.id == o.projectId }
        if (p == null) { toast("${o.name} is not on the board."); return }
        startAnswer(p, p.questions.firstOrNull() ?: "", o.text)
    }

    fun editAnswer(t: String) { flow.edit(t); send = flow.state }
    fun backToEdit() { flow.back(); send = flow.state }

    fun review() {
        viewModelScope.launch(Dispatchers.IO) {
            withContext(Dispatchers.Main) { (flow.state as? SendFlow.State.Draft)?.let { send = SendFlow.State.Preparing(it.project, it.question, it.text) } }
            flow.prepare()
            staleAnswer()
            withContext(Dispatchers.Main) { send = flow.state }
        }
    }

    /** Refused because the question has changed: the sheet shows what is asked now, with your words kept (1.3.1). */
    private suspend fun staleAnswer() {
        val f = flow.state as? SendFlow.State.Failed ?: return
        if (!f.stale) return
        refreshBoardNow()
        withContext(Dispatchers.Main) { flow.refresh(board.firstOrNull { it.id == f.project?.id }) }
    }

    /** Only the SEND button of the confirm view calls this, with the text that view shows. */
    fun confirmSend(shownText: String) {
        viewModelScope.launch(Dispatchers.IO) {
            val ok = flow.confirm(shownText)
            staleAnswer()
            withContext(Dispatchers.Main) {
                send = flow.state
                if (ok && live?.offer != null) live = null      // the offer has been dealt with
            }
            if (ok) refreshBoardNow()
        }
    }

    fun closeAnswer() {
        flow.cancel(); send = flow.state
        screen = Screen.BOARD
    }

    // ---------------------------------------------------------------- 1.3 (2026-12-21): Today, the list, results, schedule,
    // connections, the record, hand-off. A tap is the user's own action: nothing asks again; each change is optimistic and
    // goes back (with a toast) when Luke refuses it.

    fun refreshTasks() { viewModelScope.launch(Dispatchers.IO) { refreshTasksNow() } }
    private suspend fun refreshTasksNow() {
        val l = try { api().tasks() } catch (e: CancellationException) { throw e } catch (e: Exception) { return }
        withContext(Dispatchers.Main) { tasks = l; recomputeCards() }
    }
    fun refreshJobs() { viewModelScope.launch(Dispatchers.IO) { refreshJobsNow() } }
    private suspend fun refreshJobsNow() {
        val l = try { api().workbench().jobs } catch (e: CancellationException) { throw e } catch (e: Exception) { return }
        withContext(Dispatchers.Main) { jobs = l; recomputeCards() }
    }
    fun refreshSchedule() { viewModelScope.launch(Dispatchers.IO) {
        val l = try { api().scheduled() } catch (e: CancellationException) { throw e } catch (e: Exception) { return@launch }
        withContext(Dispatchers.Main) { schedule = l }
    } }

    fun openToday() { screen = Screen.TODAY; if (today == null || System.currentTimeMillis() - todayAt > 60_000) refreshToday(false) }

    /** Today, its list, jobs and runs. [fresh] (pull to refresh) asks the PC for a new copy, at most every 15 s. */
    fun refreshToday(fresh: Boolean) {
        val now = System.currentTimeMillis()
        val f = fresh && now - todayFreshAt >= 15_000
        if (f) todayFreshAt = now
        todayLoading = true
        viewModelScope.launch(Dispatchers.IO) {
            val d = try { api().today(f) } catch (e: CancellationException) { throw e } catch (e: Exception) { handleError(e); null }
            withContext(Dispatchers.Main) { todayLoading = false; if (d != null) { today = d; todayAt = System.currentTimeMillis(); online() } }
            refreshTasksNow(); refreshJobsNow()
            val sc = try { api().scheduled() } catch (e: CancellationException) { throw e } catch (e: Exception) { null }
            if (sc != null) withContext(Dispatchers.Main) { schedule = sc }
        }
    }

    /** The countdown to [Today]'s next event, from the PC's own clock at fetch time plus the time since. */
    fun nextIn(nowMs: Long = System.currentTimeMillis()): String {
        val d = today ?: return ""
        val n = d.next ?: return ""
        return app.luke.phone.cards.Day.until(n, d.t, todayAt, nowMs)
    }

    /** A reminder card's Done / Snooze 10 min / a later time ([whenText]). */
    fun pressTask(c: LiveCard, op: String, minutes: Int = 0, whenText: String = "") {
        if (c.taskId.isBlank() || done(c) != null) return
        val m = mark(c, if (op == "done") "done" else "snoozed")
        viewModelScope.launch(Dispatchers.IO) {
            try {
                val r = api().task(op, c.taskId, whenText = whenText, minutes = minutes)
                if (op == "snooze") withContext(Dispatchers.Main) { addQuiet(r.text.ifBlank { "Snoozed." }) }
            } catch (e: CancellationException) { throw e } catch (e: Exception) {
                withContext(Dispatchers.Main) { unmark(c, m); toast(errorText(e)) }
            }
            refreshTasksNow()
        }
    }

    /** The check button (done) or ✕ (drop) on your list. */
    fun taskOp(t: TaskItem, op: String) {
        if (t.id in taskBusy) return
        taskBusy[t.id] = op
        viewModelScope.launch(Dispatchers.IO) {
            val r = try { api().task(op, t.id) } catch (e: CancellationException) { throw e } catch (e: Exception) {
                withContext(Dispatchers.Main) { taskBusy.remove(t.id); toast(errorText(e)) }; null
            }
            if (r != null) { refreshTasksNow(); withContext(Dispatchers.Main) { taskBusy.remove(t.id); taskLine = r.text.ifBlank { "Done." } to r.change } }
        }
    }

    /** Add to your list: the words are the PC's to read for a time ("call the garage at five"). */
    fun addTask(text: String, done: (Boolean) -> Unit = {}) {
        val t = text.trim(); if (t.isEmpty()) return
        viewModelScope.launch(Dispatchers.IO) {
            val line = try { val r = api().task("add", text = t, whenText = t); r.text.ifBlank { "Added." } to r.change }
                catch (e: CancellationException) { throw e } catch (e: Exception) { errorText(e) to "" }
            refreshTasksNow()
            withContext(Dispatchers.Main) { taskLine = line; done(line.second.isNotBlank()) }
        }
    }

    fun undoTask(change: String) {
        if (change.isBlank()) return
        viewModelScope.launch(Dispatchers.IO) {
            val r = try { api().task("undo", change) } catch (e: CancellationException) { throw e } catch (e: Exception) {
                withContext(Dispatchers.Main) { toast(errorText(e)) }; null
            }
            if (r != null) { refreshTasksNow(); withContext(Dispatchers.Main) { taskLine = r.text.ifBlank { "Undone." } to "" } }
        }
    }

    fun loadConnections() { viewModelScope.launch(Dispatchers.IO) {
        val l = try { api().connections().connections } catch (e: CancellationException) { throw e } catch (e: Exception) { null }
        withContext(Dispatchers.Main) { if (l != null) connections = l else if (connections == null) connections = emptyList() }
    } }

    /** A connection's switch: shown at once, put back with a toast when the PC refuses. */
    fun toggleConnection(c: Connection, on: Boolean) {
        connections = connections?.map { if (it.id == c.id) it.copy(on = on) else it }
        viewModelScope.launch(Dispatchers.IO) {
            val r = try { api().toggleConnection(c.id, on); null } catch (e: CancellationException) { throw e } catch (e: Exception) { errorText(e) }
            if (r != null) withContext(Dispatchers.Main) {
                connections = connections?.map { if (it.id == c.id) it.copy(on = !on) else it }
                toast("${c.name} didn't change: $r")
            }
        }
    }

    /** ✕ on a scheduled instruction: gone at once, back with a toast when the PC refuses. */
    fun dropScheduled(t: TimedItem) {
        val before = schedule ?: return
        schedule = before.copy(timed = before.timed.filter { it.id != t.id })
        viewModelScope.launch(Dispatchers.IO) {
            val r = try { api().dropScheduled(t.id).text.ifBlank { "Done. I've dropped that." } to true }
                catch (e: CancellationException) { throw e } catch (e: Exception) { errorText(e) to false }
            withContext(Dispatchers.Main) { if (!r.second) schedule = before; toast(r.first) }
        }
    }

    fun openRecord() { screen = Screen.RECORD; loadLedger() }
    fun setLedger(tab: String = ledgerTab, days: Int = ledgerDays) { ledgerTab = tab; ledgerDays = days; loadLedger() }
    private fun loadLedger() {
        val tab = ledgerTab; val days = ledgerDays
        ledgerError = ""
        viewModelScope.launch(Dispatchers.IO) {
            val r = try { api().ledger(tab, days) to "" } catch (e: CancellationException) { throw e } catch (e: Exception) { null to errorText(e) }
            withContext(Dispatchers.Main) { if (ledgerTab == tab && ledgerDays == days) { if (r.first != null) ledger = r.first else ledgerError = r.second } }
        }
    }

    /** "Continue on PC": the session ("host:<id>") with what is in its box, or the project. It opens when he is at his desk. */
    fun handoff(sessionId: String = "", projectId: String = "", draft: String = "") = act("Handing over…") {
        api().handoff(sessionId, projectId, draft); "It opens when you're at your desk."
    }

    /** The open session of a scheduled run or a workbench job, when it is open. */
    fun runSession(runId: String): String = schedule?.runs?.firstOrNull { it.id == runId && it.alive }?.sessionId.orEmpty()

    // ---------------------------------------------------------------- settings

    fun setVoice(v: VoiceOut) { voiceOut = v; settings.voiceOut = v; if (v == VoiceOut.OFF) speaker.stop() }

    fun setNotify(kind: String, on: Boolean) {
        settings.setNotify(kind, on)
        notifyOn = kinds.associateWith { settings.notify(it) }
        pushPrefs()
    }

    private fun pushPrefs() {
        val p = NotifyPrefs(settings.notify("needs_you"), settings.notify("permission"), settings.notify("finished"), settings.notify("luke"),
            settings.notify("reminder"), settings.notify("brief"), settings.notify("handoff"), settings.notify("result"))
        viewModelScope.launch(Dispatchers.IO) { runCatching { api().setPrefs(p) } }
    }

    fun checkConnection() {
        viewModelScope.launch(Dispatchers.IO) {
            try { api().hello(); refreshBoardNow(); withContext(Dispatchers.Main) { toast("Luke answered.") } }
            catch (e: Exception) { handleError(e) }
        }
    }

    fun toast(s: String) {
        note = s
        viewModelScope.launch { delay(4000); if (note == s) note = "" }
    }

    private fun errorText(e: Exception) = if (e is ApiException) e.message else "Cannot reach Luke."

    override fun onCleared() {
        recorder.cancel()
        speaker.shutdown()
    }

    companion object {
        val kinds = listOf("needs_you", "permission", "finished", "luke", "reminder", "brief", "handoff", "result")
    }
}
