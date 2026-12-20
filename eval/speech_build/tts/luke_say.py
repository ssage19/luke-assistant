"""Proposed: turn the text Luke is about to speak into words a voice can say. Standard library only.

  spoken("VRAM 2.4/15.9 GB at 46°C")  ->  "V ram two point four of fifteen point nine gigabytes at forty six degrees"

Meant to be called once, in luke_server.synth_wav(), so every voice and every caller (streamed replies, replies the
page words itself, the Settings preview) gets the same treatment. The page's forSpeech() keeps doing what it does
(titles, code blocks, links); this runs after it and must be harmless on text that is already plain.

Nothing here changes what is shown on screen. Rules are ordered; each has an example in RULES_DOC (printed by
`python luke_say.py`) and a test in normaliser_test.py.
"""
import re

# ---------------------------------------------------------------- names and terms: how to say them
# Left: as written (matched whole-word; case-sensitive when the key has a capital). Right: a respelling the voices read correctly.
# Keep this small and add to it when a name is heard wrong; it could later be loaded from a json file beside luke_vocab.json.
# Only what at least one of the two engines gets wrong is listed (results\names_phonemes.txt shows each entry's phonemes
# before and after, for Kokoro's misaki and Piper's espeak). Both already spell GPU, CPU, PCB, USB, API, URL, UI, HTML,
# TRS, JLC... correctly, and "A P I" would be read "a P I", so those are deliberately NOT here.
SAY = {
    "LUKE": "Luke",                    # misaki spells it out: L, U, K, E
    "ATLAS": "Atlas", "FAST": "fast", "DEEP": "deep", "CLAUDE": "Claude",
    "VRAM": "V ram",                   # espeak says "vram" as one syllable
    "JSON": "jason",                   # misaki spells J, S, O, N
    "GGUF": "G G U F",                 # espeak says "gee-guff"
    "ONNX": "onix", "CUDA": "kooda", "I2C": "I squared C", "SPI": "S P I", "UART": "you art", "ADC": "eigh D C", "OS": "O S",
    "README": "read me", "TODO": "to do", "OK": "okay",
    "STT": "speech to text", "TTS": "text to speech",
    "Qwen": "Kwen", "Qwen3": "Kwen three", "Qwen4": "Kwen four",      # both engines say "kyoo-wen"
    "KiCad": "key cad",                # both say "kai cad"
    "sherpa-onnx": "sherpa onix", "llama.cpp": "llama C P P", "OspreyBayModels": "Osprey Bay Models", "Yarrow-Panel": "Yarrow Panel",
    "stdin": "standard in", "stdout": "standard out",
    "vs": "versus", "vs.": "versus", "e.g.": "for example", "i.e.": "that is", "etc.": "et cetera", "approx.": "approximately",
    "w/": "with", "w/o": "without", "24/7": "twenty four seven",
}
# file endings: said after "dot". Letters are spaced so they are spelled; a lone "A" would be read as the word "a", so it is written "eigh".
EXT = {"py": "P Y", "pyw": "P Y W", "js": "J S", "ts": "T S", "json": "jason", "html": "H T M L", "css": "C S S", "md": "M D", "txt": "text",
       "exe": "E X E", "wav": "wave", "ps1": "P S one", "yml": "yaml", "yaml": "yaml", "toml": "T O M L", "onnx": "onix", "gguf": "G G U F",
       "svg": "S V G", "png": "P N G", "jpg": "jay peg", "jpeg": "jay peg", "pdf": "P D F", "csv": "C S V", "log": "log", "ini": "I N I",
       "cpp": "C P P", "c": "C", "h": "H", "rs": "R S", "go": "go", "sh": "S H", "bat": "bat", "zip": "zip", "bin": "bin", "jinja": "jinja",
       "kicad_pcb": "key cad P C B", "sch": "S C H", "gd": "G D", "cs": "C S", "uasset": "U asset", "db": "D B", "sql": "sequel", "xml": "X M L"}
