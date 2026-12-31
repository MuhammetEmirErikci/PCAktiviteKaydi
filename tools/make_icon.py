"""assets/app.ico ve assets/app.png dosyalarını üretir (Pillow gerekir).

Kullanım:  python tools/make_icon.py
"""

from __future__ import annotations

import math
import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"
S = 1024


def hex2rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def build_icon() -> Image.Image:
    bg = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    px = bg.load()
    top = hex2rgb("#2a1f5c")
    mid = hex2rgb("#171033")
    bot = hex2rgb("#090714")
    for y in range(S):
        fy = y / (S - 1)
        if fy < 0.45:
            base = lerp(top, mid, fy / 0.45)
        else:
            base = lerp(mid, bot, (fy - 0.45) / 0.55)
        for x in range(S):
            fx = x / (S - 1)
            v = base
            d1 = math.hypot(fx - 0.18, fy - 0.10)
            g1 = max(0.0, 1.0 - d1 / 0.85)
            v = tuple(min(255, int(v[i] + (150 - v[i]) * 0.22 * g1 * g1)) for i in range(3))
            d2 = math.hypot(fx - 0.92, fy - 0.96)
            g2 = max(0.0, 1.0 - d2 / 0.75)
            v = tuple(min(255, int(v[i] + ((60, 200, 235)[i] - v[i]) * 0.28 * g2 * g2)) for i in range(3))
            px[x, y] = (*v, 255)

    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle([28, 28, S - 28, S - 28], radius=225, fill=255)
    base = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    base.paste(bg, (0, 0), mask)

    sheen = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(sheen).ellipse([-180, -560, S + 180, int(S * 0.52)], fill=(255, 255, 255, 46))
    sheen.putalpha(Image.composite(sheen.getchannel("A"), Image.new("L", (S, S), 0), mask))
    base = Image.alpha_composite(base, sheen)

    border = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    bd = ImageDraw.Draw(border)
    bd.rounded_rectangle([34, 34, S - 34, S - 34], radius=220, outline=(255, 255, 255, 78), width=10)
    bd.rounded_rectangle([46, 46, S - 46, S - 46], radius=210, outline=(170, 160, 255, 30), width=4)
    base = Image.alpha_composite(base, border)

    cx = cy = S / 2
    R = S * 0.285
    TH = S * 0.082
    c_purple = hex2rgb("#8b6cff")
    c_blue = hex2rgb("#4aa8ff")
    c_cyan = hex2rgb("#22d3ee")

    ring = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring)
    steps = 360
    for i in range(steps):
        a0 = -90 + i * 360 / steps
        a1 = a0 + 360 / steps + 0.8
        t = i / (steps - 1)
        if t < 0.55:
            col = lerp(c_purple, c_blue, t / 0.55)
        else:
            col = lerp(c_blue, c_cyan, (t - 0.55) / 0.45)
        rd.arc([cx - R, cy - R, cx + R, cy + R], start=a0, end=a1, fill=(*col, 255), width=int(TH))

    glow = ring.filter(ImageFilter.GaussianBlur(34))
    glow.putalpha(glow.getchannel("A").point(lambda a: int(a * 0.85)))
    base = Image.alpha_composite(base, glow)
    base = Image.alpha_composite(base, ring)

    hi = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    r_hi = R + TH * 0.22
    ImageDraw.Draw(hi).arc(
        [cx - r_hi, cy - r_hi, cx + r_hi, cy + r_hi],
        start=195, end=320, fill=(255, 255, 255, 150), width=int(TH * 0.16),
    )
    base = Image.alpha_composite(base, hi)

    DOT = S * 0.102
    dot = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(dot).ellipse([cx - DOT, cy - DOT, cx + DOT, cy + DOT], fill=(255, 107, 157, 255))
    dglow = dot.filter(ImageFilter.GaussianBlur(38))
    dglow.putalpha(dglow.getchannel("A").point(lambda a: int(a * 0.8)))
    base = Image.alpha_composite(base, dglow)
    base = Image.alpha_composite(base, dot)

    ImageDraw.Draw(base).ellipse(
        [cx - DOT * 0.52, cy - DOT * 0.62, cx + DOT * 0.10, cy - DOT * 0.10],
        fill=(255, 255, 255, 120),
    )
    return base


def main() -> None:
    icon = build_icon()
    sizes = [256, 128, 64, 48, 32, 16]
    images = []
    for s in sizes:
        small = icon.resize((s, s), Image.LANCZOS)
        images.append(
            small.quantize(colors=32, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
            .convert("RGBA")
        )
    os.makedirs(OUT, exist_ok=True)
    images[0].save(OUT / "app.png", optimize=True)
    images[0].save(
        OUT / "app.ico", format="ICO", sizes=[(s, s) for s in sizes],
        append_images=images[1:], optimize=True,
    )
    print("Simge üretildi:", OUT / "app.ico", OUT / "app.png")


if __name__ == "__main__":
    main()
