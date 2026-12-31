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
    // 1.3 (2026-12-21)
    const val REMINDER = "reminder"
    const val BRIEF = "brief"
    const val HANDOFF = "handoff"
    const val RESULT = "result"
    val KINDS = setOf(NEEDS_YOU, PERMISSION, FINISHED, LUKE, REMINDER, BRIEF, HANDOFF, RESULT)
    const val EXTRA_TODAY = "luke.today"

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
            ch(REMINDER, "Reminders", "A reminder has come due", NotificationManager.IMPORTANCE_HIGH),
            ch(BRIEF, "Brief", "Your morning and evening brief", NotificationManager.IMPORTANCE_DEFAULT),
            ch(HANDOFF, "Hand-off", "Something from the PC to continue on this phone", NotificationManager.IMPORTANCE_DEFAULT),
            ch(RESULT, "Results", "A workbench job or a scheduled run is done", NotificationManager.IMPORTANCE_DEFAULT),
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
        item.kind == "event" && (item.event == "reminder" || item.event == "missed") -> REMINDER       // 1.3
        item.kind == "event" && item.event == "brief" -> BRIEF
        item.kind == "event" && item.event == "handoff" && item.to != "pc" -> HANDOFF
        item.kind == "event" && item.event == "result" -> RESULT
        else -> null
    }

    fun titleFor(kind: String, name: String): String = when (kind) {
        NEEDS_YOU -> "$name needs you"
        PERMISSION -> "$name waits for permission"
        FINISHED -> "$name has finished"
        REMINDER -> "Reminder"
        BRIEF -> "Your brief"
        HANDOFF -> "Continue on your phone"
        RESULT -> "$name: result ready"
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
        when (kind) {                                    // 1.3
            REMINDER -> { showReminder(ctx, item.taskId, "Reminder", item.text.ifBlank { item.line }, item.dueLabel); return }
            BRIEF, RESULT -> { showOpen(ctx, kind, titleFor(kind, item.name.ifBlank { "Luke" }), item.text, today = true); return }
            HANDOFF -> { showOpen(ctx, kind, titleFor(kind, ""), item.text, sessionId = item.sessionId, projectId = item.projectId); return }
        }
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
            val room = if (!item.whole) 0 else if (item.free > 0) 2 else 3       // 1.3.1: a command shown in part is opened, not answered here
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
            // 1.3.1: with the question it shows, so a reply typed later never answers another one; an answer brought back
            // or a finished run asks nothing, and a reply to it still goes
            b.addAction(typedAction("Reply", base(ActionReceiver.ACTION_REPLY, 30)
                .putExtra(ActionReceiver.EXTRA_ASK, if (item.event == "needs_you") item.askId else ""), 30))
        }
        runCatching { NotificationManagerCompat.from(ctx).notify(nid, b.build()) }
    }

    /** A push from Luke (FCM): each kind where it belongs. */
    fun showPush(ctx: Context, kind: String, title: String, body: String, projectId: String, askId: String, sessionId: String, taskId: String) {
        when (kind) {
            REMINDER -> showReminder(ctx, taskId, title.ifBlank { "Reminder" }, body, "")
            BRIEF, RESULT -> showOpen(ctx, kind, title, body, today = true)
            HANDOFF -> showOpen(ctx, kind, title, body, sessionId = sessionId, projectId = projectId)
            else -> show(ctx, kind, title, body, projectId, askId)
        }
    }

    private fun allowed(ctx: Context, kind: String): Boolean = Settings(ctx).notify(kind) &&
        (Build.VERSION.SDK_INT < 33 || ContextCompat.checkSelfPermission(ctx, Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED)

    /** 1.3: a brief or a result opens Today; a hand-off from the PC opens its session (or its project). */
    fun showOpen(ctx: Context, kind: String, title: String, body: String, sessionId: String = "", projectId: String = "", today: Boolean = false) {
        if (!allowed(ctx, kind)) return
        val id = (kind + sessionId + projectId).hashCode()
        val open = PendingIntent.getActivity(ctx, id, Intent(ctx, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP
            if (today) putExtra(EXTRA_TODAY, true)
            if (sessionId.isNotBlank()) putExtra(EXTRA_SESSION, sessionId) else if (projectId.isNotBlank()) putExtra(EXTRA_PROJECT, projectId)
        }, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
        val b = NotificationCompat.Builder(ctx, kind)
            .setSmallIcon(R.drawable.ic_stat_luke)
            .setContentTitle(title)
            .setContentText(body.take(300))
            .setStyle(NotificationCompat.BigTextStyle().bigText(body.take(600)))
            .setColor(CYAN)
            .setAutoCancel(true)
            .setContentIntent(open)
            .setCategory(NotificationCompat.CATEGORY_STATUS)
        runCatching { NotificationManagerCompat.from(ctx).notify(id, b.build()) }
    }

    /** 1.3: a reminder, with Done and Snooze 10 min (the phone must be unlocked; the receiver checks it is still open). */
    fun showReminder(ctx: Context, taskId: String, title: String, body: String, due: String) {
        if (!allowed(ctx, REMINDER)) return
        val nid = ("r:" + taskId.ifBlank { body }).hashCode()
        val open = PendingIntent.getActivity(ctx, nid, Intent(ctx, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP
        }, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
        val text = if (due.isNotBlank()) "$body · $due" else body
        val b = NotificationCompat.Builder(ctx, REMINDER)
            .setSmallIcon(R.drawable.ic_stat_luke)
            .setContentTitle(title)
            .setContentText(text.take(300))
            .setStyle(NotificationCompat.BigTextStyle().bigText(text.take(600)))
            .setColor(CYAN)
            .setAutoCancel(true)
            .setContentIntent(open)
            .setCategory(NotificationCompat.CATEGORY_REMINDER)
        if (taskId.isNotBlank()) listOf(ActionReceiver.ACTION_TASK_DONE to "Done", ActionReceiver.ACTION_TASK_SNOOZE to "Snooze 10 min")
            .forEachIndexed { i, (action, label) ->
                val intent = Intent(ctx, ActionReceiver::class.java).setAction(action).putExtra(ActionReceiver.EXTRA_NID, nid)
                    .putExtra(ActionReceiver.EXTRA_TASK, taskId).putExtra(ActionReceiver.EXTRA_NAME, "Reminder")
                    .also { it.identifier = "$action:$nid" }
                val pi = PendingIntent.getBroadcast(ctx, nid + 50 + i, intent, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
                b.addAction(NotificationCompat.Action.Builder(0, label, pi).setAuthenticationRequired(true).build())
            }
        runCatching { NotificationManagerCompat.from(ctx).notify(nid, b.build()) }
    }

    /** Opens Luke at a session or project: under the line that says why an answer did not go (1.3.1). */
    fun openPending(ctx: Context, nid: Int, sessionId: String, projectId: String): PendingIntent =
        PendingIntent.getActivity(ctx, nid, Intent(ctx, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP
            if (sessionId.isNotBlank()) putExtra(EXTRA_SESSION, sessionId) else putExtra(EXTRA_PROJECT, projectId)
        }, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)

    private fun openIntent(ctx: Context, projectId: String, answer: Boolean, askId: String) =
        Intent(ctx, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP
            putExtra(EXTRA_PROJECT, projectId)
            putExtra(EXTRA_ANSWER, answer)
            putExtra(EXTRA_ASK, askId)
        }
}
