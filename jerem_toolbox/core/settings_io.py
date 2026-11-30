# -*- coding: utf-8 -*-
"""
Reglages en JSON : sauvegarder / transferer TOUS ses reglages de la toolbox
(favoris, recents, dossiers retenus, suffixes de textures, onglets, presets...).

    export_prefs(path)          -> nombre de reglages ecrits
    import_prefs(path, merge)   -> nombre de reglages relus
    load_presets(name, builtin) / save_preset(name, key, values)   presets nommes d'un outil

Usage artiste : nouveau poste, nouvelle version de Maya, ou partager ses reglages
avec un collegue -> Plus > Exporter mes reglages, puis Importer de l'autre cote.
"""
from __future__ import print_function

import io
import json
import os

FORMAT = "jerem_toolbox_settings"
NOT_EXPORTED = ("recents", "last_category")      # propre a un poste, sans interet a partager


# ------------------------------------------------------------------ pur (teste)
def pack(values, version=""):
    """dict de reglages -> document JSON (dict)."""
    return {"format": FORMAT, "version": version,
            "prefs": {k: v for k, v in sorted(values.items()) if k not in NOT_EXPORTED}}


def unpack(doc):
    """document JSON -> dict de reglages. ValueError si ce n'est pas un fichier de la toolbox."""
    if not isinstance(doc, dict) or doc.get("format") != FORMAT or not isinstance(doc.get("prefs"), dict):
        raise ValueError(u"Ce fichier n'est pas un export de réglages de la Jerem Toolbox.")
    return doc["prefs"]


def write_json(path, data):
    folder = os.path.dirname(path)
    if folder and not os.path.isdir(folder):
        os.makedirs(folder)
    with io.open(path, "w", encoding="utf-8") as f:
        f.write(json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True))


def read_json(path, default=None):
    if not os.path.isfile(path):
        return default
    try:
        with io.open(path, "r", encoding="utf-8") as f:
            return json.loads(f.read())
    except (IOError, OSError, ValueError):
        return default


# ------------------------------------------------------------------ Maya
def all_prefs():
    import maya.cmds as cmds
    from jerem_toolbox.core import prefs
    out = {}
    for var in cmds.optionVar(list=True) or []:
        if var.startswith(prefs.PREFIX):
            key = var[len(prefs.PREFIX):]
            out[key] = prefs.get(key)
    return out


def export_prefs(path):
    import jerem_toolbox
    doc = pack(all_prefs(), getattr(jerem_toolbox, "__version__", ""))
    write_json(path, doc)
    return len(doc["prefs"])


def import_prefs(path, merge=True):
    """merge=True : garde les reglages absents du fichier. Retourne le nombre relu."""
    import maya.cmds as cmds
    from jerem_toolbox.core import prefs
    values = unpack(read_json(path, {}))
    if not merge:
        for key in all_prefs():
            if key not in NOT_EXPORTED:
                cmds.optionVar(remove=prefs.PREFIX + key)
    for key, value in values.items():
        prefs.set(key, value)
    return len(values)


# ------------------------------------------------------------------ presets d'outil
def presets_path(tool_id):
    from jerem_toolbox.core import prefs
    return os.path.join(prefs.user_dir(), "presets", tool_id + ".json").replace("\\", "/")


def load_presets(tool_id, builtin=None):
    """{nom: valeurs} : presets fournis + presets de l'artiste (les siens gagnent)."""
    out = dict(builtin or {})
    out.update(read_json(presets_path(tool_id), {}) or {})
    return out


def save_preset(tool_id, name, values):
    path = presets_path(tool_id)
    data = read_json(path, {}) or {}
    data[name] = values
    write_json(path, data)
    return path


def delete_preset(tool_id, name):
    path = presets_path(tool_id)
    data = read_json(path, {}) or {}
    if name in data:
        del data[name]
        write_json(path, data)
        return True
    return False


# ------------------------------------------------------------------ UI
def export_dialog(parent=None):
    from jerem_toolbox.core import prefs
    from jerem_toolbox.core.qt import QtWidgets
    default = os.path.join(prefs.user_dir(), "jerem_toolbox_settings.json")
    path, _f = QtWidgets.QFileDialog.getSaveFileName(parent, u"Exporter mes réglages", default,
                                                     "JSON (*.json)")
    if not path:
        return None
    n = export_prefs(path)
    return u"%d réglage(s) exporté(s) dans %s" % (n, path)


def import_dialog(parent=None):
    from jerem_toolbox.core import prefs
    from jerem_toolbox.core.qt import QtWidgets
    path, _f = QtWidgets.QFileDialog.getOpenFileName(parent, u"Importer des réglages", prefs.user_dir(),
                                                     "JSON (*.json)")
    if not path:
        return None
    try:
        n = import_prefs(path, merge=True)
    except ValueError as e:
        return u"%s" % e
    return u"%d réglage(s) importé(s). Clique Recharger pour tout voir." % n
