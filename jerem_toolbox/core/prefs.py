"""
Preferences utilisateur, stockees dans les optionVar Maya (survivent au
redemarrage, propres a chaque utilisateur / version de Maya).

    prefs.get("favorites", [])        -> valeur JSON
    prefs.set("favorites", [...])
"""
import json
import os

import maya.cmds as cmds

PREFIX = "jeremToolbox_"


def get(key, default=None):
    var = PREFIX + key
    if not cmds.optionVar(exists=var):
        return default
    raw = cmds.optionVar(query=var)
    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        return default


def set(key, value):  # noqa: A001 - API voulue simple
    cmds.optionVar(stringValue=(PREFIX + key, json.dumps(value)))


def user_dir():
    """Dossier perso de la toolbox : Documents/maya/jerem_toolbox/ (cree au besoin)."""
    base = cmds.internalVar(userAppDir=True)  # .../Documents/maya/
    path = os.path.join(base, "jerem_toolbox").replace("\\", "/")
    if not os.path.isdir(path):
        try:
            os.makedirs(path)
        except OSError:
            pass
    return path
