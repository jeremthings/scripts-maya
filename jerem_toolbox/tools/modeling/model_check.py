# -*- coding: utf-8 -*-
"""
Model Check - contrôle qualité de la modélisation d'un asset (ou de toute la scène).

Scene Doctor soigne la SCÈNE (noeuds en trop, textures, virus...). Model Check juge la
GÉOMÉTRIE d'un asset, jusqu'à la face / l'arête / le sommet fautif :

    Noms       chiffre final, doublons, shapes, namespaces
    Général    historique, transforms non gelés, pivot, display layers, shaders, mesh parent,
               groupes vides
    Topologie  triangles, n-gons, bords ouverts, pôles, arêtes dures, lamina, faces d'aire
               nulle, arêtes de longueur nulle, non-manifold, faces non étoilées
    UV         faces sans UV, UV qui se chevauchent, hors plage, à cheval sur deux tuiles,
               posées sur la bordure

Un PROFIL dit quels contrôles tournent et leur gravité (erreur / à vérifier / info).
Profils fournis : Asset set dress, Livraison modeling (strict), Temps réel / jeu, Essentiel.
Les tiens : presets JSON (Documents/maya/jerem_toolbox/presets/model_check.json).

Corrélé avec la toolbox : les contrôles de noms, d'historique et de groupes vides
RÉUTILISENT ceux du Scene Doctor (même règle, même réparation) ; chaque problème renvoie à
l'outil qui le règle (n-gons -> NGon Fixer, bords ouverts -> Grid Fill, à cheval sur deux
tuiles -> Smart Assign UDIM, chevauchements -> UV Straighten).

Liste de contrôles d'après modelChecker de Jakob Kousholt (licence MIT, voir
docs/THIRD_PARTY.md) ; moteur réécrit : une seule passe par mesh, toutes les vérifications
de faces / arêtes / sommets en même temps.
"""
from __future__ import division, print_function

import math
import re

TOOL = "Model Check"
SEVERITIES = ("error", "warn", "info")
EPS = 1e-8


class Check(object):
    def __init__(self, id, label, group, kind, help, fix=None, fix_label="", link=None, slow=False):
        self.id = id
        self.label = label
        self.group = group          # Scène | Noms | Général | Topologie | UV
        self.kind = kind            # nodes | face | edge | vtx | map
        self.help = help
        self.fix = fix              # nom d'une fonction de ce module : fix_<...>(items) -> int
        self.fix_label = fix_label
        self.link = link            # id d'outil de la toolbox qui regle le probleme
        self.slow = slow


