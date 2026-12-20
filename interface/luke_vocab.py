"""Luke's vocabulary: the user's own names and words he should always hear correctly, and corrections learned
when the user fixes a line that was misheard.

Kept in luke_vocab.json beside this file:
  {"words": ["Yarrow Panel", ...], "fixes": [{"heard": "your panel", "meant": "Yarrow Panel", "n": 3, "t": 1765600000}]}

  words() / add_word(w) / remove_word(w)      the list the user keeps
  fixes() / learn(heard, meant) / forget_fix(heard)
  apply(text) -> (text, [fixes used])         trusted fixes only: seen twice, or leading to a word on the list
  hotwords()                                  names for the speech recogniser to favour (see stt_names() in luke_server.py)

Nothing here reads anything but its own json file, and nothing is sent anywhere.
"""
import difflib
import json
import os
import re
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PATH = HERE / "luke_vocab.json"
MAX_WORDS, MAX_FIXES, MAX_WORD_LEN, MAX_SIDE_LEN, MAX_SPAN = 80, 120, 40, 60, 4
TRUST_N = 2            # a correction is applied on its own once it has been made this many times
SOUND_ALIKE = 0.4      # a mishearing sounds like what was meant; below this the user simply said something else

# The same list the page accepts as his name at the start of a sentence (WAKE in ui/index.html).
WAKE = ("luke", "look", "luc", "lukes", "lucas", "lube", "duke", "dook", "kook", "looke")
# Words too ordinary to be replaced on their own: a fix for one of these is stored with a neighbouring word.
COMMON = frozenset("""a an the this that these those i me my mine you your yours he him his she her hers it its we us our
they them their and or but if so to of in on at by for from with as is are was were be been am do does did have has had
will would can could should may might not no yes up down out off over then than there here what which who how when where
why all any some one two go get got""".split())

_APOS = str.maketrans({"’": "'", "‘": "'", "ʼ": "'"})


def _ok_chars(s):
    return all(c.isalpha() or c.isdigit() or c in " -'." for c in s)


def clean_word(w):
    """-> (word, "") or ("", why not). Letters, digits, spaces, hyphens, apostrophes and dots; at most 40 characters."""
    if not isinstance(w, str):
        return "", "not text"
    w = " ".join(w.translate(_APOS).split())
    if not w:
        return "", "empty"
    if len(w) > MAX_WORD_LEN:
        return "", "too long"
    if not _ok_chars(w):
        return "", "only letters, digits, spaces, hyphens, apostrophes and dots"
    if not any(c.isalnum() for c in w):
        return "", "no letters"
    return w, ""


def _tokens(sentence):
    """Words of a sentence without the punctuation around them: [(as written, lower-case key)]."""
    out = []
    for raw in str(sentence).translate(_APOS).split():
        core = re.sub(r"^[^\w]+|[^\w]+$", "", raw, flags=re.UNICODE).strip("_")
        if core:
            out.append((core, core.lower()))
    return out


def _wake_len(keys):
    """How many leading words are his name ("Luke", "Hey Luke" and the ways it is misheard)."""
    if keys and keys[0] in WAKE:
        return 1
    if len(keys) > 1 and keys[0] == "hey" and keys[1] in WAKE:
        return 2
    return 0


def starts_with_wake(text):
    return _wake_len([k for _, k in _tokens(text)[:2]]) > 0


def _letters(words):
    return re.sub(r"[^a-z0-9]", "", "".join(words).lower())


def _valid_fix(f):
    if not isinstance(f, dict):
        return None
    h, m = f.get("heard"), f.get("meant")
    if not (isinstance(h, str) and isinstance(m, str)):
        return None
    h, m = " ".join(h.lower().split()), " ".join(m.split())
    if not h or not m or len(h) > MAX_SIDE_LEN or len(m) > MAX_SIDE_LEN or not _ok_chars(h) or not _ok_chars(m):
        return None
    if h == m.lower() or len(h.split()) > MAX_SPAN + 1 or len(m.split()) > MAX_SPAN + 1:
        return None
    if "luke" in h.split() or "luke" in m.lower().split():      # his name is never rewritten, in either direction
        return None
    try:
        n, t = max(1, int(f.get("n", 1))), int(f.get("t", 0))
    except (TypeError, ValueError):
        n, t = 1, 0
    return {"heard": h, "meant": m, "n": n, "t": t}


