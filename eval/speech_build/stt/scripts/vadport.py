"""The page's utterance cutter (vadFeed in interface\\ui\\index.html) and the wake listener's, in Python, block for block.

Page constants on 2026-12-13: VAD={block:512, rate:16000, startBlocks:3, endBlocks:32, preroll:12, maxBlocks:625, minVoiced:5}
"""
import numpy as np

BLOCK = 512
MS = 32.0


class PageVad:
    def __init__(self, start=3, end=32, preroll=12, max_blocks=625, min_voiced=5, abs_floor=0.012, mult=3.2,
                 barge_pre=5, his_abs=0.03, his_mult=2.2):
        self.p = dict(start=start, end=end, preroll=preroll, max=max_blocks, minv=min_voiced, abs=abs_floor, mult=mult,
                      bpre=barge_pre, habs=his_abs, hmult=his_mult)
        self.pre, self.utt, self.voiced, self.run, self.quiet, self.floor = [], None, 0, 0, 0, 0.004
        self.barge = False
        self.n = 0                      # blocks fed so far
        self.out = []                   # finished utterances
        self.held = False               # ttsHold() was called: his voice has stopped

    def feed(self, block, speaking=False, busy=False):
        """speaking: his voice is in the room (speaking||ttsBusy). busy: he is thinking. Returns an utterance dict when one ends."""
        p = self.p
        i = self.n
        self.n += 1
        rms = float(np.sqrt(np.mean(block * block)))
        his = speaking and not self.held
        base = max(p["abs"], self.floor * p["mult"])
        loud = rms > (max(p["habs"], base * p["hmult"]) if his else base)
        if not his:
            self.floor = self.floor * 0.999 + rms * 0.001 if loud else self.floor * 0.95 + rms * 0.05
        if self.utt is None:
            self.pre.append(i)
            if len(self.pre) > p["preroll"]:
                self.pre.pop(0)
            self.run = self.run + 1 if loud else 0
            if self.run >= p["start"]:
                self.barge = speaking or busy
                self.utt = self.pre[-p["bpre"]:] if self.barge else self.pre[:]
                self.pre, self.voiced, self.quiet, self.run = [], self.run, 0, 0
                if self.barge:
                    self.held = True
            return None
        self.utt.append(i)
        if loud:
            self.voiced += 1; self.quiet = 0
        else:
            self.quiet += 1
        if self.quiet >= p["end"] or len(self.utt) >= p["max"]:
            u = dict(first=self.utt[0], last=self.utt[-1], voiced=self.voiced, barge=self.barge, sent_at=i,
                     kept=self.voiced >= (8 if self.barge else p["minv"]))
            self.utt, self.voiced, self.quiet, self.barge = None, 0, 0, False
            self.out.append(u)
            return u
        return None


def run_page(x, speaking=None, busy=None, **kw):
    """Feed a whole signal. speaking/busy: None, or a function block_index -> bool."""
    v = PageVad(**kw)
    for b in range(len(x) // BLOCK):
        v.feed(x[b * BLOCK:(b + 1) * BLOCK], speaking=bool(speaking and speaking(b, v)), busy=bool(busy and busy(b, v)))
    return v.out


class WakeDetector:
    """luke_wake.Detector's cutting (START 3, END 30, PREROLL 10, MIN_VOICED 8, MAX 140 blocks), without the recogniser."""
    START, END, PREROLL, MIN_VOICED, MAX_BLOCKS = 3, 30, 10, 8, 140

    def __init__(self):
        self.floor, self.pre, self.utt = None, [], None
        self.loud = self.quiet = self.voiced = self.length = 0
        self.n, self.out = 0, []

    def feed(self, block):
        i = self.n; self.n += 1
        level = float(np.sqrt(np.mean(block * block)))
        self.floor = level if self.floor is None or level < self.floor else self.floor * 1.004 + 1e-5
        is_loud = level > max(0.012, self.floor * 2.6)
        if self.utt is None:
            self.pre.append(i)
            if len(self.pre) > self.PREROLL:
                self.pre.pop(0)
            self.loud = self.loud + 1 if is_loud else 0
            if self.loud >= self.START:
                self.utt, self.voiced, self.quiet, self.length = list(self.pre), self.loud, 0, len(self.pre)
                self.pre, self.loud = [], 0
            return
        self.length += 1
        self.utt.append(i)
        self.voiced += is_loud
        self.quiet = 0 if is_loud else self.quiet + 1
        if self.quiet >= self.END:
            self.out.append(dict(first=self.utt[0], last=self.utt[-1], voiced=self.voiced, sent_at=i,
                                 kept=self.length <= self.MAX_BLOCKS and self.voiced >= self.MIN_VOICED))
            self.utt = None
