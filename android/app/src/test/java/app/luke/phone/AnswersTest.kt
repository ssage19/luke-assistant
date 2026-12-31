package app.luke.phone

import app.luke.phone.api.ApiException
import app.luke.phone.api.AwayState
import app.luke.phone.api.FeedItem
import app.luke.phone.api.HttpTransport
import app.luke.phone.api.Inbox
import app.luke.phone.api.LukeApi
import app.luke.phone.api.NotReached
import app.luke.phone.api.Project
import app.luke.phone.api.PromptCard
import app.luke.phone.api.PromptOption
import app.luke.phone.api.SessionRow
import app.luke.phone.cards.Answers
import app.luke.phone.cards.Cards
import app.luke.phone.cards.LiveCard
import app.luke.phone.cards.ReplyBox
import app.luke.phone.send.SendFlow
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test
import java.net.InetAddress
import java.net.ServerSocket
import java.net.SocketTimeoutException

/** 1.3.1: an answer reaches the question it was given to, and nothing is said that is not known. Made-up projects only. */
class AnswersTest {
    private val t = FakeTransport()
    private val api = LukeApi("http://10.0.2.2:8755", { "tok" }, t)
    private fun body(i: Int = t.requests.size - 1) = Json.parseToJsonElement(t.requests[i].body!!).jsonObject
    private fun ask(q: String, id: String) = Project("tq", "Tern Quay", state = "needs_you", questions = listOf(q), askId = id, canSend = true)
    private fun card(vararg p: Project, s: List<SessionRow> = emptyList()): LiveCard = Cards.model(s, p.toList(), emptyList(), 1_800_000_000_000L, emptySet()).single()
    private fun prompt(cmd: String, sig: String) = SessionRow("host:h1", "Heron Yard", state = "prompt", hosted = true, projectId = "hy",
        prompt = PromptCard(kind = "permission", command = cmd, sig = sig, sure = true, options = listOf(PromptOption(1, "Yes"), PromptOption(3, "No"))))

    @Test fun aReplyNamesItsQuestion() {
        t.on("POST reply", body = """{"ok":true,"text":"Done."}""")
        api.reply("tq", " Yes. ", "q1")
        assertEquals("q1", body()["ask_id"]!!.jsonPrimitive.content)
        assertEquals("Yes.", body()["text"]!!.jsonPrimitive.content)
        // changed on purpose (second round): a finished run asked nothing, which is said ("") and not left out as an older app does
        api.reply("tq", "Thanks", "")
        assertEquals("", body()["ask_id"]!!.jsonPrimitive.content)
    }

    @Test fun aStaleAnswerSaysWhatLukeSaid() {
        t.on("POST reply", 409, """{"error":"stale","message":"That question has changed. Look at it again before you answer."}""")
        try { api.reply("tq", "Yes.", "q1"); fail("a 409 is an error") } catch (e: ApiException) {
            assertTrue(Answers.moved(e))
            assertEquals(Answers.STALE, Answers.why(e, "Tern Quay"))
        }
        assertEquals(Answers.STALE, LukeApi.friendly("stale", 409))
    }

    @Test fun theInboxCarriesTheQuestion() {
        val i = Json { ignoreUnknownKeys = true }.decodeFromString(Inbox.serializer(),
            """{"items":[{"kind":"question","project_id":"tq","name":"Tern Quay","questions":["Push now?"],"ask_id":"q7","age_s":3}]}""").items.single()
        assertEquals("q7", i.askId)
        assertEquals("q:q7", Answers.about(Answers.card(i)))
        assertTrue(Answers.takesWords(Answers.card(i)))
    }

