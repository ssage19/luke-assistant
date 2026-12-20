"""Tests for interface\\luke_vocab.py. Uses a temp file, never the real luke_vocab.json.
   D:\\LUKE\\interface\\server-venv\\Scripts\\python.exe t_vocab.py"""
import json
import sys
import tempfile
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "interface"))
import luke_vocab as LV  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="luke_vocab_test_"))
REAL = LV.PATH
REAL_BEFORE = REAL.read_bytes() if REAL.exists() else None
count = [0, 0]


def fresh(name):
    f = TMP / (name + ".json")
    if f.exists():
        f.unlink()
    return LV.Vocab(f), f


def check(name, cond, detail=""):
    count[0 if cond else 1] += 1
    print(("PASS  " if cond else "FAIL  ") + name + (("   -> " + str(detail)) if detail != "" else ""))


# 1 "your panel" -> "Yarrow Panel"
v, f = fresh("t1")
got = v.learn("Luke, what's the status of your panel?", "Luke, what's the status of Yarrow Panel?")
check("01 learns your panel -> Yarrow Panel", [(x["heard"], x["meant"], x["n"]) for x in got] == [("your panel", "Yarrow Panel", 1)], got)

# 2 seen once and not on the word list: not applied
check("02 a fix seen once is not applied", v.apply("Luke, open your panel") == ("Luke, open your panel", []))

# 3 seen twice: applied, n bumped
got = v.learn("luke tell your panel to go ahead", "Luke, tell Yarrow Panel to go ahead")
out, used = v.apply("Luke, what did your panel say?")
check("03 seen twice: n=2 and applied", got[0]["n"] == 2 and out == "Luke, what did Yarrow Panel say?" and used[0]["heard"] == "your panel", (got, out))

# 4 trusted after one sighting when "meant" is on the word list
v, f = fresh("t4")
v.add_word("Vantor")
v.learn("Luke, what is ventor doing", "Luke, what is Vantor doing")
out, used = v.apply("and ventor is done.")
check("04 seen once but on the word list: applied", out == "and Vantor is done." and len(used) == 1, out)

# 5 a rewrite is not learned (long sentence, most of it changed)
v, f = fresh("t5")
got = v.learn("Luke, tell Yarrow Panel to go ahead with option two", "Luke, ask Stone Under Harbor whether the build finished yet")
check("05 a rewritten sentence is not learned", got == [] and v.fixes() == [], got)

# 6 a short different sentence is not learned either (does not sound alike)
got = v.learn("yes go ahead", "no cancel that")
got2 = v.learn("Luke, read the notes", "Luke, read the plan")
check("06 different words that do not sound alike are not learned", got == [] and got2 == [] and v.fixes() == [], (got, got2))

# 7 capitalisation: any case matches, the capitals of "meant" are kept
v, f = fresh("t7")
v.learn("open oath field", "open Oathfield"); v.learn("open oath field", "open Oathfield")
out, _ = v.apply("Open OATH Field now, then Oath   field again")
check("07 case-insensitive match, capitals of meant kept", out == "Open Oathfield now, then Oathfield again", out)

# 8 whole words only, unrelated text untouched
out, used = v.apply("He took an oath fieldwork is hard. Nothing else changes here, your panel included.")
check("08 whole words only; unrelated text untouched", used == [] and out == "He took an oath fieldwork is hard. Nothing else changes here, your panel included.", out)

# 9 a common word is stored with its neighbour, so "him" elsewhere is safe
v, f = fresh("t9")
for _ in range(2):
    got = v.learn("Luke, tell him to wait", "Luke, tell Orrin to wait")
out, _ = v.apply("Luke, tell him to wait, and give him the file")
check("09 him -> Orrin kept with its neighbour", got[0]["heard"] == "tell him" and got[0]["meant"] == "tell Orrin" and out == "Luke, tell Orrin to wait, and give him the file", (got, out))