CHECKS = [
    # ------------------------------------------------------------------ scène (v0.14 : sanity check)
    Check("unknown_nodes", u"Nodes inconnus (plugin absent)", u"Scène", "nodes",
          u"Nodes d'un plugin absent (toute la scène) : erreurs à l'ouverture chez les autres, "
          u"sauvegarde en .ma parfois bloquée.", fix="fix_unknown_nodes", fix_label=u"Supprimer"),
    Check("constraints", u"Contraintes", u"Scène", "nodes",
          u"Parent / point / orient / aim / scale constraints sur les objets : la position dépend "
          u"d'un autre objet.", fix="fix_delete_nodes", fix_label=u"Supprimer"),
    Check("animation", u"Animation (clés)", u"Scène", "nodes",
          u"Objets avec des clés d'animation : un asset statique ne doit pas bouger.",
          fix="fix_animation", fix_label=u"Supprimer les clés"),
    Check("expressions", u"Expressions", u"Scène", "nodes",
          u"Expressions branchées sur les objets : calcul caché à chaque image.",
          fix="fix_delete_nodes", fix_label=u"Supprimer"),
    Check("multi_shapes", u"Plusieurs shapes sous un objet", u"Scène", "nodes",
          u"Un transform qui porte plusieurs meshes visibles : exports et assignations imprévisibles."),
    Check("intermediate", u"Shapes intermédiaires orphelines", u"Scène", "nodes",
          u"Restes « ShapeOrig » d'un ancien déformeur, branchés nulle part : poids mort.",
          fix="fix_intermediate", fix_label=u"Supprimer"),
    Check("hidden", u"Objets cachés", u"Scène", "nodes",
          u"Meshes cachés (visibility à 0) : oubliés dans la livraison ou rendus par erreur.",
          fix="fix_unhide", fix_label=u"Afficher"),
    Check("locked_normals", u"Normales verrouillées", u"Scène", "nodes",
          u"Normales figées (import FBX, Set Normal) : le lissage et les arêtes dures ne répondent plus.",
          fix="fix_unlock_normals", fix_label=u"Déverrouiller"),
    Check("lights", u"Lumières dans l'asset", u"Scène", "nodes",
          u"Lumières sous la sélection (ou dans la scène) : un asset modeling n'en contient pas.",
          fix="fix_delete_nodes", fix_label=u"Supprimer"),
    Check("cameras", u"Caméras en plus", u"Scène", "nodes",
          u"Caméras autres que persp / top / front / side.", fix="fix_delete_nodes", fix_label=u"Supprimer"),
    Check("render_layers", u"Render layers", u"Scène", "nodes",
          u"Render Setup layers dans la scène (toute la scène) : à vider pour une livraison modeling."),
    # ------------------------------------------------------------------ noms
    Check("trailing_numbers", u"Nom qui finit par un chiffre", u"Noms", "nodes",
          u"pCube1, rock12 : noms par défaut ou copies. Renomme-les (Renamer).", link="renamer"),
    Check("duplicate_names", u"Noms en double", u"Noms", "nodes",
          u"Deux objets portent le même nom court : exports et scripts par nom se trompent.",
          fix="fix_duplicate_names", fix_label=u"Renommer _01, _02"),
    Check("shape_names", u"Shapes mal nommées", u"Noms", "nodes",
          u"La shape doit s'appeler <objet>Shape (Alembic, USD, outils par nom).",
          fix="fix_shape_names", fix_label=u"Renommer"),
    Check("nomenclature", u"Nomenclature (Paramètres)", u"Noms", "nodes",
          u"Suffixes, variantes (_MAT -> _SH), numéros, noms par défaut, SG = shader : ta nomenclature.",
          fix="fix_nomenclature", fix_label=u"Renommer"),
    Check("namespaces", u"Namespaces", u"Noms", "nodes",
          u"Objet dans un namespace (reste d'import ou de référence).", link="renamer"),
    # ------------------------------------------------------------------ general
    Check("history", u"Historique de construction", u"Général", "nodes",
          u"Bevel, extrude... encore branchés : lourds et fragiles à la livraison.",
          fix="fix_history", fix_label=u"Supprimer"),
    Check("unfrozen", u"Transforms non gelés", u"Général", "nodes",
          u"Translate / rotate / scale pas à zéro (ou 1). En livraison modeling, on gèle.",
          fix="fix_freeze", fix_label=u"Freeze"),
    Check("pivot_origin", u"Pivot hors de l'origine", u"Général", "nodes",
          u"Livraison modeling stricte : pivot à 0,0,0. En set dress, pivot en bas plutôt.",
          fix="fix_pivot_origin", fix_label=u"Pivot à 0"),
    Check("layers", u"Dans un display layer", u"Général", "nodes",
          u"Objet rangé dans un display layer (souvent indésirable dans une livraison)."),
    Check("no_shader", u"Sans shader (lambert1)", u"Général", "nodes",
          u"Sortira gris au rendu. Smart Assign ou Texture Builder.", link="assign_by_name"),
    Check("has_shader", u"Shader assigné (livraison modeling)", u"Général", "nodes",
          u"Certaines livraisons modeling demandent tout sur lambert1."),
    Check("parent_geometry", u"Mesh parent d'un autre objet", u"Général", "nodes",
          u"Un mesh qui a des enfants : hiérarchie fragile, préfère un groupe."),
    Check("empty_groups", u"Groupes vides", u"Général", "nodes",
          u"Groupes sans enfant.", fix="fix_empty_groups", fix_label=u"Supprimer"),
    # ------------------------------------------------------------------ topologie
    Check("triangles", u"Triangles", u"Topologie", "face",
          u"Faces à 3 côtés : à éviter sur une surface à subdiviser."),
    Check("ngons", u"N-gons (5 côtés et +)", u"Topologie", "face",
          u"Smooth, subdivision et exports jeu les supportent mal.", link="ngon_fixer"),
    Check("open_edges", u"Bords ouverts", u"Topologie", "edge",
          u"Arêtes avec une seule face : trou ou bord volontaire.", link="grid_fill"),
    Check("poles", u"Pôles (6 arêtes et +)", u"Topologie", "vtx",
          u"Sommets où se croisent 6 arêtes ou plus : pincements au smooth."),
    Check("hard_edges", u"Arêtes dures", u"Topologie", "edge",
          u"Arêtes dures hors bord : volontaires sur du hard surface, à vérifier sinon."),
    Check("lamina", u"Faces lamina (doublées)", u"Topologie", "face",
          u"Faces qui partagent toutes leurs arêtes avec une autre : rendu et exports cassés."),
    Check("zero_area", u"Faces d'aire nulle", u"Topologie", "face",
          u"Faces écrasées : normales fausses, artefacts au rendu."),
    Check("zero_length", u"Arêtes de longueur nulle", u"Topologie", "edge",
          u"Deux sommets au même endroit.", fix="fix_zero_length", fix_label=u"Fusionner"),
    Check("non_manifold", u"Non-manifold (3 faces sur une arête)", u"Topologie", "edge",
          u"Une arête partagée par plus de 2 faces : UV, smooth et exports cassés."),
    Check("non_starlike", u"Faces non étoilées", u"Topologie", "face",
          u"Faces repliées sur elles-mêmes : triangulation imprévisible."),
    # ------------------------------------------------------------------ UV
    Check("missing_uvs", u"Faces sans UV", u"UV", "face",
          u"La texture ne pourra pas s'afficher sur ces faces.", link="uv_tools"),
    Check("uv_overlap", u"UV qui se chevauchent", u"UV", "face",
          u"Îles posées les unes sur les autres (sauf miroir voulu). Contrôle lent.",
          link="uv_tools", slow=True),
    Check("uv_range", u"UV hors plage (U<0, U>10, V<0)", u"UV", "map",
          u"UV hors des tuiles UDIM possibles."),
    Check("cross_border", u"Faces à cheval sur deux tuiles", u"UV", "face",
          u"Une face sur deux tuiles UDIM : couture visible, shader par tuile faux.",
          link="assign_by_name"),
    Check("on_border", u"UV posées sur une bordure de tuile", u"UV", "map",
          u"UV exactement sur 0 ou 1 : risque de fuite de la tuile voisine."),
]
BY_ID = {c.id: c for c in CHECKS}
GROUPS = (u"Scène", u"Noms", u"Général", u"Topologie", u"UV")
# « Tout corriger » : seulement ce qui ne peut rien casser (rien de visible ne change)
SAFE_FIXES = ("unknown_nodes", "intermediate", "shape_names", "empty_groups")
SCENE_EXTRA = {   # profils : contrôles de scène ajoutés en v0.14 (gravité)
    u"Asset set dress": {"unknown_nodes": "error", "constraints": "warn", "animation": "warn",
                         "expressions": "warn", "multi_shapes": "warn", "intermediate": "info",
                         "hidden": "info", "locked_normals": "info"},
    u"Livraison modeling (strict)": {"unknown_nodes": "error", "constraints": "error", "animation": "error",
                                     "expressions": "error", "multi_shapes": "error", "intermediate": "warn",
                                     "hidden": "warn", "locked_normals": "warn", "lights": "error",
                                     "cameras": "warn", "render_layers": "warn"},
    u"Temps réel / jeu": {"unknown_nodes": "error", "constraints": "error", "animation": "warn",
                          "expressions": "error", "multi_shapes": "error", "intermediate": "warn",
                          "hidden": "warn", "locked_normals": "info"},
    u"Essentiel (rapide)": {"unknown_nodes": "error", "multi_shapes": "warn"},
}

# profil = {id: gravite} ; absent = desactive
PROFILES = {
    u"Asset set dress": {
        "duplicate_names": "warn", "shape_names": "warn", "namespaces": "info", "history": "warn",
        "nomenclature": "warn", "no_shader": "warn", "parent_geometry": "info", "empty_groups": "info", "ngons": "warn",
        "lamina": "error", "zero_area": "error", "zero_length": "error", "non_manifold": "error",
        "missing_uvs": "error", "uv_range": "info", "cross_border": "info"},
    u"Livraison modeling (strict)": {
        "trailing_numbers": "warn", "nomenclature": "error", "duplicate_names": "error", "shape_names": "error",
        "namespaces": "error", "history": "error", "unfrozen": "error", "pivot_origin": "warn",
        "layers": "warn", "has_shader": "warn", "parent_geometry": "error", "empty_groups": "warn",
        "triangles": "warn", "ngons": "error", "poles": "info", "hard_edges": "info",
        "lamina": "error", "zero_area": "error", "zero_length": "error", "non_manifold": "error",
        "non_starlike": "error", "missing_uvs": "error", "uv_overlap": "warn", "uv_range": "error",
        "cross_border": "warn", "on_border": "info"},
    u"Temps réel / jeu": {
        "duplicate_names": "error", "shape_names": "warn", "namespaces": "error", "history": "error",
        "nomenclature": "warn", "unfrozen": "warn", "no_shader": "error", "ngons": "error", "lamina": "error",
        "zero_area": "error", "zero_length": "error", "non_manifold": "error", "non_starlike": "warn",
        "missing_uvs": "error", "uv_overlap": "warn", "uv_range": "warn", "cross_border": "warn"},
    u"Essentiel (rapide)": {
        "duplicate_names": "warn", "history": "warn", "ngons": "warn", "lamina": "error",
        "zero_area": "error", "non_manifold": "error", "missing_uvs": "error"},
}
for _name, _extra in SCENE_EXTRA.items():
    PROFILES[_name].update(_extra)
