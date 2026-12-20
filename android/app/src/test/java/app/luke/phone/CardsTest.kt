package app.luke.phone

import app.luke.phone.api.FeedItem
import app.luke.phone.api.Project
import app.luke.phone.api.PromptCard
import app.luke.phone.api.PromptOption
import app.luke.phone.api.SessionRow
import app.luke.phone.cards.Cards
import app.luke.phone.cards.Kind
import app.luke.phone.cards.PairLink
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** Live cards, Yes / No, the session summary and the pairing link (2026-12-18). Made-up projects only. */
class CardsTest {
    private val long = "git commit -q -m \"Merge the phone apps' look; one branch\" && git log --oneline -3 && " +
        "for w in agent-a agent-b; do git worktree remove --force \$w; done"
    private val perm = PromptCard(kind = "permission", title = "Bash command", command = long, sig = "s1", sure = true, options = listOf(
        PromptOption(1, "Yes"), PromptOption(2, "Yes, and don't ask again for git commit commands"), PromptOption(3, "No, and tell Claude what to do differently")))
    private val ask = PromptCard(kind = "ask", question = "Which colour?", sig = "s2", sure = true, options = listOf(
        PromptOption(1, "Amber"), PromptOption(2, "Green"), PromptOption(3, "Type something.", free = true), PromptOption(4, "Chat about this", chat = true)))

    @Test fun yesNoAsThePcPageDoes() {
        assertTrue(Cards.isYesNo("Should I push the 47 commits now?"))
        assertTrue(Cards.isYesNo("“Do you approve the two fixes?”"))
        assertFalse(Cards.isYesNo("Should the board use option A or option B?"))
        assertFalse(Cards.isYesNo("Which of the four logos do you pick?"))
        assertTrue(Cards.isQuestion("Can I tag the release"))
        assertFalse(Cards.isQuestion("Nothing is waiting on you."))
        assertFalse(Cards.isQuestion("There are no questions for you."))
        assertTrue(Cards.isQuestion("- 1. Please confirm the plan"))
    }

    @Test fun commandsSplitOneLineEach() {
        val c = Cards.splitCmds(long)
        assertEquals(3, c.size)
        assertTrue(c[0].startsWith("git commit") && c[0].contains("look; one branch"))       // a quoted ";" stays
        assertEquals("git log --oneline -3", c[1])
        assertEquals("for w in agent-a agent-b ; do git worktree remove --force \$w ; done", c[2])   // the loop stays whole
        assertEquals(emptyList<String>(), Cards.splitCmds("  "))
    }

    @Test fun cardsFromSessionsBoardAndFeed() {
        val sessions = listOf(
            SessionRow("host:h1", "Heron Yard", state = "prompt", hosted = true, prompt = perm, projectId = "hy"),
            SessionRow("host:k1", "Kestrel Forge", state = "prompt", hosted = true, prompt = ask, projectId = "kf"),
            SessionRow("host:o1", "Osprey Bank", state = "working", hosted = true, projectId = "ob"))
        val board = listOf(
            Project("hy", "Heron Yard", state = "needs_you", wait = "permission", wants = "git"),
            Project("tq", "Tern Quay", state = "needs_you", questions = listOf("Should I push now?"), askId = "q1", canSend = true),
            Project("wm", "Wren Mill", state = "needs_you", questions = listOf("Nothing is waiting on you.")),
            Project("ob", "Osprey Bank", state = "needs_you", questions = listOf("Can I tag it?")),           // working again: no card
            Project("lf", "Lark Field", state = "needs_you", wait = "permission", wants = "npm publish"))
        val now = 1_800_000_000_000L
        val feed = listOf(
            FeedItem(seq = 1, t = now / 1000.0 - 60, kind = "event", event = "limit", text = "You've used 90% of your weekly limit"),
            FeedItem(seq = 2, t = now / 1000.0 - 30, kind = "event", event = "finished", name = "Pelican Works", projectId = "pw"))
        val cards = Cards.model(sessions, board, feed, now, emptySet())
        val by = cards.associateBy { it.name }
        assertEquals(listOf(Kind.PERM, Kind.PERM, Kind.ASK, Kind.QUESTION, Kind.USAGE, Kind.DONE), cards.map { it.kind })
        val hy = by.getValue("Heron Yard")
        assertEquals("Heron Yard wants to run three commands", hy.title)
        assertEquals(1, hy.yes?.n); assertEquals(3, hy.no?.n); assertEquals("host:h1", hy.sessionId); assertEquals("s1", hy.sig)
        val kf = by.getValue("Kestrel Forge")
        assertEquals(listOf("Amber", "Green"), kf.opts.map { it.label }); assertEquals(3, kf.free?.n)
        val tq = by.getValue("Tern Quay")
        assertTrue(tq.yesNo); assertEquals("q1", tq.askId)
        assertNull(by["Wren Mill"]); assertNull(by["Osprey Bank"])
        val lf = by.getValue("Lark Field")
        assertEquals("", lf.sessionId); assertTrue(lf.note.contains("window of its own"))
        assertEquals("Your Claude account is near its usage limit", by.getValue("Claude").title)
        // dismissed, and gone after their time
        val later = Cards.model(sessions, board, feed, now + Cards.USAGE_MS, setOf(by.getValue("Pelican Works").dismissKey))
        assertTrue(later.none { it.kind == Kind.USAGE || it.kind == Kind.DONE })
    }

