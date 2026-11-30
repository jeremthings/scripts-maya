# -*- coding: utf-8 -*-
"""
Genere les GIF d'apercu des outils (animations schematiques, hors Maya).

    python dev/gen_previews.py   -> jerem_toolbox/resources/previews/<id>.gif

Ce sont des ILLUSTRATIONS du principe de chaque outil, pas des captures Maya.
Pour mettre une vraie capture : enregistre l'outil (ScreenToGif, ShareX, playblast...)
et depose-la sous le meme nom :
    - dans jerem_toolbox/resources/previews/<id>.gif   (pour tout le monde, a committer)
    - ou dans Documents/maya/jerem_toolbox/previews/<id>.gif (perso, prioritaire)
Format conseille : 320 x 180 px, < 1 Mo, en boucle.
"""
import math
import os
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "jerem_toolbox", "resources", "previews")
W, H = 320, 180
BG = (38, 38, 38)
PANEL = (52, 52, 52)
TEXT = (225, 225, 225)
DIM = (140, 140, 140)
GREEN = (108, 193, 122)
ORANGE = (229, 165, 75)
RED = (224, 108, 117)
TEAL = (79, 193, 166)


def font(size, bold=False):
    for name in (("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"),):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


F = font(11)
FB = font(12, True)
FS = font(9)


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def frame():
    im = Image.new("RGB", (W, H), BG)
    return im, ImageDraw.Draw(im)


def title(d, txt, color=TEAL):
    d.text((10, 8), txt, fill=color, font=FB)


