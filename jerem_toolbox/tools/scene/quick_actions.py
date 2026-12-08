# -*- coding: utf-8 -*-
"""
Actions rapides en un clic (barre du haut de la Toolbox, ou shelf).

Chaque fonction : travaille sur la selection, un seul undo, message dans le
viewport. Utilisables aussi en script :
    from jerem_toolbox.tools.scene import quick_actions as qa
    qa.bottom_pivot()
"""
from __future__ import print_function

import maya.cmds as cmds
import maya.mel as mel

from jerem_toolbox.core import naming
from jerem_toolbox.core.maya_utils import (info, is_referenced, selected_transforms,
                                           short_name, undoable, warn)

TOOL = "Actions rapides"


@undoable
def delete_history():
    sel = selected_transforms()
    if not sel:
        return
    cmds.delete(sel, constructionHistory=True)
    info(u"Historique supprimé sur %d objet(s)." % len(sel), TOOL)


@undoable
def freeze_transforms():
    sel = selected_transforms()
    if not sel:
        return
    done = 0
    for node in sel:
        try:
            cmds.makeIdentity(node, apply=True, translate=True, rotate=True,
                              scale=True, normal=False, preserveNormals=True)
            done += 1
        except RuntimeError as e:
            print("[%s] freeze %s : %s" % (TOOL, short_name(node), e))
    info(u"Freeze sur %d / %d objet(s)." % (done, len(sel)), TOOL)


@undoable
def center_pivot():
    sel = selected_transforms()
    if not sel:
        return
    cmds.xform(sel, centerPivots=True)
    info(u"Pivot au centre : %d objet(s)." % len(sel), TOOL)


@undoable
def bottom_pivot():
    sel = selected_transforms()
    if not sel:
        return
    for node in sel:
        bb = cmds.exactWorldBoundingBox(node)
        cmds.xform(node, worldSpace=True,
                   pivots=((bb[0] + bb[3]) * 0.5, bb[1], (bb[2] + bb[5]) * 0.5))
    info(u"Pivot en bas : %d objet(s)." % len(sel), TOOL)


def _world_delta_to_local(node, d):
    """Déplacement monde -> déplacement dans l'espace du parent (groupe tourné / à l'échelle compris)."""
    try:
        m = cmds.getAttr(node + ".parentInverseMatrix[0]")
    except (RuntimeError, ValueError):
        return d
    if not m or len(m) != 16:
        return d
    return [d[0] * m[0 + c] + d[1] * m[4 + c] + d[2] * m[8 + c] for c in range(3)]


def origin_ok(rp, tol=1e-3):
    """Pivot monde à 0,0,0 (tolérance en unités de scène). Pur."""
    return rp is not None and max(abs(v) for v in rp) <= tol


def move_pivot_to_origin(node):
    """Pose le pivot (déjà placé) de l'OBJET en 0,0,0 en déplaçant l'objet, quoi qu'il arrive :
    translate verrouillés déverrouillés le temps du clic puis remis, 2e méthode si la 1re ne bouge rien.
    Retourne None si c'est fait, sinon la raison."""
    t_attrs = ("translate", "translateX", "translateY", "translateZ")
    locked = []
    for a in t_attrs:
        try:
            if cmds.getAttr(node + "." + a, lock=True):
                locked.append(a)
                cmds.setAttr(node + "." + a, lock=False)
        except (RuntimeError, ValueError):
            pass
    try:
        rp = cmds.xform(node, query=True, worldSpace=True, rotatePivot=True)
        cmds.xform(node, worldSpace=True, relative=True, translation=(-rp[0], -rp[1], -rp[2]))
        rp = cmds.xform(node, query=True, worldSpace=True, rotatePivot=True)
        if not origin_ok(rp):                         # 2e méthode : on écrit translate nous-mêmes
            loc = _world_delta_to_local(node, [-rp[0], -rp[1], -rp[2]])
            t = cmds.getAttr(node + ".translate")[0]
            cmds.setAttr(node + ".translate", t[0] + loc[0], t[1] + loc[1], t[2] + loc[2])
            rp = cmds.xform(node, query=True, worldSpace=True, rotatePivot=True)
        if not origin_ok(rp):
            src = cmds.listConnections(node + ".translate", node + ".tx", node + ".ty", node + ".tz",
                                       source=True, destination=False) or []
            return u"translate piloté par %s" % src[0] if src else u"pivot resté en %.2f, %.2f, %.2f" % tuple(rp)
        keyed = cmds.listConnections([node + ".tx", node + ".ty", node + ".tz", node + ".translate"],
                                     source=True, destination=False, type="animCurve") or []
        if keyed:
            return u"translate animé : il reviendra à sa place au changement d'image (supprime les clés)"
        return None
    finally:
        for a in locked:
            try:
                cmds.setAttr(node + "." + a, lock=True)
            except (RuntimeError, ValueError):
                pass


