"""Luke learns from what you say (2026-12-19). Settings > "What Luke remembers" used to stay empty unless the user said
"remember …". Now, after a conversation pauses, Claude Haiku reads the user's own words since the last look and picks out
at most three lasting facts about the user (preferences, people and their roles, routines, how they name things,
corrections of Luke). Each is saved at once, with no question, and shown as one quiet line "Noted: …" with Undo on the
PC and as a feed line on the phone. Settings > "Learn automatically" (luke_prefs `learn`, on by default) switches it off.

The notes file is the one "remember that …" always wrote (`luke_memory.json`). An entry is
    {id, text, kind, source: "learned" | "you", from, t, used}
and plain strings or older dicts ({id, text, t}) still load (they count as the user's own). At most CAP entries: when
over, the learned ones least recently used go first; the user's own notes are never dropped for a learned one.

What a pass sends: only `said` / `heard` (the user's words) and the first REPLY_CLIP characters of Luke's reply from
logs\\turns.jsonl, never a reply built from a file (`fx`), never actions, timing or anything else in a row. What comes
back is checked here: the quote in `from` must be the user's own words of this pass, nothing that reads as a guess, no
secrets (keys, tokens, passwords, card or account numbers), no e-mail address or phone number unless the user's own
sentence asked for it to be remembered.

When: no turn for PAUSE_S (PC or phone), new turns since the last pass, a window in use or a phone paired, the provider
is Claude (claude_code or anthropic_api: the words go where every reply already goes), at most MAX_PASSES_HOUR an hour.
What is said while anyone else answers is passed over for good (1.3.1): the cursor moves past it, so a later switch to
Claude never sends it there.
"""
import json
import re
import sys
import threading
import time
import uuid
from pathlib import Path

import luke_persist

HERE = Path(__file__).resolve().parent
MEM_FILE = HERE / "luke_memory.json"
STATE_FILE = HERE / "luke_learn_state.json"
TURNS = HERE / "logs" / "turns.jsonl"
CAP = 50                      # entries in all; learned ones beyond it are dropped, least recently used first
YOU_MAX = 80                  # the user's own notes (the old limit; the oldest go only past this)
MAX_PER_PASS = 3
PAUSE_S = 180                 # a conversation has paused after this long with no turn
MAX_PASSES_HOUR = 4
MAX_TURNS = 40                # turns handed over in one pass (the newest)
REPLY_CLIP = 200
KINDS = ("preference", "person", "routine", "naming", "correction")
TICK_S = 20
_LOCK = threading.RLock()
_STATE = {"on": False, "cursor": 0.0, "passes": [], "last_turn": 0.0, "seq": 0, "events": [], "thread": None,
          "running": False, "last": None}


def log(msg):
    srv = sys.modules.get("luke_server") or sys.modules.get("__main__")
    try:
        srv.log("learn: " + msg)
    except Exception:  # noqa: BLE001
        print("learn: " + msg, file=sys.stderr)


# ---------------------------------------------------------------- the notes file
def _norm(e):
    if isinstance(e, str):
        e = {"text": e}
    if not isinstance(e, dict) or not str(e.get("text") or "").strip():
        return None
    src = e.get("source") if e.get("source") in ("learned", "you") else "you"
    return {"id": str(e.get("id") or uuid.uuid4().hex[:8])[:16], "text": " ".join(str(e["text"]).split())[:300],
            "kind": e.get("kind") if e.get("kind") in KINDS else "", "source": src, "from": str(e.get("from") or "")[:200],
            "t": _num(e.get("t")), "used": _num(e.get("used"))}


def _num(x):
    try:
        return max(0, int(float(x or 0)))
    except (TypeError, ValueError):
        return 0


