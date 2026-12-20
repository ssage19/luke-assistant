package app.luke.phone

import android.app.Application
import android.content.Context
import app.luke.phone.api.HttpTransport
import app.luke.phone.api.LukeApi
import app.luke.phone.notify.LiveService
import app.luke.phone.notify.Notifier
import app.luke.phone.notify.PollWorker
import app.luke.phone.push.Push
import app.luke.phone.store.Settings
import app.luke.phone.store.TokenStore

class LukeApp : Application() {
    override fun onCreate() {
        super.onCreate()
        Notifier.createChannels(this)
        LiveService.createChannel(this)
        Push.init(this)
        if (Graph.paired(this)) PollWorker.schedule(this)
    }

    companion object {
        /** The app is on screen: the live connection then shows nothing as a notification (the app shows it). */
        @Volatile var visible = false
    }
}

/** The few shared objects; small enough not to need a DI library. */
object Graph {
    fun settings(ctx: Context) = Settings(ctx.applicationContext)
    @Volatile private var tokens: TokenStore? = null
    fun tokens(ctx: Context): TokenStore = tokens ?: synchronized(this) {
        tokens ?: TokenStore(ctx.applicationContext).also { tokens = it }
    }

    fun paired(ctx: Context) = settings(ctx).baseUrl.isNotBlank() && tokens(ctx).get() != null

    /** null when no address is set. Long-poll reads need a longer timeout than the default. */
    fun api(ctx: Context, readTimeoutMs: Int = 35_000): LukeApi? {
        val base = settings(ctx).baseUrl
        if (base.isBlank()) return null
        val t = tokens(ctx)
        return runCatching { LukeApi(base, { t.get() }, HttpTransport(readTimeoutMs)) }.getOrNull()
    }
}
