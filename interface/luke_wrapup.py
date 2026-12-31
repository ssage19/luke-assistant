"""Wrap up the day (1.3.1, roadmap item 22): "Luke, wrap up".

    gather(now=None, rows=None, care=None) -> {"facts", "plain", "question", "use_model", "date", "parts"}
        Code gathers everything: unpushed commits (luke_care, every project read, no threshold), sessions still at work
        and anything waiting on the user (the board), the care checks (uncommitted changes, a full disk) and the list
        (luke_tasks). `plain` is the wrap-up written here; a model may word the same facts (checked by
        luke_today.check_reply: no number that is not in the facts, every fact that must be said is said). The page
        then asks `question` ("What are your top three for tomorrow?").
    keep_top(said, now=None, origin="pc") -> {ok, text, tasks, changes}: his answer, split into at most three items,
        each kept as a task due tomorrow morning (the morning brief's time and a quarter of an hour, or 09:00) and
        marked as that day's top three: the next brief opens with them (luke_today.facts_of), and when they come due
        they are said once, together (luke_tasks.tick).
    split_top(said) -> [items] (empty for "nothing" / "skip").
    not_an_answer(said, names=None) -> "" or why the words are not his top three (a no with more after it, "hold on", a
        question, an instruction naming a project): keep_top then keeps nothing and says {not_answer}, and the page
        reads the words as usual.

Nothing here acts on a session or the PC; putting Luke to sleep afterwards is the page's existing "go to sleep", and
only when the user asked for it in the same words. Routes (luke_brain dispatches): GET /brain/wrapup, GET /brain/care,
POST /brain/wrapup/check {reply, id}, POST /brain/wrapup/top {said}, POST /brain/care/claim.
"""
import datetime as dt
import re
import threading
import time
import uuid

QUESTION = "What are your top three for tomorrow?"
ALL_CLEAR = "Everything is pushed, nothing is still running and nothing is waiting on you."
CLEAR = "Nothing is still running and nothing is waiting on you."        # a repository could not be compared: not said to be pushed
MORNING = "09:00"
AFTER_BRIEF_S = 15 * 60             # the top three come due this long after the morning brief, so the brief says them first
MAX_ITEM = 200
KEEP_S = 300
_LOCK = threading.Lock()
_KEPT = {}                          # id -> (t, wrap-up) for /check
CLAUDE_PROVIDERS = ("claude_code", "anthropic_api")


def _fact(text, must=False, keys=()):
    import luke_today
    return luke_today._fact(text, must, keys)


def _names(xs):
    xs = [x for x in xs if x]
    if len(xs) <= 1:
        return "".join(xs)
    return ", ".join(xs[:-1]) + " and " + xs[-1]


def _rows():
    try:
        import luke_phone
        return luke_phone._board_raw(5.0)
    except Exception:  # noqa: BLE001
        try:
            import luke_projects
            return luke_projects.board(24, False).get("projects") or []
        except Exception:  # noqa: BLE001
            return []


def _tasks(now):
    try:
        import luke_tasks
        ts = luke_tasks.list_open()
    except Exception:  # noqa: BLE001
        return {"open": 0, "overdue": [], "today": []}
    d1 = dt.datetime.fromtimestamp(now).replace(hour=0, minute=0, second=0, microsecond=0) + dt.timedelta(days=1)
    over = [t for t in ts if t.get("overdue") or (t.get("due") and not t.get("every") and float(t["due"]) < now)]
    today = [t for t in ts if t.get("due") and now <= float(t["due"]) < d1.timestamp() and t not in over]
    return {"open": len(ts), "overdue": over, "today": today}


