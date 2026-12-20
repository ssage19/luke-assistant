package app.luke.phone.ui

import android.os.Build
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.Crossfade
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.runtime.withFrameNanos
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.blur
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.BlendMode
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.CompositingStrategy
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import kotlinx.coroutines.delay
import androidx.compose.ui.graphics.drawscope.rotate
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.asAndroidPath
import androidx.compose.ui.graphics.drawscope.drawIntoCanvas
import androidx.compose.ui.graphics.nativeCanvas
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.draw.drawBehind
import androidx.compose.animation.core.VisibilityThreshold
import androidx.compose.ui.unit.dp
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.compose.currentStateAsState
import app.luke.phone.api.Project
import app.luke.phone.api.Status
import kotlinx.coroutines.isActive
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.sin

// ============================================================================ shapes

val ControlShape = RoundedCornerShape(10.dp)      // buttons, fields
val GroupShape = RoundedCornerShape(14.dp)        // grouped lists, rows
val CardShape = RoundedCornerShape(22.dp)         // cards, sheets

// ============================================================================ buttons

/**
 * FILLED: the one prominent action on a screen (accent fill, white text). TINTED: a secondary action with weight.
 * PLAIN: text only, accent. DESTRUCTIVE: red text, plain (End, Remove), always kept apart from the main action.
 */
enum class Btn { FILLED, TINTED, PLAIN, DESTRUCTIVE }

/** A button at least 48 dp tall and wide (Android's touch target, above Apple's 44). */
@Composable
fun LButton(
    text: String,
    modifier: Modifier = Modifier,
    style: Btn = Btn.TINTED,
    enabled: Boolean = true,
    icon: ImageVector? = null,
    description: String? = null,
    height: Dp = 48.dp,
    onClick: () -> Unit,
) {
    val src = remember { MutableInteractionSource() }
    val pressed by src.collectIsPressedAsState()
    val (fill, ink) = when {
        !enabled && style == Btn.FILLED -> C.fill2 to C.label3
        !enabled -> (if (style == Btn.TINTED) C.fill2 else Color.Transparent) to C.label3
        style == Btn.FILLED -> C.accentFill to Color.White
        style == Btn.TINTED -> C.tint to C.accentText
        style == Btn.DESTRUCTIVE -> Color.Transparent to C.redText
        else -> Color.Transparent to C.accentText
    }
    val alpha = if (pressed) .6f else 1f
    Row(
        modifier
            .defaultMinSize(minHeight = maxOf(height, 48.dp), minWidth = 48.dp)
            .clip(ControlShape)
            .background(fill, ControlShape)
            .clickable(src, null, enabled = enabled, role = Role.Button, onClick = onClick)
            .then(if (description != null) Modifier.semantics { contentDescription = description } else Modifier)
            .graphicsLayer { this.alpha = alpha }
            .padding(horizontal = if (style == Btn.PLAIN || style == Btn.DESTRUCTIVE) 10.dp else 18.dp, vertical = 10.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp, Alignment.CenterHorizontally),
    ) {
        if (icon != null) Icon(icon, null, tint = ink, modifier = Modifier.size(20.dp))
        Text(text, style = if (style == Btn.PLAIN) T.body else T.button, color = ink, textAlign = TextAlign.Center)
    }
}

/** An icon-only control, only where space forces it; it always carries an accessible name. */
@Composable
fun LIconButton(icon: ImageVector, description: String, modifier: Modifier = Modifier, tint: Color = C.accentText,
                fill: Color = Color.Transparent, enabled: Boolean = true, size: Dp = 48.dp, onClick: () -> Unit) {
    Box(
        modifier.size(size).clip(CircleShape).background(if (enabled) fill else C.fill2, CircleShape)
            .clickable(enabled = enabled, role = Role.Button, onClick = onClick)
            .semantics { contentDescription = description },
        contentAlignment = Alignment.Center,
    ) { Icon(icon, null, tint = if (enabled) tint else C.label3, modifier = Modifier.size(22.dp)) }
}

