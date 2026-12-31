"""Remote access from the phone (2026-12-16): the inbox, quick replies, stopping and ending a session, what changed
(commits, files, diffs), the "while you were away" digest, starting new work, files from the phone, away mode, and
the PC's reachability (kept awake while work runs, Wake-on-LAN details). The routes are in luke_phone's handler (the
phone, paired device checked) and its page routes (Luke's own page). Nothing here talks to anything but this PC.
"""
import hashlib
import json
import os
import platform
import re
import threading
import time
from pathlib import Path

import luke_persist
import luke_phone as P

HERE = Path(__file__).resolve().parent
AWAY_FILE = HERE / "luke_away.json"
UPLOAD_DIR = ".luke_phone"                    # inside the project the file is for
UPLOAD_MAX = 12 * 1024 * 1024
_KEYS = {}                                    # project key (12 hex) -> folder, for the new-task sheet
_LOCK = threading.RLock()


def log(line):
    P.log(line)


# ------------------------------------------------------------------------------------------------ away mode
def away_state():
    """{on, t, stay_awake, by (who switched it on: "schedule" = Luke, for a scheduled run), guard, can_install, text}. guard:
    whether the check that holds risky commands is really in Claude Code's settings and is this copy's; can_install:
    whether Luke can put it there (not while hooks are off or the settings can't be read); text says what is true."""
    try:
        d = json.loads(AWAY_FILE.read_text(encoding="utf-8"))
        st = {"on": bool(d.get("on")), "t": float(d.get("t") or 0), "stay_awake": bool(d.get("stay_awake")), "by": str(d.get("by") or "")[:20]}
    except (OSError, ValueError, TypeError, AttributeError):
        st = {"on": False, "t": 0.0, "stay_awake": False, "by": ""}
    try:
        import luke_triggers
        why = luke_triggers.guard_state()
        st["can_install"] = why in luke_triggers.GUARD_FIXABLE
    except Exception:  # noqa: BLE001
        why, st["can_install"] = "unreadable", False
    st["guard"] = not why
    if not st["on"]:
        st["text"] = "Away mode is off."
    elif not why:
        st["text"] = "Away mode is on: risky commands will ask you before they run."
    elif why == "off":
        st["text"] = "Away mode is on, but hooks are switched off in Claude Code, so risky commands won't wait for you."
    elif not st["can_install"]:
        st["text"] = "Away mode is on, but Claude Code's settings file can't be read, so risky commands won't wait for you."
    elif why == "missing":
        st["text"] = ("Away mode is on, but its check isn't installed, so risky commands won't wait for you. "
                      "Check This PC in Settings can install it.")
    else:
        st["text"] = ("Away mode is on, but its check in Claude Code needs repairing, so risky commands may not wait for you. "
                      "Check This PC in Settings can do that.")
    return st


def set_away(on=None, stay_awake=None, who="phone", record=True):
    """Away mode: risky commands in every Claude Code session ask first (luke_guard.py reads this file, once
    install_away_guard.py has put it in Claude Code's settings), whatever the session's permission mode. stay_awake: the
    PC does not sleep while you are away (luke_power). -> away_state() as it is now: `text` is the sentence to show."""
    with _LOCK:
        cur = away_state()
        was = bool(cur.get("on"))
        if on is not None:
            cur["on"], cur["t"], cur["by"] = bool(on), time.time(), str(who or "")
        if stay_awake is not None:
            cur["stay_awake"] = bool(stay_awake)
        luke_persist.write_json(AWAY_FILE, {k: cur[k] for k in ("on", "t", "stay_awake", "by")}, indent=None)
        cur = away_state()
    if on is not None:
        log(f"away mode {'on' if on else 'off'} (from the {who})")
        P.add_feed({"kind": "event", "event": "away", "text": cur["text"]}, phone=True)
        if record and bool(on) != was:                   # the record (1.3): Undo puts back what it was
            try:
                import luke_timeline
                luke_timeline.record("away", "Away mode on" if on else "Away mode off",
                                     who=who if who in luke_timeline.WHO else "pc",
                                     undo={"kind": "away", "ref": "on" if was else "off"})
            except Exception:  # noqa: BLE001
                pass
    return cur


