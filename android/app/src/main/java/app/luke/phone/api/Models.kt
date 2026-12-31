package app.luke.phone.api

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/** Wire types of API.md. Unknown fields are ignored, so the server may add fields freely. */

@Serializable
data class Hello(val name: String = "", val api: Int = 0, val paired: Boolean = false)

@Serializable
data class PairResult(
    val token: String,
    @SerialName("device_id") val deviceId: String = "",
    @SerialName("server_name") val serverName: String = "LUKE",
    val api: Int = 1,
)

@Serializable
data class Finished(@SerialName("ran_s") val ranS: Long = 0, @SerialName("age_s") val ageS: Long = 0)

@Serializable
data class Project(
    val id: String,
    val name: String,
    val folder: String = "",
    val state: String = "idle",
    val wait: String = "",
    @SerialName("wait_sure") val waitSure: Boolean = false,
    val wants: String = "",
    @SerialName("age_s") val ageS: Long = 0,
    @SerialName("wait_s") val waitS: Long = 0,
    val purpose: String = "",
    val standing: String = "",
    val questions: List<String> = emptyList(),
    @SerialName("ask_id") val askId: String = "",
    val linked: Boolean = false,
    @SerialName("can_send") val canSend: Boolean = false,
    @SerialName("send_note") val sendNote: String = "",
    val opens: String = "",                   // "open": not open on the PC, a message opens it first
    val finished: Finished? = null,
) {
    /** What the board labels this row. A permission wait wins over everything: it is read-only on the phone. */
    val status: Status
        get() = when {
            wait == "permission" -> Status.PERMISSION
            state == "needs_you" -> Status.NEEDS_YOU
            state == "running" -> Status.RUNNING
            state == "done" -> Status.DONE
            state == "stalled" -> Status.STALLED
            else -> Status.QUIET
        }

    /** The phone may offer an answer only when the server says so AND it is not a permission wait. */
    val answerable: Boolean get() = canSend && wait != "permission"
}

enum class Status(val label: String, val order: Int) {
    PERMISSION("PERMISSION", 0), NEEDS_YOU("NEEDS YOU", 1), STALLED("STALLED", 2),
    RUNNING("RUNNING", 3), DONE("DONE", 4), QUIET("QUIET", 5)
}

@Serializable
data class Board(val updated: Double = 0.0, val projects: List<Project> = emptyList())

@Serializable
data class FeedItem(
    val seq: Long,
    val t: Double = 0.0,
    val kind: String,
    val text: String = "",
    val event: String = "",
    @SerialName("project_id") val projectId: String = "",
    val name: String = "",
    val via: String = "",
    val turn: String = "",
    @SerialName("ask_id") val askId: String = "",
    // a prompt on one of Luke's sessions ("asking"): what a notification needs to answer it in place
    @SerialName("session_id") val sessionId: String = "",
    val sig: String = "",
    val options: List<FeedOption> = emptyList(),
    val free: Int = 0,
    @SerialName("prompt_kind") val promptKind: String = "",
    val cut: Boolean = false,           // 1.3.1
    // 1.3: a reminder, a workbench job's or a scheduled run's result, a hand-off from the PC
    @SerialName("task_id") val taskId: String = "",
    @SerialName("due_label") val dueLabel: String = "",
    val line: String = "",
    @SerialName("job_id") val jobId: String = "",
    @SerialName("run_id") val runId: String = "",
    val to: String = "",
) {
    /** The prompt's own words are all in [text]: a notification may offer its options. The PC puts at most 200 characters
     *  of a command there, so one that fills them may go on: that one is looked at first (1.3.1). */
    val whole: Boolean get() = !cut && (promptKind == "ask" || text.substringAfter(": ", text).length < 200)
}

@Serializable
data class FeedOption(val n: Int, val label: String = "")

@Serializable
data class Feed(val seq: Long = 0, val items: List<FeedItem> = emptyList())

// ---------------------------------------------------------------- remote access (2026-12-16)

/** One thing waiting for the user: a prompt on a session's screen, a question in a report, a permission in a window. */
@Serializable
data class InboxItem(
    val kind: String,                         // prompt | question | permission
    @SerialName("session_id") val sessionId: String = "",
    @SerialName("project_id") val projectId: String = "",
    val name: String = "",
    val prompt: PromptCard? = null,
    val questions: List<String> = emptyList(),
    val text: String = "",
    val window: Boolean = false,
    @SerialName("age_s") val ageS: Long = 0,
    @SerialName("ask_id") val askId: String = "",       // 1.3.1: a question's
)

