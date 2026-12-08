# -*- coding: utf-8 -*-
"""
Mini-scène Maya simulée pour « Asset propre » (export_assets.extract_batch), hors Maya.

    python dev/sim_extract.py          (aussi lancé par dev/check.py)

Ce n'est PAS Maya : la géométrie est réduite à des boîtes, les matrices à des sommes de
translations / rotations. Ça vérifie l'ENCHAÎNEMENT : la copie est faite, nettoyée, exportée puis
supprimée ; l'original garde place, noms et chemins ; un asset qui échoue n'arrête pas les autres.
"""
from __future__ import print_function

import copy as _copy
import json
import os
import re
import sys
import tempfile
import types

MATERIALS = ("lambert", "aiStandardSurface")


class Scene(object):
    def __init__(self):
        self.nodes = {}       # uid -> dict(name, parent, type, attrs)
        self.n = 0
        self.sel = []
        self.fail_freeze = set()   # noms de racines dont le freeze échoue (asset cassé)
        self.frozen_rot = {}       # rotation de la racine au moment du freeze (= ce qui part dans le fichier)
        self.workspace_root = "/proj/"

    # ------------------------------------------------------------ construction
    def add(self, name, type_="transform", parent=None, **attrs):
        self.n += 1
        uid = "U%03d" % self.n
        base = {"t": [0.0, 0.0, 0.0], "r": [0.0, 0.0, 0.0], "s": [1.0, 1.0, 1.0]} if type_ == "transform" else {}
        base.update(attrs)
        self.nodes[uid] = {"name": name, "parent": parent, "type": type_, "attrs": base}
        return uid

    # ------------------------------------------------------------ chemins
    def path(self, uid):
        n = self.nodes[uid]
        if n["type"] not in ("transform", "mesh"):
            return n["name"]
        return (self.path(n["parent"]) if n["parent"] else "") + "|" + n["name"]

    def find(self, key):
        """uid d'un chemin long, d'un nom court unique, ou d'un uid."""
        if key is None:
            return None
        key = key.split(".")[0]
        if key in self.nodes:
            return key
        for uid in self.nodes:
            if self.path(uid) == key:
                return uid
        short = [u for u in self.nodes if self.nodes[u]["name"] == key.split("|")[-1]
                 and (("|" not in key) or self.path(u).endswith(key))]
        return short[0] if len(short) == 1 else None

    def children(self, uid):
        return [u for u, n in self.nodes.items() if n["parent"] == uid]

    def descendants(self, uid):
        out = []
        for c in self.children(uid):
            out.append(c)
            out.extend(self.descendants(c))
        return out

    def chain(self, uid):
        out = []
        while uid:
            out.append(uid)
            uid = self.nodes[uid]["parent"]
        return out

    def world_t(self, uid):
        t = [0.0, 0.0, 0.0]
        for u in self.chain(uid):
            if self.nodes[u]["type"] == "transform":
                t = [a + b for a, b in zip(t, self.nodes[u]["attrs"]["t"])]
        return t

    def matrix(self, uid):
        t = self.world_t(uid)
        r = [0.0, 0.0, 0.0]
        s = [1.0, 1.0, 1.0]
        for u in self.chain(uid):
            a = self.nodes[u]["attrs"]
            r = [x + y for x, y in zip(r, a["r"])]
            s = [x * y for x, y in zip(s, a["s"])]
        return r + [0.0] + s + [0.0] + [0.0, 0.0, 0.0, 0.0] + t + [1.0]

    def bbox(self, uid):
        meshes = [u for u in [uid] + self.descendants(uid) if self.nodes[u]["type"] == "mesh"]
        if not meshes:
            raise RuntimeError("pas de géométrie")
        boxes = []
        for m in meshes:
            b = self.nodes[m]["attrs"]["box"]
            t = self.world_t(m)
            boxes.append([b[0] + t[0], b[1] + t[1], b[2] + t[2], b[3] + t[0], b[4] + t[1], b[5] + t[2]])
        return [min(b[0] for b in boxes), min(b[1] for b in boxes), min(b[2] for b in boxes),
                max(b[3] for b in boxes), max(b[4] for b in boxes), max(b[5] for b in boxes)]

    def unique(self, name, parent, is_dag, skip=None):
        def taken(nm):
            for u, n in self.nodes.items():
                if u == skip or n["name"] != nm:
                    continue
                if not is_dag or n["type"] not in ("transform", "mesh") or n["parent"] == parent:
                    return True
            return False
        if name.endswith("#"):
            base, i = name[:-1], 1
            while taken("%s%d" % (base, i)):
                i += 1
            return "%s%d" % (base, i)
        if not taken(name):
            return name
        base = re.sub(r"\d+$", "", name)
        i = 1
        while taken("%s%d" % (base, i)):
            i += 1
        return "%s%d" % (base, i)

    # ------------------------------------------------------------ module cmds
    def cmds(self):
        S = self
        m = types.ModuleType("maya.cmds")

        def _list(x):
            if x is None:
                return []
            return list(x) if isinstance(x, (list, tuple)) else [x]

        def ls(*a, **k):
            if k.get("selection"):
                items = list(S.sel)
            elif a:
                items = []
                for key in _list(a[0]):
                    if key in S.nodes:
                        items.append(key)
                    else:
                        items += [u for u in S.nodes if S.path(u) == key or S.nodes[u]["name"] == key.split("|")[-1]
                                  and ("|" not in key or S.path(u) == key)]
            else:
                items = list(S.nodes)
            items = [u for u in items if u in S.nodes]
            if "type" in k:
                ts = _list(k["type"])
                items = [u for u in items if S.nodes[u]["type"] in ts]
            if k.get("materials"):
                items = [u for u in items if S.nodes[u]["type"] in MATERIALS]
            if k.get("intermediateObjects"):
                items = []
            if k.get("uuid"):
                return items
            return [S.path(u) if k.get("long") else S.nodes[u]["name"] for u in items]

        def nodeType(n):
            return S.nodes[S.find(n)]["type"]

        def objectType(n, isAType=None):
            return False

        def objExists(n):
            return S.find(n) is not None

        def listRelatives(nodes, **k):
            out = []
            for n in _list(nodes):
                uid = S.find(n)
                if uid is None:
                    continue
                if k.get("parent"):
                    p = S.nodes[uid]["parent"]
                    if p:
                        out.append(p)
                    continue
                kids = S.descendants(uid) if k.get("allDescendents") else S.children(uid)
                if k.get("shapes"):
                    kids = [c for c in kids if S.nodes[c]["type"] == "mesh"]
                if k.get("children") and not k.get("allDescendents"):
                    kids = S.children(uid)
                if "type" in k:
                    kids = [c for c in kids if S.nodes[c]["type"] in _list(k["type"])]
                out += kids
            if not out:
                return None
            return [S.path(u) if k.get("fullPath") else S.nodes[u]["name"] for u in out]

        def duplicate(node, **k):
            src = S.find(node)
            mapping = {}

            def dup(uid, parent):
                n = S.nodes[uid]
                new = S.add(n["name"], n["type"], parent, **_copy.deepcopy(n["attrs"]))
                mapping[uid] = new
                for c in S.children(uid):
                    dup(c, new)
                return new
            root = dup(src, S.nodes[src]["parent"])
            S.nodes[root]["name"] = S.unique(S.nodes[src]["name"], S.nodes[src]["parent"], True, skip=root)
            for sg in [u for u in S.nodes if S.nodes[u]["type"] == "shadingEngine"]:
                mem = S.nodes[sg]["attrs"]["members"]
                mem += [mapping[x] for x in list(mem) if x in mapping]
            return [S.path(root)]

        def parent(node, target=None, world=False):
            uid = S.find(node)
            t = S.world_t(uid)
            r = S.matrix(uid)[:3]
            sc = S.matrix(uid)[4:7]
            dest = S.find(target) if target else None
            if dest:                              # sous un groupe : place monde gardée (groupe sans rotation)
                gt = S.world_t(dest)
                t = [a - b for a, b in zip(t, gt)]
            S.nodes[uid]["parent"] = dest
            S.nodes[uid]["attrs"].update(t=t, r=r, s=sc)
            S.nodes[uid]["name"] = S.unique(S.nodes[uid]["name"], dest, True, skip=uid)
            return [S.nodes[uid]["name"]]

        def group(*a, **k):
            uid = S.add(S.unique(k.get("name", "group#"), None, True))
            return S.nodes[uid]["name"]

        def setAttr(attr, *vals, **k):
            node, _, at = attr.partition(".")
            uid = S.find(node)
            if "lock" in k:
                return
            if at == "rotate":
                S.nodes[uid]["attrs"]["r"] = list(vals)
            elif at == "rotateAxis":
                pass
            else:
                S.nodes[uid]["attrs"][at] = vals[0]

        def getAttr(attr):
            node, _, at = attr.partition(".")
            if at == "rotate":
                return [tuple(S.nodes[S.find(node)]["attrs"]["r"])]
            return S.nodes[S.find(node)]["attrs"].get(at)

        def move(x, y, z, node, **k):
            uid = S.find(node)
            t = S.nodes[uid]["attrs"]["t"]
            S.nodes[uid]["attrs"]["t"] = [t[0] + x, t[1] + y, t[2] + z]

        def makeIdentity(node, **k):
            uid = S.find(node)
            if re.sub(r"\d+$", "", S.nodes[uid]["name"]) in S.fail_freeze:
                raise RuntimeError("freeze impossible (simulé)")
            S.frozen_rot[re.sub(r"\d+$", "", S.nodes[uid]["name"])] = list(S.nodes[uid]["attrs"]["r"])
            for m in [u for u in [uid] + S.descendants(uid) if S.nodes[u]["type"] == "mesh"]:
                t = [a - b for a, b in zip(S.world_t(m), S.world_t(S.nodes[uid]["parent"]) if S.nodes[uid]["parent"]
                                           else [0, 0, 0])]
                b = S.nodes[m]["attrs"]["box"]
                S.nodes[m]["attrs"]["box"] = [b[0] + t[0], b[1] + t[1], b[2] + t[2], b[3] + t[0], b[4] + t[1],
                                              b[5] + t[2]]
            for u in [uid] + S.descendants(uid):
                if S.nodes[u]["type"] == "transform":
                    S.nodes[u]["attrs"].update(t=[0.0, 0.0, 0.0], r=[0.0, 0.0, 0.0], s=[1.0, 1.0, 1.0])

        def exactWorldBoundingBox(node):
            return S.bbox(S.find(node))

        def xform(node, **k):
            uid = S.find(node)
            if k.get("query") and k.get("matrix"):
                return S.matrix(uid)
            if "pivots" in k:
                S.nodes[uid]["attrs"]["pivot"] = list(k["pivots"])

        def rename(node, new):
            uid = S.find(node)
            new = new.lstrip(":")
            n = S.nodes[uid]
            n["name"] = S.unique(new, n["parent"], n["type"] in ("transform", "mesh"), skip=uid)
            return n["name"]

        def delete(nodes, **k):
            if k.get("constructionHistory"):
                return
            for node in _list(nodes):
                uid = S.find(node)
                if uid is None:
                    continue
                for u in [uid] + S.descendants(uid):
                    S.nodes.pop(u, None)
                    for sg in [x for x in S.nodes if S.nodes[x]["type"] == "shadingEngine"]:
                        mem = S.nodes[sg]["attrs"]["members"]
                        if u in mem:
                            mem.remove(u)

        def listConnections(nodes, **k):
            out = []
            for n in _list(nodes):
                node, _, at = n.partition(".")
                uid = S.find(node)
                if uid is None:
                    continue
                if k.get("type") == "shadingEngine":
                    out += [sg for sg in S.nodes if S.nodes[sg]["type"] == "shadingEngine"
                            and uid in S.nodes[sg]["attrs"]["members"]]
                elif at == "surfaceShader":
                    out.append(S.nodes[uid]["attrs"]["mat"])
            out = [S.nodes[u]["name"] for u in out if u in S.nodes]
            return out or None

        def listHistory(nodes):
            out = []
            for n in _list(nodes):
                uid = S.find(n)
                if uid:
                    out.append(uid)
                    out += S.nodes[uid]["attrs"].get("files", [])
            return [S.nodes[u]["name"] for u in out]

        def file(path=None, **k):
            if k.get("exportSelected"):
                root = S.find(S.sel[0])
                shapes = [u for u in S.descendants(root) if S.nodes[u]["type"] == "mesh"]
                sgs = [sg for sg in S.nodes if S.nodes[sg]["type"] == "shadingEngine"
                       and set(shapes) & set(S.nodes[sg]["attrs"]["members"])]
                mats = [S.nodes[sg]["attrs"]["mat"] for sg in sgs]
                files = [f for mt in mats for f in S.nodes[mt]["attrs"].get("files", [])]
                data = {"dag": sorted(S.path(u) for u in [root] + S.descendants(root)),
                        "bbox": S.bbox(root), "sg": sorted(S.nodes[u]["name"] for u in sgs),
                        "mat": sorted(S.nodes[u]["name"] for u in mats),
                        "tex": sorted(S.nodes[f]["attrs"]["fileTextureName"] for f in files),
                        "files": sorted(S.nodes[f]["name"] for f in files),
                        "matrix_root": S.matrix(root)}
                with open(path, "w") as f:
                    json.dump(data, f)
                return path
            return ""

        def select(nodes=None, **k):
            if k.get("clear"):
                S.sel = []
                return
            S.sel = [S.find(n) for n in _list(nodes) if S.find(n)]

        def workspace(**k):
            return S.workspace_root

        def referenceQuery(*a, **k):
            return False

        def undoInfo(**k):
            return None

        for name, fn in list(locals().items()):
            if callable(fn) and not name.startswith("_") and name not in ("S", "m", "k"):
                setattr(m, name, fn)
        return m