# ------------------------------------------------------------------------------------------------ connections (1.3)
def connections():
    """GET /phone/connections: each connection's name, kind, switch and last check. Never its settings: no server,
    user name, folder, address, command or path leaves the PC this way."""
    import luke_connect
    out = []
    for c in luke_connect.conns():
        pc = luke_connect.public(c)
        last = pc.get("last") or {}
        out.append({"id": pc["id"], "name": pc["name"] or "", "kind": pc["kind"], "on": bool(pc["on"]),
                    "last": {"ok": bool(last.get("ok")) if last.get("t") else None, "t": float(last.get("t") or 0)}})
    return {"connections": out}


def connection_toggle(dev, d):
    """POST /phone/connections/toggle {id, on}: switch one connection on or off from the phone."""
    import luke_connect
    cid, on = str(d.get("id") or "")[:40], d.get("on")
    if not cid or not isinstance(on, bool):
        return 400, {"error": "bad_request", "message": "Send the connection's id and on (true or false)."}
    r = luke_connect.set_flags(cid, on=on)
    if not r.get("ok"):
        return 404, {"error": "not_found", "message": "That connection is not there any more."}
    name = r["conn"]["name"] or "That connection"
    log(f"{dev.get('device_id', '?')} connection {cid} {'on' if on else 'off'}")
    P.add_feed({"kind": "event", "event": "connection", "text": f"{name} is {'on' if on else 'off'}."}, phone=True)
    return 200, {"ok": True, "on": on}


# ------------------------------------------------------------------------------------------------ the inbox
def inbox():
    """Everything waiting for the user, oldest first: prompts on the screens of Luke's sessions (answerable), questions
    sessions have asked in their reports (answered with a reply), permission waits in windows (read-only)."""
    items, covered = [], set()
    for c in P._channels():
        if not c.get("hosted"):
            continue
        st, pr = P._hosted_now(c)
        if st == "prompt" and pr:
            row = P._row_for_folder(c.get("cwd")) or {}
            items.append({"kind": "prompt", "session_id": c["id"], "project_id": row.get("id") or "",
                          "name": row.get("name") or c.get("name") or "", "prompt": P._prompt_card(pr), "age_s": 0})
            covered.add(P._fkey(c.get("cwd")))
    for p in P._board_raw():
        if P._fkey(p.get("folder")) in covered:
            continue
        base = {"project_id": p.get("id") or "", "name": p.get("name") or ""}
        if p.get("wait") == "permission":
            items.append(dict(base, kind="permission", ask_id=p.get("ask_id") or "", text=p.get("wants") or "", age_s=p.get("wait_s") or 0))
        elif p.get("state") == "needs_you" and (p.get("questions") or p.get("wait") == "window"):
            items.append(dict(base, kind="question", ask_id=p.get("ask_id") or "", questions=list(p.get("questions") or [])[:6],
                              window=p.get("wait") == "window", age_s=p.get("age_s") or 0))
    items.sort(key=lambda x: -(x.get("age_s") or 0))
    return items


