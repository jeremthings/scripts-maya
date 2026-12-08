# -*- coding: utf-8 -*-
"""
Scene Doctor - diagnostic et reparation de scene en un clic.

Chaque CONTROLE sait :
    - trouver les noeuds a probleme  (find)
    - les reparer                     (fix, optionnel : certains sont "rapport seulement")
    - s'il fait partie de [Tout reparer (sur)]  (auto=True)

Ajouter un controle : ecrire find_xxx / fix_xxx puis l'ajouter a CHECKS.
Les controles sont aussi appeles par la Checklist (run_check(id)).

Remplace : scene_cleanup.py, le bandeau "Bye Bye les NODES / pasted__ / OPTI",
remove_doubles.py, fix_shape_names.py.
"""
from __future__ import print_function

import os
import re

import maya.cmds as cmds

from jerem_toolbox.core import colorspace
from jerem_toolbox.core.maya_utils import (DEFAULT_CAMERAS, PROTECTED_NODES,
                                           is_referenced, short_name,
                                           undo_chunk)

# --------------------------------------------------------------------------- scope
_SCOPE = {"roots": None}   # None = scene entiere, sinon liste de transforms


def _in_scope(node):
    roots = _SCOPE["roots"]
    if not roots:
        return True
    long = (cmds.ls(node, long=True) or [node])[0]
    return any(long == r or long.startswith(r + "|") for r in roots)


def set_scope(roots):
    """Limite les contrôles d'objets à ces racines (et leurs enfants) ; None ou [] = toute la scène."""
    _SCOPE["roots"] = [r for r in (roots or []) if r] or None
    return _SCOPE["roots"]


def scope_from_selection():
    """La sélection devient la portée (transforms ; une shape compte pour son parent). Rien = toute la scène."""
    roots = []
    for n in cmds.ls(selection=True, long=True, objectsOnly=True) or []:
        if cmds.nodeType(n) != "transform":
            n = (cmds.listRelatives(n, parent=True, fullPath=True) or [None])[0]
        if n and n not in roots:
            roots.append(n)
    return set_scope(roots)


def scope_text():
    roots = _SCOPE["roots"]
    if not roots:
        return u"toute la scène"
    return u"sélection : %s" % (short_name(roots[0]) if len(roots) == 1 else u"%d racines" % len(roots))


def _files():
    """File nodes visés : tous, ou ceux des shaders branchés à la portée."""
    files = cmds.ls(type="file") or []
    roots = _SCOPE["roots"]
    if not roots or not files:
        return files
    shapes = cmds.listRelatives(roots, allDescendents=True, fullPath=True, shapes=True) or []
    sgs = list(set(cmds.listConnections(shapes, type="shadingEngine") or [])) if shapes else []
    if not sgs:
        return []
    srcs = []
    for sg in sgs:
        srcs += cmds.listConnections([sg + ".surfaceShader", sg + ".displacementShader", sg + ".volumeShader"],
                                     source=True, destination=False) or []
    keep = set(cmds.ls(cmds.listHistory(srcs) or [], type="file") or []) if srcs else set()
    return [f for f in files if f in keep]


def _dag(type_name, **kw):
    nodes = cmds.ls(type=type_name, long=True, **kw) or []
    return [n for n in nodes if _in_scope(n)]


def _not_ref(nodes):
    return [n for n in nodes if not is_referenced(n)]


# --------------------------------------------------------------------------- checks
def find_unknown_nodes():
    return _not_ref(cmds.ls(type=("unknown", "unknownDag", "unknownTransform")) or [])


def fix_unknown_nodes(nodes):
    n = 0
    for node in nodes:
        if cmds.objExists(node):
            try:
                cmds.lockNode(node, lock=False)
                cmds.delete(node)
                n += 1
            except RuntimeError:
                pass
    return n


def find_unknown_plugins():
    return cmds.unknownPlugin(query=True, list=True) or []


def fix_unknown_plugins(plugins):
    n = 0
    for p in plugins:
        try:
            cmds.unknownPlugin(p, remove=True)
            n += 1
        except RuntimeError:
            pass
    return n


SUSPECT_SCRIPT_RE = re.compile(r"(vaccine|breed_gene|uifiguration|phage|leukocyte|"
                               r"MayaMelUIConfigurationFile)", re.IGNORECASE)


def find_suspect_scripts():
    out = []
    for sn in cmds.ls(type="script") or []:
        before = cmds.getAttr(sn + ".before") or ""
        after = cmds.getAttr(sn + ".after") or ""
        if SUSPECT_SCRIPT_RE.search(sn) or SUSPECT_SCRIPT_RE.search(before + after):
            out.append(sn)
    return out


def fix_suspect_scripts(nodes):
    n = 0
    for sn in nodes:
        try:
            cmds.lockNode(sn, lock=False)
            cmds.delete(sn)
            n += 1
        except RuntimeError:
            pass
    return n


def find_turtle():
    names = ("TurtleDefaultBakeLayer", "TurtleBakeLayerManager",
             "TurtleRenderOptions", "TurtleUIOptions")
    return [n for n in names if cmds.objExists(n)]


def fix_turtle(nodes):
    n = 0
    for node in nodes:
        try:
            cmds.lockNode(node, lock=False)
            cmds.delete(node)
            n += 1
        except RuntimeError:
            pass
    try:
        if cmds.pluginInfo("Turtle", query=True, loaded=True):
            cmds.unloadPlugin("Turtle", force=True)
    except RuntimeError:
        pass
    return n


def _sg_has_members(sg):
    return bool(cmds.sets(sg, query=True))


