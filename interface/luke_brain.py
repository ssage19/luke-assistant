"""Luke's brain on the server (2026-12-16): one picture of the user's work and one pair of hands, for the PC page and
the phone alike. Before this the page and the phone each built their own context and each decided, with word patterns,
what a sentence meant; the two drifted apart and a misheard word slipped past both. Now Claude decides, from this.

  context(origin, said)   -> the block handed to Claude with every turn: the time, the projects, what each session in
                             Luke's window has on its screen (a prompt with its numbered choices), the user's own names
                             for projects.
  act(verb, args, origin, did) -> (ok, line): the actions carried out on this PC (answer a prompt, end a session,
                             away mode, stop a session, learn a name).
  memory() / forget(kind, key) -> what he has learned, for Settings.
  log_turn(d)             -> logs\\turns.jsonl, local only (read by eval\\brain_build\\friction.py).

Page routes (Luke's page only, luke_term.check): GET /brain/context, GET /brain/memory, POST /brain/act,
POST /brain/forget, POST /brain/turn.
"""
import json
import os
import re
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
MEM_FILE = HERE / "luke_brain.json"           # {"aliases": {"their words": "Project name"}}
TURNS = HERE / "logs" / "turns.jsonl"
TURNS_MAX = 5_000_000
_LOCK = threading.RLock()


def _P():
    import luke_phone
    return luke_phone


def log(msg):
    try:
        _P().log("brain: " + msg)
    except Exception:  # noqa: BLE001
        pass


# ---------------------------------------------------------------- memory
def _load():
    try:
        d = json.loads(MEM_FILE.read_text(encoding="utf-8"))
        al = d.get("aliases") if isinstance(d.get("aliases"), dict) else {}
        return {"aliases": {str(k)[:60].lower(): str(v)[:80] for k, v in al.items() if str(k).strip() and str(v).strip()}}
    except (OSError, ValueError):
        return {"aliases": {}}


def _save(d):
    import luke_persist
    luke_persist.write_json(MEM_FILE, d, ascii=False)


def aliases():
    """{their words: project name}: what Luke was told or worked out, plus the phone's one-word aliases."""
    out = dict(_load()["aliases"])
    try:
        P = _P()
        rows = P._board_raw()
        by = {P._fkey(r.get("folder")): r.get("name") for r in rows if r.get("folder")}
        for fk, words in (P._DB.get("aliases") or {}).items():
            if by.get(fk):
                for w in words:
                    out.setdefault(w, by[fk])
    except Exception:  # noqa: BLE001
        pass
    return out


def memory():
    import luke_vocab
    try:
        notes = [n.get("text", "") for n in _P().SRV.load_notes()]
    except Exception:  # noqa: BLE001
        notes = []
    try:
        fixes = [{"heard": f.get("heard"), "meant": f.get("meant")} for f in luke_vocab.fixes()]
    except Exception:  # noqa: BLE001
        fixes = []
    return {"aliases": [{"words": k, "project": v} for k, v in sorted(aliases().items())], "notes": notes, "corrections": fixes}


def forget(kind, key):
    if kind == "alias":
        with _LOCK:
            d = _load()
            hit = d["aliases"].pop(str(key or "").lower(), None)
            if hit:
                _save(d)
        try:
            P = _P()
            with P._LOCK:
                for words in (P._DB.get("aliases") or {}).values():
                    if key in words:
                        words.remove(key)
                        hit = hit or True
                P._save()
        except Exception:  # noqa: BLE001
            pass
        return bool(hit)
    return False


def learn_alias(words, project):
    words = re.sub(r"\s+", " ", str(words or "").strip().lower().strip(" .,!?\"'“”"))
    if not (2 <= len(words) <= 60) or not project:
        return False
    if words in ("it", "that", "this", "the project", "the session", "luke"):
        return False
    with _LOCK:
        d = _load()
        d["aliases"][words] = project
        if len(d["aliases"]) > 200:
            d["aliases"] = dict(list(d["aliases"].items())[-200:])
        _save(d)
    log(f"alias learned: '{words}' = {project}")
    return True


# ---------------------------------------------------------------- the picture
def _prompt_text(pr):
    """A prompt on a session's screen, as Claude should see it: what is asked and the numbered choices."""
    kind = pr.get("kind") or "prompt"
    what = {"permission": "a permission prompt", "ask": "a question for the user", "trust": "a start-up question (trust this folder?)",
            "resume": "a start-up question"}.get(kind, "a prompt")
    s = f"AT {what.upper()}"
    if pr.get("title"):
        s += f" — {pr['title']}"
    if pr.get("command"):
        s += f": `{str(pr['command'])[:300]}`"
    q = (pr.get("question") or "").strip()
    if q and q != pr.get("title"):
        s += f". It asks: \"{q[:400]}\""
    opts = [o for o in pr.get("options") or [] if not o.get("chat")]
    if opts:
        s += ". Choices: " + " · ".join(
            f"{o['n']}. {(o.get('label') or o.get('text') or '')[:80]}" + (" (the user types the answer)" if o.get("free") else "")
            for o in opts)
    return s


def prompt_now(name, pr):
    """The line for an answer meant for a prompt that is no longer the one up: nothing pressed, and what it asks now."""
    q, cmd = " ".join(str(pr.get("question") or pr.get("title") or "").split())[:300], " ".join(str(pr.get("command") or "").split())[:300]
    now = (f"“{q}”" if q else "something else") + (f" about “{cmd}”" if cmd else "")
    return f"{name}'s prompt has changed, so I haven't answered it. Now it asks {now}."


def seen_sig(project, prompts):
    """The sig of `project`'s prompt among those a turn's context described (context(..., prompts)): "" when it described
    none there, None when no session of that name is open (act() then says so)."""
    c, _why = _find_hosted(project)
    if not c:
        return None
    return next((str(x.get("sig") or "") for x in prompts or [] if x.get("session_id") == c.get("id")), "")


