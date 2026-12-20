"""Checks of luke_stt._repair (no model loaded)."""
import sys
IFACE = next(p for p in __import__("pathlib").Path(__file__).resolve().parents if (p / "interface" / "luke_server.py").exists()) / "interface"
sys.path.insert(0, str(IFACE))
sys.stdout.reconfigure(encoding="utf-8")
import luke_stt
CASES = [
    ("Luke, yes. Luke Luke Luke Luke.", "Luke, yes."),
    ("Luke, yes. Luke Luke Luke Luke Luke", "Luke, yes."),
    ("Luke Yes, Luke Luke Luke Luke Luke Luke Luke", "Luke Yes"),
    ("Luke? Yes. Luke Luke Luke Luke.", "Luke? Yes."),
    ("Luke no. Luke Luke", "Luke no."),
    ("Luke, yes. Luke Luke.", "Luke, yes."),
    ("Luke send it. Luke send it.", "Luke send it."),
    ("Luke send it. Luke send it. Luke send it.", "Luke send it."),
    ("Hey Luke stop. Hey Luke stop.", "Hey Luke stop."),
    ("Luke Luke Luke go to sleep", "Luke go to sleep"),
    ("Luke, Luke, go to sleep. Luke Luke", "Luke, go to sleep."),
    ("send it to send it send it", "send it"), ("send it to send it", "send it"), ("Send it. Send it.", "Send it."),
    ("Luke send it. Luke send it to Luke Luke Luke send it", "Luke send it."),
    ("Luke, send it send it, send it. Luke send it.", "Luke, send it."),
    ("Luke send it to send it send it. Luke send it.", "Luke send it."),
    ("Luke No. Luke Luke Luke. Luke No.", "Luke No."), ("Luke, yes. Luke, yes.", "Luke, yes."),
    ("Luke Luke- Luke what is 312 times 19.", "Luke what is 312 times 19."), ("Luke- Luke, stop.", "Luke, stop."),
    # must come through unchanged
    ("Luke, go to sleep.", None), ("Thanks, Luke.", None), ("That's all, Luke.", None), ("Luke, Luke's server is slow.", None),
    ("no, no", None), ("bye bye", None), ("Luke", None), ("", None), ("Luke, yes.", None),
    ("Luke, tell Luke Skywalker's session to carry on.", None), ("Luke, is it Luke or Luke-warm?", None),
    ("Luke, what is two plus two? Luke, what is three plus three?", None), ("send it to me.", None), ("Luke, send it to Luke.", None), ("Luke, two to two.", None), ("go to sleep", None), ("what time is it in Tokyo", None), ("Luke, tell Yarrow Panel to carry on and tell Stone Under Harbor to stop.", None), ("yes yes", None), ("Luke, I said send it, not delete it.", None), ("Luke, on and on and on it goes", None), ("Hey Luke, hey, stop.", None),
    ("Luke, again. Luke, again please.", None), ("Luke, say Luke.", None),
]
bad = 0
for t, want in CASES:
    got = luke_stt._repair(t)
    want = t if want is None else want
    ok = got == want
    bad += not ok
    print(("PASS " if ok else "FAIL "), repr(t), "->", repr(got), "" if ok else f"(wanted {want!r})")
# twice over gives the same
for t, _ in CASES:
    a = luke_stt._repair(t)
    if luke_stt._repair(a) != a:
        bad += 1; print("FAIL not stable:", repr(t))
print(f"{len(CASES) - bad if bad <= len(CASES) else 0} of {len(CASES)} pass" if not bad else f"{bad} FAILED")
sys.exit(1 if bad else 0)
