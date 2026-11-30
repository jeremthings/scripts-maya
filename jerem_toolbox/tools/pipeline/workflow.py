# -*- coding: utf-8 -*-
"""
Gestes de fichier du quotidien.

    save_incremental()   scene_v003.ma -> scene_v004.ma (jamais d'ecrasement)
    open_scene_folder()  ouvre le dossier de la scene dans l'explorateur
"""
from __future__ import print_function

import os
import re
import subprocess
import sys

import maya.cmds as cmds

from jerem_toolbox.core.maya_utils import info, warn

TOOL = "Workflow"
VERSION_RE = re.compile(r"([._-]v)(\d+)$", re.IGNORECASE)


def next_version_path(path):
    folder = os.path.dirname(path)
    name, ext = os.path.splitext(os.path.basename(path))
    m = VERSION_RE.search(name)
    if m:
        base, sep, num, pad = name[:m.start()], m.group(1), int(m.group(2)), len(m.group(2))
    else:
        base, sep, num, pad = name, "_v", 0, 3
    while True:
        num += 1
        candidate = os.path.join(folder, "%s%s%0*d%s" % (base, sep, pad, num, ext))
        if not os.path.exists(candidate):
            return candidate.replace("\\", "/")


def save_incremental():
    current = cmds.file(query=True, sceneName=True)
    if not current:
        warn(u"Scène jamais sauvée : fais d'abord un Save As.", TOOL)
        cmds.SaveSceneAs()
        return None
    new = next_version_path(current)
    cmds.file(rename=new)
    ftype = "mayaBinary" if new.lower().endswith(".mb") else "mayaAscii"
    cmds.file(save=True, type=ftype)
    try:
        mel_cmd = 'addRecentFile("%s", "%s")' % (new, ftype)
        import maya.mel as mel
        mel.eval(mel_cmd)
    except Exception:
        pass
    info(u"Sauvé : %s" % os.path.basename(new), TOOL)
    return new


def open_path(folder):
    """Ouvre un dossier dans l'explorateur du systeme."""
    if sys.platform.startswith("win"):
        os.startfile(os.path.normpath(folder))  # noqa
    elif sys.platform == "darwin":
        subprocess.Popen(["open", folder])
    else:
        subprocess.Popen(["xdg-open", folder])


def open_scene_folder():
    current = cmds.file(query=True, sceneName=True)
    folder = os.path.dirname(current) if current else cmds.workspace(query=True, rootDirectory=True)
    if not folder or not os.path.isdir(folder):
        warn(u"Dossier introuvable.", TOOL)
        return
    if sys.platform.startswith("win"):
        os.startfile(os.path.normpath(folder))  # noqa
    elif sys.platform == "darwin":
        subprocess.Popen(["open", folder])
    else:
        subprocess.Popen(["xdg-open", folder])
    info(u"Dossier ouvert : %s" % folder, TOOL, popup=False)
