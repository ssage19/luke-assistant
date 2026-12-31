package app.luke.phone

import app.luke.phone.api.ConnLast
import app.luke.phone.api.Connection
import app.luke.phone.api.Every
import app.luke.phone.api.FeedItem
import app.luke.phone.api.JobResult
import app.luke.phone.api.LedgerEntry
import app.luke.phone.api.LedgerToday
import app.luke.phone.api.LukeApi
import app.luke.phone.api.SessionRow
import app.luke.phone.api.TaskItem
import app.luke.phone.api.TodayEvent
import app.luke.phone.api.TodayResult
import app.luke.phone.api.WorkbenchJob
import app.luke.phone.cards.Cards
import app.luke.phone.cards.Day
import app.luke.phone.cards.Kind
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.int
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** 1.3 on the phone (2026-12-21): reminder and result cards, Today's words, the record, connections, and the routes.
 *  Made-up projects and people only. */
class PhoneOneThreeTest {
    private val now = 1_800_000_000_000L
    private val nowS = now / 1000.0

    @Test fun reminderCardsComeFromTheList() {
        val tasks = listOf(
            TaskItem("t1", "Call the garage", kind = "reminder", due = nowS - 60, dueLabel = "Today 17:00", firedT = nowS - 30),
            TaskItem("t2", "Buy stamps"),                                                         // not due: no card
            TaskItem("t3", "Water the plants", firedT = nowS - 5, every = Every("daily", "every day at 08:00")),
            TaskItem("t4", "Old one", state = "done", firedT = nowS - 900))                       // done: no card
        val cards = Cards.model(emptyList(), emptyList(), emptyList(), now, emptySet(), tasks)
        assertEquals(listOf("r:t1", "r:t3"), cards.map { it.key })
        assertTrue(cards.all { it.kind == Kind.REMINDER && it.resolves })
        assertEquals("Today 17:00", cards[0].text)
        assertEquals("Every day at 08:00", cards[1].text)
        assertEquals("t1", cards[0].taskId)
    }

    @Test fun resultCardsFromTheFeedUntilCopiedBack() {
        val feed = listOf(
            FeedItem(seq = 1, t = nowS - 60, kind = "event", event = "result", jobId = "w1", name = "Budget", text = "Budget is done: 2 new files."),
            FeedItem(seq = 2, t = nowS - 30, kind = "event", event = "result", runId = "r1", name = "Heron Yard", text = "Heron Yard's run finished."),
            FeedItem(seq = 3, t = nowS - 13 * 3600, kind = "event", event = "result", jobId = "w9", name = "Old"))      // too old
        val jobs = listOf(WorkbenchJob("w1", "Budget", state = "done", summary = "2 new files", result = JobResult(new = listOf("out/a.xlsx")),
            sessionId = "host:b1"))
        val sessions = listOf(SessionRow("host:b1", "Budget", state = "input"))
        val cards = Cards.model(sessions, emptyList(), feed, now, emptySet(), emptyList(), jobs)
        assertEquals(1, cards.size)                              // a scheduled run's result is a line, not a card
        val c = cards[0]
        assertEquals(Kind.RESULT, c.kind); assertEquals("Budget is done", c.title); assertEquals("2 new files", c.text)
        assertEquals("Copy back at the PC.", c.note); assertEquals("host:b1", c.sessionId); assertTrue(c.open && c.dismiss)
        // copied back at the PC, or dismissed: gone
        assertTrue(Cards.model(sessions, emptyList(), feed, now, emptySet(), emptyList(), listOf(jobs[0].copy(state = "copied_back"))).isEmpty())
        assertTrue(Cards.model(sessions, emptyList(), feed, now, setOf("w:w1"), emptyList(), jobs).isEmpty())
        // its session closed: no Open Session
        assertEquals("", Cards.model(emptyList(), emptyList(), feed, now, emptySet(), emptyList(), jobs)[0].sessionId)
    }

    @Test fun cardsSortInThePcOrder() {
        val tasks = listOf(TaskItem("t1", "Call the garage", firedT = nowS))
        val feed = listOf(FeedItem(seq = 1, t = nowS - 10, kind = "event", event = "result", jobId = "w1", name = "Budget"),
            FeedItem(seq = 2, t = nowS - 10, kind = "event", event = "finished", name = "Pelican Works"))
        val kinds = Cards.model(emptyList(), emptyList(), feed, now, emptySet(), tasks, listOf(WorkbenchJob("w1", state = "done"))).map { it.kind }
        assertEquals(listOf(Kind.REMINDER, Kind.RESULT, Kind.DONE), kinds)
        assertTrue(Kind.ASK.ordinal < Kind.REMINDER.ordinal && Kind.REMINDER.ordinal < Kind.PROMPT.ordinal)
    }