# « Sanity check complet » : TOUT, sauf le contrôle lent (chevauchement d'UV) et les deux contrôles
# de shader opposés (on garde « sans shader »).
PROFILES[u"Sanity check complet"] = dict(
    {c.id: "warn" for c in CHECKS if not c.slow and c.id != "has_shader"},
    **{"unknown_nodes": "error", "lamina": "error", "zero_area": "error", "zero_length": "error",
       "non_manifold": "error", "missing_uvs": "error", "multi_shapes": "error", "duplicate_names": "error",
       "triangles": "info", "poles": "info", "hard_edges": "info", "on_border": "info", "trailing_numbers": "info",
       "pivot_origin": "info", "layers": "info", "render_layers": "info", "cameras": "info", "lights": "info",
       "hidden": "info"})
DEFAULT_PROFILE = u"Sanity check complet"
FACE_CHECKS = ("triangles", "ngons", "lamina", "zero_area", "non_starlike", "missing_uvs", "cross_border")
EDGE_CHECKS = ("open_edges", "hard_edges", "zero_length", "non_manifold")


# =========================================================================== pur (teste)
def ends_with_digit(name):
    short = name.split("|")[-1].split(":")[-1]
    return bool(short) and short[-1].isdigit()


def tile_index(x):
    """Numéro de tuile d'une coordonnée UV (0.5 -> 0, 1.2 -> 1, -0.3 -> -1)."""
    return int(math.floor(x))


def crosses_tile(us, vs, eps=1e-6):
    """Vrai si les UV d'une face tombent dans plus d'une tuile (bord exact toléré)."""
    if not us:
        return False
    cu = (sum(us) / len(us), sum(vs) / len(vs))
    tu, tv = tile_index(cu[0]), tile_index(cu[1])
    for u, v in zip(us, vs):
        if u < tu - eps or u > tu + 1 + eps or v < tv - eps or v > tv + 1 + eps:
            return True
    return False


def out_of_range(u, v):
    return u < 0 or u > 10 or v < 0


def on_border(u, v, eps=1e-5):
    return abs(u - round(u)) < eps or abs(v - round(v)) < eps


def ranges(ids):
    """[0,1,2,5,7,8] -> ['0:2', '5', '7:8'] (sélection compacte)."""
    out = []
    ids = sorted(set(ids))
    i = 0
    while i < len(ids):
        j = i
        while j + 1 < len(ids) and ids[j + 1] == ids[j] + 1:
            j += 1
        out.append("%d:%d" % (ids[i], ids[j]) if j > i else "%d" % ids[i])
        i = j + 1
    return out


def resolve_profile(profile):
    """Nettoie un profil (JSON d'un collègue...) : ids inconnus et gravités fausses ignorés."""
    return {k: v for k, v in (profile or {}).items() if k in BY_ID and v in SEVERITIES}


def summarize(results, profile):
    """{'error': n, 'warn': n, 'info': n, 'ok': n} - nb de CONTRÔLES dans chaque état."""
    out = {"error": 0, "warn": 0, "info": 0, "ok": 0}
    for cid, sev in profile.items():
        n = count(results.get(cid))
        out[sev if n else "ok"] += 1
    return out


def count(result):
    if not result:
        return 0
    if isinstance(result, dict):
        return sum(len(v) for v in result.values())
    return len(result)


# =========================================================================== Maya
def targets(roots=None):
    """Transforms de meshes (non référencés) : sélection + descendants, sinon toute la scène."""
    import maya.cmds as cmds
    from jerem_toolbox.core.maya_utils import is_referenced
    if roots is None:
        roots = cmds.ls(selection=True, long=True, objectsOnly=True) or []
    shapes = []
    if roots:
        for r in roots:
            if cmds.nodeType(r) == "mesh":
                shapes.append(r)
            shapes += cmds.listRelatives(r, allDescendents=True, fullPath=True, type="mesh") or []
    else:
        shapes = cmds.ls(type="mesh", long=True) or []
    out = []
    for sh in shapes:
        if cmds.getAttr(sh + ".intermediateObject") or is_referenced(sh):
            continue
        t = cmds.listRelatives(sh, parent=True, fullPath=True)
        if t and t[0] not in out:
            out.append(t[0])
    return out


def _groups_under(trs):
    import maya.cmds as cmds
    roots = cmds.ls(selection=True, long=True, type="transform") or []
    out = set()
    for r in roots:
        out.add(r)
        out.update(cmds.listRelatives(r, allDescendents=True, fullPath=True, type="transform") or [])
    return out if roots else None


def _scope(nodes, allowed):
    """Résultat d'un contrôle du Scene Doctor (toute la scène) limité aux objets visés."""
    import maya.cmds as cmds
    out = []
    for n in nodes or []:
        full = (cmds.ls(n, long=True) or [n])[0]
        if allowed is None or full in allowed:
            out.append(full)
    return out


def _node_checks(trs, enabled):
    import maya.cmds as cmds
    from jerem_toolbox.tools.scene import scene_doctor as sd
    res = {}
    allowed = set(trs)
    if "trailing_numbers" in enabled:
        res["trailing_numbers"] = [t for t in trs if ends_with_digit(t)]
    if "duplicate_names" in enabled:
        res["duplicate_names"] = _scope(sd.find_duplicate_names(), allowed)
    if "shape_names" in enabled:
        shapes = sd.find_shape_names()
        res["shape_names"] = [s for s in _scope(shapes, None)
                              if (cmds.listRelatives(s, parent=True, fullPath=True) or [""])[0] in allowed]
    if "nomenclature" in enabled:
        from jerem_toolbox.core import nomenclature
        res["nomenclature"] = [r[0] for r in nomenclature.plan(nomenclature.scene_nodes(trs))] if trs else []
    if "namespaces" in enabled:
        res["namespaces"] = [t for t in trs if ":" in t.split("|")[-1]]
    if "history" in enabled:
        res["history"] = _scope(sd.find_history(), allowed)
    if "unfrozen" in enabled:
        bad = []
        for t in trs:
            tr = cmds.getAttr(t + ".translate")[0]
            ro = cmds.getAttr(t + ".rotate")[0]
            sc = cmds.getAttr(t + ".scale")[0]
            if any(abs(x) > 1e-5 for x in tr + ro) or any(abs(x - 1) > 1e-5 for x in sc):
                bad.append(t)
        res["unfrozen"] = bad
    if "pivot_origin" in enabled:
        res["pivot_origin"] = [t for t in trs if any(abs(x) > 1e-5 for x in
                                                     cmds.xform(t, query=True, worldSpace=True,
                                                                rotatePivot=True))]
    if "layers" in enabled:
        res["layers"] = [t for t in trs if [l for l in cmds.listConnections(t, type="displayLayer") or []
                                            if l != "defaultLayer"]]
    if "no_shader" in enabled or "has_shader" in enabled:
        none, some = [], []
        for t in trs:
            sgs = set()
            for sh in cmds.listRelatives(t, shapes=True, fullPath=True, noIntermediate=True) or []:
                sgs.update(cmds.listConnections(sh, type="shadingEngine") or [])
            if not sgs or sgs == {"initialShadingGroup"}:
                none.append(t)
            else:
                some.append(t)
        res["no_shader"], res["has_shader"] = none, some
    if "parent_geometry" in enabled:
        res["parent_geometry"] = [t for t in trs if cmds.listRelatives(t, children=True, type="transform")]
    if "empty_groups" in enabled:
        res["empty_groups"] = _scope(sd.find_empty_groups(), _groups_under(trs))
    return res


