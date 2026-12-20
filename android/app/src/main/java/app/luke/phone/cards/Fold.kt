package app.luke.phone.cards

/**
 * What folds in the conversation (2026-12-19, the PC page's 07-messages.css, 39-reply-fold.js and foldQuiet in
 * 38-cards.js), as plain functions the unit tests can reach:
 * - three or more quiet lines in a row become one closed row, "n updates from your sessions · latest h:mm · Show";
 * - an older long reply from Luke (over eight lines or 520 characters) shows its first lines with a fade and
 *   "Show all"; the newest reply is never folded, and one you opened stays open;
 * - at most two live cards are shown whole; the rest wait behind "n more waiting".
 */
object Fold {
    const val REPLY_CHARS = 520
    const val REPLY_LINES = 8
    const val QUIET_RUN = 3
    const val CARDS_SHOWN = 2

    fun replyLong(text: String): Boolean = text.length > REPLY_CHARS || text.split('\n').size > REPLY_LINES

    /** Runs of [QUIET_RUN] or more quiet rows in a row: index ranges into [quiet]. */
    fun quietRuns(quiet: List<Boolean>): List<IntRange> {
        val out = mutableListOf<IntRange>()
        var start = -1
        for (i in 0..quiet.size) {
            val q = i < quiet.size && quiet[i]
            if (q && start < 0) start = i
            if (!q && start >= 0) { if (i - start >= QUIET_RUN) out.add(start until i); start = -1 }
        }
        return out
    }

    /**
     * Which of Luke's replies are folded: [replies] are (key, text) oldest first. The newest is never folded unless a
     * newer reply is being written ([newerLive]); a reply whose key is in [opened] stays open.
     */
    fun folded(replies: List<Pair<String, String>>, opened: Set<String>, newerLive: Boolean = false): Set<String> {
        val newest = if (newerLive) null else replies.lastOrNull()?.first
        return replies.filter { (k, t) -> k != newest && k !in opened && replyLong(t) }.map { it.first }.toSet()
    }

    fun foldLabel(n: Int): String = "$n updates from your sessions"

    /** How many cards show whole, and the label of the row under them (null: no row). */
    fun cardsShown(n: Int, open: Boolean): Int = if (open) n else minOf(n, CARDS_SHOWN)
    fun moreLabel(n: Int, open: Boolean): String? = when {
        n <= CARDS_SHOWN -> null
        open -> "Show fewer"
        else -> "${n - CARDS_SHOWN} more waiting"
    }
}
