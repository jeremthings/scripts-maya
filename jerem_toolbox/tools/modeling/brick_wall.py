# -*- coding: utf-8 -*-
"""
Jerem Toolbox | Brick Wall (v0.18)  -  n'importe quoi -> mur de briques réaliste, prêt pour Houdini.

Deux entrées :
  - des OBJETS : leur boîte (locale, donc un mur tourné marche) devient un mur plein. Épais -> 2 parements,
    et les boutisses (appareil anglais / flamand) traversent le mur ;
  - des FACES : chaque face devient un panneau de briques posé DANS le volume, au ras de la surface ;
    la forme de la face est suivie (pignon, contour de fenêtre).

Sortie : UN mesh de briques (construit en une fois par l'API : des milliers de briques en ~1 s), un mesh de
mortier en retrait, dans BRICKS_<source>_grp. La source est cachée, pas supprimée.
Chaque brique a ses UV décalés au hasard (texture sans répétition) et un color set « brickData »
(R = teinte au hasard, G = variante, B = abîmée) lisible par un aiUserDataColor dans Arnold.

Mode « Mes briques sculptées » : à la place des blocs, une variante au hasard (instance), mise à l'échelle de la
place, retournée à 180° pour varier. Pour Houdini : export .json des points (P, orient, scale, variant, tint,
damaged) + le code du Python SOP à coller (docs/HOUDINI_BRIQUES.md).

Tout le calcul (appareillages, coupes, usure, géométrie chanfreinée, quaternions) est PUR et testé hors Maya.
Convention d'une brique : X = longueur, Y = hauteur, Z = profondeur (Z+ = face vue).
"""
from __future__ import print_function

import json
import math
import random

TOOL = "Brick Wall"
GROUP_ATTR = "jtbBrickSource"
SETTINGS_ATTR = "jtbBrickSettings"
COLOR_SET = "brickData"

# --------------------------------------------------------------------------- données (cm)
# (libellé, longueur, hauteur, profondeur, joint)
FORMATS = [
    ("fr", u"Brique pleine FR 22 x 5,5 x 10,5", 22.0, 5.5, 10.5, 1.0),
    ("uk", u"Brique UK 21,5 x 6,5 x 10,25", 21.5, 6.5, 10.25, 1.0),
    ("us", u"Brique US modulaire 19,4 x 5,7 x 9,2", 19.4, 5.7, 9.2, 1.0),
    ("roman", u"Brique romaine 30 x 4 x 10", 30.0, 4.0, 10.0, 1.2),
    ("paver", u"Pavé de sol 20 x 10 x 6", 20.0, 10.0, 6.0, 0.4),
    ("block", u"Parpaing 50 x 20 x 20", 50.0, 20.0, 20.0, 1.0),
]
PATTERNS = [
    ("running", u"Panneresse (décalage ½)"),
    ("third", u"Panneresse (décalage ⅓)"),
    ("english", u"Anglais (rangs de boutisses)"),
    ("flemish", u"Flamand (panneresse + boutisse)"),
    ("stack", u"Empilé (joints alignés)"),
]
DEFAULTS = {
    "format": "fr", "length": 22.0, "height": 5.5, "depth": 10.5, "joint": 1.0,
    "pattern": "running", "wear": 0.35, "seed": 1, "chamfer": 0.35, "missing": 0.0, "damaged": 0.08,
    "recess": 0.6, "uv_size": 100.0, "mortar": True, "hide_source": True, "variants": [],
    "flip_front": False, "face_out": 0.4, "corners": True,
}
MIN_PIECE = 0.22          # morceau de bord plus petit que 22 % d'une brique : on rallonge la voisine


def merged(settings=None):
    s = dict(DEFAULTS)
    s.update(settings or {})
    return s


def format_dims(fid):
    for f in FORMATS:
        if f[0] == fid:
            return f[2], f[3], f[4], f[5]
    return None


# =========================================================================== vecteurs (purs)
def _add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _mul(a, k):
    return (a[0] * k, a[1] * k, a[2] * k)


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _len(a):
    return math.sqrt(_dot(a, a))


def _norm(a):
    n = _len(a)
    return (a[0] / n, a[1] / n, a[2] / n) if n > 1e-12 else (0.0, 0.0, 0.0)


def newell_normal(pts):
    """Normale d'un polygone (méthode de Newell, robuste même légèrement non plan)."""
    nx = ny = nz = 0.0
    for i, p in enumerate(pts):
        q = pts[(i + 1) % len(pts)]
        nx += (p[1] - q[1]) * (p[2] + q[2])
        ny += (p[2] - q[2]) * (p[0] + q[0])
        nz += (p[0] - q[0]) * (p[1] + q[1])
    return _norm((nx, ny, nz))


def euler_matrix(rx, ry, rz):
    """Matrice 3x3 (lignes) de rotation en degrés, ordre X puis Y puis Z (colonnes = axes tournés)."""
    a, b, c = math.radians(rx), math.radians(ry), math.radians(rz)
    ca, sa, cb, sb, cc, sc = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
    rx_ = ((1, 0, 0), (0, ca, -sa), (0, sa, ca))
    ry_ = ((cb, 0, sb), (0, 1, 0), (-sb, 0, cb))
    rz_ = ((cc, -sc, 0), (sc, cc, 0), (0, 0, 1))
    return mat_mul(rz_, mat_mul(ry_, rx_))


def mat_mul(a, b):
    return tuple(tuple(sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)) for i in range(3))


def mat_apply(m, v):
    return (m[0][0] * v[0] + m[0][1] * v[1] + m[0][2] * v[2],
            m[1][0] * v[0] + m[1][1] * v[1] + m[1][2] * v[2],
            m[2][0] * v[0] + m[2][1] * v[1] + m[2][2] * v[2])


def axes_matrix(x, y, z):
    """Matrice dont les COLONNES sont les axes x, y, z."""
    return ((x[0], y[0], z[0]), (x[1], y[1], z[1]), (x[2], y[2], z[2]))


def quat_from_matrix(m):
    """Quaternion (x, y, z, w) d'une matrice de rotation (colonnes = axes). Convention Houdini « orient »."""
    tr = m[0][0] + m[1][1] + m[2][2]
    if tr > 0:
        s = math.sqrt(tr + 1.0) * 2
        w, x, y, z = 0.25 * s, (m[2][1] - m[1][2]) / s, (m[0][2] - m[2][0]) / s, (m[1][0] - m[0][1]) / s
    elif m[0][0] > m[1][1] and m[0][0] > m[2][2]:
        s = math.sqrt(1.0 + m[0][0] - m[1][1] - m[2][2]) * 2
        w, x, y, z = (m[2][1] - m[1][2]) / s, 0.25 * s, (m[0][1] + m[1][0]) / s, (m[0][2] + m[2][0]) / s
    elif m[1][1] > m[2][2]:
        s = math.sqrt(1.0 + m[1][1] - m[0][0] - m[2][2]) * 2
        w, x, y, z = (m[0][2] - m[2][0]) / s, (m[0][1] + m[1][0]) / s, 0.25 * s, (m[1][2] + m[2][1]) / s
    else:
        s = math.sqrt(1.0 + m[2][2] - m[0][0] - m[1][1]) * 2
        w, x, y, z = (m[1][0] - m[0][1]) / s, (m[0][2] + m[2][0]) / s, (m[1][2] + m[2][1]) / s, 0.25 * s
    n = math.sqrt(x * x + y * y + z * z + w * w) or 1.0
    return (x / n, y / n, z / n, w / n)


def point_in_poly(x, y, poly):
    """Le point (x, y) est-il dans le polygone 2D (liste de (x, y)) ? (règle pair-impair)"""
    inside = False
    j = len(poly) - 1
    for i in range(len(poly)):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-12) + xi:
            inside = not inside
        j = i
    return inside