# Noeuds "annuaires" de Maya : une connexion vers eux ne veut pas dire "utilise".
BOOKKEEPING_TYPES = ("defaultShaderList", "defaultTextureList", "defaultRenderUtilityList",
                     "defaultLightList", "nodeGraphEditorInfo", "materialInfo",
                     "hyperShadePrimaryNodeEditorSavedTabsInfo", "nodeGraphEditorBookmarkInfo")
NEVER_PURGE_TYPES = ("shadingEngine", "time", "colorManagementGlobals", "renderLayer",
                     "displayLayer", "objectSet", "script", "reference")


def _real_outputs(node):
    outs = cmds.listConnections(node, source=False, destination=True) or []
    return {o for o in outs if o != node and cmds.nodeType(o) not in BOOKKEEPING_TYPES}


def exclusive_network(material):
    """Le materiau + les noeuds amont qui ne servent QU'A lui (rien de partage).

    Un file node utilise aussi par un autre shader n'est jamais inclus. Les noeuds
    DAG, references, par defaut ou systeme non plus.
    """
    doomed = {material}
    upstream = [n for n in (cmds.listHistory(material, pruneDagObjects=True) or [])
                if n != material]
    changed = True
    while changed:
        changed = False
        for n in upstream:
            if n in doomed or n in PROTECTED_NODES or is_referenced(n):
                continue
            if cmds.objectType(n, isAType="dagNode") or cmds.nodeType(n) in NEVER_PURGE_TYPES:
                continue
            if cmds.lockNode(n, query=True, lock=True)[0]:
                continue
            outs = _real_outputs(n)
            if outs and outs <= doomed:
                doomed.add(n)
                changed = True
    return doomed


def find_unused_shading():
    """Shading groups sans geometrie + materiaux relies a aucun shading group."""
    out = []
    for sg in cmds.ls(type="shadingEngine") or []:
        if sg in PROTECTED_NODES or is_referenced(sg):
            continue
        if not _sg_has_members(sg):
            out.append(sg)
    for mat in cmds.ls(materials=True) or []:
        if mat in PROTECTED_NODES or is_referenced(mat):
            continue
        if not cmds.listConnections(mat, type="shadingEngine"):
            out.append(mat)
    return out


def fix_unused_shading(nodes):
    """Supprime UNIQUEMENT les noeuds listes et leur reseau amont exclusif.

    (v0.1 utilisait 'Delete Unused Nodes' de Maya, qui effacait aussi des noeuds
    utilitaires gardes expres : retire en v0.2.)
    """
    deleted = 0
    materials = set()
    for node in nodes:
        if not cmds.objExists(node):
            continue
        if cmds.nodeType(node) == "shadingEngine":
            for plug in ("surfaceShader", "volumeShader", "displacementShader",
                         "aiSurfaceShader", "aiVolumeShader"):
                if cmds.attributeQuery(plug, node=node, exists=True):
                    materials.update(cmds.listConnections(node + "." + plug,
                                                          source=True, destination=False) or [])
            try:
                cmds.delete(node)
                deleted += 1
            except RuntimeError:
                pass
        else:
            materials.add(node)
    for mat in materials:
        if not cmds.objExists(mat) or mat in PROTECTED_NODES or is_referenced(mat):
            continue
        if cmds.listConnections(mat, type="shadingEngine"):
            continue  # encore utilise par un autre SG
        doomed = [n for n in exclusive_network(mat) if cmds.objExists(n)]
        try:
            cmds.delete(doomed)
            deleted += len(doomed)
        except RuntimeError as e:
            print("[Scene Doctor] purge %s : %s" % (mat, e))
    return deleted


def find_empty_groups():
    out = []
    for t in _dag("transform"):
        if t in DEFAULT_CAMERAS or is_referenced(t):
            continue
        if cmds.nodeType(t) != "transform":
            continue  # joints, contraintes...
        if cmds.listRelatives(t, children=True):
            continue
        if cmds.listConnections(t, source=True, destination=False, type="constraint"):
            continue
        out.append(t)
    return out


def fix_empty_groups(nodes):
    """Plusieurs passes : supprimer un groupe vide peut en vider un autre."""
    n = 0
    todo = list(nodes)
    for _ in range(10):
        todo = [x for x in todo if cmds.objExists(x)]
        if not todo:
            break
        parents = set()
        for t in todo:
            p = cmds.listRelatives(t, parent=True, fullPath=True)
            try:
                cmds.delete(t)
                n += 1
                if p:
                    parents.add(p[0])
            except RuntimeError:
                pass
        todo = [p for p in parents if cmds.objExists(p)
                and not cmds.listRelatives(p, children=True)
                and cmds.nodeType(p) == "transform" and not is_referenced(p)]
    return n


def find_empty_namespaces():
    out = []
    cur = cmds.namespaceInfo(currentNamespace=True) or ":"
    cmds.namespace(setNamespace=":")
    try:
        nss = cmds.namespaceInfo(listOnlyNamespaces=True, recurse=True) or []
        for ns in sorted(set(nss) - {"UI", "shared"}, key=len, reverse=True):
            if not cmds.namespaceInfo(ns, listNamespace=True):
                out.append(ns)
    finally:
        cmds.namespace(setNamespace=":" + cur.lstrip(":") if cur != ":" else ":")
    return out


def fix_empty_namespaces(nss):
    n = 0
    for ns in sorted(nss, key=len, reverse=True):
        try:
            cmds.namespace(removeNamespace=ns, mergeNamespaceWithRoot=True)
            n += 1
        except RuntimeError:
            pass
    return n


def find_empty_display_layers():
    out = []
    for layer in cmds.ls(type="displayLayer") or []:
        if layer == "defaultLayer" or is_referenced(layer):
            continue
        if not cmds.editDisplayLayerMembers(layer, query=True, fullNames=True):
            out.append(layer)
    return out


