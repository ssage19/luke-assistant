"""Android CardScreens.kt (2026-12-19, second pass): the "n more waiting" row outside the cards' scroll so it is always
seen, a lower cap on the strip, and the first command with "+n more" on one row."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from patchlib import Patch  # noqa: E402

c = Patch(os.path.join(HERE, "..", "..", "android", "app", "src", "main", "java", "app", "luke", "phone", "ui", "CardScreens.kt"))
c.rep("""    Column(
        Modifier.fillMaxWidth().heightIn(max = 420.dp).verticalScroll(rememberScrollState()).padding(start = 16.dp, end = 16.dp, top = 12.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        list.take(n).forEach { c -> LiveCardView(vm, c) }
        Fold.moreLabel(list.size, open)?.let { label ->
            Box(Modifier.fillMaxWidth().heightIn(min = 48.dp).clip(GroupShape).background(C.fill2)
                .clickable(role = Role.Button) { open = !open }
                .semantics { stateDescription = if (open) "Expanded" else "Collapsed" }
                .padding(horizontal = 16.dp), contentAlignment = Alignment.CenterStart) {
                Text(label, style = T.subhead.copy(fontWeight = FontWeight.Medium), color = C.accentText)
            }
        }
    }""", """    Column(Modifier.fillMaxWidth().padding(start = 16.dp, end = 16.dp, top = 12.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        Column(Modifier.fillMaxWidth().heightIn(max = 340.dp).verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            list.take(n).forEach { c -> LiveCardView(vm, c) }
        }
        Fold.moreLabel(list.size, open)?.let { label ->
            Box(Modifier.fillMaxWidth().heightIn(min = 48.dp).clip(GroupShape).background(C.fill2)
                .clickable(role = Role.Button) { open = !open }
                .semantics { stateDescription = if (open) "Expanded" else "Collapsed" }
                .padding(horizontal = 16.dp), contentAlignment = Alignment.CenterStart) {
                Text(label, style = T.subhead.copy(fontWeight = FontWeight.Medium), color = C.accentText)
            }
        }
    }""")
c.rep("""            Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                (if (all) c.cmds else c.cmds.take(1)).forEachIndexed { i, cm -> LongLine(if (c.cmds.size > 1) "${i + 1}. $cm" else cm, T.monoSmall, C.label) }
                if (c.cmds.size > 1) Box(Modifier.heightIn(min = 48.dp).clickable(role = Role.Button) { all = !all }.padding(end = 8.dp),
                    contentAlignment = Alignment.CenterStart) {
                    Text(if (all) "Less" else "+${c.cmds.size - 1} more", style = T.footnote, color = C.accentText)
                }
            }""", """            if (all || c.cmds.size == 1) Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                c.cmds.forEachIndexed { i, cm -> LongLine(if (c.cmds.size > 1) "${i + 1}. $cm" else cm, T.monoSmall, C.label) }
                if (c.cmds.size > 1) Box(Modifier.heightIn(min = 48.dp).clickable(role = Role.Button) { all = false }, contentAlignment = Alignment.CenterStart) {
                    Text("Less", style = T.footnote, color = C.accentText)
                }
            } else Row(verticalAlignment = Alignment.CenterVertically) {
                Text(c.cmds[0], style = T.monoSmall, color = C.label, maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f))
                Box(Modifier.heightIn(min = 48.dp).clickable(role = Role.Button, onClickLabel = "Show all ${c.cmds.size} commands") { all = true }
                    .padding(start = 8.dp), contentAlignment = Alignment.Center) {
                    Text("+${c.cmds.size - 1} more", style = T.footnote, color = C.accentText)
                }
            }""")
c.save()
print("cards2")
