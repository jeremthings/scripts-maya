# -*- coding: utf-8 -*-
"""
Tests du paquet jerem_grunge (appelés par dev/check.py, ou seuls : python dev/test_grunge.py).

1. fonctions pures de spec.py et preparer.py ;
2. un petit graphe Maya SIMULÉ (FauxMaya) : ajouter / régler / relire / retirer / déplacer des couches
   sur un shader qui a une texture branchée, une valeur constante et une normal map. On vérifie que
   l'original de l'artiste revient EXACTEMENT, que les nœuds partagés ne sont pas dupliqués et qu'un
   nom de nœud supprimé n'est jamais réutilisé (S3).
Ce n'est PAS Maya : les noms d'attributs MtoA restent à confirmer dans Maya (🧪).
"""
from __future__ import division, print_function

import fnmatch
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
if os.path.dirname(ICI) not in sys.path:
    sys.path.insert(0, os.path.dirname(ICI))

TRIPLES = ("baseColor", "color1", "color2", "output", "scale", "input", "outColor", "default")


class FauxMaya(object):
    """Graphe minimal : nœuds typés, attributs, connexions dst -> src."""

    def __init__(self):
        self.types, self.val, self.con, self.dyn = {}, {}, {}, set()

    # --- création / existence
    def shadingNode(self, t, name=None, **k):
        n, i = name, 1
        while n in self.types:
            n, i = "%s%d" % (name, i), i + 1
        self.types[n] = t
        return n

    def objExists(self, n):
        return n.split(".")[0] in self.types

    def nodeType(self, n):
        return self.types.get(n)

    def allNodeTypes(self):
        return ["aiStandardSurface", "aiCurvature", "aiNoise", "aiRange", "aiMultiply", "aiStateVector",
                "aiUserDataColor", "blendColors", "bump2d", "aiFlat", "shadingEngine", "file",
                "aiAmbientOcclusion", "aiAdd", "aiLayerRgba", "aiLayerFloat", "aiTriplanar", "place2dTexture",
                "displacementShader", "aiNormalMap"]

    def delete(self, ns):
        for n in ns if isinstance(ns, (list, tuple, set)) else [ns]:
            self.types.pop(n, None)
            for k in [k for k in self.val if k[0] == n]:
                del self.val[k]
            self.dyn = set(x for x in self.dyn if x[0] != n)
            for d in [d for d, s in self.con.items() if d.split(".")[0] == n or s.split(".")[0] == n]:
                del self.con[d]

    # --- attributs
    def attributeQuery(self, a, node=None, exists=False, listEnum=False):
        if listEnum:
            en = getattr(self, "enums", {})
            return [en[a.rstrip("0123456789")]] if a.rstrip("0123456789") in en else None
        t = self.types.get(node)
        if (node, a) in self.dyn:
            return True
        if t == "aiStandardSurface":
            return a in ("baseColor", "specularRoughness", "metalness", "normalCamera", "coat", "base", "specular",
                         "emission", "emissionColor")
        if t == "shadingEngine":
            return a in ("surfaceShader", "aiSurfaceShader")
        return t is not None and not a.startswith("jtb")

    def addAttr(self, n, longName=None, **k):
        self.dyn.add((n, longName))

    def deleteAttr(self, plug):
        n, a = plug.split(".", 1)
        self.dyn.discard((n, a))
        self.val.pop((n, a), None)

    def setAttr(self, plug, *v, **k):
        n, a = plug.split(".", 1)
        self.val[(n, a)] = v[0] if len(v) == 1 else tuple(v)

    def getAttr(self, plug):
        n, a = plug.split(".", 1)
        if (n, a) in self.val:
            v = self.val[(n, a)]
            return [v] if isinstance(v, tuple) else v
        if a.rstrip("0123456789") == "enable":
            return True                               # comme MtoA : emplacements allumés par défaut
        return [(0.0, 0.0, 0.0)] if a in TRIPLES else 0.0

    # --- connexions
    def connectAttr(self, s, d, force=False):
        self.con[d] = s

    def isConnected(self, s, d):
        return self.con.get(d) == s

    def disconnectAttr(self, s, d):
        if self.con.get(d) == s:
            del self.con[d]

    def listConnections(self, x, source=True, destination=True, plugs=False, type=None, **k):
        out = []
        if "." in x:
            if source and x in self.con:
                out.append(self.con[x])
            if destination:
                out += [d for d, s in self.con.items() if s == x]
        elif k.get("connections"):                    # comme Maya : [plug du nœud, plug de l'autre, ...]
            if source:
                for d, s in sorted(self.con.items()):
                    if d.split(".")[0] == x:
                        out += [d, s]
            if destination:
                for d, s in sorted(self.con.items()):
                    if s.split(".")[0] == x:
                        out += [s, d]
            return out or None
        else:
            if source:
                out += [s for d, s in self.con.items() if d.split(".")[0] == x]
            if destination:
                out += [d for d, s in self.con.items() if s.split(".")[0] == x]
        if type:
            out = [p for p in out if self.types.get(p.split(".")[0]) == type]
        if not plugs:
            out = [p.split(".")[0] for p in out]
        return out or None

    def listHistory(self, n, future=False, type=None, **k):
        vus, pile = set([n]), [n]
        while pile:
            cur = pile.pop()
            if future:
                nxt = [d.split(".")[0] for d, s in self.con.items() if s.split(".")[0] == cur]
            else:
                nxt = [s.split(".")[0] for d, s in self.con.items() if d.split(".")[0] == cur]
            for m in nxt:
                if m not in vus:
                    vus.add(m)
                    pile.append(m)
        out = sorted(vus)
        return [m for m in out if self.types.get(m) == type] if type else out

    def ls(self, *pat, **k):
        if k.get("type"):
            ts = k["type"] if isinstance(k["type"], (list, tuple)) else [k["type"]]
            return [n for n, t in self.types.items() if t in ts]
        if k.get("selection"):
            return []
        if pat:
            return [n for n in self.types if fnmatch.fnmatchcase(n, pat[0])]
        return list(self.types)

    def select(self, *a, **k):
        pass

    def undoInfo(self, *a, **k):
        pass


