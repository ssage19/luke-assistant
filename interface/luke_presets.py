"""Session presets: how Luke starts Claude Code in one project folder (model, effort, permission mode, a starting prompt).

Kept in interface\\luke_presets.json:  {"folders": {"<folder>": {model, effort, mode, prompt, t}}}

Every value comes from a fixed list (MODELS, EFFORTS, MODES), checked here when it is saved and again when it is turned
into arguments (flag_args), and again by the session host before it starts claude.exe. The starting prompt is never put
on a command line: the session host types it into the input box of a NEW conversation once Claude Code is ready for it
(a reopened conversation never gets it). The flags were taken from `claude --help` of Claude Code 2.1.322 and its CLI
reference (2026-12-15): --model <alias>, --effort <level>, --permission-mode <mode>; "manual" is the same as "default".
"""
import json
import os
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILE = HERE / "luke_presets.json"

MODELS = ("haiku", "sonnet", "opus", "fable")                      # Claude Code's own aliases for the latest of each
EFFORTS = ("low", "medium", "high", "xhigh", "max")                # `claude --help`: low, medium, high, xhigh, max
MODES = ("default", "auto", "plan", "acceptEdits")                 # never bypassPermissions or dontAsk
PROMPT_MAX = 1500
MAX_FOLDERS = 200
NAMES = {"model": {"haiku": "Haiku", "sonnet": "Sonnet", "opus": "Opus", "fable": "Fable"},
         "effort": {"low": "low effort", "medium": "medium effort", "high": "high effort", "xhigh": "extra high effort", "max": "max effort"},
         "mode": {"default": "asks each time", "auto": "auto mode", "plan": "plan mode", "acceptEdits": "accepts edits"}}

# A workbench job (1.3 item 14, luke_workbench): Claude Code's own default model and effort, asking before each command,
# and the instruction typed as the starting prompt. A preset the user sets on the job's folder may change the model and
# effort only: luke_workbench puts the mode back to "default" (never auto or acceptEdits for a job).
WORKBENCH = {"model": "", "effort": "", "mode": "default", "prompt": ""}

_LOCK = threading.Lock()


def key(folder):
    return os.path.normcase(os.path.normpath(str(folder or "").strip()))


def _load():
    try:
        data = json.loads(FILE.read_text(encoding="utf-8"))
        rows = data.get("folders") if isinstance(data, dict) else None
        return rows if isinstance(rows, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(rows):
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps({"folders": rows}, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, FILE)


def clean_prompt(text):
    """Plain text, at most PROMPT_MAX characters, no control characters but line breaks and tabs."""
    if not isinstance(text, str):
        return ""
    t = text.replace("\r\n", "\n").replace("\r", "\n")
    t = "".join(ch for ch in t if ch in "\n\t" or (ord(ch) >= 32 and ord(ch) != 127 and not 0x80 <= ord(ch) < 0xA0))
    t = t.replace("\x1b", "")
    return t.strip()[:PROMPT_MAX]


def valid(data):
    """(ok, preset or why). Unknown values are refused, not dropped: the user should know his choice did not stick."""
    if not isinstance(data, dict):
        return False, "nothing was given"
    out = {}
    for field, allowed in (("model", MODELS), ("effort", EFFORTS), ("mode", MODES)):
        v = data.get(field)
        v = "" if v is None else str(v).strip()
        if v == "manual" and field == "mode":
            v = "default"
        if v and v not in allowed:
            return False, f"{field} must be one of {', '.join(allowed)}"
        out[field] = v
    raw = data.get("prompt")
    if raw is not None and not isinstance(raw, str):
        return False, "the starting prompt must be text"
    if isinstance(raw, str) and len(raw) > PROMPT_MAX * 2:
        return False, f"the starting prompt is longer than {PROMPT_MAX} characters"
    out["prompt"] = clean_prompt(raw or "")
    return True, out


def _folder_ok(folder):
    if not isinstance(folder, str) or not folder.strip() or not Path(folder.strip()).is_absolute():
        return False, "no folder was named"
    try:
        p = Path(folder.strip()).resolve(strict=True)
    except OSError:
        return False, "that folder does not exist"
    if not p.is_dir():
        return False, "that is not a folder"
    import luke_platform
    if luke_platform.refuse_session_in(p):       # a root, or the system's own folders (Windows, or /usr, /etc...)
        return False, "no session is started there"
    return True, str(p)


def get(folder):
    """The preset for this folder (a copy), or {} when there is none."""
    k = key(folder)
    with _LOCK:
        row = _load().get(k)
    if not isinstance(row, dict):
        return {}
    ok, p = valid(row)
    if not ok:
        return {}
    p["folder"] = str(row.get("folder") or folder)
    p["t"] = row.get("t") or 0
    return p if any(p.get(f) for f in ("model", "effort", "mode", "prompt")) else {}


def all_presets():
    with _LOCK:
        rows = _load()
    out = []
    for k, row in rows.items():
        if isinstance(row, dict):
            ok, p = valid(row)
            if ok:
                out.append(dict(p, folder=str(row.get("folder") or k), t=row.get("t") or 0))
    return out


def put(folder, data):
    """Save (or, with every field empty, remove) the preset of a folder. -> {ok, preset?, error?}"""
    ok, folder = _folder_ok(folder)
    if not ok:
        return {"ok": False, "error": folder}
    ok, p = valid(data)
    if not ok:
        return {"ok": False, "error": p}
    k = key(folder)
    with _LOCK:
        rows = _load()
        if any(p[f] for f in ("model", "effort", "mode", "prompt")):
            rows[k] = dict(p, folder=folder, t=round(time.time()))
        else:
            rows.pop(k, None)
        if len(rows) > MAX_FOLDERS:
            for old in sorted(rows, key=lambda x: rows[x].get("t") or 0)[: len(rows) - MAX_FOLDERS]:
                rows.pop(old, None)
        try:
            _save(rows)
        except OSError as e:
            return {"ok": False, "error": f"it could not be saved ({type(e).__name__})"}
    return {"ok": True, "preset": get(folder), "folder": folder}


def flag_args(p):
    """The Claude Code arguments for a preset: only flags from the fixed lists, in a fixed order."""
    p = p or {}
    args = []
    if p.get("model") in MODELS:
        args += ["--model", p["model"]]
    if p.get("effort") in EFFORTS:
        args += ["--effort", p["effort"]]
    if p.get("mode") in MODES:
        args += ["--permission-mode", p["mode"]]
    return args


def describe(p):
    """A few words for the page and for Luke to say: "Opus · high effort · plan mode · a starting prompt"."""
    p = p or {}
    bits = [NAMES["model"].get(p.get("model"), ""), NAMES["effort"].get(p.get("effort"), ""), NAMES["mode"].get(p.get("mode"), "")]
    if p.get("prompt"):
        bits.append("a starting prompt")
    return " · ".join(b for b in bits if b)
