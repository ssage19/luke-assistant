"""Times in the user's words (1.3, tasks and reminders): "at five", "tomorrow morning", "in 20 minutes", "every weekday
at 8:30", "on 24 December". Standard library only; pure functions that take `now`, so the tests can fix the clock.

    parse(text, now=None, date_order=None) -> {"ok", "at", "every", "rest", "label", "why"}
        at      epoch seconds of the one time asked for (None for a repeating time or when nothing was understood)
        every   a repeating rule {"freq": "daily"|"weekdays"|"weekly"|"monthly", "days": [0..6] (Mon=0), "day": 1..31,
                "time": "HH:MM", "label": "every weekday at 08:30"} or None
        rest    the text with the time words taken out ("call the garage"), trimmed of "to", "about", "that"…
        label   "Today 17:00" / "Tomorrow 09:00" / "Fri 19 Dec 17:00", or the rule's label
        why     why nothing was understood ("" when ok)
    next_after(rule, after) -> epoch of the rule's next time after `after`
    label(t, now) -> "Today 17:00" | "Tomorrow 09:00" | "Fri 19 Dec 17:00" (plus the year when it is another year)
    spoken(t, now) -> "today at 17:00" | "tomorrow at 09:00" | "on Friday 19 December at 17:00"

The server owns every time (the page and the phone never parse dates). Local times are built as naive local datetimes
and turned into epochs with .timestamp(), so a daylight-saving change moves nothing but the clock.

An hour from 1 to 11 with no am/pm is the earliest time still to come whose hour lies between 07 and 22 ("at 5" is
17:00, "at 9" in the morning is 09:00 and in the evening 21:00), else the earliest; 12 is noon. A time already past
today with no day word means tomorrow. Day before month for "24/12" unless this PC's own date format puts the month first.
"""
import datetime as dt
import os
import re
import sys
import time

DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
DAY_SHORT = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november",
          "december")
MON_SHORT = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
_MON = {m: i + 1 for i, m in enumerate(MONTHS)}
_MON.update({m[:3]: i + 1 for i, m in enumerate(MONTHS)})
_MON["sept"] = 9
_MONTH_RE = r"(?:january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|jun|jul|aug|sept|sep|oct|nov|dec)"
_UNITS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9}
_NUMS = dict(_UNITS, ten=10, eleven=11, twelve=12, thirteen=13, fourteen=14, fifteen=15, sixteen=16, seventeen=17,
             eighteen=18, nineteen=19, twenty=20, thirty=30, forty=40, fifty=50, sixty=60)
_NUMW = r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty)"
_UNITW = r"(?:one|two|three|four|five|six|seven|eight|nine)"
_COUNT = rf"(?:\d+(?:\.\d+)?|(?:twenty|thirty|forty|fifty)[\s-]{_UNITW}|{_NUMW}|a couple of|a few|an?)"
_HOUR = r"(?:\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
_MINW = rf"(?:\d{{1,2}}|(?:twenty|thirty|forty|fifty)[\s-]{_UNITW}|{_NUMW})"
_ORD = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9,
        "tenth": 10, "fifteenth": 15, "twentieth": 20, "last": 31}
_DAY_RE = r"(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)"
_DAY_ANY = r"(?:mon|tue|tues|wed|thu|thur|thurs|fri|sat|sun)[a-z]*\.?"
PART_DEFAULT = {"morning": (9, 0), "afternoon": (15, 0), "evening": (18, 0), "night": (20, 0)}


def _num(s):
    s = str(s or "").strip().lower().replace("-", " ")
    if not s:
        return None
    if re.fullmatch(r"\d+(?:\.\d+)?", s):
        return float(s) if "." in s else int(s)
    if s in ("a", "an"):
        return 1
    if s == "a couple of":
        return 2
    if s == "a few":
        return 3
    parts = s.split()
    if len(parts) == 2 and parts[0] in _NUMS and parts[1] in _UNITS:
        return _NUMS[parts[0]] + _UNITS[parts[1]]
    return _NUMS.get(s)


def _ts(now):
    if now is None:
        return time.time()
    if isinstance(now, dt.datetime):
        return now.timestamp()
    return float(now)


def _hm(h, m):
    return f"{int(h):02d}:{int(m):02d}"


# ---------------------------------------------------------------- the PC's date order
_ORDER = {}