LIGHT_TYPES = ("aiAreaLight", "aiSkyDomeLight", "aiMeshLight", "aiPhotometricLight", "aiLightPortal")
CONSTRAINT_TYPES = ("parentConstraint", "pointConstraint", "orientConstraint", "scaleConstraint",
                    "aimConstraint", "poleVectorConstraint", "geometryConstraint", "normalConstraint",
                    "tangentConstraint")


def _scene_checks(trs, enabled):
    """Hygiène de scène (v0.14). Limité aux objets visés quand il y a une sélection."""
    import maya.cmds as cmds
    from jerem_toolbox.core.maya_utils import is_referenced
    res = {}
    under = _groups_under(trs)                     # None = toute la scène

    def objs_and_shapes(t):
        return [t] + (cmds.listRelatives(t, shapes=True, fullPath=True) or [])

    if "unknown_nodes" in enabled:
        res["unknown_nodes"] = [n for n in cmds.ls(type=["unknown", "unknownDag", "unknownTransform"]) or []
                                if not is_referenced(n)]
    if "constraints" in enabled:
        cons = set()
        for t in trs:
            cons.update(cmds.listRelatives(t, type=list(CONSTRAINT_TYPES), fullPath=True) or [])
            cons.update(cmds.listConnections(t, type="constraint", source=True, destination=False) or [])
        res["constraints"] = sorted(cons)
    if "animation" in enabled:
        res["animation"] = [t for t in trs if cmds.listConnections(objs_and_shapes(t), type="animCurve",
                                                                    source=True, destination=False)]
    if "expressions" in enabled:
        ex = set()
        for t in trs:
            ex.update(cmds.listConnections(objs_and_shapes(t), type="expression") or [])
        res["expressions"] = sorted(ex)
    if "multi_shapes" in enabled:
        res["multi_shapes"] = [t for t in trs if len(cmds.listRelatives(t, shapes=True, noIntermediate=True,
                                                                        type="mesh") or []) > 1]
    if "intermediate" in enabled:
        res["intermediate"] = [t for t in trs if _orphan_intermediates(t)]
    if "hidden" in enabled:
        res["hidden"] = [t for t in trs if not cmds.getAttr(t + ".visibility")]
    if "locked_normals" in enabled:
        res["locked_normals"] = [t for t in trs if any(_has_locked_normals(sh) for sh in cmds.listRelatives(
            t, shapes=True, fullPath=True, noIntermediate=True, type="mesh") or [])]
    if "lights" in enabled:
        shapes = (cmds.ls(lights=True, long=True) or []) + (cmds.ls(type=list(LIGHT_TYPES), long=True) or [])
        tr = sorted({(cmds.listRelatives(s, parent=True, fullPath=True) or [s])[0] for s in shapes})
        res["lights"] = [t for t in tr if under is None or t in under]
    if "cameras" in enabled:
        cams = [c for c in cmds.ls(type="camera", long=True) or []
                if not cmds.camera(c, query=True, startupCamera=True)]
        tr = sorted({(cmds.listRelatives(c, parent=True, fullPath=True) or [c])[0] for c in cams})
        res["cameras"] = [t for t in tr if under is None or t in under]
    if "render_layers" in enabled:
        res["render_layers"] = [n for n in cmds.ls(type="renderSetupLayer") or [] if not is_referenced(n)]
    return res


def _orphan_intermediates(t):
    import maya.cmds as cmds
    out = []
    for sh in cmds.listRelatives(t, shapes=True, fullPath=True) or []:
        if cmds.getAttr(sh + ".intermediateObject") and not cmds.listConnections(
                sh, source=False, destination=True):
            out.append(sh)
    return out


def _has_locked_normals(shape):
    import maya.api.OpenMaya as om
    try:
        sl = om.MSelectionList()
        sl.add(shape)
        fn = om.MFnMesh(sl.getDagPath(0))
        return any(fn.isNormalLocked(i) for i in range(fn.numNormals))
    except RuntimeError:
        return False


def _mesh_checks(shape, enabled, res):
    """Une seule passe faces / arêtes / sommets / UV pour toutes les vérifications actives."""
    import maya.api.OpenMaya as om
    sl = om.MSelectionList()
    sl.add(shape)
    dag = sl.getDagPath(0)

    def add(cid, idx):
        res.setdefault(cid, {}).setdefault(shape, []).append(idx)

    if enabled & set(FACE_CHECKS):
        it = om.MItMeshPolygon(dag)
        while not it.isDone():
            i = it.index()
            n = it.polygonVertexCount()
            if "triangles" in enabled and n == 3:
                add("triangles", i)
            if "ngons" in enabled and n > 4:
                add("ngons", i)
            if "lamina" in enabled and it.isLamina():
                add("lamina", i)
            if "zero_area" in enabled and it.getArea() <= EPS:
                add("zero_area", i)
            if "non_starlike" in enabled and not it.isStarlike():
                add("non_starlike", i)
            has_uv = it.hasUVs()
            if "missing_uvs" in enabled and not has_uv:
                add("missing_uvs", i)
            if "cross_border" in enabled and has_uv:
                try:
                    us, vs = it.getUVs()
                    if crosses_tile(list(us), list(vs)):
                        add("cross_border", i)
                except RuntimeError:
                    pass
            it.next()
    if enabled & set(EDGE_CHECKS):
        it = om.MItMeshEdge(dag)
        while not it.isDone():
            i = it.index()
            nf = it.numConnectedFaces()
            if "open_edges" in enabled and nf < 2:
                add("open_edges", i)
            if "non_manifold" in enabled and nf > 2:
                add("non_manifold", i)
            if "zero_length" in enabled and it.length() <= EPS:
                add("zero_length", i)
            if "hard_edges" in enabled and nf == 2 and not it.isSmooth:
                add("hard_edges", i)
            it.next()
    if "poles" in enabled:
        it = om.MItMeshVertex(dag)
        while not it.isDone():
            if it.numConnectedEdges() > 5:
                add("poles", it.index())
            it.next()
    if "uv_range" in enabled or "on_border" in enabled:
        us, vs = om.MFnMesh(dag).getUVs()
        for i in range(len(us)):
            if "uv_range" in enabled and out_of_range(us[i], vs[i]):
                add("uv_range", i)
            if "on_border" in enabled and on_border(us[i], vs[i]):
                add("on_border", i)
    if "uv_overlap" in enabled:
        import maya.cmds as cmds
        try:
            over = cmds.polyUVOverlap(shape + ".f[*]", overlappingComponents=True) or []
        except RuntimeError:
            over = []
        for comp in cmds.ls(over, flatten=True) or []:
            m = re.search(r"\.f\[(\d+)\]$", comp)
            if m:
                add("uv_overlap", int(m.group(1)))


