# -*- coding: utf-8 -*-
"""
Assignation de shaders ROBUSTE, partagée par tous les outils (Assign+, Smart Assign, Shader
Library, UDIM...). Remplace « cmds.sets(..., forceElement=sg) » qui échoue parfois avec :

    // Error: Connection not made: 'mesh2Shape.instObjGroups[0]' -> 'X_SG.dagSetMembers[3]'

Les 3 causes connues, et ce que force_assign fait pour chacune :
    1. assignations par face CORROMPUES (instObjGroups / objectGroups emmêlés après un combine,
       un duplicate, un import) -> on coupe les connexions de la shape vers TOUS les shading
       groups, on passe par lambert1, puis on assigne la cible ;
    2. noeud / attribut VERROUILLÉ -> on déverrouille la shape et ses instObjGroups ;
       noeud RÉFÉRENCÉ -> on le dit clairement (à corriger dans le fichier source) ;
    3. MAUVAISE CIBLE (SG d'un dôme / d'une light, shader qui n'est pas une surface) -> refusé
       avant d'essayer, avec une explication.

Un seul Ctrl+Z (undo_chunk) pour tout, réparations comprises.
"""
from __future__ import print_function

import os
import re

TOOL = "Assign+"
DEFAULT_SGS = ("initialShadingGroup", "initialParticleSE")


# =========================================================================== pur (testé)
def is_surface_classification(classes):
    """Vrai si une classification Maya (getClassification) décrit un shader de surface."""
    flat = ":".join(classes or []).lower()
    if "light" in flat or "environment" in flat or "volume" in flat and "surface" not in flat:
        return False
    return "shader/surface" in flat


def split_components(items):
    """{objet: [composants]} ; objet entier = liste vide. « a.f[2:4] » -> {"a": ["a.f[2:4]"]}."""
    out = {}
    for it in items:
        node, _sep, comp = it.partition(".")
        out.setdefault(node, [])
        if comp and comp.startswith("f["):
            out[node].append(it)
    return out


def material_name_from_textures(paths):
    """Nom de shader deviné à partir des textures : préfixe commun avant le type de map."""
    stems = [re.sub(r"\.[^.]+$", "", os.path.basename(p)) for p in paths if p]
    stems = [re.sub(r"[._]1\d{3}$", "", s) for s in stems]                 # tuile UDIM
    if not stems:
        return "Texture"
    pre = os.path.commonprefix(stems)
    pre = re.sub(r"[._\-]+$", "", pre)
    if len(stems) == 1 or len(pre) < 2:
        pre = re.split(r"[._\-](?=[^._\-]*$)", stems[0])[0] if len(stems) == 1 else (pre or stems[0])
    return re.sub(r"[^A-Za-z0-9_]+", "_", pre).strip("_") or "Texture"


# =========================================================================== Maya : sources
def classify_selection(sel=None):
    """Range la sélection (viewport + Hypershade) : (cibles, materiaux, sgs, textures, refusés).

    cibles   = objets / faces à texturer (meshes, nurbs) ; textures = file / aiImage.
    """
    import maya.cmds as cmds
    sel = cmds.ls(selection=True, long=True, flatten=False) if sel is None else sel
    targets, mats, sgs, texs, refused = [], [], [], [], []
    for s in sel or []:
        node = s.split(".")[0]
        if not cmds.objExists(node):
            continue
        t = cmds.nodeType(node)
        if "." in s and ".f[" in s:
            targets.append(s)
        elif t == "shadingEngine":
            sgs.append(node)
        elif t in ("file", "aiImage"):
            texs.append(node)
        elif cmds.ls(node, materials=True):
            mats.append(node)
        elif t in ("transform", "mesh", "nurbsSurface", "subdiv"):
            shapes = [node] if t != "transform" else (cmds.listRelatives(
                node, allDescendents=True, fullPath=True, type=("mesh", "nurbsSurface")) or [])
            shapes = [x for x in shapes if not cmds.getAttr(x + ".intermediateObject")]
            if shapes:
                targets.extend(shapes)
            elif t == "transform" and cmds.listRelatives(node, shapes=True):
                refused.append((node, u"pas une géométrie (light, caméra, locator...)"))
        else:
            cls = cmds.getClassification(t) or []
            if "light" in ":".join(cls).lower():
                refused.append((node, u"c'est une light / un dôme : on ne l'assigne pas à une géométrie"))
    return targets, mats, sgs, texs, refused


