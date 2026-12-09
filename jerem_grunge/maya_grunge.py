# -*- coding: utf-8 -*-
"""
Grunge - réalisation dans Maya du plan de spec.py, insertion / réglage / retrait.

v0.2 : les couches vivent dans des PILES par shader (aiLayerRgba sur baseColor, aiLayerFloat sur roughness et
metalness) : emplacement 1 = l'original de l'artiste, 2 à 8 = les couches, le masque pilote mix<k>. Monter /
descendre une couche = échanger des branchements (aucun nœud recréé, S3). Les couches v0.1 (chaîne de
blendColors) restent lisibles et retirables, et sont converties au premier ajout.

L'état vit DANS le graphe (aucun fichier, aucune mémoire à part) :
  - chaque nœud créé porte jtbGrunge (shader servi), jtbRole, jtbUid ; le mixC d'une couche porte
    aussi jtbCouche et jtbPrepare ;
  - l'ordre des couches = l'ordre de la chaîne sur baseColor (C2 : retrouvé par les branchements) ;
  - l'original de l'artiste = ce qui alimente color2 de la couche la plus basse (texture ou valeur) ;
  - la normale d'origine = ce qui alimente le bump le plus bas.
Un shader dupliqué ou renommé est relu correctement ; un nœud n'est jamais recréé sous un nom
supprimé (uid neuf, S3).
"""
from __future__ import print_function

import json

from jerem_grunge import spec

TAG = spec.TAG
PARTAGES = ("curv", "creux", "normale", "position", "prep", "ao")   # nœuds partagés par les couches d'un shader
TOOL = "Grunge"


def _cmds():
    import maya.cmds as cmds
    return cmds


# =========================================================================== petits outils
def _meme(cur, val):
    try:
        if isinstance(cur, list) and cur and isinstance(cur[0], tuple):
            cur = cur[0]
        if isinstance(val, (list, tuple)):
            return all(abs(float(a) - float(b)) < 1e-6 for a, b in zip(cur, val)) and len(cur) == len(val)
        if isinstance(val, str):
            return cur == val
        return abs(float(cur) - float(val)) < 1e-6
    except (TypeError, ValueError):
        return False


def _set(plug, val):
    """setAttr seulement si la valeur change (sinon l'IPR recharge : S2). True si posé ou déjà bon."""
    cmds = _cmds()
    try:
        if _meme(cmds.getAttr(plug), val):
            return True
    except Exception:
        pass
    try:
        if isinstance(val, str):
            n, a = plug.split(".", 1)
            try:
                labels = cmds.attributeQuery(a, node=n, listEnum=True)
            except Exception:
                labels = None
            if labels:                                       # enum réglé par son NOM (C5)
                for i, lab in enumerate(labels[0].split(":")):
                    nm, _, idx = lab.partition("=")
                    if nm.lower() == val.lower():
                        cmds.setAttr(plug, int(idx) if idx else i)
                        return True
                return False
            cmds.setAttr(plug, val, type="string")
        elif isinstance(val, (list, tuple)):
            cmds.setAttr(plug, *val, type="double3")
        elif isinstance(val, bool):
            cmds.setAttr(plug, int(val))
        else:
            cmds.setAttr(plug, val)
        return True
    except Exception:
        return False


def _source(plug):
    try:
        s = _cmds().listConnections(plug, source=True, destination=False, plugs=True,
                                    skipConversionNodes=True) or []
    except Exception:
        return None
    return s[0] if s else None


def _attr(node, a, defaut=None):
    cmds = _cmds()
    try:
        if cmds.attributeQuery(a, node=node, exists=True):
            return cmds.getAttr(node + "." + a)
    except Exception:
        pass
    return defaut


def _tag(node, shader, role, uid="", **extra):
    cmds = _cmds()
    for a, v in [(TAG, shader), ("jtbRole", role), ("jtbUid", uid)] + sorted(extra.items()):
        if not cmds.attributeQuery(a, node=node, exists=True):
            cmds.addAttr(node, longName=a, dataType="string")
        cmds.setAttr("%s.%s" % (node, a), u"%s" % v, type="string")


def type_dispo(t):
    """Ce type de nœud existe-t-il dans ce Maya / MtoA ? (C5)"""
    try:
        return t in set(_cmds().allNodeTypes() or [])
    except Exception:
        return True


def _creer(t, nom_voulu, shader, role, uid=""):
    cmds = _cmds()
    if cmds.objExists(nom_voulu) and cmds.nodeType(nom_voulu) == t and _attr(nom_voulu, TAG) == shader:
        return nom_voulu                                      # partagé déjà là : réutilisé (C4)
    n = cmds.shadingNode(t, asUtility=True, name=nom_voulu)
    _tag(n, shader, role, uid)
    return n



