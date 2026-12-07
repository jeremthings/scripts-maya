# -*- coding: utf-8 -*-
"""
Assign by Mesh Name - assigne chaque shader au(x) mesh(es) qui portent son nom.

Workflow Substance "un mesh = un jeu de textures" :
    textures  Facade_Thomas_BaseColor.1001.exr ...
    shader    Facade_Thomas_MAT  (+ Facade_Thomas_SG)   <- Arnold Texture Builder
    mesh      Facade_Thomas_MESH                         <- on assigne ici

Pour chaque shading group (non par defaut), le nom de base du materiau est calcule
(sans namespace ni suffixe _MAT / _SH / _SG / _mtl / _shader), puis on cherche les
transforms nommes <base>, <base>_MESH, <base>_mesh, <base>_GEO, <base>_geo, <base>_msh
(majuscules / minuscules indifferentes, sans namespace).

Un tableau montre le plan AVANT d'assigner. Reprend la logique d'assignation des
builders "Substance Painter -> Arnold" de hello.txt.
"""
from __future__ import print_function

import re

import maya.cmds as cmds

from jerem_toolbox.core.maya_utils import (PROTECTED_NODES, bare_name, info, is_referenced,
                                           mesh_shapes, undo_chunk)

TOOL = "Assign by Mesh Name"
MAT_SUFFIX_RE = re.compile(r"(_(mat|sh|sg|mtl|shader|material|aiss|aistd))+$", re.IGNORECASE)
MESH_SUFFIXES = ("", "_mesh", "_geo", "_msh", "_geometry")


def _mesh_suffixes():
    """Suffixes de mesh reconnus : ceux d'origine + la nomenclature (Paramètres)."""
    out = list(MESH_SUFFIXES)
    try:
        from jerem_toolbox.core import nomenclature
        conv = nomenclature.load()
        for s in [conv["suffixes"].get("mesh", "")] + conv["aliases"].get("mesh", []):
            if s and s.lower() not in out:
                out.append(s.lower())
    except Exception:
        pass
    return out


def material_base(name):
    return MAT_SUFFIX_RE.sub("", bare_name(name))


def mesh_index(roots=None):
    """{nom_minuscule: [transforms]} pour les transforms qui portent un mesh."""
    if roots:
        shapes = []
        for r in roots:
            shapes += mesh_shapes(r)
    else:
        shapes = cmds.ls(type="mesh", long=True, noIntermediate=True) or []
    idx = {}
    for sh in shapes:
        t = cmds.listRelatives(sh, parent=True, fullPath=True)
        if not t:
            continue
        idx.setdefault(bare_name(t[0]).lower(), [])
        if t[0] not in idx[bare_name(t[0]).lower()]:
            idx[bare_name(t[0]).lower()].append(t[0])
    return idx


def build_plan(roots=None):
    """[(sg, materiau, base, [meshes], deja_ok)] pour chaque SG qui trouve des meshes."""
    idx = mesh_index(roots)
    plan = []
    for sg in sorted(cmds.ls(type="shadingEngine") or []):
        if sg in PROTECTED_NODES or is_referenced(sg):
            continue
        mats = cmds.listConnections(sg + ".surfaceShader", source=True, destination=False) or []
        if not mats:
            continue
        base = material_base(mats[0])
        if not base:
            continue
        meshes = []
        for suf in _mesh_suffixes():
            for m in idx.get((base + suf).lower(), []):
                if m not in meshes:
                    meshes.append(m)
        if not meshes:
            continue
        members = set(cmds.ls(cmds.sets(sg, query=True) or [], long=True) or [])
        done = all(any(sh in members for sh in mesh_shapes(m)) or m in members for m in meshes)
        plan.append((sg, mats[0], base, meshes, done))
    return plan


def apply(plan):
    n = 0
    with undo_chunk("assignByName"):
        for sg, mat, base, meshes, done in plan:
            if done:
                continue
            from jerem_toolbox.core import shading
            report = []
            try:
                ok, fixed, failed = shading.force_assign(meshes, sg, True, report)
                n += ok + fixed
            except ValueError as e:
                report.append(u"%s" % e)
            for line in report:
                print(u"[%s] %s" % (TOOL, line))
    info(u"%d mesh(es) assigné(s)." % n, TOOL)
    return n