def fix_delete(nodes):
    n = 0
    for node in nodes:
        if cmds.objExists(node):
            try:
                cmds.delete(node)
                n += 1
            except RuntimeError:
                pass
    return n


def find_pasted():
    return _not_ref([n for n in cmds.ls("pasted__*", long=True) or [] if _in_scope(n)]
                    + [n for n in cmds.ls("*:pasted__*", long=True) or [] if _in_scope(n)])


def fix_pasted(nodes):
    n = 0
    # les plus profonds d'abord pour garder des chemins valides
    for node in sorted(nodes, key=lambda x: x.count("|"), reverse=True):
        if not cmds.objExists(node):
            continue
        new = re.sub(r"(pasted__)+", "", short_name(node))
        if not new or new == short_name(node):
            continue
        try:
            cmds.rename(node, new if not cmds.objExists(new) else new + "#")
            n += 1
        except RuntimeError:
            pass
    return n


def find_shape_names():
    out = []
    for shape in _dag("shape", noIntermediate=True):
        if is_referenced(shape):
            continue
        parent = cmds.listRelatives(shape, parent=True, fullPath=True)
        if not parent:
            continue
        siblings = cmds.listRelatives(parent[0], shapes=True, noIntermediate=True) or []
        if len(siblings) != 1:
            continue  # plusieurs shapes : on ne devine pas
        expected = short_name(parent[0]).split(":")[-1] + "Shape"
        if short_name(shape).split(":")[-1] != expected:
            out.append(shape)
    return out


def fix_shape_names(shapes):
    n = 0
    for shape in shapes:
        if not cmds.objExists(shape):
            continue
        parent = cmds.listRelatives(shape, parent=True, fullPath=True)[0]
        try:
            cmds.rename(shape, short_name(parent).split(":")[-1] + "Shape")
            n += 1
        except RuntimeError:
            pass
    return n


def find_duplicate_names():
    return [n for n in cmds.ls(type="transform", long=False) or []
            if "|" in n and _in_scope(n) and not is_referenced(n)]


def plan_duplicate_names(nodes):
    """[(noeud, nouveau_nom)] : simule les renommages AVANT de les faire (apercu).

    Les noms deja pris (scene + renommages precedents du plan) sont evites, donc
    l'apercu correspond exactement au resultat.
    """
    taken = {n.split("|")[-1] for n in (cmds.ls() or [])}
    plan = []
    for node in sorted(nodes, key=lambda x: x.count("|"), reverse=True):
        base = re.sub(r"_?\d+$", "", short_name(node)) or "node"
        i = 1
        while "{}_{:02d}".format(base, i) in taken:
            i += 1
        new = "{}_{:02d}".format(base, i)
        taken.add(new)
        plan.append((node, new))
    return plan


def preview_duplicate_names(nodes):
    return [u"%s  ->  %s" % (short_name(n), new) for n, new in plan_duplicate_names(nodes)]


def fix_duplicate_names(nodes):
    """Renomme <nom>_01, _02... en partant des plus profonds (meme plan que l'apercu)."""
    n = 0
    plan = plan_duplicate_names(nodes)
    uuids = [((cmds.ls(node, uuid=True) or [None])[0], new) for node, new in plan]
    for uid, new in uuids:
        node = (cmds.ls(uid, long=True) or [None])[0] if uid else None
        if not node:
            continue
        try:
            cmds.rename(node, new)
            n += 1
        except RuntimeError:
            pass
    return n


def find_history():
    out = []
    for mesh in _dag("mesh", noIntermediate=True):
        if is_referenced(mesh):
            continue
        if cmds.listConnections(mesh + ".inMesh", source=True, destination=False):
            t = cmds.listRelatives(mesh, parent=True, fullPath=True)
            if t and t[0] not in out:
                out.append(t[0])
    return out


def fix_history(nodes):
    nodes = [n for n in nodes if cmds.objExists(n)]
    if nodes:
        cmds.delete(nodes, constructionHistory=True)
    return len(nodes)


def find_orphan_intermediates():
    out = []
    for shape in cmds.ls(type="mesh", intermediateObjects=True, long=True) or []:
        if is_referenced(shape) or not _in_scope(shape):
            continue
        if not cmds.listConnections(shape, source=False, destination=True):
            out.append(shape)
    return out


def find_empty_meshes():
    out = []
    for mesh in _dag("mesh", noIntermediate=True):
        try:
            if cmds.polyEvaluate(mesh, vertex=True) == 0:
                out.append(cmds.listRelatives(mesh, parent=True, fullPath=True)[0])
        except (RuntimeError, TypeError):
            pass
    return _not_ref(out)


def find_no_shader():
    out = []
    members = cmds.sets("initialShadingGroup", query=True) or []
    for m in cmds.ls(members, long=True, objectsOnly=True) or []:
        if cmds.nodeType(m) == "mesh":
            t = cmds.listRelatives(m, parent=True, fullPath=True)
            m = t[0] if t else m
        if _in_scope(m) and m not in out:
            out.append(m)
    # meshes sans aucun SG
    for mesh in _dag("mesh", noIntermediate=True):
        if not cmds.listConnections(mesh, type="shadingEngine"):
            t = cmds.listRelatives(mesh, parent=True, fullPath=True)
            if t and t[0] not in out:
                out.append(t[0])
    return out


def find_negative_scale():
    out = []
    for mesh in _dag("mesh", noIntermediate=True):
        t = cmds.listRelatives(mesh, parent=True, fullPath=True)
        if not t:
            continue
        m = cmds.xform(t[0], query=True, matrix=True, worldSpace=True)
        det = (m[0] * (m[5] * m[10] - m[6] * m[9])
               - m[1] * (m[4] * m[10] - m[6] * m[8])
               + m[2] * (m[4] * m[9] - m[5] * m[8]))
        if det < 0 and t[0] not in out:
            out.append(t[0])
    return out


