"""What a GGUF model file says about itself, and the GGUF models in a folder (2026-12-18, "A folder of models").

read_header(path) reads only the file's header (the key/value metadata and the tensor list; never the weights) and gives
the architecture, the model's own name, the parameter count and the quantisation. scan(folder) finds every *.gguf under
a folder (at most four levels down, symbolic links and junctions never followed), plus Ollama's store when the folder is
one (its manifests name the GGUF blobs, which have no extension), and says for each whether it fits this PC.
Standard library only. Nothing here writes, and a file that is not a GGUF is simply passed over.
"""
import json
import os
import re
import stat
import struct
from pathlib import Path

MAGIC = b"GGUF"
MAX_KV = 20000                       # more key/value pairs than any real model has: a damaged or hostile file
MAX_STR = 1 << 24                    # 16 MB for one string: the same
MAX_TENSORS = 200000
MAX_DEPTH = 4
MAX_FILES = 400
# llama.cpp's LLAMA_FTYPE values (general.file_type) and the names the files themselves use.
FTYPE = {0: "F32", 1: "F16", 2: "Q4_0", 3: "Q4_1", 7: "Q8_0", 8: "Q5_0", 9: "Q5_1", 10: "Q2_K", 11: "Q3_K_S", 12: "Q3_K_M",
         13: "Q3_K_L", 14: "Q4_K_S", 15: "Q4_K_M", 16: "Q5_K_S", 17: "Q5_K_M", 18: "Q6_K", 19: "IQ2_XXS", 20: "IQ2_XS",
         21: "Q2_K_S", 22: "IQ3_XS", 23: "IQ3_XXS", 24: "IQ1_S", 25: "IQ4_NL", 26: "IQ3_S", 27: "IQ3_M", 28: "IQ2_S",
         29: "IQ2_M", 30: "IQ4_XS", 31: "IQ1_M", 32: "BF16", 36: "TQ1_0", 37: "TQ2_0", 38: "MXFP4_MOE"}
QUANT_IN_NAME = re.compile(r"(?i)(?<![A-Z0-9])(I?Q\d(?:_[A-Z0-9]+)*|BF16|F16|F32|MXFP4(?:_MOE)?)(?![A-Z0-9])")
SPLIT = re.compile(r"-(\d{5})-of-(\d{5})$")
# value types: (struct format, size) for the fixed-size ones
FIXED = {0: ("<B", 1), 1: ("<b", 1), 2: ("<H", 2), 3: ("<h", 2), 4: ("<I", 4), 5: ("<i", 4), 6: ("<f", 4), 7: ("<?", 1),
         10: ("<Q", 8), 11: ("<q", 8), 12: ("<d", 8)}
WANT = ("general.architecture", "general.name", "general.basename", "general.size_label", "general.file_type",
        "general.parameter_count")


class NotGGUF(ValueError):
    pass


class _R:
    def __init__(self, f, v1):
        self.f, self.v1 = f, v1

    def read(self, n):
        b = self.f.read(n)
        if len(b) != n:
            raise NotGGUF("the file ends inside its header")
        return b

    def u32(self):
        return struct.unpack("<I", self.read(4))[0]

    def u64(self):
        return struct.unpack("<Q", self.read(8))[0]

    def count(self):                  # version 1 wrote counts and string lengths as 32-bit
        return self.u32() if self.v1 else self.u64()

    def string(self, keep=True):
        n = self.count()
        if n > MAX_STR:
            raise NotGGUF("a string in the header is implausibly long")
        if not keep:
            self.f.seek(n, os.SEEK_CUR)
            return None
        return self.read(n).decode("utf-8", "replace")

    def value(self, t, keep=True):
        if t in FIXED:
            fmt, size = FIXED[t]
            if not keep:
                self.f.seek(size, os.SEEK_CUR)
                return None
            return struct.unpack(fmt, self.read(size))[0]
        if t == 8:
            return self.string(keep)
        if t == 9:
            it, n = self.u32(), self.count()
            if n > 1 << 28:
                raise NotGGUF("an array in the header is implausibly long")
            if it in FIXED:
                self.f.seek(FIXED[it][1] * n, os.SEEK_CUR)
            else:
                for _ in range(n):
                    self.value(it, keep=False)
            return None
        raise NotGGUF(f"unknown value type {t}")