def locale_order():
    """'mdy' when this PC writes the month first (United States and a few others), else 'dmy'. Read once."""
    if "o" in _ORDER:
        return _ORDER["o"]
    order = "dmy"
    try:
        if sys.platform == "win32":
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\International") as k:
                fmt = str(winreg.QueryValueEx(k, "sShortDate")[0])
            m, d = fmt.find("M"), fmt.find("d")
            if m >= 0 and (d < 0 or m < d) and not fmt.lower().startswith("y"):
                order = "mdy"
        else:
            lang = os.environ.get("LC_ALL") or os.environ.get("LC_TIME") or os.environ.get("LANG") or ""
            if re.match(r"^[a-z]{2}_(US|PH|FM|MH|PW|BZ)\b", lang):
                order = "mdy"
    except Exception:  # noqa: BLE001
        pass
    _ORDER["o"] = order
    return order


# ---------------------------------------------------------------- labels
def label(t, now=None):
    """'Today 17:00' | 'Tomorrow 09:00' | 'Fri 19 Dec 17:00' ('Fri 19 Dec 2027 17:00' in another year)."""
    d, n = dt.datetime.fromtimestamp(float(t)), dt.datetime.fromtimestamp(_ts(now))
    hm = d.strftime("%H:%M")
    if d.date() == n.date():
        return "Today " + hm
    if d.date() == n.date() + dt.timedelta(days=1):
        return "Tomorrow " + hm
    year = f" {d.year}" if d.year != n.year else ""
    return f"{DAY_SHORT[d.weekday()]} {d.day} {MON_SHORT[d.month - 1]}{year} {hm}"


def spoken(t, now=None):
    """'today at 17:00' | 'tomorrow at 09:00' | 'on Friday 19 December at 17:00'."""
    d, n = dt.datetime.fromtimestamp(float(t)), dt.datetime.fromtimestamp(_ts(now))
    hm = d.strftime("%H:%M")
    if d.date() == n.date():
        return "today at " + hm
    if d.date() == n.date() + dt.timedelta(days=1):
        return "tomorrow at " + hm
    year = f" {d.year}" if d.year != n.year else ""
    return f"on {DAYS[d.weekday()].capitalize()} {d.day} {MONTHS[d.month - 1].capitalize()}{year} at {hm}"


def _ordinal(n):
    return f"{n}{'th' if 11 <= n % 100 <= 13 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def rule_label(rule):
    at = rule.get("time") or "09:00"
    f = rule.get("freq")
    if f == "daily":
        return f"every day at {at}"
    if f == "weekdays":
        return f"every weekday at {at}"
    if f == "monthly":
        d = int(rule.get("day") or 1)
        return f"every month on the {'last day' if d >= 31 else _ordinal(d)} at {at}"
    days = sorted(set(rule.get("days") or []))
    if days == [5, 6]:
        return f"every weekend at {at}"
    names = [DAYS[i].capitalize() for i in days]
    joined = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
    return f"every {joined} at {at}"


# ---------------------------------------------------------------- repeating times
def _matches(rule, d):
    f = rule.get("freq")
    if f == "daily":
        return True
    if f == "weekdays":
        return d.weekday() < 5
    if f == "weekly":
        return d.weekday() in (rule.get("days") or [])
    if f == "monthly":
        want = int(rule.get("day") or 1)
        nxt = (d.replace(day=28) + dt.timedelta(days=4)).replace(day=1)
        last = (nxt - dt.timedelta(days=1)).day
        return d.day == min(want, last)
    return False


def next_after(rule, after):
    """The rule's first time strictly after `after` (epoch). Built as a local naive datetime, so DST is safe."""
    after = _ts(after)
    try:
        h, m = (int(x) for x in str(rule.get("time") or "09:00").split(":"))
    except ValueError:
        h, m = 9, 0
    day = dt.datetime.fromtimestamp(after).date()
    for i in range(0, 800):
        d = day + dt.timedelta(days=i)
        if not _matches(rule, d):
            continue
        t = dt.datetime(d.year, d.month, d.day, h, m).timestamp()
        if t > after:
            return t
    return None


