"""The time parser (luke_when, 1.3): phrasings against fixed clocks, the repeating rules, the labels. Offline; local naive
datetimes are built on both sides, so the expectations hold in any time zone (the DST dates are those of
Europe/London, and what is checked there is the local wall-clock time).
    python t_when.py
"""
import datetime as dt
import sys
from pathlib import Path

IFACE = next(p for p in Path(__file__).resolve().parents if (p / "interface" / "luke_server.py").exists()) / "interface"
sys.path.insert(0, str(IFACE))
sys.stdout.reconfigure(encoding="utf-8")
import luke_when as W  # noqa: E402

ok = bad = 0


def check(cond, what):
    global ok, bad
    ok, bad = (ok + 1, bad) if cond else (ok, bad + 1)
    if not cond:
        print("FAIL", what, flush=True)


def T(*a):
    return dt.datetime(*a).timestamp()


def naive(t):
    return dt.datetime.fromtimestamp(t)


WED = T(2026, 12, 16, 10, 0)       # Wednesday 16 December 2026, 10:00
SUN = T(2026, 12, 20, 23, 50)      # Sunday 20 December 2026, 23:50


def at(text, now, want, rest=None, order="dmy"):
    r = W.parse(text, now, order)
    good = r["ok"] and r["at"] is not None and naive(r["at"]) == dt.datetime(*want)
    check(good, f"{text!r} at {naive(now):%a %H:%M} -> {naive(r['at']) if r['at'] else r} (want {dt.datetime(*want)})")
    if rest is not None:
        check(r["rest"] == rest, f"{text!r} rest {r['rest']!r} (want {rest!r})")


def after(text, now, secs, rest=None):
    r = W.parse(text, now, "dmy")
    check(r["ok"] and r["at"] is not None and abs(r["at"] - now - secs) < 1, f"{text!r} -> +{(r['at'] or 0) - now} (want +{secs})")
    if rest is not None:
        check(r["rest"] == rest, f"{text!r} rest {r['rest']!r}")


def rule(text, now, freq, tm, days=None, day=None):
    r = W.parse(text, now, "dmy")
    e = r["every"] or {}
    good = r["ok"] and e.get("freq") == freq and e.get("time") == tm and (days is None or e.get("days") == days) \
        and (day is None or e.get("day") == day)
    check(good, f"{text!r} -> {e} (want {freq} {tm} {days or day or ''})")


def nope(text, now=WED):
    r = W.parse(text, now, "dmy")
    check(not r["ok"] and r["why"], f"{text!r} should not parse: {r}")