/**
 * An icon that changes with state cross-fades with a slight blur and scale (0.18 s), never a hard swap.
 * Blur needs API 31; below it the cross-fade is plain. Off under reduced motion.
 */
@Composable
fun IconSwap(icon: ImageVector, tint: Color, modifier: Modifier = Modifier, size: Dp = 22.dp) {
    if (Motion.reduced) { Icon(icon, null, tint = tint, modifier = modifier.size(size)); return }
    Crossfade(icon, modifier, animationSpec = tween(Motion.ICON), label = "icon") { ic ->
        val shown = remember { Animatable(0f) }
        LaunchedEffect(Unit) { shown.animateTo(1f, tween(Motion.ICON)) }
        val k = shown.value
        Icon(ic, null, tint = tint, modifier = Modifier.size(size)
            .graphicsLayer { val s = 0.85f + 0.15f * k; scaleX = s; scaleY = s }
            .then(if (Build.VERSION.SDK_INT >= 31 && k < 1f) Modifier.blur(((1f - k) * 3f).dp) else Modifier))
    }
}

// ============================================================================ text field

/** A field in the system fill, radius 10, at least 48 dp; the accent ring while focused. */
@Composable
fun LField(
    value: String,
    onChange: (String) -> Unit,
    placeholder: String,
    modifier: Modifier = Modifier,
    style: TextStyle = T.body,
    singleLine: Boolean = false,
    minLines: Int = 1,
    keyboard: KeyboardOptions = KeyboardOptions.Default,
    actions: KeyboardActions = KeyboardActions.Default,
    enabled: Boolean = true,
    error: Boolean = false,
    description: String = placeholder,
    onFocus: (Boolean) -> Unit = {},
    label: String? = null,          // (2026-12-19) a floating label in place of the placeholder (motion 7)
) {
    var focused by remember { mutableStateOf(false) }
    BasicTextField(
        value = value,
        onValueChange = onChange,
        enabled = enabled,
        singleLine = singleLine,
        minLines = minLines,
        maxLines = if (singleLine) 1 else 6,
        textStyle = style.copy(color = if (enabled) C.label else C.label2),
        cursorBrush = SolidColor(C.accent),
        keyboardOptions = keyboard,
        keyboardActions = actions,
        modifier = modifier.onFocusChanged { focused = it.isFocused; onFocus(it.isFocused) }.semantics { contentDescription = description },
        decorationBox = { inner ->
            Box(
                Modifier.fillMaxWidth().defaultMinSize(minHeight = 48.dp).clip(ControlShape).background(C.fill2, ControlShape)
                    .then(if (error) Modifier.border(1.5.dp, C.red, ControlShape) else if (focused) Modifier.border(2.dp, C.core, ControlShape) else Modifier),
            ) {
                if (label != null) Box(Modifier.align(Alignment.TopStart).padding(start = 14.dp, top = 16.dp).clearAndSetSemantics { }) {
                    FloatingLabel(label, up = focused || value.isNotEmpty(),
                        color = if (focused) C.coreText else if (value.isEmpty()) C.placeholder else C.label2)
                }
                Box(
                    Modifier.fillMaxWidth().defaultMinSize(minHeight = if (label != null) 56.dp else 48.dp)
                        .padding(start = 14.dp, end = 14.dp, top = if (label != null) 26.dp else 12.dp, bottom = if (label != null) 8.dp else 12.dp),
                    contentAlignment = if (minLines > 1 || label != null) Alignment.TopStart else Alignment.CenterStart,
                ) {
                    if (value.isEmpty() && label == null) Text(placeholder, style = style, color = C.placeholder, modifier = Modifier.clearAndSetSemantics { })
                    inner()
                }
            }
        },
    )
}

// ============================================================================ grouped lists

/** A section title for a phone screen (Title 3), with a short footnote on the right. */
@Composable
fun SectionTitle(title: String, right: String = "", rightColor: Color = C.label2, modifier: Modifier = Modifier) {
    Row(modifier.fillMaxWidth().padding(start = 4.dp, end = 4.dp, top = 8.dp, bottom = 2.dp).semantics(mergeDescendants = true) { heading() },
        verticalAlignment = Alignment.Bottom) {
        Text(title, style = T.title3, color = C.label, modifier = Modifier.weight(1f))
        if (right.isNotEmpty()) Text(right, style = T.footnote, color = rightColor, textAlign = TextAlign.End)
    }
}