def gather(now=None, rows=None, care=None):
    t = time.time() if now is None else float(now)
    rows = _rows() if rows is None else list(rows)
    if care is None:
        try:
            import luke_care
            care = luke_care.check(now)
        except Exception:  # noqa: BLE001
            care = {"repos": [], "items": [], "unread": True}
    facts, parts = [], {}
    # 1. commits not pushed, every one (the care card waits for them to be old; the end of the day does not)
    ahead = [r for r in care.get("repos") or [] if int(r.get("ahead") or 0) > 0]
    parts["unpushed"] = [{"name": r["name"], "n": int(r["ahead"])} for r in ahead]
    for r in ahead[:5]:
        n = int(r["ahead"])
        facts.append(_fact(f"{r['name']} has {n} unpushed commit{'s' if n != 1 else ''}.", True, [r["name"]]))
    if len(ahead) > 5:
        facts.append(_fact(f"And {len(ahead) - 5} more projects with unpushed commits.", True))
    # 2. waiting on you
    try:
        import luke_today
        waiting = luke_today.waiting_on_you
    except Exception:  # noqa: BLE001
        def waiting(r):
            return bool(r.get("wait_sure")) if r.get("wait") else r.get("state") == "needs_you"
    waits = [r for r in rows if waiting(r)]         # a permission wait only when Claude Code confirmed it (wait_sure)
    parts["waiting"] = [{"name": r.get("name") or "", "id": r.get("id") or ""} for r in waits]
    for r in waits[:4]:
        q = _clip((r.get("questions") or [""])[0], 80).rstrip(" .") if not r.get("wait") else ""
        tail = " to allow something" if r.get("wait") == "permission" else (f": {q}" if q else "")
        end = "" if tail.endswith(("?", "…")) else "."
        facts.append(_fact(f"{r.get('name')} is waiting on you{tail}{end}", True, [r.get("name") or ""]))
    # 3. still at work
    seen = {r.get("name") for r in waits}
    running = [r.get("name") or "" for r in rows if r.get("running") and r.get("state") in ("running", "done") and r.get("name") not in seen]
    parts["running"] = running
    if running:
        facts.append(_fact(f"Still working: {_names(running[:4])}" + (f" and {len(running) - 4} more" if len(running) > 4 else "") + ".",
                           True, running[:1]))
    # 4. the care checks beyond unpushed commits (those are said above)
    other = [i for i in care.get("items") or [] if i.get("kind") != "unpushed"]
    parts["care"] = [i["text"] for i in other]
    for i in other[:3]:
        facts.append(_fact(i["text"], i.get("kind") == "disk", [i.get("name") or ""]))
    # 5. the list
    tk = _tasks(t)
    parts["tasks"] = {"open": tk["open"], "overdue": len(tk["overdue"]), "today": len(tk["today"])}
    if tk["overdue"]:
        n = len(tk["overdue"])
        facts.append(_fact(f"{n} thing{'s' if n != 1 else ''} on your list {'is' if n == 1 else 'are'} overdue, "
                           f"starting with {_clip(tk['overdue'][0]['text'], 60)}.", False, []))
    if tk["today"]:
        n = len(tk["today"])
        facts.append(_fact(f"Still due today: {_names([_clip(x['text'], 40) for x in tk['today'][:3]])}.", False, []))
    pushed = not care.get("unread") and all(r.get("compared", True) for r in care.get("repos") or [])
    plain = " ".join(f["text"] for f in facts) if facts else ALL_CLEAR if pushed else CLEAR
    try:
        import luke_today
        prov = luke_today._provider()
        leaves = luke_today._leaves(prov)
    except Exception:  # noqa: BLE001
        prov, leaves = "", True
    use = bool(facts) and (prov in CLAUDE_PROVIDERS or (not leaves and prov != "local"))
    return {"facts": [{"id": f"F{i + 1}", "text": f["text"], "must": f["must"], "keys": f["keys"], "nums": f["nums"]}
                      for i, f in enumerate(facts)],
            "plain": plain, "question": QUESTION, "use_model": use, "date": _date(t), "parts": parts}


def _date(t):
    return time.strftime("%Y-%m-%d", time.localtime(t))


def _clip(s, n):
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


# ---------------------------------------------------------------- the top three
_NONE_RE = re.compile(r"(?i)^\W*(?:no|nope|nah|none|nothing|skip(?: it| that)?|not now|no thanks|never ?mind|forget it|"
                      r"i don'?t know|not sure|pass|later|no top three)\b[\W]*(?:for (?:now|tomorrow|today))?\W*$")
_LEAD_RE = re.compile(r"(?i)^\W*(?:(?:ok(?:ay)?|right|well|um+|uh+|so|sure|yes|yeah)[\s,.]+)*(?:(?:my |the )?top three"
                      r"(?: for tomorrow)?(?: (?:are|is|would be|will be))?[\s:,.-]*)?(?:(?:for )?tomorrow[\s:,.-]+)?(?:i(?:'d| would) say[\s:,]+)?")