def load():
    try:
        d = json.loads(MEM_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    out, ids = [], set()
    for e in d if isinstance(d, list) else []:
        n = _norm(e)
        if n and n["id"] not in ids:
            ids.add(n["id"])
            out.append(n)
    return out


def _restrict(p):
    luke_persist.restrict(p)                   # never raises


def _write(notes):
    luke_persist.write_json(MEM_FILE, notes, ascii=False, private=True)


def _cap(notes):
    """Learned entries beyond CAP go, least recently used (or oldest) first; the user's own only past YOU_MAX."""
    you = [n for n in notes if n["source"] == "you"]
    if len(you) > YOU_MAX:
        drop = {n["id"] for n in sorted(you, key=lambda n: n["t"])[:len(you) - YOU_MAX]}
        notes = [n for n in notes if n["id"] not in drop]
    over = len(notes) - CAP
    if over > 0:
        learned = sorted((n for n in notes if n["source"] == "learned"), key=lambda n: (max(n["used"], n["t"]), n["t"]))
        drop = {n["id"] for n in learned[:over]}
        notes = [n for n in notes if n["id"] not in drop]
    return notes


_STOP = set("""a an the and or but of to in on at for with by from as is are was were be been being it its this that these those
i me my mine you your he she they them his her their we our us do does did have has had not no so if then than too very
just also about into over under up down out off can could would should will shall may might must there here what which
who whom whose when where why how all any some each every more most other such only own same luke please""".split())
_WORD = re.compile(r"[a-z0-9][a-z0-9'+#.-]*[a-z0-9+#]|[a-z0-9]")


def keywords(text):
    return {w for w in _WORD.findall(str(text or "").lower().replace("’", "'")) if w not in _STOP and len(w) > 1}


def similar(a, b):
    """-> (share of the shorter note's key words found in the other, shared / all key words), each 0..1."""
    ka, kb = keywords(a), keywords(b)
    if not ka or not kb:
        return 0.0, 0.0
    both = len(ka & kb)
    return both / min(len(ka), len(kb)), both / len(ka | kb)


DUP = 0.9          # shared / all key words at least this: the same memory (nothing new)
UPDATE = 0.6       # most of the shorter one's key words in the other, same kind: an update that replaces the older line


def add(text, source="you", kind="", frm=""):
    """-> (entry or None, what: "added" | "updated" | "same" | "empty", notes)."""
    text = " ".join(str(text or "").split())[:300].rstrip(" .")
    if not text:
        return None, "empty", load()
    with _LOCK:
        notes = load()
        low = text.lower()
        if source == "you":                       # their own words replace the same note, and a learned copy of it
            notes = [n for n in notes if n["text"].lower() != low
                     and not (n["source"] == "learned" and similar(text, n["text"])[0] >= DUP)]
        else:
            best, hit, same = 0.0, None, 0.0
            for n in notes:
                share, jac = (1.0, 1.0) if n["text"].lower() == low else similar(text, n["text"])
                if share > best or (share == best and jac > same):
                    best, hit, same = share, n, jac
            if hit and same >= DUP:
                return None, "same", notes
            if hit and best >= UPDATE and hit["source"] == "you":
                return None, "same", notes            # the user said it themselves: their words stay
            if hit and best >= UPDATE and (not kind or not hit["kind"] or hit["kind"] == kind):
                notes = [n for n in notes if n["id"] != hit["id"]]
                e = _norm({"text": text, "kind": kind, "source": "learned", "from": frm, "t": round(time.time())})
                e["used"] = hit["used"]
                notes.append(e)
                _write(_cap(notes))
                _ledger("Updated a memory: " + text, source, e["id"])
                return e, "updated", notes
        e = _norm({"text": text, "kind": kind, "source": source, "from": frm, "t": round(time.time())})
        notes.append(e)
        notes = _cap(notes)
        _write(notes)
        kept = any(n["id"] == e["id"] for n in notes)
        if kept:
            _ledger("Noted: " + text, source, e["id"])
        return (e if kept else None), "added", notes


def _ledger(line, source, note_id):
    """The record (1.3): a memory kept, with Undo (forget it). A learned one is the system's doing. Never raises."""
    try:
        import luke_timeline
        luke_timeline.record("memory", line, who="system" if source == "learned" else luke_timeline.who_or("pc"),
                             said="" if source == "learned" else None, undo={"kind": "memory", "ref": note_id})
    except Exception:  # noqa: BLE001
        pass


def forget(note_id=None, match=None, learned_only=False, record=True):
    """Remove one note, by id or by the words used to describe it. -> (removed text or None, remaining notes).
    record: write it in the record (1.3); the Undo there writes its own line."""
    with _LOCK:
        notes = load()
        hit = None
        if note_id:
            hit = next((n for n in notes if n["id"] == note_id), None)
        elif match:
            want = keywords(match)
            best = 0.0
            for n in notes:
                have = keywords(n["text"])
                score = len(want & have) / max(1, len(want))
                if want and score > best and score >= 0.5:
                    best, hit = score, n
        if hit and learned_only and hit["source"] != "learned":
            hit = None
        if hit:
            notes = [n for n in notes if n["id"] != hit["id"]]
            _write(notes)
    if hit:
        try:
            import luke_timeline
            luke_timeline.mark_undone_ref("memory", hit["id"])
            if record:
                luke_timeline.record("memory", "Forgot: " + hit["text"])
        except Exception:  # noqa: BLE001
            pass
    return (hit["text"] if hit else None), notes


def mark_used(reply):
    """A reply that names a memory's key words (two of them, or all when it has fewer) counts as using it (for the LRU)."""
    have = keywords(reply)
    if not have:
        return 0
    with _LOCK:
        notes, n_used, now = load(), 0, round(time.time())
        for n in notes:
            k = keywords(n["text"])
            if k and len(k & have) >= min(2, len(k)):
                n["used"] = now
                n_used += 1
        if n_used:
            _write(notes)
    return n_used


# ---------------------------------------------------------------- the pass
PROMPT = """You keep a short list of lasting facts about one person (the user) so that their voice assistant, Luke, can help them better later.
You are shown what the user said to Luke, with the start of Luke's reply for context. Pick out at most 3 facts worth remembering for weeks:
- preference: how they like things done or said
- person: someone they work with and that person's role (name and role only, nothing private about them)
- routine: something they regularly do or when
- naming: what they call a project, place or thing
- correction: something they corrected Luke about

Rules:
- Only facts the USER stated in their own words. Never from Luke's reply alone. Never guesses ("probably", "seems").
- Nothing that only matters today (a one-off task, the time, a single question).
- Nothing already in the known list below, unless the user changed it (then write the new version).
- No passwords, keys, tokens, account or card numbers, addresses, health or money details.
- Write each fact as a short plain sentence about the user, in the third person ("Prefers ...", "Dan reviews the KiCad boards.").
- "from" is a short exact quote of the user's words that states it.

Reply with JSON only, no other text: [{"text": "...", "kind": "preference|person|routine|naming|correction", "from": "..."}]
Reply [] when there is nothing worth keeping (the usual case)."""


def _read_turns(since):
    out = []
    for f in (TURNS.with_name("turns.1.jsonl"), TURNS):
        try:
            lines = f.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for line in lines:
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if isinstance(d, dict) and isinstance(d.get("t"), (int, float)) and d["t"] > since:
                out.append(d)
    return sorted(out, key=lambda d: d["t"])


def user_words(d):
    return " ".join(str(d.get("said") or d.get("heard") or "").split())[:600]


def build_prompt(turns, known):
    """The words handed to Haiku: the user's own words of each turn and the start of Luke's reply; nothing else of a row."""
    lines = []
    for d in turns[-MAX_TURNS:]:
        said = user_words(d)
        if not said:
            continue
        lines.append("User: " + said)
        reply = "" if d.get("fx") or d.get("local") else " ".join(str(d.get("reply") or "").split())
        if reply:
            lines.append("Luke: " + (reply[:REPLY_CLIP] + ("…" if len(reply) > REPLY_CLIP else "")))
    if not lines:
        return ""
    k = "\n".join("- " + n["text"] for n in known) or "(nothing yet)"
    return f"Known already:\n{k}\n\nConversation:\n" + "\n".join(lines)


# Anything that looks like a secret is never kept.
SECRET = re.compile(
    r"pass(?:word|phrase|code)|\bpwd\b|\bpin\b|api[ _-]?key|secret|\btokens?\b|credential|private key|ssh key|"
    r"\b(?:sk|pk|rk|ghp|gho|github_pat|xox[abp]|AKIA|AIza)[-_A-Za-z0-9]{8,}|"
    r"\b(?:\d[ -]?){13,19}\b|"                                  # card-like numbers
    r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){2,7}(?: ?[A-Z0-9]{1,4})?\b|\biban\b|"   # IBAN
    r"credit card|debit card|card number|cvv|sort code|routing number|account number|social security|\bssn\b|"
    r"[A-Za-z0-9+/_-]{32,}|\b[0-9a-f]{24,}\b", re.I)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"(?:\+?\d[\d ().-]{7,}\d)")
