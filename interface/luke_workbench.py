"""Personal workbench jobs (1.3 item 14): "make a budget from my three bank CSVs in Downloads".

The user names the files (or a folder that holds them); Luke COPIES them into a job folder of his own
(<workbench>/<YYYY-MM-DD> <name>/in/), writes JOB.md with the instruction and the rules, and starts a new Claude Code
conversation there in his window, with the instruction as its first message. The originals are never touched while it
works. When the session settles (back at its input box, or ended), the folder is looked at: new files (out/ and
anything else new) and changed copies in in/ are the result; a card on the page, a line on Today and a push to the
phone say so. Nothing goes back by itself: "Copy back…" shows every write first (new files beside the first original,
changed copies over their originals), and only the plan the user saw (its hash) is carried out. An original that
changed since it was copied is skipped; every original that is replaced is first copied into the job's backup/ folder.

The workbench folder is the pref `workbench_root` ("" = ~/LUKE Workbench). It is made on the first job, private to
this user, and added to the folders Luke may read (luke_files), which goes into the record.

State: interface\\luke_workbench.json (git-ignored), memory only until the server's enable(); written through
luke_persist.Store and flushed at once after every change the user can see.

    job {"id": "w"+6 hex, "name", "slug", "folder", "created", "state": "open"|"working"|"done"|"copied_back"|"failed",
         "instruction", "sources": [{"src", "rel", "size", "sha256", "mtime"}], "term", "result": {"t", "new", "changed"}|None,
         "origin", "said", "copied_t", "worked": bool, "line": str}
"""
import hashlib
import json
import os
import re
import secrets
import shutil
import sys
import threading
import time
from pathlib import Path

import luke_files
import luke_persist
import luke_presets

KEEP_JOBS = 50
MAX_FILES = 50
MAX_FILE = 200 * 1024 * 1024
MAX_TOTAL = 500 * 1024 * 1024
SLUG_MAX = 40
INSTR_MAX = 1200
_STARTED = 0.0                   # when Luke started (enable()): his session host needs a moment to list what is open
GRACE_S = 90                     # a session that has not shown up in the host's list by then counts as ended
RESULT_DAYS = 3                  # Today shows a result this long, until it is copied back or forgotten
SCAN_MAX = 2000
SKIP_DIRS = {"backup", "node_modules", "__pycache__"}
RULES = "Work only inside this folder. Put new files in out/. Never touch anything outside this folder."
TAIL = "\n\nThe files are copies in in/. Put what you make in out/. Work only inside this folder."
NOTE = "Copies went to the session; Claude Code sends what it reads to Anthropic."
RESERVED = {"con", "prn", "aux", "nul"} | {f"com{i}" for i in range(1, 10)} | {f"lpt{i}" for i in range(1, 10)}

_LOCK = threading.RLock()
_D = {"v": 1, "seq": 0, "jobs": []}


def _snapshot():
    with _LOCK:
        return {"v": 1, "seq": _D["seq"], "jobs": [dict(j) for j in _D["jobs"]]}


_STORE = luke_persist.Store("workbench", _snapshot)


def enable(path):
    """Start keeping the jobs in `path` (the server, once, at start)."""
    global _STARTED
    _STARTED = time.time()
    data = _STORE.enable(path)
    with _LOCK:
        if isinstance(data, dict):
            _D["seq"] = int(data.get("seq") or 0) if str(data.get("seq") or 0).isdigit() else 0
            _D["jobs"] = [j for j in data.get("jobs") or [] if isinstance(j, dict) and j.get("id") and j.get("folder")][-KEEP_JOBS:]
    if active():
        _start_watch()
    return True


def disable():
    """For tests: back to memory only, empty."""
    _STORE.disable()
    with _LOCK:
        _D.update(v=1, seq=0, jobs=[])


def _changed():
    _D["seq"] = int(_D.get("seq") or 0) + 1
    _STORE.changed()
    _STORE.flush()


def log(msg):
    try:
        import luke_phone
        luke_phone.log("workbench: " + msg)
    except Exception:  # noqa: BLE001
        pass


def seq():
    with _LOCK:
        return int(_D.get("seq") or 0)


