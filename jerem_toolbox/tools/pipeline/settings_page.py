# -*- coding: utf-8 -*-
"""
Paramètres - la page qui adapte la toolbox à TES habitudes (nomenclature, colorspaces,
hiérarchie, sécurité, dossiers, export, interface), et la passe de nettoyage des noms.

Construite à partir du registre core/settings.py : chaque réglage dit à quoi il sert et
quels outils le suivent. Enregistrement immédiat, pas de bouton « Appliquer ».
"""
from __future__ import print_function

import copy

TOOL = "Paramètres"

SAMPLES = [("Rock_MAT", "material"), ("RockSG", "shading_group"), ("rock_geo1", "mesh"),
           ("Barrel_A", "group"), ("Crate_mesh_mesh", "mesh"), ("Key_light", "light"),
           ("pCube1", "mesh"), ("Lamp_v_1_GRP", "group")]

PRESETS = [  # (nom, suffixes changés)
    (u"Ma nomenclature : _SH / _SG / _grp / _mesh", {"material": "_SH", "shading_group": "_SG",
                                                     "group": "_grp", "mesh": "_mesh"}),
    (u"Classique : _MAT / _SG / _grp / _geo", {"material": "_MAT", "shading_group": "_SG",
                                                "group": "_grp", "mesh": "_geo"}),
    (u"Substance / jeu : _mtl / _SG / _GRP / _MSH", {"material": "_mtl", "shading_group": "_SG",
                                                       "group": "_GRP", "mesh": "_MSH"}),
    (u"Sans suffixe de shader : SG seulement", {"material": "", "shading_group": "SG"}),
]


def choose_suffix(conv, kind, new):
    """Choisit `new` comme suffixe du type : l'ancien devient une variante reconnue (pur, testé)."""
    conv = copy.deepcopy(conv)
    old = conv["suffixes"].get(kind, "")
    aliases = [a for a in conv["aliases"].get(kind, []) if a != new]
    if old and old != new and old not in aliases:
        aliases.insert(0, old)
    conv["suffixes"][kind] = new
    conv["aliases"][kind] = aliases
    return conv


# =========================================================================== passe de nettoyage
def sanitize_dialog(parent=None, roots=None, shading=True):
    """Aperçu de la passe de nettoyage des noms (cases à cocher), puis renommage en un Ctrl+Z."""
    import maya.cmds as cmds
    from jerem_toolbox.core import nomenclature, settings
    from jerem_toolbox.core.qt import QtCore, QtGui, QtWidgets, qexec
    from jerem_toolbox.ui import style
    from jerem_toolbox.ui.widgets import big_button, button, label, row
    if roots is None:
        roots = cmds.ls(selection=True, long=True, type="transform") or None
    if not roots and settings.get("confirm_whole_scene"):
        from jerem_toolbox.core.maya_utils import confirm
        if not confirm(TOOL, u"Rien n'est sélectionné : la passe va porter sur TOUTE la scène.\n"
                             u"Tu verras la liste avant de renommer. Continuer ?", ok=u"Voir la liste"):
            return 0
    rows = nomenclature.plan(nomenclature.scene_nodes(roots, shading=shading))
    dlg = QtWidgets.QDialog(parent)
    dlg.setObjectName("jtbDialog")
    dlg.setStyleSheet(style.QSS)
    dlg.setWindowTitle(u"Passe de nettoyage des noms")
    dlg.resize(760, 520)
    v = QtWidgets.QVBoxLayout(dlg)
    v.addWidget(label(u"%d nom(s) ne suivent pas ta nomenclature %s. Décoche ce que tu veux garder." % (
        len(rows), u"dans la sélection" if roots else u"dans la scène"), "dim"))
    table = QtWidgets.QTableWidget(len(rows), 4)
    table.setHorizontalHeaderLabels([u"Type", u"Avant", u"Après", u"Pourquoi"])
    hh = table.horizontalHeader()
    hh.setSectionResizeMode(QtWidgets.QHeaderView.ResizeToContents)
    hh.setSectionResizeMode(3, QtWidgets.QHeaderView.Stretch)
    table.verticalHeader().setVisible(False)
    table.setAlternatingRowColors(True)
    for i, (_n, kind, old, new, probs) in enumerate(rows):
        t = QtWidgets.QTableWidgetItem(nomenclature.KIND_LABEL.get(kind, kind))
        t.setFlags(QtCore.Qt.ItemIsEnabled | QtCore.Qt.ItemIsUserCheckable)
        t.setCheckState(QtCore.Qt.Checked)
        table.setItem(i, 0, t)
        table.setItem(i, 1, QtWidgets.QTableWidgetItem(old))
        b = QtWidgets.QTableWidgetItem(new)
        b.setForeground(QtGui.QBrush(QtGui.QColor(style.C["safe"])))
        b.setFlags(QtCore.Qt.ItemIsEnabled | QtCore.Qt.ItemIsEditable)
        b.setToolTip(u"Double-clic pour corriger ce nom à la main.")
        table.setItem(i, 2, b)
        why = QtWidgets.QTableWidgetItem(u", ".join(m for _c, m in probs))
        why.setForeground(QtGui.QBrush(QtGui.QColor(style.C["text_dim"])))
        table.setItem(i, 3, why)
    v.addWidget(table, 1)
    v.addWidget(big_button(u"RENOMMER LES NOMS COCHÉS", dlg.accept, tip=u"Un seul Ctrl+Z annule tout."))
    v.addLayout(row(button(u"Tout cocher", lambda: [table.item(r, 0).setCheckState(QtCore.Qt.Checked)
                                                    for r in range(table.rowCount())], kind="flat"),
                    button(u"Tout décocher", lambda: [table.item(r, 0).setCheckState(QtCore.Qt.Unchecked)
                                                      for r in range(table.rowCount())], kind="flat"),
                    None, button(u"Annuler", dlg.reject, kind="flat")))
    if not rows or not qexec(dlg):
        return 0
    keep = []
    for i, r in enumerate(rows):
        if table.item(i, 0).checkState() == QtCore.Qt.Checked:
            keep.append((r[0], r[1], r[2], table.item(i, 2).text().strip() or r[3], r[4]))
    return nomenclature.apply(keep)