GUESS = re.compile(r"\b(?:probably|maybe|perhaps|might|seems?|likely|possibly|apparently|i think|i guess|unclear)\b", re.I)
def _phone(t):
    return any(len(re.sub(r"\D", "", m)) >= 9 for m in PHONE.findall(t))


ASKED = re.compile(r"\b(?:remember|note|keep in mind|don'?t forget|save)\b", re.I)


def _found_in(quote, texts):
    q = keywords(quote)
    if not q:
        return None
    for t in texts:
        if len(q & keywords(t)) >= max(1, round(len(q) * 0.7)):
            return t
    return None


def parse(out, user_texts):
    """Haiku's answer -> the facts that pass every check (at most MAX_PER_PASS). Anything else is dropped."""
    s = str(out or "").strip()
    a, b = s.find("["), s.rfind("]")
    if a < 0 or b < a:
        return []
    try:
        items = json.loads(s[a:b + 1])
    except ValueError:
        return []
    keep = []
    for it in items if isinstance(items, list) else []:
        if not isinstance(it, dict):
            continue
        text = " ".join(str(it.get("text") or "").split())
        kind = str(it.get("kind") or "").strip().lower()
        frm = " ".join(str(it.get("from") or "").split())[:200]
        if not (6 <= len(text) <= 200) or kind not in KINDS or not frm:
            continue
        src = _found_in(frm, user_texts)
        if not src:
            continue                                          # not the user's own words
        if GUESS.search(text) or SECRET.search(text) or SECRET.search(frm):
            continue
        if (EMAIL.search(text) or _phone(text)) and not ASKED.search(src):
            continue                                          # contact details only when they asked for them to be kept
        keep.append({"text": text, "kind": kind, "from": frm})
        if len(keep) >= MAX_PER_PASS:
            break
    return keep