def build_scene():
    """Un décor : une caisse dans un groupe déplacé et tournée, un tonneau à la racine, un asset cassé."""
    S = Scene()
    setg = S.add("SET", t=[100.0, 0.0, 50.0])
    crate = S.add("pasted__Crate", parent=setg, t=[10.0, 5.0, 0.0], r=[0.0, 37.0, 0.0])
    body = S.add("Crate_body", parent=crate)
    sh1 = S.add("Crate_bodyShape", "mesh", body, box=[-1.0, 0.0, -1.0, 1.0, 2.0, 1.0])
    lid = S.add("Crate_lid1", parent=crate, t=[0.0, 2.0, 0.0])
    sh2 = S.add("polySurfaceShape3", "mesh", lid, box=[-1.0, 0.0, -1.0, 1.0, 0.2, 1.0])
    S.add("trash", parent=crate)
    barrel = S.add("Barrel", t=[5.0, 0.0, 5.0])
    bgeo = S.add("Barrel_GEO", parent=barrel)
    sh3 = S.add("Barrel_GEOShape", "mesh", bgeo, box=[-0.5, -0.3, -0.5, 0.5, 1.2, 0.5])
    broken = S.add("Broken", t=[0.0, 0.0, 9.0])
    bg = S.add("Broken_mesh", parent=broken)
    sh4 = S.add("Broken_meshShape", "mesh", bg, box=[0.0, 0.0, 0.0, 1.0, 1.0, 1.0])
    S.fail_freeze.add("Broken")
    f1 = S.add("ns:file1", "file", fileTextureName="sourceimages/crate_diff.png")
    m1 = S.add("ns:crateMat", "aiStandardSurface", files=[f1])
    S.add("crateMatSG", "shadingEngine", mat=m1, members=[sh1, sh2])
    m2 = S.add("Barrel_MAT", "lambert")
    S.add("Barrel_MATSG", "shadingEngine", mat=m2, members=[sh3, sh4])
    return S, {"crate": crate, "barrel": barrel, "broken": broken}


