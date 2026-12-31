"""First-run setup and model providers, server side (2026-12-18, docs/setup-contract.md). Offline: every outside address
(Anthropic, OpenAI, Google, OpenRouter, Ollama, Hugging Face, GitHub) is a stand-in HTTP server on 127.0.0.1 started
here; keys are made up; no real key is ever sent anywhere; nothing is installed or signed in; temporary folders only.

    python t_setup_routes.py        (server-venv's Python: it imports luke_server, as the server does)
"""
import hashlib
import io
import json
import os
import shutil
import struct
import sys
import tarfile
import tempfile
import threading
import time
import types
import urllib.error
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

os.environ["LUKE_NO_KEYRING"] = "1"                 # the file store, in a temporary folder (a stand-in keyring is tested below)
IFACE = next(p for p in Path(__file__).resolve().parents if (p / "interface" / "luke_server.py").exists()) / "interface"
sys.path.insert(0, str(IFACE))
sys.stdout.reconfigure(encoding="utf-8")
TMP = Path(tempfile.mkdtemp(prefix="luke-setup2-"))
ok = bad = 0


def check(c, what, extra=""):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    print(("ok   " if c else "FAIL ") + what + ("" if c else f"   [{str(extra)[:300]}]"), flush=True)


# ---------------------------------------------------------------- made-up secrets: they must never show up
K_ANT = "sk-ant-api03-" + "A" * 40 + "good"
K_ANT_BAD = "sk-ant-api03-" + "B" * 40 + "bad1"
K_OAI = "sk-proj-" + "C" * 40 + "good"
K_GEM = "AIza" + "D" * 35
K_OR = "sk-or-v1-" + "E" * 40
K_HF = "hf_" + "F" * 34
SECRETS = [K_ANT, K_ANT_BAD, K_OAI, K_GEM, K_OR, K_HF]

# ---------------------------------------------------------------- the stand-in for every outside service
FILES = {}                       # path -> bytes, served by GET (and HEAD, as Hugging Face's resolve endpoint does)
SEEN = []                        # (method, path, headers) of every request


def sse(events):
    return "".join("data: " + (e if isinstance(e, str) else json.dumps(e)) + "\n\n" for e in events).encode()