def save(name, frames, ms=110, hold=12):
    frames = frames + [frames[-1]] * hold
    path = os.path.join(OUT, name + ".gif")
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=ms, loop=0,
                   optimize=True)
    print("->", path, "%d ko" % (os.path.getsize(path) // 1024))


# ------------------------------------------------------------------ Scene Doctor
def scene_doctor():
    rows = [(u"Script nodes suspects", 1, RED), (u"Noeuds inconnus", 12, ORANGE),
            (u"Noms 'pasted__'", 34, ORANGE), (u"Shapes mal nommées", 8, DIM),
            (u"Shaders inutilisés", 21, DIM)]
    frames = []
    total = 34
    for f in range(total):
        im, d = frame()
        title(d, u"Scene Doctor")
        scan = f / 10.0
        for i, (label, n, col) in enumerate(rows):
            y = 32 + i * 24
            d.rounded_rectangle((10, y, W - 10, y + 20), 4, fill=PANEL)
            d.text((18, y + 4), label, fill=TEXT, font=F)
            if scan < (i + 1) / len(rows):
                d.text((W - 48, y + 4), u"...", fill=DIM, font=F)
                continue
            fixed = f > 16 + i * 2
            if fixed:
                d.text((W - 48, y + 4), u"OK", fill=GREEN, font=FB)
            else:
                d.text((W - 48, y + 4), str(n), fill=col, font=FB)
        btn_on = 13 <= f <= 17
        d.rounded_rectangle((W - 140, H - 26, W - 10, H - 8), 4,
                            fill=(150, 70, 78) if btn_on else (122, 58, 64))
        d.text((W - 130, H - 23), u"Tout réparer (sûr)", fill=TEXT, font=F)
        if f < 10:
            x = 10 + (W - 20) * (f / 10.0)
            d.line((x, 30, x, 152), fill=TEAL, width=2)
        frames.append(im)
    save("scene_doctor", frames)


# ------------------------------------------------------------------ Renamer
def renamer():
    pairs = [(u"pasted__Barrel1", u"Barrel_01_grp"), (u"Rock12", u"Rock_02_grp"),
             (u"Wall_07FBXASC04508", u"Wall_07_08_grp"), (u"pPlane3", u"Ground_04_grp"),
             (u"ns:lamp_post", u"LampPost_05_grp")]
    frames = []
    for f in range(30):
        im, d = frame()
        title(d, u"Renamer : aperçu AVANT -> APRÈS")
        d.text((14, 28), u"Avant", fill=DIM, font=FS)
        d.text((172, 28), u"Après", fill=DIM, font=FS)
        for i, (a, b) in enumerate(pairs):
            y = 42 + i * 24
            d.rounded_rectangle((10, y, W - 10, y + 20), 4, fill=PANEL)
            d.text((16, y + 4), a, fill=TEXT, font=F)
            k = int(len(b) * ease((f - i * 3) / 10.0))
            d.text((150, y + 4), u"->", fill=DIM, font=F)
            d.text((172, y + 4), b[:k], fill=GREEN, font=F)
        frames.append(im)
    save("renamer", frames)


# ------------------------------------------------------------------ Transform Tools (poser)
def transform_tools():
    def ground(x):
        return 138 + 14 * math.sin(x / 34.0) + 6 * math.sin(x / 11.0)
    boxes = [(40, 24, 30, 0), (110, 34, 22, 3), (175, 28, 34, 6), (250, 30, 26, 9)]
    frames = []
    for f in range(30):
        im, d = frame()
        title(d, u"Transform Tools : poser sur la surface")
        pts = [(x, ground(x)) for x in range(0, W + 1, 4)]
        d.polygon(pts + [(W, H), (0, H)], fill=(70, 86, 70))
        d.line(pts, fill=(120, 150, 110), width=2)
        for x0, y0, w, delay in boxes:
            low = min(ground(x) for x in range(x0, x0 + w + 1))   # point le plus haut du terrain
            target = low - w * 0.9
            t = ease((f - delay) / 12.0)
            y = y0 + (target - y0) * t
            d.rectangle((x0, y, x0 + w, y + w * 0.9), fill=(200, 160, 95), outline=(240, 200, 130))
            if t < 1:
                d.line((x0 + w / 2, y + w * 0.9 + 2, x0 + w / 2, low), fill=(90, 90, 90))
        frames.append(im)
    save("transform_tools", frames)


# ------------------------------------------------------------------ Wetness
def wetness():
    sys.path.insert(0, HERE)
    import numpy as np
    import preview_wetness as pw
    w2, h2 = 300, 130
    a = pw.blotches(w2, h2, size=0.8, coverage=0.5, softness=0.7, turbulence=0.9)
    b = pw.leaks(w2, h2, length=0.7, density=0.5, width=0.5, grain=0.45)
    combo = 0.35 * a + (1 - 0.35 * a) * b
    frames = []
    for f in range(26):
        amt = ease(f / 18.0)
        im, d = frame()
        title(d, u"Wetness : intensité %.2f" % amt)
        wall = pw.wall_render(np.clip(combo * amt, 0, 1), w2, h2)
        im.paste(wall, (10, 30))
        d.rounded_rectangle((10, H - 14, W - 10, H - 8), 3, fill=PANEL)
        d.rounded_rectangle((10, H - 14, 10 + (W - 20) * amt, H - 8), 3, fill=TEAL)
        frames.append(im)
    save("wetness", frames, ms=120)


# ------------------------------------------------------------------ Texture Manager
def texture_manager():
    rows = [(u"Wood_BaseColor.1001.exr", u"sRGB", u"sRGB"),
            (u"Wood_Roughness.1001.exr", u"sRGB", u"Raw"),
            (u"Wood_Normal.1001.exr", u"sRGB", u"Raw"),
            (u"Wood_Metalness.1001.exr", u"sRGB", u"Raw"),
            (u"Wood_Height.1001.exr", u"sRGB", u"Raw")]
    frames = []
    for f in range(28):
        im, d = frame()
        title(d, u"Texture Manager : colorspace AUTO")
        clicked = f >= 10
        for i, (name, before, after) in enumerate(rows):
            y = 30 + i * 22
            d.rounded_rectangle((10, y, W - 10, y + 18), 3, fill=PANEL)
            d.text((16, y + 3), name, fill=TEXT, font=F)
            done = clicked and f >= 12 + i * 2
            cs = after if done else before
            bad = (not done) and before != after
            d.text((W - 60, y + 3), cs, fill=GREEN if done else (ORANGE if bad else TEXT), font=FB)
        btn = (55, 125, 108) if 9 <= f <= 11 else (47, 111, 96)
        d.rounded_rectangle((10, H - 28, 80, H - 8), 4, fill=btn)
        d.text((28, H - 24), u"AUTO", fill=TEXT, font=FB)
        d.text((90, H - 24), u"couleur -> sRGB, données -> Raw", fill=DIM, font=F)
        frames.append(im)
    save("texture_manager", frames)


# ------------------------------------------------------------------ Light Scatter
def light_scatter():
    import random
    rng = random.Random(3)
    bldg = [(15, 60, 70, H), (95, 40, 160, H), (180, 75, 235, H), (250, 50, 305, H)]
    lights = []
    for x0, y0, x1, y1 in bldg:
        for _ in range(9):
            lights.append((rng.uniform(x0 + 6, x1 - 6), rng.uniform(y0 + 8, y1 - 14),
                           rng.choice([(255, 190, 110), (255, 220, 160), (170, 200, 255)])))
    rng.shuffle(lights)
    frames = []
    for f in range(30):
        im, d = frame()
        for b in bldg:
            d.rectangle(b, fill=(28, 30, 36), outline=(60, 62, 70))
        n = int(len(lights) * ease(f / 22.0))
        glow = Image.new("RGB", (W, H), (0, 0, 0))
        gd = ImageDraw.Draw(glow)
        for x, y, c in lights[:n]:
            gd.ellipse((x - 7, y - 7, x + 7, y + 7), fill=tuple(int(v * 0.6) for v in c))
        glow = glow.filter(ImageFilter.GaussianBlur(5))
        im = ImageChops.add(im, glow)
        d = ImageDraw.Draw(im)
        for x, y, c in lights[:n]:
            d.ellipse((x - 2, y - 2, x + 2, y + 2), fill=c)
        title(d, u"Light Scatter")
        frames.append(im)
    save("light_scatter", frames)


# ------------------------------------------------------------------ Assign by Mesh Name
def assign_by_name():
    pairs = [(u"Facade_MAT", u"Facade_MESH", (200, 120, 90)),
             (u"Door_MAT", u"Door_MESH", (110, 160, 210)),
             (u"Roof_MAT", u"Roof_MESH", (150, 190, 110))]
    frames = []
    for f in range(30):
        im, d = frame()
        title(d, u"Assign by Mesh Name")
        for i, (mat, mesh, col) in enumerate(pairs):
            y = 40 + i * 44
            d.ellipse((14, y, 42, y + 28), fill=col)
            d.text((50, y + 8), mat, fill=TEXT, font=F)
            t = ease((f - 4 - i * 5) / 6.0)
            x0, x1 = 135, 135 + 60 * t
            if t > 0:
                d.line((x0, y + 14, x1, y + 14), fill=TEAL, width=2)
            box_col = col if t >= 1 else (90, 90, 90)
            d.rectangle((205, y + 2, 229, y + 26), fill=box_col, outline=(200, 200, 200))
            d.text((236, y + 8), mesh, fill=TEXT if t >= 1 else DIM, font=F)
        frames.append(im)
    save("assign_by_name", frames)


# ------------------------------------------------------------------ UV Straighten
def uv_tools():
    nx, ny = 16, 2
    cx, cy, r0, r1 = W / 2, 20, 70, 110
    frames = []
    for f in range(32):
        t = ease((f - 6) / 16.0)
        im, d = frame()
        title(d, u"UV Straighten : STRAIGHT UVs")
        def pos(i, j):
            a = math.pi * (0.15 + 0.7 * i / float(nx))
            rad = r0 + (r1 - r0) * j / float(ny)
            px, py = cx - math.cos(a) * rad, cy + math.sin(a) * rad + 20
            sx = 40 + (W - 80) * i / float(nx)
            sy = 95 + 40 * j / float(ny)
            return (px + (sx - px) * t, py + (sy - py) * t)
        for j in range(ny):
            for i in range(nx):
                quad = [pos(i, j), pos(i + 1, j), pos(i + 1, j + 1), pos(i, j + 1)]
                d.polygon(quad, fill=(40, 70, 150), outline=(140, 170, 255))
        for i in range(nx):
            d.line([pos(i, 0), pos(i + 1, 0)], fill=(110, 255, 120), width=3)
        frames.append(im)
    save("uv_tools", frames)


def ngon_fixer():
    n, cx, cy, r = 8, W / 2, 102, 62
    pts = [(cx + r * math.cos(2 * math.pi * k / n + math.pi / 8),
            cy + r * math.sin(2 * math.pi * k / n + math.pi / 8)) for k in range(n)]
    frames = []
    for f in range(36):
        t = ease((f - 8) / 14.0)
        im, d = frame()
        title(d, u"NGon Fixer : 1 n-gon -> 4 quads")
        fill = (int(150 + (40 - 150) * t), int(60 + (70 - 60) * t), int(60 + (150 - 60) * t))
        d.polygon(pts, fill=fill, outline=(220, 220, 220))
        for k in range(n):
            a = pts[k]
            mid = (cx + (a[0] - cx) * (1 - t * 0), cy + (a[1] - cy))
            if k % 2 == 0 and t > 0:
                end = (cx + (a[0] - cx) * t, cy + (a[1] - cy) * t)
                d.line([end, (cx, cy)] if t < 1 else [mid, (cx, cy)], fill=(140, 170, 255), width=2)
        if t > 0:
            d.ellipse([cx - 3, cy - 3, cx + 3, cy + 3], fill=(255, 220, 90))
        lab = u"n-gon (8 côtés)" if t < 0.5 else u"4 quads, 1 Ctrl+Z"
        d.text((10, H - 20), lab, fill=RED if t < 0.5 else GREEN, font=F)
        frames.append(im)
    save("ngon_fixer", frames)


def grid_fill():
    cx, cy, r = W / 2, 96, 56
    frames = []
    for f in range(40):
        t = ease((f - 6) / 18.0)
        im, d = frame()
        title(d, u"Grid Fill : boucher un trou en quads")
        d.rectangle([cx - r - 30, cy - r - 8, cx + r + 30, cy + r + 8], fill=PANEL)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=BG, outline=(110, 255, 120), width=3)
        if t > 0:
            inner = Image.new("L", (W, H), 0)
            ImageDraw.Draw(inner).ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
            grid = Image.new("RGB", (W, H), (40, 70, 150))
            gd = ImageDraw.Draw(grid)
            step = 22
            for k in range(-4, 5):
                gd.line([(cx + k * step, cy - r), (cx + k * step, cy + r)], fill=(140, 170, 255), width=1)
                gd.line([(cx - r, cy + k * step), (cx + r, cy + k * step)], fill=(140, 170, 255), width=1)
            mask = inner.point(lambda v: int(v * t))
            im.paste(grid, (0, 0), mask)
            d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(110, 255, 120), width=3)
        d.text((10, H - 20), u"Segments / Rotation / Offset / Relax en direct", fill=DIM, font=FS)
        frames.append(im)
    save("grid_fill", frames)