def reply(dev, d):
    """A reply to a project, from a notification or the inbox: carried out like a chat turn's tell (opened if needed).
    ask_id: the question it answers ("" = none, a word about a run that finished; left out by an older app). When another
    one stands now, nothing is sent (409 stale). Words that did not go in and are not waiting to go in are a 409 too
    (not_sent, with why), so the app keeps them; nothing is added to the conversation then. A typed reply never presses a
    permission prompt, whatever its words are: only an answer to the prompt itself does (its sig)."""
    p = P._row(str(d.get("project_id") or ""))
    text = " ".join(str(d.get("text") or "").split())[:P.TEXT_MAX]
    if not p:
        return 404, {"error": "unknown_project", "message": "That project is not on the board."}
    if not text:
        return 400, {"error": "empty", "message": "There is nothing to send."}
    ask = d.get("ask_id")
    if P.stale_reply(dev["device_id"], p, None if ask is None else str(ask)[:80]):
        return 409, dict(P.STALE)
    out = {}
    line, _offer = P._act(dev["device_id"], p, text, False, f"{p.get('name')} {text}", False, out=out)
    if not out.get("went"):
        log(f"{dev['device_id']} reply: {p.get('name')} not sent")
        said = re.search(r"\b(?:did|could|ca)n['’]t\b", line)
        return 409, {"error": "not_sent", "message": line if said else "Not sent. " + line}
    P.add_feed({"kind": "you", "text": f"To {p.get('name')}: {text}", "via": "phone"}, phone=True)
    P.add_feed({"kind": "luke", "text": line}, phone=True)
    return 200, {"ok": True, "text": line}


# ------------------------------------------------------------------------------------------------ stop and end
def _hosted(sid):
    c = next((x for x in P._channels() if x["id"] == sid), None)
    if not c:
        return None, (404, {"error": "not_found", "message": "That session is not open any more."})
    if not c.get("hosted"):
        return None, (409, {"error": "not_hosted", "message": "That session is in a window of its own: stop it there."})
    return c, None


def interrupt(dev, d):
    """The CLI's Esc: stops what the session is doing (it keeps the conversation). At a prompt it declines it."""
    import luke_term
    c, bad = _hosted(str(d.get("id") or ""))
    if bad:
        return bad
    st, pr = P._hosted_now(c)
    if st == "prompt" and (pr or {}).get("kind") in ("trust", "resume"):
        # Esc at Claude Code's start-up question closes it (seen 2026-12-16): answer the question instead
        return 409, {"error": "startup", "message": f"{c.get('name')} is asking a start-up question; Esc would close it. Answer it instead."}
    ok = luke_term.keys(c["term"], "\x1b")
    log(f"{dev['device_id']} interrupted {c.get('name')}")
    return (200, {"ok": True, "name": c.get("name")}) if ok else (502, {"error": "host", "message": "My session host did not take the key."})


def end(dev, d):
    import luke_term
    c, bad = _hosted(str(d.get("id") or ""))
    if bad:
        return bad
    res = luke_term.close(c["term"]) or {}
    log(f"{dev['device_id']} ended {c.get('name')}")
    return 200, {"ok": bool(res.get("ok")), "name": c.get("name")}


def interrupt_project(name):
    """For "stop <project>" said to Luke: Esc in the project's session in his window. -> the line to say."""
    import luke_term
    rows = P._find_rows(P._board_raw(), name)
    if len(rows) != 1:
        return f"I couldn’t find one project called {name}."
    p = rows[0]
    mine = [c for c in P._channels() if c.get("hosted") and P._same(c.get("cwd"), p.get("folder"))]
    if not mine:
        return f"{p.get('name')} isn't running in my window, so I can't stop it from here."
    c, _n = P._pick_open(p, mine)
    st, pr = P._hosted_now(c) if c else ("", None)
    if st == "prompt" and (pr or {}).get("kind") in ("trust", "resume"):
        return f"{p.get('name')} is asking a start-up question, so I didn't stop it (that would close it). It's in your inbox."
    if not c or not luke_term.keys(c["term"], "\x1b"):
        return f"I'm sorry, I couldn't stop {p.get('name')}."
    log(f"interrupted {p.get('name')} (asked in the conversation)")
    return f"Stopped. {p.get('name')} has been interrupted and is waiting for you."


# ------------------------------------------------------------------------------------------------ what changed
def _folder_of(pid):
    p = P._row(str(pid or ""))
    return (p.get("folder"), p) if p else (None, None)