def shaders_selection():
    """(shaders aiStandardSurface / standardSurface de la sélection, objets sans vrai shader)."""
    from jerem_toolbox.tools.shading import breakup_edges
    shaders, bare = breakup_edges.shaders_from_selection()
    cmds = _cmds()
    ok = [s for s in shaders if cmds.attributeQuery("baseColor", node=s, exists=True)
          and cmds.attributeQuery("specularRoughness", node=s, exists=True)]
    return ok, bare


def meshes_du_shader(shader):
    cmds = _cmds()
    out = []
    for sg in cmds.listConnections(shader, type="shadingEngine") or []:
        for m in cmds.sets(sg, query=True) or []:
            for sh in cmds.ls(m.split(".")[0], dagObjects=True, type="mesh", noIntermediate=True, long=True) or []:
                if sh not in out:
                    out.append(sh)
    return out


def shader_prepare(shader):
    """Tous les meshes de ce shader portent-ils le colorSet ? (sinon : calcul au rendu)."""
    from jerem_grunge import preparer
    ms = meshes_du_shader(shader)
    return bool(ms) and all(preparer.est_prepare(m) for m in ms)


def utilisateurs(shader):
    """Objets qui utilisent ce shader (I5 : prévenir si plusieurs assets le partagent)."""
    cmds = _cmds()
    racines = set()
    for m in meshes_du_shader(shader):
        p = cmds.listRelatives(m, parent=True, fullPath=True) or [m]
        racines.add(p[0])
    return sorted(racines)



def _enum_nomme(plug, nom):
    """Règle un enum par le NOM d'un de ses libellés (C5). False si ce libellé n'existe pas : jamais de
    texte écrit à l'aveugle dans un enum."""
    cmds = _cmds()
    n, a = plug.split(".", 1)
    try:
        labels = cmds.attributeQuery(a, node=n, listEnum=True)
    except Exception:
        labels = None
    if not labels:
        return False
    for i, lab in enumerate(labels[0].split(":")):
        nm, _, idx = lab.partition("=")
        if nm.strip().lower() == nom.lower():
            try:
                cmds.setAttr(plug, int(idx) if idx else i)
                return True
            except Exception:
                return False
    return False


def _valeur_entree(shader, attr):
    """(plug source, valeur constante) de l'entrée d'origine."""
    src = _source("%s.%s" % (shader, attr))
    try:
        val = _cmds().getAttr("%s.%s" % (shader, attr))
    except Exception:
        val = 0.0
    if isinstance(val, list) and val and isinstance(val[0], tuple):
        val = tuple(val[0])
    return src, val



def _retirer_bump(shader, bump):
    """Sort un bump de la chaîne de normales en recollant le dessous au-dessus."""
    cmds = _cmds()
    dessous = _source(bump + ".normalCamera")
    for dst in cmds.listConnections(bump + ".outNormal", source=False, destination=True, plugs=True) or []:
        if dessous:
            cmds.connectAttr(dessous, dst, force=True)
        else:
            cmds.disconnectAttr(bump + ".outNormal", dst)



def _debrancher(nodes):
    """Coupe toutes les connexions des nœuds avant leur suppression (moins de surprises pour l'IPR)."""
    cmds = _cmds()
    for n in nodes:
        for src, dst in zip(*[iter(cmds.listConnections(n, source=True, destination=False, plugs=True,
                                                        connections=True) or [])] * 2):
            try:
                cmds.disconnectAttr(dst, src)            # connections=True : (plug du nœud, source)
            except Exception:
                pass
        for src, dst in zip(*[iter(cmds.listConnections(n, source=False, destination=True, plugs=True,
                                                        connections=True) or [])] * 2):
            try:
                cmds.disconnectAttr(src, dst)
            except Exception:
                pass



def _nettoyer_partages(shader):
    """Supprime les nœuds partagés que plus aucune couche n'utilise."""
    cmds = _cmds()
    for role in PARTAGES:
        for n in cmds.ls(spec.nom(shader, role) + "*") or []:
            if _attr(n, TAG) != shader or _attr(n, "jtbRole") != role:
                continue
            if not cmds.listConnections(n, source=False, destination=True):
                cmds.delete(n)


# =========================================================================== piles (v0.2)
SLOT_ATTRS = {"aiLayerRgba": ("input", "mix", "enable", "operation"), "aiLayerFloat": ("input", "mix", "enable")}
# (clé, fichier, triplanaire, couleur) : carte N&B (masque), texture couleur, carte de hauteur (mélange par hauteur)
CARTES = (("carte", "carteF", "carteT", False), ("texture", "texF", "texT", True), ("hauteur", "hautF", "hautT", False))


def _pile_sortie(pile, role):
    for r, _attr_sh, _t, sorties, _c in spec.PILES:
        if r == role:
            for a in sorties:
                if _cmds().attributeQuery(a, node=pile, exists=True):
                    return "%s.%s" % (pile, a)
            return "%s.%s" % (pile, sorties[0])
    return None


