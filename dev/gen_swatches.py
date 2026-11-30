# -*- coding: utf-8 -*-
"""
Vignettes ILLUSTRATIVES (sphere ombree) pour les shaders livres de shader_library/.

    python dev/gen_swatches.py

A remplacer par de vrais rendus : enregistrer le shader avec "Vignette" coche, ou
poser un PNG 256x256 du meme nom que le .ma.
"""
import os

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB = os.path.join(ROOT, "shader_library")
S = 256

SWATCHES = {
    # nom: (couleur de base, roughness, metal, transparence, bruit, couleur de bruit)
    "Glass/Glass_FacadeJitter": ((0.55, 0.62, 0.66), 0.08, 0.0, 0.65, 0.15, (0.35, 0.33, 0.30)),
    "Glass/Glass_ShopWindowSticker": ((0.70, 0.78, 0.82), 0.05, 0.0, 0.75, 0.0, None),
    "Glass/Glass_WindowPaneTilt": ((0.82, 0.86, 0.90), 0.06, 0.72, 0.35, 0.0, None),
    "Metal/Metal_PackedMask": ((0.42, 0.44, 0.46), 0.35, 1.0, 0.0, 0.35, (0.25, 0.20, 0.16)),
    "Rock/Rock_MountainLayered": ((0.36, 0.31, 0.25), 0.8, 0.0, 0.0, 0.9, (0.85, 0.85, 0.88)),
}


def noise(seed, scale):
    rng = np.random.default_rng(seed)
    g = rng.random((scale, scale))
    img = Image.fromarray((g * 255).astype(np.uint8)).resize((S, S), Image.BICUBIC)
    return np.asarray(img, dtype=float) / 255.0


def swatch(base, rough, metal, transp, nz, ncol, seed=1):
    y, x = np.mgrid[0:S, 0:S].astype(float)
    cx = cy = S / 2.0
    r = S * 0.42
    dx, dy = (x - cx) / r, (y - cy) / r
    d2 = dx * dx + dy * dy
    inside = d2 <= 1.0
    nz_ = np.sqrt(np.clip(1 - d2, 0, 1))
    n = np.stack([dx, -dy, nz_], -1)
    L = np.array([-0.5, 0.6, 0.62])
    L /= np.linalg.norm(L)
    V = np.array([0, 0, 1.0])
    H = (L + V) / np.linalg.norm(L + V)
    ndl = np.clip((n * L).sum(-1), 0, 1)
    ndh = np.clip((n * H).sum(-1), 0, 1)
    shin = 2 + (1 - rough) ** 3 * 400
    spec = ndh ** shin * (1 - rough) * 1.4
    col = np.array(base)[None, None, :] * np.ones((S, S, 3))
    if nz and ncol is not None:
        m = noise(seed, 10) * 0.6 + noise(seed + 1, 40) * 0.4
        m = np.clip((m - (1 - nz * 0.6)) * 3, 0, 1)[..., None]
        col = col * (1 - m) + np.array(ncol)[None, None, :] * m
    diffuse = col * (0.18 + 0.82 * ndl[..., None]) * (1 - metal * 0.6)
    spec_col = (col * metal + (1 - metal) * 1.0) * spec[..., None]
    fres = (1 - nz_) ** 4 * 0.5
    shaded = diffuse + spec_col + fres[..., None] * 0.6
    # fond damier (visible a travers le verre)
    chk = (((x // 32) + (y // 32)) % 2)[..., None] * 0.08 + 0.17
    bg = np.ones((S, S, 3)) * chk
    sphere = shaded * (1 - transp) + (bg * 0.8 + col * 0.25) * transp + spec_col * transp
    out = np.where(inside[..., None], sphere, bg)
    return Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8))


def main():
    for i, (rel, args) in enumerate(SWATCHES.items()):
        path = os.path.join(LIB, rel + ".png")
        swatch(*args, seed=i + 3).save(path)
        print("->", path)


if __name__ == "__main__":
    main()