# =========================================================================== appareillage (pur)
def _row_units(pattern, r, L, D, j):
    """Séquence répétée d'unités d'un rang + position de départ (<= 0).
    Unité = (longueur visible, est_boutisse)."""
    if pattern == "stack":
        return [(L, False)], 0.0
    if pattern == "third":
        return [(L, False)], -((r % 3) * (L + j) / 3.0)
    if pattern == "english":
        if r % 2 == 0:
            return [(L, False)], 0.0
        return [(D, True)], -(D + j) / 2.0
    if pattern == "flemish":
        period = L + D + 2 * j
        if r % 2 == 0:
            return [(L, False), (D, True)], 0.0
        # boutisse centrée sur la panneresse du rang du dessous
        return [(D, True), (L, False)], (L / 2.0 - D / 2.0) - period
    # running (défaut) : décalage d'une demi-brique un rang sur deux
    return [(L, False)], 0.0 if r % 2 == 0 else -(L + j) / 2.0


def row_pieces(pattern, r, width, L, D, j, min_piece=MIN_PIECE):
    """Morceaux (x0, x1, boutisse) d'un rang dans [0, width]. Les bords sont coupés comme sur un
    vrai chantier ; un morceau trop petit au bord est absorbé par sa voisine (pas d'éclat de 2 cm)."""
    units, x = _row_units(pattern, r, L, D, j)
    out = []
    k = 0
    guard = 0
    while x < width and guard < 100000:
        uw, header = units[k % len(units)]
        a, b = max(0.0, x), min(width, x + uw)
        if b - a > 1e-6:
            out.append([a, b, header])
        x += uw + j
        k += 1
        guard += 1
    lim = min_piece * L
    if len(out) > 1 and out[-1][1] - out[-1][0] < lim:
        out.pop()
        out[-1][1] = width
    if len(out) > 1 and out[0][1] - out[0][0] < lim:
        out.pop(0)
        out[0][0] = 0.0
    return [tuple(p) for p in out]


def scan_intervals(poly, y):
    """Intervalles [xa, xb] où la ligne horizontale y est DANS le polygone (pignon, contour de baie)."""
    xs = []
    n = len(poly)
    for i in range(n):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
    xs.sort()
    return [(xs[i], xs[i + 1]) for i in range(0, len(xs) - 1, 2) if xs[i + 1] - xs[i] > 1e-6]


def scan_union(polys, y, tol=0.05):
    """Intervalles de plusieurs contours coplanaires réunis (façade découpée en plusieurs faces : un seul
    calepinage continu, pas de couture à la limite des faces)."""
    iv = sorted(iv for poly in polys for iv in scan_intervals(poly, y))
    out = []
    for a, b in iv:
        if out and a <= out[-1][1] + tol:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [tuple(x) for x in out]


def clip_pieces(pieces, xa, xb, L, min_piece=MIN_PIECE):
    """Recoupe les morceaux d'un rang sur [xa, xb] (même calepinage que le rang entier : l'appareil
    reste aligné d'un intervalle à l'autre), puis absorbe les éclats de bord."""
    out = [[max(a, xa), min(b, xb), h] for a, b, h in pieces if min(b, xb) - max(a, xa) > 1e-6]
    lim = min_piece * L
    if len(out) > 1 and out[-1][1] - out[-1][0] < lim:
        out.pop()
        out[-1][1] = xb
    if len(out) > 1 and out[0][1] - out[0][0] < lim:
        out.pop(0)
        out[0][0] = xa
    return [tuple(p) for p in out]


def courses(height, H, j):
    """(nombre de rangs, pas réel) : les joints s'ajustent pour que le dernier rang tombe juste."""
    n = max(1, int(round((height + j) / (H + j))))
    pitch = (height + j) / float(n)
    return n, pitch


def row_ends(ends, r, width):
    """[xa, xb] d'un rang : bords du panneau, ou bouts de coin (harpage : un rang sur deux on court)."""
    xa, xb = 0.0, width
    for side in ("start", "end"):
        spec = (ends or {}).get(side)
        if spec:
            x = spec["run"] if r % 2 == spec["parity"] else spec["trim"]
            if side == "start":
                xa = x
            else:
                xb = x
    return xa, xb


def layout_panel(width, height, thickness, s, rng, poly=None, ends=None, pitch=None):
    """Briques d'un panneau, en coordonnées du panneau : x sur [0, width], y sur [0, height],
    z = 0 au ras de la face vue, le mur va vers z négatif sur `thickness`.
    `ends` (harpage) : {"start"/"end": {"parity", "run", "trim"}} ; `pitch` : pas imposé (rangs alignés
    avec les murs voisins).
    Retour : liste de dicts {c: centre, size: (l, h, d), rot: (rx, ry, rz), header, variant, tint, damaged}."""
    L, H, D, j = s["length"], s["height"], s["depth"], s["joint"]
    wear = max(0.0, min(1.0, float(s.get("wear", 0.0))))
    n_var = max(1, len(s.get("variants") or []) or 4)
    if pitch is None:
        n, pitch = courses(height, H, j)
    else:                                            # pas du groupe : le dernier rang peut être recoupé
        n = max(1, int(math.ceil((height + j) / pitch - 1e-6)))
    bh_full = pitch - j                              # hauteur réelle (joints ajustés)
    two = thickness >= 1.6 * D                       # mur épais : deux parements
    lo = min([0.0] + [e["run"] for e in [(ends or {}).get("start")] if e] +
             [e["trim"] for e in [(ends or {}).get("start")] if e])
    hi = max([width] + [e["run"] for e in [(ends or {}).get("end")] if e] +
             [e["trim"] for e in [(ends or {}).get("end")] if e])
    eps = 0.02 * L
    out = []
    for r in range(n):
        y0 = r * pitch
        bh = min(bh_full, height - y0)
        if bh < 0.3 * bh_full:                       # rang recoupé trop fin : on le laisse au mortier
            continue
        xa, xb = row_ends(ends, r, width)
        pieces = [(a + lo, b + lo, h) for a, b, h in row_pieces(s["pattern"], r, hi - lo, L, D, j, min_piece=0.0)]
        if poly is not None:              # face : chaque rang est taillé au contour à mi-hauteur
            polys = poly if poly and isinstance(poly[0][0], (tuple, list)) else [poly]
            spans = [(xa if a_ <= eps else a_, xb if b_ >= width - eps else b_)
                     for a_, b_ in scan_union(polys, y0 + bh / 2.0, tol=j + eps)]
        else:
            spans = [(xa, xb)]
        pieces = [pc for a_, b_ in spans if b_ - a_ > 1e-6 for pc in clip_pieces(pieces, a_, b_, L)]
        for x0, x1, header in pieces:
            l = x1 - x0
            # boutisse : traverse le mur (vue de bout) ; panneresse : un parement (deux si mur épais)
            layers = [(-thickness / 2.0, thickness)] if (header and two) else (
                [(-D / 2.0, D), (-thickness + D / 2.0, D)] if two else [(-min(D, thickness) / 2.0, min(D, thickness))])
            if header and not two:
                layers = [(-min(L, thickness) / 2.0, min(L, thickness))]
            for zc, d in layers:
                cx, cy = (x0 + x1) / 2.0, y0 + bh / 2.0
                if rng.random() < s.get("missing", 0.0):
                    continue
                shrink = 1.0 - rng.random() * 0.04 * wear            # jamais plus grand : pas d'intersection
                size = (l * (1.0 - rng.random() * 0.02 * wear), bh * shrink, d)
                push = (rng.random() * 2 - 1) * 0.5 * wear            # saillie +-0,5 cm à 100 %
                rot = tuple((rng.random() * 2 - 1) * a * wear for a in (1.2, 1.0, 1.5))
                out.append({"c": (cx, cy, zc + push * (1 if zc > -thickness / 2.0 else -1)),
                            "size": size, "rot": rot, "header": bool(header),
                            "variant": rng.randrange(n_var), "tint": rng.random(),
                            "damaged": rng.random() < s.get("damaged", 0.0) * (0.3 + wear)})
    return out


