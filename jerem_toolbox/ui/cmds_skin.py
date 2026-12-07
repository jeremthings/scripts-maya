# -*- coding: utf-8 -*-
"""
Habillage des outils intégrés qui ont encore une fenêtre Maya « cmds »
(Texture Builder, Material Unifier, Export par Asset, Thumb Cam...).

Le but : la MÊME tête que les fenêtres Qt de la toolbox, sans toucher au code de l'outil.

    [icône] Nom de l'outil                      [pastille] [?]
    | Quand : ...
    ... interface d'origine de l'outil, aux couleurs de la toolbox ...

Comment : le lanceur note les fenêtres Maya ouvertes AVANT l'outil ; après, chaque NOUVELLE
fenêtre reçoit :
    - une feuille de style « légère » : couleurs, bordures, coins arrondis, MAIS aucune
      taille / marge changée (les fenêtres cmds ont des hauteurs fixes, rien ne doit être coupé) ;
    - l'en-tête commun, posé dans la zone de menu de la fenêtre (setMenuWidget) : l'arbre des
      contrôles Maya n'est pas touché, donc les noms de contrôles de l'outil restent valides ;
    - le titre « Nom de l'outil - Jerem Toolbox ».
Si la fenêtre a déjà une barre de menus, l'en-tête n'est pas posé (on ne casse rien).
"""
from __future__ import print_function

SKIN_QSS = """
QWidget { color: %(text)s; }
QMainWindow, QMainWindow > QWidget { background: %(bg)s; }
QPushButton {
    background: #4A4A4A; border: 1px solid #555555; border-radius: 4px;
}
QPushButton:hover { background: #575757; border-color: #6A6A6A; }
QPushButton:pressed { background: #3A3A3A; }
QPushButton:disabled { color: #6F6F6F; background: #3A3A3A; }
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QTextEdit, QPlainTextEdit {
    background: #232323; border: 1px solid %(line)s; border-radius: 3px;
    selection-background-color: #3d6e63;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus { border-color: %(accent)s; }
QTreeView, QListView, QTableView, QTreeWidget, QListWidget, QTableWidget {
    background: #262626; alternate-background-color: #2C2C2C; border: 1px solid %(line)s;
    selection-background-color: #3d6e63;
}
QHeaderView::section { background: #303030; color: %(text_dim)s; border: none;
    border-right: 1px solid #262626; font-weight: 600; }
QCheckBox::indicator:checked, QRadioButton::indicator:checked { background: %(accent)s;
    border: 1px solid %(accent)s; }
QProgressBar::chunk { background: %(accent)s; }
QScrollBar::handle { background: #555555; border-radius: 4px; }
QSlider::groove:horizontal { height: 6px; background: #191919; border: 1px solid #6A6A6A; border-radius: 3px; }
QSlider::sub-page:horizontal { background: #3E9C86; border: 1px solid %(accent)s; border-radius: 3px; }
QSlider::add-page:horizontal { background: #191919; border: 1px solid #6A6A6A; border-radius: 3px; }
QSlider::handle:horizontal { width: 12px; margin: -4px 0; border-radius: 6px; background: #F0F0F0;
    border: 2px solid #2B2B2B; }
QSlider::handle:horizontal:hover { background: white; border-color: %(accent)s; }
"""


def _ptr(win):
    from jerem_toolbox.core.qt import maya_ui_pointer
    return maya_ui_pointer(win)


def open_windows():
    """{(nom, pointeur)} des fenêtres Maya ouvertes."""
    import maya.cmds as cmds
    out = set()
    for w in cmds.lsUI(windows=True) or []:
        p = _ptr(w)
        if p:
            out.add((w, p))
    return out


def header(tool, parent=None):
    """L'en-tête commun (même rendu que ToolDialog) dans un QWidget."""
    from jerem_toolbox.core.qt import QtCore, QtGui, QtWidgets
    from jerem_toolbox.ui import style
    from jerem_toolbox.ui.widgets import button, label, level_badge, show_help
    w = QtWidgets.QWidget(parent)
    w.setObjectName("jtbSkinHeader")
    w.setStyleSheet(style.QSS + "QWidget#jtbSkinHeader { background: %s; }" % style.C["bg"])
    v = QtWidgets.QVBoxLayout(w)
    v.setContentsMargins(10, 8, 10, 6)
    v.setSpacing(6)
    h = QtWidgets.QHBoxLayout()
    p = style.icon_path(tool.icon)
    if p:
        ic = QtWidgets.QLabel()
        ic.setPixmap(QtGui.QPixmap(p).scaled(30, 30, QtCore.Qt.KeepAspectRatio, QtCore.Qt.SmoothTransformation))
        h.addWidget(ic)
    col = QtWidgets.QVBoxLayout()
    col.setSpacing(0)
    col.addWidget(label(tool.name, "h1", wrap=False))
    from jerem_toolbox import registry
    q = label(registry.question(tool.id) or tool.short, "question")   # gabarit v0.16 : la question
    q.setToolTip(tool.short)
    col.addWidget(q)
    h.addLayout(col, 1)
    h.addWidget(level_badge(tool.level), 0, QtCore.Qt.AlignTop)
    hb = button("?", lambda: show_help(tool, w.window()), kind="flat", tip=u"Aide complète de l'outil")
    hb.setFixedWidth(28)
    h.addWidget(hb, 0, QtCore.Qt.AlignTop)
    v.addLayout(h)
    v.addWidget(label(u"<b>Quand :</b> " + tool.when, "when"))
    return w


def skin_window(win, tool):
    """Habille UNE fenêtre Maya. Retourne True si l'en-tête a été posé."""
    from jerem_toolbox.core.qt import QtWidgets, wrap
    from jerem_toolbox.ui import style
    p = _ptr(win)
    if not p:
        return False
    qw = wrap(p, QtWidgets.QWidget)
    if qw is None or qw.property("jtbSkinned"):
        return False
    qw.setProperty("jtbSkinned", True)
    qw.setStyleSheet(SKIN_QSS % style.C)
    qw.setWindowTitle(u"%s - Jerem Toolbox" % tool.name)
    if not qw.inherits("QMainWindow"):
        return False
    mw = wrap(p, QtWidgets.QMainWindow)
    current = mw.menuWidget()
    if current is not None and current.isVisible() and \
            (not hasattr(current, "actions") or current.actions()):
        return False                                  # vraie barre de menus : on ne la remplace pas
    mw.setMenuWidget(header(tool, mw))
    return True


def skin_new_windows(before, tool):
    """Habille les fenêtres apparues depuis `before` (open_windows() pris avant l'outil)."""
    n = 0
    try:
        for win, p in open_windows() - before:
            if skin_window(win, tool) is not None:
                n += 1
    except Exception as e:  # noqa - l'habillage ne doit jamais empêcher l'outil de marcher
        print("[Toolbox] habillage de la fenêtre impossible : %s" % e)
    return n
