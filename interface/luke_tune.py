"""LUKE: "Tune to my voice". Measures one person's voice on recordings that never leave this PC and works out how
Luke should listen to him.

The page records a dozen read lines, five seconds of the room and one line said while Luke talks, each as raw audio from
the microphone path it really uses, and posts them to his server, which stores them in interface\\voice_check\\<run>\\
and nowhere else. analyse() then runs here, on this PC:
  - the level of the speech and of the room in the units the page's cutter uses (RMS of a 512-sample block);
  - how loud the first quarter second of the name is against the bar;
  - how long he pauses in mid-sentence;
  - every candidate setting of the cutter (bar, lead-in, end wait) replayed over the raw clips through Cutter, a block
    for block port of vadFeed in ui\\index.html (checked against the page's own function in Node:
    eval\\voice_build\\t_cutter_js.py), counting starts cut off, sentences split and the delay;
  - what each installed recogniser writes for each line (word errors against the known text, the name kept or not, time);
  - how much of Luke's own voice comes back through the microphone, and whether that would interrupt him.
The result is one recommendation per control with its evidence in a plain sentence, and "no change" wherever the voice
gives no reason to change. Nothing here calls Claude or any other service; nothing is written outside the run folder.
"""
import io
import json
import math
import re
import shutil
import statistics
import time
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
STORE = HERE / "voice_check"
BLOCK, RATE, MS = 512, 16000, 32
RUN_RE = re.compile(r"^\d{4}-\d\d-\d\d_\d{6}(?:_\d)?$")
MAX_CLIPS, MAX_CLIP_BYTES, KEEP_RUNS = 20, 1_400_000, 4          # a clip is at most about 43 s

# What the page stores (DEF in ui\index.html); today's values, so nothing changes for someone who never runs the check.
DEFAULTS = {"micBar": 0.008, "leadIn": 24, "endWait": "quick", "talkBar": 0.03, "stt": "local", "sttModel": "base.en"}
BARS = (0.004, 0.006, 0.008, 0.012)                 # RMS a block must pass to count as sound
LEADS = (24, 36, 48)                                # blocks kept before the first loud one: 0.77 s, 1.15 s, 1.54 s
ENDS = {"quick": 24, "patient": 32, "slow": 44}     # quiet blocks that end a turn: 0.77 s, 1.02 s, 1.41 s
END_NAMES = {"quick": "Quick", "patient": "Patient", "slow": "Very patient"}
TALKS = (0.03, 0.045, 0.06, 0.09)                   # the bar while his own voice is in the room
ENGINE_NAMES = {"parakeet": "Parakeet", "base.en": "Whisper base", "small.en": "Whisper small"}

ECHO_TEXT = ("This is my voice, so I can hear how much of it comes back to me. When a line appears, read it aloud over me. "
             "I will keep talking a little longer, and then we are done. Thank you.")
ECHO_LINE = "Luke, hold on a moment."
ROOM_SECONDS = 5
MIN_LINES_END = 8                                   # the wait after he stops is not judged on fewer lines than this

_FIXED = [
    ("Luke, go to sleep.", "short"), ("Luke, brief me.", "short"), ("Luke, stop.", "short"), ("Send it.", "short"),
    ("Yes, go ahead.", "short"),
    ("Luke, start a session in {0}.", "project"), ("Luke, what does {1} need from me?", "project"),
    ("Luke, what's the status of {2}?", "project"),
    ("Luke, set a reminder for seven forty five tomorrow morning.", "number"),
    ("Luke, remember the port number is eight seven five zero.", "number"),
    ("Luke, when the build has finished, tell me what changed and whether anything still needs me.", "long"),
    ("I was thinking about the plan for next week, and I would like to go through it with you before Friday.", "long"),
]
_SPARE = ["the workshop", "the garden shed", "the weather station"]


def lines(names=()):
    """The lines to read. `names` are project names or words from the user's vocabulary; only plain ones are used."""
    good = []
    for n in names:
        n = re.sub(r"[-_]+", " ", str(n or "")).strip()
        if re.fullmatch(r"[A-Za-z][A-Za-z ]{2,30}", n) and len(n.split()) <= 4 and n.lower() not in (g.lower() for g in good):
            good.append(n)
    fill = (good + _SPARE)[:3]
    out = [{"id": "room", "kind": "room", "text": "", "seconds": ROOM_SECONDS}]
    out += [{"id": f"l{i + 1:02d}", "kind": k, "text": t.format(*fill), "long": k == "long"} for i, (t, k) in enumerate(_FIXED)]
    out.append({"id": "echo", "kind": "echo", "text": ECHO_LINE, "say": ECHO_TEXT})
    return out


# ---------------------------------------------------------------- storage (only ever inside STORE)
def _run_dir(run):
    if not isinstance(run, str) or not RUN_RE.match(run):
        return None
    d = STORE / run
    return d if d.is_dir() else None


def stored():
    """How much is kept: {"runs": n, "clips": n, "bytes": n}."""
    runs = clips = size = 0
    if STORE.is_dir():
        for d in STORE.iterdir():
            if d.is_dir() and RUN_RE.match(d.name):
                runs += 1
                for f in d.iterdir():
                    if f.is_file():
                        size += f.stat().st_size
                        clips += f.suffix == ".wav"
    return {"runs": runs, "clips": clips, "bytes": size}


def new_run(keep=()):
    """A new run folder. Runs that never reached a result (stopped half-way with the window closed, so nothing could
    delete them) are removed first; `keep` names runs still being worked out."""
    STORE.mkdir(exist_ok=True)
    for d in list(STORE.iterdir()):
        if d.is_dir() and RUN_RE.match(d.name) and d.name not in keep and not (d / "result.json").is_file():
            shutil.rmtree(d, ignore_errors=True)
    old = sorted(d for d in STORE.iterdir() if d.is_dir() and RUN_RE.match(d.name))
    for d in old[:max(0, len(old) - (KEEP_RUNS - 1))]:           # the oldest runs go; the newest few stay until he deletes them
        shutil.rmtree(d, ignore_errors=True)
    base = time.strftime("%Y-%m-%d_%H%M%S")
    for name in [base] + [f"{base}_{k}" for k in range(1, 10)]:
        try:
            (STORE / name).mkdir()
            return name
        except FileExistsError:
            continue
    raise OSError("no free run folder")


