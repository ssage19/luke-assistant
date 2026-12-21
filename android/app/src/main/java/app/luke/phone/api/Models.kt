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
)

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
data class AwayState(val on: Boolean = false, val t: Double = 0.0, @SerialName("stay_awake") val stayAwake: Boolean = false, val ok: Boolean = true)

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
) {
    val freeOption: PromptOption? get() = options.firstOrNull { it.free }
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
)

@Serializable
internal data class ErrorBody(val error: String = "", val message: String = "", @SerialName("tries_left") val triesLeft: Int? = null)

/** Any non-2xx answer. [error] is the API's machine word (`unpaired`, `permission_wait`, `expired`, ...). */
class ApiException(val status: Int, val error: String, override val message: String, val triesLeft: Int? = null) :
    Exception(message) {
    val unpaired: Boolean get() = status == 401
}
