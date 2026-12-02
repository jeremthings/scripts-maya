# -*- coding: utf-8 -*-
"""
Fenetre principale de la Jerem Toolbox (dockable dans Maya).

    [logo] JEREM TOOLBOX v1.0      [recherche.............] [Checklists] [Doc] [Recharger]
    [Scene Doctor] [Save +1] [History] [Freeze] [Pivot centre] [Pivot bas] [Noms] [Isoler] ...
    +-------------+-----------------------------------------------------------+
    | * Favoris   |  Scene & Clean - diagnostiquer et nettoyer...              |
    | > Scene     |  [icone] Scene Doctor                  SUR   [*] [?]      |
    | > Set Dress |          Scanne la scene, liste les problemes...           |
    | > Shading   |  [icone] Renamer ...                                       |
    | > Lighting  |                                                            |
    | > Pipeline  |                                                            |
    +-------------+-----------------------------------------------------------+
    | Quand l'utiliser : (texte de l'outil survole)                            |

Clic sur une carte = lance l'outil. Etoile = favori. ? = aide complete.
"""
from __future__ import print_function

import os
import unicodedata
import webbrowser

import maya.cmds as cmds

import jerem_toolbox
from jerem_toolbox import launcher, registry
from jerem_toolbox.core import prefs
from jerem_toolbox.core.qt import QActionGroup, QShortcut, QtCore, QtGui, QtWidgets, qexec
from jerem_toolbox.ui import style
from jerem_toolbox.ui.widgets import level_badge, show_help

try:
    from maya.app.general.mayaMixin import MayaQWidgetDockableMixin
    _DOCKABLE = not getattr(MayaQWidgetDockableMixin, "_FAKE", False)
except ImportError:  # hors Maya
    class MayaQWidgetDockableMixin(object):
        pass
    _DOCKABLE = False

WINDOW_NAME = "JeremToolboxMain"
CONTROL_NAME = WINDOW_NAME + "WorkspaceControl"
FAV_KEY = "favorites"

MAIN_QSS = style.QSS + """
QWidget#jtbHeader { background: #232323; border-bottom: 1px solid #1A1A1A; }
QLabel#appTitle { font-size: 14px; font-weight: 700; letter-spacing: 1px; }
QLabel#appVersion { color: #7A7A7A; font-size: 11px; }
QLineEdit#search { background: #1E1E1E; border-radius: 12px; padding: 5px 12px; }
QWidget#quickBar { background: #262626; border-bottom: 1px solid #1A1A1A; }
QToolButton#quick {
    background: transparent; border: 1px solid transparent; border-radius: 6px;
    padding: 3px 2px; color: #CFCFCF; font-size: 10px;
}
QToolButton#quick:hover { background: #3A3A3A; border-color: #505050; color: white; }
QToolButton#quick:pressed { background: #2F6F60; }
QWidget#winBar { background: #2A2A2A; border-bottom: 1px solid #1A1A1A; }
QLabel#winBarLabel { color: #6F6F6F; font-size: 9px; font-weight: 700; letter-spacing: 1px; padding: 0 6px 0 2px; }
QToolButton#winBtn {
    background: transparent; border: 1px solid transparent; border-radius: 5px;
    padding: 2px 3px; color: #A8A8A8; font-size: 9px;
}
QToolButton#winBtn:hover { background: #3A3A3A; border-color: #505050; color: white; }
QToolButton#winBtn::menu-indicator { image: none; }
QMenu { background: #2E2E2E; border: 1px solid #4A4A4A; padding: 4px; }
QMenu::item { padding: 5px 18px; border-radius: 4px; }
QMenu::item:selected { background: #3d6e63; }
QListWidget#sidebar { background: #262626; border: none; border-right: 1px solid #1A1A1A; padding-top: 6px; }
QListWidget#sidebar::item { padding: 8px 6px; margin: 1px 6px; border-radius: 6px; color: #BDBDBD; }
QListWidget#sidebar::item:hover { background: #333333; color: white; }
QListWidget#sidebar::item:selected { background: #3A3A3A; color: white; font-weight: 600; }
QScrollArea#cards { background: #2B2B2B; border: none; }
QWidget#cardsHost { background: #2B2B2B; }
QFrame#card { background: #363636; border: 1px solid #424242; border-radius: 8px; }
QFrame#card:hover { background: #3F3F3F; border-color: #5A5A5A; }
QLabel#cardName { font-size: 13px; font-weight: 600; color: #F0F0F0; }
QLabel#cardShort { color: #A8A8A8; }
QToolButton#cardBtn { background: transparent; border: none; border-radius: 4px; padding: 2px; }
QToolButton#cardBtn:hover { background: #4A4A4A; }
QTextBrowser#helpPanel { background: #232323; border: none; border-top: 1px solid #1A1A1A; padding: 6px 10px; }
QLabel#gifPanel { background: #232323; border-top: 1px solid #1A1A1A; border-left: 1px solid #1A1A1A; }
"""


