package app.luke.phone.api

import app.luke.phone.send.SendApi
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import java.net.URI
import java.net.URLEncoder

class HttpResponse(val code: Int, val body: ByteArray, val contentType: String? = null) {
    val text: String get() = body.toString(Charsets.UTF_8)
}

/** One HTTP exchange. [HttpTransport] does it for real; tests pass a fake. */
fun interface Transport {
    fun exchange(method: String, url: String, headers: Map<String, String>, body: ByteArray?, contentType: String?): HttpResponse
}

/**
 * Client for Luke's `/phone/` API (API.md). Blocking: call it from Dispatchers.IO.
 * It can only reach `<base>/phone/...`: every path is built here from fixed route names.
 */
class LukeApi(
    baseUrl: String,
    private val token: () -> String?,
    private val transport: Transport,
) : SendApi {
    val base: String = normalizeBaseUrl(baseUrl) ?: throw IllegalArgumentException("not a usable address: $baseUrl")

    internal val json = Json { ignoreUnknownKeys = true; explicitNulls = false; coerceInputValues = true }

    fun hello(): Hello = get("hello", auth = false)

    fun pair(code: String, deviceName: String, appVersion: String): PairResult {
        val digits = code.filter { it.isDigit() }
        require(digits.length == 6) { "the code has six digits" }
        return post("pair", buildJsonObject {
            put("code", digits); put("device_name", deviceName.take(60)); put("app_version", appVersion)
        }.toString(), auth = false)
    }

    fun unpair() { post<SendResult>("unpair", "{}") }

    fun board(): Board = get("board")

    fun feed(since: Long, waitS: Int = 0): Feed = get("feed?since=$since&wait=${waitS.coerceIn(0, 25)}")

    fun chat(text: String, speak: Boolean): String {
        val t = text.trim()
        require(t.isNotEmpty()) { "nothing to say" }
        return post<TurnStarted>("chat", buildJsonObject { put("text", t.take(2000)); put("speak", speak) }.toString()).turn
    }

    fun turn(id: String, after: Int): TurnPart = get("turn?id=${enc(id)}&after=$after")

    fun voice(wav: ByteArray, speak: Boolean): VoiceResult {
        require(wav.size <= 1024 * 1024) { "recording too long" }
        val r = call("POST", "voice?speak=${if (speak) 1 else 0}", wav, "audio/wav", auth = true)
        return json.decodeFromString(r.text)
    }

    /** Luke's own voice for a finished turn, or null when there is nothing to say. */
    fun speak(turnId: String): ByteArray? {
        val r = call("GET", "speak?turn=${enc(turnId)}", null, null, auth = true)
        return if (r.code == 204 || r.body.isEmpty()) null else r.body
    }

    /** Step one of a send: the server resolves the target itself and returns the exact text it will deliver. */
    override fun prepareSend(projectId: String, askId: String, text: String): Prepared {
        val t = text.trim()
        require(t.isNotEmpty()) { "there is nothing to send" }
        return post("send/prepare", buildJsonObject {
            put("project_id", projectId); put("ask_id", askId); put("text", t)
        }.toString())
    }

    /** Step two: delivers exactly what [prepareSend] returned. Called only from [app.luke.phone.send.SendFlow.confirm]. */
    override fun send(p: Prepared): SendResult =
        post("send", buildJsonObject { put("confirm_id", p.confirmId); put("text", p.text) }.toString())

    /** The open sessions (Luke's own and the windows linked to him). */
    fun sessions(): SessionList = get("sessions")

    /** One session's recent conversation: what was asked and what it answered (never tool output). */
    fun session(id: String, n: Int = 40): SessionView = get("session?id=${enc(id)}&n=$n")

    // ---------------------------------------------------------------- remote access (2026-12-16)
    fun inbox(): Inbox = get("inbox")
    /** Your answer to a project's question. [askId]: the question it was given to; Luke refuses it (409 stale) when the
     *  project asks something else by now. It is always sent; "" = it answers no question (a run that has finished). */
    fun reply(projectId: String, text: String, askId: String = ""): Done = post("reply", buildJsonObject {
        put("project_id", projectId); put("text", text.trim().take(2000)); put("ask_id", askId)
    }.toString())
    fun interrupt(id: String): Done = post("session/interrupt", buildJsonObject { put("id", id) }.toString())
    fun endSession(id: String): Done = post("session/end", buildJsonObject { put("id", id) }.toString())
    fun changes(projectId: String): Changes = get("changes?project_id=${enc(projectId)}")
    fun diff(projectId: String, path: String = "", commit: String = ""): DiffText =
        get("diff?project_id=${enc(projectId)}&path=${enc(path)}&commit=${enc(commit)}")
    fun allowReading(projectId: String): Done = post("access", buildJsonObject { put("project_id", projectId) }.toString())
    fun digest(since: Double): Digest = get("digest?since=${since.toLong()}")
    fun projects(): ProjectList = get("projects")
    fun newTask(key: String, model: String, effort: String, mode: String, prompt: String): Started = post("new", buildJsonObject {
        put("key", key); put("model", model); put("effort", effort); put("mode", mode); put("prompt", prompt.trim().take(1500))
    }.toString())
    /** The places chosen on the PC for new projects and one level of folders ([path] "" or one folder name). */
    fun folders(root: String = "", path: String = ""): FolderList =
        get(if (root.isBlank()) "folders" else "folders?root=${enc(root)}&path=${enc(path)}")
    /** Makes folder [name] in place [root] ([path] "" or one folder name below it); `git init` when [git]; a private
     *  GitHub repository too when [github] (1.2.1; only sent with [git], so an older server sees the 1.2.0 body). */
    fun newFolder(root: String, path: String, name: String, git: Boolean, github: Boolean = false): FolderMade = post("folder/new", buildJsonObject {
        put("root", root); put("path", path); put("name", name.trim()); put("git", git)
        if (git && github) put("github", true)
    }.toString())
    fun status(): PcStatus = get("status")
    fun setAway(on: Boolean? = null, stayAwake: Boolean? = null): AwayState = post("away", buildJsonObject {
        if (on != null) put("on", on); if (stayAwake != null) put("stay_awake", stayAwake)
    }.toString())
    fun upload(id: String, name: String, caption: String, bytes: ByteArray): Done {
        require(bytes.size <= 12 * 1024 * 1024) { "too large" }
        val r = call("POST", "session/upload?id=${enc(id)}&name=${enc(name)}&caption=${enc(caption.take(1500))}", bytes,
            "application/octet-stream", auth = true)
        return json.decodeFromString(r.text.ifBlank { "{}" })
    }

    /** Types the user's own words into that session's input box (queued while it is busy). */
    fun sessionSend(id: String, text: String): SessionSent {
        val t = text.trim()
        require(t.isNotEmpty()) { "there is nothing to send" }
        return post("session/send", buildJsonObject { put("id", id); put("text", t.take(2000)) }.toString())
    }

    /** Chooses option [n] of the prompt on that session's screen, only if it is still prompt [sig]. A "Type something"
     *  option takes [text]. */
    fun sessionAnswer(id: String, sig: String, n: Int, text: String = ""): AnswerResult =
        post("session/answer", buildJsonObject {
            put("id", id); put("sig", sig); put("n", n); if (text.isNotBlank()) put("text", text.trim().take(2000))
        }.toString())

    // ---------------------------------------------------------------- 1.3 (2026-12-21)
    /** The connections set up on the PC: names and switches only. */
    fun connections(): ConnectionList = get("connections")
    fun toggleConnection(id: String, on: Boolean): Toggled =
        post("connections/toggle", buildJsonObject { put("id", id); put("on", on) }.toString())
    /** The list and the last reminders that came due. */
    fun tasks(): TaskList = get("tasks")
    /** One change to the list: add (with the user's own words for when), done, snooze, drop, undo. A tap is his own. */
    fun task(op: String, id: String = "", text: String = "", whenText: String = "", minutes: Int = 0): TaskResult {
        require(op in setOf("add", "done", "snooze", "drop", "undo", "ack")) { "not a task op: $op" }
        return post("task", buildJsonObject {
            put("op", op)
            if (id.isNotBlank()) put("id", id)
            if (text.isNotBlank()) put("text", text.trim().take(600))
            if (whenText.isNotBlank()) put("when", whenText.trim().take(200))
            if (minutes > 0) put("minutes", minutes)
        }.toString())
    }
    /** The day, built on the PC; [fresh] asks for a new copy (pull to refresh: the PC rebuilds one older than 15 s). */
    fun today(fresh: Boolean = false): TodayDoc = get(if (fresh) "today?fresh=1" else "today")
    fun ledger(tab: String, days: Int): Ledger =
        get("ledger?tab=${if (tab == "sent") "sent" else "actions"}&days=${days.coerceIn(1, 30)}&limit=200")
    fun workbench(): WorkbenchList = get("workbench")
    fun scheduled(): ScheduleList = get("schedule")
    fun dropScheduled(id: String): Done = post("schedule/drop", buildJsonObject { put("id", id) }.toString())
    /** "Continue on PC": a session ("host:<id>") or a project, and the unsent draft (never sent: the PC puts it in the box). */
    fun handoff(sessionId: String = "", projectId: String = "", draft: String = ""): HandoffResult = post("handoff", buildJsonObject {
        put("to", "pc")
        if (sessionId.isNotBlank()) put("session_id", sessionId)
        if (projectId.isNotBlank()) put("project_id", projectId)
        if (draft.isNotBlank()) put("draft", draft.take(2000))
    }.toString())

    fun fcmToken(t: String) { post<SendResult>("fcm_token", buildJsonObject { put("token", t) }.toString()) }

    fun prefs(): NotifyPrefs = get("prefs")

    fun setPrefs(p: NotifyPrefs): NotifyPrefs = post("prefs", json.encodeToString(NotifyPrefs.serializer(), p))

    // ------------------------------------------------------------------------------------------------

    private inline fun <reified T> get(route: String, auth: Boolean = true): T {
        val r = call("GET", route, null, null, auth)
        return json.decodeFromString(r.text)
    }

    private inline fun <reified T> post(route: String, body: String, auth: Boolean = true): T {
        val r = call("POST", route, body.toByteArray(), "application/json; charset=utf-8", auth)
        return json.decodeFromString(r.text.ifBlank { "{}" })
    }

    internal fun call(method: String, route: String, body: ByteArray?, ctype: String?, auth: Boolean): HttpResponse {
        require(ROUTE_RE.matches(route)) { "not a phone route: $route" }
        val headers = linkedMapOf("Accept" to "application/json", "User-Agent" to "LukePhone/1")
        if (auth) {
            val t = token() ?: throw ApiException(401, "unpaired", "This phone is not paired.")
            headers["Authorization"] = "Bearer $t"
        }
        val r = transport.exchange(method, "$base/phone/$route", headers, body, ctype)
        if (r.code !in 200..299) throw errorOf(r)
        return r
    }

    private fun errorOf(r: HttpResponse): ApiException {
        val e = runCatching { json.decodeFromString(ErrorBody.serializer(), r.text) }.getOrNull()
        val word = e?.error?.ifBlank { null } ?: when (r.code) {
            401 -> "unpaired"; 404 -> "not_found"; 429 -> "slow_down"; else -> "http_${r.code}"
        }
        val msg = e?.message?.ifBlank { null } ?: e?.text?.ifBlank { null } ?: friendly(word, r.code)
        return ApiException(r.code, word, msg, e?.triesLeft)
    }

    companion object {
        private val ROUTE_RE = Regex("""^(hello|pair|unpair|board|feed|chat|turn|voice|speak|send|send/prepare|fcm_token|prefs|sessions|session|session/send|session/answer|inbox|reply|session/interrupt|session/end|changes|diff|access|digest|projects|new|status|away|session/upload|folders|folder/new|connections|connections/toggle|tasks|task|today|ledger|workbench|schedule|schedule/drop|handoff)(\?[A-Za-z0-9_=&%.\-]*)?$""")

        // %20 rather than "+", and "*" escaped: the route check above allows only letters, digits and _ = & % . -
        private fun enc(s: String) = URLEncoder.encode(s, "UTF-8").replace("+", "%20").replace("*", "%2A")

        fun friendly(word: String, code: Int): String = when (word) {
            "unpaired" -> "This phone is not paired, or was removed on the PC."
            "bad_code" -> "That code is not right."
            "no_code" -> "No pairing code is active. Make a new one on the PC."
            "locked" -> "Too many wrong codes. Make a new code on the PC."
            "slow_down" -> "Too many requests. Wait a moment."
            "expired" -> "The confirmation ran out. Review it again."
            "used" -> "That confirmation was already used."
            "mismatch" -> "The text changed after review. Review it again."
            "permission_wait" -> "It is waiting for permission. Allow it at the PC."
            "not_linked" -> "That session is not linked to Luke. Answer it at the PC."
            "several_sessions" -> "More than one session is open there. Answer it at the PC."
            "stale" -> "That question has changed. Look at it again before you answer."
            "no_ack" -> "The session did not confirm it received the message."
            "busy" -> "Luke is still answering."
            "not_found" -> "That session is not open any more."
            "gone" -> "That question is no longer on its screen."
            "changed" -> "The question on its screen has changed. Look again."
            else -> "Luke answered $code."
        }

        /**
         * Accepts `https://pc.tailnet.ts.net`, `pc.tailnet.ts.net`, `100.101.102.103:8755`, `http://10.0.2.2:8755/phone/`.
         * No scheme: an address with a port or an IP gets http, a name gets https. Returns null when unusable.
         */
        fun normalizeBaseUrl(input: String): String? {
            var s = input.trim().trimEnd('/')
            if (s.isEmpty()) return null
            if (!s.contains("://")) {
                val hostPart = s.substringBefore('/')
                val ipOrPort = hostPart.contains(':') || hostPart.matches(Regex("""\d+\.\d+\.\d+\.\d+"""))
                s = (if (ipOrPort) "http://" else "https://") + s
            }
            if (s.endsWith("/phone")) s = s.removeSuffix("/phone")
            val u = runCatching { URI(s) }.getOrNull() ?: return null
            if (u.scheme != "http" && u.scheme != "https") return null
            val host = u.host ?: return null
            if (u.rawQuery != null || u.rawFragment != null || u.userInfo != null) return null
            val path = (u.rawPath ?: "").trimEnd('/')
            val port = if (u.port > 0) ":${u.port}" else ""
            return "${u.scheme}://${host.lowercase()}$port$path"
        }

        /** True when the address stays on the tailnet (or the emulator's host). Anything else gets a warning. */
        fun isTailnetOrLocal(base: String): Boolean {
            val u = runCatching { URI(base) }.getOrNull() ?: return false
            val h = (u.host ?: return false).lowercase()
            if (h.endsWith(".ts.net") || h == "10.0.2.2" || h == "localhost" || h == "127.0.0.1") return true
            val p = h.split('.').mapNotNull { it.toIntOrNull() }
            return p.size == 4 && p[0] == 100 && p[1] in 64..127
        }
    }
}
