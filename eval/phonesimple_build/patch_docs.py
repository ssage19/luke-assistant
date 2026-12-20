"""CLAUDE.md (2026-12-19): the section "Simpler phone apps and the message style"."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from patchlib import Patch  # noqa: E402

p = Patch(os.path.join(HERE, "..", "..", "CLAUDE.md"))
if "## Simpler phone apps and the message style (2026-12-19)" in p.s:
    raise SystemExit("already there")
p.s = p.s.rstrip("\n") + "\n" + """
## Simpler phone apps and the message style (2026-12-19)
The user's words: "add the message style to the phone too … minimize the overall UI … I don't want an overwhelming amount
of information … I don't want multiple logos competing". Both phone clients; presentation only (no server API change; the
web app no longer reads `/phone/inbox`). Where this section and "Apple-style phone apps", "More of the HUD's character" or
"Phone apps: live cards, answers, QR pairing" disagree, this one is current. Files, scripts and git-ignored screenshots:
`eval\\phonesimple_build\\` (`shoot_web.py <label>`, `shoot_android.py <label> <dark|light> [apk]` on emulator-5590 only
against `mock_simple.py`; `patch_*.py` + `patchlib.py` = the Android edits, applied in the order parts, home, composer,
rest, fix1, fix2, cards2, contrast_android, docs; before/after screens in `shots\\web-before|after`, `shots\\android-before|after`).
- **One mark.** The animated core emblem beside the logo is gone (web `#core`/`.core`, Android `CoreEmblem` and `CoreDot`).
  The voice line under the logo is the one live element: 16 px/dp tall (was 28), no tick ruler, still breathing at rest
  and showing thinking / listening (amber) / speaking (violet).
- **Header.** Logo left; on the right only what is unusual: an "Away" chip while away mode is on, and the connection
  dot + word only when not online ("Online" stays for screen readers). Gone: "n need you" (the tab badges say it), the
  status line (provider, "About X"); the state word is screen-reader only (`#actPlate.sr`, TalkBack description).
- **Luke tab.** At most two live cards shown whole (`CARDS_SHOWN` / `Fold.CARDS_SHOWN`); the rest behind "n more
  waiting" (`#cardsMore`, aria-expanded; Android a row under the strip, outside its scroll). A card is its title and its
  actions: the status word beside the title is gone; of several commands the first is shown and the others are behind
  "+n more". The empty state is one quiet line ("Nothing said yet."). Composer: one row, the box and one 52 px round
  button: the talk button (hold to talk; no caption, "Hold to Talk" is its accessible name; the box's placeholder says
  "Listening… let go to send" while held), which becomes the send arrow once there is text.
- **The PC's message style** (`07-messages.css`, `39-reply-fold.js`, `foldQuiet`): a blue hairline between messages that
  fades at both ends (faint glow in dark); Luke's messages on a 3 px rail, `--accent` into 75 % `--core`, under a small
  uppercase blue "LUKE"; yours in an accent-tint bubble on the right, corners 18/18/6/18 ("You" for screen readers only);
  three or more quiet lines in a row fold into "n updates from your sessions · latest h:mm · Show" (`foldQuiet` in
  app.js, `Fold.quietRuns` + `QuietFold` on Android); an older Luke reply over 8 lines or 520 characters shows its first
  lines with a fade and "Show all" (`foldReplies` / `Fold.folded`); the newest never folds (unless a newer one is being
  written); one you opened stays open (`S.replyOpen`, `openReplies`), and so does an opened run (`S.qOpen`). Session views
  use the same rail ("CLAUDE") and bubble. New tokens: web `--accent-tint` (dark .2, light .1), `--away-tint`; Android
  `C.accentTint`.
- **Projects / Sessions.** One line per row: name and state; a coloured badge only for "Needs you" / "Permission" /
  "Asking you", other states a plain grey word. Purpose, standing, age and linked live in the opened row (Android rows
  no longer open by themselves when they need you). The "n projects, n need you" line and the counts beside "Work in
  progress" are gone (title "Projects"). Sessions: no inbox group (the cards and Projects show the same questions), no
  summary or folder line on rows; the summary line is in the session view, hidden while a prompt card says it; New Task
  (Android) is a plain button.
- **Settings.** On top: Appearance, Notifications, Speak Replies (a switch now, web and Android; Android's phone-voice
  choice is under More), Away Mode. Everything else under one closed "More" (web `<details id="setMore">`): which kinds
  notify, the model (read only), keep-awake / Wake PC, this phone (live notifications, battery, fingerprint lock),
  connection, Chrome Remote Desktop, unpair, version. Android's main Notifications switch sets "needs you" and
  "permission" together; the four kinds are separate under More. The web push note shows only when something is in the
  way (blocked, unsupported, iPhone not on the home screen).
- Web service-worker cache `luke-web-7`.
- **Tests.** `t_webapp_page.py` 110 (expectations changed on purpose are marked "(2026-12-19)": no core, nothing extra in
  the header when online, the Away chip, "+2 more", two cards and "n more waiting", one-line session rows, no inbox
  group, the summary in the session view, the kinds and unpairing under More; new: rail, uppercase LUKE, bubble on the
  right, hairline, a quiet run folded and opened, an older long reply folded, the newest not, an opened one kept open);
  `t_webapp.py` 128; Android `FoldTest` 4 (+ the 29 earlier: CardsTest 5, LukeApiTest 11, SendFlowTest 13); offline
  `tests\\run.py` 31 of 33 (items server: the `.claude` worktree path, as before; "web app" failed once on "ping carries
  no text" and passed 3 of 3 when re-run alone). Contrast: `contrast_phone.py` and `contrast_android.py` gained the new
  pairs (bubble text, LUKE label, the updates row, n more waiting, the Away chip; the rail as a graphic); lowest text
  4.52:1, lowest graphics 3.41 (web) / 3.14 (Android). Android's Away chip sits on white under its tint in light (4.78:1).
- **Not verified.** A physical phone (never touched), TalkBack / VoiceOver on the folds, iOS Safari, real speech
  driving the thinner line.
"""
p.save()
print("CLAUDE.md updated")