# =========================================================================== géométrie (pure)
_CORNERS = [(sx, sy, sz) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]


def _corner(sx, sy, sz):
    return _CORNERS.index((sx, sy, sz))


def _orient(faces, verts):
    """Retourne chaque polygone pour que sa normale sorte du centre (boîte convexe centrée)."""
    out = []
    for f in faces:
        pts = [verts[i] for i in f]
        cen = _mul(sum_pts(pts), 1.0 / len(pts))
        out.append(f if _dot(newell_normal(pts), cen) >= 0 else list(reversed(f)))
    return out


def sum_pts(pts):
    x = y = z = 0.0
    for p in pts:
        x += p[0]
        y += p[1]
        z += p[2]
    return (x, y, z)


def box_verts(hx, hy, hz, c):
    """Sommets d'une brique centrée : 8 (c = 0) ou 24 (arêtes chanfreinées de c)."""
    if c <= 0:
        return [(sx * hx, sy * hy, sz * hz) for sx, sy, sz in _CORNERS]
    v = []
    for sx, sy, sz in _CORNERS:
        v.append((sx * hx, sy * (hy - c), sz * (hz - c)))     # sur la face X
        v.append((sx * (hx - c), sy * hy, sz * (hz - c)))     # sur la face Y
        v.append((sx * (hx - c), sy * (hy - c), sz * hz))     # sur la face Z
    return v


def _template(chamfer):
    """Topologie (polygones) d'une brique, orientée une fois pour toutes."""
    cyc = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    faces = []
    for axis in range(3):
        o = [a for a in range(3) if a != axis]
        for s in (-1, 1):
            f = []
            for sa, sb in cyc:
                sg = [0, 0, 0]
                sg[axis], sg[o[0]], sg[o[1]] = s, sa, sb
                k = _corner(*sg)
                f.append(k * 3 + axis if chamfer else k)
            faces.append(f)
    if chamfer:
        for a in range(3):
            for b in range(a + 1, 3):
                t = 3 - a - b
                for sa in (-1, 1):
                    for sb in (-1, 1):
                        ks = []
                        for st in (-1, 1):
                            sg = [0, 0, 0]
                            sg[a], sg[b], sg[t] = sa, sb, st
                            ks.append(_corner(*sg))
                        faces.append([ks[0] * 3 + a, ks[1] * 3 + a, ks[1] * 3 + b, ks[0] * 3 + b])
        for k in range(8):
            faces.append([k * 3, k * 3 + 1, k * 3 + 2])
    return _orient(faces, box_verts(1.0, 1.0, 1.0, 0.25 if chamfer else 0.0))


_TEMPLATES = {}


def template(chamfer):
    key = bool(chamfer)
    if key not in _TEMPLATES:
        _TEMPLATES[key] = _template(key)
    return _TEMPLATES[key]


def build_mesh_data(bricks, chamfer_cm, uv_size, rng):
    """Toutes les briques -> (points, counts, connects, us, vs, brick_of_face).
    `bricks` : dicts avec P (centre monde), R (matrice 3x3 monde), size. UV : projection par face
    dans le repère de la brique, 1 UV = uv_size unités, décalage au hasard par brique."""
    pts, counts, conn, us, vs, owner = [], [], [], [], [], []
    for bi, b in enumerate(bricks):
        l, h, d = b["size"]
        c = min(chamfer_cm, 0.45 * min(l, h, d)) if chamfer_cm > 0 else 0.0
        local = box_verts(l / 2.0, h / 2.0, d / 2.0, c)
        faces = template(c > 0)
        base = len(pts)
        R, P = b["R"], b["P"]
        for v in local:
            pts.append(_add(P, mat_apply(R, v)))
        ou, ov = rng.random(), rng.random()
        for f in faces:
            fp = [local[i] for i in f]
            n = newell_normal(fp)
            ax = max(range(3), key=lambda a: abs(n[a]))
            a1, a2 = [(0, 1), (2, 1), (0, 2)][[2, 0, 1].index(ax)] if ax != 1 else (0, 2)
            counts.append(len(f))
            for i, p in zip(f, fp):
                conn.append(base + i)
                us.append(p[a1] / uv_size + ou)
                vs.append(p[a2] / uv_size + ov)
            owner.append(bi)
    return pts, counts, conn, us, vs, owner


def slab(width, height, z0, z1):
    """Plaque de mortier (boîte) en coordonnées du panneau."""
    return [(x, y, z) for x in (0.0, width) for y in (0.0, height) for z in (z0, z1)]


# =========================================================================== panneaux
def frame_from_normal(n, up=(0.0, 1.0, 0.0)):
    """Repère (U, V, N) d'une face : U horizontal, V « vers le haut », N sortant. Sol / plafond : U = X."""
    n = _norm(n)
    u = _cross(up, n)
    if _len(u) < 1e-4:
        u = _cross((0.0, 0.0, 1.0), n) if abs(n[2]) < 0.9 else (1.0, 0.0, 0.0)
    u = _norm(u)
    v = _norm(_cross(n, u))
    return u, v, n


def panel_from_points(world_pts):
    """Face (points monde ordonnés) -> panneau {O, U, V, N, width, height, poly}."""
    n = newell_normal(world_pts)
    U, V, N = frame_from_normal(n)
    p0 = world_pts[0]
    uv = [(_dot(_sub(p, p0), U), _dot(_sub(p, p0), V)) for p in world_pts]
    umin, vmin = min(a for a, _b in uv), min(b for _a, b in uv)
    umax, vmax = max(a for a, _b in uv), max(b for _a, b in uv)
    O = _add(p0, _add(_mul(U, umin), _mul(V, vmin)))
    poly = [(a - umin, b - vmin) for a, b in uv]
    return {"O": O, "U": U, "V": V, "N": N, "width": umax - umin, "height": vmax - vmin, "poly": poly}


def panels_from_faces(faces, tol=0.1):
    """Faces (listes de points monde) -> panneaux. Les faces d'un même plan (même normale, même
    distance) sont réunies en UN panneau : l'appareil continue d'une face à l'autre."""
    groups = []
    for pts in faces:
        if len(pts) < 3:
            continue
        n = _norm(newell_normal(pts))
        if _len(n) < 0.5:
            continue
        d = _dot(n, pts[0])
        for g in groups:
            if _dot(g["n"], n) > 0.999 and abs(g["d"] - d) < tol:
                g["faces"].append(pts)
                break
        else:
            groups.append({"n": n, "d": d, "faces": [pts]})
    out = []
    for g in groups:
        U, V, N = frame_from_normal(g["n"])
        p0 = g["faces"][0][0]
        uvs = [[(_dot(_sub(p, p0), U), _dot(_sub(p, p0), V)) for p in f] for f in g["faces"]]
        allp = [q for f in uvs for q in f]
        umin, vmin = min(a for a, _b in allp), min(b for _a, b in allp)
        umax, vmax = max(a for a, _b in allp), max(b for _a, b in allp)
        if umax - umin < 1e-3 or vmax - vmin < 1e-3:
            continue
        O = _add(p0, _add(_mul(U, umin), _mul(V, vmin)))
        polys = [[(a - umin, b - vmin) for a, b in f] for f in uvs]
        out.append({"O": O, "U": U, "V": V, "N": N, "width": umax - umin, "height": vmax - vmin,
                    "poly": polys[0] if len(polys) == 1 else polys, "faces": len(polys)})
    return out