def find_hidden():
    out = []
    for t in _dag("transform"):
        if t in DEFAULT_CAMERAS or is_referenced(t):
            continue
        try:
            if not cmds.getAttr(t + ".visibility") and cmds.listRelatives(
                    t, allDescendents=True, type="mesh"):
                out.append(t)
        except (RuntimeError, ValueError):
            pass
    return out


TILE_TOKEN_RE = re.compile(r"<udim>|<uvtile>|u<u>_v<v>|<f>", re.IGNORECASE)


def _file_path_exists(path):
    """Gere les chemins a tuiles (<UDIM>, <UVTILE>...) : au moins une tuile presente."""
    if not path:
        return False
    folder, base = os.path.split(path)
    if TILE_TOKEN_RE.search(base):
        pattern = ".*".join(re.escape(p) for p in TILE_TOKEN_RE.split(base)) + "$"
        try:
            return any(re.match(pattern, f, re.IGNORECASE) for f in os.listdir(folder))
        except OSError:
            return False
    return os.path.isfile(path)


def find_missing_textures():
    out = []
    for f in _files():
        path = cmds.getAttr(f + ".fileTextureName") or ""
        try:
            resolved = cmds.workspace(expandName=path) if path and not os.path.isabs(path) else path
        except RuntimeError:
            resolved = path
        if not _file_path_exists(resolved):
            out.append(f)
    return out


def find_bad_colorspace():
    """Maps 'donnees' (roughness, normal...) en sRGB, ou maps couleur en Raw."""
    out = []
    for f in _files():
        path = cmds.getAttr(f + ".fileTextureName") or ""
        role = colorspace.guess_role(path)
        try:
            cs = cmds.getAttr(f + ".colorSpace") or ""
        except (RuntimeError, ValueError):
            continue
        if role == "data" and not colorspace.is_raw(cs):
            out.append(f)
        elif role == "color" and colorspace.is_raw(cs):
            out.append(f)
    return out


def fix_bad_colorspace(nodes):
    spaces = colorspace.available_spaces()
    raw = colorspace.find("raw", spaces)
    srgb = colorspace.find("srgb", spaces)
    n = 0
    for f in nodes:
        role = colorspace.guess_role(cmds.getAttr(f + ".fileTextureName") or "")
        target = raw if role == "data" else srgb
        if not target:
            continue
        try:
            cmds.setAttr(f + ".colorSpace", target, type="string")
            if role == "data":
                cmds.setAttr(f + ".alphaIsLuminance", 1)
            n += 1
        except RuntimeError:
            pass
    return n


def _uv_counts(mesh):
    out = {}
    for uvset in cmds.polyUVSet(mesh, query=True, allUVSets=True) or []:
        try:
            out[uvset] = cmds.polyEvaluate(mesh, uvcoord=True, uvSetName=uvset) or 0
        except (RuntimeError, TypeError):
            out[uvset] = 0
    return out


def find_ngons():
    """Meshes qui ont des faces de 5 cotes ou plus (NGon Fixer les convertit)."""
    from jerem_toolbox.tools.modeling import topo
    out = []
    for mesh in _dag("mesh", noIntermediate=True):
        try:
            has = bool(topo.ngons(mesh))
        except RuntimeError:
            has = False
        t = cmds.listRelatives(mesh, parent=True, fullPath=True)
        if has and t and t[0] not in out:
            out.append(t[0])
    return _not_ref(out)


def find_nomenclature():
    """Noeuds (transforms, shaders, SG) qui ne suivent pas Paramètres > Nomenclature."""
    from jerem_toolbox.core import nomenclature
    return [r[0] for r in nomenclature.plan(nomenclature.scene_nodes(_SCOPE["roots"]))]


def preview_nomenclature(nodes):
    from jerem_toolbox.core import nomenclature
    return [u"%s  ->  %s   (%s)" % (old, new, u", ".join(m for _c, m in probs))
            for _n, _k, old, new, probs in nomenclature.plan(nodes)]


def fix_nomenclature(nodes):
    from jerem_toolbox.core import nomenclature
    return nomenclature.apply(nomenclature.plan(nodes))


_HIER = {"missing": []}


def find_hierarchy():
    """Groupes racine hors de la hiérarchie de référence + meshes posés à la racine."""
    from jerem_toolbox.tools.scene import scene_setup
    data, res = scene_setup.verify()
    _HIER["missing"] = res["missing"]
    return res["extra_roots"] + res["root_meshes"]


def preview_hierarchy(nodes):
    lines = [u"manquant : %s" % p for p in _HIER["missing"][:20]]
    lines += [u"hors hiérarchie : %s" % short_name(n) for n in nodes]
    return lines


def find_tangled_shading():
    """Objets branchés à la fois en entier ET par face sur des shading groups (assignation emmêlée)."""
    from jerem_toolbox.core import shading
    return _not_ref([n for n in shading.tangled_shapes() if _in_scope(n)])


def fix_tangled_shading(nodes):
    from jerem_toolbox.core import shading
    return shading.fix_tangled(nodes)


def find_orphan_sgs():
    from jerem_toolbox.core import shading
    return shading.orphan_sgs()


def fix_orphan_sgs(nodes):
    from jerem_toolbox.core import shading
    return sum(1 for sg in nodes if cmds.objExists(sg) and shading.repair_sg(sg))


