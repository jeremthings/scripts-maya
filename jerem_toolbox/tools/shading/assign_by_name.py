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
        for suf in MESH_SUFFIXES:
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
            try:
                cmds.sets(meshes, edit=True, forceElement=sg)
                n += len(meshes)
            except RuntimeError as e:
                print("[%s] %s : %s" % (TOOL, sg, e))
    info(u"%d mesh(es) assigné(s)." % n, TOOL)
    return n


def show():
    from jerem_toolbox.core.qt import QtGui, QtWidgets
    from jerem_toolbox.ui import style
    from jerem_toolbox.ui.widgets import ToolDialog, button, row

    class AssignByName(ToolDialog):
        TOOL_ID = "assign_by_name"
        DEFAULT_SIZE = (640, 520)

        def build(self, layout):
            self.plan = []
            self.only_sel = QtWidgets.QCheckBox(u"Chercher seulement dans la sélection")
            layout.addLayout(row(self.only_sel, None,
                                 button(u"Analyser", self.refresh, kind="primary")))
            self.table = QtWidgets.QTableWidget(0, 3)
            self.table.setHorizontalHeaderLabels([u"Shader", u"Meshes trouvés", u"État"])
            hh = self.table.horizontalHeader()
            hh.setSectionResizeMode(QtWidgets.QHeaderView.ResizeToContents)
            hh.setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
            self.table.verticalHeader().setVisible(False)
            self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
            self.table.setAlternatingRowColors(True)
            layout.addWidget(self.table, 1)
            layout.addLayout(row(None, button(u"Assigner", self.apply, kind="primary",
                                              tip=u"Un seul Ctrl+Z annule tout.")))
            self.refresh()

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

    return AssignByName.launch()
