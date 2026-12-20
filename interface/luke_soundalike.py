"""Heard words that SOUND like one of the user's project names (2026-12-16).

The recogniser wrote "is there anything I need to do for the anger?" for The Anchored, and Claude, seeing no project
called "insert", sent the question to the project the conversation had been about. Nothing here rewrites what was
heard: `hints(said, names)` returns pairs ("the anger", "The Anchored") that luke_brain hands Claude as one line, and
Claude decides with everything else in view.

Sounds come from eSpeak NG (already installed for the Kokoro voices: espeakng-loader + phonemizer-fork). The phonemes
are compared with an edit distance in which a vowel for a vowel, t for d, s for z and the like cost little.
Thresholds were chosen on eval\\stt_names (stock voices, echo and noise; see sound_bench.py there).
Any failure gives no hints, and Luke carries on as before.
"""
import re
import threading

MAX_SCORE = 0.35       # distance per phoneme at or under which a phrase is said to sound like a name. sound_bench.py:
                       # 25 of 41 names the recogniser still missed get the right hint, none the wrong project; hints on
                       # ordinary sentences came only from near words ("the answer", "yarrow tea"), none from everyday lines
MIN_PHONES = 4         # shorter names ("Bo", "Ux") sound like too much
_LOCK = threading.Lock()
_BE = {}
_CACHE = {}

_STOP = {"the", "a", "an", "to", "for", "of", "and", "or", "in", "on", "at", "is", "it", "be", "me", "my", "you", "your",
         "i", "we", "do", "can", "what", "how", "that", "this", "with", "about", "from", "there", "anything", "need", "tell",
         "luke", "please", "now", "right", "just", "so", "if", "he", "she", "they", "them", "his", "her", "its", "are",
         "was", "has", "have", "had", "will", "would", "could", "should", "check", "doing", "going", "any", "up", "out"}
_UNITS = ("aɪ", "aʊ", "eɪ", "oʊ", "ɔɪ", "dʒ", "tʃ", "əʊ", "ɪə", "eə", "ʊə")
_VOWEL = set("aeiouæɑɒɔəɚɛɜɝɪʊʌɐᵻy") | set(_UNITS[:5]) | set(_UNITS[7:])
_NEAR = [{"t", "d", "ɾ"}, {"p", "b"}, {"k", "ɡ", "g"}, {"f", "v"}, {"s", "z"}, {"θ", "ð"}, {"ʃ", "ʒ"}, {"tʃ", "dʒ"},
         {"m", "n", "ŋ"}, {"ɹ", "ɚ", "ɝ", "r"}, {"l", "ɫ"}, {"w", "ʍ"}]
_LIGHT = {"h", "ə", "ɹ", "ʔ"}           # sounds the recogniser drops or adds on its own: cheap to lose


def _backend():
    if "be" not in _BE:
        _BE["be"] = None
        try:
            import espeakng_loader
            from phonemizer.backend.espeak.wrapper import EspeakWrapper
            EspeakWrapper.set_library(espeakng_loader.get_library_path())
            EspeakWrapper.set_data_path(espeakng_loader.get_data_path())
            from phonemizer.backend import EspeakBackend
            _BE["be"] = EspeakBackend("en-us", preserve_punctuation=False, with_stress=False)
        except Exception as e:  # noqa: BLE001
            print("[soundalike] eSpeak could not be loaded; no sound-alike hints:", type(e).__name__, e, flush=True)
    return _BE["be"]


def _phones(words):
    """Phoneme units for each word (cached). Words eSpeak gives nothing for come back as []."""
    todo = [w for w in dict.fromkeys(words) if w not in _CACHE]
    if todo:
        be = _backend()
        if be is None:
            raise RuntimeError("no eSpeak")
        for w, p in zip(todo, be.phonemize(todo, strip=True)):
            s = p.replace("ː", "").replace(" ", "")
            out, i = [], 0
            while i < len(s):
                u = next((u for u in _UNITS if s.startswith(u, i)), s[i])
                out.append(u)
                i += len(u)
            _CACHE[w] = out
        if len(_CACHE) > 5000:
            _CACHE.clear()
    return [_CACHE.get(w, []) for w in words]


def _sub(a, b):
    if a == b:
        return 0.0
    if a in _VOWEL and b in _VOWEL:
        return 0.35
    if any(a in g and b in g for g in _NEAR):
        return 0.3
    return 1.0


def distance(a, b):
    """Edit distance between two phoneme lists, per phoneme of the longer one."""
    if not a or not b:
        return 9.0
    d = [float(j) for j in range(len(b) + 1)]
    for i in range(1, len(a) + 1):
        prev, d[0] = d[0], float(i)
        for j in range(1, len(b) + 1):
            cost_a = 0.5 if a[i - 1] in _LIGHT else 1.0
            cost_b = 0.5 if b[j - 1] in _LIGHT else 1.0
            prev, d[j] = d[j], min(d[j] + cost_a, d[j - 1] + cost_b, prev + _sub(a[i - 1], b[j - 1]))
    return d[len(b)] / max(len(a), len(b))


def _words(t):
    return re.findall(r"[a-z][a-z']*", str(t).lower().replace("’", "'"))


def _squash(t):
    return re.sub(r"[^a-z0-9]", "", str(t).lower())


def hints(said, names, limit=2):
    """[(heard phrase, name), ...]: phrases of `said` that are not a name but sound like one. Never raises."""
    try:
        with _LOCK:
            return _hints(said, names, limit)
    except Exception as e:  # noqa: BLE001
        print("[soundalike] no hints:", type(e).__name__, e, flush=True)
        return []


def _hints(said, names, limit):
    ws = _words(said)
    flat = _squash(said)
    names = [n for n in dict.fromkeys(names) if n and _squash(n) and _squash(n) not in flat]      # already said: no hint
    if not ws or not names:
        return []
    word_ph = dict(zip(ws, _phones(ws)))
    best = {}
    for n in names:
        nw = _words(n)
        if not nw:
            continue
        nph = [p for ph in _phones(nw) for p in ph]
        if len(nph) < MIN_PHONES:
            continue
        k = len(nw)
        for size in range(max(1, k - 1), k + 2):
            for i in range(0, len(ws) - size + 1):
                span = ws[i:i + size]
                if all(w in _STOP for w in span) or (span[-1] in _STOP and size > 1):    # "your panel" may be Yarrow Panel; "panel to" is never a name
                    continue
                sph = [p for w in span for p in word_ph[w]]
                s = distance(sph, nph)
                if s <= MAX_SCORE and (n not in best or s < best[n][0]):
                    best[n] = (s, " ".join(span))
    ranked = sorted(best.items(), key=lambda kv: kv[1][0])
    out, used = [], set()
    for n, (s, phrase) in ranked:
        if phrase in used:
            continue
        used.add(phrase)
        out.append((phrase, n))
        if len(out) >= limit:
            break
    return out
