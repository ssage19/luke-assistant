package app.luke.phone

import app.luke.phone.cards.Fold
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** The conversation's folds and the cards' overflow (2026-12-19, the PC page's message style). */
class FoldTest {
    @Test fun quietRunsOfThreeOrMore() {
        // you, q, q, luke, q, q, q, q, you, q, q, q
        val rows = listOf(false, true, true, false, true, true, true, true, false, true, true, true)
        assertEquals(listOf(4..7, 9..11), Fold.quietRuns(rows))
        assertEquals(emptyList<IntRange>(), Fold.quietRuns(listOf(true, true, false, true, true)))
        assertEquals(listOf(0..2), Fold.quietRuns(listOf(true, true, true)))
        assertEquals(emptyList<IntRange>(), Fold.quietRuns(emptyList()))
        assertEquals("4 updates from your sessions", Fold.foldLabel(4))
    }

    @Test fun longRepliesByLinesOrCharacters() {
        assertFalse(Fold.replyLong("Short."))
        assertTrue(Fold.replyLong("x".repeat(521)))
        assertFalse(Fold.replyLong("x".repeat(520)))
        assertTrue(Fold.replyLong((1..9).joinToString("\n") { "line $it" }))
        assertFalse(Fold.replyLong((1..8).joinToString("\n") { "line $it" }))
    }

    @Test fun theNewestReplyIsNeverFoldedAndAnOpenedOneStaysOpen() {
        val long = (1..12).joinToString("\n") { "line $it" }
        val replies = listOf("a" to long, "b" to "short", "c" to long, "d" to long)
        assertEquals(setOf("a", "c"), Fold.folded(replies, emptySet()))
        assertEquals(setOf("a"), Fold.folded(replies, setOf("c")))
        // a newer reply being written: the last one in the list is older now
        assertEquals(setOf("a", "c", "d"), Fold.folded(replies, emptySet(), newerLive = true))
        assertEquals(emptySet<String>(), Fold.folded(listOf("only" to long), emptySet()))
    }

    @Test fun twoCardsShownTheRestBehindOneRow() {
        assertEquals(1, Fold.cardsShown(1, false)); assertNull(Fold.moreLabel(1, false))
        assertEquals(2, Fold.cardsShown(2, false)); assertNull(Fold.moreLabel(2, false))
        assertEquals(2, Fold.cardsShown(5, false)); assertEquals("3 more waiting", Fold.moreLabel(5, false))
        assertEquals(5, Fold.cardsShown(5, true)); assertEquals("Show fewer", Fold.moreLabel(5, true))
    }
}
