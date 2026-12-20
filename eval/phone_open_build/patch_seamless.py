"""Phone: no more "say yes", messages go straight when the user named the project, answers come back to the phone,
project information for the phone's model (2026-12-15). Applied to interface/luke_phone.py in place; the original is
backups/luke_phone.py.before-seamless.
    python patch_seamless.py
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
DST = Path(r"D:\LUKE\interface\luke_phone.py")
raw = DST.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")


def rep(old, new, count=1):
    global s
    assert s.count(old) == count, (old[:90], s.count(old))
    s = s.replace(old, new)


def splice(start, end, new):
    """Replace from the line that starts with `start` up to (not including) the line that starts with `end`."""
    global s
    i = s.index(start)
    j = s.index(end, i)
    s = s[:i] + new + s[j:]


# 1. state
rep("""_PENDING_OPEN = {}                       # device -> {project_id, name, fresh, mode, session, t}: "Open X? Say yes."
""", """_FOCUS = {}                              # device -> {project_id, t}: the project its conversation is about
_OPENED = {}                             # folder key -> {hid, t, did}: the session the phone last opened there
_GUESS = {}                              # device -> {project_id, said, t}: a card Luke filled in by guessing the project
_WATCHERS = {}                           # (device, folder key) -> {tok, t}: waiting for a session's answer
_LAST_REPLY = {}                         # device -> {project_id, name, text, t}: the last answer brought to the phone
""")
rep('_DB = {"devices": [], "settings": {"push_content": "full"}, "told": {}}',
    '_DB = {"devices": [], "settings": {"push_content": "full"}, "told": {}, "aliases": {}}')
rep("""        _DB["told"] = {str(k): float(v) for k, v in (d.get("told") or {}).items() if isinstance(v, (int, float))}
""", """        _DB["told"] = {str(k): float(v) for k, v in (d.get("told") or {}).items() if isinstance(v, (int, float))}
        al = d.get("aliases") if isinstance(d.get("aliases"), dict) else {}
        _DB["aliases"] = {str(k)[:400]: [w for w in v if isinstance(w, str) and re.fullmatch(r"[a-z][a-z0-9'-]{2,30}", w)][:8]
                          for k, v in al.items() if isinstance(v, list)}
