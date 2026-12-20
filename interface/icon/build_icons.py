"""Make every icon from LUKE's logo (2026-12-18): the word LUKE in outlined rounded letters over a ring, white on a
transparent background (`interface/icon/luke-mark.png`, made with an image tool).

    python interface\\icon\\build_icons.py          (needs Pillow and numpy; the system Python has them)

The mark is cut from its alpha (nothing else in the artwork is kept), centred, and placed on LUKE's blue tile
(near-black, #1C1C1E at the top left to #000000, with a faint light behind the ring: the mark as the page shows it) at the size each platform wants:
    interface/icon/luke-icon-1024.png             the rounded app icon (master)
    interface/ui/luke.ico                         PC window, taskbar, desktop shortcut (16-256 px)
    interface/ui/favicon.png                      the page's tab icon
    interface/ui/logo-mark.png                    the toolbar's mark: white on transparent, used as a CSS mask so it
                                                  takes the text colour in light and dark
    interface/phone_web/icons/icon-192.png, icon-512.png     the web app (rounded, purpose "any")
    interface/phone_web/icons/maskable-512.png    full-bleed, the mark inside the 80 % safe circle
    interface/phone_web/icons/apple-touch-icon.png  180 px full-bleed (iOS rounds it itself)
    interface/phone_web/icons/badge-72.png        the mark alone, white (notification badge)
    android/app/src/main/res/drawable-nodpi/ic_launcher_fg.png   adaptive foreground (and the themed icon): the mark
                                                  inside the 66 % safe zone of a 432 px canvas
    android/app/src/main/res/drawable-nodpi/ic_stat_luke.png     notification icon: the mark alone, white
    interface/icon/sizes-preview.png              the icon at real sizes, to check by eye (git-ignored)
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
IFACE = ROOT / "interface"
SRC = HERE / "luke-mark.png"
RADIUS = 0.225                                    # the tile's corner radius as a share of its side


def mark():
    """The white mark, trimmed to its own box, as an RGBA image (white, alpha = the artwork's alpha)."""
    a = Image.open(SRC).convert("RGBA").getchannel("A")
    a = a.point(lambda v: 0 if v < 8 else v)     # drop near-invisible dust
    box = a.getbbox()
    a = a.crop(box)
    out = Image.new("RGBA", a.size, (255, 255, 255, 0))
    out.putalpha(a)
    return out


def tile(side, rounded=True):
    """LUKE's tile: near-black with a faint light behind the centre (2026-12-19: the user chose black and white)."""
    y, x = np.mgrid[0:side, 0:side] / (side - 1)
    t = (x + y) / 2                                                   # 0 at the top left, 1 at the bottom right
    stops = [(0.0, (0x1C, 0x1C, 0x1E)), (0.5, (0x0E, 0x0E, 0x10)), (1.0, (0x00, 0x00, 0x00))]
    rgb = np.zeros((side, side, 3))
    for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
        k = np.clip((t - t0) / (t1 - t0), 0, 1)[..., None]
        sel = ((t >= t0) & (t <= t1))[..., None]
        rgb = np.where(sel, np.array(c0) * (1 - k) + np.array(c1) * k, rgb)
    d = np.hypot(x - 0.5, y - 0.5)
    rgb = rgb + (np.clip(1 - d / 0.45, 0, 1) ** 2)[..., None] * 14        # a faint light behind the ring
    im = Image.fromarray(np.clip(rgb, 0, 255).astype("uint8"), "RGB").convert("RGBA")
    if rounded:
        big = 4 * side
        m = Image.new("L", (big, big), 0)
        ImageDraw.Draw(m).rounded_rectangle((0, 0, big - 1, big - 1), radius=int(RADIUS * big), fill=255)
        im.putalpha(m.resize((side, side), Image.LANCZOS))
    return im


def place(canvas, mk, width_share):
    """Centre the mark on the canvas at width_share of its width (keeping the mark's own proportions)."""
    side = canvas.size[0]
    w = round(side * width_share)
    h = round(mk.size[1] * w / mk.size[0])
    m = mk.resize((w, h), Image.LANCZOS)
    if side <= 64:                                                    # small sizes: a hair of sharpening keeps it crisp
        m = m.filter(ImageFilter.UnsharpMask(radius=0.6, percent=60, threshold=0))
    canvas.alpha_composite(m, ((side - w) // 2, (side - h) // 2))
    return canvas


def icon(side, rounded=True, share=0.74):
    return place(tile(side, rounded), mark(), share)


def alone(side, share):
    return place(Image.new("RGBA", (side, side), (255, 255, 255, 0)), mark(), share)


def main():
    if not SRC.exists():
        raise SystemExit(f"no logo at {SRC}")
    mk = mark()
    master = icon(1024)
    master.save(HERE / "luke-icon-1024.png", optimize=True)
    # the .ico: each size drawn on its own, so the small ones are sharpened, not just shrunk
    sizes = (16, 20, 24, 32, 40, 48, 64, 128, 256)
    frames = [icon(s) for s in sizes]
    frames[-1].save(IFACE / "ui" / "luke.ico", sizes=[(s, s) for s in sizes], append_images=frames[:-1])
    icon(64).save(IFACE / "ui" / "favicon.png", optimize=True)
    # the toolbar: the mark at 2x of its 34 px height, white on transparent (the page colours it through a CSS mask)
    h = 96
    mk.resize((round(mk.size[0] * h / mk.size[1]), h), Image.LANCZOS).save(IFACE / "ui" / "logo-mark.png", optimize=True)
    web = IFACE / "phone_web" / "icons"
    for s in (192, 512):
        icon(s).save(web / f"icon-{s}.png", optimize=True)
    icon(512, rounded=False, share=0.62).save(web / "maskable-512.png", optimize=True)        # inside the 80 % circle
    icon(180, rounded=False, share=0.70).convert("RGB").save(web / "apple-touch-icon.png", optimize=True)
    alone(72, 0.92).save(web / "badge-72.png", optimize=True)
    res = ROOT / "android" / "app" / "src" / "main" / "res" / "drawable-nodpi"
    res.mkdir(parents=True, exist_ok=True)
    alone(432, 0.58).save(res / "ic_launcher_fg.png", optimize=True)                         # 66 % safe zone = 288 px
    alone(96, 0.94).save(res / "ic_stat_luke.png", optimize=True)
    # the phone apps' headers: the mark alone, white, coloured by the app (as the PC toolbar does)
    hm = mk.resize((round(mk.size[0] * 96 / mk.size[1]), 96), Image.LANCZOS)
    hm.save(res / "luke_mark.png", optimize=True)
    hm.save(web / "mark.png", optimize=True)
    sheet = Image.new("RGBA", (16 + 24 + 32 + 48 + 64 + 128 + 7 * 12, 140), (30, 30, 30, 255))
    x = 12
    for s in (16, 24, 32, 48, 64, 128):
        sheet.alpha_composite(icon(s), (x, 70 - s // 2))
        x += s + 12
    sheet.save(HERE / "sizes-preview.png")
    print("written: master, luke.ico, favicon, logo-mark, web icons (any, maskable, apple-touch, badge), Android fg + stat")


if __name__ == "__main__":
    main()
