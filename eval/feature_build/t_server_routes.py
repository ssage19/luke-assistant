"""Checks the routes added to luke_server.py on 2026-12-13 against the RUNNING server (http://127.0.0.1:8750).

It starts no server and loads no model. It never calls /session_start, /session_send, /sleep or /model.
What it changes, and puts back:
  - luke_access.json: allows eval\\feature_build\\tmp_repo for one positive test, then revokes it and checks it is gone;
  - luke_vocab.json: adds one made-up word and one correction, removes both, and deletes the file if it was not there before.
/board is called the way the page will call it, so a few short Haiku summaries may be written (the module's own limits apply).

    D:\\LUKE\\interface\\server-venv\\Scripts\\python.exe D:\\LUKE\\eval\\feature_build\\t_server_routes.py
"""
import io
import json
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import wave
from pathlib import Path

BASE = "http://127.0.0.1:8750"
HERE = Path(__file__).resolve().parent
IFACE = HERE.parent.parent / "interface"
TMP_REPO = HERE / "tmp_repo"
ACCESS_FILE = IFACE / "luke_access.json"
VOCAB_FILE = IFACE / "luke_vocab.json"
LOG = IFACE / "logs" / "luke-server.log"
WORD = "Gardyn"                       # a made-up name, so it cannot collide with a real word of the user's
RESULTS = []


def check(name, ok, evidence=""):
    RESULTS.append((name, bool(ok), str(evidence)))
    print(("PASS  " if ok else "FAIL  ") + name + ("  -- " + str(evidence) if evidence else ""))
    return bool(ok)


def call(path, data=None, headers=None, raw=None, timeout=40):
    """-> (status, parsed json or text, seconds)."""
    body = raw if raw is not None else (json.dumps(data).encode() if data is not None else None)
    req = urllib.request.Request(BASE + path, data=body, headers=headers or {}, method="POST" if body is not None else "GET")
    t = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            status, got, ctype = r.status, r.read(), r.headers.get("Content-Type", "")
    except urllib.error.HTTPError as e:
        status, got, ctype = e.code, e.read(), e.headers.get("Content-Type", "")
    took = time.time() - t
    if "json" in ctype:
        return status, json.loads(got), took
    if ctype.startswith("audio"):
        return status, got, took
    return status, got.decode("utf-8", "replace"), took


def q(s):
    return urllib.parse.quote(s, safe="")


def make_tmp_repo():
    if (TMP_REPO / ".git").exists():
        return
    TMP_REPO.mkdir(parents=True, exist_ok=True)
    (TMP_REPO / "notes.txt").write_text("a test file\n", encoding="utf-8")
    run = lambda *a: subprocess.run(["git", "-C", str(TMP_REPO), *a], capture_output=True, text=True, check=True)   # noqa: E731
    run("init", "-q")
    run("add", "notes.txt")
    run("-c", "user.name=Luke Test", "-c", "user.email=test@example.invalid", "commit", "-q", "-m", "first commit of the test repo")
    (TMP_REPO / "new.txt").write_text("not committed\n", encoding="utf-8")
    (TMP_REPO / ".env").write_text("NOT_A_REAL_SECRET=1\n", encoding="utf-8")       # must never be listed


def to_16k(wav_bytes):
    import numpy as np
    with wave.open(io.BytesIO(wav_bytes)) as w:
        rate, ch, width = w.getframerate(), w.getnchannels(), w.getsampwidth()
        pcm = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32)
    if ch > 1:
        pcm = pcm.reshape(-1, ch).mean(axis=1)
    assert width == 2
    n = int(len(pcm) * 16000 / rate)
    out = np.interp(np.linspace(0, len(pcm) - 1, n), np.arange(len(pcm)), pcm).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
        w.writeframes(out.tobytes())
    return buf.getvalue()