UNITS = {  # written -> (singular, plural)
    "GB": ("gigabyte", "gigabytes"), "MB": ("megabyte", "megabytes"), "KB": ("kilobyte", "kilobytes"), "kB": ("kilobyte", "kilobytes"),
    "TB": ("terabyte", "terabytes"), "GiB": ("gigabyte", "gigabytes"), "MiB": ("megabyte", "megabytes"),
    "ms": ("millisecond", "milliseconds"), "s": ("second", "seconds"), "sec": ("second", "seconds"), "secs": ("second", "seconds"),
    "min": ("minute", "minutes"), "mins": ("minute", "minutes"), "h": ("hour", "hours"), "hr": ("hour", "hours"), "hrs": ("hour", "hours"),
    "W": ("watt", "watts"), "kW": ("kilowatt", "kilowatts"), "V": ("volt", "volts"), "mV": ("millivolt", "millivolts"), "A": ("amp", "amps"),
    "mA": ("milliamp", "milliamps"), "Hz": ("hertz", "hertz"), "kHz": ("kilohertz", "kilohertz"), "MHz": ("megahertz", "megahertz"),
    "GHz": ("gigahertz", "gigahertz"), "mm": ("millimetre", "millimetres"), "cm": ("centimetre", "centimetres"), "km": ("kilometre", "kilometres"),
    "kg": ("kilogram", "kilograms"), "px": ("pixel", "pixels"), "fps": ("frame a second", "frames a second"), "rpm": ("R P M", "R P M"),
    "tok/s": ("token a second", "tokens a second"), "t/s": ("token a second", "tokens a second"), "dB": ("decibel", "decibels"),
    "k": ("thousand", "thousand"), "K": ("thousand", "thousand"),
    "x": ("times", "times"), "%": ("percent", "percent"),
}
_ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
_TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()
_ORD = {"one": "first", "two": "second", "three": "third", "five": "fifth", "eight": "eighth", "nine": "ninth", "twelve": "twelfth"}
MONTHS = "January February March April May June July August September October November December".split()


