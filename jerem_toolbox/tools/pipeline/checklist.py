# -*- coding: utf-8 -*-
"""
Checklists - des listes de verification cochables directement dans Maya.

Deux emplacements :
    "Cette scene"  -> enregistre DANS le fichier Maya (fileInfo), suit la scene
    "Mes listes"   -> Documents/maya/jerem_toolbox/checklists/*.json (to-do perso)

Modeles livres : jerem_toolbox/data/checklists/*.json
    {"name": "...", "description": "...",
     "items": [{"text": "...", "check": "<id Scene Doctor>" ou ""}]}

Un point avec "check" a un bouton [Verifier] : le controle du Scene Doctor est
lance, et le point se coche tout seul s'il n'y a aucun probleme.
Controle special : "scene_saved" (scene sauvee, sans modification en cours).
"""
from __future__ import print_function

import base64
import glob
import io
import json
import os
import time

import maya.cmds as cmds

from jerem_toolbox import PACKAGE_DIR
from jerem_toolbox.core import prefs

TEMPLATE_DIR = os.path.join(PACKAGE_DIR, "data", "checklists")
FILEINFO_KEY = "jeremToolboxChecklists"


# --------------------------------------------------------------------------- stockage
def load_templates():
    out = []
    for path in sorted(glob.glob(os.path.join(TEMPLATE_DIR, "*.json"))):
        try:
            with io.open(path, "r", encoding="utf-8") as f:
                out.append(json.load(f))
        except (IOError, OSError, ValueError) as e:
            cmds.warning("[Checklists] modele illisible %s : %s" % (path, e))
    return out


def new_list(name, template=None):
    items = []
    if template:
        items = [{"text": i["text"], "check": i.get("check", ""), "done": False, "note": ""}
                 for i in template.get("items", [])]
    return {"name": name, "items": items, "created": time.strftime("%Y-%m-%d %H:%M")}


def scene_lists():
    raw = cmds.fileInfo(FILEINFO_KEY, query=True)
    if not raw:
        return []
    try:
        return json.loads(base64.b64decode(raw[0].encode("ascii")).decode("utf-8"))
    except Exception:
        return []


def save_scene_lists(lists):
    data = base64.b64encode(json.dumps(lists).encode("utf-8")).decode("ascii")
    cmds.fileInfo(FILEINFO_KEY, data)


def user_dir():
    d = os.path.join(prefs.user_dir(), "checklists")
    if not os.path.isdir(d):
        try:
            os.makedirs(d)
        except OSError:
            pass
    return d


def user_lists():
    out = []
    for path in sorted(glob.glob(os.path.join(user_dir(), "*.json"))):
        try:
            with io.open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            data["_path"] = path
            out.append(data)
        except (IOError, OSError, ValueError):
            pass
    return out


def save_user_list(data):
    path = data.get("_path")
    if not path:
        safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in data["name"]) or "liste"
        path = os.path.join(user_dir(), safe + ".json")
        i = 2
        while os.path.exists(path):
            path = os.path.join(user_dir(), "%s_%d.json" % (safe, i))
            i += 1
        data["_path"] = path
    clean = {k: v for k, v in data.items() if not k.startswith("_")}
    with io.open(path, "w", encoding="utf-8") as f:
        f.write(json.dumps(clean, ensure_ascii=False, indent=2))
    return path


# --------------------------------------------------------------------------- controles
def run_auto_check(check_id):
    """(ok, message, noeuds)."""
    if check_id == "scene_saved":
        name = cmds.file(query=True, sceneName=True)
        if not name:
            return False, u"jamais sauvée", []
        if cmds.file(query=True, modified=True):
            return False, u"modifications non sauvées", []
        return True, u"sauvée", []
    from jerem_toolbox.tools.scene import scene_doctor
    if scene_doctor.get_check(check_id) is None:
        return False, u"contrôle inconnu : %s" % check_id, []
    n, nodes = scene_doctor.run_check(check_id)
    return n == 0, (u"OK" if n == 0 else u"%d problème(s)" % n), nodes


