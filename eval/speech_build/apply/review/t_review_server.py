"""Review checks through the running server (port 8750). Speech only; never touches /model, sessions or user files.
Run: interface/server-venv/Scripts/python.exe t_review_server.py [kokoro]"""
import io
import json
import socket
import sys
import time
import urllib.parse
import urllib.request
import wave

import numpy as np

sys.path.insert(0, r"D:/LUKE/interface")
B = "http://127.0.0.1:8750"
LOG = r"D:\LUKE\interface\logs\luke-server.log"
bad = 0


def ok(name, cond, extra=""):
    global bad
    bad += not cond
    print(("ok   " if cond else "FAIL ") + name + (" | " + str(extra) if extra != "" else ""))


def get(path):
    return json.loads(urllib.request.urlopen(B + path, timeout=20).read())


def speak(text, voice, **more):
    body = json.dumps(dict(text=text, voice=voice, **more)).encode()
    r = urllib.request.urlopen(urllib.request.Request(B + "/speak", body, {"Content-Type": "application/json"}), timeout=120)
    return r.status, r.read(), urllib.parse.unquote(r.headers.get("X-Luke-Spoken") or "")


def edges(data):
    """-> (seconds of quiet before the first sound, after the last, total length, longest quiet stretch inside)"""
    with wave.open(io.BytesIO(data)) as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.int32)
    mag = np.abs(x)
    loud = np.nonzero(mag > max(60, int(mag.max() * 10 ** (-45 / 20))))[0]
    gaps = np.diff(loud)
    return loud[0] / sr, (len(x) - 1 - loud[-1]) / sr, len(x) / sr, (gaps.max() / sr if len(gaps) else 0.0)


v = get("/voices")
sp = v.get("speech") or {}
print("speech:", json.dumps(sp))
ok("pause table has the four endings", set(sp.get("pause", {})) == {"clause", "colon", "sentence", "question"}, sp.get("pause"))
alan = next(x for x in v["voices"] if "alan" in x)

st, wav_, said = speak("42. That is the answer, Mr. Hale.", alan)
ok("a lone leading number is spoken", said.startswith("forty two. That is the answer"), said)
st, wav_, said = speak("1. Open it\n2. Close it", alan)
ok("a list loses its marks", said == "Open it. Close it", said)
st, wav_, said = speak("It's 7:42 and -3°C, about $1.5 million on port 8080.", alan)
ok("time, minus, money, port", said == "It's seven forty two and minus three degrees, about one point five million dollars on port eighty eighty.", said)

rows = {}
for name, text, more in [("sentence", "The build is finished.", {}), ("question", "Shall I open it?", {}), ("colon", "Three things are waiting:", {}),
                         ("clause", "If you like,", {}), ("first", "The build is finished.", {"first": True})]:
    st, data, said = speak(text, alan, **more)
    rows[name] = edges(data)
    print(f"  {name:9s} lead {rows[name][0]:.3f} s  tail {rows[name][1]:.3f} s")
ok("lead 0.02 s for a following piece", 0.005 <= rows["sentence"][0] <= 0.035, rows["sentence"][0])
ok("lead 0.08 s for the first piece", 0.06 <= rows["first"][0] <= 0.10, rows["first"][0])
ok("tail: clause < colon < sentence < question", rows["clause"][1] < rows["colon"][1] < rows["sentence"][1] < rows["question"][1], [round(rows[k][1], 3) for k in ("clause", "colon", "sentence", "question")])
ok("colon about 0.18 s (+0.03 kept)", 0.17 <= rows["colon"][1] <= 0.25, rows["colon"][1])
ok("question about 0.35 s (+0.03 kept)", 0.34 <= rows["question"][1] <= 0.42, rows["question"][1])
st, data, said = speak("Done. Anything else?", alan)
print(f"  Alan 'Done. Anything else?': longest quiet inside {edges(data)[3]:.3f} s")
ok("Alan: two short sentences in one piece do not run together (0.59 s measured at sentence_silence 0.12)", 0.4 <= edges(data)[3] <= 0.66, edges(data)[3])

# abandoned requests leave no traceback in the log
before = open(LOG, encoding="utf-8", errors="replace").read()
for i in range(6):
    body = json.dumps({"text": "This sentence is asked for and then nobody waits for the answer, number %d." % i, "voice": alan}).encode()
    s = socket.create_connection(("127.0.0.1", 8750))
    s.sendall(b"POST /speak HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Type: application/json\r\nContent-Length: %d\r\n\r\n" % len(body) + body)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, __import__("struct").pack("hh", 1, 0))
    s.close()
time.sleep(4)
after = open(LOG, encoding="utf-8", errors="replace").read()[len(before):]
ok("six abandoned /speak requests: nothing new in the log about connections", "ConnectionAbortedError" not in after and "ConnectionResetError" not in after and "Traceback" not in after, after[-600:])
st, data, said = speak("Still answering.", alan)
ok("and the server still speaks", st == 200 and len(data) > 2000)

if "kokoro" in sys.argv[1:]:
    george = next(x for x in v["voices"] if x.startswith("kokoro-george ("))
    t = time.time()
    st, data, said = speak("Done. Anything else?", george)
    e = edges(data)
    print(f"  Kokoro 'Done. Anything else?': {time.time() - t:.1f} s to make, longest quiet inside {e[3]:.3f} s, lead {e[0]:.3f}, tail {e[1]:.3f}")
    ok("Kokoro: the gap between two short sentences", 0.15 <= e[3] <= 0.6, e[3])
    print("  kokoro state:", json.dumps(get("/voices")["speech"].get("kokoro")))

# the repeated-name repair (regex only, in this process; the recogniser is not loaded)
import re
src = open(r"D:\LUKE\interface\luke_stt.py", encoding="utf-8").read()
rep = re.compile(re.search(r'_REPEAT = re\.compile\(r"(.+?)", re\.I\)', src).group(1), re.I)
for a, b in [("Luke, Luke's server is down", "Luke, Luke's server is down"), ("Luke, Luke-based names", "Luke, Luke-based names"), ("Luke Luke Luke go to sleep", "Luke go to sleep"),
             ("Luke, Luke, what time is it", "Luke, what time is it"), ("Hey Luke Luke brief me", "Hey Luke brief me"), ("Luke looks tired", "Luke looks tired"),
             ("Luke, lukewarm water", "Luke, lukewarm water"), ("Look Luke, go", "Look Luke, go"), ("Luke. Luke.", "Luke."), ("Luke Luke’s notes", "Luke Luke’s notes")]:
    ok("repeat: " + a, rep.sub(r"\1", a) == b, rep.sub(r"\1", a))

m = get("/model") if False else None
print("\n" + ("ALL OK" if not bad else f"{bad} FAILED"))
sys.exit(1 if bad else 0)