def ask_haiku(system, prompt):
    """One answer from Claude Haiku through `claude -p` (no tools, safe mode; luke_projects.ask_claude keeps Luke's
    waiting process for his own replies). Replaced by the tests."""
    import luke_projects
    return luke_projects.ask_claude(system, prompt, model="haiku", max_out=600, timeout=60, purpose="learn")


def enabled():
    try:
        import luke_prefs
        return bool(luke_prefs.get("learn"))
    except Exception:  # noqa: BLE001
        return True


def provider_ok():
    """Only when Luke's replies already go to Claude: the words then go where they always go."""
    try:
        import luke_prefs
        import luke_claude
        return luke_prefs.get("provider") in ("claude_code", "anthropic_api") and luke_claude.available()
    except Exception:  # noqa: BLE001
        return False


def claude_answers():
    """Is Claude the one chosen to answer? None when it cannot be told."""
    try:
        import luke_prefs
        return luke_prefs.get("provider") in ("claude_code", "anthropic_api")
    except Exception:  # noqa: BLE001
        return None


def pass_over():
    """While anyone but Claude answers, the turns so far are never looked at: they were not said to Claude."""
    if claude_answers() is False:
        last = max(_STATE["last_turn"], _last_turn_on_disk())
        if last > _STATE["cursor"]:
            _set_cursor(last)


def provider_changed(old, new):
    """luke_setup switched who answers: everything up to now was said to the old one."""
    if old not in ("claude_code", "anthropic_api"):
        _set_cursor(time.time())


def in_use():
    """A window of Luke's in use (as for board summaries) or a phone paired."""
    srv = sys.modules.get("luke_server") or sys.modules.get("__main__")
    try:
        if time.time() - srv._PAGE["awake"] < 60:
            return True
    except Exception:  # noqa: BLE001
        pass
    try:
        import luke_phone
        return bool(luke_phone._DB.get("devices"))
    except Exception:  # noqa: BLE001
        return False


def _rate_ok(now):
    _STATE["passes"] = [t for t in _STATE["passes"] if now - t < 3600]
    return len(_STATE["passes"]) < MAX_PASSES_HOUR


def due(now=None):
    """-> (yes, why not)."""
    now = now or time.time()
    if not enabled():
        return False, "off"
    if _STATE["running"]:
        return False, "running"
    last = max(_STATE["last_turn"], _last_turn_on_disk())
    if not last or last <= _STATE["cursor"]:
        return False, "nothing new"
    if now - last < PAUSE_S:
        return False, "conversation going on"
    if not _rate_ok(now):
        return False, "rate"
    if not in_use():
        return False, "not in use"
    if not provider_ok():
        return False, "provider"
    return True, ""


def _last_turn_on_disk():
    try:
        with open(TURNS, "rb") as fh:
            fh.seek(0, 2)
            size = fh.tell()
            fh.seek(max(0, size - 8192))
            tail = fh.read().decode("utf-8", "replace").splitlines()
        for line in reversed(tail):
            try:
                return float(json.loads(line).get("t") or 0)
            except (ValueError, AttributeError):
                continue
    except OSError:
        pass
    return 0.0


