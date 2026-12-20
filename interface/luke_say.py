"""Turn the text Luke is about to speak into words a voice can say. Standard library only.

Installed 2026-12-13 from eval\\speech_build\\tts\\luke_say.py (the speech study); checks are in
eval\\speech_build\\apply\\server\\normaliser_test.py. Changes made on installing, all to make a rule more careful:
  * a path with spaces ends where the disk says the folder ends ("D:\\LUKE Then ..." no longer swallows "Then");
  * "a/b" between words is read "a b", never "a or b" ("and/or", "input/output", "client/server");
  * single-letter units A, V, W, K, k, x count only when attached to the number ("24W", not "step 3 A new idea");
  * "5 - 3" is not read as a range; "<" and ">" in a comparison are not taken for a tag; a quoted line's ">" is dropped.
Review fixes, 2026-12-14 (eval\\speech_build\\apply\\review): a clock time says only what is written ("6:45" has no
"in the morning"; a ratio needs a word like "ratio" or "score" before it); a leading "42." is kept unless the count
runs on like a list; minus is said; money takes "k", "million" and "/month"; ranges before a unit; "4.2/5" is "out of";
ports in pairs; one way of saying a date; ohms, farads and other bench units.

  spoken("VRAM 2.4/15.9 GB at 46°C")  ->  "V ram two point four of fifteen point nine gigabytes at forty six degrees"

Meant to be called once, in luke_server.synth_wav(), so every voice and every caller (streamed replies, replies the
page words itself, the Settings preview) gets the same treatment. The page's forSpeech() keeps doing what it does
(titles, code blocks, links); this runs after it and must be harmless on text that is already plain.

Nothing here changes what is shown on screen. Rules are ordered; each has an example in RULES_DOC (printed by
`python luke_say.py`) and a test in normaliser_test.py.
"""
import json
import os
import re
import sys
from pathlib import Path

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
    "50/50": "fifty fifty", "C#": "C sharp", "C++": "C plus plus",
    "and/or": "and or", "I/O": "I O", "N/A": "not applicable", "km/h": "kilometres an hour",
    "ORRIN": "Orrin",                    # a project folder; misaki spells capitals out
}
# Optional additions without touching this file: interface\luke_say_names.json, {"as written": "as said", ...}.
try:
    _extra = Path(__file__).with_name("luke_say_names.json")
    if _extra.exists():
        SAY.update({str(k): str(v) for k, v in json.loads(_extra.read_text(encoding="utf-8")).items() if k and isinstance(v, str)})
except Exception as _e:  # noqa: BLE001
    print("luke_say: luke_say_names.json was not used:", _e, file=sys.stderr)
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
    "k": ("thousand", "thousand"), "K": ("K", "K"),                # "4K screen" is "four K"; "4.7k" is "four point seven k" (_unit)
    "Ω": ("ohm", "ohms"), "kΩ": ("kilohm", "kilohms"), "MΩ": ("megohm", "megohms"), "nF": ("nanofarad", "nanofarads"),
    "µF": ("microfarad", "microfarads"), "μF": ("microfarad", "microfarads"), "uF": ("microfarad", "microfarads"), "pF": ("picofarad", "picofarads"),
    "mAh": ("milliamp hour", "milliamp hours"), "Ah": ("amp hour", "amp hours"), "kWh": ("kilowatt hour", "kilowatt hours"), "mW": ("milliwatt", "milliwatts"),
    "Mbps": ("megabit a second", "megabits a second"), "Gbps": ("gigabit a second", "gigabits a second"), "kbps": ("kilobit a second", "kilobits a second"),
    "lb": ("pound", "pounds"), "lbs": ("pound", "pounds"),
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
_ATTACHED = ("A", "V", "W", "K", "k", "x")          # "24W", "3x": only when written against the number
_UNIT_SPACED = "|".join(sorted((re.escape(u) for u in UNITS if u != "%" and u not in _ATTACHED), key=len, reverse=True))
_UNIT_TIGHT = "|".join(_ATTACHED)
# words that begin a sentence rather than continue a folder name (used only for a path that is not on this disk)
_NOT_A_NAME = set("The Then It I He She We You They That This There These Those And But So If When While Is Was Are Has Have Had Please Shall Should Would Could Can Will Do Does Did Not Now Also Or For In On At To From With Mr Mister Sir Claude Luke Yes No Once After Before".split())