# ---------------------------------------------------------------- the workbench folder
def _validate_root(v):
    if v in ("", None):
        return True, ""
    if not isinstance(v, str) or not Path(v).is_absolute():
        return False, "the workbench must be a whole folder path"
    p = Path(v)
    if luke_files.too_broad(p) or luke_files.in_secret_dir(p):
        return False, "that folder is off limits"
    return True, ""


try:
    import luke_prefs
    luke_prefs.VALIDATORS["workbench_root"] = _validate_root
except Exception:  # noqa: BLE001
    pass


def root():
    try:
        import luke_prefs
        v = luke_prefs.get("workbench_root")
    except Exception:  # noqa: BLE001
        v = ""
    if isinstance(v, str) and v.strip() and _validate_root(v.strip())[0]:
        return Path(v.strip())
    return Path.home() / "LUKE Workbench"


def _restrict(p):
    try:
        import luke_platform
        return luke_platform.restrict(p)
    except Exception:  # noqa: BLE001
        return False


def _ensure_root(who="system"):
    """Make the workbench folder (private) and let Luke read it. -> (Path, error line)."""
    base = root()
    made = not base.exists()
    try:
        base.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        return None, f"I couldn't make the workbench folder ({type(e).__name__})."
    if made:
        _restrict(base)
    if luke_files.root_of(base) is None:
        ok, why = luke_files.allow(str(base))
        if not ok:
            return None, f"I can't use {base} as the workbench: {why}."
        _ledger("workbench", f"Allowed reading the workbench folder {base}, so I can read what jobs make", who="system",
                folder=str(base), name="Workbench")
    return base, ""


# ---------------------------------------------------------------- small helpers
def slug(name):
    """A Windows-safe folder name of at most 40 characters."""
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", str(name or ""))
    s = re.sub(r"\s+", " ", s).strip().strip(".").strip()
    s = s[:SLUG_MAX].rstrip(" .")
    if not s or s.split(".")[0].lower() in RESERVED:
        s = (s + " job").strip() if s else "Job"
    return s


def _clean(text, n):
    t = "".join(ch for ch in str(text or "") if ch in "\n\t" or ord(ch) >= 32)
    return re.sub(r"[ \t]+", " ", t).strip()[:n]


def _unique_dir(base, name):
    p, n = base / name, 2
    while p.exists():
        p, n = base / f"{name} {n}", n + 1
    return p


def _unique_name(folder, name, taken=()):
    """name, or "name (2).ext" … so nothing in `folder` (or `taken`, lower-case full paths) is written over."""
    stem, ext = os.path.splitext(name)
    cand, n = name, 2
    low = {str(t).lower() for t in taken}
    while (folder / cand).exists() or str(folder / cand).lower() in low:
        cand, n = f"{stem} ({n}){ext}", n + 1
    return cand


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _copy(src, dst):
    """Copy with the hash taken from the bytes written. -> sha256 hex."""
    h = hashlib.sha256()
    with open(src, "rb") as fi, open(dst, "xb") as fo:
        for chunk in iter(lambda: fi.read(1 << 20), b""):
            h.update(chunk)
            fo.write(chunk)
    return h.hexdigest()


def _ledger(action, line, who="system", said=None, folder="", name="", result="ok"):
    try:
        import luke_timeline
        return luke_timeline.record(action, line, who=who if who in luke_timeline.WHO else "pc", said=said,
                                    folder=folder, name=name, result=result)
    except Exception:  # noqa: BLE001
        return None


def _get(jid):
    jid = str(jid or "")
    return next((j for j in _D["jobs"] if j["id"] == jid), None)


def _short(p):
    parts = Path(p).parts
    return str(Path(*parts[-3:])) if len(parts) > 3 else str(p)


def _summary(res):
    if not res:
        return ""
    n, c = len(res.get("new") or []), len(res.get("changed") or [])
    bits = []
    if n:
        bits.append(f"{n} new file{'s' if n != 1 else ''}")
    if c:
        bits.append(f"{c} changed")
    return ", ".join(bits) if bits else "no new or changed files"


def _and(names):
    names = list(names)
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


# ---------------------------------------------------------------- what the user and the phone see
def public(j):
    return {k: j.get(k) for k in ("id", "name", "slug", "folder", "created", "state", "instruction", "term", "result",
                                  "origin", "copied_t")} | {
        "sources": [dict(s) for s in j.get("sources") or []], "line": _line(j), "summary": _summary(j.get("result"))}


