# -*- coding: utf-8 -*-
"""
Light Tools - reglages rapides des lights sans ouvrir chaque Attribute Editor.

    Exposure +/- en stops (Arnold aiExposure / exposure)
    Intensite x2 / /2
    Selectionner toutes les lights
    Area lights -> planes (geometrie calquee sur chaque area light)
    Light groups AOV : aiAov = nom du groupe parent (ou texte libre)

Selection vide = toutes les lights de la scene.
Remplace : exposure_batch.py, aov_lightgroups.py, AreaLightToPlane (hello1).
"""
from __future__ import print_function

import maya.cmds as cmds

from jerem_toolbox.core.maya_utils import info, short_name, undoable, warn

TOOL = "Light Tools"
LIGHT_TYPES = ("aiAreaLight", "aiSkyDomeLight", "aiPhotometricLight", "aiMeshLight",
               "areaLight", "pointLight", "spotLight", "directionalLight", "ambientLight",
               "volumeLight")


def light_shapes(selection_only=True):
    """Shapes de lights : de la selection (et ses enfants) sinon toute la scene."""
    sel = cmds.ls(selection=True, long=True) or []
    if sel and selection_only:
        shapes = cmds.listRelatives(sel, allDescendents=True, fullPath=True) or []
        shapes += [s for s in sel if cmds.objectType(s) in LIGHT_TYPES]
    else:
        shapes = cmds.ls(type=list(LIGHT_TYPES), long=True) or []
    return sorted({s for s in shapes if cmds.objectType(s) in LIGHT_TYPES})


def _exposure_attr(shape):
    for a in ("aiExposure", "exposure"):
        if cmds.attributeQuery(a, node=shape, exists=True):
            return a
    return None


@undoable
def exposure_step(stops=1.0):
    shapes = light_shapes()
    n = 0
    for s in shapes:
        a = _exposure_attr(s)
        if a:
            cmds.setAttr("%s.%s" % (s, a), cmds.getAttr("%s.%s" % (s, a)) + stops)
            n += 1
    info(u"Exposure %+g stop sur %d light(s)." % (stops, n), TOOL)


@undoable
def intensity_mult(factor=2.0):
    shapes = light_shapes()
    for s in shapes:
        if cmds.attributeQuery("intensity", node=s, exists=True):
            cmds.setAttr(s + ".intensity", cmds.getAttr(s + ".intensity") * factor)
    info(u"Intensité x%g sur %d light(s)." % (factor, len(shapes)), TOOL)


def select_all_lights():
    shapes = cmds.ls(type=list(LIGHT_TYPES), long=True) or []
    tr = sorted({cmds.listRelatives(s, parent=True, fullPath=True)[0] for s in shapes})
    cmds.select(tr, replace=True)
    info(u"%d light(s) sélectionnée(s)." % len(tr), TOOL, popup=False)


@undoable
def aov_from_parent_group():
    """aiAov de chaque light = nom court de son groupe parent (KEY_grp -> KEY)."""
    n = 0
    for s in light_shapes():
        if not cmds.attributeQuery("aiAov", node=s, exists=True):
            continue
        t = cmds.listRelatives(s, parent=True, fullPath=True)[0]
        p = cmds.listRelatives(t, parent=True, fullPath=True)
        name = short_name(p[0]) if p else short_name(t)
        for suf in ("_grp", "_GRP", "_lgt", "_LGT"):
            if name.endswith(suf):
                name = name[:-len(suf)]
        cmds.setAttr(s + ".aiAov", name, type="string")
        n += 1
    info(u"Light groups AOV réglés sur %d light(s)." % n, TOOL)


@undoable
def aov_set(name):
    if not name:
        warn(u"Donne un nom de light group.", TOOL)
        return
    n = 0
    for s in light_shapes():
        if cmds.attributeQuery("aiAov", node=s, exists=True):
            cmds.setAttr(s + ".aiAov", name, type="string")
            n += 1
    info(u"aiAov = '%s' sur %d light(s)." % (name, n), TOOL)


def area_to_planes():
    from jerem_toolbox.tools.lighting import area_to_planes as atp
    return atp.area_lights_to_planes()


def show():
    from jerem_toolbox.core.qt import QtWidgets
    from jerem_toolbox.ui.widgets import ToolDialog, button, label, row

    class LightTools(ToolDialog):
        TOOL_ID = "light_tools"
        DEFAULT_SIZE = (420, 380)

        def build(self, layout):
            layout.addWidget(label(u"Sélection vide = toutes les lights de la scène.", "faint"))
            layout.addWidget(label(u"Exposition", "section"))
            layout.addLayout(row(button(u"-1 stop", lambda: exposure_step(-1)),
                                 button(u"-1/3", lambda: exposure_step(-1.0 / 3)),
                                 button(u"+1/3", lambda: exposure_step(1.0 / 3)),
                                 button(u"+1 stop", lambda: exposure_step(1))))
            layout.addLayout(row(button(u"Intensité /2", lambda: intensity_mult(0.5)),
                                 button(u"Intensité x2", lambda: intensity_mult(2.0))))
            layout.addWidget(label(u"Light groups (AOV Arnold)", "section"))
            self.aov = QtWidgets.QLineEdit()
            self.aov.setPlaceholderText(u"ex : KEY, FILL, PRACTICALS")
            layout.addLayout(row(self.aov, button(u"Appliquer", lambda: aov_set(self.aov.text().strip()))))
            layout.addWidget(button(u"Nom du groupe parent -> light group", aov_from_parent_group,
                                    tip=u"KEY_grp/areaLight1 -> aiAov = KEY"))
            layout.addWidget(label(u"Divers", "section"))
            layout.addLayout(row(button(u"Sélectionner toutes les lights", select_all_lights),
                                 button(u"Area lights -> planes", area_to_planes,
                                        tip=u"Crée un plane calqué sur chaque area light sélectionnée "
                                            u"(pour des cartes émissives ou du blocking).")))
            layout.addStretch(1)

    return LightTools.launch()
