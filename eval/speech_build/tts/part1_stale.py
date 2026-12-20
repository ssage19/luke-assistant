"""Part 1, interruption: the page drops queued speech when he is interrupted (ttsReset) but does not cancel the /speak
requests already sent. Does the server keep working on them, and how much later does the next reply start because of it?

  venv\\Scripts\\python.exe part1_stale.py
"""
import json
import statistics as st
import threading
import time
import urllib.request

from common import HERE

URL = "http://127.0.0.1:8750/speak"
OLD = ["Yarrow Panel is about halfway through its test run, and Stone Under Harbor finished twenty minutes ago without errors.",
       "Memory is two thirds full, and the graphics card is steady at sixty-eight degrees.",
       "The only warning is an unused import in the router file, which is harmless.",
       "I would recommend the second option, because it is considerably easier to reverse if the migration goes wrong."]
NEW = "Understood, stopping there."


def speak(text, voice, out=None, key=None):
    body = json.dumps({"text": text, "voice": voice, "rate": 0.909}).encode()
    t = time.perf_counter()
    with urllib.request.urlopen(urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"}), timeout=180) as r:
        r.read()
    dt = time.perf_counter() - t
    if out is not None:
        out[key] = dt
    return dt


def main():
    res = {}
    for voice in ("en_GB-alan-medium", "kokoro-george (British)"):
        speak("Warm up.", voice)
        alone = [speak(NEW, voice) for _ in range(5)]
        behind = []
        for _ in range(4):
            out = {}
            ths = [threading.Thread(target=speak, args=(t, voice, out, i)) for i, t in enumerate(OLD)]
            for th in ths:
                th.start()
            time.sleep(0.15)                     # he is interrupted just after the reply's sentences were sent
            behind.append(speak(NEW, voice))     # the first sentence of the next reply
            for th in ths:
                th.join()
            time.sleep(0.5)
        res[voice] = {"new_sentence_alone_s": round(st.median(alone), 2), "new_sentence_behind_4_stale_s": round(st.median(behind), 2),
                      "runs_behind": [round(b, 2) for b in behind]}
        print(voice, res[voice], flush=True)
    (HERE / "results" / "part1_stale.json").write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
