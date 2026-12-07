# -----------------------------------------------------------------------------
# Jerem Toolbox | Asset Layout
# Categorie : setdress    Lancement : show()   (ou via la fenetre Toolbox)
# Origine   : Maya Prep -> Asset Layout v1.0 (hello3.txt)
# Integration : auto-lancement retire, chemins/prefixes studio neutralises,
#               logique d'origine conservee. Doc : docs/TOOLS.md#asset-layout
# -----------------------------------------------------------------------------
"""
=============================================================================
Maya Prep -> Asset Layout   v1.0   (Maya 2022)
=============================================================================

Aligne les assets sur un axe pour les reviewer un par un.

Quoi aligner :
  - plusieurs groupes selectionnes  -> ces groupes
  - UN SEUL groupe selectionne      -> ses enfants directs
    (ex : selectionne "QuaiScene", chaque asset _grp est place)

Le layout deplace uniquement les transforms choisis (jamais les shapes, la
hierarchie ne change pas). La position d'origine (translate local) est
sauvegardee dans l'attribut "mpLayoutOrig" a la PREMIERE mise en ligne, donc
tu peux relancer le layout (autre axe / autre ecart) puis [Restaurer].

  [Aligner]       tri par nom, bords a bords + ecart, pose sur Y=0
  [Restaurer]     remet les positions d'origine
  [<] [>]         selectionne + cadre l'asset precedent / suivant
=============================================================================
"""

import re
import maya.cmds as cmds

WINDOW = "MAYAPREP_ASSET_LAYOUT"
VERSION = "1.0"
ORIG_ATTR = "mpLayoutOrig"
AXES = ("X", "Y", "Z")

_STATE = {"index": -1}


# =========================================================================
# HELPERS
# =========================================================================

def _natural_key(path):
    short = path.split("|")[-1]
    return [int(t) if t.isdigit() else t.lower()
            for t in re.split(r"(\d+)", short)]


def _has_mesh(node):
    return bool(cmds.listRelatives(node, allDescendents=True, fullPath=True,
                                   type="mesh"))


def _child_groups(node):
    kids = cmds.listRelatives(node, children=True, fullPath=True,
                              type="transform") or []
    return [k for k in kids if _has_mesh(k)]


def collect_assets():
    sel = cmds.ls(selection=True, long=True, type="transform") or []
    if not sel:
        return [], "Rien de selectionne."
    if len(sel) == 1:
        kids = _child_groups(sel[0])
        if len(kids) >= 2:
            return sorted(kids, key=_natural_key), None
    assets = [s for s in sel if _has_mesh(s)]
    if not assets:
        return [], "Aucun mesh dans la selection."
    return sorted(assets, key=_natural_key), None


def saved_assets():
    """Tous les transforms deja mis en ligne (attribut present)."""
    nodes = cmds.ls(type="transform", long=True) or []
    return [n for n in nodes if cmds.attributeQuery(ORIG_ATTR, node=n,
                                                    exists=True)]


def bbox(node):
    return cmds.exactWorldBoundingBox(node)  # xmin ymin zmin xmax ymax zmax


def save_original(node):
    if cmds.attributeQuery(ORIG_ATTR, node=node, exists=True):
        return
    t = cmds.getAttr(node + ".translate")[0]
    cmds.addAttr(node, longName=ORIG_ATTR, dataType="string")
    cmds.setAttr(node + "." + ORIG_ATTR,
                 "%r,%r,%r" % tuple(t), type="string")


def _unlock_translate(node):
    for a in ("tx", "ty", "tz"):
        if cmds.getAttr("%s.%s" % (node, a), lock=True):
            cmds.setAttr("%s.%s" % (node, a), lock=False)


# =========================================================================
# ACTIONS
# =========================================================================