def phone_public(j):
    """No paths: the copies' names in the job folder only."""
    return {"id": j["id"], "name": j.get("name"), "state": j.get("state"), "created": j.get("created"),
            "instruction": j.get("instruction"), "files": [s.get("rel") for s in j.get("sources") or []],
            "result": j.get("result"), "copied_t": j.get("copied_t"), "line": _line(j), "summary": _summary(j.get("result")),
            "session_id": ("host:" + str(j["term"])) if j.get("term") else ""}     # the phone offers Open Session when it is open


def _line(j):
    st = j.get("state")
    if st == "open":
        return "Starting"
    if st == "working":
        return "Working"
    if st == "done":
        return _summary(j.get("result")) + "; waiting for you to copy back" if (j.get("result") or {}).get("new") or \
            (j.get("result") or {}).get("changed") else _summary(j.get("result"))
    if st == "copied_back":
        return "Copied back"
    if st == "failed":
        return j.get("line") or "Failed"
    return st or ""


def jobs():
    with _LOCK:
        return [public(j) for j in reversed(_D["jobs"])]


def active():
    with _LOCK:
        return any(j.get("state") in ("open", "working") for j in _D["jobs"])


def context_lines():
    with _LOCK:
        now = time.time()
        js = [j for j in reversed(_D["jobs"]) if j.get("state") in ("open", "working", "done", "failed")
              or (j.get("state") == "copied_back" and now - float(j.get("copied_t") or 0) < 86400)][:5]
        if not js:
            return []
        bits = []
        for j in js:
            st = j.get("state")
            what = {"open": "starting", "working": "working", "copied_back": "copied back",
                    "failed": "failed: " + (j.get("line") or "")}.get(st)
            if st == "done":
                what = "done: " + _summary(j.get("result")) + ("; waiting for you to copy back" if (j.get("result") or {}).get("new")
                                                               or (j.get("result") or {}).get("changed") else "")
            bits.append(f"{j.get('name')} ({what})")
        return ["WORKBENCH JOBS (copies of the user's files, worked on in a folder of Luke's own; nothing goes back "
                "until the user presses Copy back): " + "; ".join(bits)]


def today_results(day0=None, now=None):
    """Jobs done in the last three days that are not copied back or forgotten (luke_today's Results), and ones that were
    cut off but left files."""
    now = now or time.time()
    out = []
    with _LOCK:
        for j in _D["jobs"]:
            made = (j.get("result") or {}).get("new") or (j.get("result") or {}).get("changed")
            if j.get("state") != "done" and not (j.get("state") == "failed" and made):
                continue
            t = float((j.get("result") or {}).get("t") or j.get("created") or 0)
            if now - t > RESULT_DAYS * 86400:
                continue
            res = j.get("result") or {}
            out.append({"kind": "workbench", "id": j["id"], "name": j.get("name") or "A job", "t": t,
                        "state": "done" if j["state"] == "done" else "stopped",
                        "line": _summary(res) if j["state"] == "done" else "Stopped: " + _stopped_line(j), "actions": (["copy_back"] if res.get("new") or res.get("changed") else []) + ["open"]})
    return out