def changes(pid):
    import luke_projects
    folder, p = _folder_of(pid)
    if not folder:
        return 404, {"error": "unknown_project", "message": "That project is not on the board."}
    r = luke_projects.changes(folder)
    if not r.get("ok") and r.get("reason") == "not_allowed":
        return 200, {"ok": False, "need_access": True, "name": p.get("name"),
                     "message": f"I'm not allowed to read {p.get('name')}'s folder yet."}
    r["name"] = p.get("name")
    r.pop("folder", None)
    return 200, r


def diff(pid, path="", commit=""):
    import luke_projects
    folder, p = _folder_of(pid)
    if not folder:
        return 404, {"error": "unknown_project", "message": "That project is not on the board."}
    if commit and not re.fullmatch(r"[0-9a-fA-F]{4,40}", commit):
        return 400, {"error": "bad_commit", "message": "That is not a commit."}
    r = luke_projects.diff(folder, path[:400], commit)
    r.pop("folder", None)
    return 200, r


def allow(dev, d):
    import luke_files
    folder, p = _folder_of(d.get("project_id"))
    if not folder:
        return 404, {"error": "unknown_project", "message": "That project is not on the board."}
    ok, msg = luke_files.allow(folder)
    log(f"{dev['device_id']} allowed reading: {p.get('name')} {'ok' if ok else 'refused'}")
    return (200, {"ok": True}) if ok else (409, {"error": "refused", "message": f"I can't read that folder: {msg}."})


# ------------------------------------------------------------------------------------------------ while you were away
def digest(since):
    """One line per project for the time since `since` (at most three days): what happened, where it stands, what it
    asks. Read from the timeline Luke keeps, the board and, for allowed folders, git."""
    import luke_timeline
    now = time.time()
    since = max(now - 3 * 86400, min(float(since or 0) or now - 3600, now))
    out = []
    for p in P._board_raw(0.0):
        folder, name = p.get("folder") or "", p.get("name") or ""
        try:
            items = luke_timeline.entries(folder, since)
            ok_c, crow, _need = luke_timeline.commits(folder, since)
        except Exception:  # noqa: BLE001
            items, crow = [], []
        items = items + (crow or [])
        asks = list(p.get("questions") or [])
        if not items and not asks and p.get("state") not in ("stalled",):
            continue
        n = {k: sum(1 for e in items if e.get("kind") == k) for k in ("turn", "sent", "commit", "start", "limit", "perm")}
        bits = []
        if n["turn"]:
            bits.append(f"{n['turn']} turn{'s' if n['turn'] != 1 else ''} finished")
        if n["commit"]:
            bits.append(f"{n['commit']} commit{'s' if n['commit'] != 1 else ''}")
        if n["sent"]:
            bits.append(f"{n['sent']} message{'s' if n['sent'] != 1 else ''} passed on")
        if n["limit"]:
            bits.append("hit the usage limit")
        out.append({"project_id": p.get("id") or "", "name": name, "state": p.get("state") or "idle",
                    "did": ", ".join(bits), "standing": p.get("standing") or "", "questions": asks[:3],
                    "stopped_by": p.get("stopped_by") or "", "last_t": max([e.get("t") or 0 for e in items] or [0])})
    order = {"needs_you": 0, "stalled": 1, "running": 2, "done": 3}
    out.sort(key=lambda x: (order.get(x["state"], 4), -x["last_t"]))
    return {"since": since, "now": now, "projects": out[:12]}


# ------------------------------------------------------------------------------------------------ new work
def _key(folder):
    return hashlib.sha1(P._fkey(folder).encode("utf-8")).hexdigest()[:12]


