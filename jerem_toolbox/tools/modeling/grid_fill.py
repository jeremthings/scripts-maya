# -*- coding: utf-8 -*-
"""
Grid Fill - boucher un trou (boucle d'aretes ouverte) avec des quads propres.

    1. Selectionne UNE arete du bord du trou (ou toute la boucle).
    2. [AUTO FILL] ou Quad / Triangle : le trou est rempli, APERCU EN DIRECT.
    3. Regle : Segments (anneaux de quads), Rotation (sens du motif central),
       Offset (bombe / creuse le centre), Relax (lisse les nouveaux sommets).
    4. [VALIDER] fusionne les sommets du bord et termine.

Construction : Fill Hole natif -> anneaux par extrusion inset (Segments) -> centre en
quads (sommet central pose sur la courbure, un rayon sur deux). Triangle = eventail.
Chaque reglage refait le remplissage : l'ancien est annule seulement si c'est bien
NOTRE derniere operation (garde-fou : jamais d'annulation d'un geste de l'artiste).
"""
from __future__ import print_function

import math

import maya.cmds as cmds

from jerem_toolbox.core.maya_utils import info, warn
from jerem_toolbox.tools.modeling import topo

TOOL = "Grid Fill"
CHUNK = "jtbGridFill"
_SESSION = {"shape": None, "edges": None, "active": False}


def _border_loop():
    """(shape, [aretes du bord]) depuis la selection (une arete suffit)."""
    edges = cmds.filterExpand(cmds.ls(selection=True, flatten=True) or [], selectionMask=32) or []
    if not edges:
        return None, None
    node = edges[0].split(".")[0]
    shape = (cmds.listRelatives(node, shapes=True, fullPath=True, noIntermediate=True) or [node])[0]
    eid = int(edges[0].split("[")[-1].rstrip("]"))
    if len(edges) == 1:
        loop = cmds.polySelect(shape, edgeBorder=eid, noSelection=True) or []
        ids = sorted(set(loop))
    else:
        ids = sorted({int(e.split("[")[-1].rstrip("]")) for e in edges})
    return shape, ids


def auto_segments(n_edges):
    """Nombre d'anneaux qui garde des quads reguliers : ~ un anneau pour 8 aretes de bord."""
    return max(0, int(round(n_edges / 8.0)) - 1)


def hole_radius(points):
    """Rayon moyen du trou (distance moyenne des sommets du bord a leur centre)."""
    k = len(points) or 1
    cx = sum(p[0] for p in points) / k
    cy = sum(p[1] for p in points) / k
    cz = sum(p[2] for p in points) / k
    return sum(math.sqrt((p[0] - cx) ** 2 + (p[1] - cy) ** 2 + (p[2] - cz) ** 2) for p in points) / k


def _fill(shape, edge_ids, mode="quad", segments=0, rotation=0, offset=0.0, relax=0):
    before_v = cmds.polyEvaluate(shape, vertex=True)
    before_f = cmds.polyEvaluate(shape, face=True)
    cmds.polyCloseBorder(["%s.e[%d]" % (shape, e) for e in edge_ids], constructionHistory=False)
    face = cmds.polyEvaluate(shape, face=True) - 1
    if face < before_f:
        raise RuntimeError(u"Aucun trou fermé : sélectionne une arête de BORD.")
    _verts, pts, _n, fnorm = topo.face_data(shape, face)
    radius = hole_radius(pts)
    if mode == "triangle":
        cmds.polyPoke("%s.f[%d]" % (shape, face), constructionHistory=False)
        center = before_v                                   # polyPoke ajoute UN sommet, en dernier
        if offset:
            p = cmds.pointPosition("%s.vtx[%d]" % (shape, center), world=True)
            d = offset * radius
            cmds.xform("%s.vtx[%d]" % (shape, center), worldSpace=True,
                       translation=(p[0] + fnorm[0] * d, p[1] + fnorm[1] * d, p[2] + fnorm[2] * d))
    else:
        for _i in range(int(segments)):
            cmds.polyExtrudeFacet("%s.f[%d]" % (shape, face), keepFacesTogether=True,
                                  offset=radius / (segments + 1.5), constructionHistory=False)
        topo.poke_to_quads(shape, face, rotation, True, offset * radius)
    new_v = list(range(before_v, cmds.polyEvaluate(shape, vertex=True)))
    if relax and new_v:
        cmds.polyAverageVertex(["%s.vtx[%d]" % (shape, v) for v in new_v], iterations=int(relax),
                               constructionHistory=False)
    return face


def fill(mode="quad", segments=None, rotation=0, offset=0.0, relax=0, rebuild=False):
    """Remplit (ou refait l'apercu). segments=None -> automatique."""
    if rebuild and _SESSION["active"]:
        if cmds.undoInfo(query=True, undoName=True) == CHUNK:
            cmds.undo()
        else:
            _SESSION["active"] = False          # l'artiste a fait autre chose : on ne touche a rien
            return None
        shape, edges = _SESSION["shape"], _SESSION["edges"]
    else:
        shape, edges = _border_loop()
        if not shape:
            warn(u"Sélectionne une arête du bord du trou (mode Edge).", TOOL)
            return None
    if segments is None:
        segments = auto_segments(len(edges))
    cmds.undoInfo(openChunk=True, chunkName=CHUNK)
    try:
        _fill(shape, edges, mode, segments, rotation, offset, relax)
    finally:
        cmds.undoInfo(closeChunk=True)
    _SESSION.update({"shape": shape, "edges": edges, "active": True})
    cmds.select(cmds.listRelatives(shape, parent=True, fullPath=True)[0], replace=True)
    return segments


