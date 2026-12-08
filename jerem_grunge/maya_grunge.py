# -*- coding: utf-8 -*-
"""
Grunge - réalisation dans Maya du plan de spec.py, insertion / réglage / retrait.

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
PARTAGES = ("curv", "creux", "normale", "position", "prep")     # nœuds partagés par les couches d'un shader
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


# =========================================================================== lecture
def _est_couche(node):
    return bool(node) and _attr(node, "jtbRole") == "mixC" and bool(_attr(node, "jtbCouche"))


def chaine(shader):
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


def noeuds_couche(shader, mixc):
    """{role: nœud} d'une couche : nœuds portant le même uid ET en amont de ce shader."""
    cmds = _cmds()
    uid = _attr(mixc, "jtbUid") or ""
    amont = set(cmds.listHistory(shader, pruneDagObjects=True) or []) | set([mixc])
    out = {}
    for n in cmds.ls("*%s*" % uid) or []:
        if n in amont and _attr(n, "jtbUid") == uid:
            out[_attr(n, "jtbRole")] = n
    for role in PARTAGES:
        for n in cmds.ls(spec.nom(shader, role) + "*") or []:
            if n in amont and _attr(n, "jtbRole") == role:
                out[role] = n
    return out


def lire(shader):
    """[{uid, couche, prepare, valeurs, noeud}] de bas en haut."""
    cmds = _cmds()
    res = []
    for mixc in chaine(shader):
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


# =========================================================================== écriture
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


def _brancher_dessous(dst_node, couleur, src, val):
    """Alimente color2 d'une couche avec ce qu'il y avait dessous (texture ou valeur)."""
    cmds = _cmds()
    if src:
        if couleur:
            cmds.connectAttr(src, dst_node + ".color2", force=True)
        else:
            cmds.connectAttr(src, dst_node + ".color2R", force=True)
    else:
        if couleur:
            _set(dst_node + ".color2", tuple(val) if isinstance(val, (list, tuple)) else (val, val, val))
        else:
            v = val[0] if isinstance(val, (list, tuple)) else val
            _set(dst_node + ".color2", (v, v, v))


def ajouter(shader, couche, v=None, prepare=None):
    """Pose une couche EN HAUT de la chaîne du shader. Retour : (uid, message)."""
    cmds = _cmds()
    if couche not in spec.COUCHES:
        return None, u"couche inconnue %s" % couche
    existantes = chaine(shader)
    if not spec.accepte(len(existantes)):
        return None, u"%s : déjà %d couches (maximum %d)" % (spec.base(shader), len(existantes), spec.MAX_COUCHES)
    if prepare is None:
        prepare = shader_prepare(shader)
    pris = set(_attr(m, "jtbUid") for m in cmds.ls("*" + spec.PREFIXE + "*") or [] if _attr(m, "jtbUid"))
    uid = spec.nouvel_uid(pris)
    plan = spec.reseau_couche(shader, couche, uid, v, prepare)
    reel = {}
    for nm, (t, attrs) in sorted(plan["partages"].items()):
        if not type_dispo(t):
            return None, u"type de nœud %s absent (MtoA chargé ?)" % t
        reel[nm] = _creer(t, nm, shader, nm.split(spec.PREFIXE)[-1])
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
    _tag(N("mixC"), shader, "mixC", uid, jtbCouche=couche, jtbPrepare="1" if prepare else "0")

    # entrées du shader : la couche passe PAR-DESSUS ce qui est branché (I1)
    for role, attr, sortie, couleur in spec.ENTREES:
        if not cmds.attributeQuery(attr, node=shader, exists=True):
            continue
        src, val = _valeur_entree(shader, attr)
        _brancher_dessous(N(role), couleur, src, val)
        if role == "mixC" and plan.get("teinte"):           # salissure : la teinte multiplie ce qu'il y a dessous
            if src:
                cmds.connectAttr(src, plug(plan["teinte"]), force=True)
            else:
                _set(plug(plan["teinte"]), tuple(val) if isinstance(val, (list, tuple)) else (val, val, val))
        cmds.connectAttr("%s.%s" % (N(role), sortie), "%s.%s" % (shader, attr), force=True)

    # relief : le bump s'empile sur la normale existante (I3)
    if plan["relief"]:
        bump, entree = plan["relief"]
        src = _source(shader + ".normalCamera")
        if src:
            cmds.connectAttr(src, plug(entree), force=True)
        cmds.connectAttr(reel[bump] + ".outNormal", shader + ".normalCamera", force=True)
    return uid, u"%s : %s ajoutée" % (spec.base(shader), spec.COUCHES[couche]["nom"])


