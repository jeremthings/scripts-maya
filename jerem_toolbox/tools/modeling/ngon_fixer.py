# -*- coding: utf-8 -*-
"""
NGon Fixer - trouve les n-gons (5 cotes et plus) et les convertit en quads.

    1. TROUVER        selectionne toutes les faces de 5+ cotes des objets choisis
                      (objets, groupe entier ou faces), avec un compteur.
    2. CONVERTIR      - n-gon CONVEXE (capuchons, cercles, couvercles) : un sommet central
                        pose sur la courbure + des quads autour ; impair = 1 triangle reste.
                      - n-gon CONCAVE (L, T, U, etoile, cadenas) : triangule puis regroupe
                        en quads (Quadrangulate de Maya), les triangles restants sont comptes.
    UV (tous les sets), shaders par face, aretes dures, nom, pivot, transform : gardes.
    Un seul Ctrl+Z pour toute l'operation.
"""
from __future__ import print_function

import maya.cmds as cmds

from jerem_toolbox.core.maya_utils import info, mesh_shapes, undo_chunk, warn
from jerem_toolbox.tools.modeling import topo

TOOL = "NGon Fixer"


def target_shapes():
    sel = cmds.ls(selection=True, long=True) or []
    shapes = []
    for s in sel:
        node = s.split(".")[0]
        for sh in (mesh_shapes(node) or []):
            if sh not in shapes and not cmds.getAttr(sh + ".intermediateObject"):
                shapes.append(sh)
    return shapes


def find(select=True):
    """{shape: [faces]} des n-gons ; les selectionne."""
    out = {}
    comps = []
    for sh in target_shapes():
        f = topo.ngons(sh)
        if f:
            out[sh] = f
            comps += ["%s.f[%d]" % (sh, i) for i in f]
    if select:
        if comps:
            cmds.select(comps, replace=True)
        info(u"%d n-gon(s) trouvé(s) sur %d objet(s)." % (len(comps), len(out)), TOOL)
    return out


def convert(rotation=0, follow_curvature=True, max_iter=10000):
    """Convertit tous les n-gons des objets selectionnes. Retourne (n-gons, quads, triangles)."""
    shapes = target_shapes()
    if not shapes:
        warn(u"Sélectionne un ou plusieurs objets (ou un groupe).", TOOL)
        return 0, 0, 0
    total = quads = tris = 0
    with undo_chunk("ngonFixer"):
        for sh in shapes:
            guard = 0
            while guard < max_iter:
                guard += 1
                faces = topo.ngons(sh)
                if not faces:
                    break
                f = faces[-1]                               # le dernier : indices stables
                verts, pts, nrms, fnorm = topo.face_data(sh, f)
                before_tris = cmds.polyEvaluate(sh, triangle=True)
                try:
                    if topo.is_convex(pts, fnorm):
                        _c, q, t = topo.poke_to_quads(sh, f, rotation, follow_curvature)
                        quads += q
                        tris += t
                    else:
                        before = cmds.polyEvaluate(sh, face=True)
                        topo.triangulate_quadrangulate(sh, f)
                        after = cmds.polyEvaluate(sh, face=True)
                        quads += max(after - before, 0)
                except RuntimeError as e:
                    print("[%s] %s.f[%d] : %s" % (TOOL, sh, f, e))
                    break
                total += 1
                if cmds.polyEvaluate(sh, triangle=True) == before_tris and f in topo.ngons(sh):
                    break                                   # aucun progres : on s'arrete
    cmds.select([cmds.listRelatives(s, parent=True, fullPath=True)[0] for s in shapes], replace=True)
    info(u"%d n-gon(s) converti(s)." % total, TOOL)
    return total, quads, tris


# =========================================================================== UI
def show():
    from jerem_toolbox.core.qt import QtCore, QtWidgets
    from jerem_toolbox.ui.widgets import ToolDialog, big_button, button, label, row, stat_box

    class NGonFixer(ToolDialog):
        TOOL_ID = "ngon_fixer"
        DEFAULT_SIZE = (360, 470)

        def build(self, layout):
            self.sel_label = label("", "faint")
            layout.addWidget(self.sel_label)
            b1 = button(u"1.  TROUVER LES N-GONS", self._find, tip=u"Sélectionne toutes les faces de 5 côtés et plus.")
            b1.setMinimumHeight(40)
            layout.addWidget(b1)
            layout.addWidget(big_button(u"2.  CONVERTIR EN QUADS", self._convert,
                                        tip=u"Un seul Ctrl+Z pour tout annuler."))
            self.s_found = stat_box(u"N-GONS TROUVÉS")
            self.s_done = stat_box(u"CONVERTIS")
            self.s_tris = stat_box(u"TRIANGLES RESTANTS")
            layout.addLayout(row(self.s_found, self.s_done, self.s_tris))
            box = QtWidgets.QGroupBox(u"Options")
            bv = QtWidgets.QVBoxLayout(box)
            self.curv = QtWidgets.QCheckBox(u"Suivre la courbure (sphère, cylindre...)")
            self.curv.setChecked(True)
            self.rot = QtWidgets.QCheckBox(u"Tourner le motif d'un cran")
            self.rot.setToolTip(u"Si les quads du centre ne suivent pas le flux des arêtes voisines.")
            bv.addWidget(self.curv)
            bv.addWidget(self.rot)
            layout.addWidget(box)
            layout.addWidget(label(u"Capuchons et cercles : quads autour d'un centre. Formes "
                                   u"creuses (L, T, U, étoile) : triangulées puis regroupées en quads.",
                                   "faint"))
            layout.addStretch(1)
            self._timer = QtCore.QTimer(self)
            self._timer.timeout.connect(self._update_sel)
            self._timer.start(700)
            self._update_sel()

        def _update_sel(self):
            try:
                n = len(target_shapes())
            except Exception:
                n = 0
            self.sel_label.setText(u"%d objet(s) mesh sélectionné(s)" % n if n else
                                   u"Sélectionne ton modèle (un, plusieurs, ou un groupe).")

        def _find(self):
            found = find(True)
            n = sum(len(v) for v in found.values())
            self.s_found.set_value(n)
            self.status(u"%d n-gon(s) sélectionné(s) : regarde-les, puis 2. CONVERTIR." % n,
                        "warn" if n else "ok")

        def _convert(self):
            total, q, t = convert(1 if self.rot.isChecked() else 0, self.curv.isChecked())
            self.s_done.set_value(total)
            self.s_tris.set_value(t)
            left = sum(len(topo.ngons(s)) for s in target_shapes())
            self.s_found.set_value(left)
            self.status(u"%d n-gon(s) convertis, %d triangle(s) restant(s), %d n-gon(s) restant(s). "
                        u"Ctrl+Z pour annuler." % (total, t, left), "ok" if not left else "warn")

        def closeEvent(self, e):
            self._timer.stop()
            super(NGonFixer, self).closeEvent(e)

    return NGonFixer.launch()