def piles(shader):
    """{role: nœud} des piles du shader, retrouvées par les branchements puis le tag (C2)."""
    out = {}
    for role, attr, t, _s, _c in spec.PILES:
        src = _source("%s.%s" % (shader, attr))
        n = src.split(".")[0] if src else None
        if not (n and _attr(n, "jtbRole") == role and _attr(n, TAG) == shader):
            n = spec.nom(shader, role)
            n = n if (_cmds().objExists(n) and _attr(n, "jtbRole") == role) else None
        out[role] = n
    return out


def emplacements(shader):
    """[(k, masque)] des couches v0.2, de la plus basse (2) à la plus haute (8)."""
    pc = piles(shader).get("pileC")
    if not pc:
        return []
    out = []
    for k in range(2, spec.EMPLACEMENTS + 1):
        src = _source("%s.mix%d" % (pc, k))
        n = src.split(".")[0] if src else None
        if n and _attr(n, "jtbRole") == "masque" and _attr(n, TAG) == shader:
            out.append((k, n))
    return out


def _emplacement(shader, uid):
    for k, m in emplacements(shader):
        if _attr(m, "jtbUid") == uid:
            return k, m
    return None, None


def _lire_slot(pile, k):
    cmds = _cmds()
    d = {}
    for a in SLOT_ATTRS.get(cmds.nodeType(pile), ("input", "mix", "enable")):
        plug = "%s.%s%d" % (pile, a, k)
        try:
            val = cmds.getAttr(plug)
        except Exception:
            val = None
        if isinstance(val, list) and val and isinstance(val[0], tuple):
            val = tuple(val[0])
        d[a] = (_source(plug), val)
    return d


def _ecrire_slot(pile, k, d):
    cmds = _cmds()
    for a, (src, val) in d.items():
        plug = "%s.%s%d" % (pile, a, k)
        cur = _source(plug)
        if cur and cur != src:
            cmds.disconnectAttr(cur, plug)
        if src:
            if cur != src:
                cmds.connectAttr(src, plug, force=True)
        elif val is not None:
            if isinstance(val, tuple):
                _set(plug, val)
            else:
                try:
                    cmds.setAttr(plug, val)
                except Exception:
                    pass


def _vider_slot(pile, k):
    cmds = _cmds()
    for a in SLOT_ATTRS.get(cmds.nodeType(pile), ("input", "mix", "enable")):
        plug = "%s.%s%d" % (pile, a, k)
        cur = _source(plug)
        if cur:
            cmds.disconnectAttr(cur, plug)
    _set("%s.enable%d" % (pile, k), False)
    _set("%s.mix%d" % (pile, k), 0.0)


def _creer_piles(shader):
    """Piles du shader (créées une fois) : l'emplacement 1 reprend ce qui était branché (I1)."""
    cmds = _cmds()
    out = piles(shader)
    for role, attr, t, _s, couleur in spec.PILES:
        if out.get(role) or not cmds.attributeQuery(attr, node=shader, exists=True):
            continue
        src, val = _valeur_entree(shader, attr)
        n = _creer(t, spec.nom(shader, role), shader, role)
        if src:
            cmds.connectAttr(src, n + ".input1", force=True)
        else:
            _set(n + ".input1", tuple(val) if couleur and isinstance(val, (list, tuple)) else
                 ((val,) * 3 if couleur else (val[0] if isinstance(val, (list, tuple)) else val)))
        _set(n + ".enable1", True)
        _set(n + ".mix1", 1.0)
        cmds.connectAttr(_pile_sortie(n, role), "%s.%s" % (shader, attr), force=True)
        out[role] = n
    return out


def _defaire_piles(shader):
    """Plus aucune couche : l'original de l'emplacement 1 revient sur le shader, exactement (I2)."""
    cmds = _cmds()
    for role, attr, _t, _s, couleur in spec.PILES:
        n = piles(shader).get(role)
        if not n:
            continue
        plug = "%s.%s" % (shader, attr)
        src = _source(n + ".input1")
        cur = _source(plug)
        if cur:
            cmds.disconnectAttr(cur, plug)
        if src:
            cmds.connectAttr(src, plug, force=True)
        else:
            val = cmds.getAttr(n + ".input1")
            val = tuple(val[0]) if isinstance(val, list) else val
            _set(plug, val if couleur else (val[0] if isinstance(val, tuple) else val))
        cmds.delete(n)


# =========================================================================== lecture
def chaine(shader):
    """Couches du shader, de la plus basse à la plus haute : [nœud qui porte la couche]. Les couches v0.1
    (chaîne de blendColors) d'abord : elles sont sous les piles."""
    return chaine_v1(shader) + [m for _k, m in emplacements(shader)]