def find_no_uvs():
    """Meshes sans aucune UV : textures impossibles (sauf triplanaire)."""
    out = []
    for mesh in _dag("mesh", noIntermediate=True):
        counts = _uv_counts(mesh)
        if not any(counts.values()):
            t = cmds.listRelatives(mesh, parent=True, fullPath=True)
            if t and t[0] not in out:
                out.append(t[0])
    return _not_ref(out)


def find_empty_uv_sets():
    """Meshes qui ont un UV set supplementaire VIDE (souvent apres un import)."""
    out = []
    for mesh in _dag("mesh", noIntermediate=True):
        counts = _uv_counts(mesh)
        if len(counts) > 1 and any(v == 0 for v in counts.values()) and any(counts.values()):
            out.append(mesh)
    return _not_ref(out)


def fix_empty_uv_sets(meshes):
    """Supprime les UV sets vides (jamais le dernier set non vide)."""
    n = 0
    for mesh in meshes:
        if not cmds.objExists(mesh):
            continue
        counts = _uv_counts(mesh)
        current = (cmds.polyUVSet(mesh, query=True, currentUVSet=True) or [None])[0]
        if counts.get(current, 0) == 0:
            full = [s for s, c in counts.items() if c]
            if full:
                cmds.polyUVSet(mesh, currentUVSet=True, uvSet=full[0])
        for uvset, c in counts.items():
            if c == 0:
                try:
                    cmds.polyUVSet(mesh, delete=True, uvSet=uvset)
                    n += 1
                except RuntimeError:
                    pass
    return n


def find_non_tx():
    """Textures sans .tx a cote : Arnold les convertit a chaque rendu (plus lent, plus de RAM)."""
    out = []
    for f in _files():
        path = cmds.getAttr(f + ".fileTextureName") or ""
        if not path or path.lower().endswith(".tx"):
            continue
        folder, name = os.path.split(path)
        base = os.path.splitext(TILE_TOKEN_RE.sub("", name))[0].rstrip("._")
        try:
            files = os.listdir(folder)
        except OSError:
            continue
        if not any(x.lower().endswith(".tx") and x.startswith(base[:max(len(base) - 5, 1)])
                   for x in files):
            out.append(f)
    return out


def find_unloaded_refs():
    out = []
    for ref in cmds.ls(type="reference") or []:
        if ref in ("sharedReferenceNode", "_UNKNOWN_REF_NODE_"):
            continue
        try:
            if not cmds.referenceQuery(ref, isLoaded=True):
                out.append(ref)
        except RuntimeError:
            pass
    return out


# --------------------------------------------------------------------------- liste
class Check(object):
    def __init__(self, id, label, group, severity, find, fix=None, auto=False, help="",
                 preview=None, tool=None):
        self.id = id
        self.label = label
        self.group = group          # rubrique d'affichage
        self.severity = severity    # error | warn | info
        self.find = find
        self.fix = fix
        self.auto = auto            # inclus dans "Tout reparer (sur)"
        self.help = help
        self.preview = preview      # fonction(noeuds) -> lignes "avant -> apres"
        self.tool = tool            # outil de la toolbox qui regle le probleme (bouton ->)


