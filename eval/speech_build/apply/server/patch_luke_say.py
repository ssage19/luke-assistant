"""Turns the study's luke_say.py (copied unchanged to interface\\luke_say.py) into the installed version.
Each replacement must match exactly once.   python patch_luke_say.py
"""
from pathlib import Path

F = Path(r"D:\LUKE\interface\luke_say.py")
s = F.read_text(encoding="utf-8")
n = 0


def rep(old, new):
    global s, n
    assert s.count(old) == 1, (s.count(old), old[:70])
    s = s.replace(old, new)
    n += 1


rep('"""Proposed: turn the text Luke is about to speak into words a voice can say. Standard library only.',
    '"""Turn the text Luke is about to speak into words a voice can say. Standard library only.\n\n'
    'Installed 2026-12-13 from eval\\\\speech_build\\\\tts\\\\luke_say.py (the speech study); checks are in\n'
    'eval\\\\speech_build\\\\apply\\\\server\\\\normaliser_test.py. Changes made on installing, all to make a rule more careful:\n'
    '  * a path with spaces ends where the disk says the folder ends ("D:\\\\LUKE Then ..." no longer swallows "Then");\n'
    '  * "a/b" between words is read "a b", never "a or b" ("and/or", "input/output", "client/server");\n'
    '  * single-letter units A, V, W, K, k, x count only when attached to the number ("24W", not "step 3 A new idea");\n'
    '  * "5 - 3" is not read as a range; "<" and ">" in a comparison are not taken for a tag; a quoted line\'s ">" is dropped.')

rep('import re\n\n# ----', 'import json\nimport os\nimport re\nimport sys\nfrom pathlib import Path\n\n# ----')

rep('    "w/": "with", "w/o": "without", "24/7": "twenty four seven",\n}',
    '    "w/": "with", "w/o": "without", "24/7": "twenty four seven",\n'
    '    "and/or": "and or", "I/O": "I O", "N/A": "not applicable", "km/h": "kilometres an hour",\n'
    '    "ORRIN": "Orrin",                    # a project folder; misaki spells capitals out\n'
    '}\n'
    '# Optional additions without touching this file: interface\\luke_say_names.json, {"as written": "as said", ...}.\n'
    'try:\n'
    '    _extra = Path(__file__).with_name("luke_say_names.json")\n'
    '    if _extra.exists():\n'
    '        SAY.update({str(k): str(v) for k, v in json.loads(_extra.read_text(encoding="utf-8")).items() if k and isinstance(v, str)})\n'
    'except Exception as _e:  # noqa: BLE001\n'
    '    print("luke_say: luke_say_names.json was not used:", _e, file=sys.stderr)')

# units: single letters that are also ordinary words or labels must touch the number
rep('_UNIT_RE = "|".join(sorted((re.escape(u) for u in UNITS if u != "%"), key=len, reverse=True))',
    '_UNIT_RE = "|".join(sorted((re.escape(u) for u in UNITS if u != "%"), key=len, reverse=True))\n'
    '_ATTACHED = ("A", "V", "W", "K", "k", "x")          # "24W", "3x": only when written against the number\n'
    '_UNIT_SPACED = "|".join(sorted((re.escape(u) for u in UNITS if u != "%" and u not in _ATTACHED), key=len, reverse=True))\n'
    '_UNIT_TIGHT = "|".join(_ATTACHED)\n'
    '# words that begin a sentence rather than continue a folder name (used only for a path that is not on this disk)\n'
    '_NOT_A_NAME = set("The Then It I He She We You They That This There These Those And But So If When While Is Was Are Has Have Had Please '
    'Shall Should Would Could Can Will Do Does Did Not Now Also Or For In On At To From With Mr Mister Sir Claude Luke Yes No Once After Before".split())')

rep('def _path(m):\n    p = m.group(0).rstrip(".,;:!?)")\n    tail = m.group(0)[len(p):]\n',
    'def _exists(p):\n'
    '    """Is this folder or file on the disk? Replaced in tests."""\n'
    '    try:\n'
    '        return os.path.exists(p)\n'
    '    except Exception:  # noqa: BLE001\n'
    '        return False\n'
    '\n\n'
    'def _drive_path(m):\n'
    '    """A path that starts with a drive. Its last part may hold spaces ("D:\\\\Stone Under Harbor"), and the words after a\n'
    '    path may be capitalised too ("D:\\\\LUKE Then ..."). The disk decides where the name ends; for a path that is not on\n'
    '    this disk the name ends before a word that ordinarily starts a sentence."""\n'
    '    whole = m.group(0)\n'
    '    p = whole.rstrip(".,;:!?)")\n'
    '    tail = whole[len(p):]\n'
    '    cut = max(p.rfind("\\\\"), p.rfind("/")) + 1\n'
    '    head, words = p[:cut], p[cut:].split(" ")\n'
    '    keep = len(words)\n'
    '    if keep > 1:\n'
    '        for k in range(len(words), 0, -1):\n'
    '            if _exists(head + " ".join(words[:k]).rstrip(".,;:!?)")):\n'
    '                keep = k\n'
    '                break\n'
    '        else:\n'
    '            keep = next((i for i, w in enumerate(words) if i and w.strip(".,;:!?)") in _NOT_A_NAME), len(words))\n'
    '    left = " ".join(words[keep:])\n'
    '    return _path(head + " ".join(words[:keep])) + (" " + left if left else "") + tail\n'
    '\n\n'
    'def _path(m):\n'
    '    whole = m if isinstance(m, str) else m.group(0)\n'
    '    p = whole.rstrip(".,;:!?)")\n'
    '    tail = whole[len(p):]\n')