def surface_problem(sg):
    """Pourquoi ce SG ne peut pas aller sur une géométrie ('' = OK)."""
    import maya.cmds as cmds
    if sg in DEFAULT_SGS[1:]:
        return u"%s est le shading group des particules" % sg
    shaders = cmds.listConnections(sg + ".surfaceShader", source=True, destination=False) or []
    if not shaders:
        return u"%s n'a pas de shader de surface branché (surfaceShader vide)" % sg
    cls = cmds.getClassification(cmds.nodeType(shaders[0])) or []
    if not is_surface_classification(cls):
        return (u"%s porte « %s » (%s), qui n'est pas un shader de surface (light, dôme, "
                u"environnement ?)" % (sg, shaders[0], cmds.nodeType(shaders[0])))
    return u""


def sg_of(material, create=True):
    """Shading group d'un shader (créé au besoin, nommé selon la nomenclature)."""
    import maya.cmds as cmds
    from jerem_toolbox.core import nomenclature
    sgs = [s for s in cmds.listConnections(material + ".outColor", type="shadingEngine") or []]
    if sgs:
        return sgs[0]
    if not create:
        return None
    sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=nomenclature.sg_name(material))
    cmds.connectAttr(material + ".outColor", sg + ".surfaceShader", force=True)
    return sg


# =========================================================================== Maya : textures -> shader
SLOT_OF = {  # type de map -> (attribut aiStandardSurface, role colorspace, sortie)
    "basecolor": ("baseColor", "color", "outColor"),
    "roughness": ("specularRoughness", "data", "outAlpha"),
    "metalness": ("metalness", "data", "outAlpha"),
    "normal": ("normalCamera", "data", "outColor"),
    "emissive": ("emissionColor", "color", "outColor"),
    "opacity": ("opacity", "data", "outColor"),
}


def texture_kind(path):
    """Type de map d'une texture (basecolor, roughness...) ; inconnu -> d'après le rôle."""
    from jerem_toolbox.core import colorspace
    from jerem_toolbox.tools.shading import udim_assign
    stem = re.sub(r"\.[^.]+$", "", os.path.basename(path or ""))
    kind = udim_assign.map_type(stem)
    if kind:
        return kind
    return "roughness" if colorspace.guess_role(path) == "data" else "basecolor"


def connect_textures(material, file_nodes, report=None):
    """Branche des file nodes EXISTANTS sur un aiStandardSurface d'après leur nom (+ colorspaces).
    Nectar de Connect_textures (entonnoir)."""
    import maya.cmds as cmds
    from jerem_toolbox.core import colorspace
    report = report if report is not None else []
    used = set()
    for f in file_nodes:
        attr = "fileTextureName" if cmds.nodeType(f) == "file" else "filename"
        path = cmds.getAttr("%s.%s" % (f, attr)) or ""
        kind = texture_kind(path)
        if kind in used:
            report.append(u"%s : %s déjà branché, ignoré" % (os.path.basename(path), kind))
            continue
        used.add(kind)
        attr_in, role, out = SLOT_OF[kind]
        cs = colorspace.find(colorspace.color_role() if role == "color" else "raw")
        try:
            if cs and cmds.attributeQuery("colorSpace", node=f, exists=True):
                cmds.setAttr(f + ".ignoreColorSpaceFileRules", 1)
                cmds.setAttr(f + ".colorSpace", cs, type="string")
            if role == "data" and cmds.attributeQuery("alphaIsLuminance", node=f, exists=True):
                cmds.setAttr(f + ".alphaIsLuminance", 1)
            if kind == "normal":
                nm = cmds.shadingNode("aiNormalMap", asUtility=True, name=material + "_normalMap")
                cmds.connectAttr(f + ".outColor", nm + ".input", force=True)
                cmds.connectAttr(nm + ".outValue", material + ".normalCamera", force=True)
            else:
                src = "%s.%s" % (f, out if cmds.attributeQuery(out, node=f, exists=True) else "outColor")
                if out == "outAlpha" and not cmds.attributeQuery("outAlpha", node=f, exists=True):
                    src = f + ".outColorR"
                cmds.connectAttr(src, "%s.%s" % (material, attr_in), force=True)
                if kind == "emissive":
                    cmds.setAttr(material + ".emission", 1)
            report.append(u"%s -> %s (%s)" % (os.path.basename(path) or f, attr_in, cs or u"colorspace inchangé"))
        except RuntimeError as e:
            report.append(u"%s : %s" % (f, e))
    return report