def projects():
    """The folders a new task can be started in: projects on the board, every project Claude Code has a session for,
    and the folders allowed for reading. Never a path typed on the phone: the phone sends back one of these keys."""
    import luke_files
    import luke_presets
    seen, out = set(), []

    def add(folder, name, row=None):
        if not folder or not os.path.isdir(folder):
            return
        if any(part.lower() == "scratch" for part in Path(folder).parts) and not (row and isinstance(row.get("age_s"), (int, float)) and row["age_s"] < 3600):
            return                                      # Luke's own test folders (eval\...\scratch\...), unless in use this hour
        k = _key(folder)
        if k in seen:
            return
        seen.add(k)
        with _LOCK:
            _KEYS[k] = folder
        pre = luke_presets.get(folder) or {}
        out.append({"key": k, "name": name or Path(folder).name, "folder": Path(folder).name,
                    "project_id": (row or {}).get("id") or "", "state": (row or {}).get("state") or "",
                    "preset": {x: pre.get(x) or "" for x in ("model", "effort", "mode")}})
    for p in P._board_raw():
        add(p.get("folder"), p.get("name"), p)
    try:
        for x in P.SRV.list_projects():
            add(x.get("cwd"), x.get("name"))
    except Exception as e:  # noqa: BLE001
        log(f"projects: {type(e).__name__}")
    try:
        for f in luke_files.allowed():
            add(str(f), Path(str(f)).name)
    except Exception:  # noqa: BLE001
        pass
    return {"projects": out[:80], "models": list(luke_presets.MODELS), "efforts": list(luke_presets.EFFORTS),
            "modes": list(luke_presets.MODES)}


def new_task(dev, d):
    """A new conversation in one of projects()'s folders, with a preset for this start only and a first instruction."""
    import luke_presets
    import luke_term
    with _LOCK:
        folder = _KEYS.get(str(d.get("key") or ""))
    if not folder:
        projects()
        with _LOCK:
            folder = _KEYS.get(str(d.get("key") or ""))
    if not folder:
        return 404, {"error": "unknown_project", "message": "Pick the project again."}
    model, effort, mode = (str(d.get(k) or "") for k in ("model", "effort", "mode"))
    if (model and model not in luke_presets.MODELS) or (effort and effort not in luke_presets.EFFORTS) or (mode and mode not in luke_presets.MODES):
        return 400, {"error": "bad_preset", "message": "That setting is not one I know."}
    prompt = luke_presets.clean_prompt(str(d.get("prompt") or ""))
    preset = {"model": model, "effort": effort, "mode": mode, "prompt": prompt}
    if not P._hosted_ok():
        return 409, {"error": "cannot_open", "message": "My session host isn't available, so I can't start it from the phone."}
    if not P.rate_ok(dev["device_id"], "open", P.OPEN_PER_HOUR, 3600.0):
        return 429, {"error": "slow_down", "message": "That is enough sessions opened from the phone for this hour."}
    res = luke_term.open_session(folder, "", fresh=True, preset=preset)
    if not res.get("ok") or not res.get("id"):
        return 409, {"error": "cannot_open", "message": f"I couldn't start it: {res.get('message') or 'no answer'}."}
    name = res.get("name") or Path(folder).name
    row = P._row_for_folder(folder) or {"id": "f:" + P._fkey(folder), "name": name, "folder": folder}
    with P._LOCK:
        P._OPENED[P._fkey(folder)] = {"hid": res["id"], "t": time.time(), "did": dev["device_id"]}
        P._FOCUS[dev["device_id"]] = {"project_id": row.get("id"), "t": time.time()}
    if prompt:
        P._watch_reply(dev["device_id"], row, {"term": res["id"]}, prompt)
    log(f"{dev['device_id']} new task: {name} ({luke_presets.describe(preset) if any(preset.values()) else 'no preset'})")
    P.add_feed({"kind": "event", "event": "opened", "project_id": row.get("id"), "name": name,
                "text": f"Started a new conversation in {name} from your phone."}, phone=True)
    return 200, {"ok": True, "name": name, "session_id": "host:" + res["id"]}


