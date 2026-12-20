package app.luke.phone.notify

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder
import androidx.core.app.NotificationCompat
import androidx.core.app.ServiceCompat
import androidx.core.content.ContextCompat
import app.luke.phone.Graph
import app.luke.phone.LukeApp
import app.luke.phone.MainActivity
import app.luke.phone.R
import app.luke.phone.api.ApiException
import app.luke.phone.widget.LukeWidget
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch

/**
 * Instant notifications without Firebase (2026-12-16): one connection to Luke kept open over Tailscale (the feed's long
 * poll), held by a foreground service so Android does not stop it. Android shows it as a small, silent "Luke connected"
 * notification. What arrives while the app is not on screen becomes a notification, with answer buttons when Luke sent
 * what is needed to answer (a prompt's options, a reply box). Switched off in Settings ("Live notifications").
 */
class LiveService : Service() {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private var loop: Job? = null

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        createChannel(this)
        val n = ongoing(this, "Connected", "Notifications arrive as they happen.")
        val type = if (Build.VERSION.SDK_INT >= 34) ServiceInfo.FOREGROUND_SERVICE_TYPE_REMOTE_MESSAGING else 0
        runCatching { ServiceCompat.startForeground(this, ONGOING_ID, n, type) }.onFailure { stopSelf(); return START_NOT_STICKY }
        if (loop?.isActive != true) loop = scope.launch { run() }
        return START_STICKY
    }

    override fun onDestroy() {
        scope.cancel()
        super.onDestroy()
    }

    private suspend fun run() {
        val ctx = applicationContext
        val s = Graph.settings(ctx)
        var backoff = 2_000L
        var lastCount = 0L
        while (scope.isActive) {
            if (!Graph.paired(ctx) || !s.live) { stopSelf(); return }
            val api = Graph.api(ctx, readTimeoutMs = 40_000) ?: run { stopSelf(); return }
            try {
                val since = s.notifiedSeq
                val f = api.feed(since, if (since == 0L) 0 else 25)
                if (since > 0) {
                    val fresh = f.items.filter { it.seq > since }
                    if (!LukeApp.visible) fresh.takeLast(6).forEach { Notifier.showFeedItem(ctx, it) }
                    if (fresh.any { it.kind == "event" || it.event == "reply" } || System.currentTimeMillis() - lastCount > 120_000) {
                        lastCount = System.currentTimeMillis()
                        runCatching { s.needCount = api.inbox().items.size; LukeWidget.updateAll(ctx) }
                    }
                }
                s.notifiedSeq = maxOf(s.notifiedSeq, f.seq)
                update(ctx, "Connected", if (s.needCount > 0) "${s.needCount} waiting for you." else "Notifications arrive as they happen.")
                backoff = 2_000L
            } catch (e: ApiException) {
                if (e.unpaired) { stopSelf(); return }
                update(ctx, "Reconnecting…", e.message)
                delay(backoff); backoff = (backoff * 2).coerceAtMost(60_000)
            } catch (e: Exception) {
                update(ctx, "Reconnecting…", "The PC can't be reached right now (asleep, off, or no Tailscale).")
                delay(backoff); backoff = (backoff * 2).coerceAtMost(60_000)
            }
        }
    }

    companion object {
        const val CHANNEL = "live"
        const val ONGOING_ID = 7001

        fun createChannel(ctx: Context) {
            val nm = ctx.getSystemService(NotificationManager::class.java)
            nm.createNotificationChannel(NotificationChannel(CHANNEL, "Connection", NotificationManager.IMPORTANCE_MIN).apply {
                description = "The small notification that keeps Luke's connection open"
                setShowBadge(false)
            })
        }

        private fun ongoing(ctx: Context, title: String, text: String): Notification {
            val open = PendingIntent.getActivity(ctx, 0, Intent(ctx, MainActivity::class.java)
                .addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP), PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
            return NotificationCompat.Builder(ctx, CHANNEL)
                .setSmallIcon(R.drawable.ic_stat_luke)
                .setContentTitle("Luke · $title")
                .setContentText(text)
                .setOngoing(true)
                .setSilent(true)
                .setShowWhen(false)
                .setPriority(NotificationCompat.PRIORITY_MIN)
                .setContentIntent(open)
                .build()
        }

        private var last = ""
        private fun update(ctx: Context, title: String, text: String) {
            if ("$title|$text" == last) return
            last = "$title|$text"
            runCatching { ctx.getSystemService(NotificationManager::class.java).notify(ONGOING_ID, ongoing(ctx, title, text)) }
        }

        /** Start (or keep) the connection when it is wanted: paired and switched on. */
        fun sync(ctx: Context) {
            val s = Graph.settings(ctx)
            val i = Intent(ctx, LiveService::class.java)
            if (Graph.paired(ctx) && s.live) runCatching { ContextCompat.startForegroundService(ctx, i) }
            else runCatching { ctx.stopService(i) }
        }
    }
}