def save_clip(run, i, wav_bytes):
    d = _run_dir(run)
    if d is None or not isinstance(i, int) or not 0 <= i < MAX_CLIPS:
        return False, "unknown run or clip"
    if not 44 < len(wav_bytes) <= MAX_CLIP_BYTES:
        return False, "bad audio length"
    try:
        read_wav(wav_bytes)
    except Exception:  # noqa: BLE001
        return False, "expected 16 kHz mono 16-bit audio"
    (d / f"{i:02d}.wav").write_bytes(wav_bytes)
    return True, ""


def delete(run=None):
    """Removes one run, or every recording and result. Returns the number of runs removed."""
    n = 0
    if run is not None:
        d = _run_dir(run)
        if d is not None:
            shutil.rmtree(d, ignore_errors=True)
            n = 0 if d.exists() else 1
        return n
    if STORE.is_dir():
        for d in list(STORE.iterdir()):
            if d.is_dir() and RUN_RE.match(d.name):
                shutil.rmtree(d, ignore_errors=True)
                n += not d.exists()
    return n


# ---------------------------------------------------------------- audio
def read_wav(data):
    with wave.open(io.BytesIO(data)) as w:
        if (w.getframerate(), w.getnchannels(), w.getsampwidth()) != (RATE, 1, 2):
            raise ValueError("expected 16 kHz mono 16-bit audio")
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0


def wav_bytes(x):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE)
        w.writeframes(np.clip(np.round(np.asarray(x, dtype=np.float64) * 32768), -32768, 32767).astype("<i2").tobytes())     # read_wav's exact inverse
    return buf.getvalue()


def block_rms(x):
    """RMS of each whole 512-sample block, worked out the way the page does (doubles over float32 samples)."""
    n = len(x) // BLOCK
    if not n:
        return np.zeros(0)
    b = np.asarray(x[:n * BLOCK], dtype=np.float32).astype(np.float64).reshape(n, BLOCK)
    return np.sqrt(np.sum(b * b, axis=1) / BLOCK)


# ---------------------------------------------------------------- the page's cutter, block for block
class Cutter:
    """vadFeed() of ui\\index.html fed one block level at a time.

    bar: S.micBar; lead: S.leadIn (VAD.preroll); end: VAD.endBlocks; talk_bar: S.talkBar (the bar while he talks).
    his: speaking||ttsBusy. busy: he is thinking. An utterance that starts over his voice pauses him (ttsHeld), and that
    lasts until the utterance ends, as it does in the page (he is then stopped or released)."""
    START, MAX_BLOCKS, MIN_VOICED, MULT, HIS_MULT, BARGE_LEAD = 3, 625, 5, 3.2, 2.2, 10

    def __init__(self, bar=0.008, lead=24, end=24, talk_bar=0.03, floor=0.004):
        self.bar, self.lead, self.end, self.talk_bar = bar, lead, end, talk_bar
        self.floor, self.pre, self.utt = floor, [], None
        self.voiced = self.run = self.quiet = 0
        self.barge = self.held = False
        self.n, self.out, self.base = 0, [], bar

    def feed(self, rms, his=False, busy=False):
        i = self.n
        self.n += 1
        his_voice = his and not self.held
        base = self.base = max(self.bar, self.floor * self.MULT)
        loud = rms > (max(self.talk_bar, base * self.HIS_MULT) if his_voice else base)
        if not his_voice:
            self.floor = self.floor * 0.999 + rms * 0.001 if loud else self.floor * 0.95 + rms * 0.05
        if self.utt is None:
            self.pre.append(i)
            if len(self.pre) > self.lead:
                self.pre.pop(0)
            self.run = self.run + 1 if loud else 0
            if self.run >= self.START:
                self.barge = bool(his or busy)
                self.utt = self.pre[-self.BARGE_LEAD:] if self.barge else self.pre[:]
                self.pre, self.voiced, self.quiet, self.run = [], self.run, 0, 0
                if self.barge:
                    self.held = True
            return None
        self.utt.append(i)
        if loud:
            self.voiced += 1
            self.quiet = 0
        else:
            self.quiet += 1
        if self.quiet >= self.end or len(self.utt) >= self.MAX_BLOCKS:
            u = {"first": self.utt[0], "last": self.utt[-1], "len": len(self.utt), "voiced": self.voiced, "barge": self.barge,
                 "sent_at": i, "kept": self.voiced >= self.MIN_VOICED}
            self.utt, self.voiced, self.quiet, self.barge, self.held = None, 0, 0, False, False
            self.out.append(u)
            return u
        return None


def run_cutter(fr, his=None, **kw):
    """All utterances the page would cut from block levels `fr`. his: None, or a function block index -> bool."""
    c = Cutter(**kw)
    for i, r in enumerate(fr):
        c.feed(float(r), his=bool(his and his(i)))
    return c.out


# ---------------------------------------------------------------- what the voice is like
def activity(fr):
    """Which blocks hold speech, by level alone: above the clip's own quiet and within 24 dB of its loud parts.
    Returns (mask, onset block, block after the last one, threshold); onset is -1 when there is no speech."""
    if len(fr) < 4:
        return np.zeros(len(fr), bool), -1, -1, 0.0
    quiet, peak = float(np.percentile(fr, 10)), float(np.percentile(fr, 97))
    thr = max(quiet * 1.8, peak * 0.06, 0.0012)
    act = fr > thr
    runs, i = [], 0                                    # lone loud blocks are clicks, not speech
    while i < len(act):
        if act[i]:
            j = i
            while j < len(act) and act[j]:
                j += 1
            if j - i >= 2:
                runs.append((i, j))
            else:
                act[i:j] = False
            i = j
        else:
            i += 1
    if not runs or peak < quiet * 2.2:
        return np.zeros(len(fr), bool), -1, -1, thr
    return act, runs[0][0], runs[-1][1], thr


