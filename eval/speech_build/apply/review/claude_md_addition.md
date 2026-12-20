
## Review fixes to the speech changes (2026-12-14)
Two reviewers examined the speech work; this is what changed as a result. Patches, tests, logs and screenshots:
`eval\speech_build\apply\review\` (`patch_say.py`, `patch_server.py`, `patch_server2.py`, `patch_page3.py`, `patch_page4.py`;
`normaliser_review_test.py` 81 checks, `t_review_logic.js` 127 checks on the page's own functions, `t_page_logic.js` = the
builder's 85 with the expectations that changed on purpose, `t_review_server.py` through the running server).
Originals: `apply\backups\*.before-review`. Where this section and the two before it disagree, this one is current.
- **A yes said over his voice confirms nothing.** Without his name, while he is talking, a "yes" (`SEND_YES`, `START_YES`,
  `YES_RE`) never sends a message, starts a session or allows a folder, however long the utterance: he stops, the
  question stays open ("I was still talking — go ahead") and the yes has to be said in quiet or with his name. A "no"
  is taken at once. A question he raised unasked still opens no listening without his name after such an interruption
  (`mayFollow`). Reason: a television, a second person, or the end of his own question heard back ("Send that.").
  Do not loosen this; `t_review_logic.js` section 1 and the browser check cover it.
- **Sleep, a briefing, a mode and a session need his name when said over him** (`orderOverHim` no longer lists them). An
  unnamed change of mode over his voice is never carried out, whatever its length (`guarded`): it would load the local
  model. Idle, "go to sleep" that lost its first word ("goes to sleep", `TO_SLEEP_RE`, not "good night") is carried out.
- **What is said over him is judged by the words, not the loud-block count.** Three words or more that are not his own
  (`soundsLikeHim`) and lasted about half a second are a turn; two words only when they open like a question or a
  correction. One or two other words still only quieten him. A short reply (`REPLY_RE`, four words at most) to a question
  he is asking or has just asked (`askedNow`: the piece being said or the reply so far ends in "?") goes to the model as
  a new turn. Over his voice 5 loud blocks are now looked at, but under 8 only his name or such an answer is taken.
  The lead-in kept over his voice is 10 blocks (`BARGE_LEAD`); his own last words are taken off the transcript (`dropHisLead`).
- **A way back.** When a short sound that was not a request cuts him off, what he had not yet said is kept for ten
  seconds behind one control under the heard line ("▸ carry on", `keepCut`/`offerCarryOn`); a real turn clears it. Only
  what had already been streamed can be said again. "sorry" is no longer a noise: "Sorry?" stops him.
- **A request that stops mid-sentence waits** (`unfinished`: it ends on "the", "of", "that"… or is a "remember …"): 0.6 s
  more, and if he has carried on speaking the first half is held (`holdHalf`) and joined with the rest before anything is
  done (`takeHalf`; `flushHalf` when nothing follows). Covers a pause of about 1.7 s on Quick.
- **Joining after the fact** (`handleHeard`): words said within a few seconds of a request are joined to it only when they
  cannot stand alone or correct it (`STANDS_ALONE_RE`, `JOINS_RE`, `DANGLING_RE`), or when they began before he had
  started (`carried`, now only for utterances under about 6 s). "what time is my first meeting?" is sent alone.
- **Wording.** The line shown when his name was not heard is `“…” — I didn’t hear my name`; the idle line is
  `Listening for “Luke”`. Settings: "Pause before he answers" (Quick — answers sooner / Patient — waits if you pause to
  think); the blends are listed as "George and Daniel (British)" (`voiceLabel`; the stored value is unchanged).
- **`luke_say.py`.** A leading "42." is said; "1." "2." go only when the count runs on (`_list_marks`; the page does the
  same with the whole reply in view, `listMark`, because each piece reaches `/speak` alone). Clock times say only what
  is written ("6:45" → "six forty five"; a part of the day only for 13–23 or a leading zero; "10:00-11:30"; "1:02:03" is
  a duration); a ratio needs a word like ratio, score or odds before it. Minus is said ("-5°C", "3 – 1 = 2"). Money:
  "$1.5 million", "$3.5k", "$100/month", "$1". "4.2/5" and "7/10" are "out of". A range before a unit ("2-3 hrs"). "4K"
  is "four K"; "4.7k" is "four point seven k"; Ω, kΩ, nF, µF, pF, mAh, Mbps, lb; singular after "a" ("a 3.5mm jack").
  Ports and rooms in pairs ("eighty eighty"), 127.0.0.1 is "local host". One date style ("the thirteenth of December
  twenty twenty six", "December the thirteenth"), also inside a file name. "Settings > Voice" is "Settings, then Voice";
  ".env" is "dot env"; a phone number after "call" or with a leading zero is read digit by digit.
  Left as it was: "555-1234" with no such cue is still read as a range.
- **Pauses.** `SPEECH_PAUSE` has four endings: clause 0.06 s, colon 0.18, sentence 0.25, question 0.35 (`_pause_for`).
  `/speak` takes `first: true` for the first piece after silence, which keeps 0.08 s of lead-in instead of 0.02
  (`SPEECH_LEAD`). Measured: Piper Alan already leaves 0.59 s between two sentences of one piece, so `sentence_silence`
  stays 0.12. Kokoro left 0.04 s there because short sentences were made together; each sentence is now made on its own
  with `SENTENCE_GAP` 0.16 s between them (0.26 s measured). None of this has been heard by anyone.
- **Log.** A window that drops a `/speak` request no longer leaves a traceback (`QuietServer.handle_error`, and the
  handler does not try to answer a closed connection). `_REPEAT` in `luke_stt.py` keeps "Luke, Luke's server".
- Not done: replacing a note when its second half arrives after it was saved (the hold above makes that rare); resuming
  by himself after a side remark; reading a figure back by ear. Never tested: a real microphone, Chrome's echo
  cancellation with the longer lead-in, the user's own voice, real pause lengths.
