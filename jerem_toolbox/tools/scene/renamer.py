# -*- coding: utf-8 -*-
"""
Renamer - renommage en lot avec apercu AVANT -> APRES.

Les operations s'enchainent dans cet ordre (chaque bloc est optionnel) :
    1. Nettoyage   : pasted__, FBXASC, namespace, chiffres Maya (Barrel12)
    2. Nouveau nom : base + numero (Rock_01, Rock_02...)
    3. Chercher / remplacer (texte ou regex)
    4. Prefixe / suffixe (ajout ou retrait)
    5. Suffixe auto selon le type (_grp, _mesh, _lgt, _cam, _loc)
Les shapes peuvent suivre leur transform (<nom>Shape).

Remplace : prefix_suffix.py, remove_doubles.py, fix_shape_names.py.
"""
from __future__ import print_function

import re

import maya.cmds as cmds

from jerem_toolbox.core import naming, nomenclature
from jerem_toolbox.core.maya_utils import is_referenced, short_name, undo_chunk

TYPE_SUFFIX = {"group": "_grp", "mesh": "_mesh", "light": "_lgt",
               "camera": "_cam", "locator": "_loc", "curve": "_crv"}
KNOWN_SUFFIXES = tuple(set(TYPE_SUFFIX.values()) | {"_geo", "_GEO", "_GRP", "_MSH", "_msh"})


def node_kind(node):
    shapes = cmds.listRelatives(node, shapes=True, fullPath=True, noIntermediate=True) or []
    if not shapes:
        return "group"
    t = cmds.nodeType(shapes[0])
    if t == "mesh":
        return "mesh"
    if t in ("camera",):
        return "camera"
    if t in ("locator",):
        return "locator"
    if t in ("nurbsCurve", "bezierCurve"):
        return "curve"
    if cmds.objectType(shapes[0], isAType="light") or t.startswith("ai") and "Light" in t:
        return "light"
    return "other"


def compute(nodes, o):
    """[(node, ancien, nouveau)] selon les options o (dict)."""
    out = []
    regex = None
    conv = nomenclature.load()
    if o.get("find") and o.get("use_regex"):
        try:
            regex = re.compile(o["find"])
        except re.error as e:
            o["regex_error"] = str(e)   # affiche par l'UI, aucun renommage par regex
    for i, node in enumerate(nodes):
        old = short_name(node)
        ns = ""
        name = old
        if ":" in name:
            ns, name = name.rsplit(":", 1)
            ns += ":"
        # 1. nettoyage
        if o.get("clean_pasted"):
            name = naming.strip_pasted(name)
        if o.get("clean_fbx"):
            name = naming.decode_fbxasc(name)
            name = naming.legalize(name)
        if o.get("clean_digits"):
            name = naming.strip_trailing_digits(name, keep_padded=True)
        if o.get("strip_ns"):
            ns = ""
        # 2. nouveau nom
        if o.get("base"):
            num = o.get("start", 1) + i * o.get("step", 1)
            name = naming.numbered(o["base"], num, o.get("padding", 2))
        # 3. chercher / remplacer
        if o.get("find"):
            if regex is not None:
                name = regex.sub(o.get("replace", ""), name)
            elif not o.get("use_regex"):
                name = name.replace(o["find"], o.get("replace", ""))
        # 4. prefixe / suffixe
        if o.get("rm_prefix"):
            name = naming.remove_affix(name, prefix=o["rm_prefix"])
        if o.get("rm_suffix"):
            name = naming.remove_affix(name, suffix=o["rm_suffix"])
        if o.get("prefix"):
            name = naming.add_affix(name, prefix=o["prefix"])
        if o.get("suffix"):
            name = naming.add_affix(name, suffix=o["suffix"])
        # 5. ma nomenclature (Paramètres) : suffixes, variantes, numéros, SG = shader
        if o.get("auto_suffix"):
            kind = nomenclature.node_kind(node)
            if kind == "shading_group" and conv["rules"]["sg_matches"]:
                mats = cmds.listConnections(node + ".surfaceShader", source=True, destination=False) or []
                if mats:
                    name = nomenclature.sg_name(nomenclature.expected(mats[0], "material", conv), conv)
                    name = name.split(":")[-1]
                elif kind:
                    name = nomenclature.expected(name, kind, conv)
            elif kind:
                name = nomenclature.expected(name, kind, conv)
        name = naming.legalize(name) if name else old
        out.append((node, old, ns + name))
    return out


