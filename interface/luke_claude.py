"""Claude as one of Luke's minds, reached through Claude Code itself.

Luke holds no key and never reads Claude Code's stored login. For each reply his server starts the unmodified `claude`
program in its non-interactive mode; that program signs in the way it always does, with the Claude subscription this PC
is logged in to, and its usage counts against that subscription like any other Claude Code use.

It is started with no tools, no MCP servers, no plugins, hooks or CLAUDE.md, in an empty folder, and saves nothing to
disk: in this mode Claude can only talk. What is sent is Luke's instructions and the conversation.

Measured on this PC (2026-12-13): first word in about 1.3 s from a cold start, about 0.5 s when a process is waiting.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

try:
    import psutil
except Exception:  # noqa: BLE001
    psutil = None

HERE = Path(__file__).resolve().parent
WORK = HERE / "claude_work"            # an empty folder to run in, so no project's settings or instructions are picked up
LOG = HERE / "logs" / "claude-cli.log"
MODELS = ["haiku", "sonnet", "opus", "fable"]
DEFAULT_MODEL = "sonnet"
EFFORTS = ["low", "medium", "high", "xhigh"]      # how much Claude reasons before it speaks; "" leaves Claude Code's own default
CTX = 200000
STANDBY_MAX_S = 540                    # a waiting process older than this is replaced rather than trusted
# Variables that would make the program think it is a child of another Claude Code session, or bill an API key
# instead of the subscription.
STRIP = ("CLAUDECODE", "CLAUDE_CODE_", "CLAUDE_EFFORT", "CLAUDE_PID", "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL")

ADDENDUM = """

