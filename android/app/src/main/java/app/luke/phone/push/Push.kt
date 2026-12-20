package app.luke.phone.push

import android.content.Context
import android.util.Log
import app.luke.phone.BuildConfig
import app.luke.phone.Graph
import com.google.firebase.FirebaseApp
import com.google.firebase.messaging.FirebaseMessaging
import kotlin.concurrent.thread

/**
 * Firebase is optional. Without app/google-services.json at build time BuildConfig.FCM_CONFIGURED is false, Firebase is
 * never initialised, and the app relies on its own checks (while open, and every 15 minutes in the background).
 */
@Suppress("DEPRECATION")   // getToken/deleteToken: the documented token for the HTTP v1 "token" target; the newer FID register() is not needed here
object Push {
    private const val TAG = "LukePush"

    fun configured(): Boolean = BuildConfig.FCM_CONFIGURED

    fun ready(ctx: Context): Boolean = configured() && runCatching { FirebaseApp.getApps(ctx).isNotEmpty() }.getOrDefault(false)

    fun init(ctx: Context) {
        if (!configured()) return
        runCatching { if (FirebaseApp.getApps(ctx).isEmpty()) FirebaseApp.initializeApp(ctx) }
            .onFailure { Log.w(TAG, "Firebase did not start: ${it.message}") }
    }

    /** Fetch this phone's FCM token and give it to Luke (after pairing, and whenever it changes). */
    fun register(ctx: Context) {
        if (!ready(ctx)) return
        runCatching {
            FirebaseMessaging.getInstance().token.addOnSuccessListener { t -> upload(ctx, t) }
        }.onFailure { Log.w(TAG, "no FCM token: ${it.message}") }
    }

    fun upload(ctx: Context, token: String) {
        val app = ctx.applicationContext
        Graph.settings(app).fcmToken = token
        if (!Graph.paired(app)) return
        thread(name = "fcm-token") {
            runCatching { Graph.api(app)?.fcmToken(token) }.onFailure { Log.w(TAG, "token not sent: ${it.message}") }
        }
    }

    fun unregister(ctx: Context) {
        if (!ready(ctx)) return
        runCatching { FirebaseMessaging.getInstance().deleteToken() }
    }
}