def apply(plan, rename_shapes=True):
    """Applique le plan. Les plus profonds d'abord pour garder les chemins valides."""
    done = 0
    with undo_chunk("jtbRenamer"):
        uuids = [(cmds.ls(n, uuid=True)[0], old, new) for n, old, new in plan
                 if cmds.objExists(n) and old != new]
        depth = {u: (cmds.ls(u, long=True) or [""])[0].count("|") for u, _, _ in uuids}
        for uid, old, new in sorted(uuids, key=lambda x: depth[x[0]], reverse=True):
            node = (cmds.ls(uid, long=True) or [None])[0]
            if node is None:
                continue
            try:
                cmds.rename(node, new)
                done += 1
            except RuntimeError as e:
                print("[Renamer] %s -> %s : %s" % (old, new, e))
        if rename_shapes:
            for uid, _, _ in uuids:
                node = (cmds.ls(uid, long=True) or [None])[0]
                if not node:
                    continue
                shapes = cmds.listRelatives(node, shapes=True, fullPath=True,
                                            noIntermediate=True) or []
                if len(shapes) == 1:
                    want = short_name(node).split(":")[-1] + "Shape"
                    if short_name(shapes[0]).split(":")[-1] != want:
                        try:
                            cmds.rename(shapes[0], want)
                        except RuntimeError:
                            pass
    return done


def collect(include_children, whole_scene_if_empty=True, shading=False):
    """Transforms à renommer (+ shaders et SG de ces objets si shading=True)."""
    if shading:
        roots = cmds.ls(selection=True, long=True, type="transform") or None
        return nomenclature.scene_nodes(roots, shading=True)
    sel = cmds.ls(selection=True, long=True, type="transform") or []
    if not sel and whole_scene_if_empty:
        sel = [n for n in cmds.ls(type="transform", long=True) or []
               if n not in ("|persp", "|top", "|front", "|side")]
    elif include_children and sel:
        kids = cmds.listRelatives(sel, allDescendents=True, fullPath=True,
                                  type="transform") or []
        sel = sel + [k for k in reversed(kids) if k not in sel]
    return [n for n in sel if not is_referenced(n) and cmds.nodeType(n) != "joint"]


