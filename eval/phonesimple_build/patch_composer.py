"""Android Screens.kt (2026-12-19): the composer as one row (box + talk, or send when there is text), no caption."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from patchlib import Patch  # noqa: E402

p = Patch(os.path.join(HERE, "..", "..", "android", "app", "src", "main", "java", "app", "luke", "phone", "ui", "Screens.kt"))
a = p.s.index("/**\n * The sticky action bar: the message box and the talk button never scroll away.")
b = p.s.index("// ============================================================================ PROJECTS (the board)")
p.s = p.s[:a] + '''/**
 * The sticky action bar (2026-12-19): one row, the message box and one round button beside it. With nothing typed the
 * button is the talk button (hold to talk); once there is text it is the send arrow. No caption: the button's name says
 * it, and the box says what is happening while you hold it ("Listening… let go to send").
 */
@Composable
private fun Composer(vm: LukeViewModel, text: String, setText: (String) -> Unit, micGranted: Boolean, onSent: (String) -> Unit, askMic: () -> Unit) {
    val recording = vm.mic == Mic.RECORDING
    val sending = vm.mic == Mic.SENDING
    val blocked = vm.busy && !recording
    fun sendNow() { if (text.isNotBlank() && !vm.busy) { onSent(text.trim()); vm.say(text); setText("") } }
    val hint = when {
        recording && vm.tapTalk -> "Listening… tap to send"
        recording -> "Listening… let go to send"
        sending -> "Heard. Sending…"
        else -> "Message Luke"
    }
    Column(Modifier.fillMaxWidth().background(C.bg2)) {
        Box(Modifier.fillMaxWidth().height(0.5.dp).background(C.separator))
        Row(Modifier.fillMaxWidth().padding(start = 12.dp, end = 12.dp, top = 10.dp, bottom = 10.dp),
            verticalAlignment = Alignment.Bottom, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            LField(text, setText, hint, Modifier.weight(1f), description = "Message to Luke",
                keyboard = KeyboardOptions(imeAction = ImeAction.Send), actions = KeyboardActions(onSend = { sendNow() }))
            if (text.isNotBlank() && !recording) {
                LIconButton(Lucide.arrowUp, "Send to Luke", tint = Color.White, fill = C.accentFill, enabled = !vm.busy, size = 52.dp) { sendNow() }
            } else Box(
                Modifier.size(52.dp).clip(CircleShape)
                    .background(if (recording) C.red else if (blocked) C.fill else C.accentFill, CircleShape)
                    .semantics {
                        role = Role.Button
                        contentDescription = if (micGranted) "Hold to talk to Luke" else "Hold to talk to Luke (allow the microphone first)"
                        stateDescription = when { recording -> "Listening"; sending -> "Heard, sending"; blocked -> "Busy"; else -> "Ready" }
                    }
                    .pointerInput(micGranted) {
                        detectTapGestures(onPress = {
                            if (vm.tapTalk) { vm.stopTapTalk(); return@detectTapGestures }      // opened from the widget's Talk
                            if (!micGranted) { askMic(); return@detectTapGestures }   // asked only on the first hold
                            if (vm.micDown()) {
                                tryAwaitRelease()
                                vm.micUp()
                            }
                        })
                    },
                contentAlignment = Alignment.Center,
            ) { IconSwap(if (recording) Lucide.square else Lucide.mic, if (blocked) C.label2 else Color.White, size = 26.dp) }
        }
    }
}

''' + p.s[b:]
p.save()
print("composer patched")
