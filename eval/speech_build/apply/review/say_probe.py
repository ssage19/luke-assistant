import sys
sys.path.insert(0, r"D:/LUKE/interface")
import luke_say
from luke_say import spoken
DISK = {"d:/stone under harbor", "d:/yarrow panel", "d:/luke", "d:/luke/interface", "d:/the anchored", "c:/program files", "c:/program files/git",
        "d:/ospreybaymodels", "d:/ospreybaymodels/luke models"}
luke_say._exists = lambda p: p.replace("\\", "/").rstrip("/").lower() in DISK
sys.stdout.reconfigure(encoding="utf-8")
CASES = [
    "42. That is the answer, Mr. Hale.", "12. Quick check: 3 times 4.", "The total is\n42. Nothing else.", "7) is the one I would pick.",
    "1. First item\n2. Second item\n3. Third", "Steps:\n1. Open it\n2. Close it", "2. Second item",
    "It is -5°C outside", "The change was -3.2%", "Temperature dropped by −7", "-3 dB", "feels like -1", "3 – 1 = 2", "(2 + 3 – 1)/12",
    "1/6 + 1/4 – 1/12", "1/6 + 1/4 − 1/12", "5 - 3 = 2", "pages 10 – 20", "It ran 10-20 times.",
    "It's 7:05.", "the build took 1:30", "1:02:03 elapsed", "It's 7:42.", "That was 8:15 this morning", "The 9:30 meeting moved to 2:15",
    "Dinner is at 6:45", "sunset at 4:21", "The call is at 11:30", "finished at 19:34:", "10:00-11:30", "the ratio was 3:10", "an aspect ratio of 16:10",
    "It is 12:00 now.", "at 09:30", "at 00:00", "The score was 4:30.", "16:9 screen",
    "$3.5k", "$1.5 million", "$100/month", "$1 a day", "$5k", "£1", "$5.50", "$0.99", "$1,250.00",
    "4K screen", "a 4K monitor", "i7-13700K", "32k context", "4.7k", "4.7kΩ", "220Ω", "100nF", "470µF", "3,000 mAh", "100 Mbps", "5.5 lb",
    "a.b.c.txt, .gitignore", "0.5, .5", "from .env", "See .gitignore", "555-1234", "Call 555-0142", "Call 555-123-4567", "claude-sonnet-4-5",
    "D:\\OspreyBayModels\\Luke models\\qwen3-14b.gguf", "scored 4.2/5", "7/10 for effort", "dropped 5° in 10 min", "2-3 hrs", "5-10 min", "10-20 ms",
    "It's in Settings > Voice", "Settings > Voice > Advanced", "5 > 3",
    "Port 8080 is closed", "127.0.0.1:8750", "localhost:8080", "port 3000", "port 51234", "192.168.1.10:8080",
    "13 December 2026", "released in 2025", "Dec 13", "December 13", "December 13, 2026", "13th December", "December 2026", "May I ask 13 people",
    "notes_2026-12-13.md", "a 3.5mm TRS", "a 5-min break", "16 GB are used", "Python >= 3.10", "Python 3.12 is fine", "version 1.5",
    "The answer is 3.10 exactly.", "He has 3 cats - all grey.", "Updated 2026-12-13 at 19:34.", "Wait... what?", "e.g. this", "I said no. 5 is enough.",
]
for c in CASES:
    print(repr(c), "\n    ->", repr(spoken(c)))
