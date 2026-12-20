package app.luke.phone.notify

import android.Manifest
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.app.RemoteInput
import androidx.core.content.ContextCompat
import app.luke.phone.MainActivity
import app.luke.phone.R
import app.luke.phone.api.FeedItem
import app.luke.phone.cards.Cards
import app.luke.phone.store.Settings

/** The four channels and the one place notifications are made (push and the background check both come here). */
object Notifier {
    const val NEEDS_YOU = "needs_you"
    const val PERMISSION = "permission"
    const val FINISHED = "finished"
    const val LUKE = "luke"

    const val EXTRA_PROJECT = "luke.project_id"
    const val EXTRA_ANSWER = "luke.answer"
    const val EXTRA_ASK = "luke.ask_id"
    const val EXTRA_SESSION = "luke.session_id"
    const val EXTRA_TALK = "luke.talk"

    private const val AMBER = 0xFFFF9500.toInt()      // --orange: needs you
    private const val CYAN = 0xFF007AFF.toInt()       // --accent

    fun createChannels(ctx: Context) {
        val nm = ctx.getSystemService(NotificationManager::class.java)
        fun ch(id: String, name: String, desc: String, imp: Int) =
            NotificationChannel(id, name, imp).apply { description = desc }
        nm.createNotificationChannels(listOf(
            ch(NEEDS_YOU, "Needs you", "A project has a question for you", NotificationManager.IMPORTANCE_HIGH),
            ch(PERMISSION, "Permission waits", "A session waits for permission (allow it at the PC)", NotificationManager.IMPORTANCE_HIGH),
            ch(FINISHED, "Finished", "A project has finished", NotificationManager.IMPORTANCE_DEFAULT),
            ch(LUKE, "Luke", "Lines Luke says while you are away", NotificationManager.IMPORTANCE_LOW),
        ))
    }

    /** Kind of notification for a feed item, or null when it is not one. */
    fun kindOf(item: FeedItem): String? = when {
        item.kind == "luke" && item.event == "reply" -> FINISHED            // a session's answer, brought back
        item.kind == "luke" -> LUKE
        item.kind == "event" && (item.event == "asking" || item.event == "limit") -> NEEDS_YOU
        item.kind == "event" && item.event == "needs_you" -> NEEDS_YOU
        item.kind == "event" && item.event == "permission" -> PERMISSION
        item.kind == "event" && item.event == "finished" -> FINISHED
        else -> null
    }

    fun titleFor(kind: String, name: String): String = when (kind) {
        NEEDS_YOU -> "$name needs you"
        PERMISSION -> "$name waits for permission"
        FINISHED -> "$name has finished"
        else -> "Luke"
    }

