"""Prints what the installed normaliser makes of ordinary prose and awkward text, to be read by eye (no pass/fail)."""
import sys

sys.path.insert(0, r"D:/LUKE/interface")
import luke_say

sys.stdout.reconfigure(encoding="utf-8")
LINES = [
    "It scored 17/18. Then 3/4 of them passed.",
    "Good evening, Mister Hale. Three sessions are running; two questions and fifty-three items are waiting.",
    "Yarrow Panel has four questions for you. The first: \"Should the panel be 3U or 1U?\"",
    "I'd say it's about a 50/50 call - your choice.",
    "The server is at 127.0.0.1:8750 and the model on port 8080.",
    "He scored 3-1 in the first half.",
    "See section 2.3 for details, or e.g. the README, i.e. the notes.",
    "It costs $1,250.00, i.e. roughly £990.",
    "Read D:\\LUKE\\CLAUDE.md and interface\\README.md first.",
    "The file C:\\Users\\Public\\notes.txt is missing.",
    "Email me at someone@example.com.",
    "The ratio was 3:10 at 5 pm.",
    "x = 5 + 3, so x == 8 and y != 2.",
    "Use Ctrl+Alt+L or F9.",
    "It's C# and C++ code.",
    "The UE_5.9 folder holds Unreal Engine 5.9.",
    "Qwen3-14B and Qwen4-35B-A3B are loaded when chosen.",
    "| Name | Size |\n|---|---|\n| a.py | 3 KB |",
    "## Summary\n**Two** things:\n1. First\n2. Second",
    "Temperature is 72°F, humidity 40%.",
    "RTX 5080 with 16 GB; 24 cores at 4.2 GHz.",
    "It will take 2-3 hours, maybe 1.5x longer.",
    "On Dec 13 at 7 pm we ship v2.",
    "I am Luke, the Local Unified Knowledge Executive. LUKE for short.",
    "NEEDS YOU: Stone Under Harbor asks whether to DELETE the branch.",
    "Sent. OK?",
    "A/B testing and TCP/IP both work 24/7.",
    "The id is 4f53cda18c2b and the hash e1855c99.",
    "It weighs 5 kg, 30 cm wide, at 60 fps and 44.1 kHz.",
    "Oathfield's playtest is at 14:00; ATLAS runs at 09:30.",
    "100%",
    "…",
    "```\ncode only\n```",
]
for line in LINES:
    print(repr(line), "\n   ->", repr(luke_say.spoken(line)))