def scene():
    m = FauxMaya()
    for n, t in (("rock_SH", "aiStandardSurface"), ("tex", "file"), ("nrm", "bump2d"), ("rock_SG", "shadingEngine")):
        m.types[n] = t
    m.connectAttr("tex.outColor", "rock_SH.baseColor")
    m.setAttr("rock_SH.specularRoughness", 0.4)
    m.setAttr("rock_SH.metalness", 0.0)
    m.connectAttr("nrm.outNormal", "rock_SH.normalCamera")
    m.connectAttr("rock_SH.outColor", "rock_SG.surfaceShader")
    return m


def lancer():
    """Liste des erreurs (vide = tout bon)."""
    from jerem_grunge import fenetre, maya_grunge as mg, preparer, spec
    err = []

    def ok(c, msg):
        if not c:
            err.append(u"grunge : " + msg)

    # ------------------------------------------------------------------ 1. pur
    from jerem_grunge import rapport
    att = rapport.attendus()
    ok("aiCurvature" in att and "radius" in att["aiCurvature"], "rapport : attributs attendus (courbure)")
    ok("bumpDepth" in att.get("bump2d", []) and "mix" in att.get("aiLayerRgba", [])
       and "operation" in att.get("aiLayerRgba", []) and "mix" in att.get("aiLayerFloat", []),
       "rapport : bump et piles (aiLayerRgba / aiLayerFloat)")
    ok(rapport.anonyme("C:/Users/qqn/proj/tex/rock_D.tif") == "rock_D.tif", "rapport : chemin anonymisé")
    md = rapport.markdown({"date": "d", "note": u"trop orange", "env": {"maya": "2022"},
                           "compat": {"types": ["aiNoise"], "types_absents": [],
                                      "attributs_absents": {"aiNoise": ["coordSpace"]},
                                      "attributs_reels": {"aiNoise": ["space"]}, "enums": {}},
                           "shaders": [{"nom": "a_SH", "couches": [{"couche": "rouille", "uid": "u1",
                                                                     "valeurs": {"quantite": 0.5},
                                                                     "liens_casses": ["x -> y"]}]}],
                           "rendus": [{"fichier": "rendu.png", "temps": 2.0}], "erreurs": []})
    ok(u"trop orange" in md and u"coordSpace" in md and u"space" in md and u"x -> y" in md and u"À VOIR" in md,
       "rapport : markdown complet")
    ok(spec.masque_attendu(1.0, 1.0, 0.0, 0.3) == 0.0, "quantité 0 = rien, même au cœur du masque")
    ok(spec.masque_attendu(0.0, 0.0, 1.0, 0.3) == 1.0, "quantité 1 = partout")
    ok(spec.masque_attendu(0.5, 1.0, 0.6, 0.2) > spec.masque_attendu(0.5, 1.0, 0.3, 0.2), "plus de quantité = plus de couche")
    ok(spec.valeurs("rouille", {"quantite": 9})["quantite"] == 1.0, "réglage borné")
    ok(spec.valeurs("salete", {"relief": 0.9})["relief"] == 0.0, "pas de relief sur une couche plate")
    ok(spec.valeurs("zzz")["quantite"] == spec.COUCHES["taches"]["defauts"]["quantite"], "couche inconnue -> taches")
    for sid, _n, _t, cs in spec.SMART:
        ok(sid.startswith("SMT_") and len(spec.smart(sid)) == len(cs), "SMT %s complet" % sid)
        ok(all(c in spec.COUCHES for c, _v in cs), "SMT %s : couches connues" % sid)
        ok(len(cs) <= spec.MAX_COUCHES, "SMT %s : pas trop de couches" % sid)
    leger = spec.smart("SMT_Metal_Rouille", 0.6)[1][1]["quantite"]
    abime = spec.smart("SMT_Metal_Rouille", 1.45)[1][1]["quantite"]
    ok(leger < abime <= 1.0, "dosage léger < abîmé, borné à 1")
    for couche in spec.COUCHES:
        for prep in (False, True):
            v = spec.valeurs(couche, {"quantite": 0.63, "douceur": 0.27, "echelle": 17.0, "portee": 9.0, "relief": 0.4,
                                      "couleur": (0.3, 0.2, 0.1), "pente": 0.7})
            plan = spec.reseau_couche("rock_SH", couche, "u00001", v, prep)
            connus = set(plan["noeuds"]) | set(plan["partages"])
            for s, d in plan["liens"]:
                ok(s.split(".")[0] in connus and d.split(".")[0] in connus,
                   "%s : lien vers un nœud inconnu %s -> %s" % (couche, s, d))
            ok(all(n.startswith("rock_SH_GRG_") for n in connus), "%s : nomenclature _GRG_" % couche)
            lus = {}
            for (role, a), val in spec.reglages_noeuds(couche, v, prep).items():
                lus["%s.%s" % (role, a)] = val
            back = spec.valeurs_depuis_noeuds(couche, lus, prep)
            for k in ("quantite", "douceur", "echelle", "relief"):
                ok(abs(back[k] - v[k]) < 1e-3, "%s (préparé=%s) : %s relu %r au lieu de %r" % (couche, prep, k, back[k], v[k]))
            if spec.role_portee(spec.COUCHES[couche]["famille"], prep):
                ok(abs(back["portee"] - v["portee"]) < 1e-3, "%s : portée relue" % couche)
            if spec.COUCHES[couche]["famille"] == "dessus":
                ok(abs(back["pente"] - 0.7) < 1e-3, "%s : pente relue %r" % (couche, back["pente"]))
                fam_ = plan["noeuds"]["rock_SH_GRG_%s_u00001_famille" % couche][1]
                ok(abs(fam_["inputMin"] - spec.seuils_pente(0.7)[0]) < 1e-6, "%s : la pente règle la normale" % couche)
            ok(back["couleur"] == v["couleur"], "%s : couleur relue" % couche)
            rel = [s for s, d in plan["liens"] if d.endswith(".bumpValue")]
            amont, pile_ = set(), [r.split(".")[0] for r in rel]          # tout ce qui alimente le relief
            while pile_:
                n_ = pile_.pop()
                if n_ not in amont:
                    amont.add(n_)
                    pile_ += [s.split(".")[0] for s, d in plan["liens"] if d.split(".")[0] == n_]
            ok(not [n_ for n_ in amont if n_ in plan["partages"]],
               "%s : jamais de masque à rayons (courbure, occlusion) sous un relief (P3) %r" % (couche, sorted(amont)))
            if not spec.COUCHES[couche].get("bord"):       # relief de bruit : les bruits seuls
                ok(all(n_.rsplit("_", 1)[-1] in ("norme", "addA", "addB", "poidsG", "poidsM", "poidsP", "bruit",
                                                 "bruitG", "bruitP") for n_ in amont),
                   "%s : le relief ne lit que les bruits %r" % (couche, sorted(amont)))
    ok(spec.nouvel_uid({"u00001"}, 1) != "u00001", "uid neuf")
    for n_, attendu_ in (("GlassDirty_MAT", True), ("DoorsAtlas_MAT", False), ("ns:Window_MAT", True),
                         ("WindowFrame_MAT", False), ("vitre_SH", True), ("Verre_teinte", True),
                         ("ConcreteBase_MAT", False), ("Pare_Brise_MAT", True)):
        ok(spec.est_vitre(n_) == attendu_, "vitre %s : %r" % (n_, not attendu_))
    ok(spec.est_vitre("Plastique_MAT", 0.9), "shader transparent (transmission) = vitre")
    lo0, _h = spec.seuils_pente(0.0)
    lo1, _h = spec.seuils_pente(1.0)
    ok(lo1 < lo0, "pente 1 = la poussière descend plus bas sur les côtés que pente 0")
    ok(spec.reglage_utile("poussiere", "pente") and not spec.reglage_utile("rouille", "pente")
       and not spec.reglage_utile("salete", "relief") and spec.reglage_utile("usure", "portee"),
       "curseurs utiles par couche (la fenêtre grise les autres)")
    ok(len(fenetre.pixels_vignette(spec.smart("SMT_Beton_Sale"), 12, 10)) == 10, "vignette : taille")

    # préparation : cube = 6 pièces (arêtes à 90°), plan 3x3 = 1 pièce, centre à 1 case du bord
    P = [(x, y, z) for x in (0, 10) for y in (0, 10) for z in (0, 10)]
    F = [[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]]
    vals, n = preparer.calculer(P, F)
    ok(n == 6, "cube : 6 pièces (%d)" % n)
    ok(all(c[0] == 0.0 for f in vals for c in f), "cube : chaque coin est sur une arête")
    vals, n = preparer.calculer(P, F, angle=120.0)
    ok(n == 1, "cube, angle 120° : une seule pièce")
    haut = [c for f in vals for c in f]
    ok(min(c[1] for c in haut) == 0.0 and max(c[1] for c in haut) == 10.0, "distance au haut : 0 à 10 cm")
    grille = [(x * 5.0, 0.0, z * 5.0) for z in range(4) for x in range(4)]
    faces = [[z * 4 + x, z * 4 + x + 1, (z + 1) * 4 + x + 1, (z + 1) * 4 + x] for z in range(3) for x in range(3)]
    vals, n = preparer.calculer(grille, faces)
    centre = [c[0] for fi, f in enumerate(faces) for vi, c in zip(f, vals[fi]) if vi == 5]
    ok(n == 1 and centre and abs(centre[0] - 5.0) < 1e-6, "plan : centre à 5 cm du bord (%r)" % centre)
    ok(len(set(c[3] for f in vals for c in f)) == 1, "plan : même hasard pour toute la pièce")
    ok(preparer.hasard_ilot(3) == preparer.hasard_ilot(3) and 0 <= preparer.hasard_ilot(7) <= 1, "hasard stable")

    # ------------------------------------------------------------------ 2. graphe simulé
    m = scene()
    sauve = (mg._cmds, mg.shader_prepare)
    mg._cmds = lambda: m
    mg.shader_prepare = lambda s: False
    try:
        _graphe(m, mg, spec, ok)
    finally:
        mg._cmds, mg.shader_prepare = sauve
    m = scene_coherence()
    sauve = (mg._cmds, mg.shader_prepare)
    mg._cmds = lambda: m
    mg.shader_prepare = lambda s: False
    try:
        _coherence(m, mg, spec, ok)
    except Exception as e:  # noqa
        import traceback
        traceback.print_exc()
        ok(False, "cohérence normale / displacement : %s: %s" % (type(e).__name__, e))
    finally:
        mg._cmds, mg.shader_prepare = sauve
    try:
        banc(ok)
    except Exception as e:  # noqa
        import traceback
        traceback.print_exc()
        ok(False, "banc d'essai : %s: %s" % (type(e).__name__, e))
    return err


