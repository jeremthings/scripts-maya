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


# ------------------------------------------------------------------ rendu de la selection
def region_from_ndc(points, margin=0.04):
    """Région normalisée (haut, gauche, bas, droite) en 0-1 couvrant des points écran
    normalisés (-1..1), avec une marge, bornée à l'image."""
    if not points:
        return None
    xs = [(x + 1.0) * 0.5 for x, _y in points]
    ys = [(y + 1.0) * 0.5 for _x, y in points]
    left = max(0.0, min(xs) - margin)
    right = min(1.0, max(xs) + margin)
    bottom = max(0.0, min(ys) - margin)
    top = min(1.0, max(ys) + margin)
    if right <= left or top <= bottom:
        return None
    return top, left, bottom, right


def _camera():
    for p in [cmds.getPanel(withFocus=True)] + (cmds.getPanel(visiblePanels=True) or []):
        if p and cmds.getPanel(typeOf=p) == "modelPanel":
            return cmds.modelPanel(p, query=True, camera=True)
    return "persp"


def selection_ndc(camera=None):
    """Coins de la bounding box de la sélection projetés dans la caméra (-1..1, perspective)."""
    import maya.api.OpenMaya as om2
    camera = camera or _camera()
    sel = cmds.ls(selection=True, long=True) or []
    if not sel:
        return []
    bb = cmds.exactWorldBoundingBox(sel)
    shape = (cmds.listRelatives(camera, shapes=True, fullPath=True) or [camera])[0]
    sl = om2.MSelectionList()
    sl.add(shape)
    dag = sl.getDagPath(0)
    fn = om2.MFnCamera(dag)
    inv = dag.inclusiveMatrixInverse()
    w = cmds.getAttr("defaultResolution.width") or 1920
    h = cmds.getAttr("defaultResolution.height") or 1080
    aspect = float(w) / float(h)
    half_w = fn.horizontalFilmAperture * 25.4 * 0.5
    fl = fn.focalLength
    pts = []
    for x in (bb[0], bb[3]):
        for y in (bb[1], bb[4]):
            for z in (bb[2], bb[5]):
                p = om2.MPoint(x, y, z) * inv
                if p.z >= -1e-6:
                    continue                      # derriere la camera
                nx = (fl * p.x / -p.z) / half_w
                ny = (fl * p.y / -p.z) / (half_w / aspect)
                pts.append((nx, ny))
    return pts


def render_selection():
    """Rendu de la seule région de l'image qui contient la sélection (Render View de Maya)."""
    from jerem_toolbox.core.maya_utils import warn
    region = region_from_ndc(selection_ndc())
    if region is None:
        warn(u"Sélectionne ce qu'il faut rendre (visible dans la caméra).", "Rendu")
        return None
    mel.eval("RenderViewWindow;")
    top, left, bottom, right = region
    try:
        cmds.renderWindowEditor("renderView", edit=True, markedRegion=(top, left, bottom, right))
        mel.eval("renderWindowRenderRegion renderView;")
    except RuntimeError as e:
        warn(u"Rendu de région impossible : %s" % e, "Rendu")
        return None
    info(u"Rendu de la région de la sélection (%d %% de l'image)." % int(
        (right - left) * (top - bottom) * 100), "Rendu", popup=False)
    return region
