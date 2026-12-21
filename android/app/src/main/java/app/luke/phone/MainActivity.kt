package app.luke.phone

import android.Manifest
import android.app.KeyguardManager
import android.content.Intent
import android.content.res.Configuration
import android.os.Build
import android.os.Bundle
import android.os.SystemClock
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.compose.runtime.LaunchedEffect
import androidx.lifecycle.DefaultLifecycleObserver
import androidx.lifecycle.LifecycleOwner
import app.luke.phone.notify.Notifier
import app.luke.phone.push.Push
import app.luke.phone.remote.Lock
import app.luke.phone.ui.C
import app.luke.phone.ui.LockScreen
import app.luke.phone.ui.Look
import app.luke.phone.ui.LukeRoot
import app.luke.phone.ui.LukeTheme

class MainActivity : ComponentActivity() {
    private val vm: LukeViewModel by viewModels()
    private var hiddenAt = 0L                       // SystemClock.elapsedRealtime() when the app left the screen; 0 = cold start
    private val legacyUnlock = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { r ->
        if (r.resultCode == RESULT_OK) vm.locked = false
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // Dark by default, even on a light phone; Settings > Appearance can follow the phone or choose light
        // (docs/design.md). Read from the store before the first frame, so nothing flashes in the other scheme.
        Look.mode = Graph.settings(this).appearance
        val night = (resources.configuration.uiMode and Configuration.UI_MODE_NIGHT_MASK) == Configuration.UI_MODE_NIGHT_YES
        C.dark = Look.dark(night)
        applyLook(C.dark)
        lifecycle.addObserver(object : DefaultLifecycleObserver {
            override fun onStart(owner: LifecycleOwner) {
                LukeApp.visible = true
                val away = if (hiddenAt == 0L) Long.MAX_VALUE else SystemClock.elapsedRealtime() - hiddenAt
                if (vm.lockOn && Graph.paired(this@MainActivity) && away > Lock.AFTER_MS && Lock.canAsk(this@MainActivity)) {
                    vm.locked = true
                    unlock()
                }
                vm.onForeground()
            }
            override fun onStop(owner: LifecycleOwner) {
                LukeApp.visible = false
                hiddenAt = SystemClock.elapsedRealtime()
                vm.onBackground()
            }
        })
        if (savedInstanceState == null) handle(intent)
        if (Graph.paired(this)) Push.register(this)
        setContent {
            LukeTheme {
                val dark = C.dark
                LaunchedEffect(dark) { applyLook(dark) }
                val notifyAsk = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { }
                LaunchedEffect(vm.askNotifyPermission) {
                    if (vm.askNotifyPermission && Build.VERSION.SDK_INT >= 33) notifyAsk.launch(Manifest.permission.POST_NOTIFICATIONS)
                    vm.askNotifyPermission = false
                }
                if (vm.locked) LockScreen { unlock() } else LukeRoot(vm)
            }
        }
    }

    /** Transparent system bars whose icons suit the chosen scheme, and the window behind Compose in the same colour. */
    private fun applyLook(dark: Boolean) {
        val t = android.graphics.Color.TRANSPARENT
        val bars = if (dark) SystemBarStyle.dark(t) else SystemBarStyle.light(t, t)
        enableEdgeToEdge(bars, bars)
        window.setBackgroundDrawable(android.graphics.drawable.ColorDrawable(if (dark) 0xFF1C1C1E.toInt() else 0xFFF2F2F7.toInt()))
    }

    /** The fingerprint (or the phone's own screen lock) before Luke is shown again. */
    fun unlock() {
        Lock.ask(this, ok = { vm.locked = false }, fail = { }, legacy = {
            @Suppress("DEPRECATION")
            val i = getSystemService(KeyguardManager::class.java)?.createConfirmDeviceCredentialIntent("Unlock Luke", null)
            if (i != null) legacyUnlock.launch(i) else vm.locked = false
        })
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        handle(intent)
    }

    /** A notification opens its session or project; the widget's TALK opens Luke listening. Nothing is ever sent here. */
    private fun handle(intent: Intent?) {
        intent ?: return
        // the pairing QR code on the PC (2026-12-18): luke-pair://<pc>.<tailnet>.ts.net?code=NNNNNN, opened by the camera
        intent.data?.takeIf { it.scheme == "luke-pair" }?.let { link ->
            intent.data = null
            if (!vm.pairFromLink(link.toString())) vm.toast("That pairing link isn't one I can read. Enter the address and code instead.")
            return
        }
        if (!Graph.paired(this)) return
        if (intent.getBooleanExtra(Notifier.EXTRA_TALK, false)) {
            intent.removeExtra(Notifier.EXTRA_TALK)
            vm.screen = Screen.HOME
            vm.startTapTalk()
            return
        }
        if (intent.getBooleanExtra(Notifier.EXTRA_TODAY, false)) {         // 1.3: a brief or a result
            intent.removeExtra(Notifier.EXTRA_TODAY)
            vm.openToday()
            return
        }
        intent.getStringExtra(Notifier.EXTRA_SESSION)?.takeIf { it.isNotBlank() }?.let { sid ->
            intent.removeExtra(Notifier.EXTRA_SESSION)
            vm.openSession(sid)
            return
        }
        val id = intent.getStringExtra(Notifier.EXTRA_PROJECT)?.takeIf { it.isNotBlank() } ?: return
        vm.openProject(id, intent.getBooleanExtra(Notifier.EXTRA_ANSWER, false))
        intent.removeExtra(Notifier.EXTRA_PROJECT)
    }
}
