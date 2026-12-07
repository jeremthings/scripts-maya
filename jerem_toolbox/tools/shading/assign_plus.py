# -*- coding: utf-8 -*-
"""
Assign+ - assigner ce qui est sélectionné, QUOI QU'IL ARRIVE (mieux que l'Hypershade).

    Sélectionne dans l'Hypershade : un shader, un shading group, OU des textures (file nodes),
    et dans le viewport / l'Outliner : des objets, des groupes ou des faces. Puis [ASSIGNER].

    - textures seules            -> un aiStandardSurface est créé (nom deviné, nomenclature),
                                    textures branchées au bon endroit, bons colorspaces ;
    - shader + textures          -> les textures sont branchées sur CE shader, puis assigné ;
    - Maya refuse (« Connection not made ») -> réparation automatique : déverrouillage, coupure
      des connexions de shading fantômes / emmêlées, passage par lambert1, puis la cible ;
    - SG de dôme / light, objet référencé -> refusé avec l'explication (rien n'est cassé).

Un seul Ctrl+Z pour tout. Le moteur (core/shading.py) sert aussi Smart Assign, Shader Library...

v0.16 : Assign+ est LA porte pour « mettre un shader ». Trois onglets :
    Sélection (ci-dessus) · Par nom / UDIM (Smart Assign) · Bibliothèque (Shader Library).
Les deux derniers restent aussi des outils à part (recherche, étagère, épingles).
"""
from __future__ import print_function

from jerem_toolbox.core import shading

TOOL = "Assign+"


def quick():
    """Sans fenêtre (barre Plus, raccourci, étagère) : assigne la sélection, message dans le viewport."""
    from jerem_toolbox.core.maya_utils import info, warn
    msg, level, report = shading.assign()
    for line in report:
        print(u"[%s] %s" % (TOOL, line))
    (info if level == "ok" else warn)(msg, TOOL)
    return level != "error"


MODES = [("select", u"Sélection"), ("by_name", u"Par nom / UDIM"), ("library", u"Bibliothèque")]
MODE_PREF = "assign_plus_mode"
TIPS = [u"Ce qui est sélectionné (shader / SG / textures) sur les objets ou faces sélectionnés, "
        u"quoi qu'il arrive.",
        u"Smart Assign : chaque shader sur le mesh du même nom, ou un shader par tuile UDIM.",
        u"Shader Library : tes shaders rangés, importés et assignés en un clic."]


def mode_index(mode):
    """Index d'onglet d'un mode ("select", "by_name", "library") ; inconnu = 0."""
    for i, (m, _t) in enumerate(MODES):
        if m == mode:
            return i
    return 0


