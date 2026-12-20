package app.luke.phone.remote

import android.app.Activity
import android.app.KeyguardManager
import android.hardware.biometrics.BiometricManager
import android.hardware.biometrics.BiometricPrompt
import android.os.Build
import android.os.CancellationSignal

/**
 * The app lock (2026-12-16): the phone can now answer prompts and send instructions into sessions on the PC, so the app
 * asks for the fingerprint (or the phone's own PIN, pattern or password) when it comes back after a few minutes.
 * Android's own prompt, no extra library. A phone with no screen lock at all cannot be asked, and is let in.
 */
object Lock {
    const val AFTER_MS = 5 * 60_000L

    fun canAsk(a: Activity): Boolean = a.getSystemService(KeyguardManager::class.java)?.isDeviceSecure == true

    /** Shows the system prompt; [ok] on success, [fail] with a short reason otherwise. API 26-27 use [legacy]. */
    fun ask(a: Activity, ok: () -> Unit, fail: (String) -> Unit, legacy: () -> Unit) {
        if (!canAsk(a)) { ok(); return }
        if (Build.VERSION.SDK_INT < 28) { legacy(); return }
        val b = BiometricPrompt.Builder(a).setTitle("Unlock Luke").setSubtitle("Your sessions on the PC can be answered from here")
        if (Build.VERSION.SDK_INT >= 30) {
            b.setAllowedAuthenticators(BiometricManager.Authenticators.BIOMETRIC_STRONG or BiometricManager.Authenticators.DEVICE_CREDENTIAL)
        } else {
            @Suppress("DEPRECATION")
            b.setDeviceCredentialAllowed(true)
        }
        b.build().authenticate(CancellationSignal(), a.mainExecutor, object : BiometricPrompt.AuthenticationCallback() {
            override fun onAuthenticationSucceeded(result: BiometricPrompt.AuthenticationResult?) = ok()
            override fun onAuthenticationError(errorCode: Int, errString: CharSequence?) = fail(errString?.toString() ?: "Not unlocked.")
        })
    }
}