# ---------------------------------------------------------------- one time, Wednesday 10:00
at("at 5", WED, (2026, 12, 16, 17, 0))
at("at five", WED, (2026, 12, 16, 17, 0))
at("5pm", WED, (2026, 12, 16, 17, 0))
at("5 p.m.", WED, (2026, 12, 16, 17, 0))
at("5:30 pm", WED, (2026, 12, 16, 17, 30))
at("17:30", WED, (2026, 12, 16, 17, 30))
at("at 9", WED, (2026, 12, 16, 21, 0))                   # 09:00 has gone; 21:00 lies in 07..22
at("at 11", WED, (2026, 12, 16, 11, 0))
at("at 7", WED, (2026, 12, 16, 19, 0))
at("at 12", WED, (2026, 12, 16, 12, 0))
at("at 9am", WED, (2026, 12, 17, 9, 0))                  # a time already past today: tomorrow
at("noon", WED, (2026, 12, 16, 12, 0))
at("midday", WED, (2026, 12, 16, 12, 0))
at("midnight", WED, (2026, 12, 17, 0, 0))
at("at 0:30", WED, (2026, 12, 17, 0, 30))
at("at 09:00", WED, (2026, 12, 17, 9, 0))                # a leading zero fixes the hour
at("at 9.30", WED, (2026, 12, 16, 21, 30))
at("at 5 o'clock", WED, (2026, 12, 16, 17, 0))
at("five o'clock", WED, (2026, 12, 16, 17, 0))
at("at five thirty", WED, (2026, 12, 16, 17, 30))
at("half past five", WED, (2026, 12, 16, 17, 30))
at("half five", WED, (2026, 12, 16, 17, 30))
at("quarter past nine", WED, (2026, 12, 16, 21, 15))
at("quarter to six", WED, (2026, 12, 16, 17, 45))
at("ten past four", WED, (2026, 12, 16, 16, 10))
at("twenty to eleven", WED, (2026, 12, 16, 10, 40))
after("in 20 minutes", WED, 1200)
after("in twenty minutes", WED, 1200)
after("in twenty five minutes", WED, 1500)
after("in 90 minutes", WED, 5400)
after("in a minute", WED, 60)
after("in an hour", WED, 3600)
after("in 2 hours", WED, 7200)
after("in two hours", WED, 7200)
after("half an hour", WED, 1800)
after("in half an hour", WED, 1800)
after("in an hour and a half", WED, 5400)
after("in 2 hrs", WED, 7200)
at("tomorrow", WED, (2026, 12, 17, 9, 0))
at("tomorrow at 9", WED, (2026, 12, 17, 9, 0))
at("tomorrow at 3", WED, (2026, 12, 17, 15, 0))
at("tomorrow at 6am", WED, (2026, 12, 17, 6, 0))
at("tonight", WED, (2026, 12, 16, 20, 0))
at("tonight at 9", WED, (2026, 12, 16, 21, 0))
at("at 9 tonight", WED, (2026, 12, 16, 21, 0))
at("this evening", WED, (2026, 12, 16, 18, 0))
at("this afternoon", WED, (2026, 12, 16, 15, 0))
at("this afternoon at 2", WED, (2026, 12, 16, 14, 0))
at("tomorrow morning", WED, (2026, 12, 17, 9, 0))
at("tomorrow evening", WED, (2026, 12, 17, 18, 0))
at("tomorrow afternoon", WED, (2026, 12, 17, 15, 0))
at("at 7 in the evening", WED, (2026, 12, 16, 19, 0))
at("at 7 in the morning", WED, (2026, 12, 17, 7, 0))
at("on Friday", WED, (2026, 12, 18, 9, 0))
at("Friday at 4", WED, (2026, 12, 18, 16, 0))
at("friday morning", WED, (2026, 12, 18, 9, 0))
at("next Monday", WED, (2026, 12, 21, 9, 0))
at("next Friday", WED, (2026, 12, 25, 9, 0))             # the Friday of the following week
at("on Wednesday", WED, (2026, 12, 23, 9, 0))            # today's weekday, its default hour gone: next week
at("on Wednesday at 3", WED, (2026, 12, 16, 15, 0))      # still to come today
at("the day after tomorrow", WED, (2026, 12, 18, 9, 0))
at("in 2 days", WED, (2026, 12, 18, 9, 0))
at("in 3 days at 5pm", WED, (2026, 12, 19, 17, 0))
at("in a week", WED, (2026, 12, 23, 9, 0))
at("this weekend", WED, (2026, 12, 19, 9, 0))
at("next week", WED, (2026, 12, 21, 9, 0))
at("on 24 December", WED, (2026, 12, 24, 9, 0))
at("24 Dec", WED, (2026, 12, 24, 9, 0))
at("24th of December at 6pm", WED, (2026, 12, 24, 18, 0))
at("December 24th", WED, (2026, 12, 24, 9, 0))
at("dec 24 at 2pm", WED, (2026, 12, 24, 14, 0))
at("24/12", WED, (2026, 12, 24, 9, 0))
at("24/12 at 6pm", WED, (2026, 12, 24, 18, 0))
at("12/24", WED, (2026, 12, 24, 9, 0), order="mdy")
at("12/24", WED, (2026, 12, 24, 9, 0), order="dmy")      # no 24th month: read the other way round
at("3/1", WED, (2027, 1, 3, 9, 0), order="dmy")
at("3/1", WED, (2027, 3, 1, 9, 0), order="mdy")
at("on 1 January", WED, (2027, 1, 1, 9, 0))              # already past this year: next year's
at("on 10 December", WED, (2027, 12, 10, 9, 0))
at("2026-12-30", WED, (2026, 12, 30, 9, 0))
at("24 December 2027", WED, (2027, 12, 24, 9, 0))
at("Fri 18 Dec 17:00", WED, (2026, 12, 18, 17, 0))       # his own label said back
at("Tomorrow 09:00", WED, (2026, 12, 17, 9, 0))
at("Today 17:00", WED, (2026, 12, 16, 17, 0))