def cardinal(n):
    n = int(n)
    if n < 0:
        return "minus " + cardinal(-n)
    if n < 20:
        return _ONES[n]
    if n < 100:
        return _TENS[n // 10] + (" " + _ONES[n % 10] if n % 10 else "")      # no hyphen: Piper runs "forty-six" together (heard as "4-6")
    if n < 1000:
        return _ONES[n // 100] + " hundred" + (" and " + cardinal(n % 100) if n % 100 else "")
    for size, name in ((10 ** 12, "trillion"), (10 ** 9, "billion"), (10 ** 6, "million"), (1000, "thousand")):
        if n >= size:
            rest = n % size
            return cardinal(n // size) + " " + name + ((" and " if rest < 100 else " ") + cardinal(rest) if rest else "")
    return str(n)


def ordinal(n):
    w = cardinal(n)
    head, sep, last = w.rpartition(" ")
    if last in _ORD:
        last = _ORD[last]
    elif last.endswith("y"):
        last = last[:-1] + "ieth"
    else:
        last += "th"
    return head + sep + last


def year(n):
    n = int(n)
    if 2000 <= n <= 2009:
        return "two thousand" + (" and " + _ONES[n % 100] if n % 100 else "")
    if 1100 <= n <= 2099:
        a, b = divmod(n, 100)
        return cardinal(a) + " " + ("hundred" if b == 0 else "oh " + _ONES[b] if b < 10 else cardinal(b))
    return cardinal(n)


def number(s):
    """'15.9' -> 'fifteen point nine'; '1,250' -> 'one thousand two hundred and fifty'; '007' -> 'zero zero seven'."""
    s = s.replace(",", "")
    neg = s.startswith(("-", "−"))
    s = s.lstrip("-−")
    whole, _, frac = s.partition(".")
    if len(whole) > 1 and whole.startswith("0") or len(whole) > 15:
        out = " ".join(_ONES[int(c)] for c in whole)
    else:
        out = cardinal(whole or "0")
    if frac:
        out += " point " + " ".join(_ONES[int(c)] for c in frac)
    return ("minus " if neg else "") + out


_NUM = r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?"
_UNIT_RE = "|".join(sorted((re.escape(u) for u in UNITS if u != "%"), key=len, reverse=True))


def _unit(numtext, u):
    one = numtext.replace(",", "") in ("1", "1.0")
    return number(numtext) + " " + UNITS[u][0 if one else 1]


def _path(m):
    p = m.group(0).rstrip(".,;:!?)")
    tail = m.group(0)[len(p):]
    parts = [x for x in re.split(r"[\\/]+", p) if x]
    drive = ""
    if parts and re.fullmatch(r"[A-Za-z]:", parts[0]):
        drive = parts.pop(0)[0].upper()
    if not parts:
        return f"the {drive} drive{tail}"
    said = _name(parts[-1])
    if len(parts) >= 2:
        said += " in " + _name(parts[-2])
    if drive:
        said += f" on {drive}"
    return said + tail


def _name(s):
    """A file or folder name: 'luke_server.py' -> 'luke server dot pie'; 'OspreyBayModels' -> 'Osprey Bay Models'."""
    if s in SAY:
        return SAY[s]
    m = re.fullmatch(r"(.+?)\.([A-Za-z0-9_]{1,10})", s)
    stem, ext = (m.group(1), m.group(2)) if m and (m.group(2).lower() in EXT or not m.group(2).isdigit()) and not re.fullmatch(r"[\d.]+", s) else (s, "")
    stem = re.sub(r"([a-z])([A-Z])", r"\1 \2", stem)
    stem = re.sub(r"[_\-.]+", " ", stem).strip()
    stem = " ".join(SAY.get(w, w.upper() if w in ("ui", "api", "gpu", "cpu", "pcb", "usb", "tts", "stt") else w) for w in stem.split())
    if ext:
        return f"{stem} dot {EXT.get(ext.lower(), ' '.join('eigh' if c == 'A' else c for c in ext.upper()))}"
    return stem


def _time(m):
    h, mi, ap = int(m.group(1)), int(m.group(2)), (m.group(4) or "").lower()
    if h > 23 or mi > 59:
        return m.group(0)
    if not ap:
        ap = "in the morning" if h < 12 else "in the afternoon" if h < 18 else "in the evening"
        if h == 0 and mi == 0:
            return "midnight"
        if h == 12 and mi == 0:
            return "noon"
        h = h % 12 or 12
    else:
        ap = "A M" if ap.startswith("a") else "P M"
    mins = "o'clock" if mi == 0 else ("oh " + _ONES[mi] if mi < 10 else cardinal(mi))
    if mi == 0 and ap in ("A M", "P M"):
        return f"{cardinal(h)} {ap}"
    return f"{cardinal(h)} {mins} {ap}"


def _iso_date(m):
    y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if not (1 <= mo <= 12 and 1 <= d <= 31):
        return m.group(0)
    return f"the {ordinal(d)} of {MONTHS[mo - 1]} {year(y)}"


def _fraction(m):
    a, b = int(m.group(1)), int(m.group(2))
    if b == 0 or a >= b or b > 10:
        return f"{number(m.group(1))} of {number(m.group(2))}"          # 17/18 checks, 5/3
    part = {2: "half", 4: "quarter"}.get(b, ordinal(b))
    if a == 1:
        return ("a " if b != 8 else "an ") + part
    return f"{cardinal(a)} {'halves' if b == 2 else part + 's'}"


def _say_table(t):
    keys = sorted(SAY, key=len, reverse=True)
    pat = r"(?<![A-Za-z0-9])(" + "|".join(re.escape(k) for k in keys) + r")(?![A-Za-z0-9])"
    return re.sub(pat, lambda m: SAY[m.group(1)], t)


def spoken(text):
    t = text
    # 1 leftovers of formatting ------------------------------------------------------------------------------------
    t = re.sub(r"```[\s\S]*?(?:```|$)", " ", t)                                  # a code block is never read out
    t = re.sub(r"<[^>\n]{1,80}>", " ", t)                                         # tags
    t = re.sub(r"https?://(?:www\.)?([^\s/]+)\S*", lambda m: "a link to " + m.group(1).replace(".", " dot "), t)
    t = re.sub(r"(?m)^\s*(?:[-*•·▪◦]|\d{1,2}[.)])\s+", "", t)                    # bullets and "1." at the start of a line
    t = re.sub(r"([^\s.,;:!?])[ \t]*\n+", r"\1. ", t)                             # a line that ends without a stop still ends
    t = re.sub(r"\[\[.*?\]\]", " ", t)                                           # an action line that got through
    t = re.sub(r"`([^`\n]+)`", r"\1", t)                                          # `code`
    t = re.sub(r"(?<![A-Za-z0-9])[*_~]{1,3}(?=\S)([^*~\n]+?)(?<=\S)[*_~]{1,3}(?![A-Za-z0-9])", r"\1", t)   # **bold**, _italic_ (never the _ inside a name)
    t = re.sub(r"\(\+(\d+) more\)", lambda m: f"and {cardinal(m.group(1))} more", t)
    t = re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200d]", "", t)        # emoji and dingbats
    t = t.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
    # 2 paths and file names (before numbers, so "v2.onnx" and "D:\\" are not broken up) -----------------------------
    t = re.sub(r"(?<![A-Za-z0-9])[A-Za-z]:[\\/](?:[^\s\\/:*?\"<>|,;]+(?: (?=[A-Z0-9][^\s\\/]*[\\/ ]|[A-Z][a-z]+\b))?[\\/]?)*", _path, t)
    t = re.sub(r"(?<![\w.])(?:\.{1,2}[\\/])?(?:[A-Za-z_][\w.\-]*\\)+[\w.\-]+", _path, t)                                     # relative, with backslashes
    t = re.sub(r"(?<![\w.])(?:[.~]{1,2}/)?(?:[A-Za-z_][\w.\-]*/)+[\w\-]+\.(?:" + "|".join(sorted(EXT, key=len, reverse=True)) + r")(?!\w)", _path, t)   # a/b/file.ext
    t = re.sub(r"(?<![\w.@])([A-Za-z][\w\-]*(?:\.[\w\-]+)*\.(?:" + "|".join(sorted(EXT, key=len, reverse=True)) + r"))(?![\w])",
               lambda m: _name(m.group(1)), t)
    # 3 names and terms ------------------------------------------------------------------------------------------------
    t = _say_table(t)
    t = re.sub(r"\b([a-z]+(?:_[a-z0-9]+)+)\b", lambda m: m.group(1).replace("_", " "), t)        # snake_case
    t = re.sub(r"\b([A-Z][a-z]+(?:[A-Z][a-z]+)+)\b", lambda m: re.sub(r"([a-z])([A-Z])", r"\1 \2", m.group(1)), t)   # CamelCase
    # 4 dates and times ------------------------------------------------------------------------------------------------
    t = re.sub(r"\b(\d{4})-(\d{2})-(\d{2})\b", _iso_date, t)
    t = re.sub(r"\b(\d{1,2}):(\d{2})(:\d{2})?(?:\s*([AaPp])\.?[Mm]\b)?(?![\d:])", _time, t)
    t = re.sub(r"\b(\d{1,2})(?:st|nd|rd|th)\b", lambda m: ordinal(m.group(1)), t)
    t = re.sub(r"\b(" + "|".join(m[:3] for m in MONTHS) + r")\.? (\d{1,2})\b(?!:)",
               lambda m: f"{next(x for x in MONTHS if x.startswith(m.group(1)))} the {ordinal(m.group(2))}", t)
    t = re.sub(r"\b((?:in|since|of|by|from|until|during) )((?:19|20)\d{2})\b", lambda m: m.group(1) + year(m.group(2)), t)
    # 5 numbers with something attached ---------------------------------------------------------------------------------
    t = re.sub(r"\bv(\d+(?:\.\d+)*)\b", lambda m: "version " + " point ".join(number(x) for x in m.group(1).split(".")), t)
    t = re.sub(r"(?<![\w.])(\d+)\.(\d+)\.(\d+)(?:\.(\d+))?(?!\w|\.\d)", lambda m: " point ".join(number(x) for x in m.groups() if x), t)   # 1.32.0
    t = re.sub(rf"({_NUM})\s?/\s?({_NUM})\s?({_UNIT_RE})\b", lambda m: f"{number(m.group(1))} of {_unit(m.group(2), m.group(3))}", t)   # 2.4/15.9 GB
    t = re.sub(rf"({_NUM})\s?°\s?([CF])?\b", lambda m: number(m.group(1)) + (" degree" if m.group(1) == "1" else " degrees")
               + (" Fahrenheit" if m.group(2) == "F" else ""), t)
    t = re.sub(rf"({_NUM})\s?%", lambda m: number(m.group(1)) + " percent", t)
    t = re.sub(rf"([$£€])\s?({_NUM})\b", lambda m: number(m.group(2)) + {"$": " dollars", "£": " pounds", "€": " euros"}[m.group(1)], t)
    t = re.sub(rf"(?<![\w.])({_NUM})\s?({_UNIT_RE})(?![A-Za-z0-9])", lambda m: _unit(m.group(1), m.group(2)), t)                        # 1.37s, 24W, 16 GB, 3x
    t = re.sub(rf"(?<![\w.])({_NUM})\s?[-–]\s?({_NUM})(?![\w.])", lambda m: f"{number(m.group(1))} to {number(m.group(2))}", t)           # 10-20
    t = re.sub(r"(?<![\w.])(\d+)\s?/\s?(\d+)(?![\w.]|\.\d)", _fraction, t)                                                               # 17/18, 1/2, 3/4
    t = re.sub(r"#\s?(\d+)\b", lambda m: "number " + number(m.group(1)), t)
    t = re.sub(rf"(?<![\w.]){_NUM}(?![\w]|\.\d)", lambda m: number(m.group(0)), t)                                                       # every remaining number
    # 6 symbols ----------------------------------------------------------------------------------------------------------
    for a, b in ((r"\s*(?:→|->|=>)\s*", " to "), (r"\s*≈\s*", " about "), (r"(?<!\w)~(?=\w)", "about "), (r"\s*(?:>=|≥)\s*", " at least "),
                 (r"\s*(?:<=|≤)\s*", " at most "), (r"\s+>\s+", " is more than "), (r"\s+<\s+", " is less than "), (r"\s*!=\s*", " is not "),
                 (r"\s+==?\s+", " equals "), (r"\s+\+\s+", " plus "), (r"\s*[×]\s*", " times "), (r"\s*÷\s*", " divided by "), (r"\s*±\s*", " plus or minus "),
                 (r"\s+&\s+", " and "), (r"(?<=\w)\s*/\s*(?=\w)", " or "), (r"@", " at "), (r"\s*[·•|]\s*", ", "), (r"\s+[—–]\s+|—", ", "),
                 (r"\s+-\s+", ", "), (r"\.{3}|…", ", "), (r"[\\^{}\[\]<>*_#`~=|]", " ")):
        t = re.sub(a, b, t)
    t = re.sub(r"\(([^()]{1,120})\)", r", \1,", t)                                # a short aside in brackets becomes a pause either side
    t = re.sub(r"\s+([,.;:!?])", r"\1", t)
    t = re.sub(r",(?:\s*,)+", ",", t)
    t = re.sub(r",\s*([.;:!?])", r"\1", t)
    t = re.sub(r"\s+", " ", t).strip(" ,")
    return t


RULES_DOC = [
    ("VRAM 2.4/15.9 GB", None), ("The GPU is at 46°C and 24W.", None), ("It took 1.37s, about 350 ms faster.", None), ("That is v5.9.", None),
    ("17 of 18 passed (94%).", None), ("17/18 checks are green.", None), ("Updated 2026-12-13 at 19:34.", None), ("Call me at 7:05 pm.", None),
    ("The fix is in luke_server.py.", None), ("It lives in D:\\Stone Under Harbor.", None), ("See D:\\LUKE\\interface\\ui\\index.html for details.", None),
    ("LUKE and ATLAS share the GPU; the PCB has MIDI on a TRS jack.", None), ("**Done.** The `README` is ~3x longer -> easier to read.", None),
    ("1. First item\n2. Second item\n- a bullet", None), ("CPU 12% · RAM 23.6/68.1 GB · GPU 0% at 43°C", None),
    ("Qwen3-14B runs at 85 tok/s on sherpa-onnx 1.32.0.", None), ("He said “go ahead” — then stopped…", None), ("OspreyBayModels and Yarrow-Panel are idle (+2 more).", None),
]

if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    for before, _ in RULES_DOC:
        print(f"{before!r}\n   -> {spoken(before)!r}")