def read_header(path):
    """-> {architecture, name, params, params_label, quant, context} (missing ones None). Raises NotGGUF."""
    with open(path, "rb") as f:
        if f.read(4) != MAGIC:
            raise NotGGUF("not a GGUF file")
        version = struct.unpack("<I", f.read(4))[0]
        if version not in (1, 2, 3):
            raise NotGGUF(f"GGUF version {version} is not one I can read")
        r = _R(f, version == 1)
        n_tensors, n_kv = r.count(), r.count()
        if n_kv > MAX_KV or n_tensors > MAX_TENSORS:
            raise NotGGUF("the header is implausibly large")
        kv = {}
        for _ in range(n_kv):
            key = r.string()
            t = r.u32()
            keep = key in WANT or key.endswith(".context_length")
            val = r.value(t, keep)
            if keep:
                kv[key] = val
        params = kv.get("general.parameter_count")
        if not isinstance(params, int):
            params = 0                # counted from the tensor list: every tensor's element count
            for _ in range(n_tensors):
                r.string(keep=False)
                nd = r.u32()
                if nd > 8:
                    raise NotGGUF("a tensor with too many dimensions")
                n = 1
                for _ in range(nd):
                    n *= r.u64()
                r.read(12)            # type (u32) and offset (u64)
                params += n
    arch = kv.get("general.architecture")
    ft = kv.get("general.file_type")
    return {"architecture": arch if isinstance(arch, str) else None,
            "name": next((kv[k] for k in ("general.name", "general.basename") if isinstance(kv.get(k), str)), None),
            "params": params or None,
            "params_label": kv.get("general.size_label") if isinstance(kv.get("general.size_label"), str) else label(params),
            "quant": FTYPE.get(ft) if isinstance(ft, int) else None,
            "context": kv.get(f"{arch}.context_length") if isinstance(kv.get(f"{arch}.context_length"), int) else None}


def label(n):
    if not n:
        return None
    return f"{n / 1e9:.1f}B".replace(".0B", "B") if n >= 1e9 else f"{round(n / 1e6)}M"


def quant_from_name(name):
    m = QUANT_IN_NAME.findall(Path(name).stem)
    return m[-1].upper() if m else None


def fit(size_gb, hw):
    """'gpu' (all on the graphics card), 'split' (part on the card, part in memory: slower), 'cpu' (no card: in memory,
    slow), or 'too_big'. hw = {ram_gb, gpu: {vram_gb}|None}. Room is left for the context and the system."""
    need = size_gb * 1.15 + 0.8
    vram = ((hw or {}).get("gpu") or {}).get("vram_gb") or 0
    ram = (hw or {}).get("ram_gb") or 0
    if vram and need <= vram:
        return "gpu"
    if vram and need <= vram + max(0.0, ram - 6) * 0.7:
        return "split"
    if not vram and need <= max(0.0, ram - 4) * 0.8:
        return "cpu"
    return "too_big"


def _entry(path, size, hw, name=None, store=None):
    info = {}
    try:
        info = read_header(path)
    except (NotGGUF, OSError, struct.error):
        if store:
            return None
        info = {}
    gb = round(size / 1e9, 2)
    f = fit(gb, hw)
    return {"path": str(path), "name": name or info.get("name") or Path(path).stem, "size_gb": gb, "format": "gguf",
            "architecture": info.get("architecture"), "params": info.get("params_label"),
            "quant": info.get("quant") or quant_from_name(Path(path).name), "fit": f, "fits": f != "too_big",
            **({"store": store} if store else {})}