/** An inset grouped list: a sentence-case header above, a footnote below, rows separated by hairlines. */
@Composable
fun Group(header: String = "", footer: String = "", modifier: Modifier = Modifier, content: @Composable ColumnScope.() -> Unit) {
    Column(modifier.fillMaxWidth()) {
        if (header.isNotEmpty()) Text(header, style = T.footnote, color = C.label2,
            modifier = Modifier.padding(start = 16.dp, end = 16.dp, bottom = 6.dp).semantics { heading() })
        Column(Modifier.fillMaxWidth().clip(GroupShape).background(C.cell, GroupShape), content = content)
        if (footer.isNotEmpty()) Text(footer, style = T.footnote, color = C.label2, modifier = Modifier.padding(start = 16.dp, end = 16.dp, top = 6.dp))
    }
}

/** The hairline between rows of a group, inset from the leading edge. */
@Composable
fun Hairline(inset: Dp = 16.dp) {
    Box(Modifier.fillMaxWidth().padding(start = inset).height(0.5.dp).background(C.separator))
}

/** A row in a group: at least 48 dp, 16 dp sides. */
@Composable
fun GroupRow(modifier: Modifier = Modifier, content: @Composable ColumnScope.() -> Unit) {
    Column(modifier.fillMaxWidth().defaultMinSize(minHeight = 48.dp).padding(horizontal = 16.dp, vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(6.dp), content = content)
}

/** A card (radius 22) on the grouped background; an optional wash of a status colour for things that need you. */
@Composable
fun LCard(modifier: Modifier = Modifier, wash: Color? = null, content: @Composable ColumnScope.() -> Unit) {
    Column(
        modifier.fillMaxWidth().clip(CardShape).background(C.cell, CardShape)
            .then(if (wash != null) Modifier.background(C.wash(wash), CardShape) else Modifier)
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp), content = content,
    )
}

// ============================================================================ switch

/** An on/off switch drawn the system way (green when on). The whole row toggles; the switch is its picture. */
@Composable
fun LSwitch(on: Boolean, enabled: Boolean = true) {
    val x by animateFloatAsState(if (on) 1f else 0f, tween(if (Motion.reduced) 0 else 250, easing = FastOutSlowInEasing), label = "switch")
    Box(Modifier.width(51.dp).height(31.dp).clip(CircleShape)
        .background(if (on) (if (enabled) C.green else C.green.copy(alpha = .4f)) else C.switchOff, CircleShape)
        .clearAndSetSemantics { }) {
        Box(Modifier.offset(x = 2.dp + 20.dp * x, y = 2.dp).size(27.dp).clip(CircleShape).background(Color.White, CircleShape)
            .border(0.5.dp, Color.Black.copy(alpha = .06f), CircleShape))
    }
}

/** A settings row that toggles as a whole: title, an optional footnote that says what it does, the switch. Applies at once. */
@Composable
fun SwitchRow(title: String, on: Boolean, footnote: String = "", enabled: Boolean = true, onChange: (Boolean) -> Unit) {
    var flips by remember { mutableStateOf(0) }
    Row(
        Modifier.fillMaxWidth().defaultMinSize(minHeight = 52.dp)
            .toggleable(value = on, enabled = enabled, role = Role.Switch, onValueChange = { flips++; onChange(it) })
            .semantics { stateDescription = if (on) "On" else "Off" }
            .padding(horizontal = 16.dp, vertical = 10.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Text(title, style = T.body, color = if (enabled) C.label else C.label2)
            if (footnote.isNotEmpty()) Text(footnote, style = T.footnote, color = C.label2)
        }
        Spacer(Modifier.width(12.dp))
        Box(Modifier.pulse(flips)) { LSwitch(on, enabled) }
    }
}

