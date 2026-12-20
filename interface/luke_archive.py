"""Safe unpacking of downloaded archives (2026-12-19; moved out of luke_setup so the updater shares it).

safe_extract(archive, into) unpacks a .zip or .tar.(gz|bz2|xz). Every entry must land inside `into`; a link must point
inside it too and is written as a copy of its target (no link is ever created); devices, fifos and anything else are
refused; nothing is unpacked when one entry is refused. Standard library and luke_platform only.
"""
import os
import re
import shutil
import tarfile
import zipfile
from pathlib import Path

import luke_platform


def _inside(into, name):
    if not name or name.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", name) or "\x00" in name:
        return None
    target = (into / name).resolve()
    return target if (target == into or into in target.parents) else None


def safe_extract(archive, into):
    """Unpack a .zip or .tar.(gz|bz2|xz) into `into`. Every entry must land inside it; a link must be relative and
    point inside it too (it is written as a copy of its target, so no link is ever created); devices, fifos and
    anything else are refused. Nothing is unpacked when one entry is refused."""
    into = Path(into).resolve()
    into.mkdir(parents=True, exist_ok=True)
    links = []
    if zipfile.is_zipfile(archive):
        with zipfile.ZipFile(archive) as z:
            infos = z.infolist()
            for i in infos:
                if _inside(into, i.filename) is None:
                    raise RuntimeError(f"refused: the archive holds an unsafe entry ({i.filename!r}); nothing was unpacked")
                mode = (i.external_attr >> 16) & 0o170000
                if mode == 0o120000:
                    tgt = z.read(i).decode("utf-8", "replace")
                    if tgt.startswith(("/", "\\")) or _inside(into, str(Path(i.filename).parent / tgt)) is None:
                        raise RuntimeError(f"refused: a link that leaves the folder ({i.filename!r}); nothing was unpacked")
                    links.append((i.filename, str(Path(i.filename).parent / tgt)))
                elif mode not in (0, 0o100000, 0o040000):
                    raise RuntimeError(f"refused: an entry that is not a file or folder ({i.filename!r})")
            for i in infos:
                if any(i.filename == ln for ln, _ in links):
                    continue
                dest = _inside(into, i.filename)
                if i.is_dir():
                    dest.mkdir(parents=True, exist_ok=True)
                    continue
                dest.parent.mkdir(parents=True, exist_ok=True)
                with z.open(i) as src, open(dest, "wb") as out:
                    shutil.copyfileobj(src, out)
                if not luke_platform.WINDOWS and (i.external_attr >> 16) & 0o111:
                    os.chmod(dest, 0o755)
    else:
        with tarfile.open(archive, "r:*") as t:
            members = t.getmembers()
            for m in members:
                if _inside(into, m.name) is None:
                    raise RuntimeError(f"refused: the archive holds an unsafe entry ({m.name!r}); nothing was unpacked")
                if m.issym() or m.islnk():
                    tgt = m.linkname if m.islnk() else str(Path(m.name).parent / m.linkname)
                    if m.linkname.startswith(("/", "\\")) or _inside(into, tgt) is None:
                        raise RuntimeError(f"refused: a link that leaves the folder ({m.name!r}); nothing was unpacked")
                    links.append((m.name, tgt))
                elif not (m.isfile() or m.isdir()):
                    raise RuntimeError(f"refused: an entry that is not a file or folder ({m.name!r})")
            plain = [m for m in members if m.isfile() or m.isdir()]
            for m in plain:
                dest = _inside(into, m.name)
                if m.isdir():
                    dest.mkdir(parents=True, exist_ok=True)
                    continue
                dest.parent.mkdir(parents=True, exist_ok=True)
                with t.extractfile(m) as src, open(dest, "wb") as out:
                    shutil.copyfileobj(src, out)
                if not luke_platform.WINDOWS:
                    os.chmod(dest, 0o755 if m.mode & 0o111 else 0o644)
    for _ in range(4):                     # links to links: a few rounds, then whatever is left is dropped
        left = []
        for name, tgt in links:
            src, dest = _inside(into, tgt), _inside(into, name)
            if src and src.is_file():
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dest)
            else:
                left.append((name, tgt))
        links = left
