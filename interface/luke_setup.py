"""First-run setup and the choice of who answers for Luke: the server side of docs/setup-contract.md (2026-12-18).

Routes (Luke's page only: luke_term.check = loopback, his Origin, the per-start X-Luke-Key; POSTs are JSON):
    GET  /setup/state                 everything the wizard and Settings > Model show (no secret ever)
    GET  /setup/job?id=               a background job's progress
    GET  /setup/models?provider=      that provider's own model list (OpenAI, Gemini, OpenRouter, Ollama, LM Studio, custom)
    POST /setup/provider              {provider, local_model?, local_path?, model?, compat_kind?, base_url?} -> switch now
    POST /setup/claude/login          `claude auth login` (opens the browser)
    POST /setup/claude/logout         `claude auth logout` (Settings > Model > Sign Out)
    POST /setup/cli/install|login     {provider}: Codex / Gemini CLI; refused (neither is offered: luke_providers.OFFERED)
    POST /setup/claude/install        Anthropic's official installer, when Claude Code is missing
    POST /setup/anthropic/key|forget  {key} -> checked against the API, then kept in the credential store
    POST /setup/key|key/forget        {provider: openai_api|gemini_api|openrouter|custom|anthropic_api, key} -> {ok, error,
                                      models?}; {provider: openai_compatible, base_url, key?}: OpenRouter's key checked, or
                                      the server at base_url asked for its models (compat_key)
    POST /setup/hf/token|forget       {token} -> checked with huggingface_hub whoami, then kept
    POST /setup/local/download        {repo, file} -> a *.gguf from Hugging Face into models/
    POST /setup/local/server          llama.cpp's llama-server for this system, from its official GitHub release
    POST /setup/local/scan            {path} -> the GGUF models in that folder (luke_gguf), with what fits
    POST /setup/done | /setup/reset   the wizard finished | "Run setup again"
    GET|POST /setup/tailscale/*       "Connect my phone": handed to luke_tailscale (state, install, login, serve, open)

Jobs run in threads, one of each kind at a time (a second request gets the running job's id). Keys live in luke_secrets
and are never logged or returned. Everything that reaches the network has its address in one place (ENDPOINTS in
luke_providers, HF_ENDPOINT and GITHUB_API here) so the tests point it at stand-ins.
"""
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import threading
import time
import struct
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

import luke_gguf
import luke_platform
import luke_prefs
import luke_providers
import luke_secrets

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
MODELS_DIR = ROOT / "models"
LLAMA_DIR = ROOT / "tools" / "llama.cpp"
GITHUB_API = "https://api.github.com/repos/ggml-org/llama.cpp/releases?per_page=15"
HF_ENDPOINT = None                    # None = huggingface_hub's own (https://huggingface.co); the tests set a stand-in
UA = "luke-setup/2"
SRV = None                            # luke_server, set by enable()
CLAUDE_INSTALL = {                    # Anthropic's official native installers (code.claude.com/docs/en/setup, read 2026-12-18)
    "windows": ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", "irm https://claude.ai/install.ps1 | iex"],
    "posix": ["/bin/bash", "-c", "curl -fsSL https://claude.ai/install.sh | bash"],
}

# Recommended local models (2026-12-18). Names, sizes and SHA-256 read from Hugging Face's API (paths-info), not guessed.
# min_vram_gb: a graphics card with this much memory holds the whole model with room for its context; min_ram_gb: the
# memory it needs to run on the processor alone (slow, but it works).
RECOMMENDED = [
    {"id": "Llama-3.2-3B-Instruct-Q4_K_M", "repo": "bartowski/Llama-3.2-3B-Instruct-GGUF", "file": "Llama-3.2-3B-Instruct-Q4_K_M.gguf",
     "bytes": 2019377696, "sha256": "6c1a2b41161032677be168d354123594c0e6e67d2b9227c84f296ad037c728ff", "min_vram_gb": 0, "min_ram_gb": 8,
     "note": "The smallest: runs on the processor alone. Short everyday answers; weak at planning and long instructions."},
    {"id": "Qwen3-4B-Instruct-2507-Q4_K_M", "repo": "unsloth/Qwen3-4B-Instruct-2507-GGUF", "file": "Qwen3-4B-Instruct-2507-Q4_K_M.gguf",
     "bytes": 2497281120, "sha256": "3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597", "min_vram_gb": 6, "min_ram_gb": 12,
     "note": "Small and quick on an 8 GB graphics card. Good for everyday questions and following Luke's actions."},
    {"id": "Qwen3-8B-Q4_K_M", "repo": "unsloth/Qwen3-8B-GGUF", "file": "Qwen3-8B-Q4_K_M.gguf",
     "bytes": 5027784512, "sha256": "120307ba529eb2439d6c430d94104dabd578497bc7bfe7e322b5d9933b449bd4", "min_vram_gb": 8, "min_ram_gb": 16,
     "note": "A step up for 8 to 12 GB cards: better reasoning and arithmetic, still quick."},
    {"id": "gemma-3-12b-it-Q4_K_M", "repo": "unsloth/gemma-3-12b-it-GGUF", "file": "gemma-3-12b-it-Q4_K_M.gguf",
     "bytes": 7300778336, "sha256": "15b8fd9d8672cd4240c178c217ca781409291f34e353d2e913b29c7602ceb3ff", "min_vram_gb": 12, "min_ram_gb": 24,
     "note": "Google's Gemma 3 12B for 12 to 16 GB cards: natural wording and explanations (Gemma licence)."},
    {"id": "Qwen3-14B-Q4_K_M", "repo": "unsloth/Qwen3-14B-GGUF", "file": "Qwen3-14B-Q4_K_M.gguf",
     "bytes": 9001753984, "sha256": "5eaa0870bd81ed3b58a630a271234cfa604e43ffb3a19cd68e54a80dd9d52a66", "min_vram_gb": 12, "min_ram_gb": 24,
     "note": "The best all-rounder for 12 to 16 GB cards: careful answers, good at Luke's actions (the size Luke's FAST mode was)."},
    {"id": "Qwen3-30B-A3B-Instruct-2507-Q4_K_M", "repo": "unsloth/Qwen3-30B-A3B-Instruct-2507-GGUF",
     "file": "Qwen3-30B-A3B-Instruct-2507-Q4_K_M.gguf", "bytes": 18556686752,
     "sha256": "6c997b8af17debdfb01d890214400ccbab00db6acc0ba8da5de1cc906c4774d0", "min_vram_gb": 24, "min_ram_gb": 32,
     "note": "For 24 GB cards: the strongest here, and quick for its size (only 3B of its 30B work on each word)."},
]
REPO_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.\-]{0,95}/[A-Za-z0-9][A-Za-z0-9_.\-]{0,95}$")
FILE_RE = re.compile(r"^(?:[A-Za-z0-9][A-Za-z0-9_.\-]{0,120}/){0,3}[A-Za-z0-9][A-Za-z0-9_.\-]{0,200}\.gguf$")
SPLIT_RE = re.compile(r"-(\d{5})-of-(\d{5})\.gguf$")

_JOBS = {}
_JOBS_LOCK = threading.Lock()
_HW = {"t": 0.0, "v": None}
_HF_USER = {"t": 0.0, "v": "", "for": ""}
_DECIDE = {"done": False}