/** Two to five equal choices: a segmented control. */
@Composable
fun Segmented(options: List<Pair<String, String>>, selected: String, onSelect: (String) -> Unit, modifier: Modifier = Modifier) {
    Row(modifier.fillMaxWidth().clip(ControlShape).background(C.fill2, ControlShape).padding(2.dp),
        horizontalArrangement = Arrangement.spacedBy(2.dp)) {
        options.forEach { (key, text) ->
            val lit = key == selected
            Box(
                Modifier.weight(1f).height(44.dp).clip(RoundedCornerShape(8.dp))
                    .background(if (lit) (if (C.dark) Color(0xFF636366) else Color.White) else Color.Transparent, RoundedCornerShape(8.dp))
                    .clickable(role = Role.RadioButton) { onSelect(key) }
                    .semantics { stateDescription = if (lit) "Selected" else "Not selected" },
                contentAlignment = Alignment.Center,
            ) { Text(text, style = T.subhead.copy(fontWeight = if (lit) androidx.compose.ui.text.font.FontWeight.SemiBold else null), color = C.label) }
        }
    }
}

// ============================================================================ status

fun Status.word(): String = when (this) {
    Status.PERMISSION -> "Permission"
    Status.NEEDS_YOU -> "Needs you"
    Status.STALLED -> "Stalled"
    Status.RUNNING -> "Running"
    Status.DONE -> "Done"
    Status.QUIET -> "Quiet"
}

/** The dot colour of a status. */
fun Status.color(): Color = when (this) {
    Status.PERMISSION, Status.NEEDS_YOU -> C.orange
    Status.RUNNING -> C.green
    Status.STALLED -> C.red
    Status.DONE, Status.QUIET -> C.label2
}

/** The colour of a status word (the darker variants in light, for 4.5:1). */
fun Status.textColor(): Color = when (this) {
    Status.PERMISSION, Status.NEEDS_YOU -> C.orangeText
    Status.RUNNING -> C.greenText
    Status.STALLED -> C.redText
    Status.DONE, Status.QUIET -> C.label2
}

val Status.hot: Boolean get() = this == Status.NEEDS_YOU || this == Status.PERMISSION

@Composable
fun Dot(color: Color, size: Dp = 8.dp) {
    Box(Modifier.size(size).clip(CircleShape).background(color, CircleShape).clearAndSetSemantics { })
}

/** A dot and a word: colour never carries the meaning alone. */
@Composable
fun StatusWord(word: String, dot: Color, text: Color, modifier: Modifier = Modifier) {
    Row(modifier, verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
        Dot(dot); Text(word, style = T.caption, color = text)
    }
}

@Composable
fun StatusTag(p: Project) = StatusWord(p.status.word(), p.status.color(), p.status.textColor())

fun clock(t: Double): String = if (t <= 0) "" else SimpleDateFormat("h:mm a", Locale.US).format(Date((t * 1000).toLong()))

fun ago(s: Long): String = when {
    s < 60 -> "${s}s ago"
    s < 3600 -> "${s / 60}m ago"
    s < 86400 -> "${s / 3600}h ago"
    else -> "${s / 86400}d ago"
}

@Composable
fun Note(text: String, color: Color = C.label2, modifier: Modifier = Modifier) {
    Text(text, style = T.footnote, color = color, modifier = modifier)
}

/** The exact words that go to a session: the project's name, then the words in mono on a fill block. */
@Composable
fun ExactWords(text: String, modifier: Modifier = Modifier, description: String? = null) {
    Text(text, style = T.mono, color = C.label,
        modifier = modifier.fillMaxWidth().clip(ControlShape).background(C.fill2, ControlShape).padding(horizontal = 12.dp, vertical = 10.dp)
            .then(if (description != null) Modifier.semantics { contentDescription = description } else Modifier))
}

/** A quoted question: a thin rule in the status colour and the words in body text. */
@Composable
fun Quote(text: String, rule: Color = C.orange) {
    Row(Modifier.fillMaxWidth().height(androidx.compose.foundation.layout.IntrinsicSize.Min)) {
        Box(Modifier.width(3.dp).fillMaxHeight().clip(CircleShape).background(rule))
        Text(text, style = T.body, color = C.label, modifier = Modifier.padding(start = 10.dp).weight(1f))
    }
}

