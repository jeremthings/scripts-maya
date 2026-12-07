# -----------------------------------------------------------------------------
# Jerem Toolbox | Color Tags
# Categorie : setdress    Lancement : show()   (ou via la fenetre Toolbox)
# Origine   : Group Color (hello3.txt)
# Integration : auto-lancement retire, chemins/prefixes studio neutralises,
#               logique d'origine conservee. Doc : docs/TOOLS.md#color-tags
# -----------------------------------------------------------------------------
# Group Color - fichier 100% ASCII, compatible Python 2 et 3
from __future__ import print_function
import random
import colorsys
import functools
import maya.cmds as cmds
import maya.mel as mel

WIN = "anyGrpColorWin"
# Case « couleur outliner » de la fenêtre Qt (v0.16) ; None = ancienne fenêtre cmds (show_ui)
_STATE = {"outliner": None}

PALETTE = [
    (1.0, 0.2, 0.2), (1.0, 0.5, 0.1), (1.0, 0.85, 0.1), (0.6, 1.0, 0.2),
    (0.1, 0.85, 0.3), (0.1, 0.9, 0.8), (0.2, 0.6, 1.0), (0.2, 0.3, 1.0),
    (0.55, 0.25, 1.0), (0.9, 0.3, 1.0), (1.0, 0.4, 0.7), (1.0, 1.0, 1.0),
    (0.6, 0.6, 0.6), (0.3, 0.3, 0.3), (0.55, 0.35, 0.2), (0.0, 0.0, 0.0),
]

# Textes de l'UI avec accents en codes unicode (le fichier reste ASCII)
TXT_NO_SEL = u"Aucune s\u00e9lection"
TXT_SEL = u"S\u00e9lection : "
TXT_OUTL = u"Colorer aussi le nom dans l'outliner"
TXT_RANDOM = u"Random (1 couleur par objet s\u00e9lectionn\u00e9)"
TXT_RESET = u"Reset s\u00e9lection"
TXT_RM_OUTL = u"Enlever la couleur outliner (s\u00e9lection)"


# ================================================================ utils
def _short(n):
    return n.split("|")[-1]


def _get_sel(warn=True):
    sel = cmds.ls(selection=True, long=True, objectsOnly=True) or []
    sel = cmds.ls(sel, long=True, type="dagNode") or []
    out = []
    for n in sel:
        if n not in out:
            out.append(n)
    if not out and warn:
        cmds.warning("Selectionne un ou plusieurs objets.")
    return out


def _outliner_on():
    if _STATE["outliner"] is not None:
        return _STATE["outliner"]
    ctrl = WIN + "_outliner"
    if cmds.checkBox(ctrl, exists=True):
        return cmds.checkBox(ctrl, q=True, value=True)
    return True


def _clear_outliner(node):
    try:
        cmds.setAttr(node + ".useOutlinerColor", 0)
        return True
    except Exception:
        return False


def _set_color(node, rgb):
    r, g, b = float(rgb[0]), float(rgb[1]), float(rgb[2])
    try:
        cmds.setAttr(node + ".overrideEnabled", 1)
        cmds.setAttr(node + ".overrideRGBColors", 1)
        cmds.setAttr(node + ".overrideColorRGB", r, g, b)
    except Exception:
        cmds.warning("Impossible sur %s (attr locke ou display layer ?)" % _short(node))
        return False
    if _outliner_on():
        try:
            cmds.setAttr(node + ".useOutlinerColor", 1)
            cmds.setAttr(node + ".outlinerColor", r, g, b)
        except Exception:
            pass
    else:
        # case decochee : le nom dans l'outliner redevient normal
        _clear_outliner(node)
    return True


def _refresh_outliners():
    try:
        mel.eval("AEdagNodeCommonRefreshOutliners();")
    except Exception:
        pass
    try:
        for ed in cmds.lsUI(editors=True) or []:
            if cmds.outlinerEditor(ed, exists=True):
                cmds.outlinerEditor(ed, e=True, refresh=True)
    except Exception:
        pass


def _undo(func):
    @functools.wraps(func)
    def wrapper(*args):
        cmds.undoInfo(openChunk=True)
        try:
            return func(*args)
        finally:
            cmds.undoInfo(closeChunk=True)
            _refresh_outliners()
    return wrapper