    @Test fun summaryLineAsThePcDoes() {
        val board = listOf(Project("ob", "Osprey Bank", standing = "Building the release.\n Nearly there."))
        val working = SessionRow("host:o1", "Osprey Bank", state = "working", projectId = "ob")
        val asking = SessionRow("host:k1", "Kestrel Forge", state = "prompt", prompt = ask)
        assertEquals("Working · Building the release. Nearly there. · one other needs you", Cards.summary(working, null, board, listOf(working, asking)))
        assertEquals("Working · Building the release. Nearly there. · nothing needs you", Cards.summary(working, null, board, listOf(working)))
        assertEquals("Asking you: Which colour?", Cards.summary(asking, null, board, listOf(asking)))
        assertEquals("Waiting for your permission: " + Cards.splitCmds(long).joinToString(" · "),
            Cards.summary(SessionRow("x", state = "prompt", prompt = perm), null, emptyList(), emptyList()))
        assertEquals("Ready for your next message", Cards.summary(SessionRow("x", state = "input"), null, emptyList(), emptyList()))
        assertEquals("Ended. Its conversation is kept on the PC.", Cards.summary(null, null, emptyList(), emptyList(), gone = true))
    }

    @Test fun pairingLinks() {
        assertEquals(PairLink.Parsed("https://heron-pc.tail1234.ts.net", "482913"), PairLink.parse("luke-pair://heron-pc.tail1234.ts.net?code=482913"))
        assertEquals(PairLink.Parsed("https://heron-pc.tail1234.ts.net", "482913"), PairLink.parse("https://heron-pc.tail1234.ts.net/phone/app/#pair=482913"))
        assertEquals(PairLink.Parsed(null, "482913"), PairLink.parse("482 913"))
        assertEquals(PairLink.Parsed("http://10.0.2.2:8766", "123456"), PairLink.parse("luke-pair://10.0.2.2:8766?code=123456"))
        assertEquals(PairLink.Parsed(null, "482913"), PairLink.parse("luke-pair://?code=482913"))
        assertNull(PairLink.parse("luke-pair://heron-pc.tail1234.ts.net?code=12345"))       // five digits
        assertNull(PairLink.parse("https://evil.example/elsewhere#pair=482913"))            // not the web app's path
        assertNull(PairLink.parse("luke-pair://user@heron-pc?code=482913"))                  // no user info
        assertNull(PairLink.parse("http://heron-pc/phone/app/#pair=482913"))                 // https only
        assertEquals("Do you approve?", Cards.questionOf("Tern Quay has a question: “Do you approve?”"))
    }
}