def model_check():
    rows = [(u"N-gons", 2), (u"Faces lamina", 0), (u"Non-manifold", 1), (u"Faces sans UV", 0),
            (u"À cheval sur 2 tuiles", 3), (u"Historique", 0)]
    frames = []
    for f in range(40):
        im, d = frame()
        title(d, u"Model Check : VÉRIFIER")
        shown = int((f - 4) / 3.0)
        for i, (lab, n) in enumerate(rows):
            y = 32 + i * 20
            d.rectangle([10, y, 196, y + 16], fill=PANEL)
            d.text((16, y + 2), lab, fill=TEXT, font=F)
            if i <= shown:
                if n:
                    d.text((172, y + 2), u"%d" % n, fill=RED, font=FB)
                else:
                    d.text((172, y + 2), u"OK", fill=GREEN, font=FB)
        # le mesh : une face fautive s'allume quand on clique la ligne n-gons
        cx, cy = 258, 92
        pts = [(cx - 40, cy - 30), (cx + 40, cy - 30), (cx + 40, cy + 30), (cx - 40, cy + 30)]
        d.polygon(pts, outline=(200, 200, 200))
        d.line([(cx, cy - 30), (cx, cy + 30)], fill=(150, 150, 150))
        d.line([(cx - 40, cy), (cx, cy)], fill=(150, 150, 150))
        if f > 26:
            d.polygon([(cx, cy - 30), (cx + 40, cy - 30), (cx + 40, cy + 30), (cx, cy + 30)],
                      fill=(150, 60, 60), outline=(255, 120, 120))
            d.rectangle([10, 32, 196, 48], outline=ORANGE)
            d.text((214, 140), u"clic = sélection", fill=ORANGE, font=FS)
        d.text((10, H - 18), u"27 contrôles · profils · réparer en 1 clic", fill=DIM, font=FS)
        frames.append(im)
    save("model_check", frames)


