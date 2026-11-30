# -*- coding: utf-8 -*-
"""
Briques de topologie partagees par NGon Fixer et Grid Fill.

    ngons(shape)                      faces a 5 cotes ou plus
    is_convex(points, normal)         n-gon convexe ? (projete dans son plan)
    poke_to_quads(shape, face, ...)   n-gon convexe -> sommet central + quads :
                                      poke (eventail de triangles), puis suppression
                                      d'un rayon sur deux. n pair -> n/2 quads ;
                                      n impair -> quads + 1 triangle.
                                      Le sommet central est pose SUR la courbure
                                      (sphere, cylindre) d'apres les normales du bord.
    triangulate_quadrangulate(...)    n-gon concave -> triangles -> quads (Quadrangulate)

UV, assignations de shaders et durete des aretes sont conserves par les commandes
natives utilisees (polyPoke, polyDelEdge, polyTriangulate, polyQuad).
"""
from __future__ import division, print_function

import math

import maya.api.OpenMaya as om
import maya.cmds as cmds


def fn_mesh(shape):
    sl = om.MSelectionList()
    sl.add(shape)
    return om.MFnMesh(sl.getDagPath(0))


def ngons(shape, min_sides=5):
    fn = fn_mesh(shape)
    counts, _ = fn.getVertices()
    return [i for i, c in enumerate(counts) if c >= min_sides]


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _norm(a):
    ln = math.sqrt(_dot(a, a)) or 1.0
    return (a[0] / ln, a[1] / ln, a[2] / ln)


def is_convex(points, normal):
    """Points dans l'ordre du polygone ; vrai si tous les virages tournent du meme cote."""
    n = len(points)
    sign = 0
    for i in range(n):
        a, b, c = points[i - 1], points[i], points[(i + 1) % n]
        z = _dot(_cross(_sub(b, a), _sub(c, b)), normal)
        if abs(z) < 1e-12:
            continue
        s = 1 if z > 0 else -1
        if sign == 0:
            sign = s
        elif s != sign:
            return False
    return True


def curved_center(points, normals, face_normal):
    """Centre du n-gon pose sur la surface courbe que les normales du bord decrivent.

    Fleche d'une calotte : |p - c| * tan(angle(n_i, N) / 2), dans le sens de la bosse.
    """
    k = len(points)
    c = (sum(p[0] for p in points) / k, sum(p[1] for p in points) / k, sum(p[2] for p in points) / k)
    hs = []
    for p, nrm in zip(points, normals):
        d = math.sqrt(_dot(_sub(p, c), _sub(p, c)))
        cosang = max(-1.0, min(1.0, _dot(_norm(nrm), face_normal)))
        ang = math.acos(cosang)
        bulge = 1.0 if _dot(nrm, _sub(p, c)) >= 0 else -1.0
        hs.append(bulge * d * math.tan(ang / 2.0))
    h = sum(hs) / len(hs) if hs else 0.0
    return (c[0] + face_normal[0] * h, c[1] + face_normal[1] * h, c[2] + face_normal[2] * h)


def face_data(shape, face):
    fn = fn_mesh(shape)
    verts = list(fn.getPolygonVertices(face))
    pts = [tuple(fn.getPoint(v, om.MSpace.kWorld))[:3] for v in verts]
    nrms = [tuple(fn.getVertexNormal(v, True, om.MSpace.kWorld)) for v in verts]
    fnorm = _norm(tuple(fn.getPolygonNormal(face, om.MSpace.kWorld)))
    return verts, pts, nrms, fnorm


def poke_to_quads(shape, face, rotation=0, follow_curvature=True, offset=0.0):
    """n-gon -> quads autour d'un centre. Retourne (centre_vertex, quads, triangles)."""
    verts, pts, nrms, fnorm = face_data(shape, face)
    n = len(verts)
    before = cmds.polyEvaluate(shape, vertex=True)
    center_pos = curved_center(pts, nrms, fnorm) if follow_curvature else None
    cmds.polyPoke("%s.f[%d]" % (shape, face), constructionHistory=False)
    center = before                                    # polyPoke ajoute UN sommet, en dernier
    if center_pos is not None or offset:
        p = center_pos or tuple(cmds.pointPosition("%s.vtx[%d]" % (shape, center), world=True))
        p = (p[0] + fnorm[0] * offset, p[1] + fnorm[1] * offset, p[2] + fnorm[2] * offset)
        cmds.xform("%s.vtx[%d]" % (shape, center), worldSpace=True, translation=p)
    # rayons tries par angle autour du centre
    sl = om.MSelectionList()
    sl.add(shape)
    it = om.MItMeshVertex(sl.getDagPath(0))
    it.setIndex(center)
    spokes = list(it.getConnectedEdges())
    c = tuple(cmds.pointPosition("%s.vtx[%d]" % (shape, center), world=True))
    fn = fn_mesh(shape)
    ref = None
    keyed = []
    for e in spokes:
        a, b = fn.getEdgeVertices(e)
        other = b if a == center else a
        d = _sub(tuple(fn.getPoint(other, om.MSpace.kWorld))[:3], c)
        if ref is None:
            ref = _norm(d)
        u = ref
        v = _cross(fnorm, u)
        keyed.append((math.atan2(_dot(d, v), _dot(d, u)), e))
    keyed.sort()
    doomed = spokes_to_delete([e for _a, e in keyed], rotation)
    if doomed:
        cmds.polyDelEdge(["%s.e[%d]" % (shape, e) for e in doomed], cleanVertices=False,
                         constructionHistory=False)
    quads = n // 2
    return center, quads, n % 2


def spokes_to_delete(ordered, rotation=0):
    """Un rayon sur deux, sans jamais en supprimer deux voisins (n impair -> 1 triangle)."""
    n = len(ordered)
    s = rotation % 2
    return [ordered[(s + 2 * k) % n] for k in range(n // 2)]


def triangulate_quadrangulate(shape, face, angle=30):
    """n-gon concave : triangules puis regroupes en quads quand c'est possible."""
    before = cmds.polyEvaluate(shape, face=True)
    cmds.polyTriangulate("%s.f[%d]" % (shape, face), constructionHistory=False)
    after = cmds.polyEvaluate(shape, face=True)
    new = ["%s.f[%d]" % (shape, face)] + ["%s.f[%d]" % (shape, i) for i in range(before, after)]
    cmds.polyQuad(new, angle=angle, keepGroupBorder=True, keepTextureBorders=True,
                  keepHardEdges=True, constructionHistory=False)