""")
rep("""        body = json.dumps({"devices": _DB["devices"], "settings": _DB["settings"], "told": _DB["told"]}, indent=1)""",
    """        body = json.dumps({"devices": _DB["devices"], "settings": _DB["settings"], "told": _DB["told"],
                           "aliases": _DB.get("aliases") or {}}, indent=1)""")

# 2. routing, the card, opening, delivering, answers (replaces board_rows .. the old _send_opening)
splice("def board_rows():", "# ------------------------------------------------------------------------------------------------ chat turns",
       (HERE / "block_route.py.txt").read_text(encoding="utf-8"))

# 3. what the phone's model is told
splice("PHONE_NOTE = (", "def _persona(claude):", '''PHONE_NOTE = ("[THIS TURN COMES FROM THE USER'S PHONE, not the PC.] From the phone you cannot read files or look inside "
              "project folders, change the mode or model, go to sleep, or take or drop notes; if asked for one, say in one "
              "short sentence that it has to be done at the PC. Sessions CAN be opened and told things from here, and Luke "
              "does it at once: write the action lines and he reports what happened in his own line, so add no words of your "
              "own about it (never say it was opened, started, sent or passed on). To pass something to a project, write the "
              "tell line, whether or not it is open (it is opened first when it needs to be). When they want a project opened "
              "for a purpose (\\"I want to review the open items there\\"), write the tell line with that purpose as an "
              "instruction to the session, in their words (\\"Review any open items and list them.\\"). For a new or fresh "
              "conversation, also write the start_session line; to only open a project with nothing to tell it, write just "
              "the resume_session line. When they ask how a project stands or what it said, answer from the [About ...] and "
              "last-answer blocks and the board; do not open or tell anything for a question you can answer. "
              "Write no other action.")


''')

# 4. the context: what a message would do, and what is known about the project in question
rep('''def _context():
    import luke_projects''', '''def _context(said="", did=""):
    import luke_projects''')
rep('''            ch, why = target_of(p, live)
            reach = ("open in Luke: a message goes straight in" if ch else
                     "not open on the PC: a message to it, once reviewed, reopens its conversation first" if may_open(p, why) else
                     "a message cannot reach it from the phone: " + why[1].rstrip("."))''',
    '''            word, note = _reach(p, live)
            reach = {"send": "open: a message goes straight in", "wait": "open but busy: a message goes in when it finishes",
                     "open": "not open on the PC: a message to it opens its last conversation first"}.get(
                         word, "a message cannot reach it from the phone: " + note.rstrip("."))''')
rep('''          "Never claim to have looked at, opened, found or run anything.\\n")
    return c''', '''          "Never claim to have looked at, opened, found or run anything.\\n")
    return c + _about_block(said, did)''')

# 5. the chat turn
splice("OPEN_VERBS = (", "def start_turn(", (HERE / "block_chat.py.txt").read_text(encoding="utf-8") + '''def _run_turn(tid, text):
    t = _TURNS[tid]
    did = t["device"]
    try:
        kind = _model_ready()
        if not kind:
            t.update(state="error", error="My model isn't running. Open me on the PC.")
            return
        claude = kind == "claude"
        msgs = _history()
        ctx = _context(text, did) + "\\n" + PHONE_NOTE + "\\n\\n" + LENGTH.get(_PAGE_PREFS.get("length") or "brief", LENGTH["brief"])
        msgs.append({"role": "user", "content": ctx + "\\n\\n[The user says:]\\n" + text})
        messages = [{"role": "system", "content": _persona(claude)}] + msgs
        if claude:
            import luke_claude
            holder = {}
            t["_holder"] = holder
            model = _PAGE_PREFS.get("claudeModel") or luke_claude.DEFAULT_MODEL
            gen = luke_claude.reply(messages, model, 1200, holder, _PAGE_PREFS.get("claudeEffort") or "")
        else:
            gen = _stream_local(messages, 1200)
        raw = ""
        for k, v in gen:
            if k == "error":
                t.update(state="error", error=str(v)[:200] if not raw else "")
                if raw:
                    break
                return
            if k == "text":
                raw += v
                shown, _ = split_actions(raw)
                if shown.startswith(t["text"]):
                    t.update(text=shown, state="writing")
            elif k == "done":
                break
        shown, acts = split_actions(raw)
        rows = _board_raw()
        tell = next((a for a in acts if a["verb"] in ("tell", "answer", "reply") and len(a["args"]) >= 2), None)
        opn = next((a for a in acts if a["verb"] in OPEN_VERBS and a["args"]), None)
        other = [a for a in acts if a["verb"] not in ("tell", "answer", "reply") + OPEN_VERBS]
        offer, acted = None, False
        aim = tell or opn
        if aim:
            hit = _find_rows(rows, aim["args"][0])
            if len(hit) != 1:
                shown = (shown + "\\n" if shown else "") + f"I couldn’t find one project called {aim['args'][0]}."
            else:
                p = hit[0]
                msg = " | ".join(tell["args"][1:]).strip()[:TEXT_MAX] if tell else ""
                fresh = bool(NEW_SESSION_RE.search(text)) or bool(
                    opn and opn["verb"] == "start_session" and NEW_RE.search(text) and _find_rows(rows, opn["args"][0])[:1] == [p])
                shown, offer = _act(did, p, msg, fresh, text, t.get("mended"))
                acted = True
        if other:
            shown = (shown + "\\n" if shown else "") + "That has to be done at the PC."
        if not shown.startswith(t["text"]):
            t["text"] = ""                                    # the final text is not a continuation; the app gets it whole
            t["restart"] = True
        t.update(text=shown, offer=offer, state="done", done_t=time.time())
        if shown:
            add_feed({"kind": "luke", "text": shown, "turn": tid}, phone=True)
        log(f"{did} turn {tid}: {kind}, {len(text)} in, {len(shown)} out{', offer' if offer else ', acted' if acted else ''}"
            f"{', actions refused' if other else ''}")
    except Exception as e:  # noqa: BLE001
        log(f"turn {tid}: {type(e).__name__}")
        print(f"phone turn: {type(e).__name__}: {e}", file=sys.stderr)
        t.update(state="error", error="That did not work. Try again.")
    finally:
        t.pop("_holder", None)
        t["busy"] = False


''')

# 6. a recording the recogniser had to mend never sends straight
rep('''def start_turn(dev, text, via="phone"):''', '''def start_turn(dev, text, via="phone", mended=False):''')
rep('''        _TURNS[tid] = {"device": dev["device_id"], "t": now, "state": "thinking", "text": "", "error": "", "offer": None, "busy": True}''',
    '''        _TURNS[tid] = {"device": dev["device_id"], "t": now, "state": "thinking", "text": "", "error": "", "offer": None, "busy": True,
                       "mended": bool(mended)}''')
rep('''            tid = start_turn(dev, heard)
            if not tid:
                return self._out(409, {"error": "busy", "message": "Luke is still answering."})
            return self._out(200, {"heard": heard, "turn": tid})''',
    '''            tid = start_turn(dev, heard, "voice", bool((res or {}).get("repaired") or (res or {}).get("fixed")))
            if not tid:
                return self._out(409, {"error": "busy", "message": "Luke is still answering."})
            return self._out(200, {"heard": heard, "turn": tid})''')

assert "_PENDING_OPEN" not in s and "_answer_pending" not in s and "_ask_open" not in s, "leftovers of the yes step"
out = s.replace("\n", "\r\n") if crlf else s
DST.write_bytes(out.encode("utf-8"))
print("patched", DST, len(out))