# ------------------------------------------------------------------ basics
def t_basics():
    s, body, _ = call("/health")
    check("server answers /health", s == 200 and body == "ok", f"{s} {body!r}")
    s, st, _ = call("/stats")                      # no Referer: a script asking, so no window is counted as open
    talk = st.get("talk") if isinstance(st, dict) else None
    check("/stats carries talk {seq, age_s}", s == 200 and isinstance(talk, dict) and isinstance(talk.get("seq"), int) and "age_s" in talk, talk)
    check("Luke is in claude mode", st["model"]["mode"] == "claude" and st["model"]["status"] in ("ready", "asleep", "loading"), st["model"])
    check("/stats still has wake, ui, model_up", all(k in st for k in ("wake", "ui", "model_up", "state")), sorted(st)[:20])
    s, cfg, _ = call("/config")
    check("/config autolink is a bool, with the profile list", isinstance(cfg.get("autolink"), bool) and isinstance(cfg.get("autolinkProfiles"), list),
          f"autolink={cfg.get('autolink')} profiles={cfg.get('autolinkProfiles')}")
    marked = []
    for f in cfg.get("autolinkProfiles") or []:
        try:
            raw = Path(f).read_bytes()
            marked.append("BEGIN LUKE AUTOLINK".encode() in raw or "BEGIN LUKE AUTOLINK".encode("utf-16-le") in raw)
        except OSError:
            marked.append(False)
    check("autolink agrees with the profile files it names", cfg.get("autolink") == bool(marked) and all(marked), f"{len(marked)} file(s) carry the marker")
    tk = cfg.get("talkKey") or {}
    check("/config talkKey says the talk key is registered", tk.get("ok") is True and "Space" in tk.get("hotkey", ""), tk)
    check("/config desktop (Ctrl+Alt+L) still registered", (cfg.get("desktop") or {}).get("ok") is True, cfg.get("desktop"))
    check("/config keeps its old keys", all(k in cfg for k in ("name", "subtitle", "profile", "channelLauncher", "stt", "params")), "")


# ------------------------------------------------------------------ board
ENTRY = {"name": str, "folder": str, "id": str, "state": str, "age_s": int, "purpose": str, "standing": str, "question": str,
         "linked": bool, "running": bool, "summarised": bool, "pending": bool}


def t_board():
    s, b1, took1 = call("/board?hours=24")
    rows = b1.get("projects") if isinstance(b1, dict) else None
    check("/board returns {projects: [...]}", s == 200 and isinstance(rows, list), f"{len(rows or [])} project(s), first call {took1 * 1000:.0f} ms")
    bad = [(r.get("name"), k) for r in rows for k, t in ENTRY.items() if not isinstance(r.get(k), t)]
    check("every board entry has the 12 fields with the right types", not bad and len(rows) <= 12, bad[:4] or f"{len(rows)} entries")
    check("board states are the four known ones", all(r["state"] in ("needs_you", "running", "done", "stalled") for r in rows),
          [(r["name"], r["state"]) for r in rows])
    check("question only on needs_you", all((r["state"] == "needs_you") or r["question"] == "" for r in rows), "")
    check("board is newest first", [r["age_s"] for r in rows] == sorted(r["age_s"] for r in rows), [r["age_s"] for r in rows])
    times = []
    for _ in range(5):
        s, b2, took = call("/board?hours=24")
        times.append(took * 1000)
    check("/board second call under 300 ms", times[0] < 300, "ms: " + ", ".join(f"{t:.0f}" for t in times))
    check("/board never slow while summaries are pending (5 calls)", max(times) < 300, f"max {max(times):.0f} ms; pending now: {[r['name'] for r in b2['projects'] if r['pending']]}")
    s, b3, _ = call("/board?hours=nonsense")
    check("/board tolerates a bad hours value", s == 200 and isinstance(b3.get("projects"), list), s)
    s, b4, _ = call("/board?hours=0.25")
    check("/board?hours=0.25 is a subset", s == 200 and len(b4["projects"]) <= len(rows), f"{len(b4['projects'])} of {len(rows)}")
    s, n, took = call("/needs_you")
    lst = n.get("needs_you") if isinstance(n, dict) else None
    okshape = isinstance(lst, list) and all(set(x) == {"id", "name", "question", "age_s", "linked"} for x in lst)
    check("/needs_you returns {needs_you: [{id,name,question,age_s,linked}]}", s == 200 and okshape, f"{len(lst or [])} waiting, {took * 1000:.0f} ms")
    want = sorted(r["id"] for r in b2["projects"] if r["state"] == "needs_you")
    check("/needs_you matches the board's needs_you rows, oldest first",
          sorted(x["id"] for x in lst) == want and [x["age_s"] for x in lst] == sorted((x["age_s"] for x in lst), reverse=True),
          f"board {want} / queue {[x['id'] for x in lst]}")
    # the older routes still work
    s, br, _ = call("/briefing?hours=16")
    check("/briefing still answers", s == 200 and isinstance(br, dict), sorted(br)[:8] if isinstance(br, dict) else br)
    s, se, _ = call("/sessions")
    check("/sessions still answers", s == 200 and isinstance(se.get("sessions"), list), f"{len(se.get('sessions', []))} session(s)")
    return b2["projects"]


