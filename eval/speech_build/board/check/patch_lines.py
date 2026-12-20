"""Acceptance-check fix 1: raw_questions() keeps a line break as a sentence boundary where the layout means one,
and drops decoration (box rules, stars) from the front of a question. Backup: check\\before\\luke_projects.py."""
from pathlib import Path

p = Path(r"D:\LUKE\interface\luke_projects.py")
s = p.read_text(encoding="utf-8")

old1 = '''    t = " ".join(str(text or "").split())
    cut = len(t) > QUESTION_TAIL
    t = t[-QUESTION_TAIL:]
    masked = _COURTESY.sub(_blank, _URL_OR_CODE.sub(_blank, t))       # same length, so places still line up
    spans, at = [], 0
    for m in re.finditer(r"(?<=[.!?])\\s+", masked):
'''
new1 = '''    # A line break ends a sentence where the layout plainly says so (an empty line, a line that starts a list item or
    # a heading, the line after one ending in a colon): a heading or a path with no full stop is not part of the question.
    t = " ".join(_LINE_END.sub(" \\x02 ", str(text or "")).split())
    cut = len(t) > QUESTION_TAIL
    t = t[-QUESTION_TAIL:]
    masked = _COURTESY.sub(_blank, _URL_OR_CODE.sub(_blank, t))       # same length, so places still line up
    spans, at = [], 0
    for m in re.finditer(r"(?<=[.!?])\\s+|\\s*\\x02\\s*", masked):
'''
assert s.count(old1) == 1
s = s.replace(old1, new1)

old2 = '''        if lead:
            o_s, m_s = o_s[lead.end():], m_s[lead.end():]
        if "?" in m_s or _REQUEST.search(m_s):
'''
new2 = '''        if lead:
            o_s, m_s = o_s[lead.end():], m_s[lead.end():]
        if m_s.endswith(":") and "?" not in m_s:
            items.append(("", o_s, False))                            # a heading over what follows
        elif "?" in m_s or _REQUEST.search(m_s):
'''
assert s.count(old2) == 1
s = s.replace(old2, new2)

old3 = '''        q = _clip_words(sent, WORDS["question"])
        key = _qkey(q)
        if key and key not in seen:
'''
new3 = '''        q = _clip_words(_DECOR.sub("", sent), WORDS["question"])
        key = _qkey(q)
        if key and key not in seen:
'''
assert s.count(old3) == 1
s = s.replace(old3, new3)

old4 = '''def _qkey(q):
'''
new4 = '''_LINE_END = re.compile(r"[ \\t]*\\n(?:[ \\t]*\\n)+[ \\t]*|[ \\t]*\\n[ \\t]*(?=(?:[-*•–#]|\\(?(?:\\d{1,2}|[A-Za-z])[.)])\\s)|(?<=:)[ \\t]*\\n[ \\t]*")
_DECOR = re.compile(r"^[\\s\\u2500-\\u27bf=~_|>#]+")                    # box rules, blocks, stars and the like before the words


def _qkey(q):
'''
assert s.count(old4) == 1
s = s.replace(old4, new4)
p.write_text(s, encoding="utf-8", newline="\n")
print("patched")