def noeuds_couche(shader, porteur):
    """{role: nœud} d'une couche : nœuds portant le même uid ET en amont de ce shader (+ partagés)."""
    cmds = _cmds()
    uid = _attr(porteur, "jtbUid") or ""
    amont = set(cmds.listHistory(shader, pruneDagObjects=True) or []) | set([porteur])
    out = {}
    for n in cmds.ls("*%s*" % uid) or []:
        if _attr(n, "jtbUid") == uid and _attr(n, TAG) == shader and (n in amont or _attr(n, "jtbRole") in
                                                                       ("carteF", "carteT", "texF", "texT",
                                                                        "hautF", "hautT")):
            out[_attr(n, "jtbRole")] = n
    for role in PARTAGES:
        for n in cmds.ls(spec.nom(shader, role) + "*") or []:
            if n in amont and _attr(n, "jtbRole") == role:
                out[role] = n
    return out


def _chemin(n):
    return (_attr(n, "fileTextureName") or u"") if n else u""


def lire(shader):
    """[{uid, couche, prepare, valeurs, noeud, ancien}] de bas en haut (v0.1 puis v0.2)."""
    cmds = _cmds()
    res = [dict(c, ancien=True) for c in lire_v1(shader)]
    pc = piles(shader).get("pileC")
    for k, m in emplacements(shader):
        couche = _attr(m, "jtbCouche")
        prep = _attr(m, "jtbPrepare") == "1"
        nds = noeuds_couche(shader, m)
        lus = {}
        for (role, a) in spec.reglages_noeuds(couche, {}, prep):
            if role == "@C":
                plug = (nds["teinte"] + ".input2") if "teinte" in nds else "%s.input%d" % (pc, k)
            elif role in nds:
                plug = "%s.%s" % (nds[role], a)
            else:
                continue
            try:
                val = cmds.getAttr(plug)
                lus["%s.%s" % (role, a)] = val[0] if isinstance(val, list) and val and \
                    isinstance(val[0], tuple) else val
            except Exception:
                pass
        v = spec.valeurs_depuis_noeuds(couche, lus, prep)
        v["carte"] = _chemin(nds.get("carteF"))
        v["texture"] = _chemin(nds.get("texF"))
        v["hauteur"] = _chemin(nds.get("hautF"))
        if "hautT" in nds:
            try:
                sc = cmds.getAttr(nds["hautT"] + ".scale")
                sc = sc[0] if isinstance(sc, list) else sc
                v["hauteur_taille"] = round(1.0 / max(float(sc[0]), 1e-6), 3)
            except Exception:
                pass
        res.append({"uid": _attr(m, "jtbUid"), "couche": couche, "prepare": prep, "noeud": m, "emplacement": k,
                    "valeurs": v, "actif": True, "ancien": False})
    return res


# =========================================================================== écriture
def _tri_echelle(v):
    """Une carte / texture se répète tous les (taille des taches x 10) cm : 12 cm -> 1,2 m. Pur."""
    t = max(float(v.get("echelle", 12.0)) * 10.0, 1.0)
    return (1.0 / t,) * 3


def _cartes(shader, uid, couche, k, v, nds):
    """Carte N&B (multiplie le masque) et texture couleur (remplace la couleur unie) d'une couche, à la
    demande. Chemin vide = débranché (nœuds gardés : jamais recréés sous le même nom, S3)."""
    cmds = _cmds()
    pc = piles(shader).get("pileC")
    n_fait = 0
    for cle, rf, rt, couleur in CARTES:
        chemin = (v.get(cle) or u"").strip()
        f, tri = nds.get(rf), nds.get(rt)
        if couleur:
            dst = (nds["teinte"] + ".input2") if "teinte" in nds else ("%s.input%d" % (pc, k) if pc else None)
        elif cle == "hauteur":
            dst = nds["haut"] + ".inputR" if "haut" in nds else None
        else:
            dst = nds["carte"] + ".input2R" if "carte" in nds else None
        if not dst:
            continue
        if chemin:
            if not f:
                if not (type_dispo("file") and type_dispo("aiTriplanar")):
                    continue
                f = cmds.shadingNode("file", asTexture=True, name=spec.nom(shader, rf, uid, couche))
                _tag(f, shader, rf, uid)
                tri = cmds.shadingNode("aiTriplanar", asUtility=True, name=spec.nom(shader, rt, uid, couche))
                _tag(tri, shader, rt, uid)
                cmds.connectAttr(f + ".outColor", tri + ".input", force=True)
                _set(tri + ".coordSpace", "object")                 # E1 : ne glisse pas quand l'asset bouge
                _set(f + ".ignoreColorSpaceFileRules", True)
                try:
                    from jerem_toolbox.core import colorspace
                    cs = colorspace.find("srgb" if couleur else "raw")       # I6 : masque en raw
                    if cs:
                        _set(f + ".colorSpace", cs)
                except Exception:
                    pass
                nds[rf], nds[rt] = f, tri
            _set(f + ".fileTextureName", chemin)
            _set(tri + ".scale", (1.0 / v.get("hauteur_taille", 100.0),) * 3 if cle == "hauteur" else _tri_echelle(v))
            src = tri + (".outColor" if couleur else ".outColorR")
            if _source(dst) != src:
                cmds.connectAttr(src, dst, force=True)
            n_fait += 1
        elif tri and _source(dst) and _source(dst).split(".")[0] == tri:
            cmds.disconnectAttr(_source(dst), dst)
            _set(f + ".fileTextureName", u"")
            if couleur:
                _set(dst, tuple(v.get("couleur", (0.5, 0.5, 0.5))))
            else:
                _set(dst, 0.5 if cle == "hauteur" else 1.0)
    return n_fait