def _sessions_block(live, rows=(), prompts=None):
    P = _P()
    lines = []
    for c in live:
        if not c.get("hosted"):
            lines.append(f"- {c.get('name')}: a linked window of its own (messages reach it; its prompts are answered in that window).")
            continue
        st, pr = P._hosted_now(c)
        if st == "prompt" and pr and pr.get("sure"):
            lines.append(f"- {c.get('name')}: {_prompt_text(pr)}.")
            if prompts is not None:
                board = next((r.get("name") for r in rows if r.get("folder") and P.SRV._same_folder(c.get("cwd"), r["folder"])), "")
                prompts.append({"project": board or c.get("name") or "", "name": c.get("name") or "", "session_id": c.get("id") or "",
                                "sig": str(pr.get("sig") or "")})
        elif st == "prompt":
            lines.append(f"- {c.get('name')}: showing a prompt I cannot read with certainty; the user has to answer it in its tab.")
        elif st == "working":
            lines.append(f"- {c.get('name')}: working right now (a message waits until it finishes).")
        elif st == "input":
            lines.append(f"- {c.get('name')}: ready for a message.")
        else:
            lines.append(f"- {c.get('name')}: open.")
    return lines


def _sounds_like(said, rows, al):
    """One line when words they said sound like a project they did not name ("the anger" -> The Anchored, seen
    2026-12-16 20:03). Their own names for projects count too. Claude decides; nothing is rewritten. "" otherwise."""
    if not said or not rows:
        return ""
    try:
        import luke_soundalike
        names = [p.get("name") for p in rows[:14] if p.get("name")]
        own = {k: v for k, v in al.items() if v in names}
        found = luke_soundalike.hints(said, names + list(own))
    except Exception as e:  # noqa: BLE001
        log(f"sounds-like skipped: {type(e).__name__}: {e}")
        return ""
    if not found:
        return ""
    parts = [f"\"{phrase}\" sounds like {own.get(name, name)}" + (f" (their name \"{name}\")" if name in own else "") for phrase, name in found]
    return "SOUNDS LIKE (their words come through a speech recogniser): " + "; ".join(parts) + ".\n"


def context(origin="pc", said="", prompts=None):
    """The shared part of what Claude is shown each turn. The page adds the machine readings, what it opened and sent,
    the focus and any question of its own that is waiting; the phone adds its own note.
    prompts: a list that gets {project, name, session_id, sig} for each prompt described, so that an answer decided on
    from this text presses that prompt and no other (act's sig)."""
    import luke_projects
    P = _P()
    now = time.localtime()
    c = "[LIVE SYSTEM CONTEXT — read from this PC just now. Real data you can see and discuss.]\n"
    c += time.strftime("Now: %A, %d %B %Y, %H:%M by this PC’s clock.\n", now)
    rows = P._board_raw()
    live = P._channels()
    if rows:
        c += ("PROJECTS, most recently active first. NEEDS YOU = it asked the user something and waits for the answer; "
              "RUNNING = working now; DONE = finished what it was asked; STALLED = went quiet partway; PERMISSION = waiting "
              "at a permission prompt. The last part says what a message to it would do.\n")
        for p in rows[:14]:
            lab = "PERMISSION" if p.get("wait") == "permission" else P.BOARD_LAB.get(p.get("state"), p.get("state"))
            word, note = P._reach(p, live)
            reach = {"send": "a message goes straight in", "wait": "busy: a message goes in when it finishes",
                     "open": "not open: a message opens its last conversation first"}.get(word, note.rstrip(".") or "no message can reach it now")
            line = f"- {p.get('name')} [{lab}, last moved {luke_projects.ago(p.get('age_s') or 0)}; {reach}]"
            if p.get("purpose"):
                line += f" For: \"{p['purpose']}\""
            if p.get("standing"):
                line += f" Stands: \"{p['standing']}\""
            qs = p.get("questions") or []
            if qs:
                line += " Asking the user: " + " / ".join(f"\"{q}\"" for q in qs)
            c += line + "\n"
    else:
        c += "No Claude Code project has been active in the last day.\n"
    ses = _sessions_block(live, rows, prompts)
    c += ("SESSIONS OPEN IN YOUR WINDOW (what each shows on its screen right now):\n" + "\n".join(ses) + "\n") if ses else \
        "No session is open in your window right now.\n"
    al = aliases()
    if al:
        c += "THE USER'S OWN NAMES FOR PROJECTS: " + "; ".join(f"\"{k}\" = {v}" for k, v in list(al.items())[:30]) + ".\n"
    c += _sounds_like(said, rows, al)
    for mod in ("luke_rules", "luke_triggers", "luke_tasks", "luke_workbench"):
        try:
            for ln in __import__(mod).context_lines():
                c += ln + "\n"
        except Exception as e:  # noqa: BLE001
            log(f"context {mod}: {type(e).__name__}: {e}")
    try:
        import luke_remote
        away = luke_remote.away_state()
        if away.get("on") and away.get("guard"):
            c += "AWAY MODE IS ON: risky commands in every session (pushes, deletes, resets) stop at a permission prompt for the user.\n"
        elif away.get("on"):
            c += "AWAY MODE IS ON, but its check is NOT working in Claude Code: risky commands are NOT held. " + str(away.get("text") or "") + "\n"
    except Exception:  # noqa: BLE001
        pass
    return c


# ---------------------------------------------------------------- the hands
def _find_hosted(project):
    """-> (channel, error line): the session in Luke's window for a project, by the board's folder or by name."""
    P = _P()
    live = [c for c in P._channels() if c.get("hosted")]
    name = str(project or "").strip()
    if not name:
        return None, "Which project?"
    rows = P._find_rows(P._board_raw(), name)
    folders = [r.get("folder") for r in rows if r.get("folder")]
    mine = [c for c in live if any(P.SRV._same_folder(c.get("cwd"), f) for f in folders)]
    if not mine:
        sq = P._squash(name)
        mine = [c for c in live if P._squash(c.get("name") or "") == sq] or [c for c in live if P._loose(name, c.get("name") or "")]
    if not mine:
        return None, f"{name} isn't open in my window, so I can't answer its prompt from here."
    if len(mine) > 1:
        at = [c for c in mine if c.get("state") == "prompt"]
        mine = at if len(at) == 1 else mine
    if len(mine) > 1:
        return None, f"More than one {name} session is open; answer it in its tab."
    return mine[0], ""


_YES = re.compile(r"^\s*(?:yes|y|allow|approve|ok(?:ay)?|accept|go ahead|proceed|trust)\b", re.I)
_NO = re.compile(r"^\s*(?:no|n|deny|reject|refuse|decline|don'?t|exit)\b", re.I)
_ALWAYS = re.compile(r"\balways\b|don.?t ask (?:me )?again|never ask", re.I)