def _unit(numtext, u, single=False):
    """single: the quantity describes a thing ("a 3.5mm jack", "a 5-minute break"), so the unit is not plural."""
    if u == "k" and "." in numtext:
        return number(numtext) + " k"                                   # a 4.7k resistor
    one = single or numtext.replace(",", "") in ("1", "1.0")
    return number(numtext) + " " + UNITS[u][0 if one else 1]


def _digits(s):
    return " ".join(_ONES[int(c)] for c in s)


def pairs(s):
    """A four-digit number said the way a port or a room is: 8080 -> eighty eighty, 8750 -> eighty seven fifty."""
    if len(s) != 4 or s[0] == "0":
        return number(s) if not s.startswith("0") else _digits(s)
    a, b = int(s[:2]), int(s[2:])
    if b == 0:
        return cardinal(s) if s[1] == "0" else cardinal(a) + " hundred"
    return cardinal(a) + " " + ("oh " + _ONES[b] if b < 10 else cardinal(b))


def _exists(p):
    """Is this folder or file on the disk? Replaced in tests."""
    try:
        return os.path.exists(p)
    except Exception:  # noqa: BLE001
        return False


def _drive_path(m):
    """A path that starts with a drive. Its last part may hold spaces ("D:\\Stone Under Harbor"), and the words after a
    path may be capitalised too ("D:\\LUKE Then ..."). The disk decides where the name ends; for a path that is not on
    this disk the name ends before a word that ordinarily starts a sentence."""
    whole = m.group(0)
    p = whole.rstrip(".,;:!?)")
    tail = whole[len(p):]
    cut = max(p.rfind("\\"), p.rfind("/")) + 1
    head, words = p[:cut], p[cut:].split(" ")
    keep = len(words)
    if keep > 1:
        for k in range(len(words), 0, -1):
            if _exists(head + " ".join(words[:k]).rstrip(".,;:!?)")):
                keep = k
                break
        else:
            keep = next((i for i, w in enumerate(words) if i and w.strip(".,;:!?)") in _NOT_A_NAME), len(words))
    left = " ".join(words[keep:])
    return _path(head + " ".join(words[:keep])) + (" " + left if left else "") + tail


def _path(m):
    whole = m if isinstance(m, str) else m.group(0)
    p = whole.rstrip(".,;:!?)")
    tail = whole[len(p):]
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
    stem = re.sub(r"(?<!\d)(\d{4})[-_.](\d{2})[-_.](\d{2})(?!\d)", lambda m: " " + _iso_date(m) + " ", stem)      # notes_2026-12-13.md
    stem = re.sub(r"[_\-.]+", " ", stem)
    stem = re.sub(r"\s+", " ", stem).strip()
    stem = " ".join(SAY.get(w, w.upper() if w in ("ui", "api", "gpu", "cpu", "pcb", "usb", "tts", "stt") else w) for w in stem.split())
    if ext:
        return f"{stem} dot {EXT.get(ext.lower(), ' '.join('eigh' if c == 'A' else c for c in ext.upper()))}"
    return stem


