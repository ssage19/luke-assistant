package app.luke.phone

import app.luke.phone.api.ApiException
import app.luke.phone.api.LukeApi
import app.luke.phone.api.Project
import app.luke.phone.send.SendFlow
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class SendFlowTest {
    private val t = FakeTransport()
    private val api = LukeApi("http://10.0.2.2:8755", { "tok" }, t)
    private var clock = 1_000_000L
    private val flow = SendFlow(api) { clock }

    private val yarrow = Project(id = "a1", name = "Yarrow Panel", folder = "Yarrow Panel", state = "needs_you",
        questions = listOf("Approve the fixes?"), askId = "k1", linked = true, canSend = true)

    private fun prepared(text: String = "Yes, make them.", id: String = "c_1", project: String = "a1") =
        t.on("POST send/prepare", body = """{"confirm_id":"$id","expires_in":120,"target":{"project_id":"$project","name":"Yarrow Panel","folder":"Yarrow Panel","question":"Approve the fixes?"},"text":"$text"}""")

    private fun sends() = t.requests.filter { it.url.endsWith("/phone/send") }

    @Test fun nothingIsSentWithoutPrepareAndTap() {
        prepared(); t.on("POST send", body = """{"ok":true,"name":"Yarrow Panel"}""")
        flow.start(yarrow, yarrow.questions[0], "Yes, make them.")
        assertFalse("confirm before prepare does nothing", flow.confirm("Yes, make them."))
        assertTrue(sends().isEmpty())
        flow.prepare()
        assertTrue(flow.state is SendFlow.State.Confirm)
        assertTrue("prepare alone sends nothing", sends().isEmpty())
        assertTrue(flow.confirm("Yes, make them."))
        assertEquals(1, sends().size)
        assertTrue(flow.state is SendFlow.State.Sent)
    }

    @Test fun theServersTextIsWhatIsSent() {
        prepared(text = "Yes, make them.")        // server trimmed / normalised it
        t.on("POST send", body = """{"ok":true}""")
        flow.start(yarrow, "q", "  Yes, make them.  ")
        flow.prepare()
        val c = flow.state as SendFlow.State.Confirm
        assertEquals("Yes, make them.", c.prepared.text)
        flow.confirm(c.prepared.text)
        val body = Json.parseToJsonElement(sends().single().body!!).jsonObject
        assertEquals("Yes, make them.", body["text"]!!.jsonPrimitive.content)
        assertEquals("c_1", body["confirm_id"]!!.jsonPrimitive.content)
    }

    @Test fun shownTextMustMatchPrepared() {
        prepared()
        flow.start(yarrow, "q", "Yes, make them.")
        flow.prepare()
        assertFalse(flow.confirm("Yes, make them all."))
        assertTrue(sends().isEmpty())
        assertTrue(flow.state is SendFlow.State.Failed)
    }

    @Test fun editingAfterReviewDropsTheConfirmation() {
        prepared()
        flow.start(yarrow, "q", "Yes, make them.")
        flow.prepare()
        flow.edit("No, wait.")
        assertTrue(flow.state is SendFlow.State.Draft)
        assertFalse(flow.confirm("Yes, make them."))
        assertFalse(flow.confirm("No, wait."))
        assertTrue(sends().isEmpty())
    }

    @Test fun expiredConfirmationSendsNothing() {
        prepared()
        flow.start(yarrow, "q", "Yes, make them.")
        flow.prepare()
        clock += 121_000
        assertFalse(flow.confirm("Yes, make them."))
        assertTrue(sends().isEmpty())
    }

    @Test fun aConfirmationIsUsedOnce() {
        prepared(); t.on("POST send", body = """{"ok":true}""")
        flow.start(yarrow, "q", "Yes, make them.")
        flow.prepare()
        assertTrue(flow.confirm("Yes, make them."))
        assertFalse(flow.confirm("Yes, make them."))
        assertEquals(1, sends().size)
    }

    @Test fun failedSendIsNotRetriedWithTheSameId() {
        prepared(); t.on("POST send", 502, """{"error":"no_ack"}""")
        flow.start(yarrow, "q", "Yes, make them.")
        flow.prepare()
        assertFalse(flow.confirm("Yes, make them."))
        assertFalse(flow.confirm("Yes, make them."))
        assertEquals(1, sends().size)
        assertTrue(flow.state is SendFlow.State.Failed)
    }

    @Test fun permissionWaitsAreNeverAnswerable() {
        val perm = yarrow.copy(wait = "permission", canSend = true)
        assertFalse(flow.start(perm, "Claude needs your permission", "allow"))
        flow.prepare()
        assertTrue(t.requests.isEmpty())
        assertTrue((flow.state as SendFlow.State.Failed).message.contains("PC"))
    }

    @Test fun unlinkedProjectsAreRefusedLocally() {
        assertFalse(flow.start(yarrow.copy(canSend = false, sendNote = "Not linked to Luke."), "q", "x"))
        flow.prepare()
        assertTrue(t.requests.isEmpty())
    }

    @Test fun serverRefusalStopsTheSend() {
        t.on("POST send/prepare", 409, """{"error":"permission_wait","message":"Allow it at the PC."}""")
        flow.start(yarrow, "q", "go")
        flow.prepare()
        assertEquals("Allow it at the PC.", (flow.state as SendFlow.State.Failed).message)
        assertFalse(flow.confirm("go"))
        assertTrue(sends().isEmpty())
    }

    @Test fun aDifferentTargetIsRefused() {
        prepared(project = "zz")
        flow.start(yarrow, "q", "Yes, make them.")
        flow.prepare()
        assertTrue(flow.state is SendFlow.State.Failed)
        assertFalse(flow.confirm("Yes, make them."))
        assertTrue(sends().isEmpty())
    }

    @Test fun emptyTextIsNotPrepared() {
        flow.start(yarrow, "q", "   ")
        flow.prepare()
        assertTrue(t.requests.isEmpty())
    }

    @Test fun apiErrorTypeIsReported() {
        t.on("POST send/prepare", 409, """{"error":"stale"}""")
        flow.start(yarrow, "q", "go")
        flow.prepare()
        assertEquals(LukeApi.friendly("stale", 409), (flow.state as SendFlow.State.Failed).message)
        @Suppress("UNUSED_VARIABLE") val e: Class<ApiException> = ApiException::class.java
    }
}
