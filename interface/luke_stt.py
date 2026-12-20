"""Luke's main speech-to-text engine: NVIDIA Parakeet TDT 0.6b v2 (English), run on this PC's CPU through sherpa-onnx.

Chosen on 2026-12-13 over the Whisper models (see eval\\stt_bench): on real recordings heard as a laptop microphone
across a room would hear them it got about 6% of words wrong against 31% for Whisper base.en, at the same speed.
Parakeet cannot be given a prompt, so the names Luke must get right are passed as words to favour.
"""
import re
import threading
from pathlib import Path

try:
    import sherpa_onnx
except Exception:  # noqa: BLE001
    sherpa_onnx = None

HERE = Path(__file__).resolve().parent
MODEL_DIR = HERE / "voice" / "stt" / "parakeet-tdt-0.6b-v2-int8"
FAVOUR = 2.5        # how strongly listed names are preferred. Measured: 1.5 too weak for "Luke", 4.0 wrecks ordinary sentences.
THREADS = 4         # measured 2026-12-13 (eval\speech_build\stt, latency2.py): steadier than 8 while other jobs load the CPU
                    # (median 169-204 ms against 291-338 ms), 24 ms slower on an idle machine.
_LOCK = threading.Lock()
_REC = {}
# The name boost can write the name several times over the quiet before the first word ("Luke Luke Luke go to sleep":
# up to 29% of phrases with 0.6 s of quiet in front). Only a sentence that BEGINS with the name twice is touched.
_REPEAT = re.compile(r"^\W*((?:hey\W+)?luke)(?:\W+luke(?![\w'’]|-\w))+", re.I)     # not "Luke, Luke's server": a second Luke with 's or a hyphen is a word of the sentence


# The same boost writes over the quiet AFTER a very short phrase as well (measured 2026-12-14 through the running server,
# eval\speech_build\apply\accept\probe_double.py: "Luke, yes." came back as "Luke, yes. Luke Luke Luke Luke." and
# "Luke, send it." as "Luke send it. Luke send it."). Two repairs, both only for these exact shapes:
# a run of two or more names at the very END is dropped, and a text that is one phrase BEGINNING with the name written
# two or three times over is written once. "Thanks, Luke." and "no, no" are not touched.
_TAIL = re.compile(r"\s*(?:\bluke\b(?![\w'’]|-\w)\W*){2,}$", re.I)
_WORDS = re.compile(r"[A-Za-z0-9'’]+")


def _repair(t):
    """The recogniser's text with the name written over leading or trailing quiet removed. Never raises."""
    try:
        out = _REPEAT.sub(r"\1", t)
        cut = _TAIL.sub("", out).rstrip(" ,;:-")
        if _WORDS.search(cut):
            out = cut
        ws = [(m.group(0).lower().replace("’", "'"), m.start(), m.end()) for m in _WORDS.finditer(out)]
        lead = 2 if len(ws) > 2 and ws[0][0] == "hey" and ws[1][0] == "luke" else 1 if len(ws) > 1 and ws[0][0] == "luke" else 0
        body = [w for w, _, _ in ws[lead:]]
        for n in range(1 if lead else 2, 5):                # the phrase: one word only after his name, else two to four
            unit, i, copies, to = body[:n], n, 1, False
            if len(unit) < n or "luke" in unit or len(body) < 2 * n:
                continue
            while i < len(body):
                j = i
                while j < len(body) and body[j] in (("to", "luke", "hey") if lead == 2 else ("to", "luke")) and body[j:j + n] != unit:
                    to = to or body[j] == "to"
                    j += 1
                if body[j:j + n] != unit:
                    break
                i, copies = j + n, copies + 1
            if i == len(body) and 2 <= copies <= 4 and not (n == 1 and to):
                end = ws[lead + n - 1][2]
                out = out[:end] + ("." if out[end:end + 1] in ".!?" or out.rstrip()[-1:] in ".!?" else "")
                break
        return out
    except Exception as e:  # noqa: BLE001
        print("[stt] the repeated-name repair failed; the text is used as written:", type(e).__name__, e, flush=True)
        return t


def model_folder():
    hit = next(iter(MODEL_DIR.rglob("tokens.txt")), None) if MODEL_DIR.exists() else None
    return hit.parent if hit else None


def available():
    return sherpa_onnx is not None and model_folder() is not None