@Serializable
data class Inbox(val items: List<InboxItem> = emptyList())

@Serializable
data class FileChange(val path: String, val code: String = "", val label: String = "")

@Serializable
data class CommitInfo(val sha: String = "", val short: String = "", val subject: String = "", @SerialName("when") val whenText: String = "", val t: Double = 0.0)

@Serializable
data class Changes(
    val ok: Boolean = false,
    val name: String = "",
    val git: Boolean = false,
    val branch: String = "",
    val files: List<FileChange> = emptyList(),
    val total: Int = 0,
    val commits: List<CommitInfo> = emptyList(),
    @SerialName("need_access") val needAccess: Boolean = false,
    val message: String = "",
)

@Serializable
data class DiffText(val ok: Boolean = false, val title: String = "", val text: String = "", val truncated: Boolean = false, val message: String = "")

@Serializable
data class DigestProject(
    @SerialName("project_id") val projectId: String = "",
    val name: String = "",
    val state: String = "",
    val did: String = "",
    val standing: String = "",
    val questions: List<String> = emptyList(),
    @SerialName("stopped_by") val stoppedBy: String = "",
)

@Serializable
data class Digest(val since: Double = 0.0, val now: Double = 0.0, val projects: List<DigestProject> = emptyList())

@Serializable
data class PresetPick(val model: String = "", val effort: String = "", val mode: String = "")

@Serializable
data class NewProject(val key: String, val name: String = "", val folder: String = "", @SerialName("project_id") val projectId: String = "",
                      val state: String = "", val preset: PresetPick = PresetPick())

@Serializable
data class ProjectList(val projects: List<NewProject> = emptyList(), val models: List<String> = emptyList(),
                       val efforts: List<String> = emptyList(), val modes: List<String> = emptyList())

/** A place the user chose on the PC for new projects (Settings › Phones › Where new projects go). Never a whole path. */
@Serializable
data class FolderRoot(val key: String, val name: String = "", @SerialName("path_hint") val pathHint: String = "")

/** One folder in a place: [key] starts a task there (`/phone/new`); [kids] = it has folders to open. */
@Serializable
data class FolderEntry(val name: String, val key: String = "", val git: Boolean = false, val kids: Boolean = false)

/** `GET /phone/folders` (1.2.0): a place's folders, two levels deep at most. */
@Serializable
data class FolderList(
    val roots: List<FolderRoot> = emptyList(),
    val root: String = "",
    val path: String = "",
    val here: String = "",
    @SerialName("here_key") val hereKey: String = "",
    val entries: List<FolderEntry> = emptyList(),
    @SerialName("can_create") val canCreate: Boolean = false,
    val message: String = "",
    /** 1.2.1: whether New Folder can also make a private GitHub repository; null from an older server (no switch). */
    val github: GithubState? = null,
)

/** 1.2.1: the PC's GitHub sign-in as New Folder needs it. [why] says what is missing when not [ready]. */
@Serializable
data class GithubState(val ready: Boolean = false, val user: String = "", val why: String = "")

/** `POST /phone/folder/new`: the folder made, as a `/phone/new` key. 1.2.1: [githubUrl] when a GitHub repository was
 *  made too, [githubNote] the repo name used or why GitHub refused (the folder is made either way). */
@Serializable
data class FolderMade(val ok: Boolean = false, val key: String = "", val name: String = "", val git: Boolean = false, val note: String = "",
                      @SerialName("github_url") val githubUrl: String = "", @SerialName("github_note") val githubNote: String = "")

@Serializable
data class Started(val ok: Boolean = false, val name: String = "", @SerialName("session_id") val sessionId: String = "")

@Serializable
data class AwayState(val on: Boolean = false, val t: Double = 0.0, @SerialName("stay_awake") val stayAwake: Boolean = false, val ok: Boolean = true,
                     val guard: Boolean? = null, @SerialName("can_install") val canInstall: Boolean = false, val text: String = "") {   // 1.3.1: is the check really there (null: an older Luke); Luke's sentence
    /** Under the switch, and the one place it is said: the check is promised only while Luke has not said it is missing. */
    val line: String get() = if (guard != false) "Risky commands ask you first."
        else if (on && !canInstall && text.isNotBlank()) text
        else if (on) "On, but risky commands won't wait for you: its check isn't in place on your PC."
        else "The check that holds risky commands isn't set up on your PC."
}

@Serializable
data class PowerState(val awake: Boolean = false, val why: String = "")