enum class Tone { NEUTRAL, GOOD, WAIT, BAD }

/** A full-width state card for empty / offline / loading moments: a heading, a line, optional actions. */
@Composable
fun StateCard(title: String, text: String, tone: Tone = Tone.NEUTRAL, actions: @Composable () -> Unit = {}) {
    val (dot, ink) = when (tone) {
        Tone.NEUTRAL -> C.label2 to C.label
        Tone.GOOD -> C.green to C.label
        Tone.WAIT -> C.orange to C.label
        Tone.BAD -> C.red to C.redText
    }
    LCard(wash = if (tone == Tone.BAD) C.red else null) {
        Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.semantics(mergeDescendants = true) { heading() }) {
            Dot(dot); Spacer(Modifier.width(8.dp)); Text(title, style = T.headline, color = ink)
        }
        Text(text, style = T.subhead, color = C.label2)
        actions()
    }
}

/** A one-line banner at the top of the content (the toast). Errors carry a word, not only red. */
@Composable
fun Banner(text: String, error: Boolean, modifier: Modifier = Modifier) {
    Row(
        modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 6.dp).clip(GroupShape)
            .background(if (error) C.wash(C.red) else C.cell, GroupShape)
            .then(if (!error) Modifier.border(0.5.dp, C.separator, GroupShape) else Modifier)
            .padding(horizontal = 14.dp, vertical = 10.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        if (error) { Text("Offline", style = T.caption, color = C.redText); Spacer(Modifier.width(10.dp)) }
        Text(text, style = T.subhead, color = C.label)
    }
}

/** Placeholder rows while a list loads (no shimmer: a list that refreshes every few seconds must stay calm). */
@Composable
fun SkeletonRows(n: Int = 3, description: String = "Loading") {
    Group(modifier = Modifier.semantics { contentDescription = description }) {
        repeat(n) { i ->
            if (i > 0) Hairline()
            Column(Modifier.fillMaxWidth().padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Box(Modifier.fillMaxWidth(.55f).height(16.dp).clip(RoundedCornerShape(4.dp)).background(C.fill2))
                Box(Modifier.fillMaxWidth(.85f).height(12.dp).clip(RoundedCornerShape(4.dp)).background(C.fill2))
            }
        }
    }
}

/** "More": what does not fit the one prominent and two plain actions of a row. */
@Composable
fun MoreMenu(items: List<Pair<String, () -> Unit>>, description: String = "More actions") {
    if (items.isEmpty()) return
    var open by remember { mutableStateOf(false) }
    Box {
        LButton("More", style = Btn.PLAIN, icon = Lucide.ellipsis, description = description) { open = true }
        DropdownMenu(open, onDismissRequest = { open = false }, containerColor = C.cell) {
            items.forEach { (t, act) ->
                DropdownMenuItem(text = { Text(t, style = T.body, color = if (t.startsWith("End")) C.redText else C.label) },
                    onClick = { open = false; act() })
            }
        }
    }
}

// ============================================================================ motion

/**
 * One short pulse (1 -> 1.04 -> 1, 0.2 s) each time [key] changes after the first composition: for occasional
 * confirmations only (a prompt answered, a switch flipped), never for things that happen every few seconds.
 */
@Composable
fun Modifier.pulse(key: Any?): Modifier {
    val s = remember { Animatable(1f) }
    var first by remember { mutableStateOf(true) }
    LaunchedEffect(key) {
        if (first) { first = false; return@LaunchedEffect }
        if (Motion.reduced) return@LaunchedEffect
        s.animateTo(1.04f, tween(Motion.PULSE / 2)); s.animateTo(1f, tween(Motion.PULSE / 2))
    }
    return this.graphicsLayer { scaleX = s.value; scaleY = s.value }
}

/**
 * New content wipes in behind a soft-edged mask (0.25 s), left to right. Only when [play] (something new and
 * occasional: a question arriving, a prompt card), never for every line; nothing under reduced motion.
 */
