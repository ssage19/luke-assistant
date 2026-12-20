"""One strip of a frame sequence, to look at the motion at a glance (2026-12-19).

    python montage.py <frames dir> <out.png> [top bottom]     (crop as fractions of the height, e.g. 0.8 1.0)
"""
import os
import sys

from PIL import Image

d, out = sys.argv[1], sys.argv[2]
top, bot = (float(sys.argv[3]), float(sys.argv[4])) if len(sys.argv) > 4 else (0.0, 1.0)
files = sorted(f for f in os.listdir(d) if f.endswith(".png"))
ims = []
for f in files:
    im = Image.open(os.path.join(d, f))
    w, h = im.size
    im = im.crop((0, int(h * top), w, int(h * bot)))
    ims.append(im.resize((im.width // 3, im.height // 3)))
W = sum(i.width for i in ims) + 4 * (len(ims) - 1)
sheet = Image.new("RGB", (W, max(i.height for i in ims)), "#808080")
x = 0
for i in ims:
    sheet.paste(i, (x, 0))
    x += i.width + 4
sheet.save(out)
print(out, sheet.size)