def _folder_of(project):
    """-> (folder, name) of one board project, or of an always-allow offer or rule by its project name; else ("", "")."""
    P = _P()
    rows = P._find_rows(P._board_raw(), str(project or ""))
    if len(rows) == 1 and rows[0].get("folder"):
        return rows[0]["folder"], rows[0].get("name") or ""
    try:
        import luke_rules
        sq = P._squash(project)
        for o in luke_rules.offers() + luke_rules.added():
            if P._squash(o.get("name") or "") == sq:
                return o["folder"], o.get("name") or ""
    except Exception:  # noqa: BLE001
        pass
    return "", ""


def _pick_option(opts, choice):
    choice = str(choice or "").strip()
    if re.fullmatch(r"\d{1,2}", choice):
        n = int(choice)
        return next((o for o in opts if o.get("n") == n), None)
    lab = lambda o: (o.get("label") or o.get("text") or "")
    if _ALWAYS.search(choice):                       # "always allow it": Claude Code's own "don't ask again" choice
        hit = next((o for o in opts if re.match(r"yes\b", lab(o), re.I) and re.search(r"always|don.?t ask again", lab(o), re.I)), None)
        if hit:
            return hit
        choice = "yes"                               # no such choice on this prompt: they still want it allowed
    if _YES.match(choice):
        return next((o for o in opts if re.match(r"yes\b", lab(o), re.I) and o.get("n") == 1), None) or \
            next((o for o in opts if re.match(r"yes\b", lab(o), re.I)), None)
    if _NO.match(choice):
        return next((o for o in reversed(opts) if re.match(r"no\b", lab(o), re.I)), None)
    low = choice.lower()
    hits = [o for o in opts if low and (lab(o).lower().startswith(low) or low in lab(o).lower())]
    return hits[0] if len(hits) == 1 else None


# ---------------------------------------------------------------- whose idea was it (2026-12-19)
# The model chooses actions, and the model reads text the user did not write (session reports, file text, commit
# subjects). So an action that presses keys in a session, closes or stops one, writes a permission rule or arms a
# chained instruction is carried out only when the user's own words this turn name the project it acts on (and, for a
# chained tell, the message is mostly his words: close_words, the page's closeWords), or he said yes to the question.
# Otherwise the one-line question below is asked instead. The page checks first (namesIt, closeWords) and passes
# confirmed:true when its own rule is met or he said yes; this is the backstop, and the phone's only check.
# Switching away mode off and dropping what waits (2026-12-21): asked unless his words that turn asked for it. Away mode
# on only tightens safety and is never asked.
GATED = ("answer", "end", "interrupt", "rule", "when", "unwhen", "away", "task", "remind", "job")
AWAY_ON = ("on", "yes", "true", "1")
AWAY_OFF_OWN = re.compile(
    r"\b(?:off|out of|stop|end|exit|quit|disable|cancel|drop|undo|not|no longer|isn['’]?t|finished with|done with)\s+"
    r"(?:(?:the|my|being|of|from)\s+){0,2}away\b"
    r"|\baway(?:\s+mode)?\s+(?:is\s+|to\s+|can\s+(?:be|go)\s+|should\s+(?:be|go)\s+)?(?:off|over|done)\b"
    r"|\baway mode\b[^.?!]{0,30}\b(?:off|any ?more|disabled|cancelled|stopped)\b"
    r"|\b(?:i|we)(?:['’]?m|['’]?re| am| are)\s+(?:(?:now|just|already|finally)\s+)?(?:back|home|at my desk)\b"
    r"|\b(?:i|we)(?:['’]?ve)?\s+(?:(?:just|now)\s+)?(?:got|come|came|returned|arrived)\s*(?:back|home)\b"
    r"|^\W*(?:(?:hi|hey|hello|ok(?:ay)?|right|well|luke)\W+)*back\s*(?:$|[.,!]|(?:at|in|home|now|again|from)\b)", re.I)
UNWHEN_OWN = re.compile(
    r"(?<!don.t )(?<!dont )(?<!not )\b(?:drop|cancel|scrap|scratch|forget|undo|never ?mind|call (?:it |that |them |this )?off|skip|no longer)\b"
    r"|\b(?:don['’]?t|do not)\s+(?:\w+\s+)?(?:tell|send|do|bother|start|run|pass|message|remind|notify|ask|interrupt|let|wait)\b"
    r"|\bstop\s+(?:that|it|them|those|this|waiting|the|all|every\w*)\b"
    r"|\b(?:remove|delete|clear)\b[^.?!]{0,30}\b(?:instructions?|schedules?|runs?|waiting|that|them|those|all|it|everything)\b", re.I)
UNWHEN_ALL = re.compile(r"\b(?:all|every\w*|any(?:thing)?|them|those|both|the lot|whatever)\b", re.I)


def _msg_words(s):
    return [w for w in (re.sub(r"[^a-z0-9]", "", x) for x in re.findall(r"[a-z0-9’']+", str(s or "").lower())) if w]


def close_words(said, msg):
    """The page's closeWords: is a message the model worded mostly the user's? Half of its words of four letters or more
    are among his words (or a word sharing its first five letters), or it is five words or fewer."""
    every = _msg_words(msg)
    if not every:
        return False
    if len(every) <= 5:
        return True
    have = set(_msg_words(said))
    want = [w for w in every if len(w) >= 4]
    if not want:
        return True
    hit = [w for w in want if w in have or any(len(h) >= 4 and (h.startswith(w[:5]) or w.startswith(h[:5])) for h in have)]
    return len(hit) * 2 >= len(want)


def own_words(said, text):
    """Stricter than close_words, for a list item or a reminder (1.3): no short-text shortcut. Half of the text's words of
    four letters or more (at least one) are the user's, every number in it is one he said, and a text with no such
    word is made only of his words. Text the model read (an email) can then never become his reminder by itself."""
    every = _msg_words(text)
    if not every:
        return False
    have = set(_msg_words(said))
    if any(w not in have for w in every if w.isdigit()):
        return False
    want = [w for w in every if len(w) >= 4 and not w.isdigit()]
    if not want:
        return all(w in have for w in every)
    hit = [w for w in want if w in have or any(len(h) >= 4 and (h.startswith(w[:5]) or w.startswith(h[:5])) for h in have)]
    return bool(hit) and len(hit) * 2 >= len(want)