def best_yaw(points_xz):
    """Angle (radians) autour de Y qui donne la boîte la plus serrée en plan : un mur tourné PUIS
    « Freeze Transform » retrouve son orientation (sinon la boîte du monde le mettrait de travers)."""
    pts = sorted(set((round(x, 4), round(z, 4)) for x, z in points_xz))
    if len(pts) < 3:
        return 0.0

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    hull = lower[:-1] + upper[:-1]
    best, best_a = None, 0.0
    for i in range(len(hull)):
        (x1, z1), (x2, z2) = hull[i], hull[(i + 1) % len(hull)]
        a = math.atan2(z2 - z1, x2 - x1)
        c, s_ = math.cos(a), math.sin(a)
        us = [x * c + z * s_ for x, z in hull]
        ws = [-x * s_ + z * c for x, z in hull]
        area = (max(us) - min(us)) * (max(ws) - min(ws))
        if best is None or area < best - 1e-6:
            best, best_a = area, a
    best_a = math.atan2(math.sin(4 * best_a), math.cos(4 * best_a)) / 4.0     # ramené dans [-45°, 45°]
    return 0.0 if abs(best_a) < 1e-4 else best_a


def yawed_box(points):
    """Points objet -> (bmin, bmax, matrice 4x4 objet->boîte tournée) pour panel_from_box."""
    a = best_yaw([(p[0], p[2]) for p in points])
    c, s_ = math.cos(a), math.sin(a)
    loc = [(x * c + z * s_, y, -x * s_ + z * c) for x, y, z in points]
    bmin = [min(p[i] for p in loc) for i in range(3)]
    bmax = [max(p[i] for p in loc) for i in range(3)]
    # repère de la boîte (lignes Maya) : X' = (c, 0, s), Z' = (-s, 0, c)
    rot = [c, 0.0, s_, 0.0, 0.0, 1.0, 0.0, 0.0, -s_, 0.0, c, 0.0, 0.0, 0.0, 0.0, 1.0]
    return bmin, bmax, rot


def mat4_mul(a, b):
    """Produit de matrices Maya (16 valeurs, vecteurs lignes) : a puis b."""
    return [sum(a[r * 4 + k] * b[k * 4 + c] for k in range(4)) for r in range(4) for c in range(4)]


def panel_from_box(bmin, bmax, matrix_rows):
    """Boîte locale d'un objet (+ sa matrice monde Maya, 16 valeurs) -> panneau plein (mur épais possible).
    Épaisseur = la plus petite dimension ; la hauteur suit Y local sauf si Y est l'épaisseur (sol)."""
    m = matrix_rows
    ax = [(m[0], m[1], m[2]), (m[4], m[5], m[6]), (m[8], m[9], m[10])]
    t = (m[12], m[13], m[14])
    scale = [_len(a) for a in ax]
    dims = [(bmax[i] - bmin[i]) * scale[i] for i in range(3)]
    thick = min(range(3), key=lambda i: dims[i])
    rest = [i for i in range(3) if i != thick]
    up = 1 if 1 in rest else max(rest, key=lambda i: dims[i] * 0 + i)   # sol : Z local en « hauteur »
    length = [i for i in rest if i != up][0]
    U, V, N = _norm(ax[length]), _norm(ax[up]), _norm(ax[thick])
    corner = [0.0, 0.0, 0.0]
    corner[length], corner[up], corner[thick] = bmin[length], bmin[up], bmax[thick]
    if _dot(_cross(U, V), N) < 0:            # repère direct : on part de l'autre bord en longueur
        U = _mul(U, -1)
        corner[length] = bmax[length]
    world = _add(t, sum_pts([_mul(ax[i], corner[i]) for i in range(3)]))
    return {"O": world, "U": U, "V": V, "N": N, "width": dims[length], "height": dims[up],
            "thickness": dims[thick], "poly": None}


def place(panel, bricks, flip_front=False, rng=None):
    """Coordonnées panneau -> monde : ajoute P (centre) et R (rotation monde) à chaque brique."""
    F = axes_matrix(panel["U"], panel["V"], panel["N"])
    O = panel["O"]
    for b in bricks:
        x, y, z = b["c"]
        b["P"] = _add(O, _add(_mul(panel["U"], x), _add(_mul(panel["V"], y), _mul(panel["N"], z))))
        b["R"] = mat_mul(F, euler_matrix(*b["rot"]))
    return bricks


def houdini_points(bricks, unit_to_m):
    """Bricks -> liste JSON pour Houdini (P, orient, size, variant, tint, damaged, header)."""
    out = []
    for b in bricks:
        out.append({"P": [round(c, 5) for c in b["P"]],
                    "orient": [round(q, 6) for q in quat_from_matrix(b["R"])],
                    "size": [round(c, 5) for c in b["size"]],
                    "variant": int(b["variant"]), "tint": round(b["tint"], 4),
                    "damaged": int(bool(b["damaged"])), "header": int(bool(b["header"])),
                    "panel": int(b.get("panel", 0))})
    return {"format": "jerem_toolbox.bricks", "version": 1, "unit_to_meters": unit_to_m,
            "axes": "X longueur, Y hauteur, Z profondeur (Z+ = face vue)", "bricks": out}


HOUDINI_SOP = u'''# Jerem Toolbox - Briques -> points (Houdini, Python SOP). Fichier : paramètre « file » ou $HIP/bricks.json
import json, hou
node = hou.pwd()
geo = node.geometry()
path = node.parm("file").evalAsString() if node.parm("file") else hou.expandString("$HIP/bricks.json")
data = json.load(open(path))
k = float(data.get("unit_to_meters", 0.01))          # unités Maya -> mètres
for name, default in (("orient", (0.0, 0.0, 0.0, 1.0)), ("scale", (1.0, 1.0, 1.0)), ("variant", 0),
                      ("tint", 0.0), ("damaged", 0), ("header", 0), ("panel", 0)):
    geo.addAttrib(hou.attribType.Point, name, default)
for b in data["bricks"]:
    pt = geo.createPoint()
    pt.setPosition([c * k for c in b["P"]])
    pt.setAttribValue("orient", b["orient"])
    pt.setAttribValue("scale", [c * k for c in b["size"]])
    for name in ("variant", "tint", "damaged", "header", "panel"):
        pt.setAttribValue(name, b[name])
# Ensuite : Copy to Points (source = box 1x1x1 centrée, ou tes briques sculptées avec « variant »),
# RBD Material Fracture sur @damaged==1, Labs Edge Damage pour les arêtes. Voir docs/HOUDINI_BRIQUES.md
'''


def unit_factor(unit):
    """cm -> unités de la scène, et unités de la scène -> mètres."""
    to_scene = {"mm": 10.0, "cm": 1.0, "m": 0.01, "in": 1 / 2.54, "ft": 1 / 30.48, "yd": 1 / 91.44}.get(unit, 1.0)
    return to_scene, 0.01 / to_scene


# =========================================================================== harpage des coins (pur)
def body(p, s):
    """(z avant, z arrière) du corps de briques d'un panneau, en coordonnées du panneau."""
    if p.get("poly") is not None:                    # face : briques posées devant, sur une profondeur
        o = s.get("face_out", 0.4)
        return o, o - min(s["depth"], p.get("thickness") or s["depth"])
    return 0.0, -(p.get("thickness") or s["depth"])


def _hit(o, d, q, n):
    """Paramètre t où la droite o + t.d coupe le plan (q, n) ; None si parallèle."""
    den = _dot(d, n)
    if abs(den) < 1e-6:
        return None
    return _dot(_sub(q, o), n) / den


