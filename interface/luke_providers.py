"""Luke's brain from another maker (2026-12-18, docs/setup-contract.md "More providers").

Other models replace Luke's understanding and answers; the sessions he manages stay Claude Code sessions. Every provider
here answers through reply(), which yields exactly what luke_claude.reply() yields — ('text', piece) as it streams,
then ('done', figures) or ('error', sentence) — so luke_server's relay hands the page the same /v1/chat/completions
stream whoever answers. Luke's rules hold for all of them: no tools are offered (the request carries none), the action
lines ([[do: …]]) are plain text the page parses as today, the reply-length setting is enforced here (about four
characters per token, as for Claude), and the profile is always withheld by the relay when the words leave this PC: "Share my profile with
Claude" means Claude only (a model on this PC, such as Ollama or LM Studio on 127.0.0.1, is not "leaving the PC" and
gets the page's messages as they are).

    openai_api         OpenAI's Chat Completions API, streaming; models from GET /v1/models.
    gemini_api         Google's Gemini API (generativelanguage.googleapis.com), streamGenerateContent with alt=sse.
    openai_compatible  /chat/completions against a base URL: OpenRouter (a key), Ollama or LM Studio on this PC (no key),
                       or a custom base URL (an optional key, sent only over https or to this PC).
    openai_codex, gemini_cli   NOT offered: their makers' terms do not clearly allow a consumer plan signed in through
                       their CLI to power another application (interface/README.md, "First-run setup and choosing a
                       model", says why). OFFERED says so and luke_setup refuses them.

Keys come from luke_secrets and go only into the request headers of their own provider; error lines pass through
luke_secrets.mask_in before anyone sees them. A redirect away from the provider's own address is never followed (_open).
ENDPOINTS can be pointed at a stand-in by the tests.
"""
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

import luke_secrets

UA = "LUKE/1"
ENDPOINTS = {
    "anthropic": "https://api.anthropic.com/v1",
    "openai": "https://api.openai.com/v1",
    "gemini": "https://generativelanguage.googleapis.com/v1beta",
    "openrouter": "https://openrouter.ai/api/v1",
    "ollama": "http://127.0.0.1:11434",
    "lmstudio": "http://127.0.0.1:1234/v1",
}
KEY_PAGES = {
    "anthropic_api": "https://console.anthropic.com/settings/keys",
    "openai_api": "https://platform.openai.com/api-keys",
    "gemini_api": "https://aistudio.google.com/apikey",
    "openrouter": "https://openrouter.ai/settings/keys",
}
SECRET_OF = {"anthropic_api": "anthropic_api_key", "openai_api": "openai_api_key", "gemini_api": "gemini_api_key",
             "openrouter": "openrouter_api_key", "custom": "compat_api_key"}
API_PROVIDERS = ("openai_api", "gemini_api", "openai_compatible")      # answered by reply() below
CLAUDE_PROVIDERS = ("claude_code", "anthropic_api")                     # answered by luke_claude (claude -p)
OFFERED = {
    "openai_codex": (False, "OpenAI recommends API keys for automation, and its terms forbid extracting output "
                            "programmatically; a ChatGPT plan is not offered as Luke's brain. Use an OpenAI API key."),
    "gemini_cli": (False, "Google retired Gemini CLI for free and Google One accounts, and names using its sign-in "
                          "through third-party software as a terms violation. Use a Gemini API key."),
}
# The model chosen when the user has not picked one: the first of these the account's list has, else the list's first
# match of the pattern (newest first by id). Never a model the list does not have.
PREFER = {
    "openai_api": (["gpt-5-mini", "gpt-5", "gpt-4.1-mini", "gpt-4o-mini"], re.compile(r"^(gpt|o\d)")),
    "gemini_api": (["gemini-flash-latest", "gemini-2.5-flash", "gemini-2.0-flash"], re.compile(r"flash(?!.*(lite|image|tts|live|audio))")),
}
SKIP_MODEL = re.compile(r"(embed|whisper|tts|dall-e|image|audio|realtime|transcribe|moderation|search|computer-use|davinci|babbage)", re.I)