# ---------------------------------------------------------------- reading the words
class _Text:
    """The words being read: a lowercase copy in which what was understood is blanked out (same length, so the spans
    still point into the original for `rest`)."""

    def __init__(self, text):
        self.orig = str(text or "")
        low = self.orig.lower().replace("’", "'")
        self.low = low if len(low) == len(self.orig) else "".join(c.lower()[:1] or c for c in self.orig)
        self.work = self.low
        self.spans = []

    def find(self, pat):
        return re.search(pat, self.work)

    def take(self, m, group=0):
        a, b = m.span(group)
        self.work = self.work[:a] + " " * (b - a) + self.work[b:]
        self.spans.append((a, b))

    def rest(self):
        chars = list(self.orig)
        for a, b in self.spans:
            for i in range(a, b):
                chars[i] = " "
        s = re.sub(r"\s+", " ", "".join(chars)).strip()
        edge = r"(?:to|about|that|on|at|by|for|in|and|then|from|of|please|remind me|reminder|me|,|;|:|-|—|–)"
        for _ in range(6):
            s2 = re.sub(rf"^(?:{edge})(?:\s+|$)", "", s, flags=re.I).strip(" ,;:.-—–")
            s2 = re.sub(rf"(?:^|\s+)(?:{edge})$", "", s2, flags=re.I).strip(" ,;:-—–")
            if s2 == s:
                break
            s = s2
        return s.strip()


def _clock(h, m, ampm="", part=""):
    """-> (candidate hours, minutes): one hour when the words fix it, two (h and h+12) when they do not."""
    h, m = int(h), int(m)
    ampm = (ampm or "").replace(".", "")
    if ampm == "am":
        return [0 if h == 12 else h], m
    if ampm == "pm":
        return [12 if h == 12 else h + 12], m
    if h == 0 or h > 12:
        return [h % 24], m
    if part == "morning":
        return [0 if h == 12 else h], m
    if part in ("afternoon", "evening"):
        return [12 if h == 12 else h + 12], m
    if part == "night":
        if h == 12:
            return [0], m
        return ([h] if h <= 4 else [h + 12]), m
    if h == 12:
        return [12], m
    return [h, h + 12], m


def _pick(cands, now_dt, must_after=None):
    """The earliest candidate still to come whose hour is 07..22, else the earliest. cands: [datetime]."""
    future = sorted(c for c in cands if c > (must_after or now_dt))
    if not future:
        return None
    good = [c for c in future if 7 <= c.hour <= 22]
    return (good or future)[0]