def run(profile=None, roots=None):
    """Lance les contrôles du profil. Retourne (results, profile, cibles).

    results = {id: [transforms]} (contrôles d'objets) ou {id: {shape: [indices]}}.
    """
    import maya.cmds as cmds
    profile = resolve_profile(profile if profile is not None else PROFILES[DEFAULT_PROFILE])
    trs = targets(roots)
    enabled = set(profile)
    results = _node_checks(trs, enabled)
    results.update(_scene_checks(trs, enabled))
    for t in trs:
        for sh in cmds.listRelatives(t, shapes=True, fullPath=True, noIntermediate=True, type="mesh") or []:
            _mesh_checks(sh, enabled, results)
    results = {k: v for k, v in results.items() if k in enabled}
    return results, profile, trs


def components(cid, result):
    """Chaînes Maya sélectionnables pour le résultat d'un contrôle."""
    c = BY_ID[cid]
    if c.kind == "nodes":
        return list(result or [])
    key = {"face": "f", "edge": "e", "vtx": "vtx", "map": "map"}[c.kind]
    out = []
    for shape, ids in (result or {}).items():
        out += ["%s.%s[%s]" % (shape, key, r) for r in ranges(ids)]
    return out


def select_result(cid, result):
    import maya.cmds as cmds
    comps = components(cid, result)
    if not comps:
        cmds.select(clear=True)
        return 0
    cmds.select(comps, replace=True)
    kind = BY_ID[cid].kind
    if kind != "nodes":
        try:   # passe le viewport dans le bon mode de composant
            import maya.mel as mel
            mel.eval({"face": "PolySelectConvert 1; selectMode -component; selectType -facet 1;",
                      "edge": "selectMode -component; selectType -edge 1;",
                      "vtx": "selectMode -component; selectType -vertex 1;",
                      "map": "selectMode -component; selectType -polymeshUV 1;"}[kind])
        except Exception:
            pass
    return count(result)


# ------------------------------------------------------------------ réparations (un Ctrl+Z)
def _objects(result):
    import maya.cmds as cmds
    if isinstance(result, dict):
        out = []
        for sh in result:
            t = cmds.listRelatives(sh, parent=True, fullPath=True)
            if t:
                out.append(t[0])
        return out
    return [n for n in result or [] if cmds.objExists(n)]


def fix_duplicate_names(result):
    from jerem_toolbox.tools.scene import scene_doctor as sd
    return sd.fix_duplicate_names(_objects(result))


def fix_nomenclature(result):
    from jerem_toolbox.core import nomenclature
    return nomenclature.apply(nomenclature.plan(list(result or [])))


def fix_shape_names(result):
    from jerem_toolbox.tools.scene import scene_doctor as sd
    return sd.fix_shape_names(list(result or []))


def fix_history(result):
    from jerem_toolbox.tools.scene import scene_doctor as sd
    return sd.fix_history(_objects(result))


def fix_empty_groups(result):
    from jerem_toolbox.tools.scene import scene_doctor as sd
    return sd.fix_empty_groups(_objects(result))


def fix_freeze(result):
    import maya.cmds as cmds
    n = 0
    for t in _objects(result):
        try:
            cmds.makeIdentity(t, apply=True, translate=True, rotate=True, scale=True,
                              normal=False, preserveNormals=True)
            n += 1
        except RuntimeError as e:
            print("[%s] freeze %s : %s" % (TOOL, t, e))
    return n


def fix_delete_nodes(result):
    """Contraintes, expressions, lumières, caméras : supprime les noeuds listés."""
    import maya.cmds as cmds
    nodes = [n for n in result or [] if cmds.objExists(n)]
    if nodes:
        cmds.delete(nodes)
    return len(nodes)


def fix_unknown_nodes(result):
    import maya.cmds as cmds
    nodes = [n for n in result or [] if cmds.objExists(n)]
    for n in nodes:
        try:
            cmds.lockNode(n, lock=False)
        except RuntimeError:
            pass
    if nodes:
        cmds.delete(nodes)
    for plug in cmds.unknownPlugin(query=True, list=True) or []:     # plugins fantômes de la scène
        try:
            cmds.unknownPlugin(plug, remove=True)
        except RuntimeError:
            pass
    return len(nodes)


def fix_animation(result):
    import maya.cmds as cmds
    n = 0
    for t in _objects(result):
        curves = cmds.listConnections([t] + (cmds.listRelatives(t, shapes=True, fullPath=True) or []),
                                      type="animCurve", source=True, destination=False) or []
        if curves:
            cmds.delete(list(set(curves)))
            n += 1
    return n


def fix_intermediate(result):
    import maya.cmds as cmds
    shapes = [sh for t in _objects(result) for sh in _orphan_intermediates(t)]
    if shapes:
        cmds.delete(shapes)
    return len(shapes)


def fix_unhide(result):
    import maya.cmds as cmds
    objs = _objects(result)
    for t in objs:
        cmds.setAttr(t + ".visibility", 1)
    return len(objs)


def fix_unlock_normals(result):
    import maya.cmds as cmds
    n = 0
    for t in _objects(result):
        for sh in cmds.listRelatives(t, shapes=True, fullPath=True, noIntermediate=True, type="mesh") or []:
            cmds.polyNormalPerVertex(sh + ".vtx[*]", unFreezeNormal=True)
            n += 1
    return n


def safe_fixable(results):
    """Ids que « Tout corriger (sûr) » peut traiter maintenant. Pur, testé."""
    return [cid for cid in SAFE_FIXES if count(results.get(cid))]


def fix_all_safe(results):
    """Corrige tout ce qui est sûr en un seul Ctrl+Z. Retourne {id: n}."""
    from jerem_toolbox.core.maya_utils import undo_chunk
    done = {}
    with undo_chunk("modelCheckFixSafe"):
        for cid in safe_fixable(results):
            done[cid] = globals()[BY_ID[cid].fix](results[cid]) or 0
    return done


def fix_pivot_origin(result):
    import maya.cmds as cmds
    objs = _objects(result)
    for t in objs:
        cmds.xform(t, worldSpace=True, pivots=(0, 0, 0))
    return len(objs)


def fix_zero_length(result, distance=1e-4):
    import maya.cmds as cmds
    n = 0
    for shape, ids in (result or {}).items():
        verts = cmds.polyListComponentConversion(["%s.e[%s]" % (shape, r) for r in ranges(ids)],
                                                 toVertex=True) or []
        if verts:
            cmds.polyMergeVertex(verts, distance=distance, constructionHistory=False)
            n += len(ids)
    return n


