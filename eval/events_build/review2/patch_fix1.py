"""Review 2, found by t_review2.py: 'fin' of an earlier turn was left standing; one 0.3 s noise is 6 percent of a
five-second sample, so its 95th percentile is the noise itself."""
import sys
sys.path.insert(0, r"D:\LUKE\eval\events_build\review2")
from patchlib import patch

patch(r"D:\LUKE\interface\luke_events.py", [
    ("""        if state == "working" and (rec.get("state") != "working" or not rec.get("work_since")):
            fields["work_since"] = now                     # a piece of work begins with the user's word
""",
     """        if state == "working":
            fields["fin"] = 0.0                            # whatever finished before is no longer the last thing it did
            if rec.get("state") != "working" or not rec.get("work_since"):
                fields["work_since"] = now                 # a piece of work begins with the user's word
"""),
    ("""            if not fields["bg"]:                           # the turn is over and no helper of its own will wake it again
                fields["work_since"] = 0.0
                fields["fin"] = 0.0 if fields["failed"] else now
""",
     """            fields["fin"] = 0.0
            if not fields["bg"]:                           # the turn is over and no helper of its own will wake it again
                fields["work_since"] = 0.0
                fields["fin"] = 0.0 if fields["failed"] else now
"""),
])
patch(r"D:\LUKE\interface\luke_tune.py", [
    ("""    # The room is noisy enough to act on: it started two turns or more by itself, or its loud moments are over the bar.
    # One click in five seconds (a chair, a key) is not that.
    room_loud = now["room_false"] >= 2 or (room_fr is not None and room_peak > cur["micBar"])
""",
     """    # The room is noisy enough to act on: it started two turns or more by itself, or it is over the bar for a fifth of
    # the sample (a second in five). One click (a chair, a key) is neither.
    room_over = float(np.mean(room_fr > cur["micBar"])) if room_fr is not None and len(room_fr) else 0.0
    room_loud = now["room_false"] >= 2 or room_over >= 0.2
"""),
])
patch(r"D:\LUKE\eval\events_build\t_review2.py", [
    ("""(f"TOKEN={SECRET} ./deploy.sh", "deploy.sh")):""", """(f"TOKEN={SECRET} ./deploy.sh", "deploy.sh …")):"""),
    ("""echo=echo_clip(0.05, 0.035)))""", """echo=echo_clip(0.05, 0.02)))"""),
    ("""    a = T.new_run()
    T.save_clip(a, 0, T.wav_bytes(nz(1, 0.01)))
    b = T.new_run(keep=[a])
    check("a run still being worked out is kept", T._run_dir(a) is not None and T._run_dir(b) is not None)
    (T.STORE / b / "result.json").write_text("{}", encoding="utf-8")
    c = T.new_run()
    check("a run that never reached a result is removed at the next start; a finished one stays",
          T._run_dir(a) is None and T._run_dir(b) is not None and T._run_dir(c) is not None, sorted(p.name for p in T.STORE.iterdir()))
""",
     """    a = T.new_run()
    T.save_clip(a, 0, T.wav_bytes(nz(1, 0.01)))
    b = T.new_run(keep=[a])
    check("a run still being worked out is kept", (T.STORE / a / "00.wav").is_file() and T._run_dir(b) is not None)
    (T.STORE / b / "result.json").write_text("{}", encoding="utf-8")
    c = T.new_run()
    check("a run that never reached a result is removed at the next start; a finished one stays",
          not (T.STORE / a / "00.wav").exists() and (T.STORE / b / "result.json").is_file() and T._run_dir(c) is not None, sorted(p.name for p in T.STORE.iterdir()))
"""),
])