def _time(m):
    """A clock time or a duration. Only what is written is said: "6:45" is "six forty five", with no part of the day.
    A part of the day is added only where the figures themselves give it (19:34, 09:30)."""
    h, mi, ap = int(m.group(1)), int(m.group(2)), (m.group(4) or "").lower()
    sec = int(m.group(3)[1:]) if m.group(3) else None
    if h > 23 or mi > 59 or (sec is not None and sec > 59):
        return m.group(0)
    if sec is not None and len(m.group(1)) == 1 and not ap:              # 1:02:03 is a length of time
        parts = [(h, "hour"), (mi, "minute"), (sec, "second")]
        return " ".join(f"{cardinal(v)} {w}{'' if v == 1 else 's'}" for v, w in parts if v) or "zero seconds"
    tail = f" and {cardinal(sec)} second{'' if sec == 1 else 's'}" if sec else ""
    if not ap:
        if h == 0 and mi == 0 and not sec:
            return "midnight"
        if h == 12 and mi == 0 and not sec:
            return "noon"
        told = len(m.group(1)) == 2 and (h >= 13 or m.group(1)[0] == "0")
        ap = ("in the morning" if h < 12 else "in the afternoon" if h < 18 else "in the evening") if told else ""
        if told:
            h = h % 12 or 12
    else:
        ap = "A M" if ap.startswith("a") else "P M"
    mins = "o'clock" if mi == 0 else ("oh " + _ONES[mi] if mi < 10 else cardinal(mi))
    if mi == 0 and ap in ("A M", "P M"):
        return f"{cardinal(h)} {ap}{tail}"
    return f"{cardinal(h)} {mins}{' ' + ap if ap else ''}{tail}"


# "the ratio was 3:10", "won 4:30": figures either side of a colon that are not a time
_RATIO_BEFORE = re.compile(r"(?i)\b(?:ratios?|scores?|scored|odds|aspect|won|lost|wins?|beat|leads?|led|drew|draw|tied|scale|mix|mixed)\b[^.!?\n]{0,16}$")
_CALL_BEFORE = re.compile(r"(?i)\b(?:call|phone|dial|ring|tel|telephone|number|text|fax)\b[^.!?\n]{0,20}$")


def _clock(m):
    if _RATIO_BEFORE.search(m.string[max(0, m.start() - 34):m.start()]):
        return m.group(0)
    return _time(m)


def _address(m):
    """127.0.0.1:8750 -> one two seven dot zero dot zero dot one, port ..."""
    if any(int(x) > 255 for x in m.groups()[:4]):
        return m.group(0)
    said = "local host" if m.groups()[:4] == ("127", "0", "0", "1") else " dot ".join(_digits(x) for x in m.groups()[:4])
    return said + (f", port {pairs(m.group(5))}" if m.group(5) else "")


def _money(m):
    """$5.50 -> five dollars fifty; $1,250.00 -> one thousand two hundred and fifty dollars; $0.99 -> ninety nine cents."""
    name, small = {"$": ("dollars", "cents"), "£": ("pounds", "pence"), "€": ("euros", "cents")}[m.group(1)]
    whole, _, frac = m.group(2).replace(",", "").partition(".")
    big = {"k": "thousand", "K": "thousand", "m": "million", "M": "million", "bn": "billion", "B": "billion"}.get(m.group(3) or "") or m.group(4)
    per = " a " if m.group(5) else ""                                    # $100/month
    if big:
        return f"{number(m.group(2))} {big} {name}{per}"                 # $1.5 million, $3.5k
    if len(frac) != 2:
        return number(m.group(2)) + " " + (name[:-1] if m.group(2) == "1" else name) + per
    if int(whole) == 0 and int(frac):
        return f"{cardinal(frac)} {small}{per}"
    return cardinal(whole) + " " + (name[:-1] if int(whole) == 1 else name) + (" " + cardinal(frac) if int(frac) else "") + per


def _iso_date(m):
    y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if not (1 <= mo <= 12 and 1 <= d <= 31):
        return m.group(0)
    return f"the {ordinal(d)} of {MONTHS[mo - 1]} {year(y)}"


def _slash_date(m):
    """13/12/2026 or 12/13/2026. When both could be the month the order is not guessed: the numbers are read as they stand."""
    a, b, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if a > 12 >= b >= 1 and a <= 31:
        return f"the {ordinal(a)} of {MONTHS[b - 1]} {year(y)}"
    if b > 12 >= a >= 1 and b <= 31:
        return f"{MONTHS[a - 1]} the {ordinal(b)}, {year(y)}"
    return f"{cardinal(a)}, {cardinal(b)}, {year(y)}"