rep('    t = re.sub(r"<[^>\\n]{1,80}>", " ", t)                                         # tags',
    '    t = re.sub(r"</?[A-Za-z][^<>\\n]{0,80}>", " ", t)                              # tags (not "5 < 7 and 9 > 3")\n'
    '    t = re.sub(r"(?m)^[ \\t]*>+[ \\t]?", "", t)                                    # the mark of a quoted line')

rep('(?: (?=[A-Z0-9][^\\s\\\\/]*[\\\\/ ]|[A-Z][a-z]+\\b))?[\\\\/]?)*", _path, t)',
    '(?: (?=[A-Z0-9][^\\s\\\\/]*[\\\\/ ]|[A-Z][a-z]+\\b))?[\\\\/]?)*", _drive_path, t)')

rep('    t = _say_table(t)\n',
    '    t = re.sub(r"\\betc\\.(?=\\s+[A-Z]|\\s*$)", "et cetera.", t)                    # at the end of a sentence the stop stays\n'
    '    t = _say_table(t)\n')

rep('lambda m: re.sub(r"([a-z])([A-Z])", r"\\1 \\2", m.group(1)), t)   # CamelCase',
    'lambda m: m.group(1) if m.group(1).startswith(("Mc", "Mac")) else re.sub(r"([a-z])([A-Z])", r"\\1 \\2", m.group(1)), t)   # CamelCase')

rep('    t = re.sub(r"\\b(\\d{4})-(\\d{2})-(\\d{2})\\b", _iso_date, t)\n',
    '    t = re.sub(r"\\b(\\d{4})-(\\d{2})-(\\d{2})\\b", _iso_date, t)\n'
    '    t = re.sub(r"(?<![\\w./])(\\d{1,2})/(\\d{1,2})/(\\d{4})(?![\\w/])", _slash_date, t)\n')

rep('def _fraction(m):',
    'def _slash_date(m):\n'
    '    """13/12/2026 or 12/13/2026. When both could be the month the order is not guessed: the numbers are read as they stand."""\n'
    '    a, b, y = int(m.group(1)), int(m.group(2)), int(m.group(3))\n'
    '    if a > 12 >= b >= 1 and a <= 31:\n'
    '        return f"the {ordinal(a)} of {MONTHS[b - 1]} {year(y)}"\n'
    '    if b > 12 >= a >= 1 and b <= 31:\n'
    '        return f"{MONTHS[a - 1]} the {ordinal(b)}, {year(y)}"\n'
    '    return f"{cardinal(a)}, {cardinal(b)}, {year(y)}"\n'
    '\n\n'
    'def _fraction(m):')

rep('    t = re.sub(rf"(?<![\\w.])({_NUM})\\s?({_UNIT_RE})(?![A-Za-z0-9])", lambda m: _unit(m.group(1), m.group(2)), t)',
    '    t = re.sub(rf"(?<![\\w.])({_NUM})(?:\\s?({_UNIT_SPACED})|({_UNIT_TIGHT}))(?![A-Za-z0-9])", lambda m: _unit(m.group(1), m.group(2) or m.group(3)), t)')

rep('    t = re.sub(rf"(?<![\\w.])({_NUM})\\s?[-–]\\s?({_NUM})(?![\\w.])", lambda m: f"{number(m.group(1))} to {number(m.group(2))}", t)',
    '    t = re.sub(rf"(?<![\\w.])({_NUM})(?:-|\\s?–\\s?)({_NUM})(?![\\w.])", lambda m: f"{number(m.group(1))} to {number(m.group(2))}", t)')

rep('(r"(?<=\\w)\\s*/\\s*(?=\\w)", " or ")', '(r"(?<=\\w)\\s*/\\s*(?=\\w)", " ")')

F.write_text(s, encoding="utf-8", newline="\n")
print(n, "replacements written")