    @Test fun aMarkBelongsToItsPrompt() {
        val first = card(s = listOf(prompt("git add .", "s1")))
        val next = card(s = listOf(prompt("git push", "s2")))
        assertEquals("the same card on the phone", first.key, next.key)
        val m = Answers.Mark("allowed", Answers.about(first), "Heron Yard — allowed")
        assertTrue(m.standsFor(Answers.about(first)))
        assertFalse("the next prompt is live", m.standsFor(Answers.about(next)))
        // a question after a prompt, and another question after that
        val q1 = card(ask("Push now?", "q1").copy(id = "hy", name = "Heron Yard"))
        assertFalse(m.standsFor(Answers.about(q1)))
        assertFalse(Answers.Mark("answered “Yes”", Answers.about(q1), "").standsFor(Answers.question("q2")))
        // a reminder's mark has no question: it stands
        assertTrue(Answers.Mark("done", "", "").standsFor(""))
    }

    @Test fun anOpenBoxWhoseQuestionChangedSaysSo() {
        val old = card(ask("Push now?", "q1")); val now = card(ask("Delete the old branch?", "q2"))
        var box = ReplyBox(Answers.about(old), "Yes, please")
        assertFalse(box.moved(old)); assertEquals("", box.noteFor(old))
        // changed on purpose (second round): one sentence for it, the same before and after Send
        assertTrue(box.moved(now)); assertEquals(Answers.STALE, box.noteFor(now))
        box = box.refused(now)                                        // Send with the words untouched: nothing went
        assertEquals("Yes, please", box.text); assertEquals(Answers.STALE, box.noteFor(now)); assertEquals(1, box.nudges)
        assertFalse("now it is for the question on the card", box.moved(now))
    }

    @Test fun anEditUnderTheNoteHasLooked() {
        val old = card(ask("Push now?", "q1")); val now = card(ask("Delete the old branch?", "q2"))
        val box = ReplyBox(Answers.about(old)).edited(old, "Yes", 10_000)
        assertEquals("q:q1", box.about)
        val e = box.edited(now, "Yes, but not the tags", 15_000)
        assertFalse("one Send is enough", e.moved(now)); assertEquals("", e.noteFor(now)); assertEquals("Yes, but not the tags", e.text)
        // still typing as it changed: the note stays and the first Send goes nowhere
        val on = box.edited(now, "Yes,", 10_300).edited(now, "Yes, p", 10_700)
        assertTrue(on.moved(now)); assertEquals(Answers.STALE, on.noteFor(now)); assertEquals("Yes, p", on.text)
        // nothing asked any more: there is nothing to tie the words to
        assertEquals("q:q1", box.edited(now.copy(over = true), "Yes!", 20_000).about)
    }

    @Test fun notDeliveredKeepsTheWordsAndSaysWhy() {
        val line = "I'm sorry, that didn't reach Tern Quay."
        t.on("POST reply", 409, Json.encodeToString(kotlinx.serialization.json.JsonObject.serializer(), kotlinx.serialization.json.buildJsonObject {
            put("error", kotlinx.serialization.json.JsonPrimitive("not_sent")); put("message", kotlinx.serialization.json.JsonPrimitive(line)) }))
        val c = card(ask("Publish the notes?", "q1"))
        try { api.reply("tq", "Yes, but tag it 1.4 first", "q1"); fail("a 409 is an error") } catch (e: ApiException) {
            assertFalse("the question still stands", Answers.moved(e)); assertEquals(line, Answers.why(e, "Tern Quay"))
            val b = ReplyBox("q:q1", "Yes, but tag it 1.4 first", sending = true).back(c, Answers.why(e, "Tern Quay"), Answers.moved(e))
            assertEquals("Yes, but tag it 1.4 first", b.text); assertEquals(line, b.noteFor(c)); assertFalse(b.sending); assertFalse(b.moved(c))
            assertEquals("$line You wrote: “Yes”", Answers.withWords(Answers.why(e, "Tern Quay"), "Yes"))
        }
        // it may have gone, and nothing is asked any more: that is still said; "it has changed" is not (the card says so)
        val over = c.copy(over = true)
        assertEquals("may have gone", ReplyBox("q:q1", "Yes", "may have gone").noteFor(over))
        assertEquals("", ReplyBox("q:q1", "Yes", Answers.STALE).noteFor(over))
    }