def _distinct_colors(n):
    h = random.random()
    out = []
    for _ in range(n):
        h = (h + 0.618033988749895) % 1.0
        out.append(colorsys.hsv_to_rgb(h, random.uniform(0.6, 0.9), random.uniform(0.85, 1.0)))
    return out


def _update_label(*_):
    try:
        ctrl = WIN + "_info"
        if not cmds.text(ctrl, exists=True):
            return
        sel = _get_sel(warn=False)
        if not sel:
            txt = TXT_NO_SEL
        elif len(sel) == 1:
            txt = TXT_SEL + _short(sel[0])
        else:
            txt = TXT_SEL + u"%d objets" % len(sel)
        cmds.text(ctrl, e=True, label=txt)
    except Exception:
        pass


# ================================================================ actions
@_undo
def apply_color(rgb, *_):
    nodes = _get_sel()
    if nodes:
        ok = sum(1 for n in nodes if _set_color(n, rgb))
        print("Couleur appliquee sur %d objet(s)." % ok)


@_undo
def custom_color(*_):
    nodes = _get_sel()
    if not nodes:
        return
    cmds.colorEditor()
    if not cmds.colorEditor(q=True, result=True):
        return
    rgb = cmds.colorEditor(q=True, rgb=True)
    ok = sum(1 for n in nodes if _set_color(n, rgb))
    print("Couleur custom appliquee sur %d objet(s)." % ok)


@_undo
def random_colors(*_):
    nodes = _get_sel()
    if nodes:
        cols = _distinct_colors(len(nodes))
        ok = sum(1 for n, c in zip(nodes, cols) if _set_color(n, c))
        print("Random : %d objet(s) colorie(s)." % ok)


@_undo
def remove_outliner_color(*_):
    # Enleve seulement la couleur du nom dans l'outliner, garde le viewport
    nodes = _get_sel()
    if nodes:
        ok = sum(1 for n in nodes if _clear_outliner(n))
        print("Couleur outliner enlevee sur %d objet(s)." % ok)


@_undo
def reset(*_):
    nodes = _get_sel()
    for n in nodes:
        for attr in ("overrideRGBColors", "overrideEnabled", "useOutlinerColor"):
            try:
                cmds.setAttr(n + "." + attr, 0)
            except Exception:
                pass
    if nodes:
        print("Reset OK sur %d objet(s)." % len(nodes))


def toggle_wos(*_):
    panels = [p for p in (cmds.getPanel(visiblePanels=True) or [])
              if cmds.getPanel(typeOf=p) == "modelPanel"]
    if not panels:
        cmds.warning("Aucun viewport visible.")
        return
    state = not cmds.modelEditor(panels[0], q=True, wireframeOnShaded=True)
    for p in panels:
        cmds.modelEditor(p, e=True, wireframeOnShaded=state)
    print("Wireframe on shaded : %s" % ("ON" if state else "OFF"))


# ================================================================ UI
def show_ui():
    if cmds.window(WIN, exists=True):
        cmds.deleteUI(WIN)
    if cmds.windowPref(WIN, exists=True):
        cmds.windowPref(WIN, remove=True)

    cmds.window(WIN, title="Group Color", sizeable=False)
    cmds.columnLayout(adjustableColumn=True, rowSpacing=6, columnOffset=("both", 8))
    cmds.separator(height=4, style="none")

    cmds.text(WIN + "_info", label="", align="left", font="boldLabelFont")
    cmds.checkBox(WIN + "_outliner", label=TXT_OUTL, value=True)

    cmds.separator(height=6, style="in")
    cmds.gridLayout(numberOfColumns=8, cellWidthHeight=(31, 24))
    for rgb in PALETTE:
        cmds.button(label="", backgroundColor=rgb,
                    command=functools.partial(apply_color, rgb))
    cmds.setParent("..")

    cmds.button(label="Couleur custom...", height=28, command=custom_color)
    cmds.button(label=TXT_RANDOM, height=30,
                backgroundColor=(0.35, 0.5, 0.35), command=random_colors)

    cmds.separator(height=6, style="in")
    cmds.button(label="Toggle Wireframe on Shaded", height=28,
                backgroundColor=(0.35, 0.4, 0.55), command=toggle_wos)
    cmds.button(label=TXT_RM_OUTL, height=28,
                backgroundColor=(0.5, 0.45, 0.3), command=remove_outliner_color)
    cmds.button(label=TXT_RESET, height=28,
                backgroundColor=(0.55, 0.3, 0.3), command=reset)
    cmds.separator(height=6, style="none")

    cmds.showWindow(WIN)
    cmds.scriptJob(event=["SelectionChanged", _update_label], parent=WIN)
    _update_label()


