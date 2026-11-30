# -*- coding: utf-8 -*-
"""
Scene Setup - cree une hierarchie de groupes a partir d'un preset JSON.

Presets livres : jerem_toolbox/data/scene_setup/*.json
Presets perso  : Documents/maya/jerem_toolbox/scene_setup/*.json (prioritaires)

Format :
{
  "name": "Mon preset", "description": "...",
  "groups": [ {"name": "GEO_grp", "color": [r, g, b] ou null,
               "children": [ ... meme format ... ]} ]
}
Non destructif : un groupe deja present est garde (et recolore).
"""
from __future__ import print_function

import glob
import json
import os
import subprocess
import sys

import maya.cmds as cmds

from jerem_toolbox import PACKAGE_DIR
from jerem_toolbox.core import prefs
from jerem_toolbox.core.maya_utils import (info, keep_selection, refresh_outliners,
                                           set_outliner_color, undo_chunk)

BUILTIN_DIR = os.path.join(PACKAGE_DIR, "data", "scene_setup")


def user_preset_dir():
    d = os.path.join(prefs.user_dir(), "scene_setup")
    if not os.path.isdir(d):
        try:
            os.makedirs(d)
        except OSError:
            pass
    return d


def list_presets():
    """{nom_fichier: (chemin, data)} - les presets perso ecrasent les livres."""
    found = {}
    for folder in (BUILTIN_DIR, user_preset_dir()):
        for path in sorted(glob.glob(os.path.join(folder, "*.json"))):
            try:
                with open(path, "r") as f:
                    data = json.load(f)
                if isinstance(data.get("groups"), list):
                    found[os.path.basename(path)] = (path, data)
            except (IOError, OSError, ValueError) as e:
                cmds.warning("[Scene Setup] preset illisible %s : %s" % (path, e))
    return found


def _create(spec, parent, stats):
    name = spec.get("name")
    if not name:
        return
    path = (parent + "|" + name) if parent else ("|" + name)
    if cmds.objExists(path):
        stats["kept"] += 1
    elif not parent and cmds.objExists(name) and cmds.nodeType(name) == "transform":
        path = cmds.ls(name, long=True)[0]
        stats["kept"] += 1
    else:
        node = cmds.group(empty=True, name=name, parent=parent) if parent else \
            cmds.group(empty=True, name=name, world=True)
        path = cmds.ls(node, long=True)[0]
        stats["created"] += 1
    set_outliner_color(path, spec.get("color"))
    for child in spec.get("children") or []:
        _create(child, path, stats)


def build(preset_data):
    stats = {"created": 0, "kept": 0}
    with undo_chunk("sceneSetup"), keep_selection():
        for spec in preset_data["groups"]:
            _create(spec, None, stats)
    refresh_outliners()
    info(u"Scene Setup : %d groupe(s) créé(s), %d déjà là." % (stats["created"], stats["kept"]),
         "Scene Setup")
    return stats


def open_folder(path):
    if sys.platform.startswith("win"):
        os.startfile(path)  # noqa
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])


def show():
    from jerem_toolbox.core.qt import QtGui, QtWidgets
    from jerem_toolbox.ui.widgets import ToolDialog, big_button, button, label, row

    class SceneSetup(ToolDialog):
        TOOL_ID = "scene_setup"
        DEFAULT_SIZE = (460, 480)

        def build(self, layout):
            self.combo = QtWidgets.QComboBox()
            self.combo.currentIndexChanged.connect(self._preview)
            self.desc = label("", "dim")
            self.tree = QtWidgets.QTreeWidget()
            self.tree.setHeaderHidden(True)
            layout.addWidget(label(u"Preset", "section"))
            layout.addWidget(self.combo)
            layout.addWidget(self.desc)
            layout.addWidget(self.tree, 1)
            layout.addLayout(row(
                button(u"Éditer / ajouter des presets", self._open_user, kind="flat",
                       tip=u"Copie un JSON livré dans ce dossier puis modifie-le : "
                           u"il remplacera celui du même nom."),
                button(u"Recharger", self._load, kind="flat"), None))
            layout.addWidget(big_button(u"CRÉER LA HIÉRARCHIE", self._build,
                                        tip=u"Crée les groupes manquants (rien n'est supprimé)."))
            self._load()

        def _load(self):
            self.presets = list_presets()
            self.combo.blockSignals(True)
            self.combo.clear()
            for key, (path, data) in self.presets.items():
                self.combo.addItem(data.get("name", key), key)
            self.combo.blockSignals(False)
            last = prefs.get("scene_setup_last")
            idx = self.combo.findData(last) if last else -1
            self.combo.setCurrentIndex(max(idx, 0))
            self._preview()

        def _preview(self, *_):
            self.tree.clear()
            key = self.combo.currentData()
            if not key:
                return
            path, data = self.presets[key]
            self.desc.setText(data.get("description", ""))

            def add(spec, parent):
                it = QtWidgets.QTreeWidgetItem([spec.get("name", "?")])
                col = spec.get("color")
                if col:
                    it.setForeground(0, QtGui.QBrush(QtGui.QColor.fromRgbF(*col)))
                (parent.addChild(it) if parent else self.tree.addTopLevelItem(it))
                for c in spec.get("children") or []:
                    add(c, it)
                it.setExpanded(True)
            for g in data["groups"]:
                add(g, None)
            self.status(u"Fichier : %s" % path)

        def _build(self):
            key = self.combo.currentData()
            if not key:
                return
            prefs.set("scene_setup_last", key)
            s = build(self.presets[key][1])
            self.status(u"%d créé(s), %d déjà présent(s)." % (s["created"], s["kept"]), "ok")

        def _open_user(self):
            open_folder(user_preset_dir())
            self.status(u"Dossier perso ouvert. Les JSON livrés sont dans : %s" % BUILTIN_DIR)

    return SceneSetup.launch()
