"""Listens for "Luke, wake up" while Luke's window is closed.

Runs inside Luke's server. The microphone is opened only while he is asleep and background listening is switched
on; the sound is examined on this PC and never stored or sent anywhere. Only short utterances are looked at:
anything longer than a few seconds cannot be the wake phrase and is thrown away without being transcribed.
"""
import queue
import re
import threading
import time

import numpy as np

try:
    import sounddevice as sd
    IMPORT_ERROR = ""
except Exception as e:  # noqa: BLE001  (missing package, or no audio system at all)
    sd = None
    IMPORT_ERROR = str(e)

RATE, BLOCK = 16000, 512                       # 32 ms blocks, the same as the page uses
# "Luke, wake up" and what speech recognition commonly writes instead of the name. The second half must be there:
# his name alone, or "wake up" alone, does nothing.
WAKE_RE = re.compile(r"^\W*(?:(?:hey|hi|ok|okay|yo)\W+)?(?:luke|luc|luk|look|lucas|lukes|duke)\W+(?:wake\W*up|wakeup|wake)\b\W*$", re.I)
STATE = {"available": sd is not None, "listening": False, "error": IMPORT_ERROR, "last_heard": "", "checked": 0}


class Detector:
    """Cuts a stream of blocks into utterances and says whether one of them was the wake phrase."""
    START, END, PREROLL = 3, 30, 10            # ~0.1 s of sound starts an utterance, ~1 s of quiet ends it
    MIN_VOICED, MAX_BLOCKS = 8, 140            # at least ~0.25 s of sound; at most ~4.5 s in all
    GIVE_UP = 400                              # ~13 s without a pause: the room got louder, not someone speaking
    NAME_ONLY = re.compile(r"^\W*(?:(?:hey|hi|ok|okay|yo)\W+)?(?:luke|luc|luk|look|lucas|lukes|duke)\W*$", re.I)

    def __init__(self, transcribe):
        self.transcribe = transcribe           # float32 audio -> (text, worst no-speech probability, worst log-probability)
        self.floor = None                      # the room's background level
        self.pre, self.utt = [], None
        self.loud = self.quiet = self.voiced = self.length = 0
        self.too_long = False
        self.clock = 0                         # blocks seen so far (32 ms each)
        self.name_at = -10_000                 # when his name was last heard on its own

    def feed(self, block):
        """One 32 ms block of float32 audio. Returns True when "Luke, wake up" has just been said."""
        self.clock += 1
        level = float(np.sqrt(np.mean(block * block)))
        # The background level follows the quietest recent sound: it drops at once and creeps up slowly, so steady
        # noise (a fan, a hum) settles underneath the threshold instead of holding an "utterance" open for ever.
        self.floor = level if self.floor is None or level < self.floor else self.floor * 1.004 + 1e-5
        is_loud = level > max(0.012, self.floor * 2.6)
        if self.utt is None:
            self.pre.append(block)
            if len(self.pre) > self.PREROLL:
                self.pre.pop(0)
            self.loud = self.loud + 1 if is_loud else 0
            if self.loud >= self.START:
                self.utt, self.voiced, self.quiet, self.length, self.too_long = list(self.pre), self.loud, 0, len(self.pre), False
                self.pre, self.loud = [], 0
            return False
        self.length += 1
        if not self.too_long:
            self.utt.append(block)
        self.voiced += is_loud
        self.quiet = 0 if is_loud else self.quiet + 1
        if self.length > self.MAX_BLOCKS:
            self.too_long, self.utt = True, self.utt[:1]             # a sentence, not a wake phrase: forget it
        if self.length > self.GIVE_UP:
            self.utt, self.floor = None, level                       # start again from the new background level
            return False
        if self.quiet < self.END:
            return False
        utt, voiced, too_long = self.utt, self.voiced, self.too_long
        self.utt = None
        if too_long or voiced < self.MIN_VOICED:
            return False
        return self.judge(np.concatenate(utt))

    def judge(self, audio):
        STATE["checked"] += 1
        try:
            text, no_speech, logprob = self.transcribe(audio)
        except Exception as e:  # noqa: BLE001
            STATE["error"] = f"speech recognition failed: {e}"
            return False
        STATE["last_heard"] = time.strftime("%H:%M:%S")              # when, never what
        text = text.strip()
        if no_speech >= 0.5 or logprob <= -1.0:
            return False
        if WAKE_RE.match(text):
            return True
        # "Luke ...  wake up" said with a pause arrives as two pieces
        if self.NAME_ONLY.match(text):
            self.name_at = self.clock
        elif re.match(r"^\W*wake\W*up\W*$", text, re.I) and self.clock - self.name_at < 125:
            self.name_at = -10_000
            return True
        return False


def run(transcribe, should_listen, on_wake):
    """Open the microphone whenever should_listen() is true, close it when it is not, and call on_wake() on the phrase."""
    q = queue.Queue(maxsize=400)

    def callback(indata, frames, t, status):
        try:
            q.put_nowait(indata[:, 0].copy())
        except queue.Full:
            pass

    stream, det = None, None
    while True:
        try:
            want = sd is not None and should_listen()
            if want and stream is None:
                while not q.empty():
                    q.get_nowait()
                det = Detector(transcribe)
                stream = sd.InputStream(samplerate=RATE, channels=1, dtype="float32", blocksize=BLOCK, callback=callback)
                stream.start()
                STATE.update(listening=True, error="")
            elif not want and stream is not None:
                stream.stop(); stream.close()
                stream = None
                STATE["listening"] = False
            if stream is None:
                time.sleep(0.5)
                continue
            try:
                block = q.get(timeout=0.5)
            except queue.Empty:
                continue
            if det.feed(block):
                stream.stop(); stream.close()
                stream = None
                STATE["listening"] = False
                on_wake()
        except Exception as e:  # noqa: BLE001  (microphone unplugged, in exclusive use, ...)
            STATE.update(listening=False, error=str(e)[:160])
            try:
                if stream is not None:
                    stream.close()
            except Exception:  # noqa: BLE001
                pass
            stream = None
            time.sleep(10)


def start(transcribe, should_listen, on_wake):
    threading.Thread(target=run, args=(transcribe, should_listen, on_wake), daemon=True, name="luke-wake").start()
