package app.luke.phone.audio

import android.content.Context
import android.media.AudioAttributes
import android.media.MediaPlayer
import android.speech.tts.TextToSpeech
import java.io.File
import java.util.Locale

/** Speaks Luke's replies: the phone's own text-to-speech, or Luke's voice as a WAV from /phone/speak. */
class Speaker(context: Context) {
    private val app = context.applicationContext
    private var tts: TextToSpeech? = null
    private var ttsReady = false
    private var player: MediaPlayer? = null

    private fun ensureTts() {
        if (tts != null) return
        tts = TextToSpeech(app) { status ->
            ttsReady = status == TextToSpeech.SUCCESS
            if (ttsReady) tts?.language = Locale.UK
        }
    }

    fun prepare() = ensureTts()

    fun sayWithPhone(text: String) {
        ensureTts()
        stop()
        if (ttsReady) tts?.speak(text, TextToSpeech.QUEUE_FLUSH, null, "luke")
    }

    fun playWav(bytes: ByteArray) {
        stop()
        val f = File(app.cacheDir, "luke_reply.wav")
        f.writeBytes(bytes)
        player = MediaPlayer().apply {
            setAudioAttributes(AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ASSISTANT)
                .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build())
            setDataSource(f.absolutePath)
            setOnCompletionListener { it.release(); if (player === it) player = null; f.delete() }
            prepare()
            start()
        }
    }

    /** True while a reply is being played or spoken (polled a few times a second by the signal line). */
    fun speaking(): Boolean =
        runCatching { player?.isPlaying == true }.getOrDefault(false) || runCatching { tts?.isSpeaking == true }.getOrDefault(false)

    fun stop() {
        runCatching { tts?.stop() }
        player?.runCatching { stop(); release() }
        player = null
    }

    fun shutdown() {
        stop()
        tts?.shutdown()
        tts = null
    }
}
