package app.luke.phone.cards

import app.luke.phone.api.FeedItem
import app.luke.phone.api.Project
import app.luke.phone.api.PromptCard
import app.luke.phone.api.PromptOption
import app.luke.phone.api.SessionRow
import app.luke.phone.api.TaskItem
import app.luke.phone.api.WorkbenchJob
import java.net.URI
import java.net.URLDecoder

/**
 * Live cards, answers and the one-line session summary (2026-12-18): the PC page's 38-cards.js (`cardsModel`,
 * `isYesNo`, `isQuestion`, `splitCmds`, `termSummary`) for the phone, as plain functions the unit tests can reach.
 * Nothing here talks to Luke; [app.luke.phone.LukeViewModel] carries the cards out.
 */
object Cards {
    private val YESNO = Regex("""^(?:should|shall|can|could|do|does|did|is|are|was|were|will|would|may|might|must|want|have|has|ok(?:ay)?)\b""", RegexOption.IGNORE_CASE)
    private val CHOICE = Regex("""\bor\b[^?]{0,80}\?\s*[”"’']?$""", RegexOption.IGNORE_CASE)
    private val Q_NONE = Regex("""^(?:there (?:is|are) )?(?:nothing|none|no (?:\w+ )?(?:questions?|decisions?|actions?|input|answers?|replies|requests?|blockers?)|not (?:waiting|blocked))\b|\b(?:nothing|no one|none)\b[^?]{0,40}\b(?:waiting|needed|pending|needs? you|for you|required)\b""", RegexOption.IGNORE_CASE)
    private val Q_OPEN = Regex("""^(?:should|shall|can|could|do|does|did|is|are|was|were|will|would|may|might|must|which|what|how|where|when|who|whom|whose|why|whether|have|has|want|ok(?:ay)?|(?:please\s+)?(?:confirm|approve|choose|pick|decide|select|review|tell me|let me know))\b""", RegexOption.IGNORE_CASE)
    private val Q_ASKS = Regex("""\b(?:please (?:confirm|approve|choose|pick|decide)|let me know (?:which|whether|if)|waiting (?:on|for) your (?:approval|decision|answer|go-ahead))\b""", RegexOption.IGNORE_CASE)

    /** A question you can answer with a yes or a no: it opens like one and does not offer a choice ("A or B?"). */
    fun isYesNo(q: String): Boolean {
        val s = q.trim().trimStart('“', '"', '\'', '(')
        return YESNO.containsMatchIn(s) && !CHOICE.containsMatchIn(s)
    }

    /** Something put to you, never "Nothing is waiting on you." (luke_projects.is_question). */
    fun isQuestion(q: String): Boolean {
        val s = q.trim()
            .replace(Regex("""^(?:\s*(?:[-*•–]|\(?(?:\d{1,2}|[A-Za-z])[.)])\s+)+"""), "")
            .replace(Regex("""[\s"'“”‘’)\]*_.!]+$"""), "")
            .replace(Regex("""^[\s"'“”‘’(\[*_]+"""), "")
        if (s.isEmpty() || Q_NONE.containsMatchIn(s)) return false
        return s.endsWith("?") || Q_OPEN.containsMatchIn(s) || Q_ASKS.containsMatchIn(s)
    }

    /** A shell line with several commands ("git commit … && git log … && for w in …") as a list of one-liners. */
    fun splitCmds(cmd: String): List<String> {
        val c = cmd.trim()
        if (c.isEmpty()) return emptyList()
        val out = mutableListOf<String>()
        val cur = StringBuilder()
        var q = 0.toChar()
        fun push() {
            val s = cur.toString().trim(); cur.setLength(0)
            if (s.isEmpty()) return
            if (out.isNotEmpty() && Regex("""^(?:do|done|then|fi|else|elif|esac|\|)\b""").containsMatchIn(s)) out[out.size - 1] = out.last() + " ; " + s
            else out.add(s)
        }
        var i = 0
        while (i < c.length) {
            val ch = c[i]
            if (q != 0.toChar()) {
                cur.append(ch)
                if (ch == '\\' && q == '"' && i + 1 < c.length) { cur.append(c[i + 1]); i += 2; continue }
                if (ch == q) q = 0.toChar()
                i++; continue
            }
            if (ch == '"' || ch == '\'') { q = ch; cur.append(ch); i++; continue }
            if (c.startsWith("&&", i) || c.startsWith("||", i)) { push(); i += 2; continue }
            if (ch == ';' || ch == '\n') { push(); i++; continue }
            cur.append(ch); i++
        }
        push()
        return out                                  // all of them (1.3.1): what is left out would be allowed unseen
    }