def material_from_textures(file_nodes, report=None):
    """Nouvel aiStandardSurface (nommé selon la nomenclature) avec ces textures branchées."""
    import maya.cmds as cmds
    from jerem_toolbox.core import maya_utils, nomenclature
    if not maya_utils.ensure_arnold():
        raise RuntimeError(u"Arnold (mtoa) n'est pas chargé.")
    paths = []
    for f in file_nodes:
        attr = "fileTextureName" if cmds.nodeType(f) == "file" else "filename"
        paths.append(cmds.getAttr("%s.%s" % (f, attr)) or f)
    base = material_name_from_textures(paths)
    mat = cmds.shadingNode("aiStandardSurface", asShader=True,
                           name=base + (nomenclature.suffix("material") or "_SH"))
    connect_textures(mat, file_nodes, report)
    sg_of(mat)
    return mat


# =========================================================================== Maya : assignation forcée
def _shape_and_comps(target):
    import maya.cmds as cmds
    node = target.split(".")[0]
    if cmds.nodeType(node) == "transform":
        shapes = cmds.listRelatives(node, shapes=True, fullPath=True, noIntermediate=True) or []
        node = shapes[0] if shapes else node
    return node


def repair_shape(shape, report=None):
    """Remet une shape en état d'être assignée : déverrouille, coupe TOUTES ses connexions vers
    des shading groups (y compris fantômes / per-face emmêlées), la pose sur lambert1."""
    import maya.cmds as cmds
    report = report if report is not None else []
    if cmds.referenceQuery(shape, isNodeReferenced=True):
        raise RuntimeError(u"%s est RÉFÉRENCÉ : corrige l'assignation dans le fichier source "
                           u"(ou Reference Editor > Allow Edits)" % shape.split("|")[-1])
    try:
        if cmds.lockNode(shape, query=True, lock=True)[0]:
            cmds.lockNode(shape, lock=False)
            report.append(u"%s : noeud déverrouillé" % shape.split("|")[-1])
    except RuntimeError:
        pass
    for attr in ("instObjGroups",):
        try:
            cmds.setAttr("%s.%s" % (shape, attr), lock=False)
        except RuntimeError:
            pass
    cut = 0
    for src, dst in zip(*[iter(cmds.listConnections(shape, plugs=True, connections=True, source=False,
                                                    destination=True, type="shadingEngine") or [])] * 2):
        if ".instObjGroups" in src or ".compInstObjGroups" in src:
            try:
                cmds.disconnectAttr(src, dst)
                cut += 1
            except RuntimeError:
                pass
    if cut:
        report.append(u"%s : %d connexion(s) de shading coupée(s) (fantômes / emmêlées)" % (
            shape.split("|")[-1], cut))
    cmds.sets(shape, edit=True, forceElement="initialShadingGroup")
    return cut