@Serializable
data class WolAdapter(val adapter: String = "", val mac: String = "", val ip: String = "", val broadcast: String = "",
                      val wifi: Boolean = false, val magic: String = "")

/** Which model Luke thinks with (2026-12-18): shown on the phone, changed only on the PC. */
@Serializable
data class ProviderInfo(val id: String = "", val label: String = "", val name: String = "", val model: String = "", val via: String = "",
                        @SerialName("leaves_pc") val leavesPc: Boolean = true)

/** The project this phone's conversation is about (15 minutes). */
@Serializable
data class FocusInfo(@SerialName("project_id") val projectId: String = "", val name: String = "")

@Serializable
data class PcStatus(val away: AwayState = AwayState(), val power: PowerState = PowerState(), val wol: List<WolAdapter> = emptyList(), val pc: String = "",
                    val provider: ProviderInfo? = null, val focus: FocusInfo? = null)

@Serializable
data class Done(val ok: Boolean = false, val name: String = "", val text: String = "", val saved: String = "", val queued: Boolean = false)

@Serializable
data class TurnStarted(val turn: String)

@Serializable
data class Offer(@SerialName("project_id") val projectId: String, val name: String = "", val text: String = "")

@Serializable
data class TurnPart(
    val turn: String = "",
    val state: String = "thinking",
    val text: String = "",
    val length: Int = 0,
    val error: String = "",
    val offer: Offer? = null,
) {
    val done: Boolean get() = state == "done" || state == "error"
}

@Serializable
data class VoiceResult(val heard: String = "", val turn: String? = null)

@Serializable
data class Target(
    @SerialName("project_id") val projectId: String,
    val name: String,
    val folder: String = "",
    val question: String = "",
)

/**
 * A send the server has prepared. Only [LukeApi.prepareSend] makes one (the constructor is internal), and
 * [LukeApi.send] accepts nothing else: there is no way to send text that has not been through `prepare`.
 */
@ConsistentCopyVisibility
@Serializable
data class Prepared internal constructor(
    @SerialName("confirm_id") val confirmId: String,
    @SerialName("expires_in") val expiresIn: Int = 120,
    val target: Target,
    val text: String,
)

@Serializable
data class SendResult(val ok: Boolean = false, val name: String = "")

/** One numbered option of a prompt, as the CLI shows it. */
@Serializable
data class PromptOption(
    val n: Int,
    val label: String = "",
    val desc: String = "",
    val selected: Boolean = false,
    val free: Boolean = false,               // "Type something.": the answer is the user's own words
    val chat: Boolean = false,               // "Chat about this"
)

/**
 * One of Claude Code's own prompts on a session's screen: a question from the session (kind "ask"), a permission, a
 * trust or plan prompt. Answered from the phone by option number, only while the screen still shows this `sig`.
 */
@Serializable
data class PromptCard(
    val kind: String = "question",
    val title: String = "",
    val question: String = "",
    val command: String = "",
    val detail: List<String> = emptyList(),
    val options: List<PromptOption> = emptyList(),
    val sig: String = "",
    val sure: Boolean = false,
    val cut: Boolean = false,           // 1.3.1: the command goes on past what is here
) {
    val freeOption: PromptOption? get() = options.firstOrNull { it.free }
    /** Not from the phone: it would let a command through that can only be read in part. */
    fun blocked(o: PromptOption): Boolean = cut && kind == "permission" && !o.label.startsWith("No", true)
}

@Serializable
data class AnswerResult(val ok: Boolean = false, val name: String = "", val cleared: Boolean = false, val chose: String = "")

/** An open session: one in Luke's own window (`hosted`) or a window linked to him. */
@Serializable
data class SessionRow(
    val id: String,
    val name: String = "",
    val folder: String = "",
    val state: String = "open",               // input | working | prompt | open (a window: state unknown)
    val hosted: Boolean = false,
    val conv: String = "",
    @SerialName("since_s") val sinceS: Long = 0,
    val prompt: PromptCard? = null,
    @SerialName("project_id") val projectId: String = "",
    val questions: List<String> = emptyList(),
) {
    val needsYou: Boolean get() = state == "prompt" || questions.isNotEmpty()
}

@Serializable
data class SessionList(val sessions: List<SessionRow> = emptyList())

@Serializable
data class SessionMsg(val role: String, val text: String = "", val answer: Boolean = false)

@Serializable
data class SessionView(
    val id: String = "",
    val name: String = "",
    val folder: String = "",
    val state: String = "open",
    val conv: String = "",
    val prompt: PromptCard? = null,
    val questions: List<String> = emptyList(),
    val messages: List<SessionMsg> = emptyList(),
)