    fun show(ctx: Context, kind: String, title: String, body: String, projectId: String, askId: String = "") {
        val settings = Settings(ctx)
        if (!settings.notify(kind)) return
        if (Build.VERSION.SDK_INT >= 33 &&
            ContextCompat.checkSelfPermission(ctx, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) return

        val id = (kind + projectId).hashCode()
        val open = PendingIntent.getActivity(ctx, id, openIntent(ctx, projectId, answer = false, askId),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
        val b = NotificationCompat.Builder(ctx, kind)
            .setSmallIcon(R.drawable.ic_stat_luke)
            .setContentTitle(title)
            .setContentText(if (kind == PERMISSION) "$body · Allow it at the PC." else body)
            .setStyle(NotificationCompat.BigTextStyle().bigText(if (kind == PERMISSION) "$body\nAllow it at the PC." else body))
            .setColor(if (kind == NEEDS_YOU || kind == PERMISSION) AMBER else CYAN)
            .setAutoCancel(true)
            .setContentIntent(open)
            .setCategory(if (kind == LUKE) NotificationCompat.CATEGORY_MESSAGE else NotificationCompat.CATEGORY_STATUS)
        if (kind == NEEDS_YOU && projectId.isNotEmpty()) {
            // "Answer" only OPENS the answer screen; nothing is ever sent from a notification.
            val ans = PendingIntent.getActivity(ctx, id + 1, openIntent(ctx, projectId, answer = true, askId),
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
            b.addAction(0, "Answer", ans)
        }
        runCatching { NotificationManagerCompat.from(ctx).notify(id, b.build()) }
    }

    fun showFeedItem(ctx: Context, item: FeedItem) {
        val kind = kindOf(item) ?: return
        if (item.event == "asking" || item.event == "limit" || item.event == "reply" || item.event == "needs_you") { showRich(ctx, kind, item); return }
        show(ctx, kind, titleFor(kind, item.name.ifBlank { "Luke" }), item.text.take(300), item.projectId, item.askId)
    }

    /**
     * A notification you can act on (2026-12-16): a session's prompt with its first options as buttons and a box for
     * your own answer; a question or a session's answer with a reply box. Every button needs the phone unlocked.
     */
    private fun showRich(ctx: Context, kind: String, item: FeedItem) {
        if (!Settings(ctx).notify(kind)) return
        if (Build.VERSION.SDK_INT >= 33 &&
            ContextCompat.checkSelfPermission(ctx, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) return
        val name = item.name.ifBlank { "Luke" }
        val nid = ("rich" + item.event + item.projectId + item.sessionId).hashCode()
        val title = when (item.event) {
            "asking" -> "$name is asking"
            "limit" -> "$name hit the usage limit"
            "reply" -> "$name answered"
            else -> "$name needs you"
        }
        val body = item.text.removePrefix("$name: ").take(600)
        val open = PendingIntent.getActivity(ctx, nid, Intent(ctx, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP
            putExtra(EXTRA_PROJECT, item.projectId)
            putExtra(EXTRA_SESSION, item.sessionId)
        }, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
        val b = NotificationCompat.Builder(ctx, kind)
            .setSmallIcon(R.drawable.ic_stat_luke)
            .setContentTitle(title)
            .setContentText(body)
            .setStyle(NotificationCompat.BigTextStyle().bigText(body))
            .setColor(if (kind == NEEDS_YOU) AMBER else CYAN)
            .setAutoCancel(true)
            .setContentIntent(open)
            .setCategory(NotificationCompat.CATEGORY_MESSAGE)
        fun base(action: String, req: Int) = Intent(ctx, ActionReceiver::class.java).setAction(action)
            .putExtra(ActionReceiver.EXTRA_NID, nid).putExtra(ActionReceiver.EXTRA_NAME, name)
            .putExtra(ActionReceiver.EXTRA_SID, item.sessionId).putExtra(ActionReceiver.EXTRA_SIG, item.sig)
            .putExtra(ActionReceiver.EXTRA_PROJECT, item.projectId).also { it.identifier = "$action:$nid:$req" }
        fun typedAction(label: String, intent: Intent, req: Int): NotificationCompat.Action {
            val pi = PendingIntent.getBroadcast(ctx, nid + req, intent, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_MUTABLE)
            return NotificationCompat.Action.Builder(0, label, pi)
                .addRemoteInput(RemoteInput.Builder(ActionReceiver.KEY_TEXT).setLabel(label).build())
                .setAuthenticationRequired(true).build()
        }
        if (item.event == "asking" && item.sessionId.isNotEmpty() && item.sig.isNotEmpty()) {
            val room = if (item.free > 0) 2 else 3
            item.options.take(room).forEachIndexed { i, o ->
                val pi = PendingIntent.getBroadcast(ctx, nid + 10 + i,
                    base(ActionReceiver.ACTION_ANSWER, 10 + i).putExtra(ActionReceiver.EXTRA_N, o.n).putExtra(ActionReceiver.EXTRA_LABEL, o.label),
                    PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
                b.addAction(NotificationCompat.Action.Builder(0, "${o.n}. ${o.label}", pi).setAuthenticationRequired(true).build())
            }
            if (item.free > 0) b.addAction(typedAction("Type an answer",
                base(ActionReceiver.ACTION_ANSWER, 20).putExtra(ActionReceiver.EXTRA_N, item.free), 20))
        } else if (item.projectId.isNotEmpty() && item.event != "limit") {
            // a yes-or-no question (2026-12-18): Yes and No, answered only while the board still asks it (ask_id)
            val q = Cards.questionOf(item.text)
            if (item.event == "needs_you" && item.askId.isNotEmpty() && Cards.isYesNo(q) && Cards.isQuestion(q)) {
                listOf("Yes." to "Yes", "No." to "No").forEachIndexed { i, (say, label) ->
                    val pi = PendingIntent.getBroadcast(ctx, nid + 40 + i,
                        base(ActionReceiver.ACTION_YESNO, 40 + i).putExtra(ActionReceiver.EXTRA_TEXT, say).putExtra(ActionReceiver.EXTRA_ASK, item.askId),
                        PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
                    b.addAction(NotificationCompat.Action.Builder(0, label, pi).setAuthenticationRequired(true).build())
                }
            }
            b.addAction(typedAction("Reply", base(ActionReceiver.ACTION_REPLY, 30), 30))
        }
        runCatching { NotificationManagerCompat.from(ctx).notify(nid, b.build()) }
    }

    private fun openIntent(ctx: Context, projectId: String, answer: Boolean, askId: String) =
        Intent(ctx, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP
            putExtra(EXTRA_PROJECT, projectId)
            putExtra(EXTRA_ANSWER, answer)
            putExtra(EXTRA_ASK, askId)
        }
}
