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


@undoable
def bottom_pivot_to_origin():
    """Asset remis au CENTRE DU MONDE : pivot en bas au centre, puis ce pivot posé en 0,0,0."""
    sel = selected_transforms()
    if not sel:
        return
    for node in sel:
        bb = cmds.exactWorldBoundingBox(node)
        piv = ((bb[0] + bb[3]) * 0.5, bb[1], (bb[2] + bb[5]) * 0.5)
        cmds.xform(node, worldSpace=True, pivots=piv)
        cmds.move(-piv[0], -piv[1], -piv[2], node, relative=True, worldSpace=True)
    info(u"Pivot en bas + au centre du monde : %d objet(s)." % len(sel), TOOL)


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