# ---------------------------------------------------------------- what is left of the words
at("remind me at five to call the garage", WED, (2026, 12, 16, 17, 0), rest="call the garage")
at("call the garage at 5pm tomorrow", WED, (2026, 12, 17, 17, 0), rest="call the garage")
at("feed the cat tonight", WED, (2026, 12, 16, 20, 0), rest="feed the cat")
at("on Friday about the boiler service", WED, (2026, 12, 18, 9, 0), rest="the boiler service")
after("in 20 minutes to check the oven", WED, 1200, rest="check the oven")
at("tomorrow morning that the parcel comes", WED, (2026, 12, 17, 9, 0), rest="the parcel comes")

# ---------------------------------------------------------------- Sunday 23:50
at("at 5", SUN, (2026, 12, 21, 17, 0))
at("tomorrow at 9", SUN, (2026, 12, 21, 9, 0))
at("next Monday", SUN, (2026, 12, 21, 9, 0))
at("on Sunday", SUN, (2026, 12, 27, 9, 0))
at("midnight", SUN, (2026, 12, 21, 0, 0))
at("at 11", SUN, (2026, 12, 21, 11, 0))
after("in 20 minutes", SUN, 1200)
r = W.parse("tonight", SUN, "dmy")
check(r["ok"] and r["at"] < SUN, "tonight at 23:50 is already past (add() refuses it)")

# ---------------------------------------------------------------- repeating
rule("every day at 8", WED, "daily", "08:00")
rule("every day", WED, "daily", "09:00")
rule("daily at 6pm", WED, "daily", "18:00")
rule("every weekday at 8:30", WED, "weekdays", "08:30")
rule("every weekend at 10", WED, "weekly", "10:00", days=[5, 6])
rule("every Monday at 9", WED, "weekly", "09:00", days=[0])
rule("every Monday and Thursday at 8", WED, "weekly", "08:00", days=[0, 3])
rule("every monday, wednesday and friday at 7am", WED, "weekly", "07:00", days=[0, 2, 4])
rule("on mondays at 9", WED, "weekly", "09:00", days=[0])
rule("every month on the 1st", WED, "monthly", "09:00", day=1)
rule("every month on the 15th at 10am", WED, "monthly", "10:00", day=15)
rule("on the 15th of every month", WED, "monthly", "09:00", day=15)
rule("every night at 2", WED, "daily", "02:00")
rule("every night at 11", WED, "daily", "23:00")
rule("every morning", WED, "daily", "09:00")
rule("every evening at 7", WED, "daily", "19:00")
r = W.parse("every weekday at 8:30 stand-up notes", WED, "dmy")
check(r["rest"] == "stand-up notes" and r["label"] == "every weekday at 08:30", f"rule rest and label: {r}")
check(W.parse("every Monday and Thursday at 8", WED)["label"] == "every Monday and Thursday at 08:00", "weekly label")
check(W.parse("every weekend at 10", WED)["label"] == "every weekend at 10:00", "weekend label")
check(W.parse("every month on the 1st", WED)["label"] == "every month on the 1st at 09:00", "monthly label")

# ---------------------------------------------------------------- nothing to read
nope("buy milk")
nope("")
nope("on 31 February")
# 2026-12-21 (validation): 29 February with no year is the next leap year's, not refused
at("on 29 February at 9", T(2027, 12, 1, 10, 0), (2028, 2, 29, 9, 0))
at("29th of February at 9", T(2026, 12, 16, 10, 0), (2028, 2, 29, 9, 0))
at("on 29 February at 9", T(2028, 1, 10, 10, 0), (2028, 2, 29, 9, 0))
nope("on 29 February 2027")
nope("read chapter 5")
check(W.parse("read chapter 5", WED)["rest"] == "read chapter 5", "no time: rest is the text")

