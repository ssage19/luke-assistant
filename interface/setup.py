"""First-run setup for Luke. Standard library only, so it runs on a bare Python 3.11 before anything is installed.

    Windows:       py -3.11 interface\\setup.py
    Linux, macOS:  python3.11 interface/setup.py      (or python3, when that is 3.11)
                   ... everything that is missing: the environment, the speech models, a profile
    --check        say what is there and what is missing; change nothing
    --verify       as --check, and also check every model file against its checksum
    options:  --all-voices (the three extra English voices)  --no-venv  --no-models  --name "Alex"  --models-to <folder>

What it does, in order:
  1. server-venv: a Python 3.11 environment beside this file, with requirements.txt installed.
  2. Speech models, from their publishers at fixed revisions. Every file is checked against the checksum recorded here
     (taken from the copies Luke has run on since 2026-12-13) before it is used; a file that does not match is deleted.
  3. Your profile: "My Assistant Profile.md" in the folder above this one, with how Luke should address you.
     Personal: git never sees it.
  4. A report on Claude Code and Node.js, and what you may want to switch on next.
Nothing outside Luke's folder is changed. The hooks, the away guard, the desktop shortcut and the phone stay separate
steps you choose (each has its own installer and its own undo).
"""
import argparse
import hashlib
import shutil
import subprocess
import sys
import tarfile
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import luke_platform  # noqa: E402  (standard library only, like this file)

VENV = HERE / "server-venv"
WIN = luke_platform.WINDOWS
SELF = "py -3.11 interface\\setup.py" if WIN else "python3.11 interface/setup.py"
UA = "luke-setup/1"
PIPER = "https://huggingface.co/rhasspy/piper-voices/resolve/614fc090ceb399b07c52e6c9e4c8cc6523a44b9f/en/"
WHISPER = "https://huggingface.co/Systran/faster-whisper-base.en/resolve/3d3d5dee26484f91867d81cb899cfcf72b96be6c/"
SHERPA = "https://github.com/k2-fsa/sherpa-onnx/releases/download/"