ADDENDUM = """

# How you are running right now
One correction to the above: you are not a model on this PC. You are {who}, speaking as Luke through the user's own \
{how}{leaves}. If asked what you are or where you run, say so plainly.
Reply only with Luke's next reply, as plain words, with no speaker label. An action line such as [[do: sleep]], as \
described above, is the one exception.
Hold to the length limit above even when there is more worth saying: you are being heard, not read.
Apart from those action lines you have no tools here. Everything said above about what you can and cannot see or do \
still holds: the facts you may rely on are the ones shown to you in the message."""


# ---------------------------------------------------------------- where each provider is
def _prefs():
    import luke_prefs
    return luke_prefs.load()


def is_loopback(url):
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    return host in ("127.0.0.1", "localhost", "::1") or host.startswith("127.")


def compat_target(p=None):
    """(kind, base URL, key or "") for openai_compatible, from the prefs."""
    p = p or _prefs()
    kind = p.get("compat_kind") or "custom"
    if kind == "openrouter":
        return kind, ENDPOINTS["openrouter"], luke_secrets.get("openrouter_api_key")
    if kind == "ollama":
        return kind, ENDPOINTS["ollama"].rstrip("/") + "/v1", ""
    if kind == "lmstudio":
        return kind, ENDPOINTS["lmstudio"], ""
    return "custom", (p.get("compat_base") or "").rstrip("/"), luke_secrets.get("compat_api_key")


def check_base(url):
    """'' when a custom base URL may be used, else why not."""
    u = urllib.parse.urlparse(str(url or ""))
    if u.scheme not in ("http", "https") or not u.hostname:
        return "The address must start with http:// or https:// and name a server."
    if u.username or u.password or u.query or u.fragment:
        return "The address must not carry a user name, password, query or fragment."
    return ""


def leaves_pc(provider, p=None):
    """Does what is said with this provider leave the PC? (decides whether the profile is withheld)"""
    if provider == "openai_compatible":
        kind, base, _ = compat_target(p)
        return kind == "openrouter" or not is_loopback(base)
    return provider != "local"


def model_of(provider, p=None):
    p = p or _prefs()
    if provider == "openai_api":
        return p.get("openai_model") or PREFER["openai_api"][0][0]
    if provider == "gemini_api":
        return p.get("gemini_model") or PREFER["gemini_api"][0][0]
    if provider == "openai_compatible":
        return p.get("compat_model") or ""
    return ""


def why_not(provider, p=None):
    """A sentence when `provider` cannot answer now, or ''."""
    p = p or _prefs()
    if not provider:                                 # his settings could not be read (luke_prefs, 1.3.1)
        import luke_prefs
        return luke_prefs.unchosen() or "Nobody is chosen to answer yet. Choose in Settings, Model."
    if provider in OFFERED:
        return OFFERED[provider][1]
    if provider == "openai_api":
        return "" if luke_secrets.is_set("openai_api_key") else "No OpenAI API key is stored. Add one in Settings, Model."
    if provider == "gemini_api":
        return "" if luke_secrets.is_set("gemini_api_key") else "No Gemini API key is stored. Add one in Settings, Model."
    if provider == "openai_compatible":
        kind, base, key = compat_target(p)
        if kind == "openrouter" and not key:
            return "No OpenRouter key is stored. Add one in Settings, Model."
        if kind == "custom" and (not base or check_base(base)):
            return check_base(base) or "No server address is set for the OpenAI-compatible provider."
        if not p.get("compat_model"):
            return "No model is chosen for that server yet."
        return ""
    return "That is not a provider I know."


# ---------------------------------------------------------------- HTTP
def _req(url, headers=None, body=None, timeout=20, method=None):
    h = {"User-Agent": UA, "Accept": "application/json", **(headers or {})}
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        h["Content-Type"] = "application/json"
    return urllib.request.Request(url, data=data, headers=h, method=method or ("POST" if data else "GET"))