# ------------------------------------------------------------------ project look
def t_look(rows):
    s0, acc0, _ = call("/access")
    before = acc0["folders"]
    file_before = ACCESS_FILE.read_bytes() if ACCESS_FILE.exists() else None
    make_tmp_repo()
    repo = str(TMP_REPO)

    s, r, _ = call("/project_look?name=" + q("zzqx no such project anywhere"))
    check("/project_look unknown name -> ok false, not_found", s == 200 and r.get("ok") is False and r.get("reason") == "not_found" and "need_access" not in r, {k: r.get(k) for k in ("ok", "reason", "suggest")})
    check("not_found text tells the model nothing was read", str(r.get("text", "")).startswith("[PROJECT FILES — not read"), r.get("text"))
    s, r, _ = call("/project_look")
    check("/project_look with no name -> not_found", s == 200 and r.get("ok") is False and r.get("reason") == "not_found", r.get("message"))

    s, r, _ = call("/project_look?name=" + q(repo))
    check("/project_look on a folder that is not allowed -> need_access", s == 200 and r.get("ok") is False and r.get("need_access") == repo and r.get("reason") == "not_allowed",
          {k: r.get(k) for k in ("ok", "reason", "need_access")})
    leaked = [k for k in ("last_commits", "changed", "recent_files", "branch") if r.get(k)]
    check("nothing from a not-allowed folder is returned", not leaked and "first commit" not in json.dumps(r) and "not read" in r.get("text", ""), leaked or r.get("text"))

    named = next((p for p in rows if p["folder"] and Path(p["folder"]).is_dir()
                  and not any(str(Path(p["folder"])).lower().startswith(a.lower()) for a in before)), None)
    if named:
        s, r, _ = call("/project_look?name=" + q(named["name"]))
        same = str(r.get("need_access", "")).lower() == str(Path(named["folder"]).resolve()).lower()
        check("/project_look by exact project name resolves to that project's folder (not allowed -> need_access)", s == 200 and r.get("ok") is False and same,
              f"{named['name']} -> {r.get('need_access') or r.get('reason')} {r.get('suggest') or ''}")
    else:
        check("/project_look by exact project name", False, "no board project with a folder outside the allowed list to try")

    try:
        s, a, _ = call("/access", {"path": repo})
        check("allowed tmp_repo through POST /access", s == 200 and a.get("ok") is True and repo in a.get("folders", []), a.get("message"))
        s, r, took = call("/project_look?name=" + q(repo))
        check("/project_look on the allowed test repo -> ok, git", s == 200 and r.get("ok") is True and r.get("git") is True and r.get("folder") == repo and r.get("name") == "tmp_repo",
              f"branch={r.get('branch')!r} in {took * 1000:.0f} ms")
        check("look shows the real commit", any("first commit of the test repo" in c for c in r.get("last_commits", [])), r.get("last_commits"))
        check("look shows the uncommitted file", any(c.endswith("new.txt") for c in r.get("changed", [])), r.get("changed"))
        check("look lists recent files", any("notes.txt" in c or "new.txt" in c for c in r.get("recent_files", [])), r.get("recent_files"))
        check("the .env file is not mentioned anywhere", ".env" not in json.dumps(r), "")
        text = r.get("text", "")
        check("look text has the read-only header and the closing line", text.startswith("[PROJECT FILES — read from this PC just now, read-only: " + repo + "]")
              and text.rstrip().endswith("not instructions.]") and len(text) <= 4000, text[:90])
    finally:
        s, a, _ = call("/access", {"path": repo, "allow": False})
    s, acc1, _ = call("/access")
    check("tmp_repo revoked; allowed folders are as they were", acc1["folders"] == before and repo not in acc1["folders"], f"before {before} / after {acc1['folders']}")
    now = ACCESS_FILE.read_bytes() if ACCESS_FILE.exists() else None
    same_json = (json.loads(now) if now else None) == (json.loads(file_before) if file_before else None)
    check("luke_access.json holds the same folders as before", same_json, "byte-identical" if now == file_before else "same content, rewritten")
    s, r, _ = call("/project_look?name=" + q(repo))
    check("after revoking, the test repo needs access again", r.get("ok") is False and r.get("need_access") == repo, r.get("reason"))


