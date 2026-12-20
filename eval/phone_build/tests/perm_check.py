import json, time, urllib.request
L="http://127.0.0.1:8750"
def rq(p, body=None, key=None):
    r=urllib.request.Request(L+p, data=json.dumps(body).encode() if body is not None else None, method="POST" if body is not None else "GET")
    if body is not None: r.add_header("Content-Type","application/json")
    if key: r.add_header("X-Luke-Key", key)
    return json.loads(urllib.request.urlopen(r, timeout=30).read())
k=rq("/term/key")["key"]
hid=[s for s in rq("/term/state",key=k)["sessions"] if s["folder"].endswith("Lark Field") and s.get("alive",True)][0]["id"]
print(rq("/term/send", {"id":hid,"text":"Create a file named note.txt in this folder containing the word hi."}, k))
for i in range(60):
    time.sleep(1)
    s=[x for x in rq("/term/state",key=k)["sessions"] if x["id"]==hid][0]
    if s.get("state")=="prompt": print("prompt after", i+1, "s"); break
print(s.get("state"))
