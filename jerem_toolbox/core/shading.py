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
        if kind == "packed":
            from jerem_toolbox.core import texmaps
            layout = texmaps.packed_layout(path) or {"G": "roughness", "B": "metalness"}
            cs = colorspace.find("raw")
            try:
                if cs and cmds.attributeQuery("colorSpace", node=f, exists=True):
                    cmds.setAttr(f + ".ignoreColorSpaceFileRules", 1)
                    cmds.setAttr(f + ".colorSpace", cs, type="string")
                for ch, k in layout.items():
                    if k in used:
                        continue
                    used.add(k)
                    dst = "specularRoughness" if k == "roughness" else "metalness"
                    cmds.connectAttr("%s.outColor%s" % (f, ch), "%s.%s" % (material, dst), force=True)
                report.append(u"%s -> map packée : %s (Raw)" % (os.path.basename(path), u", ".join(
                    u"%s=%s" % (c, k) for c, k in sorted(layout.items()))))
            except RuntimeError as e:
                report.append(u"%s : %s" % (f, e))
            continue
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


def is_assigned(items, sg):
    """VÉRIFIE que les éléments sont vraiment dans le SG (Maya n'émet parfois qu'un warning
    « cannot make assignment » sans lever d'erreur : on ne se fie jamais au silence)."""
    import maya.cmds as cmds
    try:
        return bool(cmds.sets(items, isMember=sg))
    except (RuntimeError, ValueError):
        return False


def _try(items, sg):
    import maya.cmds as cmds
    try:
        cmds.sets(items, edit=True, forceElement=sg)
    except (RuntimeError, ValueError) as e:
        return False, u"%s" % e
    return is_assigned(items, sg), u"refusé sans erreur (warning « cannot make assignment »)"


def repair_sg(sg, report=None):
    """Remet un shading group en état de recevoir des objets : déverrouillé, renderable,
    rattaché au renderPartition (un SG importé / copié le perd souvent -> « cannot make assignment »)."""
    import maya.cmds as cmds
    report = report if report is not None else []
    if cmds.referenceQuery(sg, isNodeReferenced=True):
        report.append(u"%s est référencé : on ne peut pas le réparer, contournement" % sg)
        return False
    try:
        if cmds.lockNode(sg, query=True, lock=True)[0]:
            cmds.lockNode(sg, lock=False)
            report.append(u"%s : déverrouillé" % sg)
    except RuntimeError:
        pass
    parts = cmds.listConnections(sg + ".partition", source=False, destination=True) or []
    if "renderPartition" not in parts:
        try:
            cmds.partition(sg, add="renderPartition")
            report.append(u"%s : rattaché au renderPartition (il ne l'était plus)" % sg)
        except RuntimeError as e:
            report.append(u"%s : renderPartition impossible (%s)" % (sg, e))
            return False
    return True


def clone_sg(sg, report=None):
    """Nouveau shading group PROPRE branché sur les mêmes shaders (surface, displacement, volume,
    AOV Arnold) : contourne un SG cassé / référencé sans changer le rendu."""
    import maya.cmds as cmds
    from jerem_toolbox.core import nomenclature
    report = report if report is not None else []
    shaders = cmds.listConnections(sg + ".surfaceShader", source=True, destination=False, plugs=True) or []
    name = nomenclature.sg_name(shaders[0].split(".")[0]) if shaders else sg + "_fixed"
    new = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=name)
    for attr in ("surfaceShader", "displacementShader", "volumeShader", "aiSurfaceShader", "aiVolumeShader"):
        if not cmds.attributeQuery(attr, node=sg, exists=True) or \
                not cmds.attributeQuery(attr, node=new, exists=True):
            continue
        src = cmds.listConnections("%s.%s" % (sg, attr), source=True, destination=False, plugs=True) or []
        if src:
            cmds.connectAttr(src[0], "%s.%s" % (new, attr), force=True)
    report.append(u"%s refusait les objets : nouveau shading group propre %s, même shader" % (sg, new))
    return new