_MARK_RE = re.compile(r"(?i)(?:^|[\s,;.])(?:(?:number\s+)?(?:one|two|three|1|2|3)[.):]|(?:number\s+)(?:one|two|three|1|2|3)|"
                      r"first(?:ly)?|second(?:ly)?|third(?:ly)?|then|and then|after that|finally|lastly|also)[\s,:.-]+")
_COUNT_RE = re.compile(r"(?i)^\W*(?:number\s+)?(?:one|1)\b[\s,.:)-]")
_COUNT_SPLIT_RE = re.compile(r"(?i)(?:^|[\s,;.])(?:number\s+)?(?:one|two|three|four|1|2|3|4)[\s]*[,.:)-]\s*")
_TRIM_RE = re.compile(r"(?i)^(?:and|also|then|to|i(?:'ll| will| need to| want to| have to| should)|i'?d like to)\s+")


# Words that are not an answer to "What are your top three for tomorrow?": the question lapses and they are read as
# usual (his instruction reaches its session; a no or "hold on" is taken as one, never kept as a task).
_HOLD_RE = re.compile(r"(?i)^\W*(?:(?:ok(?:ay)?|yeah|yes|oh|um+|uh+|actually|well|sorry)[\s,.!]+)*"
                      r"(?:wait|hold on|hang on|stop|cancel|scrap (?:it|that|this)|forget (?:it|that|this)|never ?mind|leave it|"
                      r"not yet)\b")
_NO_MORE_RE = re.compile(r"(?i)^\W*(?:no|nope|nah)\b(?:\s+thanks?(?:\s+you)?)?[\s,.!;:-]+[A-Za-z0-9]")
_ASKING_RE = re.compile(r"(?i)^\W*(?:luke[,\s]+)?(?:what|what'?s|who|who'?s|where|why|which|how|is|are|was|were|did|does|has|"
                        r"can you|could you|would you|will you|have you|any)\b")
_TELL_RE = re.compile(r"(?i)^\W*(?:luke[,\s]+)?(?:please\s+)?(?:tell|message|answer|reply to|respond to|say to|"
                      r"send (?:a message |this |word )?to)\s+\S")
_VERB_RE = re.compile(r"(?i)^\W*(?:luke[,\s]+)?(?:please\s+)?(?:ask|have|get|let|make|push|commit|allow|deny|approve|interrupt|"
                      r"stop|end|resume|open|start|switch to|go to)\s+\S")


def _squash(s):
    return re.sub(r"[^a-z0-9]+", "", str(s or "").lower())


def not_an_answer(said, names=None):
    """-> a short reason when `said` is not his top three (a no with more after it, "hold on", a question, an
    instruction to a session), else "". `names`: the board's project names (read here when None)."""
    s = " ".join(str(said or "").split()).strip()
    if not s or _NONE_RE.match(s):
        return ""
    if _HOLD_RE.match(s) or _NO_MORE_RE.match(s):
        return "cancel"
    if _ASKING_RE.match(s):
        return "question"
    if _TELL_RE.match(s):
        return "tell"
    if _VERB_RE.match(s) and not re.search(r"[,;\n]|\bthen\b", s):
        if names is None:
            names = [r.get("name") or "" for r in _rows()]
        flat = _squash(s)
        if any(len(_squash(n)) >= 4 and _squash(n) in flat for n in names):
            return "instruction"
    return ""


def split_top(said):
    """His answer -> up to four candidate items, his words kept (the caller keeps three)."""
    s = " ".join(str(said or "").replace("\r", "\n").split(" ")).strip()
    if not s or _NONE_RE.match(s):
        return []
    s = _LEAD_RE.sub("", s, count=1)
    parts = [p for p in re.split(r"\n+|;\s*|•", s) if p.strip()]
    if len(parts) < 2 and _COUNT_RE.match(s):        # "One, the report. Two, …": he is counting them out
        marked = [p for p in _COUNT_SPLIT_RE.split(" " + s) if p.strip(" ,.;:-")]
        if len(marked) >= 2:
            parts = marked
    if len(parts) < 2:
        marked = [p for p in _MARK_RE.split(" " + s) if p.strip(" ,.;:-")]
        if len(marked) >= 2:
            parts = marked
    if len(parts) < 2:
        parts = [p for p in re.split(r",\s*", s) if p.strip()]
        if 2 <= len(parts) <= 4 and re.match(r"(?i)^\s*and\s+", parts[-1]) is None:
            last = re.split(r"(?i)\s+and\s+", parts[-1], maxsplit=1)
            if len(last) == 2 and len(parts) < 3:
                parts = parts[:-1] + last
        elif 2 <= len(parts):
            parts[-1] = re.sub(r"(?i)^\s*and\s+", "", parts[-1])
    out = []
    for p in parts:
        p = _TRIM_RE.sub("", p.strip(" \t,.;:-—–")).strip(" ,.;:-")
        p = re.sub(r"(?i)^and\s+", "", p).strip()
        if len(p) >= 2 and re.search(r"[A-Za-z0-9]", p):
            out.append(p[:MAX_ITEM])
    return out[:4]