@undoable
def bottom_pivot_to_origin():
    """Asset remis au CENTRE DU MONDE : pivot en bas au centre, puis l'OBJET déplacé pour que ce pivot soit en
    0,0,0, quoi qu'il arrive (groupe parent tourné, translate verrouillés) ; vérifié, et dit sinon."""
    sel = top_level(selected_transforms())     # un enfant ET son groupe : le groupe seul (sinon déplacé 2 fois)
    if not sel:
        return
    done, refus = 0, []
    for node in sel:
        try:
            bb = cmds.exactWorldBoundingBox(node)
            cmds.xform(node, worldSpace=True, pivots=((bb[0] + bb[3]) * 0.5, bb[1], (bb[2] + bb[5]) * 0.5))
            why = move_pivot_to_origin(node)
        except (RuntimeError, ValueError) as e:
            why = u"%s" % e
        if why:
            print(u"[%s] Origine %s : %s" % (TOOL, short_name(node), why))
            refus.append(u"%s (%s)" % (short_name(node), why))
        else:
            done += 1
    if refus:
        warn(u"Origine : %d objet(s) posé(s) en 0,0,0 ; PAS fait : %s" % (
            done, u", ".join(refus[:3]) + (u"..." if len(refus) > 3 else u"")), TOOL)
    else:
        info(u"Origine : %d objet(s) déplacé(s), pivot en bas posé en 0,0,0 (vérifié)." % done, TOOL)


def top_level(nodes):
    """Garde les plus hauts (un enfant d'un autre objet de la liste est retiré). Pur, chemins longs."""
    return [n for n in nodes if not any(n != q and n.startswith(q + "|") for q in nodes)]


@undoable
def clean_import_names():
    """pasted__ / FBXASC / namespace casse / shapes : sur la selection ou toute la scene."""
    sel = cmds.ls(selection=True, long=True, type="transform") or []
    if sel:
        nodes = sel + (cmds.listRelatives(sel, allDescendents=True, fullPath=True,
                                          type="transform") or [])
    else:
        nodes = cmds.ls(type="transform", long=True) or []
    nodes = [n for n in set(nodes) if not is_referenced(n)
             and n not in ("|persp", "|top", "|front", "|side")]
    renamed = 0
    for node in sorted(nodes, key=lambda x: x.count("|"), reverse=True):
        if not cmds.objExists(node):
            continue
        old = short_name(node)
        if ":" in old:
            continue  # namespaces : laisse au Renamer
        new = naming.legalize(naming.decode_fbxasc(naming.strip_pasted(old)))
        if new != old:
            try:
                node = cmds.rename(node, new if not cmds.objExists(new) else new + "#")
                renamed += 1
            except RuntimeError:
                continue
        node = (cmds.ls(node, long=True) or [node])[0]
        shapes = cmds.listRelatives(node, shapes=True, fullPath=True, noIntermediate=True) or []
        if len(shapes) == 1:
            want = short_name(node) + "Shape"
            if short_name(shapes[0]) != want:
                try:
                    cmds.rename(shapes[0], want)
                    renamed += 1
                except RuntimeError:
                    pass
    info(u"Noms nettoyés : %d renommage(s)." % renamed, TOOL)


