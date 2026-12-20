package app.luke.phone.notify

import android.content.Context
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.NetworkType
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import app.luke.phone.Graph
import app.luke.phone.api.ApiException
import app.luke.phone.push.Push
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.util.concurrent.TimeUnit

/**
 * Background check every 15 minutes (Android's minimum) for when push is not set up. With push working it does
 * nothing but keep the seen-mark in step, so nothing is shown twice.
 */
class PollWorker(ctx: Context, params: WorkerParameters) : CoroutineWorker(ctx, params) {
    override suspend fun doWork(): Result = withContext(Dispatchers.IO) {
        val ctx = applicationContext
        if (!Graph.paired(ctx)) return@withContext Result.success()
        val api = Graph.api(ctx) ?: return@withContext Result.success()
        val s = Graph.settings(ctx)
        try {
            val since = s.notifiedSeq
            val feed = api.feed(since, 0)
            val ping = inputData.getBoolean("ping", false)     // a content-free push: show what it announced
            if (since > 0 && (ping || !(Push.ready(ctx) && s.fcmToken.isNotBlank()))) {
                feed.items.filter { it.seq > since }.takeLast(5).forEach { Notifier.showFeedItem(ctx, it) }
            }
            s.notifiedSeq = maxOf(s.notifiedSeq, feed.seq)
            Result.success()
        } catch (e: ApiException) {
            Result.success()
        } catch (e: Exception) {
            Result.retry()
        }
    }

    companion object {
        private const val NAME = "luke-check"
        fun schedule(ctx: Context) {
            val req = PeriodicWorkRequestBuilder<PollWorker>(15, TimeUnit.MINUTES)
                .setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build())
                .build()
            WorkManager.getInstance(ctx).enqueueUniquePeriodicWork(NAME, ExistingPeriodicWorkPolicy.KEEP, req)
        }
        /** One check shortly after the app leaves the screen, so news in the next minute is not left for 15. */
        fun soon(ctx: Context) {
            val req = androidx.work.OneTimeWorkRequestBuilder<PollWorker>()
                .setInitialDelay(30, TimeUnit.SECONDS)
                .setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build())
                .build()
            WorkManager.getInstance(ctx).enqueueUniqueWork("$NAME-soon", androidx.work.ExistingWorkPolicy.REPLACE, req)
        }

        /** A "ping" push from Luke: fetch the feed now and show what is new (the push itself carried no text). */
        fun ping(ctx: Context) {
            val req = androidx.work.OneTimeWorkRequestBuilder<PollWorker>()
                .setInputData(androidx.work.workDataOf("ping" to true))
                .setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build())
                .build()
            WorkManager.getInstance(ctx).enqueueUniqueWork("$NAME-ping", androidx.work.ExistingWorkPolicy.APPEND_OR_REPLACE, req)
        }

        fun cancel(ctx: Context) {
            WorkManager.getInstance(ctx).cancelUniqueWork(NAME)
            WorkManager.getInstance(ctx).cancelUniqueWork("$NAME-soon")
        }
    }
}
