"""What survives a restart of Luke (2026-12-17), offline: the state file is written after a change and atomically, the
session-events table and the phone feed come back with their seq moved on, aged and malformed records are left out,
an answer watch comes back with its own start time, and removing the last phone deletes the file.
    python t_persist.py
"""
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

IFACE = next(p for p in Path(__file__).resolve().parents if (p / "interface" / "luke_server.py").exists()) / "interface"
TMP = Path(tempfile.mkdtemp(prefix="luke-persist-"))
os.environ["LUKE_PHONE_FILE"] = str(TMP / "luke_phone.json")
sys.path.insert(0, str(IFACE))
sys.stdout.reconfigure(encoding="utf-8")
import luke_events as E   # noqa: E402
import luke_persist       # noqa: E402
import luke_phone as P    # noqa: E402

ok = bad = 0


def check(c, what, extra=""):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    print(("ok   " if c else "FAIL ") + what + ("" if c else f"   [{extra}]"), flush=True)


def wait_for(cond, s=3.0):
    end = time.time() + s
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.02)
    return cond()


try:
    # ---------------------------------------------------------------- the store
    box = {"n": 1}
    st = luke_persist.Store("test", lambda: dict(box), every=0.05)
    f = TMP / "store.json"
    st.changed()
    time.sleep(0.15)
    check(not f.exists(), "a store writes nothing before enable()")
    check(st.enable(f) is None, "enable() on no file gives None")
    st.changed(); st.changed(); st.changed()
    check(wait_for(f.exists), "a change is written shortly after")
    time.sleep(0.1)
    check(st.writes == 1, "three quick changes cost one write", st.writes)
    box["n"] = 2
    st.changed()
    check(wait_for(lambda: json.loads(f.read_text(encoding="utf-8")) == {"n": 2}), "the next change writes the new state")
    check(not list(TMP.glob("*.tmp")), "no temporary file is left beside it")
    f.write_text("{half", encoding="utf-8")
    check(luke_persist.Store("x", dict).enable(f) is None, "a damaged file is read as nothing, never an error")
    st.disable()

    # 2026-12-21 (validation): the timer's flush and the caller's own flush used to collide on <file>.tmp
    # (PermissionError on Windows, the write lost). Writes are serialised now, and an older snapshot never wins.
    import contextlib
    import io
    race = {"n": 0}
    rs = luke_persist.Store("race", lambda: dict(race, pad="x" * 20000), every=0.002)
    rf = TMP / "race.json"
    rs.enable(rf)
    fails, buf = 0, io.StringIO()
    with contextlib.redirect_stdout(buf):
        for i in range(400):
            race["n"] = i
            rs.changed()
            time.sleep(0.0019)
            if not rs.flush():
                fails += 1
            rs._warned = False
    time.sleep(0.05)
    rs.disable()
    check(fails == 0 and "could not be written" not in buf.getvalue(), "a caller's flush beside the timer's never fails", (fails, buf.getvalue()[:200]))
    check(json.loads(rf.read_text(encoding="utf-8"))["n"] == 399, "the last state is the one on disk")
    slow = {"n": 1}
    gate = __import__("threading").Event()

    def snap_slow():
        v = dict(slow)
        if v["n"] == 1:
            gate.wait(2)          # the older snapshot is held until a newer one has been written
        return v
    ss = luke_persist.Store("order", snap_slow, every=60)
    sf = TMP / "order.json"
    ss.enable(sf)
    th = __import__("threading").Thread(target=ss.flush)
    th.start(); time.sleep(0.05)
    slow["n"] = 2
    ss.flush(); gate.set(); th.join()
    check(json.loads(sf.read_text(encoding="utf-8"))["n"] == 2, "an older snapshot finishing late does not overwrite a newer one")
    ss.disable()

    # ---------------------------------------------------------------- session events
    E.reset()
    ef = TMP / "events.json"
    E._STORE.every = 0.05
    E.keep_in(ef)
    sid, sid2 = "aaaaaaaa-1111", "bbbbbbbb-2222"
    E.note({"session_id": sid, "hook_event_name": "UserPromptSubmit", "cwd": r"D:\work\Heron Yard"})
    E.note({"session_id": sid2, "hook_event_name": "PermissionRequest", "cwd": r"D:\work\Wren Mill", "tool_name": "Bash",
            "luke_wants": "npm test"})
    check(wait_for(ef.exists), "the events table is saved after an event")
    E._STORE.flush()
    seq_before = E._SEQ["n"]
    saved = json.loads(ef.read_text(encoding="utf-8"))
    saved["sessions"].append({"id": "cccccccc-old", "state": "working", "t": time.time() - 3 * 86400})
    saved["sessions"].append({"id": "../bad id", "state": "working", "t": time.time()})
    saved["sessions"].append({"id": "dddddddd-odd", "state": "exploded", "t": time.time()})
    ef.write_text(json.dumps(saved), encoding="utf-8")
    E._STORE.disable()
    E.reset()                                            # the restart
    n = E.keep_in(ef)
    check(n == 2, "both live sessions come back, the old, malformed and unknown-state ones do not", n)
    r1, r2 = E.get(sid), E.get(sid2)
    check(r1 and r1["state"] == "working" and r1["cwd"].endswith("Heron Yard"), "a working session is working again", r1)
    check(r2 and r2["state"] == "permission" and r2["wants"] == "npm test", "a permission wait keeps what it wants", r2)
    check(E._SEQ["n"] > seq_before, "seq moves on past the saved one, so an open page looks again", (seq_before, E._SEQ["n"]))
    E._STORE.disable()
    E.reset()

    # ---------------------------------------------------------------- the key on /session_event
    # CHANGED ON PURPOSE (2026-12-19, security fixes L2): with no key in force every event is refused
    check(not E.key_ok(None) and not E.key_ok("anything"), "before make_key every event is refused (the route is never open)")
    kf = TMP / "luke_events.key"
    check(E.make_key(kf) and len(kf.read_text()) == 64, "make_key writes a 64-character key")
    k1 = kf.read_text()
    E._KEY["v"] = ""
    E.make_key(kf)
    check(E._KEY["v"] == k1, "a second start reads the same key, so the hooks keep working")
    check(E.key_ok(k1) and not E.key_ok(None) and not E.key_ok(k1[:-1] + "x") and not E.key_ok(""),
          "only the exact key is taken")
    hookdir = TMP / "hook"
    hookdir.mkdir()
    shutil.copy(IFACE / "luke_hook.py", hookdir / "luke_hook.py")
    import importlib.util
    spec = importlib.util.spec_from_file_location("hookcopy", hookdir / "luke_hook.py")
    H = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(H)
    check(H._key_header() == "", "the hook sends no key line when there is no key file")
    (hookdir / "luke_events.key").write_text(k1, encoding="ascii")
    check(H._key_header() == f"X-Luke-Key: {k1}\r\n", "the hook reads the key beside itself and sends it")
    (hookdir / "luke_events.key").write_text("x\r\nInjected: 1", encoding="ascii")
    check(H._key_header() == "", "a key file holding anything but the key adds no header line")
    E._KEY["v"] = ""

    # ---------------------------------------------------------------- the phone feed and its answer watches
    P._DB["devices"] = [{"hash": "0" * 64, "device_id": "d_test", "name": "test phone"}]
    P._STORE.every = 0.05
    pf = TMP / "luke_phone_state.json"
    P._STORE.enable(pf)
    calls = []
    real_loop = P._reply_loop
    P._reply_loop = lambda *a: calls.append(a)
    try:
        P.add_feed({"kind": "you", "text": "how is Heron Yard doing?"}, phone=True)
        P.add_feed({"kind": "luke", "text": "Heron Yard is running its tests."})
        P._watch_reply("d_test", {"id": "p1", "name": "Heron Yard", "folder": r"D:\work\Heron Yard", "questions": ["x"]},
                       {"term": "h1", "session": "s1", "junk": {"a": 1}}, "run the tests")
        check(wait_for(pf.exists), "the phone feed is saved after a line")
        P._STORE.flush()
        snap = json.loads(pf.read_text(encoding="utf-8"))
        w = snap["watch"][0]
        check(set(w["p"]) == {"id", "name", "folder"} and set(w["chan"]) == {"term", "session"},
              "a watch keeps only the few fields it needs", w)
        seq = dict(P._SEQ)
        P._STORE.disable()
        P._FEED.clear(); P._WATCHERS.clear(); P._SEQ.update(n=0, phone=0); calls.clear()     # the restart
        lines, watches = P._restore()
        check(lines == 2 and [i["text"] for i in P._FEED][0] == "how is Heron Yard doing?", "the feed comes back in order", lines)
        check(P._SEQ == seq, "the feed's seq carries on where it was, so the phone's next poll is right", (P._SEQ, seq))
        check(watches == 1 and calls and calls[0][5] == "run the tests" and calls[0][6] == w["t0"] and calls[0][7] > 0,
              "the answer watch restarts with its own start time and a grace period", calls[:1])
        P._WATCHERS.clear(); calls.clear()
        snap["watch"][0]["t0"] = time.time() - P.REPLY_WATCH_S - 5
        snap["watch"].append(dict(snap["watch"][0], did="d_gone", t0=time.time()))
        pf.write_text(json.dumps(snap), encoding="utf-8")
        P._STORE.disable(); P._FEED.clear()
        lines, watches = P._restore()
        check(watches == 0 and not calls, "a watch past its time, or for a phone no longer paired, is not restarted", calls)
        P.remove_device("d_test", "test")
        check(not pf.exists() and not P._FEED, "removing the last phone deletes the saved conversation")
    finally:
        P._reply_loop = real_loop
        P._STORE.disable()
finally:
    shutil.rmtree(TMP, ignore_errors=True)
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