@Composable
fun Modifier.maskReveal(play: Boolean): Modifier {
    val p = remember { Animatable(if (play && !Motion.reduced) 0f else 1f) }
    LaunchedEffect(Unit) { if (p.value < 1f) p.animateTo(1f, tween(Motion.REVEAL, easing = FastOutSlowInEasing)) }
    val f = p.value
    if (f >= 1f) return this
    return this.graphicsLayer { compositingStrategy = CompositingStrategy.Offscreen }.drawWithContent {
        drawContent()
        val edge = size.width * 0.3f
        val x = (size.width + edge) * p.value
        drawRect(Brush.horizontalGradient(0f to Color.Black, 1f to Color.Transparent, startX = x - edge, endX = x), blendMode = BlendMode.DstIn)
    }
}

/**
 * Which keys have been seen, so a reveal plays for what is new since the list first loaded, not every time a screen
 * is opened. [prime] marks a whole first load as seen; [fresh] says whether a key is new (and remembers it).
 */
object Seen {
    private val sets = HashMap<String, MutableSet<String>>()
    private val primed = HashSet<String>()
    fun prime(cat: String, keys: Collection<String>) {
        if (cat in primed) return
        primed.add(cat); sets.getOrPut(cat) { HashSet() }.addAll(keys)
    }
    fun fresh(cat: String, key: String): Boolean {
        val s = sets.getOrPut(cat) { HashSet() }
        val isNew = cat in primed && key !in s
        s.add(key); primed.add(cat)
        return isNew
    }
}

/** The rest of the screen dims while one thing needs the user (35–45 %); a tap on it calls [onTap]. */
@Composable
fun Scrim(visible: Boolean, onTap: (() -> Unit)? = null, description: String = "Dimmed. Tap to hide the card.") {
    AnimatedVisibility(visible, enter = fadeIn(tween(if (Motion.reduced) 0 else Motion.SHEET)), exit = fadeOut(tween(if (Motion.reduced) 0 else Motion.FAST))) {
        // Always takes the taps, so nothing under it can be pressed while it is up.
        Box(Modifier.fillMaxSize().background(C.scrim)
            .clickable(remember { MutableInteractionSource() }, null, onClickLabel = if (onTap != null) description else null) { onTap?.invoke() })
    }
}

/**
 * A sheet that rises from the bottom (0.35 s on the sheet curve) and leaves faster (0.25 s); instant under reduced
 * motion. [rise] is the part of its own height it travels (1 = all of it). A plain function, so it can be used inside
 * any layout scope.
 */
@Composable
fun Sheet(visible: Boolean, modifier: Modifier = Modifier, rise: Int = 1, under: Color? = null, content: @Composable () -> Unit) {
    AnimatedVisibility(
        visible, modifier,
        // (2026-12-19, motion 6) it arrives on a spring: a slight overshoot, then it settles
        enter = if (Motion.reduced) androidx.compose.animation.EnterTransition.None
            else androidx.compose.animation.slideInVertically(
                androidx.compose.animation.core.spring(dampingRatio = 0.8f, stiffness = androidx.compose.animation.core.Spring.StiffnessMediumLow,
                    visibilityThreshold = androidx.compose.ui.unit.IntOffset.VisibilityThreshold)) { it / rise } + fadeIn(tween(Motion.FAST)),
        exit = if (Motion.reduced) androidx.compose.animation.ExitTransition.None
            else androidx.compose.animation.slideOutVertically(tween(250, easing = SheetEasing)) { it / rise } + fadeOut(tween(Motion.FAST)),
    ) {
        // the sheet's own colour continues under it, so the overshoot never shows a gap at the bottom
        Box(if (under == null) Modifier else Modifier.drawBehind {
            drawRect(under, topLeft = androidx.compose.ui.geometry.Offset(0f, size.height - 1f), size = androidx.compose.ui.geometry.Size(size.width, 64.dp.toPx()))
        }) { content() }
    }
}

// ============================================================================ forgiving search

private fun norm(s: String) = s.lowercase().filter { it.isLetterOrDigit() }