def snapshot(S):
    """Ce qui ne doit pas bouger : noms, parents, transforms, chemins de textures, membres des SG."""
    out = {}
    for u, n in S.nodes.items():
        a = dict(n["attrs"])
        if n["type"] == "shadingEngine":
            a["members"] = sorted(a["members"])
        out[u] = (n["name"], n["parent"], json.dumps(a, sort_keys=True), S.matrix(u) if n["type"] == "transform"
                  else None)
    return out


def run(verbose=True):
    """Retourne [messages d'erreur] (vide = tout va bien)."""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if root not in sys.path:
        sys.path.insert(0, root)
    errs = []
    S, ids = build_scene()
    fake = S.cmds()
    old = sys.modules.get("maya.cmds")
    maya_pkg = sys.modules.get("maya")
    old_attr = getattr(maya_pkg, "cmds", None)
    sys.modules["maya.cmds"] = fake
    if maya_pkg is not None:
        maya_pkg.cmds = fake          # « import maya.cmds as cmds » lit l'attribut du paquet
    try:
        from jerem_toolbox.tools.pipeline import export_assets as EA
        from jerem_toolbox.core import maya_utils as MU
        old_ea, old_mu = EA.cmds, MU.cmds
        EA.cmds = MU.cmds = fake
        out = tempfile.mkdtemp(prefix="jtb_extract_")
        try:
            before = snapshot(S)
            S.sel = [ids["crate"], ids["barrel"], ids["broken"]]
            roots = EA.extract_roots()
            res = EA.extract_batch(roots, out, {"file_type": "mayaAscii"})
            after = snapshot(S)
            by = {r["name"]: r for r in res}
            if sorted(by) != ["Barrel", "Broken", "Crate"]:
                errs.append("noms d'assets : %s" % sorted(by))
            if by.get("Broken", {}).get("error") is None:
                errs.append("l'asset cassé aurait dû échouer")
            for nm in ("Crate", "Barrel"):
                if by.get(nm, {}).get("error"):
                    errs.append("%s a échoué : %s" % (nm, by[nm]["error"]))
                if by.get(nm, {}).get("moved"):
                    errs.append("%s : l'original a bougé %s" % (nm, by[nm]["moved"]))
            if before != after:
                diff = [(before.get(k), after.get(k)) for k in set(before) | set(after) if before.get(k) != after.get(k)]
                errs.append("la scène a changé (copie restée, nom ou chemin pas remis) : %s" % diff[:3])
            if [S.nodes[u]["name"] for u in S.sel] != ["pasted__Crate", "Barrel", "Broken"]:
                errs.append("sélection pas rendue")
            crate = json.load(open(os.path.join(out, "Crate.ma")))
            want_dag = ["|Crate_grp", "|Crate_grp|Crate_body_mesh", "|Crate_grp|Crate_body_mesh|Crate_body_meshShape",
                        "|Crate_grp|Crate_lid_01_mesh", "|Crate_grp|Crate_lid_01_mesh|Crate_lid_01_meshShape"]
            if crate["dag"] != want_dag:
                errs.append("hiérarchie exportée : %s" % crate["dag"])
            b = crate["bbox"]
            if abs((b[0] + b[3]) / 2) > 1e-6 or abs(b[1]) > 1e-6 or abs((b[2] + b[5]) / 2) > 1e-6:
                errs.append("pivot bas-centre pas en 0,0,0 : %s" % b)
            if abs(b[4] - b[1] - 2.2) > 1e-6:
                errs.append("taille changée : %s" % b)
            if crate["matrix_root"][:3] != [0.0, 0.0, 0.0] or crate["matrix_root"][12:15] != [0.0, 0.0, 0.0]:
                errs.append("racine pas figée / pas droite : %s" % crate["matrix_root"])
            if crate["mat"] != ["crateMat_SH"] or crate["sg"] != ["crateMat_SG"]:
                errs.append("shaders exportés : %s %s" % (crate["mat"], crate["sg"]))
            if crate["files"] != ["file1"]:
                errs.append("namespace du réseau de shading gardé dans le fichier : %s" % crate["files"])
            if crate["tex"] != ["/proj/sourceimages/crate_diff.png"]:
                errs.append("chemin de texture exporté : %s" % crate["tex"])
            barrel = json.load(open(os.path.join(out, "Barrel.ma")))
            if barrel["dag"][0] != "|Barrel_grp" or "|Barrel_grp|Barrel_mesh" not in barrel["dag"]:
                errs.append("tonneau exporté : %s" % barrel["dag"])
            if os.path.exists(os.path.join(out, "Broken.ma")):
                errs.append("fichier écrit pour l'asset cassé")
            # 2e passe sans nomenclature : la racine garde le nom de l'original (homonyme à la racine de la
            # scène : renommé le temps de l'export, puis remis)
            S.sel = [ids["barrel"]]
            res2 = EA.extract_batch(EA.extract_roots(), out, {"file_type": "mayaAscii", "nomenclature": False,
                                                              "shaders": False, "pivot": "center"})
            # Barrel.ma existe déjà : le 2e export ne doit PAS l'écraser (bug remonté par Jérémie)
            if not os.path.exists(os.path.join(out, "Barrel_2.ma")) or not res2[0].get("bumped"):
                errs.append("2e export : Barrel.ma écrasé au lieu de Barrel_2.ma")
            if json.load(open(os.path.join(out, "Barrel.ma")))["dag"][0] != "|Barrel_grp":
                errs.append("2e export : le premier Barrel.ma a été modifié")
            b2 = json.load(open(os.path.join(out, "Barrel_2.ma")))
            if res2[0]["error"] or b2["dag"][0] != "|Barrel" or b2["mat"] != ["Barrel_MAT"]:
                errs.append("sans nomenclature : %s %s" % (res2[0]["error"], b2["dag"][:1] + b2["mat"]))
            bb = b2["bbox"]
            if abs((bb[1] + bb[4]) / 2) > 1e-6:
                errs.append("pivot centre pas en 0 : %s" % bb)
            if snapshot(S) != before:
                errs.append("2e passe : la scène a changé")
            # asset Sketchfab couché : X -90 GARDÉ par défaut, Y 25 (posé dans le décor) remis à 0
            statue = S.add("Statue", r=[-90.0, 25.0, 0.0], t=[3.0, 0.0, 3.0])
            S.add("StatueShape", "mesh", statue, box=[-1.0, 0.0, -1.0, 1.0, 3.0, 1.0])
            S.sel = [statue]
            EA.extract_batch(EA.extract_roots(), out, {"file_type": "mayaAscii"})
            if S.frozen_rot.get("Statue") != [-90.0, 0.0, 0.0]:
                errs.append("rotation gardée (défaut X) : %s au lieu de [-90, 0, 0]" % S.frozen_rot.get("Statue"))
            EA.extract_batch(EA.extract_roots(), out, {"file_type": "mayaAscii", "keep_rx": False})
            if S.frozen_rot.get("Statue") != [0.0, 0.0, 0.0]:
                errs.append("aucune rotation gardée : %s" % S.frozen_rot.get("Statue"))
            EA.extract_batch(EA.extract_roots(), out, {"file_type": "mayaAscii", "keep_ry": True})
            if S.frozen_rot.get("Statue") != [-90.0, 25.0, 0.0]:
                errs.append("X et Y gardées : %s" % S.frozen_rot.get("Statue"))
            if S.nodes[statue]["attrs"]["r"] != [-90.0, 25.0, 0.0]:
                errs.append("l'original de la statue a été tourné")
            # tout dans UN fichier : caisse (dans SET) + tonneau (racine), disposition gardée, ensemble en 0,0,0
            before1 = snapshot(S)
            S.sel = [ids["crate"], ids["barrel"]]
            r1 = EA.extract_batch(EA.extract_roots(), out, {"file_type": "mayaAscii", "single_file": True})
            if len(r1) != 1 or r1[0]["error"] or r1[0]["moved"]:
                errs.append("un seul fichier : %s" % r1)
            else:
                one = json.load(open(os.path.join(out, r1[0]["file"])))
                kids = [d for d in one["dag"] if d.count("|") == 2]
                if len(kids) != 2 or not any("Crate" in k for k in kids) or not any("Barrel" in k for k in kids):
                    errs.append("un seul fichier : contenu %s" % one["dag"])
                bb = one["bbox"]
                if abs((bb[0] + bb[3]) / 2) > 1e-6 or abs(bb[1]) > 1e-6 or abs((bb[2] + bb[5]) / 2) > 1e-6:
                    errs.append("un seul fichier : ensemble pas posé en 0,0,0 : %s" % bb)
            if snapshot(S) != before1:
                errs.append("un seul fichier : la scène a changé (copie restée ?)")
        finally:
            EA.cmds, MU.cmds = old_ea, old_mu
            import shutil
            shutil.rmtree(out, ignore_errors=True)
    finally:
        if old is not None:
            sys.modules["maya.cmds"] = old
        if maya_pkg is not None:
            maya_pkg.cmds = old_attr
    if verbose:
        print("OK" if not errs else "\n".join(errs))
    return errs


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, here)
    import fake_maya
    fake_maya.install()
    sys.exit(1 if run() else 0)