# id, what it is for, folder (under interface\), and either an archive (unpacked into the folder) or single files from a
# base address. "files" = every file that is checked: path inside the folder -> (sha256, size).
MODELS = [
    {"id": "speech", "what": "hearing you: Parakeet TDT 0.6B v2 (NVIDIA, CC-BY-4.0), on this PC",
     "dir": "voice/stt/parakeet-tdt-0.6b-v2-int8", "archive": SHERPA + "asr-models/sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8.tar.bz2",
     "files": {
         "sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8/encoder.int8.onnx": ("92a10bd9c23936ea0566c29f963bc57c2a5df4261b6a8921c39abea66557ca8b", 652282309),
         "sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8/decoder.int8.onnx": ("4d097bae3bac5c96018d5293ba39f1b657296102b142affda40378f38b020f41", 7257753),
         "sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8/joiner.int8.onnx": ("77a29f3e5ac7d37074e0af465391b80f314015d5b97f0f90c6c7767f1d56f428", 1739080),
         "sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8/tokens.txt": ("ec182b70dd42113aff6c5372c75cac58c952443eb22322f57bbd7f53977d497d", 9384)}},
    {"id": "wake", "what": "the wake phrase \"Luke, wake up\": Whisper base.en (OpenAI, MIT), faster-whisper format",
     "dir": "voice/stt/base.en", "base": WHISPER,
     "files": {
         "config.json": ("f3bc3821e9fc76a27bae538e11ae5b677dcdd352b4600429ce7951d398569aeb", 2227),
         "model.bin": ("2a166925539a16005f14ff328359f9b9adb9dc4fb631bb3b227526862e93e2ef", 145216508),
         "tokenizer.json": ("929c5252409436dce1b38a75d1abbcb5e132d170d8e324e4e04ed915fa2d22df", 2128466),
         "vocabulary.txt": ("ff77588746d3a2595d32ab5b69ffd7b95ce2441ac57533cb66fc3eb575a115cf", 422309)}},
    {"id": "kokoro", "what": "Luke's voices: Kokoro 82M (Apache-2.0), British and American",
     "dir": "voice/kokoro", "archive": SHERPA + "tts-models/kokoro-multi-lang-v1_0.tar.bz2",
     "files": {
         "kokoro-multi-lang-v1_0/model.onnx": ("b40f62b166ac8164b0627ef48a0b358eda0985e272fb03ef5252e7206305da11", 325560556),
         "kokoro-multi-lang-v1_0/tokens.txt": ("6ebb6bb288f20f3ae8d004d3c2ca27697da27c037d75e81a60e2a6a663f95425", 687),
         "kokoro-multi-lang-v1_0/voices.bin": ("1c5a5b983d3d50d8586d437a51f3faa2da7919ce76a013c081e65671a3447c29", 28200960)}},
    {"id": "alan", "what": "the default voice: Piper \"Alan\" (British)",
     "dir": "voice/models", "base": PIPER + "en_GB/alan/medium/",
     "files": {
         "en_GB-alan-medium.onnx": ("149984ff0aedb53d9d5a0051f5ce5d0532bca5237d7a8f16ec624d4d98904dd1", 63221984),
         "en_GB-alan-medium.onnx.json": ("7031e69a78c5341023de991664157704abc5c2e1e8068cdf0e91c7338fcfe685", 6251)}},
    {"id": "ryan", "extra": True, "what": "Piper \"Ryan\" (American)", "dir": "voice/models", "base": PIPER + "en_US/ryan/high/",
     "files": {
         "en_US-ryan-high.onnx": ("b3990d7606e183ec8dbfba70a4607074f162de1a0c412e0180d1ff60bb154eca", 120786792),
         "en_US-ryan-high.onnx.json": ("c6d3b98f08315cb4bebf0d49d50fc4ff491b503c64b940cd3d5ca28543b48011", 4166)}},
    {"id": "joe", "extra": True, "what": "Piper \"Joe\" (American)", "dir": "voice/models", "base": PIPER + "en_US/joe/medium/",
     "files": {
         "en_US-joe-medium.onnx": ("abf4b998e34045cbd00eaf050de2de620f81ded6eb8b85a24b022a1c2b3f08d2", 63221984),
         "en_US-joe-medium.onnx.json": ("9b91a652090ffa8a49e36569afa9acc8ead2b3a22a950e8e6ca11914f3e85d56", 6284)}},
    {"id": "norman", "extra": True, "what": "Piper \"Norman\" (American)", "dir": "voice/models", "base": PIPER + "en_US/norman/medium/",
     "files": {
         "en_US-norman-medium.onnx": ("b9739443232a80a59c7d18810dd856899bf16a7964725f5ab81ea49b1351cb71", 63531379),
         "en_US-norman-medium.onnx.json": ("6c2db7f558a4a8deb9fe822583c1c5105f6c4e834dd0f9de8ad17a888ee9fe1d", 4968)}},
]

PROFILE_TEMPLATE = """# My Assistant Profile

Luke reads this before every reply. Keep it short and true; edit it whenever you like.
It never leaves this PC unless you switch on "Share my profile with Claude" in Luke's Settings.

Address the user as **{address}**.

## Work
- What I do:
- What I'm building right now:

## How I like answers
- Short and spoken, unless I ask for more.
"""


def say(line=""):
    print(line, flush=True)


def sha256(path, size_hint=0):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 22), b""):
            h.update(block)
    return h.hexdigest()


def state_of(m, base, deep=False):
    """'ok' | 'missing' | 'wrong' for one model; with deep the checksums are compared, else only the sizes."""
    d = base / m["dir"]
    for rel, (digest, size) in m["files"].items():
        p = d / rel
        if not p.is_file():
            return "missing"
        if p.stat().st_size != size or (deep and sha256(p) != digest):
            return "wrong"
    return "ok"


