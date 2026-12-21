package app.luke.phone

import app.luke.phone.cards.Attach
import app.luke.phone.cards.FolderName
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** Files from the phone (1.2.1): export of virtual documents, names, the cap; and the New Folder GitHub switch. */
class AttachTest {
    @Test fun googleDocExportsPdfFirst() {
        // what Drive offers for a Google Doc
        val types = listOf("application/vnd.openxmlformats-officedocument.wordprocessingml.document", "application/pdf",
            "text/plain", "application/rtf", "application/vnd.oasis.opendocument.text")
        assertEquals("application/pdf", Attach.exportType(types, "application/vnd.google-apps.document"))
    }

    @Test fun matchingOoxmlWhenNoPdf() {
        val sheet = listOf(Attach.DOCX, Attach.XLSX, "text/csv", "text/plain")
        assertEquals(Attach.XLSX, Attach.exportType(sheet, "application/vnd.google-apps.spreadsheet"))
        val slides = listOf(Attach.DOCX, Attach.PPTX, "text/plain")
        assertEquals(Attach.PPTX, Attach.exportType(slides, "application/vnd.google-apps.presentation"))
        // a known source whose own OOXML type is missing does not take another one: plain text instead
        assertEquals("text/plain", Attach.exportType(listOf(Attach.DOCX, "text/plain"), "application/vnd.google-apps.spreadsheet"))
        // an unknown source takes any OOXML type
        assertEquals(Attach.DOCX, Attach.exportType(listOf("image/svg+xml", Attach.DOCX), null))
    }

    @Test fun textThenNothing() {
        assertEquals("text/plain", Attach.exportType(listOf("text/plain; charset=utf-8", "image/svg+xml"), "application/vnd.google-apps.drawing"))
        assertNull(Attach.exportType(listOf("image/svg+xml", "application/rtf"), null))
        assertNull(Attach.exportType(emptyList(), null))
        assertEquals("application/pdf", Attach.exportType(listOf("APPLICATION/PDF"), null))
    }

    @Test fun extensions() {
        assertEquals("pdf", Attach.extensionFor("application/pdf"))
        assertEquals("docx", Attach.extensionFor(Attach.DOCX))
        assertEquals("xlsx", Attach.extensionFor(Attach.XLSX))
        assertEquals("pptx", Attach.extensionFor(Attach.PPTX))
        assertEquals("txt", Attach.extensionFor("text/plain; charset=utf-8"))
        assertEquals("jpg", Attach.extensionFor("image/jpeg"))
        assertEquals("csv", Attach.extensionFor("text/csv"))
        assertEquals("", Attach.extensionFor("application/x-unknown"))
        assertEquals("", Attach.extensionFor(null))
    }

    @Test fun uploadNames() {
        assertEquals("Trip plan.pdf", Attach.uploadName("Trip plan", "application/pdf"))          // a Google Doc as PDF
        assertEquals("Budget.xlsx", Attach.uploadName("Budget", Attach.XLSX))
        assertEquals("notes.md", Attach.uploadName("notes.md", "text/markdown"))
        assertEquals("script.py", Attach.uploadName("script.py", "text/x-python"))               // unknown type: kept as is
        assertEquals("Report.pdf", Attach.uploadName("Report.docx", "application/pdf", exported = true))   // not Report.docx.pdf
        assertEquals("photo.jpeg", Attach.uploadName("photo.jpeg", "image/jpeg"))               // sent as it is: kept
        assertEquals("data.csv", Attach.uploadName("data.csv", "application/vnd.ms-excel"))      // a provider's odd type
        assertEquals("v1.2 notes.txt", Attach.uploadName("v1.2 notes", "text/plain"))            // a dot that is not an extension
        assertEquals("file", Attach.uploadName(null, null))
        assertEquals("file.pdf", Attach.uploadName("  ", "application/pdf"))
        assertEquals("secret.txt", Attach.uploadName("a/b/secret.txt", "text/plain"))           // never a folder
        assertEquals("what.txt", Attach.uploadName("wh<a>t?.txt", "text/plain"))
        Attach.uploadName("x".repeat(300), "application/pdf").let { assertTrue(it.length <= 120 && it.endsWith(".pdf")) }
        Attach.uploadName("y".repeat(300) + ".md", "text/markdown").let { assertTrue(it.length <= 120 && it.endsWith(".md")) }
    }

    @Test fun cap() {
        assertFalse(Attach.tooBig(12L * 1024 * 1024))
        assertTrue(Attach.tooBig(12L * 1024 * 1024 + 1))
        assertFalse(Attach.tooBig(-1))
        assertEquals("That file is larger than 12 MB.", Attach.TOO_BIG)
        assertTrue("application/zip" in Attach.PICKER_TYPES && Attach.PPTX in Attach.PICKER_TYPES && "image/*" in Attach.PICKER_TYPES)
    }

    @Test fun githubSwitch() {
        assertNull(FolderName.githubSwitch(null, "", "", git = true, want = true))            // older server: hidden
        val notReady = FolderName.githubSwitch(false, "", "Sign in to GitHub on the PC first: gh auth login.", git = true, want = true)!!
        assertFalse(notReady.enabled); assertFalse(notReady.on)
        assertEquals("Sign in to GitHub on the PC first: gh auth login.", notReady.footnote)
        val noGit = FolderName.githubSwitch(true, "robin-example", "", git = false, want = true)!!
        assertFalse(noGit.enabled); assertFalse(noGit.on)
        val ready = FolderName.githubSwitch(true, "robin-example", "", git = true, want = false)!!
        assertTrue(ready.enabled); assertFalse(ready.on); assertEquals("As robin-example on GitHub.", ready.footnote)
    }

    @Test fun madeLines() {
        assertEquals("Made Wren Mill and a private GitHub repo.", FolderName.madeLine("Wren Mill", true, githubUrl = "https://github.com/robin-example/wren-mill"))
        assertEquals("Made Wren Mill and a private GitHub repo. Named wren-mill-2.",
            FolderName.madeLine("Wren Mill", true, githubUrl = "https://github.com/r/wren-mill-2", githubNote = "Named wren-mill-2."))
        assertEquals("Made Wren Mill, with a git repository. GitHub refused: name taken.",
            FolderName.madeLine("Wren Mill", true, githubNote = "GitHub refused: name taken."))
        assertEquals("Made Wren Mill.", FolderName.madeLine("Wren Mill", false))
    }
}