def show():
    return dialog_class().launch()


def dialog_class():
    """La classe de fenêtre (aussi intégrée comme onglet dans Assign+, v0.16)."""
    from jerem_toolbox.core import prefs
    from jerem_toolbox.core.qt import QtGui, QtWidgets
    from jerem_toolbox.tools.shading import udim_assign
    from jerem_toolbox.ui import style
    from jerem_toolbox.ui.widgets import (ToolDialog, big_button, button, label, recent_button,
                                          remember_recent, row, stat_box)

    class AssignByName(ToolDialog):
        TOOL_ID = "assign_by_name"
        DEFAULT_SIZE = (640, 540)

        def build(self, layout):
            tabs = self.tabs = QtWidgets.QTabWidget()
            layout.addWidget(tabs, 1)
            tabs.addTab(self._tab_name(), u"Par nom de mesh")
            tabs.addTab(self._tab_udim(), u"Par tuile UDIM")
            tabs.setCurrentIndex(int(prefs.get("smart_assign_tab", 0) or 0))
            tabs.currentChanged.connect(lambda i: prefs.set("smart_assign_tab", i))
            self.setAcceptDrops(True)       # glisser un dossier (ou une texture) de l'explorateur
            self.refresh()

        # ------------------------------------------------------ par nom
        def _tab_name(self):
            w = QtWidgets.QWidget()
            v = QtWidgets.QVBoxLayout(w)
            self.plan = []
            self.only_sel = QtWidgets.QCheckBox(u"Chercher seulement dans la sélection")
            v.addLayout(row(self.only_sel, None, button(u"Analyser", self.refresh)))
            self.table = QtWidgets.QTableWidget(0, 3)
            self.table.setHorizontalHeaderLabels([u"Shader", u"Meshes trouvés", u"État"])
            hh = self.table.horizontalHeader()
            hh.setSectionResizeMode(QtWidgets.QHeaderView.ResizeToContents)
            hh.setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
            self.table.verticalHeader().setVisible(False)
            self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
            self.table.setAlternatingRowColors(True)
            v.addWidget(self.table, 1)
            v.addWidget(big_button(u"ASSIGNER", self.apply, tip=u"Un seul Ctrl+Z annule tout."))
            return w

        def refresh(self):
            roots = cmds.ls(selection=True, long=True, type="transform") if \
                self.only_sel.isChecked() else None
            self.plan = build_plan(roots)
            self.table.setRowCount(len(self.plan))
            todo = 0
            for r, (sg, mat, base, meshes, done) in enumerate(self.plan):
                names = ", ".join(bare_name(m) for m in meshes[:6])
                if len(meshes) > 6:
                    names += u" ... (+%d)" % (len(meshes) - 6)
                state = QtWidgets.QTableWidgetItem(u"déjà assigné" if done else u"à assigner")
                state.setForeground(QtGui.QBrush(QtGui.QColor(
                    style.C["text_faint"] if done else style.C["safe"])))
                self.table.setItem(r, 0, QtWidgets.QTableWidgetItem(bare_name(mat)))
                self.table.setItem(r, 1, QtWidgets.QTableWidgetItem(names))
                self.table.setItem(r, 2, state)
                todo += 0 if done else 1
            self.status(u"%d shader(s) ont un mesh du même nom, %d à assigner." % (
                len(self.plan), todo), "ok" if todo else "info")

        def apply(self):
            n = apply(self.plan)
            self.refresh()
            self.status(u"%d mesh(es) assigné(s). Ctrl+Z pour annuler." % n, "ok")

        # ------------------------------------------------------ par tuile UDIM
        def _tab_udim(self):
            w = QtWidgets.QWidget()
            v = QtWidgets.QVBoxLayout(w)
            v.addWidget(label(u"Un shader PAR TUILE : les faces dont les UV sont dans la tuile 1002 "
                              u"reçoivent Nom_1002_MAT, avec ses textures et les bons colorspaces.",
                              "faint"))
            self.folder = QtWidgets.QLineEdit(prefs.get("smart_assign_udim_dir", "") or "")
            self.folder.setPlaceholderText(u"Dossier des textures UDIM : glisse-le ici depuis l'explorateur")
            self.folder.editingFinished.connect(self._scan)
            v.addLayout(row(self.folder, recent_button(self.folder, "udim_dir", lambda: self._scan()),
                            button(u"...", self._browse, kind="flat", tip=u"Choisir le dossier")))
            self.base = QtWidgets.QLineEdit()
            self.base.setPlaceholderText(u"Nom des shaders (deviné depuis les textures)")
            v.addLayout(row(label(u"Nom :", wrap=False), self.base))
            self.s_tiles = stat_box(u"TUILES TROUVÉES")
            self.s_made = stat_box(u"SHADERS CRÉÉS")
            self.s_faces = stat_box(u"FACES ASSIGNÉES")
            v.addLayout(row(self.s_tiles, self.s_made, self.s_faces))
            self.tiles_label = label(u"", "faint")
            v.addWidget(self.tiles_label)
            v.addStretch(1)
            v.addWidget(big_button(u"ASSIGNER PAR TUILE", self._udim_assign,
                                   tip=u"Sélectionne le(s) mesh(es) d'abord. Un seul Ctrl+Z."))
            v.addLayout(row(None, button(u"Remettre les shaders d'avant", self._udim_reset, kind="flat",
                                         tip=u"Remet les shaders d'origine et supprime les "
                                             u"shaders de tuile devenus inutiles.")))
            self._scan()
            return w

        # glisser-deposer : un dossier, ou une texture (= son dossier), n'importe ou sur la fenetre
        def _dropped_folder(self, event):
            import os
            md = event.mimeData()
            if not md.hasUrls():
                return None
            for url in md.urls():
                path = url.toLocalFile()
                if os.path.isdir(path):
                    return path
                if os.path.isfile(path):
                    return os.path.dirname(path)
            return None

        def dragEnterEvent(self, event):
            if self._dropped_folder(event):
                event.acceptProposedAction()

        def dropEvent(self, event):
            folder = self._dropped_folder(event)
            if folder:
                self.tabs.setCurrentIndex(1)
                self.folder.setText(folder.replace("\\", "/"))
                self._scan()
                event.acceptProposedAction()
                self.status(u"Dossier déposé : sélectionne le mesh, puis ASSIGNER PAR TUILE.", "ok")

        def _browse(self):
            d = QtWidgets.QFileDialog.getExistingDirectory(self, u"Dossier des textures UDIM",
                                                           self.folder.text())
            if d:
                self.folder.setText(d)
                self._scan()

        def _scan(self):
            d = self.folder.text().strip()
            if not d:
                return
            prefs.set("smart_assign_udim_dir", d)
            remember_recent("udim_dir", d)
            tiles, base = udim_assign.scan_folder(d)
            self.s_tiles.set_value(len(tiles))
            if not self.base.text().strip() or self.base.property("auto"):
                self.base.setText(base)
                self.base.setProperty("auto", True)
            self.tiles_label.setText(u"  ".join(
                u"%d : %s" % (t, ", ".join(sorted(m))) for t, m in sorted(tiles.items())[:8])
                + (u" ..." if len(tiles) > 8 else u""))

        def _udim_assign(self):
            sel = cmds.ls(selection=True, long=True, type="transform") or []
            meshes = [s for s in sel if mesh_shapes(s)]
            if not meshes:
                self.status(u"Sélectionne le ou les meshes à texturer.", "warn")
                return
            made, faces, missing = udim_assign.assign(meshes, self.folder.text().strip(),
                                                      self.base.text().strip() or None)
            self.s_made.set_value(made)
            self.s_faces.set_value(faces)
            msg = u"%d shader(s) de tuile, %d face(s). Ctrl+Z pour annuler." % (made, faces)
            if missing:
                msg += u" Tuiles sans texture : %s." % ", ".join(str(t) for t in missing)
            self.status(msg, "warn" if missing else "ok")

        def _udim_reset(self):
            sel = cmds.ls(selection=True, long=True, type="transform") or []
            n = udim_assign.reset(sel)
            self.status(u"%d mesh(es) remis comme avant." % n if n else
                        u"Rien à remettre : sélectionne un mesh traité par tuile.", "ok" if n else "info")

    return AssignByName