def _poser_entrees(shader, k, plan, nds, uid, couche):
    """Emplacement k des 3 piles : couleur / rugosité / métal de la couche, mix = son masque."""
    cmds = _cmds()
    ps = _creer_piles(shader)
    e = plan["entrees"]
    masque = nds["masque"] + ".outColorR"
    pc, pr, pm = ps.get("pileC"), ps.get("pileR"), ps.get("pileM")
    if pc:
        _set("%s.input%d" % (pc, k), tuple(e["C"]))
        op_ok = _enum_nomme("%s.operation%d" % (pc, k), e["operation"]) if e["operation"] != "over" else True
        if e["operation"] == "multiply" and not op_ok:
            # MtoA sans mode multiply par nom : repli, la teinte multiplie l'original de l'artiste
            t = cmds.shadingNode("aiMultiply", asUtility=True, name=spec.nom(shader, "teinte", uid, couche))
            _tag(t, shader, "teinte", uid)
            src = _source(pc + ".input1")
            if src:
                cmds.connectAttr(src, t + ".input1", force=True)
            else:
                val = cmds.getAttr(pc + ".input1")
                _set(t + ".input1", tuple(val[0]) if isinstance(val, list) else val)
            _set(t + ".input2", tuple(e["C"]))
            cmds.connectAttr(t + ".outColor", "%s.input%d" % (pc, k), force=True)
            nds["teinte"] = t
    for pile, val in ((pc, None), (pr, e["R"]), (pm, e["M"])):
        if not pile:
            continue
        if val is not None:
            _set("%s.input%d" % (pile, k), val)
        cmds.connectAttr(masque, "%s.mix%d" % (pile, k), force=True)
        _set("%s.enable%d" % (pile, k), True)


def ajouter(shader, couche, v=None, prepare=None):
    """Pose une couche EN HAUT de la pile du shader. Retour : (uid, message)."""
    cmds = _cmds()
    if couche not in spec.COUCHES:
        return None, u"couche inconnue %s" % couche
    if chaine_v1(shader):
        convertir_v1(shader)                 # anciennes couches (blendColors) : passées en piles d'abord
    places = emplacements(shader)
    if not spec.accepte(len(places)):
        return None, u"%s : déjà %d couches (maximum %d)" % (spec.base(shader), len(places), spec.MAX_COUCHES)
    for _r, _a, t, _s, _c in spec.PILES:
        if not type_dispo(t):
            return None, u"type de nœud %s absent (MtoA chargé ?)" % t
    k = (places[-1][0] + 1) if places else 2
    if prepare is None:
        prepare = shader_prepare(shader)
    pris = set(_attr(m, "jtbUid") for m in cmds.ls("*" + spec.PREFIXE + "*") or [] if _attr(m, "jtbUid"))
    uid = spec.nouvel_uid(pris)
    plan = spec.reseau_couche(shader, couche, uid, v, prepare)
    reel = {}
    for nm, (t, attrs) in sorted(plan["partages"].items()):
        if not type_dispo(t):
            return None, u"type de nœud %s absent (MtoA chargé ?)" % t
        existait = cmds.objExists(nm)
        reel[nm] = _creer(t, nm, shader, nm.split(spec.PREFIXE)[-1])
        if not existait:                     # partagé déjà là : ses réglages restent ceux des autres couches
            for a, val in attrs.items():
                _set("%s.%s" % (reel[nm], a), val)
    for nm, (t, attrs) in sorted(plan["noeuds"].items()):
        if not type_dispo(t):
            return None, u"type de nœud %s absent (MtoA chargé ?)" % t
        role = nm.rsplit("_", 1)[-1]
        reel[nm] = cmds.shadingNode(t, asUtility=True, name=nm)
        _tag(reel[nm], shader, role, uid)
        for a, val in attrs.items():
            _set("%s.%s" % (reel[nm], a), val)

    def plug(p):
        n, a = p.split(".", 1)
        return "%s.%s" % (reel.get(n, n), a)

    for s, d in plan["liens"]:
        cmds.connectAttr(plug(s), plug(d), force=True)
    N = lambda role: reel[spec.nom(shader, role, uid, couche)]  # noqa: E731
    _tag(N("masque"), shader, "masque", uid, jtbCouche=couche, jtbPrepare="1" if prepare else "0")
    nds = {"masque": N("masque"), "carte": N("carte")}
    _poser_entrees(shader, k, plan, nds, uid, couche)
    # relief : le bump s'empile sur la normale existante (I3)
    if plan["relief"]:
        bump, entree = plan["relief"]
        src = _source(shader + ".normalCamera")
        if src:
            cmds.connectAttr(src, plug(entree), force=True)
        cmds.connectAttr(reel[bump] + ".outNormal", shader + ".normalCamera", force=True)
    vv = plan["valeurs"]
    if spec.COUCHES[couche]["famille"] == "hauteur":
        nds["haut"] = N("haut")
    if vv.get("carte") or vv.get("texture") or vv.get("hauteur"):
        _cartes(shader, uid, couche, k, vv, nds)
    return uid, u"%s : %s ajoutée" % (spec.base(shader), spec.COUCHES[couche]["nom"])