private fun lev(a: String, b: String): Int {
    val d = IntArray(b.length + 1) { it }
    for (i in 1..a.length) {
        var prev = d[0]; d[0] = i
        for (j in 1..b.length) {
            val t = d[j]
            d[j] = minOf(d[j] + 1, d[j - 1] + 1, prev + if (a[i - 1] == b[j - 1]) 0 else 1)
            prev = t
        }
    }
    return d[b.length]
}

/**
 * Does [query] find [name]? Case, spaces and punctuation do not count ("heronyard" finds "Heron Yard"), and a letter or
 * two off is forgiven (one in a short query, two from six letters). Lower is better; null = no match.
 */
fun fuzzy(query: String, name: String): Int? {
    val q = norm(query); val n = norm(name)
    if (q.isEmpty()) return 0
    if (n.startsWith(q)) return 0
    if (n.contains(q)) return 1
    val allow = if (q.length >= 6) 2 else if (q.length >= 3) 1 else 0
    if (allow == 0) return null
    var best = Int.MAX_VALUE
    for (len in (q.length - allow).coerceAtLeast(1)..(q.length + allow)) {
        if (len > n.length) break
        for (i in 0..(n.length - len)) best = minOf(best, lev(q, n.substring(i, i + len)))
    }
    if (n.length < q.length - allow) return null
    return if (best <= allow) 2 + best else null
}

// ============================================================================ the voice line

/** What his voice line shows. */
enum class Sig { IDLE, THINKING, WRITING, LISTENING, SPEAKING, ERROR }

fun Sig.word(): String = when (this) {
    Sig.IDLE -> ""
    Sig.THINKING -> "Thinking"
    Sig.WRITING -> "Writing"
    Sig.LISTENING -> "Listening"
    Sig.SPEAKING -> "Speaking"
    Sig.ERROR -> "Not reachable"
}

/** The colour of the voice line in each state: its own cyan core, amber for your microphone, violet for Claude's voice. */
fun Sig.lineColor(): Color = when (this) {
    Sig.LISTENING -> C.listen
    Sig.SPEAKING -> C.purple
    Sig.ERROR -> C.red
    else -> C.core
}

/**
 * The signature, and the place the old HUD's character stays (docs/design.md): a thin band (16 dp since 2026-12-19,
 * without the old tick ruler) under the logo with a line in its own cyan core colour. Always gently alive:
 * at rest the line breathes (its strength, and in dark mode its glow, on a 3.2 s swell) with a slow, tiny ripple,
 * redrawn at no more than 10 frames a second. Thinking: a bright bump travels along it every 1.6 s. Listening: an amber
 * trace that follows the microphone, with a fainter second trace behind it. Speaking: the same in violet. Writing: a
 * small core ripple. The glow is dark mode only. It runs only while the app is in front; with animations off it holds
 * still, still coloured by state, while the state word beside it carries the meaning.
 */