def gaps(act, on, off, least=6):
    """The quiet stretches inside the speech (at least `least` blocks, 0.19 s): (blocks after the onset, seconds)."""
    out, i = [], on
    while i < off:
        if not act[i]:
            j = i
            while j < off and not act[j]:
                j += 1
            if j - i >= least:
                out.append((i - on, round((j - i) * MS / 1000, 2)))
            i = j
        else:
            i += 1
    return out


def pauses(act, on, off, least=6):
    return [g[1] for g in gaps(act, on, off, least)]


NAME_BLOCKS = 20          # a pause that begins within 0.64 s of the first sound of a line that opens with his name follows the name


def measure(fr):
    act, on, off, thr = activity(fr)
    if on < 0:
        return {"speech": False, "on": -1, "off": -1, "level": 0.0, "onset": 0.0, "pauses": [], "gaps": [], "speech_s": 0.0,
                "quiet": float(np.percentile(fr, 10)) if len(fr) else 0.0}
    a = fr[act]
    return {"speech": True, "on": on, "off": off, "act": act,
            "level": float(np.sqrt(np.mean(a * a))),                         # RMS over the blocks that hold speech
            "onset": float(np.sqrt(np.mean(fr[on:on + 8] ** 2))),            # the first quarter second
            "pauses": pauses(act, on, off), "gaps": gaps(act, on, off), "speech_s": round((off - on) * MS / 1000, 2),
            "quiet": float(np.percentile(fr, 10))}


def judge(fr, m, bar, lead, end, named=False):
    """One clip under one setting of the cutter: heard, how much of the start is lost, split or not, the delay.
    named: the line opens with his name. A first piece that ends in the pause right after the name is the name alone:
    the page then waits for the rest, so it is noted (name_alone) and not counted as a split."""
    utts = [u for u in run_cutter(fr, bar=bar, lead=lead, end=end) if u["kept"]]
    if not m["speech"]:
        return {"heard": False, "lost_ms": 0, "cut": False, "pieces": len(utts), "split": False, "delay_ms": None, "utts": utts}
    on, off, act = m["on"], m["off"], m["act"]
    over = [u for u in utts if u["last"] >= on and u["first"] < off]
    if not over:
        return {"heard": False, "lost_ms": 0, "cut": False, "pieces": 0, "split": False, "delay_ms": None, "utts": []}
    lost = int(act[on:max(on, over[0]["first"])].sum())
    g = m["gaps"][0] if named and m["gaps"] else None
    name_alone = bool(g and g[0] <= NAME_BLOCKS and len(over) > 1 and on + g[0] <= over[0]["last"] + 1 <= on + g[0] + round(g[1] * 1000 / MS) + 1)
    covered = np.zeros(len(act), bool)
    for u in over:
        covered[max(0, u["first"]):u["last"] + 1] = True
    dropped = int((act[over[0]["first"]:off] & ~covered[over[0]["first"]:off]).sum())      # speech after the first piece that no piece holds
    return {"heard": True, "lost_ms": lost * MS, "cut": lost >= 3, "pieces": len(over), "name_alone": name_alone, "dropped_ms": dropped * MS,
            "split": len(over) - name_alone > 1 or dropped >= 8,
            "delay_ms": (over[-1]["sent_at"] + 1 - off) * MS, "utts": over}


# ---------------------------------------------------------------- words
_NUM = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
                                   "fifteen sixteen seventeen eighteen nineteen".split())}
_NUM.update({w: (i + 2) * 10 for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split())})
_NUM["oh"] = 0
_FOLD = [(r"\bokay\b", "ok"), (r"\bwhat is\b", "what's"), (r"\bi'd\b", "i would"), (r"\bto morrow\b", "tomorrow"),
         (r"\bgo ahead\b", "go ahead"), (r"\bread me\b", "readme")]
WAKE = ("luke", "look", "luc", "lukes", "lucas", "lube", "duke", "dook", "kook", "looke", "wuk", "luk", "wook")   # the page's list


def norm(text):
    """Words for comparing: lower case, no punctuation, numbers as digits run together ("seven forty five" = "7:45" = "745")."""
    t = (text or "").lower().replace("’", "'")
    for a, b in _FOLD:
        t = re.sub(a, b, t)
    t = re.sub(r"(?<=\d)[:.,](?=\d)", "", t)
    out = []
    for w in re.sub(r"[^a-z0-9' ]+", " ", t).split():
        w = w.strip("'")
        if not w:
            continue
        if w in _NUM and not (w == "oh" and not (out and out[-1].isdigit())):
            v = _NUM[w]
            if out and out[-1].isdigit() and out[-1].endswith("0") and len(out[-1]) >= 2 and 0 < v < 10 and out[-1][-2] != "0" and out[-1][-2] != "1":
                out[-1] = out[-1][:-1] + str(v)                  # forty + five
            elif out and out[-1].isdigit():
                out[-1] += str(v)
            else:
                out.append(str(v))
        elif w.isdigit() and out and out[-1].isdigit():
            out[-1] += w
        else:
            out.append(w)
    return out


def edits(ref, hyp):
    """Word errors (substituted, missing, added) and the number of reference words."""
    d = list(range(len(hyp) + 1))
    for i in range(1, len(ref) + 1):
        prev, d[0] = d[0], i
        for j in range(1, len(hyp) + 1):
            prev, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, prev + (ref[i - 1] != hyp[j - 1]))
    return d[len(hyp)], len(ref)


