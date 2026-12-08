# -*- coding: utf-8 -*-
"""
Préparer un asset : calculer UNE FOIS, sur le maillage, ce qu'un shader devrait sinon recalculer à
chaque rayon (lancer de rayons de aiCurvature, position dans la pièce...). Résultat rangé dans le
colorSet « jtbGrunge » de chaque mesh, lu au rendu par un aiUserDataColor : quasi gratuit.

    R = distance à l'arête la plus proche (cm)      -> usure des arêtes
    G = distance au HAUT de sa pièce (cm)            -> coulures qui partent du haut
    B = distance au BAS de sa pièce (cm)             -> terre / humidité qui remonte
    A = un hasard par pièce (0-1)                    -> chaque planche, chaque brique un peu différente

Une « pièce » (îlot) = un morceau de maillage d'un seul tenant, coupé aux arêtes plus vives que
l'angle choisi (40° par défaut) : chaque planche d'une caisse a ses propres arêtes et son propre haut.

Limite honnête : la précision suit la densité du maillage (une valeur par coin de face). Sur un
cube de 8 sommets, l'usure des arêtes reste grossière : la couche repasse alors au calcul au rendu
(aiCurvature), que l'on garde comme repli.

La partie calcul est PURE (listes Python) : testée hors Maya. Seules lire_mesh / ecrire_colorset
parlent à Maya (OpenMaya 2).
"""
from __future__ import division

import heapq
import math
import zlib

ANGLE_DEFAUT = 40.0


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _norme(v):
    return math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])


def normale_face(points, face):
    """Normale de Newell (marche aussi pour les n-gons non plans)."""
    nx = ny = nz = 0.0
    n = len(face)
    for i in range(n):
        a, b = points[face[i]], points[face[(i + 1) % n]]
        nx += (a[1] - b[1]) * (a[2] + b[2])
        ny += (a[2] - b[2]) * (a[0] + b[0])
        nz += (a[0] - b[0]) * (a[1] + b[1])
    l = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
    return (nx / l, ny / l, nz / l)


def _aretes(faces):
    """{(a, b) trié: [faces]}."""
    out = {}
    for fi, f in enumerate(faces):
        for i in range(len(f)):
            a, b = f[i], f[(i + 1) % len(f)]
            out.setdefault((a, b) if a < b else (b, a), []).append(fi)
    return out


