import sys, json, urllib.request, urllib.parse
sys.path.insert(0, r"D:\LUKE\interface"); sys.path.insert(0, r"D:\LUKE\eval\speech_build\tts"); sys.stdout.reconfigure(encoding="utf-8")
from common import hear, read_wav_bytes
for voice in ("kokoro-george (British)", "kokoro-lewis (British)", "en_GB-alan-medium"):
    for t in ("version 5.9, 17 of 18 checks.", "Version 5.9 passed 17 of 18 checks.", "17 of 18 checks passed."):
        req = urllib.request.Request("http://127.0.0.1:8750/speak", data=json.dumps(dict(text=t, voice=voice, rate=0.95)).encode(), headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=120) as r:
            said = urllib.parse.unquote(r.headers.get("X-Luke-Spoken", "")); x, sr = read_wav_bytes(r.read())
        print(f"{voice[:14]:14s} {len(x)/sr:4.1f} s | given: {said} | heard: {hear(x, sr)}")
