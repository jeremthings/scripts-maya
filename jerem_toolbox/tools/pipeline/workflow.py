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
# v0.18 : toutes les conventions courantes, nombre de chiffres gardé (001, 0001, 1...) :
#   shot_v003 · shot_V0012 · shot.v01 · v003_shot · shot_v003_lighting (version au milieu : la DERNIÈRE « vNNN »)
#   shot_0001 · shot.001 · shot-12 (chiffres seuls à la fin, sans v)
VERSION_V_RE = re.compile(r"(^|[._-])([vV])(\d+)(?=$|[._-])")
VERSION_NUM_RE = re.compile(r"([._-])(\d+)$")


def split_version(name):
    """'shot_v003_lgt' -> ('shot_v', 3, 3, '_lgt') ; 'shot_0001' -> ('shot_', 1, 4, '') ;
    sans version -> (name + '_v', 0, 3, ''). (préfixe, numéro, chiffres, suffixe)"""
    found = list(VERSION_V_RE.finditer(name))
    if found:
        m = found[-1]
        return name[:m.start(3)], int(m.group(3)), len(m.group(3)), name[m.end(3):]
    m = VERSION_NUM_RE.search(name)
    if m:
        return name[:m.start(2)], int(m.group(2)), len(m.group(2)), ""
    return name + "_v", 0, 3, ""


def next_version_path(path):
    folder = os.path.dirname(path)
    name, ext = os.path.splitext(os.path.basename(path))
    base, num, pad, tail = split_version(name)
    while True:
        num += 1
        candidate = os.path.join(folder, "%s%0*d%s%s" % (base, pad, num, tail, ext))
        if not os.path.exists(candidate):
            return candidate.replace("\\", "/")


def save_incremental():
    current = cmds.file(query=True, sceneName=True)
    if not current:
        warn(u"Scène jamais sauvée : choisis où l'enregistrer.", TOOL)
        cmds.SaveSceneAs()
        saved = cmds.file(query=True, sceneName=True)
        if saved:                          # enregistrée : c'est la 1re version, la recette peut continuer
            info(u"Sauvé : %s" % os.path.basename(saved), TOOL)
        return saved or None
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
    try:      # v0.18.2 : jamais d'erreur Python si l'explorateur manque (Linux sans xdg-open, réseau)
        if sys.platform.startswith("win"):
            os.startfile(os.path.normpath(folder))  # noqa
        elif sys.platform == "darwin":
            subprocess.Popen(["open", folder])
        else:
            subprocess.Popen(["xdg-open", folder])
        return True
    except (OSError, ValueError) as e:
        warn(u"Impossible d'ouvrir le dossier (%s) : %s" % (e, folder), TOOL)
        return False


def open_scene_folder():
    current = cmds.file(query=True, sceneName=True)
    folder = os.path.dirname(current) if current else cmds.workspace(query=True, rootDirectory=True)
    if not folder or not os.path.isdir(folder):
        warn(u"Dossier introuvable.", TOOL)
        return
    try:      # v0.18.2 : jamais d'erreur Python si l'explorateur manque (Linux sans xdg-open, réseau)
        if sys.platform.startswith("win"):
            os.startfile(os.path.normpath(folder))  # noqa
        elif sys.platform == "darwin":
            subprocess.Popen(["open", folder])
        else:
            subprocess.Popen(["xdg-open", folder])
        return True
    except (OSError, ValueError) as e:
        warn(u"Impossible d'ouvrir le dossier (%s) : %s" % (e, folder), TOOL)
        return False
    info(u"Dossier ouvert : %s" % folder, TOOL, popup=False)
