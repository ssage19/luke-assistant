package app.luke.phone

import app.luke.phone.api.HttpResponse
import app.luke.phone.api.Transport

/** Records every request and answers from a table keyed by "METHOD path" (query string ignored). */
class FakeTransport : Transport {
    data class Req(val method: String, val url: String, val headers: Map<String, String>, val body: String?, val ctype: String?)
    val requests = mutableListOf<Req>()
    val answers = mutableMapOf<String, (Req) -> HttpResponse>()

    fun on(key: String, code: Int = 200, body: String) { answers[key] = { HttpResponse(code, body.toByteArray()) } }

    override fun exchange(method: String, url: String, headers: Map<String, String>, body: ByteArray?, contentType: String?): HttpResponse {
        val r = Req(method, url, headers, body?.toString(Charsets.UTF_8), contentType)
        requests += r
        val path = url.substringAfter("/phone/").substringBefore('?')
        val f = answers["$method $path"] ?: return HttpResponse(404, ByteArray(0))
        return f(r)
    }
}