def fix(cid, result):
    """Répare un contrôle (un seul Ctrl+Z). Retourne le nombre d'éléments traités."""
    from jerem_toolbox.core.maya_utils import undo_chunk
    c = BY_ID[cid]
    if not c.fix or not result:
        return 0
    with undo_chunk("modelCheckFix"):
        return globals()[c.fix](result) or 0


def report(results, profile, trs, path):
    """Rapport JSON (livraison, review) : contrôles, gravité, nombre, objets touchés."""
    import time
    import maya.cmds as cmds
    from jerem_toolbox.core import settings_io
    doc = {"format": "jerem_toolbox_model_check",
           "scene": cmds.file(query=True, sceneName=True) or "",
           "date": time.strftime("%Y-%m-%d %H:%M"),
           "objects": len(trs), "summary": summarize(results, profile), "checks": {}}
    for cid, sev in sorted(profile.items()):
        r = results.get(cid)
        doc["checks"][cid] = {"label": BY_ID[cid].label, "severity": sev, "count": count(r),
                              "objects": sorted({o.split("|")[-1] for o in _objects(r)})}
    settings_io.write_json(path, doc)
    return path


def gate(profile_name=DEFAULT_PROFILE, roots=None):
    """Pour les Enchaînements : (nb d'erreurs, message)."""
    from jerem_toolbox.core import settings_io
    prof = settings_io.load_presets("model_check", PROFILES).get(profile_name, PROFILES[DEFAULT_PROFILE])
    results, prof, trs = run(prof, roots)
    s = summarize(results, prof)
    msg = u"%d objet(s) : %d erreur(s), %d à vérifier" % (len(trs), s["error"], s["warn"])
    bad = [BY_ID[c].label for c, sev in prof.items() if sev == "error" and count(results.get(c))]
    if bad:
        msg += u" (%s)" % ", ".join(bad[:4])
    return s["error"], msg


