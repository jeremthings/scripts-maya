# -*- coding: utf-8 -*-
"""
Wetness sur un petit graphe Maya simulé (hors Maya), lancé par dev/check.py.

Vérifie (0.36.7) :
  - l'aperçu du masque passe PAR LE SHADER (émission = masque, le reste éteint) et revient EXACTEMENT
    (valeurs et branchements, coat de la pluie compris) ; aperçu « Couleurs » : un canal par étape ;
  - le relief des flaques : posé seulement si demandé, sur la normale existante, retiré proprement ;
  - sécher un shader qui a le relief rend SA normal map d'origine (bug évité avant livraison).
"""
from __future__ import print_function

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]


class Graphe(object):
    """Nœuds typés, valeurs d'attributs, connexions dst -> src, attributs dynamiques."""

    def __init__(self):
        self.types = {}
        self.vals = {}
        self.con = {}
        self.dyn = set()

    def add(self, name, t, **vals):
        self.types[name] = t
        for a, v in vals.items():
            self.vals[name + "." + a] = v
        return name

    # ------------------------------------------------------------ cmds
    def objExists(self, n):
        return n.split(".")[0] in self.types

    def shadingNode(self, t, name=None, **k):
        return self.add(name, t)

    def attributeQuery(self, a, node=None, exists=False, **k):
        if (node, a) in self.dyn:
            return True
        if a.startswith("jtb"):                 # attributs dynamiques : seulement s'ils ont été créés
            return False
        return (node + "." + a) in self.vals or any(d == node + "." + a for d in self.con) or \
            self.types.get(node) in ("aiStandardSurface", "bump2d", "aiFlat", "multiplyDivide", "blendColors")

    def addAttr(self, n, longName=None, **k):
        self.dyn.add((n, longName))

    def deleteAttr(self, plug):
        n, a = plug.split(".", 1)
        self.dyn.discard((n, a))
        self.vals.pop(plug, None)

    def getAttr(self, plug):
        v = self.vals.get(plug, 0.0)
        return [tuple(v)] if isinstance(v, (list, tuple)) else v

    def setAttr(self, plug, *v, **k):
        self.vals[plug] = v[0] if len(v) == 1 else tuple(v)

    def connectAttr(self, s, d, force=False):
        self.con[d] = s

    def disconnectAttr(self, s, d):
        if self.con.get(d) == s:
            del self.con[d]

    def listConnections(self, plug, source=True, destination=True, plugs=False, **k):
        out = []
        if source and plug in self.con:
            out.append(self.con[plug])
        if destination:
            out += [d for d, s in self.con.items() if s == plug]
        return (out if plugs else [p.split(".")[0] for p in out]) or None

    def delete(self, n):
        for x in (n if isinstance(n, (list, tuple)) else [n]):
            self.types.pop(x, None)
            for d in [d for d, s in self.con.items() if d.startswith(x + ".") or s.startswith(x + ".")]:
                del self.con[d]

    def ls(self, *a, **k):
        if k.get("materials"):
            return [n for n, t in self.types.items() if t == "aiStandardSurface"]
        if k.get("type"):
            return [n for n, t in self.types.items() if t == k["type"]]
        return list(self.types)

    def select(self, *a, **k):
        pass

    def undoInfo(self, *a, **k):
        pass


def scene():
    g = Graphe()
    g.add("sol_SH", "aiStandardSurface", base=0.8, specular=1.0, coat=0.0, transmission=0.0, subsurface=0.0,
          sheen=0.0, emission=0.0, emissionColor=(1.0, 1.0, 1.0))
    g.add("nrm", "bump2d")
    g.add("sol_wetCoat", "multiplyDivide")
    g.connectAttr("nrm.outNormal", "sol_SH.normalCamera")
    g.connectAttr("sol_wetCoat.outputX", "sol_SH.coat")          # la pluie branche le coat
    for n, t in (("JTB_Wet_puddles", "multiplyDivide"), ("JTB_Wet_wallWet", "multiplyDivide"),
                 ("JTB_Wet_leakAmount", "multiplyDivide"), ("JTB_Wet_mask", "clamp")):
        g.add(n, t)
    return g