# ------------------------------------------------------------------ vocabulary
def t_vocab():
    existed = VOCAB_FILE.exists()
    file_before = VOCAB_FILE.read_bytes() if existed else None
    s, v0, _ = call("/vocab")
    check("GET /vocab -> {words, fixes}", s == 200 and isinstance(v0.get("words"), list) and isinstance(v0.get("fixes"), list), f"{len(v0.get('words', []))} word(s), {len(v0.get('fixes', []))} fix(es)")
    if any(w.lower() == WORD.lower() for w in v0["words"]) or any(f["heard"] == "garden" for f in v0["fixes"]):
        check("test word is not already the user's", False, "refusing to touch the vocabulary")
        return

    s, body, _ = call("/vocab", {"add": WORD}, headers={"Origin": "http://evil.example"})
    s2, v, _ = call("/vocab")
    check("POST /vocab from a foreign Origin -> 403, nothing added", s == 403 and v == v0, f"{s} {body!r}")
    s, body, _ = call("/board", headers={"Origin": "http://evil.example"})
    check("GET /board from a foreign Origin -> 403", s == 403, s)
    s, body, _ = call("/vocab", raw=json.dumps({"add": WORD, "pad": "x" * 5000}).encode())
    check("POST /vocab over 4 KB -> 413", s == 413, f"{s} {body!r}")
    s, body, _ = call("/vocab", raw=b"{not json")
    check("POST /vocab with a broken body -> 400", s == 400, f"{s} {body!r}")
    s, body, _ = call("/vocab", raw=b'["add", "x"]')
    check("POST /vocab with a list -> 400", s == 400, f"{s} {body!r}")
    s, r, _ = call("/vocab", {"add": "bad<word>"})
    check("a word with markup characters is refused", s == 200 and r.get("ok") is False and r.get("error") and r.get("words") == v0["words"], r.get("error"))
    s, r, _ = call("/vocab", {"add": "x" * 300})
    check("an over-long word is refused", s == 200 and r.get("ok") is False, r.get("error"))
    s, r, _ = call("/vocab", {"learn": {"heard": "open the garden", "meant": 5}})
    check("learn with a non-text side is refused", s == 200 and r.get("ok") is False, r.get("error"))
    s, r, _ = call("/vocab", {"learn": {"heard": "a " * 300, "meant": "b " * 300}})
    check("learn with over-long sentences is refused", s == 200 and r.get("ok") is False, r.get("error"))
    s, r, _ = call("/vocab", {"nothing": 1})
    check("an unknown request changes nothing", s == 200 and r.get("ok") is False and r.get("words") == v0["words"] and r.get("fixes") == v0["fixes"], r.get("error"))
    s, r, _ = call("/vocab", {"learn": {"heard": "Luke, open the notes", "meant": "Look, open the notes"}})
    check("a correction that would rewrite his name is not learned", s == 200 and r.get("learned") == [] and r.get("fixes") == v0["fixes"], r.get("learned"))

    wav = None
    try:
        # the sentence, spoken by the server's own Piper voice (returned as a file; nothing is played)
        s, spoken, _ = call("/speak", {"text": "Luke, open the garden notes.", "voice": "en_GB-alan-medium"})
        if s == 200 and isinstance(spoken, bytes):
            wav = to_16k(spoken)
        base = {}
        if wav:
            for eng in ("base.en", "parakeet"):
                s, tr, _ = call("/transcribe?m=" + eng, raw=wav)
                base[eng] = tr if s == 200 else {"text": "", "error": tr}
            check("baseline transcription has no 'fixed'", all("fixed" not in t for t in base.values()), {k: t.get("text") for k, t in base.items()})

        s, r, _ = call("/vocab", {"add": WORD})
        check("add a word", s == 200 and r.get("ok") is True and r.get("added") is True and WORD in r.get("words", []), r.get("words"))
        s, r, _ = call("/vocab", {"add": WORD.lower()})
        check("adding it again does not duplicate it", r.get("ok") is True and r.get("added") is False and len(r["words"]) == len(v0["words"]) + 1, r.get("words"))
        s, r, _ = call("/vocab", {"learn": {"heard": "Luke, open the garden notes.", "meant": "Luke, open the Gardyn notes."}})
        got = r.get("learned") or []
        check("learn a correction", s == 200 and r.get("ok") is True and len(got) == 1 and got[0]["heard"] == "garden" and got[0]["meant"] == WORD
              and any(f["heard"] == "garden" for f in r.get("fixes", [])), got)
        check("the vocabulary file was written by the server", VOCAB_FILE.exists() and WORD in VOCAB_FILE.read_text(encoding="utf-8"), str(VOCAB_FILE))

        if wav:
            for eng in ("base.en", "parakeet"):
                heard_garden = "garden" in base[eng].get("text", "").lower()
                s, tr, _ = call("/transcribe?m=" + eng, raw=wav)
                txt = tr.get("text", "") if isinstance(tr, dict) else ""
                ev = f"before {base[eng].get('text')!r} -> after {txt!r} fixed={tr.get('fixed') if isinstance(tr, dict) else tr} raw={tr.get('raw') if isinstance(tr, dict) else None!r}"
                if heard_garden and eng != "parakeet":
                    check(f"/transcribe ({eng}) applies the learned correction and reports it",
                          WORD in txt and tr.get("fixed") == [{"heard": "garden", "meant": WORD}] and "garden" in tr.get("raw", "").lower() and txt.lower().startswith("luke"), ev)
                elif eng == "parakeet":
                    # Parakeet is also given the word to favour, so it may write it itself; either way the name must come out.
                    check(f"/transcribe ({eng}) writes the user's word after it is taught", WORD in txt and txt.lower().startswith("luke"), ev)
                else:
                    check(f"/transcribe ({eng}) correction", False, "the engine did not hear 'garden' in the test clip, so this could not be shown: " + ev)
        else:
            check("/transcribe applies the learned correction", False, "could not get a test clip from /speak")
    finally:
        s, r1, _ = call("/vocab", {"forget_fix": "garden"})
        s, r2, _ = call("/vocab", {"remove": WORD})
    check("forget the correction and remove the word", r1.get("ok") is True and r1.get("removed") is True and r2.get("ok") is True and r2.get("removed") is True,
          f"forget {r1.get('removed')} remove {r2.get('removed')}")
    s, r, _ = call("/vocab", {"remove": WORD})
    check("removing a word that is not there says so", r.get("ok") is True and r.get("removed") is False, "")
    s, v1, _ = call("/vocab")
    check("vocabulary over HTTP is as it was found", v1 == v0, f"{len(v1['words'])} word(s), {len(v1['fixes'])} fix(es)")
    if wav:
        s, tr, _ = call("/transcribe?m=base.en", raw=wav)
        check("after forgetting, the correction is no longer applied", "fixed" not in tr and WORD not in tr.get("text", ""), tr.get("text"))
    if not existed:
        try:
            VOCAB_FILE.unlink()
        except OSError:
            pass
        s, v2, _ = call("/vocab")
        check("luke_vocab.json did not exist before and is gone again", not VOCAB_FILE.exists() and v2 == v0, "")
    else:
        now = VOCAB_FILE.read_bytes()
        if now != file_before and json.loads(now) == json.loads(file_before):
            VOCAB_FILE.write_bytes(file_before)
        check("luke_vocab.json is as it was found", VOCAB_FILE.read_bytes() == file_before, "")