# ------------------------------------------------------------------------------------------------ files from the phone
_KINDS = ((b"\xff\xd8\xff", ".jpg", "photo"), (b"\x89PNG", ".png", "image"), (b"%PDF", ".pdf", "PDF"),
          (b"GIF87a", ".gif", "image"), (b"GIF89a", ".gif", "image"))
# 1.2.1: Office files and zips are taken by their name (all are zip archives), text keeps a known text extension
_ZIP_KINDS = {".docx": "Word document", ".xlsx": "spreadsheet", ".pptx": "presentation", ".zip": "zip archive"}
_TEXT_EXT = {".txt", ".md", ".csv", ".tsv", ".json", ".yaml", ".yml", ".xml", ".html", ".css", ".js", ".ts", ".py",
             ".log", ".ini", ".toml", ".sql", ".sh", ".ps1", ".c", ".h", ".cpp", ".cs", ".java", ".kt", ".go", ".rs", ".rb"}


def _upload_kind(name, body):
    """-> (extension, kind) for what the phone sent, by its bytes (and, for zips and text, its name); (None, None)."""
    for magic, ext, kind in _KINDS:
        if body.startswith(magic):
            return ext, kind
    if body[:4] == b"RIFF" and body[8:12] == b"WEBP":
        return ".webp", "image"
    suffix = Path(str(name or "")).suffix.lower()
    if body.startswith(b"PK\x03\x04"):
        return (suffix, _ZIP_KINDS[suffix]) if suffix in _ZIP_KINDS else (".zip", "zip archive")
    try:
        body.decode("utf-8")
    except UnicodeDecodeError:
        return None, None
    return (suffix if suffix in _TEXT_EXT else ".txt"), "text file"


def _keep_out_of_git(dest):
    """A .gitignore of its own, inside the folder: it also holds in a worktree and in a folder inside a repository, where
    the project has no .git folder to write an exclude line into (2026-12-21). Failing leaves the upload as it is."""
    try:
        with open(dest / ".gitignore", "x", encoding="utf-8") as fh:
            fh.write("*\n")
    except FileExistsError:
        pass
    except OSError as e:
        log(f"upload: {UPLOAD_DIR}/.gitignore not written ({type(e).__name__})")


def _new_file(dest, stem, ext, body):
    """Write body to a file that was not there: a second one in the same second gets -2, -3 …"""
    for n in range(1, 100):
        f = dest / f"{stem}{'' if n == 1 else f'-{n}'}{ext}"
        try:
            with open(f, "xb") as fh:
                fh.write(body)
            return f
        except FileExistsError:
            continue
    raise FileExistsError(stem)


def upload(dev, sid, name, caption, body):
    """A photo or file from the phone, saved in the project (.luke_phone, which keeps itself out of git) and mentioned to
    the session so it can open it."""
    c = next((x for x in P._channels() if x["id"] == sid), None)
    if not c:
        return 404, {"error": "not_found", "message": "That session is not open any more."}
    if not body:
        return 400, {"error": "empty", "message": "There is no file."}
    ext, kind = _upload_kind(name, body)
    if not ext:
        return 415, {"error": "type", "message": "I can take photos and images, PDFs, text files, Word, Excel and "
                                                 "PowerPoint files, and zips."}
    stem = re.sub(r"[^A-Za-z0-9_-]+", "-", Path(str(name or "phone")).stem)[:40].strip("-") or "phone"
    proj = Path(c.get("cwd") or "")
    dest = proj / UPLOAD_DIR
    try:
        dest.mkdir(exist_ok=True)
        if os.path.normcase(os.path.realpath(dest)) != os.path.normcase(os.path.join(os.path.realpath(proj), UPLOAD_DIR)):
            return 409, {"error": "linked", "message": f"The {UPLOAD_DIR} folder in {c.get('name')} is a link to another "
                                                       "folder, so I saved nothing."}
        _keep_out_of_git(dest)
        f = _new_file(dest, f"{time.strftime('%Y%m%d-%H%M%S')}-{stem}", ext, body)
    except OSError as e:
        return 500, {"error": "write", "message": f"I couldn't save it ({type(e).__name__})."}
    rel = f"{UPLOAD_DIR}/{f.name}"
    cap = " ".join(str(caption or "").split())[:1500]
    msg = f"I've put a {kind} from my phone at {rel} in this project. {cap}".strip()
    log(f"{dev['device_id']} upload: {c.get('name')} {len(body)} bytes {ext}")
    code, r = P.phone_session_send(dev, {"id": sid, "text": msg})
    if code != 200:
        r["saved"] = rel
        return code, r
    return 200, dict(r, saved=rel)