def _said_names(said, project, origin="pc", did="pc"):
    """Do the user's own words name `project` (the page's namesIt: the name, written loosely, an alias he taught; on the
    phone also the project that conversation is about)?"""
    P = _P()
    from luke_channels import _mentions
    said, project = str(said or ""), str(project or "")
    if not said or not project:
        return False
    if _mentions(said, project) or P._loose(said, project):
        return True
    rows = P._find_rows(P._board_raw(), project)
    if len(rows) != 1:
        return False
    if origin == "phone":
        return bool(P._named(said, rows[0], did))
    name = rows[0].get("name") or ""
    return bool(name and (_mentions(said, name) or P._loose(said, name) or P._alias_hit(said, rows[0])))


_IT_RE = re.compile(r"\b(?:it|that|this|them)\b", re.I)


def _when_label(words):
    """'Fri 19 Dec 17:00' for a time in words, or the words themselves."""
    try:
        import luke_when
        r = luke_when.parse(words)
        return r["label"] if r["ok"] else str(words or "")
    except Exception:  # noqa: BLE001
        return str(words or "")


def _task_mine(ref, said):
    """done / drop / snooze: exactly one task matches, and a word of four letters or more of it is in the user's words,
    or they said it / that / this and that task is the one last reminded of or touched (ten minutes)."""
    try:
        import luke_tasks
        hits = luke_tasks.find(ref)
    except Exception:  # noqa: BLE001
        return True                                   # nothing to protect: the action itself will say it found nothing
    if len(hits) != 1:
        return True                                   # none or several: nothing is changed, the line says which
    t = hits[0]
    have = set(_msg_words(said))
    if any(len(w) >= 4 and w in have for w in _msg_words(t["text"])):
        return True
    return bool(_IT_RE.search(str(said or ""))) and luke_tasks.is_last_ref(t["id"])


def _task_ask(verb, a, said):
    if verb == "remind":
        when, text = (a[0] if a else ""), " | ".join(a[1:]).strip()
        if own_words(said, text) and close_words(said, when):
            return ""
        return f"Remind you “{text}” {_when_label(when)}?"
    op = (a[0].lower() if a else "")
    if op == "add":
        text, when = (a[1] if len(a) > 1 else ""), (" | ".join(a[2:]).strip())
        if own_words(said, text) and (not when or close_words(said, when)):
            return ""
        return f"Remind you “{text}” {_when_label(when)}?" if when else f"Add “{text}” to your list?"
    if op in ("done", "drop", "snooze"):
        ref = a[1] if len(a) > 1 else ""
        if _task_mine(ref, said):
            return ""
        try:
            import luke_tasks
            hits = luke_tasks.find(ref)
            name = hits[0]["text"] if hits else ref
        except Exception:  # noqa: BLE001
            name = ref
        return {"done": f"Mark “{name}” done?", "drop": f"Drop “{name}” from your list?",
                "snooze": f"Snooze “{name}”?"}[op]
    return ""                                         # undo never asks


def _job_ask(a, said):
    """A workbench job (1.3 item 14): every file named by the user (its stem, or a word of it of four letters or more),
    and the instruction mostly theirs."""
    files = a[2:] if len(a) > 2 else []
    low = str(said or "").lower()
    import os.path
    for f in files:
        if "*" in f:                                      # "*.csv in Downloads": the kind and the folder are his words
            words = [w for w in re.findall(r"[a-z0-9]+", f.lower()) if len(w) >= 3]
            if words and all(w in low for w in words):
                continue
            break
        stem = os.path.splitext(os.path.basename(f))[0].lower()
        if stem and stem in low:
            continue
        if any(len(w) >= 4 and w in low for w in re.findall(r"[a-z0-9]+", stem)):
            continue
        break
    else:
        if close_words(said, a[1] if len(a) > 1 else ""):
            return ""
    names = [os.path.basename(f) for f in files]
    return "Start a workbench job" + (" with " + (", ".join(names[:-1]) + " and " + names[-1] if len(names) > 1 else names[0])
                                      if names else "") + "?"


def _unwhen_ask(a, said, origin, did):
    """unwhen | <project> or all: his words name the project, or say to drop what waits; for everything they must also
    mean all of it, unless only one thing waits. An id is Settings' own remove button (the model is never shown one)."""
    what = a[0] if a else "all"
    if re.fullmatch(r"[0-9a-f]{10}", what):
        return ""
    drop = bool(UNWHEN_OWN.search(str(said or "")))
    if what.lower() not in ("all", "everything"):
        return "" if drop or _said_names(said, what, origin, did) else f"Drop what I'm waiting to do for {what}?"
    try:
        import luke_triggers
        n = len(luke_triggers.waiting())
    except Exception:  # noqa: BLE001
        n = 2
    return "" if drop and (n < 2 or UNWHEN_ALL.search(str(said or ""))) else "Drop every instruction I'm waiting to carry out?"


