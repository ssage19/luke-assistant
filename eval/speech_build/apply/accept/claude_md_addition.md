
## Acceptance check of the speech changes (2026-12-14, early morning)
A last look with a real browser (stubs first, stock voices into a fake microphone) and the running server. Scripts, logs,
screenshots and originals: `eval\speech_build\apply\accept\` (`t_accept_server.py` = hearing, speaking and cancel through the
server; `t_accept_setup.js`, `t1_prep.js`, `t1_lib.js`, `t1_final.js`, `t5a.js`, `t5b.js`, `t6.js` = the browser runs;
`t_stt_repair.py` 45 checks; `t_accept_logic.js` 23 checks) and `apply\backups\accept\`. Small fixes made here:
- **`luke_stt.py`, `_repair()`** (replaces the bare `_REPEAT.sub`). The name boost also writes over the quiet AFTER a very
  short phrase: "Luke, yes." came back as "Luke, yes. Luke Luke Luke Luke." and "Send it." as "send it to send it send it"
  (about 15 of 720 short clips, mostly with the 0.67 s lead-in and a 1.0 s tail). A run of two or more names at the END
  is dropped, and one short phrase written two to four times over (with "to" or the name between the copies) is written
  once; a single word only after his name. "Thanks, Luke.", "no, no", "send it to me" are untouched. Any error gives the
  text as the recogniser wrote it and one log line. "Luke Luke- Luke what…" is a repeat again (only a hyphen that joins a
  word, "Luke-warm", is excluded), which the builder's `t_stt.py` had started to fail on.
- **Page.** (1) After a noise he carries on and the line under the conversation goes back to what it said (`heldLine`); it
  used to keep "go ahead — I'm listening". (2) `longestRun` lets a cut-off last word match his next word ("The f" for
  "the first"): his own voice stops the moment he is paused, so its transcript often ends in half a word, and that used
  to stop him. One whole word must come first. (3) "I was still talking — go ahead" was overwritten within 40 ms and
  never seen; it now stays six seconds (`heardNote`, `noteUntil`, cleared by the next thing heard). (4) `WAKE` has
  "wook"; `BRIEF_RE` takes "breathe me" and "breeze me" (how the recogniser wrote "brief me" for 3 of 8 stock clips).
- **Known and left alone.** Anything of three words or more said over him by anyone becomes a turn for the model (never a
  message to a session, never a yes). A recording of his own sentence that goes on after he has paused (more than about
  0.7 s) is taken as a request; a real echo ends when he pauses. When that echo is a garbled fragment ("Benching", "The
  world") he falls silent and offers "carry on": 3 of 6 simulated leaks. "Luke, send it" over him was heard as "Luke said
  it" for one stock voice of six, and "go to sleep" as "got asleep" once; both then go to the model, and the open
  confirmation is dropped unsent.
