"""Drive the session host directly (no Luke server): start, screen state, type, permission prompt, answer, stop.
Scratch folder only. Usage: t_host.py <folder>"""
import json, os, sys, time
sys.path.insert(0, r"D:\LUKE\interface")
import luke_term

folder = sys.argv[1]
assert "sessions_build\\scratch" in folder
t0 = time.time()
print("ensure_host", luke_term.ensure_host(), round(time.time() - t0, 2), "s")
print("hello", luke_term.host_req({"op": "hello"}))
res = luke_term.host_req({"op": "start", "folder": folder, "mode": "new", "cols": 120, "rows": 36}, timeout=20)
print("start", {k: res.get(k) for k in ("ok", "id", "pid", "error")})
hid = res["id"]


def st():
    r = luke_term.host_req({"op": "screen", "id": hid})
    return r


def wait_state(want, limit=60):
    end = time.time() + limit
    while time.time() < end:
        r = st()
        if r["state"] in want:
            return r
        time.sleep(0.5)
    return st()


r = wait_state(("input",), 40)
print("state after start:", r["state"], round(time.time() - t0, 1), "s")
if r["state"] == "prompt":
    print(json.dumps(r["prompt"], ensure_ascii=False, indent=1))
print("send", luke_term.host_req({"op": "send", "id": hid, "text": "Use the Bash tool to run exactly: echo kestrel > note.txt"}))
r = wait_state(("prompt",), 60)
print("state:", r["state"])
print(json.dumps(r["prompt"], ensure_ascii=False, indent=1)[:3000])
if r["state"] == "prompt" and r["prompt"]["sure"]:
    sig = r["prompt"]["sig"]
    print("answer wrong sig", luke_term.host_req({"op": "answer", "id": hid, "sig": "0" * 16, "n": 1}))
    print("answer 1", luke_term.host_req({"op": "answer", "id": hid, "sig": sig, "n": 1}))
r = wait_state(("input",), 60)
print("after allow:", r["state"], "note.txt:", os.path.exists(os.path.join(folder, "note.txt")))
print("\n".join(x for x in r["lines"] if x.strip())[-1500:])
if "--keep" not in sys.argv:
    print("stop", luke_term.host_req({"op": "stop", "id": hid}))