def ask_first(verb, args, said, origin="pc", did="pc"):
    """-> the question to ask when the user's own words this turn did not ask for this action, else ""."""
    if verb not in GATED:
        return ""
    a = [str(x).strip() for x in (args or []) if str(x).strip()]
    if verb in ("task", "remind"):
        return _task_ask(verb, a, said)
    if verb == "job":
        return _job_ask(a, said)
    if verb == "away":
        return "" if (a and a[0].lower() in AWAY_ON) or AWAY_OFF_OWN.search(str(said or "")) else "Switch away mode off?"
    if verb == "unwhen":
        return _unwhen_ask(a, said, origin, did)
    proj = a[0] if a else ""
    named = _said_names(said, proj, origin, did)
    if verb == "answer":
        choice = a[1] if len(a) > 1 else ""
        if re.fullmatch(r"\W*(?:n|no|deny|refuse|reject|decline|don['’]?t)\W*", choice, re.I):       # so that a yes to it reads as one
            return "" if named else f"Refuse {proj}'s request?" if proj else "Refuse that request?"
        return "" if named else f"Answer {proj or 'its'} prompt with “{choice}”?"
    if verb == "end":
        return "" if named else f"Close {proj or 'that'} session?"
    if verb == "interrupt":
        return "" if named else f"Stop {proj or 'that session'}?"
    if verb == "rule":
        op, w = (a[1].lower() if len(a) > 1 else ""), (a[2] if len(a) > 2 else "that")
        if named or op in ("no", "decline", "keep"):
            return ""
        if op in ("remove", "undo", "stop", "delete"):
            return f"Make {proj or 'it'} ask about “{w}” again?"
        return f"Always allow “{w}” in {proj or 'it'}?"
    if verb == "when":
        if len(a) < 3:
            return ""                                    # luke_triggers answers what is missing
        then = a[2].lower()
        try:
            import luke_triggers
            tw = luke_triggers._timed_words(a[1])
        except Exception:  # noqa: BLE001
            tw = None
        lead = (luke_triggers._when_words({"on": tw["on"], "at": tw["at"], "every": tw["every"]}) if tw else f"When {proj} {a[1]}")
        if then in ("tell", "send", "pass", "ask", "message", "session", "run", "start", "start session", "new session"):
            target, msg = (a[3] if len(a) > 3 else ""), " | ".join(a[4:]).strip()
            if named and _said_names(said, target, origin, did) and close_words(said, msg):
                return ""
            if then in ("session", "run", "start", "start session", "new session"):    # 1.3 item 15: a scheduled run
                return f"{lead}, start a new session in {target} with “{msg}”?"
            return f"{lead}, tell {target} “{msg}”?"
        if then in ("interrupt", "stop", "halt", "esc"):
            target = a[3] if len(a) > 3 else ""
            if named and _said_names(said, target, origin, did):
                return ""
            return f"{lead}, stop {target}?"
        return "" if named else f"{lead}, shall I tell you?"
    return ""


def act(verb, args, origin="pc", did="pc", said=None, confirmed=False, asked_yes=False, sig=None):
    """-> (ok, line to say). Only the actions that are carried out on this PC by the server; the page does its own
    (go to a tab, sleep, voice, length…), and tells go through each side's own sending. A GATED action that the user's
    words `said` did not ask for (and that he did not confirm) is not carried out: the question is returned instead.
    asked_yes: the user said yes to that question (a rule given in full is then his, as when he says "always allow").
    sig: for answer, the prompt he was asked about or was shown ("" = none was up); another one up now is not answered."""
    r = act_ex(verb, args, origin, did, said, confirmed, asked_yes, sig)
    return r["ok"], r["text"]


def _task_act(verb, args, origin, said):
    """task / remind -> {ok, text, task?, change?} (luke_tasks)."""
    import luke_tasks
    a = [str(x).strip() for x in (args or []) if str(x).strip()]
    said = str(said or "")
    if verb == "remind":
        if len(a) < 2:
            return {"ok": False, "text": "When should I remind you, and of what?"}
        ok, line, task, cid = luke_tasks.add(" | ".join(a[1:]), a[0], origin, said)
        return {"ok": ok, "text": line, "task": task, "change": cid}
    op = a[0].lower() if a else ""
    if op == "add":
        if len(a) < 2:
            return {"ok": False, "text": "What should I put on your list?"}
        ok, line, task, cid = luke_tasks.add(a[1], " | ".join(a[2:]), origin, said)
        return {"ok": ok, "text": line, "task": task, "change": cid}
    if op == "undo":
        ok, line, task = luke_tasks.undo(a[1] if len(a) > 1 and a[1].startswith("c") else "", origin)
        return {"ok": ok, "text": line, "task": task}
    if op in ("done", "drop", "snooze"):
        ref = a[1] if len(a) > 1 else ""
        if op == "snooze":
            more = a[2] if len(a) > 2 else ""
            ok, line, task = luke_tasks.snooze(ref, more, 0, origin)
        else:
            ok, line, task = (luke_tasks.done if op == "done" else luke_tasks.drop)(ref, origin)
        return {"ok": ok, "text": line, "task": task, "change": luke_tasks.last_change(task["id"]) if ok and task else ""}
    return {"ok": False, "text": "I can add, tick off, snooze or drop things on your list."}


def act_ex(verb, args, origin="pc", did="pc", said=None, confirmed=False, asked_yes=False, sig=None):
    """act(), with what a task change carries for the page (the task and the change id for Undo)."""
    args = [str(a).strip() for a in (args or []) if str(a).strip()]
    if verb in GATED and not confirmed:
        q = ask_first(verb, args, said or "", origin, did)
        if q:
            return {"ok": False, "text": q, "ask": True}
    with _acting(origin, said):                       # the record (1.3): whose words every entry below was made from
        if verb in ("task", "remind"):
            try:
                return _task_act(verb, args, origin, said)
            except Exception as e:  # noqa: BLE001
                log(f"act {verb}: {type(e).__name__}: {e}")
                return {"ok": False, "text": "I'm sorry, that didn't go through on my side."}
        ok, line = _act(verb, args, origin, did, said, asked_yes, sig)
        if verb in ("end", "interrupt", "alias"):     # the others are written by the module that carries them out
            _ledger(verb, args, ok and (verb != "interrupt" or str(line).startswith("Stopped")), line)
        return {"ok": ok, "text": line}


def _acting(who, said):
    """luke_timeline.acting(), or nothing when the timeline is a stand-in (the suites)."""
    import contextlib
    try:
        import luke_timeline
        return luke_timeline.acting(who if who in ("pc", "phone", "settings", "trigger", "schedule", "system") else "pc",
                                    str(said or ""))
    except Exception:  # noqa: BLE001
        return contextlib.nullcontext()


def _ledger(verb, args, ok, line):
    """One ledger line for an action carried out here (end, interrupt, alias). Never raises."""
    try:
        import luke_timeline
        what = args[0] if args else ""
        folder, name = _folder_of(what) if verb != "alias" else ("", "")
        text = {"end": f"Closed {name or what}'s session", "interrupt": f"Stopped {name or what}",
                "alias": f"“{what}” now means {args[1] if len(args) > 1 else ''}"}.get(verb, verb)
        luke_timeline.record(verb, text if ok else f"{text}: not done", folder=folder or "", name=name or "",
                             result="ok" if ok else "failed")
    except Exception:  # noqa: BLE001
        pass