def commit(distance=0.0005):
    """Fusionne les sommets du bord et termine la session."""
    shape = _SESSION.get("shape")
    _SESSION["active"] = False
    if shape and cmds.objExists(shape):
        cmds.polyMergeVertex(shape, distance=distance, alwaysMergeTwoVertices=False,
                             constructionHistory=False)
        info(u"Remplissage validé.", TOOL)


def cancel():
    if _SESSION["active"] and cmds.undoInfo(query=True, undoName=True) == CHUNK:
        cmds.undo()
    _SESSION["active"] = False


# =========================================================================== UI
def show():
    from jerem_toolbox.core.qt import QtWidgets
    from jerem_toolbox.ui.widgets import ToolDialog, big_button, button, label, row

    class GridFill(ToolDialog):
        TOOL_ID = "grid_fill"
        DEFAULT_SIZE = (360, 520)

        def build(self, layout):
            for t in (u"1. Sélectionne une arête du bord du trou (mode Edge)",
                      u"2. AUTO FILL, Quad ou Triangle",
                      u"3. Règle (aperçu en direct), puis VALIDER",
                      u"Clavier : + / - segments · [ ] offset · R rotation · Entrée valider · Échap annuler"):
                layout.addWidget(label(t, "faint"))
            layout.addWidget(big_button(u"AUTO FILL", lambda: self._fill("quad", auto=True),
                                        tip=u"Quads, nombre d'anneaux choisi selon la taille du trou."))
            layout.addLayout(row(button(u"▦ Quad", lambda: self._fill("quad")),
                                 button(u"▲ Triangle", lambda: self._fill("triangle"))))
            g = QtWidgets.QGridLayout()
            self.sl = {}
            for r, (key, txt, lo, hi, dec, tip) in enumerate((
                    ("segments", u"Segments", 0, 10, 0, u"Nombre d'anneaux de quads autour du centre."),
                    ("offset", u"Offset", -1.0, 1.0, 2, u"Bombe (+) ou creuse (-) le centre."),
                    ("relax", u"Relax", 0, 10, 0, u"Lisse les nouveaux sommets."))):
                lb = label(txt, wrap=False)
                lb.setToolTip(tip)
                sp = QtWidgets.QDoubleSpinBox() if dec else QtWidgets.QSpinBox()
                sp.setRange(lo, hi)
                if dec:
                    sp.setDecimals(dec)
                    sp.setSingleStep(0.05)
                sp.setToolTip(tip)
                sp.valueChanged.connect(lambda *_: self._live())
                g.addWidget(lb, r, 0)
                g.addWidget(sp, r, 1)
                self.sl[key] = sp
            g.setColumnStretch(1, 1)
            layout.addLayout(g)
            self.rot = QtWidgets.QCheckBox(u"Tourner le motif d'un cran")
            self.rot.setToolTip(u"Si les quads du centre ne suivent pas le flux des arêtes voisines.")
            self.rot.toggled.connect(lambda *_: self._live())
            layout.addWidget(self.rot)
            self.mode = "quad"
            ok = button(u"✔  VALIDER (MERGE VERTEX)", self._commit, kind="primary",
                        tip=u"Fusionne les sommets du bord et termine l'aperçu.")
            ok.setMinimumHeight(36)
            layout.addWidget(ok)
            layout.addLayout(row(button(u"Annuler le remplissage", self._cancel, kind="flat"), None))
            layout.addStretch(1)
            self._busy = False

        def _params(self):
            return dict(rotation=1 if self.rot.isChecked() else 0, segments=int(self.sl["segments"].value()),
                        offset=float(self.sl["offset"].value()), relax=int(self.sl["relax"].value()))

        def _fill(self, mode, auto=False):
            self.mode = mode
            p = self._params()
            seg = fill(mode, None if auto else p["segments"], p["rotation"], p["offset"], p["relax"])
            if seg is not None:
                self._busy = True
                self.sl["segments"].setValue(seg)
                self._busy = False
                self.status(u"Aperçu %s (%d anneau(x)). Règle, puis VALIDER." % (mode, seg), "ok")

        def _live(self):
            if self._busy or not _SESSION["active"]:
                return
            p = self._params()
            r = fill(self.mode, p["segments"], p["rotation"], p["offset"], p["relax"], rebuild=True)
            if r is None:
                self.status(u"Aperçu arrêté (tu as modifié la scène entre temps).", "warn")

        def keyPressEvent(self, e):
            """Clavier, sans viser les champs : + / - segments, [ ] offset, R rotation,
            Entrée valider, Échap annuler."""
            k = e.key()
            from jerem_toolbox.core.qt import QtCore as _Qc
            step = {_Qc.Qt.Key_Plus: 1, _Qc.Qt.Key_Equal: 1, _Qc.Qt.Key_Minus: -1}.get(k)
            if step:
                self.sl["segments"].setValue(self.sl["segments"].value() + step)
            elif k in (_Qc.Qt.Key_BracketRight, _Qc.Qt.Key_BracketLeft):
                d = 0.05 if k == _Qc.Qt.Key_BracketRight else -0.05
                self.sl["offset"].setValue(self.sl["offset"].value() + d)
            elif k == _Qc.Qt.Key_R:
                self.rot.setChecked(not self.rot.isChecked())
            elif k in (_Qc.Qt.Key_Return, _Qc.Qt.Key_Enter):
                self._commit()
            elif k == _Qc.Qt.Key_Escape and _SESSION["active"]:
                self._cancel()                        # sinon Échap ferme la fenêtre, comme partout
            else:
                super(GridFill, self).keyPressEvent(e)

        def _commit(self):
            commit()
            self.status(u"Validé. Ctrl+Z annule le remplissage.", "ok")

        def _cancel(self):
            cancel()
            self.status(u"Remplissage annulé.", "info")

    return GridFill.launch()
