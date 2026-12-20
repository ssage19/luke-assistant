package app.luke.phone.ui

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.animateContentSize
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.AnimationVector2D
import androidx.compose.foundation.layout.offset
import androidx.compose.animation.core.Spring
import androidx.compose.animation.core.VectorConverter
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.animation.expandVertically
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.shrinkVertically
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.height
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.composed
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.layout.onPlaced
import androidx.compose.ui.layout.positionInParent
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextRange
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.TextFieldValue
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.round
import androidx.compose.ui.unit.sp
import app.luke.phone.cards.BadgePop
import app.luke.phone.cards.Otp
import app.luke.phone.cards.Stagger
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

// ============================================================================ motion on the phone apps (2026-12-19)
// Short (0.15-0.3 s), only when something changes, never at rest; under reduced motion (animator scale 0) every one of
// these gives the end state at once.

/** 3. accordion glide: the element's size follows its content over 0.3 s, so what is below slides instead of jumping. */
fun Modifier.glide(): Modifier = composed {
    if (Motion.reduced) this else this.animateContentSize(tween(300, easing = SheetEasing))
}

/** 3. a part that opens and closes in place: its height grows and shrinks (0.3 s) with a quick fade. */
@Composable
fun Expand(visible: Boolean, modifier: Modifier = Modifier, content: @Composable () -> Unit) {
    val r = Motion.reduced
    AnimatedVisibility(
        visible, modifier,
        enter = if (r) androidx.compose.animation.EnterTransition.None
            else expandVertically(tween(300, easing = SheetEasing), expandFrom = Alignment.Top) + fadeIn(tween(Motion.FAST)),
        exit = if (r) androidx.compose.animation.ExitTransition.None
            else shrinkVertically(tween(300, easing = SheetEasing), shrinkTowards = Alignment.Top) + fadeOut(tween(Motion.FAST)),
    ) { content() }
}

/**
 * 4. filter reflow outside a lazy list: when the element's place in its parent changes (a row moved up, a card above it
 * went), it glides from the old place to the new one (0.3 s). Used with key() so the state follows the item.
 */
private class Placed(var slot: Int) {
    var move = false
    var anim: Animatable<IntOffset, AnimationVector2D>? = null
}

/** [slot]: the item's index in its list. Only a change of index glides; a row below one that grows just follows. */
fun Modifier.animatePlacement(slot: Int): Modifier = composed {
    if (Motion.reduced) return@composed this
    val scope = androidx.compose.runtime.rememberCoroutineScope()
    var target by remember { mutableStateOf<IntOffset?>(null) }
    val h = remember { Placed(slot) }
    if (h.slot != slot) { h.slot = slot; h.move = true }
    this.onPlaced { target = it.positionInParent().round() }
        .offset {
            val t = target ?: return@offset IntOffset.Zero
            var a = h.anim
            if (a == null || (a.targetValue != t && !h.move && !a.isRunning)) { a = Animatable(t, IntOffset.VectorConverter); h.anim = a }
            if (a.targetValue != t) { h.move = false; val aa = a; scope.launch { aa.animateTo(t, tween(300, easing = SheetEasing)) } }
            a.value - t
        }
}

/**
 * 8. first appearance only: the items of [group] fade up 8 dp one after another (30 ms apart, the first eight). Items
 * composed within half a second of the group's first appearance in this run of the app take part; later ones (a poll,
 * coming back to the tab) do not.
 */
object Reveal {
    private val first = HashMap<String, Long>()
    fun active(group: String): Boolean {
        val now = System.currentTimeMillis()
        val t = first.getOrPut(group) { now }
        return now - t < 500
    }
}

fun Modifier.reveal(group: String, index: Int): Modifier = composed {
    val play = remember { !Motion.reduced && Reveal.active(group) }
    if (!play) return@composed this
    val p = remember { Animatable(0f) }
    LaunchedEffect(Unit) { delay(Stagger.delayMs(index).toLong()); p.animateTo(1f, tween(250, easing = SheetEasing)) }
    this.graphicsLayer { alpha = p.value; translationY = (1f - p.value) * 8.dp.toPx() }
}

/** 9. whether the header is compact: the Luke tab sets it while you read back up the conversation. */
object Header {
    var compact by mutableStateOf(false)
}

/** 2. a tab's count: springs in (about 1.15, then 1) when it goes up; when it goes down it just changes. */
@Composable
fun BadgePill(count: Int, modifier: Modifier = Modifier) {
    var before by remember { mutableIntStateOf(0) }
    val s = remember { Animatable(1f) }
    LaunchedEffect(count) {
        val up = BadgePop.pops(before, count)
        before = count
        if (up && !Motion.reduced) { s.snapTo(.6f); s.animateTo(1f, spring(dampingRatio = .42f, stiffness = Spring.StiffnessMediumLow)) }
        else s.snapTo(1f)
    }
    if (count <= 0) return
    Box(
        modifier.graphicsLayer { scaleX = s.value; scaleY = s.value }.heightIn(min = 18.dp).clip(CircleShape).background(C.red)
            .padding(horizontal = 5.dp), contentAlignment = Alignment.Center,
    ) { Text("$count", style = T.caption.copy(fontSize = 11.sp), color = Color.White) }
}

