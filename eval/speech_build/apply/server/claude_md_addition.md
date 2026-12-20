
## Speech changes applied on the server (2026-12-13, night)
From the two studies in `eval\speech_build\tts\STUDY_tts.json` and `eval\speech_build\stt\STUDY_stt.json`. Patch scripts,
tests, logs and originals: `eval\speech_build\apply\server\` and `eval\speech_build\apply\backups\` (pip freeze before and after).
- **`luke_say.py`** (`spoken()`): numbers, units, times, dates, paths, file names and names become words. Called once, in
  `synth_wav()` through `say_text()`, for every voice; screen text is untouched; if it is missing or raises, the text is
  spoken as written and one line is logged. Names are in its `SAY` table (LUKE, ATLAS, VRAM, Qwen, KiCad, ORRIN...; PCB,
  TRS, MIDI, GPU are deliberately absent because both engines already say them right) plus the optional
  `interface\luke_say_names.json`. Made more careful than the study's version: a path with spaces ends where the disk
  says the folder ends (`_drive_path`, `_exists`), "a/b" is read "a b" and never "a or b", A V W K k x are units only when
  attached to the number, a clock time without am/pm needs two hour digits or a word like "at". Test:
  `apply\server\normaliser_test.py` (70 checks, the disk stubbed), `normaliser_probe.py` to read odd text by eye.
- **Kokoro takes its sounds from misaki** (`luke_voice.py`; `misaki==0.9.4`, `spacy`, `num2words`, `espeakng-loader`,
  `phonemizer-fork`, `en_core_web_sm` in `server-venv`, no PyTorch; never install `misaki[en]`). sherpa-onnx 2.x skips
  any word missing from its lexicon without a sound. Text is cut into sentences of at most 280 characters, each handed
  over as `GenerationConfig.phoneme_codepoints`. misaki is loaded in a background thread at start (`prepare()`); if it
  cannot load, or fails on a text, the lexicon path is used and the log names the words that will not be said. The
  lexicon files carry six added lines (luke, what's, that's) for that case. 12 threads (`LUKE_KOKORO_THREADS`).
- **Blends**: `voice\kokoro\voices-luke.bin` (recipe in `voices-luke.json`) is the stock voices file with four unused
  places replaced; `blends_ok()` checks that byte for byte before offering "kokoro-george+daniel" and "kokoro-george+fable"
  in `/voices`. One engine serves the British stock voices and the blends.
- **Cancel**: `POST /speak` takes optional `page` (window id) and `gen`; `POST /speak_cancel {page, gen}` drops everything
  that window asked for with a lower `gen` (checked before the lock, inside it, and between Kokoro sentences; the
  sentence being made still finishes). A dropped request, or one with nothing to say, is answered 204 when it carried
  `page`; without `page` the answer is always a WAV, as before. `POST /speak_warm {voice}` loads a voice in the background.
  `/voices` has a `speech` object (normaliser, cancel, warm, pause, kokoro state). `/speak` answers carry `X-Luke-Spoken`
  (the words given to the voice, percent-encoded) and `X-Luke-Synth-Ms`.
- **Silence**: `_trim_wav()` leaves 0.02 s before the first sound and 0.06 s after a piece that ends in `, ; : -` or
  0.25 s after a sentence (`SPEECH_PAUSE`); Piper's `sentence_silence` is 0.12.
- **Hearing**: `luke_stt.py` removes a name repeated at the START of the text (`_REPEAT`; the name boost writes "Luke Luke
  Luke" over leading quiet) and runs on 4 threads. `FAVOUR` stays 2.5. A repeat at the end of the text is not covered.
- Measured through the running server (`t_server.py before|after`, five lines full of numbers and names, written back by
  Parakeet): Alan 21.6% of words wrong before, 9.8% after; Kokoro George 54.9% before, 7.8% after. Next first sentence
  behind four abandoned ones: Kokoro 3.56 s, 1.20 s with cancel (0.34 s alone); Alan 0.25 s, 0.11 s. Repeated name
  (`t_stt.py`, the study's clips): 29 of 100 and 18 of 100 at 0.6 s and 1.0 s of leading quiet, none after.
- Not done here: the page still has to send `page`/`gen`, call `/speak_cancel` and `/speak_warm`, and stop stripping
  symbols in `forSpeech`. Kokoro on the graphics card (study item 6) was not applied. Nothing was judged by ear.
