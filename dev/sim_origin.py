# -*- coding: utf-8 -*-
"""
« Origine » (quick_actions.bottom_pivot_to_origin) sur une mini-scène aux VRAIES matrices (rotation, échelle),
hors Maya. Lancé par dev/check.py.

Bug remonté par Jérémie (0.36.2) : « Origine bouge LE PIVOT et pas le mesh ». Vérifie : objet dans un groupe
tourné + à l'échelle, translate verrouillés (déplacé puis reverrouillé), enfant ET groupe sélectionnés (pas de
double déplacement), et le pire cas où Maya ignore le 1er déplacement (2e méthode).
"""
from __future__ import print_function
import math, sys, types
import os
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]

def mat(t, ry, s):
    c, n = math.cos(math.radians(ry)), math.sin(math.radians(ry))
    return [c*s, 0, -n*s, 0, 0, s, 0, 0, n*s, 0, c*s, 0, t[0], t[1], t[2], 1]
def mul(a, b):  # lignes (convention Maya : v * M)
    return [sum(a[r*4+k]*b[k*4+c] for k in range(4)) for r in range(4) for c in range(4)]
def inv_affine(m):
    a = [[m[r*4+c] for c in range(3)] for r in range(3)]
    det = (a[0][0]*(a[1][1]*a[2][2]-a[1][2]*a[2][1]) - a[0][1]*(a[1][0]*a[2][2]-a[1][2]*a[2][0])
           + a[0][2]*(a[1][0]*a[2][1]-a[1][1]*a[2][0]))
    i = [[(a[(c+1) % 3][(r+1) % 3]*a[(c+2) % 3][(r+2) % 3]-a[(c+1) % 3][(r+2) % 3]*a[(c+2) % 3][(r+1) % 3])/det
          for c in range(3)] for r in range(3)]
    t = [-(m[12]*i[0][c]+m[13]*i[1][c]+m[14]*i[2][c]) for c in range(3)]
    return [i[0][0], i[0][1], i[0][2], 0, i[1][0], i[1][1], i[1][2], 0, i[2][0], i[2][1], i[2][2], 0, t[0], t[1], t[2], 1]
def pt(v, m):
    return [v[0]*m[0+c]+v[1]*m[4+c]+v[2]*m[8+c]+m[12+c] for c in range(3)]


def run_one(pire):
    PIRE = [pire]
    N = {}
    def add(name, parent, t, ry=0, s=1, box=None, lock=False):
        N[name] = dict(parent=parent, t=list(t), ry=ry, s=s, box=box, piv=[0, 0, 0], lock=lock)
    def world(n):
        m = mat(N[n]["t"], N[n]["ry"], N[n]["s"])
        p = N[n]["parent"]
        return mul(m, world(p)) if p else m
    def path(n):
        return (path(N[n]["parent"]) if N[n]["parent"] else "") + "|" + n
    def find(x):
        return x.split("|")[-1].split(".")[0]

    c = types.ModuleType("maya.cmds")
    c.ls = lambda *a, **k: [path(n) for n in SEL]
    c.objExists = lambda n: find(n) in N
    c.nodeType = lambda n: "transform"
    c.objectType = lambda n, isAType=None: isAType == "transform"
    c.listRelatives = lambda *a, **k: None
    c.listConnections = lambda *a, **k: None
    def bbox(n):
        b = N[find(n)]["box"]; m = world(find(n))
        pts = [pt([x, y, z], m) for x in (b[0], b[3]) for y in (b[1], b[4]) for z in (b[2], b[5])]
        return [min(p[i] for p in pts) for i in range(3)] + [max(p[i] for p in pts) for i in range(3)]
    c.exactWorldBoundingBox = bbox
    def xform(n, **k):
        n = find(n)
        if k.get("query"):
            return pt(N[n]["piv"], world(n))           # pivot stocké en local
        if "pivots" in k:
            N[n]["piv"] = pt(list(k["pivots"]), inv_affine(world(n)))
        if "translation" in k:
            if N[n]["lock"] or PIRE[0]:
                return              # verrouillé (ou pire cas : Maya ignore le déplacement) : rien ne bouge
            p = N[n]["parent"]
            d = list(k["translation"])
            loc = pt(d, inv_affine(world(p))) if p else d
            o = pt([0, 0, 0], inv_affine(world(p))) if p else [0, 0, 0]
            N[n]["t"] = [N[n]["t"][i] + loc[i] - o[i] for i in range(3)]
    c.xform = xform
    def getAttr(a, lock=False, **k):
        n, at = find(a), a.split(".")[-1]
        if lock:
            return N[n]["lock"] and at.startswith("translate")
        if at == "translate":
            return [tuple(N[n]["t"])]
        if at.startswith("parentInverseMatrix"):
            p = N[n]["parent"]
            return inv_affine(world(p)) if p else [1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1]
    c.getAttr = getAttr
    def setAttr(a, *v, **k):
        n, at = find(a), a.split(".")[-1]
        if "lock" in k:
            if at == "translate":
                N[n]["lock"] = k["lock"]
            return
        if N[n]["lock"]:
            raise RuntimeError("locked")
        N[n]["t"] = list(v)
    c.setAttr = setAttr
    c.undoInfo = lambda **k: None
    c.inViewMessage = lambda **k: None
    c.warning = lambda *a: None
    old = (sys.modules["maya.cmds"], sys.modules["maya"].cmds, None, None)
    sys.modules["maya.cmds"] = c; sys.modules["maya"].cmds = c
    from jerem_toolbox.core import maya_utils as MU
    from jerem_toolbox.tools.scene import quick_actions as QA
    old = (old[0], old[1], MU.cmds, QA.cmds)
    oldmsg = (MU.info, MU.warn, QA.info, QA.warn)
    MU.cmds = c
    MU.info = MU.warn = lambda *a, **k: None
    QA.cmds = c; QA.info = MU.info; QA.warn = MU.warn

    add("SET", None, [100, 0, 50], ry=30, s=2)
    add("Crate", "SET", [10, 5, -3], ry=37, s=1, box=[-1, 0, -1, 1, 2, 1])
    add("Lid", "Crate", [0, 2, 0], box=[-1, 0, -1, 1, 0.2, 1])
    add("Barrel", None, [5, 3, 5], box=[-0.5, -0.3, -0.5, 0.5, 1.2, 0.5], lock=True)
    SEL = ["Crate", "Lid", "Barrel"]   # enfant + parent sélectionnés, et un objet verrouillé
    QA.bottom_pivot_to_origin()
    ok = True
    for n in ("Crate", "Barrel"):
        rp = xform(n, query=True)
        b = bbox(n)
        ok &= max(abs(v) for v in rp) < 1e-6 and abs(b[1]) < 1e-6
    errs = []
    if not ok:
        errs.append(u"pivot pas en 0,0,0 ou boîte pas posée au sol (pire cas=%s)" % pire)
    if not N["Barrel"]["lock"]:
        errs.append(u"verrou des translate pas remis")
    if N["Lid"]["t"] != [0, 2, 0]:
        errs.append(u"enfant sélectionné avec son groupe déplacé deux fois")
    sys.modules["maya.cmds"], sys.modules["maya"].cmds, MU.cmds, QA.cmds = old
    MU.info, MU.warn, QA.info, QA.warn = oldmsg
    return errs


def run():
    return run_one(False) + run_one(True)


if __name__ == "__main__":
    import fake_maya
    fake_maya.install()
    e = run()
    print("\n".join(e) if e else "OK")
    sys.exit(1 if e else 0)
