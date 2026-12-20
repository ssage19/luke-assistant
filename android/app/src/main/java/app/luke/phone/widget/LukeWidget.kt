package app.luke.phone.widget

import android.app.PendingIntent
import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProvider
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.os.Build
import android.widget.RemoteViews
import app.luke.phone.Graph
import app.luke.phone.MainActivity
import app.luke.phone.R
import app.luke.phone.notify.Notifier

/** Home-screen widget (2026-12-16): how many things wait for you (kept by the live connection), OPEN and TALK. */
class LukeWidget : AppWidgetProvider() {
    override fun onUpdate(ctx: Context, mgr: AppWidgetManager, ids: IntArray) = draw(ctx, mgr, ids)

    companion object {
        fun updateAll(ctx: Context) {
            val mgr = AppWidgetManager.getInstance(ctx)
            val ids = mgr.getAppWidgetIds(ComponentName(ctx, LukeWidget::class.java))
            if (ids.isNotEmpty()) draw(ctx, mgr, ids)
        }

        private fun draw(ctx: Context, mgr: AppWidgetManager, ids: IntArray) {
            val n = Graph.settings(ctx).needCount
            val v = RemoteViews(ctx.packageName, R.layout.luke_widget)
            v.setTextViewText(R.id.w_count, when (n) { 0 -> "Nothing waiting"; 1 -> "1 needs you"; else -> "$n need you" })
            // Coloured from resources, so the launcher picks the light or dark value; before API 31 from this context.
            val col = if (n > 0) R.color.orange_text else R.color.label
            if (Build.VERSION.SDK_INT >= 31) v.setColorStateList(R.id.w_count, "setTextColor", col)
            else v.setTextColor(R.id.w_count, ctx.getColor(col))
            val open = PendingIntent.getActivity(ctx, 1, Intent(ctx, MainActivity::class.java)
                .addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP), PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
            val talk = PendingIntent.getActivity(ctx, 2, Intent(ctx, MainActivity::class.java)
                .addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP).putExtra(Notifier.EXTRA_TALK, true),
                PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
            v.setOnClickPendingIntent(R.id.w_open, open)
            v.setOnClickPendingIntent(R.id.w_talk, talk)
            mgr.updateAppWidget(ids, v)
        }
    }
}