@Composable
fun VoiceLine(sig: Sig, level: () -> Float, modifier: Modifier = Modifier) {
    val life by LocalLifecycleOwner.current.lifecycle.currentStateAsState()
    val visible = life.isAtLeast(Lifecycle.State.RESUMED)
    var t by remember { mutableFloatStateOf(0f) }
    var lv by remember { mutableFloatStateOf(0f) }
    val alive = visible && !Motion.reduced && sig != Sig.ERROR
    val busy = alive && sig != Sig.IDLE
    LaunchedEffect(sig, alive) {
        if (!alive) { lv = 0f; return@LaunchedEffect }
        val t0 = System.nanoTime()
        while (isActive) {
            if (busy) withFrameNanos { } else delay(100)          // at rest: at most 10 frames a second
            t = ((System.nanoTime() - t0) / 1_000_000L % 10_000_000L) / 1000f
            val target = when (sig) {
                Sig.LISTENING -> level().coerceIn(0f, 1f)
                Sig.SPEAKING -> 0.5f + 0.3f * sin(t * 6.1f) * sin(t * 2.3f)
                Sig.WRITING -> 0.22f + 0.06f * sin(t * 4.7f)
                else -> 0f
            }
            lv += (target - lv) * 0.25f
        }
    }
    val color = sig.lineColor()
    val glow = C.dark
    Canvas(modifier.clearAndSetSemantics { }) {
        val w = size.width; val h = size.height
        if (w <= 0f) return@Canvas
        // (2026-12-19) no tick ruler any more, and a thinner band: the line alone, calm, is the signature
        val mid = h / 2f
        val room = (h / 2f - 2.dp.toPx()).coerceAtLeast(2f)
        val stroke = 1.75.dp.toPx()
        val breath = 0.5f + 0.5f * sin(t * 2f * PI.toFloat() / 3.2f)           // 0..1 on a 3.2 s swell
        fun trace(phase: Float, gain: Float): Path {
            val path = Path()
            val n = 120
            val pos = -0.1f + 1.2f * ((t % 1.6f) / 1.6f)                       // the thinking bump: left to right every 1.6 s
            for (i in 0..n) {
                val f = i.toFloat() / n
                val env = sin(f * PI.toFloat())                                 // tapers to the ends: the line stays a line
                val y = when {
                    !alive -> mid
                    sig == Sig.IDLE -> mid + 0.6.dp.toPx() * env * sin(f * 18f - t * 0.8f)
                    sig == Sig.THINKING -> { val d = (f - pos) / 0.06f; mid - 0.85f * room * kotlin.math.exp(-d * d) * env }
                    else -> mid - gain * room * lv * env * sin(f * 22f + t * 9f + phase) * (0.55f + 0.45f * abs(sin(f * 7f - t * 3f + phase)))
                }
                if (i == 0) path.moveTo(0f, y) else path.lineTo(f * w, y)
            }
            return path
        }
        val two = alive && (sig == Sig.LISTENING || sig == Sig.SPEAKING)       // richer: a fainter second trace behind
        val main = trace(0f, 1f)
        val alpha = when { sig == Sig.IDLE && alive -> 0.55f + 0.35f * breath; sig == Sig.IDLE -> .55f; else -> 1f }
        val c = color.copy(alpha = alpha)
        if (glow) drawIntoCanvas { cv ->
            // a soft glow in dark mode only: breathing 3..9 dp at rest, 6 dp otherwise
            val r = if (sig == Sig.IDLE && alive) 3f + 6f * breath else 6f
            val p = android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG).apply {
                style = android.graphics.Paint.Style.STROKE; strokeWidth = stroke * 2f; strokeCap = android.graphics.Paint.Cap.ROUND
                this.color = c.copy(alpha = .6f * alpha).toArgb()
                maskFilter = android.graphics.BlurMaskFilter(r.dp.toPx(), android.graphics.BlurMaskFilter.Blur.NORMAL)
            }
            cv.nativeCanvas.drawPath(main.asAndroidPath(), p)
        }
        if (two) drawPath(trace(2.1f, 0.7f), color.copy(alpha = .4f), style = Stroke(stroke * 0.75f, cap = StrokeCap.Round, join = StrokeJoin.Round))
        drawPath(main, c, style = Stroke(stroke, cap = StrokeCap.Round, join = StrokeJoin.Round))
    }
}

/**
 * The HUD wordmark: L·U·K·E as four deep-blue tiles (a lighter edge, a cyan cap line along the top, white capitals).
 * One node for TalkBack: the heading "LUKE". The expansion of the name is left out on the phone (space).
 */
@Composable
fun Wordmark(modifier: Modifier = Modifier) {
    // The logo, coloured like the text (2026-12-19: the same mark as the PC toolbar, in place of the letter tiles).
    androidx.compose.foundation.Image(
        painter = androidx.compose.ui.res.painterResource(app.luke.phone.R.drawable.luke_mark),
        contentDescription = null,
        colorFilter = androidx.compose.ui.graphics.ColorFilter.tint(C.label),
        modifier = modifier.height(30.dp).clearAndSetSemantics { contentDescription = "LUKE"; heading() },
    )
}

// (2026-12-19) The animated core emblem that sat beside the logo, and the small core dot, were removed: one mark only.
// The voice line under the logo still shows thinking, listening and speaking by itself.