    private val NUM = listOf("no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve")
    fun numWord(n: Int): String = NUM.getOrNull(n) ?: n.toString()

    private val KIND = mapOf("trust" to "Trust this folder?", "plan" to "Approve the plan?", "resume" to "Resume the conversation?")

    fun key(projectId: String, name: String) = "p:" + projectId.ifBlank { name.lowercase().filter { it.isLetterOrDigit() } }

    /** 1.3.1: the whole command could not be read, so it is not allowed from the phone, only declined in its session. */
    const val CUT = "Only the first part of this command fits here. Allow it at the PC."

    const val USAGE_MS = 3 * 3600_000L
    const val DONE_MS = 90_000L
    const val RESULT_MS = 12 * 3600_000L

    /** 1.3: a reminder that has come due, one card each (from the list itself: it goes when it is done or snoozed). */
    fun reminders(tasks: List<TaskItem>): List<LiveCard> = tasks.filter { it.state == "open" && it.firedT != null }.map { t ->
        LiveCard(key = "r:${t.id}", kind = Kind.REMINDER, word = "Reminder", name = t.text, title = t.text, taskId = t.id, resolves = true,
            text = t.every?.label?.takeIf { it.isNotBlank() }?.replaceFirstChar { it.uppercase() } ?: t.dueLabel)
    }

    /** 1.3: a workbench job's result (feed event "result" with a job id), until dismissed, copied back or started again. */
    fun results(feed: List<FeedItem>, jobs: List<WorkbenchJob>, sessions: List<SessionRow>, nowMs: Long, dismissed: Set<String>): List<LiveCard> {
        val byId = jobs.associateBy { it.id }
        val out = LinkedHashMap<String, LiveCard>()
        for (i in feed) {
            if (i.kind != "event" || i.event != "result" || i.jobId.isBlank() || nowMs - (i.t * 1000).toLong() > RESULT_MS) continue
            val k = "w:${i.jobId}"
            val j = byId[i.jobId]
            if (k in dismissed || (j != null && j.state != "done" && j.state != "failed")) continue
            val name = i.name.ifBlank { j?.name ?: "A job" }
            val sid = j?.sessionId?.takeIf { s -> s.isNotBlank() && sessions.any { it.id == s } }.orEmpty()
            out[k] = LiveCard(key = k, dismissKey = k, kind = Kind.RESULT, word = "Result", name = name, dismiss = true,
                title = name + if (j?.state == "failed") " didn't finish" else " is done",
                text = j?.let { Day.jobLine(it) }?.ifBlank { null } ?: i.text,
                note = j?.let { Day.jobNote(it) }.orEmpty(), sessionId = sid, open = sid.isNotBlank())
        }
        return out.values.toList()
    }

    private fun runTitle(name: String, n: Int) =
        if (n > 1) "$name wants to run ${numWord(n)} commands" else if (n == 1) "$name wants to run a command" else "$name wants your permission"

