from pathlib import Path
F = Path(r"D:\LUKE\interface\luke_projects.py")
s = F.read_text(encoding="utf-8")
def once(t, a, b):
    assert t.count(a) == 1, a
    return t.replace(a, b)
s = once(s, '''_REQUEST = re.compile(''', '''_MARK_END = re.compile(r"[:;,]?\s\(?\d{1,2}[.)]$")                  # "... for you: 1." (the split leaves the mark behind)
_MARK_MID = re.compile(r"^[^?]{0,80}?[:;]\s+\(?(?:\d{1,2}|[A-Za-z])\)\s+(?=\S)")   # "Open items: 1) Rename now?"
_REQUEST = re.compile(''')
s = once(s, '''        lead = _LEAD.match(o_s)
        is_item = led or bool(lead)
        led = False
''', '''        lead = _LEAD.match(o_s) or _MARK_MID.match(m_s)
        is_item = led or bool(lead)
        led = bool(_MARK_END.search(m_s))
''')
s = once(s, '''            o_s, m_s = o_s[lead.end():], _LEAD.sub("", m_s)
''', '''            o_s, m_s = o_s[lead.end():], m_s[lead.end():]
''')
F.write_text(s, encoding="utf-8", newline="\n")
T = Path(r"D:\LUKE\eval\speech_build\board\t_board_questions.py")
t = T.read_text(encoding="utf-8")
t = once(t, '''    n0 = CALLS["n"]
    old = row("Old", False)''', '''    n_old = lambda: sum('project="Old"' in p for p in CALLS["prompts"])      # noqa: E731
    n0 = n_old()
    old = row("Old", False)''')
t = once(t, '''and CALLS["n"] == n0, old and old["questions"])''', '''and n_old() == n0, old and old["questions"])''')
t = once(t, '''shown["questions"] == old["questions"] and CALLS["n"] == n0 + 1 and''', '''shown["questions"] == old["questions"] and n_old() == n0 + 1 and''')
t = once(t, '''(CALLS["n"] - n0, new["questions"]))''', '''(n_old() - n0, new["questions"]))''')
t = once(t, '''check("... and not again after that", CALLS["n"] == n0 + 1, CALLS["n"] - n0)''', '''check("... and not again after that", n_old() == n0 + 1, n_old() - n0)''')
T.write_text(t, encoding="utf-8", newline="\n")