/** 1. the selected tab's marker: a short cyan bar at the tab bar's top edge that slides from tab to tab (0.3 s). */
@Composable
fun TabMarker(index: Int, count: Int, inset: Float) {
    val pos by animateFloatAsState(index.toFloat(), if (Motion.reduced) tween(0) else tween(300, easing = SheetEasing), label = "tab")
    val core = C.core
    Box(Modifier.fillMaxWidth().height(3.dp).drawBehind {
        if (index < 0) return@drawBehind
        val pad = inset * density
        val slot = (size.width - 2 * pad) / count
        val w = 28.dp.toPx()
        val cx = pad + slot * (pos + .5f)
        drawRoundRect(core, Offset(cx - w / 2, 0f), Size(w, size.height), CornerRadius(size.height, size.height))
    })
}

/**
 * 5. the pairing code as six boxes: a digit moves on, Backspace in an empty box goes back, a pasted or suggested code
 * (or a luke-pair:// link, through [code]) fills them all. Each box holds a zero-width space before its digit, so a
 * Backspace in an empty box can be seen (the keyboard deletes the space).
 */
private const val ZW = "​"

@Composable
fun OtpBoxes(code: String, onCode: (String) -> Unit, error: Boolean, onDone: () -> Unit, onLeave: () -> Unit) {
    val focus = remember { List(Otp.LEN) { FocusRequester() } }
    var focused by remember { mutableIntStateOf(-1) }
    val boxes = Otp.boxes(code)
    var inside by remember { mutableStateOf(false) }
    val scope = androidx.compose.runtime.rememberCoroutineScope()
    // left: when the focus leaves the six boxes altogether. Moving from one box to the next passes through "no focus"
    // for a moment, so the leave is only taken when no box has the focus 150 ms later.
    Row(Modifier.fillMaxWidth().onFocusChanged { f ->
            inside = f.hasFocus
            if (!f.hasFocus) scope.launch { delay(150); if (!inside) onLeave() }
        },
        horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        boxes.forEachIndexed { i, d ->
            val v = TextFieldValue(ZW + d, TextRange(ZW.length + d.length))
            BasicTextField(
                value = v,
                onValueChange = { nv ->
                    val t = nv.text
                    val step = when {
                        t.isEmpty() -> Otp.back(code, i, empty = d.isEmpty())          // the space went: Backspace
                        else -> {
                            var r = t.replace(ZW, "").filter(Char::isDigit)
                            if (r.length == 2 && d.isNotEmpty() && d in r) r = if (r[0].toString() == d) r.substring(1) else r.substring(0, 1)
                            when {
                                r == d -> null
                                r.isEmpty() -> Otp.back(code, i, empty = false)      // its digit was deleted
                                else -> Otp.type(code, i, r)
                            }
                        }
                    }
                    if (step != null) {
                        onCode(step.code)
                        if (step.focus != i) runCatching { focus[step.focus].requestFocus() }
                    }
                },
                singleLine = true,
                textStyle = T.mono.copy(fontSize = 24.sp, lineHeight = 30.sp, textAlign = TextAlign.Center, color = C.label),
                cursorBrush = SolidColor(C.core),
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.NumberPassword,
                    imeAction = if (i == Otp.LEN - 1) ImeAction.Done else ImeAction.Next),
                keyboardActions = KeyboardActions(onDone = { onDone() }, onNext = { runCatching { focus[(i + 1).coerceAtMost(Otp.LEN - 1)].requestFocus() } }),
                modifier = Modifier.weight(1f).focusRequester(focus[i])
                    .onFocusChanged { f -> if (f.isFocused) focused = i else if (focused == i) focused = -1 }
                    .semantics { contentDescription = Otp.label(i) + if (d.isNotEmpty()) ", $d" else "" },
                decorationBox = { inner ->
                    Box(
                        Modifier.fillMaxWidth().height(56.dp).clip(ControlShape).background(C.fill2, ControlShape)
                            .then(if (focused == i) Modifier.border(2.dp, C.core, ControlShape) else if (error && focused < 0) Modifier.border(1.5.dp, C.red, ControlShape) else Modifier),
                        contentAlignment = Alignment.Center,
                    ) { inner() }
                },
            )
        }
    }
}

/** 7. the label inside a field: large where the placeholder was, small above the words on focus or once there are words. */
@Composable
fun FloatingLabel(text: String, up: Boolean, color: Color) {
    val p by animateFloatAsState(if (up) 1f else 0f, if (Motion.reduced) tween(0) else tween(Motion.FAST, easing = SheetEasing), label = "label")
    Text(text, style = T.body, color = color, maxLines = 1,
        modifier = Modifier.graphicsLayer {
            transformOrigin = androidx.compose.ui.graphics.TransformOrigin(0f, 0f)
            val s = 1f - .24f * p
            scaleX = s; scaleY = s
            translationY = -p * 11.dp.toPx()
        })
}
