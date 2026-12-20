"""Checks added by the review of the speech changes (2026-12-14), on interface/luke_say.spoken.
Run:  interface/server-venv/Scripts/python.exe normaliser_review_test.py"""
import sys

sys.path.insert(0, r"D:/LUKE/interface")
import luke_say
from luke_say import spoken

DISK = {"d:/luke", "d:/ospreybaymodels", "d:/ospreybaymodels/luke models"}
luke_say._exists = lambda p: p.replace("\\", "/").rstrip("/").lower() in DISK
sys.stdout.reconfigure(encoding="utf-8")

EXACT = [
    # a leading number is kept unless the count runs on like a list
    ("42. That is the answer, Mr. Hale.", "forty two. That is the answer, Mr. Hale."),
    ("12. Quick check: 3 times 4.", "twelve. Quick check: three times four."),
    ("The total is\n42. Nothing else.", "The total is. forty two. Nothing else."),
    ("2. Second item", "two. Second item"),
    ("1. First item\n2. Second item\n3. Third", "First item. Second item. Third"),
    ("Steps:\n1. Open it\n2. Close it", "Steps: Open it. Close it"),
    # minus
    ("It is -5°C outside", "It is minus five degrees outside"),
    ("The change was -3.2%", "The change was minus three point two percent"),
    ("Temperature dropped by −7", "Temperature dropped by minus seven"),
    ("-3 dB", "minus three decibels"),
    ("feels like -1", "feels like minus one"),
    ("3 – 1 = 2", "three minus one equals two"),
    ("5 - 3 = 2", "five minus three equals two"),
    ("(2 + 3 – 1)/12", "two plus three minus one, over twelve"),
    ("1/6 + 1/4 – 1/12", "a sixth plus a quarter minus a twelfth"),
    ("1/6 + 1/4 − 1/12", "a sixth plus a quarter minus a twelfth"),
    ("pages 10 – 20", "pages ten to twenty"),
    ("He has 3 cats - all grey.", "He has three cats, all grey."),
    # times and durations: only what is written
    ("It's 7:05.", "It's seven oh five."),
    ("It's 7:42.", "It's seven forty two."),
    ("That was 8:15 this morning", "That was eight fifteen this morning"),
    ("The 9:30 meeting moved to 2:15", "The nine thirty meeting moved to two fifteen"),
    ("Dinner is at 6:45", "Dinner is at six forty five"),
    ("sunset at 4:21", "sunset at four twenty one"),
    ("The call is at 11:30", "The call is at eleven thirty"),
    ("finished at 19:34:", "finished at seven thirty four in the evening:"),
    ("10:00-11:30", "ten o'clock to eleven thirty"),
    ("the build took 1:30", "the build took one thirty"),
    ("1:02:03 elapsed", "one hour two minutes three seconds elapsed"),
    ("at 09:30", "at nine thirty in the morning"),
    ("It is 12:00 now.", "It is noon now."),
    ("the ratio was 3:10", "the ratio was three to ten"),
    ("an aspect ratio of 16:10", "an aspect ratio of sixteen to ten"),
    ("The score was 4:30.", "The score was four to thirty."),
    ("16:9 screen", "sixteen to nine screen"),
    # money
    ("$3.5k", "three point five thousand dollars"),
    ("$1.5 million", "one point five million dollars"),
    ("$100/month", "one hundred dollars a month"),
    ("$1 a day", "one dollar a day"),
    ("$5k", "five thousand dollars"),
    ("$5.50", "five dollars fifty"),
    # K, bench units
    ("a 4K monitor", "a four K monitor"),
    ("i7-13700K", "i7-13700K"),
    ("4.7k", "four point seven k"),
    ("4.7kΩ", "four point seven kilohms"),
    ("220Ω", "two hundred and twenty ohms"),
    ("100nF", "one hundred nanofarads"),
    ("470µF", "four hundred and seventy microfarads"),
    ("3,000 mAh", "three thousand milliamp hours"),
    ("100 Mbps", "one hundred megabits a second"),
    ("5.5 lb", "five point five pounds"),
    ("a 3.5mm TRS", "a three point five millimetre TRS"),
    ("a 5-min break", "a five minute break"),
    ("16 GB are used", "sixteen gigabytes are used"),
    # other figures
    ("scored 4.2/5", "scored four point two out of five"),
    ("7/10 for effort", "seven out of ten for effort"),
    ("dropped 5° in 10 min", "dropped five degrees in ten minutes"),
    ("2-3 hrs", "two to three hours"),
    ("5-10 min", "five to ten minutes"),
    ("10-20 ms", "ten to twenty milliseconds"),
    ("It's in Settings > Voice", "It's in Settings, then Voice"),
    ("5 > 3", "five is more than three"),
    ("from .env", "from dot env"),
    ("a.b.c.txt, .gitignore", "a b c dot text, dot gitignore"),
    ("0.5, .5", "zero point five, point five"),
    ("Call 555-0142", "Call five five five, zero one four two"),
    ("Call 555-123-4567", "Call five five five, one two three, four five six seven"),
    ("claude-sonnet-4-5", "claude-sonnet-four-five"),
    ("D:\\OspreyBayModels\\Luke models\\qwen3-14b.gguf", "qwen3 14b dot G G U F in Luke models on D"),
    # shorter readings, one date style
    ("Port 8080 is closed", "Port eighty eighty is closed"),
    ("127.0.0.1:8750", "local host, port eighty seven fifty"),
    ("192.168.1.10:8080", "one nine two dot one six eight dot one dot one zero, port eighty eighty"),
    ("13 December 2026", "the thirteenth of December twenty twenty six"),
    ("Dec 13", "December the thirteenth"),
    ("December 13", "December the thirteenth"),
    ("December 13, 2026", "December the thirteenth, twenty twenty six"),
    ("released in 2025", "released in twenty twenty five"),
    ("May I ask 13 people", "May I ask thirteen people"),
    ("notes_2026-12-13.md", "notes the thirteenth of December twenty twenty six dot M D"),
    ("Python >= 3.10", "Python at least three point ten"),
    ("The answer is 3.10 exactly.", "The answer is three point one zero exactly."),
]
bad = 0
for before, want in EXACT:
    got = spoken(before)
    ok = got == want
    bad += not ok
    print(("ok   " if ok else "FAIL ") + repr(before) + "\n       -> " + repr(got) + ("" if ok else "\n     want " + repr(want)))
again = [b for b, _ in EXACT if spoken(spoken(b)) != spoken(b)]
print("\nrunning it twice changes nothing:", "ok" if not again else f"FAIL for {again}")
print(f"\n{len(EXACT) - bad} of {len(EXACT)} pass")
sys.exit(1 if bad or again else 0)