def _fold(text):
    """Minuscules sans accents : 'Scène' et 'scene' se trouvent pareil."""
    text = unicodedata.normalize("NFKD", u"%s" % text)
    return u"".join(c for c in text if not unicodedata.combining(c)).lower()


def _icon(name):
    p = style.icon_path(name)
    return QtGui.QIcon(p) if p else QtGui.QIcon()


# =========================================================================== carte
class ToolCard(QtWidgets.QFrame):
    hovered = QtCore.Signal(object)
    fav_toggled = QtCore.Signal(object)

    def __init__(self, tool, is_fav, parent=None):
        super(ToolCard, self).__init__(parent)
        self.tool = tool
        self.setObjectName("card")
        self.setCursor(QtCore.Qt.PointingHandCursor)
        self.setToolTip(u"Clic : ouvrir  |  Clic droit : étagère, raccourci clavier...  |  %s"
                        % tool.when)
        cat = registry.get_category(tool.category)
        accent = cat.color if cat else style.C["accent"]
        self.setStyleSheet("QFrame#card { border-left: 3px solid %s; }" % accent)

        h = QtWidgets.QHBoxLayout(self)
        h.setContentsMargins(10, 8, 8, 8)
        h.setSpacing(10)

        ic = QtWidgets.QLabel()
        p = style.icon_path(tool.icon)
        if p:
            ic.setPixmap(QtGui.QPixmap(p).scaled(40, 40, QtCore.Qt.KeepAspectRatio,
                                                 QtCore.Qt.SmoothTransformation))
        ic.setFixedSize(40, 40)
        h.addWidget(ic, 0, QtCore.Qt.AlignTop)

        col = QtWidgets.QVBoxLayout()
        col.setSpacing(2)
        top = QtWidgets.QHBoxLayout()
        name = QtWidgets.QLabel(tool.name)
        name.setObjectName("cardName")
        top.addWidget(name)
        top.addStretch(1)
        top.addWidget(level_badge(tool.level))
        col.addLayout(top)
        short = QtWidgets.QLabel(tool.short)
        short.setObjectName("cardShort")
        short.setWordWrap(True)
        col.addWidget(short)
        h.addLayout(col, 1)

        side = QtWidgets.QVBoxLayout()
        side.setSpacing(2)
        self.fav_btn = self._small_btn("favorites", u"Ajouter / retirer des favoris")
        self.fav_btn.setCheckable(True)
        self.fav_btn.setChecked(is_fav)
        self._paint_fav()
        self.fav_btn.toggled.connect(self._on_fav)
        help_btn = self._small_btn("help", u"Aide : quand et comment l'utiliser" + (
            u" + aperçu animé" if style.preview_path(tool.id) else u""))
        help_btn.clicked.connect(lambda: show_help(self.tool, self.window()))
        side.addWidget(self.fav_btn)
        side.addWidget(help_btn)
        side.addStretch(1)
        h.addLayout(side)

    def _small_btn(self, icon, tip):
        b = QtWidgets.QToolButton()
        b.setObjectName("cardBtn")
        b.setIcon(_icon(icon))
        b.setIconSize(QtCore.QSize(16, 16))
        b.setToolTip(tip)
        b.setCursor(QtCore.Qt.PointingHandCursor)
        return b

    def _paint_fav(self):
        eff = QtWidgets.QGraphicsOpacityEffect(self.fav_btn)
        eff.setOpacity(1.0 if self.fav_btn.isChecked() else 0.28)
        self.fav_btn.setGraphicsEffect(eff)

    def _on_fav(self, _):
        self._paint_fav()
        self.fav_toggled.emit(self.tool)

    def enterEvent(self, event):
        self.hovered.emit(self.tool)
        super(ToolCard, self).enterEvent(event)

    def contextMenuEvent(self, event):
        from jerem_toolbox.core import shortcuts
        menu = QtWidgets.QMenu(self)
        menu.addAction(_icon("launch"), u"Ouvrir", lambda: launcher.run_tool(self.tool.id))
        menu.addAction(_icon("help"), u"Aide et aperçu", lambda: show_help(self.tool, self.window()))
        menu.addAction(_icon("favorites"),
                       u"Retirer des favoris" if self.fav_btn.isChecked() else u"Ajouter aux favoris",
                       lambda: self.fav_btn.setChecked(not self.fav_btn.isChecked()))
        menu.addSeparator()
        menu.addAction(u"Ajouter à l'étagère JeremToolbox", lambda: shortcuts.add_to_shelf(self.tool))
        menu.addAction(u"Assigner un raccourci clavier...",
                       lambda: shortcuts.ask_hotkey(self.tool, self.window()))
        menu.addAction(u"Copier la commande Python", lambda: shortcuts.copy_command(self.tool))
        from jerem_toolbox.tools.pipeline import chains as _chains
        step = _chains.STEP_FOR_TOOL.get(self.tool.id)
        if step:
            menu.addSeparator()
            menu.addAction(_icon("chains"), u"Ajouter comme étape d'enchaînement",
                           lambda: _chains.add_step_from_tool(self.tool.id))
        qexec(menu, event.globalPos())

    def mouseReleaseEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton and self.rect().contains(event.pos()):
            launcher.run_tool(self.tool.id)
        super(ToolCard, self).mouseReleaseEvent(event)