def show(mode=None):
    import maya.cmds as cmds
    from jerem_toolbox.core import prefs
    from jerem_toolbox.core.qt import QtCore, QtWidgets
    from jerem_toolbox.ui.widgets import ToolDialog, big_button, label, row, stat_box

    class AssignPlus(ToolDialog):
        TOOL_ID = "assign_plus"
        DEFAULT_SIZE = (640, 600)

        def build(self, outer):
            self.modes = QtWidgets.QTabWidget()
            self.modes.setDocumentMode(True)
            outer.addWidget(self.modes, 1)
            page = QtWidgets.QWidget()
            layout = QtWidgets.QVBoxLayout(page)
            layout.setContentsMargins(0, 10, 0, 0)
            layout.setSpacing(10)
            self.modes.addTab(page, MODES[0][1])
            self._embedded = {}
            for m, text in MODES[1:]:
                self.modes.addTab(QtWidgets.QWidget(), text)
            for i, tip in enumerate(TIPS):
                self.modes.setTabToolTip(i, tip)
            self.modes.currentChanged.connect(self._on_mode)
            self._build_select(layout)

        def _on_mode(self, i):
            """Les onglets Par nom / Bibliothèque ne sont construits qu'au premier clic (ouverture rapide)."""
            mode = MODES[i][0]
            prefs.set(MODE_PREF, mode)
            if i == 0 or mode in self._embedded:
                return
            self.loading(0, 1, u"Ouverture de « %s »..." % MODES[i][1])
            try:
                if mode == "by_name":
                    from jerem_toolbox.tools.shading.assign_by_name import dialog_class
                else:
                    from jerem_toolbox.tools.shading.shader_library import dialog_class
                panel = dialog_class()(self, embedded=True)
                self._embedded[mode] = panel
                self.modes.blockSignals(True)
                self.modes.removeTab(i)
                self.modes.insertTab(i, panel, MODES[i][1])
                self.modes.setTabToolTip(i, TIPS[i])
                self.modes.setCurrentIndex(i)
                self.modes.blockSignals(False)
            finally:
                self.loading(1, 1)

        def _build_select(self, layout):
            layout.addWidget(label(u"1. Hypershade : sélectionne le shader, le shading group ou les "
                                   u"textures.   2. Viewport : ajoute (Shift) les objets ou les faces.", "faint"))
            self.s_src = stat_box(u"SOURCE")
            self.s_tgt = stat_box(u"CIBLES")
            layout.addLayout(row(self.s_src, self.s_tgt))
            self.src_label = label(u"", "dim")
            self.tgt_label = label(u"", "dim")
            layout.addWidget(self.src_label)
            layout.addWidget(self.tgt_label)
            layout.addWidget(big_button(u"ASSIGNER (FORCÉ)", self._assign,
                                        tip=u"Assigne ; si Maya refuse, répare puis réassigne. Un seul Ctrl+Z."))
            # réglages (gabarit v0.16) : rangés dans « ⋯ », tous cochés par défaut = le cas normal
            self.repair = self.add_more(u"Réparer si Maya refuse (connexions fantômes, verrous, lambert1)")
            self.rebuild = self.add_more(u"Dernier recours : reconstruire le mesh (copie propre, même nom)",
                                         tip=u"Seulement si tout le reste a échoué : le mesh est remplacé par "
                                             u"une copie propre (même nom, parent, position, UV). Pas sur les "
                                             u"instances.")
            self.from_tex = self.add_more(u"Textures seules : créer un aiStandardSurface")
            for act in (self.repair, self.rebuild, self.from_tex):
                act.setCheckable(True)
                act.setChecked(True)
            self.add_more(u"Remettre la sélection sur lambert1 (réparer)", self._reset, separator=True,
                          tip=u"Coupe les assignations cassées des objets sélectionnés et les pose sur "
                              u"lambert1, pour repartir propre.")
            self.add_more(u"Démêler les assignations (entier + par face)", self._untangle,
                          tip=u"Objets branchés à la fois en entier ET par face : garde le par-face, "
                              u"retire le reste.")
            self.report = QtWidgets.QListWidget()
            self.report.addItem(u"Le détail de la dernière assignation s'affichera ici.")
            self.report.addItem(u"Maya refuse encore ? ⋯ > Remettre sur lambert1, ou Démêler.")
            layout.addWidget(self.report, 1)
            self._timer = QtCore.QTimer(self)
            self._timer.timeout.connect(self._update)
            self._timer.start(600)
            self._update()

        def _update(self):
            try:
                targets, mats, sgs, texs, refused = shading.classify_selection()
            except Exception:
                return
            if sgs:
                src = sgs[0] + (u" + %d texture(s)" % len(texs) if texs else u"")
                prob = shading.surface_problem(sgs[0])
                if prob:
                    src = u"⚠ " + prob
            elif mats:
                src = mats[0] + (u" + %d texture(s) à brancher" % len(texs) if texs else u"")
            elif texs:
                src = u"%d texture(s) -> nouveau shader" % len(texs)
            else:
                src = u"rien (sélectionne un shader, un SG ou des textures)"
            faces = len([t for t in targets if ".f[" in t])
            self.s_src.set_value(len(sgs) + len(mats) + len(texs))
            self.s_tgt.set_value(len(targets))
            self.src_label.setText(u"Source : " + src)
            self.tgt_label.setText(u"Cibles : %d objet(s)%s%s" % (
                len(targets) - faces, u", %d sélection(s) de faces" % faces if faces else u"",
                (u"  ·  ignoré : " + u", ".join(n.split("|")[-1] for n, _w in refused)) if refused else u""))

        def _show_report(self, lines):
            self.report.clear()
            for line in lines or [u"(rien à signaler)"]:
                self.report.addItem(line)

        def _assign(self):
            msg, level, report = shading.assign(repair=self.repair.isChecked(),
                                                create_from_textures=self.from_tex.isChecked(),
                                                rebuild=self.rebuild.isChecked())
            self._show_report(report)
            self.status(msg, level)

        def _reset(self):
            from jerem_toolbox.core.maya_utils import undo_chunk
            targets = shading.classify_selection()[0]
            report = []
            with undo_chunk("assignPlusReset"):
                for t in {shading._shape_and_comps(x) for x in targets}:
                    try:
                        shading.repair_shape(t, report)
                    except RuntimeError as e:
                        report.append(u"%s" % e)
            self._show_report(report)
            self.status(u"%d objet(s) remis sur lambert1. Ctrl+Z pour annuler." % len(set(targets)), "ok")

        def _untangle(self):
            from jerem_toolbox.core.maya_utils import undo_chunk
            sel = cmds.ls(selection=True, long=True, type="transform") or None
            shapes = None
            if sel:
                shapes = [s for s in cmds.listRelatives(sel, allDescendents=True, fullPath=True, type="mesh") or []]
            bad = shading.tangled_shapes(shapes)
            with undo_chunk("assignPlusUntangle"):
                n = shading.fix_tangled(bad)
            self.status(u"%d objet(s) emmêlé(s), %d connexion(s) en trop retirée(s)." % (len(bad), n),
                        "ok" if bad else "info")

        def closeEvent(self, e):
            self._timer.stop()
            super(AssignPlus, self).closeEvent(e)

    dlg = AssignPlus.launch()
    want = mode_index(mode if mode else prefs.get(MODE_PREF, "select"))
    if want:
        dlg.modes.setCurrentIndex(want)
    return dlg