def _graphe(m, mg, spec, ok):
    """Moteur v0.2 (piles aiLayerRgba / aiLayerFloat) sur le graphe simulé."""
    def grg():
        return [n for n in m.types if "_GRG_" in n]

    def pile(r):
        return mg.piles("rock_SH").get(r)
    # ---------------------------------------------------------------- insertion (I1)
    uid1, msg = mg.ajouter("rock_SH", "rouille", {"quantite": 0.5})
    ok(uid1 is not None, "ajout rouille : %s" % msg)
    pc, pr, pm = pile("pileC"), pile("pileR"), pile("pileM")
    ok(m.types.get(pc) == "aiLayerRgba" and m.types.get(pr) == "aiLayerFloat" and m.types.get(pm) == "aiLayerFloat",
       "piles : aiLayerRgba (couleur), aiLayerFloat (rugosité, métal)")
    ok(m.con.get("rock_SH.baseColor") == pc + ".outColor", "le shader lit la pile couleur")
    ok(m.con.get(pc + ".input1") == "tex.outColor", "emplacement 1 = la texture de l'artiste (I1)")
    ok(m.getAttr(pr + ".input1") == 0.4, "emplacement 1 rugosité = la valeur d'origine : %r" % m.getAttr(pr + ".input1"))
    ms = mg.chaine("rock_SH")
    ok(len(ms) == 1 and all(m.con.get("%s.mix2" % p_) == ms[0] + ".outColorR" for p_ in (pc, pr, pm)),
       "la couche est en emplacement 2, son masque pilote les 3 piles")
    nds1 = mg.noeuds_couche("rock_SH", ms[0])
    ok(m.con.get("rock_SH.normalCamera") == nds1.get("relief", "?") + ".outNormal", "relief branché sur le shader")
    ok(m.con.get(nds1.get("relief", "?") + ".normalCamera") == "nrm.outNormal", "normal map gardée dessous (I3)")
    ok(m.con.get(nds1.get("relief", "?") + ".bumpValue") == nds1.get("norme", "?") + ".outColorR",
       "relief sur le bruit seul, 3 tailles (P3)")
    # ---------------------------------------------------------------- 2e couche, partage, réglages
    uid2, _m = mg.ajouter("rock_SH", "salete")
    ms = mg.chaine("rock_SH")
    ok(len(ms) == 2 and m.con.get(pc + ".mix3") == ms[1] + ".outColorR", "saleté en emplacement 3, au-dessus")
    ok(len(m.ls("rock_SH_GRG_creux*")) == 1, "courbure des creux partagée, pas dupliquée (P2)")
    nds2 = mg.noeuds_couche("rock_SH", ms[1])
    ok("teinte" in nds2 and m.con.get(nds2["teinte"] + ".input1") == "tex.outColor"
       and m.con.get(pc + ".input3") == nds2["teinte"] + ".outColor",
       "saleté (teinte) sans mode multiply : repli, la teinte multiplie la texture")
    avant = len(m.types)
    mg.regler("rock_SH", uid1, spec.valeurs("rouille", {"quantite": 0.8, "echelle": 40.0, "couleur": (0.3, 0.1, 0.05)}))
    ok(len(m.types) == avant, "un curseur ne crée aucun nœud (S2)")
    ok(m.getAttr(pc + ".input2") == [(0.3, 0.1, 0.05)], "couleur de la couche = input de son emplacement")
    lu = [c for c in mg.lire("rock_SH") if c["uid"] == uid1]
    ok(lu and abs(lu[0]["valeurs"]["quantite"] - 0.8) < 1e-3 and abs(lu[0]["valeurs"]["echelle"] - 40.0) < 0.01
       and abs(lu[0]["valeurs"]["couleur"][0] - 0.3) < 1e-3, "réglages relus depuis les nœuds")
    ok([c["couche"] for c in mg.lire("rock_SH")] == ["rouille", "salete"], "ordre relu de bas en haut")
    # ---------------------------------------------------------------- déplacer = échanger (S3)
    avant = set(m.types)
    ok(mg.deplacer("rock_SH", uid1, 1), "déplacer : fait")
    ok([c["couche"] for c in mg.lire("rock_SH")] == ["salete", "rouille"], "déplacer : ordre inversé")
    ok(set(m.types) == avant and [c["uid"] for c in mg.lire("rock_SH")] == [uid2, uid1],
       "déplacer : aucun nœud créé ni supprimé, mêmes uids (branchements échangés)")
    ok(abs([c for c in mg.lire("rock_SH") if c["uid"] == uid1][0]["valeurs"]["quantite"] - 0.8) < 1e-3,
       "déplacer : réglages gardés")
    ok(m.getAttr(pc + ".input3") == [(0.3, 0.1, 0.05)], "déplacer : la couleur suit la couche")
    # ---------------------------------------------------------------- retirer le bas : tassement
    mg.retirer("rock_SH", uid2)
    ok([c["uid"] for c in mg.lire("rock_SH")] == [uid1] and m.con.get(pc + ".mix2", "").startswith(
        "rock_SH_GRG_rouille"), "retirer le bas : la rouille descend en emplacement 2")
    ok(not m.con.get(pc + ".mix3") and m.getAttr(pc + ".enable3") in (0, False, 0.0), "emplacement 3 vidé")
    ok(not [d for d, s_ in m.con.items() if not m.objExists(d.split(".")[0]) or not m.objExists(s_.split(".")[0])],
       "retirer : aucune connexion fantôme")
    # ---------------------------------------------------------------- tout retirer : l'original revient (I2)
    ok(mg.retirer_tout("rock_SH") == 1, "tout retirer")
    ok(m.con.get("rock_SH.baseColor") == "tex.outColor", "texture rebranchée (I2)")
    ok(m.con.get("rock_SH.normalCamera") == "nrm.outNormal", "normal map rebranchée")
    ok("rock_SH.specularRoughness" not in m.con and m.getAttr("rock_SH.specularRoughness") == 0.4,
       "rugosité : valeur d'origine")
    ok(not grg(), "plus aucun nœud _GRG_ : %r" % grg())
    # ---------------------------------------------------------------- nœud partagé encore utilisé
    p1, _ = mg.ajouter("rock_SH", "poussiere")
    p2, _ = mg.ajouter("rock_SH", "coulures")
    normale = [n for n in m.types if n.endswith("_GRG_normale")]
    mg.retirer("rock_SH", p1)
    ok(normale and m.objExists(normale[0]) and any(s_.startswith(normale[0] + ".") for s_ in m.con.values()),
       "retirer poussière : la normale partagée (coulures) survit et reste branchée")
    mg.retirer_tout("rock_SH")
    ok(not grg(), "plus aucun nœud _GRG_ (2)")
    # ---------------------------------------------------------------- crasse : AO + creux PARTAGÉS (P2)
    mg.ajouter("rock_SH", "salete")
    k, msg = mg.ajouter("rock_SH", "crasse")
    ok(k is not None, "ajout crasse : %s" % msg)
    ok(len(m.ls("rock_SH_GRG_ao*")) == 1 and len(m.ls("rock_SH_GRG_creux*")) == 1, "crasse : AO et creux partagés")
    rayon = m.getAttr("rock_SH_GRG_creux.radius")
    mg.regler("rock_SH", k, spec.valeurs("crasse", {"portee": 42.0}))
    ok(abs(m.getAttr("rock_SH_GRG_ao.farClip") - 42.0) < 1e-6, "crasse : portée = distance de l'occlusion")
    ok(m.getAttr("rock_SH_GRG_creux.radius") == rayon, "crasse : ne change pas la courbure de la saleté")
    # ---------------------------------------------------------------- carte N&B et texture couleur
    mk = [c for c in mg.lire("rock_SH") if c["uid"] == k][0]
    ndk = mg.noeuds_couche("rock_SH", mk["noeud"])
    mg.regler("rock_SH", k, dict(mk["valeurs"], carte=u"/maps/grunge_rayures.png"))
    ndk = mg.noeuds_couche("rock_SH", mk["noeud"])
    ok(m.getAttr(ndk.get("carteF", "?") + ".fileTextureName") == u"/maps/grunge_rayures.png"
       and m.con.get(ndk.get("carte", "?") + ".input2R") == ndk.get("carteT", "?") + ".outColorR",
       "carte N&B : triplanaire branchée sur le masque")
    ok(m.con.get(ndk.get("carteT", "?") + ".input") == ndk.get("carteF", "?") + ".outColor", "carte : fichier -> triplanaire")
    ok(mg.lire("rock_SH")[-1]["valeurs"]["carte"] == u"/maps/grunge_rayures.png", "carte relue")
    noeuds = set(m.types)
    mg.regler("rock_SH", k, dict(mk["valeurs"], carte=u""))
    ok(ndk.get("carte", "?") + ".input2R" not in m.con and m.getAttr(ndk["carte"] + ".input2R") == 1.0,
       "carte retirée : le masque redevient procédural")
    mg.regler("rock_SH", k, dict(mk["valeurs"], carte=u"/maps/autre.png"))
    ok(set(m.types) == noeuds, "carte remise : mêmes nœuds (jamais recréés sous le même nom, S3)")
    mg.regler("rock_SH", k, dict(mk["valeurs"], carte=u"/maps/autre.png", texture=u"/maps/rouille_albedo.png"))
    ndk = mg.noeuds_couche("rock_SH", mk["noeud"])
    dst = (ndk["teinte"] + ".input2") if "teinte" in ndk else "%s.input%d" % (pile("pileC"), mk["emplacement"])
    ok(m.con.get(dst) == ndk.get("texT", "?") + ".outColor", "texture couleur : double texture mélangée par le masque")
    mg.regler("rock_SH", k, dict(mk["valeurs"], texture=u""))
    ok(dst not in m.con, "texture couleur retirée : couleur unie de retour")
    mg.retirer_tout("rock_SH")
    ok(not grg(), "cartes comprises : plus aucun nœud _GRG_ : %r" % grg())
    # ---------------------------------------------------------------- enduit : mélange par hauteur (0.36.9)
    e, msg = mg.ajouter("rock_SH", "enduit", {"hauteur": u"/maps/briques_hauteur.png", "hauteur_taille": 150.0,
                                               "texture": u"/maps/enduit_albedo.png"})
    ok(e is not None, "ajout enduit : %s" % msg)
    ce = [c for c in mg.lire("rock_SH") if c["uid"] == e][0]
    nde = mg.noeuds_couche("rock_SH", ce["noeud"])
    ok(m.con.get(nde.get("haut", "?") + ".inputR") == nde.get("hautT", "?") + ".outColorR",
       "enduit : la carte de hauteur alimente le creux du masque")
    ok(m.getAttr(nde.get("hautT", "?") + ".scale") == [(1.0 / 150.0,) * 3], "carte de hauteur : 150 cm comme la texture")
    ok(ce["valeurs"]["hauteur"] == u"/maps/briques_hauteur.png" and abs(ce["valeurs"]["hauteur_taille"] - 150.0) < 1e-3,
       "carte de hauteur relue")
    ok(m.con.get(nde.get("relief", "?") + ".bumpValue") == nde.get("masque", "?") + ".outColorR",
       "enduit : épaisseur au bord (le relief lit le masque)")
    ok(m.con.get("%s.input%d" % (pile("pileC"), ce["emplacement"])) == nde.get("texT", "?") + ".outColor",
       "enduit : sa texture couleur dans son emplacement")
    mg.retirer_tout("rock_SH")
    ok(not grg(), "enduit retiré : plus aucun nœud _GRG_ : %r" % grg())
    # ---------------------------------------------------------------- vrai mode multiply (MtoA qui le nomme)
    m.enums = {"operation": "Over:Multiply:Screen"}
    s3, _ = mg.ajouter("rock_SH", "salete")
    nd3 = mg.noeuds_couche("rock_SH", mg.chaine("rock_SH")[0])
    ok("teinte" not in nd3 and m.getAttr(pile("pileC") + ".operation2") == 1,
       "saleté : mode multiply du layer (tout ce qu'il y a dessous x la couleur)")
    del m.enums
    mg.retirer_tout("rock_SH")
    # ---------------------------------------------------------------- conversion d'une couche v0.1
    for n, t in (("rock_SH_GRG_rouille_old1_masque", "aiRange"), ("rock_SH_GRG_rouille_old1_mixC", "blendColors"),
                 ("rock_SH_GRG_rouille_old1_mixR", "blendColors"), ("rock_SH_GRG_rouille_old1_mixM", "blendColors")):
        m.types[n] = t
        mg._tag(n, "rock_SH", n.rsplit("_", 1)[-1], "old1")
    mg._tag("rock_SH_GRG_rouille_old1_mixC", "rock_SH", "mixC", "old1", jtbCouche="rouille", jtbPrepare="0")
    for r, attr, sortie, _c in spec.ENTREES:
        node = "rock_SH_GRG_rouille_old1_" + r
        src = m.con.get("rock_SH." + attr)
        if src:
            m.connectAttr(src, node + (".color2" if r == "mixC" else ".color2R"))
        else:
            m.setAttr(node + ".color2", 0.4, 0.4, 0.4)
        m.connectAttr(node + "." + sortie, "rock_SH." + attr)
        m.connectAttr("rock_SH_GRG_rouille_old1_masque.outColorR", node + ".blender")
    ok([c.get("ancien") for c in mg.lire("rock_SH")] == [True], "couche v0.1 lue (ancien format)")
    mg.ajouter("rock_SH", "salete")
    ok([c["couche"] for c in mg.lire("rock_SH")] == ["rouille", "salete"] and not mg.chaine_v1("rock_SH"),
       "ajout sur un shader v0.1 : l'ancienne couche est convertie en pile, ordre gardé")
    ok(m.con.get(pile("pileC") + ".input1") == "tex.outColor", "conversion : l'original reste en emplacement 1")
    # ---------------------------------------------------------------- aperçu par le shader
    c = mg.lire("rock_SH")[-1]
    avant = dict(m.con)
    ok(mg.apercu_on("rock_SH", c["uid"]) == 1 and m.con.get("rock_SH.emissionColor", "").startswith("rock_SH_GRG_apercu"),
       "aperçu : le shader émet le masque")
    mg.apercu_off("rock_SH")
    ok(m.con == avant and "rock_SH_GRG_apercu" not in m.types, "aperçu : retour exact au shader")
    # ---------------------------------------------------------------- rapport : lien cassé signalé
    from jerem_grunge import rapport
    _rc = rapport._cmds
    rapport._cmds = lambda: m
    try:
        mg.retirer_tout("rock_SH")
        uid, _msg = mg.ajouter("rock_SH", "rouille")
        info = rapport._shader("rock_SH", rapport._Journal())
        c0 = info["couches"][0]
        ok(not c0["liens_casses"] and not c0["roles_absents"], "rapport : couche saine = rien à voir %r" % c0)
        ok("tex.outColor" in info["entrees_origine"].get("baseColor", ""), "rapport : texture d'origine retrouvée")
        bl = [d for d, s_ in m.con.items() if d.endswith("_carte.input1R")][0]
        del m.con[bl]
        c1 = rapport._shader("rock_SH", rapport._Journal())["couches"][0]
        ok(any("carte.input1R" in l for l in c1["liens_casses"]), "rapport : lien coupé signalé")
        mg.retirer_tout("rock_SH")
    finally:
        rapport._cmds = _rc
    # ---------------------------------------------------------------- limite
    for _i in range(10):
        mg.ajouter("rock_SH", "taches")
    ok(len(mg.chaine("rock_SH")) == spec.MAX_COUCHES, "pas plus de %d couches" % spec.MAX_COUCHES)
    ok(mg.emplacements("rock_SH")[-1][0] == spec.EMPLACEMENTS, "7 couches = emplacements 2 à 8")