# =========================================================================== UI
def show():
    import maya.cmds as cmds
    from jerem_toolbox import launcher
    from jerem_toolbox.core import prefs, settings_io
    from jerem_toolbox.core.qt import QtCore, QtGui, QtWidgets
    from jerem_toolbox.ui import style
    from jerem_toolbox.ui.widgets import ToolDialog, big_button, button, label, rgba, row, stat_box

    SEV_TXT = {"error": u"Erreur", "warn": u"À vérifier", "info": u"Info"}
    SEV_COL = {"error": style.C["danger"], "warn": style.C["edit"], "info": style.C["text_dim"]}

    class ModelCheck(ToolDialog):
        TOOL_ID = "model_check"
        DEFAULT_SIZE = (560, 720)

        def build(self, layout):
            """Écran pensé « où regarder » : 1 bouton, 1 verdict, seulement les problèmes (du plus
            grave au moins grave), Voir / Corriger sur chaque ligne. Réglages et rapport : menu ⋯."""
            self.results, self.trs = {}, []
            self.sel_label = label("", "faint")
            layout.addWidget(self.sel_label)
            self.profile = QtWidgets.QComboBox()
            self.profile.setToolTip(u"Quels contrôles tournent, et avec quelle gravité.")
            self._fill_profiles(prefs.get("model_check_profile", DEFAULT_PROFILE))
            self.profile.activated.connect(lambda *_: self._load_profile())
            more = button(u"⋯", None, kind="flat", tip=u"Régler les contrôles, profils, rapport.")
            more.setFixedWidth(40)
            more.setStyleSheet("QPushButton::menu-indicator{image:none;width:0px;}")
            m = QtWidgets.QMenu(more)
            m.addAction(u"Régler les contrôles (cases, gravités)...").triggered.connect(
                lambda *_: self._show_config(True))
            m.addSeparator()
            m.addAction(u"Sauver ce profil...").triggered.connect(lambda *_: self._save_profile())
            m.addAction(u"Supprimer ce profil").triggered.connect(lambda *_: self._delete_profile())
            m.addSeparator()
            m.addAction(u"Exporter le rapport (JSON)...").triggered.connect(lambda *_: self._report())
            more.setMenu(m)
            layout.addLayout(row(label(u"Profil", "dim", False), self.profile, more))
            layout.addWidget(big_button(u"VÉRIFIER", self._run,
                                        tip=u"Sélection (avec ses enfants), sinon toute la scène."))
            self.verdict = QtWidgets.QLabel()
            self.verdict.setObjectName("mcVerdict")
            self.verdict.setWordWrap(True)
            layout.addWidget(self.verdict)
            self.s_err = stat_box(u"ERREURS")
            self.s_warn = stat_box(u"À VÉRIFIER")
            self.s_ok = stat_box(u"OK")
            layout.addLayout(row(self.s_err, self.s_warn, self.s_ok))
            self.safe_btn = button(u"", self._fix_safe, kind="primary")
            self.show_ok = QtWidgets.QCheckBox(u"Afficher aussi ce qui est OK")
            self.show_ok.toggled.connect(lambda *_: self._render())
            layout.addLayout(row(self.safe_btn, None, self.show_ok))

            self.stack = QtWidgets.QStackedWidget()
            scroll = QtWidgets.QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
            host = QtWidgets.QWidget()
            host.setObjectName("jtbPage")
            self.res_layout = QtWidgets.QVBoxLayout(host)
            self.res_layout.setContentsMargins(0, 0, 4, 0)
            self.res_layout.setSpacing(6)
            scroll.setWidget(host)
            self.stack.addWidget(scroll)

            cfg = QtWidgets.QWidget()
            cv = QtWidgets.QVBoxLayout(cfg)
            cv.setContentsMargins(0, 0, 0, 0)
            cv.addLayout(row(button(u"← Résultats", lambda: self._show_config(False), kind="flat"), None))
            self.tree = QtWidgets.QTreeWidget()
            self.tree.setColumnCount(4)
            self.tree.setHeaderLabels([u"Contrôle", u"Gravité", u"Nombre", u""])
            self.tree.setRootIsDecorated(True)
            self.tree.setAlternatingRowColors(True)
            hh = self.tree.header()
            hh.setStretchLastSection(False)
            hh.setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)
            for col in (1, 2, 3):
                hh.setSectionResizeMode(col, QtWidgets.QHeaderView.ResizeToContents)
            self.tree.itemClicked.connect(self._clicked)
            self.tree.itemChanged.connect(self._toggled)
            self.tree.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
            self.tree.customContextMenuRequested.connect(self._menu)
            cv.addWidget(self.tree, 1)
            cv.addWidget(label(u"Case décochée = contrôle ignoré. Clic droit = gravité. "
                               u"Garde tes réglages : ⋯ > Sauver ce profil.", "faint"))
            self.stack.addWidget(cfg)
            layout.addWidget(self.stack, 1)
            self._build_tree()
            self._render()
            self._timer = QtCore.QTimer(self)
            self._timer.timeout.connect(self._update_sel)
            self._timer.start(800)
            self._update_sel()

        # ---------------------------------------------------------- résultats (cartes)
        def _show_config(self, on):
            self.stack.setCurrentIndex(1 if on else 0)

        def _clear_results(self):
            while self.res_layout.count():
                it = self.res_layout.takeAt(0)
                w = it.widget() if it is not None else None
                if w is not None:
                    w.setParent(None)                      # disparaît tout de suite
                    w.deleteLater()

        def _set_verdict(self, text, col):
            self.verdict.setText(text)
            self.verdict.setStyleSheet(
                "#mcVerdict{font-size:15px;font-weight:700;color:%s;background:%s;border-radius:8px;"
                "padding:10px 12px;}" % (col, rgba(col, 0.12)))

        def _render(self):
            self._clear_results()
            prof = self.current
            if not self.results:
                per = [u"%s %d" % (g, len([c for c in prof if BY_ID[c].group == g])) for g in GROUPS]
                self._set_verdict(u"Prêt : %d contrôles  ·  %s" % (len(prof), u"  ·  ".join(per)),
                                  style.C["text_dim"])
                self.res_layout.addWidget(label(
                    u"Sélectionne un asset (ou rien = toute la scène) puis VÉRIFIER. Seuls les "
                    u"problèmes s'affichent, les plus graves en haut.", "faint"))
                self.safe_btn.hide()
                self.res_layout.addStretch(1)
                return
            rank = {"error": 0, "warn": 1, "info": 2}
            bad = sorted([c for c in prof if count(self.results.get(c))],
                         key=lambda c: (rank[prof[c]], GROUPS.index(BY_ID[c].group)))
            ok = [c for c in prof if c not in bad]
            s = summarize(self.results, prof)
            self.s_err.set_value(s["error"])
            self.s_warn.set_value(s["warn"])
            self.s_ok.set_value(s["ok"])
            if s["error"]:
                self._set_verdict(u"✖  %d erreur(s) à corriger%s" % (
                    s["error"], u"  ·  %d à vérifier" % s["warn"] if s["warn"] else u""), style.C["danger"])
            elif s["warn"]:
                self._set_verdict(u"●  %d point(s) à vérifier  ·  aucune erreur" % s["warn"], style.C["edit"])
            else:
                self._set_verdict(u"✔  Modèle propre : %d contrôles OK sur %d objet(s)" % (
                    len(prof), len(self.trs)), style.C["safe"])
            for cid in bad:
                self.res_layout.addWidget(self._card(cid, prof[cid]))
            if ok and self.show_ok.isChecked():
                self.res_layout.addWidget(label(u"OK", "dim"))
                for cid in ok:
                    lb = label(u"✔  " + BY_ID[cid].label, "faint")
                    lb.setToolTip(BY_ID[cid].help)
                    self.res_layout.addWidget(lb)
            elif ok:
                self.res_layout.addWidget(label(u"✔  %d contrôle(s) OK masqué(s)." % len(ok), "faint"))
            self.res_layout.addStretch(1)
            safe = safe_fixable(self.results)
            self.safe_btn.setVisible(bool(safe))
            if safe:
                self.safe_btn.setText(u"Corriger le sûr (%d)" % len(safe))
                self.safe_btn.setToolTip(u"Un seul Ctrl+Z, rien de visible ne change :\n- " +
                                         u"\n- ".join(BY_ID[c].label for c in safe))

        def _card(self, cid, sev):
            c = BY_ID[cid]
            n = count(self.results.get(cid))
            col = SEV_COL[sev]
            f = QtWidgets.QFrame()
            f.setObjectName("mcCard")
            f.setAttribute(QtCore.Qt.WA_StyledBackground, True)
            f.setStyleSheet("#mcCard{background:%s;border:1px solid %s;border-left:3px solid %s;"
                            "border-radius:6px;}" % (rgba(col, 0.07), rgba(col, 0.25), col))
            h = QtWidgets.QHBoxLayout(f)
            h.setContentsMargins(10, 6, 6, 6)
            v = QtWidgets.QVBoxLayout()
            v.setSpacing(1)
            title = QtWidgets.QLabel(u"<b>%s</b> &nbsp;<span style='color:%s'>%d</span> &nbsp;"
                                     u"<span style='color:%s;font-size:10px'>%s · %s</span>" % (
                                         c.label, col, n, style.C["text_faint"], SEV_TXT[sev], c.group))
            title.setStyleSheet("background:transparent;")
            v.addWidget(title)
            hl = QtWidgets.QLabel(c.help)
            hl.setWordWrap(True)
            hl.setStyleSheet("color:%s;font-size:11px;background:transparent;" % style.C["text_dim"])
            v.addWidget(hl)
            h.addLayout(v, 1)
            h.addWidget(button(u"Voir", lambda i=cid: self._select(i), kind="flat",
                               tip=u"Sélectionne les objets / faces / arêtes en cause."))
            if c.fix:
                h.addWidget(button(c.fix_label, lambda i=cid: self._fix(i), kind="flat",
                                   tip=u"Répare ce contrôle (un seul Ctrl+Z)."))
            elif c.link:
                from jerem_toolbox import registry
                t = registry.get_tool(c.link)
                h.addWidget(button(u"→ " + (t.name if t else c.link), lambda i=cid, l=c.link: self._open(i, l),
                                   kind="flat", tip=u"Sélectionne les éléments et ouvre l'outil qui règle ça."))
            return f

        def _stale(self):
            if self.results:
                self.results = {}
                self._render()
                self.status(u"Réglages changés : relance VÉRIFIER.", "info")

        def _select(self, cid):
            n = select_result(cid, self.results.get(cid))
            self.status(u"%s : %d élément(s) sélectionné(s)." % (BY_ID[cid].label, n), "warn" if n else "ok")

        def _fix_safe(self):
            done = fix_all_safe(self.results)
            self._run()
            self.status(u"Corrigé (un seul Ctrl+Z) : " + u", ".join(
                u"%s %d" % (BY_ID[c].label, n) for c, n in done.items()), "ok")

        # ---------------------------------------------------------- profils
        def _all_profiles(self):
            return settings_io.load_presets("model_check", PROFILES)

        def _fill_profiles(self, current=None):
            self.profile.blockSignals(True)
            self.profile.clear()
            for name in sorted(self._all_profiles()):
                self.profile.addItem(name, name)
            self.profile.setCurrentIndex(max(0, self.profile.findData(current or DEFAULT_PROFILE)))
            self.profile.blockSignals(False)
            self.current = resolve_profile(self._all_profiles().get(self.profile.currentData(),
                                                                    PROFILES[DEFAULT_PROFILE]))

        def _load_profile(self):
            name = self.profile.currentData()
            prefs.set("model_check_profile", name)
            self.current = resolve_profile(self._all_profiles().get(name, {}))
            self.results = {}
            self._build_tree()
            self._render()
            self.status(u"Profil « %s » : %d contrôle(s)." % (name, len(self.current)), "info")

        def _save_profile(self):
            name, ok = QtWidgets.QInputDialog.getText(self, u"Sauver le profil", u"Nom du profil :",
                                                      text=self.profile.currentData() or u"")
            name = (name or u"").strip()
            if not ok or not name:
                return
            if name in PROFILES:
                name += u" (perso)"
            settings_io.save_preset("model_check", name, self.current)
            self._fill_profiles(name)
            self.status(u"Profil « %s » sauvé." % name, "ok")

        def _delete_profile(self):
            name = self.profile.currentData()
            if name and settings_io.delete_preset("model_check", name):
                self._fill_profiles()
                self._load_profile()
            else:
                self.status(u"Seuls tes profils peuvent être supprimés.", "info")

        # ---------------------------------------------------------- arbre
        def _build_tree(self):
            self.tree.blockSignals(True)
            self.tree.clear()
            self.items = {}
            for grp in GROUPS:
                top = QtWidgets.QTreeWidgetItem([grp])
                f = top.font(0)
                f.setBold(True)
                top.setFont(0, f)
                top.setFlags(QtCore.Qt.ItemIsEnabled)
                self.tree.addTopLevelItem(top)
                for c in [c for c in CHECKS if c.group == grp]:
                    it = QtWidgets.QTreeWidgetItem([c.label + (u"  (lent)" if c.slow else u""), "", "", ""])
                    it.setFlags(QtCore.Qt.ItemIsEnabled | QtCore.Qt.ItemIsUserCheckable |
                                QtCore.Qt.ItemIsSelectable)
                    it.setCheckState(0, QtCore.Qt.Checked if c.id in self.current else QtCore.Qt.Unchecked)
                    it.setToolTip(0, c.help)
                    it.setData(0, QtCore.Qt.UserRole, c.id)
                    top.addChild(it)
                    self.items[c.id] = it
                    self._paint(c.id)
                top.setExpanded(True)
            self.tree.blockSignals(False)

        def _paint(self, cid):
            it = self.items[cid]
            sev = self.current.get(cid)
            c = BY_ID[cid]
            self.tree.blockSignals(True)
            it.setText(1, SEV_TXT.get(sev, u"-"))
            it.setForeground(1, QtGui.QBrush(QtGui.QColor(SEV_COL.get(sev, style.C["text_faint"]))))
            if cid in self.results:
                n = count(self.results[cid])
                it.setText(2, u"%d" % n if n else u"✔")
                col = SEV_COL.get(sev) if n else style.C["safe"]
                it.setForeground(2, QtGui.QBrush(QtGui.QColor(col)))
            else:
                it.setText(2, u"")
            self.tree.blockSignals(False)
            old = self.tree.itemWidget(it, 3)
            if old is not None:
                self.tree.removeItemWidget(it, 3)
            n = count(self.results.get(cid))
            if n and c.fix:
                b = button(c.fix_label, lambda i=cid: self._fix(i), kind="flat",
                           tip=u"Répare ce contrôle (un seul Ctrl+Z).")
                self.tree.setItemWidget(it, 3, b)
            elif n and c.link:
                from jerem_toolbox import registry
                t = registry.get_tool(c.link)
                b = button(u"→ " + (t.name if t else c.link), lambda i=cid, l=c.link: self._open(i, l),
                           kind="flat", tip=u"Sélectionne les éléments et ouvre l'outil qui règle ça.")
                self.tree.setItemWidget(it, 3, b)

        def _toggled(self, it, col):
            cid = it.data(0, QtCore.Qt.UserRole)
            if not cid or col != 0:
                return
            if it.checkState(0) == QtCore.Qt.Checked:
                self.current.setdefault(cid, "warn")
            else:
                self.current.pop(cid, None)
            self._paint(cid)
            self._stale()

        def _menu(self, pos):
            it = self.tree.itemAt(pos)
            cid = it.data(0, QtCore.Qt.UserRole) if it else None
            if not cid:
                return
            m = QtWidgets.QMenu(self)
            for sev in SEVERITIES:
                a = m.addAction(SEV_TXT[sev])
                a.triggered.connect(lambda *_, s=sev: self._set_sev(cid, s))
            m.addSeparator()
            m.addAction(u"Désactiver").triggered.connect(lambda *_: self._set_sev(cid, None))
            from jerem_toolbox.core.qt import qexec
            qexec(m, self.tree.viewport().mapToGlobal(pos))

        def _set_sev(self, cid, sev):
            if sev:
                self.current[cid] = sev
            else:
                self.current.pop(cid, None)
            self.tree.blockSignals(True)
            self.items[cid].setCheckState(0, QtCore.Qt.Checked if sev else QtCore.Qt.Unchecked)
            self.tree.blockSignals(False)
            self._paint(cid)
            self._stale()

        # ---------------------------------------------------------- actions
        def _update_sel(self):
            try:
                n = len(cmds.ls(selection=True, objectsOnly=True) or [])
            except Exception:
                n = 0
            self.sel_label.setText(u"%d élément(s) sélectionné(s) : contrôle de leurs meshes." % n if n
                                   else u"Rien de sélectionné : contrôle de TOUTE la scène.")

        def _run(self):
            self.status(u"Vérification...", "info")
            QtWidgets.QApplication.processEvents()
            self.results, self.current, self.trs = run(self.current)
            s = summarize(self.results, self.current)
            self.s_err.set_value(s["error"])
            self.s_warn.set_value(s["warn"])
            self.s_ok.set_value(s["ok"])
            for cid in self.items:
                self._paint(cid)
            self._render()
            self._show_config(False)
            lvl = "error" if s["error"] else ("warn" if s["warn"] else "ok")
            self.status(u"%d objet(s) contrôlé(s) : %d erreur(s), %d à vérifier, %d OK." % (
                len(self.trs), s["error"], s["warn"], s["ok"]), lvl)

        def _clicked(self, it, col):
            cid = it.data(0, QtCore.Qt.UserRole)
            if cid and cid in self.results:
                self._select(cid)

        def _fix(self, cid):
            n = fix(cid, self.results.get(cid))
            self.status(u"%s : %d réparé(s). Ctrl+Z pour annuler. Relance VÉRIFIER." % (
                BY_ID[cid].label, n), "ok")
            self._run()

        def _open(self, cid, tool_id):
            select_result(cid, self.results.get(cid))
            if BY_ID[cid].kind in ("face", "edge", "vtx", "map") and tool_id in ("ngon_fixer", "assign_by_name"):
                cmds.select(_objects(self.results.get(cid)), replace=True)   # ces outils veulent l'objet
                cmds.selectMode(object=True)
            launcher.run_tool(tool_id)

        def _report(self):
            if not self.results:
                self._run()
            import os
            default = os.path.join(prefs.user_dir(), "model_check_report.json")
            path, _f = QtWidgets.QFileDialog.getSaveFileName(self, u"Rapport Model Check", default,
                                                             "JSON (*.json)")
            if path:
                report(self.results, self.current, self.trs, path)
                self.status(u"Rapport écrit : %s" % path, "ok")

        def closeEvent(self, e):
            self._timer.stop()
            super(ModelCheck, self).closeEvent(e)

    return ModelCheck.launch()