# ---------------------------------------------------------------- next_after, every kind
fri = T(2026, 12, 18, 10, 0)
check(naive(W.next_after({"freq": "daily", "time": "08:00"}, WED)) == dt.datetime(2026, 12, 17, 8, 0), "daily, time gone today")
check(naive(W.next_after({"freq": "daily", "time": "11:00"}, WED)) == dt.datetime(2026, 12, 16, 11, 0), "daily, still today")
check(naive(W.next_after({"freq": "weekdays", "time": "08:30"}, fri)) == dt.datetime(2026, 12, 21, 8, 30), "weekdays skip the weekend")
check(naive(W.next_after({"freq": "weekly", "days": [2], "time": "09:00"}, WED)) == dt.datetime(2026, 12, 23, 9, 0), "weekly, today gone")
check(naive(W.next_after({"freq": "weekly", "days": [2], "time": "11:00"}, WED)) == dt.datetime(2026, 12, 16, 11, 0), "weekly, today later")
check(naive(W.next_after({"freq": "weekly", "days": [5, 6], "time": "10:00"}, WED)) == dt.datetime(2026, 12, 19, 10, 0), "weekend")
check(naive(W.next_after({"freq": "monthly", "day": 1, "time": "09:00"}, WED)) == dt.datetime(2027, 1, 1, 9, 0), "monthly 1st")
check(naive(W.next_after({"freq": "monthly", "day": 31, "time": "09:00"}, T(2027, 2, 1))) == dt.datetime(2027, 2, 28, 9, 0),
      "monthly 31st in February: its last day")
check(naive(W.next_after({"freq": "monthly", "day": 16, "time": "10:00"}, WED)) == dt.datetime(2027, 1, 16, 10, 0),
      "monthly: exactly now is not after now")
# daylight saving (Europe/London: 28 March 2027 forward, 31 October 2027 back): the wall clock is what counts
spring = T(2027, 3, 27, 12, 0)
t1 = W.next_after({"freq": "daily", "time": "09:00"}, spring)
t2 = W.next_after({"freq": "daily", "time": "09:00"}, t1)
check(naive(t1) == dt.datetime(2027, 3, 28, 9, 0) and naive(t2) == dt.datetime(2027, 3, 29, 9, 0), "daily across the spring change")
at("tomorrow at 9", spring, (2027, 3, 28, 9, 0))
autumn = T(2027, 10, 30, 12, 0)
t3 = W.next_after({"freq": "daily", "time": "01:30"}, autumn)
check(naive(t3).date() == dt.date(2027, 10, 31) and naive(t3).minute == 30, "daily 01:30 on the autumn change day")
t4 = W.next_after({"freq": "daily", "time": "08:00"}, W.next_after({"freq": "daily", "time": "08:00"}, autumn))
check(naive(t4) == dt.datetime(2027, 11, 1, 8, 0), "daily 08:00 after the autumn change")
after("in 2 hours", T(2027, 3, 28, 0, 30), 7200)        # an absolute duration, whatever the clock does

# ---------------------------------------------------------------- labels
check(W.label(T(2026, 12, 16, 17, 0), WED) == "Today 17:00", "label today")
check(W.label(T(2026, 12, 17, 9, 0), WED) == "Tomorrow 09:00", "label tomorrow")
check(W.label(T(2026, 12, 18, 17, 0), WED) == "Fri 18 Dec 17:00", "label another day")
check(W.label(T(2027, 1, 1, 9, 0), WED) == "Fri 1 Jan 2027 09:00", "label another year")
check(W.spoken(T(2026, 12, 16, 17, 0), WED) == "today at 17:00", "spoken today")
check(W.spoken(T(2026, 12, 17, 9, 0), WED) == "tomorrow at 09:00", "spoken tomorrow")
check(W.spoken(T(2026, 12, 18, 17, 0), WED) == "on Friday 18 December at 17:00", "spoken another day")
check(W.parse("at 5", WED)["label"] == "Today 17:00", "parse gives the label")
check(W.locale_order() in ("dmy", "mdy"), "the PC's date order is read")

print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
