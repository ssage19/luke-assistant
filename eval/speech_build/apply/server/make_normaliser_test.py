"""Turns the study's normaliser_test.py (copied here unchanged) into the test of the installed luke_say.py."""
from pathlib import Path

F = Path(__file__).with_name("normaliser_test.py")
s = F.read_text(encoding="utf-8")


def rep(a, b):
    global s
    assert s.count(a) == 1, a
    s = s.replace(a, b)


rep('"""Checks for the proposed speech-text normaliser (luke_say.spoken). Run:  venv\\\\Scripts\\\\python.exe normaliser_test.py',
    '"""Checks for the installed speech-text normaliser (interface/luke_say.spoken): the study\'s 41 checks plus the ones added on\n'
    'installing (CAREFUL). Run:  interface/server-venv/Scripts/python.exe normaliser_test.py')
rep('from luke_say import spoken\n',
    'sys.path.insert(0, r"D:/LUKE/interface")\nimport luke_say\nfrom luke_say import spoken\n\n'
    '# the disk is replaced by a fixed list, so the checks do not depend on what is on this PC\n'
    'DISK = {"d:/stone under harbor", "d:/yarrow panel", "d:/luke", "d:/luke/interface", "d:/the anchored", "c:/program files", "c:/program files/git"}\n'
    'luke_say._exists = lambda p: p.replace("\\\\", "/").rstrip("/").lower() in DISK\n')
rep('bad = 0\n', r'''CAREFUL = [
    # a path with spaces must not swallow the word after it
    ("It lives in D:\\LUKE Then we can look.", "It lives in Luke on D Then we can look."),
    ("Open D:\\Stone Under Harbor Claude is waiting there.", "Open Stone Under Harbor on D Claude is waiting there."),
    ("Git is in C:\\Program Files\\Git Bash is separate.", "Git is in Git in Program Files on C Bash is separate."),
    ("I looked in D:\\The Anchored.", "I looked in The Anchored on D."),
    ("It is at D:\\Stone Under Harbor\\src\\main.py now.", "It is at main dot P Y in src on D now."),
    ("Not on this disk: E:\\Old Work Then it stops.", "Not on this disk: Old Work on E Then it stops."),
    ("Not on this disk: E:\\Old Work Files.", "Not on this disk: Old Work Files on E."),
    # a/b between words
    ("Use it for input/output and/or client/server work.", "Use it for input output and or client server work."),
    ("Answer yes/no.", "Answer yes no."),
    ("Disk I/O is N/A here.", "Disk I O is not applicable here."),
    # single letters after a number are not always units
    ("Phase 2 A new approach is needed.", "Phase two A new approach is needed."),
    ("Option 3 V looks better than 4 x.", "Option three V looks better than four x."),
    ("It drew 5V at 2A for 3 h.", "It drew five volts at two amps for three hours."),
    ("It took 1.37 s and 12 min.", "It took one point three seven seconds and twelve minutes."),
    # ranges and sums
    ("That leaves 10 - 4 = 6 items.", "That leaves ten, four equals six items."),
    ("Pages 3–5 and 10-20.", "Pages three to five and ten to twenty."),
    # comparisons are not tags; quoted lines
    ("If 5 < 7 and 9 > 3 then stop.", "If five is less than seven and nine is more than three then stop."),
    ("He wrote:\n> ship it\n> today", "He wrote: ship it. today"),
    ("Press <b>Enter</b> now.", "Press Enter now."),
    # dates with slashes
    ("Due 13/12/2026.", "Due the thirteenth of December twenty twenty six."),
    ("Due 12/13/2026.", "Due December the thirteenth, twenty twenty six."),
    ("Due 5/6/2026.", "Due five, six, twenty twenty six."),
    # small things
    ("Apples, pears, etc. Then we stop.", "Apples, pears, et cetera. Then we stop."),
    ("Ask McDonald about JavaScript.", "Ask McDonald about Java Script."),
    ("ORRIN and SolWarrior are idle.", "Orrin and Sol Warrior are idle."),
    ("LUKE is ready, Mister Hale.", "Luke is ready, Mister Hale."),
]
SAME += [
    "He asked whether the client or the server should own it, and I said the server.",
    "Nothing else is open, and the last build passed.",
    "Luke, go to sleep.",
]
EXACT += CAREFUL
bad = 0
''')
F.write_text(s, encoding="utf-8", newline="\n")
print("test file written")