def regler(shader, uid, v):
    """Curseur : setAttr seulement (S2) ; cartes : branchées / débranchées à la demande."""
    k, m = _emplacement(shader, uid)
    if m is None:
        return regler_v1(shader, uid, v)
    couche = _attr(m, "jtbCouche")
    prep = _attr(m, "jtbPrepare") == "1"
    nds = noeuds_couche(shader, m)
    pc = piles(shader).get("pileC")
    n = 0
    for (role, a), val in spec.reglages_noeuds(couche, v, prep).items():
        if role == "@C":
            plug = (nds["teinte"] + ".input2") if "teinte" in nds else "%s.input%d" % (pc, k)
            if _source(plug):                    # une texture couleur fournit la couleur
                continue
        elif role in nds:
            plug = "%s.%s" % (nds[role], a)
        else:
            continue
        if _set(plug, val):
            n += 1
    vv = spec.valeurs(couche, v)
    for rt in ("carteT", "texT"):
        if rt in nds:
            _set(nds[rt] + ".scale", _tri_echelle(vv))
    if "hautT" in nds:
        _set(nds["hautT"] + ".scale", (1.0 / vv["hauteur_taille"],) * 3)
    if "carte" in v or "texture" in v or "hauteur" in v:
        _cartes(shader, uid, couche, k, spec.valeurs(couche, v), nds)
    return n


def retirer(shader, uid):
    """Retire UNE couche : ses nœuds partent, les emplacements au-dessus descendent d'un cran (I2) ;
    la dernière retirée rend au shader exactement ce qu'il avait."""
    cmds = _cmds()
    k, m = _emplacement(shader, uid)
    if m is None:
        return retirer_v1(shader, uid)
    nds = noeuds_couche(shader, m)
    if "relief" in nds:
        _retirer_bump(shader, nds["relief"])
    apercu_off(shader)
    propres = [n for r, n in nds.items() if r not in PARTAGES]
    _debrancher(propres)            # l'IPR voit d'abord un graphe propre, puis les nœuds partent
    cmds.delete(propres)
    haut = emplacements(shader)
    ps = piles(shader)
    for pile in [p_ for p_ in ps.values() if p_]:
        dernier = k
        for j in range(k + 1, spec.EMPLACEMENTS + 1):
            d = _lire_slot(pile, j)
            if not (d.get("mix", (None, None))[0] or d.get("enable", (None, False))[1]):
                break
            _ecrire_slot(pile, j - 1, d)
            dernier = j
        _vider_slot(pile, dernier)
    if not haut:
        _defaire_piles(shader)
    _nettoyer_partages(shader)
    return True


def retirer_tout(shader):
    n = 0
    for c in reversed(lire(shader)):
        n += 1 if retirer(shader, c["uid"]) else 0
    return n


def deplacer(shader, uid, sens):
    """Monte (+1) ou descend (-1) une couche : on ÉCHANGE deux emplacements (branchements seulement,
    aucun nœud recréé : S3)."""
    if chaine_v1(shader):
        convertir_v1(shader)
    places = emplacements(shader)
    ks = [k for k, _m in places]
    k, m = _emplacement(shader, uid)
    if m is None or k + sens not in ks:
        return False
    j = k + sens
    for pile in [p_ for p_ in piles(shader).values() if p_]:
        a, b = _lire_slot(pile, k), _lire_slot(pile, j)
        _ecrire_slot(pile, k, b)
        _ecrire_slot(pile, j, a)
    return True


def reconstruire(shader, prepare=None):
    """Après « Préparer l'asset » : reconstruit les couches pour qu'elles lisent le colorSet."""
    couches = lire(shader)
    for c in reversed(couches):
        retirer(shader, c["uid"])
    for c in couches:
        ajouter(shader, c["couche"], c["valeurs"], prepare)
    return len(couches)


def convertir_v1(shader):
    """Couches v0.1 (blendColors) -> piles v0.2, réglages gardés. Retour : nombre de couches converties."""
    anciennes = lire_v1(shader)
    for c in reversed(anciennes):
        retirer_v1(shader, c["uid"])
    for c in anciennes:
        ajouter(shader, c["couche"], c["valeurs"], c["prepare"])
    return len(anciennes)


