package app.luke.phone

import app.luke.phone.cards.FolderName
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** The New Folder name check, the same rules as the server's `luke_newproj.name_problem` (1.2.0). */
class FolderNameTest {
    @Test fun goodNames() {
        listOf("Heron Yard", "kestrel-forge", "a", "Wren.Mill", "x".repeat(64), "  padded  ", "con2", "Console", "LPT10", "café été")
            .forEach { assertTrue("should pass: '$it'", FolderName.ok(it)) }
    }

    @Test fun emptyAndLength() {
        assertEquals("Give the folder a name.", FolderName.problem(""))
        assertEquals("Give the folder a name.", FolderName.problem("   "))
        assertEquals("", FolderName.problem("", strict = false))           // nothing typed yet: no complaint
        assertEquals("That name is too long (64 characters at most).", FolderName.problem("x".repeat(65)))
        assertTrue(FolderName.ok("  " + "x".repeat(64) + "  "))              // trimmed first, as on the server
    }

    @Test fun forbiddenCharacters() {
        listOf("a<b", "a>b", "a:b", "a\"b", "a/b", "a\\b", "a|b", "a?b", "a*b", "a\u0000b", "a\tb", "a\nb", "a\u007fb")
            .forEach { assertEquals("should refuse: '$it'", "A folder name can't hold < > : \" / \\ | ? * .", FolderName.problem(it)) }
    }

    @Test fun startsAndEnds() {
        val why = "A folder name can't start with . \$ ~ - or end with a dot or a space."
        listOf(".git", "\$work", "~home", "-rf", "name.", "name..").forEach { assertEquals("should refuse: '$it'", why, FolderName.problem(it)) }
        assertFalse(FolderName.ok("name. "))      // trimmed to "name.", which ends in a dot
    }

    @Test fun windowsDeviceNames() {
        val why = "Windows keeps that name for itself."
        listOf("CON", "con", "Prn", "AUX", "nul", "COM1", "com9", "LPT1", "lpt9", "nul.txt", "CON.tar.gz").forEach {
            assertEquals("should refuse: '$it'", why, FolderName.problem(it))
        }
        assertTrue(FolderName.ok("COM0"))
        assertTrue(FolderName.ok("connect"))
    }
}