# ---------------------------------------------------------------- making a job
def create(name, instruction, refs, origin="pc", said=""):
    """-> (ok, line, job|None)."""
    refs = [str(r).strip() for r in (refs or []) if str(r).strip()]
    instruction = _clean(instruction, INSTR_MAX)
    if not refs:
        return False, "Which files should I use? Name them, or the folder that holds them.", None
    if not instruction:
        return False, "What should the job do with those files?", None
    base = root()
    found, missing, amb = luke_files.find_files(refs, skip=[base])
    if amb:
        ref, hits = next(iter(amb.items()))
        if not hits:
            return False, f"Which folder holds {ref}?", None
        return False, f"Which {ref}: " + " or ".join(_short(h) for h in hits[:4]) + "?", None
    if missing:
        return False, "I couldn't find " + _and(missing[:4]) + " in the folders you've allowed.", None
    if not found:
        return False, "Which files should I use?", None
    if len(found) > MAX_FILES:
        return False, f"That's {len(found)} files; a job takes at most {MAX_FILES}.", None
    sizes = []
    for p in found:
        try:
            sizes.append(p.stat().st_size)
        except OSError:
            return False, f"I couldn't read {p.name}.", None
    big = next((p for p, s in zip(found, sizes) if s > MAX_FILE), None)
    if big:
        return False, f"{big.name} is larger than 200 MB, too big for a job.", None
    if sum(sizes) > MAX_TOTAL:
        return False, "Those files come to more than 500 MB, too much for a job.", None
    nm = _clean(name, 60) or found[0].stem
    base, why = _ensure_root(origin)
    if base is None:
        return False, why, None
    folder = _unique_dir(base, f"{time.strftime('%Y-%m-%d')} {slug(nm)}")
    sources = []
    try:
        (folder / "in").mkdir(parents=True)
        (folder / "out").mkdir()
        taken = []
        for p in found:
            fn = _unique_name(folder / "in", p.name, taken)
            taken.append(str(folder / "in" / fn))
            st = p.stat()
            sha = _copy(p, folder / "in" / fn)
            sources.append({"src": str(p), "rel": "in/" + fn, "size": st.st_size, "sha256": sha, "mtime": st.st_mtime})
        files = "\n".join(f"- {s['rel']} (a copy of {Path(s['src']).name})" for s in sources)
        (folder / "JOB.md").write_text(
            f"# {nm}\n\n## What to do\n\n{instruction}\n\n## The files\n\nThese are copies; the originals stay where they are.\n\n"
            f"{files}\n\n## Rules\n\n{RULES}\n", encoding="utf-8")
    except OSError as e:
        log(f"could not make {folder}: {type(e).__name__}: {e}")
        return False, f"I couldn't copy the files into the workbench ({type(e).__name__}).", None
    jid = "w" + secrets.token_hex(3)
    job = {"id": jid, "name": nm, "slug": slug(nm), "folder": str(folder), "created": round(time.time(), 1), "state": "open",
           "instruction": instruction, "sources": sources, "term": "", "result": None,
           "origin": origin if origin in ("pc", "phone") else "pc", "said": _clean(said, 600), "copied_t": None,
           "worked": False, "line": ""}
    pre = dict(luke_presets.WORKBENCH)
    try:
        fp = luke_presets.get(str(folder)) or {}
    except Exception:  # noqa: BLE001
        fp = {}
    for k in ("model", "effort"):                     # the folder's own preset may change these, never the mode
        if fp.get(k):
            pre[k] = fp[k]
    pre["mode"] = "default"
    pre["prompt"] = luke_presets.clean_prompt(instruction + TAIL)
    n = len(sources)
    try:
        import luke_term
        res = luke_term.open_session(str(folder), fresh=True, preset=pre) or {}
    except Exception as e:  # noqa: BLE001
        res = {"ok": False, "message": f"{type(e).__name__}"}
    if res.get("ok") and res.get("id"):
        job["term"] = res["id"]
        line = (f"I've copied {n} file{'s' if n != 1 else ''} into a workbench job, “{nm}”, and started it. "
                "The originals are untouched.")
        ok = True
    else:
        job["state"], job["line"] = "failed", f"the session didn't start: {res.get('message') or 'no answer'}"
        line = f"I copied the files into a workbench job, “{nm}”, but its session didn't start: {res.get('message') or 'no answer'}."
        ok = False
    with _LOCK:
        _D["jobs"].append(job)
        del _D["jobs"][:-KEEP_JOBS]
        _changed()
    _ledger("workbench", f"Started a workbench job, “{nm}”, with copies of {_and([Path(s['src']).name for s in sources][:6])}"
            if ok else line, who=origin, said=said or None, folder=str(folder), name=nm, result="ok" if ok else "failed")
    log(f"job {jid} {'started' if ok else 'failed to start'} with {n} files")
    if ok:
        _start_watch()
    return ok, line, public(job)


def _start_watch():
    try:
        import luke_triggers
        luke_triggers.start()
    except Exception:  # noqa: BLE001
        pass


