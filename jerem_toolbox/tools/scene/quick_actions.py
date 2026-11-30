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