def toggle_isolate():
    panel = cmds.getPanel(withFocus=True)
    if not panel or cmds.getPanel(typeOf=panel) != "modelPanel":
        panels = cmds.getPanel(visiblePanels=True) or []
        panels = [p for p in panels if cmds.getPanel(typeOf=p) == "modelPanel"]
        if not panels:
            warn(u"Aucun viewport trouvé.", TOOL)
            return
        panel = panels[0]
    state = cmds.isolateSelect(panel, query=True, state=True)
    if state:
        cmds.isolateSelect(panel, state=0)
        info(u"Isolation désactivée.", TOOL, popup=False)
    else:
        mel.eval('enableIsolateSelect "%s" 1;' % panel)
        info(u"Sélection isolée.", TOOL, popup=False)


# ------------------------------------------------------------------ v0.3 : gains de temps
def snapshot(silent=False):
    """Copie de secours de la scene SANS changer le fichier courant.

    -> <dossier de la scene>/_snapshots/<scene>_snap_AAAAMMJJ_HHMMSS.ma
    Les references restent des references (fichier leger). Ideal avant un outil
    qui supprime ou fusionne des noeuds.
    """
    import os
    import time
    from jerem_toolbox.core import prefs, settings
    current = cmds.file(query=True, sceneName=True)
    if current and settings.get("snapshot_location") == "scene":
        folder = os.path.join(os.path.dirname(current), "_snapshots")
        base = os.path.splitext(os.path.basename(current))[0]
    else:
        folder = os.path.join(prefs.user_dir(), "snapshots")
        base = os.path.splitext(os.path.basename(current))[0] if current else "untitled"
    if not os.path.isdir(folder):
        os.makedirs(folder)
    path = os.path.join(folder, "%s_snap_%s.ma" % (base, time.strftime("%Y%m%d_%H%M%S")))
    path = path.replace("\\", "/")
    cmds.file(path, exportAll=True, type="mayaAscii", preserveReferences=True, force=True)
    if not silent:
        info(u"Snapshot : %s" % os.path.basename(path), TOOL)
    print("[%s] snapshot -> %s" % (TOOL, path))
    return path


def open_snapshots_folder():
    import os
    from jerem_toolbox.tools.pipeline import workflow
    current = cmds.file(query=True, sceneName=True)
    folder = os.path.join(os.path.dirname(current), "_snapshots") if current else None
    if folder and os.path.isdir(folder):
        workflow.open_path(folder)
    else:
        warn(u"Pas encore de snapshot pour cette scène.", TOOL)


@undoable
def group_smart():
    """Ctrl+G en mieux : groupe nomme d'apres la selection, pivot en bas au centre."""
    import re
    sel = selected_transforms()
    if not sel:
        return None
    names = [short_name(s).split(":")[-1] for s in sel]
    prefix = names[0]
    for n in names[1:]:
        i = 0
        while i < min(len(prefix), len(n)) and prefix[i] == n[i]:
            i += 1
        prefix = prefix[:i]
    base = re.sub(r"[_\-\s]*\d*$", "", prefix) or re.sub(r"[_\-\s]*\d*$", "", names[0]) or "group"
    from jerem_toolbox.core import nomenclature
    base = nomenclature.split_suffix(base)[0]
    grp = cmds.group(sel, name=naming.legalize(base) + (nomenclature.suffix("group") or "_grp"))
    bb = cmds.exactWorldBoundingBox(grp)
    cmds.xform(grp, worldSpace=True, pivots=((bb[0] + bb[3]) * 0.5, bb[1], (bb[2] + bb[5]) * 0.5))
    cmds.select(grp, replace=True)
    info(u"Groupe '%s' (%d objet(s)), pivot en bas." % (short_name(grp), len(sel)), TOOL)
    return grp