CHECKS = [
    # --- securite / poids mort
    Check("suspect_scripts", u"Script nodes suspects (virus Maya)", u"Sécurité", "error",
          find_suspect_scripts, fix_suspect_scripts, auto=True,
          help=u"Script nodes connus des 'virus' Maya (vaccine, breed_gene, uifiguration...). "
               u"Ils se recopient de scène en scène. Toujours supprimer."),
    Check("unknown_nodes", u"Noeuds inconnus (plugins absents)", u"Poids mort", "warn",
          find_unknown_nodes, fix_unknown_nodes, auto=True,
          help=u"Noeuds créés par un plugin que tu n'as pas (ex : Redshift, V-Ray). "
               u"Ils alourdissent la scène et provoquent des warnings à l'ouverture."),
    Check("unknown_plugins", u"Plugins requis inconnus", u"Poids mort", "warn",
          find_unknown_plugins, fix_unknown_plugins, auto=True,
          help=u"La scène réclame des plugins absents à chaque ouverture."),
    Check("turtle", u"Noeuds Turtle", u"Poids mort", "warn",
          find_turtle, fix_turtle, auto=True,
          help=u"Restes du plugin Turtle : bloquent souvent l'ouverture sur d'autres postes."),
    Check("unused_shading", u"Shaders / SG inutilisés", u"Poids mort", "info",
          find_unused_shading, fix_unused_shading, auto=True,
          help=u"Matériaux sans shading group et shading groups vides. La réparation "
               u"supprime ces noeuds et uniquement les textures / utilitaires qui ne "
               u"servent qu'à eux : rien de partagé, rien de branché ailleurs."),
    Check("empty_namespaces", u"Namespaces vides", u"Poids mort", "info",
          find_empty_namespaces, fix_empty_namespaces, auto=True,
          help=u"Namespaces restés après des imports / références supprimées."),
    Check("empty_layers", u"Display layers vides", u"Poids mort", "info",
          find_empty_display_layers, fix_delete, auto=True,
          help=u"Display layers sans aucun objet."),
    Check("orphan_intermediates", u"Shapes intermédiaires orphelines", u"Poids mort", "info",
          find_orphan_intermediates, fix_delete, auto=True,
          help=u"'ShapeOrig' qui ne servent plus à rien (restes de déformations)."),
    Check("empty_meshes", u"Meshes vides (0 vertex)", u"Poids mort", "warn",
          find_empty_meshes, fix_delete, auto=True,
          help=u"Objets mesh sans géométrie."),
    Check("empty_groups", u"Groupes vides", u"Outliner", "info",
          find_empty_groups, fix_empty_groups, auto=False,
          help=u"Groupes sans enfant. Pas inclus dans 'Tout réparer' : tes groupes de "
               u"Scene Setup peuvent être vides volontairement."),
    # --- noms
    Check("pasted", u"Noms 'pasted__'", u"Noms", "warn",
          find_pasted, fix_pasted, auto=True,
          help=u"Préfixes ajoutés par le copier-coller de Maya."),
    Check("shape_names", u"Shapes mal nommées", u"Noms", "info",
          find_shape_names, fix_shape_names, auto=True,
          help=u"La shape doit s'appeler <transform>Shape. Important pour les exports "
               u"Alembic / USD et les outils qui travaillent par nom."),
    Check("duplicate_names", u"Noms en double", u"Noms", "warn",
          find_duplicate_names, fix_duplicate_names, auto=False,
          help=u"Plusieurs objets portent le même nom court : les exports et les "
               u"scripts par nom se trompent d'objet. La réparation renomme en _01, _02... "
               u"(aperçu exact des nouveaux noms ci-dessous).",
          preview=preview_duplicate_names),
    # --- geometrie
    Check("history", u"Historique de construction", u"Géométrie", "info",
          find_history, fix_history, auto=False,
          help=u"Meshes avec un historique (polyExtrude, deformers...). Pas inclus "
               u"dans 'Tout réparer' : ça supprimerait aussi les rigs / déformeurs."),
    Check("no_uvs", u"Meshes sans UV", u"Géométrie", "warn",
          find_no_uvs, None,
          help=u"Aucune UV : les textures ne pourront pas s'afficher (sauf en triplanaire). "
               u"À déplier dans le UV Editor."),
    Check("ngons", u"N-gons (faces de 5 côtés et plus)", u"Géométrie", "info",
          find_ngons, None,
          help=u"Faces à 5 côtés ou plus : smooth, subdivision Arnold et exports jeu les "
               u"supportent mal. Sélectionne les objets, ouvre NGon Fixer (catégorie Modeling)."),
    Check("nomenclature", u"Nomenclature (mes suffixes et règles)", u"Noms", "warn",
          find_nomenclature, fix_nomenclature, auto=False,
          help=u"Noms qui ne suivent pas Paramètres > Nomenclature : suffixe manquant ou variante "
               u"(_MAT au lieu de _SH, _GEO au lieu de _mesh), numéros, noms par défaut de Maya, SG "
               u"qui ne suit pas son shader. Aperçu exact des nouveaux noms ci-dessous.",
          preview=preview_nomenclature),
    Check("hierarchy", u"Hiérarchie (preset de référence)", u"Outliner", "info",
          find_hierarchy, None,
          help=u"Compare la scène à la hiérarchie de référence (Paramètres > Hiérarchie) : groupes "
               u"manquants, groupes racine hors preset, meshes posés à la racine. Scene Setup crée "
               u"les groupes manquants.", preview=preview_hierarchy),
    Check("empty_uv_sets", u"UV sets vides", u"Géométrie", "info",
          find_empty_uv_sets, fix_empty_uv_sets, auto=True,
          help=u"UV sets supplémentaires sans aucune UV (souvent après un import FBX). "
               u"Ils trompent certains exports et outils. Le set utilisé n'est jamais supprimé."),
    Check("no_shader", u"Objets sans shader (lambert1)", u"Géométrie", "warn",
          find_no_shader, None,
          help=u"Objets sur lambert1 ou sans shading group : ils sortiront gris au rendu."),
    Check("tangled_shading", u"Assignations emmêlées (Connection not made)", u"Géométrie", "warn",
          find_tangled_shading, fix_tangled_shading, auto=False,
          help=u"Objets branchés à la fois en entier ET par face sur des shading groups (après un combine, "
               u"un duplicate, un import). Cause n°1 de « Connection not made » à l'assignation. La "
               u"réparation garde le par-face. Assign+ force une assignation quoi qu'il arrive."),
    Check("orphan_sgs", u"Shading groups hors renderPartition", u"Géométrie", "warn",
          find_orphan_sgs, fix_orphan_sgs, auto=True,
          help=u"Shading groups qui ont perdu leur lien au renderPartition (souvent après un import ou "
               u"un copier-coller) : Maya refuse d'y assigner quoi que ce soit (« cannot make assignment "
               u"to 'X_SG' shader »). La réparation les rattache, sans rien changer d'autre."),
    Check("negative_scale", u"Scale négatif", u"Géométrie", "info",
          find_negative_scale, None,
          help=u"Objets miroirs (scale -1) : normales inversées possibles à l'export."),
    Check("hidden", u"Objets cachés", u"Géométrie", "info",
          find_hidden, None,
          help=u"Objets avec visibility off. À vérifier avant livraison : supprimer ou assumer."),
    # --- textures / refs
    Check("missing_textures", u"Textures introuvables", u"Textures", "error",
          find_missing_textures, None,
          help=u"File nodes dont le fichier n'existe pas sur le disque. "
               u"Ouvre le Texture & Colorspace Manager pour faire un repath."),
    Check("bad_colorspace", u"Colorspace suspect", u"Textures", "warn",
          find_bad_colorspace, fix_bad_colorspace, auto=False,
          help=u"Roughness / normal / metal en sRGB, ou basecolor en Raw (deviné d'après "
               u"le nom du fichier). La réparation met données -> Raw, couleur -> sRGB."),
    Check("non_tx", u"Textures sans .tx", u"Textures", "info",
          find_non_tx, None,
          help=u"Pas de .tx à côté de la texture : Arnold la convertit en mémoire à chaque "
               u"rendu (plus lent, plus de RAM). Ouvre le TX Converter pour les générer."),
    Check("unloaded_refs", u"Références déchargées", u"Textures", "info",
          find_unloaded_refs, None,
          help=u"Références présentes mais non chargées."),
]