# 10 wake-word safety: his name is never learned, never replaced
v, f = fresh("t10")
a = v.learn("Look, open the report", "Luke, open the report")
b = v.learn("tell luke to stop now", "tell Lucy to stop now")
f.write_text(json.dumps({"words": ["Lucas Arts"], "fixes": [{"heard": "look", "meant": "Lock", "n": 9, "t": 1}, {"heard": "luke", "meant": "Lucy", "n": 9, "t": 1},
                                                             {"heard": "hey look", "meant": "Hello", "n": 9, "t": 1}, {"heard": "duke open", "meant": "Dupe open", "n": 5, "t": 1}]}), encoding="utf-8")
v = LV.Vocab(f)
o1, _ = v.apply("Look, take a look at this")
o2, _ = v.apply("Hey look, take a look")
o3, _ = v.apply("Duke open the file")
o4, _ = v.apply("Luke, luke")
ok = a == [] and b == [] and o1 == "Look, take a Lock at this" and o2 == "Hey look, take a Lock" and o3 == "Duke open the file" and o4 == "Luke, luke"
check("10 wake word: not learned, and a sentence keeps starting with it", ok and all(LV.starts_with_wake(o) for o in (o1, o2, o3, o4)), (a, b, o1, o2, o3, o4))

# 11 bad characters and length
v, f = fresh("t11")
bad = ["<script>", "a/b", "semi;colon", "x" * 41, "", "   ", "...", "back\\slash", "new\nline$", 5, None, "tab\t{x}"]
res = [v.add_word(w) for w in bad]
good = [v.add_word(w) for w in ["  Yarrow   Panel ", "O\u2019Brien", "St. Mary-le-Bow 2", "x" * 40, "Zo\u00eb"]]
check("11 bad characters / too long refused, good ones cleaned",
      not any(r["ok"] for r in res) and all(r["ok"] for r in good) and v.words()[:3] == ["Yarrow Panel", "O'Brien", "St. Mary-le-Bow 2"], (res, v.words()))

# 12 duplicates (any case) are one entry; remove works
r1, r2 = v.add_word("yarrow panel"), v.remove_word("ZOË")
check("12 duplicate updates, remove_word", r1 == {"ok": True, "word": "yarrow panel", "added": False} and r2 is True and v.remove_word("nothing") is False
      and v.words().count("yarrow panel") == 1 and "Yarrow Panel" not in v.words() and "Zo\u00eb" not in v.words(), v.words())

# 13 limits: 80 words
v, f = fresh("t13")
rs = [v.add_word("word number %d" % i) for i in range(85)]
check("13 at most 80 words", sum(r["ok"] for r in rs) == 80 and len(v.words()) == 80 and not rs[80]["ok"], rs[80])

# 14 limits: 120 fixes, the most used survive, the newest is kept
v, f = fresh("t14")
v.learn("open zebrafone please", "open Zebraphone please"); v.learn("open zebrafone please", "open Zebraphone please")
for i in range(130):
    v.learn("open kwix%dy please" % i, "open Quix%dy please" % i)
fs = v.fixes()
check("14 at most 120 fixes; used and newest kept", len(fs) == 120 and any(x["heard"] == "zebrafone" and x["n"] == 2 for x in fs) and any(x["heard"] == "kwix129y" for x in fs), len(fs))

# 15 persistence across reload, utf-8-sig tolerated
v, f = fresh("t15")
v.add_word("Oathfield"); v.learn("open oath field", "open Oathfield")
v2 = LV.Vocab(f)
ok = v2.words() == ["Oathfield"] and v2.fixes()[0]["heard"] == "oath field" and v2.apply("go to oath field")[0] == "go to Oathfield"
f.write_bytes(b"\xef\xbb\xbf" + json.dumps({"words": ["Orrin", "Orrin", "bad<one>"], "fixes": [{"heard": "hime", "meant": "Orrin"}, {"heard": 3}, "x"]}).encode("utf-8"))
v3 = LV.Vocab(f)
check("15 survives reload; BOM file and junk entries tolerated", ok and v3.words() == ["Orrin"] and [x["heard"] for x in v3.fixes()] == ["hime"] and v3.apply("ask hime")[0] == "ask Orrin",
      (v2.words(), v3.words(), v3.fixes()))

