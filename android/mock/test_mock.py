"""Contract checks against a running mock: python mock_phone.py --code 123456, then python test_mock.py."""
import json, time, urllib.request, urllib.error
B = "http://127.0.0.1:8765/phone/"
def call(m, p, body=None, tok=None, raw=None, ct="application/json", hdr=None):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    r = urllib.request.Request(B + p if not p.startswith("http") else p, data=data, method=m)
    if data is not None: r.add_header("Content-Type", ct)
    if tok: r.add_header("Authorization", "Bearer " + tok)
    for k, v in (hdr or {}).items(): r.add_header(k, v)
    try:
        with urllib.request.urlopen(r) as resp: b = resp.read(); return resp.status, (json.loads(b) if b and resp.headers.get_content_type()=="application/json" else b)
    except urllib.error.HTTPError as e:
        b = e.read(); return e.code, (json.loads(b) if b else b)
ok = 0
def check(c, what):
    global ok
    assert c, what; ok += 1
check(call("GET","hello")[1]["paired"] is False, "hello")
check(call("GET","board")[0] == 401, "board needs token")
check(call("GET","http://127.0.0.1:8765/board")[0] == 404, "other routes 404")
check(call("GET","hello", hdr={"Origin":"http://x"})[0] == 403, "origin refused")
s, r = call("POST","pair",{"code":"000000"}); check(s == 403 and r["tries_left"] == 4, "bad code")
s, r = call("POST","pair",{"code":"123456","device_name":"t"}); check(s == 200, "pair"); tok = r["token"]
check(call("GET","hello",tok=tok)[1]["paired"], "paired")
b = call("GET","board",tok=tok)[1]["projects"]; check(len(b) == 6 and "sid" not in b[0], "board")
check(all("\\" not in p["folder"] and "/" not in p["folder"] for p in b), "no paths")
s, r = call("POST","chat",{"text":"tell Yarrow Panel to go ahead with option two"},tok); check(s == 202, "chat"); t = r["turn"]
txt = ""; got = 0
for _ in range(40):
    s, r = call("GET",f"turn?id={t}&after={got}",tok=tok); txt += r["text"]; got = r["length"] or got
    if r["state"] == "done": break
    time.sleep(0.3)
check(r["offer"] and r["offer"]["text"] == "go ahead with option two", f"offer {r}")
s, r = call("POST","send/prepare",{"project_id":"c3d4e5f6","text":"allow"},tok); check(s == 409 and r["error"] == "permission_wait", "perm refused")
s, r = call("POST","send/prepare",{"project_id":"b7c8d9e0","text":"x"},tok); check(s == 409, "unlinked refused")
s, r = call("POST","send",{"confirm_id":"c_nope","text":"x"},tok); check(s == 410, "no confirm")
s, r = call("POST","reply",{"project_id":"a1b2c3d4","ask_id":"old","text":"Yes."},tok); check(s == 409 and r["error"] == "stale" and "Look at it again" in r["message"], "a reply to a question that has changed")
s, r = call("POST","reply",{"project_id":"d4e5f6a7","ask_id":"","text":"Thanks"},tok); check(s == 200 and r["text"], "a reply where nothing is asked")
s, r = call("POST","reply",{"project_id":"c3d4e5f6","ask_id":"","text":"Yes, but not the tags"},tok); check(s == 409 and r["error"] == "not_sent" and r["message"], "a reply that went nowhere says so")
s, r = call("POST","away",{"on":True},tok); check(s == 200 and r["on"] and r["guard"] is False and r["text"], "away: Luke's sentence and whether the check is there")
s, p = call("POST","send/prepare",{"project_id":"a1b2c3d4","ask_id":"9f2e01aa","text":"  Yes.  "},tok); check(s == 200 and p["text"] == "Yes.", "prepare")
s, r = call("POST","send",{"confirm_id":p["confirm_id"],"text":"Yes!"},tok); check(s == 409 and r["error"] == "mismatch", "mismatch")
s, r = call("POST","send",{"confirm_id":p["confirm_id"],"text":"Yes."},tok); check(s == 409 and r["error"] == "used", "used once")
s, p = call("POST","send/prepare",{"project_id":"a1b2c3d4","ask_id":"9f2e01aa","text":"Yes."},tok)
s, r = call("POST","send",{"confirm_id":p["confirm_id"],"text":"Yes."},tok); check(s == 200 and r["ok"], "send")
f = call("GET","feed?since=0",tok=tok)[1]; check(any(i.get("event") == "sent" for i in f["items"]), "feed sent")
s, r = call("POST","voice",tok=tok,raw=b"RIFF"+b"\0"*100,ct="audio/wav"); check(s == 200 and r["turn"], "voice")
s, r = call("GET",f"speak?turn={r['turn']}",tok=tok); check(s == 200 and r[:4] == b"RIFF", "speak")
check(call("POST","fcm_token",{"token":"abcdefghij"},tok)[0] == 200, "fcm")
check(call("POST","unpair",{},tok)[0] == 200 and call("GET","board",tok=tok)[0] == 401, "unpair")
print("mock contract checks passed:", ok)