def _origin(url):
    u = urllib.parse.urlsplit(url)
    return u.scheme, (u.hostname or "").lower(), u.port or {"https": 443, "http": 80}.get(u.scheme)


class _StayHome(urllib.request.HTTPRedirectHandler):
    """urllib repeats every header, the key among them, wherever a redirect points: another host, or plain http. Only a
    GET that stays on the very same scheme, host and port is followed; anything else comes back as the 3xx it is."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if req.get_method() != "GET" or _origin(req.full_url) != _origin(newurl):
            return None
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _open(req, timeout):
    """The one way out for a request that may carry a key."""
    return urllib.request.build_opener(_StayHome).open(req, timeout=timeout)


def _get_json(url, headers=None, timeout=20):
    """-> (status, json or None). Network errors give status 0."""
    try:
        with _open(_req(url, headers), timeout) as r:
            return r.status, json.loads(r.read(4_000_000) or b"null")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read(100_000) or b"null")
        except ValueError:
            return e.code, None
    except (OSError, ValueError):
        return 0, None


def _headers(provider, key, base=""):
    if provider == "gemini_api":
        return {"x-goog-api-key": key} if key else {}
    if provider == "anthropic_api":
        return {"x-api-key": key, "anthropic-version": "2023-06-01"} if key else {}
    if key and (base.startswith("https://") or is_loopback(base) or not base):
        return {"Authorization": "Bearer " + key}
    return {}


def _status_error(code, what):
    if code == 0:
        return f"I couldn't reach {what}. Check the connection and try again."
    if 300 <= code < 400:
        return f"{what} sent me on to another address, so I stopped there. Check the server's address in Settings, Model."
    if code in (401, 403):
        return f"{what} refused that key."
    if code == 429:
        return f"{what} says the account is over its limit or out of credit."
    return f"{what} answered with an error ({code})."


# ---------------------------------------------------------------- keys and model lists
KEY_SHAPE = {
    "anthropic_api": re.compile(r"^sk-ant-[A-Za-z0-9_\-]{20,300}$"),
    "openai_api": re.compile(r"^sk-[A-Za-z0-9_\-]{20,300}$"),
    "gemini_api": re.compile(r"^[A-Za-z0-9_\-]{30,100}$"),
    "openrouter": re.compile(r"^sk-or-[A-Za-z0-9_\-]{20,300}$"),
    "custom": re.compile(r"^\S{8,400}$"),
}


def check_key(kind, key):
    """Ask the provider whether `key` works. -> (ok, error sentence). The key is never put in the sentence."""
    key = str(key or "").strip()
    shape = KEY_SHAPE.get(kind)
    if not shape or not shape.match(key):
        return False, "That doesn't look like a key for this provider. Copy the whole key and paste it again."
    if kind == "anthropic_api":
        code, _ = _get_json(ENDPOINTS["anthropic"] + "/models", _headers("anthropic_api", key))
        return (True, "") if code == 200 else (False, _status_error(code, "Anthropic"))
    if kind == "openai_api":
        code, _ = _get_json(ENDPOINTS["openai"] + "/models", _headers("openai_api", key))
        return (True, "") if code == 200 else (False, _status_error(code, "OpenAI"))
    if kind == "gemini_api":
        code, d = _get_json(ENDPOINTS["gemini"] + "/models?pageSize=1", _headers("gemini_api", key))
        if code == 400 and "key" in json.dumps(d or {}).lower():
            code = 401                       # Google answers a wrong key with 400 "API key not valid"
        return (True, "") if code == 200 else (False, _status_error(code, "Google"))
    if kind == "openrouter":
        code, _ = _get_json(ENDPOINTS["openrouter"] + "/key", _headers("openai_compatible", key, ENDPOINTS["openrouter"]))
        return (True, "") if code == 200 else (False, _status_error(code, "OpenRouter"))
    if kind == "custom":
        return True, ""                      # checked when its model list is read
    return False, "That is not a provider I know."


def models(provider, p=None):
    """-> (list of {id, name}, error). The account's own list, chat models only, sorted."""
    p = p or _prefs()
    if provider == "openai_api":
        key = luke_secrets.get("openai_api_key")
        if not key:
            return [], "no key"
        code, d = _get_json(ENDPOINTS["openai"] + "/models", _headers(provider, key))
        if code != 200 or not isinstance(d, dict):
            return [], _status_error(code, "OpenAI")
        ids = [m.get("id") for m in d.get("data") or [] if isinstance(m, dict) and isinstance(m.get("id"), str)]
        ids = [i for i in ids if PREFER["openai_api"][1].match(i) and not SKIP_MODEL.search(i)]
        return [{"id": i, "name": i} for i in sorted(ids, reverse=True)], ""
    if provider == "gemini_api":
        key = luke_secrets.get("gemini_api_key")
        if not key:
            return [], "no key"
        code, d = _get_json(ENDPOINTS["gemini"] + "/models?pageSize=200", _headers(provider, key))
        if code != 200 or not isinstance(d, dict):
            return [], _status_error(code, "Google")
        out = []
        for m in d.get("models") or []:
            if not isinstance(m, dict) or "generateContent" not in (m.get("supportedGenerationMethods") or []):
                continue
            i = str(m.get("name") or "").removeprefix("models/")
            if i and i.startswith("gemini") and not SKIP_MODEL.search(i):
                out.append({"id": i, "name": str(m.get("displayName") or i)[:80]})
        return sorted(out, key=lambda x: x["id"], reverse=True), ""
    if provider == "openai_compatible":
        kind, base, key = compat_target(p)
        if kind == "ollama":
            code, d = _get_json(ENDPOINTS["ollama"].rstrip("/") + "/api/tags", timeout=5)
            if code != 200 or not isinstance(d, dict):
                return [], "Ollama isn't answering on this PC (is it running?)."
            return [{"id": str(m.get("name")), "name": str(m.get("name"))} for m in d.get("models") or []
                    if isinstance(m, dict) and m.get("name")], ""
        if not base:
            return [], "no address"
        code, d = _get_json(base + "/models", _headers(provider, key, base), timeout=10)
        if code != 200 or not isinstance(d, dict):
            return [], _status_error(code, {"openrouter": "OpenRouter", "lmstudio": "LM Studio"}.get(kind, "That server"))
        return [{"id": str(m.get("id")), "name": str(m.get("name") or m.get("id"))[:80]} for m in d.get("data") or []
                if isinstance(m, dict) and m.get("id")][:2000], ""
    return [], "not a provider with a model list"