def find_corners(panels, s):
    """Coins entre panneaux qui se touchent par un bout (façades d'une maison, deux murs en L).
    Harpage : un rang sur deux, l'un court à travers le coin et l'autre s'arrête contre lui (plus de
    briques qui se croisent). Les rangs d'un même groupe partagent le pas (ils tombent au même niveau).
    Retour : (ends {i: {"start"/"end": {parity, run, trim}}}, pitch {i: pas}, nombre de coins)."""
    L, H, j = s["length"], s["height"], s["joint"]
    _n, nominal = courses(max(p["height"] for p in panels) if panels else H, H, j)
    info = []
    for p in panels:
        zf, zb = body(p, s)
        info.append((zf, zb, max(abs(zf - zb), s["depth"])))
    cands = []
    for i, a in enumerate(panels):
        for k in range(i + 1, len(panels)):
            b = panels[k]
            if abs(_dot(a["U"], b["U"])) > 0.5 or _dot(a["V"], b["V"]) < 0.98:
                continue                         # parallèles, ou pas le même « haut »
            if abs(_dot(_sub(b["O"], a["O"]), a["V"])) > 0.5 * nominal:
                continue                         # pas le même pied de mur : rangs impossibles à aligner
            if a.get("poly") is None and b.get("poly") is None and abs(a["height"] - b["height"]) > 0.5 * nominal:
                continue                         # deux murs pleins de hauteurs différentes
            tol = 1.5 * max(info[i][2], info[k][2]) + 2 * j + 1e-3
            for ea, xa in (("start", 0.0), ("end", a["width"])):
                pa = _add(a["O"], _mul(a["U"], xa))
                for eb, xb in (("start", 0.0), ("end", b["width"])):
                    pb = _add(b["O"], _mul(b["U"], xb))
                    dv = _sub(pb, pa)
                    dv = _sub(dv, _mul(a["V"], _dot(dv, a["V"])))      # distance en plan
                    dist = _len(dv)
                    if dist <= tol:
                        cands.append((dist, i, ea, k, eb))
    cands.sort()
    ends, used, pairs = {}, set(), []

    def bounds(me, other):
        """Bornes du corps de `other` le long de la ligne médiane de `me` (deux plans avant / arrière)."""
        p, q = panels[me], panels[other]
        o = _add(p["O"], _mul(p["N"], (info[me][0] + info[me][1]) / 2.0))
        ts = [_hit(o, p["U"], _add(q["O"], _mul(q["N"], z)), q["N"]) for z in info[other][:2]]
        return None if None in ts else ts

    for dist, i, ea, k, eb in cands:
        if (i, ea) in used or (k, eb) in used:
            continue
        specs = []
        for me, e, other, parity in ((i, ea, k, 0), (k, eb, i, 1)):
            t = bounds(me, other)
            if t is None:
                break
            w = panels[me]["width"]
            if e == "end":
                run, trim = max(t), min(t) - j
                ok = trim > 0.4 * w and abs(run - w) < 3 * info[other][2] + L
            else:
                run, trim = min(t), max(t) + j
                ok = trim < 0.6 * w and abs(run) < 3 * info[other][2] + L
            if not ok:
                break
            specs.append((me, e, {"parity": parity, "run": run, "trim": trim}))
        if len(specs) != 2:
            continue
        for me, e, spec in specs:
            ends.setdefault(me, {})[e] = spec
            used.add((me, e))
        pairs.append((i, k))
    # pas partagé par groupe de panneaux reliés (union-find) : celui du panneau le plus bas
    parent = list(range(len(panels)))

    def root(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for i, k in pairs:
        parent[root(i)] = root(k)
    pitch = {}
    groups = {}
    for i in range(len(panels)):
        groups.setdefault(root(i), []).append(i)
    for members in groups.values():
        if len(members) < 2:
            continue
        low = min(members, key=lambda m: panels[m]["height"])
        _n, pt = courses(panels[low]["height"], H, j)
        for m in members:
            pitch[m] = pt
    return ends, pitch, len(pairs)


def generate(panels, settings, info=None):
    """Panneaux (déjà en unités de la scène) -> (briques placées, plaques de mortier). Pur.
    `info` (dict, optionnel) reçoit {"corners": nombre de coins harpés}."""
    s = merged(settings)
    all_b, slabs = [], []
    ends, pitch, n_corners = find_corners(panels, s) if s.get("corners", True) else ({}, {}, 0)
    if info is not None:
        info["corners"] = n_corners
    for pi, p in enumerate(panels):
        rng = random.Random(int(s["seed"]) * 7919 + pi * 104729)
        thick = p.get("thickness") or s["depth"]
        bricks = layout_panel(p["width"], p["height"], thick, s, rng, p.get("poly"),
                              ends=ends.get(pi), pitch=pitch.get(pi))
        out = s.get("face_out", 0.4) if p.get("poly") is not None else 0.0
        for b in bricks:
            b["panel"] = pi
            if out:     # faces : la brique affleure DEVANT la face, la face d'origine fait le mortier
                x, y, z = b["c"]
                b["c"] = (x, y, z + out)
        all_b += place(p, bricks)
        if s.get("mortar") and p.get("poly") is None:
            z0, z1 = -max(s["recess"], 0.05), -thick + max(s["recess"], 0.05)
            if z1 >= z0:
                z1 = z0 - 0.1
            F = (p["U"], p["V"], p["N"])
            pts = [_add(p["O"], _add(_mul(F[0], x), _add(_mul(F[1], y), _mul(F[2], z))))
                   for x, y, z in slab(p["width"], p["height"], z0, z1)]
            slabs.append(pts)
    return all_b, slabs


LIMIT_BLOCKS = 150000     # au-delà : on demande avant (mémoire / temps : Maya pourrait se figer)
LIMIT_INSTANCES = 4000    # instances sculptées : beaucoup plus lourdes que des blocs


def estimate(panels, settings):
    """Nombre de briques approximatif, AVANT de construire (pur, instantané)."""
    s = merged(settings)
    face = (s["length"] + s["joint"]) * (s["height"] + s["joint"])
    n = 0.0
    for p in panels:
        thick = p.get("thickness") or s["depth"]
        n += p["width"] * p["height"] / max(face, 1e-6) * (2 if thick >= 1.6 * s["depth"] else 1)
    return int(n)


def summary(bricks, panels, corners=0):
    n_dmg = sum(1 for b in bricks if b["damaged"])
    txt = u"%d brique(s) sur %d panneau(x) dont %d abîmée(s) (pour Houdini)." % (len(bricks), len(panels), n_dmg)
    if corners:
        txt += u" %d coin(s) harpé(s)." % corners
    return txt


# =========================================================================== Maya
def _cmds():
    import maya.cmds as cmds
    return cmds


def _short(n):
    return n.split("|")[-1].split(":")[-1]


def _mesh_transforms(cmds, item):
    """Un objet sélectionné -> les transforms de mesh à murer. Shape -> son transform ; groupe -> chaque
    objet enfant (sinon toute la maison deviendrait UNE boîte) ; mur déjà construit -> rien."""
    if cmds.nodeType(item) == "mesh":
        item = (cmds.listRelatives(item, parent=True, fullPath=True) or [item])[0]
    if cmds.nodeType(item) != "transform" or cmds.attributeQuery(GROUP_ATTR, node=item, exists=True):
        return []
    own = cmds.listRelatives(item, shapes=True, type="mesh", fullPath=True, noIntermediate=True) or []
    if own:
        return [item]
    out = []
    for child in cmds.listRelatives(item, children=True, type="transform", fullPath=True) or []:
        out += _mesh_transforms(cmds, child)
    return out


def collect_panels(settings, notes=None):
    """Sélection -> (panneaux en unités scène, sources à cacher). Objets = boîte pleine (cachés ensuite) ;
    faces = panneaux de face (l'objet reste visible : sa surface sert de mortier). `notes` (liste)
    reçoit les avertissements pour l'artiste."""
    cmds = _cmds()
    notes = notes if notes is not None else []
    sel = cmds.ls(selection=True, long=True, flatten=True) or []
    panels, sources, faces = [], [], []
    for item in sel:
        if ".f[" in item:
            mesh = item.split(".f[")[0]
            ids = (cmds.polyInfo(item, faceToVertex=True) or [""])[0].split(":")[-1].split()
            faces.append([tuple(cmds.pointPosition("%s.vtx[%s]" % (mesh, i), world=True))
                          for i in ids if i.isdigit()])
            continue
        for xf in _mesh_transforms(cmds, item):
            if xf in sources:
                continue
            shapes = cmds.listRelatives(xf, shapes=True, type="mesh", fullPath=True, noIntermediate=True)
            pts = cmds.xform(shapes[0] + ".vtx[*]", query=True, translation=True, objectSpace=True) or []
            pts = [tuple(pts[n:n + 3]) for n in range(0, len(pts), 3)]
            m = cmds.xform(xf, query=True, matrix=True, worldSpace=True)
            if len(pts) >= 4:
                bmin, bmax, rot = yawed_box(pts)        # mur tourné puis freezé : bonne orientation
                p = panel_from_box(bmin, bmax, mat4_mul(rot, m))
            else:
                bb = cmds.xform(xf, query=True, boundingBox=True, objectSpace=True)
                p = panel_from_box(bb[:3], bb[3:], m)
            if p["width"] > 1e-3 and p["height"] > 1e-3:
                panels.append(p)
                sources.append(xf)
    if faces:
        fp = panels_from_faces(faces)
        merged_n = len(faces) - len(fp)
        if merged_n > 0:
            notes.append(u"%d face(s) du même plan réunies : l'appareil continue d'une face à l'autre." % merged_n)
        L = merged(settings)["length"] * unit_factor(cmds.currentUnit(query=True, linear=True))[0]
        narrow = sum(1 for p in fp if p["width"] < L)
        if narrow:
            notes.append(u"%d face(s) plus étroites qu'une brique (cylindre ?) : sélectionne plutôt l'objet "
                         u"ou des faces plus larges." % narrow)
        panels += fp
    return panels, sources


def _make_mesh(points, counts, connects, us, vs, name, owner=None, bricks=None, parent=None):
    """Mesh construit d'un coup par l'API, SOUS un transform créé par cmds : l'API n'entre pas dans
    l'undo, mais annuler la création du transform emporte sa shape -> Ctrl+Z retire bien le mur."""
    import maya.api.OpenMaya as om
    cmds = _cmds()
    xf = cmds.createNode("transform", name=name, parent=parent) if parent else \
        cmds.createNode("transform", name=name)
    sl = om.MSelectionList()
    sl.add(xf)
    fn = om.MFnMesh()
    fn.create([om.MPoint(*p) for p in points], counts, connects, us, vs, parent=sl.getDependNode(0))
    fn.assignUVs(counts, list(range(len(connects))))
    tr = xf
    if owner is not None and bricks:
        try:
            cs = fn.createColorSet(COLOR_SET, True)
            n_var = max(1, max(b["variant"] for b in bricks) + 1)
            cols = om.MColorArray()
            for b in bricks:
                cols.append(om.MColor((b["tint"], b["variant"] / float(n_var), 1.0 if b["damaged"] else 0.0, 1.0)))
            fn.setColors(cols, cs)
            ids = []
            for f, c in zip(owner, counts):
                ids += [f] * c
            fn.assignColors(ids, cs)
            fn.setCurrentColorSetName(cs)
        except Exception as e:  # noqa : couleur = bonus, jamais bloquant
            print("[%s] color set non créé : %s" % (TOOL, e))
    shape = (cmds.listRelatives(tr, shapes=True, fullPath=True) or [tr])[0]
    shape = cmds.rename(shape, _short(tr) + "Shape")
    tr = (cmds.ls(tr, long=True) or [tr])[0]
    cmds.sets(shape, edit=True, forceElement="initialShadingGroup")
    for attr in ("aiExportColors",):          # Arnold lit le color set (aiUserDataColor « brickData »)
        if cmds.attributeQuery(attr, node=shape, exists=True):
            cmds.setAttr(shape + "." + attr, 1)
    return tr


def _variant_info(v):
    cmds = _cmds()
    bb = cmds.xform(v, query=True, boundingBox=True, objectSpace=True)
    size = [max(bb[i + 3] - bb[i], 1e-6) for i in range(3)]
    center = [(bb[i + 3] + bb[i]) / 2.0 for i in range(3)]
    return size, center


def _instances(bricks, variants, grp, s, rng):
    cmds = _cmds()
    info = [_variant_info(v) for v in variants]
    made = 0
    for b in bricks:
        vi = b["variant"] % len(variants)
        size, center = info[vi]
        flip = euler_matrix(0, 180 if (s.get("flip_front") and rng.random() < .5) else 0,
                            180 if rng.random() < .5 else 0)
        R = mat_mul(b["R"], flip)
        k = [b["size"][i] / size[i] for i in range(3)]
        cols = [(R[0][i] * k[i], R[1][i] * k[i], R[2][i] * k[i]) for i in range(3)]
        off = _sub(b["P"], sum_pts([_mul(cols[i], center[i]) for i in range(3)]))
        m = [cols[0][0], cols[0][1], cols[0][2], 0, cols[1][0], cols[1][1], cols[1][2], 0,
             cols[2][0], cols[2][1], cols[2][2], 0, off[0], off[1], off[2], 1]
        inst = cmds.instance(variants[vi])[0]
        inst = cmds.parent(inst, grp)[0]
        cmds.xform(inst, matrix=m, objectSpace=True)
        made += 1
    return made


class SourceGone(Exception):
    """Le mur sélectionné a perdu sa source (objet supprimé ou renommé)."""


class TooMany(Exception):
    """Trop de briques : la fenêtre demande confirmation (ou propose des briques plus grandes)."""

    def __init__(self, n, limit):
        Exception.__init__(self, n, limit)
        self.n, self.limit = n, limit


def build(settings=None, panels=None, sources=None, force=False):
    """Construit le(s) mur(s) de la sélection. Un clic = un Ctrl+Z. Retour (n_briques, groupe, briques)."""
    from jerem_toolbox.core.maya_utils import undo_chunk
    cmds = _cmds()
    s = merged(settings)
    to_scene, to_m = unit_factor(cmds.currentUnit(query=True, linear=True))
    sc = dict(s)
    for k in ("length", "height", "depth", "joint", "recess"):
        sc[k] = s[k] * to_scene
    selection = cmds.ls(selection=True, long=True, flatten=True) or []
    notes = []
    if panels is None:
        panels, sources = collect_panels(s, notes)
    if not panels:
        return 0, None, []
    if not force:
        n_est = estimate(panels, sc)
        lim = LIMIT_INSTANCES if s.get("variants") else LIMIT_BLOCKS
        if n_est > lim:
            raise TooMany(n_est, lim)
    info = {}
    bricks, slabs = generate(panels, sc, info)
    first = sources[0] if sources else (selection[0].split(".f[")[0] if selection else "wall")
    name = _short(first)
    with undo_chunk("brickWall"):
        for old in cmds.ls("BRICKS_%s_grp*" % name, long=True) or []:     # reconstruire = remplacer
            if cmds.attributeQuery(GROUP_ATTR, node=old, exists=True):
                cmds.delete(old)
        grp = cmds.group(empty=True, name="BRICKS_%s_grp" % name)
        cmds.addAttr(grp, longName=GROUP_ATTR, dataType="string")
        cmds.setAttr(grp + "." + GROUP_ATTR, json.dumps(selection), type="string")   # objets OU faces
        cmds.addAttr(grp, longName=SETTINGS_ATTR, dataType="string")
        cmds.setAttr(grp + "." + SETTINGS_ATTR, json.dumps({k: v for k, v in s.items() if k != "variants"}),
                     type="string")
        variants = [v for v in (s.get("variants") or []) if cmds.objExists(v)]
        rng = random.Random(int(s["seed"]) + 17)
        if variants:
            _instances(bricks, variants, grp, s, rng)
        elif bricks:
            data = build_mesh_data(bricks, s["chamfer"] * to_scene, s["uv_size"] * to_scene, rng)
            mesh = _make_mesh(*data[:5], name=name + "_bricks", owner=data[5], bricks=bricks, parent=grp)
            if s["chamfer"] > 0:
                cmds.polySoftEdge(mesh, angle=40, constructionHistory=False)
        if slabs:
            faces = [[0, 4, 6, 2], [1, 3, 7, 5], [0, 1, 5, 4], [2, 6, 7, 3], [0, 2, 3, 1], [4, 5, 7, 6]]
            pts, counts, conn, us, vs = [], [], [], [], []
            for sl in slabs:
                base = len(pts)
                pts += sl
                for f in _orient(faces, [_sub(p, _mul(sum_pts(sl), 1 / 8.0)) for p in sl]):
                    counts.append(4)
                    for i in f:
                        conn.append(base + i)
                        us.append(0.0)
                        vs.append(0.0)
            _make_mesh(pts, counts, conn, us, vs, name=name + "_mortar", parent=grp)
        if s.get("hide_source"):
            for src in sources or []:
                if cmds.objExists(src):
                    cmds.setAttr(src + ".visibility", 0)
        cmds.select(grp)
    _STATE["last"] = {"bricks": bricks, "to_m": to_m, "panels": len(panels),
                      "corners": info.get("corners", 0), "notes": notes}
    return len(bricks), grp, bricks


_STATE = {"last": None}


def rebuild_selected(settings=None, new_seed=False, force=False):
    """Mur sélectionné (BRICKS_*_grp) -> on relit sa source et ses réglages, nouveau tirage au besoin."""
    cmds = _cmds()
    sel = cmds.ls(selection=True, long=True) or []
    grp = next((g for g in sel if cmds.attributeQuery(GROUP_ATTR, node=g, exists=True)), None)
    if grp is None:
        return None
    sources = [x for x in json.loads(cmds.getAttr(grp + "." + GROUP_ATTR) or "[]") if cmds.objExists(x)]
    s = merged(json.loads(cmds.getAttr(grp + "." + SETTINGS_ATTR) or "{}"))
    s.update(settings or {})
    if new_seed:
        s["seed"] = int(s["seed"]) + 1
    if not sources:
        raise SourceGone(_short(grp))
    cmds.select(sources)
    return build(s, force=force), s


def export_json(path):
    last = _STATE.get("last")
    if not last or not last["bricks"]:
        return 0
    with open(path, "w") as fh:
        json.dump(houdini_points(last["bricks"], last["to_m"]), fh)
    return len(last["bricks"])


# =========================================================================== fenêtre
def show():
    from jerem_toolbox.core import prefs
    from jerem_toolbox.core.qt import QtWidgets
    from jerem_toolbox.ui.widgets import ToolDialog, big_button, button, label, row

    class BrickWall(ToolDialog):
        TOOL_ID = "brick_wall"
        DEFAULT_SIZE = (470, 640)

        def build(self, layout):
            s = merged(prefs.get("brick_wall_settings", {}) or {})
            self.variants = list(s.get("variants") or [])
            layout.addWidget(label(u"Sélectionne des objets (mur plein) ou des faces (panneaux au ras de la "
                                   u"surface, la forme est suivie).", "dim"))
            g = QtWidgets.QGridLayout()
            g.setHorizontalSpacing(8)
            self.fmt = QtWidgets.QComboBox()
            for fid, txt, _l, _h, _d, _j in FORMATS:
                self.fmt.addItem(txt, fid)
            self.fmt.addItem(u"Sur mesure", "custom")
            self.pat = QtWidgets.QComboBox()
            for pid, txt in PATTERNS:
                self.pat.addItem(txt, pid)
            self.dims = {}
            for k, lo, hi in (("length", 2, 200), ("height", 1, 100), ("depth", 1, 100), ("joint", 0, 5)):
                sp = QtWidgets.QDoubleSpinBox()
                sp.setRange(lo, hi)
                sp.setDecimals(2 if k == "joint" else 1)
                sp.setSingleStep(0.1 if k == "joint" else 0.5)
                sp.setSuffix(u" cm")
                sp.setValue(s[k])
                sp.valueChanged.connect(lambda *_: self._custom())
                self.dims[k] = sp
            g.addWidget(label(u"Brique", "dim", False), 0, 0)
            g.addWidget(self.fmt, 0, 1, 1, 3)
            g.addWidget(label(u"Appareil", "dim", False), 1, 0)
            g.addWidget(self.pat, 1, 1, 1, 3)
            for i, (k, txt) in enumerate((("length", u"Long."), ("height", u"Haut."), ("depth", u"Prof."),
                                          ("joint", u"Joint"))):
                g.addWidget(label(txt, "dim", False), 2 + i // 2, (i % 2) * 2)
                g.addWidget(self.dims[k], 2 + i // 2, (i % 2) * 2 + 1)
            g.setColumnStretch(1, 1)
            g.setColumnStretch(3, 1)
            layout.addLayout(g)
            self._select_combo(self.fmt, s["format"])
            self._select_combo(self.pat, s["pattern"])
            self.fmt.currentIndexChanged.connect(lambda *_: self._format())

            self.wear = self._slider(layout, u"Usure", s["wear"],
                                     u"Un seul curseur : tailles, angles et saillies irréguliers. 0 = neuf, "
                                     u"100 = vieux mur.")
            self.dmg = self._slider(layout, u"Abîmées", s["damaged"],
                                    u"Part de briques marquées « damaged » : Houdini les casse (RBD).")
            self.miss = self._slider(layout, u"Manquantes", s["missing"], u"Briques absentes (ruine, trous).",
                                     maxi=0.3)
            self.seed = QtWidgets.QSpinBox()
            self.seed.setRange(0, 99999)
            self.seed.setValue(int(s["seed"]))
            dice = button(u"🎲 Nouveau tirage", self._reseed, kind="flat",
                          tip=u"Autre disposition au hasard. Mur sélectionné : il est reconstruit tout de suite.")
            layout.addLayout(row(label(u"Tirage", "dim", False), self.seed, dice, None))

            self.out_label = label(u"", "faint")
            layout.addWidget(self.out_label)
            layout.addLayout(row(button(u"Mes briques sculptées = la sélection", self._take_variants,
                                        tip=u"Sélectionne 2 à 10 briques modélisées couchées sur X (hauteur Y, "
                                            u"face vue Z+) : elles remplacent les blocs, au hasard."),
                                 button(u"Blocs simples", self._clear_variants, kind="flat",
                                        tip=u"Revenir aux blocs chanfreinés (léger, idéal pour Houdini).")))
            self._paint_variants()

            layout.addWidget(big_button(u"CONSTRUIRE LE MUR", self._build,
                                        tip=u"Un clic = un Ctrl+Z. Reconstruire remplace le mur précédent."))
            layout.addLayout(row(button(u"Exporter pour Houdini...", self._export,
                                        tip=u"Fichier .json des points (P, orient, scale, variant, tint, damaged)."),
                                 button(u"Copier le code Houdini", self._copy_code, kind="flat",
                                        tip=u"Le Python SOP qui relit le .json : colle-le dans Houdini."), None))
            layout.addStretch(1)
            self.mortar = self.add_option(u"Mortier derrière les briques", True, s["mortar"])
            self.hide_src = self.add_option(u"Cacher la source", True, s["hide_source"])
            self.flip = self.add_option(u"Sculptées : retourner aussi avant / arrière", False, s["flip_front"])
            self.chamfer = self.add_option(u"Arêtes chanfreinées", True, s["chamfer"] > 0)
            self.corners = self.add_option(u"Harpage des coins (murs qui se touchent)", True, s["corners"])
            self.add_more(u"Mortier : retrait de 6 mm (par défaut)", lambda: self._set("recess", 0.6),
                          separator=True)
            self.add_more(u"Mortier : au ras (briques collées)", lambda: self._set("recess", 0.05))
            self._extra = {"recess": s["recess"], "uv_size": s["uv_size"]}

        # -------------------------------------------------- petits widgets
        def _slider(self, layout, txt, value, tip, maxi=1.0):
            from jerem_toolbox.core.qt import QtCore
            sl = QtWidgets.QSlider(QtCore.Qt.Horizontal)
            sl.setRange(0, 100)
            sl.setValue(int(round(value / maxi * 100)))
            sl.setToolTip(tip)
            val = label(u"%d %%" % int(round(value * 100)), "dim", False)
            val.setMinimumWidth(44)
            sl.valueChanged.connect(lambda v: val.setText(u"%d %%" % int(round(v * maxi))))
            lb = label(txt, "dim", False)
            lb.setMinimumWidth(78)
            lb.setToolTip(tip)
            layout.addLayout(row(lb, sl, val))
            sl._maxi = maxi
            return sl

        @staticmethod
        def _select_combo(cb, data):
            i = cb.findData(data)
            if i >= 0:
                cb.setCurrentIndex(i)

        def _format(self):
            d = format_dims(self.fmt.currentData())
            if d is None:
                return
            self._quiet = True
            for k, v in zip(("length", "height", "depth", "joint"), d):
                self.dims[k].setValue(v)
            self._quiet = False

        def _custom(self):
            if getattr(self, "_quiet", False):
                return
            d = format_dims(self.fmt.currentData())
            cur = tuple(self.dims[k].value() for k in ("length", "height", "depth", "joint"))
            if d is not None and any(abs(a - b) > 1e-6 for a, b in zip(d, cur)):
                self.fmt.blockSignals(True)
                self._select_combo(self.fmt, "custom")
                self.fmt.blockSignals(False)

        def _set(self, key, value):
            self._extra[key] = value
            self.status(u"Réglé. Reconstruis le mur pour voir le résultat.", "info")

        def settings(self):
            s = {k: self.dims[k].value() for k in self.dims}
            s.update(self._extra)
            s.update({"format": self.fmt.currentData(), "pattern": self.pat.currentData(),
                      "wear": self.wear.value() / 100.0 * self.wear._maxi,
                      "damaged": self.dmg.value() / 100.0 * self.dmg._maxi,
                      "missing": self.miss.value() / 100.0 * self.miss._maxi,
                      "seed": self.seed.value(), "mortar": self.mortar.isChecked(),
                      "hide_source": self.hide_src.isChecked(), "flip_front": self.flip.isChecked(),
                      "chamfer": DEFAULTS["chamfer"] if self.chamfer.isChecked() else 0.0,
                      "corners": self.corners.isChecked(),
                      "variants": list(self.variants)})
            prefs.set("brick_wall_settings", s)
            return s

        def _paint_variants(self):
            if self.variants:
                self.out_label.setText(u"Sortie : %d brique(s) sculptée(s) en instances (%s)." % (
                    len(self.variants), u", ".join(_short(v) for v in self.variants[:4])))
            else:
                self.out_label.setText(u"Sortie : blocs chanfreinés, un seul mesh (léger, idéal pour Houdini).")

        def _take_variants(self):
            cmds = _cmds()
            sel = [x for x in (cmds.ls(selection=True, long=True, type="transform") or [])
                   if cmds.listRelatives(x, allDescendents=True, type="mesh")]
            if not sel:
                self.status(u"Sélectionne tes briques modélisées (objets), puis reclique.", "warn")
                return
            self.variants = sel
            self._paint_variants()
            self.settings()
            self.status(u"%d variante(s) retenue(s). Sélectionne maintenant le mur à remplir." % len(sel), "ok")

        def _clear_variants(self):
            self.variants = []
            self._paint_variants()
            self.settings()

        # -------------------------------------------------- actions
        def _build(self, force=False):
            import time
            t0 = time.time()
            s = self.settings()
            try:
                res = rebuild_selected(s, force=force)
                if res is not None:
                    (n, grp, bricks), _s = res
                else:
                    n, grp, bricks = build(s, force=force)
            except TooMany as e:
                unit = _cmds().currentUnit(query=True, linear=True)
                msg = (u"Ce mur ferait environ %d briques (au-delà de %d, Maya peut se figer de longues "
                       u"minutes).\n\nUnité de la scène : %s. Si ton mur mesure des dizaines de mètres, "
                       u"c'est normal ; sinon vérifie l'échelle de l'objet.\n\nConstruire quand même ?"
                       % (e.n, e.limit, unit))
                ans = QtWidgets.QMessageBox.question(self, u"Brick Wall : très gros mur", msg)
                if ans == QtWidgets.QMessageBox.Yes:
                    self._build(force=True)
                else:
                    self.status(u"Annulé : ~%d briques. Choisis un objet plus petit ou des briques plus "
                                u"grandes (parpaing)." % e.n, "warn")
                return
            except SourceGone as e:
                self.status(u"La source du mur %s n'existe plus (supprimée ou renommée). Sélectionne le "
                            u"nouvel objet ou ses faces, puis CONSTRUIRE LE MUR." % e, "warn")
                return
            except Exception as e:  # noqa : jamais de plantage silencieux, la scène reste intacte (undo)
                self.status(u"Échec : %s (détail dans le Script Editor). Un Ctrl+Z "
                            u"retire ce qui a pu être créé." % e, "error")
                import traceback
                traceback.print_exc()
                return
            if grp is None:
                self.status(u"Sélectionne des objets ou des faces (ou un mur déjà construit).", "warn")
                return
            last = _STATE["last"]
            msg = u"%s  %.1f s. Ctrl+Z annule." % (summary(bricks, range(last["panels"]), last.get("corners", 0)),
                                                   time.time() - t0)
            notes = last.get("notes") or []
            self.status(u"  ".join([msg] + notes), "warn" if any(u"étroites" in n for n in notes) else "ok")

        def _reseed(self):
            self.seed.setValue(self.seed.value() + 1)
            cmds = _cmds()
            sel = cmds.ls(selection=True, long=True) or []
            if any(cmds.attributeQuery(GROUP_ATTR, node=g, exists=True) for g in sel if ".f[" not in g):
                self._build()

        def _export(self):
            if not (_STATE.get("last") or {}).get("bricks"):
                self.status(u"Construis d'abord un mur.", "warn")
                return
            cmds = _cmds()
            scene = cmds.file(query=True, sceneName=True) or ""
            import os
            start = os.path.join(os.path.dirname(scene) if scene else os.path.expanduser("~"), "bricks.json")
            path, _f = QtWidgets.QFileDialog.getSaveFileName(self, u"Exporter les briques pour Houdini", start,
                                                             u"JSON (*.json)")
            if path:
                n = export_json(path)
                self.status(u"%d brique(s) exportée(s) : %s" % (n, path), "ok")

        def _copy_code(self):
            QtWidgets.QApplication.clipboard().setText(HOUDINI_SOP)
            self.status(u"Code du Python SOP copié : colle-le dans un Python SOP de Houdini.", "ok")

    return BrickWall.launch()