class Stand(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _out(self, code, body=b"", ctype="application/json", extra=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _j(self, code, obj):
        self._out(code, json.dumps(obj).encode())

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        SEEN.append(("GET", self.path, dict(self.headers)))
        h, path = self.headers, self.path.split("?")[0]
        if path == "/anthropic/v1/models":
            return self._j(200 if h.get("x-api-key") == K_ANT and h.get("anthropic-version") == "2023-06-01" else 401, {"data": []})
        if path == "/openai/v1/models":
            if h.get("Authorization") != "Bearer " + K_OAI:
                return self._j(401, {"error": {"message": "Incorrect API key provided: " + str(h.get("Authorization"))}})
            return self._j(200, {"data": [{"id": i} for i in ("gpt-5-mini", "gpt-5", "text-embedding-3-small", "whisper-1", "o4-mini")]})
        if path == "/gemini/v1beta/models":
            if h.get("x-goog-api-key") != K_GEM:
                return self._j(400, {"error": {"message": "API key not valid"}})
            return self._j(200, {"models": [
                {"name": "models/gemini-flash-latest", "displayName": "Gemini Flash", "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/gemini-2.5-pro", "displayName": "Gemini 2.5 Pro", "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/text-embedding-004", "supportedGenerationMethods": ["embedContent"]}]})
        if path == "/openrouter/api/v1/key":
            return self._j(200 if h.get("Authorization") == "Bearer " + K_OR else 401, {"data": {}})
        if path == "/openrouter/api/v1/models":
            return self._j(200, {"data": [{"id": "anthropic/claude-sonnet", "name": "Claude Sonnet"}, {"id": "meta/llama", "name": "Llama"}]})
        if path == "/ollama/api/tags":
            return self._j(200, {"models": [{"name": "qwen3:8b"}, {"name": "llama3.2:3b"}]})
        if path == "/gh/releases":
            return self._j(200, RELEASES)
        if path == "/hf/api/whoami-v2":
            return self._j(200, {"name": "heron-tester", "type": "user"}) if h.get("Authorization") == "Bearer " + K_HF else \
                self._j(401, {"error": "Invalid credentials"})
        if path.startswith("/cdn/"):             # Hugging Face's storage, another host: a token must never arrive here
            data = FILES.get("/hf/" + path[5:])
            return self._out(200 if data else 404, data or b"", "application/octet-stream")
        if path.startswith("/hf/"):              # Hugging Face's resolve endpoint
            rest = path[4:]
            if rest.startswith("heron/cdn-GGUF/"):
                return self._out(302, b"", extra={"Location": f"http://localhost:{SRVR.server_address[1]}/cdn/{rest}"})
            if "/resolve/main/" not in rest:
                return self._j(404, {"error": "Repository not found"})
            data = FILES.get(path)
            if data is None:
                return self._out(404, b'{"error":"Entry not found"}', extra={"X-Error-Code": "EntryNotFound"})
            sha = hashlib.sha256(data).hexdigest()
            return self._out(200, data, "application/octet-stream", {"X-Repo-Commit": "a" * 40, "ETag": f'"{sha}"',
                                                                     "X-Linked-Etag": f'"{sha}"', "X-Linked-Size": str(len(data))})
        if path in FILES:
            return self._out(200, FILES[path], "application/octet-stream")
        self._j(404, {"error": "not found"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n) or b"{}")
        SEEN.append(("POST", self.path, dict(self.headers), body))
        path = self.path.split("?")[0]
        if path.startswith("/hf/api/models/") and path.endswith("/paths-info/main"):
            repo = path[len("/hf/api/models/"):-len("/paths-info/main")]
            out = [{"path": f, "type": "file", "lfs": {"oid": hashlib.sha256(FILES[f"/hf/{repo}/resolve/main/{f}"]).hexdigest()}}
                   for f in body.get("paths", []) if f"/hf/{repo}/resolve/main/{f}" in FILES]
            return self._j(200, out)
        if path in ("/openai/v1/chat/completions", "/ollama/v1/chat/completions", "/openrouter/api/v1/chat/completions"):
            if path.startswith("/openai") and self.headers.get("Authorization") != "Bearer " + K_OAI:
                return self._j(401, {"error": {"message": "bad key " + str(self.headers.get("Authorization"))}})
            text = REPLY["text"]
            ev = [{"choices": [{"index": 0, "delta": {"content": text[i:i + 7]}}]} for i in range(0, len(text), 7)]
            ev += [{"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}, {"choices": [], "usage": {"prompt_tokens": 50, "completion_tokens": 9}}, "[DONE]"]
            return self._out(200, sse(ev), "text/event-stream")
        if path.startswith("/gemini/v1beta/models/") and path.endswith(":streamGenerateContent"):
            if self.headers.get("x-goog-api-key") != K_GEM:
                return self._j(400, {"error": {"message": "API key not valid"}})
            text = REPLY["text"]
            ev = [{"candidates": [{"content": {"role": "model", "parts": [{"text": text[i:i + 9]}]}}]} for i in range(0, len(text), 9)]
            ev[-1]["candidates"][0]["finishReason"] = "STOP"
            ev[-1]["usageMetadata"] = {"promptTokenCount": 40, "candidatesTokenCount": 8}
            return self._out(200, sse(ev), "text/event-stream")
        self._j(404, {"error": "not found"})


REPLY = {"text": "Opening Heron Yard for you. [[do: start_session | Heron Yard]]"}
RELEASES = []
SRVR = ThreadingHTTPServer(("127.0.0.1", 0), Stand)
threading.Thread(target=SRVR.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{SRVR.server_address[1]}"

# ---------------------------------------------------------------- the modules, pointed at the stand-in and temp files
import luke_prefs  # noqa: E402
import luke_secrets  # noqa: E402
import luke_providers  # noqa: E402
import luke_claude  # noqa: E402
import luke_gguf  # noqa: E402
import luke_setup  # noqa: E402
import luke_term  # noqa: E402

luke_secrets.FILE = TMP / "luke_secrets.json"
luke_prefs._MEM.update(on=False, d=None)
luke_prefs.enable(TMP / "luke_prefs.json", legacy_marker=TMP / "luke_state.json")      # a NEW install (no marker)
luke_providers.ENDPOINTS.update(anthropic=BASE + "/anthropic/v1", openai=BASE + "/openai/v1", gemini=BASE + "/gemini/v1beta",
                                openrouter=BASE + "/openrouter/api/v1", ollama=BASE + "/ollama", lmstudio=BASE + "/lmstudio/v1")
luke_setup.MODELS_DIR = TMP / "models"
luke_setup.LLAMA_DIR = TMP / "tools" / "llama.cpp"
luke_setup.GITHUB_API = BASE + "/gh/releases"
luke_setup.HF_ENDPOINT = BASE + "/hf"
HW8 = {"os": "Windows", "arch": "amd64", "ram_gb": 32.0, "gpu": {"name": "Stand-in 8 GB", "vram_gb": 8.0, "vendor": "nvidia", "driver": "590.1"}}
luke_setup._HW.update(t=time.time() + 1e6, v=HW8)
CLAUDE = {"available": True, "signed_in": True, "subscription": True, "plan": "max"}
luke_claude.status = lambda fresh=False: dict({"expires": "", "error": ""}, **CLAUDE)
luke_claude.program = lambda: "claude-stand-in" if CLAUDE["available"] else None

CHANGES = []
SRVSTUB = types.SimpleNamespace(load_profile=lambda: dict(PROFILE), provider_changed=lambda o, n: CHANGES.append((o, n)))
PROFILE = {"address": "", "file": "", "text": ""}

LOG = io.StringIO()


class Tee(io.TextIOBase):
    def __init__(self, real):
        self.real = real

    def write(self, s):
        LOG.write(s)
        return self.real.write(s)

    def flush(self):
        self.real.flush()


sys.stdout, sys.stderr = Tee(sys.stdout), Tee(sys.stderr)
luke_setup.enable(SRVSTUB)


# ---------------------------------------------------------------- a stand-in for Luke's page calling the routes
class FakeHandler:
    def __init__(self, path, body=None, key=True, origin="http://127.0.0.1:8750", ctype="application/json"):
        raw = json.dumps(body).encode() if body is not None else b""
        self.headers = {"Host": "127.0.0.1:8750", "Content-Length": str(len(raw))}
        if ctype:
            self.headers["Content-Type"] = ctype
        if origin:
            self.headers["Origin"] = origin
        if key:
            self.headers["X-Luke-Key"] = luke_term.PAGE_KEY
        self.client_address = ("127.0.0.1", 5555)
        self.rfile, self.wfile = io.BytesIO(raw), io.BytesIO()
        self.code, self.path = None, path

    def send_response(self, code):
        self.code = code

    def send_header(self, *a):
        pass

    def end_headers(self):
        pass

    def answer(self):
        try:
            return json.loads(self.wfile.getvalue() or b"null")
        except ValueError:
            return self.wfile.getvalue().decode("utf-8", "replace")


class _H(dict):
    def get(self, k, d=None):
        for kk, v in self.items():
            if kk.lower() == k.lower():
                return v
        return d


def GET(path, q=None, **kw):
    h = FakeHandler(path, **kw)
    h.headers = _H(h.headers)
    luke_setup.page_get(h, path, {k: [v] for k, v in (q or {}).items()})
    return h.code, h.answer()


def POST(path, body=None, **kw):
    h = FakeHandler(path, body if body is not None else {}, **kw)
    h.headers = _H(h.headers)
    luke_setup.page_post(h, path)
    return h.code, h.answer()


ANSWERS = []


def record(x):
    ANSWERS.append(json.dumps(x))
    return x


def wait_job(jid, t=30):
    t0 = time.time()
    while time.time() - t0 < t:
        c, j = GET("/setup/job", {"id": jid})
        if j.get("state") != "running":
            return record(j)
        time.sleep(0.05)
    return {"state": "timeout"}


try:
    # ============================================================ 1. who may call
    c, _ = GET("/setup/state", key=False)
    check(c == 403, "no page key: refused (as every page route)")
    c, _ = GET("/setup/state", origin="http://evil.example")
    check(c == 403, "another origin: refused")
    c, _ = POST("/setup/done", {}, ctype="text/plain")
    check(c == 403, "a POST that is not JSON: refused")
    c, st = GET("/setup/state")
    record(st)
    check(c == 200 and set(st) >= {"done", "provider", "steps", "hardware", "claude_code", "anthropic_api", "huggingface", "local"},
          "GET /setup/state has every field of the contract", list(st))
    check(set(st["steps"]) == {"profile", "model", "mic", "phone"} and set(st["local"]) >= {"server", "models", "recommended"},
          "steps and local have the contract's parts")
    check(st["hardware"] == {"os": "Windows", "ram_gb": 32.0, "gpu": {"name": "Stand-in 8 GB", "vram_gb": 8.0}},
          "hardware: os, RAM, GPU name and memory (nothing else, no driver)", st["hardware"])
    check(st["done"] is False and st["provider"] == "claude_code", "a new install: not done, provider claude_code", st["done"])
    check(st["claude_code"] == {"installed": True, "signed_in": True, "plan": "max"}, "Claude Code: installed, signed in, plan")
    check(st["providers"]["openai_codex"]["offered"] is False and st["providers"]["gemini_cli"]["offered"] is False,
          "ChatGPT-plan (Codex CLI) and Gemini CLI are not offered, with the reason", st["providers"]["openai_codex"])

    # ============================================================ 2. keys: checked, stored, never shown
    c, r = POST("/setup/anthropic/key", {"key": "not a key"})
    check(r["ok"] is False and "doesn't look like" in r["error"], "a malformed key is refused before any request", r)
    n0 = len(SEEN)
    c, r = POST("/setup/anthropic/key", {"key": K_ANT_BAD})
    check(r["ok"] is False and "refused" in r["error"] and not luke_secrets.is_set("anthropic_api_key"), "a key Anthropic refuses is not stored", r)
    hit = [s for s in SEEN[n0:] if s[1].startswith("/anthropic/v1/models")]
    check(len(hit) == 1 and {k.lower(): v for k, v in hit[0][2].items()}.get("anthropic-version") == "2023-06-01", "checked with GET /v1/models, x-api-key and anthropic-version")
    c, r = POST("/setup/anthropic/key", {"key": K_ANT})
    check(r["ok"] is True and r["stored_in"] == "file" and luke_secrets.get("anthropic_api_key") == K_ANT, "a good key is stored", r)
    fdata = luke_secrets.FILE.read_text()
    check(K_ANT in fdata and K_ANT not in (TMP / "luke_prefs.json").read_text(), "kept in the secrets file, not the prefs file")
    if os.name == "nt":
        import subprocess
        acl = subprocess.run(["icacls", str(luke_secrets.FILE)], capture_output=True, text=True).stdout
        check("(I)" not in acl and os.environ.get("USERNAME", "?") in acl, "the secrets file is this user's only (no inherited access)", acl)
    else:
        check(oct(luke_secrets.FILE.stat().st_mode & 0o777) == "0o600", "the secrets file is 600")
    c, st = GET("/setup/state")
    record(st)
    check(st["anthropic_api"] == {"key_set": True}, "state says key_set, nothing more")
    c, r = POST("/setup/key", {"provider": "openai_api", "key": K_OAI})
    check(r["ok"], "an OpenAI key is checked (GET /v1/models, Bearer) and stored", r)
    c, r = POST("/setup/key", {"provider": "gemini_api", "key": K_GEM})
    check(r["ok"], "a Gemini key is checked (x-goog-api-key) and stored", r)
    c, r = POST("/setup/key", {"provider": "gemini_api", "key": "AIza" + "Z" * 35})
    check(not r["ok"] and "refused" in r["error"], "a wrong Gemini key is refused", r)
    c, r = POST("/setup/key", {"provider": "openrouter", "key": K_OR})
    check(r["ok"], "an OpenRouter key is checked and stored", r)
    c, r = POST("/setup/key", {"provider": "nonsense", "key": K_OR})
    check(not r["ok"], "an unknown provider takes no key")

    # Hugging Face token: checked with whoami-v2 (the stand-in's)
    c, r = POST("/setup/hf/token", {"token": "hf_" + "Q" * 30})
    check(not r["ok"] and r["error"], "a token Hugging Face refuses is not stored", r)
    c, r = POST("/setup/hf/token", {"token": K_HF})
    check(r == {"ok": True, "user": "heron-tester", "error": ""}, "a good token: stored, the user name returned", r)
    c, st = GET("/setup/state")
    check(st["huggingface"] == {"token_set": True, "user": "heron-tester"}, "state: token_set and user", st["huggingface"])

    # a stand-in keyring: used when present; the file copy is removed
    class FakeKR:
        priority = 5
        store = {}

        def get_password(self, s, n):
            return self.store.get((s, n))

        def set_password(self, s, n, v):
            self.store[(s, n)] = v

        def delete_password(self, s, n):
            self.store.pop((s, n), None)
    fk = FakeKR()
    sys.modules["keyring"] = types.SimpleNamespace(get_keyring=lambda: fk, get_password=fk.get_password,
                                                   set_password=fk.set_password, delete_password=fk.delete_password)
    os.environ.pop("LUKE_NO_KEYRING")
    luke_secrets._KR.update(mod=None, tried=False)
    where = luke_secrets.put("openai_api_key", K_OAI)
    check(where == "keyring" and fk.store[("LUKE", "openai_api_key")] == K_OAI and "openai_api_key" not in json.loads(luke_secrets.FILE.read_text()),
          "with a credential store: kept there under service LUKE, and the file copy goes")
    check(luke_secrets.get("anthropic_api_key") == K_ANT, "a key still only in the file is still found")
    check(luke_secrets.forget("openai_api_key") and not luke_secrets.is_set("openai_api_key"), "forget removes it from the store")
    luke_secrets.put("openai_api_key", K_OAI)
    os.environ["LUKE_NO_KEYRING"] = "1"
    luke_secrets._KR.update(mod=None, tried=False)
    luke_secrets.put("openai_api_key", K_OAI)
    sys.modules.pop("keyring")

    # ============================================================ 3. switching providers
    c, r = POST("/setup/provider", {"provider": "openai_codex"})
    check(not r["ok"] and "OpenAI" in r["error"], "openai_codex is refused with the reason", r)
    c, r = POST("/setup/provider", {"provider": "gemini_cli"})
    check(not r["ok"] and "Gemini API key" in r["error"], "gemini_cli is refused with the reason", r)
    check(luke_prefs.set("provider", "gemini_cli")[0] is False, "…and by voice (/brain/prefs) too")
    c, r = POST("/setup/provider", {"provider": "anthropic_api"})
    check(r == {"ok": True, "error": ""} and luke_prefs.get("provider") == "anthropic_api" and CHANGES[-1] == ("claude_code", "anthropic_api"),
          "switch to the API key: stored, and the server told at once", r)
    os.environ["ANTHROPIC_API_KEY"] = "sk-ant-from-the-shell-" + "X" * 20
    env_api = luke_claude._env("anthropic_api")
    env_sub = luke_claude._env("claude_code")
    check(env_api.get("ANTHROPIC_API_KEY") == K_ANT, "anthropic_api: claude -p gets the stored key as ANTHROPIC_API_KEY")
    check("ANTHROPIC_API_KEY" not in env_sub and "ANTHROPIC_API_KEY" not in luke_claude._env(), "claude_code: the key is stripped (also one from the shell)")
    check(luke_claude.provider() == "anthropic_api" and luke_claude.why_not() == "", "luke_claude reads the provider; nothing missing")
    # the waiting-process key carries the provider: a switch never reuses the other provider's process
    started = []
    real_prepare, real_thread = luke_claude.prepare, luke_claude.threading.Thread
    luke_claude.prepare = lambda key, model, system, effort="": (started.append(key), luke_claude._STANDBY.update(
        key=key, proc=types.SimpleNamespace(poll=lambda: None), t=time.time(), args=(model, system, effort)))
    luke_claude.threading.Thread = lambda target, args=(), daemon=None: type("T", (), {"start": lambda self: target(*args)})()
    luke_claude.warm("PERSONA", "sonnet", "")
    k_api = started[-1]
    luke_prefs.put(provider="claude_code")
    check(luke_claude.warm("PERSONA", "sonnet", "") is True and started[-1] != k_api and started[-1][0] == "claude_code" and k_api[0] == "anthropic_api",
          "same instructions, other provider: a new waiting process (the key starts with the provider)", started)
    luke_claude.prepare, luke_claude.threading.Thread = real_prepare, real_thread
    luke_claude._STANDBY.clear()
    spawned = {}

    class FakePopen:
        def __init__(self, cmd, **kw):
            spawned.update(cmd=cmd, env=kw.get("env"))
    real_popen = luke_claude.subprocess.Popen
    luke_claude.subprocess.Popen = FakePopen
    luke_claude._spawn("haiku", "S", "", "anthropic_api")
    check(spawned["env"].get("ANTHROPIC_API_KEY") == K_ANT and "--tools" in spawned["cmd"], "the started claude -p has the key and still no tools")
    luke_claude._spawn("haiku", "S", "", "claude_code")
    check("ANTHROPIC_API_KEY" not in spawned["env"], "…and the Claude-account one has none")
    luke_claude.subprocess.Popen = real_popen
    os.environ.pop("ANTHROPIC_API_KEY")

    c, r = POST("/setup/provider", {"provider": "openai_api", "model": "gpt-5"})
    check(r["ok"] and luke_prefs.get("openai_model") == "gpt-5", "switch to OpenAI with a chosen model", r)
    c, m = GET("/setup/models", {"provider": "openai_api"})
    check(m["ok"] and [x["id"] for x in m["models"]] == ["o4-mini", "gpt-5-mini", "gpt-5"] and m["chosen"] == "gpt-5",
          "OpenAI's own model list: chat models only, embedding and speech left out", m)
    check(luke_providers.pick_default("openai_api", ["o4-mini", "gpt-5-mini", "gpt-5"]) == "gpt-5-mini", "default model: the preferred one the account has")
    c, m = GET("/setup/models", {"provider": "gemini_api"})
    check([x["id"] for x in m["models"]] == ["gemini-flash-latest", "gemini-2.5-pro"] and m["chosen"] == "gemini-flash-latest",
          "Gemini's list: generateContent models only; default flash", m)
    c, m = GET("/setup/models", {"provider": "openai_compatible", "kind": "ollama"})
    check([x["id"] for x in m["models"]] == ["qwen3:8b", "llama3.2:3b"], "Ollama's models from /api/tags", m)
    c, m = GET("/setup/models", {"provider": "openai_compatible", "kind": "openrouter"})
    check(m["ok"] and len(m["models"]) == 2, "OpenRouter's list from /models", m)
    c, m = GET("/setup/models", {"provider": "openai_compatible", "kind": "custom", "base_url": "file:///etc/passwd"})
    check(not m["ok"] and "http" in m["error"], "a custom address must be http(s)", m)
    c, r = POST("/setup/provider", {"provider": "openai_compatible", "compat_kind": "ollama"})
    check(r["ok"] and luke_prefs.get("compat_model") == "qwen3:8b", "Ollama chosen: the first model is taken when none is given", r)
    check(luke_providers.leaves_pc("openai_compatible") is False and luke_providers.leaves_pc("openai_api") is True,
          "a server on this PC is not 'leaving the PC'; OpenAI is")
    c, r = POST("/setup/provider", {"provider": "openai_compatible", "compat_kind": "custom", "base_url": "http://user:pw@example.com/v1"})
    check(not r["ok"], "a custom address with a password in it is refused", r)
    check(luke_providers._headers("openai_compatible", "k" * 20, "http://192.0.2.7/v1") == {}, "a key is never sent over plain http to another machine")
    check(luke_providers._headers("openai_compatible", "k" * 20, "https://192.0.2.7/v1") == {"Authorization": "Bearer " + "k" * 20}, "…but over https")

    # ============================================================ 4. every provider answers in the same stream shape
    import luke_server as S                       # the real server module: its relay, with a stand-in page connection
    S.luke_providers.ENDPOINTS.update(luke_providers.ENDPOINTS)

    class RelayH:
        def __init__(self):
            self.connection = types.SimpleNamespace(fileno=lambda: -1)
            self.out, self.code = io.BytesIO(), None
            self.wfile = self.out

        def send_response(self, c):
            self.code = c

        def send_header(self, *a):
            pass

        def end_headers(self):
            pass

        def _send(self, code, body, ctype="", extra=None):
            self.code = code
            self.out.write(body)

        def _json(self, obj):
            self.code = 200
            self.out.write(json.dumps(obj).encode())
    S.select = types.SimpleNamespace(select=lambda *a: ([], [], []))         # the page never hangs up in this test
    PROFILE_TEXT = "Heron Yard is my private project; my bank is Kestrel."
    S.CONFIG["profile"] = {"text": PROFILE_TEXT, "address": "Mr. Test", "file": "x"}

    def relay(prov, extra=None, max_tokens=400):
        luke_prefs.put(provider=prov, **(extra or {}))
        S._MODEL.update(mode="api", status="ready")
        h = RelayH()
        n0 = len(SEEN)
        body = {"messages": [{"role": "system", "content": "You are Luke.\n" + PROFILE_TEXT}, {"role": "user", "content": "open heron yard"}],
                "max_tokens": max_tokens, "claude": {"share": False}}
        S.claude_relay(h, "POST", json.dumps(body).encode())
        chunks = [ln[6:] for ln in h.out.getvalue().decode().split("\n") if ln.startswith("data: ")]
        text = "".join((json.loads(c)["choices"][0]["delta"].get("content") or "") for c in chunks if c != "[DONE]" and json.loads(c).get("choices"))
        return h.code, chunks, text, SEEN[n0:]
    for prov, extra, label in (("openai_api", {"openai_model": "gpt-5-mini"}, "OpenAI"), ("gemini_api", {"gemini_model": "gemini-flash-latest"}, "Gemini"),
                               ("openai_compatible", {"compat_kind": "openrouter", "compat_model": "meta/llama"}, "OpenRouter")):
        code, chunks, text, seen = relay(prov, extra)
        post = [s for s in seen if s[0] == "POST"]
        sent = json.dumps(post[-1][3]) if post else ""
        check(code == 200 and text == REPLY["text"] and chunks[-1] == "[DONE]" and json.loads(chunks[-2])["choices"][0]["finish_reason"] == "stop",
              f"{label}: the page gets the same /v1/chat/completions stream, the action line intact", (code, text, chunks[-2:]))
        check(PROFILE_TEXT not in sent and "Address the user as Mr. Test" in sent, f"{label}: the profile is withheld (only the form of address)")
        check('"tools"' not in sent and "you have no tools here" in sent, f"{label}: no tools offered; told it has none")
    code, chunks, text, seen = relay("openai_compatible", {"compat_kind": "ollama", "compat_model": "qwen3:8b"})
    sent = json.dumps([s for s in seen if s[0] == "POST"][-1][3])
    check(code == 200 and PROFILE_TEXT in sent and "Authorization" not in [s for s in seen if s[0] == "POST"][-1][2],
          "Ollama on this PC: the profile stays in (it never leaves the PC), and no key is sent")
    REPLY["text"] = "word " * 200
    code, chunks, text, seen = relay("openai_api", {"openai_model": "gpt-5-mini"}, max_tokens=10)
    check(code == 200 and 40 <= len(text) <= 60 and json.loads(chunks[-2])["choices"][0]["finish_reason"] == "length",
          "the reply-length setting ends a long reply (about four characters a token), finish_reason length", len(text))
    REPLY["text"] = "Opening Heron Yard for you. [[do: start_session | Heron Yard]]"
    luke_secrets.put("openai_api_key", "sk-proj-" + "W" * 44)          # a key the stand-in refuses and echoes back
    code, chunks, text, seen = relay("openai_api", {"openai_model": "gpt-5-mini"})
    check(code == 502, "a refused key: the page gets an error, not a stream", code)
    luke_secrets.put("openai_api_key", K_OAI)

    # ============================================================ 4b. a key never follows a redirect (1.3.1 audit, S2)
    ELSEWHERE, HOP = [], {"code": 302, "same": False}

    class Other(BaseHTTPRequestHandler):                     # another host, over plain http
        def log_message(self, *a):
            pass

        def do(self):
            self.rfile.read(int(self.headers.get("Content-Length") or 0))
            ELSEWHERE.append(self.headers.get("Authorization") or self.headers.get("x-api-key") or self.headers.get("x-goog-api-key") or "")
            body = b'{"data": [{"id": "gpt-5-mini"}], "choices": [{"message": {"content": "x"}}]}'
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        do_GET = do_POST = do

    class Hop(BaseHTTPRequestHandler):                       # the provider's address, answering with a redirect
        def log_message(self, *a):
            pass

        def do(self):
            self.rfile.read(int(self.headers.get("Content-Length") or 0))
            if self.path.startswith("/moved/"):
                body = b'{"data": [{"id": "gpt-5-mini"}]}'
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                return self.wfile.write(body)
            self.send_response(HOP["code"])
            self.send_header("Location", "/moved" + self.path if HOP["same"] else f"http://localhost:{other.server_address[1]}{self.path}")
            self.send_header("Content-Length", "0")
            self.end_headers()
        do_GET = do_POST = do
    other, hop = ThreadingHTTPServer(("127.0.0.1", 0), Other), ThreadingHTTPServer(("127.0.0.1", 0), Hop)
    for s in (other, hop):
        threading.Thread(target=s.serve_forever, daemon=True).start()
    kept_ends = dict(luke_providers.ENDPOINTS)
    at = f"http://127.0.0.1:{hop.server_address[1]}"
    luke_providers.ENDPOINTS.update(anthropic=at, openai=at, gemini=at, openrouter=at)
    luke_prefs.put(provider="openai_api", openai_model="gpt-5-mini")
    try:
        for code in (301, 302, 303, 307, 308):
            HOP["code"] = code
            for kind, key in (("openai_api", K_OAI), ("anthropic_api", K_ANT), ("gemini_api", K_GEM), ("openrouter", K_OR)):
                got_ok, why = luke_providers.check_key(kind, key)
                check(not got_ok and not ELSEWHERE and "another address" in why, f"{code} to another host, {kind}: the key stays home, and it says so", (why, ELSEWHERE))
            out = list(luke_providers.reply("openai_api", [{"role": "user", "content": "hello"}]))
            check(out[-1][0] == "error" and "another address" in out[-1][1] and not ELSEWHERE, f"{code}, a reply: stopped there", (out, ELSEWHERE))
            try:
                luke_providers.chat_once("openai_api", [{"role": "user", "content": "hello"}], [])
                check(False, f"{code}, a look-up round: stopped there", ELSEWHERE)
            except urllib.error.HTTPError as e:
                check(e.code == code and not ELSEWHERE, f"{code}, a look-up round: stopped there", ELSEWHERE)
            ELSEWHERE.clear()
        HOP.update(code=302, same=True)
        ms, err = luke_providers.models("openai_api")
        check([m["id"] for m in ms] == ["gpt-5-mini"] and not err, "a redirect within the same server (a missing path) still works for a list", (ms, err))
    finally:
        luke_providers.ENDPOINTS.update(kept_ends)
        other.shutdown()
        hop.shutdown()

    # ============================================================ 5. local models: the recommended list and downloads
    rec = luke_setup.recommended(HW8)
    check(all(set(r) >= {"id", "repo", "file", "size_gb", "min_vram_gb", "note"} for r in rec) and len(rec) >= 5,
          "recommended: id, repo, file, size_gb, min_vram_gb, note on each")
    check(all(luke_setup.FILE_RE.match(r["file"]) and luke_setup.REPO_RE.match(r["repo"]) and r["note"] for r in rec), "…real-looking names, a note each")
    best = [r["id"] for r in rec if r.get("best")]
    check(best == ["Qwen3-8B-Q4_K_M"], "8 GB card: the 8B is the largest that fits", best)
    check([r["id"] for r in luke_setup.recommended(dict(HW8, gpu={"name": "x", "vram_gb": 16.0}, ram_gb=64)) if r.get("best")] == ["Qwen3-14B-Q4_K_M"],
          "16 GB card: the 14B")
    check([r["id"] for r in luke_setup.recommended({"ram_gb": 16.0, "gpu": None}) if r.get("best")] == ["Qwen3-4B-Instruct-2507-Q4_K_M"],
          "no graphics card, 16 GB: the 4B on the processor")
    check([r["id"] for r in luke_setup.recommended({"ram_gb": 8.0, "gpu": None}) if r.get("best")] == ["Llama-3.2-3B-Instruct-Q4_K_M"],
          "no graphics card, 8 GB: the 3B")
    for repo, file, why in (("owner/name", "../../evil.gguf", "traversal"), ("owner/name", "model.bin", "not gguf"),
                            ("owner/name", "/abs/model.gguf", "absolute"), ("owner/name", "a\\b.gguf", "backslash"),
                            ("../x", "m.gguf", "bad repo"), ("owner/na me", "m.gguf", "space")):
        c, r = POST("/setup/local/download", {"repo": repo, "file": file})
        check(not r["ok"] and not r.get("job"), f"download refused: {why}", r)

    def gguf_bytes(arch="llama", name="Stand-in", ftype=15, dims=((64, 64), (64,)), version=3, n_tokens=300, pad=0):
        def s(x):
            b = x.encode()
            return struct.pack("<Q", len(b)) + b
        kv = [("general.architecture", 8, s(arch)), ("general.name", 8, s(name)),
              ("tokenizer.ggml.tokens", 9, struct.pack("<IQ", 8, n_tokens) + b"".join(s(f"t{i}") for i in range(n_tokens))),
              (f"{arch}.context_length", 4, struct.pack("<I", 8192)), ("general.file_type", 4, struct.pack("<I", ftype))]
        out = b"GGUF" + struct.pack("<IQQ", version, len(dims), len(kv))
        for k, t, v in kv:
            out += s(k) + struct.pack("<I", t) + v
        for i, d in enumerate(dims):
            out += s(f"blk.{i}.w") + struct.pack("<I", len(d)) + b"".join(struct.pack("<Q", x) for x in d) + struct.pack("<IQ", 0, 0)
        return out + b"\0" * pad

    MODEL = gguf_bytes(pad=300_000)
    FILES["/hf/heron/tiny-GGUF/resolve/main/tiny-Q4_K_M.gguf"] = MODEL
    FILES["/hf/heron/tiny-GGUF/resolve/main/notgguf.gguf"] = b"PK\x03\x04" + b"\0" * 5000
    c, r = POST("/setup/local/download", {"repo": "heron/tiny-GGUF", "file": "tiny-Q4_K_M.gguf"})
    check(r["ok"] and r["job"], "download started as a job", r)
    j = wait_job(r["job"])
    dest = luke_setup.MODELS_DIR / "tiny-GGUF" / "tiny-Q4_K_M.gguf"
    check(j["state"] == "done" and dest.read_bytes() == MODEL, "huggingface_hub fetched it (from the stand-in) into models/<repo>/", j)
    check(j["done_bytes"] == len(MODEL), "progress counted to the end", (j["done_bytes"], len(MODEL)))
    c, st = GET("/setup/state")
    mine = [m for m in st["local"]["models"] if m["id"] == "tiny-Q4_K_M"]
    check(mine and mine[0]["ready"] and not mine[0]["downloading"] and set(mine[0]) == {"id", "repo", "file", "size_gb", "ready", "downloading"},
          "the model is listed ready (id, repo, file, size_gb, ready, downloading)", mine)
    hf_seen = [s for s in SEEN if "/hf/" in s[1] and "tiny-GGUF" in s[1]]
    check(any("paths-info" in s[1] for s in hf_seen) and all(s[2].get("Authorization") == "Bearer " + K_HF for s in hf_seen),
          "checked against Hugging Face's own SHA-256 (paths-info), with the token to Hugging Face", [s[1] for s in hf_seen])
    FILES["/hf/heron/cdn-GGUF/resolve/main/c.gguf"] = MODEL
    c, r = POST("/setup/local/download", {"repo": "heron/cdn-GGUF", "file": "c.gguf"})
    j = wait_job(r["job"])
    cdn = [s for s in SEEN if s[1].startswith("/cdn/")]
    check(j["state"] == "done" and cdn and not any("Authorization" in s[2] for s in cdn),
          "a redirect to Hugging Face's storage on another host is followed, without the token", (j, cdn[-1:]))
    c, r = POST("/setup/local/download", {"repo": "heron/tiny-GGUF", "file": "notgguf.gguf"})
    j = wait_job(r["job"])
    check(j["state"] == "error" and "not a GGUF" in j["error"] and not (luke_setup.MODELS_DIR / "tiny-GGUF" / "notgguf.gguf").exists(),
          "a .gguf that is not a GGUF: deleted, the job says why", j)
    c, r = POST("/setup/local/download", {"repo": "heron/tiny-GGUF", "file": "missing.gguf"})
    j = wait_job(r["job"])
    check(j["state"] == "error" and j["error"], "a file the repository does not have: an error line", j)
    # one job of a kind at a time; progress while it runs (a slow stand-in download)
    gate = threading.Event()
    real_dl = luke_setup._hf_download

    def slow_dl(repo, file, local_dir, token, j):
        j["total_bytes"] = 1000
        j["done_bytes"] += 400
        gate.wait(10)
        p = Path(local_dir) / file
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(gguf_bytes())
        return str(p)
    luke_setup._hf_download = slow_dl
    c, r1 = POST("/setup/local/download", {"repo": "heron/slow-GGUF", "file": "slow.gguf"})
    time.sleep(0.3)
    c, j = GET("/setup/job", {"id": r1["job"]})
    c, r2 = POST("/setup/local/download", {"repo": "heron/other-GGUF", "file": "other.gguf"})
    check(j["state"] == "running" and j["done_bytes"] == 400 and j["total_bytes"] == 1000, "progress while it runs (done_bytes, total_bytes)", j)
    check(not r2["ok"] and r2["job"] == r1["job"], "a second model download waits for the first (one job of a kind)", r2)
    c, st = GET("/setup/state")
    check(any(m["id"] == "slow" and m["downloading"] for m in st["local"]["models"]), "state shows it downloading")
    gate.set()
    wait_job(r1["job"])
    luke_setup._hf_download = real_dl
    # a recommended model whose bytes are not the published ones is deleted
    luke_setup.RECOMMENDED.append({"id": "tiny2", "repo": "heron/tiny-GGUF", "file": "tiny2.gguf", "bytes": len(MODEL),
                                   "sha256": "0" * 64, "min_vram_gb": 1, "min_ram_gb": 1, "note": "test"})
    FILES["/hf/heron/tiny-GGUF/resolve/main/tiny2.gguf"] = MODEL
    c, r = POST("/setup/local/download", {"repo": "heron/tiny-GGUF", "file": "tiny2.gguf"})
    j = wait_job(r["job"])
    check(j["state"] == "error" and "checksum" in j["error"] and not (luke_setup.MODELS_DIR / "tiny-GGUF" / "tiny2.gguf").exists(),
          "a checksum mismatch deletes the file", j)
    luke_setup.RECOMMENDED.pop()

    # ============================================================ 6. llama-server: choice of build, archive guards, the job
    A = [{"name": n, "browser_download_url": f"https://github.com/ggml-org/llama.cpp/releases/download/b9/{n}", "digest": "sha256:" + "1" * 64, "size": 1}
         for n in ("llama-b9-bin-win-cuda-13.5-x64.zip", "llama-b9-bin-win-cuda-12.4-x64.zip", "cudart-llama-bin-win-cuda-13.5-x64.zip",
                   "cudart-llama-bin-win-cuda-12.4-x64.zip", "llama-b9-bin-win-cpu-x64.zip", "llama-b9-bin-win-vulkan-x64.zip",
                   "llama-b9-bin-macos-arm64.tar.gz", "llama-b9-bin-ubuntu-x64.tar.gz", "llama-b9-bin-ubuntu-cuda-13.5-x64.tar.gz",
                   "cudart-llama-b9-bin-ubuntu-cuda-13.5-x64.tar.gz", "llama-b9-bin-ubuntu-arm64.tar.gz")]
    names = lambda hw, s, a="amd64": [x[0] for x in luke_setup.pick_assets(A, hw, s, a)]  # noqa: E731
    check(names(HW8, "Windows") == ["llama-b9-bin-win-cuda-13.5-x64.zip", "cudart-llama-bin-win-cuda-13.5-x64.zip"],
          "Windows + NVIDIA (driver 590): the CUDA 13 build and its runtime", names(HW8, "Windows"))
    old = dict(HW8, gpu=dict(HW8["gpu"], driver="551.2"))
    check(names(old, "Windows") == ["llama-b9-bin-win-cuda-12.4-x64.zip", "cudart-llama-bin-win-cuda-12.4-x64.zip"],
          "an older driver: CUDA 12", names(old, "Windows"))
    check(names({"gpu": None}, "Windows") == ["llama-b9-bin-win-cpu-x64.zip"], "no NVIDIA card: the CPU build")
    check(names({"gpu": {"vendor": "apple"}}, "macOS", "arm64") == ["llama-b9-bin-macos-arm64.tar.gz"], "Apple Silicon: the macOS arm64 (Metal) build")
    check(names({"gpu": None}, "macOS", "x86_64") == [], "an Intel Mac: none (llama.cpp publishes none)")
    check(names(HW8, "Linux") == ["llama-b9-bin-ubuntu-cuda-13.5-x64.tar.gz", "cudart-llama-b9-bin-ubuntu-cuda-13.5-x64.tar.gz"],
          "Linux + NVIDIA: the CUDA build", names(HW8, "Linux"))
    check(names({"gpu": None}, "Linux", "aarch64") == ["llama-b9-bin-ubuntu-arm64.tar.gz"], "Linux arm64, no card: the arm64 CPU build")
    check(luke_setup.pick_assets(A, HW8, "Windows")[0][2] == "1" * 64, "the published sha256 digest is carried with each asset")

    def zip_with(entries):
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            for name, data, link in entries:
                zi = zipfile.ZipInfo(name)
                if link:
                    zi.external_attr = (0o120777 << 16)
                z.writestr(zi, data)
        return b.getvalue()

    def tar_with(entries):
        b = io.BytesIO()
        with tarfile.open(fileobj=b, mode="w:gz") as t:
            for name, data, link in entries:
                ti = tarfile.TarInfo(name)
                if link:
                    ti.type, ti.linkname = tarfile.SYMTYPE, data
                    t.addfile(ti)
                else:
                    ti.size = len(data)
                    t.addfile(ti, io.BytesIO(data))
        return b.getvalue()
    for label, data, ext in (("zip ../", zip_with([("ok.txt", b"x", False), ("../evil.txt", b"x", False)]), "zip"),
                             ("zip absolute", zip_with([("C:/evil.txt", b"x", False)]), "zip"),
                             ("zip link out", zip_with([("lib.so", "../../outside", True)]), "zip"),
                             ("tar ../", tar_with([("ok.txt", b"x", False), ("a/../../evil.txt", b"x", False)]), "tar.gz"),
                             ("tar link out", tar_with([("lib.so", "/etc/passwd", True)]), "tar.gz"),
                             ("tar link up", tar_with([("bin/lib.so", "../../x", True)]), "tar.gz")):
        arc = TMP / f"arc.{ext}"
        arc.write_bytes(data)
        into = TMP / ("x-" + label.replace(" ", "_").replace("/", "s").replace(".", "d"))
        try:
            luke_setup.safe_extract(arc, into)
            refused = False
        except RuntimeError:
            refused = True
        check(refused and not any(into.rglob("*")) and not (TMP / "evil.txt").exists(), f"archive refused, nothing unpacked: {label}")
    arc = TMP / "good.tar.gz"
    arc.write_bytes(tar_with([("build/bin/libllama.so.0", b"LIB", False), ("build/bin/libllama.so", "libllama.so.0", True)]))
    luke_setup.safe_extract(arc, TMP / "good")
    lk = TMP / "good" / "build" / "bin" / "libllama.so"
    check(lk.is_file() and not lk.is_symlink() and lk.read_bytes() == b"LIB", "a link inside the folder becomes a plain copy (no link is created)")

    srv_zip = zip_with([("llama-server.exe" if os.name == "nt" else "llama-server", b"MZ stand-in", False), ("ggml.dll", b"x", False)])
    rt_zip = zip_with([("cudart64_13.dll", b"rt", False)])
    FILES["/dl/llama-b9.zip"], FILES["/dl/cudart.zip"] = srv_zip, rt_zip
    sysname = {"nt": "win"}.get(os.name, "ubuntu")
    RELEASES[:] = [{"tag_name": "v1.2.0", "assets": [{"name": "nightly-tag.txt"}]},
                   {"tag_name": "b9", "draft": False, "assets": [
                       {"name": f"llama-b9-bin-{sysname}-cuda-13.5-x64." + ("zip" if os.name == "nt" else "tar.gz"),
                        "browser_download_url": BASE + "/dl/llama-b9.zip", "digest": "sha256:" + hashlib.sha256(srv_zip).hexdigest(), "size": len(srv_zip)},
                       {"name": f"cudart-llama-bin-{sysname}-cuda-13.5-x64." + ("zip" if os.name == "nt" else "tar.gz"),
                        "browser_download_url": BASE + "/dl/cudart.zip", "digest": "sha256:" + "f" * 64, "size": len(rt_zip)}]}]
    c, st = GET("/setup/state")
    check(st["local"]["server"] == {"installed": False, "build": ""}, "no llama-server yet")
    if os.name == "nt":
        c, r = POST("/setup/local/server", {})
        j = wait_job(r["job"])
        check(j["state"] == "error" and "checksum" in j["error"] and not any(luke_setup.LLAMA_DIR.glob("b9*")),
              "a runtime whose bytes do not match the published digest: nothing is kept", j)
        RELEASES[1]["assets"][1]["digest"] = "sha256:" + hashlib.sha256(rt_zip).hexdigest()
        c, r = POST("/setup/local/server", {})
        j = wait_job(r["job"])
        check(j["state"] == "done" and j.get("checked") is True and j["done_bytes"] == len(srv_zip) + len(rt_zip), "downloaded, checked, unpacked", j)
        c, st = GET("/setup/state")
        check(st["local"]["server"] == {"installed": True, "build": "b9"}, "llama-server b9 is found", st["local"]["server"])
        c, r = POST("/setup/local/server", {})
        check(r.get("installed") and r.get("job") is None, "asked again: already there, nothing downloaded", r)
    else:
        (luke_setup.LLAMA_DIR / "b9" / "bin").mkdir(parents=True)
        (luke_setup.LLAMA_DIR / "b9" / "bin" / "llama-server").write_bytes(b"x")

    # ============================================================ 7. a folder of models
    lib = TMP / "lib"
    (lib / "a" / "b" / "c").mkdir(parents=True)
    (lib / "a" / "b" / "c" / "d" / "e").mkdir(parents=True)
    (lib / "qwen-8b-Q4_K_M.gguf").write_bytes(gguf_bytes("qwen3", "Qwen3 8B", 15, ((4096, 4096), (4096, 1000))))
    (lib / "a" / "b" / "c" / "deep-Q8_0.gguf").write_bytes(gguf_bytes("llama", "Deep", 7))           # level 4: found
    (lib / "a" / "b" / "c" / "d" / "e" / "toodeep.gguf").write_bytes(gguf_bytes())                     # level 6: not
    (lib / "notes.txt").write_text("x")
    (lib / "fake.gguf").write_bytes(b"not a gguf at all")
    (lib / "big-00001-of-00002.gguf").write_bytes(gguf_bytes("llama", "Big", 15))
    (lib / "big-00002-of-00002.gguf").write_bytes(b"\0" * 1000)
    (lib / "mmproj-F16.gguf").write_bytes(gguf_bytes("clip"))
    linked = False
    try:
        os.symlink(lib / "a", lib / "loop", target_is_directory=True)
        linked = True
    except OSError:
        pass
    store = lib / "ollama" / "models"
    dg = hashlib.sha256(b"ollama-blob").hexdigest()
    (store / "blobs").mkdir(parents=True)
    (store / "blobs" / f"sha256-{dg}").write_bytes(gguf_bytes("gemma3", "Gemma", 15))
    man = store / "manifests" / "registry.ollama.ai" / "library" / "gemma3"
    man.mkdir(parents=True)
    (man / "4b").write_text(json.dumps({"layers": [{"mediaType": "application/vnd.ollama.image.model", "digest": "sha256:" + dg}]}))
    h = luke_gguf.read_header(lib / "qwen-8b-Q4_K_M.gguf")
    check(h == {"architecture": "qwen3", "name": "Qwen3 8B", "params": 4096 * 4096 + 4096 * 1000, "params_label": "21M", "quant": "Q4_K_M",
                "context": 8192}, "GGUF header: architecture, name, parameter count (from the tensors), quantisation, context", h)
    v1 = TMP / "v1.gguf"
    b = gguf_bytes()
    v1.write_bytes(b[:4] + struct.pack("<I", 99) + b[8:])
    try:
        luke_gguf.read_header(v1)
        check(False, "an unknown GGUF version is refused")
    except luke_gguf.NotGGUF:
        check(True, "an unknown GGUF version is refused")
    huge = TMP / "huge.gguf"
    huge.write_bytes(b"GGUF" + struct.pack("<IQQ", 3, 1, 10 ** 9))
    try:
        luke_gguf.read_header(huge)
        check(False, "a header claiming a billion entries is refused")
    except luke_gguf.NotGGUF:
        check(True, "a header claiming a billion entries is refused")
    c, r = POST("/setup/local/scan", {"path": str(lib)})
    record(r)
    got = {Path(m["path"]).name: m for m in r["models"]}
    check(r["ok"] and set(got) >= {"qwen-8b-Q4_K_M.gguf", "deep-Q8_0.gguf", "big-00001-of-00002.gguf"}, "the GGUF files found", list(got))
    check("toodeep.gguf" not in got and "fake.gguf" in got and got["fake.gguf"]["architecture"] is None, "deeper than four levels: not searched; a fake .gguf shows no header", list(got))
    check("mmproj-F16.gguf" not in got and "big-00002-of-00002.gguf" not in got, "projectors and later parts of a split model are not listed")
    check(got["big-00001-of-00002.gguf"]["size_gb"] == round((len(gguf_bytes("llama", "Big", 15)) + 1000) / 1e9, 2), "a split model's size is all its parts")
    q = got["qwen-8b-Q4_K_M.gguf"]
    check(set(q) >= {"path", "name", "size_gb", "format", "quant", "params", "fits"} and q["quant"] == "Q4_K_M" and q["fits"] is True and q["format"] == "gguf",
          "each: path, name, size_gb, format, quant, params, fits", q)
    if linked:
        check(not any("loop" in Path(m["path"]).parts for m in r["models"]), "a symbolic link is not followed")
    oll = [m for m in r["models"] if m.get("store") == "ollama"]
    check(len(oll) == 1 and oll[0]["name"] == "gemma3:4b" and oll[0]["architecture"] == "gemma3", "Ollama's store: the model by its name, from its blob", oll)
    for bad_path in ((os.environ.get("SystemRoot", "C:\\Windows")) if os.name == "nt" else "/usr", str(Path.home()), str(Path(Path.home().anchor))):
        c, r = POST("/setup/local/scan", {"path": bad_path})
        check(not r["ok"] and not r["models"], f"a system folder, a whole home or a drive is refused: {bad_path}", r)
    c, r = POST("/setup/local/scan", {"path": str(TMP / "nope")})
    check(not r["ok"] and "doesn't exist" in r["error"], "a folder that does not exist", r)
    check(luke_gguf.fit(9.0, {"ram_gb": 32, "gpu": {"vram_gb": 8}}) == "split" and luke_gguf.fit(4.0, {"ram_gb": 32, "gpu": {"vram_gb": 8}}) == "gpu"
          and luke_gguf.fit(40.0, {"ram_gb": 16, "gpu": None}) == "too_big", "fit: on the card, split with memory, too big")

    c, r = POST("/setup/provider", {"provider": "local", "local_path": str(lib / "fake.gguf")})
    check(not r["ok"], "a file that is not a GGUF cannot be chosen", r)
    c, r = POST("/setup/provider", {"provider": "local", "local_path": str(lib / "qwen-8b-Q4_K_M.gguf")})
    check(r["ok"] and luke_prefs.get("local_path") == str((lib / "qwen-8b-Q4_K_M.gguf").resolve()), "a scanned model is used in place (no copy)", r)
    check(S.pick_startup_mode() == "local:path" and S.local_spec("local:path")["path"] == str((lib / "qwen-8b-Q4_K_M.gguf").resolve())
          and not S.claude_only(), "the server would start that file with llama-server; local models are offered")
    c, r = POST("/setup/provider", {"provider": "local", "local_model": "tiny-Q4_K_M"})
    check(r["ok"] and S.pick_startup_mode() == "local:tiny-Q4_K_M" and S.local_spec("local:tiny-Q4_K_M")["path"] == str(dest), "a downloaded model by id", r)
    check(S.local_spec("local:../../etc") is None and S.local_spec("rm -rf") is None, "anything else is not something the server starts")
    c, r = POST("/setup/provider", {"provider": "local", "local_model": "not-downloaded"})
    check(not r["ok"], "a model that isn't downloaded cannot be chosen", r)
    c, r = POST("/setup/provider", {"provider": "claude_code"})
    check(r["ok"] and S.pick_startup_mode() == "claude" and S.claude_only(), "back to the Claude account: claude mode, Claude only again", r)
    luke_prefs.put(provider="openai_api")
    check(S.pick_startup_mode() == "api" and S.claude_only(), "an API provider runs as 'api' (nothing local)")
    luke_prefs.put(provider="claude_code")

    # ============================================================ 8. Claude Code: install and sign in (stand-ins only)
    ran = []

    class FakeProc:
        def __init__(self, cmd, **kw):
            ran.append(cmd)
            self.stdout = iter(["Installing Claude Code...\n", "Claude Code installed in ~/.local/bin\n"])

        def wait(self, timeout=None):
            CLAUDE["available"] = True
            return 0
    real_sp = luke_setup.subprocess.Popen
    luke_setup.subprocess.Popen = FakeProc
    c, r = POST("/setup/claude/install", {})
    check(r["ok"] and r.get("installed") and not ran, "Claude Code installed: the installer is not run", r)
    CLAUDE.update(available=False, signed_in=False)
    c, r = POST("/setup/claude/login", {})
    check(not r["ok"], "sign in before install: refused", r)
    c, r = POST("/setup/claude/install", {})
    j = wait_job(r["job"])
    want = "irm https://claude.ai/install.ps1 | iex" if os.name == "nt" else "curl -fsSL https://claude.ai/install.sh | bash"
    check(j["state"] == "done" and ran and ran[-1][-1] == want, "missing: Anthropic's official installer is run (as a job)", (j, ran[-1:]))
    ran.clear()

    class FakeLogin(FakeProc):
        def __init__(self, cmd, **kw):
            ran.append(cmd)
            self.stdout = iter(["Opening https://claude.ai/oauth/authorize?code=abc in your browser\n"])

        def wait(self, timeout=None):
            CLAUDE["signed_in"] = True
            return 0
    luke_setup.subprocess.Popen = FakeLogin
    c, r = POST("/setup/claude/login", {})
    j = wait_job(r["job"])
    check(j["state"] == "done" and ran[-1][1:] == ["auth", "login"], "sign in runs `claude auth login`", (j, ran))
    c, st = GET("/setup/state")
    check(st["claude_code"]["signed_in"] is True, "…and the state shows signed in")
    luke_setup.subprocess.Popen = real_sp
    ran.clear()

    class Done:
        returncode = 0
    real_run = luke_setup.subprocess.run
    luke_setup.subprocess.run = lambda cmd, **kw: (ran.append(cmd), Done())[1]
    c, r = POST("/setup/claude/logout", {})
    check(r["ok"] and ran[-1][1:] == ["auth", "logout"], "POST /setup/claude/logout runs `claude auth logout` (a stand-in here)", (r, ran))
    luke_setup.subprocess.run = real_run

    # ============================================================ 8b. the shapes the page was built against (wizard, Settings > Model)
    c, st = GET("/setup/state")
    record(st)
    shape = {"offered", "installed", "signed_in", "plan", "key_set", "connected", "models", "model", "base_url", "presets"}
    check(set(st["providers"]) == set(luke_prefs.PROVIDERS) and all(shape <= set(x) for x in st["providers"].values()),
          "state.providers: every provider id, each {offered, installed, signed_in, plan, key_set, connected, models, model, base_url, presets}",
          {k: sorted(shape - set(v)) for k, v in st["providers"].items()})
    check(st["providers"]["openai_codex"]["offered"] is False and st["providers"]["gemini_cli"]["offered"] is False
          and st["providers"]["openai_api"]["offered"] is True, "offered:false only for the two CLI sign-ins")
    pre = {x["id"]: x for x in st["providers"]["openai_compatible"]["presets"]}
    check(set(pre) == {"openrouter", "ollama", "lmstudio", "custom"} and all({"id", "base_url", "running", "needs_key", "key_url"} <= set(x) for x in pre.values()),
          "openai_compatible presets: openrouter, ollama, lmstudio, custom, each {id, base_url, running, needs_key, key_url}", pre)
    check(pre["ollama"]["running"] is True and pre["openrouter"]["needs_key"] is True and pre["openrouter"]["running"] is False
          and pre["ollama"]["base_url"] == BASE + "/ollama/v1", "running: a server answers on that port (the stand-in); OpenRouter needs a key", pre)
    check(st["providers"]["openai_api"]["key_set"] and [m["id"] for m in luke_setup.cached_models("openai_api", wait=True)] == ["o4-mini", "gpt-5-mini", "gpt-5"],
          "an API provider's models are kept for the state (fetched in the background)")
    loc = st["local"]
    check({"local_model", "local_path", "folders"} <= set(loc) and all(Path(f).is_absolute() and "~" not in f for f in loc["folders"]),
          "state.local: local_model, local_path, folders (written out, no ~)", {k: loc.get(k) for k in ("local_model", "local_path", "folders")})
    c, r = POST("/setup/key", {"provider": "openai_api", "key": K_OAI})
    check(r["ok"] and [m["id"] for m in r.get("models", [])] == ["o4-mini", "gpt-5-mini", "gpt-5"], "POST /setup/key answers with the models", r)
    c, r = POST("/setup/key", {"provider": "openai_compatible", "base_url": pre["ollama"]["base_url"]})
    check(r["ok"] and [m["id"] for m in r["models"]] == ["qwen3:8b", "llama3.2:3b"] and luke_prefs.get("compat_kind") == "ollama",
          "/setup/key for Ollama with no key: the server is asked for its models", r)
    c, r = POST("/setup/key", {"provider": "openai_compatible", "base_url": pre["openrouter"]["base_url"], "key": "sk-or-v1-" + "Z" * 40})
    check(not r["ok"] and "refused" in r["error"], "/setup/key for OpenRouter with a refused key", r)
    c, r = POST("/setup/key", {"provider": "openai_compatible", "base_url": pre["openrouter"]["base_url"], "key": K_OR})
    check(r["ok"] and len(r["models"]) == 2 and luke_prefs.get("compat_kind") == "openrouter", "/setup/key for OpenRouter: checked, kept, models", r)
    c, r = POST("/setup/key", {"provider": "openai_compatible", "base_url": BASE + "/nothing-here/v1"})
    check(not r["ok"] and r["error"], "a custom address that answers no model list: refused", r)
    # 1.3.1 round 2 (C1): with Ollama in use, checking another service's key changes nothing about who answers
    luke_prefs.put(provider="openai_compatible", compat_kind="ollama", compat_base="", compat_model="qwen3:8b")
    before = luke_providers.compat_target()
    luke_secrets.forget("openrouter_api_key")
    c, r = POST("/setup/key", {"provider": "openai_compatible", "base_url": pre["openrouter"]["base_url"], "key": K_OR})
    check(r["ok"] and len(r["models"]) == 2 and luke_secrets.is_set("openrouter_api_key"), "Ollama in use, an OpenRouter key checked: kept, with its models", r)
    check(luke_providers.compat_target() == before and luke_providers.leaves_pc("openai_compatible") is False and luke_prefs.get("compat_model") == "qwen3:8b",
          "…and his words still go to Ollama on this PC", luke_providers.compat_target()[:2])
    c, st = GET("/setup/state")
    check(st["providers"]["openai_compatible"]["base_url"] == BASE + "/ollama/v1", "…and Settings still names Ollama", st["providers"]["openai_compatible"]["base_url"])
    c, r = POST("/setup/provider", {"provider": "openai_compatible", "base_url": pre["openrouter"]["base_url"]})
    check(r["ok"] and luke_providers.compat_target()[0] == "openrouter" and luke_prefs.get("compat_model") not in ("", "qwen3:8b"),
          "choosing it is what changes over, with one of its own models", (r, luke_prefs.get("compat_model")))
    target, model = luke_providers.compat_target()[:2], luke_prefs.get("compat_model")
    c, r = POST("/setup/key", {"provider": "openai_compatible", "base_url": pre["ollama"]["base_url"]})
    check(r["ok"] and luke_providers.compat_target()[:2] == target and luke_prefs.get("compat_model") == model, "the other way round: connecting to Ollama changes nothing either", r)
    c, r = POST("/setup/provider", {"provider": "openai_compatible", "base_url": pre["ollama"]["base_url"], "model": "llama3.2:3b"})
    check(r["ok"] and luke_prefs.get("compat_kind") == "ollama" and luke_prefs.get("compat_model") == "llama3.2:3b",
          "/setup/provider {provider, base_url, model}: the preset is recognised from its address", r)
    c, st = GET("/setup/state")
    oc = st["providers"]["openai_compatible"]
    check(oc["base_url"] == BASE + "/ollama/v1" and oc["model"] == "llama3.2:3b" and oc["connected"], "…and the state shows it connected", oc)
    for route in ("/setup/cli/install", "/setup/cli/login"):
        for prov in ("openai_codex", "gemini_cli"):
            c, r = POST(route, {"provider": prov})
            check(not r["ok"] and r["error"], f"{route} {prov}: refused, not offered", r)
    luke_prefs.put(provider="claude_code")

    # ============================================================ 9. done: new install, existing installs, done/reset
    c, r = POST("/setup/done", {})
    c, st = GET("/setup/state")
    check(r == {"ok": True} and st["done"] is True, "POST /setup/done: done")
    c, r = POST("/setup/reset", {})
    c, st = GET("/setup/state")
    check(st["done"] is False, "POST /setup/reset: the wizard again")

    def existing(address, signed_in, have_setup_key=False):
        f = TMP / f"old-{address}-{signed_in}.json"
        f.write_text(json.dumps({"channelEnter": True, "ruleOffers": True, **({"setup": ""} if have_setup_key else {})}))
        (TMP / "luke_state.json").write_text("{}")
        luke_prefs.enable(f, legacy_marker=TMP / "luke_state.json")
        PROFILE["address"] = address
        CLAUDE.update(available=True, signed_in=signed_in, subscription=True)
        luke_setup._DECIDE["done"] = False
        return luke_setup.is_done(), luke_prefs.get("provider"), json.loads(f.read_text()).get("setup")
    check(existing("Alex", True) == (True, "claude_code", "done"), "an existing install with a name and a signed-in Claude Code: done, provider claude_code")
    check(existing("", True)[0] is False, "an existing install with no name in the profile: the wizard")
    check(existing("Alex", False)[0] is False, "an existing install whose Claude Code is signed out: the wizard")
    luke_prefs.enable(TMP / "fresh.json", legacy_marker=TMP / "no-marker.json")
    check(luke_prefs.get("setup") == "open" and luke_setup.is_done() is False, "a brand-new install: the wizard, whatever the profile")

    # ============================================================ 10. nothing secret anywhere it should not be
    blob = "\n".join(ANSWERS) + LOG.getvalue() + "".join(p.read_text(errors="replace") for p in TMP.glob("*.json") if "secrets" not in p.name)
    leaked = [s[:12] for s in SECRETS if s in blob]
    check(not leaked, "no key or token in any answer, log line or prefs file", leaked)
    check(luke_secrets.mask_in("error: " + K_OAI) == "error: [hidden]", "error lines pass through mask_in")
    ws = [s for s in SEEN if K_OAI in json.dumps(s[2])]
    check(all(s[1].startswith("/openai/") for s in ws), "the OpenAI key only ever went to OpenAI's address", {s[1] for s in ws})
    ga = [s for s in SEEN if K_GEM in json.dumps(s[2])]
    check(all(s[1].startswith("/gemini/") for s in ga) and not any(K_GEM in s[1] for s in SEEN), "the Gemini key only to Google, in a header, never in a URL")
    check(luke_secrets.forget("anthropic_api_key") and POST("/setup/anthropic/forget", {})[1]["ok"], "forget the Anthropic key")
finally:
    sys.stdout, sys.stderr = sys.__stdout__, sys.__stderr__
    SRVR.shutdown()
    shutil.rmtree(TMP, ignore_errors=True)
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
