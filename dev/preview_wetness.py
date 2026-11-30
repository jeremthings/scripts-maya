# -*- coding: utf-8 -*-
"""
Apercu HORS MAYA des masques de l'outil Wetness (numpy + Pillow).

Reproduit la logique du reseau de noeuds Arnold (aiNoise fractal + distorsion,
bruit etire a la verticale, fondu depuis le haut de l'objet, longueur variable
par colonne). Ce n'est pas le bruit exact d'Arnold : c'est le meme RECETTE,
pour regler les valeurs par defaut et montrer le look.

    python dev/preview_wetness.py   -> docs/img/wetness_masks.png
"""
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont

RNG = np.random.default_rng(7)
_PERM = RNG.random((256, 256))


def value_noise(x, y):
    """Bruit de valeur 2D lisse, periodique 256."""
    xi, yi = np.floor(x).astype(int), np.floor(y).astype(int)
    xf, yf = x - xi, y - yi
    u, v = xf * xf * (3 - 2 * xf), yf * yf * (3 - 2 * yf)
    def h(i, j):
        return _PERM[i % 256, j % 256]
    a, b = h(xi, yi), h(xi + 1, yi)
    c, d = h(xi, yi + 1), h(xi + 1, yi + 1)
    return (a * (1 - u) + b * u) * (1 - v) + (c * (1 - u) + d * u) * v


def fbm(x, y, octaves=5, lac=2.0, gain=0.5, distortion=0.0):
    """Comme aiNoise : octaves, lacunarity, distortion (warp du domaine)."""
    if distortion:
        wx = fbm(x + 13.1, y + 7.7, 3)
        wy = fbm(x - 5.3, y + 21.4, 3)
        x = x + (wx - 0.5) * 4 * distortion
        y = y + (wy - 0.5) * 4 * distortion
    total, amp, norm, f = 0.0, 1.0, 0.0, 1.0
    for _ in range(octaves):
        total = total + amp * value_noise(x * f, y * f)
        norm += amp
        amp *= gain
        f *= lac
    return total / norm


def remap(v, lo, hi):
    """aiRange avec smoothstep."""
    t = np.clip((v - lo) / max(hi - lo, 1e-6), 0, 1)
    return t * t * (3 - 2 * t)


def blotches(W, H, size=1.0, coverage=0.5, softness=0.6, turbulence=0.9):
    """Taches type marbre : aiNoise 6 octaves + distorsion, remap doux."""
    y, x = np.mgrid[0:H, 0:W].astype(float)
    s = 5.0 / (size * W)
    n = fbm(x * s, y * s, octaves=7, gain=0.55, distortion=turbulence)
    lo = 1 - coverage
    return remap(n, lo - softness / 2, lo + softness / 2)


def leaks(W, H, length=0.7, density=0.5, width=0.5, grain=0.5, top=0.06):
    """Masque de coulures sur un mur : 1 = mouille. Haut du mur = haut de l'image."""
    y, x = np.mgrid[0:H, 0:W].astype(float)
    xn, yn = x / W, y / H                        # yn : 0 en haut, 1 en bas
    # 1. longueur variable par colonne (bruit SANS variation verticale) :
    #    c'est lui qui dessine les pointes en V des coulures
    col = fbm(xn * 22.0, np.zeros_like(xn) + 3.3, octaves=3)
    col_len = 0.15 + 0.85 * remap(col, 0.3, 0.75) ** 1.5
    t = np.clip(yn - top, 0, None) / (length * col_len)
    fade = 1 - remap(t, 0.0, 1.0)
    # 2. stries : bruit tres etire en vertical, deux largeurs
    f = 0.6 + width
    wide = fbm(xn * 18.0 * f, yn * 1.2, octaves=3, distortion=0.08)
    thin = fbm(xn * 70.0 * f, yn * 2.5, octaves=3, distortion=0.12)
    streaks = np.maximum(remap(wide, 0.55 - density * 0.3, 0.75 - density * 0.2),
                         0.7 * remap(thin, 0.62 - density * 0.3, 0.8 - density * 0.2))
    # 3. grain (bords ronges)
    g = fbm(xn * 45.0, yn * 28.0, octaves=2)
    grainy = 1 - grain * (1 - remap(g, 0.3, 0.7))
    # 4. bande saturee au sommet (sous la corniche), qui alimente les coulures
    band = 1 - remap(yn, top * 0.6, top + 0.07)
    m = np.maximum(fade * streaks, band) * grainy
    return np.clip(m * 1.1, 0, 1)


def to_img(mask, invert=True):
    m = 1 - mask if invert else mask
    return Image.fromarray((m * 255).astype(np.uint8), "L").convert("RGB")


def wall_render(mask, W, H):
    """Petit 'rendu' : beton clair assombri ou c'est mouille."""
    y, x = np.mgrid[0:H, 0:W].astype(float)
    base = 0.62 + 0.12 * (fbm(x / W * 20, y / H * 20, 4) - 0.5)
    col = np.stack([base * 0.98, base * 0.95, base * 0.9], -1)
    wet = col * (1 - 0.55 * mask[..., None])
    spec = (mask * 0.18)[..., None] * (y[..., None] / H * 0.6 + 0.4)
    return Image.fromarray((np.clip(wet + spec, 0, 1) * 255).astype(np.uint8), "RGB")


def main():
    W, H = 420, 420
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out = os.path.join(root, "docs", "img", "wetness_masks.png")
    a = blotches(W, H, size=0.8, coverage=0.5, softness=0.7, turbulence=0.9)
    b = leaks(W, H, length=0.7, density=0.5, width=0.5, grain=0.45)
    combo = 0.3 * a + (1 - 0.3 * a) * b           # = blendColors(base*taches -> 1, coulures)
    panels = [(u"1. Taches (aiNoise + distorsion)", to_img(a)),
              (u"2. Coulures (bruit etire + fondu)", to_img(b)),
              (u"3. Masque final (murs)", to_img(combo)),
              (u"4. Applique : couleur + roughness", wall_render(combo, W, H))]
    pad, head = 12, 26
    sheet = Image.new("RGB", (len(panels) * (W + pad) + pad, H + head + pad * 2), (43, 43, 43))
    d = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 14)
    except OSError:
        font = ImageFont.load_default()
    for i, (title, im) in enumerate(panels):
        x0 = pad + i * (W + pad)
        d.text((x0, pad), title, fill=(220, 220, 220), font=font)
        sheet.paste(im, (x0, pad + head))
    sheet.save(out)
    print("->", out)


if __name__ == "__main__":
    main()
