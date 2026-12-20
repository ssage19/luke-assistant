"""Draws Luke's icon (the orb from the HUD) and writes ui/luke.ico. Pure standard library; run once."""
import math
import struct
import zlib
from pathlib import Path

OUT = Path(__file__).parent / "ui" / "luke.ico"
GLOW = (191, 232, 255)


def pixel(x, y):
    """Colour at (x, y) in the unit square, as (r, g, b, a) floats 0..1."""
    dx, dy = x - 0.5, y - 0.5
    r = math.hypot(dx, dy)
    # rounded dark tile
    q = max(abs(dx), abs(dy))
    corner = math.hypot(max(abs(dx) - 0.30, 0), max(abs(dy) - 0.30, 0))
    if corner > 0.20 or q > 0.5:
        return (0, 0, 0, 0)
    base = (4 + 14 * (1 - r * 2) ** 2, 7 + 20 * (1 - r * 2) ** 2, 13 + 34 * (1 - r * 2) ** 2)
    light = 0.0
    light = max(light, 1 - abs(r - 0.335) / 0.022)                    # outer ring
    light = max(light, 0.55 * (1 - abs(r - 0.235) / 0.012))           # inner ring
    light = max(light, 1.0 if r < 0.105 else 0.0)                     # core
    light = max(light, 0.5 * math.exp(-((r - 0.105) / 0.06) ** 2) if r >= 0.105 else 0)   # core glow
    ang = math.atan2(dy, dx)
    for a in (0, math.pi / 2, math.pi, -math.pi / 2):                  # four ticks
        d = abs((ang - a + math.pi) % (2 * math.pi) - math.pi)
        if 0.385 < r < 0.44 and d * r < 0.014:
            light = max(light, 0.9)
    light = max(0.0, min(1.0, light))
    return tuple((base[i] * (1 - light) + GLOW[i] * light) / 255 for i in range(3)) + (1.0,)


def render(n, ss=3):
    rows = []
    for py in range(n):
        row = bytearray([0])                                           # PNG filter byte
        for px in range(n):
            acc = [0.0, 0.0, 0.0, 0.0]
            for sy in range(ss):
                for sx in range(ss):
                    c = pixel((px + (sx + 0.5) / ss) / n, (py + (sy + 0.5) / ss) / n)
                    for i in range(3):
                        acc[i] += c[i] * c[3]
                    acc[3] += c[3]
            a = acc[3] / (ss * ss)
            rgb = [acc[i] / acc[3] if acc[3] else 0 for i in range(3)]
            row += bytes(int(round(v * 255)) for v in rgb) + bytes([int(round(a * 255))])
        rows.append(bytes(row))
    raw = b"".join(rows)

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")


sizes = [256, 64, 48, 32, 16]
pngs = [render(n) for n in sizes]
head = struct.pack("<HHH", 0, 1, len(sizes))
offset = 6 + 16 * len(sizes)
entries = b""
for n, png in zip(sizes, pngs):
    entries += struct.pack("<BBBBHHII", n % 256, n % 256, 0, 0, 1, 32, len(png), offset)
    offset += len(png)
OUT.write_bytes(head + entries + b"".join(pngs))
print("wrote", OUT, OUT.stat().st_size, "bytes")