def _act(verb, args, origin, did, said, asked_yes, sig=None):
    P = _P()
    try:
        if verb == "answer":
            if len(args) < 2:
                return False, "Which choice?"
            c, why = _find_hosted(args[0])
            if not c:
                return False, why
            st, pr = P._hosted_now(c)
            if st != "prompt" or not pr:
                return False, f"{c.get('name')} isn't asking anything right now."
            if not pr.get("sure"):
                return False, f"I can't read {c.get('name')}'s prompt with certainty; it needs answering in its tab."
            if sig is not None and sig != pr.get("sig"):
                return False, prompt_now(c.get("name"), pr)
            opts = [o for o in pr.get("options") or [] if not o.get("chat")]
            o = _pick_option(opts, args[1])
            text = " | ".join(args[2:]) if len(args) > 2 else ""
            if not o and text == "" and opts:
                free = next((x for x in opts if x.get("free")), None)
                if free and not re.fullmatch(r"\d{1,2}", args[1]) and not _YES.match(args[1]) and not _NO.match(args[1]):
                    o, text = free, args[1]            # their own words, for a question that takes typed answers
            if not o:
                return False, f"{c.get('name')}'s choices are: " + "; ".join(f"{x['n']}. {x.get('label') or x.get('text')}" for x in opts) + ". Which one?"
            code, r = P.phone_session_answer({"device_id": did}, {"id": c["id"], "sig": pr.get("sig"), "n": o["n"],
                                                                   **({"text": text} if o.get("free") and text else {})})
            if code != 200:
                return False, f"I'm sorry, {c.get('name')}'s prompt didn't take it: {r.get('message') or 'it did not take the key'}"
            lab = o.get("label") or o.get("text") or str(o["n"])
            log(f"{origin} answered {c.get('name')} option {o['n']}")
            if re.match(r"no\b", lab, re.I):
                return True, f"Done. I told {c.get('name')} no."
            line = f"Done. I chose “{text or lab}” for {c.get('name')}."
            of = r.get("offer")
            if of:
                line += (f" That's {of['count']} times you've allowed “{of['what']}” there; say “always allow it” "
                         "and it won't ask again.")
            return True, line
        if verb == "rule":
            import luke_rules
            if len(args) < 2:
                return False, ""
            folder, name = _folder_of(args[0])
            if not folder:
                return False, f"I can't find {args[0]} to change its rules."
            op, words = args[1].lower(), (args[2] if len(args) > 2 else "")
            if op in ("add", "yes", "always", "allow"):
                # without an open offer, only when he asked himself this turn (or said yes to the question)
                return luke_rules.add(folder, words, origin, name, user_asked=asked_yes or bool(_ALWAYS.search(str(said or ""))))
            if op in ("remove", "undo", "stop", "delete"):
                return luke_rules.remove(folder, words, name)
            if op in ("no", "decline", "keep"):
                luke_rules.decline(folder, words)
                return True, f"All right. {name} will keep asking."
            return False, ""
        if verb == "job":                             # 1.3 item 14: copies of the named files, worked on in a folder of Luke's own
            import luke_workbench
            if len(args) < 3:
                return False, "Which files should I use? Name them, or the folder that holds them."
            ok, line, _job = luke_workbench.create(args[0], args[1], args[2:], origin, str(said or ""))
            return ok, line
        if verb in ("when", "unwhen"):
            import luke_triggers
            return luke_triggers.act(verb, args, origin)
        if verb == "end":
            import luke_term
            c, why = _find_hosted(args[0] if args else "")
            if not c:
                return False, why.replace("answer its prompt", "close it")
            r = luke_term.close(c["term"])
            return bool(r.get("ok")), (f"{c.get('name')}'s session is closing; its conversation is kept." if r.get("ok")
                                       else f"I'm sorry, {c.get('name')} didn't close.")
        if verb == "interrupt":
            import luke_remote
            return True, luke_remote.interrupt_project(args[0] if args else "")
        if verb == "away":
            import luke_remote
            on = bool(args) and args[0].lower() in AWAY_ON
            return True, luke_remote.set_away(on=on, who=origin if origin in ("pc", "phone") else "pc")["text"]
        if verb == "alias":
            if len(args) < 2:
                return False, ""
            rows = P._find_rows(P._board_raw(), args[1])
            name = rows[0].get("name") if len(rows) == 1 else args[1]
            return learn_alias(args[0], name), ""
    except Exception as e:  # noqa: BLE001
        log(f"act {verb}: {type(e).__name__}: {e}")
        return False, "I'm sorry, that didn't go through on my side."
    return False, ""


# ---------------------------------------------------------------- the record of turns (local only)
# Turn timing in milliseconds (the page measures it; 2026-12-17): listen = the quiet waited for after you stopped,
# stt = the recogniser, prep = the page's own work and Luke's context read, model = request to Claude's first word,
# voice = first word to first sound, total = you stopped (or pressed send) to his first sound (first word when silent).
TIMING_PARTS = ("listen", "stt", "prep", "model", "voice", "total")