def layout(axis, gap, ground=True, center_other=True):
    assets, err = collect_assets()
    if err:
        cmds.warning(err)
        return
    ai = AXES.index(axis)
    cmds.undoInfo(openChunk=True, chunkName="MayaPrep_AssetLayout")
    try:
        for n in assets:
            save_original(n)
            _unlock_translate(n)

        cursor = 0.0
        for n in assets:
            bb = bbox(n)
            lo, hi = bb[ai], bb[3 + ai]
            delta = [0.0, 0.0, 0.0]
            delta[ai] = cursor - lo
            for k in range(3):
                if k == ai:
                    continue
                if k == 1 and ground:
                    delta[1] = -bb[1]
                elif center_other and k != 1:
                    delta[k] = -(bb[k] + bb[3 + k]) * 0.5
            cmds.move(delta[0], delta[1], delta[2], n,
                      relative=True, worldSpace=True)
            cursor += (hi - lo) + gap

        _STATE["index"] = -1
        cmds.select(assets, replace=True)
        cmds.viewFit(fitFactor=0.95)
        print("[AssetLayout] %d asset(s) alignes sur %s (ecart %s)"
              % (len(assets), axis, gap))
        return len(assets)
    finally:
        cmds.undoInfo(closeChunk=True)


def restore():
    nodes = saved_assets()
    if not nodes:
        cmds.warning("Rien a restaurer.")
        return
    cmds.undoInfo(openChunk=True, chunkName="MayaPrep_AssetRestore")
    try:
        for n in nodes:
            raw = cmds.getAttr(n + "." + ORIG_ATTR) or ""
            try:
                tx, ty, tz = [float(v) for v in raw.split(",")]
            except ValueError:
                cmds.warning("Valeur illisible sur %s" % n)
                continue
            _unlock_translate(n)
            cmds.setAttr(n + ".translate", tx, ty, tz, type="double3")
            cmds.deleteAttr(n, attribute=ORIG_ATTR)
        _STATE["index"] = -1
        print("[AssetLayout] %d asset(s) restaure(s)." % len(nodes))
        return len(nodes)
    finally:
        cmds.undoInfo(closeChunk=True)


def step(direction, axis, label_ctrl=None):
    nodes = saved_assets()
    if not nodes:
        cmds.warning("Lance d'abord [Aligner].")
        return
    ai = AXES.index(axis)
    nodes.sort(key=lambda n: bbox(n)[ai])
    idx = _STATE["index"]
    if idx < 0 or idx >= len(nodes):
        # reprend sur l'asset selectionne s'il y en a un
        sel = cmds.ls(selection=True, long=True) or []
        if len(sel) == 1 and sel[0] in nodes:
            idx = nodes.index(sel[0])
        else:
            idx = -1 if direction > 0 else 0
    idx = (idx + direction) % len(nodes)
    _STATE["index"] = idx
    node = nodes[idx]
    cmds.select(node, replace=True)
    cmds.viewFit(fitFactor=0.8)
    short = node.split("|")[-1]
    if label_ctrl and cmds.text(label_ctrl, exists=True):
        cmds.text(label_ctrl, edit=True,
                  label="%d / %d   %s" % (idx + 1, len(nodes), short))
    print("[AssetLayout] %d/%d  %s" % (idx + 1, len(nodes), short))
    return u"%d / %d   %s" % (idx + 1, len(nodes), short)


# =========================================================================
# UI
# =========================================================================

def launch():
    if cmds.window(WINDOW, exists=True):
        cmds.deleteUI(WINDOW)
    cmds.window(WINDOW, title="Asset Layout %s" % VERSION,
                widthHeight=(300, 260))
    cmds.columnLayout(adjustableColumn=True, rowSpacing=6,
                      columnOffset=("both", 10))
    cmds.text(label="", height=4)
    cmds.text(label="Selectionne les groupes (ou le groupe parent) :",
              align="left")

    axis_rc = cmds.radioButtonGrp(numberOfRadioButtons=3, label="Axe",
                                  labelArray3=AXES, select=1,
                                  columnWidth4=(40, 60, 60, 60))
    gap_f = cmds.floatSliderGrp(label="Ecart", field=True, value=100.0,
                                minValue=0.0, maxValue=1000.0,
                                fieldMaxValue=1000000.0, precision=1,
                                columnWidth3=(40, 70, 150))
    ground_cb = cmds.checkBox(label="Poser sur Y = 0", value=True)
    center_cb = cmds.checkBox(label="Centrer sur les autres axes", value=True)

    def cur_axis():
        return AXES[cmds.radioButtonGrp(axis_rc, q=True, select=True) - 1]

    cmds.button(label="Aligner", height=32,
                command=lambda *_a: layout(
                    cur_axis(),
                    cmds.floatSliderGrp(gap_f, q=True, value=True),
                    cmds.checkBox(ground_cb, q=True, value=True),
                    cmds.checkBox(center_cb, q=True, value=True)))
    cmds.button(label="Restaurer les positions", height=26,
                command=lambda *_a: restore())
    cmds.separator(height=6, style="in")

    name_t = cmds.text(label="-", align="center")
    cmds.rowLayout(numberOfColumns=2, adjustableColumn=1,
                   columnWidth2=(135, 135))
    cmds.button(label="<  Precedent", height=30,
                command=lambda *_a: step(-1, cur_axis(), name_t))
    cmds.button(label="Suivant  >", height=30,
                command=lambda *_a: step(+1, cur_axis(), name_t))
    cmds.setParent("..")
    cmds.showWindow(WINDOW)


