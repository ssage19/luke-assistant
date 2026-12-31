package app.luke.phone.cards

import app.luke.phone.api.Connection
import app.luke.phone.api.LedgerEntry
import app.luke.phone.api.LedgerToday
import app.luke.phone.api.TodayEvent
import app.luke.phone.api.TodayResult
import app.luke.phone.api.WorkbenchJob

/**
 * 1.3 (2026-12-21): the words Today, the record and the connections list are drawn with, as plain functions the unit
 * tests can reach. Every time, count and line comes from the PC; these only put them into a sentence.
 */
object Day {
    /** "in 25 min" to [n] from the PC's own clock ([docT], the document's time) plus the time since it arrived, so a
     *  phone clock that is off does not matter. "Now" while it is on; "Starting now" in its last minute. */
    fun until(n: TodayEvent, docT: Double, fetchedAtMs: Long, nowMs: Long): String {
        if (n.now) return "Now"
        val base = if (docT > 0 && n.start > 0) n.start - docT else n.inS
        val left = Math.round(base - (nowMs - fetchedAtMs) / 1000.0)
        if (left <= 60) return if (left > -600) "Starting now" else ""
        val m = Math.round(left / 60.0)
        if (m < 60) return "in $m min"
        return "in ${m / 60} h" + if (m % 60 != 0L) " ${m % 60} min" else ""
    }

    /** "08:55–09:10", or "All day". */
    fun hm(e: TodayEvent): String = if (e.allDay) "All day" else e.startHm + if (e.endHm.isNotBlank()) "–" + e.endHm else ""

    /** The titles an event overlaps, from the ids the PC worked out. */
    fun overlaps(e: TodayEvent, all: List<TodayEvent>): List<String> =
        e.overlaps.mapNotNull { id -> all.firstOrNull { it.id == id }?.title?.ifBlank { null } }

    /** "3 more in CC · 2 newsletters" (empty when there are none). */
    fun mailMore(cc: Int, fyi: Int): String =
        listOfNotNull(if (cc > 0) "$cc more in CC" else null, if (fyi > 0) "$fyi " + if (fyi == 1) "newsletter" else "newsletters" else null)
            .joinToString(" · ")

    /** The record's header: "Today Luke did two things for you; one request left this PC, the first at 08:12." */
    fun recordSentence(t: LedgerToday): String {
        val a = if (t.actions > 0) "Today Luke did ${Cards.numWord(t.actions)} ${if (t.actions == 1) "thing" else "things"} for you"
        else "Luke has done nothing for you today"
        val b = if (t.sent > 0) "${Cards.numWord(t.sent)} ${if (t.sent == 1) "request" else "requests"} left this PC" +
            (if (t.sinceHm.isNotBlank()) ", the first at ${t.sinceHm}" else "") else "nothing left this PC"
        return "$a; $b."
    }

    private val WHO = mapOf("pc" to "at the PC", "phone" to "from your phone", "settings" to "in Settings", "trigger" to "by an instruction",
        "schedule" to "on a schedule", "system" to "by Luke")
    private val PURPOSE = mapOf("reply" to "A reply", "phone_reply" to "A reply on the phone", "brief" to "The brief",
        "tools" to "Reading a connection", "board_summary" to "A project summary", "learn" to "Learning from what you said",
        "condition" to "Checking a condition", "gist" to "A session's answer", "summary" to "A summary",
        "schedule_summary" to "A scheduled run's summary")
    private val RESULT = mapOf("failed" to "Failed", "asked" to "Asked you first", "refused" to "Refused")

    /** "From your phone · Heron Yard" under an action. */
    fun whoLine(e: LedgerEntry): String =
        listOfNotNull(WHO[e.who], e.name.ifBlank { null }).joinToString(" · ").replaceFirstChar { it.uppercase() }

    fun resultWord(e: LedgerEntry): String = if (e.undone) "Undone" else RESULT[e.result].orEmpty()

    fun purposeWord(p: String): String = PURPOSE[p] ?: p.replace('_', ' ').replaceFirstChar { it.uppercase() }.ifBlank { "A request" }

    /** "Claude · Sonnet · 1,234 characters" */
    fun sentLine(e: LedgerEntry): String =
        (listOf(e.provider, e.model).filter { it.isNotBlank() } + "%,d characters".format(java.util.Locale.US, e.chars)).joinToString(" · ")

    /** "Email · read 5 min ago" / "Calendar · couldn't read" and whether that last part is bad (drawn in red text). */
    fun connLine(c: Connection, nowS: Double): Pair<String, Boolean> {
        val kind = when (c.kind) { "mail" -> "Email"; "calendar" -> "Calendar"; "notes" -> "Notes"; "mcp" -> "MCP"; else -> "Connection" }
        val ok = c.last.ok
        return when {
            ok == false -> "$kind · couldn't read" to true
            ok == true && c.last.t > 0 -> "$kind · read ${ago(nowS - c.last.t)}" to false
            else -> kind to false
        }
    }

    /** "just now", "5 min ago", "3 h ago", "2 d ago" (the web app's words). */
    fun ago(s: Double): String {
        val n = Math.round(maxOf(0.0, s))
        return when {
            n < 60 -> "just now"
            n < 3600 -> "${Math.round(n / 60.0)} min ago"
            n < 86400 -> "${Math.round(n / 3600.0)} h ago"
            else -> "${Math.round(n / 86400.0)} d ago"
        }
    }

    /** A workbench job's state word, and whether it is good (green) or bad (red). */
    fun jobWord(state: String): Pair<String, Int> = when (state) {
        "open" -> "Starting" to 0
        "working" -> "Working" to 1
        "done" -> "Done" to 1
        "copied_back" -> "Copied back" to 0
        "failed" -> "Failed" to -1
        "stopped" -> "Stopped" to -1
        else -> state.replaceFirstChar { it.uppercase() } to 0
    }

    private const val COPY_BACK = "Copy back at the PC."

    /** What a job made, or for one that did not finish why (1.3.1). */
    fun jobLine(j: WorkbenchJob): String =
        if (j.state == "failed") j.line.ifBlank { j.summary }.replaceFirstChar { it.uppercase() } else j.summary.ifBlank { j.line }

    /** While there is something to copy back, also from a job that was cut off. */
    fun jobNote(j: WorkbenchJob): String =
        if ((j.state == "done" || j.state == "failed") && j.result?.let { it.new.isNotEmpty() || it.changed.isNotEmpty() } == true) COPY_BACK else ""

    /** The same from Today's own rows, used while the job list can't be read; the word beside it says "Stopped" already. */
    fun jobLine(r: TodayResult): String = r.line.replace(Regex("^stopped:\\s*", RegexOption.IGNORE_CASE), "").replaceFirstChar { it.uppercase() }
    fun jobNote(r: TodayResult): String = if ("copy_back" in r.actions) COPY_BACK else ""

    /** A scheduled run's state word ("Finished", "Waiting for your yes", …): 1 good, -1 bad, 0 plain, 2 needs you. */
    fun runTone(state: String): Int = when (state) {
        "running", "finished" -> 1
        "needs_you" -> 2
        "stopped", "missed", "failed" -> -1
        else -> 0
    }
}