def _is_link(p):
    try:
        st = os.lstat(p)
    except OSError:
        return True
    if stat.S_ISLNK(st.st_mode):
        return True
    return bool(getattr(st, "st_file_attributes", 0) & 0x400)      # FILE_ATTRIBUTE_REPARSE_POINT: a junction


def _walk(root, depth, out, stores=None):
    if depth > MAX_DEPTH or len(out) >= MAX_FILES:
        return
    try:
        items = sorted(os.scandir(root), key=lambda e: e.name.lower())
    except OSError:
        return
    for e in items:
        if len(out) >= MAX_FILES:
            return
        if _is_link(e.path):
            continue
        if e.is_dir(follow_symlinks=False):
            if e.name.startswith(".") and e.name not in (".ollama", ".lmstudio", ".cache") or e.name in ("node_modules", "__pycache__"):
                continue
            if stores is not None and e.name == "manifests" and os.path.isdir(os.path.join(root, "blobs")):
                stores.append(Path(root))              # an Ollama store met on the way (its blobs have no .gguf name)
                continue
            _walk(e.path, depth + 1, out, stores)
        elif e.is_file(follow_symlinks=False) and e.name.lower().endswith(".gguf"):
            out.append(Path(e.path))


def ollama_store(folder):
    """The Ollama models folder at or right under `folder` (it holds manifests/ and blobs/), or None."""
    folder = Path(folder)
    for c in (folder, folder / "models", folder / ".ollama" / "models"):
        if (c / "manifests").is_dir() and (c / "blobs").is_dir() and not _is_link(c):
            return c
    return None


def ollama_models(store, hw):
    out = []
    man = store / "manifests"
    for root, dirs, files in os.walk(man):
        dirs[:] = [d for d in dirs if not _is_link(os.path.join(root, d))]
        if len(Path(root).relative_to(man).parts) > 4:
            continue
        for fn in files:
            mp = Path(root) / fn
            try:
                if mp.stat().st_size > 1_000_000 or _is_link(mp):
                    continue
                m = json.loads(mp.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            layer = next((x for x in (m.get("layers") or []) if isinstance(x, dict)
                          and x.get("mediaType") == "application/vnd.ollama.image.model"), None)
            dg = str((layer or {}).get("digest") or "")
            if not re.fullmatch(r"sha256:[0-9a-f]{64}", dg):
                continue
            blob = store / "blobs" / dg.replace(":", "-")
            if not blob.is_file() or _is_link(blob):
                continue
            rel = mp.relative_to(man).parts            # registry.ollama.ai / library / qwen3 / 8b
            name = (rel[-2] if len(rel) >= 3 and rel[-3] == "library" else "/".join(rel[1:-1])) + ":" + rel[-1]
            e = _entry(blob, blob.stat().st_size, hw, name=name, store="ollama")
            if e:
                out.append(e)
    return out


def scan(folder, hw):
    """-> list of entries (see _entry). Split models are listed once, by their first part, with every part's size."""
    folder = Path(folder)
    files = []
    stores = []
    _walk(folder, 1, files, stores)
    out, seen = [], set()
    for p in files:
        m = SPLIT.search(p.stem)
        if m and m.group(1) != "00001":
            continue
        size = p.stat().st_size
        if m:
            base = p.stem[:m.start()]
            parts = [p.with_name(f"{base}-{i:05d}-of-{m.group(2)}.gguf") for i in range(1, int(m.group(2)) + 1)]
            if not all(x.is_file() for x in parts):
                continue
            size = sum(x.stat().st_size for x in parts)
        if p.name.lower().startswith(("mmproj", "ggml-vocab")):
            continue                   # vision projectors and vocabularies are not models to talk to
        e = _entry(p, size, hw, name=(p.stem[:m.start()] if m else None))
        if e and str(p) not in seen:
            seen.add(str(p))
            out.append(e)
    for store in dict.fromkeys([s for s in [ollama_store(folder)] if s] + stores):
        out += ollama_models(store, hw)
    return out