def scene_coherence():
    """Shader UV complet : albédo (place2d), normale (bump2d), displacement (displacementShader sur le SG)."""
    m = scene()
    for n, t in (("p2d", "place2dTexture"), ("hmap", "file"), ("disp", "displacementShader")):
        m.types[n] = t
    m.connectAttr("p2d.outUV", "tex.uvCoord")
    m.connectAttr("p2d.outUV", "hmap.uvCoord")
    m.connectAttr("hmap.outColorR", "disp.displacement")
    m.connectAttr("disp.displacement", "rock_SG.displacementShader")
    return m


def _coherence(m, mg, spec, ok):
    """v0.37.1 : couleur, normale et displacement d'une couche lisent LE MÊME masque, l'enduit efface la normale
    du dessous, l'ordre des normales suit celui des couleurs, et tout revient exactement."""
    avant = dict(m.con)
    avant_types = set(m.types)
    u_r, _m = mg.ajouter("rock_SH", "rouille")
    pc = mg.piles("rock_SH")["pileC"]
    ok(m.getAttr(pc + ".enable5") in (False, 0) and m.getAttr(pc + ".enable8") in (False, 0),
       "emplacements vides éteints à la création")
    ok(mg.piles("rock_SH").get("pileD") is None, "pas de pile displacement pour une couche qui ne déplace pas")
    u_e, _m = mg.ajouter("rock_SH", "enduit", {"hauteur": "h.png", "texture": "e.png"})
    lu = dict((c["couche"], c) for c in mg.lire("rock_SH"))
    nr = mg.noeuds_couche("rock_SH", lu["rouille"]["noeud"])
    ne = mg.noeuds_couche("rock_SH", lu["enduit"]["noeud"])
    pd = mg.piles("rock_SH").get("pileD")
    ok(pd and m.con.get("disp.displacement") == mg._sortie_d(pd), "displacement : la pile s'insère avant le shader")
    ok(pd and m.con.get(pd + ".input1") == "hmap.outColorR", "displacement : l'original en emplacement 1 (I1)")
    masque = ne["masque"] + ".outColorR"
    ok(pd and m.con.get(pd + ".mix3") == masque and m.con.get(pc + ".mix3") == masque
       and m.con.get(ne["nrmMix"] + ".blender") == masque,
       "couleur, normale et displacement de l'enduit : LE MÊME masque")
    ok(pd and abs(m.getAttr(pd + ".input3") - 0.95) < 1e-6 and m.getAttr(pd + ".enable2") in (False, 0),
       "displacement : niveau de l'enduit en 3, la rouille (2) ne déplace rien")
    ok(m.con.get("rock_SH.normalCamera") == ne["relief"] + ".outNormal"
       and m.con.get(ne["relief"] + ".normalCamera") == ne["nrmMix"] + ".output"
       and m.con.get(ne["nrmMix"] + ".color2") == nr["relief"] + ".outNormal"
       and m.con.get(nr["relief"] + ".normalCamera") == "nrm.outNormal"
       and m.con.get(ne["nrmMix"] + ".color1", "").endswith("_GRG_lisse.outValue"),
       "normales : artiste -> rouille -> (lisse sous l'enduit) -> relief de l'enduit -> shader")
    ok(m.con.get(ne["hautF"] + ".uvCoord") == "p2d.outUV" and "hautT" not in ne,
       "carte de hauteur sur les UV de l'artiste (projection auto) : elle coïncide avec ses briques")
    ok(m.types.get(ne.get("texT")) == "aiTriplanar", "texture de l'enduit en triplanaire (Taille des taches)")
    ok(m.con.get(ne["haut"] + ".inputR") == ne["hautF"] + ".outColorR", "carte de hauteur branchée sur le masque")
    # déplacer : les normales suivent
    ok(mg.deplacer("rock_SH", u_e, -1), "déplacer l'enduit sous la rouille")
    ok(m.con.get("rock_SH.normalCamera") == nr["relief"] + ".outNormal"
       and m.con.get(nr["relief"] + ".normalCamera") == ne["relief"] + ".outNormal"
       and m.con.get(ne["nrmMix"] + ".color2") == "nrm.outNormal",
       "déplacer : l'ordre des normales suit celui des couleurs")
    ok(m.con.get(pd + ".mix2") == masque and abs(m.getAttr(pd + ".input2") - 0.95) < 1e-6
       and m.getAttr(pd + ".enable3") in (False, 0), "déplacer : le displacement suit aussi")
    mg.retirer("rock_SH", u_r)
    ok(m.con.get("rock_SH.normalCamera") == ne["relief"] + ".outNormal"
       and m.con.get(ne["nrmMix"] + ".color2") == "nrm.outNormal", "retirer la rouille : chaîne recousue")
    mg.retirer("rock_SH", u_e)
    ok(m.con == avant, "tout retiré : connexions EXACTEMENT d'origine (normale ET displacement) %r" % (
        sorted(set(m.con.items()) ^ set(avant.items()))[:4],))
    ok(set(m.types) == avant_types, "tout retiré : aucun nœud oublié %r" % sorted(set(m.types) - avant_types)[:4])
    # sans normale d'origine : la mousse couvre une normale lisse ; retirée, plus rien sur normalCamera
    m.disconnectAttr("nrm.outNormal", "rock_SH.normalCamera")
    u_m, _m = mg.ajouter("rock_SH", "mousse")
    nm = mg.noeuds_couche("rock_SH", mg.lire("rock_SH")[0]["noeud"])
    ok(m.con.get(nm["nrmMix"] + ".color2", "").endswith("_GRG_lisse.outValue"), "sans normale : la mousse couvre la lisse")
    mg.retirer("rock_SH", u_m)
    ok("rock_SH.normalCamera" not in m.con and not [n for n in m.types if "_GRG_" in n],
       "sans normale : retour exact, rien de branché")
    # un autre outil a posé SON bump au-dessus (flaques de Wetness) : jamais court-circuité, jamais de boucle
    m.connectAttr("nrm.outNormal", "rock_SH.normalCamera")
    u_1, _m = mg.ajouter("rock_SH", "rouille")
    n1 = mg.noeuds_couche("rock_SH", mg.lire("rock_SH")[0]["noeud"])
    m.types["flaque"] = "bump2d"
    m.connectAttr(n1["relief"] + ".outNormal", "flaque.normalCamera")
    m.connectAttr("flaque.outNormal", "rock_SH.normalCamera")
    u_2, _m = mg.ajouter("rock_SH", "mousse")
    n2 = mg.noeuds_couche("rock_SH", mg.lire("rock_SH")[1]["noeud"])
    ok(m.con.get("rock_SH.normalCamera") == "flaque.outNormal"
       and m.con.get("flaque.normalCamera") == n2["relief"] + ".outNormal"
       and m.con.get(n2["nrmMix"] + ".color2") == n1["relief"] + ".outNormal",
       "bump d'un autre outil au-dessus : gardé, la nouvelle couche s'insère dessous")
    mg.retirer("rock_SH", u_2)
    mg.retirer("rock_SH", u_1)
    ok(m.con.get("rock_SH.normalCamera") == "flaque.outNormal" and m.con.get("flaque.normalCamera") == "nrm.outNormal",
       "tout retiré sous le bump d'un autre outil : il retrouve la normale d'origine")
    m.disconnectAttr("flaque.outNormal", "rock_SH.normalCamera")
    m.connectAttr("nrm.outNormal", "rock_SH.normalCamera")
    m.disconnectAttr("nrm.outNormal", "flaque.normalCamera")
    m.disconnectAttr("nrm.outNormal", "rock_SH.normalCamera")
    # appliquer : jamais une recette à moitié posée ; Remplacer repart de zéro
    recette = [("taches", {})] * 5
    faits, rates = mg.appliquer(["rock_SH"], recette)
    faits2, rates2 = mg.appliquer(["rock_SH"], recette)
    ok(faits and not faits2 and rates2 and len(mg.chaine("rock_SH")) == 5,
       "appliquer sans la place : shader sauté entier, rien de posé à moitié %r" % rates2)
    faits3, _r = mg.appliquer(["rock_SH"], recette[:2], remplacer=True)
    ok(faits3 and len(mg.chaine("rock_SH")) == 2, "Remplacer : les anciennes couches partent d'abord")
    mg.retirer_tout("rock_SH")
    # projection triplanaire demandée
    u_t, _m = mg.ajouter("rock_SH", "taches", {"carte": "c.png", "projection": "triplanaire"})
    ok([n for n, t in m.types.items() if t == "aiTriplanar"], "projection triplanaire : un aiTriplanar")
    mg.retirer("rock_SH", u_t)