    @Test fun anInboxPromptTakesWordsTheSameWay() {
        val i = Json { ignoreUnknownKeys = true }.decodeFromString(Inbox.serializer(),
            """{"items":[{"kind":"prompt","session_id":"host:k1","project_id":"kf","name":"Kestrel Forge","prompt":{"kind":"ask","question":"Which colour?","sig":"s2","sure":true,
                "options":[{"n":1,"label":"Amber"},{"n":3,"label":"Type something.","free":true}]}}]}""").items.single()
        val c = Answers.card(i)
        assertTrue(Answers.takesWords(c)); assertEquals("s:s2", Answers.about(c)); assertEquals(3, c.free?.n); assertEquals("host:k1", c.sessionId)
    }

    @Test fun theWholeCommandOrNoAllow() {
        val many = (0 until 16).joinToString(" && ") { "echo part$it" } + " && rm -rf /important"
        val whole = card(s = listOf(prompt(many, "s1")))
        assertEquals(17, whole.cmds.size); assertEquals("rm -rf /important", whole.cmds.last()); assertEquals(1, whole.yes?.n); assertEquals("", whole.note)
        val s = prompt("echo a", "s2").let { it.copy(prompt = Json.decodeFromString(PromptCard.serializer(),
            """{"kind":"permission","command":"echo a","sig":"s2","sure":true,"cut":true,"options":[{"n":1,"label":"Yes"},{"n":2,"label":"Yes, and don't ask again"},{"n":3,"label":"No"}]}""")) }
        val part = card(s = listOf(s))
        assertNull(part.yes); assertNull(part.no); assertTrue(part.open); assertEquals(Cards.CUT, part.note)
        assertEquals("in its session No can still be chosen", listOf(true, true, false), s.prompt!!.options.map { s.prompt!!.blocked(it) })
        assertTrue(prompt("echo a", "s1").prompt!!.options.none { prompt("echo a", "s1").prompt!!.blocked(it) })
    }

    @Test fun aNotificationAnswersOnlyWhatItShowsWhole() {
        fun item(cmd: String, kind: String = "permission") = FeedItem(seq = 1, kind = "event", event = "asking", promptKind = kind, text = "Heron Yard is waiting for your answer: $cmd")
        assertTrue(item("git push").whole)
        assertFalse(item("e".repeat(200)).whole); assertFalse(item("git push").copy(cut = true).whole)
        assertTrue("a question's options are its answers", item("e".repeat(240), "ask").whole)
    }

    @Test fun aRefusedAnswerKeepsTheWords() {
        val old = card(ask("Push now?", "q1")); val now = card(ask("Delete the old branch?", "q2"))
        val sending = ReplyBox(Answers.about(old), "Yes, please", sending = true)
        val back = sending.back(now, Answers.STALE, moved = true)
        assertEquals("Yes, please", back.text); assertFalse(back.sending); assertEquals("q:q2", back.about)
        // no answer from Luke: the words stay with the question they were written to
        val lost = sending.back(now, "Luke didn't answer", moved = false)
        assertEquals("q:q1", lost.about); assertEquals("Yes, please", lost.text); assertTrue(lost.moved(now))
        // never tied to a permission prompt, which takes no words
        assertEquals("q:q1", sending.back(card(s = listOf(prompt("git push", "s2"))), Answers.STALE, moved = true).about)
    }

    @Test fun theWordsOutliveTheCard() {
        val c = card(ask("Push now?", "q1")); val last = mapOf(c.key to c)
        assertTrue(Answers.kept(last, emptySet(), emptyMap()).isEmpty())
        assertTrue(Answers.kept(last, emptySet(), mapOf(c.key to ReplyBox("q:q1"))).isEmpty())
        val k = Answers.kept(last, emptySet(), mapOf(c.key to ReplyBox("q:q1", "Not yet"))).single()
        assertTrue(k.over && "isn't asking" in k.title); assertFalse(Answers.takesWords(k))
        assertTrue("asked again: the card itself", Answers.kept(last, setOf(c.key), mapOf(c.key to ReplyBox("q:q1", "Not yet"))).isEmpty())
        assertFalse("still on its way", Answers.kept(last, emptySet(), mapOf(c.key to ReplyBox("q:q1", "Not yet", sending = true))).single().over)
    }

