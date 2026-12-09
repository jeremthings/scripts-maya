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
                "aiAmbientOcclusion", "aiAdd"]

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
            return None
        t = self.types.get(node)
        if (node, a) in self.dyn:
            return True
        if t == "aiStandardSurface":
            return a in ("baseColor", "specularRoughness", "metalness", "normalCamera", "coat")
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
    ok("bumpDepth" in att.get("bump2d", []) and "blender" in att.get("blendColors", []), "rapport : bump et mix")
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
                                      "couleur": (0.3, 0.2, 0.1)})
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
            ok(back["couleur"] == v["couleur"], "%s : couleur relue" % couche)
            rel = [s for s, d in plan["liens"] if d.endswith(".bumpValue")]
            ok(all("bruit" in s for s in rel), "%s : le relief ne lit que le bruit (P3)" % couche)
    ok(spec.nouvel_uid({"u00001"}, 1) != "u00001", "uid neuf")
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
    try:
        banc(ok)
    except Exception as e:  # noqa
        import traceback
        traceback.print_exc()
        ok(False, "banc d'essai : %s: %s" % (type(e).__name__, e))
    return err


def _graphe(m, mg, spec, ok):
    uid1, msg = mg.ajouter("rock_SH", "rouille", {"quantite": 0.5})
    ok(uid1 is not None, "ajout rouille : %s" % msg)
    ok(len(mg.chaine("rock_SH")) == 1, "une couche dans la chaîne")
    c1 = mg.chaine("rock_SH")[0]
    ok(m.con.get(c1 + ".color2") == "tex.outColor", "la texture de l'artiste passe DESSOUS la rouille (I1)")
    ok(m.con.get("rock_SH.baseColor") == c1 + ".output", "le shader lit la couche")
    nds1 = mg.noeuds_couche("rock_SH", c1)
    ok(m.con.get("rock_SH.normalCamera") == nds1.get("relief", "?") + ".outNormal", "relief branché sur le shader")
    ok(m.con.get(nds1.get("relief", "?") + ".normalCamera") == "nrm.outNormal", "normal map gardée dessous (I3)")
    mixr = nds1.get("mixR", "?")
    ok(m.getAttr(mixr + ".color2") == [(0.4, 0.4, 0.4)], "rugosité constante reprise : %r" % m.getAttr(mixr + ".color2"))
    uid2, _m = mg.ajouter("rock_SH", "salete")
    ok(len(mg.chaine("rock_SH")) == 2 and mg.chaine("rock_SH")[0] == c1, "saleté posée au-dessus")
    ok(len(m.ls("rock_SH_GRG_creux*")) == 1, "courbure des creux partagée, pas dupliquée (P2)")
    avant = len(m.types)
    mg.regler("rock_SH", uid1, spec.valeurs("rouille", {"quantite": 0.8, "echelle": 40.0}))
    ok(len(m.types) == avant, "un curseur ne crée aucun nœud (S2)")
    lu = [c for c in mg.lire("rock_SH") if c["uid"] == uid1]
    ok(lu and abs(lu[0]["valeurs"]["quantite"] - 0.8) < 1e-3 and abs(lu[0]["valeurs"]["echelle"] - 40.0) < 0.01,
       "réglage relu depuis les nœuds")
    ok([c["couche"] for c in mg.lire("rock_SH")] == ["rouille", "salete"], "ordre relu de bas en haut")
    # déplacer : uids neufs, ordre inversé
    mg.deplacer("rock_SH", uid1, 1)
    apres = mg.lire("rock_SH")
    ok([c["couche"] for c in apres] == ["salete", "rouille"], "déplacer : ordre inversé %r" % [c["couche"] for c in apres])
    ok(uid1 not in [c["uid"] for c in apres] and uid2 not in [c["uid"] for c in apres],
       "déplacer : noms jamais réutilisés (S3)")
    ok(abs([c for c in apres if c["couche"] == "rouille"][0]["valeurs"]["quantite"] - 0.8) < 1e-3,
       "déplacer : réglages gardés")
    # tout retirer : l'original revient exactement
    n = mg.retirer_tout("rock_SH")
    ok(n == 2, "2 couches retirées (%d)" % n)
    ok(m.con.get("rock_SH.baseColor") == "tex.outColor", "texture rebranchée (I2)")
    ok(m.con.get("rock_SH.normalCamera") == "nrm.outNormal", "normal map rebranchée")
    ok("rock_SH.specularRoughness" not in m.con and m.getAttr("rock_SH.specularRoughness") == 0.4,
       "rugosité : valeur d'origine")
    ok(not [n for n in m.types if "_GRG_" in n], "plus aucun nœud _GRG_ : %r" % [n for n in m.types if "_GRG_" in n])
    # retirer une couche du MILIEU recolle dessus / dessous
    a, _ = mg.ajouter("rock_SH", "usure")
    b, _ = mg.ajouter("rock_SH", "poussiere")
    c, _ = mg.ajouter("rock_SH", "coulures")
    mg.retirer("rock_SH", b)
    ch = mg.chaine("rock_SH")
    ok([mg._attr(x, "jtbCouche") for x in ch] == ["usure", "coulures"], "milieu retiré : chaîne recollée")
    ok(m.con.get(ch[1] + ".color2") == ch[0] + ".output", "milieu retiré : coulures lit usure")
    # retirer une couche ne doit PAS supprimer un nœud partagé encore utilisé par une autre couche
    # (bug remonté par Jérémie 0.36.4 : « retirer ne marche pas » ; poussière et coulures partagent « normale »)
    mg.retirer_tout("rock_SH")
    p1, _ = mg.ajouter("rock_SH", "poussiere")
    p2, _ = mg.ajouter("rock_SH", "coulures")
    normale = [n for n in m.types if n.endswith("_GRG_normale")]
    ok(len(normale) == 1, "un seul nœud normale partagé : %r" % normale)
    mg.retirer("rock_SH", p1)
    ok(normale and m.objExists(normale[0]), "retirer poussière : le nœud normale (utilisé par coulures) survit")
    ok(normale and any(s_.startswith(normale[0] + ".") for s_ in m.con.values()),
       "retirer poussière : coulures lit toujours la normale")
    ok(not [d for d, s_ in m.con.items() if not m.objExists(d.split(".")[0]) or not m.objExists(s_.split(".")[0])],
       "retirer : aucune connexion fantôme vers un nœud supprimé")
    mg.retirer("rock_SH", p2)
    ok(not [n for n in m.types if "_GRG_" in n], "dernière couche retirée : plus aucun nœud _GRG_ : %r" % [
        n for n in m.types if "_GRG_" in n])
    a, _ = mg.ajouter("rock_SH", "usure")
    b, _ = mg.ajouter("rock_SH", "poussiere")
    c, _ = mg.ajouter("rock_SH", "coulures")
    # crasse (occlusion + creux) : demandée par Jérémie (« AO + curvature qui rajoute du noir sali »)
    mg.retirer_tout("rock_SH")
    k, msg = mg.ajouter("rock_SH", "crasse")
    ok(k is not None, "ajout crasse : %s" % msg)
    ndk = mg.noeuds_couche("rock_SH", mg.chaine("rock_SH")[0])
    ok(all(r in ndk for r in ("ao", "courbe", "somme", "bruit", "masque")), "crasse : réseau complet %r" % sorted(ndk))
    ok(m.con.get(ndk.get("somme", "?") + ".input1") == ndk.get("ao", "?") + ".outColor", "crasse : occlusion branchée")
    ok(m.getAttr(ndk["ao"] + ".white") == [(0.0, 0.0, 0.0)] if "ao" in ndk else False,
       "crasse : occlusion inversée (1 = coincé)")
    mg.regler("rock_SH", k, spec.valeurs("crasse", {"portee": 42.0}))
    ok(abs(m.getAttr(ndk["ao"] + ".farClip") - 42.0) < 1e-6 if "ao" in ndk else False, "crasse : portée = farClip")
    ok(abs(mg.lire("rock_SH")[0]["valeurs"]["portee"] - 42.0) < 1e-3, "crasse : portée relue")
    ok(not m.ls("rock_SH_GRG_creux*"), "crasse : ne touche pas la courbure partagée de la Saleté")
    # « noir noir noir » (0.36.5) : la crasse TEINTE la texture, elle ne la remplace pas
    ok(m.con.get(ndk.get("teinte", "?") + ".input1") == "tex.outColor", "crasse : la texture passe dans la teinte")
    ok(m.con.get(ndk.get("mixC", "?") + ".color1") == ndk.get("teinte", "?") + ".outColor",
       "crasse : la couche montre texture x teinte, pas un aplat noir")
    mg.regler("rock_SH", k, spec.valeurs("crasse", {"couleur": (0.5, 0.2, 0.1), "grand": 0.9, "petit": 0.0}))
    ok(m.getAttr(ndk["teinte"] + ".input2") == [(0.5, 0.2, 0.1)] if "teinte" in ndk else False,
       "crasse : le bouton Couleur règle la teinte")
    lu = mg.lire("rock_SH")[0]["valeurs"]
    ok(abs(lu["grand"] - 0.9) < 1e-3 and abs(lu["petit"]) < 1e-3 and abs(lu["couleur"][1] - 0.2) < 1e-3,
       "crasse : variations et couleur relues %r" % lu)
    ok(abs(m.getAttr(ndk["norme"] + ".inputMax") - (0.9 + lu["moyen"])) < 1e-3, "variations : moyenne normalisée")
    # retirer la couche SOUS une saleté : la teinte de la saleté relit ce qu'il y avait dessous
    s1, _ = mg.ajouter("rock_SH", "salete")
    mg.retirer("rock_SH", k)
    nds_s = mg.noeuds_couche("rock_SH", mg.chaine("rock_SH")[0])
    ok(m.con.get(nds_s.get("teinte", "?") + ".input1") == "tex.outColor",
       "retirer dessous : la teinte de la saleté relit la texture")
    mg.retirer("rock_SH", s1)
    ok(not [n for n in m.types if "_GRG_" in n], "crasse retirée : plus aucun nœud _GRG_")
    a, _ = mg.ajouter("rock_SH", "usure")
    b, _ = mg.ajouter("rock_SH", "poussiere")
    c, _ = mg.ajouter("rock_SH", "coulures")
    # aperçu du masque
    ok(mg.apercu_on("rock_SH", c) == 1 and m.con.get("rock_SG.surfaceShader", "").startswith("rock_SH_GRG_apercu"),
       "aperçu : le SG montre le masque")
    mg.apercu_off("rock_SH")
    ok(m.con.get("rock_SG.surfaceShader") == "rock_SH.outColor", "aperçu : retour au shader")
    # rapport : une scène saine n'a aucun lien cassé, une connexion coupée est signalée
    from jerem_grunge import rapport
    _rc = rapport._cmds
    rapport._cmds = lambda: m
    try:
        mg.retirer_tout("rock_SH")
        uid, _msg = mg.ajouter("rock_SH", "rouille")
        info = rapport._shader("rock_SH", rapport._Journal())
        c0 = info["couches"][0]
        ok(not c0["liens_casses"] and not c0["roles_absents"], "rapport : couche saine = rien à voir")
        ok("tex.outColor" in info["entrees_origine"].get("baseColor", ""), "rapport : texture d'origine retrouvée")
        bl = [d for d, s_ in m.con.items() if d.endswith("_mixR.blender")][0]
        del m.con[bl]
        c1 = rapport._shader("rock_SH", rapport._Journal())["couches"][0]
        ok(any("mixR.blender" in l for l in c1["liens_casses"]), "rapport : lien coupé signalé")
        mg.retirer_tout("rock_SH")
    finally:
        rapport._cmds = _rc
    # limite de couches
    for _i in range(10):
        mg.ajouter("rock_SH", "taches")
    ok(len(mg.chaine("rock_SH")) == spec.MAX_COUCHES, "pas plus de %d couches" % spec.MAX_COUCHES)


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
    for mode, attendu in (("couches", len(spec_mod().ORDRE_COUCHES)), ("smart", len(spec_mod().SMART)),
                          ("vierge", B.VIERGES)):
        m = FauxScene()
        m.types["defaultRenderGlobals"] = "renderGlobals"
        sauve = (mg._cmds, B._cmds, mg.shader_prepare)
        mg._cmds = B._cmds = lambda: m
        mg.shader_prepare = lambda s_: False
        try:
            stations, bilan, vue = B.build(mode)
            comptes = dict(("ST_%s_%s_SH" % (st["id"], p_), len(mg.chaine("ST_%s_%s_SH" % (st["id"], p_))))
                           for st in stations for p_ in ("cube", "sol"))
        finally:
            mg._cmds, B._cmds, mg.shader_prepare = sauve
        ok(len(stations) == attendu, "banc %s : %d stations (attendu %d)" % (mode, len(stations), attendu))
        ok(not [b for b in bilan if u"ÉCHEC" in b or u"absent" in b], "banc %s : rien ne rate %r" % (mode, bilan[:3]))
        for st in stations:
            for piece in ("cube", "sol"):
                sh = "ST_%s_%s_SH" % (st["id"], piece)
                ok(comptes[sh] == len(st["couches"]), "banc %s : %s porte %d couche(s) au lieu de %d" % (
                    mode, sh, comptes[sh], len(st["couches"])))
        ok(len([n for n, t in m.types.items() if n.startswith("cam_")]) >= attendu, "banc %s : une caméra par station"
           % mode)


def spec_mod():
    from jerem_grunge import spec
    return spec


if __name__ == "__main__":
    sys.path.insert(0, ICI)
    import fake_maya
    fake_maya.install()
    e = lancer()
    print("\n".join(e) if e else "OK grunge")