class FauxScene(FauxMaya):
    """FauxMaya + ce que le banc d'essai appelle pour la géométrie, les caméras et les lumières."""

    def _obj(self, name, t="transform"):
        i = 1
        base = name
        while name in self.types:
            name = "%s%d" % (base, i)
            i += 1
        self.types[name] = t
        return name

    def polyPlane(self, name=None, **k):
        return [self._obj(name)]

    def polyCube(self, name=None, **k):
        return [self._obj(name)]

    def polyCylinder(self, name=None, **k):
        return [self._obj(name)]

    def polySphere(self, name=None, **k):
        return [self._obj(name)]

    def polyBevel3(self, *a, **k):
        return []

    def xform(self, *a, **k):
        return None

    def sets(self, *a, **k):
        if k.get("empty"):
            return self._obj(k.get("name", "SG"), "shadingEngine")
        return None

    def group(self, *a, **k):
        return self._obj(k.get("name", "group"))

    def camera(self, name=None, **k):
        c = self._obj(name)
        return [c, self._obj(c + "Shape", "camera")]

    def directionalLight(self, name=None, **k):
        return self._obj(name, "directionalLight")

    def listRelatives(self, *a, **k):
        return None

    def loadPlugin(self, *a, **k):
        return None

    def lookThru(self, *a, **k):
        return None

    def shadingNode(self, t, name=None, **k):
        return self._obj(name, t)


