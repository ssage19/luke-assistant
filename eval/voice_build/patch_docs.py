"""Adds "Tune to my voice" to interface\\README.md and D:\\LUKE\\CLAUDE.md (line ends kept as each file has them)."""
from pathlib import Path


def edit(path, fn):
    p = Path(path)
    b = p.read_bytes().decode("utf-8")
    crlf = b.count("\r\n") > b.count("\n") / 2
    s = fn(b.replace("\r\n", "\n"))
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))


README_SECTION = '''### Tune to my voice (2026-12-14)

Settings → **Tune to my voice** → START. For about two minutes Luke shows a line, you read it aloud, the next one
appears: five quiet seconds for the room first, then twelve lines (short ones with his name, three with your project
names, two with numbers, two long sentences), and last one line to read while he is talking. There is nothing to press
between lines; if a line was not heard he offers AGAIN and SKIP. The ✕, "stop" or Esc ends it at any time and throws away
what was recorded so far.

- **What is measured.** How loud your voice and your room arrive, how loud the start of "Luke" is, how long you pause
  inside a sentence, what each recogniser on this PC writes for each line, and how much of Luke's own voice comes back
  through the microphone. Every setting of his listening is then replayed over the recordings to count starts cut off
  and sentences cut in two.
- **What you get.** One plain sentence per control ("Your “Luke” is quiet at the start: I'll keep more sound before
  the first word." / "…: no change."), and **the numbers** behind each if you want them. Nothing changes until you
  press **USE THESE**; **KEEP AS IS** leaves everything as it was. "restore listening defaults" under the Settings row
  puts his listening back (RESET TO DEFAULTS does too).
- **What it can change.** How loud a sound must be (0.004–0.012, default 0.008), how much sound is kept before the
  first word (0.77, 1.15 or 1.54 s), "Pause before he answers" (Quick, Patient, and the new Very patient = 1.4 s), how
  loud a sound must be to interrupt him while he talks, and the recogniser (only on a clear margin). It never makes him
  answer sooner, and it keeps more sound or lowers the bar only when the recogniser really hears more that way.
- **Your recordings stay on this PC**: in `interface\\voice_check\\<date_time>\\` (the clips, what was asked, and
  `result.json` with the transcripts and every number). They are worked out by the recognisers in Luke's own server and
  are never sent to Claude or anywhere else; nothing from the check enters the conversation. "delete my recordings" in
  the panel removes them all; at most four runs are kept.
- While it runs, hands-free listening, hold-to-talk, the talk key and speaking over him are off, and he says nothing but
  the one test passage. They come back the moment it ends or is stopped.
- It has been tried only with stock synthetic voices played into a stand-in microphone. Your own voice, your real
  microphone and Chrome's echo cancelling have not been through it yet: the first real run is yours.

'''
README_ROW = ('| `luke_tune.py`, `voice_check/` | "Tune to my voice": stores the recordings of the voice check (only here) and '
              'works out the listening settings from them. `GET /voice_check`, `POST /voice_check/start|clip|finish|delete`. |\n')


def readme(s):
    a = "## Layout of the LUKE folder\n"
    assert s.count(a) == 1 and "Tune to my voice (2026-12-14)" not in s
    s = s.replace(a, README_SECTION + a)
    b = "| `luke_say.py` | Turns text into words for the voice (numbers, units, paths, names) |\n"
    assert s.count(b) == 1
    return s.replace(b, b + README_ROW)