def download(url, dest):
    """To dest + '.part', then renamed. Shows progress; resumes nothing (a failed download starts again)."""
    part = dest.with_name(dest.name + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r, open(part, "wb") as out:
        total = int(r.headers.get("Content-Length") or 0)
        got, t0, shown = 0, time.time(), 0.0
        for block in iter(lambda: r.read(1 << 20), b""):
            out.write(block)
            got += len(block)
            if time.time() - shown > 1.0 or got == total:
                shown = time.time()
                pct = f"{100 * got / total:5.1f}%" if total else ""
                rate = got / max(0.1, time.time() - t0) / 1e6
                print(f"\r      {dest.name}: {got / 1e6:7.1f} MB {pct} ({rate:4.1f} MB/s)   ", end="", flush=True)
    print()
    part.replace(dest)


def safe_extract(archive, into):
    """Unpack a .tar.bz2, refusing anything that is not a plain file or folder, or that would land outside `into`."""
    into = into.resolve()
    with tarfile.open(archive, "r:bz2") as t:
        members = t.getmembers()
        for mem in members:
            target = (into / mem.name).resolve()
            if not (mem.isfile() or mem.isdir()) or (target != into and into not in target.parents):
                raise SystemExit(f"refused: the archive holds an unsafe entry ({mem.name!r}); nothing was unpacked")
        if hasattr(tarfile, "data_filter"):
            # Python's own "data" filter as well (3.11.4+): on Linux and macOS it also gives folders ordinary
            # permissions, whatever mode the archive recorded, and never sets special bits.
            t.extractall(into, members=members, filter="data")
        else:
            t.extractall(into, members=members)


def fetch(m, base):
    d = base / m["dir"]
    d.mkdir(parents=True, exist_ok=True)
    if m.get("archive"):
        arc = d / m["archive"].rsplit("/", 1)[1]
        download(m["archive"], arc)
        say("      unpacking…")
        try:
            safe_extract(arc, d)
        finally:
            arc.unlink(missing_ok=True)
    else:
        for rel in m["files"]:
            download(m["base"] + rel, d / rel)
    bad = []
    for rel, (digest, size) in m["files"].items():
        p = d / rel
        if not p.is_file() or p.stat().st_size != size or sha256(p) != digest:
            bad.append(rel)
            if p.is_file():
                p.unlink()
    if bad:
        raise SystemExit(f"      checksum mismatch for {', '.join(bad)}: the files were deleted. Try again later; if it "
                         "keeps happening the publisher changed them, and the checksums in setup.py need a look.")
    say("      checked: every file matches its checksum")


def venv_python():
    """server-venv's Python: Scripts\\python.exe on Windows, bin/python on Linux and macOS."""
    return luke_platform.venv_python(VENV)


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def tool_version(name, arg="--version"):
    exe = shutil.which(name)
    if not exe:
        return None
    try:
        return (run([exe, arg], timeout=20).stdout or "").strip().splitlines()[0]
    except Exception:  # noqa: BLE001
        return "found, but it did not answer"


def find_profile():
    for folder in (ROOT, HERE):
        hit = sorted(folder.glob("*Assistant Profile*.md"))
        if hit:
            return hit[0]
    return None


def main():
    ap = argparse.ArgumentParser(description="Set Luke up on this PC.")
    ap.add_argument("--check", action="store_true", help="report only; change nothing")
    ap.add_argument("--verify", action="store_true", help="report, and check every model file's checksum")
    ap.add_argument("--all-voices", action="store_true", help="also the three extra English voices")
    ap.add_argument("--no-venv", action="store_true", help="leave the Python environment alone")
    ap.add_argument("--no-models", action="store_true", help="leave the speech models alone")
    ap.add_argument("--name", help="how Luke should address you (asked if not given)")
    ap.add_argument("--no-profile", action="store_true",
                    help="leave the profile to Luke's first-run wizard (install.bat and install.sh use this)")
    ap.add_argument("--models-to", help="put the models under this folder instead of interface/ (for testing)")
    a = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")      # Windows consoles default to an old code page
    except Exception:  # noqa: BLE001
        pass
    report = a.check or a.verify
    base = Path(a.models_to).resolve() if a.models_to else HERE
    say(f"Luke setup — {ROOT}\n")

    # 1. the environment
    say("1. Python environment (" + ("interface\\server-venv" if WIN else "interface/server-venv") + ")")
    if sys.version_info[:2] != (3, 11):
        say(f"   note: this is Python {sys.version.split()[0]}; Luke is built and tested on 3.11 ({SELF})")
    if venv_python().exists():
        say("   ready" + ("" if report or a.no_venv else "; checking the packages"))
        if not (report or a.no_venv):
            r = run([str(venv_python()), "-m", "pip", "install", "-q", "-r", str(HERE / "requirements.txt")])
            say("   packages up to date" if r.returncode == 0 else "   pip failed:\n" + (r.stderr or r.stdout)[-1500:])
    elif report or a.no_venv:
        say("   missing")
    else:
        say("   creating it…")
        r = run([sys.executable, "-m", "venv", str(VENV)])
        if r.returncode:
            raise SystemExit("   could not create it:\n" + (r.stderr or r.stdout)[-1500:] + (
                "" if WIN else "\n   (Debian/Ubuntu: sudo apt install python3.11-venv; or make it with uv: "
                "uv venv --seed --python 3.11 interface/server-venv, then run this again)"))
        say("   installing packages (several minutes the first time)…")
        r = run([str(venv_python()), "-m", "pip", "install", "-q", "-r", str(HERE / "requirements.txt")])
        say("   done" if r.returncode == 0 else "   pip failed:\n" + (r.stderr or r.stdout)[-1500:])

    # 2. the speech models
    say("\n2. Speech models (on this PC; nothing you say is sent to a speech service)")
    for m in MODELS:
        if m.get("extra") and not a.all_voices and state_of(m, base) == "missing":
            continue
        st = state_of(m, base, deep=a.verify)
        size = sum(s for _, s in m["files"].values()) / 1e6
        say(f"   {m['id']:7} {st:8} {m['what']} ({size:.0f} MB)")
        if st != "ok" and not (report or a.no_models):
            fetch(m, base)
    if not a.all_voices:
        say("   (three more English voices with --all-voices)")

    # 3. the profile
    say("\n3. Your profile")
    prof = find_profile()
    if prof:
        say(f"   {prof.name} (kept as it is)")
    elif report:
        say("   none yet")
    elif a.no_profile:
        say("   none yet: Luke asks your name when he first opens")
    else:
        address = (a.name or input("   How should Luke address you? (e.g. Alex, or Mr. Smith): ")).strip() or "you"
        dest = ROOT / "My Assistant Profile.md"
        dest.write_text(PROFILE_TEMPLATE.format(address=address), encoding="utf-8")
        say(f"   written: {dest.name}. Fill in the rest whenever you like; Luke reads it at start-up.")

    # 4. what else
    say("\n4. The rest of this PC")
    cc = tool_version("claude")
    say(f"   Claude Code: {cc}" if cc else "   Claude Code: NOT FOUND. Luke thinks with Claude through it: install it, run `claude`"
        " once to sign in, then start Luke.")
    nd = tool_version("node")
    say(f"   Node.js: {nd}" if nd else "   Node.js: not found (needed only to link sessions you open outside Luke)")
    if WIN:
        say("\nNext:\n   interface\\luke.ps1                      start Luke (http://127.0.0.1:8750)\n"
            "   interface\\install_desktop.ps1           a desktop shortcut and Ctrl+Alt+L (optional)\n"
            "   interface\\install_session_events.ps1    sessions you start elsewhere appear on his board (optional; -Remove undoes it)\n"
            "   See README.md for the phone app and away mode.")
    else:
        if not shutil.which("notify-send") and not luke_platform.MAC:
            say("   notify-send: not found (optional: desktop notifications; Debian/Ubuntu: sudo apt install libnotify-bin)")
        if luke_platform.LINUX and not any(Path(d).exists() for d in ("/usr/lib/x86_64-linux-gnu/libportaudio.so.2",
                                                                       "/usr/lib/aarch64-linux-gnu/libportaudio.so.2",
                                                                       "/usr/lib64/libportaudio.so.2", "/usr/lib/libportaudio.so.2")):
            say("   PortAudio: not found (only the wake phrase uses the microphone from the server; "
                "Debian/Ubuntu: sudo apt install libportaudio2)")
        say("\nNext:\n   interface/luke.sh                                  start Luke (http://127.0.0.1:8750); "
            "interface/luke.sh stop stops him\n"
            "   python3 interface/install_session_events.py        sessions you start elsewhere appear on his board "
            "(optional; --remove undoes it)\n"
            "   See README.md for the phone app and away mode. Global hotkeys and the desktop shortcut are Windows only.")


if __name__ == "__main__":
    main()