class Vocab:
    def __init__(self, path=None):
        self.path = Path(path) if path else None      # None: the module's PATH at the time of each call
        self._lock = threading.RLock()
        self._data, self._stamp = None, None

    # ------------------------------------------------------------ storage
    def _file(self):
        return self.path or Path(PATH)

    def _load(self):
        f = self._file()
        try:
            st = f.stat()
            stamp = (str(f), st.st_mtime_ns, st.st_size)
        except OSError:
            stamp = (str(f), None, None)
        if self._data is not None and stamp == self._stamp:
            return self._data
        data = {"words": [], "fixes": []}
        if stamp[1] is not None:
            try:
                raw = json.loads(f.read_text(encoding="utf-8-sig"))
            except (OSError, ValueError):
                raw = None
                try:                                   # unreadable: set it aside rather than write over it
                    os.replace(f, f.with_suffix(".bad.json"))
                except OSError:
                    pass
            if isinstance(raw, dict):
                seen = set()
                for w in raw.get("words") if isinstance(raw.get("words"), list) else []:
                    w, _ = clean_word(w)
                    if w and w.lower() not in seen and len(data["words"]) < MAX_WORDS:
                        seen.add(w.lower())
                        data["words"].append(w)
                seen = set()
                for fx in raw.get("fixes") if isinstance(raw.get("fixes"), list) else []:
                    fx = _valid_fix(fx)
                    if fx and fx["heard"] not in seen and len(data["fixes"]) < MAX_FIXES:
                        seen.add(fx["heard"])
                        data["fixes"].append(fx)
        self._data, self._stamp = data, stamp
        return data

    def _save(self):
        f = self._file()
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_name(f.name + ".tmp")
        tmp.write_text(json.dumps(self._data, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, f)
        st = f.stat()
        self._stamp = (str(f), st.st_mtime_ns, st.st_size)

    # ------------------------------------------------------------ words
    def words(self):
        with self._lock:
            return list(self._load()["words"])

    def add_word(self, w):
        """-> {"ok": True, "word": w, "added": bool} or {"ok": False, "error": why}. Adding it again only updates its capitals."""
        w, err = clean_word(w)
        if not w:
            return {"ok": False, "error": err}
        with self._lock:
            ws = self._load()["words"]
            for i, old in enumerate(ws):
                if old.lower() == w.lower():
                    if old != w:
                        ws[i] = w
                        self._save()
                    return {"ok": True, "word": w, "added": False}
            if len(ws) >= MAX_WORDS:
                return {"ok": False, "error": "the list is full (%d)" % MAX_WORDS}
            ws.append(w)
            self._save()
            return {"ok": True, "word": w, "added": True}

    def remove_word(self, w):
        key = " ".join(str(w).translate(_APOS).split()).lower()
        with self._lock:
            ws = self._load()["words"]
            keep = [x for x in ws if x.lower() != key]
            if len(keep) == len(ws):
                return False
            ws[:] = keep
            self._save()
            return True

    # ------------------------------------------------------------ fixes
    def fixes(self):
        with self._lock:
            return [dict(f) for f in self._load()["fixes"]]

    def _trusted(self, f, words_lower):
        if f["n"] >= TRUST_N:
            return True
        m = " " + f["meant"].lower() + " "
        return any(" " + w + " " in m for w in words_lower)      # the fix leads to a word the user listed himself

    def learn(self, heard, meant):
        """The sentence as it was heard and as the user corrected it -> the short replacements recorded (new or seen again)."""
        H, M = _tokens(heard), _tokens(meant)
        H, M = H[_wake_len([k for _, k in H[:2]]):], M[_wake_len([k for _, k in M[:2]]):]
        if not H or not M:
            return []
        hk, mk = [k for _, k in H], [k for _, k in M]
        ops = [o for o in difflib.SequenceMatcher(None, hk, mk, autojunk=False).get_opcodes() if o[0] != "equal"]
        if not ops:
            return []
        if max(len(hk), len(mk)) > 6:                 # most of the sentence changed: he said it again differently
            if sum(o[2] - o[1] for o in ops) > len(hk) / 2 or sum(o[4] - o[3] for o in ops) > len(mk) / 2:
                return []
        found = []
        for tag, i1, i2, j1, j2 in ops:
            if tag != "replace" or i2 - i1 > MAX_SPAN or j2 - j1 > MAX_SPAN:
                continue
            a, b = _letters(hk[i1:i2]), _letters(mk[j1:j2])
            if not a or not b or a == b and i2 - i1 == j2 - j1:
                continue
            if difflib.SequenceMatcher(None, a, b, autojunk=False).ratio() < SOUND_ALIKE:
                continue
            if i2 - i1 == 1 and hk[i1] in COMMON:     # "him" -> "Orrin" alone would rewrite every "him": keep a neighbour with it
                before = i1 > 0 and j1 > 0 and hk[i1 - 1] == mk[j1 - 1]
                after = i2 < len(hk) and j2 < len(mk) and hk[i2] == mk[j2]
                if after and (hk[i2] not in COMMON or not before or hk[i1 - 1] in COMMON):
                    i2, j2 = i2 + 1, j2 + 1
                elif before:
                    i1, j1 = i1 - 1, j1 - 1
                else:
                    continue
            fx = _valid_fix({"heard": " ".join(hk[i1:i2]), "meant": " ".join(w for w, _ in M[j1:j2])})
            if fx:
                found.append(fx)
        if not found:
            return []
        out, now = [], int(time.time())
        with self._lock:
            fs = self._load()["fixes"]
            for fx in found:
                old = next((f for f in fs if f["heard"] == fx["heard"]), None)
                if old and old["meant"].lower() == fx["meant"].lower():
                    old.update(meant=fx["meant"], n=old["n"] + 1, t=now)
                elif old:                              # corrected to something else this time: the newer one starts again
                    old.update(meant=fx["meant"], n=1, t=now)
                else:
                    old = {"heard": fx["heard"], "meant": fx["meant"], "n": 1, "t": now}
                    fs.append(old)
                out.append(dict(old))
            if len(fs) > MAX_FIXES:                    # full: the least used, oldest ones go (never one just recorded)
                kept = {f["heard"] for f in out}
                fs.sort(key=lambda f: (f["heard"] in kept, f["n"], f["t"]), reverse=True)
                del fs[MAX_FIXES:]
            self._save()
        return out

    def forget_fix(self, heard):
        key = " ".join(str(heard).translate(_APOS).lower().split())
        with self._lock:
            fs = self._load()["fixes"]
            keep = [f for f in fs if f["heard"] != key]
            if len(keep) == len(fs):
                return False
            fs[:] = keep
            self._save()
            return True

    # ------------------------------------------------------------ use
    def apply(self, text):
        """-> (text with trusted fixes applied, [the fixes used]). Whole words only, any capitals; his name at the start is left alone."""
        if not isinstance(text, str) or not text.strip():
            return text, []
        with self._lock:
            data = self._load()
            wl = [w.lower() for w in data["words"]]
            trusted = {f["heard"]: dict(f) for f in data["fixes"] if self._trusted(f, wl)}
        if not trusted:
            return text, []
        alts = sorted(trusted, key=lambda h: (-len(h.split()), -len(h)))
        rx = re.compile(r"(?<![\w'’\-])(?:" + "|".join(r"\s+".join(re.escape(p) for p in h.split()) for h in alts)
                        + r")(?![\w'’\-]|\.\w)", re.I | re.UNICODE)
        m0 = re.match(r"\s*(?:hey\b[\s,]*)?[^\W\d_]+", text, re.UNICODE)
        guard = m0.end() if m0 and starts_with_wake(text) else 0      # his name (and "hey") are not to be touched
        used = []

        def swap(m):
            if m.start() < guard:
                return m.group(0)
            f = trusted.get(" ".join(m.group(0).lower().split()))
            if not f or m.group(0) == f["meant"]:
                return m.group(0)
            if f not in used:
                used.append(f)
            return f["meant"]

        new = rx.sub(swap, text)
        if starts_with_wake(text) and not starts_with_wake(new):       # belt and braces
            return text, []
        return new, used

    def hotwords(self):
        """The user's words, then what trusted corrections lead to: names for the recogniser to favour."""
        with self._lock:
            data = self._load()
            wl = [w.lower() for w in data["words"]]
            names = list(data["words"]) + [f["meant"] for f in sorted(data["fixes"], key=lambda f: -f["n"]) if self._trusted(f, wl)]
        seen, out = set(), []
        for n in names:
            k = n.lower()
            if k not in seen and k not in ("luke", "hey luke"):       # "Luke" is already listed once; twice made it stutter
                seen.add(k)
                out.append(n)
        return out


_V = Vocab()


def words():
    return _V.words()


def add_word(w):
    return _V.add_word(w)


def remove_word(w):
    return _V.remove_word(w)


def fixes():
    return _V.fixes()


def learn(heard, meant):
    return _V.learn(heard, meant)


def forget_fix(heard):
    return _V.forget_fix(heard)


def apply(text):
    return _V.apply(text)


def hotwords():
    return _V.hotwords()