@Serializable
data class SessionSent(val ok: Boolean = false, val name: String = "", val queued: Boolean = false)

@Serializable
data class NotifyPrefs(
    @SerialName("needs_you") val needsYou: Boolean = true,
    val permission: Boolean = true,
    val finished: Boolean = true,
    val luke: Boolean = false,
    // 1.3
    val reminder: Boolean = true,
    val brief: Boolean = true,
    val handoff: Boolean = true,
    val result: Boolean = true,
)

// ---------------------------------------------------------------- 1.3: connections, tasks, Today, the record, workbench,
// scheduled work, hand-off. Every time, count and line is worked out on the PC; the phone only draws it.

@Serializable
data class ConnLast(val ok: Boolean? = null, val t: Double = 0.0)

/** A connection on the PC (email, calendar, notes, MCP): its name and switch only, never a server, path or address. */
@Serializable
data class Connection(val id: String, val name: String = "", val kind: String = "", val on: Boolean = false, val last: ConnLast = ConnLast())

@Serializable
data class ConnectionList(val connections: List<Connection> = emptyList())

@Serializable
data class Toggled(val ok: Boolean = false, val on: Boolean = false)

@Serializable
data class Every(val freq: String = "", val label: String = "")

/** One thing on the user's list, or a reminder. [firedT] set: it has come due and is not done yet. */
@Serializable
data class TaskItem(
    val id: String,
    val text: String = "",
    val kind: String = "task",
    val due: Double? = null,
    @SerialName("due_hm") val dueHm: String = "",
    @SerialName("due_label") val dueLabel: String = "",
    val every: Every? = null,
    val state: String = "open",
    val overdue: Boolean = false,
    @SerialName("snoozed_until") val snoozedUntil: Double? = null,
    @SerialName("done_t") val doneT: Double? = null,
    @SerialName("fired_t") val firedT: Double? = null,
)

/** A reminder that came due (the last ten). */
@Serializable
data class Fired(val seq: Long = 0, val t: Double = 0.0, val id: String = "", val text: String = "", val line: String = "",
                 val speak: Boolean = false, @SerialName("why_quiet") val whyQuiet: String = "", val missed: Boolean = false)

@Serializable
data class TaskList(val seq: Long = 0, val tasks: List<TaskItem> = emptyList(), val fired: List<Fired> = emptyList())

@Serializable
data class TaskResult(val ok: Boolean = false, val text: String = "", val change: String = "", val task: TaskItem? = null)

@Serializable
data class TodayEvent(val id: String = "", val title: String = "", val start: Double = 0.0, @SerialName("start_hm") val startHm: String = "",
                      val end: Double = 0.0, @SerialName("end_hm") val endHm: String = "", @SerialName("in_s") val inS: Double = 0.0,
                      val where: String = "", @SerialName("all_day") val allDay: Boolean = false, val overlaps: List<String> = emptyList(),
                      val now: Boolean = false, val past: Boolean = false)

@Serializable
data class TodayCalendar(val items: List<TodayEvent> = emptyList(), val errors: List<String> = emptyList())

@Serializable
data class TodayMailItem(val id: String = "", @SerialName("from_name") val fromName: String = "", @SerialName("from_addr") val fromAddr: String = "",
                         val subject: String = "", val t: Double = 0.0, @SerialName("date_hm") val dateHm: String = "", val unread: Boolean = false,
                         val tier: String = "", val why: String = "")

@Serializable
data class MailCounts(val person: Int = 0, val direct: Int = 0, val cc: Int = 0, val fyi: Int = 0)

@Serializable
data class TodayMail(val items: List<TodayMailItem> = emptyList(), val counts: MailCounts = MailCounts(), val errors: List<String> = emptyList())

@Serializable
data class TodayTasks(val overdue: List<TaskItem> = emptyList(), val today: List<TaskItem> = emptyList(), val later: Int = 0,
                      @SerialName("done_today") val doneToday: Int = 0)

@Serializable
data class TodayProject(val id: String = "", val name: String = "", val questions: List<String> = emptyList(), val wait: String = "",
                        val did: String = "", val standing: String = "")

@Serializable
data class TodayProjects(@SerialName("needs_you") val needsYou: List<TodayProject> = emptyList(),
                         val overnight: List<TodayProject> = emptyList(), val running: List<TodayProject> = emptyList())

