package app.luke.phone.cards

/**
 * The decisions behind the motion on the phone (2026-12-19, "Motion on the phone apps"), as plain functions the unit
 * tests can reach. The drawing is in ui/MotionParts.kt.
 */

/**
 * The pairing code as six boxes. [code] is the digits so far (contiguous, at most six); each function gives the new
 * code and the box to focus next.
 * - a digit typed in a box goes there (or into the first empty box when typed further on) and moves on to the next;
 * - several digits at once (a paste, the keyboard's one-time-code suggestion, a link) fill from that box, a whole code
 *   always from the first;
 * - Backspace in an empty box goes back and clears the one before; in a full box it clears that box.
 */
object Otp {
    const val LEN = 6

    data class Step(val code: String, val focus: Int)

    fun boxes(code: String): List<String> = List(LEN) { i -> code.getOrNull(i)?.toString() ?: "" }

    fun type(code: String, index: Int, raw: String): Step {
        val d = raw.filter(Char::isDigit)
        if (d.isEmpty()) return Step(code, index.coerceIn(0, LEN - 1))
        if (d.length >= LEN) return Step(d.take(LEN), LEN - 1)
        val start = index.coerceIn(0, code.length.coerceAtMost(LEN - 1))
        val next = (code.take(start) + d + code.drop(start + d.length)).take(LEN)
        return Step(next, (start + d.length).coerceAtMost(LEN - 1))
    }

    /** Backspace in box [index]: [empty] when that box held nothing. */
    fun back(code: String, index: Int, empty: Boolean): Step {
        if (!empty && index < code.length) return Step(code.removeRange(index, index + 1), index)
        if (index == 0) return Step(code, 0)
        val prev = (index - 1).coerceAtMost(code.length - 1)
        return if (prev < 0) Step(code, 0) else Step(code.removeRange(prev, prev + 1), prev)
    }

    /** The words a screen reader says for box [i] (0-based). */
    fun label(i: Int) = "Digit ${i + 1} of $LEN"
}

/** A tab's count springs in when it goes up; when it goes down (or stays) it simply changes. */
object BadgePop {
    fun pops(before: Int, now: Int): Boolean = now > before
}

/** First appearance of a list: items fade up 30 ms apart, the first eight one by one, the rest together. */
object Stagger {
    const val STEP_MS = 30
    const val MAX = 8
    fun delayMs(index: Int): Int = index.coerceIn(0, MAX) * STEP_MS
}