def show():
    """Point d'entree Toolbox : fenêtre Qt au gabarit (v0.16). L'ancienne reste : launch()."""
    from jerem_toolbox.core import prefs
    from jerem_toolbox.core.qt import QtWidgets
    from jerem_toolbox.ui.widgets import ToolDialog, big_button, button, label, row

    class AssetLayout(ToolDialog):
        TOOL_ID = "asset_layout"
        DEFAULT_SIZE = (440, 420)

        def build(self, lay):
            lay.addWidget(label(u"Sélectionne les groupes à aligner, ou UN groupe parent (ses enfants "
                                u"seront alignés).", "faint"))
            self.axis = QtWidgets.QComboBox()
            self.axis.addItems(list(AXES))
            self.axis.setCurrentIndex(AXES.index(prefs.get("asset_layout_axis", "X")))
            self.gap = QtWidgets.QDoubleSpinBox()
            self.gap.setRange(0.0, 1000000.0)
            self.gap.setDecimals(1)
            self.gap.setSingleStep(10.0)
            self.gap.setValue(float(prefs.get("asset_layout_gap", 100.0)))
            self.gap.setToolTip(u"Espace entre deux assets (unités de la scène).")
            lay.addLayout(row(label(u"Axe", "dim", False), self.axis, None,
                              label(u"Écart", "dim", False), self.gap))
            lay.addWidget(big_button(u"ALIGNER", self._layout,
                                     tip=u"Trie par nom, bords à bords + écart. Positions d'origine gardées."))
            self.name = label(u"—", "h2", wrap=False)
            lay.addLayout(row(button(u"◀  Précédent", lambda: self._step(-1), kind="flat"),
                              self.name, None,
                              button(u"Suivant  ▶", lambda: self._step(1), kind="flat")))
            lay.addWidget(button(u"Restaurer les positions d'origine", self._restore, kind="flat",
                                 tip=u"Remet chaque asset aligné là où il était avant le premier ALIGNER."))
            lay.addStretch(1)
            self.ground = self.add_option(u"Poser sur Y = 0", True, prefs.get("asset_layout_ground", True),
                                          on_change=lambda on: prefs.set("asset_layout_ground", on))
            self.center = self.add_option(u"Centrer sur les autres axes", True, prefs.get("asset_layout_center", True),
                                          on_change=lambda on: prefs.set("asset_layout_center", on))

        def _axis(self):
            return AXES[self.axis.currentIndex()]

        def _layout(self):
            prefs.set("asset_layout_axis", self._axis())
            prefs.set("asset_layout_gap", self.gap.value())
            n = layout(self._axis(), self.gap.value(), self.ground.isChecked(), self.center.isChecked())
            if n:
                self.status(u"%d asset(s) alignés sur %s. Ctrl+Z pour annuler, ou Restaurer." % (n, self._axis()),
                            "ok")
            else:
                self.status(u"Rien à aligner : sélectionne des groupes avec des meshes.", "warn")

        def _restore(self):
            n = restore()
            self.status(u"%d asset(s) remis en place." % n if n else u"Rien à restaurer.",
                        "ok" if n else "info")

        def _step(self, d):
            txt = step(d, self._axis())
            if txt:
                self.name.setText(txt)
            else:
                self.status(u"Lance d'abord ALIGNER.", "warn")

    return AssetLayout.launch()