# ---------------------------------------------------------------- watching it
def scan(j):
    """-> {"new": [rel], "changed": [rel]}: new files anywhere in the job folder (not JOB.md, backup/ or hidden
    folders), and copies in in/ that differ from what was copied."""
    folder = Path(j["folder"])
    man = {s["rel"]: s for s in j.get("sources") or []}
    new, changed, n = [], [], 0
    for dp, dns, fns in os.walk(folder):
        rel_dir = Path(dp).relative_to(folder)
        dns[:] = sorted(d for d in dns if not d.startswith(".") and not (rel_dir == Path(".") and d.lower() in SKIP_DIRS)
                        and d.lower() not in ("node_modules", "__pycache__") and not luke_files._is_link(os.path.join(dp, d)))
        for fn in sorted(fns):
            n += 1
            if n > SCAN_MAX:
                break
            full = Path(dp) / fn
            rel = (rel_dir / fn).as_posix()
            if rel == "JOB.md" or fn.startswith(".") or luke_files._is_link(full):
                continue
            if rel in man:
                try:
                    if full.stat().st_size != man[rel]["size"] or _sha(full) != man[rel]["sha256"]:
                        changed.append(rel)
                except OSError:
                    continue
            else:
                new.append(rel)
    return {"new": new, "changed": changed}


def _row(hid):
    try:
        import luke_term
        return luke_term.row(hid) if hid else None
    except Exception:  # noqa: BLE001
        return None


def tick(now=None):
    """The watcher's look (luke_triggers): a job's session working, then settled (at its input box) or ended."""
    now = now or time.time()
    done = []
    with _LOCK:
        live = [j for j in _D["jobs"] if j.get("state") in ("open", "working")]
    for j in live:
        r = _row(j.get("term"))
        if r and r.get("alive"):
            st = r.get("state")
            if st == "working":
                if j["state"] != "working" or not j.get("worked"):
                    with _LOCK:
                        j["state"], j["worked"] = "working", True
                        _changed()
            elif st == "input" and j.get("worked"):
                done.append((j, False))
        elif r is not None and not r.get("alive"):
            done.append((j, "lost" if r.get("lost") else True))
        elif r is None and now - max(float(j.get("created") or now), _STARTED) > GRACE_S:
            done.append((j, "lost"))
    for j, ended in done:
        _finish(j, ended)
    return [j["id"] for j, _ in done]


def _finish(j, ended):
    """ended: False (settled at its input box), True (its session ended), "lost" (the session window went away with it:
    nobody knows whether it was finished, so it is not called done)."""
    try:
        res = scan(j)
    except OSError as e:
        res = {"new": [], "changed": []}
        log(f"scan {j['id']}: {type(e).__name__}")
    with _LOCK:
        if ended and not j.get("worked") and not res["new"] and not res["changed"]:
            j["state"], j["line"] = "failed", "its session ended before it did anything"
        elif ended == "lost":
            j["state"], j["line"] = "failed", "my session window closed while it was working"
        else:
            j["state"] = "done"
        j["result"] = {"t": round(time.time(), 1), "new": res["new"], "changed": res["changed"]}
        _changed()
    nm = j.get("name") or "A job"
    text = (f"{nm} is done: {_summary(j['result'])}." if j["state"] == "done" else f"{nm} stopped: {_stopped_line(j)}.")
    _ledger("workbench", text, who="system", folder=j["folder"], name=nm, result="ok" if j["state"] == "done" else "failed")
    try:
        import luke_today
        luke_today.bump()
    except Exception:  # noqa: BLE001
        pass
    try:
        import luke_phone
        f = luke_phone.add_feed({"kind": "event", "event": "result", "job_id": j["id"], "name": nm, "text": text})
        if f:
            import luke_phone_push
            luke_phone_push._queue_push("result", dict(f, body=text, job_id=j["id"], name=nm))
    except Exception as e:  # noqa: BLE001
        log(f"result feed: {type(e).__name__}")
    if not _page_awake():
        try:
            import luke_term
            luke_term.notify(f"wb:{j['id']}", f"{nm}: result ready", text)
        except Exception:  # noqa: BLE001
            pass
    log(f"job {j['id']} {j['state']}: {_summary(j['result'])}")


def _stopped_line(j):
    r = j.get("result") or {}
    return (j.get("line") or "it stopped") + (f"; {_summary(r)} so far" if r.get("new") or r.get("changed") else "")


def _page_awake():
    srv = sys.modules.get("luke_server")
    try:
        return bool(srv) and time.time() - float(srv._PAGE["awake"]) < 60
    except Exception:  # noqa: BLE001
        return False