# How you are running right now
One correction to the above: in this mode you are not a local model. You are Claude, made by Anthropic, speaking as Luke \
through the user's own Claude account or API key, and what is said in this mode leaves their machine. If asked what you are or \
where you run, say so plainly.
Earlier turns reach you as a transcript inside the message: the user's turns are marked <user>, yours <luke>. Reply only \
with Luke's next reply, as plain words, with no speaker label and none of those tags. An action line such as [[do: sleep]], \nas described above, is the one exception.
Hold to the length limit above even when there is more worth saying: you are being heard, not read. Do not add remarks about the machine, or corrections to earlier readings, unless they are asked for or flagged for attention.
Apart from those action lines you have no tools here. Everything said above about what you can and cannot see or do still holds: the facts you may rely \
on are the ones shown to you in the message."""

_LOCK = threading.Lock()
_STANDBY = {}
_STATUS = {"t": 0.0, "v": None}
_GEN = [0]                             # raised by drop(): a process that was being started before it is not kept
_WANT = {}                             # 1.3.1: the instructions the page last asked to have waiting (warm), {key, args, t}


def program():
    """The real claude executable. npm installs a .cmd wrapper beside it; the program itself is preferred."""
    found = shutil.which("claude")
    if not found:
        # Anthropic's native installer puts it in ~/.local/bin, which a server started before the install (or from a
        # desktop shortcut) may not have on its PATH yet (2026-12-18).
        own = Path.home() / ".local" / "bin" / ("claude.exe" if os.name == "nt" else "claude")
        return str(own) if own.is_file() and (os.name == "nt" or os.access(own, os.X_OK)) else None
    p = Path(found)
    if p.suffix.lower() != ".exe":
        exe = p.parent / "node_modules" / "@anthropic-ai" / "claude-code" / "bin" / "claude.exe"
        if exe.exists():
            return str(exe)
    return found


def available():
    return program() is not None


def provider():
    """'anthropic_api' when the user chose an API key (luke_prefs), else 'claude_code' (the Claude account)."""
    try:
        import luke_prefs
        return "anthropic_api" if luke_prefs.get("provider") == "anthropic_api" else "claude_code"
    except Exception:  # noqa: BLE001
        return "claude_code"


def _api_key():
    try:
        import luke_secrets
        return luke_secrets.get("anthropic_api_key")
    except Exception:  # noqa: BLE001
        return ""


def _env(prov=None):
    """The environment for a claude process. Anything that would bill another key, or make it think it is a child of
    another session, is always taken out; with the API-key provider (2026-12-18) the key the user pasted is then put in,
    for that process only (in -p mode Claude Code always uses ANTHROPIC_API_KEY when it is set)."""
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(STRIP)}
    if prov == "anthropic_api":
        key = _api_key()
        if key:
            env["ANTHROPIC_API_KEY"] = key
    return env


def _flags():
    return subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0


def status(fresh=False):
    """Is Claude Code signed in here, and with what plan? Never returns the account's e-mail or organisation."""
    if not fresh and _STATUS["v"] and time.time() - _STATUS["t"] < 300:
        return _STATUS["v"]
    out = {"available": available(), "signed_in": False, "subscription": False, "plan": "", "expires": "", "error": ""}
    if out["available"]:
        try:
            r = subprocess.run([program(), "auth", "status"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                               timeout=20, env=_env(), stdin=subprocess.DEVNULL, creationflags=_flags())
            j = json.loads(r.stdout[r.stdout.index("{"):])
            out.update(signed_in=bool(j.get("loggedIn")), subscription=j.get("authMethod") == "claude.ai",
                       plan=str(j.get("subscriptionType") or ""), expires=str(j.get("loginExpiresAt") or "")[:10])
        except Exception as e:  # noqa: BLE001
            out["error"] = f"could not ask Claude Code whether it is signed in ({type(e).__name__})"
    _STATUS.update(t=time.time(), v=out)
    return out


def why_not():
    """A sentence for the user when Claude mode cannot be used, or '' when it can."""
    if provider() == "anthropic_api":
        if not available():
            return "Claude Code is not installed on this PC; Luke reaches Claude through it, even with an API key."
        return "" if _api_key() else "No Anthropic API key is stored. Add one in Settings, Model."
    st = status(fresh=True)
    if not st["available"]:
        return "Claude Code is not installed on this PC."
    if st["error"]:
        return st["error"].capitalize() + "."
    if not st["signed_in"]:
        return "Claude Code is not signed in. Open a terminal, run claude, sign in, then choose CLAUDE again."
    if not st["subscription"]:
        return "Claude Code is signed in with an API key rather than a Claude subscription, so Luke will not use it."
    return ""


# ---------------------------------------------------------------- the process
def _kill(proc):
    if not proc or proc.poll() is not None:
        return
    kids = []
    if psutil:
        try:
            kids = psutil.Process(proc.pid).children(recursive=True)
        except psutil.Error:
            pass
    for k in kids:
        try: k.kill()
        except psutil.Error: pass
    try: proc.kill()
    except OSError: pass


def _system_file(system):
    WORK.mkdir(exist_ok=True)
    f = WORK / ("system-" + hashlib.sha256(system.encode("utf-8")).hexdigest()[:16] + ".txt")
    if not f.exists():
        for old in WORK.glob("system-*.txt"):          # tidy up, but never one a starting process may be about to read
            try:
                if time.time() - old.stat().st_mtime > 900:
                    old.unlink()
            except OSError: pass
        f.write_text(system, encoding="utf-8")
    return f


def _spawn(model, system, effort="", prov=None, tools=None):
    """`tools` (1.2.2): {config, allowed} from luke_connect.claude_tools(): Luke's own read-only MCP server and only its
    tools. --safe-mode would skip that server, so such a process runs with --setting-sources project instead (in the
    empty work folder: no user hooks, plugins, skills or CLAUDE.md; built-in tools stay off with --tools "")."""
    LOG.parent.mkdir(exist_ok=True)
    err = open(LOG, "a", encoding="utf-8", errors="replace")
    mode = (["--setting-sources", "project", "--mcp-config", tools["config"], "--allowedTools", ",".join(tools["allowed"])]
            if tools else ["--safe-mode"])
    return subprocess.Popen(
        [program(), "-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose", "--include-partial-messages",
         "--tools", "", "--strict-mcp-config", *mode, "--disable-slash-commands", "--no-session-persistence",
         "--model", model, "--system-prompt-file", str(_system_file(system)), *(["--effort", effort] if effort else [])],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err, env=_env(prov or provider()), cwd=WORK, text=True, encoding="utf-8",
        errors="replace", creationflags=_flags())


def _take(key, model, system, effort):
    """A process ready for this reply: the waiting one if it was started for the same instructions, else a new one."""
    with _LOCK:
        sb = dict(_STANDBY)
        _STANDBY.clear()
    proc = sb.get("proc")
    if proc and sb.get("key") == key and proc.poll() is None and time.time() - sb["t"] < STANDBY_MAX_S:
        return proc, True
    _kill(proc)
    return _spawn(model, system, effort, key[0]), False


def prepare(key, model, system, effort=""):
    """Start the next process now, so the next reply does not wait for it to start."""
    gen = _GEN[0]
    try:
        proc = _spawn(model, system, effort, key[0])
    except OSError:
        return
    with _LOCK:
        if gen != _GEN[0]:                 # Claude mode was left while this one was starting
            old = proc
        else:
            old = _STANDBY.get("proc")
            _STANDBY.clear()
            _STANDBY.update(key=key, proc=proc, t=time.time(), args=(model, system, effort))
    _kill(old)


def warm(system, model=DEFAULT_MODEL, effort=""):
    """Have a process waiting for the instructions the next reply will use, so even the first turn after the window
    opens starts from a waiting process (2026-12-18; first word 1.1 s waiting against 2.0 s cold, measured). The key is
    made exactly as reply() makes it. Nothing is sent to Claude: the process only waits for input. -> True when one was
    started, False when a matching one is already waiting."""
    model = model if model in MODELS else DEFAULT_MODEL
    effort = effort if effort in EFFORTS else ""
    system = (system or "You are Luke, a calm and concise voice assistant.") + ADDENDUM
    key = (provider(), model, effort, hashlib.sha256(system.encode("utf-8")).hexdigest())   # a provider switch never reuses a process
    with _LOCK:
        sb = dict(_STANDBY)
        _WANT.update(key=key, args=(model, system, effort), t=time.time())
    proc = sb.get("proc")
    if proc and sb.get("key") == key and proc.poll() is None and time.time() - sb.get("t", 0) < STANDBY_MAX_S - 120:
        return False
    threading.Thread(target=prepare, args=(key, model, system, effort), daemon=True).start()
    return True


def refresh(older_than=STANDBY_MAX_S - 120):
    """Replace the waiting process before it is too old to be trusted (STANDBY_MAX_S), so the first reply after a quiet
    spell starts as fast as the others. Measured 2026-12-18 (eval/latency_build): Sonnet's first word 1.1 s from a
    waiting process, 2.0 s from a cold start. Waiting costs no request: the process only reads its input. -> True when
    a new one was started."""
    with _LOCK:
        sb = dict(_STANDBY)
    if not sb.get("proc") or not sb.get("args") or time.time() - sb.get("t", 0) < older_than or sb["proc"].poll() is not None:
        return False
    model, system, effort = sb["args"]
    prepare(sb["key"], model, system, effort)
    return True


def drop():
    """Stop any waiting process (mode changed, Luke asleep, or shutting down)."""
    with _LOCK:
        _GEN[0] += 1
        proc = _STANDBY.get("proc")
        _STANDBY.clear()
        _WANT.clear()
    _kill(proc)


# ---------------------------------------------------------------- one reply
def _text(content):
    if isinstance(content, str):
        return content
    return "\n".join(p.get("text", "") for p in content or [] if isinstance(p, dict))


def render(messages):
    """Luke's page sends a whole chat; Claude Code takes one message. -> (system prompt, that one message)."""
    system = "\n\n".join(_text(m.get("content")) for m in messages if m.get("role") == "system").strip()
    turns = [(m.get("role"), _text(m.get("content")).strip()) for m in messages if m.get("role") in ("user", "assistant")]
    turns = [(r, t) for r, t in turns if t]
    if not turns:
        return system, ""
    newest = turns[-1][1]
    earlier = turns[:-1]
    if not earlier:
        return system, newest
    tag = {"user": "user", "assistant": "luke"}
    said = "\n\n".join(f"<{tag[r]}>\n{t}\n</{tag[r]}>" for r, t in earlier)
    return system, f"Our conversation so far:\n\n{said}\n\nThe user now says:\n\n{newest}"


def reply(messages, model=DEFAULT_MODEL, max_out=4096, holder=None, effort="", tools=None):
    """Yield ('text', piece) as Claude writes, then ('done', figures) — or ('error', sentence) if it could not answer.

    `max_out` is Luke's reply-length setting in tokens. Claude Code's own limit turns an over-long reply into an error
    with nothing to show, so the limit is kept here instead: past about four characters per token the reply is ended.

    `holder` is a dict that receives the running process under 'proc', so the caller can stop it (see stop()).
    """
    model = model if model in MODELS else DEFAULT_MODEL
    effort = effort if effort in EFFORTS else ""
    system, prompt = render(messages)
    if not prompt:
        yield "error", "There was nothing to answer."
        return
    system = (system or "You are Luke, a calm and concise voice assistant.") + ADDENDUM
    key = (provider(), model, effort, hashlib.sha256(system.encode("utf-8")).hexdigest())   # a provider switch never reuses a process
    t0 = time.time()
    try:
        if tools:                                # a turn that needs the connections: a process of its own, never the waiting one
            proc, warm = _spawn(model, system, effort, key[0], tools), False
        else:
            proc, warm = _take(key, model, system, effort)
    except OSError as e:
        yield "error", f"Claude Code could not be started ({e})."
        return
    if holder is not None:
        holder["proc"] = proc
    first, n_text, chars, served, finished, good = None, 0, 0, None, False, False
    room = int(max_out) * 4 if max_out else 0
    try:
        proc.stdin.write(json.dumps({"type": "user", "message": {"role": "user", "content": prompt}}) + "\n")
        proc.stdin.close()                       # one message, then the end of input: it answers and exits
        for line in proc.stdout:
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            kind = ev.get("type")
            if kind == "system" and ev.get("subtype") == "init":
                served = ev.get("model")
                if ev.get("apiKeySource") not in (None, "none") and key[0] != "anthropic_api":
                    yield "error", "Claude Code was about to use an API key instead of your subscription, so Luke stopped it."
                    return
            elif kind == "stream_event":
                if tools and (ev.get("event") or {}).get("type") == "message_start" and chars:
                    yield "text", " "                     # words before and after a look-up stay apart
                    chars += 1
                d = (ev.get("event") or {}).get("delta") or {}
                if d.get("type") == "text_delta" and d.get("text"):
                    first = first or time.time()
                    n_text += 1
                    chars += len(d["text"])
                    yield "text", d["text"]
                    if room and chars > room:             # the reply-length setting: end it here
                        finished = good = True
                        end = time.time()
                        yield "done", {"model": served, "warm": warm, "cut": True, "effort": effort, "first_s": round(first - t0, 2),
                                       "total_s": round(end - t0, 2), "out": chars // 4, "in": 0, "per_s": round(chars / 4 / max(0.05, end - first), 1)}
                        break
            elif kind == "result":
                finished = True
                u = ev.get("usage") or {}
                if ev.get("is_error") or ev.get("subtype") not in (None, "success"):
                    msg = str(ev.get("result") or ev.get("subtype") or "it reported an error").strip().split("\n")[0][:240]
                    yield "error", "Claude did not answer: " + msg
                    return
                good = True
                if not n_text and ev.get("result"):
                    first = first or time.time()
                    yield "text", str(ev["result"])
                end = time.time()
                out_n = int(u.get("output_tokens") or 0)
                yield "done", {"model": served, "warm": warm, "cut": False, "effort": effort, "first_s": round((first or end) - t0, 2), "total_s": round(end - t0, 2),
                               "out": out_n, "in": sum(int(u.get(k) or 0) for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")),
                               "per_s": round(out_n / max(0.05, end - (first or t0)), 1)}
                break
        if not finished and not (holder or {}).get("stopped"):
            yield "error", "Claude Code stopped before it answered (details in logs/claude-cli.log)."
    except (OSError, ValueError) as e:
        if not (holder or {}).get("stopped"):
            yield "error", f"Lost contact with Claude Code ({type(e).__name__})."
    finally:
        _kill(proc)
        # The next process starts now, so the next turn does not wait for one. Also after STOP or being spoken over
        # (1.3.1): that next turn is usually his very next words, and it found nothing waiting (Sonnet's first word 2.0 s
        # cold against 1.1 s waiting, eval/latency_build). Not after an error, which a new process would likely repeat.
        if good or (holder or {}).get("stopped"):
            nxt = (key, model, system, effort)
            with _LOCK:                    # the page asked for other instructions while this reply ran (a note, a setting)
                if _WANT.get("key") and _WANT["key"] != key and _WANT.get("t", 0) >= t0:
                    nxt = (_WANT["key"], *_WANT["args"])
            threading.Thread(target=prepare, args=nxt, daemon=True).start()


def stop(holder):
    """The page gave up on this reply (STOP, or the user spoke over it): end the process now."""
    holder["stopped"] = True
    _kill(holder.get("proc"))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print(status(fresh=True))
    for kind, val in reply([{"role": "system", "content": "You are Luke. One short sentence."}, {"role": "user", "content": " ".join(sys.argv[1:]) or "Say hello."}]):
        print(kind, val)
    drop()
