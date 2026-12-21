package app.luke.phone

import app.luke.phone.api.ApiException
import app.luke.phone.api.LukeApi
import app.luke.phone.api.Status
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test

class LukeApiTest {
    private val t = FakeTransport()
    private var token: String? = "tok123"
    private val api = LukeApi("https://pc.tail1234.ts.net", { token }, t)

    @Test fun normalisesAddresses() {
        assertEquals("https://pc.tail1234.ts.net", LukeApi.normalizeBaseUrl("pc.tail1234.ts.net"))
        assertEquals("https://pc.tail1234.ts.net", LukeApi.normalizeBaseUrl(" https://PC.tail1234.ts.net/ "))
        assertEquals("http://100.101.102.103:8755", LukeApi.normalizeBaseUrl("100.101.102.103:8755"))
        assertEquals("http://100.101.102.103", LukeApi.normalizeBaseUrl("100.101.102.103"))
        assertEquals("http://10.0.2.2:8755", LukeApi.normalizeBaseUrl("http://10.0.2.2:8755/phone/"))
        assertNull(LukeApi.normalizeBaseUrl(""))
        assertNull(LukeApi.normalizeBaseUrl("ftp://pc"))
        assertNull(LukeApi.normalizeBaseUrl("https://user:pw@pc.ts.net"))
        assertNull(LukeApi.normalizeBaseUrl("https://pc.ts.net/?x=1"))
    }

    @Test fun tailnetCheck() {
        assertTrue(LukeApi.isTailnetOrLocal("https://pc.tail1234.ts.net"))
        assertTrue(LukeApi.isTailnetOrLocal("http://100.64.0.1:8755"))
        assertTrue(LukeApi.isTailnetOrLocal("http://100.127.255.1"))
        assertFalse(LukeApi.isTailnetOrLocal("http://100.128.0.1"))
        assertFalse(LukeApi.isTailnetOrLocal("http://192.168.1.10:8755"))
        assertTrue(LukeApi.isTailnetOrLocal("http://10.0.2.2:8755"))
    }

    @Test fun bearerOnEveryCallButHelloAndPair() {
        t.on("GET hello", body = """{"name":"LUKE","api":1,"paired":false}""")
        t.on("POST pair", body = """{"token":"new","device_id":"d_1","server_name":"LUKE","api":1}""")
        t.on("GET board", body = """{"projects":[]}""")
        api.hello(); api.pair("482 913", "Pixel", "1.0"); api.board()
        assertNull(t.requests[0].headers["Authorization"])
        assertNull(t.requests[1].headers["Authorization"])
        assertEquals("Bearer tok123", t.requests[2].headers["Authorization"])
        val body = Json.parseToJsonElement(t.requests[1].body!!).jsonObject
        assertEquals("482913", body["code"]!!.jsonPrimitive.content)
        assertTrue(t.requests.all { it.url.startsWith("https://pc.tail1234.ts.net/phone/") })
    }

    @Test fun pairNeedsSixDigits() {
        try { api.pair("12345", "x", "1"); fail() } catch (_: IllegalArgumentException) {}
        assertTrue(t.requests.isEmpty())
    }

    @Test fun noTokenMeansNoRequest() {
        token = null
        try { api.board(); fail() } catch (e: ApiException) { assertTrue(e.unpaired) }
        assertTrue(t.requests.isEmpty())
    }

    @Test fun parsesBoardAndStatus() {
        t.on("GET board", body = """{"updated":1.5,"projects":[
            {"id":"a","name":"A","state":"needs_you","wait":"permission","questions":["q"],"can_send":true,"extra":"ignored"},
            {"id":"b","name":"B","state":"needs_you","questions":["q1","q2"],"ask_id":"k","can_send":true},
            {"id":"c","name":"C","state":"running"},
            {"id":"d","name":"D","state":"done","finished":{"ran_s":60,"age_s":5}},
            {"id":"e","name":"E","state":"stalled"},
            {"id":"f","name":"F","state":"idle"}]}""")
        val b = api.board().projects
        assertEquals(listOf(Status.PERMISSION, Status.NEEDS_YOU, Status.RUNNING, Status.DONE, Status.STALLED, Status.QUIET), b.map { it.status })
        assertFalse("a permission wait is never answerable, whatever can_send says", b[0].answerable)
        assertTrue(b[1].answerable)
        assertEquals(60L, b[3].finished!!.ranS)
    }

    @Test fun errorsCarryTheApiWord() {
        t.on("POST pair", 403, """{"error":"bad_code","tries_left":3}""")
        try { api.pair("000000", "x", "1"); fail() } catch (e: ApiException) {
            assertEquals("bad_code", e.error); assertEquals(3, e.triesLeft)
        }
        t.on("GET board", 401, """{"error":"unpaired"}""")
        try { api.board(); fail() } catch (e: ApiException) { assertTrue(e.unpaired) }
        t.on("POST send/prepare", 409, """{"error":"permission_wait","message":"Allow it at the PC."}""")
        try { api.prepareSend("a", "", "yes"); fail() } catch (e: ApiException) {
            assertEquals("permission_wait", e.error); assertEquals("Allow it at the PC.", e.message)
        }
    }