def combine_plan(names, parents):
    """Pur (testable hors Maya) : nom final et parent du mesh combiné.
    names = noms courts dans l'ordre de sélection ; parents = parent (chemin long ou None) de chacun.
    Le résultat garde le nom du PREMIER sélectionné et va sous son parent."""
    base = (names[0].split("|")[-1].split(":")[-1] if names else "") or "combined"
    return base, (parents[0] if parents else None)


@undoable
def smart_combine():
    """Combine en mieux (v0.14) : un seul mesh, nommé comme le premier sélectionné, rangé à sa
    place dans l'outliner, sans groupe ni transform vide, historique supprimé, pivot recentré."""
    sel = cmds.ls(selection=True, long=True, transforms=True) or []
    meshes = []
    for node in sel:
        for shp in cmds.listRelatives(node, allDescendents=True, fullPath=True, type="mesh",
                                      noIntermediate=True) or []:
            tr = cmds.listRelatives(shp, parent=True, fullPath=True)[0]
            if tr not in meshes:
                meshes.append(tr)
    if len(meshes) < 2:
        warn(u"Sélectionne au moins 2 objets mesh (ou un groupe qui en contient).", TOOL)
        return None
    if any(is_referenced(m) for m in meshes):
        warn(u"Un des objets vient d'une référence : import ou duplique-le d'abord.", TOOL)
        return None
    first = sel[0]
    from jerem_toolbox.core import settings
    keep_first = settings.get("combine_pivot") == "first"
    first_piv = cmds.xform(first, query=True, worldSpace=True, rotatePivot=True) if keep_first else None
    parent = (cmds.listRelatives(first, parent=True, fullPath=True) or [None])[0]
    name, parent = combine_plan([short_name(first)], [parent])
    # ce qui sera vidé par le combine : les transforms d'origine et leurs groupes
    olds = set(meshes) | set(sel)
    res = cmds.polyUnite(meshes, constructionHistory=True, mergeUVSets=True, centerPivot=True)[0]
    cmds.delete(res, constructionHistory=True)
    # supprime les transforms d'origine devenus vides (et les groupes vidés)
    for node in sorted(olds, key=lambda n: -n.count("|")):
        if cmds.objExists(node) and not (cmds.listRelatives(node, children=True, fullPath=True) or []):
            cmds.delete(node)
    if parent and cmds.objExists(parent):
        res = cmds.parent(res, parent)[0]
    res = cmds.rename(res, naming.legalize(name))
    if first_piv:
        cmds.xform(res, worldSpace=True, pivots=first_piv)
    else:
        cmds.xform(res, centerPivots=True)
    for shp in cmds.listRelatives(res, shapes=True, fullPath=True) or []:
        cmds.rename(shp, short_name(res) + "Shape")
    cmds.select(res, replace=True)
    info(u"%d objet(s) combinés en '%s' (historique supprimé, %s)." % (
        len(meshes), short_name(res), u"pivot du 1er gardé" if first_piv else u"pivot recentré"), TOOL)
    return res


def _clipboard(text):
    from jerem_toolbox.core.qt import QtWidgets
    QtWidgets.QApplication.clipboard().setText(text)


def copy_names():
    """Noms courts de la selection dans le presse-papier (un par ligne)."""
    sel = cmds.ls(selection=True) or []
    if not sel:
        warn(u"Rien de sélectionné.", TOOL)
        return
    _clipboard("\n".join(short_name(s) for s in sel))
    info(u"%d nom(s) copié(s) dans le presse-papier." % len(sel), TOOL)


def copy_scene_path():
    path = cmds.file(query=True, sceneName=True)
    if not path:
        warn(u"Scène jamais sauvée.", TOOL)
        return
    _clipboard(path)
    info(u"Chemin copié : %s" % path, TOOL)