def _out_of(m):
    """4.2/5 -> four point two out of five; 7/10 -> seven out of ten. Anything else is left for _fraction."""
    a, b = m.group(1), m.group(2)
    if "." in a or (b in ("5", "10", "100") and "." not in a and 2 <= int(a.replace(",", "")) <= int(b)):
        return f"{number(a)} out of {number(b)}"
    return m.group(0)


def _list_marks(t):
    """"1." or "2)" at the start of a line is dropped only when it is a list: the count runs on (1 with 2, or N after
    N-1). A lone "42. That is the answer." keeps its number: every piece handed to /speak looks like the start of a line."""
    marks = {int(x) for x in re.findall(r"(?m)^[ \t]*(\d{1,2})[.)][ \t]+\S", t)}

    def one(m):
        n = int(m.group(1))
        return "" if (n - 1) in marks or (n == 1 and 2 in marks) else m.group(0)
    return re.sub(r"(?m)^[ \t]*(\d{1,2})[.)][ \t]+(?=\S)", one, t)


def _dash(m):
    """A spaced dash between figures is a minus when the sentence is a sum ("3 – 1 = 2"); otherwise it is left alone."""
    s = m.string
    a = max(s.rfind(x, 0, m.start()) for x in (". ", "! ", "? ", "\n"))
    ends = [i for i in (s.find(x, m.end()) for x in (". ", "! ", "? ", "\n")) if i >= 0]
    sentence = s[max(a, 0):min(ends) if ends else len(s)]
    if m.group(1) == "−" or re.search(r"[+=×÷*]", sentence):
        return " minus "
    return m.group(0)


def _phone(m):
    if m.group(2)[0] == "0" or _CALL_BEFORE.search(m.string[max(0, m.start() - 30):m.start()]):
        return _digits(m.group(1)) + ", " + _digits(m.group(2))
    return m.group(0)


def _day_month(m):
    d = int(m.group(1))
    if not 1 <= d <= 31:
        return m.group(0)
    return f"the {ordinal(d)} of {_month(m.group(2))}" + (" " + year(m.group(3)) if m.group(3) else "")


def _month_day(m):
    d = int(m.group(2))
    if not 1 <= d <= 31:
        return m.group(0)
    return f"{_month(m.group(1))} the {ordinal(d)}" + (", " + year(m.group(3)) if m.group(3) else "")


def _month(s):
    return next(x for x in MONTHS if x.startswith(s[:3]))


_MON = "|".join(MONTHS) + "|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept|Sep|Oct|Nov|Dec"