def rebuild_mesh(shape, report=None):
    """DERNIER RECOURS : remplace le mesh par une copie propre (même nom, parent, position,
    géométrie, UV). Retourne la nouvelle shape, ou None si impossible (instances, enfants...)."""
    import maya.cmds as cmds
    report = report if report is not None else []
    tr = (cmds.listRelatives(shape, parent=True, fullPath=True) or [None])[0]
    if not tr or len(cmds.listRelatives(shape, allParents=True) or []) > 1:
        return None                                    # instance : on ne touche pas
    if cmds.listRelatives(tr, children=True, type="transform"):
        return None                                    # a des enfants : trop risqué
    name = tr.split("|")[-1]
    parent = (cmds.listRelatives(tr, parent=True, fullPath=True) or [None])[0]
    dup = cmds.duplicate(tr, returnRootsOnly=True, name=name + "_jtbRebuild")[0]
    dup = cmds.ls(dup, long=True)[0]
    dshape = (cmds.listRelatives(dup, shapes=True, fullPath=True, noIntermediate=True) or [None])[0]
    if not dshape:
        cmds.delete(dup)
        return None
    for src, dst in zip(*[iter(cmds.listConnections(dshape, plugs=True, connections=True, source=False,
                                                    destination=True, type="shadingEngine") or [])] * 2):
        try:
            cmds.disconnectAttr(src, dst)
        except RuntimeError:
            pass
    cmds.delete(tr)
    dup = cmds.rename(dup, name)
    if parent and cmds.objExists(parent):
        cur = cmds.listRelatives(dup, parent=True, fullPath=True)
        if not cur or cur[0] != parent:
            dup = cmds.parent(dup, parent)[0]
    dup = cmds.ls(dup, long=True)[0]
    new_shape = cmds.listRelatives(dup, shapes=True, fullPath=True, noIntermediate=True)[0]
    try:
        cmds.rename(new_shape, name + "Shape")
        new_shape = cmds.listRelatives(dup, shapes=True, fullPath=True, noIntermediate=True)[0]
    except RuntimeError:
        pass
    report.append(u"%s : mesh reconstruit (copie propre, même nom / position)" % name)
    return new_shape


def force_assign(targets, sg, repair=True, report=None, rebuild=True):
    """Assigne `sg` aux cibles (objets, shapes ou faces), COÛTE QUE COÛTE, en escalade, avec
    VÉRIFICATION réelle après chaque essai :

        1. assignation normale
        2. réparation du MESH   (verrous, connexions de shading fantômes / emmêlées, lambert1)
        3. réparation du SG     (verrou, renderPartition perdu)
        4. contournement du SG  (nouveau SG propre sur le même shader)
        5. reconstruction du MESH (copie propre, même nom) - si rebuild=True

    Retourne (ok, réparés, échecs). Le rapport dit quel niveau a marché.
    À appeler dans un undo_chunk.
    """
    report = report if report is not None else []
    problem = surface_problem(sg)
    if problem:
        raise ValueError(problem)
    ok, fixed, failed = 0, 0, []
    by_shape = {}
    for t in targets:
        shape = _shape_and_comps(t)
        by_shape.setdefault(shape, []).append(t if ".f[" in t else shape)
    state = {"sg_repaired": False, "clone": None}
    for shape, items in by_shape.items():
        label = shape.split("|")[-1]
        done, why = _try(items, sg)
        if done:
            ok += 1
            continue
        first = why.strip().splitlines()[-1][:140] if why else u""
        if not repair:
            failed.append((shape, first))
            continue
        steps = []
        # 2. le mesh
        try:
            repair_shape(shape, report)
            done, why = _try(items, sg)
            steps.append(u"mesh réparé")
        except RuntimeError as e:
            why = u"%s" % e
        # 3. le shading group
        if not done and not state["sg_repaired"]:
            state["sg_repaired"] = True
            if repair_sg(sg, report):
                done, why = _try(items, sg)
                steps.append(u"shading group réparé")
        # 4. contourner le shading group
        target_sg = sg
        if not done:
            if state["clone"] is None:
                state["clone"] = clone_sg(sg, report)
            target_sg = state["clone"]
            done, why = _try(items, target_sg)
            steps.append(u"nouveau shading group %s" % target_sg)
        # 5. reconstruire le mesh
        if not done and rebuild and ".f[" not in " ".join(items):
            new_shape = rebuild_mesh(shape, report)
            if new_shape:
                done, why = _try([new_shape], target_sg)
                steps.append(u"mesh reconstruit")
        if done:
            fixed += 1
            report.append(u"%s : ASSIGNÉ après %s (Maya refusait : %s)" % (label, u" + ".join(steps), first))
        else:
            failed.append((shape, why))
            report.append(u"%s : ÉCHEC après %s - %s" % (label, u" + ".join(steps) or u"essai", why))
    return ok, fixed, failed


def assign(sel=None, repair=True, create_from_textures=True, rebuild=True):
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
            ok, fixed, failed = force_assign(targets, sg, repair, report, rebuild)
        except ValueError as e:
            return (u"Refusé : %s." % e, "error", report)
    n = ok + fixed
    msg = u"%s assigné à %d objet(s)%s%s. Ctrl+Z pour annuler." % (
        sg, n, u", dont %d réparé(s)" % fixed if fixed else u"",
        u", %d échec(s)" % len(failed) if failed else u"")
    return msg, ("error" if failed and not n else "warn" if failed or fixed else "ok"), report


# =========================================================================== diagnostic
def orphan_sgs():
    """Shading groups (non référencés) qui ne sont plus dans le renderPartition : Maya refuse
    d'y assigner quoi que ce soit (« cannot make assignment to 'X_SG' shader »)."""
    import maya.cmds as cmds
    out = []
    for sg in cmds.ls(type="shadingEngine") or []:
        if sg in DEFAULT_SGS or cmds.referenceQuery(sg, isNodeReferenced=True):
            continue
        if "renderPartition" not in (cmds.listConnections(sg + ".partition", source=False,
                                                          destination=True) or []):
            out.append(sg)
    return out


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
