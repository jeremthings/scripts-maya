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


def expected_paths(preset_data):
    """Chemins attendus d'un preset : ["|SET_grp", "|SET_grp|PROPS_grp", ...] (pur, testé)."""
    out = []

    def walk(spec, parent):
        name = spec.get("name")
        if not name:
            return
        path = parent + "|" + name
        out.append(path)
        for c in spec.get("children") or []:
            walk(c, path)
    for g in preset_data.get("groups") or []:
        walk(g, "")
    return out


def compare(expected, existing, roots, root_meshes):
    """Écarts entre la hiérarchie attendue et la scène (pur, testé).

    expected : chemins attendus ; existing : chemins de groupes présents ;
    roots : noeuds de premier niveau ; root_meshes : meshes posés à la racine.
    Retourne {"missing": [...], "extra_roots": [...], "root_meshes": [...]}.
    """
    exp_roots = {p.split("|")[1] for p in expected}
    have = {e.lower() for e in existing}
    return {"missing": [p for p in expected if p.lower() not in have],
            "extra_roots": [r for r in roots if r.lstrip("|") not in exp_roots],
            "root_meshes": list(root_meshes)}


def verify(preset_key=None):
    """Compare la scène à la hiérarchie de référence (Paramètres > Hiérarchie)."""
    from jerem_toolbox.core import settings
    presets = list_presets()
    key = preset_key or settings.get("hierarchy_preset")
    if key not in presets:
        return None, {"missing": [], "extra_roots": [], "root_meshes": []}
    data = presets[key][1]
    skip = {"|persp", "|top", "|front", "|side"}
    roots = [r for r in cmds.ls(assemblies=True, long=True) or [] if r not in skip
             and not cmds.referenceQuery(r, isNodeReferenced=True)]
    existing = [t for t in cmds.ls(type="transform", long=True) or []]
    root_meshes = [r for r in roots if cmds.listRelatives(r, shapes=True, type="mesh")]
    res = compare(expected_paths(data), existing, [r for r in roots if r not in root_meshes], root_meshes)
    if not settings.get("hierarchy_strict"):
        res["extra_roots"] = []
    if not settings.get("hierarchy_no_root_mesh"):
        res["root_meshes"] = []
    return data, res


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
            layout.addLayout(row(button(u"Vérifier la scène", self._verify, kind="flat",
                                        tip=u"Compare la scène à ce preset : groupes manquants, objets "
                                            u"hors hiérarchie, meshes à la racine."),
                                 button(u"En faire la référence", self._make_ref, kind="flat",
                                        tip=u"Le Scene Doctor contrôlera la scène avec ce preset "
                                            u"(Paramètres > Hiérarchie)."), None))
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

        def _verify(self):
            key = self.combo.currentData()
            data, res = verify(key)
            if data is None:
                return
            bad = res["missing"] + res["extra_roots"] + res["root_meshes"]
            sel = [n for n in res["extra_roots"] + res["root_meshes"] if cmds.objExists(n)]
            if sel:
                cmds.select(sel, replace=True)
            self.status(u"%d groupe(s) manquant(s), %d groupe(s) racine hors preset, %d mesh(es) à la racine%s." % (
                len(res["missing"]), len(res["extra_roots"]), len(res["root_meshes"]),
                u" (sélectionnés)" if sel else u""), "warn" if bad else "ok")

        def _make_ref(self):
            from jerem_toolbox.core import settings
            settings.set("hierarchy_preset", self.combo.currentData())
            self.status(u"« %s » est la hiérarchie de référence du Scene Doctor." % self.combo.currentText(), "ok")

        def _open_user(self):
            open_folder(user_preset_dir())
            self.status(u"Dossier perso ouvert. Les JSON livrés sont dans : %s" % BUILTIN_DIR)

    return SceneSetup.launch()
