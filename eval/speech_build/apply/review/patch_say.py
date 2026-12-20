# Review fixes to interface\luke_say.py (2026-12-14). Each replacement must match exactly once. Run with any python.
import io
import sys

P = r"D:\LUKE\interface\luke_say.py"
s = io.open(P, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"
s = s.replace("\r\n", "\n")
n_done = 0


def rep(old, new):
    global s, n_done
    if s.count(old) != 1:
        sys.exit("patch_say: expected exactly one match, found %d for:\n%s" % (s.count(old), old[:160]))
    s = s.replace(old, new)
    n_done += 1


# ---- units -----------------------------------------------------------------------------------------------------
rep('''    "k": ("thousand", "thousand"), "K": ("thousand", "thousand"),
''', '''    "k": ("thousand", "thousand"), "K": ("K", "K"),                # "4K screen" is "four K"; "4.7k" is "four point seven k" (_unit)
    "Ω": ("ohm", "ohms"), "kΩ": ("kilohm", "kilohms"), "MΩ": ("megohm", "megohms"), "nF": ("nanofarad", "nanofarads"),
    "µF": ("microfarad", "microfarads"), "μF": ("microfarad", "microfarads"), "uF": ("microfarad", "microfarads"), "pF": ("picofarad", "picofarads"),
    "mAh": ("milliamp hour", "milliamp hours"), "Ah": ("amp hour", "amp hours"), "kWh": ("kilowatt hour", "kilowatt hours"), "mW": ("milliwatt", "milliwatts"),
    "Mbps": ("megabit a second", "megabits a second"), "Gbps": ("gigabit a second", "gigabits a second"), "kbps": ("kilobit a second", "kilobits a second"),
    "lb": ("pound", "pounds"), "lbs": ("pound", "pounds"),
''')

rep('''def _unit(numtext, u):
    one = numtext.replace(",", "") in ("1", "1.0")
    return number(numtext) + " " + UNITS[u][0 if one else 1]
''', '''def _unit(numtext, u, single=False):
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
''')

# ---- a date inside a file name ---------------------------------------------------------------------------------
rep('''    stem = re.sub(r"([a-z])([A-Z])", r"\\1 \\2", stem)
    stem = re.sub(r"[_\\-.]+", " ", stem).strip()
''', '''    stem = re.sub(r"([a-z])([A-Z])", r"\\1 \\2", stem)
    stem = re.sub(r"(?<!\\d)(\\d{4})[-_.](\\d{2})[-_.](\\d{2})(?!\\d)", lambda m: " " + _iso_date(m) + " ", stem)      # notes_2026-12-13.md
    stem = re.sub(r"[_\\-.]+", " ", stem)
    stem = re.sub(r"\\s+", " ", stem).strip()
''')

# ---- times: say only what is written -----------------------------------------------------------------------------
rep('''def _time(m):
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
''', '''def _time(m):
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
_RATIO_BEFORE = re.compile(r"(?i)\\b(?:ratios?|scores?|scored|odds|aspect|won|lost|wins?|beat|leads?|led|drew|draw|tied|scale|mix|mixed)\\b[^.!?\\n]{0,16}$")
_CALL_BEFORE = re.compile(r"(?i)\\b(?:call|phone|dial|ring|tel|telephone|number|text|fax)\\b[^.!?\\n]{0,20}$")


def _clock(m):
    if _RATIO_BEFORE.search(m.string[max(0, m.start() - 34):m.start()]):
        return m.group(0)
    return _time(m)
''')

rep('''    said = " dot ".join(" ".join(_ONES[int(c)] for c in x) for x in m.groups()[:4])
    return said + (f", port {number(m.group(5))}" if m.group(5) else "")
''', '''    said = "local host" if m.groups()[:4] == ("127", "0", "0", "1") else " dot ".join(_digits(x) for x in m.groups()[:4])
    return said + (f", port {pairs(m.group(5))}" if m.group(5) else "")
''')

# ---- money ---------------------------------------------------------------------------------------------------------
rep('''    whole, _, frac = m.group(2).replace(",", "").partition(".")
    if len(frac) != 2:
        return number(m.group(2)) + " " + name
    if int(whole) == 0 and int(frac):
        return f"{cardinal(frac)} {small}"
    return cardinal(whole) + " " + (name[:-1] if int(whole) == 1 else name) + (" " + cardinal(frac) if int(frac) else "")
''', '''    whole, _, frac = m.group(2).replace(",", "").partition(".")
    big = {"k": "thousand", "K": "thousand", "m": "million", "M": "million", "bn": "billion", "B": "billion"}.get(m.group(3) or "") or m.group(4)
    per = " a " if m.group(5) else ""                                    # $100/month
    if big:
        return f"{number(m.group(2))} {big} {name}{per}"                 # $1.5 million, $3.5k
    if len(frac) != 2:
        return number(m.group(2)) + " " + (name[:-1] if m.group(2) == "1" else name) + per
    if int(whole) == 0 and int(frac):
        return f"{cardinal(frac)} {small}{per}"
    return cardinal(whole) + " " + (name[:-1] if int(whole) == 1 else name) + (" " + cardinal(frac) if int(frac) else "") + per
''')

rep('''def _fraction(m):
''', '''def _out_of(m):
    """4.2/5 -> four point two out of five; 7/10 -> seven out of ten. Anything else is left for _fraction."""
    a, b = m.group(1), m.group(2)
    if "." in a or (b in ("5", "10", "100") and "." not in a and 2 <= int(a.replace(",", "")) <= int(b)):
        return f"{number(a)} out of {number(b)}"
    return m.group(0)


def _list_marks(t):
    """"1." or "2)" at the start of a line is dropped only when it is a list: the count runs on (1 with 2, or N after
    N-1). A lone "42. That is the answer." keeps its number: every piece handed to /speak looks like the start of a line."""
    marks = {int(x) for x in re.findall(r"(?m)^[ \\t]*(\\d{1,2})[.)][ \\t]+\\S", t)}

    def one(m):
        n = int(m.group(1))
        return "" if (n - 1) in marks or (n == 1 and 2 in marks) else m.group(0)
    return re.sub(r"(?m)^[ \\t]*(\\d{1,2})[.)][ \\t]+(?=\\S)", one, t)


def _dash(m):
    """A spaced dash between figures is a minus when the sentence is a sum ("3 – 1 = 2"); otherwise it is left alone."""
    s = m.string
    a = max(s.rfind(x, 0, m.start()) for x in (". ", "! ", "? ", "\\n"))
    ends = [i for i in (s.find(x, m.end()) for x in (". ", "! ", "? ", "\\n")) if i >= 0]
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
''')

# ---- spoken(): list marks --------------------------------------------------------------------------------------------
rep('''    t = re.sub(r"(?m)^\\s*(?:[-*•·▪◦]|\\d{1,2}[.)])\\s+", "", t)                    # bullets and "1." at the start of a line
''', '''    t = re.sub(r"(?m)^\\s*[-*•·▪◦]\\s+", "", t)                                    # bullets
    t = _list_marks(t)                                                            # "1." "2." of a list, never a lone "42."
''')

# ---- spoken(): a folder in the middle of a path may hold a space before a lower-case word ---------------------------
rep('''(?: (?=[A-Z0-9][^\\s\\\\/]*[\\\\/ ]|[A-Z][a-z]+\\b))?[\\\\/]?)*", _drive_path, t)''',
    '''(?: (?=[A-Z0-9][^\\s\\\\/]*[\\\\/ ]|[A-Z][a-z]+\\b|[^\\s\\\\/:*?\\"<>|,;]+[\\\\/]))?[\\\\/]?)*", _drive_path, t)''')

rep('''               lambda m: _name(m.group(1)), t)
    # 3 names and terms''', '''               lambda m: _name(m.group(1)), t)
    t = re.sub(r"(?<![\\w.)\\]'\\"])\\.([A-Za-z_][\\w\\-]{1,24})(?![\\w.])", lambda m: "dot " + _name(m.group(1)), t)      # .env, .gitignore
    # 3 names and terms''')

# ---- spoken(): dates and times ---------------------------------------------------------------------------------------
rep('''    t = re.sub(r"\\b(localhost):(\\d{2,5})\\b", lambda m: f"{m.group(1)} port {number(m.group(2))}", t)
    t = re.sub(r"\\b(\\d{1,2}):(\\d{2})(:\\d{2})?(?:\\s*([AaPp])\\.?[Mm]\\b)", _time, t)                                 # 7:05 pm
    t = re.sub(r"(?<![\\d:.])(\\d{2}):(\\d{2})(:\\d{2})?()(?![\\d:])", _time, t)                                         # 19:34, 09:30
    t = re.sub(r"(\\b(?i:at|by|until|till|since|before|after|around|about|from|to|past)\\s+)(\\d):(\\d{2})(?![\\d:])",
               lambda m: m.group(1) + _time(re.match(r"(\\d):(\\d{2})()()", m.group(2) + ":" + m.group(3))), t)          # at 9:00
''', '''    t = re.sub(r"\\b(localhost):(\\d{2,5})\\b", lambda m: f"local host, port {pairs(m.group(2))}", t)
    t = re.sub(r"\\b((?i:port|room|flight|gate|extension)\\s)(\\d{4})\\b(?![.,]\\d)", lambda m: m.group(1) + pairs(m.group(2)), t)   # port 8080
    t = re.sub(r"\\b(\\d{1,2}):(\\d{2})(:\\d{2})?(?:\\s*([AaPp])\\.?[Mm]\\b)", _time, t)                                 # 7:05 pm
    t = re.sub(r"(?<![\\w.:])(\\d{1,2}:\\d{2})\\s?[-–]\\s?(?=\\d{1,2}:\\d{2}(?![\\w:]))", r"\\1 to ", t)                    # 10:00-11:30
    t = re.sub(r"(?<![\\w.:])(\\d{1,2}):(\\d{2})(:\\d{2})?()(?!\\w|:\\d|\\.\\d)", _clock, t)                              # 7:42, 19:34, 1:02:03
''')

rep('''    t = re.sub(r"\\b(\\d{1,2})(?:st|nd|rd|th)\\b", lambda m: ordinal(m.group(1)), t)
    t = re.sub(r"\\b(" + "|".join(m[:3] for m in MONTHS) + r")\\.? (\\d{1,2})\\b(?!:)",
               lambda m: f"{next(x for x in MONTHS if x.startswith(m.group(1)))} the {ordinal(m.group(2))}", t)
''', '''    # one way of saying a date: "the thirteenth of December twenty twenty six", "December the thirteenth"
    t = re.sub(rf"\\b(\\d{{1,2}})(?:st|nd|rd|th)? ({_MON})\\b(?:,? ((?:19|20)\\d{{2}})\\b)?", _day_month, t)
    t = re.sub(rf"\\b({_MON})\\.? (\\d{{1,2}})(?:st|nd|rd|th)?\\b(?!:|\\.\\d|/)(?:,? ((?:19|20)\\d{{2}})\\b)?", _month_day, t)
    t = re.sub(rf"\\b({_MON}) ((?:19|20)\\d{{2}})\\b", lambda m: f"{_month(m.group(1))} {year(m.group(2))}", t)
    t = re.sub(r"\\b(\\d{1,2})(?:st|nd|rd|th)\\b", lambda m: ordinal(m.group(1)), t)
''')

# ---- spoken(): numbers -------------------------------------------------------------------------------------------------
rep('''    t = re.sub(r"\\b(RTX|GTX|RX) ?(\\d{2})(\\d{2})\\b",''', '''    t = re.sub(r"(?<![^\\s(])[-−](?=\\.?\\d)", "minus ", t)                                                # -5°C, (−7)
    t = re.sub(r"(?<=[\\d)])\\s([-–−])\\s(?=[\\d(])", _dash, t)                                           # 3 – 1 = 2
    t = re.sub(r"((?:>=|<=|==|~=|≥)\\s?|\\b(?:[Pp]ython|[Nn]ode|[Vv]ersion)\\s)(\\d+)\\.([1-9]\\d+)(?![\\w]|\\.\\d)",
               lambda m: f"{m.group(1)}{number(m.group(2))} point {number(m.group(3))}", t)                 # Python >= 3.10
    t = re.sub(r"(?<![\\w.\\-])(\\d{3})-(\\d{3})-(\\d{4})(?![\\w\\-])", lambda m: ", ".join(_digits(x) for x in m.groups()), t)   # a phone number
    t = re.sub(r"(?<![\\w.\\-])(\\d{3})-(\\d{4})(?![\\w\\-])", _phone, t)
    t = re.sub(r"\\b(RTX|GTX|RX) ?(\\d{2})(\\d{2})\\b",''')

rep('''    t = re.sub(rf"({_NUM})\\s?°\\s?([CF])?\\b", lambda m: number(m.group(1)) + (" degree" if m.group(1) == "1" else " degrees")
               + (" Fahrenheit" if m.group(2) == "F" else ""), t)
    t = re.sub(rf"({_NUM})\\s?%", lambda m: number(m.group(1)) + " percent", t)
    t = re.sub(rf"([$£€])\\s?({_NUM})\\b", _money, t)
    t = re.sub(rf"(?<![\\w.])({_NUM})(?:\\s?({_UNIT_SPACED})|({_UNIT_TIGHT}))(?![A-Za-z0-9])", lambda m: _unit(m.group(1), m.group(2) or m.group(3)), t)                        # 1.37s, 24W, 16 GB, 3x
    t = re.sub(rf"(?<![\\w.])({_NUM})(?:-|\\s?–\\s?)({_NUM})(?!\\w|\\.\\d)", lambda m: f"{number(m.group(1))} to {number(m.group(2))}", t)           # 10-20
    t = re.sub(r"(?<![\\w.])(\\d+)\\s?/\\s?(\\d+)(?!\\w|\\.\\d)", _fraction, t)                                                               # 17/18, 1/2, 3/4
''', '''    t = re.sub(rf"(?<![\\w.])(?<![A-Za-z0-9]-)({_NUM})(?:-|\\s?–\\s?)(?=(?:{_NUM})\\s?(?:{_UNIT_RE}|%|°)(?![A-Za-z0-9]))",
               lambda m: number(m.group(1)) + " to ", t)                                                    # 2-3 hrs, 5-10 min
    t = re.sub(rf"({_NUM})\\s?°(?:\\s?([CF])\\b)?", lambda m: number(m.group(1)) + (" degree" if m.group(1) == "1" else " degrees")
               + (" Fahrenheit" if m.group(2) == "F" else ""), t)
    t = re.sub(rf"({_NUM})\\s?%", lambda m: number(m.group(1)) + " percent", t)
    t = re.sub(rf"([$£€])\\s?({_NUM})(?:(k|K|M|m|bn|B)\\b|\\s(thousand|million|billion|trillion)\\b)?(\\s?/\\s?(?=[A-Za-z]))?", _money, t)
    t = re.sub(rf"(?<![\\w.])(?<![A-Za-z0-9]-)({_NUM})(?:([\\s\\-]?)({_UNIT_SPACED})|({_UNIT_TIGHT}))(?![A-Za-z0-9])",
               lambda m: _unit(m.group(1), m.group(3) or m.group(4), single=m.group(2) == "-"
                               or bool(re.search(r"(?i)(?:^|[\\s(])an?\\s$", m.string[max(0, m.start() - 4):m.start()]))), t)   # 1.37s, 24W, 16 GB, 3x, a 3.5mm jack
    t = re.sub(rf"(?<![\\w.])(?<![A-Za-z0-9]-)({_NUM})(?:-|\\s?–\\s?)({_NUM})(?!\\w|\\.\\d|-[A-Za-z])", lambda m: f"{number(m.group(1))} to {number(m.group(2))}", t)           # 10-20
    t = re.sub(rf"(?<![\\w./])({_NUM})\\s?/\\s?({_NUM})(?!\\w|\\.\\d|/)", _out_of, t)                                                        # 4.2/5, 7/10
    t = re.sub(r"(?<![\\w.])(\\d+)\\s?/\\s?(\\d+)(?!\\w|\\.\\d)", _fraction, t)                                                               # 17/18, 1/2, 3/4
    t = re.sub(r"(?<![\\w.])\\.(\\d+)(?![\\w.])", lambda m: "point " + _digits(m.group(1)), t)                                                # .5
''')

# ---- spoken(): symbols and tidy-up ---------------------------------------------------------------------------------------
rep('''    for a, b in ((r"\\s*(?:→|->|=>)\\s*", " to "),''', '''    t = re.sub(r"\\b([A-Z][\\w]*)\\s+>\\s+(?=[A-Z])", r"\\1, then ", t)                    # Settings > Voice: a way through menus, not a comparison
    for a, b in ((r"\\s*(?:→|->|=>)\\s*", " to "),''')
rep('''(r"\\s+&\\s+", " and "), (r"(?<=\\w)\\s*/\\s*(?=\\w)", " "),''', '''(r"\\s+&\\s+", " and "), (r"(?<=\\))\\s*/\\s*(?=[\\w(])", " over "), (r"(?<=\\w)\\s*/\\s*(?=\\w)", " "),''')
rep('''    t = re.sub(r"\\s+([,.;:!?])", r"\\1", t)
    t = re.sub(r",(?:\\s*,)+", ",", t)
    t = re.sub(r",\\s*([.;:!?])", r"\\1", t)
''', '''    t = re.sub(r"\\s+([,;:!?]|\\.(?!\\w))", r"\\1", t)                              # never close up the space before ".5" or ".env"
    t = re.sub(r",(?:\\s*,)+", ",", t)
    t = re.sub(r",\\s*([;:!?]|\\.(?!\\w))", r"\\1", t)
''')

rep('''  * "5 - 3" is not read as a range; "<" and ">" in a comparison are not taken for a tag; a quoted line's ">" is dropped.
''', '''  * "5 - 3" is not read as a range; "<" and ">" in a comparison are not taken for a tag; a quoted line's ">" is dropped.
Review fixes, 2026-12-14 (eval\\\\speech_build\\\\apply\\\\review): a clock time says only what is written ("6:45" has no
"in the morning"; a ratio needs a word like "ratio" or "score" before it); a leading "42." is kept unless the count
runs on like a list; minus is said; money takes "k", "million" and "/month"; ranges before a unit; "4.2/5" is "out of";
ports in pairs; one way of saying a date; ohms, farads and other bench units.
''')

io.open(P, "w", encoding="utf-8", newline="").write(s.replace("\n", nl))
print("patch_say: %d replacements applied" % n_done)