    /** One card per project, most urgent first: prompts on Luke's own sessions, the board's waits and questions,
     *  the account's usage (3 hours), a long run that has just finished (90 seconds). */
    fun model(sessions: List<SessionRow>, board: List<Project>, feed: List<FeedItem>, nowMs: Long, dismissed: Set<String>,
              tasks: List<TaskItem> = emptyList(), jobs: List<WorkbenchJob> = emptyList()): List<LiveCard> {
        val out = LinkedHashMap<String, LiveCard>()
        for (c in reminders(tasks)) out[c.key] = c
        for (c in results(feed, jobs, sessions, nowMs, dismissed)) out[c.key] = c
        for (s in sessions) {
            val p = s.prompt ?: continue
            if (s.state != "prompt") continue
            val name = s.name.ifBlank { s.folder }
            val k = key(s.projectId, name)
            val base = LiveCard(key = k, kind = Kind.PROMPT, word = "Needs you", name = name, title = "$name has a prompt open",
                sessionId = s.id, sig = p.sig, projectId = s.projectId, resolves = true, open = true)
            if (!p.sure) { out[k] = base.copy(note = "Luke can't read it with certainty: open its session."); continue }
            val opts = p.options
            when (p.kind) {
                "permission" -> {
                    val cmds = splitCmds(p.command)
                    val yes = opts.firstOrNull { it.n == 1 && it.label.startsWith("Yes", true) } ?: opts.firstOrNull { it.label.startsWith("Yes", true) }
                    val no = opts.lastOrNull { it.label.startsWith("No", true) }
                    out[k] = base.copy(kind = Kind.PERM, word = "Permission", title = runTitle(name, cmds.size), cmds = cmds,
                        yes = yes.takeIf { !p.cut }, no = no.takeIf { !p.cut }, note = if (p.cut) CUT else "",
                        text = if (cmds.isEmpty()) p.title.ifBlank { p.question } else "")
                }
                "ask", "question" -> out[k] = base.copy(kind = Kind.ASK, word = "Asking", title = "$name is asking", text = p.question.ifBlank { p.title },
                    opts = opts.filter { !it.chat && !it.free }.take(6), free = opts.firstOrNull { it.free })
                else -> out[k] = base.copy(kind = Kind.PROMPT, word = "Prompt", title = "$name: ${KIND[p.kind] ?: "a prompt"}",
                    text = p.question.ifBlank { p.title }, opts = opts.filter { !it.chat && !it.free }.take(4))
            }
        }
        for (p in board) {
            if (p.state != "needs_you" && p.wait != "permission") continue
            val k = key(p.id, p.name)
            if (k in out) continue
            val s = sessions.firstOrNull { it.projectId == p.id }
            if (s != null && s.state == "working") continue                 // at work again: what was asked has been answered
            val base = LiveCard(key = k, kind = Kind.QUESTION, word = "Needs you", name = p.name, title = "${p.name} is asking", projectId = p.id, resolves = true)
            when {
                p.wait == "permission" -> {
                    if (s != null && s.hosted) continue                        // its screen here is the truth
                    val cmds = splitCmds(p.wants)
                    out[k] = base.copy(kind = Kind.PERM, word = "Permission", title = runTitle(p.name, cmds.size), cmds = cmds,
                        note = "It is in a window of its own on the PC: allow or deny it there.")
                }
                p.wait == "window" -> out[k] = base.copy(kind = Kind.WINDOW, title = "${p.name} is asking you something",
                    note = "It is asking in its own window on the PC: answer it there.")
                else -> {
                    val qs = p.questions.filter { isQuestion(it) }
                    if (qs.isEmpty()) continue
                    out[k] = base.copy(qs = qs, askId = p.askId, yesNo = qs.size == 1 && isYesNo(qs[0]), canSend = p.canSend,
                        title = if (qs.size > 1) "${p.name} has ${numWord(qs.size)} questions" else "${p.name} is asking")
                }
            }
        }
        val lim = feed.lastOrNull { it.kind == "event" && it.event == "limit" && nowMs - (it.t * 1000).toLong() < USAGE_MS }
        if (lim != null) {
            val hit = !Regex("""\bnear|approach|\d+%""", RegexOption.IGNORE_CASE).containsMatchIn(lim.text)
            val dk = "u:" + lim.text.lowercase().filter { it.isLetterOrDigit() }.take(80)
            if (dk !in dismissed) out["usage"] = LiveCard(key = "usage", dismissKey = dk, kind = Kind.USAGE, word = if (hit) "Usage limit" else "Near the limit",
                name = "Claude", title = if (hit) "Your Claude account has hit its usage limit" else "Your Claude account is near its usage limit",
                text = lim.text, dismiss = true)
        }
        for (i in feed) {
            if (i.kind != "event" || i.event != "finished" || nowMs - (i.t * 1000).toLong() > DONE_MS) continue
            val k = "done:${i.seq}"
            if (k in dismissed || key(i.projectId, i.name) in out) continue
            val name = i.name.ifBlank { "A project" }
            out[k] = LiveCard(key = k, dismissKey = k, kind = Kind.DONE, word = "Done", name = name, projectId = i.projectId, title = "$name has finished", dismiss = true)
        }
        return out.values.sortedBy { it.kind.ordinal }
    }

