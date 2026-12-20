"""post.py <path> <json>  -> prints the JSON answer. The body is built in Python so no shell can mangle it."""
import json, sys, urllib.request
body = json.dumps(json.loads(sys.argv[2])).encode()
req = urllib.request.Request("http://127.0.0.1:8750" + sys.argv[1], data=body, headers={"Content-Type": "application/json"})
print(urllib.request.urlopen(req, timeout=30).read().decode())