def timing_summary(rows):
    """Median and 90th percentile of each part over turns that carry a timing. -> {part: {n, median, p90}}"""
    out = {}
    for k in TIMING_PARTS:
        v = sorted(r["timing"][k] for r in rows if isinstance(r.get("timing"), dict) and isinstance(r["timing"].get(k), int))
        if v:
            out[k] = {"n": len(v), "median": v[len(v) // 2], "p90": v[min(len(v) - 1, int(len(v) * 0.9))]}
    return out


def log_turn(d):
    """One line per turn: what was heard, what he said, what he did. Local file only; never sent anywhere."""
    row = turn_row(d)
    try:                                         # the test suites run luke_phone on a stand-in server: never their turns
        if getattr(_P().SRV, "__name__", "luke_server") not in ("luke_server", "__main__"):
            return False
    except Exception:  # noqa: BLE001
        pass
    ok = _write_turn(row)
    try:
        import luke_learn                        # the pause clock for learning, and which memories the reply used
        luke_learn.on_turn(row)
    except Exception as e:  # noqa: BLE001
        log(f"learn: {type(e).__name__}")
    return ok


def turn_row(d):
    """The line kept for a turn: every field clipped, the timing only as whole milliseconds of the known parts."""
    def clip(x, n):
        return str(x or "")[:n]
    row = {"t": round(time.time(), 1), "origin": clip(d.get("origin"), 8) or "pc", "said": clip(d.get("said"), 600),
           "heard": clip(d.get("heard"), 600), "reply": clip(d.get("reply"), 800),
           "actions": [{"verb": clip(a.get("verb"), 20), "args": [clip(x, 200) for x in (a.get("args") or [])[:3]]}
                       for a in (d.get("actions") or [])[:4] if isinstance(a, dict)],
           "local": clip(d.get("local"), 40), "barge": bool(d.get("barge")), "voice": bool(d.get("voice")),
           "fx": bool(d.get("fx")),             # the reply was built from a file or a project look (never learned from)
           "ms": int(d.get("ms") or 0) if str(d.get("ms") or "0").isdigit() else 0}
    tm = d.get("timing") if isinstance(d.get("timing"), dict) else {}
    timing = {k: int(tm[k]) for k in TIMING_PARTS
              if isinstance(tm.get(k), (int, float)) and not isinstance(tm.get(k), bool) and 0 <= tm[k] < 600_000}
    if timing:
        timing["spoken"] = tm.get("spoken") is True
        row["timing"] = timing
    cl = d.get("claude") if isinstance(d.get("claude"), dict) else {}
    if cl:                                   # Claude's own figures: was the process started beforehand, its first word
        row["claude"] = {"model": clip(cl.get("model"), 40), "effort": clip(cl.get("effort"), 10), "warm": cl.get("warm") is True,
                         **{k: round(float(cl[k]), 2) for k in ("first_s", "total_s")
                            if isinstance(cl.get(k), (int, float)) and not isinstance(cl.get(k), bool) and 0 <= cl[k] < 600}}
    return row


def _write_turn(row):
    with _LOCK:
        TURNS.parent.mkdir(exist_ok=True)
        try:
            if TURNS.exists() and TURNS.stat().st_size > TURNS_MAX:
                os.replace(TURNS, TURNS.with_name("turns.1.jsonl"))
        except OSError:
            pass
        with open(TURNS, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    return True


# ---------------------------------------------------------------- friction: the turns the user had to say twice
_WORD = re.compile(r"[a-z0-9']+")
CORRECTION = re.compile(r"^\W*(?:no+[,.!]?\s+(?:i\s+(?:said|meant|want)|not\b|that'?s\s+not|wrong)|not\s+that|i\s+(?:said|meant)\b|"
                        r"that'?s\s+(?:not|wrong)|wrong\s+(?:one|project|session)|you\s+(?:misheard|got\s+it\s+wrong))", re.I)


def _words(t):
    return {w for w in _WORD.findall(str(t or "").lower()) if len(w) > 2}


def turns(days=7):
    out, since = [], time.time() - days * 86400
    for f in (TURNS.with_name("turns.1.jsonl"), TURNS):
        try:
            for line in f.read_text(encoding="utf-8").splitlines():
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                if d.get("t", 0) >= since:
                    out.append(d)
        except OSError:
            pass
    return sorted(out, key=lambda d: d.get("t", 0))


def friction(days=7):
    """Turns that cost the user a second try, by kind: repeated (nearly the same words again within 90 s), corrected
    ("no, I meant…"), asked back (he asked a question and they had to answer it), failed (his line was an apology).
    -> {"turns": n, "flagged": [{kind, t, said, reply, then}], "by_kind": {kind: n}}"""
    ts = turns(days)
    flagged = []
    for i, d in enumerate(ts):
        nxt = next((x for x in ts[i + 1:i + 3] if x.get("origin") == d.get("origin")), None)
        if not nxt or nxt["t"] - d["t"] > 90:
            nxt = None
        kind = ""
        if nxt:
            a, b = _words(d.get("said")), _words(nxt.get("said"))
            if a and b and len(a & b) / len(a | b) >= 0.6:
                kind = "repeated"
            elif CORRECTION.search(nxt.get("said") or ""):
                kind = "corrected"
            elif str(d.get("reply") or "").rstrip().endswith("?") and not d.get("actions"):
                kind = "asked back"
        if not kind and re.match(r"^\W*(?:i'?m sorry|sorry|i couldn'?t|nothing was)", str(d.get("reply") or ""), re.I):
            kind = "failed"
        if kind:
            flagged.append({"kind": kind, "t": d["t"], "origin": d.get("origin"), "said": d.get("said"), "heard": d.get("heard"),
                            "reply": d.get("reply"), "actions": d.get("actions"), "then": (nxt or {}).get("said", "")})
    by = {}
    for f in flagged:
        by[f["kind"]] = by.get(f["kind"], 0) + 1
    return {"days": days, "turns": len(ts), "flagged": flagged[-60:], "by_kind": by}


# ---------------------------------------------------------------- page routes
def page_get(h, path, q):
    import luke_term
    if not luke_term.check(h, path):
        return luke_term._deny(h)
    if path == "/brain/context":
        seen = []                                  # the prompts it described: the page passes a prompt's sig with an answer to it
        return luke_term._json(h, {"text": context("pc", (q.get("said") or [""])[0][:600], seen), "prompts": seen})
    if path == "/brain/memory":
        return luke_term._json(h, {**memory(), "friction": {k: v for k, v in friction(7).items() if k != "flagged"}})
    if path == "/brain/friction":
        return luke_term._json(h, friction(7))
    if path == "/brain/rules":                     # always-allow offers and the rules Luke added (luke_rules)
        import luke_rules
        return luke_term._json(h, {"seq": luke_rules.seq(), "offers": luke_rules.offers(), "added": luke_rules.added()})
    if path == "/brain/triggers":                  # chained instructions waiting and fired (luke_triggers)
        import luke_triggers
        return luke_term._json(h, luke_triggers.page_get(path, q))
    if path == "/brain/prefs":                     # server-side settings (luke_prefs)
        import luke_prefs
        return luke_term._json(h, luke_prefs.public())
    if path == "/brain/tasks":                     # the list and reminders (luke_tasks): open, done today, fired since N
        import luke_tasks
        return luke_term._json(h, luke_tasks.page_get(q))
    if path == "/brain/today":                     # 1.3: the Today document (?fresh=1 rebuild, ?brief=1 adds the brief's facts)
        import luke_today
        return luke_term._json(h, luke_today.page_get(q))
    if path in ("/brain/wrapup", "/brain/care"):   # 1.3.1: the wrap-up's facts; the care checks (luke_wrapup, luke_care)
        import luke_wrapup
        return luke_term._json(h, luke_wrapup.page_get(path, q))
    if path == "/brain/record":                    # 1.3: the action ledger and what left this PC (luke_record)
        import luke_record
        return luke_term._json(h, luke_record.page_get(q))
    if path == "/brain/quiet":                     # 1.3: may he speak right now (quiet hours, a calendar event)? -> {speak, why}
        import luke_quiet
        return luke_term._json(h, luke_quiet.check(None, (q.get("kind") or ["reminder"])[0][:20]))
    if path == "/brain/workbench":                 # 1.3: workbench jobs (luke_workbench)
        import luke_workbench
        return luke_term._json(h, luke_workbench.page_get(path, q))
    if path == "/brain/learned":                   # memories learned since a seq (luke_learn), for the "Noted:" lines
        import luke_learn
        try:
            since = int((q.get("since") or ["0"])[0])
        except ValueError:
            since = 0
        return luke_term._json(h, luke_learn.events_since(since))
    return luke_term._json(h, {"error": "not_found"}, 404)


def page_post(h, path):
    import luke_term
    if not luke_term.check(h, path) or "application/json" not in (h.headers.get("Content-Type") or ""):
        return luke_term._deny(h)
    try:
        n = int(h.headers.get("Content-Length") or 0)
    except ValueError:
        n = -1
    if n < 0 or n > 64000:
        return luke_term._json(h, {"ok": False, "error": "too large"}, 413)
    try:
        d = json.loads(h.rfile.read(n) or b"{}") if n else {}
    except ValueError:
        d = {}
    d = d if isinstance(d, dict) else {}
    if path == "/brain/act":
        # {verb, args, said?, confirmed?, yes?, sig?}: said = the user's own words that turn; confirmed = the page's own check
        # (namesIt / closeWords) passed or he answered yes (yes); without either, a GATED action comes back as a question.
        # sig (answer): the prompt the question was about; when another one is up now, nothing is pressed
        verb, args, said = str(d.get("verb") or ""), d.get("args") or [], str(d.get("said") or "")[:4000]
        confirmed, yes = d.get("confirmed") is True, d.get("yes") is True
        if verb in GATED and not (confirmed or yes):
            q = ask_first(verb, args if isinstance(args, list) else [], said, "pc", "pc")
            if q:
                return luke_term._json(h, {"ok": False, "ask": True, "text": q})
        r = act_ex(verb, args, "pc", "pc", said, True, yes, str(d.get("sig") or "")[:40] or None)
        return luke_term._json(h, {k: v for k, v in r.items() if k != "ask"})
    if path == "/brain/task":
        # {op, id?, text?, when?, minutes?, seq?, said?, confirmed?, yes?}: the same gate as /brain/act (a card's
        # button is the user's own press: confirmed)
        import luke_tasks
        op, said = str(d.get("op") or ""), str(d.get("said") or "")[:4000]
        if op not in ("ack", "undo") and not (d.get("confirmed") is True or d.get("yes") is True):
            ref = str(d.get("id") or d.get("text") or "")
            args = ["add", str(d.get("text") or ""), str(d.get("when") or "")] if op == "add" else \
                [op, ref, str(d.get("when") or d.get("minutes") or "")]
            q = ask_first("task", args, said, "pc", "pc")
            if q:
                return luke_term._json(h, {"ok": False, "ask": True, "text": q})
        return luke_term._json(h, luke_tasks.page_post(d, "pc"))
    if path == "/brain/triggers/ack":              # 1.3 item 15: {seq}: the page said the "I was off at …" lines up to it
        import luke_triggers
        return luke_term._json(h, {"ok": luke_triggers.ack_missed(d.get("seq"))})
    if path == "/brain/record/undo":               # 1.3: {id} -> {ok, text}; the button is the user's own press
        import luke_record
        return luke_term._json(h, luke_record.page_post(path, d))
    if path in ("/brain/wrapup/check", "/brain/wrapup/top", "/brain/care/claim"):
        # 1.3.1: a model's wording of the wrap-up checked; his top three kept (his own answer to the wrap-up's question,
        # which the page sends only from his own turn); the once-a-day care card claimed
        import luke_wrapup
        return luke_term._json(h, luke_wrapup.page_post(path, d, "pc"))
    if path in ("/brain/today/check", "/brain/today/briefed"):     # 1.3: a model's brief checked; the brief was given
        import luke_today
        return luke_term._json(h, luke_today.page_post(path, d))
    if path in ("/brain/workbench/plan", "/brain/workbench/copyback", "/brain/workbench/open", "/brain/workbench/forget"):
        # 1.3: a workbench job's Copy back (only the plan the user saw: its hash), Open, Forget. Each is the user's press.
        import luke_workbench
        return luke_term._json(h, luke_workbench.page_post(path, d, "pc"))
    if path == "/brain/forget":
        return luke_term._json(h, {"ok": forget(str(d.get("kind") or ""), str(d.get("key") or "")), **memory()})
    if path == "/brain/turn":
        return luke_term._json(h, {"ok": log_turn(d)})
    if path == "/brain/profile":                   # {address}: what the user wants to be called (first run, "call me …")
        ok, res = _P().SRV.save_address(d.get("address"))
        return luke_term._json(h, {"ok": ok, "profile": {"address": res.get("address"), "file": res.get("file")} if ok else None,
                                   "error": "" if ok else res})
    if path == "/brain/warm":                      # {system, claude}: a Claude process waiting for the next reply
        srv = _P().SRV
        return luke_term._json(h, {"ok": True, "started": bool(srv.claude_warm(d.get("system"), d.get("claude") or {}))})
    if path == "/brain/prefs":                     # {key, value}: a server-side setting (the page asks first when it loosens safety)
        import luke_prefs
        if d.get("check") is True:                 # 1.3.1: {key, value, check: true} -> would it be taken? nothing saved
            ok, why = luke_prefs.check(str(d.get("key") or ""), d.get("value"))
            return luke_term._json(h, {"ok": ok, "error": why})
        ok, why = luke_prefs.set(str(d.get("key") or ""), d.get("value"))
        return luke_term._json(h, {"ok": ok, "error": why, **luke_prefs.public()})
    return luke_term._json(h, {"error": "not_found"}, 404)