# =========================================================================== barre SETS
from jerem_toolbox.tools.scene import quick_sets as _qs  # noqa: E402


class SetsBar(_qs.SetsMixin, QtWidgets.QWidget):
    """Barre « SETS » : pastilles des sélections mémorisées, toujours sous la main."""

    def __init__(self, parent=None):
        super(SetsBar, self).__init__(parent)
        self.setObjectName("winBar")
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)     # sinon fond clair (widget perso)
        h = QtWidgets.QHBoxLayout(self)
        h.setContentsMargins(10, 4, 10, 5)
        h.setSpacing(5)
        lb = QtWidgets.QLabel(u"SETS")
        lb.setObjectName("winBarLabel")
        lb.setToolTip(u"Sélections mémorisées : clic = sélectionner, Shift = ajouter, Ctrl = retirer")
        h.addWidget(lb)
        add = QtWidgets.QToolButton()
        add.setText(u"+")
        add.setToolTip(u"Nouveau set depuis la sélection (objets ou faces). Nom deviné, couleur auto.")
        add.setCursor(QtCore.Qt.PointingHandCursor)
        add.setStyleSheet("QToolButton{background:#2F6F60;border:1px solid #3E8C7A;border-radius:11px;"
                          "color:white;font-weight:700;padding:2px 9px;}QToolButton:hover{background:#378270;}")
        add.clicked.connect(lambda *_: self.create_set())
        h.addWidget(add)
        from jerem_toolbox.ui.widgets import FlowLayout
        self.host = QtWidgets.QWidget()
        self.host.setStyleSheet("background: transparent;")
        self.row = FlowLayout(self.host, spacing=5)                # passe à la ligne, jamais de défilement
        h.addWidget(self.host, 1)
        self.msg = QtWidgets.QLabel(u"")
        self.msg.setStyleSheet("color:%s;font-size:10px;" % style.C["safe"])
        h.addWidget(self.msg)
        more = QtWidgets.QToolButton()
        more.setText(u"⋯")
        more.setToolTip(u"Fenêtre Quick Sets : tous les sets en grand, recherche")
        more.clicked.connect(lambda *_: launcher.run_tool("quick_sets"))
        h.addWidget(more)
        self._sig = None
        self._clear_msg = QtCore.QTimer(self)
        self._clear_msg.setSingleShot(True)
        self._clear_msg.timeout.connect(lambda: self.msg.setText(u""))
        self._timer = QtCore.QTimer(self)
        self._timer.timeout.connect(self._poll)
        self._timer.start(1500)
        self.refresh()

    def flash(self, text):
        """Retour visuel immédiat dans la barre (et le viewport garde la sélection en surbrillance)."""
        self.msg.setText(u"✔ " + text)
        self._clear_msg.start(2500)

    def _poll(self):
        try:
            sig = [(d["name"], d["count"], d["color"]) for d in _qs.list_sets()]
        except Exception:
            return
        if sig != self._sig:
            self.refresh()

    def refresh(self):
        while self.row.count():
            it = self.row.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        try:
            sets = _qs.list_sets()
        except Exception:
            sets = []
        self._sig = [(d["name"], d["count"], d["color"]) for d in sets]
        if not sets:
            hint = QtWidgets.QLabel(u"sélectionne des objets ou des faces, puis +")
            hint.setStyleSheet("color:#6F6F6F;font-size:10px;")
            self.row.addWidget(hint)
        for d in sets:
            self.row.addWidget(_qs.chip(d, self))
        self.host.updateGeometry()