def _load():
    if "rec" not in _REC:
        d = model_folder()
        _REC["ids"] = {p: int(i) for p, i in (line.rsplit(" ", 1) for line in (d / "tokens.txt").read_text(encoding="utf-8").splitlines() if line.strip())}
        _REC["tokens"] = set(_REC["ids"])
        _REC["rec"] = sherpa_onnx.OfflineRecognizer.from_transducer(
            encoder=str(d / "encoder.int8.onnx"), decoder=str(d / "decoder.int8.onnx"), joiner=str(d / "joiner.int8.onnx"),
            tokens=str(d / "tokens.txt"), model_type="nemo_transducer", num_threads=THREADS,
            decoding_method="modified_beam_search", hotwords_score=FAVOUR)
        _REC["cache"] = {}
    return _REC["rec"]


def pieces(phrase):
    """A phrase in the model's own word pieces, e.g. 'Yarrow Panel' -> '▁E ur o ▁P an el'. None if it cannot be written."""
    out = []
    for word in phrase.split():
        rest = "▁" + word
        while rest:
            for n in range(len(rest), 0, -1):
                if rest[:n] in _REC["tokens"]:
                    out.append(rest[:n])
                    rest = rest[n:]
                    break
            else:
                return None
    return " ".join(out) if out else None


def spell(word):
    """A word in the pieces the model itself writes: its vocabulary is SentencePiece BPE, so merging neighbouring pieces
    in vocabulary order (lowest id first) re-creates its spelling. Checked on 609 of 609 words it wrote
    (eval\\stt_names\\probe_bpe.py). pieces() above splits longest-first instead ("▁An ch ored" where the model writes
    "▁an c h o red"), and a favoured phrase only helps when the model would take exactly those pieces."""
    ids = _REC["ids"]
    parts = list("▁" + word)
    if any(c not in ids for c in parts):
        return None
    while True:
        best = None
        for k in range(len(parts) - 1):
            m = parts[k] + parts[k + 1]
            if m in ids and (best is None or ids[m] < ids[best[1]]):
                best = (k, m)
        if not best:
            return parts
        parts[best[0]:best[0] + 2] = [best[1]]


def spell_phrase(phrase):
    out = []
    for w in phrase.split():
        p = spell(w)
        if p is None:
            return None
        out += p
    return " ".join(out) or None


def variants(name):
    """The ways the model may write a project name inside a sentence: as listed, words capitalised, all lowercase,
    an opening "The" lowercased ("for the anchored", how it wrote The Anchored), the later words lowercased."""
    w = name.split()
    vs = [name, " ".join(x.capitalize() for x in w), name.lower()]
    if len(w) > 1 and w[0].lower() in ("the", "a", "an"):
        vs += [" ".join([w[0].lower()] + w[1:]), " ".join([w[0].lower()] + [x.capitalize() for x in w[1:]])]
    if len(w) > 1:
        vs.append(" ".join([w[0]] + [x.lower() for x in w[1:]]))
    return list(dict.fromkeys(vs))


def _favoured(names, projects=()):
    """The per-stream hotwords. Project names (and the user's own names for them) are spelled as the model spells
    them, in each likely case: measured on eval\\stt_names\\bench.py (stock voices, four projects) names caught went
    from 68/34/18 of 84 (clean / echo + 12 dB noise / + 6 dB) to 82/69/61, ordinary words wrong 90 -> 92 of 807, and no
    name was written over quiet. Luke, his commands and the user's vocabulary keep the spelling they were tuned with:
    spelling those the model's way made short phrases repeat more often over quiet ("send it send it")."""
    key = (tuple(names), tuple(projects))
    if key not in _REC["cache"]:
        _REC["cache"].clear()
        proj = {p.lower() for p in projects}
        out = [p for p in (pieces(n) for n in names[:60] if n.lower() not in proj) if p]
        for n in list(projects)[:24]:
            for v in variants(n):
                p = spell_phrase(v)
                if p and p not in out:
                    out.append(p)
        _REC["cache"][key] = "/".join(out)
    return _REC["cache"][key]


def text(audio, names=(), info=None, projects=()):
    """16 kHz mono float32 audio in, text out. `names` are words and phrases to prefer when the sound is close;
    `projects` are the project names among them (and the user's names for projects), favoured in the model's own
    spelling. `info`, when given, is told whether the text had to be repaired (`info["repaired"]`): Luke then asks
    before he passes such words on to a session, whatever the setting."""
    with _LOCK:
        rec = _load()
        fav = _favoured(list(names), list(projects)) if names or projects else ""
        stream = rec.create_stream(hotwords=fav) if fav else rec.create_stream()
        stream.accept_waveform(16000, audio)
        rec.decode_stream(stream)
        raw = stream.result.text.strip()
        out = _repair(raw)
        if info is not None:
            info["repaired"] = " ".join(str(out).split()) != " ".join(raw.split())
        return out