# --------------------------------------------------------------------------- UI
def show():
    from jerem_toolbox.core.qt import QtCore, QtGui, QtWidgets
    from jerem_toolbox.ui import style
    from jerem_toolbox.ui.widgets import ToolDialog, button, label, row

    class Checklist(ToolDialog):
        TOOL_ID = "checklist"
        DEFAULT_SIZE = (760, 620)

        def build(self, layout):
            self.lists = []
            self.current = None
            self.nodes_by_row = {}

            top = QtWidgets.QHBoxLayout()
            self.where = QtWidgets.QComboBox()
            self.where.addItem(u"Cette scène", "scene")
            self.where.addItem(u"Mes listes (perso)", "user")
            self.where.currentIndexChanged.connect(self.reload)
            top.addWidget(label(u"Listes de :", "dim", False))
            top.addWidget(self.where)
            top.addStretch(1)
            layout.addLayout(top)

            split = QtWidgets.QSplitter(QtCore.Qt.Horizontal)
            layout.addWidget(split, 1)

            # gauche : les listes
            left = QtWidgets.QWidget()
            lv = QtWidgets.QVBoxLayout(left)
            lv.setContentsMargins(0, 0, 0, 0)
            self.list_w = QtWidgets.QListWidget()
            self.list_w.currentRowChanged.connect(self.open_list)
            lv.addWidget(self.list_w, 1)
            self.tpl = QtWidgets.QComboBox()
            self.tpl.addItem(u"Liste vide", None)
            for t in load_templates():
                self.tpl.addItem(t["name"], t)
                self.tpl.setItemData(self.tpl.count() - 1, t.get("description", ""),
                                     QtCore.Qt.ToolTipRole)
            lv.addWidget(self.tpl)
            lv.addLayout(row(button(u"Nouvelle liste", self.create, kind="primary"),
                             button(u"Supprimer", self.delete_list, kind="flat")))
            self.add_more(u"Exporter les listes (JSON)...", self.export_json)
            self.add_more(u"Importer des listes (JSON)...", self.import_json)
            split.addWidget(left)

            # droite : les points
            right = QtWidgets.QWidget()
            rv = QtWidgets.QVBoxLayout(right)
            rv.setContentsMargins(0, 0, 0, 0)
            self.title = label("", "h1", wrap=False)
            self.progress = QtWidgets.QProgressBar()
            self.progress.setFormat("%v / %m")
            rv.addWidget(self.title)
            rv.addWidget(self.progress)
            self.items_w = QtWidgets.QTreeWidget()
            self.items_w.setHeaderLabels([u"À vérifier", u"Auto", u"Note"])
            self.items_w.setRootIsDecorated(False)
            self.items_w.setAlternatingRowColors(True)
            self.items_w.header().setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)
            self.items_w.header().setSectionResizeMode(1, QtWidgets.QHeaderView.ResizeToContents)
            self.items_w.header().setSectionResizeMode(2, QtWidgets.QHeaderView.Interactive)
            self.items_w.itemChanged.connect(self._item_changed)
            self.items_w.itemDoubleClicked.connect(self._edit_item)
            self.items_w.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
            self.items_w.customContextMenuRequested.connect(self._item_menu)
            rv.addWidget(self.items_w, 1)
            self.new_item = QtWidgets.QLineEdit()
            self.new_item.setPlaceholderText(u"Ajouter un point puis Entrée...")
            self.new_item.returnPressed.connect(self.add_item)
            rv.addWidget(self.new_item)
            rv.addLayout(row(button(u"Vérifier les points auto", self.check_all, kind="primary",
                                    tip=u"Lance les contrôles automatiques et coche ce qui est OK."),
                             button(u"Sélectionner les objets", self.select_nodes,
                                    tip=u"Objets en cause pour le point actif."),
                             None,
                             button(u"Monter", lambda: self.move(-1), kind="flat"),
                             button(u"Descendre", lambda: self.move(1), kind="flat"),
                             button(u"Retirer", self.remove_item, kind="flat"),
                             button(u"Tout décocher", self.uncheck_all, kind="flat")))
            split.addWidget(right)
            split.setSizes([220, 520])
            self.reload()

        def _item_menu(self, pos):
            """Clic droit sur un point : lancer un enchaînement, et cocher le point s'il passe."""
            from jerem_toolbox.core.qt import qexec
            from jerem_toolbox.tools.pipeline import chains
            it = self.items_w.itemAt(pos)
            m = QtWidgets.QMenu(self)
            sub = m.addMenu(u"▶ Lancer un enchaînement (et cocher si tout passe)")
            for c in chains.load_all():
                a = sub.addAction((u"★ " if c["builtin"] else u"") + c["name"])
                a.setToolTip(c.get("description", u""))
                a.triggered.connect(lambda *_, c=c, it=it: self._run_chain(c, it))
            m.addAction(u"Ouvrir Enchaînements...", lambda: chains.show())
            qexec(m, self.items_w.viewport().mapToGlobal(pos))

        def _run_chain(self, chain, it):
            from jerem_toolbox.tools.pipeline import chains
            log = chains.run(chain)
            bad = [l for l in log if l[1] in ("stop", "error")]
            if it is not None and not bad:
                it.setCheckState(0, QtCore.Qt.Checked)
            self.status(u"« %s » : %s" % (chain["name"], (u"arrêté : " + bad[-1][2]) if bad else
                                           u"%d étape(s) OK%s" % (len(log), u", point coché" if it else u"")),
                        "error" if bad else "ok")

        # ------------------------------------------------------------- donnees
        def mode(self):
            return self.where.currentData()

        def reload(self, *_):
            self.lists = scene_lists() if self.mode() == "scene" else user_lists()
            self.list_w.blockSignals(True)
            self.list_w.clear()
            for l in self.lists:
                done = sum(1 for i in l["items"] if i.get("done"))
                self.list_w.addItem(u"%s   (%d/%d)" % (l["name"], done, len(l["items"])))
            self.list_w.blockSignals(False)
            if self.lists:
                self.list_w.setCurrentRow(0)
                self.open_list(0)
            else:
                self.current = None
                self.items_w.clear()
                self.title.setText(u"Aucune liste : choisis un modèle puis [Nouvelle liste].")
                self.progress.setMaximum(1)
                self.progress.setValue(0)

        def persist(self):
            if self.mode() == "scene":
                save_scene_lists(self.lists)
            elif self.current is not None:
                save_user_list(self.current)
            row_i = self.list_w.currentRow()
            if 0 <= row_i < len(self.lists):
                l = self.lists[row_i]
                done = sum(1 for i in l["items"] if i.get("done"))
                self.list_w.item(row_i).setText(u"%s   (%d/%d)" % (l["name"], done, len(l["items"])))

        def open_list(self, idx):
            if idx < 0 or idx >= len(self.lists):
                return
            self.current = self.lists[idx]
            self.title.setText(self.current["name"])
            self.refresh_items()

        def refresh_items(self):
            self.items_w.blockSignals(True)
            self.items_w.clear()
            items = self.current["items"] if self.current else []
            for i, it in enumerate(items):
                w = QtWidgets.QTreeWidgetItem([it["text"], u"[auto]" if it.get("check") else u"",
                                               it.get("note", "")])
                w.setFlags(w.flags() | QtCore.Qt.ItemIsUserCheckable | QtCore.Qt.ItemIsEditable)
                w.setCheckState(0, QtCore.Qt.Checked if it.get("done") else QtCore.Qt.Unchecked)
                if it.get("done"):
                    w.setForeground(0, QtGui.QBrush(QtGui.QColor(style.C["text_faint"])))
                if it.get("check"):
                    w.setToolTip(1, u"Contrôle automatique : %s" % it["check"])
                    w.setForeground(1, QtGui.QBrush(QtGui.QColor(style.C["info"])))
                self.items_w.addTopLevelItem(w)
            self.items_w.blockSignals(False)
            self._update_progress()

        def _update_progress(self):
            items = self.current["items"] if self.current else []
            done = sum(1 for i in items if i.get("done"))
            self.progress.setMaximum(max(len(items), 1))
            self.progress.setValue(done)

        # ------------------------------------------------------------- actions
        def create(self):
            tpl = self.tpl.currentData()
            default = tpl["name"] if tpl else u"Ma liste"
            name, ok = QtWidgets.QInputDialog.getText(self, u"Nouvelle liste", u"Nom :", text=default)
            if not ok or not name.strip():
                return
            self.lists.append(new_list(name.strip(), tpl))
            self.current = self.lists[-1]
            if self.mode() == "scene":
                save_scene_lists(self.lists)
            else:
                save_user_list(self.current)
            self.reload()
            self.list_w.setCurrentRow(len(self.lists) - 1)

        def delete_list(self):
            idx = self.list_w.currentRow()
            if idx < 0:
                return
            from jerem_toolbox.core.maya_utils import confirm
            if not confirm(u"Checklists", u"Supprimer la liste '%s' ?" % self.lists[idx]["name"]):
                return
            removed = self.lists.pop(idx)
            if self.mode() == "scene":
                save_scene_lists(self.lists)
            elif removed.get("_path") and os.path.isfile(removed["_path"]):
                try:
                    os.remove(removed["_path"])
                except OSError as e:          # fichier verrouillé / lecteur réseau en lecture seule
                    self.status(u"Fichier non supprimé (%s) : %s" % (removed["_path"], e), "warn")
            self.reload()

        def add_item(self):
            txt = self.new_item.text().strip()
            if not txt or self.current is None:
                return
            self.current["items"].append({"text": txt, "check": "", "done": False, "note": ""})
            self.new_item.clear()
            self.persist()
            self.refresh_items()

        def _item_changed(self, w, col):
            i = self.items_w.indexOfTopLevelItem(w)
            if self.current is None or i < 0:
                return
            it = self.current["items"][i]
            it["done"] = w.checkState(0) == QtCore.Qt.Checked
            it["text"] = w.text(0)
            it["note"] = w.text(2)
            self.persist()
            self.items_w.blockSignals(True)
            w.setForeground(0, QtGui.QBrush(QtGui.QColor(
                style.C["text_faint"] if it["done"] else style.C["text"])))
            self.items_w.blockSignals(False)
            self._update_progress()

        def _edit_item(self, w, col):
            if col in (0, 2):
                self.items_w.editItem(w, col)
            elif col == 1:
                self.check_one(self.items_w.indexOfTopLevelItem(w))

        def check_one(self, i):
            it = self.current["items"][i]
            if not it.get("check"):
                return
            ok, msg, nodes = run_auto_check(it["check"])
            self.nodes_by_row[i] = nodes
            it["done"] = ok
            self.persist()
            self.refresh_items()
            w = self.items_w.topLevelItem(i)
            w.setText(1, msg)
            w.setForeground(1, QtGui.QBrush(QtGui.QColor(style.C["safe"] if ok else style.C["edit"])))

        def check_all(self):
            if self.current is None:
                return
            results = []
            for i, it in enumerate(self.current["items"]):
                if it.get("check"):
                    ok, msg, nodes = run_auto_check(it["check"])
                    self.nodes_by_row[i] = nodes
                    it["done"] = ok
                    results.append((i, ok, msg))
            self.persist()
            self.refresh_items()
            bad = 0
            for i, ok, msg in results:
                w = self.items_w.topLevelItem(i)
                w.setText(1, msg)
                w.setForeground(1, QtGui.QBrush(QtGui.QColor(style.C["safe"] if ok else style.C["edit"])))
                bad += 0 if ok else 1
            self.status(u"%d contrôle(s) auto : %d à corriger." % (len(results), bad),
                        "ok" if not bad else "warn")

        def select_nodes(self):
            w = self.items_w.currentItem()
            if w is None:
                return
            nodes = [n for n in self.nodes_by_row.get(self.items_w.indexOfTopLevelItem(w), [])
                     if cmds.objExists(n)]
            if nodes:
                cmds.select(nodes, replace=True, noExpand=True)
                self.status(u"%d objet(s) sélectionné(s)." % len(nodes))
            else:
                self.status(u"Lance d'abord [Vérifier] sur ce point (double-clic sur 'Auto').")

        def move(self, delta):
            w = self.items_w.currentItem()
            if w is None or self.current is None:
                return
            i = self.items_w.indexOfTopLevelItem(w)
            j = i + delta
            items = self.current["items"]
            if 0 <= j < len(items):
                items[i], items[j] = items[j], items[i]
                self.persist()
                self.refresh_items()
                self.items_w.setCurrentItem(self.items_w.topLevelItem(j))

        def remove_item(self):
            w = self.items_w.currentItem()
            if w is None or self.current is None:
                return
            self.current["items"].pop(self.items_w.indexOfTopLevelItem(w))
            self.persist()
            self.refresh_items()

        def uncheck_all(self):
            if self.current is None:
                return
            for it in self.current["items"]:
                it["done"] = False
            self.persist()
            self.refresh_items()

        def export_json(self):
            if self.current is None:
                return
            path = cmds.fileDialog2(fileMode=0, fileFilter="JSON (*.json)",
                                    caption=u"Exporter la checklist")
            if not path:
                return
            clean = {k: v for k, v in self.current.items() if not k.startswith("_")}
            with io.open(path[0], "w", encoding="utf-8") as f:
                f.write(json.dumps(clean, ensure_ascii=False, indent=2))
            self.status(u"Exportée : %s" % path[0], "ok")

        def import_json(self):
            path = cmds.fileDialog2(fileMode=1, fileFilter="JSON (*.json)",
                                    caption=u"Importer une checklist ou un modèle")
            if not path:
                return
            with io.open(path[0], "r", encoding="utf-8") as f:
                data = json.load(f)
            lst = new_list(data.get("name", u"Importée"), data)
            for src, dst in zip(data.get("items", []), lst["items"]):
                dst["done"] = bool(src.get("done"))
                dst["note"] = src.get("note", "")
            self.lists.append(lst)
            self.current = lst
            if self.mode() == "scene":
                save_scene_lists(self.lists)
            else:
                save_user_list(lst)
            self.reload()

    return Checklist.launch()