# =========================================================================== fenetre
class MainWindow(MayaQWidgetDockableMixin, QtWidgets.QWidget):

    def __init__(self, parent=None):
        super(MainWindow, self).__init__(parent=parent)
        self.setObjectName(WINDOW_NAME)
        self.setWindowTitle("Jerem Toolbox %s" % jerem_toolbox.__version__)
        self.setStyleSheet(MAIN_QSS)
        self.setMinimumSize(420, 420)
        self.favorites = list(prefs.get(FAV_KEY, []) or [])

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._header())
        root.addWidget(self._quick_bar())
        root.addWidget(self._windows_bar())
        root.addWidget(self._view_bar())
        self.sets_bar = SetsBar()
        root.addWidget(self.sets_bar)

        body = QtWidgets.QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        self.sidebar = QtWidgets.QListWidget()
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setFixedWidth(150)
        self.sidebar.setIconSize(QtCore.QSize(18, 18))
        self._fill_sidebar()
        self.sidebar.currentRowChanged.connect(self._on_category)
        body.addWidget(self.sidebar)

        self.scroll = QtWidgets.QScrollArea()
        self.scroll.setObjectName("cards")
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        body.addWidget(self.scroll, 1)
        root.addLayout(body, 1)

        help_row = QtWidgets.QHBoxLayout()
        help_row.setContentsMargins(0, 0, 0, 0)
        help_row.setSpacing(0)
        self.help_panel = QtWidgets.QTextBrowser()
        self.help_panel.setObjectName("helpPanel")
        self.help_panel.setFixedHeight(100)
        help_row.addWidget(self.help_panel, 1)
        self.gif_label = QtWidgets.QLabel()
        self.gif_label.setObjectName("gifPanel")
        self.gif_label.setFixedSize(178, 100)
        self.gif_label.setAlignment(QtCore.Qt.AlignCenter)
        self.gif_label.setToolTip(u"Aperçu animé de l'outil")
        self.gif_label.hide()
        help_row.addWidget(self.gif_label)
        self._movie = None
        root.addLayout(help_row)
        self._idle_help()

        last = prefs.get("last_category", "scene")
        self.select_category(last, fallback_row=2)

    # ------------------------------------------------------------------ header
    def _header(self):
        w = QtWidgets.QWidget()
        w.setObjectName("jtbHeader")
        h = QtWidgets.QHBoxLayout(w)
        h.setContentsMargins(10, 8, 10, 8)
        logo = QtWidgets.QLabel()
        p = style.icon_path("logo")
        if p:
            logo.setPixmap(QtGui.QPixmap(p).scaled(26, 26, QtCore.Qt.KeepAspectRatio,
                                                   QtCore.Qt.SmoothTransformation))
        h.addWidget(logo)
        title = QtWidgets.QLabel("JEREM TOOLBOX")
        title.setObjectName("appTitle")
        h.addWidget(title)
        ver = QtWidgets.QLabel("v" + jerem_toolbox.__version__)
        ver.setObjectName("appVersion")
        ver.setToolTip(u"Jerem Toolbox v%s\nChargée depuis : %s" % (jerem_toolbox.__version__,
                                                                   jerem_toolbox.ROOT_DIR))
        h.addWidget(ver)
        h.addSpacing(10)
        self.search = QtWidgets.QLineEdit()
        self.search.setObjectName("search")
        self.search.setPlaceholderText(u"🔍  Rechercher un outil  (Ctrl+F)  : pivot, orm, pluie, assign...")
        self.search.setToolTip(u"Cherche dans les noms, les descriptions et les mots-clés de TOUS les outils "
                               u"(accents ignorés). Entrée = ouvre le premier résultat. Échap = vider.")
        sc = QShortcut(QtGui.QKeySequence("Ctrl+F"), self)
        sc.activated.connect(lambda: (self.search.setFocus(), self.search.selectAll()))
        self.search.returnPressed.connect(self._open_first_result)
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._on_search)
        h.addWidget(self.search, 1)
        for icon, tip, slot in (("settings_flat", u"Paramètres : nomenclature, colorspaces, hiérarchie...",
                                 lambda: launcher.run_tool("settings")),
                                ("checklist", u"Checklists", lambda: launcher.run_tool("checklist")),
                                ("docs", u"Documentation complète (navigateur)", self._open_docs),
                                ("reload", u"Recharger la toolbox (après une mise à jour)",
                                 launcher.reload_toolbox)):
            b = QtWidgets.QToolButton()
            b.setObjectName("quick")
            b.setIcon(_icon(icon))
            b.setIconSize(QtCore.QSize(20, 20))
            b.setToolTip(tip)
            b.clicked.connect(lambda *_, s=slot: s())
            h.addWidget(b)
        return w

    def _quick_bar(self):
        w = QtWidgets.QWidget()
        w.setObjectName("quickBar")
        h = QtWidgets.QHBoxLayout(w)
        h.setContentsMargins(10, 6, 10, 6)
        h.setSpacing(4)
        order = ["scene_doctor", "save_incremental", "qa_snapshot", "qa_delete_history",
                 "qa_freeze", "qa_center_pivot", "qa_bottom_pivot", "qa_to_origin", "qa_group_smart",
                 "qa_clean_names"]
        labels = {"scene_doctor": "Doctor", "save_incremental": "Save +1",
                  "qa_center_pivot": "Piv. centre", "qa_bottom_pivot": "Piv. bas",
                  "qa_to_origin": "Origine", "qa_clean_names": "Noms"}
        for tid in order:
            t = registry.get_tool(tid)
            if t is None:
                continue
            b = QtWidgets.QToolButton()
            b.setObjectName("quick")
            b.setToolButtonStyle(QtCore.Qt.ToolButtonTextUnderIcon)
            b.setIcon(_icon(t.icon))
            b.setIconSize(QtCore.QSize(22, 22))
            b.setText(labels.get(tid, t.name))
            b.setToolTip(u"<b>%s</b><br>%s<br><i>%s</i>" % (t.name, t.short, t.when))
            b.setMinimumWidth(46)
            b.clicked.connect(lambda *_, i=tid: launcher.run_tool(i))
            h.addWidget(b)
        h.addWidget(self._more_button([
            "qa_assign_plus", "qa_clip_copy", "qa_clip_paste", "qa_render_region", "open_scene_folder", "qa_open_snapshots", "qa_copy_names",
            "qa_copy_scene_path"], u"Autres actions rapides", extra=self._plus_extra))
        h.addStretch(1)
        return w

    def _more_button(self, tool_ids, tip, extra=None):
        more = QtWidgets.QToolButton()
        more.setObjectName("quick")
        more.setToolButtonStyle(QtCore.Qt.ToolButtonTextUnderIcon)
        more.setIcon(_icon("win_more"))
        more.setIconSize(QtCore.QSize(22, 22))
        more.setText(u"Plus")
        more.setToolTip(tip)
        more.setPopupMode(QtWidgets.QToolButton.InstantPopup)
        menu = QtWidgets.QMenu(more)
        for tid in tool_ids:
            t = registry.get_tool(tid)
            if t is None:
                continue
            act = menu.addAction(_icon(t.icon), t.name)
            act.setToolTip(t.short)
            act.triggered.connect(lambda *_, i=tid: launcher.run_tool(i))
        if extra:
            menu.addSeparator()
            extra(menu)
        more.setMenu(menu)
        return more

    def _plus_extra(self, menu):
        from jerem_toolbox.tools.setdress import transform_tools
        sub = menu.addMenu(_icon("qa_sel_material"), u"Sélectionner")
        for tid in ("qa_sel_material", "qa_sel_size", "qa_sel_hidden"):
            t = registry.get_tool(tid)
            act = sub.addAction(_icon(t.icon), t.name)
            act.setToolTip(t.short)
            act.triggered.connect(lambda *_, i=tid: launcher.run_tool(i))
        act = sub.addAction(u"Copies (mêmes meshes et UV)")
        act.triggered.connect(lambda *_: transform_tools.select_identical_meshes())
        menu.addSeparator()
        self._snapshot_pref_menu(menu)

    def _snapshot_pref_menu(self, menu):
        sub = menu.addMenu(u"Snapshot avant les outils risqués")
        cur = prefs.get(launcher.SNAPSHOT_PREF, "ask")
        group = QActionGroup(sub)
        for key, text in (("ask", u"Demander"), ("always", u"Toujours"), ("never", u"Jamais")):
            act = sub.addAction(text)
            act.setCheckable(True)
            act.setChecked(cur == key)
            group.addAction(act)
            act.triggered.connect(lambda *_, k=key: prefs.set(launcher.SNAPSHOT_PREF, k))
        menu.addSeparator()
        menu.addAction(_icon("settings_io"), u"Exporter mes réglages (JSON)...",
                       lambda: self._settings_io("export"))
        menu.addAction(u"Importer des réglages (JSON)...", lambda: self._settings_io("import"))

    def _settings_io(self, mode):
        from jerem_toolbox.core import settings_io
        msg = (settings_io.export_dialog if mode == "export" else settings_io.import_dialog)(self)
        if msg:
            cmds.inViewMessage(amg=msg, pos="topCenter", fade=True)
            print("[Jerem Toolbox] " + msg)

    def _view_bar(self):
        """Bascules du viewport : textures, wire, x-ray, gris, geo seule, lights, polys, cadrer."""
        w = QtWidgets.QWidget()
        w.setObjectName("winBar")
        h = QtWidgets.QHBoxLayout(w)
        h.setContentsMargins(10, 3, 10, 4)
        h.setSpacing(3)
        lb = QtWidgets.QLabel(u"VUE")
        lb.setObjectName("winBarLabel")
        lb.setToolTip(u"Bascules du viewport actif (ou de toutes les vues)")
        h.addWidget(lb)
        for t in [registry.get_tool("qa_isolate")] + list(registry.VIEW_ACTIONS):
            b = QtWidgets.QToolButton()
            b.setObjectName("winBtn")
            b.setToolButtonStyle(QtCore.Qt.ToolButtonTextUnderIcon)
            b.setIcon(_icon(t.icon))
            b.setIconSize(QtCore.QSize(18, 18))
            b.setText(t.name)
            b.setToolTip(u"<b>%s</b><br>%s" % (t.name, t.short))
            b.setCursor(QtCore.Qt.PointingHandCursor)
            b.clicked.connect(lambda *_, i=t.id: launcher.run_tool(i))
            h.addWidget(b)
        h.addStretch(1)
        return w

    def _windows_bar(self):
        """Raccourcis vers les fenetres Maya (Hypershade, Render Settings, Layers...)."""
        from jerem_toolbox.ui import maya_windows
        w = QtWidgets.QWidget()
        w.setObjectName("winBar")
        h = QtWidgets.QHBoxLayout(w)
        h.setContentsMargins(10, 3, 10, 4)
        h.setSpacing(3)
        lb = QtWidgets.QLabel(u"MAYA")
        lb.setObjectName("winBarLabel")
        lb.setToolTip(u"Raccourcis vers les fenêtres de Maya")
        h.addWidget(lb)
        for wid, text, icon, tip, commands in maya_windows.MAIN:
            b = QtWidgets.QToolButton()
            b.setObjectName("winBtn")
            b.setToolButtonStyle(QtCore.Qt.ToolButtonTextUnderIcon)
            b.setIcon(_icon(icon))
            b.setIconSize(QtCore.QSize(18, 18))
            b.setText(text)
            b.setToolTip(tip)
            b.setCursor(QtCore.Qt.PointingHandCursor)
            b.clicked.connect(lambda *_, c=commands, t=text: maya_windows.open_window(c, t))
            h.addWidget(b)
        more = QtWidgets.QToolButton()
        more.setObjectName("winBtn")
        more.setToolButtonStyle(QtCore.Qt.ToolButtonTextUnderIcon)
        more.setIcon(_icon("win_more"))
        more.setIconSize(QtCore.QSize(18, 18))
        more.setText(u"Plus")
        more.setToolTip(u"Autres fenêtres Maya")
        more.setPopupMode(QtWidgets.QToolButton.InstantPopup)
        menu = QtWidgets.QMenu(more)
        for wid, text, tip, commands in maya_windows.MORE:
            act = menu.addAction(text)
            act.setToolTip(tip)
            act.triggered.connect(lambda *_, c=commands, t=text: maya_windows.open_window(c, t))
        more.setMenu(menu)
        h.addWidget(more)
        h.addStretch(1)
        return w

    # ------------------------------------------------------------------ sidebar / cartes
    def _fill_sidebar(self):
        it = QtWidgets.QListWidgetItem(_icon("favorites"), u"Favoris")
        it.setData(QtCore.Qt.UserRole, "favorites")
        self.sidebar.addItem(it)
        it = QtWidgets.QListWidgetItem(_icon("recent"), u"Récents")
        it.setData(QtCore.Qt.UserRole, "recent")
        it.setToolTip(u"Les derniers outils que tu as ouverts.")
        self.sidebar.addItem(it)
        for c in registry.CATEGORIES:
            it = QtWidgets.QListWidgetItem(_icon(c.icon), c.name)
            it.setData(QtCore.Qt.UserRole, c.id)
            it.setToolTip(c.tagline)
            self.sidebar.addItem(it)

    def select_category(self, category_id, fallback_row=None):
        ids = [self.sidebar.item(i).data(QtCore.Qt.UserRole) for i in range(self.sidebar.count())]
        if category_id in ids:
            self.sidebar.setCurrentRow(ids.index(category_id))
        elif fallback_row is not None:
            self.sidebar.setCurrentRow(fallback_row)

    def _on_category(self, row):
        if row < 0:
            return
        cid = self.sidebar.item(row).data(QtCore.Qt.UserRole)
        prefs.set("last_category", cid)
        if self.search.text():
            self.search.blockSignals(True)
            self.search.clear()
            self.search.blockSignals(False)
        if cid == "favorites":
            tools = [registry.get_tool(t) for t in self.favorites]
            tools = [t for t in tools if t is not None]
            self._show_cards(u"Favoris", u"Clique l'étoile d'une carte pour l'épingler ici.",
                             style.C["edit"], tools,
                             empty=u"Aucun favori pour l'instant.\nClique l'étoile d'un outil "
                                   u"pour le retrouver ici.")
        elif cid == "recent":
            ids = prefs.get(launcher.RECENT_KEY, []) or []
            tools = [t for t in (registry.get_tool(i) for i in ids) if t is not None]
            self._show_cards(u"Récents", u"Les derniers outils ouverts, du plus récent au plus ancien.",
                             style.C["info"], tools,
                             empty=u"Aucun outil ouvert pour l'instant.")
        else:
            c = registry.get_category(cid)
            self._show_cards(c.name, c.tagline, c.color, registry.tools_in(cid))

    def _open_first_result(self):
        """Entrée dans la recherche : ouvre le premier outil trouvé."""
        text = self.search.text().strip()
        if not text:
            return
        q = _fold(text)
        for t in registry.all_tools():
            hay = _fold(u" ".join((t.name, t.short, t.keywords, t.id)))
            if all(part in hay for part in q.split()):
                launcher.run_tool(t.id)
                return

    def _on_search(self, text):
        text = _fold(text.strip())
        if not text:
            self._on_category(self.sidebar.currentRow())
            return
        words = text.split()
        found = []
        for t in registry.all_tools():
            hay = _fold(" ".join([t.name, t.short, t.when, t.keywords, t.category]))
            if all(w in hay for w in words):
                found.append(t)
        self._show_cards(u"Recherche : %s" % text, u"%d outil(s)" % len(found),
                         style.C["accent"], found, empty=u"Aucun outil ne correspond.")

    def _show_cards(self, title, subtitle, color, tools, empty=""):
        host = QtWidgets.QWidget()
        host.setObjectName("cardsHost")
        v = QtWidgets.QVBoxLayout(host)
        v.setContentsMargins(12, 10, 12, 12)
        v.setSpacing(8)
        t = QtWidgets.QLabel(title)
        t.setStyleSheet("font-size: 15px; font-weight: 700; color: %s;" % color)
        v.addWidget(t)
        s = QtWidgets.QLabel(subtitle)
        s.setObjectName("dim")
        s.setWordWrap(True)
        v.addWidget(s)
        v.addSpacing(4)
        if not tools and empty:
            e = QtWidgets.QLabel(empty)
            e.setObjectName("faint")
            e.setAlignment(QtCore.Qt.AlignCenter)
            v.addWidget(e)
        for tool in tools:
            card = ToolCard(tool, tool.id in self.favorites)
            card.hovered.connect(self._show_help)
            card.fav_toggled.connect(self._toggle_fav)
            v.addWidget(card)
        v.addStretch(1)
        self.scroll.setWidget(host)

    def _toggle_fav(self, tool):
        if tool.id in self.favorites:
            self.favorites.remove(tool.id)
        else:
            self.favorites.append(tool.id)
        prefs.set(FAV_KEY, self.favorites)

    # ------------------------------------------------------------------ aide
    def _idle_help(self):
        self.help_panel.setHtml(
            u"<span style='color:#8a8a8a'>Survole un outil pour savoir <b>quand</b> l'utiliser. "
            u"Clique pour l'ouvrir. <b>?</b> = aide complète. Pastilles : "
            u"<span style='color:%s'>SÛR</span> ne détruit rien, "
            u"<span style='color:%s'>MODIFIE</span> annulable par Ctrl+Z, "
            u"<span style='color:%s'>SAUVEGARDE AVANT</span> supprime ou fusionne.</span>"
            % (style.C["safe"], style.C["edit"], style.C["danger"]))

    def _show_gif(self, tool):
        from jerem_toolbox.core import settings
        path = style.preview_path(tool.id) if settings.get("help_gifs") else ""
        if self._movie is not None:
            self._movie.stop()
            self._movie = None
        if not path:
            self.gif_label.hide()
            return
        self._movie = QtGui.QMovie(path)
        self._movie.setScaledSize(QtCore.QSize(170, 96))
        self.gif_label.setMovie(self._movie)
        self._movie.start()
        self.gif_label.show()

    def _show_help(self, tool):
        self._show_gif(tool)
        cat = registry.get_category(tool.category)
        self.help_panel.setHtml(
            u"<b style='color:%s'>%s</b> &nbsp; <span style='color:#bdbdbd'>%s</span><br>"
            u"<span style='color:#8a8a8a'>Quand :</span> %s"
            % (cat.color if cat else "#fff", tool.name, tool.short, tool.when))

    def _open_docs(self):
        path = os.path.join(jerem_toolbox.ROOT_DIR, "docs", "TOOLS.md")
        html = os.path.join(jerem_toolbox.ROOT_DIR, "docs", "index.html")
        target = html if os.path.isfile(html) else path
        if os.path.isfile(target):
            webbrowser.open("file:///" + target.replace("\\", "/"))
        else:
            cmds.warning("[Toolbox] Documentation introuvable : %s" % target)