# =========================================================================== aperçu du masque
# Par le SHADER (émission = masque, le reste éteint) : l'IPR recharge à coup sûr un attribut de shader,
# pas toujours un changement de shading group (leçon Wetness 0.36.7).
APERCU = "jtbGrungeApercu"             # sur le SG : aperçu v0.1 (gardé pour le retour)
APERCU_SH = "jtbGrungeApercuSh"        # sur le shader : JSON de ce qui a été éteint
APERCU_ATTRS = ("base", "specular", "coat", "transmission", "subsurface", "sheen", "emission", "emissionColor")


def _apercu_shader_on(shader, plug):
    cmds = _cmds()
    attrs = [a for a in APERCU_ATTRS if cmds.attributeQuery(a, node=shader, exists=True)]
    if not cmds.attributeQuery(APERCU_SH, node=shader, exists=True):
        data = {}
        for a in attrs:
            val = cmds.getAttr("%s.%s" % (shader, a))
            if isinstance(val, list) and val and isinstance(val[0], tuple):
                val = list(val[0])
            data[a] = {"plug": _source("%s.%s" % (shader, a)), "value": val}
        cmds.addAttr(shader, longName=APERCU_SH, dataType="string")
        cmds.setAttr(shader + "." + APERCU_SH, json.dumps(data), type="string")
    for a in attrs:
        p_ = "%s.%s" % (shader, a)
        src = _source(p_)
        if a == "emissionColor":
            cmds.connectAttr(plug, p_, force=True)
            continue
        if src:
            cmds.disconnectAttr(src, p_)
        _set(p_, 1.0 if a == "emission" else 0.0)
    return 1


def _apercu_shader_off(shader):
    cmds = _cmds()
    try:
        data = json.loads(cmds.getAttr(shader + "." + APERCU_SH) or "{}")
    except ValueError:
        data = {}
    for a, info in data.items():
        p_ = "%s.%s" % (shader, a)
        src = _source(p_)
        if src and src != info.get("plug"):
            cmds.disconnectAttr(src, p_)
        if info.get("plug") and cmds.objExists(info["plug"].split(".")[0]):
            cmds.connectAttr(info["plug"], p_, force=True)
        elif isinstance(info.get("value"), list):
            _set(p_, tuple(info["value"]))
        elif info.get("value") is not None:
            _set(p_, info["value"])
    cmds.deleteAttr(shader + "." + APERCU_SH)


def apercu_on(shader, uid):
    """Le shader rend le masque de la couche en noir et blanc (émission). Retour : 1 si montré."""
    cmds = _cmds()
    masque = None
    for c in lire(shader):
        if c["uid"] == uid:
            nds = noeuds_couche(shader, c["noeud"])
            masque = (nds["masque"] + ".outColorR") if "masque" in nds else _source(c["noeud"] + ".blender")
    if not masque:
        return 0
    flat = spec.nom(shader, "apercu")
    if not cmds.objExists(flat):
        flat = cmds.shadingNode("aiFlat", asShader=True, name=flat)
        _tag(flat, shader, "apercu")
    for ch in "RGB":
        cmds.connectAttr(masque, "%s.color%s" % (flat, ch), force=True)
    return _apercu_shader_on(shader, flat + ".outColor")


def apercu_off(shader):
    cmds = _cmds()
    flat = spec.nom(shader, "apercu")
    if cmds.attributeQuery(APERCU_SH, node=shader, exists=True):
        _apercu_shader_off(shader)
    for sg in cmds.ls(type="shadingEngine") or []:          # aperçus v0.1 (shading group)
        if not cmds.attributeQuery(APERCU, node=sg, exists=True):
            continue
        cur = _source(sg + ".surfaceShader") or ""
        if not cur.startswith(flat):
            continue
        try:
            data = json.loads(cmds.getAttr(sg + "." + APERCU) or "{}")
        except ValueError:
            data = {}
        for a, src in data.items():
            if src and cmds.objExists(src.split(".")[0]):
                cmds.connectAttr(src, sg + "." + a, force=True)
            else:
                for s in cmds.listConnections(sg + "." + a, source=True, destination=False, plugs=True) or []:
                    cmds.disconnectAttr(s, sg + "." + a)
        cmds.deleteAttr(sg + "." + APERCU)
    if cmds.objExists(flat):
        cmds.delete(flat)



# =========================================================================== format v0.1 (blendColors) : lecture, réglage, retrait
def _est_couche(node):
    return bool(node) and _attr(node, "jtbRole") == "mixC" and bool(_attr(node, "jtbCouche"))


def chaine_v1(shader):
    """Couches du shader, de la plus basse à la plus haute : [mixC]. Lu par les branchements (C2)."""
    out, n, vus = [], _source(shader + ".baseColor"), set()
    while n:
        node = n.split(".")[0]
        if node in vus or not _est_couche(node):
            break
        vus.add(node)
        out.append(node)
        n = _source(node + ".color2")
    return list(reversed(out))


