package app.luke.phone.push

import app.luke.phone.Graph
import app.luke.phone.notify.Notifier
import com.google.firebase.messaging.FirebaseMessagingService
import com.google.firebase.messaging.RemoteMessage

/** Data-only pushes from Luke (API.md section 4). Shown through the same channels and switches as everything else. */
class LukeMessagingService : FirebaseMessagingService() {
    override fun onMessageReceived(message: RemoteMessage) {
        val d = message.data
        val kind = d["kind"] ?: return
        if (kind !in Notifier.KINDS) return
        if (!Graph.paired(this)) return
        if (d["ping"] == "1") {                       // Luke's "ping" setting: no text came through Google; fetch it from Luke
            app.luke.phone.notify.PollWorker.ping(this)
            return
        }
        val s = Graph.settings(this)
        d["seq"]?.toLongOrNull()?.let { seq ->
            if (seq <= s.notifiedSeq) return          // the background check already showed it
            s.notifiedSeq = seq
        }
        // 1.3: a reminder carries its task (Done / Snooze), a hand-off its session, a brief and a result open Today
        Notifier.showPush(this, kind, d["title"] ?: Notifier.titleFor(kind, "Luke"), (d["body"] ?: "").take(300),
            d["project_id"] ?: "", d["ask_id"] ?: "", d["session_id"] ?: "", d["task_id"] ?: "")
    }

    @Deprecated("Firebase 25.1 deprecates tokens in favour of installation ids; Luke still sends to the token.")
    override fun onNewToken(token: String) {
        Push.upload(this, token)
    }
}
