# -*- coding: utf-8 -*-
"""
Maps PACKÉES : plusieurs maps de données dans les canaux R, V, B d'une seule texture.
Une seule définition, utilisée par Texture Builder, Ingest, Smart Assign UDIM et Assign+.

    _ORM  _ARM  _AORM   R = occlusion (AO)   V = roughness   B = metallic
    _RMA                R = roughness        V = metallic    B = occlusion
    _MRA                R = metallic         V = roughness   B = occlusion
    _MetallicRoughness  (glTF)               V = roughness   B = metallic

L'occlusion n'a pas d'entrée dans un aiStandardSurface (Arnold la calcule) : elle est ignorée.
Toujours en Raw (données).
"""
import re

PACKED = {
    "orm": ("ao", "roughness", "metalness"),
    "arm": ("ao", "roughness", "metalness"),
    "aorm": ("ao", "roughness", "metalness"),
    "occlusionroughnessmetallic": ("ao", "roughness", "metalness"),
    "rma": ("roughness", "metalness", "ao"),
    "mra": ("metalness", "roughness", "ao"),
    "metallicroughness": (None, "roughness", "metalness"),
    "metalroughness": (None, "roughness", "metalness"),
    "roughnessmetallic": (None, "roughness", "metalness"),
}
TOKENS = tuple(sorted(PACKED, key=len, reverse=True))


def packed_token(filename):
    """Mot qui annonce une map packée dans le nom ('orm', 'arm'...), le plus à droite, ou None."""
    base = re.sub(r"\.[^./\\\\]+$", "", re.split(r"[/\\\\]", filename or "")[-1])
    base = re.sub(r"[._]1\d{3}$", "", base)                         # tuile UDIM
    for tok in reversed([t for t in re.split(r"[._\-\s]+", base.lower()) if t]):
        if tok in PACKED:
            return tok
        joined = tok.replace("_", "")
        if joined in PACKED:
            return joined
    return None


def packed_layout(filename):
    """{canal: map} d'une texture packée, ex {'G': 'roughness', 'B': 'metalness'} ; None sinon."""
    tok = packed_token(filename)
    if not tok:
        return None
    return {ch: kind for ch, kind in zip("RGB", PACKED[tok]) if kind in ("roughness", "metalness")}
