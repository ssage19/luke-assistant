"""Print architecture, MoE expert counts and quantization type from GGUF headers (reads metadata only)."""
import struct
import sys
from pathlib import Path

# GGUF metadata value types
_FMT = {0: "B", 1: "b", 2: "H", 3: "h", 4: "I", 5: "i", 6: "f", 7: "?", 10: "Q", 11: "q", 12: "d"}
# general.file_type -> llama.cpp ftype name (subset)
FTYPE = {0: "F32", 1: "F16", 2: "Q4_0", 3: "Q4_1", 7: "Q8_0", 8: "Q5_0", 9: "Q5_1", 10: "Q2_K", 11: "Q3_K_S",
         12: "Q3_K_M", 13: "Q3_K_L", 14: "Q4_K_S", 15: "Q4_K_M", 16: "Q5_K_S", 17: "Q5_K_M", 18: "Q6_K",
         19: "IQ2_XXS", 20: "IQ2_XS", 21: "Q2_K_S", 22: "IQ3_XS", 23: "IQ3_XXS", 24: "IQ1_S", 25: "IQ4_NL",
         26: "IQ3_S", 27: "IQ3_M", 28: "IQ2_S", 29: "IQ2_M", 30: "IQ4_XS", 31: "IQ1_M", 32: "BF16"}


def read_str(f):
    (n,) = struct.unpack("<Q", f.read(8))
    return f.read(n).decode("utf-8", "replace")


def read_val(f, t):
    if t == 8:
        return read_str(f)
    if t == 9:
        (et,) = struct.unpack("<I", f.read(4))
        (n,) = struct.unpack("<Q", f.read(8))
        if et in _FMT:  # skip numeric arrays (e.g. token scores) cheaply
            f.seek(n * struct.calcsize("<" + _FMT[et]), 1)
            return f"<array {n}>"
        items = [read_val(f, et) for _ in range(n)]  # string arrays must be walked to skip them
        return items if n < 64 else f"<array {n}>"
    fmt = "<" + _FMT[t]
    return struct.unpack(fmt, f.read(struct.calcsize(fmt)))[0]


def info(path):
    with open(path, "rb") as f:
        assert f.read(4) == b"GGUF", "not a GGUF file"
        _ver, _nt, nkv = struct.unpack("<IQQ", f.read(20))
        kv = {}
        for _ in range(nkv):
            k = read_str(f)
            (t,) = struct.unpack("<I", f.read(4))
            kv[k] = read_val(f, t)
    arch = kv.get("general.architecture", "?")
    experts = kv.get(f"{arch}.expert_count")
    used = kv.get(f"{arch}.expert_used_count")
    ft = kv.get("general.file_type")
    return {
        "arch": arch,
        "moe": f"yes: {experts} experts, {used} active" if experts else "no (dense)",
        "quant": FTYPE.get(ft, f"ftype {ft}"),
        "size_label": kv.get("general.size_label", ""),
    }


if __name__ == "__main__":
    for p in sys.argv[1:]:
        try:
            i = info(p)
            print(f"{Path(p).name[:58]:<60}{i['arch']:<14}{i['quant']:<9}{i['size_label']:<10}{i['moe']}")
        except Exception as e:  # noqa: BLE001
            print(f"{Path(p).name[:58]:<60}ERROR {e}")