# ---------------------------------------------------------------- copying back
def _plan(j):
    """-> (items, hash). Every write Copy back would make, and every one it would not, with why."""
    folder = Path(j["folder"])
    res = scan(j)
    man = {s["rel"]: s for s in j.get("sources") or []}
    items, check, taken = [], [], []
    for rel in res["changed"]:
        s, src = man[rel], Path(man[rel]["src"])
        fr = folder / rel
        size = fr.stat().st_size if fr.exists() else 0
        it = {"from": rel, "to": str(src), "action": "overwrite", "why": "", "size": size}
        if luke_files.root_of(src) is None or luke_files.is_secret(src):
            it.update(action="skip", why="the original's folder is no longer one you've allowed")
        elif not src.is_file() or luke_files._is_link(src):
            it.update(action="skip", why="the original is no longer there")
        else:
            try:
                st = src.stat()
                if st.st_size != s["size"] or abs(st.st_mtime - float(s["mtime"])) > 0.001 or _sha(src) != s["sha256"]:
                    it.update(action="skip", why="the original changed since it was copied")
            except OSError:
                it.update(action="skip", why="the original could not be read")
        if it["action"] != "skip" and size > MAX_FILE:
            it.update(action="skip", why="it is larger than 200 MB")
        items.append(it)
    first = Path((j.get("sources") or [{}])[0].get("src") or "")
    dest = first.parent if first.name else None
    dest_ok = bool(dest) and luke_files.root_of(dest) is not None and not luke_files.in_secret_dir(dest) and dest.is_dir()
    for rel in res["new"]:
        fr = folder / rel
        try:
            size = fr.stat().st_size
        except OSError:
            continue
        name = Path(rel).name
        it = {"from": rel, "to": "", "action": "new", "why": "", "size": size}
        if not dest_ok:
            it.update(action="skip", why="the first file's folder is no longer one you've allowed", to=str(dest or ""))
        elif luke_files.is_secret(name):
            it.update(action="skip", why="its name looks like a credentials file", to=str(dest / name))
        elif size > MAX_FILE:
            it.update(action="skip", why="it is larger than 200 MB", to=str(dest / name))
        else:
            nm = _unique_name(dest, name, taken)
            taken.append(str(dest / nm))
            it["to"] = str(dest / nm)
        items.append(it)
    for it in items:
        try:
            st = (folder / it["from"]).stat()
            check.append([it["from"], st.st_size, st.st_mtime_ns])
        except OSError:
            check.append([it["from"], -1, 0])
    h = hashlib.sha256(json.dumps([items, check], sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
    return items, h


def plan(jid):
    """-> {ok, plan, hash, text?}."""
    with _LOCK:
        j = _get(jid)
    if not j:
        return {"ok": False, "text": "I don't know that job any more."}
    if not Path(j["folder"]).is_dir():
        return {"ok": False, "text": f"The job's folder is gone: {j['folder']}."}
    try:
        items, h = _plan(j)
    except OSError as e:
        return {"ok": False, "text": f"I couldn't look at the job's folder ({type(e).__name__})."}
    return {"ok": True, "plan": items, "hash": h}


def copyback(jid, hsh, origin="pc", said=""):
    """Carry out exactly the plan the user saw. -> {ok, written, backed_up, skipped, text}."""
    with _LOCK:
        j = _get(jid)
    if not j:
        return {"ok": False, "written": 0, "backed_up": 0, "skipped": 0, "text": "I don't know that job any more."}
    folder = Path(j["folder"])
    try:
        items, h = _plan(j)
    except OSError as e:
        return {"ok": False, "written": 0, "backed_up": 0, "skipped": 0, "text": f"I couldn't look at the job ({type(e).__name__})."}
    if not hsh or h != str(hsh):
        return {"ok": False, "written": 0, "backed_up": 0, "skipped": 0, "text": "The files changed; look again."}
    written = backed = skipped = failed = replaced = 0
    bdir = folder / "backup"
    for it in items:
        if it["action"] == "skip":
            skipped += 1
            continue
        dst = Path(it["to"])
        if luke_files.root_of(dst.parent) is None or luke_files.in_secret_dir(dst) or luke_files.is_secret(dst) \
                or luke_files._is_link(dst.parent) or (it["action"] == "new" and dst.exists()):
            skipped += 1
            continue
        tmp = dst.with_name(f".{dst.name}.luke-{secrets.token_hex(3)}.tmp")
        try:
            if it["action"] == "overwrite":
                bdir.mkdir(exist_ok=True)
                shutil.copy2(dst, bdir / _unique_name(bdir, dst.name))
                backed += 1
            shutil.copyfile(folder / it["from"], tmp)
            os.replace(tmp, dst)
            written += 1
            replaced += it["action"] == "overwrite"
        except OSError as e:
            failed += 1
            log(f"copy back {j['id']} {it['from']}: {type(e).__name__}")
            try:
                tmp.unlink()
            except OSError:
                pass
    nm = j.get("name") or "the job"
    if not written:
        text = "Nothing was copied back" + (f": {skipped} skipped" if skipped else "") + (f", {failed} failed" if failed else "") + "."
    else:
        bits = [f"{written - replaced} new"] if written - replaced else []
        if replaced:
            bits.append(f"{replaced} replaced")
        text = f"Copied {written} file{'s' if written != 1 else ''} back from “{nm}”: " + ", ".join(bits) + "."
        if backed:
            text += f" What I replaced is kept in {bdir}."
        if skipped:
            text += f" {skipped} skipped."
        if failed:
            text += f" {failed} failed."
    with _LOCK:
        if written:
            j["state"], j["copied_t"] = "copied_back", round(time.time(), 1)
        _changed()
    led = text if not backed else text.replace(f" What I replaced is kept in {bdir}.",
                                               f" Replaced originals: {Path(j['folder']).name}{os.sep}backup.")
    _ledger("copyback", led, who=origin, said=said or None, folder=j["folder"], name=nm,
            result="ok" if written and not failed else ("failed" if failed else "refused"))
    try:
        import luke_today
        luke_today.bump()
    except Exception:  # noqa: BLE001
        pass
    return {"ok": bool(written) and not failed, "written": written, "backed_up": backed, "skipped": skipped, "text": text}


def open_job(jid):
    """-> {ok, id, name, folder, term, text?}: the job's session in Luke's window (reopened by its conversation if it ended)."""
    with _LOCK:
        j = _get(jid)
    if not j:
        return {"ok": False, "text": "I don't know that job any more."}
    r = _row(j.get("term"))
    if r and r.get("alive"):
        return {"ok": True, "id": j["id"], "name": j.get("name"), "folder": j["folder"], "term": j["term"]}
    try:
        import luke_term
        res = luke_term.open_session(j["folder"]) or {}
    except Exception as e:  # noqa: BLE001
        res = {"ok": False, "message": type(e).__name__}
    if not res.get("ok") or not res.get("id"):
        return {"ok": False, "folder": j["folder"], "text": f"Its session didn't open: {res.get('message') or 'no answer'}. "
                f"The job's folder is {j['folder']}."}
    with _LOCK:
        j["term"] = res["id"]
        _changed()
    return {"ok": True, "id": j["id"], "name": j.get("name"), "folder": j["folder"], "term": res["id"]}


def forget(jid, origin="pc"):
    with _LOCK:
        j = _get(jid)
        if not j:
            return {"ok": False, "text": "I don't know that job any more."}
        _D["jobs"].remove(j)
        _changed()
    try:
        import luke_today
        luke_today.bump()
    except Exception:  # noqa: BLE001
        pass
    return {"ok": True, "text": f"I've forgotten “{j.get('name')}”. Its folder stays at {j['folder']}."}


# ---------------------------------------------------------------- routes (gated by luke_brain / the phone handler)
def page_get(path, q):
    """GET /brain/workbench -> {seq, jobs}."""
    return {"seq": seq(), "jobs": jobs()}


def page_post(path, d, origin="pc"):
    jid = str(d.get("id") or "")[:12]
    if path == "/brain/workbench/plan":
        return plan(jid)
    if path == "/brain/workbench/copyback":
        return copyback(jid, str(d.get("hash") or "")[:64], origin, str(d.get("said") or "")[:600])
    if path == "/brain/workbench/open":
        return open_job(jid)
    if path == "/brain/workbench/forget":
        return forget(jid, origin)
    return {"ok": False, "text": "not found"}


def phone_get():
    """GET /phone/workbench -> {seq, jobs}: names only, never a path."""
    with _LOCK:
        return {"seq": int(_D.get("seq") or 0), "jobs": [phone_public(j) for j in reversed(_D["jobs"])]}
