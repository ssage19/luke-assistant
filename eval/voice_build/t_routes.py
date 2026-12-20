"""The /voice_check routes through the running server: who may call them, what they store and where, and a whole run
on stock-voice clips from the hearing study's test set (so the real recognisers are used). Deletes what it stored.
Run with the study's venv (needs soundfile): D:\\LUKE\\eval\\speech_build\\stt\\venv\\Scripts\\python.exe t_routes.py
"""
import io
import json
import sys
import time
import urllib.error
import urllib.request
import wave
from pathlib import Path

import numpy as np
import soundfile as sf

B = "http://127.0.0.1:8750"
STORE = Path(r"D:\LUKE\interface\voice_check")
SET = Path(r"D:\LUKE\eval\speech_build\stt\testset")
OK = BAD = 0


def check(name, cond, detail=""):
    global OK, BAD
    OK += bool(cond); BAD += not cond
    if not cond:
        print("FAIL", name, detail)


def call(path, body=None, headers=None, raw=False, method=None):
    data = body if isinstance(body, (bytes, type(None))) else json.dumps(body).encode()
    req = urllib.request.Request(B + path, data=data, method=method or ("POST" if data is not None else "GET"), headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            out = r.read()
            return r.status, (out if raw else json.loads(out or b"{}"))
    except urllib.error.HTTPError as e:
        try:
            return e.code, e.read()
        except OSError:
            return e.code, b""


def wav(x):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
    return buf.getvalue()


before = sorted(p.name for p in STORE.iterdir()) if STORE.exists() else []
st, d = call("/voice_check")
check("state", st == 200 and d["ok"] and len(d["lines"]) == 14 and d["defaults"]["micBar"] == 0.008, d)
check("config says the check exists", call("/config")[1].get("tune") is True)
lines = d["lines"]
print("lines:", [ln["text"] for ln in lines[1:]])
# who may call
check("foreign origin refused (GET)", call("/voice_check", headers={"Origin": "http://evil.example"})[0] == 403)
check("foreign origin refused (start)", call("/voice_check/start", {}, headers={"Origin": "http://evil.example"})[0] == 403)
check("foreign origin refused (delete)", call("/voice_check/delete", {}, headers={"Origin": "null"})[0] == 403)
check("foreign host refused", call("/voice_check", headers={"Host": "luke.example:8750"})[0] == 403)
check("unknown sub-route", call("/voice_check/elsewhere", {})[0] == 404)
check("clip for an unknown run", call("/voice_check/clip?run=../..&i=0", wav(np.zeros(16000)), raw=False)[1].get("ok") is False)
check("clip too small", call("/voice_check/clip?run=x&i=0", b"tiny")[0] == 400)
check("finish for an unknown run", call("/voice_check/finish", {"run": "2020-01-01_000000"})[1].get("ok") is False)
check("result for an unknown run", call("/voice_check?run=2020-01-01_000000")[1].get("state") == "unknown")
check("oversized JSON refused", call("/voice_check/finish", b"{" + b" " * 70000 + b"}")[0] == 413)

# a whole run on a stock voice (the study's clips say the fixed lines; the three project lines use whichever clip is nearest)
rows = [r for r in json.loads((SET / "manifest.json").read_text(encoding="utf-8")) if r["voice"] == "en_US-ryan-high"]
by = {r["say"]: r for r in rows}
st, d = call("/voice_check/start", {})
run = d["run"]
check("run started", st == 200 and d["ok"] and (STORE / run).is_dir(), d)
rng = np.random.default_rng(1)
meta = []
for i, ln in enumerate(lines):
    if ln["kind"] == "room":
        x = rng.normal(0, 0.0008, 16000 * 5)
    elif ln["kind"] == "echo":
        continue
    else:
        r = by.get(ln["text"])
        if r is None:
            continue
        a, sr = sf.read(str(SET / "clean" / r["file"]), dtype="float32")
        a = a / np.sqrt(np.mean(a * a)) * 0.05
        x = np.concatenate([np.zeros(16000), a, np.zeros(32000)]) + rng.normal(0, 0.0008, 48000 + len(a))
    st, d = call(f"/voice_check/clip?run={run}&i={i}", wav(x), headers={"Content-Type": "audio/wav"})
    check(f"clip {i} stored", st == 200 and d["ok"], d)
    meta.append({"i": i, "id": ln["id"], "kind": ln["kind"], "text": ln["text"]})
print("lines with a stock clip:", len(meta) - 1)
st, d = call("/voice_check/finish", {"run": run, "lines": meta, "settings": {"micBar": 0.008, "leadIn": 24, "endWait": "quick", "talkBar": 0.03, "stt": "local", "sttModel": "base.en"}})
check("analysis started", st == 200 and d["ok"], d)
check("delete refused while it works", call("/voice_check/delete", {})[1].get("error") == "busy")
check("a second start of the same run is harmless", call("/voice_check/finish", {"run": run, "lines": meta})[1].get("ok") is True)
t0 = time.time(); res = None
while time.time() - t0 < 300:
    st, d = call(f"/voice_check?run={run}")
    if d["state"] != "working":
        res = d
        break
    time.sleep(1)
took = time.time() - t0
check("analysis finished", res and res["state"] == "done", res and {k: res[k] for k in res if k != "result"})
if res and res["state"] == "done":
    r = res["result"]
    print(f"analysis took {took:.0f} s; engines:", json.dumps(r["engines"]))
    for it in r["items"]:
        print("  ", "CHANGE" if it["change"] else "      ", it["say"])
    cutter = ("micBar", "leadIn", "endWait", "talkBar")
    check("a clear stock voice changes nothing about the cutter", all(r["recommend"][k] == r["current"][k] for k in cutter), r["recommend"])
    check("three engines compared", set(r["engines"]) >= {"parakeet", "base.en", "small.en"}, list(r["engines"]))
    check("the answer to the page carries no transcript", "lines" not in r and "text" not in json.dumps(r["engines"]))
    check("result.json is in the run folder", (STORE / run / "result.json").is_file())
    full = json.loads((STORE / run / "result.json").read_text(encoding="utf-8"))
    print("   as heard:", [ln["heard"].get("parakeet", {}).get("text") for ln in full["lines"]][:4])
st, d = call("/voice_check")
check("stored is counted", d["stored"]["runs"] >= 1 and d["stored"]["clips"] >= len(meta), d["stored"])
st, d = call("/voice_check/delete", {"run": run})
check("delete this run", d.get("ok") and d["removed"] == 1 and not (STORE / run).exists(), d)
after = sorted(p.name for p in STORE.iterdir()) if STORE.exists() else []
check("the store is as it was", after == before, (before, after))
stats = call("/stats")[1]
check("still Claude mode, nothing on 8080", stats["model"]["mode"] == "claude", stats["model"])
print(f"{OK} passed, {BAD} failed")
sys.exit(1 if BAD else 0)