# outil qui regle chaque probleme (bouton « -> » dans la fenetre)
TOOL_LINKS = {"orphan_sgs": "assign_plus", "tangled_shading": "assign_plus", "hierarchy": "scene_setup", "nomenclature": "settings", "ngons": "ngon_fixer", "missing_textures": "path_mapper", "non_tx": "tx_converter",
              "bad_colorspace": "texture_manager", "no_uvs": "uv_tools", "no_shader": "assign_plus",
              "duplicate_names": "renamer", "pasted": "renamer", "history": "model_check",
              "negative_scale": "model_check", "unloaded_refs": "path_mapper"}
for _c in CHECKS:
    _c.tool = TOOL_LINKS.get(_c.id, _c.tool)


def get_check(check_id):
    for c in CHECKS:
        if c.id == check_id:
            return c
    return None


def run_check(check_id):
    """(nombre, noeuds) - utilise par la Checklist."""
    c = get_check(check_id)
    if c is None:
        return 0, []
    nodes = c.find() or []
    return len(nodes), nodes


def fix_all_safe(report=True, roots=None):
    """Repare tous les controles 'auto' (roots : limiter a ces racines, None = scene). Retourne {id: nb repare}."""
    done = {}
    set_scope(roots)
    try:
        with undo_chunk("sceneDoctorFixAll"):
            for c in CHECKS:
                if not (c.auto and c.fix):
                    continue
                nodes = c.find() or []
                if nodes:
                    done[c.id] = c.fix(nodes)
    finally:
        set_scope(None)
    if report:
        print("[Scene Doctor] Tout reparer (sur) :")
        for k, v in done.items():
            print("   %-22s %d" % (k, v))
    return done


