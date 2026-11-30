# -*- coding: utf-8 -*-
"""
Bascules du viewport en un clic (barre "VUE" de la toolbox).

Agit sur le viewport actif s'il a le focus, sinon sur TOUS les viewports visibles
(cliquer dans la toolbox enleve le focus aux vues).

    from jerem_toolbox.tools.scene import viewport
    viewport.toggle("xray")
"""
from __future__ import print_function

import maya.cmds as cmds
import maya.mel as mel

from jerem_toolbox.core.maya_utils import info

TOOL = "Vue"

# id -> (flag modelEditor, libelle)
TOGGLES = {
    "textures": ("displayTextures", u"Textures"),
    "wireframe": ("wireframeOnShaded", u"Wireframe on shaded"),
    "xray": ("xray", u"X-Ray"),
    "default_material": ("useDefaultMaterial", u"Matériau par défaut"),
    "lights": ("displayLights", u"Éclairage des lights"),
}
GEO_FLAGS = ("polymeshes", "nurbsSurfaces", "subdivSurfaces", "planes", "imagePlane",
             "gpuCacheDisplayFilter")


def panels():
    p = cmds.getPanel(withFocus=True)
    if p and cmds.getPanel(typeOf=p) == "modelPanel":
        return [p]
    return [v for v in (cmds.getPanel(visiblePanels=True) or [])
            if cmds.getPanel(typeOf=v) == "modelPanel"]


def toggle(key):
    flag, label = TOGGLES[key]
    ps = panels()
    if not ps:
        return None
    if flag == "displayLights":
        cur = cmds.modelEditor(ps[0], query=True, displayLights=True)
        new = "default" if cur == "all" else "all"
    else:
        new = not cmds.modelEditor(ps[0], query=True, **{flag: True})
    for p in ps:
        try:
            cmds.modelEditor(p, edit=True, **{flag: new})
        except RuntimeError:
            pass
    state = new if isinstance(new, bool) else (new == "all")
    info(u"%s : %s" % (label, u"ON" if state else u"OFF"), TOOL)
    return new


def toggle_textures():
    return toggle("textures")


def toggle_wireframe():
    return toggle("wireframe")


def toggle_xray():
    return toggle("xray")


def toggle_default_material():
    return toggle("default_material")


def toggle_lights():
    return toggle("lights")


def toggle_geometry_only():
    """Cache tout sauf la geometrie (locators, curves, lights, cameras, joints...), ou retablit."""
    ps = panels()
    if not ps:
        return None
    only = cmds.modelEditor(ps[0], query=True, locators=True) or \
        cmds.modelEditor(ps[0], query=True, nurbsCurves=True)
    for p in ps:
        if only:
            cmds.modelEditor(p, edit=True, allObjects=False)
            for f in GEO_FLAGS:
                try:
                    cmds.modelEditor(p, edit=True, **{f: True})
                except (RuntimeError, TypeError):
                    pass
        else:
            cmds.modelEditor(p, edit=True, allObjects=True)
    info(u"Géométrie seulement : %s" % (u"ON" if only else u"OFF"), TOOL)
    return only


def toggle_polycount():
    try:
        mel.eval("TogglePolyCount;")
    except RuntimeError:
        cur = cmds.optionVar(query="polyCountVisibility")
        cmds.optionVar(intValue=("polyCountVisibility", 0 if cur else 1))
        mel.eval("setPolyCountVisibility(%d);" % (0 if cur else 1))


def frame_all_views():
    """Cadre la selection (ou toute la scene) dans tous les viewports visibles."""
    sel = cmds.ls(selection=True) or []
    for p in [v for v in (cmds.getPanel(visiblePanels=True) or [])
              if cmds.getPanel(typeOf=v) == "modelPanel"]:
        cam = cmds.modelPanel(p, query=True, camera=True)
        try:
            if sel:
                cmds.viewFit(cam, fitFactor=0.9)
            else:
                cmds.viewFit(cam, allObjects=True, fitFactor=0.9)
        except RuntimeError:
            pass


# ------------------------------------------------------------------ mode presentation
PRESENTATION_FLAGS = ("grid", "hud", "manipulators", "selectionHiliteDisplay", "locators",
                      "cameras", "lights", "joints", "ikHandles", "deformers", "dynamics",
                      "nurbsCurves", "dimensions", "handles", "pivots", "follicles",
                      "motionTrails", "pluginShapes")
_PRES = {"on": False, "saved": {}, "viewcube": None}


def toggle_presentation():
    """Vue propre pour une review / une capture : grille, HUD, manipulateurs, locators,
    lights, cameras, curves, ViewCube caches. Un 2e clic remet tout comme avant."""
    ps = [v for v in (cmds.getPanel(visiblePanels=True) or [])
          if cmds.getPanel(typeOf=v) == "modelPanel"]
    if not _PRES["on"]:
        _PRES["saved"] = {}
        for p in ps:
            state = {}
            for f in PRESENTATION_FLAGS:
                try:
                    state[f] = cmds.modelEditor(p, query=True, **{f: True})
                    cmds.modelEditor(p, edit=True, **{f: False})
                except (RuntimeError, TypeError):
                    pass
            _PRES["saved"][p] = state
        try:
            _PRES["viewcube"] = cmds.viewManip(query=True, visible=True)
            cmds.viewManip(visible=False)
        except (RuntimeError, TypeError):
            _PRES["viewcube"] = None
        _PRES["on"] = True
        info(u"Mode présentation : ON (re-clic pour revenir)", TOOL, popup=False)
    else:
        for p, state in _PRES["saved"].items():
            if not cmds.modelPanel(p, exists=True):
                continue
            for f, val in state.items():
                try:
                    cmds.modelEditor(p, edit=True, **{f: val})
                except (RuntimeError, TypeError):
                    pass
        if _PRES["viewcube"] is not None:
            try:
                cmds.viewManip(visible=_PRES["viewcube"])
            except (RuntimeError, TypeError):
                pass
        _PRES["on"] = False
        info(u"Mode présentation : OFF", TOOL, popup=False)
    return _PRES["on"]
