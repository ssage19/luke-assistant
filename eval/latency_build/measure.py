"""Where the time goes between the end of his speech and the first sound of Luke's reply, measured offline on this PC.

Nothing here reaches Claude, the running Luke, the microphone or the user's projects: the speech is a stock Piper voice
(en_GB-alan-medium), the board and the open sessions are made-up stand-ins (Heron Yard, Kestrel Forge, Wren Mill), and
the model is the recorded first-word figures of eval/latency_build/first_word.json (real Sonnet, 2026-12-18).

    interface\\server-venv\\Scripts\\python.exe measure.py [--label before|after] [--runs 5]

Writes latency_<label>.json beside this file and prints one line per step (milliseconds, median of the runs).
Steps:
  stt_cold / stt_warm     luke_hear.transcribe on a 2.6 s clip (Parakeet), first call and later ones
  stt_names_rebuild       the favoured-names list rebuilt on the utterance path (every 300 s)
  brain_context           luke_brain.context(said=...) as /brain/context makes it (stand-in board)
  speak_first_piece       /speak's synth_wav for the first sentence (Piper and Kokoro), as the page asks for it
  speak_whole_reply       the same reply made in one piece (what the first sound would wait for without pieces)
  claude_after_stop       the turn right after he was spoken over: was a Claude process waiting? (luke_claude, stand-in)
"""
import argparse
import io
import json
import statistics
import sys
import time
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
IFACE = next(p for p in HERE.parents if (p / "interface" / "luke_server.py").exists()) / "interface"
sys.path.insert(0, str(IFACE))

ap = argparse.ArgumentParser()
ap.add_argument("--label", default="now")
ap.add_argument("--runs", type=int, default=5)
A = ap.parse_args()

t_imp = time.time()
import luke_server as S  # noqa: E402
import luke_brain  # noqa: E402
import luke_hear  # noqa: E402
import luke_phone  # noqa: E402
print(f"(server module imported in {time.time() - t_imp:.1f} s)")

np = S.np
OUT = {}


def ms(f, runs=A.runs):
    xs = []
    for _ in range(runs):
        t = time.perf_counter()
        f()
        xs.append((time.perf_counter() - t) * 1000)
    return xs


def note(name, xs, extra=""):
    OUT[name] = {"median_ms": round(statistics.median(xs)), "runs_ms": [round(x) for x in xs]}
    print(f"{name:24s} {statistics.median(xs):8.0f} ms   {extra}")


# ---------------------------------------------------------------- stand-ins: no real board, sessions or projects
ROWS = [{"name": "Heron Yard", "state": "running", "age_s": 40, "purpose": "a scratch web page", "standing": "tests pass"},
        {"name": "Kestrel Forge", "state": "done", "age_s": 900, "questions": ["Shall I push the branch?"]},
        {"name": "Wren Mill", "state": "stalled", "age_s": 3000}]
luke_phone._board_raw = lambda *a, **k: ROWS
luke_phone._channels = lambda *a, **k: []
luke_phone._reach = lambda p, live: ("open", "")
S.list_projects = lambda *a, **k: [{"name": r["name"], "age_s": r["age_s"]} for r in ROWS]
luke_brain.aliases = lambda: {"the forge": "Kestrel Forge"}

# ---------------------------------------------------------------- a clip in a stock voice, as the page would send it
SAID = "Luke, what is Heron Yard doing right now?"
raw = S.synth_wav(SAID, S.DEFAULT_VOICE)
with wave.open(io.BytesIO(raw)) as w:
    sr = w.getframerate()
    x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32)
n16 = int(len(x) * 16000 / sr)
y = np.interp(np.linspace(0, len(x) - 1, n16), np.arange(len(x)), x)
y = np.concatenate([np.zeros(4800), y, np.zeros(4800)]).astype(np.int16)        # 0.3 s of quiet each side
buf = io.BytesIO()
with wave.open(buf, "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(y.tobytes())
CLIP = buf.getvalue()

# ---------------------------------------------------------------- speech to text
t = time.perf_counter(); res = luke_hear.transcribe(CLIP); cold = (time.perf_counter() - t) * 1000
note("stt_cold", [cold], f"heard: {res.get('text')!r} ({res.get('audio_s')} s of audio)")
note("stt_warm", ms(lambda: luke_hear.transcribe(CLIP)))


def names_stale():
    luke_hear._NAMES["t"] = 0.0
    luke_hear.stt_names()


note("stt_names_rebuild", ms(names_stale))


def heard_after_stale():
    luke_hear._NAMES["t"] = 0.0
    luke_hear.transcribe(CLIP)


note("stt_when_names_stale", ms(heard_after_stale), "(an utterance arriving when the names list is due)")

# ---------------------------------------------------------------- what Claude is shown (/brain/context)
note("brain_context", ms(lambda: luke_brain.context("pc", SAID)))
note("brain_context_no_said", ms(lambda: luke_brain.context("pc", "")), "(without the sounds-like check)")

# ---------------------------------------------------------------- speech out
REPLY = ("Heron Yard is running its tests right now. The last run passed, and it has not asked you anything. "
         "Kestrel Forge finished and is waiting to push its branch. Wren Mill went quiet an hour ago.")
FIRST = "Heron Yard is running its tests right now."
for voice in (S.DEFAULT_VOICE, "kokoro-george (British)"):
    if voice.startswith("kokoro") and not S.luke_voice.available():
        continue
    S.synth_wav("Ready.", voice)                                                 # loaded, as warm_voice() does
    tag = "kokoro" if voice.startswith("kokoro") else "piper"
    note(f"speak_first_piece_{tag}", ms(lambda: S.synth_wav(FIRST, voice, first=True)))
    note(f"speak_whole_reply_{tag}", ms(lambda: S.synth_wav(REPLY, voice, first=True), max(2, A.runs // 2)))

# ---------------------------------------------------------------- the turn right after he was spoken over
import luke_claude as C  # noqa: E402


class Proc:
    def __init__(self):
        self.dead, self.stdin, self.stdout = False, io.StringIO(), iter(())

    def poll(self):
        return 0 if self.dead else None

    def kill(self):
        self.dead = True


C._spawn = lambda *a, **k: Proc()
C._kill = lambda p: p.kill() if p else None
C.threading = type("T", (), {"Thread": lambda target, args=(), daemon=None, **k:            # a thread runs at once
                              type("X", (), {"start": lambda self: target(*args)})()})
C._STANDBY.clear()
holder = {}
gen = C.reply([{"role": "system", "content": "P"}, {"role": "user", "content": "hello"}], "sonnet", 100, holder)
C.stop(holder)                                                                     # he spoke over Luke before a word came
list(gen)
waiting = bool(C._STANDBY.get("proc"))
FW = {(r["model"], r["effort"], r["warm"]): r["median_s"] for r in json.loads((HERE / "first_word.json").read_text())}
first_s = FW[("sonnet", "default", True)] if waiting else FW[("sonnet", "default", False)]
OUT["claude_after_stop"] = {"process_waiting": waiting, "first_word_s_recorded": first_s}
print(f"{'claude_after_stop':24s} {first_s * 1000:8.0f} ms   (a process was {'' if waiting else 'NOT '}waiting; Sonnet first word, recorded)")

(HERE / f"latency_{A.label}.json").write_text(json.dumps(OUT, indent=1), encoding="utf-8")
print("written:", HERE / f"latency_{A.label}.json")
