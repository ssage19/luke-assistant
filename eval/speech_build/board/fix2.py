from pathlib import Path
F = Path(r"D:\LUKE\interface\luke_projects.py")
s = F.read_text(encoding="utf-8")
old = r'''_MARK_MID = re.compile(r"^[^?]{0,80}?[:;]\s+\(?(?:\d{1,2}|[A-Za-z])\)\s+(?=\S)")   # "Open items: 1) Rename now?"'''
new = r'''_MARK_MID = re.compile(r"^[^?]{0,80}?[:;]\s+(?:[-*•–]|\(?(?:\d{1,2}|[A-Za-z])\))\s+(?=\S)")   # "Open items: 1) Rename now?", "Waiting on you: - Rename now?"'''
assert s.count(old) == 1
F.write_text(s.replace(old, new), encoding="utf-8", newline="\n")
T = Path(r"D:\LUKE\eval\speech_build\board\t_board_questions.py")
t = T.read_text(encoding="utf-8")
old = '''r = P.raw_questions('The installer shows the prompt'''
new = '''r = P.raw_questions("Until that's done the nightly won't run. Still waiting on you, whenever you're back: - The death to the back letting go of the sword: yes or no? "
                    "It clears seven of the nine places. - The plates: close as a stated limit, or re-make three pieces (a Tripo spend)? - 5.9: may I turn the analytics off?")
check("a dashed list after a heading (the shape of a real report): the heading is not part of the first question",
      r == ["The death to the back letting go of the sword: yes or no?", "The plates: close as a stated limit, or re-make three pieces (a Tripo spend)?",
            "5.9: may I turn the analytics off?"], r)

''' + old
assert t.count(old) == 1
T.write_text(t.replace(old, new), encoding="utf-8", newline="\n")