# --------------------------------------------------------------------------- UI
def show():
    from jerem_toolbox import launcher, registry
    from jerem_toolbox.core.qt import QtCore, QtGui, QtWidgets
    from jerem_toolbox.ui import style
    from jerem_toolbox.ui.widgets import ToolDialog, big_button, button, row

    SEV_COLOR = {"error": style.C["danger"], "warn": style.C["edit"],
                 "info": style.C["info"]}

    class SceneDoctor(ToolDialog):
        TOOL_ID = "scene_doctor"
        DEFAULT_SIZE = (620, 700)

        def build(self, layout):
            self.results = {}
            from jerem_toolbox.core import prefs
            self.scope_sel = QtWidgets.QCheckBox(
                u"Seulement la sélection et ses enfants (rien de sélectionné = toute la scène)")
            self.scope_sel.setToolTip(u"Clique un asset ou un groupe : le diagnostic et les réparations ne "
                                      u"touchent que lui (textures : celles de ses shaders). Les contrôles de "
                                      u"scène (namespaces, plugins, layers, shaders inutilisés) restent globaux.")
            self.scope_sel.setChecked(bool(prefs.get("scene_doctor_scope_sel", True)))
            self.scope_sel.toggled.connect(lambda on: (prefs.set("scene_doctor_scope_sel", bool(on)), self.scan()))
            layout.addWidget(self.scope_sel)

            self.tree = QtWidgets.QTreeWidget()
            self.tree.setHeaderLabels([u"Contrôle", u"Résultat", u"Réparation"])
            self.tree.setRootIsDecorated(True)
            self.tree.setAlternatingRowColors(True)
            self.tree.header().setStretchLastSection(False)
            self.tree.header().setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)
            self.tree.header().setSectionResizeMode(1, QtWidgets.QHeaderView.ResizeToContents)
            self.tree.header().setSectionResizeMode(2, QtWidgets.QHeaderView.ResizeToContents)
            self.tree.itemSelectionChanged.connect(self._on_select)
            layout.addWidget(self.tree, 3)

            self.detail = QtWidgets.QTextBrowser()
            self.detail.setMaximumHeight(130)
            self.detail.setStyleSheet("QTextBrowser{background:#262626;border:1px solid #4A4A4A;"
                                      "border-radius:4px;padding:6px;}")
            layout.addWidget(self.detail, 1)

            self.btn_scan = button(u"Analyser", self.scan, kind="flat",
                                   tip=u"Lance tous les contrôles (ne modifie rien).")
            self.btn_select = button(u"Sélectionner", self.select_nodes,
                                     tip=u"Sélectionne dans Maya les objets de la ligne active.")
            self.btn_fix = button(u"Réparer les cochés", self.fix_checked,
                                  tip=u"Répare uniquement les lignes cochées.")
            self.btn_fix_all = big_button(u"TOUT RÉPARER (SÛR)", self.fix_safe,
                                          tip=u"Répare tout ce qui est sans risque "
                                              u"(lignes marquées 'auto'). Un seul Ctrl+Z.")
            self.btn_tool = button(u"→ Ouvrir l'outil", self.open_tool, kind="flat",
                                   tip=u"Sélectionne les objets de la ligne et ouvre l'outil qui règle ça.")
            self.btn_tool.setEnabled(False)
            self.btn_geo = button(u"Model Check", lambda: launcher.run_tool("model_check"), kind="flat",
                                  icon="model_check",
                                  tip=u"Contrôle qualité de la GÉOMÉTRIE de la sélection (lamina, "
                                      u"non-manifold, UV...).")
            layout.addLayout(row(self.btn_scan, self.btn_select, self.btn_tool, self.btn_geo, None,
                                 self.btn_fix))
            layout.addWidget(self.btn_fix_all)
            self._populate()
            self.scan()

        def _populate(self):
            self.tree.clear()
            self.items = {}
            groups = {}
            for c in CHECKS:
                g = groups.get(c.group)
                if g is None:
                    g = QtWidgets.QTreeWidgetItem([c.group, "", ""])
                    f = g.font(0)
                    f.setBold(True)
                    g.setFont(0, f)
                    g.setFlags(QtCore.Qt.ItemIsEnabled)
                    self.tree.addTopLevelItem(g)
                    g.setExpanded(True)
                    groups[c.group] = g
                it = QtWidgets.QTreeWidgetItem([c.label, u"-",
                                                (u"auto" if c.auto else u"manuel") if c.fix
                                                else u"rapport"])
                it.setData(0, QtCore.Qt.UserRole, c.id)
                it.setToolTip(0, c.help)
                if c.fix:
                    it.setFlags(it.flags() | QtCore.Qt.ItemIsUserCheckable)
                    it.setCheckState(0, QtCore.Qt.Unchecked)
                g.addChild(it)
                self.items[c.id] = it

        def _apply_scope(self):
            if self.scope_sel.isChecked():
                scope_from_selection()
            else:
                set_scope(None)

        def scan(self):
            self._apply_scope()
            where = scope_text()
            total = 0
            QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.WaitCursor)
            try:
                for i, c in enumerate(CHECKS):
                    self.loading(i, len(CHECKS), c.label)
                    try:
                        nodes = c.find() or []
                    except Exception as e:  # un controle casse ne bloque pas les autres
                        nodes = []
                        print("[Scene Doctor] %s : %s" % (c.id, e))
                    self.results[c.id] = nodes
                    it = self.items[c.id]
                    n = len(nodes)
                    total += n if c.severity != "info" else 0
                    if n == 0:
                        it.setText(1, u"OK")
                        it.setForeground(1, QtGui.QBrush(QtGui.QColor(style.C["safe"])))
                        if c.fix:
                            it.setCheckState(0, QtCore.Qt.Unchecked)
                    else:
                        it.setText(1, u"%d" % n)
                        it.setForeground(1, QtGui.QBrush(QtGui.QColor(SEV_COLOR[c.severity])))
                        if c.fix and c.auto:
                            it.setCheckState(0, QtCore.Qt.Checked)
            finally:
                set_scope(None)      # la portée ne vit que le temps d'un clic (Checklist, Enchaînements)
                self.loading(0, 0)
                QtWidgets.QApplication.restoreOverrideCursor()
            self.status(u"Analyse terminée (%s) : %d problème(s) à regarder (hors infos)." % (where, total),
                        "ok" if total == 0 else "warn")
            self._on_select()

        def _current(self):
            it = self.tree.currentItem()
            if it is None:
                return None
            cid = it.data(0, QtCore.Qt.UserRole)
            return get_check(cid) if cid else None

        def open_tool(self):
            c = self._current()
            if c is None or not c.tool:
                return
            nodes = [n for n in self.results.get(c.id, []) if cmds.objExists(n)]
            if nodes:
                cmds.select(nodes, replace=True, noExpand=True)
            launcher.run_tool(c.tool)

        def _on_select(self):
            c = self._current()
            t = registry.get_tool(c.tool) if (c is not None and c.tool) else None
            self.btn_tool.setEnabled(t is not None)
            self.btn_tool.setText(u"→ " + t.name if t else u"→ Ouvrir l'outil")
            if c is None:
                self.detail.setHtml(u"<i>Clique un contrôle pour voir l'explication "
                                    u"et la liste des objets.</i>")
                return
            nodes = self.results.get(c.id, [])
            if c.preview and nodes:
                try:
                    lines = c.preview([n for n in nodes if cmds.objExists(n)])
                except Exception:
                    lines = [short_name(n) for n in nodes]
            else:
                lines = [short_name(n) for n in nodes]
            listing = "<br>".join(lines[:40])
            if len(nodes) > 40:
                listing += u"<br>... et %d autres" % (len(nodes) - 40)
            self.detail.setHtml(u"<b>%s</b><br>%s<br><br>%s" % (
                c.label, c.help, listing or u"<span style='color:#6CC17A'>Rien à signaler.</span>"))

        def select_nodes(self):
            c = self._current()
            if c is None:
                return
            nodes = [n for n in self.results.get(c.id, []) if cmds.objExists(n)]
            if nodes:
                cmds.select(nodes, replace=True, noExpand=True)
                self.status(u"%d noeud(s) sélectionné(s)." % len(nodes), "ok")
            else:
                cmds.select(clear=True)
                self.status(u"Rien à sélectionner pour ce contrôle.")

        def _fix(self, checks, label_txt):
            self._apply_scope()
            where = scope_text()
            fixed = 0
            try:
                with undo_chunk("sceneDoctorFix"):
                    for c in checks:
                        nodes = c.find() or []
                        if nodes and c.fix:
                            try:
                                fixed += c.fix(nodes) or 0
                            except Exception as e:
                                print("[Scene Doctor] fix %s : %s" % (c.id, e))
            finally:
                set_scope(None)
            self.scan()
            self.status(u"%s (%s) : %d correction(s). Ctrl+Z pour annuler." % (label_txt, where, fixed), "ok")

        def fix_checked(self):
            todo = [get_check(cid) for cid, it in self.items.items()
                    if it.flags() & QtCore.Qt.ItemIsUserCheckable
                    and it.checkState(0) == QtCore.Qt.Checked]
            if not todo:
                self.status(u"Coche d'abord les lignes à réparer.", "warn")
                return
            self._fix(todo, u"Réparation")

        def fix_safe(self):
            self._fix([c for c in CHECKS if c.auto and c.fix], u"Tout réparer (sûr)")

    return SceneDoctor.launch()