# =========================================================================== API
_WINDOW = {"w": None}


def close():
    if cmds.workspaceControl(CONTROL_NAME, exists=True):
        cmds.deleteUI(CONTROL_NAME)
    w = _WINDOW.get("w")
    if w is not None:
        try:
            w.close()
            w.deleteLater()
        except RuntimeError:
            pass
    _WINDOW["w"] = None


def show(dockable=True, category=None):
    """Ouvre la toolbox. dockable=True : se range dans un panneau Maya au besoin.
    category="modeling" : ouvre directement sur cette categorie (2e icone d'etagere)."""
    close()
    w = MainWindow()
    _WINDOW["w"] = w
    if category:
        w.select_category(category)
    title = u"Jerem Toolbox %s" % jerem_toolbox.__version__
    if not _DOCKABLE:
        w.show()
    else:
        try:   # Maya garde l'état (et le TITRE) d'un ancien panneau : on l'oublie (titre « 0.4.0 » figé)
            if cmds.workspaceControlState(CONTROL_NAME, exists=True):
                cmds.workspaceControlState(CONTROL_NAME, remove=True)
        except (RuntimeError, TypeError):
            pass
        w.show(dockable=dockable, floating=True, width=640, height=780)
        try:
            cmds.workspaceControl(CONTROL_NAME, edit=True, label=title)
        except RuntimeError:
            pass
    w.setWindowTitle(title)
    try:
        w.window().setWindowTitle(title)
    except RuntimeError:
        pass
    return w
