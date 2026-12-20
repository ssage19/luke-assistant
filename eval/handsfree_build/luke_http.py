"""Small helpers for the tests: talk to Luke's server with bodies built in Python (no shell quoting in the way)."""
import json
import urllib.request

BASE = "http://127.0.0.1:8750"
SCRATCH = r"D:\LUKE\eval\handsfree_build\scratch"


def post(path, body):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read() or b"{}")


def get(path):
    with urllib.request.urlopen(BASE + path, timeout=30) as r:
        return json.loads(r.read())


def in_scratch(folder):
    import os
    return os.path.normcase(os.path.abspath(folder)).startswith(os.path.normcase(SCRATCH) + os.sep)