def ilots(points, faces, angle=ANGLE_DEFAUT, aretes=None):
    """Numéro d'îlot de chaque face : faces voisines réunies si l'angle entre elles < angle."""
    aretes = aretes if aretes is not None else _aretes(faces)
    parent = list(range(len(faces)))

    def racine(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    normales = [normale_face(points, f) for f in faces]
    cos_lim = math.cos(math.radians(max(0.0, min(180.0, angle))))
    for fs in aretes.values():
        if len(fs) != 2:
            continue
        a, b = normales[fs[0]], normales[fs[1]]
        if a[0] * b[0] + a[1] * b[1] + a[2] * b[2] >= cos_lim:
            ra, rb = racine(fs[0]), racine(fs[1])
            if ra != rb:
                parent[rb] = ra
    roots, out = {}, []
    for i in range(len(faces)):
        out.append(roots.setdefault(racine(i), len(roots)))
    return out


def hasard_ilot(n, graine=0):
    """0-1 stable pour l'îlot n (même tirage d'une fois à l'autre)."""
    return (zlib.crc32(("%d:%d" % (n, graine)).encode("ascii")) & 0xFFFF) / 65535.0


def calculer(points, faces, angle=ANGLE_DEFAUT, graine=0, haut=1):
    """Valeurs par coin de face : [[(R, G, B, A) pour chaque coin] pour chaque face].

    points : [(x, y, z)] en cm, repère MONDE (le haut est le haut de la scène) ; faces : [[indices]].
    haut : axe vertical (1 = Y, 2 = Z pour une scène Z-up)."""
    aretes = _aretes(faces)
    ilot = ilots(points, faces, angle, aretes)
    par_ilot = {}
    for fi, i in enumerate(ilot):
        par_ilot.setdefault(i, []).append(fi)
    resultat = [None] * len(faces)
    for i, fs in par_ilot.items():
        dans = set(fs)
        verts = set(v for fi in fs for v in faces[fi])
        # bord de l'îlot : arête qui n'a qu'une face DANS l'îlot (bord ouvert ou arête vive coupée)
        voisins, bord = {}, set()
        for fi in fs:
            f = faces[fi]
            for k in range(len(f)):
                a, b = f[k], f[(k + 1) % len(f)]
                cle = (a, b) if a < b else (b, a)
                l = _norme(_sub(points[a], points[b]))
                voisins.setdefault(a, {})[b] = l
                voisins.setdefault(b, {})[a] = l
                if sum(1 for x in aretes[cle] if x in dans) == 1:
                    bord.update(cle)
        # distance au bord le long des arêtes (Dijkstra multi-source)
        dist = dict((v, 0.0) for v in bord)
        tas = [(0.0, v) for v in bord]
        heapq.heapify(tas)
        while tas:
            d, v = heapq.heappop(tas)
            if d > dist.get(v, 1e30):
                continue
            for w, l in voisins.get(v, {}).items():
                nd = d + l
                if nd < dist.get(w, 1e30):
                    dist[w] = nd
                    heapq.heappush(tas, (nd, w))
        hs = [points[v][haut] for v in verts]
        top, bas = max(hs), min(hs)
        a = hasard_ilot(i, graine)
        for fi in fs:
            resultat[fi] = [(dist.get(v, 1000.0), top - points[v][haut], points[v][haut] - bas, a)
                            for v in faces[fi]]
    return resultat, len(par_ilot)


# =========================================================================== Maya
def lire_mesh(shape):
    """(points monde en cm, faces) d'un mesh. Unité de travail convertie en cm."""
    import maya.api.OpenMaya as om
    import maya.cmds as cmds
    sel = om.MSelectionList()
    sel.add(shape)
    fn = om.MFnMesh(sel.getDagPath(0))
    pts = fn.getPoints(om.MSpace.kWorld)
    u = {"mm": 0.1, "cm": 1.0, "m": 100.0, "km": 100000.0, "in": 2.54, "ft": 30.48, "yd": 91.44}.get(
        cmds.currentUnit(query=True, linear=True), 1.0)
    points = [(p.x * u, p.y * u, p.z * u) for p in pts]
    counts, idx = fn.getVertices()
    faces, k = [], 0
    for c in counts:
        faces.append(list(idx[k:k + c]))
        k += c
    return points, faces


def ecrire_colorset(shape, valeurs):
    """Écrit le colorSet jtbGrunge (par coin de face) et demande à MtoA de l'exporter."""
    import maya.api.OpenMaya as om
    import maya.cmds as cmds
    from jerem_grunge.spec import COLORSET
    if COLORSET not in (cmds.polyColorSet(shape, query=True, allColorSets=True) or []):
        cmds.polyColorSet(shape, create=True, colorSet=COLORSET, representation="RGBA", clamped=False)
    sel = om.MSelectionList()
    sel.add(shape)
    fn = om.MFnMesh(sel.getDagPath(0))
    cols, fids, vids = om.MColorArray(), om.MIntArray(), om.MIntArray()
    counts, idx = fn.getVertices()
    k = 0
    for fi, c in enumerate(counts):
        for j in range(c):
            r, g, b, a = valeurs[fi][j]
            cols.append(om.MColor((r, g, b, a)))
            fids.append(fi)
            vids.append(idx[k + j])
        k += c
    courant = fn.currentColorSetName()
    fn.setCurrentColorSetName(COLORSET)
    fn.setFaceVertexColors(cols, fids, vids)
    if courant:
        fn.setCurrentColorSetName(courant)            # l'affichage de l'artiste ne change pas
    if cmds.attributeQuery("aiExportColors", node=shape, exists=True):
        cmds.setAttr(shape + ".aiExportColors", 1)    # sinon Arnold ne voit pas le colorSet


def est_prepare(shape):
    import maya.cmds as cmds
    from jerem_grunge.spec import COLORSET
    try:
        return COLORSET in (cmds.polyColorSet(shape, query=True, allColorSets=True) or [])
    except Exception:
        return False


def preparer(shapes, angle=ANGLE_DEFAUT, graine=0):
    """Prépare chaque mesh ; un mesh qui échoue est sauté. Retour : (nb préparés, [échecs], nb pièces)."""
    import maya.cmds as cmds
    haut = 2 if (cmds.upAxis(query=True, axis=True) or "y").lower() == "z" else 1
    ok, rate, pieces = 0, [], 0
    for sh in shapes:
        try:
            pts, faces = lire_mesh(sh)
            vals, n = calculer(pts, faces, angle, graine, haut)
            ecrire_colorset(sh, vals)
            ok += 1
            pieces += n
        except Exception as e:  # noqa
            rate.append(u"%s : %s" % (sh.split("|")[-1], e))
    return ok, rate, pieces
