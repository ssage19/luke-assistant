"""Part 1: how long from the first word of a reply to the first sound, measured against the RUNNING server's /speak.

The page's sentence splitter (makeSpeaker) and playback queue (enqueueTTS / pumpTTS) are reproduced here; the reply text
arrives word by word at a set pace, each finished piece is POSTed to /speak the moment the page would send it (requests
overlap exactly as the page's do), and pieces "play" one after another for their real length. No Referer header is sent,
so the server does not count this as a page.

  venv\\Scripts\\python.exe part1_pipeline.py
"""
import json
import statistics as st
import threading
import time
import urllib.request

from common import HERE, Speaker, edges, for_speech, read_wav_bytes

URL = "http://127.0.0.1:8750/speak"
RATE = 1.1                      # the page's default speed setting; it sends length_scale = 1/1.1
REPLIES = {
    "status (short first clause)": "Nothing needs you right now, Mr. Hale. Yarrow Panel is about halfway through its test run, and Stone Under Harbor "
                                   "finished twenty minutes ago without errors. Memory is two thirds full, and the graphics card is steady at sixty-eight degrees.",
    "advice (long first sentence)": "I'd go with the second option because it is much easier to reverse if the migration goes wrong. The first one is "
                                    "quicker, but it rewrites the clock-in table in place. Shall I tell that session to proceed?",
    "answer (one-word opener)": "Yes. The build passed on the third attempt, about ten minutes ago, and all eighteen checks are green. The only warning "
                                "is an unused import in the router file, which is harmless. Nothing else is waiting on you.",
}


def speak(text, voice):
    body = json.dumps({"text": text, "voice": voice, "rate": round(1 / RATE, 3)}).encode()
    req = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"})
    t = time.perf_counter()
    with urllib.request.urlopen(req, timeout=120) as r:
        b = r.read()
    return b, time.perf_counter() - t


def run(reply, voice, words_per_s, mode="page"):
    """mode: page = as the page does it; whole = one request for the whole reply (what localReply/speak() does)."""
    words = reply.split(" ")
    spk = Speaker()
    jobs = []                               # dicts: text, t_sent, t_ready, wav
    lock = threading.Lock()
    t0 = time.perf_counter()

    def send(text):
        job = {"text": text, "t_sent": time.perf_counter() - t0}
        jobs.append(job)

        def work():
            b, took = speak(text, voice)
            with lock:
                job["wav"], job["took"], job["t_ready"] = b, took, time.perf_counter() - t0
        th = threading.Thread(target=work); th.start(); job["th"] = th

    acc = ""
    for i, w in enumerate(words):
        acc += w + (" " if i < len(words) - 1 else "")
        if mode == "page":
            for piece in spk.feed(acc, False):
                send(piece)
        time.sleep(1.0 / words_per_s)
    t_text_done = time.perf_counter() - t0
    if mode == "page":
        for piece in spk.feed(acc, True):
            send(piece)
    else:
        send(for_speech(acc))
    for j in jobs:
        j["th"].join()
    # playback: one after another, each starting when it is ready and the one before has ended
    t = 0.0
    rows = []
    prev_tail = None
    for j in jobs:
        x, sr = read_wav_bytes(j["wav"])
        lead, tail, dur = edges(x, sr)
        start = max(t, j["t_ready"])
        waited = start - t if rows else 0.0                     # the speaker sat idle because the audio was not ready
        gap = (prev_tail + waited + lead) if rows else None     # silence heard between this piece and the one before
        rows.append({"text": j["text"], "sent_at": round(j["t_sent"], 2), "synth_s": round(j["took"], 2), "ready_at": round(j["t_ready"], 2),
                     "play_at": round(start, 2), "audio_s": round(dur, 2), "lead_sil": round(lead, 2), "tail_sil": round(tail, 2),
                     "stall_s": round(waited, 2), "gap_s": None if gap is None else round(gap, 2)})
        t = start + dur
        prev_tail = tail
    return {"first_piece": rows[0]["text"], "first_piece_sent_at": rows[0]["sent_at"], "first_audio_s": round(rows[0]["play_at"] + rows[0]["lead_sil"], 2),
            "text_done_at": round(t_text_done, 2), "speech_ends_at": round(t, 2), "audio_total_s": round(sum(r["audio_s"] for r in rows), 2),
            "gaps_s": [r["gap_s"] for r in rows[1:]], "stalls_s": [r["stall_s"] for r in rows[1:]], "pieces": rows}


def main():
    out = {}
    for voice in ("en_GB-alan-medium", "kokoro-george (British)"):
        speak("Warm up.", voice); speak("Warm up again, please.", voice)
        for pace in (25, 8):                 # words a second: Claude streams text in bursts well above speech pace; 8 is a slow local model
            for name, reply in REPLIES.items():
                for mode in ("page", "whole"):
                    if mode == "whole" and pace != 25:
                        continue
                    runs = [run(reply, voice, pace, mode) for _ in range(3)]
                    key = f"{voice} | {pace} w/s | {name} | {mode}"
                    r = sorted(runs, key=lambda r: r["first_audio_s"])[1]      # the median run
                    out[key] = r
                    gaps = [g for g in r["gaps_s"] if g is not None]
                    print(f"{key}\n   words {len(reply.split())}  first piece {r['first_piece']!r} sent at {r['first_piece_sent_at']}s"
                          f"\n   first sound {r['first_audio_s']}s (runs: {[x['first_audio_s'] for x in runs]})  gaps {gaps}  stalls {r['stalls_s']}"
                          f"  speech ends {r['speech_ends_at']}s  audio {r['audio_total_s']}s", flush=True)
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "part1_pipeline.json").write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