def parse(text, now=None, date_order=None):
    now_ts = _ts(now)
    n = dt.datetime.fromtimestamp(now_ts)
    today = n.date()
    w = _Text(text)
    out = {"ok": False, "at": None, "every": None, "rest": "", "label": "", "why": ""}
    if not w.orig.strip():
        out["why"] = "There was no time in that."
        return out
    order = date_order or locale_order()

    # ------------------------------------------------------------ a time from now ("in 20 minutes", "half an hour")
    rel_days, delta = 0, None
    m = w.find(r"\b(?:in|after)\s+an?\s+hour\s+and\s+a\s+half\b")
    if m:
        delta = 90 * 60
        w.take(m)
    if delta is None:
        m = w.find(r"\b(?:in\s+|after\s+)?half\s+an?\s+hour\b")
        if m:
            delta = 30 * 60
            w.take(m)
    if delta is None:
        m = w.find(r"\b(?:in\s+|after\s+)?(?:a\s+)?quarter\s+of\s+an\s+hour\b")
        if m:
            delta = 15 * 60
            w.take(m)
    if delta is None:
        m = w.find(rf"\b(?:in|after)\s+({_COUNT})\s*(seconds?|secs?|minutes?|mins?|m|hours?|hrs?|h|days?|weeks?)\b"
                   r"(\s+and\s+a\s+half)?")
        if m:
            k = _num(m.group(1))
            unit = m.group(2)
            if k is not None:
                k = k + (0.5 if m.group(3) else 0)
                if unit.startswith("s"):
                    delta = k
                elif unit.startswith("m"):
                    delta = k * 60
                elif unit.startswith("h"):
                    delta = k * 3600
                elif unit.startswith("d"):
                    rel_days = int(k)
                else:
                    rel_days = int(k) * 7
                w.take(m)
    if delta is not None:
        if delta <= 0 or delta > 366 * 86400:
            out.update(rest=w.rest(), why="That is not a time I can set.")
            return out
        at = now_ts + delta
        out.update(ok=True, at=at, rest=w.rest(), label=label(at, now_ts))
        return out

    # ------------------------------------------------------------ repeating ("every weekday at 8:30")
    rule = None
    m = w.find(r"\b(?:every|each)\s+month\b(?:\s+on\s+the\s+(\d{1,2})(?:st|nd|rd|th)?|\s+on\s+the\s+(first|second|third|fourth|fifth|tenth|fifteenth|twentieth|last)(?:\s+day)?)?")
    if not m:
        m = w.find(r"\bmonthly\b(?:\s+on\s+the\s+(\d{1,2})(?:st|nd|rd|th)?|\s+on\s+the\s+(first|second|third|fourth|fifth|tenth|fifteenth|twentieth|last)(?:\s+day)?)?")
    if m:
        day = int(m.group(1)) if m.group(1) else _ORD.get(m.group(2) or "", 0)
        w.take(m)
        if not day:
            m2 = w.find(r"\bon\s+the\s+(\d{1,2})(?:st|nd|rd|th)\b")
            if m2:
                day = int(m2.group(1))
                w.take(m2)
        rule = {"freq": "monthly", "days": [], "day": max(1, min(31, day or today.day))}
    if not rule:
        m = w.find(r"\bon\s+the\s+(\d{1,2})(?:st|nd|rd|th)?\s+of\s+(?:every|each)\s+month\b")
        if m:
            rule = {"freq": "monthly", "days": [], "day": max(1, min(31, int(m.group(1))))}
            w.take(m)
    part = ""
    if not rule:
        m = w.find(rf"\b(?:every|each)\s+((?:{_DAY_RE})s?(?:\s*(?:,|and|&|or)\s*(?:{_DAY_RE})s?)*)\b")
        if not m:
            m = w.find(rf"\bon\s+((?:{_DAY_RE})s(?:\s*(?:,|and|&|or)\s*(?:{_DAY_RE})s?)*)\b")
        if m:
            days = sorted({DAYS.index(x) for x in re.findall(_DAY_RE, m.group(1))})
            rule = {"freq": "weekly", "days": days}
            w.take(m)
    if not rule:
        m = w.find(r"\b(?:every|each)\s+(day|weekday|week\s?day|weekend|night|morning|evening|afternoon|week)\b|\b(daily|nightly|weekdays)\b")
        if m:
            word = (m.group(1) or m.group(2)).replace(" ", "")
            if word in ("day", "daily"):
                rule = {"freq": "daily", "days": []}
            elif word in ("weekday", "weekdays"):
                rule = {"freq": "weekdays", "days": []}
            elif word == "weekend":
                rule = {"freq": "weekly", "days": [5, 6]}
            elif word == "week":
                rule = {"freq": "weekly", "days": [today.weekday()]}
            else:
                rule = {"freq": "daily", "days": []}
                part = "night" if word == "nightly" else word
            w.take(m)

    # ------------------------------------------------------------ a date ("on 24 December", "24/12", "Fri 19 Dec")
    date, why = None, ""

    def mkdate(y, mo, d, year_given):
        nonlocal why
        if year_given:
            try:
                return dt.date(y, mo, d)
            except ValueError:
                why = "That date doesn't exist."
                return None
        # No year: the next time that date comes round. 29 February said in a year without one is the next leap
        # year's (2026-12-21: it used to be refused).
        for yy in range(y, y + 9):
            try:
                x = dt.date(yy, mo, d)
            except ValueError:
                continue
            if x >= today:
                return x
        why = "That date doesn't exist."
        return None

    lead = rf"(?:(?:on|by|for)\s+)?(?:{_DAY_ANY},?\s+)?(?:the\s+)?"
    if not rule:
        m = w.find(r"\b(\d{4})-(\d{2})-(\d{2})\b")
        if m:
            date = mkdate(int(m.group(1)), int(m.group(2)), int(m.group(3)), True)
            w.take(m)
        if not date and not why:
            m = w.find(rf"\b{lead}(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?({_MONTH_RE})\b\.?(?:,?\s+(\d{{4}}))?")
            if m:
                y = int(m.group(3)) if m.group(3) else today.year
                date = mkdate(y, _MON[m.group(2)], int(m.group(1)), bool(m.group(3)))
                w.take(m)
        if not date and not why:
            m = w.find(rf"\b{lead}({_MONTH_RE})\.?\s+(?:the\s+)?(\d{{1,2}})(?:st|nd|rd|th)?\b(?:,?\s+(\d{{4}}))?")
            if m:
                y = int(m.group(3)) if m.group(3) else today.year
                date = mkdate(y, _MON[m.group(1)], int(m.group(2)), bool(m.group(3)))
                w.take(m)
        if not date and not why:
            # "a/b" is a date only when it reads like one: after on/by/for or a day name, with a year, or not
            # followed by a word ("1/2 kg flour", "the 50/50 split" are not dates). An impossible one is not a date either.
            m = w.find(rf"\b((?:on|by|for|until)\s+|(?:{_DAY_ANY}),?\s+)?(\d{{1,2}})/(\d{{1,2}})(?:/(\d{{2,4}}))?\b(?!/)")
            if m:
                after = w.work[m.end():].lstrip()
                nxt = re.match(r"[A-Za-z]+", after)
                looks = bool(m.group(1) or m.group(4)) or not nxt or nxt.group(0).lower() in (
                    "at", "around", "about", "by", "in", "on", "from", "morning", "afternoon", "evening", "night", "noon",
                    "midnight", "am", "pm", "and", "then", "please", "tonight", "to")
                a, b = int(m.group(2)), int(m.group(3))
                d_, mo = (b, a) if order == "mdy" else (a, b)
                if mo > 12 and d_ <= 12:
                    d_, mo = mo, d_
                yr = m.group(4)
                y = (2000 + int(yr) if len(yr) == 2 else int(yr)) if yr else today.year
                ok_date = looks and 1 <= mo <= 12 and 1 <= d_ <= 31
                if ok_date:
                    keep_why = why
                    date = mkdate(y, mo, d_, bool(yr))
                    if date is None and not m.group(1):      # not a real date and nothing said it was one: leave it be
                        why = keep_why
                    else:
                        w.take(m)
    if why:
        out.update(rest=w.rest(), why=why)
        return out

    # ------------------------------------------------------------ a day ("tomorrow", "on Friday", "next Monday", "tonight")
    if not rule and not date:
        m = w.find(r"\b(?:the\s+)?day\s+after\s+tomorrow\b")
        if m:
            date = today + dt.timedelta(days=2)
            w.take(m)
    if not rule and not date:
        m = w.find(r"\b(tomorrow|tmrw|tomorow)(?:\s+(morning|afternoon|evening|night))?\b")
        if m:
            date = today + dt.timedelta(days=1)
            part = m.group(2) or part
            w.take(m)
    if not rule and not date and rel_days:
        date = today + dt.timedelta(days=rel_days)
    weekday_soft = False
    if not rule and not date:
        m = w.find(rf"\b(?:(on|this|next|coming|this coming)\s+)?({_DAY_RE})(?:\s+(morning|afternoon|evening|night))?\b")
        if m:
            wd = DAYS.index(m.group(2))
            if m.group(1) == "next":
                date = today - dt.timedelta(days=today.weekday()) + dt.timedelta(days=7 + wd)
            else:
                ahead = (wd - today.weekday()) % 7
                date = today + dt.timedelta(days=ahead)
                weekday_soft = ahead == 0          # today's own weekday: today if the time is still to come, else next week
            part = m.group(3) or part
            w.take(m)
    if not rule and not date:
        m = w.find(r"\bnext\s+week\b")
        if m:
            date = today - dt.timedelta(days=today.weekday()) + dt.timedelta(days=7)
            w.take(m)
    if not rule and not date:
        m = w.find(r"\bthis\s+weekend\b")
        if m:
            date = today + dt.timedelta(days=(5 - today.weekday()) % 7)
            w.take(m)
    if not rule:
        m = w.find(r"\btonight\b")
        if m:
            date = date or today
            part = "night"
            w.take(m)
    m = w.find(r"\b(?:this|in\s+the)\s+(morning|afternoon|evening)\b|\bat\s+(night)\b")
    if m:
        part = m.group(1) or m.group(2)
        if m.group(0).startswith("this") and not rule:
            date = date or today
        w.take(m)
    m = w.find(r"\btoday\b")
    if m and not rule:
        date = date or today
        w.take(m)

    # ------------------------------------------------------------ a time of day
    hours, mins = None, 0
    m = w.find(r"\b(?:at\s+|@\s*)?(noon|midday|midnight)\b")
    if m:
        hours, mins = ([0] if m.group(1) == "midnight" else [12]), 0
        w.take(m)
    if hours is None:
        m = w.find(rf"\b(?:at\s+)?(half|quarter|{_MINW})(?:\s+minutes?)?\s+(past|after|to|before)\s+({_HOUR})\b(?:\s*(a\.?m\.?|p\.?m\.?)(?=\W|$))?")
        if m:
            h = _num(m.group(3))
            k = 30 if m.group(1) == "half" else 15 if m.group(1) == "quarter" else _num(m.group(1))
            if h is not None and k is not None and 0 < k < 60 and 0 <= h <= 23:
                if m.group(2) in ("to", "before"):
                    h, k = (h - 1) % 24, 60 - k
                    if h == 0 and not m.group(4):
                        h = 12
                hours, mins = _clock(h, k, m.group(4) or "", part)
                w.take(m)
    if hours is None:
        m = w.find(rf"\b(?:at\s+)?({_HOUR})(?:[:.](\d{{2}}))?\s*(a\.?m\.?|p\.?m\.?)(?=\W|$)")
        if m:
            h, k = _num(m.group(1)), int(m.group(2) or 0)
            if h is not None and 1 <= h <= 12 and k < 60:
                hours, mins = _clock(h, k, m.group(3), part)
                w.take(m)
    if hours is None:
        m = w.find(r"\b(?:at\s+)?(\d{1,2})[:h](\d{2})\b|\bat\s+(\d{1,2})\.(\d{2})\b")
        if m:
            hs, ms = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
            h, k = int(hs), int(ms)
            if h <= 23 and k < 60:
                if hs.startswith("0") and len(hs) == 2:
                    hours, mins = [h], k
                else:
                    hours, mins = _clock(h, k, "", part)
                w.take(m)
    if hours is None:
        m = w.find(rf"\bat\s+({_HOUR})(?:\s+o'?clock)?(?:\s+({_MINW}|o'?\s?(?:one|two|three|four|five|six|seven|eight|nine)))?\b(?!\s*(?:minutes?|hours?|days?|percent|%|/))")
        if not m:
            m = w.find(rf"\b({_HOUR})\s+o'?clock\b")
        if m:
            h = _num(m.group(1))
            k = 0
            if m.lastindex and m.lastindex >= 2 and m.group(2):
                g = m.group(2).replace("o'", "").replace("o ", "").strip()
                k = _num(g) or 0
            if h is not None and 0 <= h <= 23 and 0 <= k < 60:
                hours, mins = _clock(h, k, "", part)
                w.take(m)
    if hours is None:
        m = w.find(rf"\bhalf\s+({_HOUR})\b")
        if m:
            h = _num(m.group(1))
            if h is not None and 1 <= h <= 12:
                hours, mins = _clock(h, 30, "", part)
                w.take(m)

    # ------------------------------------------------------------ putting it together
    if rule:
        if hours is None:
            hh, mm = PART_DEFAULT.get(part, (9, 0)) if part != "night" else (21, 0)
        else:
            hh = hours[0] if len(hours) == 1 else (hours[0] if 7 <= hours[0] <= 22 else hours[1])
            mm = mins
        rule["time"] = _hm(hh, mm)
        rule.setdefault("days", [])
        rule["label"] = rule_label(rule)
        at = next_after(rule, now_ts)
        out.update(ok=True, every=rule, rest=w.rest(), label=rule["label"], at=None)
        out["next"] = at
        return out
    if date is None and hours is None and not part:
        out.update(rest=w.orig.strip(), why="I couldn't find a time in that.")
        return out
    from_part = hours is None
    if hours is None:
        hh, mm = PART_DEFAULT.get(part, (9, 0))
        hours, mins = [hh], mm
    if date is None:
        cands = [dt.datetime.combine(today + dt.timedelta(days=i), dt.time(h, mins)) for i in (0, 1) for h in hours]
        pick = _pick(cands, n) or sorted(cands)[-1]
    else:
        days = [date] if not weekday_soft else [date, date + dt.timedelta(days=7)]
        cands = [dt.datetime.combine(d, dt.time(h, mins)) for d in days for h in hours]
        if part == "night" and hours and all(h <= 4 for h in hours):          # "tonight at 2": the small hours after
            cands = [c + dt.timedelta(days=1) for c in cands]
        pick = _pick(cands, n)
        if pick is None and from_part and date == today and (part in ("evening", "night")
                                                                  or (part == "afternoon" and n.hour < 18)):
            # "this evening" / "tonight" said once that part has begun: an hour from now (to the next quarter), not a past time
            soon = n + dt.timedelta(minutes=60)
            soon = soon.replace(second=0, microsecond=0) + dt.timedelta(minutes=(15 - soon.minute % 15) % 15)
            pick = soon if soon.date() == n.date() else None     # never past midnight: "tonight" at 23:50 has gone
        if pick is None:                            # a time on a day that has passed: say so, never move it
            pick = sorted(cands)[-1]
    at = pick.timestamp()
    out.update(ok=True, at=at, rest=w.rest(), label=label(at, now_ts))
    return out
