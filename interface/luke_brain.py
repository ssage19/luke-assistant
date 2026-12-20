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
    tmp = MEM_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, MEM_FILE)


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


def _sessions_block(live):
    P = _P()
    lines = []
    for c in live:
        if not c.get("hosted"):
            lines.append(f"- {c.get('name')}: a linked window of its own (messages reach it; its prompts are answered in that window).")
            continue
        st, pr = P._hosted_now(c)
        if st == "prompt" and pr and pr.get("sure"):
            lines.append(f"- {c.get('name')}: {_prompt_text(pr)}.")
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


def context(origin="pc", said=""):
    """The shared part of what Claude is shown each turn. The page adds the machine readings, what it opened and sent,
    the focus and any question of its own that is waiting; the phone adds its own note."""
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
    ses = _sessions_block(live)
    c += ("SESSIONS OPEN IN YOUR WINDOW (what each shows on its screen right now):\n" + "\n".join(ses) + "\n") if ses else \
        "No session is open in your window right now.\n"
    al = aliases()
    if al:
        c += "THE USER'S OWN NAMES FOR PROJECTS: " + "; ".join(f"\"{k}\" = {v}" for k, v in list(al.items())[:30]) + ".\n"
    c += _sounds_like(said, rows, al)
    for mod in ("luke_rules", "luke_triggers"):
        try:
            for ln in __import__(mod).context_lines():
                c += ln + "\n"
        except Exception as e:  # noqa: BLE001
            log(f"context {mod}: {type(e).__name__}: {e}")
    try:
        import luke_remote
        if luke_remote.away_state().get("on"):
            c += "AWAY MODE IS ON: risky commands in every session (pushes, deletes, resets) stop at a permission prompt for the user.\n"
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
GATED = ("answer", "end", "interrupt", "rule", "when")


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


def ask_first(verb, args, said, origin="pc", did="pc"):
    """-> the question to ask when the user's own words this turn did not ask for this action, else ""."""
    if verb not in GATED:
        return ""
    a = [str(x).strip() for x in (args or []) if str(x).strip()]
    proj = a[0] if a else ""
    named = _said_names(said, proj, origin, did)
    if verb == "answer":
        return "" if named else f"Answer {proj or 'its'} prompt with “{a[1] if len(a) > 1 else ''}”?"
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
        if then in ("tell", "send", "pass", "ask", "message"):
            target, msg = (a[3] if len(a) > 3 else ""), " | ".join(a[4:]).strip()
            if named and _said_names(said, target, origin, did) and close_words(said, msg):
                return ""
            return f"When {proj} {a[1]}, tell {target} “{msg}”?"
        if then in ("interrupt", "stop", "halt", "esc"):
            target = a[3] if len(a) > 3 else ""
            if named and _said_names(said, target, origin, did):
                return ""
            return f"When {proj} {a[1]}, stop {target}?"
        return "" if named else f"When {proj} {a[1]}, shall I tell you?"
    return ""


def act(verb, args, origin="pc", did="pc", said=None, confirmed=False, asked_yes=False):
    """-> (ok, line to say). Only the actions that are carried out on this PC by the server; the page does its own
    (go to a tab, sleep, voice, length…), and tells go through each side's own sending. A GATED action that the user's
    words `said` did not ask for (and that he did not confirm) is not carried out: the question is returned instead.
    asked_yes: the user said yes to that question (a rule given in full is then his, as when he says "always allow")."""
    P = _P()
    args = [str(a).strip() for a in (args or []) if str(a).strip()]
    if verb in GATED and not confirmed:
        q = ask_first(verb, args, said or "", origin, did)
        if q:
            return False, q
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
            on = bool(args) and args[0].lower() in ("on", "yes", "true", "1")
            luke_remote.set_away(on=on, who=origin)
            return True, ("Away mode is on: risky commands will wait for you." if on else "Away mode is off.")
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
        return luke_term._json(h, {"text": context("pc", (q.get("said") or [""])[0][:600])})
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
        # {verb, args, said?, confirmed?, yes?}: said = the user's own words that turn; confirmed = the page's own check
        # (namesIt / closeWords) passed or he answered yes (yes); without either, a GATED action comes back as a question
        verb, args, said = str(d.get("verb") or ""), d.get("args") or [], str(d.get("said") or "")[:4000]
        confirmed, yes = d.get("confirmed") is True, d.get("yes") is True
        if verb in GATED and not (confirmed or yes):
            q = ask_first(verb, args if isinstance(args, list) else [], said, "pc", "pc")
            if q:
                return luke_term._json(h, {"ok": False, "ask": True, "text": q})
        ok, line = act(verb, args, "pc", "pc", said, True, yes)
        return luke_term._json(h, {"ok": ok, "text": line})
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
        ok, why = luke_prefs.set(str(d.get("key") or ""), d.get("value"))
        return luke_term._json(h, {"ok": ok, "error": why, **luke_prefs.public()})
    return luke_term._json(h, {"error": "not_found"}, 404)
