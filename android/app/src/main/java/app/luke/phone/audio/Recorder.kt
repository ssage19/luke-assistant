package app.luke.phone.audio

import android.annotation.SuppressLint
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder
import java.io.ByteArrayOutputStream
import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlin.concurrent.thread

/** Hold-to-talk: 16 kHz mono 16-bit PCM, wrapped as WAV for Luke's recogniser. Kept in memory only, at most 30 s. */
class Recorder {
    private var rec: AudioRecord? = null
    private var worker: Thread? = null
    private val pcm = ByteArrayOutputStream()
    @Volatile private var running = false
    /** Loudness of the last block, 0..1 (for the signal line only; nothing is kept). */
    @Volatile var level = 0f; private set

    /** Caller has checked RECORD_AUDIO. Returns false when the microphone could not be opened. */
    @SuppressLint("MissingPermission")
    fun start(): Boolean {
        if (running) return true
        val min = AudioRecord.getMinBufferSize(RATE, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT)
        if (min <= 0) return false
        val r = runCatching {
            AudioRecord(MediaRecorder.AudioSource.VOICE_RECOGNITION, RATE, AudioFormat.CHANNEL_IN_MONO,
                AudioFormat.ENCODING_PCM_16BIT, min * 4)
        }.getOrNull() ?: return false
        if (r.state != AudioRecord.STATE_INITIALIZED) { r.release(); return false }
        pcm.reset()
        rec = r
        running = true
        r.startRecording()
        worker = thread(name = "luke-mic") {
            val buf = ByteArray(min)
            while (running) {
                val n = r.read(buf, 0, buf.size)
                if (n > 0) {
                    synchronized(pcm) { if (pcm.size() < MAX_BYTES) pcm.write(buf, 0, n) }
                    var sum = 0.0
                    var i = 0
                    while (i + 1 < n) { val s = ((buf[i + 1].toInt() shl 8) or (buf[i].toInt() and 0xFF)).toShort().toDouble(); sum += s * s; i += 2 }
                    level = (Math.sqrt(sum / maxOf(1, n / 2)) / 32768.0 * 6.0).coerceIn(0.0, 1.0).let { Math.sqrt(it) }.toFloat()
                }
            }
        }
        return true
    }

    /** Stops and returns the WAV, or null when under a quarter of a second was heard. */
    fun stop(): ByteArray? {
        if (!running) return null
        running = false
        level = 0f
        worker?.join(500)
        rec?.runCatching { stop() }
        rec?.release()
        rec = null
        val data = synchronized(pcm) { pcm.toByteArray().also { pcm.reset() } }
        if (data.size < RATE / 2) return null
        return wav(data)
    }

    fun cancel() { stop() }

    companion object {
        const val RATE = 16000
        const val MAX_BYTES = RATE * 2 * 30

        fun wav(pcm: ByteArray): ByteArray {
            val h = ByteBuffer.allocate(44).order(ByteOrder.LITTLE_ENDIAN)
            h.put("RIFF".toByteArray()); h.putInt(36 + pcm.size); h.put("WAVE".toByteArray())
            h.put("fmt ".toByteArray()); h.putInt(16); h.putShort(1); h.putShort(1)
            h.putInt(RATE); h.putInt(RATE * 2); h.putShort(2); h.putShort(16)
            h.put("data".toByteArray()); h.putInt(pcm.size)
            return h.array() + pcm
        }
    }
}