def pick_default(provider, ids):
    """The model to use when none is chosen: the first preferred one the list has, else the list's first match."""
    prefer, pat = PREFER.get(provider, ([], re.compile(".")))
    for want in prefer:
        if want in ids:
            return want
    return next((i for i in ids if pat.search(i)), ids[0] if ids else "")


# ---------------------------------------------------------------- one reply
def _who(provider, model, p):
    if provider == "openai_api":
        return f"{model}, a model made by OpenAI", "OpenAI API key", ", and what is said in this mode leaves their machine"
    if provider == "gemini_api":
        return f"{model}, a Gemini model made by Google", "Gemini API key", ", and what is said in this mode leaves their machine"
    kind, base, _ = compat_target(p)
    where = {"openrouter": "OpenRouter account", "ollama": "Ollama, on their own PC", "lmstudio": "LM Studio, on their own PC"}
    leaves = "" if is_loopback(base) else ", and what is said in this mode leaves their machine"
    return f"the model {model}", where.get(kind, "model server at " + (urllib.parse.urlparse(base).hostname or "?")), leaves


def _system_and_turns(messages):
    sys_text = "\n\n".join(str(m.get("content") or "") for m in messages if isinstance(m, dict) and m.get("role") == "system").strip()
    turns = [m for m in messages if isinstance(m, dict) and m.get("role") in ("user", "assistant")
             and isinstance(m.get("content"), str) and m["content"].strip()]
    return sys_text, turns