/** A workbench job's or a scheduled run's result for Today (schedule: [term] names its session while [alive]). */
@Serializable
data class TodayResult(val kind: String = "", val id: String = "", val name: String = "", val t: Double = 0.0, val state: String = "",
                       @SerialName("state_word") val stateWord: String = "", val line: String = "", val term: String = "",
                       val alive: Boolean = false, val actions: List<String> = emptyList())

@Serializable
data class TodaySource(val kind: String = "", val name: String = "", val ok: Boolean? = null)

@Serializable
data class TodayBrief(val plain: String = "")

/** GET /phone/today: the day, built on the PC (luke_today.py). */
@Serializable
data class TodayDoc(
    val t: Double = 0.0,
    val date: String = "",
    @SerialName("day_label") val dayLabel: String = "",
    val next: TodayEvent? = null,
    val calendar: TodayCalendar = TodayCalendar(),
    val mail: TodayMail = TodayMail(),
    val tasks: TodayTasks = TodayTasks(),
    val projects: TodayProjects = TodayProjects(),
    val results: List<TodayResult> = emptyList(),
    val sources: List<TodaySource> = emptyList(),
    val privacy: String = "",
    val brief: TodayBrief = TodayBrief(),
)

/**
 * One line of the record (GET /phone/ledger): an action (tab "actions": [line], [who], [said], [result], [undone]) or
 * a request that left the PC (tab "sent": [purpose], [provider], [model], [sources], [chars], [profile], [withheld]).
 * Read only on the phone: Undo is at the PC.
 */
@Serializable
data class LedgerEntry(
    val id: String = "",
    val t: Double = 0.0,
    @SerialName("t_hm") val tHm: String = "",
    @SerialName("t_label") val tLabel: String = "",
    val action: String = "",
    val line: String = "",
    val who: String = "",
    val said: String = "",
    val name: String = "",
    val result: String = "",
    val undone: Boolean = false,
    val purpose: String = "",
    val provider: String = "",
    val model: String = "",
    val sources: List<String> = emptyList(),
    val chars: Long = 0,
    val profile: Boolean = false,
    val withheld: List<String> = emptyList(),
)

/** Sent-out lines are ledger lines of the "sent" tab. */
typealias EgressEntry = LedgerEntry

@Serializable
data class LedgerToday(val actions: Int = 0, val sent: Int = 0, @SerialName("left_pc") val leftPc: Boolean = false,
                       @SerialName("since_hm") val sinceHm: String = "")

@Serializable
data class Ledger(val tab: String = "actions", val days: Int = 1, val items: List<LedgerEntry> = emptyList(), val today: LedgerToday = LedgerToday())

@Serializable
data class JobResult(val t: Double = 0.0, val new: List<String> = emptyList(), val changed: List<String> = emptyList())

/** A workbench job (names of its copies only, never a path on the PC). Copy back is at the PC. */
@Serializable
data class WorkbenchJob(val id: String, val name: String = "", val state: String = "", val created: Double = 0.0, val instruction: String = "",
                        val files: List<String> = emptyList(), val result: JobResult? = null, @SerialName("copied_t") val copiedT: Double? = null,
                        val line: String = "", val summary: String = "", @SerialName("session_id") val sessionId: String = "")

@Serializable
data class WorkbenchList(val seq: Long = 0, val jobs: List<WorkbenchJob> = emptyList())

@Serializable
data class TimedItem(val id: String, val line: String = "", val then: String = "", val name: String = "", val next: Double = 0.0,
                     @SerialName("next_label") val nextLabel: String = "", val every: Boolean = false)

@Serializable
data class RunItem(val id: String, val name: String = "", val started: Double = 0.0, val ended: Double? = null, val state: String = "",
                   val line: String = "", val summary: String = "", val commits: Int = 0, val alive: Boolean = false,
                   @SerialName("session_id") val sessionId: String = "")

/** GET /phone/schedule: what is set to run at a time, and the last day's scheduled runs. */
@Serializable
data class ScheduleList(val seq: Long = 0, val timed: List<TimedItem> = emptyList(), val runs: List<RunItem> = emptyList())

@Serializable
data class HandoffResult(val ok: Boolean = false, val seq: Long = 0)

@Serializable
internal data class ErrorBody(val error: String = "", val message: String = "", @SerialName("tries_left") val triesLeft: Int? = null,
                              val text: String = "")

/** Any non-2xx answer. [error] is the API's machine word (`unpaired`, `permission_wait`, `expired`, ...). */
class ApiException(val status: Int, val error: String, override val message: String, val triesLeft: Int? = null) :
    Exception(message) {
    val unpaired: Boolean get() = status == 401
}