    @Test fun countdownFromThePcsClock() {
        val n = TodayEvent(id = "e1", title = "Stand-up", start = 10_000.0 + 25 * 60, startHm = "08:55", endHm = "09:10")
        // fetched at "now"; the PC's document says t = 10 000: the phone's own clock does not matter
        assertEquals("in 25 min", Day.until(n, 10_000.0, now, now))
        assertEquals("in 20 min", Day.until(n, 10_000.0, now, now + 5 * 60_000))
        assertEquals("Starting now", Day.until(n, 10_000.0, now, now + 25 * 60_000))
        assertEquals("in 2 h 5 min", Day.until(n.copy(start = 10_000.0 + 125 * 60), 10_000.0, now, now))
        assertEquals("in 3 h", Day.until(n.copy(start = 10_000.0 + 180 * 60), 10_000.0, now, now))
        assertEquals("Now", Day.until(n.copy(now = true), 10_000.0, now, now))
        assertEquals("08:55–09:10", Day.hm(n)); assertEquals("All day", Day.hm(n.copy(allDay = true)))
        val dentist = TodayEvent(id = "e2", title = "Dentist", overlaps = listOf("e1"))
        assertEquals(listOf("Stand-up"), Day.overlaps(dentist, listOf(n, dentist)))
        assertEquals("3 more in CC · 2 newsletters", Day.mailMore(3, 2)); assertEquals("1 newsletter", Day.mailMore(0, 1)); assertEquals("", Day.mailMore(0, 0))
    }

    @Test fun theRecordInWords() {
        assertEquals("Today Luke did two things for you; one request left this PC, the first at 08:12.",
            Day.recordSentence(LedgerToday(actions = 2, sent = 1, leftPc = true, sinceHm = "08:12")))
        assertEquals("Luke has done nothing for you today; nothing left this PC.", Day.recordSentence(LedgerToday()))
        val act = LedgerEntry(line = "Told Heron Yard: “merge”", who = "phone", name = "Heron Yard", result = "ok")
        assertEquals("From your phone · Heron Yard", Day.whoLine(act))
        assertEquals("", Day.resultWord(act)); assertEquals("Undone", Day.resultWord(act.copy(undone = true)))
        assertEquals("Asked you first", Day.resultWord(act.copy(result = "asked")))
        val sent = LedgerEntry(purpose = "reply", provider = "Claude", model = "Sonnet", chars = 1234)
        assertEquals("Claude · Sonnet · 1,234 characters", Day.sentLine(sent))
        assertEquals("A reply", Day.purposeWord("reply")); assertEquals("Something new", Day.purposeWord("something_new"))
    }

    @Test fun aJobThatWasCutOffSaysWhy() {
        val lost = WorkbenchJob("w1", "Accounts", state = "failed", summary = "1 changed", line = "my session window closed while it was working",
            result = JobResult(changed = listOf("out/a.csv")))
        assertEquals("My session window closed while it was working", Day.jobLine(lost)); assertEquals("Copy back at the PC.", Day.jobNote(lost))
        assertEquals("", Day.jobNote(lost.copy(result = null))); assertEquals("", Day.jobNote(lost.copy(state = "copied_back")))
        assertEquals("2 new files", Day.jobLine(WorkbenchJob("w2", "Budget", state = "done", summary = "2 new files", line = "2 new files; waiting for you to copy back")))
        val feed = listOf(FeedItem(seq = 1, t = nowS - 60, kind = "event", event = "result", jobId = "w1", name = "Accounts", text = "Accounts stopped."))
        val c = Cards.model(emptyList(), emptyList(), feed, now, emptySet(), emptyList(), listOf(lost)).single()
        assertEquals("Accounts didn't finish", c.title); assertEquals("My session window closed while it was working", c.text); assertEquals("Copy back at the PC.", c.note)
        // Today's own row, while the job list can't be read
        val r = TodayResult("workbench", "w1", "Accounts", state = "stopped", line = "Stopped: my session window closed while it was working; 1 changed so far",
            actions = listOf("copy_back", "open"))
        assertEquals("My session window closed while it was working; 1 changed so far", Day.jobLine(r)); assertEquals("Copy back at the PC.", Day.jobNote(r))
    }

    @Test fun connectionsInWords() {
        assertEquals("Email · read 5 min ago" to false, Day.connLine(Connection("c1", "Work mail", "mail", true, ConnLast(true, nowS - 300)), nowS))
        assertEquals("Calendar · couldn't read" to true, Day.connLine(Connection("c2", "Family", "calendar", true, ConnLast(false, nowS)), nowS))
        assertEquals("Notes" to false, Day.connLine(Connection("c3", "Vault", "notes"), nowS))
        assertEquals("Working" to 1, Day.jobWord("working")); assertEquals("Copied back" to 0, Day.jobWord("copied_back"))
        assertEquals("Stopped" to -1, Day.jobWord("stopped"))
        assertEquals(-1, Day.runTone("missed")); assertEquals(2, Day.runTone("needs_you"))
    }