# 16 a file edited by hand is picked up by an already-open Vocab; a broken file is set aside, not fatal
f.write_text(json.dumps({"words": ["Edited By Hand"], "fixes": []}), encoding="utf-8")
ok = v3.words() == ["Edited By Hand"]
f.write_text("{ this is not json", encoding="utf-8")
check("16 hand edit picked up; broken file does not crash", ok and v3.words() == [] and v3.add_word("Again")["ok"] and LV.Vocab(f).words() == ["Again"]
      and f.with_suffix(".bad.json").exists())

# 17 forget_fix; a different correction for the same sound starts again
v, f = fresh("t17")
v.learn("open ventor", "open Vantor"); v.learn("open ventor", "open Vantor")
x = v.learn("open ventor", "open Ventorr")
check("17 changed correction restarts at 1; forget_fix", x[0]["n"] == 1 and x[0]["meant"] == "Ventorr" and v.forget_fix("VENTOR") is True and v.fixes() == [] and v.forget_fix("ventor") is False, x)

# 18 hotwords: words, plus trusted "meant" only; never "Luke"
v, f = fresh("t18")
v.add_word("Vantor"); v.add_word("Luke")
v.learn("open oath field", "open Oathfield")                       # once: not trusted
v.learn("ask hime now", "ask Orrin now"); v.learn("ask hime now", "ask Orrin now")
hw = v.hotwords()
check("18 hotwords = words + trusted meant, no Luke", hw == ["Vantor", "Orrin"], hw)

# 19 apply on odd input; nothing changes when nothing matches; punctuation around a match is kept
v, f = fresh("t19")
v.learn("ask hime now", "ask Orrin now"); v.learn("ask hime now", "ask Orrin now")
check("19 odd input and punctuation", v.apply("") == ("", []) and v.apply(None) == (None, []) and v.apply("What time is it?") == ("What time is it?", [])
      and v.apply("(hime), \"Hime\"! hime's himex hime.txt")[0] == "(Orrin), \"Orrin\"! hime's himex hime.txt", v.apply("(hime), \"Hime\"! hime's himex hime.txt"))

# 20 several fixes in one sentence, longest first, no chaining of one fix into another
v, f = fresh("t20")
f.write_text(json.dumps({"words": [], "fixes": [{"heard": "oath", "meant": "Oat", "n": 2}, {"heard": "oath field", "meant": "Oathfield", "n": 2},
                                                  {"heard": "oathfield", "meant": "WRONG", "n": 2}, {"heard": "hime", "meant": "Orrin", "n": 2}]}), encoding="utf-8")
out, used = v.apply("Luke, tell hime the oath field oath is ready")
check("20 several fixes, longest first, no chaining", out == "Luke, tell Orrin the Oathfield Oat is ready" and len(used) == 3, out)

# 21 thread safety: concurrent writers lose nothing and leave valid json
v, f = fresh("t21")
errs = []


def work(k):
    try:
        for i in range(10):
            v.add_word("t%d w%d" % (k, i)); v.learn("open kwa%dx%d now" % (k, i), "open Qua%dx%d now" % (k, i)); v.apply("open kwa1x1 now"); v.hotwords()
    except Exception as e:  # noqa: BLE001
        errs.append(repr(e))


ts = [threading.Thread(target=work, args=(k,)) for k in range(6)]
[t.start() for t in ts]; [t.join() for t in ts]
d = json.loads(f.read_text(encoding="utf-8"))
check("21 six threads writing at once", not errs and len(d["words"]) == 60 and len(d["fixes"]) == 60, (errs, len(d["words"]), len(d["fixes"])))

# 22 module-level functions use luke_vocab.PATH (pointed at a temp file here), and the real file was never touched
LV.PATH = TMP / "module.json"
r = LV.add_word("Oathfield"); LV.learn("open oath field", "open Oathfield")
ok = r["ok"] and LV.words() == ["Oathfield"] and LV.apply("in oath field")[0] == "in Oathfield" and LV.hotwords() == ["Oathfield"] and LV.forget_fix("oath field") and LV.remove_word("oathfield") and LV.fixes() == []
LV.PATH = REAL
check("22 module functions; real luke_vocab.json untouched", ok and (REAL.read_bytes() if REAL.exists() else None) == REAL_BEFORE)

print("\n%d passed, %d failed   (temp files in %s)" % (count[0], count[1], TMP))
sys.exit(1 if count[1] else 0)