def chains():
    steps = [u"Noms propres", u"Supprimer l'historique", u"Freeze", u"Pivot en bas",
             u"Model Check (barrière)", u"Save +1"]
    frames = []
    for f in range(44):
        im, d = frame()
        title(d, u"Enchaînements : Publier un asset")
        cur = int((f - 6) / 5.0)
        for i, lab in enumerate(steps):
            y = 32 + i * 20
            done = i < cur
            active = i == cur
            d.rectangle([10, y, 230, y + 16], fill=(60, 60, 60) if active else PANEL,
                        outline=TEAL if active else None)
            d.text((16, y + 2), u"%d. %s" % (i + 1, lab), fill=TEXT if (done or active) else DIM, font=F)
            if done:
                d.text((212, y + 1), u"✔", fill=GREEN, font=FB)
        d.rectangle([244, 70, 310, 100], fill=(57, 182, 240) if f < 6 else (70, 70, 70))
        d.text((256, 79), u"▶ LANCER", fill=(255, 255, 255), font=FS)
        if cur >= len(steps):
            d.text((10, H - 18), u"6 étapes faites · un seul Ctrl+Z annule tout", fill=GREEN, font=FS)
        frames.append(im)
    save("chains", frames)


def path_mapper():
    rows = [(u"D:/proj/tex/wood.png", u"/mnt/proj/tex/wood.png"),
            (u"D:/proj/ass/tree_v003.ass", u"/mnt/proj/ass/tree_v003.ass"),
            (u"D:/proj/tex/rock.<UDIM>.exr", u"/mnt/proj/tex/rock.<UDIM>.exr")]
    frames = []
    for f in range(40):
        im, d = frame()
        title(d, u"Path Mapper : D:/proj/  ->  /mnt/proj/")
        t = ease((f - 8) / 14.0)
        for i, (a, b) in enumerate(rows):
            y = 40 + i * 34
            d.rectangle([10, y, 310, y + 26], fill=PANEL)
            done = t > (i + 1) / 4.0
            d.text((16, y + 2), b if done else a, fill=TEXT if done else RED, font=FS)
            d.text((16, y + 13), u"✔ trouvé" if done else u"✖ introuvable", fill=GREEN if done else RED, font=FS)
        d.text((10, H - 18), u"une table De -> Vers pour toute la scène · aperçu avant", fill=DIM, font=FS)
        frames.append(im)
    save("path_mapper", frames)


def standin_tools():
    frames = []
    for f in range(40):
        im, d = frame()
        title(d, u"StandIn Tools : exporter + remplacer")
        t = ease((f - 6) / 16.0)
        for i in range(4):
            x = 30 + i * 70
            if t < 0.5:
                d.polygon([(x, 130), (x + 20, 60), (x + 40, 130)], fill=(60, 120, 70), outline=(140, 200, 140))
            else:
                d.rectangle([x, 60, x + 40, 130], outline=(229, 165, 75))
                d.line([(x, 60), (x + 40, 130)], fill=(120, 100, 70))
        lab = u"meshes lourds" if t < 0.5 else u"StandIns .ass : viewport léger, v002 -> v003 en un clic"
        d.text((10, H - 18), lab, fill=DIM if t < 0.5 else ORANGE, font=FS)
        frames.append(im)
    save("standin_tools", frames)


def main():
    if not os.path.isdir(OUT):
        os.makedirs(OUT)
    for fn in (scene_doctor, renamer, transform_tools, wetness, texture_manager,
               light_scatter, assign_by_name, uv_tools, ngon_fixer, grid_fill, model_check, chains, path_mapper, standin_tools):
        fn()


if __name__ == "__main__":
    main()