def banc(ok):
    """Banc d'essai : chaque station reçoit sa couche sur le cube ET la dalle, aucune ne rate (0.36.8)."""
    from jerem_grunge import banc as B, maya_grunge as mg
    import tempfile
    from jerem_toolbox.core import prefs as _prefs
    _ud = _prefs.user_dir
    _prefs.user_dir = lambda: tempfile.mkdtemp()            # les textures générées du mur : dossier jetable
    for mode, attendu in (("couches", len(spec_mod().ORDRE_COUCHES)), ("smart", len(spec_mod().SMART)),
                          ("mur", len(B.DOSAGES_MUR)), ("shaders", len(B.TYPES_SHADER)),
                          ("intemperies", len(B.DOSAGES_INTEMPERIES) + len(B.PENTES)), ("vierge", B.VIERGES)):
        m = FauxScene()
        m.types["defaultRenderGlobals"] = "renderGlobals"
        sauve = (mg._cmds, B._cmds, mg.shader_prepare)
        mg._cmds = B._cmds = lambda: m
        mg.shader_prepare = lambda s_: False
        try:
            stations, bilan, vue = B.build(mode)
            pieces = {"mur": ("mur",), "shaders": ("mur",), "intemperies": ("asset",)}.get(mode, ("cube", "sol"))
            comptes = dict(("ST_%s_%s_SH" % (st["id"], p_), len(mg.chaine("ST_%s_%s_SH" % (st["id"], p_))))
                           for st in stations for p_ in pieces)
            noms_ko = [n for n in m.types if any(ord(ch) > 127 for ch in n)]
            if mode == "shaders":
                for st in stations:
                    sh = "ST_%s_mur_SH" % st["id"]
                    p2d = "ST_%s_place2d" % st["id"]
                    dep = "displacement" in st["types"]
                    pd = mg.piles(sh).get("pileD")
                    ok(bool(pd) == dep, "banc shaders %s : pile displacement %s" % (st["id"], "attendue" if dep else
                                                                                   "inattendue"))
                    nds = mg.noeuds_couche(sh, [c for c in mg.lire(sh) if c["couche"] == "enduit"][0]["noeud"])
                    ok(m.con.get(nds.get("hautF", "?") + ".uvCoord") == p2d + ".outUV",
                       "banc shaders %s : la hauteur de l'enduit suit les UV des briques" % st["id"])
                    orig = mg._normale_origine(sh)
                    voulu = ("ST_%s_normalMap.outValue" % st["id"] if "normal" in st["types"] else
                               "ST_%s_briques_bump.outNormal" % st["id"] if "bump" in st["types"] else None)
                    ok(orig == voulu, "banc shaders %s : normale d'origine sous les couches %r" % (st["id"], orig))
        finally:
            mg._cmds, B._cmds, mg.shader_prepare = sauve
        ok(len(stations) == attendu, "banc %s : %d stations (attendu %d)" % (mode, len(stations), attendu))
        ok(not [b for b in bilan if u"ÉCHEC" in b or u"absent" in b], "banc %s : rien ne rate %r" % (mode, bilan[:3]))
        ok(not noms_ko, "banc %s : noms de nœuds ASCII (Maya refuse les accents) %r" % (mode, noms_ko[:3]))
        for st in stations:
            for piece in pieces:
                sh = "ST_%s_%s_SH" % (st["id"], piece)
                ok(comptes[sh] == len(st["couches"]), "banc %s : %s porte %d couche(s) au lieu de %d" % (
                    mode, sh, comptes[sh], len(st["couches"])))
        ok(len([n for n, t in m.types.items() if n.startswith("cam_")]) >= attendu, "banc %s : une caméra par station"
           % mode)
    _prefs.user_dir = _ud


def spec_mod():
    from jerem_grunge import spec
    return spec


if __name__ == "__main__":
    sys.path.insert(0, ICI)
    import fake_maya
    fake_maya.install()
    e = lancer()
    print("\n".join(e) if e else "OK grunge")
