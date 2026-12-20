import json, time, urllib.request
L="http://127.0.0.1:8750"
def rq(p, body=None, key=None):
    r=urllib.request.Request(L+p, data=json.dumps(body).encode() if body is not None else None, method="POST" if body is not None else "GET")
    if body is not None: r.add_header("Content-Type","application/json")
    if key: r.add_header("X-Luke-Key", key)
    return json.loads(urllib.request.urlopen(r, timeout=30).read())
k=rq("/term/key")["key"]
mine=[s for s in rq("/term/state",key=k)["sessions"] if "phone_build" in s["folder"].replace("\\","/")]
for s in mine:
    print(s["id"], s.get("state"), rq("/term/close", {"id":s["id"]}, k))
time.sleep(9)
for s in [x for x in rq("/term/state",key=k)["sessions"] if "phone_build" in x["folder"].replace("\\","/")]:
    print("after:", s["id"], s.get("state"), s.get("alive"))
    print(rq("/term/forget", {"id":s["id"]}, k))
print("others untouched:", [(x["id"], x.get("state")) for x in rq("/term/state",key=k)["sessions"]])