    @Test fun routesAndBodies() {
        val t = FakeTransport()
        val api = LukeApi("https://pc.tail1234.ts.net", { "tok" }, t)
        t.on("GET today", body = """{"t":1,"day_label":"Monday 21 December","next":{"id":"e1","title":"Stand-up","start":1501},"brief":{"plain":"Next: Stand-up."}}""")
        t.on("POST task", body = """{"ok":true,"text":"Done: Call the garage.","change":"c1"}""")
        t.on("POST handoff", body = """{"ok":true,"seq":3}""")
        t.on("GET connections", body = """{"connections":[{"id":"c1","name":"Work mail","kind":"mail","on":true,"last":{"ok":null,"t":0}}]}""")
        t.on("POST connections/toggle", body = """{"ok":true,"on":false}""")
        t.on("GET schedule", body = """{"seq":1,"timed":[{"id":"0123456789","line":"Every day at 02:00 …","next_label":"Tomorrow 02:00"}],"runs":[]}""")
        t.on("POST schedule/drop", body = """{"ok":true,"text":"Done. I've dropped that."}""")
        t.on("GET ledger", body = """{"tab":"sent","days":7,"items":[{"id":"s1","purpose":"reply","chars":10}],"today":{"actions":1,"sent":1}}""")
        t.on("GET workbench", body = """{"seq":1,"jobs":[{"id":"w1","name":"Budget","state":"done","result":null,"session_id":""}]}""")
        t.on("GET tasks", body = """{"seq":2,"tasks":[{"id":"t1","text":"Call","due":null,"every":null,"fired_t":5}],"fired":[]}""")

        val d = api.today(fresh = true)
        assertEquals("Monday 21 December", d.dayLabel); assertEquals("Stand-up", d.next?.title); assertEquals("Next: Stand-up.", d.brief.plain)
        assertTrue(t.requests.last().url.endsWith("/phone/today?fresh=1"))
        api.today(); assertTrue(t.requests.last().url.endsWith("/phone/today"))

        assertEquals("c1", api.task("done", "t1").change)
        var b = Json.parseToJsonElement(t.requests.last().body!!).jsonObject
        assertEquals("done", b["op"]!!.jsonPrimitive.content); assertEquals("t1", b["id"]!!.jsonPrimitive.content); assertNull(b["text"])
        api.task("snooze", "t1", minutes = 10)
        b = Json.parseToJsonElement(t.requests.last().body!!).jsonObject
        assertEquals(10, b["minutes"]!!.jsonPrimitive.int)
        api.task("add", text = "call Wren at five", whenText = "call Wren at five")
        b = Json.parseToJsonElement(t.requests.last().body!!).jsonObject
        assertEquals("call Wren at five", b["when"]!!.jsonPrimitive.content)
        try { api.task("explode"); throw AssertionError("an unknown op must not be sent") } catch (_: IllegalArgumentException) {}

        api.handoff(sessionId = "host:kf1", draft = "half a thought")
        b = Json.parseToJsonElement(t.requests.last().body!!).jsonObject
        assertEquals("pc", b["to"]!!.jsonPrimitive.content); assertEquals("host:kf1", b["session_id"]!!.jsonPrimitive.content)
        assertEquals("half a thought", b["draft"]!!.jsonPrimitive.content); assertNull(b["project_id"])

        val cs = api.connections().connections
        assertNull(cs[0].last.ok); assertFalse(api.toggleConnection("c1", false).on)
        assertEquals("Tomorrow 02:00", api.scheduled().timed[0].nextLabel)
        assertEquals("Done. I've dropped that.", api.dropScheduled("0123456789").text)
        val l = api.ledger("sent", 7)
        assertTrue(t.requests.last().url.endsWith("/phone/ledger?tab=sent&days=7&limit=200")); assertEquals(1, l.today.sent)
        api.ledger("nonsense", 99); assertTrue(t.requests.last().url.endsWith("/phone/ledger?tab=actions&days=30&limit=200"))
        assertNull(api.workbench().jobs[0].result)
        assertEquals(5.0, api.tasks().tasks[0].firedT!!, 0.0)
        assertTrue(t.requests.all { it.url.startsWith("https://pc.tail1234.ts.net/phone/") && it.headers["Authorization"] == "Bearer tok" })
    }

    @Test fun aRefusedTaskSaysWhy() {
        val t = FakeTransport()
        val api = LukeApi("https://pc.tail1234.ts.net", { "tok" }, t)
        t.on("POST task", code = 409, body = """{"ok":false,"text":"I couldn't find that on your list."}""")
        try { api.task("done", "t9"); throw AssertionError("409 must throw") } catch (e: app.luke.phone.api.ApiException) {
            assertEquals("I couldn't find that on your list.", e.message)
        }
    }
}