    /** One line: what a session is doing and whether it needs you (the PC's termSummary). */
    fun summary(s: SessionRow?, prompt: PromptCard?, board: List<Project>, sessions: List<SessionRow>, gone: Boolean = false): String {
        if (gone) return "Ended. Its conversation is kept on the PC."
        if (s == null) return ""
        val gist = board.firstOrNull { it.id == s.projectId }?.standing?.replace(Regex("""\s+"""), " ")?.trim().orEmpty()
        val pr = prompt ?: s.prompt
        if (s.state == "prompt" && pr != null) {
            if (!pr.sure) return "A prompt is open on its screen"
            return when (pr.kind) {
                "permission" -> "Waiting for your permission" + if (pr.command.isNotBlank()) ": " + splitCmds(pr.command).joinToString(" · ") else ""
                "ask", "question" -> "Asking you: " + pr.question.ifBlank { pr.title }
                else -> "Waiting at a prompt: " + (KIND[pr.kind] ?: pr.kind)
            }
        }
        val others = sessions.count { it.id != s.id && (it.state == "prompt" || it.questions.any { q -> isQuestion(q) }) }
        if (s.state == "working") return listOf("Working", gist,
            if (others == 0) "nothing needs you" else numWord(others) + if (others > 1) " others need you" else " other needs you")
            .filter { it.isNotBlank() }.joinToString(" · ")
        s.questions.firstOrNull { isQuestion(it) }?.let { return "Asking you: $it" }
        return when (s.state) {
            "input" -> listOf("Ready for your next message", gist).filter { it.isNotBlank() }.joinToString(" · ")
            "open" -> listOf("Open in a window on the PC", gist).filter { it.isNotBlank() }.joinToString(" · ")
            else -> "Starting"
        }
    }

    /** The question inside a needs-you line ("X has a question: “…”"), for a notification's Yes / No. */
    fun questionOf(text: String): String = Regex("""“([^”]+)”""").findAll(text).lastOrNull()?.groupValues?.get(1) ?: text
}

/** In the PC page's order (38-cards.js CARD_ORDER, 1.3): the cards sort by it. */
enum class Kind { PERM, ASK, REMINDER, PROMPT, QUESTION, WINDOW, RESULT, USAGE, DONE }

data class LiveCard(
    val key: String,
    val kind: Kind,
    val word: String,
    val name: String,
    val title: String,
    val text: String = "",
    val note: String = "",
    val cmds: List<String> = emptyList(),
    val qs: List<String> = emptyList(),
    val opts: List<PromptOption> = emptyList(),
    val free: PromptOption? = null,
    val yes: PromptOption? = null,
    val no: PromptOption? = null,
    val sessionId: String = "",
    val sig: String = "",
    val projectId: String = "",
    val askId: String = "",
    val yesNo: Boolean = false,
    val canSend: Boolean = false,
    val resolves: Boolean = false,
    val open: Boolean = false,
    val dismiss: Boolean = false,
    val dismissKey: String = "",
    val taskId: String = "",            // 1.3: a reminder's task
    val over: Boolean = false,          // 1.3.1: not asked any more, kept for the words you were writing
)

/**
 * The pairing QR code's links (2026-12-18): `luke-pair://<host>?code=NNNNNN` (the Android app's), the web app's
 * `https://<host>/phone/app/#pair=NNNNNN`, or the six digits alone. -> (base address or null, code) or null.
 */
object PairLink {
    data class Parsed(val base: String?, val code: String)

    private val HOST = Regex("""^[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?)*(?::\d{1,5})?$""")

    fun parse(input: String): Parsed? {
        val s = input.trim()
        if (Regex("""^\d{3}\s?\d{3}$""").matches(s)) return Parsed(null, s.filter { it.isDigit() })
        val u = runCatching { URI(s) }.getOrNull() ?: return null
        val code: String
        val host: String
        when (u.scheme?.lowercase()) {
            "luke-pair" -> {
                host = (u.rawAuthority ?: "").lowercase()
                code = query(u.rawQuery, "code")
            }
            "https" -> {
                host = (u.rawAuthority ?: "").lowercase()
                if (!(u.rawPath ?: "").trimEnd('/').endsWith("/phone/app")) return null
                code = query(u.rawFragment, "pair")
            }
            else -> return null
        }
        if (!Regex("""^\d{6}$""").matches(code)) return null
        if (host.isEmpty()) return Parsed(null, code)
        if (!HOST.matches(host) || u.userInfo != null) return null
        // a tailnet name is https (tailscale serve); an address with a port or an IP is taken as the app always has
        // (LukeApi.normalizeBaseUrl: http, as for the emulator's 10.0.2.2:8766)
        val ipOrPort = ':' in host || Regex("""^\d+\.\d+\.\d+\.\d+$""").matches(host)
        return Parsed(if (ipOrPort && u.scheme.equals("luke-pair", true)) "http://$host" else "https://$host", code)
    }

    private fun query(q: String?, name: String): String =
        (q ?: "").split('&').mapNotNull { kv ->
            val i = kv.indexOf('='); if (i <= 0) null else kv.substring(0, i) to runCatching { URLDecoder.decode(kv.substring(i + 1), "UTF-8") }.getOrDefault("")
        }.firstOrNull { it.first == name }?.second.orEmpty()
}