CLAUDE_SECTION = '''
## Tune to my voice (2026-12-14)
Tests, patches, the browser harness and its results: `eval\\voice_build\\` (`t_tune.py` 145 checks on made-up clips with
known answers; `t_cutter_js.py` + `t_cutter.js` = the port against the page's own `vadFeed` in Node, 50 of 50 streams;
`t_routes.py` 34 checks through the running server; `t_setup.js` + `t_driver.js` = the Playwright init script and driver;
`probe_softname.py`; `patch_*.py` in the order applied). Originals: `eval\\events_build\\backups\\*.before-voicecheck`;
screenshots `eval\\events_build\\shots\\tune-*.png`.
- **Page** (`ui\\index.html`, block `"Tune to my voice"`). Settings row `#tuneSet` (shown only when `CFG.tune` and the
  private voice input exist) opens the panel `#tune`. `tune.on` means the check has the microphone: `capFeed` hands every
  block to `tuneFeed` and returns, so `vadFeed` never runs (no wake word, no speaking over him), `holdStart` and `talkNow`
  return at once, and `enqueueTTS` says nothing. `tuneRestore()` ends that and every way out goes through it (`tuneClose`,
  `tuneFinish`, `tuneFail`, a throw inside `tuneFeed`, going to sleep, a one-second watch for asleep/standby/a closed
  microphone). The microphone is the one `openCapture()` opens for everything else (same constraints, same worklet).
  Steps come from `GET /voice_check`: `room` (157 blocks), twelve lines, `echo` (left out when spoken replies are off).
  A line ends 1.5 s (2.0 s for the two long ones) after speech stops; speech is "above 2.2 times the room, at least
  0.0025"; fewer loud blocks than about 2.2 a word, or nothing for 9 s, gives AGAIN / SKIP. The echo step plays
  `/speak` of `ECHO_TEXT` through `actx` (not `audioEl`), marks the block where it starts, shows the line 88 blocks later
  and marks the end. Clips are raw blocks through `wavFrom()` to `POST /voice_check/clip`. Stopping deletes that run.
- **Stored settings** (all in `luke.settings`, defaults = the constants they replaced): `micBar` 0.008, `leadIn` 24,
  `talkBar` 0.03, `sttModel` `base.en`, and `endWait` gains `slow` (44 blocks, "Very patient"). `VAD.bar`, `VAD.preroll`,
  `VAD.talkBar`, `VAD.endBlocks` are getters that fall back to the default for any value not in `TUNE_OK`. Only
  `tuneApply()` (USE THESE) writes them, and only values in `TUNE_OK`; `listenDefaults()` puts `LISTEN_KEYS` back.
- **Server.** `luke_tune.py` (imports nothing that can reach a network) and the `/voice_check` routes in `luke_server.py`
  (`_local()` like every page route). Runs live in `interface\\voice_check\\<YYYY-MM-DD_HHMMSS>\\` (`NN.wav`, `meta.json`,
  `result.json`); run names are checked against `RUN_RE`, at most 20 clips of 1.4 MB, at most 4 runs kept. The analysis
  runs in one thread, uses `transcribe()` (so the favoured names and learned corrections apply, as for real speech) with
  Parakeet, `base.en` and `small.en`, and lets go of a Whisper model it loaded itself. The page is sent the sentences and
  numbers; transcripts stay in `result.json`. Nothing is written to `luke_state.json`.
- **Analysis.** `Cutter` is `vadFeed` block for block (bar, lead-in, end wait, talk bar; "he is paused" lasts until the
  utterance ends). `activity()` finds speech by level (above 1.8 times the clip's quiet and within 24 dB of its loud
  parts). Per setting (4 bars x 3 lead-ins x 3 waits): lines not heard, starts cut (3 or more speech blocks before the
  first piece), sentences cut in two (more than one piece, or 0.25 s of speech no piece holds), false turns in the room
  clip, delay. Rules: the bar and lead-in are chosen on starts and the room only (`pick_start`), the wait on sentences cut
  in two only (`pick_end`, never shorter than today's); a lower bar must be at least twice the room's loud moments; the
  bar goes up only when the room clip itself started a turn; more lead-in or a lower bar is kept only if the engine in
  use then gets fewer words wrong or keeps the name more often (`unproven` otherwise); a pause right after his name is
  not a split (the page waits nine seconds for the rest: `name_alone`); when sentences are still cut in two, the nearest
  lower bar that cuts fewer is taken (`pick_dips`); the engine changes only on 5 words and 8 points with the name kept
  as often and under 1.5 s a line; the talk bar rises to the first value his own voice does not trip.
- **Seen in the browser** (stock voice Ryan into a stand-in microphone, real recognisers): ordinary voice: nothing to
  change. Name turned down to 0.006 with 0.7 s after it: lead-in 24 to 48 only (starts cut 8 of 12 to 2 of 12, and the
  recogniser got fewer words wrong with it). Quiet voice (0.010) with fan noise, 1 s pauses and his voice coming back at 0.02: bar 0.006, Very patient
  (sentences cut in two 7 of 12 to 0), talk bar 0.045. KEEP AS IS left `luke.settings` byte for byte; USE THESE wrote the
  values; the restore control put the defaults back. Stopped at line 5 with hands-free on: the key and the talk key did
  nothing during the run, no `/transcribe` and no chat call were made, the run folder was deleted, and afterwards
  "Luke, what time is it?" and a held key both produced a turn. Every request went to 127.0.0.1:8750; the only binary
  posts were `/voice_check/clip`.
- **Lessons.** A separate "Luke." clip from Piper is not heard as the name by any engine, even at full level; a soft name
  has to be made by turning down the start of the whole sentence. A name much softer than the rest was not recovered by a
  longer lead-in (Parakeet wrote "Though it asleep" for "Luke, go to sleep", worse than "Go to sleep" as cut today), which
  is why a longer lead-in has to be borne out by the transcript. A long quiet stretch is learned as the room, after which
  the rest of a quiet sentence is not picked up at all. `sed -i` in Git Bash rewrites CRLF files as LF (`crlf.py` undoes it).
- **Not tested.** The user's own voice; a real microphone; Chrome's echo cancellation, noise suppression and gain (the
  stand-in stream has none, and "his voice coming back" was a copy mixed in by the test); the browser speech engine during
  a check; a check interrupted by the window closing. The line detector's limits on a real quiet talker in a loud room.
'''


def claude(s):
    assert "## Tune to my voice (2026-12-14)" not in s
    s = s.rstrip("\n") + "\n" + CLAUDE_SECTION
    a = "  `luke_files.py`, `luke_desktop.py`, `luke_app.pyw`, `channel\\` (messages into Claude Code sessions), `system_prompt.md`."
    if s.count(a) == 1:
        s = s.replace(a, a + "\n  `luke_tune.py` + `voice_check\\` (\"Tune to my voice\": the user's recordings, never to leave this PC).")
    return s


def edit_raw(path, section):
    """For a file with mixed line ends: nothing that is there is touched; what is added gets CRLF."""
    p = Path(path)
    b = p.read_bytes().decode("utf-8")
    a = "`channel\\` (messages into Claude Code sessions), `system_prompt.md`."
    assert b.count(a) == 1 and "## Tune to my voice (2026-12-14)" not in b
    b = b.replace(a, a + "\r\n  `luke_tune.py` + `voice_check\\` (\"Tune to my voice\": the user's recordings, never to leave this PC).")
    p.write_bytes((b.rstrip("\r\n") + "\r\n" + section.replace("\n", "\r\n")).encode("utf-8"))


edit(r"D:\LUKE\interface\README.md", readme)
edit_raw(r"D:\LUKE\CLAUDE.md", CLAUDE_SECTION)
print("ok")