def _sse_lines(resp):
    """The `data:` payloads of a server-sent-events stream, as they arrive."""
    for raw in resp:
        line = raw.decode("utf-8", "replace").strip()
        if line.startswith("data:"):
            yield line[5:].strip()


def reply(provider, messages, max_out=4096, holder=None, model=None):
    """As luke_claude.reply(): ('text', piece)…, then ('done', figures) or ('error', sentence)."""
    p = _prefs()
    problem = why_not(provider, p)
    if problem:
        yield "error", problem
        return
    model = model or model_of(provider, p)
    sys_text, turns = _system_and_turns(messages)
    if not turns:
        yield "error", "There was nothing to answer."
        return
    who, how, leaves = _who(provider, model, p)
    system = (sys_text or "You are Luke, a calm and concise voice assistant.") + ADDENDUM.format(who=who, how=how, leaves=leaves)
    room = int(max_out) * 4 if max_out else 0
    if provider == "gemini_api":
        key = luke_secrets.get("gemini_api_key")
        url = f"{ENDPOINTS['gemini']}/models/{urllib.parse.quote(model, safe='-._')}:streamGenerateContent?alt=sse"
        body = {"systemInstruction": {"parts": [{"text": system}]},
                "contents": [{"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]} for m in turns]}
        headers, what = _headers(provider, key), "Google"
    else:
        if provider == "openai_api":
            base, key, what = ENDPOINTS["openai"], luke_secrets.get("openai_api_key"), "OpenAI"
        else:
            kind, base, key = compat_target(p)
            what = {"openrouter": "OpenRouter", "ollama": "Ollama", "lmstudio": "LM Studio"}.get(kind, "The model server")
        url = base + "/chat/completions"
        body = {"model": model, "stream": True,
                "messages": [{"role": "system", "content": system}] + [{"role": m["role"], "content": m["content"]} for m in turns]}
        if provider == "openai_api":
            body["stream_options"] = {"include_usage": True}
        elif max_out:
            body["max_tokens"] = int(max_out)
        headers = _headers(provider, key, base)
    t0 = time.time()
    first, chars, usage_in, usage_out, finished = None, 0, 0, 0, False
    try:
        resp = _open(_req(url, {**headers, "Accept": "text/event-stream"}, body), 120)
    except urllib.error.HTTPError as e:
        detail = ""
        try:
            j = json.loads(e.read(20000) or b"{}")
            err = j.get("error") if isinstance(j, dict) else None
            detail = str((err or {}).get("message") if isinstance(err, dict) else err or "")[:200]
        except (ValueError, OSError):
            pass
        yield "error", luke_secrets.mask_in(_status_error(e.code, what) + (f" ({detail})" if detail else ""))
        return
    except (OSError, ValueError) as e:
        yield "error", luke_secrets.mask_in(f"I couldn't reach {what} ({type(e).__name__}).")
        return
    if holder is not None:
        holder["resp"] = resp
    try:
        for data in _sse_lines(resp):
            if data == "[DONE]":
                finished = True
                break
            try:
                ev = json.loads(data)
            except ValueError:
                continue
            if not isinstance(ev, dict):
                continue
            if ev.get("error"):
                err = ev["error"]
                yield "error", luke_secrets.mask_in(f"{what} stopped with an error: " + str(err.get("message") if isinstance(err, dict) else err)[:200])
                return
            piece, stop = "", False
            if provider == "gemini_api":
                for c in ev.get("candidates") or []:
                    for part in ((c.get("content") or {}).get("parts") or []):
                        if isinstance(part, dict) and part.get("text") and not part.get("thought"):
                            piece += part["text"]
                    if c.get("finishReason"):
                        stop = True
                um = ev.get("usageMetadata") or {}
                usage_in = int(um.get("promptTokenCount") or usage_in)
                usage_out = int(um.get("candidatesTokenCount") or usage_out)
            else:
                for c in ev.get("choices") or []:
                    d = c.get("delta") or {}
                    if isinstance(d.get("content"), str):
                        piece += d["content"]
                    if c.get("finish_reason"):
                        stop = True
                u = ev.get("usage") or {}
                usage_in = int(u.get("prompt_tokens") or usage_in)
                usage_out = int(u.get("completion_tokens") or usage_out)
            if piece:
                first = first or time.time()
                chars += len(piece)
                yield "text", piece
                if room and chars > room:
                    end = time.time()
                    yield "done", {"model": model, "warm": False, "cut": True, "effort": "", "first_s": round(first - t0, 2),
                                   "total_s": round(end - t0, 2), "out": chars // 4, "in": usage_in,
                                   "per_s": round(chars / 4 / max(0.05, end - first), 1)}
                    return
            if stop and provider == "gemini_api":
                finished = True
            if stop and provider != "gemini_api" and not body.get("stream_options"):
                finished = True
        if not finished and not (holder or {}).get("stopped"):
            finished = chars > 0                      # some servers end the stream without [DONE]
        if not finished:
            if not (holder or {}).get("stopped"):
                yield "error", f"{what} stopped before it answered."
            return
        end = time.time()
        out_n = usage_out or chars // 4
        yield "done", {"model": model, "warm": False, "cut": False, "effort": "", "first_s": round((first or end) - t0, 2),
                       "total_s": round(end - t0, 2), "out": out_n, "in": usage_in,
                       "per_s": round(out_n / max(0.05, end - (first or t0)), 1)}
    except (OSError, ValueError) as e:
        if not (holder or {}).get("stopped"):
            yield "error", f"Lost contact with {what} ({type(e).__name__})."
    finally:
        try:
            resp.close()
        except OSError:
            pass


def chat_once(provider, messages, tools, model=None, url=None, headers=None, timeout=60):
    """One non-streaming chat request with OpenAI-style function tools (1.2.2, luke_connect.tool_rounds) -> the assistant
    message dict. Gemini through its OpenAI-compatible endpoint; `url`/`headers` for Luke's own model server."""
    p = _prefs()
    if url is None:
        problem = why_not(provider, p)
        if problem:
            raise RuntimeError(problem)
        model = model or model_of(provider, p)
        if provider == "gemini_api":
            url = ENDPOINTS["gemini"] + "/openai/chat/completions"
            headers = {"Authorization": "Bearer " + luke_secrets.get("gemini_api_key")}
        elif provider == "openai_api":
            url, headers = ENDPOINTS["openai"] + "/chat/completions", _headers(provider, luke_secrets.get("openai_api_key"))
        else:
            kind, base, key = compat_target(p)
            url, headers = base + "/chat/completions", _headers(provider, key, base)
    body = {"messages": messages, "tools": tools, "tool_choice": "auto", "stream": False}
    if model:
        body["model"] = model
    with _open(_req(url, headers or {}, body), timeout) as r:
        j = json.loads(r.read(4_000_000) or b"{}")
    ch = (j.get("choices") or [{}])[0] if isinstance(j, dict) else {}
    return ch.get("message") or {}


def stop(holder):
    """The page gave up on this reply: close the stream (the provider stops generating when the connection goes)."""
    holder["stopped"] = True
    r = holder.get("resp")
    if r is None:
        return
    try:                                   # a blocked read only ends when the socket itself is shut
        import socket
        sock = r.fp.raw._sock
        sock.shutdown(socket.SHUT_RDWR)
    except Exception:  # noqa: BLE001
        pass
    try:
        r.close()
    except Exception:  # noqa: BLE001
        pass
