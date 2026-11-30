# -*- coding: utf-8 -*-
"""
Genere les 8 damiers UV de l'outil UV Straighten (images originales, libres).

    python dev/gen_uv_checkers.py  -> jerem_toolbox/resources/uv_checkers/*.png
"""
import colorsys
import os

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "jerem_toolbox", "resources", "uv_checkers")
S = 1024


def font(size):
    try:
        return ImageFont.truetype("DejaVuSans-Bold.ttf", size)
    except OSError:
        return ImageFont.load_default()


def checker(n, c1, c2):
    im = Image.new("RGB", (S, S), c1)
    d = ImageDraw.Draw(im)
    s = S // n
    for y in range(n):
        for x in range(n):
            if (x + y) % 2:
                d.rectangle((x * s, y * s, (x + 1) * s - 1, (y + 1) * s - 1), fill=c2)
    return im


def labeled():
    """Grille 8x8 coloree, chaque case nommee A1..H8 (reperer les inversions)."""
    n = 8
    s = S // n
    im = Image.new("RGB", (S, S))
    d = ImageDraw.Draw(im)
    f = font(36)
    for y in range(n):
        for x in range(n):
            h = (x / float(n) + y / float(n * 3)) % 1.0
            r, g, b = colorsys.hsv_to_rgb(h, 0.55, 0.9 if (x + y) % 2 else 0.7)
            d.rectangle((x * s, y * s, (x + 1) * s - 1, (y + 1) * s - 1),
                        fill=(int(r * 255), int(g * 255), int(b * 255)))
            label = "%s%d" % ("ABCDEFGH"[x], n - y)
            d.text((x * s + s // 2, y * s + s // 2), label, fill=(20, 20, 20), font=f, anchor="mm")
    return im


def arrows():
    """Fleches vers le haut : montre les UV tournees ou retournees."""
    im = checker(8, (70, 70, 70), (110, 110, 110))
    d = ImageDraw.Draw(im)
    s = S // 8
    for y in range(8):
        for x in range(8):
            cx, cy = x * s + s // 2, y * s + s // 2
            col = (240, 90, 80) if (x + y) % 2 else (90, 200, 240)
            d.polygon([(cx, cy - 40), (cx - 26, cy), (cx - 10, cy), (cx - 10, cy + 40),
                       (cx + 10, cy + 40), (cx + 10, cy), (cx + 26, cy)], fill=col)
            d.text((cx + 30, cy + 26), "R" if x % 2 else "F", fill=(230, 230, 230), font=font(22))
    return im


def grid_lines():
    """Grille fine : ideale pour voir l'etirement."""
    im = Image.new("RGB", (S, S), (235, 235, 235))
    d = ImageDraw.Draw(im)
    for i in range(0, S + 1, 32):
        w = 3 if i % 128 == 0 else 1
        col = (40, 40, 40) if i % 128 == 0 else (150, 150, 150)
        d.line((i, 0, i, S), fill=col, width=w)
        d.line((0, i, S, i), fill=col, width=w)
    return im


def gradient():
    """Degrade U (rouge) / V (vert) : position et direction des UV."""
    im = Image.new("RGB", (S, S))
    px = im.load()
    for y in range(S):
        for x in range(S):
            px[x, y] = (int(x / float(S) * 255), int((S - 1 - y) / float(S) * 255), 60)
    d = ImageDraw.Draw(im)
    for i in range(0, S, 128):
        d.line((i, 0, i, S), fill=(255, 255, 255))
        d.line((0, i, S, i), fill=(255, 255, 255))
    return im


def blocks():
    """Gros blocs de couleur numerotes : lisible de loin."""
    im = Image.new("RGB", (S, S))
    d = ImageDraw.Draw(im)
    n = 4
    s = S // n
    f = font(90)
    k = 0
    for y in range(n):
        for x in range(n):
            r, g, b = colorsys.hsv_to_rgb(k / 16.0, 0.6, 0.85)
            d.rectangle((x * s, y * s, (x + 1) * s - 1, (y + 1) * s - 1),
                        fill=(int(r * 255), int(g * 255), int(b * 255)))
            d.text((x * s + s // 2, y * s + s // 2), str(k + 1), fill=(255, 255, 255), font=f, anchor="mm")
            k += 1
    return im


PATTERNS = [
    ("01_classic_8", lambda: checker(8, (30, 30, 30), (220, 220, 220))),
    ("02_classic_16", lambda: checker(16, (30, 30, 30), (220, 220, 220))),
    ("03_labeled", labeled),
    ("04_arrows", arrows),
    ("05_grid_lines", grid_lines),
    ("06_uv_gradient", gradient),
    ("07_blocks", blocks),
    ("08_warm_cool", lambda: checker(12, (232, 150, 70), (70, 130, 200))),
]


def main():
    if not os.path.isdir(OUT):
        os.makedirs(OUT)
    for name, fn in PATTERNS:
        p = os.path.join(OUT, name + ".png")
        fn().save(p, optimize=True)
        print("->", p, "%d ko" % (os.path.getsize(p) // 1024))


if __name__ == "__main__":
    main()