def force_assign(targets, sg, repair=True, report=None):
    """Assigne `sg` aux cibles (objets, shapes ou faces), quoi qu'il arrive.

    Retourne (ok, réparés, échecs) ; report reçoit le détail lisible.
    À appeler dans un undo_chunk (assign() le fait pour l'interface).
    """
    import maya.cmds as cmds
    report = report if report is not None else []
    problem = surface_problem(sg)
    if problem:
        raise ValueError(problem)
    ok, fixed, failed = 0, 0, []
    by_shape = {}
    for t in targets:
        shape = _shape_and_comps(t)
        by_shape.setdefault(shape, []).append(t if ".f[" in t else shape)
    for shape, items in by_shape.items():
        try:
            cmds.sets(items, edit=True, forceElement=sg)
            ok += 1
            continue
        except (RuntimeError, ValueError) as e:
            first = u"%s" % e
        if not repair:
            failed.append((shape, first))
            continue
        try:
            repair_shape(shape, report)
            cmds.sets(items, edit=True, forceElement=sg)
            fixed += 1
            report.append(u"%s : réparé puis assigné (Maya refusait : %s)" % (
                shape.split("|")[-1], first.strip().splitlines()[-1][:120]))
        except (RuntimeError, ValueError) as e:
            failed.append((shape, u"%s" % e))
            report.append(u"%s : ÉCHEC - %s" % (shape.split("|")[-1], e))
    return ok, fixed, failed


def assign(sel=None, repair=True, create_from_textures=True):
    """Assign+ : la sélection (textures / shader / SG + meshes / faces) -> assignation forcée.

    Retourne (message, niveau, rapport). Un seul Ctrl+Z.
    """
    import maya.cmds as cmds
    from jerem_toolbox.core.maya_utils import undo_chunk
    targets, mats, sgs, texs, refused = classify_selection(sel)
    report = [u"%s : %s" % (n.split("|")[-1], why) for n, why in refused]
    if not targets:
        return (u"Sélectionne aussi les meshes ou les faces à texturer (viewport ou Outliner).", "warn", report)
    with undo_chunk("assignPlus"):
        if sgs:
            sg = sgs[0]
            if texs and not mats:
                mat = (cmds.listConnections(sg + ".surfaceShader", source=True, destination=False)
                       or [None])[0]
                if mat:
                    connect_textures(mat, texs, report)
        elif mats:
            if texs:
                connect_textures(mats[0], texs, report)
            sg = sg_of(mats[0])
        elif texs and create_from_textures:
            mat = material_from_textures(texs, report)
            sg = sg_of(mat)
            report.insert(0, u"Nouveau shader : %s" % mat)
        else:
            return (u"Sélectionne aussi un shader, un shading group ou des textures (Hypershade).", "warn",
                    report)
        try:
            ok, fixed, failed = force_assign(targets, sg, repair, report)
        except ValueError as e:
            return (u"Refusé : %s." % e, "error", report)
    n = ok + fixed
    msg = u"%s assigné à %d objet(s)%s%s. Ctrl+Z pour annuler." % (
        sg, n, u", dont %d réparé(s)" % fixed if fixed else u"",
        u", %d échec(s)" % len(failed) if failed else u"")
    return msg, ("error" if failed and not n else "warn" if failed or fixed else "ok"), report


# =========================================================================== diagnostic
def tangled_shapes(shapes=None):
    """Shapes dont l'assignation est emmêlée : branchées à la fois en entier ET par face, ou
    branchées vers un shading group par une connexion qui ne correspond à aucune face."""
    import maya.cmds as cmds
    shapes = shapes if shapes is not None else (cmds.ls(type="mesh", long=True, noIntermediate=True) or [])
    out = []
    for sh in shapes:
        try:
            whole = cmds.listConnections(sh + ".instObjGroups[0]", type="shadingEngine") or []
            per_face = cmds.listConnections(sh + ".instObjGroups[0].objectGroups", type="shadingEngine") or []
        except (RuntimeError, ValueError):
            continue
        if whole and per_face:
            t = cmds.listRelatives(sh, parent=True, fullPath=True)
            out.append(t[0] if t else sh)
    return out


def fix_tangled(nodes):
    """Garde les assignations PAR FACE, coupe la connexion « objet entier » en trop."""
    import maya.cmds as cmds
    n = 0
    for node in nodes:
        shape = _shape_and_comps(node)
        for src, dst in zip(*[iter(cmds.listConnections(shape + ".instObjGroups[0]", plugs=True,
                                                        connections=True, type="shadingEngine") or [])] * 2):
            if ".objectGroups" not in src:
                try:
                    cmds.disconnectAttr(src, dst)
                    n += 1
                except RuntimeError:
                    pass
    return n