def heard_words(text, ref=()):
    """norm() of what a recogniser wrote, with a first word the page takes for his name ("Wook", "Look") written as the
    name, and words run together or apart the way the line has them ("OspreyBayModels" for "osprey bay models")."""
    w = norm(text)
    k = 1 if w[:1] == ["hey"] else 0
    if len(w) > k and w[k] in WAKE:
        w[k] = "luke"
    ref = list(ref)
    for n in (4, 3, 2):
        joined = {"".join(ref[i:i + n]): ref[i:i + n] for i in range(len(ref) - n + 1)}
        out, i = [], 0
        while i < len(w):
            if w[i] in joined and w[i] not in ref:                       # one word written for several
                out += joined[w[i]]
                i += 1
            elif "".join(w[i:i + n]) in ref and len(w[i:i + n]) == n and not all(x in ref for x in w[i:i + n]):   # several for one
                out.append("".join(w[i:i + n]))
                i += n
            else:
                out.append(w[i])
                i += 1
        w = out
    return w


def name_first(text):
    w = re.sub(r"[^a-z ]", "", (text or "").lower()).split()
    if w and w[0] == "hey":
        w = w[1:]
    return bool(w) and w[0] in WAKE


# ---------------------------------------------------------------- the whole analysis
def _settings(s):
    """The page's current settings, with anything unknown replaced by today's default."""
    s = s if isinstance(s, dict) else {}
    out = dict(DEFAULTS)
    try:
        if float(s.get("micBar")) in BARS: out["micBar"] = float(s["micBar"])          # noqa: E701
    except (TypeError, ValueError):
        pass
    if s.get("leadIn") in LEADS: out["leadIn"] = s["leadIn"]                            # noqa: E701
    if s.get("endWait") in ENDS: out["endWait"] = s["endWait"]                          # noqa: E701
    try:
        if float(s.get("talkBar")) in TALKS: out["talkBar"] = float(s["talkBar"])      # noqa: E701
    except (TypeError, ValueError):
        pass
    if s.get("stt") in ("local", "local-accurate", "browser"): out["stt"] = s["stt"]    # noqa: E701
    if s.get("sttModel") in ("base.en", "small.en"): out["sttModel"] = s["sttModel"]    # noqa: E701
    return out


def _f(x, n=4):
    return round(float(x), n)


def _sec(x):
    return f"{x:.1f} s"


def _echo(fr, marks, cur, room_floor):
    """The clip recorded while Luke talked. marks: {"start", "cue", "end"} in blocks: his voice starts, the line to read
    appears, his voice ends. Before the cue only his voice can be in the room."""
    try:
        a, c, e = int(marks["start"]), int(marks["cue"]), int(marks["end"])
    except (TypeError, ValueError, KeyError):
        return {"measured": False, "why": "the recording has no marks"}
    e = min(e, len(fr))
    if not (0 <= a < c <= e) or c - a < 20:
        return {"measured": False, "why": "the recording is too short"}
    cut = Cutter(bar=cur["micBar"])
    cut.floor = room_floor if room_floor else cut.floor
    for r in fr[:a]:
        cut.feed(float(r))
    floor = cut.floor
    base = max(cur["micBar"], floor * Cutter.MULT)
    leak, over = fr[a + 2:c], fr[c:e]

    def trips(seg, bar):
        run = best = 0
        for r in seg:
            run = run + 1 if r > max(bar, base * Cutter.HIS_MULT) else 0
            best = max(best, run)
        return best >= Cutter.START
    quiet = float(np.median(fr[:a])) if a >= 4 else floor
    out = {"measured": True, "leak": _f(np.sqrt(np.mean(leak * leak)), 5), "leak_peak": _f(np.percentile(leak, 97), 5), "room": _f(quiet, 5),
           "trips": {str(b): trips(leak, b) for b in TALKS},
           "over_level": _f(np.sqrt(np.mean(np.sort(over)[-31:] ** 2)), 5) if len(over) else 0.0,      # the loudest second after the line appeared
           "over_heard": {str(b): trips(over, b) for b in TALKS} if len(over) else {}}
    return out