def due_for(now):
    """Tomorrow morning: the morning brief's time plus a quarter of an hour, or 09:00. Said before 05:00, the coming
    morning is today's."""
    t = float(now)
    n = dt.datetime.fromtimestamp(t)
    hm = MORNING
    after = 0
    try:
        import luke_prefs
        b = luke_prefs.load().get("brief_morning") or ""
        if re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", b):
            hm, after = b, AFTER_BRIEF_S
    except Exception:  # noqa: BLE001
        pass
    day = n.date() if n.hour < 5 else n.date() + dt.timedelta(days=1)
    at = dt.datetime(day.year, day.month, day.day, int(hm[:2]), int(hm[3:])) + dt.timedelta(seconds=after)
    if at.timestamp() <= t:
        at += dt.timedelta(days=1)
    return at.timestamp(), at.date().isoformat()


def keep_top(said, now=None, origin="pc"):
    import luke_tasks
    t = time.time() if now is None else float(now)
    why = not_an_answer(said)
    if why:                                         # not his top three: nothing kept, the page reads the words as usual
        return {"ok": False, "not_answer": why, "text": "", "tasks": [], "changes": []}
    items = split_top(said)
    if not items:
        return {"ok": True, "text": "Fine, nothing set for tomorrow.", "tasks": [], "changes": [], "skipped": True}
    extra = len(items) > 3
    items = items[:3]
    due, day = due_for(t)
    got, changes, lines = [], [], []
    for it in items:
        ok, line, task, cid = luke_tasks.add(it, "", origin, str(said or "")[:400], due_at=due, top=day)
        if ok and task:
            got.append(task)
            if cid:
                changes.append({"id": cid, "text": line})
        else:
            lines.append(line)
    if not got:
        return {"ok": False, "text": lines[0] if lines else "I couldn’t keep those just now.", "tasks": [], "changes": []}
    words = {1: "one", 2: "two", 3: "three"}[len(got)]
    import luke_when
    when = re.sub(r" (\d{1,2}:\d{2})$", r" at \1", luke_when.label(due, t))
    when = when[:1].lower() + when[1:]
    text = (f"Kept {words} for {when}: {_names([x['text'] for x in got])}. Your morning brief opens with them."
            + (" I kept the first three." if extra else ""))
    return {"ok": True, "text": text, "tasks": got, "changes": changes, "due": due, "day": day}


# ---------------------------------------------------------------- routes
def page_get(path, q):
    if path == "/brain/care":
        import luke_care
        r = luke_care.check(fresh=(q.get("fresh") or [""])[0] == "1")
        return {"t": r["t"], "items": [{k: i[k] for k in ("kind", "name", "id", "text")} for i in r["items"]], "lines": r["lines"]}
    if path == "/brain/wrapup":
        w = gather()
        wid = uuid.uuid4().hex[:12]
        with _LOCK:
            _KEPT[wid] = (time.time(), w)
            for k in [k for k, (t0, _w) in _KEPT.items() if time.time() - t0 > KEEP_S]:
                _KEPT.pop(k, None)
        return dict(w, id=wid)
    return {"error": "not_found"}


def page_post(path, d, origin="pc"):
    if path == "/brain/wrapup/check":
        import luke_today
        with _LOCK:
            hit = _KEPT.get(str(d.get("id") or ""))
        if not hit:
            return {"ok": False, "why": "expired", "text": ""}
        w = hit[1]
        out = luke_today.checked(str(d.get("reply") or "")[:4000], w)
        if not out["ok"]:
            out["text"] = w["plain"]
        return out
    if path == "/brain/wrapup/top":
        return keep_top(str(d.get("said") or "")[:1000], None, origin)
    if path == "/brain/care/claim":
        import luke_care
        return luke_care.claim()
    return {"ok": False, "error": "not_found"}