def _hex(rgb):
    return "#%02X%02X%02X" % tuple(int(round(max(0.0, min(1.0, c)) * 255)) for c in rgb)


def selection_text(sel):
    """Libellé de la sélection (pur, testé hors Maya)."""
    if not sel:
        return TXT_NO_SEL
    if len(sel) == 1:
        return TXT_SEL + _short(sel[0])
    return TXT_SEL + u"%d objets" % len(sel)


def show():
    """Point d'entree Toolbox : fenêtre Qt au gabarit (v0.16). L'ancienne fenêtre reste : show_ui()."""
    from jerem_toolbox.core import prefs
    from jerem_toolbox.core.qt import QtCore, QtWidgets
    from jerem_toolbox.ui.widgets import ToolDialog, big_button, button, label, row

    class ColorTags(ToolDialog):
        TOOL_ID = "color_tags"
        DEFAULT_SIZE = (420, 430)

        def build(self, layout):
            self.info = label(TXT_NO_SEL, "h2", wrap=False)
            layout.addWidget(self.info)
            grid = QtWidgets.QGridLayout()
            grid.setSpacing(6)
            for i, rgb in enumerate(PALETTE):
                b = QtWidgets.QPushButton()
                b.setFixedHeight(30)
                b.setCursor(QtCore.Qt.PointingHandCursor)
                b.setToolTip(u"Appliquer cette couleur à la sélection")
                b.setStyleSheet("QPushButton{background:%s;border:1px solid #555;border-radius:5px;}"
                                "QPushButton:hover{border:2px solid #FFFFFF;}" % _hex(rgb))
                b.clicked.connect(lambda *_a, c=rgb: self._run(apply_color, c))
                grid.addWidget(b, i // 8, i % 8)
            layout.addLayout(grid)
            layout.addWidget(big_button(u"UNE COULEUR PAR OBJET (HASARD)", lambda: self._run(random_colors),
                                        tip=u"Couleurs bien distinctes, une par objet sélectionné."))
            layout.addLayout(row(button(u"Couleur au choix...", self._custom, kind="flat"),
                                 button(u"Wireframe on shaded", toggle_wos, kind="flat",
                                        tip=u"Bascule le fil de fer sur tous les viewports visibles."),
                                 None,
                                 button(u"Effacer", lambda: self._run(reset), kind="flat",
                                        tip=u"Enlève toutes les couleurs de la sélection (viewport + outliner).")))
            layout.addStretch(1)
            self.outl = self.add_more(TXT_OUTL)
            self.outl.setCheckable(True)
            self.outl.setChecked(bool(prefs.get("color_tags_outliner", True)))
            self.outl.toggled.connect(self._outl_changed)
            self._outl_changed(self.outl.isChecked())
            self.add_more(TXT_RM_OUTL, lambda: self._run(remove_outliner_color), separator=True)
            self._timer = QtCore.QTimer(self)
            self._timer.timeout.connect(self._update)
            self._timer.start(500)
            self._update()

        def _outl_changed(self, on):
            _STATE["outliner"] = bool(on)
            prefs.set("color_tags_outliner", bool(on))

        def _update(self):
            try:
                self.info.setText(selection_text(_get_sel(warn=False)))
            except Exception:
                pass

        def _run(self, func, *args):
            n = len(_get_sel(warn=False))
            if not n:
                self.status(u"Sélectionne d'abord un ou plusieurs objets.", "warn")
                return
            func(*args)
            self.status(u"%d objet(s) mis à jour. Ctrl+Z pour annuler." % n, "ok")

        def _custom(self):
            if not _get_sel(warn=False):
                self.status(u"Sélectionne d'abord un ou plusieurs objets.", "warn")
                return
            from jerem_toolbox.core.qt import QtGui
            c = QtWidgets.QColorDialog.getColor(QtGui.QColor("#4AA3FF"), self, u"Couleur au choix")
            if c.isValid():
                self._run(apply_color, (c.redF(), c.greenF(), c.blueF()))

        def closeEvent(self, e):
            self._timer.stop()
            _STATE["outliner"] = None
            super(ColorTags, self).closeEvent(e)

    return ColorTags.launch()