def _fraction(m):
    a, b = int(m.group(1)), int(m.group(2))
    if b == 0 or a >= b or b > 12 or (a != 1 and b > 10):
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
    t = re.sub(r"</?[A-Za-z][^<>\n]{0,80}>", " ", t)                              # tags (not "5 < 7 and 9 > 3")
    t = re.sub(r"(?m)^[ \t]*\|?[ \t]*:?-{3,}[ \t:|\-]*$", "", t)                # the rule under a table's heading, or a line of dashes
    t = re.sub(r"(?m)^[ \t]*>+[ \t]?", "", t)                                    # the mark of a quoted line
    t = re.sub(r"https?://(?:www\.)?([^\s/]+)\S*", lambda m: "a link to " + m.group(1).replace(".", " dot "), t)
    t = re.sub(r"(?m)^\s*[-*•·▪◦]\s+", "", t)                                    # bullets
    t = _list_marks(t)                                                            # "1." "2." of a list, never a lone "42."
    t = re.sub(r"([^\s.,;:!?])[ \t]*\n+", r"\1. ", t)                             # a line that ends without a stop still ends
    t = re.sub(r"\[\[.*?\]\]", " ", t)                                           # an action line that got through
    t = re.sub(r"`([^`\n]+)`", r"\1", t)                                          # `code`
    t = re.sub(r"(?<![A-Za-z0-9])[*_~]{1,3}(?=\S)([^*~\n]+?)(?<=\S)[*_~]{1,3}(?![A-Za-z0-9])", r"\1", t)   # **bold**, _italic_ (never the _ inside a name)
    t = re.sub(r"\(\+(\d+) more\)", lambda m: f"and {cardinal(m.group(1))} more", t)
    t = re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200d]", "", t)        # emoji and dingbats
    t = t.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
    # 2 paths and file names (before numbers, so "v2.onnx" and "D:\\" are not broken up) -----------------------------
    t = re.sub(r"(?<![A-Za-z0-9])[A-Za-z]:[\\/](?:[^\s\\/:*?\"<>|,;]+(?: (?=[A-Z0-9][^\s\\/]*[\\/ ]|[A-Z][a-z]+\b|[^\s\\/:*?\"<>|,;]+[\\/]))?[\\/]?)*", _drive_path, t)
    t = re.sub(r"(?<![\w.])(?:\.{1,2}[\\/])?(?:[A-Za-z_][\w.\-]*\\)+[\w.\-]+", _path, t)                                     # relative, with backslashes
    t = re.sub(r"(?<![\w.])(?:[.~]{1,2}/)?(?:[A-Za-z_][\w.\-]*/)+[\w\-]+\.(?:" + "|".join(sorted(EXT, key=len, reverse=True)) + r")(?!\w)", _path, t)   # a/b/file.ext
    t = re.sub(r"(?<![\w.@])([A-Za-z][\w\-]*(?:\.[\w\-]+)*\.(?:" + "|".join(sorted(EXT, key=len, reverse=True)) + r"))(?![\w])",
               lambda m: _name(m.group(1)), t)
    t = re.sub(r"(?<![\w.)\]'\"])\.([A-Za-z_][\w\-]{1,24})(?![\w.])", lambda m: "dot " + _name(m.group(1)), t)      # .env, .gitignore
    # 3 names and terms ------------------------------------------------------------------------------------------------
    t = re.sub(r"\betc\.(?=\s+[A-Z]|\s*$)", "et cetera.", t)                    # at the end of a sentence the stop stays
    t = _say_table(t)
    t = re.sub(r"\b([a-z]+(?:_[a-z0-9]+)+)\b", lambda m: m.group(1).replace("_", " "), t)        # snake_case
    t = re.sub(r"\b([A-Z][a-z]+(?:[A-Z][a-z]+)+)\b", lambda m: m.group(1) if m.group(1).startswith(("Mc", "Mac")) else re.sub(r"([a-z])([A-Z])", r"\1 \2", m.group(1)), t)   # CamelCase
    # 4 dates and times ------------------------------------------------------------------------------------------------
    t = re.sub(r"\b(\d{4})-(\d{2})-(\d{2})\b", _iso_date, t)
    t = re.sub(r"(?<![\w./])(\d{1,2})/(\d{1,2})/(\d{4})(?![\w/])", _slash_date, t)
    t = re.sub(r"\b(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})(?::(\d{2,5}))?(?![\w.]\w)", _address, t)      # 127.0.0.1:8750
    t = re.sub(r"\b(localhost):(\d{2,5})\b", lambda m: f"local host, port {pairs(m.group(2))}", t)
    t = re.sub(r"\b((?i:port|room|flight|gate|extension)\s)(\d{4})\b(?![.,]\d)", lambda m: m.group(1) + pairs(m.group(2)), t)   # port 8080
    t = re.sub(r"\b(\d{1,2}):(\d{2})(:\d{2})?(?:\s*([AaPp])\.?[Mm]\b)", _time, t)                                 # 7:05 pm
    t = re.sub(r"(?<![\w.:])(\d{1,2}:\d{2})\s?[-–]\s?(?=\d{1,2}:\d{2}(?![\w:]))", r"\1 to ", t)                    # 10:00-11:30
    t = re.sub(r"(?<![\w.:])(\d{1,2}):(\d{2})(:\d{2})?()(?!\w|:\d|\.\d)", _clock, t)                              # 7:42, 19:34, 1:02:03
    t = re.sub(r"\b(\d{1,2})\s?([AaPp])\.?[Mm]\b", lambda m: f"{cardinal(m.group(1))} {m.group(2).upper()} M", t)   # 5 pm
    t = re.sub(r"(?<![\w.:])(\d{1,3}):(\d{1,3})(?![\w:]|\.\d)", lambda m: f"{number(m.group(1))} to {number(m.group(2))}", t)   # a ratio or a score, 3:10
    # one way of saying a date: "the thirteenth of December twenty twenty six", "December the thirteenth"
    t = re.sub(rf"\b(\d{{1,2}})(?:st|nd|rd|th)? ({_MON})\b(?:,? ((?:19|20)\d{{2}})\b)?", _day_month, t)
    t = re.sub(rf"\b({_MON})\.? (\d{{1,2}})(?:st|nd|rd|th)?\b(?!:|\.\d|/)(?:,? ((?:19|20)\d{{2}})\b)?", _month_day, t)
    t = re.sub(rf"\b({_MON}) ((?:19|20)\d{{2}})\b", lambda m: f"{_month(m.group(1))} {year(m.group(2))}", t)
    t = re.sub(r"\b(\d{1,2})(?:st|nd|rd|th)\b", lambda m: ordinal(m.group(1)), t)
    t = re.sub(r"\b((?:in|since|of|by|from|until|during) )((?:19|20)\d{2})\b", lambda m: m.group(1) + year(m.group(2)), t)
    # 5 numbers with something attached ---------------------------------------------------------------------------------
    t = re.sub(r"(?<![^\s(])[-−](?=\.?\d)", "minus ", t)                                                # -5°C, (−7)
    t = re.sub(r"(?<=[\d)])\s([-–−])\s(?=[\d(])", _dash, t)                                           # 3 – 1 = 2
    t = re.sub(r"((?:>=|<=|==|~=|≥)\s?|\b(?:[Pp]ython|[Nn]ode|[Vv]ersion)\s)(\d+)\.([1-9]\d+)(?![\w]|\.\d)",
               lambda m: f"{m.group(1)}{number(m.group(2))} point {number(m.group(3))}", t)                 # Python >= 3.10
    t = re.sub(r"(?<![\w.\-])(\d{3})-(\d{3})-(\d{4})(?![\w\-])", lambda m: ", ".join(_digits(x) for x in m.groups()), t)   # a phone number
    t = re.sub(r"(?<![\w.\-])(\d{3})-(\d{4})(?![\w\-])", _phone, t)
    t = re.sub(r"\b(RTX|GTX|RX) ?(\d{2})(\d{2})\b", lambda m: f"{m.group(1)} {cardinal(m.group(2))} {cardinal(m.group(3))}", t)   # RTX 5080
    t = re.sub(r"\bv(\d+(?:\.\d+)*)\b", lambda m: "version " + " point ".join(number(x) for x in m.group(1).split(".")), t)
    t = re.sub(r"(?<![\w.])(\d+)\.(\d+)\.(\d+)(?:\.(\d+))?(?!\w|\.\d)", lambda m: " point ".join(number(x) for x in m.groups() if x), t)   # 1.32.0
    t = re.sub(rf"({_NUM})\s?/\s?({_NUM})\s?({_UNIT_RE})\b", lambda m: f"{number(m.group(1))} of {_unit(m.group(2), m.group(3))}", t)   # 2.4/15.9 GB
    t = re.sub(rf"(?<![\w.])(?<![A-Za-z0-9]-)({_NUM})(?:-|\s?–\s?)(?=(?:{_NUM})\s?(?:{_UNIT_RE}|%|°)(?![A-Za-z0-9]))",
               lambda m: number(m.group(1)) + " to ", t)                                                    # 2-3 hrs, 5-10 min
    t = re.sub(rf"({_NUM})\s?°(?:\s?([CF])\b)?", lambda m: number(m.group(1)) + (" degree" if m.group(1) == "1" else " degrees")
               + (" Fahrenheit" if m.group(2) == "F" else ""), t)
    t = re.sub(rf"({_NUM})\s?%", lambda m: number(m.group(1)) + " percent", t)
    t = re.sub(rf"([$£€])\s?({_NUM})(?:(k|K|M|m|bn|B)\b|\s(thousand|million|billion|trillion)\b)?(\s?/\s?(?=[A-Za-z]))?", _money, t)
    t = re.sub(rf"(?<![\w.])(?<![A-Za-z0-9]-)({_NUM})(?:([\s\-]?)({_UNIT_SPACED})|({_UNIT_TIGHT}))(?![A-Za-z0-9])",
               lambda m: _unit(m.group(1), m.group(3) or m.group(4), single=m.group(2) == "-"
                               or bool(re.search(r"(?i)(?:^|[\s(])an?\s$", m.string[max(0, m.start() - 4):m.start()]))), t)   # 1.37s, 24W, 16 GB, 3x, a 3.5mm jack
    t = re.sub(rf"(?<![\w.])(?<![A-Za-z0-9]-)({_NUM})(?:-|\s?–\s?)({_NUM})(?!\w|\.\d|-[A-Za-z])", lambda m: f"{number(m.group(1))} to {number(m.group(2))}", t)           # 10-20
    t = re.sub(rf"(?<![\w./])({_NUM})\s?/\s?({_NUM})(?!\w|\.\d|/)", _out_of, t)                                                        # 4.2/5, 7/10
    t = re.sub(r"(?<![\w.])(\d+)\s?/\s?(\d+)(?!\w|\.\d)", _fraction, t)                                                               # 17/18, 1/2, 3/4
    t = re.sub(r"(?<![\w.])\.(\d+)(?![\w.])", lambda m: "point " + _digits(m.group(1)), t)                                                # .5
    t = re.sub(r"#\s?(\d+)\b", lambda m: "number " + number(m.group(1)), t)
    t = re.sub(rf"(?<![\w.])(?:{_NUM})(?![\w]|\.\d)", lambda m: number(m.group(0)), t)                                                       # every remaining number
    # 6 symbols ----------------------------------------------------------------------------------------------------------
    t = re.sub(r"\b([A-Z][\w]*)\s+>\s+(?=[A-Z])", r"\1, then ", t)                    # Settings > Voice: a way through menus, not a comparison
    for a, b in ((r"\s*(?:→|->|=>)\s*", " to "), (r"\s*≈\s*", " about "), (r"(?<!\w)~(?=\w)", "about "), (r"\s*(?:>=|≥)\s*", " at least "),
                 (r"\s*(?:<=|≤)\s*", " at most "), (r"\s+>\s+", " is more than "), (r"\s+<\s+", " is less than "), (r"\s*!=\s*", " is not "),
                 (r"\s+==?\s+", " equals "), (r"\s+\+\s+", " plus "), (r"\s*[×]\s*", " times "), (r"\s*÷\s*", " divided by "), (r"\s*±\s*", " plus or minus "),
                 (r"\s+&\s+", " and "), (r"(?<=\))\s*/\s*(?=[\w(])", " over "), (r"(?<=\w)\s*/\s*(?=\w)", " "), (r"@", " at "), (r"\s*[·•|]\s*", ", "), (r"\s+[—–]\s+|—", ", "),
                 (r"\s+-\s+", ", "), (r"\.{3}|…", ", "), (r"[\\^{}\[\]<>*_#`~=|]", " ")):
        t = re.sub(a, b, t)
    t = re.sub(r"\(([^()]{1,120})\)", r", \1,", t)                                # a short aside in brackets becomes a pause either side
    t = re.sub(r"\s+([,;:!?]|\.(?!\w))", r"\1", t)                              # never close up the space before ".5" or ".env"
    t = re.sub(r",(?:\s*,)+", ",", t)
    t = re.sub(r",\s*([;:!?]|\.(?!\w))", r"\1", t)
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