def regler(shader, uid, v):
    """Curseur : setAttr seulement (S2), aucun nœud créé ni supprimé."""
    for mixc in chaine(shader):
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


def _retirer_bump(shader, bump):
    """Sort un bump de la chaîne de normales en recollant le dessous au-dessus."""
    cmds = _cmds()
    dessous = _source(bump + ".normalCamera")
    for dst in cmds.listConnections(bump + ".outNormal", source=False, destination=True, plugs=True) or []:
        if dessous:
            cmds.connectAttr(dessous, dst, force=True)
        else:
            cmds.disconnectAttr(bump + ".outNormal", dst)


def retirer(shader, uid):
    """Retire UNE couche : la couche du dessus est rebranchée sur celle du dessous (I2)."""
    cmds = _cmds()
    for mixc in chaine(shader):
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


def retirer_tout(shader):
    n = 0
    for c in reversed(lire(shader)):
        n += 1 if retirer(shader, c["uid"]) else 0
    return n


def deplacer(shader, uid, sens):
    """Monte (+1) ou descend (-1) une couche : retirer puis reposer aux mêmes réglages, uids NEUFS (S3)."""
    couches = lire(shader)
    ids = [c["uid"] for c in couches]
    if uid not in ids:
        return False
    i = ids.index(uid)
    j = i + sens
    if j < 0 or j >= len(couches):
        return False
    ordre = list(couches)
    ordre[i], ordre[j] = ordre[j], ordre[i]
    for c in reversed(couches[min(i, j):]):
        retirer(shader, c["uid"])
    for c in ordre[min(i, j):]:
        ajouter(shader, c["couche"], c["valeurs"], c["prepare"])
    return True


def reconstruire(shader, prepare=None):
    """Après « Préparer l'asset » : reconstruit les couches pour qu'elles lisent le colorSet."""
    couches = lire(shader)
    for c in reversed(couches):
        retirer(shader, c["uid"])
    for c in couches:
        ajouter(shader, c["couche"], c["valeurs"], prepare)
    return len(couches)


# =========================================================================== aperçu du masque (S5)
APERCU = "jtbGrungeApercu"             # sur le SG : JSON des branchements d'origine


def _sgs(shader):
    try:
        return _cmds().listHistory(shader, future=True, type="shadingEngine") or []
    except Exception:
        return []


def apercu_on(shader, uid):
    """Le mesh rend le masque de la couche en noir et blanc (IPR). Le shader n'est pas touché."""
    cmds = _cmds()
    masque = None
    for mixc in chaine(shader):
        if _attr(mixc, "jtbUid") == uid:
            masque = _source(mixc + ".blender")
    if not masque:
        return 0
    flat = spec.nom(shader, "apercu")
    if not cmds.objExists(flat):
        flat = cmds.shadingNode("aiFlat", asShader=True, name=flat)
        _tag(flat, shader, "apercu")
    for ch in "RGB":
        cmds.connectAttr(masque, "%s.color%s" % (flat, ch), force=True)
    n = 0
    for sg in _sgs(shader):
        if not cmds.attributeQuery(APERCU, node=sg, exists=True):
            data = dict((a, _source(sg + "." + a) or "") for a in ("surfaceShader", "aiSurfaceShader")
                        if cmds.attributeQuery(a, node=sg, exists=True))
            cmds.addAttr(sg, longName=APERCU, dataType="string")
            cmds.setAttr(sg + "." + APERCU, json.dumps(data), type="string")
        cmds.connectAttr(flat + ".outColor", sg + ".surfaceShader", force=True)
        if cmds.attributeQuery("aiSurfaceShader", node=sg, exists=True):
            cmds.connectAttr(flat + ".outColor", sg + ".aiSurfaceShader", force=True)
        n += 1
    return n


def apercu_off(shader):
    cmds = _cmds()
    flat = spec.nom(shader, "apercu")
    for sg in cmds.ls(type="shadingEngine") or []:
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