def run_pass(now=None):
    """Look at the turns since the cursor once. -> list of new / updated entries (already saved and announced)."""
    now = now or time.time()
    with _LOCK:
        if _STATE["running"]:
            return []
        _STATE["running"] = True
        _STATE["passes"].append(now)
    try:
        turns = [d for d in _read_turns(_STATE["cursor"]) if d["t"] <= now]
        if not turns:
            return []
        cursor = turns[-1]["t"]
        user_texts = [user_words(d) for d in turns if user_words(d)]
        prompt = build_prompt(turns, load())
        if not prompt:
            _set_cursor(cursor)
            return []
        out, err = ask_haiku(PROMPT, prompt)
        if err and not out:
            log(f"pass: Haiku gave no answer ({err[:80]}); will look again later")
            _STATE["last"] = {"t": now, "error": err[:120]}
            return []
        _set_cursor(cursor)
        facts = parse(out, user_texts)
        made = []
        for f in facts:
            e, what, _ = add(f["text"], source="learned", kind=f["kind"], frm=f["from"])
            if e:
                made.append(dict(e, what=what))
                _announce(e, what)
        _STATE["last"] = {"t": now, "turns": len(turns), "kept": len(made), "offered": len(facts)}
        log(f"pass: {len(turns)} turn(s), {len(made)} new memor{'y' if len(made) == 1 else 'ies'}")
        return made
    finally:
        _STATE["running"] = False


def _set_cursor(t):
    _STATE["cursor"] = max(_STATE["cursor"], float(t))
    _save_state()


def _announce(e, what):
    line = "Noted: " + e["text"].rstrip(".") + "."
    with _LOCK:
        _STATE["seq"] += 1
        _STATE["events"].append({"seq": _STATE["seq"], "t": round(time.time(), 1), "id": e["id"], "text": e["text"],
                                 "line": line, "kind": e["kind"], "what": what})
        del _STATE["events"][:-30]
    try:
        import luke_phone
        luke_phone.add_feed({"kind": "event", "event": "learned", "memory_id": e["id"], "text": line})
    except Exception:  # noqa: BLE001
        pass


def events_since(since):
    with _LOCK:
        return {"seq": _STATE["seq"], "items": [dict(x) for x in _STATE["events"] if x["seq"] > since]}


def stats_part():
    return {"seq": _STATE["seq"]}


def on_turn(row):
    """Every turn (PC and phone), after it is written: the pause clock restarts and memories the reply used are marked."""
    _STATE["last_turn"] = float(row.get("t") or time.time())
    pass_over()
    try:
        if row.get("reply"):
            mark_used(row["reply"])
    except Exception as e:  # noqa: BLE001
        log(f"mark used: {type(e).__name__}")


# ---------------------------------------------------------------- state and the thread
def _save_state():
    if not _STATE["on"]:
        return
    try:
        luke_persist.write_json(STATE_FILE, {"cursor": _STATE["cursor"], "passes": _STATE["passes"][-10:]}, indent=None, private=True)
    except OSError as e:
        log(f"state: {e}")


def enable(state_file=None):
    """Keep the cursor in a file. A first start looks only at turns from now on (never at what was said before)."""
    global STATE_FILE
    if state_file:
        STATE_FILE = Path(state_file)
    _STATE["on"] = True
    try:
        d = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        _STATE["cursor"] = float(d.get("cursor") or 0)
        _STATE["passes"] = [float(t) for t in d.get("passes") or [] if isinstance(t, (int, float))]
    except (OSError, ValueError):
        _STATE["cursor"] = time.time()
        _save_state()
    pass_over()
    try:
        if MEM_FILE.exists():
            _restrict(MEM_FILE)
    except OSError:
        pass


def _loop():
    while True:
        time.sleep(TICK_S)
        try:
            pass_over()
            ok, _ = due()
            if ok:
                run_pass()
        except Exception as e:  # noqa: BLE001
            log(f"loop: {type(e).__name__}: {e}")


def start():
    with _LOCK:
        if _STATE["thread"] is None:
            _STATE["thread"] = threading.Thread(target=_loop, name="luke-learn", daemon=True)
            _STATE["thread"].start()


def status():
    ok, why = due()
    return {"enabled": enabled(), "due": ok, "why": why, "last": _STATE["last"], "seq": _STATE["seq"]}
