"""interface\\setup.py's guards, offline: a download is used only when its checksum matches (a wrong file is deleted),
an archive with an entry that would land outside its folder (or a link) is refused before anything is unpacked, a good
archive unpacks, and state_of tells missing / wrong / ok. Files are served from 127.0.0.1 by a stand-in; nothing real.
    python t_setup.py
"""
import hashlib
import http.server
import io
import shutil
import sys
import tarfile
import tempfile
import threading
from pathlib import Path

IFACE = next(p for p in Path(__file__).resolve().parents if (p / "interface" / "luke_server.py").exists()) / "interface"
sys.path.insert(0, str(IFACE))
sys.stdout.reconfigure(encoding="utf-8")
import setup as S  # noqa: E402

ok = bad = 0


def check(c, what):
    global ok, bad
    ok, bad = (ok + 1, bad) if c else (ok, bad + 1)
    print(("ok   " if c else "FAIL ") + what, flush=True)


TMP = Path(tempfile.mkdtemp(prefix="luke-setup-"))
WWW = TMP / "www"
WWW.mkdir()


def tar_bz2(name, entries):
    """entries: list of (member name, bytes or None for a folder, kind) -> a .tar.bz2 in WWW."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:bz2") as t:
        for n, data, kind in entries:
            info = tarfile.TarInfo(n)
            if kind == "dir":
                info.type = tarfile.DIRTYPE
                t.addfile(info)
            elif kind == "link":
                info.type, info.linkname = tarfile.SYMTYPE, "../../outside.txt"
                t.addfile(info)
            else:
                info.size = len(data)
                t.addfile(info, io.BytesIO(data))
    (WWW / name).write_bytes(buf.getvalue())


GOOD = b"model weights\n" * 100
tar_bz2("good.tar.bz2", [("pack", None, "dir"), ("pack/model.onnx", GOOD, "file")])
tar_bz2("escape.tar.bz2", [("pack/model.onnx", GOOD, "file"), ("../../escaped.txt", b"x", "file")])
tar_bz2("link.tar.bz2", [("pack/model.onnx", GOOD, "file"), ("pack/sneaky", None, "link")])
(WWW / "single.bin").write_bytes(GOOD)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(WWW), **k)

    def log_message(self, *a):
        pass


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Quiet)
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{srv.server_address[1]}/"
H = hashlib.sha256(GOOD).hexdigest()


def model(**kw):
    m = {"id": "t", "what": "test", "dir": "voice/t", "files": {"pack/model.onnx": (H, len(GOOD))}}
    m.update(kw)
    return m


try:
    base = TMP / "a"
    m = model(archive=URL + "good.tar.bz2")
    check(S.state_of(m, base) == "missing", "nothing there: missing")
    S.fetch(m, base)
    check(S.state_of(m, base, deep=True) == "ok", "a good archive: unpacked, checksum matches, ok")
    check(not any((base / "voice/t").glob("*.tar.bz2")), "the archive itself is removed after unpacking")
    (base / "voice/t/pack/model.onnx").write_bytes(GOOD[:-1] + b"?")
    check(S.state_of(m, base) == "ok" and S.state_of(m, base, deep=True) == "wrong",
          "a changed file of the same size: only the checksum (--verify) catches it")

    base = TMP / "b"
    try:
        S.fetch(model(archive=URL + "escape.tar.bz2"), base)
        check(False, "an archive entry outside its folder is refused")
    except SystemExit as e:
        check("unsafe" in str(e), "an archive entry outside its folder is refused")
    check(not (TMP / "escaped.txt").exists() and not (base / "voice/t/pack/model.onnx").exists(),
          "... and nothing at all was unpacked, inside or outside")

    try:
        S.fetch(model(archive=URL + "link.tar.bz2"), TMP / "c")
        check(False, "an archive holding a link is refused")
    except SystemExit as e:
        check("unsafe" in str(e), "an archive holding a link is refused")

    base = TMP / "d"
    wrong = model(base=URL, files={"single.bin": ("0" * 64, len(GOOD))})
    try:
        S.fetch(wrong, base)
        check(False, "a download whose checksum does not match is rejected")
    except SystemExit as e:
        check("checksum mismatch" in str(e), "a download whose checksum does not match is rejected")
    check(not (base / "voice/t/single.bin").exists(), "... and the file is deleted, never left for Luke to load")
    right = model(base=URL, files={"single.bin": (H, len(GOOD))})
    S.fetch(right, base)
    check(S.state_of(right, base, deep=True) == "ok", "single files from a base address: fetched and checked")

    check(all(len(d) == 64 and s > 0 for m_ in S.MODELS for d, s in m_["files"].values()), "every real model has a full checksum and a size")
    check(all(u.startswith("https://") for m_ in S.MODELS for u in [m_.get("archive") or m_.get("base")]), "every real address is https")
    check(all(("/resolve/main/" not in (m_.get("base") or "")) for m_ in S.MODELS), "Hugging Face files come from a fixed revision, never main")
finally:
    srv.shutdown()
    shutil.rmtree(TMP, ignore_errors=True)
print(f"{ok} passed, {bad} failed")
sys.exit(1 if bad else 0)