def log(line):
    """One line in the server log. Callers never pass a key: everything goes through mask_in anyway."""
    print("setup: " + luke_secrets.mask_in(line), file=sys.stderr if line.startswith("!") else sys.stdout)


# ---------------------------------------------------------------- hardware
def _nvidia():
    exe = shutil.which("nvidia-smi")
    if not exe:
        return None
    try:
        r = subprocess.run([exe, "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=10, creationflags=luke_platform.NO_WINDOW)
        best = None
        for line in (r.stdout or "").splitlines():
            parts = [x.strip() for x in line.split(",")]
            if len(parts) >= 2 and parts[1].replace(".", "").isdigit():
                g = {"name": parts[0][:80], "vram_gb": round(float(parts[1]) / 1024, 1), "vendor": "nvidia",
                     "driver": parts[2] if len(parts) > 2 else ""}
                if not best or g["vram_gb"] > best["vram_gb"]:
                    best = g
        return best
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def hardware(fresh=False):
    """{os, arch, ram_gb, gpu: {name, vram_gb, vendor}|None}. NVIDIA through nvidia-smi; Apple Silicon shares memory
    with its graphics (about two thirds of it can hold a model)."""
    if not fresh and _HW["v"] and time.time() - _HW["t"] < 120:
        return _HW["v"]
    ram = 0.0
    try:
        import psutil
        ram = round(psutil.virtual_memory().total / 1024 ** 3, 1)
    except Exception:  # noqa: BLE001
        pass
    gpu = _nvidia()
    arch = platform.machine().lower()
    if not gpu and luke_platform.MAC and arch in ("arm64", "aarch64"):
        gpu = {"name": "Apple Silicon (shared memory)", "vram_gb": round(ram * 0.66, 1), "vendor": "apple"}
    v = {"os": luke_platform.SYSTEM, "arch": arch, "ram_gb": ram, "gpu": gpu}
    _HW.update(t=time.time(), v=v)
    return v


# ---------------------------------------------------------------- jobs
def _job(kind, label):
    """A new job of `kind`, or (None, the running one) when one of that kind is still running."""
    with _JOBS_LOCK:
        for j in _JOBS.values():
            if j["kind"] == kind and j["state"] == "running":
                return None, j
        jid = uuid.uuid4().hex[:12]
        j = {"id": jid, "kind": kind, "label": label, "state": "running", "done_bytes": 0, "total_bytes": 0,
             "error": "", "started": time.time(), "lines": []}
        _JOBS[jid] = j
        old = sorted((x for x in _JOBS.values() if x["state"] != "running"), key=lambda x: x["started"])[:-20]
        for x in old:
            _JOBS.pop(x["id"], None)
        return j, None


def job_public(j):
    if not j:
        return {"state": "unknown", "error": "no such job"}
    return {k: j[k] for k in ("id", "kind", "label", "state", "done_bytes", "total_bytes", "error")} | \
        {"lines": j["lines"][-8:], **({"url": j["url"]} if j.get("url") else {}), **({"checked": j["checked"]} if "checked" in j else {})}


def _run_job(j, fn, *a):
    def go():
        try:
            fn(j, *a)
            if j["state"] == "running":
                j["state"] = "done"
        except Exception as e:  # noqa: BLE001
            j.update(state="error", error=luke_secrets.mask_in(str(e) or type(e).__name__)[:300])
            log(f"! {j['kind']} job failed: {j['error']}")
    threading.Thread(target=go, daemon=True, name="setup-" + j["kind"]).start()


def _download(url, dest, j, headers=None, sha256=None, size=None):
    """Stream url to dest (via dest.part), counting into the job. Checks size and SHA-256 when given; a mismatch deletes."""
    part = dest.with_name(dest.name + ".part")
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
    h = hashlib.sha256()
    base = j["done_bytes"]
    with urllib.request.urlopen(req, timeout=60) as r, open(part, "wb") as out:
        for block in iter(lambda: r.read(1 << 20), b""):
            out.write(block)
            h.update(block)
            j["done_bytes"] += len(block)
            if j.get("cancel"):
                raise RuntimeError("stopped")
    got = j["done_bytes"] - base
    if (size and got != size) or (sha256 and h.hexdigest() != sha256.lower()):
        part.unlink(missing_ok=True)
        raise RuntimeError(f"{dest.name} did not match its published checksum; it was deleted")
    part.replace(dest)
    return h.hexdigest()


# ---------------------------------------------------------------- safe unpacking (luke_archive.py since 2026-12-19)
from luke_archive import _inside, safe_extract  # noqa: E402,F401  (luke_setup.safe_extract stays the name the tests use)


# ---------------------------------------------------------------- llama-server
def llama_server(root=None):
    """(path, build) of the newest llama-server under tools/llama.cpp/<build>/ (any depth up to 3), or (None, '')."""
    root = Path(root or LLAMA_DIR)
    name = "llama-server.exe" if luke_platform.WINDOWS else "llama-server"
    found = []
    try:
        builds = [d for d in root.iterdir() if d.is_dir() and not d.name.endswith(".partial")]
    except OSError:
        return None, ""
    for b in builds:
        for depth in ("", "*/", "*/*/", "*/*/*/"):
            hits = [p for p in b.glob(depth + name) if p.is_file()]
            if hits:
                m = re.match(r"b(\d+)$", b.name)
                found.append((int(m.group(1)) if m else 0, hits[0], b.name))
                break
    if not found:
        return None, ""
    found.sort(key=lambda x: x[0])
    return found[-1][1], found[-1][2]


def pick_assets(assets, hw, system=None, arch=None):
    """The release assets to fetch for this system: [(name, url, digest, size)], or [] when none fits.
    NVIDIA on Windows/Linux: a CUDA build (13.x needs driver 580 or newer, else 12.x) plus its CUDA runtime; Apple
    Silicon: the macOS arm64 build (Metal); otherwise the CPU build."""
    system = system or luke_platform.SYSTEM
    arch = arch or platform.machine().lower()
    a64 = arch in ("arm64", "aarch64")
    names = {a["name"]: a for a in assets if isinstance(a, dict) and a.get("name")}
    gpu = (hw or {}).get("gpu") or {}

    def one(pat):
        hit = sorted(n for n in names if re.fullmatch(pat, n))
        return hit[-1] if hit else None

    want = []
    cpu_arch = "arm64" if a64 else "x64"
    if system == "macOS":
        n = one(r"llama-b\d+-bin-macos-arm64\.(zip|tar\.gz)") if a64 else one(r"llama-b\d+-bin-macos-x64\.(zip|tar\.gz)")
        want = [n] if n else []
    elif system in ("Windows", "Linux"):
        osn = "win" if system == "Windows" else "ubuntu"
        ext = r"zip" if system == "Windows" else r"tar\.gz"
        if gpu.get("vendor") == "nvidia":
            try:
                drv = int(str(gpu.get("driver") or "0").split(".")[0])
            except ValueError:
                drv = 0
            for major in (["13", "12"] if drv >= 580 else ["12"]):
                n = one(rf"llama-b\d+-bin-{osn}-cuda-{major}\.\d+-{cpu_arch}\.{ext}")
                if n:
                    ver = re.search(r"cuda-(\d+\.\d+)", n).group(1)
                    rt = one(rf"cudart-llama(-b\d+)?-bin-{osn}-cuda-{re.escape(ver)}-{cpu_arch}\.{ext}")
                    want = [n] + ([rt] if rt else [])
                    break
        if not want:
            n = one(rf"llama-b\d+-bin-win-cpu-{cpu_arch}\.zip") if system == "Windows" else \
                one(rf"llama-b\d+-bin-ubuntu-{cpu_arch}\.tar\.gz")
            want = [n] if n else []
    out = []
    for n in want:
        a = names[n]
        dg = str(a.get("digest") or "")
        out.append((n, a.get("browser_download_url"), dg[7:] if dg.startswith("sha256:") else "", int(a.get("size") or 0)))
    return out


def _releases():
    req = urllib.request.Request(GITHUB_API, headers={"User-Agent": UA, "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read(20_000_000))


def _server_job(j):
    hw = hardware()
    rels = _releases()
    for rel in rels if isinstance(rels, list) else []:
        tag = str(rel.get("tag_name") or "")
        if not re.fullmatch(r"b\d+", tag) or rel.get("draft"):
            continue
        picks = pick_assets(rel.get("assets") or [], hw)
        if picks:
            break
    else:
        raise RuntimeError(f"llama.cpp publishes no build of llama-server for {luke_platform.SYSTEM} {platform.machine()} that I can use")
    for n, url, _, _ in picks:
        if not str(url or "").startswith("https://github.com/ggml-org/llama.cpp/releases/download/") and GITHUB_API.startswith("https://api.github.com/"):
            raise RuntimeError(f"refused: {n} is not served from llama.cpp's own release page")
    j["total_bytes"] = sum(p[3] for p in picks)
    j["label"] = f"llama-server {tag} ({', '.join(p[0] for p in picks)})"
    stage = LLAMA_DIR / (tag + ".partial")
    final = LLAMA_DIR / tag
    if final.exists():
        raise RuntimeError(f"{final} already exists; delete it to download that build again")
    shutil.rmtree(stage, ignore_errors=True)
    (stage / "_zips").mkdir(parents=True)
    checked = []
    try:
        for n, url, digest, size in picks:
            j["lines"].append(f"downloading {n}")
            arc = stage / "_zips" / n
            _download(url, arc, j, sha256=digest or None, size=size or None)
            checked.append(bool(digest))
            j["lines"].append(f"unpacking {n}" + (" (checksum matches)" if digest else " (no checksum published)"))
            safe_extract(arc, stage / "bin")
            arc.unlink(missing_ok=True)
        (stage / "_zips").rmdir()
        name = "llama-server.exe" if luke_platform.WINDOWS else "llama-server"
        if not any(stage.rglob(name)):
            raise RuntimeError("the download did not contain llama-server")
        stage.rename(final)
    except BaseException:
        shutil.rmtree(stage, ignore_errors=True)
        raise
    j["checked"] = all(checked)
    log(f"llama-server {tag} installed in {final}")


# ---------------------------------------------------------------- local models
def _model_id(path):
    stem = Path(path).name[:-5] if str(path).lower().endswith(".gguf") else Path(path).name
    m = re.search(r"-(\d{5})-of-(\d{5})$", stem)
    return stem[:m.start()] if m else stem


def local_files():
    """Every GGUF model under models/ (first parts only for split ones): {id: path}."""
    out = {}
    files = []
    if MODELS_DIR.is_dir():
        luke_gguf._walk(MODELS_DIR, 1, files)
    for p in sorted(files):
        m = SPLIT_RE.search(p.name)
        if m and m.group(1) != "00001":
            continue
        if p.name.lower().startswith(("mmproj", "ggml-vocab")) or ".cache" in p.parts:
            continue
        out.setdefault(_model_id(p), p)
    return out


def local_models():
    files = local_files()
    running = {j.get("model_id") for j in _JOBS.values() if j["kind"] == "model" and j["state"] == "running"}
    out = []
    for mid, p in files.items():
        rec = next((r for r in RECOMMENDED if r["id"] == mid), None)
        try:
            size = p.stat().st_size
            m = SPLIT_RE.search(p.name)
            if m:
                size = sum(x.stat().st_size for x in p.parent.glob(p.name[:m.start()] + "-*-of-" + m.group(2) + ".gguf"))
        except OSError:
            continue
        out.append({"id": mid, "repo": rec["repo"] if rec else p.parent.name, "file": p.name, "size_gb": round(size / 1e9, 2),
                    "ready": True, "downloading": mid in running})
    for mid in running - set(files):
        rec = next((r for r in RECOMMENDED if r["id"] == mid), {})
        out.append({"id": mid, "repo": rec.get("repo", ""), "file": rec.get("file", ""), "size_gb": round(rec.get("bytes", 0) / 1e9, 2),
                    "ready": False, "downloading": True})
    return out


def model_path(model_id):
    """The file for a local model id (models/), or None."""
    return local_files().get(str(model_id or ""))


def recommended(hw=None):
    hw = hw or hardware()
    vram = ((hw.get("gpu") or {}).get("vram_gb")) or 0
    ram = hw.get("ram_gb") or 0
    out = []
    for r in RECOMMENDED:
        fits = (vram >= r["min_vram_gb"] and r["min_vram_gb"] > 0) or (r["min_vram_gb"] == 0 and ram >= r["min_ram_gb"]) or \
            (not vram and ram >= r["min_ram_gb"] and r["bytes"] < 3e9)       # on the processor alone: only the small ones
        out.append({"id": r["id"], "repo": r["repo"], "file": r["file"], "size_gb": round(r["bytes"] / 1e9, 2),
                    "min_vram_gb": r["min_vram_gb"], "min_ram_gb": r["min_ram_gb"], "note": r["note"], "fits": bool(fits),
                    "fit": luke_gguf.fit(r["bytes"] / 1e9, hw)})
    best = [x for x in out if x["fits"]]
    if best:
        best[-1]["best"] = True            # the largest that fits
    return out


HF_DEFAULT = "https://huggingface.co"


def hf_base():
    return (HF_ENDPOINT or HF_DEFAULT).rstrip("/")


class _NoAuthAcrossHosts(urllib.request.HTTPRedirectHandler):
    """Follow Hugging Face's redirects to its storage, but never carry the token to another host."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new is not None and urllib.parse.urlparse(newurl).hostname != urllib.parse.urlparse(req.full_url).hostname:
            new.headers.pop("Authorization", None)
            new.unredirected_hdrs.pop("Authorization", None)
        return new


def _hf_open(url, token, timeout=60, data=None):
    h = {"User-Agent": UA}
    if token:
        h["Authorization"] = "Bearer " + token
    if data is not None:
        h["Content-Type"] = "application/json"
    req = urllib.request.Request(url, headers=h, data=data)
    return urllib.request.build_opener(_NoAuthAcrossHosts).open(req, timeout=timeout)


def _hf_download(repo, file, local_dir, token, j):
    """One file from Hugging Face's resolve address into local_dir, streamed with progress.

    Luke's server runs huggingface_hub in offline mode (HF_HUB_OFFLINE=1, set for the speech models, process-wide), so
    its downloader would refuse; flipping that for the whole process would let other threads reach the network. The
    address is the one huggingface_hub builds (hf_hub_url); the token goes only to Hugging Face's own host."""
    try:
        from huggingface_hub import hf_hub_url
        url = hf_hub_url(repo, file, endpoint=hf_base())
    except Exception:  # noqa: BLE001
        url = f"{hf_base()}/{repo}/resolve/main/{urllib.parse.quote(file)}"
    dest = Path(local_dir) / file
    if Path(local_dir).resolve() not in dest.resolve().parents:
        raise RuntimeError("refused: that would be outside the models folder")
    part = dest.with_name(dest.name + ".part")
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        with _hf_open(url, token) as r, open(part, "wb") as out:
            size = int(r.headers.get("Content-Length") or 0)
            if size and j["total_bytes"] < j.get("base", 0) + size:
                j["total_bytes"] = j.get("base", 0) + size
            for block in iter(lambda: r.read(1 << 20), b""):
                out.write(block)
                j["done_bytes"] += len(block)
                if j.get("cancel"):
                    raise RuntimeError("stopped")
    except urllib.error.HTTPError as e:
        part.unlink(missing_ok=True)
        if e.code in (401, 403):
            raise RuntimeError("Hugging Face refused: this model is gated or private. Accept its terms on its page, add "
                               "your Hugging Face token, then try again.") from None
        if e.code == 404:
            raise RuntimeError("Hugging Face has no such repository or file.") from None
        raise RuntimeError(f"Hugging Face answered with an error ({e.code}).") from None
    except BaseException:
        part.unlink(missing_ok=True)
        raise
    part.replace(dest)
    return str(dest)


def _hf_sha(repo, file, token):
    """Hugging Face's own SHA-256 of an LFS file (its paths-info API), or '' when it cannot be read."""
    try:
        body = json.dumps({"paths": [file], "expand": False}).encode()
        with _hf_open(f"{hf_base()}/api/models/{repo}/paths-info/main", token, 20, body) as r:
            info = json.loads(r.read(1_000_000))
        lfs = (info[0] or {}).get("lfs") if isinstance(info, list) and info else None
        return str((lfs or {}).get("oid") or (lfs or {}).get("sha256") or "")
    except Exception:  # noqa: BLE001
        return ""


def check_download(repo, file):
    """'' when this repo/file may be downloaded, else why not (no path out of models/, only *.gguf)."""
    repo, file = str(repo or "").strip(), str(file or "").strip()
    if not REPO_RE.match(repo) or ".." in repo:
        return "That isn't a Hugging Face repository name (owner/name)."
    if not FILE_RE.match(file) or ".." in file.split("/") or "\\" in file:
        return "Only a .gguf file from the repository can be downloaded."
    return ""


def _model_job(j, repo, file):
    token = luke_secrets.get("hf_token")
    local_dir = (MODELS_DIR / repo.split("/", 1)[1]).resolve()
    if MODELS_DIR.resolve() not in local_dir.parents:
        raise RuntimeError("refused: that would be outside the models folder")
    m = SPLIT_RE.search(file)
    files = [file] if not m else [file[:m.start()] + f"-{i:05d}-of-{m.group(2)}.gguf" for i in range(1, int(m.group(2)) + 1)]
    rec = next((r for r in RECOMMENDED if r["repo"] == repo and r["file"] == file), None)
    if rec:
        j["total_bytes"] = rec["bytes"]
    checked = True
    for f in files:
        j["lines"].append(f"downloading {f}")
        j["base"] = j["done_bytes"]
        got = Path(_hf_download(repo, f, local_dir, token, j)).resolve()
        if MODELS_DIR.resolve() not in got.parents or not got.name.lower().endswith(".gguf"):
            got.unlink(missing_ok=True)
            raise RuntimeError("refused: the download landed outside the models folder")
        j["done_bytes"] = j["base"] + got.stat().st_size
        want = rec["sha256"] if rec and f == file else _hf_sha(repo, f, token)
        if want:
            j["lines"].append(f"checking {f}")
            h = hashlib.sha256()
            with open(got, "rb") as fh:
                for block in iter(lambda: fh.read(1 << 22), b""):
                    h.update(block)
            if h.hexdigest() != want.lower():
                got.unlink(missing_ok=True)
                raise RuntimeError(f"{f} did not match Hugging Face's checksum; it was deleted")
        else:
            checked = False
        try:
            luke_gguf.read_header(got)
        except (luke_gguf.NotGGUF, OSError, struct.error):
            got.unlink(missing_ok=True)
            raise RuntimeError(f"{f} is not a GGUF model file; it was deleted") from None
    j["total_bytes"] = max(j["total_bytes"], j["done_bytes"])
    j["checked"] = checked
    log(f"model downloaded: {repo}/{file}")


# ---------------------------------------------------------------- Claude Code
def claude_state():
    import luke_claude
    login = any(j["kind"] == "claude_login" and j["state"] == "running" for j in _JOBS.values())
    st = luke_claude.status(fresh=login and time.time() - luke_claude._STATUS["t"] > 3)
    return {"installed": bool(st.get("available")), "signed_in": bool(st.get("signed_in")),
            "subscription": bool(st.get("subscription")), "plan": st.get("plan") or "", "error": st.get("error") or ""}


def _install_job(j):
    cmd = CLAUDE_INSTALL["windows" if luke_platform.WINDOWS else "posix"]
    j["lines"].append("running Anthropic's installer: " + cmd[-1])
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True,
                         encoding="utf-8", errors="replace", creationflags=luke_platform.NO_WINDOW)
    for line in p.stdout:
        line = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", line).strip()
        if line:
            j["lines"] = (j["lines"] + [line[:200]])[-40:]
    if p.wait(timeout=900):
        raise RuntimeError("the installer stopped with an error: " + (j["lines"][-1] if j["lines"] else "no output"))
    import luke_claude
    luke_claude._STATUS["t"] = 0
    if not luke_claude.available():
        raise RuntimeError("the installer finished, but Claude Code was not found where it installs")
    log("Claude Code installed with Anthropic's installer")


def _login_job(j):
    import luke_claude
    prog = luke_claude.program()
    if not prog:
        raise RuntimeError("Claude Code is not installed")
    env = luke_claude._env()
    if luke_platform.WINDOWS:                      # its own console: it may ask which way to sign in
        p = subprocess.Popen([prog, "auth", "login"], env=env, creationflags=subprocess.CREATE_NEW_CONSOLE)
        j["lines"].append("a Claude Code window opened; finish signing in in your browser")
        p.wait(timeout=900)
    else:
        p = subprocess.Popen([prog, "auth", "login"], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             stdin=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace", start_new_session=True)
        for line in p.stdout:
            u = re.search(r"https://(?:claude\.ai|console\.anthropic\.com|platform\.claude\.com)/\S+", line)
            if u and not j.get("url"):
                j["url"] = u.group(0)
                j["lines"].append("open the sign-in page in your browser")
        p.wait(timeout=900)
    luke_claude._STATUS["t"] = 0
    if not claude_state()["signed_in"]:
        raise RuntimeError("Claude Code is not signed in yet")


# ---------------------------------------------------------------- providers
def provider_ready(prov, p=None, need_model=True):
    """'' when `prov` can answer now (as far as can be told without asking it), else a sentence."""
    p = p or luke_prefs.load()
    if prov == "claude_code":
        st = claude_state()
        if not st["installed"]:
            return "Claude Code is not installed."
        if not st["signed_in"]:
            return "Claude Code is not signed in."
        return "" if st["subscription"] else "Claude Code is signed in with an API key, not a Claude account."
    if prov == "anthropic_api":
        import luke_claude
        return luke_claude.why_not() if p.get("provider") == "anthropic_api" else (
            "" if luke_secrets.is_set("anthropic_api_key") and luke_claude.available() else
            "No Anthropic API key is stored." if luke_claude.available() else "Claude Code is not installed.")
    if prov == "local":
        exe, _ = llama_server()
        if not exe:
            return "llama-server is not downloaded yet."
        if p.get("local_path"):
            return "" if Path(p["local_path"]).is_file() else "The chosen model file is gone."
        return "" if model_path(p.get("local_model")) else "No local model is chosen."
    return luke_providers.why_not(prov, p)


def switch(d):
    """POST /setup/provider. -> (ok, error)."""
    prov = str(d.get("provider") or "")
    if prov not in luke_prefs.PROVIDERS:
        return False, "That is not a provider I know."
    if prov in luke_providers.OFFERED and not luke_providers.OFFERED[prov][0]:
        return False, luke_providers.OFFERED[prov][1]
    p = luke_prefs.load()
    new = {"provider": prov}
    if prov == "local":
        if d.get("local_path"):
            lp = Path(str(d["local_path"])).expanduser()
            try:
                lp = lp.resolve(strict=True)
            except OSError:
                return False, "That model file doesn't exist."
            if not lp.is_file() or not _looks_gguf(lp) or luke_gguf._is_link(lp) or _too_broad_file(lp):
                return False, "That isn't a GGUF model file I can use."
            new.update(local_path=str(lp), local_model="")
        elif d.get("local_model") is not None:
            if not model_path(d.get("local_model")):
                return False, "That model isn't downloaded."
            new.update(local_model=str(d["local_model"]), local_path="")
        elif not p.get("local_path") and not model_path(p.get("local_model")):
            ready = list(local_files())
            if not ready:
                return False, "No local model is downloaded yet."
            new["local_model"] = ready[0]
    elif prov == "openai_compatible":
        kind = str(d.get("compat_kind") or (kind_of(d["base_url"]) if d.get("base_url") else "") or p.get("compat_kind") or "")
        if kind not in ("openrouter", "ollama", "lmstudio", "custom"):
            return False, "Choose OpenRouter, Ollama, LM Studio or a custom address."
        new["compat_kind"] = kind
        if kind == "custom":
            base = str(d.get("base_url") or p.get("compat_base") or "").strip().rstrip("/")
            why = luke_providers.check_base(base)
            if why:
                return False, why
            new["compat_base"] = base
        if d.get("model"):
            new["compat_model"] = str(d["model"])[:200]
        elif kind != p.get("compat_kind"):
            new["compat_model"] = ""
    elif prov in ("openai_api", "gemini_api") and d.get("model"):
        new[prov.split("_")[0] + "_model"] = str(d["model"])[:200]
    trial = dict(p, **new)
    if prov == "openai_compatible" and not trial.get("compat_model"):
        ms, _ = luke_providers.models(prov, trial)
        if ms:
            trial["compat_model"] = new["compat_model"] = ms[0]["id"]
    why = provider_ready(prov, trial)
    if why:
        return False, why
    old = p.get("provider")
    why = _keep(**new)
    if why:
        return False, why
    _changed(old, prov)
    return True, ""


def _keep(**kw):
    """luke_prefs.put() for a route -> "" when saved, else the sentence to show (1.3.1: nothing is called saved that is not)."""
    try:
        luke_prefs.put(**kw)
    except OSError as e:
        log(f"settings not saved ({type(e).__name__})")
        return "I couldn't save that: my settings file can't be written just now. Try again in a moment."
    return ""


def _looks_gguf(p):
    try:
        with open(p, "rb") as f:
            return f.read(4) == luke_gguf.MAGIC
    except OSError:
        return False


def _too_broad_file(p):
    try:
        import luke_files
        return luke_files.too_broad(Path(p).parent) and len(Path(p).parts) <= 3
    except Exception:  # noqa: BLE001
        return False


def _changed(old, new):
    log(f"provider: {old} -> {new}")
    try:
        import luke_claude
        luke_claude.drop()                           # a waiting process was started for the other provider
    except Exception:  # noqa: BLE001
        pass
    try:
        import luke_learn
        luke_learn.provider_changed(old, new)        # what another service was told is never learned from afterwards
    except Exception:  # noqa: BLE001
        pass
    if SRV is not None and hasattr(SRV, "provider_changed"):
        SRV.provider_changed(old, new)


def _validate_provider(value):
    """luke_prefs' check when the provider is set by voice (/brain/prefs): the same rules as /setup/provider."""
    if value in luke_providers.OFFERED and not luke_providers.OFFERED[value][0]:
        return False, luke_providers.OFFERED[value][1]
    p = luke_prefs.load()
    if value == "local" and not p.get("local_path") and not model_path(p.get("local_model")):
        if not local_files():
            return False, "No local model is downloaded yet."
    why = provider_ready(value, dict(p, provider=value, local_model=p.get("local_model") or next(iter(local_files()), "")))
    return (False, why) if why else (True, "")


def _on_pref(key, old, new):
    if key == "provider":
        p = luke_prefs.load()
        if new == "local" and not p.get("local_path") and not model_path(p.get("local_model")):
            luke_prefs.put(local_model=next(iter(local_files()), ""))
        _changed(old, new)


# ---------------------------------------------------------------- OpenAI-compatible presets, model lists
def presets():
    """The page's presets for openai_compatible: [{id, base_url, running, needs_key, key_url}]. `running`: a server
    answers on this PC (a connection to its port, cached a few seconds); OpenRouter is never "running"."""
    E = luke_providers.ENDPOINTS
    out = [{"id": "openrouter", "base_url": E["openrouter"], "running": False, "needs_key": True,
            "key_url": luke_providers.KEY_PAGES["openrouter"], "key_set": luke_secrets.is_set("openrouter_api_key")},
           {"id": "ollama", "base_url": E["ollama"].rstrip("/") + "/v1", "needs_key": False, "key_url": ""},
           {"id": "lmstudio", "base_url": E["lmstudio"].rstrip("/"), "needs_key": False, "key_url": ""}]
    for x in out[1:]:
        x["running"] = _answering(x["base_url"])
    out.append({"id": "custom", "base_url": luke_prefs.get("compat_base") or "", "running": False, "needs_key": False,
                "key_url": "", "key_set": luke_secrets.is_set("compat_api_key")})
    return out


_PORTS = {}


def _answering(url):
    """Does something accept connections at this address's host and port? (0.3 s at most, cached 5 s)"""
    u = urllib.parse.urlparse(url)
    key = (u.hostname, u.port or (443 if u.scheme == "https" else 80))
    hit = _PORTS.get(key)
    if hit and time.time() - hit[0] < 5:
        return hit[1]
    import socket
    try:
        with socket.create_connection(key, timeout=0.3):
            up = True
    except OSError:
        up = False
    _PORTS[key] = (time.time(), up)
    return up


def kind_of(base_url):
    """openrouter | ollama | lmstudio | custom, from a base URL the page sends."""
    b = str(base_url or "").strip().rstrip("/")
    for x in presets()[:3]:
        if b == x["base_url"].rstrip("/"):
            return x["id"]
    host = (urllib.parse.urlparse(b).hostname or "").lower()
    return "openrouter" if host == "openrouter.ai" else "custom"


_MODEL_CACHE = {}                    # provider (or "openai_compatible:<base>") -> (time, [{id, name}])
_MODEL_BUSY = set()


def cached_models(prov, p=None, wait=False):
    """The provider's own model list, refreshed in the background at most every ten minutes (the state is polled every
    couple of seconds while the wizard is open; it never waits for a provider)."""
    p = p or luke_prefs.load()
    ck = prov + (":" + luke_providers.compat_target(p)[1] if prov == "openai_compatible" else "")
    hit = _MODEL_CACHE.get(ck)
    if hit and time.time() - hit[0] < 600:
        return hit[1]

    def fetch():
        try:
            ms, err = luke_providers.models(prov, p)
            if not err:
                _MODEL_CACHE[ck] = (time.time(), ms)
        finally:
            _MODEL_BUSY.discard(ck)
    if wait:
        _MODEL_BUSY.add(ck)
        fetch()
        return (_MODEL_CACHE.get(ck) or (0, []))[1]
    if ck not in _MODEL_BUSY:
        _MODEL_BUSY.add(ck)
        threading.Thread(target=fetch, daemon=True).start()
    return hit[1] if hit else []


def folders():
    """Folders where models usually are that exist on this PC (Ollama's, LM Studio's, Downloads), written out in full."""
    cands = ["~/.ollama/models", "~/.lmstudio/models", "~/.cache/lm-studio/models", "~/models", "~/Downloads"]
    if luke_platform.LINUX:
        cands.insert(1, "/usr/share/ollama/.ollama/models")
    if luke_platform.WINDOWS and os.environ.get("OLLAMA_MODELS"):
        cands.insert(0, os.environ["OLLAMA_MODELS"])
    out = []
    for c in cands:
        q = Path(c).expanduser()
        if q.is_dir() and str(q) not in out:
            out.append(str(q))
    return out


# ---------------------------------------------------------------- the state
def _hf_user():
    tok = luke_secrets.get("hf_token")
    if not tok:
        return ""
    fp = hashlib.sha256(tok.encode()).hexdigest()
    if _HF_USER["for"] == fp and time.time() - _HF_USER["t"] < 3600:
        return _HF_USER["v"]
    return _HF_USER["v"] if _HF_USER["for"] == fp else ""


def _steps(p):
    prof = {}
    try:
        prof = SRV.load_profile() if SRV is not None else {}
    except Exception:  # noqa: BLE001
        pass
    mic = False
    try:
        mic = any((HERE / "voice_check").glob("*/result.json"))
    except OSError:
        pass
    phone = False
    try:
        import luke_phone
        phone = bool(luke_phone.devices_public())
    except Exception:  # noqa: BLE001
        pass
    return {"profile": bool(prof.get("address")), "model": not provider_ready(p.get("provider"), p), "mic": mic, "phone": phone}


def state():
    p = luke_prefs.load()
    hw = hardware()
    exe, build = llama_server()
    cc = claude_state()
    prov = p.get("provider")
    compat_kind, compat_base, _ = luke_providers.compat_target(p)
    providers = {}
    for k in luke_prefs.PROVIDERS:
        offered, why = luke_providers.OFFERED.get(k, (True, ""))
        x = {"offered": offered, "installed": None, "signed_in": False, "plan": "", "key_set": False, "connected": False,
             "models": [], "model": "", "base_url": "", "presets": [], "ready": False, "why": why}
        if offered:
            x["why"] = provider_ready(k, p)
            x["ready"] = not x["why"]
        if k in ("claude_code", "anthropic_api"):
            x["installed"] = cc["installed"]
        if k == "claude_code":
            x.update(signed_in=cc["signed_in"], plan=cc["plan"], connected=cc["signed_in"] and cc["subscription"])
        elif k == "anthropic_api":
            x.update(key_set=luke_secrets.is_set("anthropic_api_key"), key_url=luke_providers.KEY_PAGES["anthropic_api"])
            x["connected"] = x["key_set"]
        elif k in ("openai_api", "gemini_api"):
            x.update(key_set=luke_secrets.is_set(luke_providers.SECRET_OF[k]), model=luke_providers.model_of(k, p),
                     key_url=luke_providers.KEY_PAGES[k])
            x["connected"] = x["key_set"]
            if x["key_set"]:
                x["models"] = cached_models(k, p)
        elif k == "openai_compatible":
            x.update(presets=presets(), model=p.get("compat_model") or "", kind=p.get("compat_kind") or "",
                     base_url=compat_base if p.get("compat_kind") else "")
            x["key_set"] = luke_secrets.is_set("openrouter_api_key" if compat_kind == "openrouter" else "compat_api_key")
            if p.get("compat_kind") and (compat_kind == "openrouter" and x["key_set"] or compat_kind != "openrouter" and compat_base):
                x["models"] = cached_models(k, p)
                x["connected"] = bool(x["models"]) or (compat_kind != "openrouter" and _answering(compat_base))
        elif k == "local":
            x.update(installed=bool(exe), model=p.get("local_model") or "", connected=bool(exe))
            x["models"] = [{"id": m["id"], "name": m["id"]} for m in local_models() if m["ready"]]
        providers[k] = x
    return {
        "done": is_done(),
        "provider": prov,
        "provider_error": provider_ready(prov, p),
        "steps": _steps(p),
        "hardware": {"os": hw["os"], "ram_gb": hw["ram_gb"], "gpu": ({"name": hw["gpu"]["name"], "vram_gb": hw["gpu"]["vram_gb"]}
                                                                    if hw.get("gpu") else None)},
        "claude_code": {"installed": cc["installed"], "signed_in": cc["signed_in"], "plan": cc["plan"]},
        "anthropic_api": {"key_set": providers["anthropic_api"]["key_set"]},
        "huggingface": {"token_set": luke_secrets.is_set("hf_token"), "user": _hf_user()},
        "local": {"server": {"installed": bool(exe), "build": build}, "models": local_models(), "recommended": recommended(hw),
                  "local_model": p.get("local_model") or "", "local_path": p.get("local_path") or "", "folders": folders(),
                  "model": p.get("local_model") or "", "path": p.get("local_path") or ""},
        "providers": providers,
        "secrets_in": luke_secrets.where(),
        "jobs": [job_public(j) for j in _JOBS.values() if j["state"] == "running"],
    }


def is_done():
    v = luke_prefs.get("setup")
    if v == "":
        decide()
        v = luke_prefs.get("setup")
    return v == "done"


def decide():
    """Once, for an install from before the wizard: done when the profile has a name and the provider works. Never while
    nobody is chosen to answer (luke_prefs.unchosen: a settings file that could not be read)."""
    if luke_prefs.unchosen():
        return
    if _DECIDE["done"] or "setup" in luke_prefs.raw() and luke_prefs.raw().get("setup") in ("done", "open"):
        return
    _DECIDE["done"] = True
    try:
        prof = SRV.load_profile() if SRV is not None else {}
    except Exception:  # noqa: BLE001
        prof = {}
    p = luke_prefs.load()
    ok = bool(prof.get("address")) and not provider_ready(p.get("provider"), p)
    if _keep(setup="done" if ok else "open"):
        return
    log("an existing install: " + ("set up already, the wizard is not shown" if ok else "the wizard will be shown"))


# ---------------------------------------------------------------- routes
def page_get(h, path, q):
    import luke_term
    if not luke_term.check(h, path):
        return luke_term._deny(h)
    if path.startswith("/setup/tailscale/"):                 # "Connect my phone" (1.3.1, luke_tailscale.py)
        import luke_tailscale
        return luke_tailscale.page_get(h, path, q)
    if path == "/setup/state":
        return luke_term._json(h, state())
    if path == "/setup/fixes":                   # what the doctor can fix after a yes (luke_fix.py, 1.3.1)
        import luke_fix
        return luke_term._json(h, luke_fix.page_fixes())
    if path == "/setup/job":
        with _JOBS_LOCK:
            j = _JOBS.get((q.get("id") or [""])[0][:20])
        return luke_term._json(h, job_public(j), 200 if j else 404)
    if path == "/setup/models":
        prov = (q.get("provider") or [""])[0][:40]
        p = luke_prefs.load()
        kind = (q.get("kind") or [""])[0][:20]
        if kind in ("openrouter", "ollama", "lmstudio", "custom"):
            p = dict(p, compat_kind=kind, compat_base=(q.get("base_url") or [p.get("compat_base") or ""])[0][:400].rstrip("/"))
            if kind == "custom" and luke_providers.check_base(p["compat_base"]):
                return luke_term._json(h, {"ok": False, "models": [], "error": luke_providers.check_base(p["compat_base"])})
        ms, err = luke_providers.models(prov, p)
        ids = [m["id"] for m in ms]
        chosen = {"openai_api": p.get("openai_model"), "gemini_api": p.get("gemini_model"),
                  "openai_compatible": p.get("compat_model")}.get(prov) or luke_providers.pick_default(prov, ids)
        return luke_term._json(h, {"ok": not err, "models": ms, "chosen": chosen, "error": err})
    return luke_term._json(h, {"error": "not_found"}, 404)


def page_post(h, path):
    import luke_term
    if not luke_term.check(h, path) or "application/json" not in (h.headers.get("Content-Type") or ""):
        return luke_term._deny(h)
    try:
        n = int(h.headers.get("Content-Length") or 0)
    except ValueError:
        n = -1
    if n < 0 or n > 16000:
        return luke_term._json(h, {"ok": False, "error": "too large"}, 413)
    try:
        d = json.loads(h.rfile.read(n) or b"{}") if n else {}
    except ValueError:
        d = {}
    d = d if isinstance(d, dict) else {}
    return luke_term._json(h, post(path, d))


def post(path, d):
    """The POST routes, without HTTP (the tests call this too). -> the JSON answer."""
    if path.startswith("/setup/tailscale/"):                 # "Connect my phone" (1.3.1, luke_tailscale.py)
        import luke_tailscale
        return luke_tailscale.post(path, d)
    if path == "/setup/provider":
        ok, why = switch(d)
        return {"ok": ok, "error": why}
    if path == "/setup/key" and d.get("provider") == "openai_compatible":
        return compat_key(d)
    if path in ("/setup/anthropic/key", "/setup/key"):
        kind = "anthropic_api" if path == "/setup/anthropic/key" else str(d.get("provider") or "")
        if kind not in luke_providers.SECRET_OF:
            return {"ok": False, "error": "That is not a provider that takes a key."}
        key = str(d.get("key") or "").strip()
        ok, why = luke_providers.check_key(kind, key)
        if not ok:
            return {"ok": False, "error": why}
        try:
            where = luke_secrets.put(luke_providers.SECRET_OF[kind], key)
        except (OSError, ValueError):
            return {"ok": False, "error": "I couldn't store the key on this PC."}
        log(f"{kind} key checked and stored ({where})")
        out = {"ok": True, "error": "", "stored_in": where}
        if kind in ("openai_api", "gemini_api"):
            out["models"] = cached_models(kind, wait=True)
        return out
    if path == "/setup/key/forget" and d.get("provider") == "openai_compatible":
        d = dict(d, provider="openrouter" if luke_prefs.get("compat_kind") == "openrouter" else "custom")
    if path in ("/setup/anthropic/forget", "/setup/key/forget"):
        kind = "anthropic_api" if path == "/setup/anthropic/forget" else str(d.get("provider") or "")
        if kind not in luke_providers.SECRET_OF:
            return {"ok": False, "error": "That is not a provider that takes a key."}
        gone = luke_secrets.forget(luke_providers.SECRET_OF[kind])
        log(f"{kind} key forgotten")
        return {"ok": True, "forgotten": gone}
    if path == "/setup/hf/token":
        tok = str(d.get("token") or "").strip()
        if not re.fullmatch(r"hf_[A-Za-z0-9]{20,200}", tok):
            return {"ok": False, "user": "", "error": "That doesn't look like a Hugging Face token (it starts with hf_)."}
        user, why = hf_whoami(tok)
        if why:
            return {"ok": False, "user": "", "error": why}
        try:
            luke_secrets.put("hf_token", tok)
        except (OSError, ValueError):
            return {"ok": False, "user": "", "error": "I couldn't store the token on this PC."}
        _HF_USER.update(t=time.time(), v=user, **{"for": hashlib.sha256(tok.encode()).hexdigest()})
        log("Hugging Face token checked and stored")
        return {"ok": True, "user": user, "error": ""}
    if path == "/setup/hf/forget":
        luke_secrets.forget("hf_token")
        _HF_USER.update(t=0, v="", **{"for": ""})
        return {"ok": True}
    if path == "/setup/claude/login":
        import luke_claude
        if not luke_claude.available():
            return {"ok": False, "error": "Claude Code is not installed yet."}
        j, running = _job("claude_login", "Signing in to Claude Code")
        if running:
            return {"ok": True, "job": running["id"]}
        _run_job(j, _login_job)
        return {"ok": True, "job": j["id"]}
    if path == "/setup/claude/logout":
        return claude_logout()
    if path in ("/setup/cli/install", "/setup/cli/login"):
        prov = str(d.get("provider") or "")
        offered, why = luke_providers.OFFERED.get(prov, (False, "That provider has no program to install or sign in to."))
        return {"ok": False, "error": why or "That is not offered."}           # none is offered (luke_providers.OFFERED)
    if path == "/setup/claude/install":
        import luke_claude
        if luke_claude.available():
            return {"ok": True, "job": None, "installed": True}
        j, running = _job("claude_install", "Installing Claude Code")
        if running:
            return {"ok": True, "job": running["id"]}
        _run_job(j, _install_job)
        return {"ok": True, "job": j["id"]}
    if path == "/setup/local/download":
        repo, file = str(d.get("repo") or "").strip(), str(d.get("file") or "").strip()
        why = check_download(repo, file)
        if why:
            return {"ok": False, "error": why}
        j, running = _job("model", f"{repo}/{file}")
        if running:
            return {"ok": False, "error": "Another model is downloading; wait for it to finish.", "job": running["id"]}
        j["model_id"] = _model_id(file)
        _run_job(j, _model_job, repo, file)
        return {"ok": True, "job": j["id"]}
    if path == "/setup/local/server":
        exe, build = llama_server()
        if exe:
            return {"ok": True, "job": None, "installed": True, "build": build}
        j, running = _job("server", "llama-server")
        if running:
            return {"ok": True, "job": running["id"]}
        _run_job(j, _server_job)
        return {"ok": True, "job": j["id"]}
    if path == "/setup/local/scan":
        return scan(d.get("path"))
    if path == "/setup/fix":                     # one fix the user pressed (luke_fix.py checks again first)
        import luke_fix
        return luke_fix.page_fix(d, SRV)
    if path == "/setup/done":
        why = _keep(setup="done")
        return {"ok": False, "error": why} if why else {"ok": True}
    if path == "/setup/reset":
        why = _keep(setup="open")
        return {"ok": False, "error": why} if why else {"ok": True}
    return {"ok": False, "error": "not_found"}


def compat_key(d):
    """POST /setup/key {provider: openai_compatible, base_url, key?}: OpenRouter's key is checked and kept; for Ollama,
    LM Studio or a custom address the server is asked for its models (a custom key, if given, is kept after it works).
    Who answers is not changed: while one of these is in use its address stays, and /setup/provider brings the new one."""
    base = str(d.get("base_url") or "").strip().rstrip("/")
    key = str(d.get("key") or "").strip()
    kind = kind_of(base) if base else (luke_prefs.get("compat_kind") or "")
    if kind == "openrouter":
        if not key and not luke_secrets.is_set("openrouter_api_key"):
            return {"ok": False, "error": "OpenRouter needs a key."}
        if key:
            ok, why = luke_providers.check_key("openrouter", key)
            if not ok:
                return {"ok": False, "error": why}
            luke_secrets.put("openrouter_api_key", key)
            log("openrouter key checked and stored")
    elif kind in ("ollama", "lmstudio", "custom"):
        if kind == "custom":
            why = luke_providers.check_base(base)
            if why:
                return {"ok": False, "error": why}
    else:
        return {"ok": False, "error": "Choose OpenRouter, Ollama, LM Studio or a custom address."}
    trial = dict(luke_prefs.load(), compat_kind=kind, compat_base=base if kind == "custom" else "")
    if kind == "custom" and key:
        if not luke_providers.KEY_SHAPE["custom"].match(key):
            return {"ok": False, "error": "That doesn't look like a key."}
        luke_secrets.put("compat_api_key", key)               # needed to ask for the list; forgotten again if it fails
    ms, err = luke_providers.models("openai_compatible", trial)
    if err and kind != "openrouter":
        if kind == "custom" and key:
            luke_secrets.forget("compat_api_key")
        return {"ok": False, "error": err}
    why = "" if trial.get("provider") == "openai_compatible" else _keep(compat_kind=kind, compat_base=trial["compat_base"])
    if why:
        return {"ok": False, "error": why}
    _MODEL_CACHE["openai_compatible:" + luke_providers.compat_target(trial)[1]] = (time.time(), ms)
    return {"ok": True, "error": "", "models": ms, "kind": kind}


def claude_logout():
    """POST /setup/claude/logout: `claude auth logout` (Settings > Model > Sign Out). Claude Code removes its own login."""
    import luke_claude
    prog = luke_claude.program()
    if not prog:
        return {"ok": False, "error": "Claude Code is not installed."}
    try:
        r = subprocess.run([prog, "auth", "logout"], capture_output=True, text=True, timeout=60, env=luke_claude._env(),
                           stdin=subprocess.DEVNULL, creationflags=luke_platform.NO_WINDOW)
    except (OSError, subprocess.SubprocessError) as e:
        return {"ok": False, "error": f"Claude Code could not be asked ({type(e).__name__})."}
    luke_claude._STATUS["t"] = 0
    log("Claude Code signed out (claude auth logout)")
    return {"ok": r.returncode == 0, "error": "" if r.returncode == 0 else "Claude Code did not sign out."}


def hf_whoami(tok):
    """(user name, '') or ('', why), from Hugging Face's whoami-v2 (what huggingface_hub's whoami() calls)."""
    try:
        with _hf_open(f"{hf_base()}/api/whoami-v2", tok, 20) as r:
            info = json.loads(r.read(1_000_000))
        return str(info.get("name") or ""), ""
    except urllib.error.HTTPError as e:
        return "", "Hugging Face refused that token." if e.code in (401, 403) else f"Hugging Face answered with an error ({e.code})."
    except (OSError, ValueError):
        return "", "I couldn't reach Hugging Face to check the token."


SUGGEST = {
    "Windows": ["~/.ollama/models", "~/.lmstudio/models", "~/.cache/lm-studio/models", "~/models"],
    "macOS": ["~/.ollama/models", "~/.lmstudio/models", "~/.cache/lm-studio/models", "~/models"],
    "Linux": ["~/.ollama/models", "/usr/share/ollama/.ollama/models", "~/.lmstudio/models", "~/.cache/lm-studio/models", "~/models"],
}


def suggestions():
    return [str(Path(s).expanduser()) for s in SUGGEST.get(luke_platform.SYSTEM, []) if Path(s).expanduser().is_dir()]


def scan(path):
    """POST /setup/local/scan {path}: the GGUF models in that folder."""
    raw = str(path or "").strip().strip('"')
    if not raw:
        return {"ok": False, "models": [], "suggest": suggestions(), "error": "Choose a folder."}
    try:
        p = Path(raw).expanduser().resolve(strict=True)
    except OSError:
        return {"ok": False, "models": [], "suggest": suggestions(), "error": "That folder doesn't exist."}
    if not p.is_dir():
        return {"ok": False, "models": [], "error": "That is a file, not a folder."}
    import luke_files
    if luke_files.too_broad(p):
        return {"ok": False, "models": [], "error": "That folder is too broad to search; choose the folder that holds your models."}
    t0 = time.time()
    found = luke_gguf.scan(p, hardware())
    log(f"scanned a folder for models: {len(found)} found in {time.time() - t0:.1f}s")
    return {"ok": True, "models": found, "error": ""}


def enable(srv=None):
    """Called once by the server: hook into luke_prefs (provider set by voice) and decide whether this install is set
    up already (in the background: it asks Claude Code whether it is signed in)."""
    global SRV
    SRV = srv
    luke_prefs.VALIDATORS["provider"] = _validate_provider
    if _on_pref not in luke_prefs.LISTENERS:
        luke_prefs.LISTENERS.append(_on_pref)
    if luke_prefs.get("setup") == "":
        threading.Thread(target=decide, daemon=True).start()
