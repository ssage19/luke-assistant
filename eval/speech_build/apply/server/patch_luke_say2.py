"""Second round on interface\\luke_say.py, from reading normaliser_probe.py's output. Each replacement must match once."""
from pathlib import Path

F = Path(r"D:\LUKE\interface\luke_say.py")
s = F.read_text(encoding="utf-8")
n = 0


def rep(old, new):
    global s, n
    assert s.count(old) == 1, (s.count(old), old[:70])
    s = s.replace(old, new)
    n += 1


# a sentence may end straight after a range or a fraction ("... 10-20." "... 17/18.")
rep('({_NUM})(?![\\w.])", lambda m: f"{number(m.group(1))} to {number(m.group(2))}", t)',
    '({_NUM})(?!\\w|\\.\\d)", lambda m: f"{number(m.group(1))} to {number(m.group(2))}", t)')
rep('(\\d+)\\s?/\\s?(\\d+)(?![\\w.]|\\.\\d)", _fraction, t)', '(\\d+)\\s?/\\s?(\\d+)(?!\\w|\\.\\d)", _fraction, t)')

# the study's last number rule lost its look-behind on the second alternative ("F9" came out "Fnine")
rep('    t = re.sub(rf"(?<![\\w.]){_NUM}(?![\\w]|\\.\\d)", lambda m: number(m.group(0)), t)',
    '    t = re.sub(rf"(?<![\\w.])(?:{_NUM})(?![\\w]|\\.\\d)", lambda m: number(m.group(0)), t)')

rep('    "and/or": "and or",', '    "50/50": "fifty fifty", "C#": "C sharp", "C++": "C plus plus",\n    "and/or": "and or",')

# table rules and horizontal rules are not read
rep('    t = re.sub(r"(?m)^[ \\t]*>+[ \\t]?", "", t)',
    '    t = re.sub(r"(?m)^[ \\t]*\\|?[ \\t]*:?-{3,}[ \\t:|\\-]*$", "", t)                # the rule under a table\'s heading, or a line of dashes\n'
    '    t = re.sub(r"(?m)^[ \\t]*>+[ \\t]?", "", t)')

# a clock time without am/pm needs a two-digit hour or a word that announces a time ("the ratio was 3:10" is left alone)
rep('    t = re.sub(r"\\b(\\d{1,2}):(\\d{2})(:\\d{2})?(?:\\s*([AaPp])\\.?[Mm]\\b)?(?![\\d:])", _time, t)\n',
    '    t = re.sub(r"\\b(\\d{1,3})\\.(\\d{1,3})\\.(\\d{1,3})\\.(\\d{1,3})(?::(\\d{2,5}))?(?![\\w.]\\w)", _address, t)      # 127.0.0.1:8750\n'
    '    t = re.sub(r"\\b(localhost):(\\d{2,5})\\b", lambda m: f"{m.group(1)} port {number(m.group(2))}", t)\n'
    '    t = re.sub(r"\\b(\\d{1,2}):(\\d{2})(:\\d{2})?(?:\\s*([AaPp])\\.?[Mm]\\b)", _time, t)                                 # 7:05 pm\n'
    '    t = re.sub(r"(?<![\\d:.])(\\d{2}):(\\d{2})(:\\d{2})?()(?![\\d:])", _time, t)                                         # 19:34, 09:30\n'
    '    t = re.sub(r"(\\b(?i:at|by|until|till|since|before|after|around|about|from|to|past)\\s+)(\\d):(\\d{2})(?![\\d:])",\n'
    '               lambda m: m.group(1) + _time(re.match(r"(\\d):(\\d{2})()()", m.group(2) + ":" + m.group(3))), t)          # at 9:00\n'
    '    t = re.sub(r"\\b(\\d{1,2})\\s?([AaPp])\\.?[Mm]\\b", lambda m: f"{cardinal(m.group(1))} {m.group(2).upper()} M", t)   # 5 pm\n')

rep('def _iso_date(m):',
    'def _address(m):\n'
    '    """127.0.0.1:8750 -> one two seven dot zero dot zero dot one, port ..."""\n'
    '    if any(int(x) > 255 for x in m.groups()[:4]):\n'
    '        return m.group(0)\n'
    '    said = " dot ".join(" ".join(_ONES[int(c)] for c in x) for x in m.groups()[:4])\n'
    '    return said + (f", port {number(m.group(5))}" if m.group(5) else "")\n'
    '\n\n'
    'def _money(m):\n'
    '    """$5.50 -> five dollars fifty; $1,250.00 -> one thousand two hundred and fifty dollars; $0.99 -> ninety nine cents."""\n'
    '    name, small = {"$": ("dollars", "cents"), "£": ("pounds", "pence"), "€": ("euros", "cents")}[m.group(1)]\n'
    '    whole, _, frac = m.group(2).replace(",", "").partition(".")\n'
    '    if len(frac) != 2:\n'
    '        return number(m.group(2)) + " " + name\n'
    '    if int(whole) == 0 and int(frac):\n'
    '        return f"{cardinal(frac)} {small}"\n'
    '    return cardinal(whole) + " " + (name[:-1] if int(whole) == 1 else name) + (" " + cardinal(frac) if int(frac) else "")\n'
    '\n\n'
    'def _iso_date(m):')

rep('    t = re.sub(rf"([$£€])\\s?({_NUM})\\b", lambda m: number(m.group(2)) + {"$": " dollars", "£": " pounds", "€": " euros"}[m.group(1)], t)',
    '    t = re.sub(rf"([$£€])\\s?({_NUM})\\b", _money, t)')

# graphics card model numbers are said in pairs
rep('    t = re.sub(r"\\bv(\\d+(?:\\.\\d+)*)\\b",',
    '    t = re.sub(r"\\b(RTX|GTX|RX) ?(\\d{2})(\\d{2})\\b", lambda m: f"{m.group(1)} {cardinal(m.group(2))} {cardinal(m.group(3))}", t)   # RTX 5080\n'
    '    t = re.sub(r"\\bv(\\d+(?:\\.\\d+)*)\\b",')

F.write_text(s, encoding="utf-8", newline="\n")
print(n, "replacements written")
