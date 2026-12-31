package app.luke.phone.notify

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.app.RemoteInput
import app.luke.phone.Graph
import app.luke.phone.R
import app.luke.phone.api.ApiException
import app.luke.phone.cards.Answers
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch

/**
 * The buttons on a notification (2026-12-16): an option of a session's prompt ("2. Green"), an answer typed in the
 * notification ("Type something"), or a reply to a project. Each is done the way the app does it, and the notification
 * then says what happened. Android asks for the phone to be unlocked before any of these runs.
 */
class ActionReceiver : BroadcastReceiver() {
    override fun onReceive(ctx: Context, intent: Intent) {
        val pending = goAsync()
        val nid = intent.getIntExtra(EXTRA_NID, 0)
        val typed = RemoteInput.getResultsFromIntent(intent)?.getCharSequence(KEY_TEXT)?.toString()?.trim().orEmpty()
        CoroutineScope(Dispatchers.IO).launch {
            val api = Graph.api(ctx)
            val name = intent.getStringExtra(EXTRA_NAME)?.ifBlank { null } ?: "Luke"
            var posted = false           // from here on it may have arrived, whatever comes back
            var bad = false              // it did not go (or may not have): say why, and keep what was typed (1.3.1)
            val line = try {
                if (api == null) "This phone is not paired."
                else when (intent.action) {
                    ACTION_ANSWER -> {
                        val n = intent.getIntExtra(EXTRA_N, 0)
                        posted = true
                        val r = api.sessionAnswer(intent.getStringExtra(EXTRA_SID).orEmpty(), intent.getStringExtra(EXTRA_SIG).orEmpty(), n, typed)
                        "Answered: ${r.chose.ifBlank { intent.getStringExtra(EXTRA_LABEL).orEmpty() }}"
                    }
                    ACTION_YESNO -> {
                        // only while the board still asks the question this notification showed
                        val pid = intent.getStringExtra(EXTRA_PROJECT).orEmpty()
                        val ask = intent.getStringExtra(EXTRA_ASK).orEmpty()
                        val row = api.board().projects.firstOrNull { it.id == pid }
                        if (row == null || (ask.isNotEmpty() && row.askId != ask)) { bad = true; Answers.STALE }
                        else { posted = true; api.reply(pid, intent.getStringExtra(EXTRA_TEXT).orEmpty(), ask).text.ifBlank { "Sent." } }
                    }
                    ACTION_TASK_DONE, ACTION_TASK_SNOOZE -> {
                        // 1.3: only while that reminder is still open on the PC (it may have been dealt with elsewhere)
                        val tid = intent.getStringExtra(EXTRA_TASK).orEmpty()
                        val open = api.tasks().tasks.any { it.id == tid && it.state == "open" }
                        if (!open) "That reminder has already been dealt with."
                        else if (intent.action == ACTION_TASK_DONE) api.task("done", tid).text.ifBlank { "Done." }
                        else api.task("snooze", tid, minutes = 10).text.ifBlank { "Snoozed for ten minutes." }
                    }
                    ACTION_REPLY -> {
                        if (typed.isBlank()) "Nothing was typed."
                        else {
                            posted = true
                            api.reply(intent.getStringExtra(EXTRA_PROJECT).orEmpty(), typed, intent.getStringExtra(EXTRA_ASK).orEmpty()).text.ifBlank { "Sent." }
                        }
                    }
                    else -> ""
                }
            } catch (e: Exception) {
                bad = true
                if (posted) Answers.why(e, name) else (e as? ApiException)?.message ?: "Couldn't reach Luke. Open the app to try again."
            }.let { if (bad) Answers.withWords(it, typed) else it }
            if (line.isNotBlank()) {
                val b = NotificationCompat.Builder(ctx, Notifier.NEEDS_YOU)
                    .setSmallIcon(R.drawable.ic_stat_luke)
                    .setContentTitle(name)
                    .setContentText(line)
                    .setSilent(true)
                    .setAutoCancel(true)
                if (bad) b.setStyle(NotificationCompat.BigTextStyle().bigText(line))         // stays until you have seen it
                    .setContentIntent(Notifier.openPending(ctx, nid, intent.getStringExtra(EXTRA_SID).orEmpty(), intent.getStringExtra(EXTRA_PROJECT).orEmpty()))
                else b.setTimeoutAfter(15_000)
                runCatching { NotificationManagerCompat.from(ctx).notify(nid, b.build()) }
            }
            pending.finish()
        }
    }

    companion object {
        const val ACTION_ANSWER = "app.luke.phone.ANSWER"
        const val ACTION_REPLY = "app.luke.phone.REPLY"
        const val ACTION_YESNO = "app.luke.phone.YESNO"
        const val ACTION_TASK_DONE = "app.luke.phone.TASK_DONE"         // 1.3: a reminder's Done
        const val ACTION_TASK_SNOOZE = "app.luke.phone.TASK_SNOOZE"     // 1.3: a reminder's Snooze 10 min
        const val EXTRA_TASK = "luke.task"
        const val EXTRA_TEXT = "luke.say"
        const val EXTRA_ASK = "luke.ask"
        const val KEY_TEXT = "luke.text"
        const val EXTRA_NID = "luke.nid"
        const val EXTRA_SID = "luke.sid"
        const val EXTRA_SIG = "luke.sig"
        const val EXTRA_N = "luke.n"
        const val EXTRA_LABEL = "luke.label"
        const val EXTRA_PROJECT = "luke.project"
        const val EXTRA_NAME = "luke.name"
    }
}