# =========================================================================== UI
def show(section=None):
    from jerem_toolbox import launcher
    from jerem_toolbox.core import nomenclature, settings, settings_io
    from jerem_toolbox.core.qt import QtCore, QtWidgets
    from jerem_toolbox.ui.widgets import ToolDialog, big_button, button, label, row

    class Settings(ToolDialog):
        TOOL_ID = "settings"
        DEFAULT_SIZE = (860, 680)

        def build(self, layout):
            split = QtWidgets.QHBoxLayout()
            self.nav = QtWidgets.QListWidget()
            self.nav.setFixedWidth(190)
            self.pages = QtWidgets.QStackedWidget()
            for sid, title, intro in settings.SECTIONS:
                self.nav.addItem(title)
                self.pages.addWidget(self._page(sid, title, intro))
            self.nav.currentRowChanged.connect(self.pages.setCurrentIndex)
            split.addWidget(self.nav)
            split.addWidget(self.pages, 1)
            layout.addLayout(split, 1)
            ids = [s[0] for s in settings.SECTIONS]
            self.nav.setCurrentRow(ids.index(section) if section in ids else 0)

        # ------------------------------------------------------ pages
        def _page(self, sid, title, intro):
            scroll = QtWidgets.QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
            scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
            host = QtWidgets.QWidget()
            host.setObjectName("jtbPage")
            v = QtWidgets.QVBoxLayout(host)
            v.setContentsMargins(10, 0, 6, 6)
            v.addWidget(label(title, "h1", wrap=False))
            v.addWidget(label(intro, "faint"))
            if sid == "nomenclature":
                self._nomenclature(v)
            elif sid == "backup":
                self._backup(v)
            else:
                for s in settings.section_settings(sid):
                    self._setting(v, s)
                if sid == "hierarchy":
                    v.addLayout(row(button(u"Vérifier la scène maintenant", self._verify_hierarchy, kind="primary"),
                                    button(u"Ouvrir Scene Setup", lambda: launcher.run_tool("scene_setup"),
                                           kind="flat"), None))
            v.addStretch(1)
            scroll.setWidget(host)
            return scroll

        def _used_by(self, s):
            from jerem_toolbox import registry
            names = [registry.get_tool(t).name for t in s.used_by if registry.get_tool(t)]
            return u"Utilisé par : " + u" · ".join(names) if names else u""

        def _setting(self, v, s):
            box = QtWidgets.QVBoxLayout()
            box.setSpacing(2)
            cur = settings.get(s.key)
            if s.kind == "bool":
                w = QtWidgets.QCheckBox(s.label)
                w.setChecked(bool(cur))
                w.toggled.connect(lambda val, s=s: self._save(s, bool(val)))
                box.addWidget(w)
            else:
                lab = label(s.label, "dim", False)
                if s.kind == "choice":
                    w = QtWidgets.QComboBox()
                    for val, txt in settings.choices(s.key):
                        w.addItem(txt, val)
                    w.setCurrentIndex(max(0, w.findData(cur)))
                    w.activated.connect(lambda _i, w=w, s=s: self._save(s, w.currentData()))
                    box.addLayout(row(lab, w, None))
                elif s.kind == "int":
                    w = QtWidgets.QSpinBox()
                    w.setRange(1, 8)
                    w.setValue(int(cur or s.default))
                    w.valueChanged.connect(lambda val, s=s: self._save(s, int(val)))
                    box.addLayout(row(lab, w, None))
                elif s.kind == "path":
                    w = QtWidgets.QLineEdit(cur or u"")
                    w.setPlaceholderText(u"(par défaut)")
                    w.editingFinished.connect(lambda w=w, s=s: self._save(s, w.text().strip()))
                    pick = button(u"...", lambda w=w, s=s: self._pick(w, s), kind="flat", tip=u"Choisir le dossier")
                    box.addWidget(lab)
                    box.addLayout(row(w, pick))
                elif s.kind == "action":
                    w = button(s.label + u"...", lambda s=s: self._action(s), kind="flat")
                    box.addLayout(row(w, None))
            if s.help:
                box.addWidget(label(s.help, "faint"))
            used = self._used_by(s)
            if used:
                u = label(used, "faint")
                u.setStyleSheet("color:#5E9C8E;")
                box.addWidget(u)
            box.addSpacing(8)
            v.addLayout(box)

        def _save(self, s, value):
            settings.set(s.key, value)
            self.status(u"Enregistré : %s." % s.label, "ok")

        def _pick(self, w, s):
            d = QtWidgets.QFileDialog.getExistingDirectory(self, s.label, w.text())
            if d:
                w.setText(d)
                self._save(s, d)

        def _action(self, s):
            if s.key == "usage_reset":
                from jerem_toolbox.core import usage
                usage.reset()
                self.status(u"Statistiques d'usage effacées. Rouvre la toolbox pour tout revoir.", "ok")
                return
            if s.key == "shelf_reset":
                from jerem_toolbox.core import shortcuts
                n = shortcuts.install_default_shelf()
                self.status(u"%d bouton(s) remis sur l'étagère JeremToolbox." % n, "ok")
                return
            if s.key == "texture_suffixes":
                from jerem_toolbox.tools.shading import texture_manager
                texture_manager.edit_suffixes_dialog(self, lambda n: self.status(
                    u"%d suffixe(s) de textures enregistré(s)." % n, "ok"))

        def _verify_hierarchy(self):
            from jerem_toolbox.tools.scene import scene_setup
            data, res = scene_setup.verify()
            if data is None:
                self.status(u"Hiérarchie de référence introuvable.", "warn")
                return
            n = len(res["missing"]) + len(res["extra_roots"]) + len(res["root_meshes"])
            self.status(u"« %s » : %d groupe(s) manquant(s), %d groupe(s) racine hors preset, %d mesh(es) à "
                        u"la racine." % (data.get("name"), len(res["missing"]), len(res["extra_roots"]),
                                          len(res["root_meshes"])), "warn" if n else "ok")

        # ------------------------------------------------------ nomenclature
        def _nomenclature(self, v):
            self.conv = nomenclature.load()
            self.preset = QtWidgets.QComboBox()
            self.preset.addItem(u"Préréglage...", None)
            for i, (name, _s) in enumerate(PRESETS):
                self.preset.addItem(name, i)
            self.preset.activated.connect(lambda *_: self._apply_preset())
            v.addLayout(row(label(u"Partir de", "dim", False), self.preset, None))
            v.addWidget(label(u"SUFFIXES", "section"))
            self.table = QtWidgets.QTableWidget(len(nomenclature.KINDS), 3)
            self.table.setHorizontalHeaderLabels([u"Type", u"Mon suffixe", u"Variantes reconnues (renommées)"])
            hh = self.table.horizontalHeader()
            hh.setSectionResizeMode(0, QtWidgets.QHeaderView.ResizeToContents)
            hh.setSectionResizeMode(1, QtWidgets.QHeaderView.ResizeToContents)
            hh.setSectionResizeMode(2, QtWidgets.QHeaderView.Stretch)
            self.table.verticalHeader().setVisible(False)
            self.table.verticalHeader().setDefaultSectionSize(30)   # v0.17.1 : champs plus écrasés
            self.table.setMinimumHeight(30 * len(nomenclature.KINDS) + 32)
            self.combos = {}
            self.alias_edits = {}
            for r, (kind, lab) in enumerate(nomenclature.KINDS):
                it = QtWidgets.QTableWidgetItem(lab)
                it.setFlags(QtCore.Qt.ItemIsEnabled)
                self.table.setItem(r, 0, it)
                cb = QtWidgets.QComboBox()
                cb.setEditable(True)
                cb.setMinimumWidth(110)
                cb.setToolTip(u"Choisis dans la liste ou tape le tien. L'ancien devient une variante "
                              u"reconnue (il sera renommé par la passe de nettoyage).")
                cb.activated.connect(lambda _i, k=kind, cb=cb: self._choose(k, cb.currentText()))
                cb.lineEdit().editingFinished.connect(lambda k=kind, cb=cb: self._choose(k, cb.currentText()))
                self.table.setCellWidget(r, 1, cb)
                ed = QtWidgets.QLineEdit()
                ed.setToolTip(u"Séparées par des virgules. Ces suffixes sont reconnus et remplacés par le tien.")
                ed.editingFinished.connect(lambda k=kind, ed=ed: self._aliases(k, ed.text()))
                self.table.setCellWidget(r, 2, ed)
                self.combos[kind] = cb
                self.alias_edits[kind] = ed
            v.addWidget(self.table)
            v.addWidget(label(u"RÈGLES", "section"))
            grid = QtWidgets.QGridLayout()
            self.rule_cbs = {}
            for i, (key, txt) in enumerate(nomenclature.RULE_LABELS):
                cb = QtWidgets.QCheckBox(txt)
                cb.toggled.connect(lambda val, k=key: self._rule(k, val))
                grid.addWidget(cb, i, 0)       # une règle par ligne : plus de texte coupé à droite
                self.rule_cbs[key] = cb
            v.addLayout(grid)
            self.pad = QtWidgets.QSpinBox()
            self.pad.setRange(1, 6)
            self.pad.valueChanged.connect(lambda val: self._set_conv("padding", int(val)))
            v.addLayout(row(label(u"Chiffres des numéros", "dim", False), self.pad,
                            label(u"(2 : Rock_01, 3 : Rock_001)", "faint", False), None))
            v.addWidget(label(u"EXEMPLES (en direct)", "section"))
            self.examples = label(u"", "dim")
            self.examples.setTextFormat(QtCore.Qt.RichText)
            v.addWidget(self.examples)
            v.addWidget(big_button(u"LANCER LA PASSE DE NETTOYAGE", self._sanitize,
                                   tip=u"Sélection (sinon toute la scène) : liste des noms à corriger, "
                                       u"tu coches, un seul Ctrl+Z."))
            self.shading_cb = QtWidgets.QCheckBox(u"Shaders et SG compris")
            self.shading_cb.setChecked(True)
            v.addLayout(row(self.shading_cb, None,
                            button(u"Défauts", self._defaults, kind="flat"),
                            button(u"Importer...", self._import_conv, kind="flat"),
                            button(u"Exporter...", self._export_conv, kind="flat")))
            self._fill_conv()

        def _fill_conv(self):
            c = self.conv
            for kind, cb in self.combos.items():
                cb.blockSignals(True)
                cb.clear()
                cur = c["suffixes"].get(kind, "")
                for opt in [cur] + [a for a in c["aliases"].get(kind, []) if a != cur] + [u""]:
                    if cb.findText(opt) < 0:
                        cb.addItem(opt)
                cb.setCurrentText(cur)
                cb.setItemText(cb.count() - 1, u"")
                cb.blockSignals(False)
                ed = self.alias_edits[kind]
                ed.blockSignals(True)
                ed.setText(u", ".join(c["aliases"].get(kind, [])))
                ed.blockSignals(False)
            for k, cb in self.rule_cbs.items():
                cb.blockSignals(True)
                cb.setChecked(c["rules"].get(k, False))
                cb.blockSignals(False)
            self.pad.blockSignals(True)
            self.pad.setValue(c["padding"])
            self.pad.blockSignals(False)
            self._examples()

        def _examples(self):
            lines = []
            for name, kind in SAMPLES:
                new = nomenclature.expected(name, kind, self.conv)
                col = "#6CC17A" if new != name else "#A8A8A8"
                lines.append(u"%s &nbsp;→&nbsp; <span style='color:%s'><b>%s</b></span>" % (name, col, new))
            self.examples.setText(u"<br>".join(lines))

        def _store(self, msg):
            self.conv = nomenclature.clean(self.conv)
            nomenclature.save(self.conv)
            self._fill_conv()
            self.status(msg + u" Les outils suivent tout de suite ; la passe de nettoyage corrige l'existant.", "ok")

        def _choose(self, kind, text):
            text = (text or u"").strip()
            if text == self.conv["suffixes"].get(kind, ""):
                return
            self.conv = choose_suffix(self.conv, kind, text)
            self._store(u"%s : %s." % (nomenclature.KIND_LABEL[kind], text or u"aucun suffixe"))

        def _aliases(self, kind, text):
            self.conv["aliases"][kind] = [a.strip() for a in text.split(",") if a.strip()]
            self._store(u"Variantes de %s enregistrées." % nomenclature.KIND_LABEL[kind].lower())

        def _rule(self, key, val):
            self.conv["rules"][key] = bool(val)
            self._store(u"Règle mise à jour.")

        def _set_conv(self, key, val):
            self.conv[key] = val
            self._store(u"Numérotation sur %d chiffres." % val)

        def _apply_preset(self):
            i = self.preset.currentData()
            if i is None:
                return
            for kind, suf in PRESETS[i][1].items():
                self.conv = choose_suffix(self.conv, kind, suf)
            self.preset.setCurrentIndex(0)
            self._store(u"Préréglage « %s » appliqué." % PRESETS[i][0])

        def _defaults(self):
            self.conv = nomenclature.clean(nomenclature.DEFAULT)
            self._store(u"Nomenclature remise par défaut.")

        def _export_conv(self):
            import os
            from jerem_toolbox.core import prefs
            p, _f = QtWidgets.QFileDialog.getSaveFileName(
                self, u"Exporter la nomenclature", os.path.join(prefs.user_dir(), "nomenclature.json"),
                "JSON (*.json)")
            if p:
                settings_io.write_json(p, self.conv)
                self.status(u"Nomenclature exportée : %s" % p, "ok")

        def _import_conv(self):
            p, _f = QtWidgets.QFileDialog.getOpenFileName(self, u"Importer une nomenclature", "", "JSON (*.json)")
            if not p:
                return
            doc = settings_io.read_json(p, {}) or {}
            if doc.get("format") != nomenclature.FORMAT:
                self.status(u"Ce fichier n'est pas une nomenclature de la toolbox.", "error")
                return
            self.conv = nomenclature.clean(doc)
            self._store(u"Nomenclature importée.")

        def _sanitize(self):
            n = sanitize_dialog(self, shading=self.shading_cb.isChecked())
            self.status(u"%d nom(s) remis à ta nomenclature. Ctrl+Z pour annuler." % n if n else
                        u"Rien renommé.", "ok" if n else "info")

        # ------------------------------------------------------ sauvegarde
        def _backup(self, v):
            v.addWidget(big_button(u"EXPORTER MES RÉGLAGES (JSON)", self._export_all,
                                   tip=u"Nomenclature, paramètres, favoris, presets, dossiers..."))
            v.addLayout(row(button(u"Importer des réglages...", self._import_all, kind="primary"),
                            None, button(u"Tout remettre par défaut...", self._reset_all, kind="danger")))
            v.addWidget(label(u"L'import fusionne : ce qui n'est pas dans le fichier est gardé. Les "
                              u"favoris et récents sont propres à chaque poste et ne sont pas exportés.",
                              "faint"))

        def _export_all(self):
            msg = settings_io.export_dialog(self)
            if msg:
                self.status(msg, "ok")

        def _import_all(self):
            msg = settings_io.import_dialog(self)
            if msg:
                self.status(msg, "ok")

        def _reset_all(self):
            from jerem_toolbox.core.maya_utils import confirm
            if confirm(TOOL, u"Remettre TOUS les paramètres et la nomenclature par défaut ?\n"
                             u"(Favoris, récents et presets d'outils sont gardés.)", ok=u"Remettre par défaut"):
                settings.reset()
                self.status(u"Paramètres remis par défaut. Rouvre cette page pour les voir.", "ok")

    return Settings.launch()
