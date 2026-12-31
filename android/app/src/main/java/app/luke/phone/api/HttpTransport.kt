package app.luke.phone.api

import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL

/** The PC was never reached: nothing of the request went out (1.3.1). Any other failure may have come after it arrived. */
class NotReached(cause: IOException) : IOException(cause.message, cause)

/** The real network: HttpURLConnection, no redirects followed (a redirect could leave the tailnet). */
class HttpTransport(private val readTimeoutMs: Int = 35_000) : Transport {
    override fun exchange(method: String, url: String, headers: Map<String, String>, body: ByteArray?, contentType: String?): HttpResponse {
        // A GET changes nothing on the server, so a dropped connection is retried twice. A POST is never repeated.
        var tries = if (method == "GET") 3 else 1
        while (true) {
            try {
                return once(method, url, headers, body, contentType)
            } catch (e: IOException) {
                if (--tries <= 0 || e is java.net.SocketTimeoutException) throw e
            }
        }
    }

    private fun once(method: String, url: String, headers: Map<String, String>, body: ByteArray?, contentType: String?): HttpResponse {
        val c = URL(url).openConnection() as HttpURLConnection
        try {
            c.instanceFollowRedirects = false
            c.connectTimeout = 8_000
            c.readTimeout = readTimeoutMs
            c.requestMethod = method
            c.useCaches = false
            headers.forEach { (k, v) -> c.setRequestProperty(k, v) }
            // Python's http.server answers HTTP/1.0 and closes; a pooled connection then fails with
            // "unexpected end of stream". One connection per request is cheap on the tailnet.
            c.setRequestProperty("Connection", "close")
            if (body != null) {
                c.doOutput = true
                c.setRequestProperty("Content-Type", contentType ?: "application/octet-stream")
                c.setFixedLengthStreamingMode(body.size)
                // its own step, so that "never reached" and "no answer" can be told apart (both can be a timeout)
                if (method != "GET") try { c.connect() } catch (e: IOException) { throw NotReached(e) }
                c.outputStream.use { it.write(body) }
            }
            val code = c.responseCode
            val stream = try { if (code >= 400) c.errorStream else c.inputStream } catch (_: IOException) { null }
            val bytes = stream?.use { it.readBytes() } ?: ByteArray(0)
            return HttpResponse(code, bytes, c.contentType)
        } finally {
            c.disconnect()
        }
    }
}
