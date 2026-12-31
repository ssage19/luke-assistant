package app.luke.phone.cards

import app.luke.phone.api.ApiException
import app.luke.phone.api.InboxItem
import app.luke.phone.api.NotReached

/**
 * An answer belongs to the question it was given to (1.3.1): never to whatever the same project asks by the time it is
 * sent. Plain functions the unit tests can reach; [app.luke.phone.LukeViewModel] carries them out.
 */
object Answers {
    const val STALE = "That question has changed. Look at it again before you answer."
    const val CHANGED = "This question has changed since you opened your answer."

    /** Which question (the board's ask_id) or prompt (its sig) a card is about; "" for a card that asks nothing. */
    fun about(c: LiveCard): String = when (c.kind) {
        Kind.QUESTION -> question(c.askId)
        Kind.PERM, Kind.ASK, Kind.PROMPT -> "s:${c.sig}"
        else -> ""
    }
    fun question(askId: String) = "q:$askId"

    /** What was pressed on a card. It is shown only while the card is about the same thing: the next question is live. */
    class Mark(val what: String, val about: String, val line: String) {
        var sent = false          // Luke took it
        var dropped = false       // the card asked something new before he had answered
        fun standsFor(about: String) = this.about.isEmpty() || this.about == about
    }

    /** The card can take your own words: a question, or a prompt with "Type something". */
    fun takesWords(c: LiveCard): Boolean = !c.over && when (c.kind) {
        Kind.QUESTION -> c.projectId.isNotBlank()
        Kind.ASK -> c.sessionId.isNotBlank() && c.free != null
        else -> false
    }

    /** Luke refused it because something else is asked by now. */
    fun moved(e: Exception): Boolean = e is ApiException && e.error in setOf("stale", "changed", "gone")

    /** Why something posted did not (or may not) have arrived. Luke's own words when he gave any; "nothing was sent" only
     *  when he was never reached; anything else may have gone through, and says so. */
    fun why(e: Exception, name: String): String = when {
        e is ApiException && !e.error.startsWith("http_5") -> e.message
        e is NotReached -> "I can't reach $name from here. Nothing was sent."
        else -> "Luke didn't answer, so that may have gone to $name. Check there before you send it again."
    }

    /** The same for an option pressed on a prompt. */
    fun whyPress(e: Exception, name: String): String = when {
        e is ApiException && !e.error.startsWith("http_5") -> "$name: nothing was pressed — ${e.message}"
        e is NotReached -> "$name: nothing was pressed — Luke can't be reached."
        else -> "$name: Luke didn't answer, so I can't tell whether that was pressed. Open its session to see."
    }

    /** Words typed into a notification are shown again when they did not go. */
    fun withWords(line: String, typed: String): String = if (typed.isBlank()) line else "$line You wrote: “$typed”"

    /** A question in the inbox, or a prompt that takes your own words, as a card, so it is answered the same way. */
    fun card(i: InboxItem): LiveCard = i.prompt?.let { p ->
        LiveCard(key = "i:${i.sessionId}", kind = Kind.ASK, word = "", name = i.name, title = "", projectId = i.projectId, sessionId = i.sessionId,
            sig = p.sig, free = p.freeOption)
    } ?: LiveCard(key = "i:${i.projectId}", kind = Kind.QUESTION, word = "", name = i.name, title = "", projectId = i.projectId,
        askId = i.askId, qs = i.questions)

    /** Cards whose question has gone while you were writing an answer to it: they stay, with your words, until closed. */
    fun kept(last: Map<String, LiveCard>, now: Set<String>, boxes: Map<String, ReplyBox>): List<LiveCard> =
        last.values.filter { c -> c.key !in now && boxes[c.key]?.let { it.sending || it.text.isNotBlank() } == true }.map { c ->
            if (boxes[c.key]?.sending == true) c
            else c.copy(over = true, title = "${c.name} isn't asking that any more", note = "Your words are still here.")
        }
}

/** Your own words to a card: the box is tied to the question it was opened on ([about]). [typedAt]: the last keystroke;
 *  [nudges]: how often Send went nowhere because the question had changed (the note pulses). */
data class ReplyBox(val about: String, val text: String = "", val note: String = "", val sending: Boolean = false, val typedAt: Long = 0, val nudges: Int = 0) {
    /** The card asks something else than when the box was opened. */
    fun moved(c: LiveCard) = c.over || about != Answers.about(c)

    /** What stands under the box, and nowhere else: why the last Send did not go, else that the question has changed. */
    fun noteFor(c: LiveCard) = if (c.over) note.takeIf { it != Answers.STALE }.orEmpty() else note.ifBlank { if (moved(c)) Answers.STALE else "" }

    /** You wrote on. An edit under the note means you have read it, so the words are for the question on the card; not when
     *  you were simply still typing as it changed. */
    fun edited(c: LiveCard, text: String, now: Long): ReplyBox {
        val b = copy(text = text, typedAt = now)
        return if (now - typedAt >= PAUSE_MS && moved(c) && Answers.takesWords(c) && noteFor(c) == Answers.STALE) b.looked(c, "") else b
    }

    /** Send with words not touched since it changed: nothing goes, and the next Send is for the question on the card. */
    fun refused(c: LiveCard) = looked(c, Answers.STALE).copy(nudges = nudges + 1)

    /** Told that it has changed, with the new question on the card: from here on the words are for that one. */
    fun looked(c: LiveCard?, why: String) = copy(about = if (c != null && Answers.takesWords(c)) Answers.about(c) else about, note = why, sending = false)

    /** It did not go: the words stay. Only Luke's "it has changed" ties them to the question asked now. */
    fun back(c: LiveCard?, why: String, moved: Boolean) = if (moved) looked(c, why) else copy(note = why, sending = false)

    companion object { const val PAUSE_MS = 1000L }
}