def lire_v1(shader):
    """[{uid, couche, prepare, valeurs, noeud}] de bas en haut."""
    cmds = _cmds()
    res = []
    for mixc in chaine_v1(shader):
        couche = _attr(mixc, "jtbCouche")
        prep = _attr(mixc, "jtbPrepare") == "1"
        nds = noeuds_couche(shader, mixc)
        lus = {}
        for (role, a) in spec.reglages_noeuds(couche, {}, prep):
            if role in nds:
                try:
                    val = cmds.getAttr("%s.%s" % (nds[role], a))
                    lus["%s.%s" % (role, a)] = val[0] if isinstance(val, list) and val and \
                        isinstance(val[0], tuple) else val
                except Exception:
                    pass
        res.append({"uid": _attr(mixc, "jtbUid"), "couche": couche, "prepare": prep, "noeud": mixc,
                    "valeurs": spec.valeurs_depuis_noeuds(couche, lus, prep), "actif": True})
    return res



def regler_v1(shader, uid, v):
    """Curseur : setAttr seulement (S2), aucun nœud créé ni supprimé."""
    for mixc in chaine_v1(shader):
        if _attr(mixc, "jtbUid") != uid:
            continue
        couche = _attr(mixc, "jtbCouche")
        prep = _attr(mixc, "jtbPrepare") == "1"
        nds = noeuds_couche(shader, mixc)
        n = 0
        for (role, a), val in spec.reglages_noeuds(couche, v, prep).items():
            if role == "teinte" and role not in nds:          # couche posée avant la teinte : couleur à plat
                role, a = "mixC", "color1"
            if role in nds and _set("%s.%s" % (nds[role], a), val):
                n += 1
        return n
    return 0



def retirer_v1(shader, uid):
    """Retire UNE couche : la couche du dessus est rebranchée sur celle du dessous (I2)."""
    cmds = _cmds()
    for mixc in chaine_v1(shader):
        if _attr(mixc, "jtbUid") != uid:
            continue
        nds = noeuds_couche(shader, mixc)
        for role, attr, sortie, couleur in spec.ENTREES:
            node = nds.get(role)
            if not node:
                continue
            sous = _source(node + (".color2" if couleur else ".color2R")) or _source(node + ".color2")
            val = cmds.getAttr(node + ".color2")
            val = tuple(val[0]) if isinstance(val, list) else val
            for dst in cmds.listConnections("%s.%s" % (node, sortie), source=False, destination=True,
                                            plugs=True) or []:
                if sous:
                    cmds.connectAttr(sous, dst, force=True)
                else:
                    cmds.disconnectAttr("%s.%s" % (node, sortie), dst)
                    dn, da = dst.split(".", 1)
                    if da in ("color2", "baseColor", "input1", "color1"):     # entrées couleur (teinte comprise)
                        _set(dst, val)
                    else:
                        _set(dst, val[0] if isinstance(val, tuple) else val)
        if "relief" in nds:
            _retirer_bump(shader, nds["relief"])
        # seulement les nœuds DE CETTE COUCHE : les partagés (normale, position, prep, curv, creux) servent peut-être
        # encore à une autre couche ; _nettoyer_partages ne supprime que ceux que plus personne n'utilise
        propres = [n for r, n in nds.items() if r not in PARTAGES]
        apercu_off(shader)
        _debrancher(propres)            # l'IPR voit d'abord un graphe propre, puis les nœuds partent (leçon Pluie)
        cmds.delete(propres)
        _nettoyer_partages(shader)
        return True
    return False




# =========================================================================== actions (un clic = un Ctrl+Z)
def appliquer(shaders, couches):
    """Pose une liste [(couche, valeurs)] sur chaque shader. Un shader qui échoue est sauté (S1)."""
    from jerem_toolbox.core.maya_utils import keep_selection, undo_chunk
    faits, rates = [], []
    with undo_chunk("grungeAjouter"), keep_selection():
        for sh in shaders:
            try:
                for couche, v in couches:
                    uid, msg = ajouter(sh, couche, v)
                    if uid is None:
                        rates.append(msg)
                        break
                else:
                    faits.append(sh)
            except Exception as e:  # noqa
                rates.append(u"%s : %s" % (spec.base(sh), e))
    return faits, rates


def preparer_selection(angle=None):
    """Prépare les meshes des shaders sélectionnés, puis reconstruit leurs couches."""
    from jerem_grunge import preparer
    from jerem_toolbox.core.maya_utils import keep_selection, undo_chunk
    cmds = _cmds()
    shapes = cmds.ls(selection=True, dagObjects=True, type="mesh", noIntermediate=True, long=True) or []
    if not shapes:
        return 0, [u"Sélectionne les objets (pas seulement les shaders)."], 0, 0
    with undo_chunk("grungePreparer"), keep_selection():
        ok, rates, pieces = preparer.preparer(shapes, angle or preparer.ANGLE_DEFAUT)
        shaders, _b = shaders_selection()
        n = 0
        for sh in shaders:
            if lire(sh) and shader_prepare(sh):
                n += reconstruire(sh, True)
    return ok, rates, pieces, n