    @Test fun whatAFailedSendMaySay() {
        assertEquals("I can't reach Tern Quay from here. Nothing was sent.", Answers.why(NotReached(java.net.ConnectException("refused")), "Tern Quay"))
        for (e in listOf(SocketTimeoutException("Read timed out"), java.io.IOException("unexpected end of stream"), ApiException(502, "http_502", "Luke answered 502."))) {
            assertTrue(e.toString(), "may have gone" in Answers.why(e, "Tern Quay"))
            assertFalse("Nothing was sent" in Answers.why(e, "Tern Quay"))
            assertTrue("can't tell" in Answers.whyPress(e, "Tern Quay"))
        }
        assertEquals("Too many requests.", Answers.why(ApiException(429, "slow_down", "Too many requests."), "Tern Quay"))
        assertEquals("${Answers.STALE} You wrote: “Go on”", Answers.withWords(Answers.STALE, "Go on"))
    }

    @Test fun neverReachedIsToldFromNoAnswer() {
        val free = ServerSocket(0, 1, InetAddress.getByName("127.0.0.1")).use { it.localPort }
        try { HttpTransport(300).exchange("POST", "http://127.0.0.1:$free/phone/reply", emptyMap(), ByteArray(2), "application/json"); fail() }
        catch (e: NotReached) { }
        ServerSocket(0, 1, InetAddress.getByName("127.0.0.1")).use { s ->                  // takes the connection, never answers
            try { HttpTransport(300).exchange("POST", "http://127.0.0.1:${s.localPort}/phone/reply", emptyMap(), ByteArray(2), "application/json"); fail() }
            catch (e: SocketTimeoutException) { }
        }
    }

    @Test fun theAnswerSheetFollowsTheQuestion() {
        val flow = SendFlow(api); val now = ask("Delete the old branch?", "q2")
        t.on("POST send/prepare", 409, """{"error":"stale","message":"${Answers.STALE}"}""")
        flow.start(ask("Push now?", "q1"), "Push now?", "Yes, go on")
        assertFalse(SendFlow.changed(ask("Push now?", "q1"), listOf(ask("Push now?", "q1"))))
        assertTrue(SendFlow.changed(ask("Push now?", "q1"), listOf(now)))
        flow.prepare()
        val f = flow.state as SendFlow.State.Failed
        assertTrue(f.stale); assertEquals("Yes, go on", f.text); assertEquals(Answers.STALE, f.message)
        flow.refresh(now)
        val g = flow.state as SendFlow.State.Failed
        assertEquals("Delete the old branch?", g.question); assertEquals("Yes, go on", g.text); assertEquals(Answers.STALE, g.message)
        t.on("POST send/prepare", body = """{"confirm_id":"c1","expires_in":120,"target":{"project_id":"tq","name":"Tern Quay"},"text":"Yes, go on"}""")
        flow.prepare()                                                  // reviewed again as it stands
        assertEquals("q2", body()["ask_id"]!!.jsonPrimitive.content)
        assertTrue(flow.state is SendFlow.State.Confirm)
    }

    @Test fun awayModeInLukesWords() {
        t.on("POST away", body = """{"on":true,"t":1.0,"ok":true,"guard":false,"text":"Away mode is on, but the check isn't set up."}""")
        val a = api.setAway(on = true)
        assertEquals("Away mode is on, but the check isn't set up.", a.line)          // a reason Install can't mend: the PC's own words
        // changed on purpose (round 3): one short line under the switch, no toast with the same sentence, no button this phone hasn't got
        assertEquals("On, but risky commands won't wait for you: its check isn't in place on your PC.", a.copy(canInstall = true).line)
        assertEquals("The check that holds risky commands isn't set up on your PC.", AwayState(on = false, guard = false).line)
        assertEquals("Risky commands ask you first.", AwayState(on = true, guard = true).line)
    }
}
