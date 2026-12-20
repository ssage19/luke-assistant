package app.luke.phone

import app.luke.phone.cards.BadgePop
import app.luke.phone.cards.Otp
import app.luke.phone.cards.Stagger
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** The pairing code's six boxes, the badge pop and the stagger (2026-12-19, "Motion on the phone apps"). */
class MotionLogicTest {
    @Test fun typingMovesOn() {
        var s = Otp.type("", 0, "1")
        assertEquals(Otp.Step("1", 1), s)
        s = Otp.type(s.code, s.focus, "2")
        assertEquals(Otp.Step("12", 2), s)
        // a digit typed far ahead goes into the first empty box
        assertEquals(Otp.Step("123", 3), Otp.type("12", 5, "3"))
        // typed over a box in the middle: replaced, and on to the next
        assertEquals(Otp.Step("1923", 2), Otp.type("1823", 1, "9"))
        // the last box stays the focus once full
        assertEquals(Otp.Step("123456", 5), Otp.type("12345", 5, "6"))
        // letters are refused
        assertEquals(Otp.Step("12", 2), Otp.type("12", 2, "a"))
        assertEquals(listOf("1", "2", "", "", "", ""), Otp.boxes("12"))
    }

    @Test fun pasteAndFillFillAll() {
        assertEquals(Otp.Step("987654", 5), Otp.type("", 3, "987 654"))       // a whole code: from the first box
        assertEquals(Otp.Step("123456", 5), Otp.type("12", 0, "1234567"))
        assertEquals(Otp.Step("1278", 4), Otp.type("12", 2, "78"))           // a part: from that box on
    }

    @Test fun backspace() {
        // in an empty box: back one, and that digit goes
        assertEquals(Otp.Step("1", 1), Otp.back("12", 2, empty = true))
        // in a full box: that digit goes, the focus stays
        assertEquals(Otp.Step("13", 1), Otp.back("123", 1, empty = false))
        // in the first box, empty: nothing to go back to
        assertEquals(Otp.Step("", 0), Otp.back("", 0, empty = true))
        assertEquals("Digit 1 of 6", Otp.label(0))
        assertEquals("Digit 6 of 6", Otp.label(5))
    }

    @Test fun badgePopsOnlyGoingUp() {
        assertTrue(BadgePop.pops(0, 1))
        assertTrue(BadgePop.pops(2, 3))
        assertFalse(BadgePop.pops(3, 2))
        assertFalse(BadgePop.pops(2, 2))
        assertFalse(BadgePop.pops(1, 0))
    }

    @Test fun staggerStopsAtEight() {
        assertEquals(0, Stagger.delayMs(0))
        assertEquals(90, Stagger.delayMs(3))
        assertEquals(240, Stagger.delayMs(8))
        assertEquals(240, Stagger.delayMs(20))
    }
}