def analyse(run, meta, transcribe=None, engines=("parakeet",), progress=None, save=True):
    """meta: {"lines": [{"i", "id", "kind", "text", "marks"?}], "settings": {...}} as the page sent it.
    transcribe(wav_bytes, engine) -> {"text", "ms"}; None skips the recognisers. Returns the result (also saved as
    result.json in the run folder)."""
    d = _run_dir(run)
    if d is None:
        raise ValueError("unknown run")
    cur = _settings(meta.get("settings"))
    if save:
        try:
            (d / "meta.json").write_text(json.dumps({"lines": meta.get("lines"), "settings": meta.get("settings")}, indent=1, ensure_ascii=False)[:60000], encoding="utf-8")
        except (OSError, TypeError, ValueError):
            pass
    rows, room, echo = [], None, None
    for ln in (meta.get("lines") or [])[:MAX_CLIPS]:
        if not isinstance(ln, dict) or not isinstance(ln.get("i"), int) or not 0 <= ln["i"] < MAX_CLIPS:
            continue
        f = d / f"{ln['i']:02d}.wav"
        if not f.is_file():
            continue
        x = read_wav(f.read_bytes())
        fr = block_rms(x)
        if len(fr) < 8:
            continue
        kind = str(ln.get("kind") or "")
        if kind == "room":
            room = {"fr": fr, "x": x}
        elif kind == "echo":
            echo = {"fr": fr, "marks": ln.get("marks")}
        else:
            text = str(ln.get("text") or "")[:300]
            rows.append({"i": ln["i"], "kind": kind, "text": text, "x": x, "fr": fr, "m": measure(fr), "named": norm(text)[:1] == ["luke"]})
    spoken = [r for r in rows if r["m"]["speech"]]
    if len(spoken) < 4:
        raise ValueError("too few lines were recorded to judge anything")

    # --- levels
    room_fr = room["fr"][3:] if room is not None else None
    room_level = float(np.median(room_fr)) if room_fr is not None and len(room_fr) else float(np.median([r["m"]["quiet"] for r in spoken]))
    room_peak = float(np.percentile(room_fr, 95)) if room_fr is not None and len(room_fr) else room_level
    level = float(np.median([r["m"]["level"] for r in spoken]))
    named = [r for r in spoken if r["named"]]
    onset = float(np.median([r["m"]["onset"] for r in named])) if named else 0.0
    after_name = sorted(g[1] for r in named for g in r["m"]["gaps"][:1] if g[0] <= NAME_BLOCKS)
    all_p = sorted(g[1] for r in spoken for k, g in enumerate(r["m"]["gaps"]) if not (r["named"] and k == 0 and g[0] <= NAME_BLOCKS))
    long_p = [p for p in all_p if p >= 0.3]
    pause_max = max(all_p) if all_p else 0.0
    name_pause = max(after_name) if after_name else 0.0
    floor_now = Cutter(bar=cur["micBar"])
    for r in (room_fr if room_fr is not None else []):
        floor_now.feed(float(r))
    bar_now = max(cur["micBar"], floor_now.floor * Cutter.MULT) if room_fr is not None else cur["micBar"]

    # --- every setting of the cutter, replayed over the raw clips
    grid, verdicts = [], {}
    for bar in BARS:
        false_room = sum(u["kept"] for u in run_cutter(room_fr, bar=bar)) if room_fr is not None else 0
        for lead in LEADS:
            for end_name, end in ENDS.items():
                js = [judge(r["fr"], r["m"], bar, lead, end, r["named"]) for r in spoken]
                delays = [j["delay_ms"] for j in js if j["delay_ms"] is not None]
                g = {"bar": bar, "lead": lead, "end": end_name,
                     "not_heard": sum(not j["heard"] for j in js), "start_cut": sum(j["cut"] for j in js),
                     "split": sum(j["split"] for j in js), "name_alone": sum(bool(j.get("name_alone")) for j in js), "room_false": false_room,
                     "delay_ms": int(statistics.median(delays)) if delays else None}
                g["bad"] = g["not_heard"] + g["start_cut"] + g["split"] + 2 * g["room_false"]
                grid.append(g)
                verdicts[(bar, lead, end_name)] = js
    key_now = (cur["micBar"], cur["leadIn"], cur["endWait"])
    now = next(g for g in grid if (g["bar"], g["lead"], g["end"]) == key_now)

    def at(bar, lead, end):
        return next(g for g in grid if (g["bar"], g["lead"], g["end"]) == (bar, lead, end))

    def starts(g):        # what the bar and the lead-in are judged on
        return g["not_heard"] + g["start_cut"] + 2 * g["room_false"]

    def cost(g):          # how far from today's: the lead-in before the bar, then small steps
        c = 0.0
        if g["lead"] != cur["leadIn"]: c += 1 + 0.1 * abs(LEADS.index(g["lead"]) - LEADS.index(cur["leadIn"]))                  # noqa: E701
        if g["bar"] != cur["micBar"]: c += 1.3 + 0.1 * abs(BARS.index(g["bar"]) - BARS.index(cur["micBar"]))                    # noqa: E701
        return c

    end_why = [""]        # why the wait was left alone: "few" lines, "one" split, "little" gained

    def pick_end(bar, lead):
        """A longer wait, never a shorter one, and only on repetition: reading unfamiliar lines off a panel produces the
        odd hesitation that ordinary speech does not, and a longer wait is paid on every turn. Not judged on fewer than
        MIN_LINES_END lines. The first step up needs at least two lines cut in two (and 15 percent of those read) and
        must save two; each further step must save two more than the one before it."""
        opts = [at(bar, lead, e) for e in ENDS if ENDS[e] >= ENDS[cur["endWait"]]]
        base = best = opts[0]
        end_why[0] = ""
        if not base["split"]:
            return base
        if len(spoken) < MIN_LINES_END:
            end_why[0] = "few"
            return base
        if base["split"] < max(2, math.ceil(0.15 * len(spoken))):
            end_why[0] = "one"
            return base
        for g in opts[1:]:
            if base["split"] - g["split"] >= (base["split"] - best["split"]) + 2:
                best = g
        if best is base:
            end_why[0] = "little" if any(g["split"] < base["split"] for g in opts[1:]) else ""
        return best

    def pick_start():
        """The bar and lead-in nearest today's that lose the fewest starts. A lower bar must still stand clear of the room;
        less lead-in is never offered."""
        allowed = [g for g in grid if g["end"] == cur["endWait"] and g["lead"] >= cur["leadIn"]
                   and (g["bar"] == cur["micBar"]
                        or (g["bar"] > cur["micBar"] and room_loud and all(g[k] <= now[k] for k in ("not_heard", "start_cut", "split")))
                        or (g["bar"] < cur["micBar"] and g["bar"] >= room_peak * 2.0))]
        g = min(allowed, key=lambda g: (starts(g), cost(g)))
        return g if starts(g) < starts(now) else now

    def pick_dips(g):
        """Sentences still cut in two: the nearest lower bar, clear of the room, that cuts fewer and loses no start."""
        if g["split"] and g["bar"] <= cur["micBar"]:
            for b in sorted((b for b in BARS if b < g["bar"] and b >= room_peak * 2.0), reverse=True):
                lower = at(b, g["lead"], g["end"])
                if lower["split"] < g["split"] and starts(lower) <= starts(g):
                    return lower, g
        return g, None

    # The room is noisy enough to act on: it started two turns or more by itself, or it is over the bar for a fifth of
    # the sample (a second in five). One click (a chair, a key) is neither.
    room_over = float(np.mean(room_fr > cur["micBar"])) if room_fr is not None and len(room_fr) else 0.0
    room_loud = now["room_false"] >= 2 or room_over >= 0.2
    first = pick_start()
    best, dips = pick_dips(pick_end(first["bar"], first["lead"]))
    rec = dict(cur, micBar=best["bar"], leadIn=best["lead"], endWait=best["end"])
    key_rec = (best["bar"], best["lead"], best["end"])

    # --- the recognisers, on the sound the page would have sent
    cur_engine = "parakeet" if cur["stt"] == "local" else cur["sttModel"]
    engines = list(engines) if transcribe else []
    steps = [len(spoken) * (len(engines) + (key_rec != key_now))]
    done, cache = [0], {}

    def heard_as(r, js, engine):
        """What the page would have got for this line: each piece it cut, written out and joined."""
        if not js["heard"]:
            return "", 0
        pieces = [r["x"][u["first"] * BLOCK:(u["last"] + 1) * BLOCK] for u in js["utts"]]
        texts, ms = [], 0
        for p in pieces:
            res = transcribe(wav_bytes(p), engine)
            texts.append(res.get("text") or "")
            ms += int(res.get("ms") or 0)
        return " ".join(t for t in texts if t).strip(), ms

    def score(engine, key):
        """Every line as cut under `key`, written by `engine`: word errors, names kept, time."""
        if (engine, key) in cache:
            return cache[(engine, key)]
        tot = {"errors": 0, "words": 0, "name_kept": 0, "named": 0, "exact": 0, "ms": [], "lines": len(spoken), "texts": {}}
        for r, js in zip(spoken, verdicts[key]):
            done[0] += 1
            if progress:
                progress(done[0], max(steps[0], done[0]))
            try:
                text, ms = heard_as(r, js, engine)
            except Exception as ex:  # noqa: BLE001
                tot["error"] = f"{type(ex).__name__}: {ex}"[:200]
                continue
            a, b = edits(norm(r["text"]), heard_words(text, norm(r["text"])))
            tot["errors"] += a; tot["words"] += b; tot["exact"] += a == 0
            if js["heard"]:
                tot["ms"].append(ms)
            if r["named"]:
                tot["named"] += 1; tot["name_kept"] += name_first(text)
            tot["texts"][r["i"]] = {"text": text, "errors": a, "ms": ms}
        tot["ms"] = int(statistics.median(tot["ms"])) if tot["ms"] else None
        tot["wer"] = round(tot["errors"] / max(1, tot["words"]), 4)
        cache[(engine, key)] = tot
        return tot

    eng, unproven = {}, None
    if transcribe and cur_engine in engines:
        today = score(cur_engine, key_now)
        if ((best["bar"] < cur["micBar"] and not dips) or best["lead"] > cur["leadIn"]) and not today.get("error"):
            # more lead-in or a lower bar must show in what is heard: fewer words wrong or the name kept more often
            prop = score(cur_engine, key_rec)
            if prop.get("error") or (today["errors"] - prop["errors"]) + 2 * (prop["name_kept"] - today["name_kept"]) <= 0:
                unproven = {"lead": best["lead"], "bar": best["bar"], "errors_now": today["errors"], "errors_then": prop.get("errors"),
                            "name_now": today["name_kept"], "name_then": prop.get("name_kept"), "named": today["named"]}
                back = at(max(best["bar"], cur["micBar"]), cur["leadIn"], cur["endWait"])
                first = back if starts(back) < starts(now) else now
                best, dips = pick_dips(pick_end(first["bar"], first["lead"]))
                rec.update(micBar=best["bar"], leadIn=best["lead"], endWait=best["end"])
                key_rec = (best["bar"], best["lead"], best["end"])
        steps[0] = done[0] + len(spoken) * (len(engines) - ((cur_engine, key_rec) in cache))
        for e in engines:
            eng[e] = {k: v for k, v in score(e, key_rec).items() if k != "texts"}
            for r in spoken:
                r.setdefault("heard", {})[e] = cache[(e, key_rec)]["texts"].get(r["i"])
        if key_rec != key_now:
            eng["_as_cut_today"] = {k: v for k, v in today.items() if k != "texts"}
            for r in spoken:
                r["heard_now"] = today["texts"].get(r["i"])
    elif transcribe:
        for e in engines:
            eng[e] = {k: v for k, v in score(e, key_rec).items() if k != "texts"}

    # --- his own voice coming back
    ech = _echo(echo["fr"], echo["marks"], cur, floor_now.floor if room_fr is not None else None) if echo else {"measured": False, "why": "not recorded"}
    if ech.get("measured"):
        quiet_bars = [b for b in TALKS if b >= cur["talkBar"] and not ech["trips"][str(b)]]
        if ech["trips"][str(cur["talkBar"])] and quiet_bars:
            if ech["over_heard"].get(str(quiet_bars[0]), False):
                rec["talkBar"] = quiet_bars[0]
            else:
                ech["blocked"] = quiet_bars[0]         # that bar would stop him interrupting too: not offered

    # --- engine
    best_engine = cur_engine
    if eng.get(cur_engine) and cur["stt"] != "browser":
        c = eng[cur_engine]
        for e in engines:
            o = eng.get(e)
            if e == cur_engine or not o or o.get("error") or o["ms"] is None:
                continue
            b = eng[best_engine]
            # a dozen read lines are thin evidence for changing the engine: it takes a clear margin (5 words and 8 points)
            if (o["wer"] + 0.08 <= c["wer"] and c["errors"] - o["errors"] >= 5 and o["name_kept"] >= c["name_kept"]
                    and o["ms"] <= 1500 and o["errors"] < b["errors"]):
                best_engine = e
        if best_engine != cur_engine:
            rec.update(stt="local" if best_engine == "parakeet" else "local-accurate")
            if best_engine != "parakeet":
                rec["sttModel"] = best_engine

    # --- one plain sentence per control
    n = len(spoken)
    best_js, now_js = verdicts[key_rec], verdicts[key_now]
    items = []

    def words_wrong(k):
        return f"{k} word wrong" if k == 1 else f"{k} words wrong"

    def turns(k):
        return f"{k} false turn" if k == 1 else f"{k} false turns"

    def item(control, title, frm, to, say, evidence):
        items.append({"control": control, "title": title, "from": frm, "to": to, "change": frm != to, "say": say, "evidence": evidence})

    soft_name = bool(named) and onset < bar_now * 1.5
    cut_now, cut_best = now["start_cut"] + now["not_heard"], best["start_cut"] + best["not_heard"]
    lead_s = lambda b: f"{b * MS / 1000:.2f} s"          # noqa: E731
    ev_levels = f"Your voice arrives at {level:.4f}, the first quarter second of “Luke” at {onset:.4f}, the room at {room_level:.4f}; the bar is {bar_now:.4f}."
    if rec["leadIn"] != cur["leadIn"]:
        say = ("Your “Luke” is quiet at the start: I’ll keep more sound before the first word." if soft_name
               else "The start of what you say was being cut off: I’ll keep more sound before the first word.")
        item("leadIn", "Sound kept before the first word", cur["leadIn"], rec["leadIn"], say,
             f"{ev_levels} Starts cut off or not heard: {cut_now} of {n} lines keeping {lead_s(cur['leadIn'])}, {cut_best} of {n} keeping {lead_s(rec['leadIn'])}.")
    elif unproven:
        item("leadIn", "Sound kept before the first word", cur["leadIn"], cur["leadIn"],
             ("Your “Luke” is very quiet at the start, and keeping more sound did not make it heard: no change." if soft_name
              else "The start of what you say is quiet, and keeping more sound did not make it heard: no change."),
             f"{ev_levels} Keeping {lead_s(unproven['lead'])} at a bar of {unproven['bar']}: {words_wrong(unproven['errors_then'])} and the name kept "
             f"{unproven['name_then']} of {unproven['named']} times, against {words_wrong(unproven['errors_now'])} and {unproven['name_now']} of {unproven['named']} as it is cut today.")
    else:
        item("leadIn", "Sound kept before the first word", cur["leadIn"], cur["leadIn"],
             "The start of what you say is kept whole: no change." if not cut_now
             else "Keeping more sound before the first word is not what was missing: no change." if cut_best < cut_now
             else f"The start is cut in {cut_now} of {n} lines, and keeping more sound does not help: no change.",
             f"{ev_levels} Starts cut off or not heard: {cut_now} of {n} lines keeping {lead_s(cur['leadIn'])}.")
    if rec["micBar"] < cur["micBar"]:
        item("micBar", "How loud a sound must be", cur["micBar"], rec["micBar"], "You speak quietly for this microphone: I’ll listen for softer sound.",
             f"{ev_levels} Sentences cut in two where your voice dips under the bar: {dips['split']} of {n} at {dips['bar']}, {best['split']} of {n} at {rec['micBar']}; the room alone sets nothing off at either." if dips else
             f"{ev_levels} Lines cut at the start or missed: {cut_now} of {n} at {cur['micBar']}, {cut_best} of {n} at {rec['micBar']}; the room alone sets nothing off at either.")
    elif rec["micBar"] > cur["micBar"]:
        item("micBar", "How loud a sound must be", cur["micBar"], rec["micBar"], "Your room sets me off when nobody is talking: I’ll ask for a little more sound.",
             f"In {ROOM_SECONDS} quiet seconds the room started {turns(now['room_false'])} at {cur['micBar']} and {best['room_false']} at {rec['micBar']} (room {room_level:.4f}, loudest moments {room_peak:.4f}). "
             f"Nothing you said is lost by it: lines missed or cut {now['not_heard'] + now['start_cut'] + now['split']} of {n} now, {best['not_heard'] + best['start_cut'] + best['split']} of {n} then.")
    elif now["room_false"] and not room_loud:
        item("micBar", "How loud a sound must be", cur["micBar"], cur["micBar"],
             "One noise in the room set me off while nobody was talking; one is too little to go on: no change.",
             f"{ev_levels} In {ROOM_SECONDS} quiet seconds the room started {turns(now['room_false'])} (loudest moments {room_peak:.4f}).")
    elif now["room_false"]:
        item("micBar", "How loud a sound must be", cur["micBar"], cur["micBar"],
             "Your room sets me off when nobody is talking, but asking for more sound would lose some of what you say: no change.",
             f"{ev_levels} In {ROOM_SECONDS} quiet seconds the room started {turns(now['room_false'])} (loudest moments {room_peak:.4f}).")
    else:
        unheard = best["not_heard"]
        say = (f"{unheard} of {n} lines are lost under the room’s noise and no setting here brings them back: no change." if unheard
               else "Your voice is well clear of the bar and of the room: no change." if level >= bar_now * 2
               else "Your voice is close to the bar, but lowering it would not help: no change.")
        item("micBar", "How loud a sound must be", cur["micBar"], cur["micBar"], say, ev_levels)
    splits_now, splits_best = now["split"], best["split"]
    ev_pause = (f"Pauses of 0.3 s or more inside a sentence: {len(long_p)}, the longest {pause_max:.2f} s; after “Luke” the longest was {name_pause:.2f} s (after my name alone I wait for the rest, {now['name_alone']} of {n} lines). Sentences cut in two: "
                f"{splits_now} of {n} on {END_NAMES[cur['endWait']]}")
    if rec["endWait"] != cur["endWait"]:
        item("endWait", "Pause before he answers", cur["endWait"], rec["endWait"],
             f"You pause up to {_sec(pause_max)} mid-sentence: {END_NAMES[rec['endWait']]} suits you better.",
             f"{ev_pause}, {splits_best} of {n} on {END_NAMES[rec['endWait']]}. It costs {int((ENDS[rec['endWait']] - ENDS[cur['endWait']]) * MS)} ms on every turn.")
    else:
        say = ("No sentence of yours was cut in two by a pause: no change." if not splits_now and (pause_max < 0.3 or pause_max * 1000 >= ENDS[cur["endWait"]] * MS)
               else f"Your longest pause mid-sentence was {_sec(pause_max)}: {END_NAMES[cur['endWait']]} is right. No change." if not splits_now
               else "Too few lines were read to judge your pauses: no change." if end_why[0] == "few"
               else (f"One line was cut at a pause of {_sec(pause_max)}; one is too little to go on: no change." if splits_now == 1
                     else f"{splits_now} of {n} lines were cut at a pause; that is too few to go on: no change.") if end_why[0] == "one"
               else "A longer wait would save only one of the lines cut at a pause, and would cost time on every turn: no change." if end_why[0] == "little"
               else f"You pause up to {_sec(pause_max)} mid-sentence, longer than any setting here waits: no change.")
        item("endWait", "Pause before he answers", cur["endWait"], cur["endWait"], say, ev_pause + ".")
    if not transcribe or not eng.get(cur_engine):
        item("stt", "Voice input", cur["stt"], cur["stt"],
             "The browser’s speech service was not measured, because that would send your voice out: no change." if cur["stt"] == "browser"
             else "The recognisers could not be compared this time: no change.", "")
    else:
        c = eng[cur_engine]
        others = "; ".join(f"{ENGINE_NAMES.get(e, e)} {words_wrong(eng[e]['errors'])} of {eng[e]['words']}, name kept {eng[e]['name_kept']} of {eng[e]['named']}, {eng[e]['ms']} ms"
                           for e in engines if e in eng and not eng[e].get("error"))
        if best_engine != cur_engine:
            b = eng[best_engine]
            item("stt", "Voice input", cur_engine, best_engine,
                 f"{ENGINE_NAMES.get(best_engine, best_engine)} hears you better than the engine I use now ({words_wrong(b['errors'])} against {c['errors']}).", others + ".")
        else:
            ok = [e for e in engines if e in eng and e != cur_engine and not eng[e].get("error")]
            top = min(ok, key=lambda e: eng[e]["errors"]) if ok else None
            say = (f"{ENGINE_NAMES.get(top, top)} did a little better on these lines ({words_wrong(eng[top]['errors'])} against {c['errors']}), not by enough to change engines: no change."
                   if top and eng[top]["errors"] < c["errors"] and eng[top]["name_kept"] >= c["name_kept"]
                   else f"The engine I use now hears you as well as any I have ({words_wrong(c['errors'])} of {c['words']}): no change.")
            item("stt", "Voice input", cur_engine, cur_engine, say, others + ".")
    if not ech.get("measured"):
        item("talkBar", "Interrupting me", cur["talkBar"], cur["talkBar"], "How much of my own voice comes back was not measured: no change.", ech.get("why", ""))
    else:
        ev = (f"My voice comes back at {ech['leak']:.4f} (loudest moments {ech['leak_peak']:.4f}) against a room of {ech['room']:.4f}; "
              f"while I talk a sound must pass {max(cur['talkBar'], max(cur['micBar'], floor_now.floor * Cutter.MULT) * Cutter.HIS_MULT):.3f}. Your voice over mine reached {ech['over_level']:.4f}.")
        if rec["talkBar"] != cur["talkBar"]:
            lost = not ech["over_heard"].get(str(rec["talkBar"]), True)
            item("talkBar", "Interrupting me", cur["talkBar"], rec["talkBar"],
                 "My own voice comes back through your microphone loud enough to interrupt me: I’ll ask for more before I stop."
                 + (" Your voice over mine will then be too faint to stop me." if lost else ""), ev)
        elif ech["trips"][str(cur["talkBar"])] and ech.get("blocked"):
            item("talkBar", "Interrupting me", cur["talkBar"], cur["talkBar"],
                 "My voice comes back loud enough to interrupt me, and raising the bar would stop you interrupting too: no change.", ev)
        elif ech["trips"][str(cur["talkBar"])]:
            item("talkBar", "Interrupting me", cur["talkBar"], cur["talkBar"],
                 "My own voice comes back through your microphone loud enough to interrupt me, and no setting here stops that: no change.", ev)
        else:
            heard = ech["over_heard"].get(str(cur["talkBar"]), False)
            item("talkBar", "Interrupting me", cur["talkBar"], cur["talkBar"],
                 "My own voice barely comes back through your microphone: no change." if heard
                 else "My own voice barely comes back, but yours over mine arrived too faint to stop me; no setting here changes that.", ev)

    result = {
        "run": run, "when": time.strftime("%Y-%m-%d %H:%M:%S"), "lines_read": n,
        "voice": {"level": _f(level), "name_onset": _f(onset), "room": _f(room_level, 5), "room_peak": _f(room_peak, 5), "bar_now": _f(bar_now),
                  "pause_max": pause_max, "pauses": all_p, "pauses_03": len(long_p), "name_pause": name_pause},
        "unproven": unproven,
        "current": cur, "recommend": rec, "changed": sum(i["change"] for i in items), "items": items,
        "now": now, "best": best, "grid": grid, "engines": eng, "echo": ech,
        "lines": [{"i": r["i"], "kind": r["kind"], "text": r["text"], "level": _f(r["m"]["level"]), "onset": _f(r["m"]["onset"]),
                   "speech_s": r["m"]["speech_s"], "pauses": r["m"]["pauses"],
                   "now": {k: v for k, v in jn.items() if k != "utts"}, "best": {k: v for k, v in jb.items() if k != "utts"},
                   "heard": r.get("heard", {}), "heard_now": r.get("heard_now")}
                  for r, jn, jb in zip(spoken, now_js, best_js)],
    }
    if save:
        try:
            (d / "result.json").write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass
    return result
