import sys
sys.path.insert(0, r"D:\LUKE\eval\handsfree_build")
from patchlib import Patch

F = Patch(r"D:\LUKE\interface\luke_stt.py", "info=None")
F.rep('''def text(audio, names=()):
    """16 kHz mono float32 audio in, text out. `names` are words and phrases to prefer when the sound is close."""''',
      '''def text(audio, names=(), info=None):
    """16 kHz mono float32 audio in, text out. `names` are words and phrases to prefer when the sound is close.
    `info`, when given, is told whether the text had to be repaired (`info["repaired"]`): Luke then asks before he
    passes such words on to a session, whatever the setting."""''')
F.rep('''        return _repair(stream.result.text.strip())''',
      '''        raw = stream.result.text.strip()
        out = _repair(raw)
        if info is not None:
            info["repaired"] = " ".join(str(out).split()) != " ".join(raw.split())
        return out''')
F.save()

G = Patch(r"D:\LUKE\interface\luke_server.py", "heard_info")
G.rep('''        text = luke_stt.text(pcm, stt_names()) if loud > 0.0015 and len(pcm) >= 3200 else ""     # nothing there: do not ask
        return vocab_fixed({"text": text, "audio_s": round(len(pcm) / 16000, 2), "ms": round((time.time() - t) * 1000), "engine": "parakeet"})''',
      '''        heard_info = {}
        text = luke_stt.text(pcm, stt_names(), heard_info) if loud > 0.0015 and len(pcm) >= 3200 else ""     # nothing there: do not ask
        res = {"text": text, "audio_s": round(len(pcm) / 16000, 2), "ms": round((time.time() - t) * 1000), "engine": "parakeet"}
        if heard_info.get("repaired"):
            res["repaired"] = True                  # the recogniser's text was mended (a phrase written twice over, a run of names)
        return vocab_fixed(res)''')
# an answer for a project that has no conversation to reopen is not handed to an empty one
G.rep('''    fresh = (not resume and not session) if fresh is None else bool(fresh)
    try:
        p = session_plan(str(pth), str(session or "")[:40], fresh)
    except Exception as e:  # noqa: BLE001
        print(f"session: could not work out what to reopen in {pth} ({type(e).__name__}: {e})")
        return False, "I could not read that project's conversations"
''', '''    fresh = (not resume and not session) if fresh is None else bool(fresh)
    try:
        p = session_plan(str(pth), str(session or "")[:40], fresh)
    except Exception as e:  # noqa: BLE001
        print(f"session: could not work out what to reopen in {pth} ({type(e).__name__}: {e})")
        return False, "I could not read that project's conversations"
    if context and p["mode"] == "new":
        return False, "it has no earlier conversation to reopen"
''')
G.rep('def session_start(folder, resume=False, session="", fresh=None, dry=False):',
      'def session_start(folder, resume=False, session="", fresh=None, dry=False, context=False):')
G.rep('''    out, a call without `resume` is a new one too (the older pages). `dry` plans and opens nothing.''',
      '''    out, a call without `resume` is a new one too (the older pages). `dry` plans and opens nothing. `context`:
    the caller has an answer for the conversation that asked, so a folder with nothing to reopen is refused.''')
G.rep('''                                       data.get("fresh") if isinstance(data.get("fresh"), bool) else None, bool(data.get("dry")))''',
      '''                                       data.get("fresh") if isinstance(data.get("fresh"), bool) else None, bool(data.get("dry")),
                                       bool(data.get("context")))''')
G.save()