def run():
    import fake_maya
    fake_maya.install()
    from jerem_toolbox.tools.shading import wetness as WT
    from jerem_toolbox.core import maya_utils as MU
    errs = []

    def ok(c, msg):
        if not c:
            errs.append(msg)

    g = scene()
    patch = {"cmds": g, "refresh_leak_sources": lambda: None, "wet_shaders": lambda: ["sol_SH"],
             "shaders_from_selection": lambda: [], "info": lambda *a, **k: None, "warn": lambda *a, **k: None}
    saved = {k: getattr(WT, k) for k in patch}
    saved_mu = MU.cmds
    try:
        for k, v in patch.items():
            setattr(WT, k, v)
        MU.cmds = g
        avant = (dict(g.con), dict(g.vals))
        # ---------------------------------------------------------------- aperçu par le shader
        ok(WT.preview_mask("final") == 1, "aperçu : 1 shader")
        ok(g.con.get("sol_SH.emissionColor") == "JTB_Wet_preview.outColor", "aperçu : émission = masque")
        ok(g.vals.get("sol_SH.emission") == 1.0 and g.vals.get("sol_SH.base") == 0.0
           and "sol_SH.coat" not in g.con, "aperçu : le reste du shader éteint (coat de la pluie débranché)")
        ok(all(g.con.get("JTB_Wet_preview.color" + c) == "JTB_Wet_mask.outputR" for c in "RGB"),
           "aperçu final : masque en gris")
        WT.preview_mask("colors")
        ok(g.con.get("JTB_Wet_preview.colorR") == "JTB_Wet_wallWet.outputX"
           and g.con.get("JTB_Wet_preview.colorG") == "JTB_Wet_leakAmount.outputX"
           and g.con.get("JTB_Wet_preview.colorB") == "JTB_Wet_puddles.outputX",
           "aperçu couleurs : R taches, V coulures, B flaques")
        ok(WT.preview_mask(None) == 1, "retour : 1 shader rendu")
        ok(g.con == avant[0], "retour : branchements exacts %r" % {k: v for k, v in g.con.items() if avant[0].get(k) != v})
        ok(all(g.vals.get(k) == v for k, v in avant[1].items()), "retour : valeurs exactes")
        ok("JTB_Wet_preview" not in g.types and ("sol_SH", WT.PREVIEW_SH) not in g.dyn, "retour : rien ne traîne")
        # ---------------------------------------------------------------- relief des flaques
        ok(not WT.has_puddle_bump("sol_SH"), "relief : jamais par défaut")
        WT.set_puddle_bump("sol_SH", True, 0.5)
        ok(g.con.get("sol_SH.normalCamera") == "sol_SH_wetBump.outNormal"
           and g.con.get("sol_SH_wetBump.normalCamera") == "nrm.outNormal"
           and g.con.get("sol_SH_wetBump.bumpValue") == "JTB_Wet_puddles.outputX",
           "relief : sur la normal map existante, piloté par les flaques (sol seulement)")
        ok(abs(g.vals.get("sol_SH_wetBump.bumpDepth", 0) - WT.bump_depth(0.5)) < 1e-9, "relief : force")
        WT.set_puddle_bump("sol_SH", False)
        ok(g.con.get("sol_SH.normalCamera") == "nrm.outNormal" and "sol_SH_wetBump" not in g.types,
           "relief retiré : normal map d'origine rebranchée")
        # ---------------------------------------------------------------- sécher avec le relief
        import json
        g.add("sol_SH_wetNormal", "blendColors")
        g.vals["sol_SH." + WT.ORIG] = json.dumps({"normalCamera": {"plug": "nrm.outNormal", "value": [0, 0, 0]}})
        g.dyn.add(("sol_SH", WT.ORIG))
        g.connectAttr("sol_SH_wetNormal.output", "sol_SH.normalCamera")   # normale de la pluie
        WT.set_puddle_bump("sol_SH", True, 0.3)
        WT.dry_shader("sol_SH")
        ok(g.con.get("sol_SH.normalCamera") == "nrm.outNormal",
           "sécher avec relief : la normal map d'origine revient (%r)" % g.con.get("sol_SH.normalCamera"))
        ok("sol_SH_wetBump" not in g.types and "sol_SH_wetNormal" not in g.types, "sécher : nœuds de pluie partis")
    finally:
        for k, v in saved.items():
            setattr(WT, k, v)
        MU.cmds = saved_mu
    return errs


if __name__ == "__main__":
    e = run()
    print("\n".join(e) if e else "OK")
    sys.exit(1 if e else 0)