    @Test fun feedAndTurn() {
        t.on("GET feed", body = """{"seq":3,"items":[{"seq":3,"t":1.0,"kind":"luke","text":"hi","turn":"t_1"}]}""")
        t.on("POST chat", 202, """{"turn":"t_1"}""")
        t.on("GET turn", body = """{"turn":"t_1","state":"done","text":"hi","length":2,"offer":{"project_id":"a","name":"A","text":"go"}}""")
        assertEquals(3L, api.feed(2, 99).seq)
        assertTrue(t.requests.last().url.endsWith("feed?since=2&wait=25"))
        assertEquals("t_1", api.chat("  hello  ", false))
        assertEquals("hello", Json.parseToJsonElement(t.requests.last().body!!).jsonObject["text"]!!.jsonPrimitive.content)
        val p = api.turn("t_1", 0)
        assertTrue(p.done); assertEquals("go", p.offer!!.text)
    }

    @Test fun voiceIsSentAsWav() {
        t.on("POST voice", body = """{"heard":"what needs me","turn":"t_2"}""")
        val r = api.voice("RIFF....WAVE".toByteArray(), true)
        assertEquals("t_2", r.turn)
        assertEquals("audio/wav", t.requests.last().ctype)
        assertTrue(t.requests.last().url.endsWith("voice?speak=1"))
    }

    @Test fun sendUsesThePreparedIdAndText() {
        t.on("POST send/prepare", body = """{"confirm_id":"c_1","expires_in":120,"target":{"project_id":"a","name":"A","folder":"A"},"text":"Yes."}""")
        t.on("POST send", body = """{"ok":true,"name":"A"}""")
        val p = api.prepareSend("a", "k", " Yes. ")
        val r = api.send(p)
        assertTrue(r.ok)
        val sent = Json.parseToJsonElement(t.requests.last().body!!).jsonObject
        assertEquals("c_1", sent["confirm_id"]!!.jsonPrimitive.content)
        assertEquals("Yes.", sent["text"]!!.jsonPrimitive.content)
    }

    @Test fun cannotLeaveThePhoneRoutes() {
        try { api.call("GET", "../board", null, null, true); fail() } catch (_: IllegalArgumentException) {}
        try { api.call("POST", "session_send", null, null, true); fail() } catch (_: IllegalArgumentException) {}
        try { api.call("GET", "board/../../memory", null, null, true); fail() } catch (_: IllegalArgumentException) {}
        assertTrue(t.requests.isEmpty())
    }

    @Test fun foldersAndNewFolder() {
        t.on("GET folders", body = """{"roots":[{"key":"r1","name":"Projects","path_hint":"D:\\…\\Projects"}],"root":"r1","path":"My Stuff",
            "here":"My Stuff","here_key":"k_here","entries":[{"name":"Heron Yard","key":"k1","git":true,"kids":false}],"can_create":true}""")
        t.on("POST folder/new", body = """{"ok":true,"key":"k_new","name":"Wren Mill","git":true,"note":""}""")
        val l = api.folders("r1", "My Stuff*~")
        assertEquals("k_here", l.hereKey); assertTrue(l.canCreate); assertTrue(l.entries[0].git); assertEquals("D:\\…\\Projects", l.roots[0].pathHint)
        assertTrue(t.requests[0].url.endsWith("/phone/folders?root=r1&path=My%20Stuff%2A%7E"))
        api.folders()
        assertTrue(t.requests[1].url.endsWith("/phone/folders"))
        val m = api.newFolder("r1", "", "  Wren Mill ", true)
        assertEquals("k_new", m.key)
        val b = Json.parseToJsonElement(t.requests[2].body!!).jsonObject
        assertEquals("Wren Mill", b["name"]!!.jsonPrimitive.content)
        assertEquals("", b["path"]!!.jsonPrimitive.content)
        assertEquals("true", b["git"]!!.jsonPrimitive.content)
        t.on("POST folder/new", code = 409, body = """{"error":"refused","message":"There is already a folder called Wren Mill."}""")
        try { api.newFolder("r1", "", "Wren Mill", true); fail() } catch (e: ApiException) {
            assertEquals(409, e.status); assertEquals("There is already a folder called Wren Mill.", e.message)
        }
    }

    @Test fun newFolderOnGithub() {      // 1.2.1
        t.on("GET folders", body = """{"roots":[],"can_create":false}""")
        assertNull(api.folders().github)                                           // an older server: no switch
        t.on("GET folders", body = """{"roots":[{"key":"r1","name":"P"}],"root":"r1","can_create":true,
            "github":{"ready":false,"user":"","why":"Sign in to GitHub on the PC first: gh auth login."}}""")
        val g = api.folders().github!!
        assertFalse(g.ready); assertEquals("Sign in to GitHub on the PC first: gh auth login.", g.why)
        t.on("POST folder/new", body = """{"ok":true,"key":"k","name":"Wren Mill","git":true,"note":"",
            "github_url":"https://github.com/robin-example/wren-mill","github_note":"Named wren-mill."}""")
        val m = api.newFolder("r1", "", "Wren Mill", git = true, github = true)
        assertEquals("https://github.com/robin-example/wren-mill", m.githubUrl); assertEquals("Named wren-mill.", m.githubNote)
        assertEquals("true", Json.parseToJsonElement(t.requests.last().body!!).jsonObject["github"]!!.jsonPrimitive.content)
        api.newFolder("r1", "", "Wren Mill", git = false, github = true)          // never GitHub without git
        assertFalse("github" in Json.parseToJsonElement(t.requests.last().body!!).jsonObject)
        api.newFolder("r1", "", "Wren Mill", git = true)                           // the 1.2.0 body
        assertFalse("github" in Json.parseToJsonElement(t.requests.last().body!!).jsonObject)
    }
}
