"""Checks for the proposed speech-text normaliser (luke_say.spoken). Run:  venv\\Scripts\\python.exe normaliser_test.py

EXACT: the output must be exactly this.  SAME: ordinary sentences that must come through unchanged.
"""
import sys

from luke_say import spoken

sys.stdout.reconfigure(encoding="utf-8")

EXACT = [
    ("VRAM is at 2.4/15.9 GB.", "V ram is at two point four of fifteen point nine gigabytes."),
    ("The GPU is steady at 46°C.", "The GPU is steady at forty six degrees."),
    ("The first reply took 1.37s.", "The first reply took one point three seven seconds."),
    ("That landed in v5.9.", "That landed in version five point nine."),
    ("17 of 18 checks passed.", "seventeen of eighteen checks passed."),
    ("It scored 17/18 on the bench.", "It scored seventeen of eighteen on the bench."),
    ("Memory is 93% full, with roughly 5 GB free.", "Memory is ninety three percent full, with roughly five gigabytes free."),
    ("It drew 24W and ran 3x faster.", "It drew twenty four watts and ran three times faster."),
    ("Latency fell from 820 ms to 350 ms.", "Latency fell from eight hundred and twenty milliseconds to three hundred and fifty milliseconds."),
    ("The build finished at 19:34.", "The build finished at seven thirty four in the evening."),
    ("It was last changed on 2026-12-13.", "It was last changed on the thirteenth of December twenty twenty six."),
    ("The meeting is at 7:05 pm on Dec 13.", "The meeting is at seven oh five P M on December the thirteenth."),
    ("At 9:00 we start.", "At nine o'clock in the morning we start."),
    ("That was back in 2019.", "That was back in twenty nineteen."),
    ("It ran from 10-20 minutes each time.", "It ran from ten to twenty minutes each time."),
    ("The fix is in luke_server.py.", "The fix is in luke server dot P Y."),
    ("The notes are in luke_memory.json and system_prompt.md.", "The notes are in luke memory dot jason and system prompt dot M D."),
    ("It lives in D:\\Stone Under Harbor.", "It lives in Stone Under Harbor on D."),
    ("See D:\\LUKE\\interface\\ui\\index.html for the page.", "See index dot H T M L in UI on D for the page."),
    ("The file is interface\\luke_voice.py.", "The file is luke voice dot P Y in interface."),
    ("I found yarrowrackpanel.svg inside D:\\Yarrow Panel.", "I found yarrowrackpanel dot S V G inside Yarrow Panel on D."),
    ("ATLAS and LUKE share the machine.", "Atlas and Luke share the machine."),
    ("The PCB routes MIDI through a TRS jack.", "The PCB routes MIDI through a TRS jack."),
    ("OspreyBayModels is comparing Qwen3 with Claude.", "Osprey Bay Models is comparing Kwen three with Claude."),
    ("**Done.** The `README` is ~3x longer.", "Done. The read me is about three times longer."),
    ("It is *very* good and __bold__ too.", "It is very good and bold too."),
    ("CPU 12% · RAM 23.6/68.1 GB · GPU 0% at 43°C",
     "CPU twelve percent, RAM twenty three point six of sixty eight point one gigabytes, GPU zero percent at forty three degrees"),
    ("Three things:\n1. Close the browser\n2. Restart the build\n- then tell me", "Three things: Close the browser. Restart the build. then tell me"),
    ("Stone Under Harbor is waiting (+2 more).", "Stone Under Harbor is waiting and two more."),
    ("It needs 5 > 3 to hold & the rest follows.", "It needs five is more than three to hold and the rest follows."),
    ("Costs $5.50 or £3.", "Costs five point five zero dollars or three pounds."),
    ("See https://github.com/k2-fsa/sherpa-onnx/releases for it.", "See a link to github dot com for it."),
    ("It is 1/2 done, 3/4 tested.", "It is a half done, three quarters tested."),
    ("Use sherpa-onnx 1.32.0.", "Use sherpa onix one point thirty two point zero."),
]
SAME = [
    "Good evening, Mister Hale. Nothing is waiting on you right now.",
    "I'd go with the second option because it is much easier to reverse if the migration goes wrong.",
    "Sent to Yarrow Panel. It may ask you to confirm in its own window.",
    "Shall I tell that session to proceed, or would you rather look at the results first?",
    "It was \"Stone Under Harbor\", on D. You'd called it something else, and you confirmed it was the one you meant.",
    "Work in tank fractions per hour: pipe A adds a sixth, pipe B adds a quarter, and the drain removes a twelfth.",
    "Understood. Nothing was sent.",
]

bad = 0
for before, want in EXACT:
    got = spoken(before)
    ok = got == want
    bad += not ok
    print(("ok   " if ok else "FAIL ") + repr(before) + "\n       -> " + repr(got) + ("" if ok else "\n     want " + repr(want)))
for s in SAME:
    got = spoken(s)
    ok = got == s
    bad += not ok
    print(("ok   " if ok else "FAIL ") + "unchanged: " + repr(s) + ("" if ok else "\n       -> " + repr(got)))
again = [b for b, _ in EXACT if spoken(spoken(b)) != spoken(b)]
print("\nrunning it twice changes nothing:", "ok" if not again else f"FAIL for {again}")
print(f"\n{len(EXACT) + len(SAME) - bad} of {len(EXACT) + len(SAME)} pass")
sys.exit(1 if bad or again else 0)
