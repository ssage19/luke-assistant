package app.luke.phone.store

import android.content.Context
import android.content.SharedPreferences
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/**
 * The device token, encrypted with an AES-256-GCM key that lives in the Android Keystore and never leaves it.
 * (EncryptedSharedPreferences is deprecated; this is the same idea without the library.) Backups are off in the
 * manifest, so neither the ciphertext nor the key is copied off the phone.
 */
class TokenStore(context: Context) {
    private val prefs = context.getSharedPreferences("luke_secure", Context.MODE_PRIVATE)
    @Volatile private var cached: String? = null

    fun get(): String? {
        cached?.let { return it }
        val blob = prefs.getString(KEY_BLOB, null) ?: return null
        return runCatching {
            val raw = Base64.decode(blob, Base64.NO_WRAP)
            val iv = raw.copyOfRange(0, 12)
            val c = Cipher.getInstance(TRANSFORM)
            c.init(Cipher.DECRYPT_MODE, key(), GCMParameterSpec(128, iv))
            String(c.doFinal(raw, 12, raw.size - 12), Charsets.UTF_8)
        }.getOrNull().also { cached = it }
    }

    fun set(token: String) {
        val c = Cipher.getInstance(TRANSFORM)
        c.init(Cipher.ENCRYPT_MODE, key())
        val out = c.iv + c.doFinal(token.toByteArray(Charsets.UTF_8))
        prefs.edit().putString(KEY_BLOB, Base64.encodeToString(out, Base64.NO_WRAP)).apply()
        cached = token
    }

    fun clear() {
        prefs.edit().clear().apply()
        cached = null
        runCatching { KeyStore.getInstance("AndroidKeyStore").apply { load(null) }.deleteEntry(ALIAS) }
    }

    private fun key(): SecretKey {
        val ks = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (ks.getEntry(ALIAS, null) as? KeyStore.SecretKeyEntry)?.let { return it.secretKey }
        val g = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
        g.init(
            KeyGenParameterSpec.Builder(ALIAS, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setKeySize(256)
                .build()
        )
        return g.generateKey()
    }

    private companion object {
        const val ALIAS = "luke_device_token"
        const val KEY_BLOB = "token"
        const val TRANSFORM = "AES/GCM/NoPadding"
    }
}

enum class VoiceOut(val label: String) { OFF("Off"), ANDROID("Phone voice"), LUKE("Luke's voice") }

/** The app's appearance (2026-12-18): dark is Luke's look and the default, even when the phone is light. */
enum class Appearance(val label: String) { DARK("Dark"), SYSTEM("System"), LIGHT("Light") }

private const val RECENT_MAX = 5

/** Plain settings: none of this is secret. */
class Settings(context: Context) {
    private val p: SharedPreferences = context.getSharedPreferences("luke_settings", Context.MODE_PRIVATE)

    var baseUrl: String
        get() = p.getString("base_url", "") ?: ""
        set(v) = p.edit().putString("base_url", v).apply()

    var deviceId: String
        get() = p.getString("device_id", "") ?: ""
        set(v) = p.edit().putString("device_id", v).apply()

    var voiceOut: VoiceOut
        get() = runCatching { VoiceOut.valueOf(p.getString("voice_out", VoiceOut.OFF.name)!!) }.getOrDefault(VoiceOut.OFF)
        set(v) = p.edit().putString("voice_out", v.name).apply()

    var appearance: Appearance
        get() = runCatching { Appearance.valueOf(p.getString("appearance", Appearance.DARK.name)!!) }.getOrDefault(Appearance.DARK)
        set(v) = p.edit().putString("appearance", v.name).apply()

    fun notify(kind: String): Boolean = p.getBoolean("notify_$kind", kind != "luke")
    fun setNotify(kind: String, on: Boolean) = p.edit().putBoolean("notify_$kind", on).apply()

    /** Highest feed seq a notification has been made for (push and the background check share it). */
    var notifiedSeq: Long
        get() = p.getLong("notified_seq", 0)
        set(v) = p.edit().putLong("notified_seq", v).apply()

    var fcmToken: String
        get() = p.getString("fcm_token", "") ?: ""
        set(v) = p.edit().putString("fcm_token", v).apply()

    var micAsked: Boolean
        get() = p.getBoolean("mic_asked", false)
        set(v) = p.edit().putBoolean("mic_asked", v).apply()

    // ---- remote access (2026-12-16)
    /** Keep a connection open for instant notifications (a small permanent notification shows it). */
    var live: Boolean
        get() = p.getBoolean("live", true)
        set(v) = p.edit().putBoolean("live", v).apply()

    /** Ask for the fingerprint (or the phone's PIN) when the app comes back after a few minutes. */
    var lock: Boolean
        get() = p.getBoolean("lock", true)
        set(v) = p.edit().putBoolean("lock", v).apply()

    var lastSeen: Long
        get() = p.getLong("last_seen", 0)
        set(v) = p.edit().putLong("last_seen", v).apply()

    /** The PC's Wake-on-LAN details, kept from the last time Luke answered (JSON of WolAdapter). */
    var wol: String
        get() = p.getString("wol", "") ?: ""
        set(v) = p.edit().putString("wol", v).apply()

    var needCount: Int
        get() = p.getInt("need_count", 0)
        set(v) = p.edit().putInt("need_count", v).apply()

    // ---- remembered on this phone only, for the screens (2026-12-18)
    /** The sessions opened most recently, newest first, as "id\tname" lines (at most [RECENT_MAX]). */
    var recentSessions: List<Pair<String, String>>
        get() = (p.getString("recent_sessions", "") ?: "").split('\n').mapNotNull { l ->
            val i = l.indexOf('\t'); if (i <= 0) null else l.substring(0, i) to l.substring(i + 1)
        }
        set(v) = p.edit().putString("recent_sessions", v.take(RECENT_MAX).joinToString("\n") { (id, n) ->
            id.replace('\n', ' ').replace('\t', ' ') + "\t" + n.replace('\n', ' ').replace('\t', ' ')
        }).apply()

    fun noteRecent(id: String, name: String) {
        if (id.isBlank()) return
        recentSessions = listOf(id to name) + recentSessions.filter { it.first != id }
    }

    /** The project you were last on (a board row or a session's project id): the new-task sheet starts there. */
    var lastProject: String
        get() = p.getString("last_project", "") ?: ""
        set(v) = p.edit().putString("last_project", v).apply()

    // ---- live cards (2026-12-18)
    /** Quiet lines a card left when it was over ("Heron Yard — allowed"), as "epochMs\ttext", the last 40. */
    var quietLines: List<Pair<Long, String>>
        get() = (p.getString("quiet_lines", "") ?: "").split('\n').mapNotNull { l ->
            val i = l.indexOf('\t'); if (i <= 0) null else l.substring(0, i).toLongOrNull()?.let { it to l.substring(i + 1) }
        }
        set(v) = p.edit().putString("quiet_lines", v.takeLast(40).joinToString("\n") { (t, s) -> "$t\t" + s.replace('\n', ' ').replace('\t', ' ') }).apply()

    /** Cards dismissed by hand (the usage line, a finished run). */
    var dismissedCards: Set<String>
        get() = p.getStringSet("dismissed_cards", emptySet()) ?: emptySet()
        set(v) = p.edit().putStringSet("dismissed_cards", v.toList().takeLast(60).toSet()).apply()

    fun clearPairing() {
        p.edit().remove("device_id").remove("notified_seq").remove("fcm_token").apply()
    }
}