# --------------------------------------------------------------------------- UI
def show():
    from jerem_toolbox import launcher
    from jerem_toolbox.core.qt import QtGui, QtWidgets
    from jerem_toolbox.ui import style
    from jerem_toolbox.ui.widgets import ToolDialog, big_button, button, label, row

    class Renamer(ToolDialog):
        TOOL_ID = "renamer"
        DEFAULT_SIZE = (640, 720)

        def build(self, layout):
            self.nodes = []
            self.plan = []
            self.whole = False
            top = QtWidgets.QHBoxLayout()
            self.children = QtWidgets.QCheckBox(u"Inclure les enfants")
            self.shapes = QtWidgets.QCheckBox(u"Renommer les shapes (<nom>Shape)")
            self.shapes.setChecked(True)
            self.shading = QtWidgets.QCheckBox(u"Shaders et SG")
            self.shading.setToolTip(u"Charge aussi les shaders et shading groups des objets (ou de la scène).")
            top.addWidget(self.children)
            top.addWidget(self.shapes)
            top.addWidget(self.shading)
            top.addStretch(1)
            top.addWidget(button(u"Charger la sélection", self.load, kind="primary",
                                 tip=u"Rien de sélectionné = toute la scène."))
            layout.addLayout(top)

            form_box = QtWidgets.QGroupBox(u"Opérations (dans l'ordre)")
            grid = QtWidgets.QGridLayout(form_box)
            grid.setVerticalSpacing(6)

            def le(ph=""):
                w = QtWidgets.QLineEdit()
                w.setPlaceholderText(ph)
                w.textChanged.connect(self.preview)
                return w

            def cb(text, tip=""):
                w = QtWidgets.QCheckBox(text)
                w.setToolTip(tip)
                w.toggled.connect(self.preview)
                return w

            self.c_pasted = cb(u"pasted__", u"Retire les préfixes du copier-coller Maya.")
            self.c_fbx = cb(u"FBXASC / caractères", u"Wall_07FBXASC04508 -> Wall_07_08")
            self.c_digits = cb(u"Chiffres Maya (Rock12)", u"Retire les chiffres collés ajoutés "
                               u"par Maya. Rock_01 et A01 sont gardés.")
            self.c_ns = cb(u"Namespace", u"Retire 'ns:' du nom.")
            grid.addWidget(label(u"1. Nettoyer", "h2", False), 0, 0)
            grid.addLayout(row(self.c_pasted, self.c_fbx, self.c_digits, self.c_ns, stretch=True), 0, 1, 1, 3)

            self.base = le(u"ex : Rock  ->  Rock_01, Rock_02...")
            self.start = QtWidgets.QSpinBox()
            self.start.setRange(0, 99999)
            self.start.setValue(1)
            self.pad = QtWidgets.QSpinBox()
            self.pad.setRange(1, 6)
            self.pad.setValue(2)
            self.step = QtWidgets.QSpinBox()
            self.step.setRange(1, 1000)
            self.step.setValue(1)
            for w in (self.start, self.pad, self.step):
                w.valueChanged.connect(self.preview)
            grid.addWidget(label(u"2. Nouveau nom", "h2", False), 1, 0)
            grid.addWidget(self.base, 1, 1)
            grid.addLayout(row(label(u"début", "dim", False), self.start, label(u"chiffres", "dim", False),
                               self.pad, label(u"pas", "dim", False), self.step), 1, 2, 1, 2)

            self.find = le(u"chercher")
            self.replace = le(u"remplacer par")
            self.regex = cb(u"regex")
            grid.addWidget(label(u"3. Remplacer", "h2", False), 2, 0)
            grid.addWidget(self.find, 2, 1)
            grid.addWidget(self.replace, 2, 2)
            grid.addWidget(self.regex, 2, 3)

            self.prefix = le(u"ajouter préfixe")
            self.suffix = le(u"ajouter suffixe")
            self.rm_prefix = le(u"retirer préfixe")
            self.rm_suffix = le(u"retirer suffixe")
            grid.addWidget(label(u"4. Affixes", "h2", False), 3, 0)
            grid.addWidget(self.prefix, 3, 1)
            grid.addWidget(self.suffix, 3, 2)
            grid.addWidget(self.rm_prefix, 4, 1)
            grid.addWidget(self.rm_suffix, 4, 2)

            conv = nomenclature.load()
            sufs = u"  ".join(conv["suffixes"][k] for k in ("group", "mesh", "light", "camera", "material",
                                                            "shading_group") if conv["suffixes"].get(k))
            self.auto = cb(u"Ma nomenclature : %s" % sufs,
                           u"Suffixes, variantes (_MAT -> _SH), numéros, SG = shader. Réglable dans Paramètres.")
            grid.addWidget(label(u"5. Convention", "h2", False), 5, 0)
            grid.addWidget(self.auto, 5, 1, 1, 2)
            grid.addWidget(button(u"Paramètres...", lambda: launcher.run_tool("settings"), kind="flat",
                                  tip=u"Choisir ses suffixes et ses règles (Paramètres > Nomenclature)."), 5, 3)
            layout.addWidget(form_box)

            self.table = QtWidgets.QTableWidget(0, 2)
            self.table.setHorizontalHeaderLabels([u"Avant", u"Après"])
            self.table.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Stretch)
            self.table.verticalHeader().setVisible(False)
            self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
            self.table.setAlternatingRowColors(True)
            layout.addWidget(self.table, 1)

            layout.addWidget(big_button(u"RENOMMER", self.apply, tip=u"Un seul Ctrl+Z annule tout."))
            layout.addLayout(row(button(u"Tout remettre à zéro", self.reset, kind="flat"), None))
            self.load()

        def options(self):
            return dict(clean_pasted=self.c_pasted.isChecked(), clean_fbx=self.c_fbx.isChecked(),
                        clean_digits=self.c_digits.isChecked(), strip_ns=self.c_ns.isChecked(),
                        base=self.base.text().strip(), start=self.start.value(),
                        padding=self.pad.value(), step=self.step.value(),
                        find=self.find.text(), replace=self.replace.text(),
                        use_regex=self.regex.isChecked(),
                        prefix=self.prefix.text().strip(), suffix=self.suffix.text().strip(),
                        rm_prefix=self.rm_prefix.text().strip(),
                        rm_suffix=self.rm_suffix.text().strip(),
                        auto_suffix=self.auto.isChecked())

        def load(self):
            self.whole = not cmds.ls(selection=True, type="transform")
            self.nodes = collect(self.children.isChecked(), shading=self.shading.isChecked())
            self.preview()
            self.status(u"%d objet(s) chargé(s)%s." % (
                len(self.nodes), "" if cmds.ls(selection=True) else u" (toute la scène)"))

        def preview(self, *_):
            plan = compute(self.nodes, self.options())
            self.plan = plan
            self.table.setRowCount(len(plan))
            news = [p[2] for p in plan]
            changed = 0
            for r, (node, old, new) in enumerate(plan):
                a = QtWidgets.QTableWidgetItem(old)
                b = QtWidgets.QTableWidgetItem(new)
                if new != old:
                    changed += 1
                    clash = news.count(new) > 1
                    b.setForeground(QtGui.QBrush(QtGui.QColor(
                        style.C["edit"] if clash else style.C["safe"])))
                    if clash:
                        b.setToolTip(u"Nom en double : Maya ajoutera un numéro.")
                else:
                    b.setForeground(QtGui.QBrush(QtGui.QColor(style.C["text_faint"])))
                self.table.setItem(r, 0, a)
                self.table.setItem(r, 1, b)
            opts = self.options()
            compute([], opts)
            if opts.get("regex_error"):
                self.status(u"Regex invalide : %s" % opts["regex_error"], "error")
            else:
                self.status(u"%d / %d nom(s) changeront." % (changed, len(plan)))

        def reset(self):
            for w in (self.base, self.find, self.replace, self.prefix, self.suffix,
                      self.rm_prefix, self.rm_suffix):
                w.clear()
            for w in (self.c_pasted, self.c_fbx, self.c_digits, self.c_ns, self.regex, self.auto):
                w.setChecked(False)
            self.preview()

        def apply(self):
            o = self.options()
            from jerem_toolbox.core import settings
            if self.whole and settings.get("confirm_whole_scene") and \
                    (o["base"] or o["prefix"] or o["suffix"] or o["find"] or o.get("auto_suffix")):
                from jerem_toolbox.core.maya_utils import confirm
                if not confirm(u"Renamer", u"Rien n'était sélectionné : ces opérations vont "
                               u"renommer TOUTE la scène (%d objets).\nContinuer ?" % len(self.plan)):
                    return
            n = apply(self.plan, self.shapes.isChecked())
            self.status(u"%d objet(s) renommé(s). Ctrl+Z pour annuler." % n, "ok")
            # la selection Maya suit les objets renommes : on recharge
            self.nodes = collect(self.children.isChecked(), shading=self.shading.isChecked())
            self.reset()

    return Renamer.launch()