# ------------------------------------------------------------------------------------------------ status
PROVIDER_NAMES = {"claude_code": "Claude", "anthropic_api": "Claude", "openai_api": "OpenAI", "gemini_api": "Gemini",
                  "openai_compatible": "an OpenAI-compatible server", "local": "a model on this PC"}
PROVIDER_LABELS = {"claude_code": "Claude (your account)", "anthropic_api": "Claude (API key)", "openai_api": "OpenAI (API key)",
                   "gemini_api": "Gemini (API key)", "openai_compatible": "OpenAI-compatible server", "local": "A model on this PC"}
CLAUDE_MODEL_NAMES = {"haiku": "Haiku", "sonnet": "Sonnet", "opus": "Opus", "fable": "Fable"}


def provider_info():
    """Which model answers Luke (2026-12-18, for the phone's header and Settings): read-only, changed only on the PC.
    {id, label, via ("via Claude", "on this PC"), model, leaves_pc}. Never a key, never a path beyond a file's name."""
    import luke_prefs
    try:
        prefs = luke_prefs.load()
    except Exception:  # noqa: BLE001
        prefs = {"provider": ""}
    prov = prefs.get("provider", "claude_code")
    if not prov:                                          # his settings can't be read, or name a service this version lacks
        return {"id": "", "label": "Nobody yet", "name": "", "model": "", "via": "", "leaves_pc": False}
    model = ""
    try:
        if prov in ("claude_code", "anthropic_api"):
            m = str(getattr(P, "_PAGE_PREFS", {}).get("claudeModel") or "").strip()
            model = CLAUDE_MODEL_NAMES.get(m.lower(), m)
        elif prov == "local":
            model = prefs.get("local_model") or os.path.basename(str(prefs.get("local_path") or ""))
        else:
            import luke_providers
            model = luke_providers.model_of(prov, prefs)
    except Exception:  # noqa: BLE001
        model = ""
    try:
        import luke_providers
        leaves = bool(luke_providers.leaves_pc(prov, prefs))
    except Exception:  # noqa: BLE001
        leaves = prov != "local"
    name = PROVIDER_NAMES.get(prov, prov)
    return {"id": prov, "label": PROVIDER_LABELS.get(prov, prov), "name": name, "model": str(model)[:80],
            "via": ("via " + name) if leaves else "on this PC", "leaves_pc": leaves}


def focus_info(did):
    """The project this device's conversation is about (15 minutes, as the chat uses it), or None."""
    try:
        f = P._FOCUS.get(did) if did else None
        if not f or time.time() - float(f.get("t") or 0) > 900:
            return None
        row = P._row(str(f.get("project_id") or ""))
        return {"project_id": row.get("id") or "", "name": row.get("name") or ""} if row else None
    except Exception:  # noqa: BLE001
        return None


def status(did=""):
    import luke_power
    return {"away": away_state(), "power": luke_power.state(), "wol": luke_power.wol_info(), "pc": os.environ.get("COMPUTERNAME") or platform.node() or "",
            "provider": provider_info(), "focus": focus_info(did)}
