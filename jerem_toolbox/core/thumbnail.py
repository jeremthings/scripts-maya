# -*- coding: utf-8 -*-
"""
Vignettes : capture cadree du viewport, ou rendu Arnold d'une sphere (shaders).

    capture_node(node, path)              objet isole + cadre, playblast d'une image
    render_material_sphere(mat, path)     sphere + camera + lights exportes en .ass,
                                          rendus par 'kick' (MtoA) EN ARRIERE-PLAN :
                                          la scene et le render view ne bougent pas.
"""
from __future__ import print_function

import os
import subprocess
import tempfile

import maya.cmds as cmds

from jerem_toolbox.core.maya_utils import keep_selection


def _active_panel():
    p = cmds.getPanel(withFocus=True)
    if p and cmds.getPanel(typeOf=p) == "modelPanel":
        return p
    vis = [v for v in (cmds.getPanel(visiblePanels=True) or []) if cmds.getPanel(typeOf=v) == "modelPanel"]
    return vis[0] if vis else None


def capture_node(node, path, size=256):
    """Playblast d'une image, l'objet seul et cadre, dans une camera temporaire."""
    panel = _active_panel()
    if not panel or not cmds.objExists(node):
        return None
    cam_before = cmds.modelPanel(panel, query=True, camera=True)
    cam = None
    try:
        with keep_selection():
            cam = cmds.camera(name="JTB_thumbCam")[0]
            cmds.xform(cam, worldSpace=True, rotation=(-20, 35, 0))
            cmds.lookThru(panel, cam)
            cmds.select(node, replace=True)
            cmds.isolateSelect(panel, state=1)
            cmds.isolateSelect(panel, addSelected=True)
            cmds.viewFit(cam, fitFactor=0.85)
            out = cmds.playblast(frame=[cmds.currentTime(query=True)], format="image",
                                 compression="png", viewer=False, showOrnaments=False,
                                 percent=100, widthHeight=(size, size),
                                 completeFilename=path, forceOverwrite=True, offScreen=True)
    except RuntimeError as e:
        print("[Vignette] capture impossible : %s" % e)
        out = None
    finally:
        try:
            cmds.isolateSelect(panel, state=0)
            cmds.lookThru(panel, cam_before)
        except RuntimeError:
            pass
        if cam and cmds.objExists(cam):
            cmds.delete(cam)
    return out


def _shape(node):
    s = cmds.listRelatives(node, shapes=True, fullPath=True)
    return s[0] if s else node


def find_kick():
    exe = "kick.exe" if os.name == "nt" else "kick"
    cands = []
    try:
        plug = cmds.pluginInfo("mtoa", query=True, path=True) or ""
        if plug:
            cands.append(os.path.join(os.path.dirname(os.path.dirname(plug)), "bin", exe))
    except RuntimeError:
        pass
    for var in ("MTOA_PATH", "MAYA_MTOA_PATH", "ARNOLD_PATH"):
        if os.environ.get(var):
            cands.append(os.path.join(os.environ[var], "bin", exe))
    for c in cands:
        if os.path.isfile(c):
            return c
    return ""


def render_material_sphere(material, path, size=256, timeout=180):
    """Rendu Arnold d'une sphere avec ce materiau. Retourne le chemin ou None."""
    kick = find_kick()
    if not kick or not cmds.objExists(material):
        return None
    tmpdir = tempfile.mkdtemp(prefix="jtb_thumb_")
    ass = os.path.join(tmpdir, "thumb.ass").replace("\\", "/")
    created = []
    res = (cmds.getAttr("defaultResolution.width"), cmds.getAttr("defaultResolution.height"),
           cmds.getAttr("defaultResolution.deviceAspectRatio"))
    try:
        with keep_selection():
            sphere = cmds.polySphere(name="JTB_thumbSphere", radius=1, subdivisionsX=64,
                                     subdivisionsY=48, constructionHistory=False)[0]
            created.append(sphere)
            sgs = cmds.listConnections(material + ".outColor", type="shadingEngine") or []
            if sgs:
                sg = sgs[0]
            else:
                sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name="JTB_thumbSG")
                cmds.connectAttr(material + ".outColor", sg + ".surfaceShader", force=True)
                created.append(sg)
            cmds.sets(sphere, edit=True, forceElement=sg)
            cam, cam_shape = cmds.camera(name="JTB_thumbCam", focalLength=85)
            created.append(cam)
            cmds.xform(cam, worldSpace=True, translation=(0, 0, 7.2))
            dome = cmds.shadingNode("aiSkyDomeLight", asLight=True, name="JTB_thumbDome")
            created.append(dome)
            cmds.setAttr(_shape(dome) + ".intensity", 0.6)
            key = cmds.shadingNode("aiAreaLight", asLight=True, name="JTB_thumbKey")
            created.append(key)
            cmds.xform(key, worldSpace=True, translation=(-3, 3, 4), rotation=(-30, -35, 0),
                       scale=(2, 2, 2))
            cmds.setAttr(_shape(key) + ".exposure", 6)
            cmds.setAttr("defaultResolution.width", size)
            cmds.setAttr("defaultResolution.height", size)
            cmds.setAttr("defaultResolution.deviceAspectRatio", 1.0)
            cmds.select([sphere, cam, dome, key], replace=True)
            cmds.arnoldExportAss(filename=ass, selected=True, cam=cam_shape,
                                 lightLinks=False, shadowLinks=False)
        if not os.path.isfile(ass):
            return None
        cmd = [kick, "-i", ass, "-o", path, "-r", str(size), str(size), "-as", "4",
               "-dw", "-dp", "-v", "0"]
        subprocess.call(cmd, timeout=timeout)
        return path if os.path.isfile(path) else None
    except Exception as e:  # le rendu de vignette ne doit jamais casser l'outil appelant
        print("[Vignette] rendu Arnold impossible : %s" % e)
        return None
    finally:
        cmds.setAttr("defaultResolution.width", res[0])
        cmds.setAttr("defaultResolution.height", res[1])
        cmds.setAttr("defaultResolution.deviceAspectRatio", res[2])
        for n in created:
            if cmds.objExists(n):
                try:
                    cmds.delete(n)
                except RuntimeError:
                    pass