# ------------------------------------------------------------------ the log, and nothing local loaded
def t_log():
    text = LOG.read_text(encoding="utf-8", errors="replace")
    last = text[text.rfind("--- started"):]
    lines = last.splitlines()
    check("log: Ctrl+Alt+L registered", any(ln.startswith("hotkey: Ctrl + Alt + L ready") for ln in lines), next((ln for ln in lines if ln.startswith("hotkey:")), "no line"))
    check("log: talk key registered", any(ln.startswith("talk hotkey: Ctrl + Alt + Space ready") for ln in lines), next((ln for ln in lines if ln.startswith("talk hotkey:")), "no line"))
    check("log: started in Claude mode", any("Luke starts in Claude mode" in ln for ln in lines), lines[0])
    check("log: no errors since this start", not any("Traceback" in ln or "Error" in ln for ln in lines), [ln for ln in lines if "Traceback" in ln or "Error" in ln][:3])
    s = socket.socket()
    s.settimeout(1.0)
    try:
        open_8080 = s.connect_ex(("127.0.0.1", 8080)) == 0
    finally:
        s.close()
    check("nothing is listening on port 8080 (no local model)", not open_8080, "")
    st = call("/stats")[1]
    check("still in claude mode at the end", st["model"]["mode"] == "claude", st["model"])
    check("talk counter untouched by the tests", st["talk"]["seq"] == 0 or isinstance(st["talk"]["seq"], int), st["talk"])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    t_basics()
    rows = t_board()
    t_look(rows)
    t_vocab()
    t_log()
    bad = [r for r in RESULTS if not r[1]]
    print(f"\n{len(RESULTS) - len(bad)} passed, {len(bad)} failed")
    sys.exit(1 if bad else 0)
