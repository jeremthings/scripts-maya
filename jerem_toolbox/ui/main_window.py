# -*- coding: utf-8 -*-
"""
Fenetre principale de la Jerem Toolbox (dockable dans Maya).

    [logo] JEREM TOOLBOX v0.15   [recherche.........] [✔ Santé] [Param.] [Doc] [Recharger]
    [Save +1] [Snapshot] [History] ... (mes épingles)          [Maya ▾] [Vue ▾] [Plus ▾]
    SETS (seulement s'il y en a)
    +-------------+-----------------------------------------------------------+
    | ⌂ Accueil   |  Favoris + Récents (on reprend là où on s'est arrêté)      |
    | > Scene     |  [icone] Scene Doctor                  SUR   [*] [?]      |
    | > Set Dress |          Scanne la scene, liste les problemes...           |
    | > Shading   |  [icone] Renamer ...                                       |
    | > Lighting  |                                                            |
    | > Pipeline  |                                                            |
    +-------------+-----------------------------------------------------------+
    | Quand l'utiliser : (texte de l'outil survole)                            |

Clic sur une carte = lance l'outil. Etoile = favori. ? = aide complete.
Clic droit sur un bouton de la barre ou une carte = épingler / retirer de la barre (v0.15).
"""
from __future__ import print_function

import unicodedata

import maya.cmds as cmds

import jerem_toolbox
from jerem_toolbox import launcher, registry
from jerem_toolbox.core import prefs
from jerem_toolbox.core.qt import QActionGroup, QShortcut, QtCore, QtGui, QtWidgets, qexec
from jerem_toolbox.ui import pins as _pins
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
HOME = "home"
# vieux ids de la barre latérale (préférences, 2e icône d'étagère) -> page actuelle
CATEGORY_ALIASES = {"favorites": HOME, "recent": HOME, "labo": "pipeline"}
HIDDEN_CATEGORIES = ("labo",)          # rangé en bas de la page Pipeline (moins de lecture)

MAIN_QSS = style.QSS + """
QWidget#jtbHeader { background: #232323; border-bottom: 1px solid #1A1A1A; }
QLabel#appTitle { font-size: 14px; font-weight: 700; letter-spacing: 1px; }
QLabel#appVersion { color: #A8A8A8; font-size: 11px; }
QLineEdit#search { background: #1E1E1E; border-radius: 12px; padding: 5px 12px; }
QWidget#quickBar { background: #262626; border-bottom: 1px solid #1A1A1A; }
QToolButton#quick {
    background: transparent; border: 1px solid transparent; border-radius: 6px;
    padding: 3px 2px; color: #CFCFCF; font-size: 10px;
}
QToolButton#quick:hover { background: #3A3A3A; border-color: #505050; color: white; }
QToolButton#quick:pressed { background: #2F6F60; }
QWidget#winBar { background: #2A2A2A; border-bottom: 1px solid #1A1A1A; }
QLabel#winBarLabel { color: #A8A8A8; font-size: 9px; font-weight: 700; letter-spacing: 1px; padding: 0 6px 0 2px; }
QToolButton#winBtn {
    background: transparent; border: 1px solid transparent; border-radius: 5px;
    padding: 2px 3px; color: #BDBDBD; font-size: 9px;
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
QLabel#cardShort { color: #BDBDBD; }
QToolButton#cardBtn { background: transparent; border: none; border-radius: 4px; padding: 2px; }
QToolButton#cardBtn:hover { background: #4A4A4A; }
QTextBrowser#helpPanel { background: #232323; border: none; border-top: 1px solid #1A1A1A; padding: 8px 14px; }
QToolButton#healthPill { border-radius: 11px; padding: 3px 10px; font-weight: 700; font-size: 11px; }
QToolButton#barMenu {
    background: transparent; border: 1px solid #3A3A3A; border-radius: 6px;
    padding: 3px 4px; color: #BDBDBD; font-size: 10px;
}
QToolButton#barMenu:hover { background: #3A3A3A; border-color: #5A5A5A; color: white; }
QToolButton#barMenu::menu-indicator { image: none; }
QLabel#sectionTitle { color: #A8A8A8; font-size: 10px; font-weight: 700; letter-spacing: 1px; padding-top: 6px; }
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
class _ElidedLabel(QtWidgets.QLabel):
    """Une ligne qui se termine par « … » quand la place manque (le texte entier est en infobulle)."""

    def __init__(self, text, parent=None):
        super(_ElidedLabel, self).__init__(parent)
        self._full = text
        self.setMinimumWidth(0)
        self.setSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Preferred)
        self.setText(text)

    def resizeEvent(self, event):
        self.setText(self.fontMetrics().elidedText(self._full, QtCore.Qt.ElideRight, max(10, self.width())))
        super(_ElidedLabel, self).resizeEvent(event)


class ToolCard(QtWidgets.QFrame):
    hovered = QtCore.Signal(object)
    fav_toggled = QtCore.Signal(object)
    pin_toggled = QtCore.Signal(object)

    def __init__(self, tool, is_fav, parent=None, compact=False, pinned=False):
        super(ToolCard, self).__init__(parent)
        self.tool = tool
        self.pinned = pinned
        self.setObjectName("card")
        self.setCursor(QtCore.Qt.PointingHandCursor)
        self.setToolTip(u"Clic : ouvrir  |  Clic droit : étagère, raccourci clavier...  |  %s"
                        % tool.when)
        cat = registry.get_category(tool.category)
        accent = cat.color if cat else style.C["accent"]
        self.setStyleSheet("QFrame#card { border-left: 3px solid %s; }" % accent)

        h = QtWidgets.QHBoxLayout(self)
        h.setContentsMargins(12, 10, 10, 10)
        h.setSpacing(12)
        size = 24 if compact else 40

        ic = QtWidgets.QLabel()
        p = style.icon_path(tool.icon)
        if p:
            ic.setPixmap(QtGui.QPixmap(p).scaled(size, size, QtCore.Qt.KeepAspectRatio,
                                                 QtCore.Qt.SmoothTransformation))
        ic.setFixedSize(size, size)
        if compact:   # action d'un clic : une ligne, moins de poids visuel qu'un outil à fenêtre
            h.setContentsMargins(12, 6, 8, 6)
            h.setSpacing(10)
            h.addWidget(ic)
            name = QtWidgets.QLabel(tool.name)
            name.setObjectName("cardName")
            h.addWidget(name)
            short = _ElidedLabel(tool.short)     # « … » à la largeur dispo, jamais de défilement horizontal
            short.setObjectName("cardShort")
            short.setToolTip(tool.short)
            h.addWidget(short, 1)
            self.fav_btn = self._small_btn("favorites", u"Ajouter / retirer des favoris")
            self.fav_btn.setCheckable(True)
            self.fav_btn.setChecked(is_fav)
            self._paint_fav()
            self.fav_btn.toggled.connect(self._on_fav)
            h.addWidget(self.fav_btn)
            return
        h.addWidget(ic, 0, QtCore.Qt.AlignTop)

        col = QtWidgets.QVBoxLayout()
        col.setSpacing(2)
        top = QtWidgets.QHBoxLayout()
        name = _ElidedLabel(tool.name)          # dock étroit : « … » au lieu de pousser la carte hors champ
        name.setObjectName("cardName")
        name.setToolTip(tool.name)
        top.addWidget(name, 1)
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

    def resizeEvent(self, event):
        """Description sur 3 lignes dans un dock étroit : la carte grandit au lieu de rogner le texte."""
        super(ToolCard, self).resizeEvent(event)
        lay = self.layout()
        if lay is not None and lay.hasHeightForWidth():
            need = lay.totalHeightForWidth(self.width())
            if need != self.minimumHeight():
                self.setMinimumHeight(need)

    def _small_btn(self, icon, tip):
        b = QtWidgets.QToolButton()
        b.setObjectName("cardBtn")
        b.setIcon(_icon(icon))
        b.setIconSize(QtCore.QSize(16, 16))
        b.setFixedSize(24, 24)           # cible de clic constante (audit G3)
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
        menu.addAction(_icon("pin"), u"Retirer de la barre d'actions" if self.pinned
                       else u"Épingler dans la barre d'actions", lambda: self.pin_toggled.emit(self.tool))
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
        elif event.button() == QtCore.Qt.MiddleButton and self.rect().contains(event.pos()):
            self.pin_toggled.emit(self.tool)          # clic molette = épingler / retirer de la barre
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
        add.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)          # clic droit : prendre tes sets Maya
        add.customContextMenuRequested.connect(lambda pos: self._add_menu(add.mapToGlobal(pos)))
        add.setToolTip(u"Nouveau set depuis la sélection (objets ou faces). Nom deviné, couleur auto.\n"
                       u"Clic droit : prendre tes sets Maya existants.")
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

    def _add_menu(self, pos):
        m = QtWidgets.QMenu(self)
        m.addAction(u"Nouveau set depuis la sélection", lambda: self.create_set())
        m.addAction(u"Prendre mes sets Maya existants", lambda: self.adopt_sets())
        m.exec_(pos)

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
        # v0.15 : pas de set = pas de bandeau (« Nouveau set » est dans Plus ▾ et dans Quick Sets)
        self.setVisible(bool(sets))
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
        self.pins = _pins.load()
        root.addWidget(self._header())
        self.sets_bar = SetsBar()           # avant la barre : son menu Plus ▾ en a besoin
        self.action_bar = QtWidgets.QWidget()
        self.action_bar.setObjectName("quickBar")
        self._bar_layout = QtWidgets.QHBoxLayout(self.action_bar)
        self._bar_layout.setContentsMargins(12, 6, 12, 6)
        self._bar_layout.setSpacing(4)
        self._rebuild_bar()
        root.addWidget(self.action_bar)
        root.addWidget(self.sets_bar)

        body = QtWidgets.QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        self.sidebar = QtWidgets.QListWidget()
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setFixedWidth(150)
        self.sidebar.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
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
        self.help_panel.setFixedHeight(84)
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

        self.select_category(HOME, fallback_row=0)     # on démarre toujours sur Accueil (favoris + récents)
        _WINDOW["w"] = self
        self._apply_health(_health().last())
        _start_health_jobs()
        from jerem_toolbox.core import settings
        if settings.get("health_auto"):
            QtCore.QTimer.singleShot(600, _auto_health)   # après l'affichage : la fenêtre ne rame pas

    # ------------------------------------------------------------------ dock étroit (v0.17.1)
    NARROW = 560

    def _narrow(self):
        return self.width() < self.NARROW

    def resizeEvent(self, event):
        super(MainWindow, self).resizeEvent(event)
        narrow = self._narrow()
        if narrow == getattr(self, "_was_narrow", None) or not hasattr(self, "sidebar"):
            return
        self._was_narrow = narrow
        self._apply_narrow(narrow)

    def _apply_narrow(self, narrow):
        """Sous 560 px (panneau docké contre le viewport) : barre latérale en icônes, titre masqué,
        barre d'actions en icônes, catégories de l'accueil sur une colonne. Rien n'est caché pour de bon :
        chaque libellé reste en infobulle."""
        self._title.setVisible(not narrow)
        self._ver.setVisible(not narrow)
        self.sidebar.setFixedWidth(48 if narrow else 150)
        for i in range(self.sidebar.count()):
            it = self.sidebar.item(i)
            full = it.data(QtCore.Qt.UserRole + 1)
            if full is None:
                full = it.text()
                it.setData(QtCore.Qt.UserRole + 1, full)
                it.setData(QtCore.Qt.UserRole + 2, it.toolTip())
            it.setText(u"" if narrow else full)
            it.setToolTip((u"<b>%s</b><br>%s" % (full, it.data(QtCore.Qt.UserRole + 2))) if narrow
                          else it.data(QtCore.Qt.UserRole + 2))
        self._rebuild_bar()
        if not self.search.text().strip():
            self._on_category(self.sidebar.currentRow())

    # ------------------------------------------------------------------ header
    def _header(self):
        w = QtWidgets.QWidget()
        w.setObjectName("jtbHeader")
        h = QtWidgets.QHBoxLayout(w)
        h.setContentsMargins(12, 8, 12, 8)
        logo = QtWidgets.QLabel()
        p = style.icon_path("logo")
        if p:
            logo.setPixmap(QtGui.QPixmap(p).scaled(26, 26, QtCore.Qt.KeepAspectRatio,
                                                   QtCore.Qt.SmoothTransformation))
        h.addWidget(logo)
        title = QtWidgets.QLabel("JEREM TOOLBOX")
        title.setObjectName("appTitle")
        h.addWidget(title)
        self._title = title
        ver = QtWidgets.QLabel("v" + jerem_toolbox.__version__)
        self._ver = ver
        ver.setObjectName("appVersion")
        ver.setToolTip(u"Jerem Toolbox v%s\nChargée depuis : %s" % (jerem_toolbox.__version__,
                                                                   jerem_toolbox.ROOT_DIR))
        h.addWidget(ver)
        h.addSpacing(10)
        self.search = QtWidgets.QLineEdit()
        self.search.setObjectName("search")
        self.search.setPlaceholderText(u"🔍  Rechercher un outil")
        self.search.setToolTip(u"Cherche dans les noms, les descriptions et les mots-clés de TOUS les outils "
                               u"(accents ignorés). Entrée = ouvre le premier résultat. Échap = vider.")
        sc = QShortcut(QtGui.QKeySequence("Ctrl+F"), self)
        sc.activated.connect(lambda: (self.search.setFocus(), self.search.selectAll()))
        self.search.returnPressed.connect(self._open_first_result)
        self.search.setClearButtonEnabled(True)
        self.search.setMinimumWidth(120)
        self.search.textChanged.connect(self._on_search)
        h.addWidget(self.search, 1)
        self.health_pill = QtWidgets.QToolButton()
        self.health_pill.setObjectName("healthPill")
        self.health_pill.setCursor(QtCore.Qt.PointingHandCursor)
        self.health_pill.clicked.connect(lambda *_: launcher.run_tool("health"))
        h.addWidget(self.health_pill)
        for icon, tip, slot in (("settings_flat", u"Paramètres : nomenclature, colorspaces, hiérarchie...",
                                 lambda: launcher.run_tool("settings")),
                                ("docs", u"Documentation complète (dans Maya, hors ligne)", self._open_docs),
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

    # ------------------------------------------------------------------ barre d'actions (v0.15)
    def _rebuild_bar(self):
        """Mes épingles à gauche, puis Maya ▾ / Vue ▾ / Plus ▾. Remplace les 3 bandeaux d'avant."""
        h = self._bar_layout
        while h.count():
            it = h.takeAt(0)
            w = it.widget() if it is not None else None
            if w is not None:
                w.setParent(None)
                w.deleteLater()
        for pid in self.pins:
            r = _pins.resolve(pid)
            if r is None:
                continue
            text, icon, tip, func = r
            b = QtWidgets.QToolButton()
            b.setObjectName("quick")
            # au-delà de 8 épingles : icônes seules (libellé en infobulle), la barre tient dans un dock étroit
            b.setToolButtonStyle(QtCore.Qt.ToolButtonIconOnly if len(self.pins) > 8 or self._narrow()
                                 else QtCore.Qt.ToolButtonTextUnderIcon)
            b.setIcon(_icon(icon))
            b.setIconSize(QtCore.QSize(22, 22))
            b.setText(text)
            b.setToolTip(tip + u"<br><span style='color:#888'>Clic droit : retirer, déplacer</span>")
            b.setMinimumWidth(46)
            b.clicked.connect(lambda *_, f=func: f())
            b.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
            b.customContextMenuRequested.connect(lambda pos, p=pid, w=b: self._pin_menu(p, w.mapToGlobal(pos)))
            h.addWidget(b)
        if not self.pins:
            hint = QtWidgets.QLabel(u"Barre vide : épingle tes gestes depuis Maya ▾ / Vue ▾ / Plus ▾")
            hint.setObjectName("faint")
            h.addWidget(hint)
        h.addStretch(1)
        h.addWidget(self._menu_button(u"Recettes", "menu_chains", u"Tes recettes d'Enchaînements : un clic = lancée sur "
                                      u"la sélection, sans fenêtre", self._fill_chains_menu))
        h.addWidget(self._menu_button(u"Maya", "menu_maya", u"Fenêtres de Maya (Hypershade, Outliner...)",
                                      self._fill_maya_menu))
        h.addWidget(self._menu_button(u"Vue", "menu_view", u"Bascules du viewport (textures, wire, isoler...)",
                                      self._fill_view_menu))
        h.addWidget(self._menu_button(u"Plus", "win_more", u"Toutes les autres actions rapides",
                                      self._fill_plus_menu))

    def _menu_button(self, text, icon, tip, fill):
        b = QtWidgets.QToolButton()
        b.setObjectName("barMenu")
        b.setToolButtonStyle(QtCore.Qt.ToolButtonIconOnly if self._narrow() else QtCore.Qt.ToolButtonTextUnderIcon)
        b.setIcon(_icon(icon))
        b.setIconSize(QtCore.QSize(18, 18))
        b.setText(text + u" ▾")
        b.setToolTip(tip)
        b.setCursor(QtCore.Qt.PointingHandCursor)
        b.setPopupMode(QtWidgets.QToolButton.InstantPopup)
        menu = QtWidgets.QMenu(b)
        menu.aboutToShow.connect(lambda m=menu, f=fill: (m.clear(), f(m)))   # toujours à jour des épingles
        b.setMenu(menu)
        return b

    def _add_entries(self, menu, ids):
        """Une ligne par entrée (épinglées marquées 📌), puis « Épingler dans la barre » en sous-menu."""
        for pid in ids:
            r = _pins.resolve(pid)
            if r is None:
                continue
            text, icon, tip, func = r
            name = self._long_name(pid) or text
            act = menu.addAction(_icon(icon), name + (u"   📌" if pid in self.pins else u""))
            act.triggered.connect(lambda *_, f=func: f())
        menu.addSeparator()
        sub = menu.addMenu(_icon("pin"), u"Épingler dans la barre")
        for pid in ids:
            r = _pins.resolve(pid)
            if r is None:
                continue
            act = sub.addAction(self._long_name(pid) or r[0])
            act.setCheckable(True)
            act.setChecked(pid in self.pins)
            act.triggered.connect(lambda *_, p=pid: self.toggle_pin(p))

    @staticmethod
    def _long_name(pid):
        if pid.startswith("win:"):
            return None
        if pid.startswith(_pins.CHAIN):
            return u"▶ " + pid[len(_pins.CHAIN):]
        t = registry.get_tool(pid)
        return t.name if t else None

    def _fill_chains_menu(self, menu):
        names = _pins.chain_names()
        if names:
            self._add_entries(menu, [_pins.chain_pid(n) for n in names])
        else:
            menu.addAction(u"(aucune recette)").setEnabled(False)
            menu.addSeparator()
        menu.addAction(_icon("chains"), u"Ouvrir Enchaînements (créer, modifier)...",
                       lambda: launcher.run_tool("chains"))

    def _fill_maya_menu(self, menu):
        self._add_entries(menu, [e[0] for e in _pins.window_entries()])

    def _fill_view_menu(self, menu):
        self._add_entries(menu, ["qa_isolate"] + [t.id for t in registry.VIEW_ACTIONS])

    def _fill_plus_menu(self, menu):
        ids = [t.id for t in registry.QUICK_ACTIONS
               if t.id != "qa_isolate" and not t.id.startswith(("qa_sel_",))]
        ids = ["scene_doctor", "save_incremental"] + ids
        self._add_entries(menu, ids)
        menu.addSeparator()
        self._plus_extra(menu)
        menu.addSeparator()
        menu.addAction(u"Réinitialiser la barre (boutons par défaut)", self._reset_pins)

    def _pin_menu(self, pid, pos):
        menu = QtWidgets.QMenu(self)
        menu.addAction(u"Retirer de la barre", lambda: self.toggle_pin(pid))
        menu.addAction(u"◀  Déplacer à gauche", lambda: self._move_pin(pid, -1))
        menu.addAction(u"Déplacer à droite  ▶", lambda: self._move_pin(pid, 1))
        menu.addSeparator()
        menu.addAction(u"Réinitialiser la barre (boutons par défaut)", self._reset_pins)
        qexec(menu, pos)

    def _set_pins(self, pins, msg=None):
        self.pins = _pins.clean(pins)
        _pins.save(self.pins)
        self._rebuild_bar()
        if msg:
            cmds.inViewMessage(amg=msg, pos="topCenter", fade=True)
        if self.sidebar.currentRow() >= 0 and not self.search.text():
            self._on_category(self.sidebar.currentRow())       # les cartes savent si elles sont épinglées

    def toggle_pin(self, pid):
        pins, msg = _pins.toggle(self.pins, pid)
        r = _pins.resolve(pid)
        self._set_pins(pins, u"%s : %s" % ((self._long_name(pid) or (r[0] if r else pid)), msg))

    def _move_pin(self, pid, delta):
        self._set_pins(_pins.move(self.pins, pid, delta))

    def _reset_pins(self):
        self._set_pins(list(_pins.DEFAULT_PINS), u"Barre d'actions : boutons par défaut")

    def _plus_extra(self, menu):
        from jerem_toolbox.tools.setdress import transform_tools
        menu.addAction(_icon("quick_sets"), u"Nouveau set depuis la sélection",
                       lambda: self.sets_bar.create_set())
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

    # ------------------------------------------------------------------ sidebar / cartes
    def _fill_sidebar(self):
        it = QtWidgets.QListWidgetItem(_icon("home"), u"Accueil")
        it.setData(QtCore.Qt.UserRole, HOME)
        it.setToolTip(u"Tes favoris et tes derniers outils : on reprend là où on s'est arrêté.")
        self.sidebar.addItem(it)
        for c in registry.CATEGORIES:
            if c.id in HIDDEN_CATEGORIES:
                continue
            it = QtWidgets.QListWidgetItem(_icon(c.icon), c.name)
            it.setData(QtCore.Qt.UserRole, c.id)
            it.setToolTip(c.tagline)
            self.sidebar.addItem(it)

    def select_category(self, category_id, fallback_row=None):
        category_id = CATEGORY_ALIASES.get(category_id, category_id)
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
        if cid == HOME:
            self._show_home()
        else:
            c = registry.get_category(cid)
            tools = [t for t in registry.tools_in(cid) if t.id not in registry.INSIDE]
            sleepy = self._dormant(tools)
            v = self._show_cards(c.name, c.tagline, c.color, [t for t in tools if t.id not in sleepy])
            if sleepy:
                self._dormant_section(v, [t for t in tools if t.id in sleepy])
            if cid == "pipeline":                      # Labo rangé ici : tes scripts à l'essai
                for lab in HIDDEN_CATEGORIES:
                    lc = registry.get_category(lab)
                    if lc:
                        self._section(v, lc.name.upper(), lc.tagline)
                        self._add_cards(v, registry.tools_in(lab))
            v.addStretch(1)

    # ------------------------------------------------------------------ usage (v0.17, phase 4)
    def _dormant(self, tools):
        """Ids pas ouverts depuis 30 jours (rien le 1er mois ; jamais favoris ni épingles)."""
        from jerem_toolbox.core import settings, usage
        if not settings.get("usage_tidy") or not settings.get("usage_count"):
            return set()
        return usage.dormant(usage.load(), [t.id for t in tools],
                             keep=set(self.favorites) | set(self.pins))

    def _dormant_section(self, v, tools):
        """« Rarement utilisés (n) ▸ » : replié, un clic pour déplier. Rien n'est supprimé."""
        holder = QtWidgets.QWidget()
        hv = QtWidgets.QVBoxLayout(holder)
        hv.setContentsMargins(0, 0, 0, 0)
        hv.setSpacing(8)
        self._add_cards(hv, tools)
        holder.hide()
        b = QtWidgets.QPushButton(u"▸  Rarement utilisés (%d)" % len(tools))
        b.setProperty("kind", "flat")
        b.setCursor(QtCore.Qt.PointingHandCursor)
        b.setToolTip(u"Pas ouverts depuis 30 jours : rangés ici pour alléger la page. Paramètres > "
                     u"Interface pour ne jamais ranger.")
        b.setStyleSheet("QPushButton{text-align:left;padding:6px 10px;}")

        def toggle():
            vis = not holder.isVisible()
            holder.setVisible(vis)
            b.setText((u"▾" if vis else u"▸") + b.text()[1:])
        b.clicked.connect(toggle)
        v.addSpacing(6)
        v.addWidget(b)
        v.addWidget(holder)

    def _suggest_strip(self, v):
        """Accueil : « Tu ouvres souvent X : l'épingler ? » (3 au plus, rien sans ton clic)."""
        from jerem_toolbox.core import settings, usage
        if not settings.get("usage_count"):
            return
        data = usage.load()
        dismissed = set(prefs.get("usage_dismissed", []) or [])
        ids = usage.suggest_pins(data, set(self.pins), known=_pins.known_ids(), dismissed=dismissed)
        if not ids:
            return
        self._section(v, u"À ÉPINGLER ?", u"Tu les ouvres souvent : un clic de moins à chaque fois.")
        for tid in ids:
            t = registry.get_tool(tid)
            if t is None:
                continue
            name = QtWidgets.QLabel(u"<b>%s</b>  <span style='color:%s'>· ouvert %d fois</span>" % (
                t.name, style.C["text_faint"], usage.count(data, tid)))
            pin = QtWidgets.QPushButton(u"📌 Épingler")
            pin.setProperty("kind", "primary")
            pin.setCursor(QtCore.Qt.PointingHandCursor)
            pin.clicked.connect(lambda *_, i=tid: (self.toggle_pin(i), QtCore.QTimer.singleShot(0, self._show_home)))
            no = QtWidgets.QPushButton(u"✕")
            no.setProperty("kind", "flat")
            no.setFixedWidth(28)
            no.setToolTip(u"Ne plus proposer")
            no.clicked.connect(lambda *_, i=tid: self._dismiss(i))
            h = QtWidgets.QHBoxLayout()
            h.addWidget(name, 1)
            h.addWidget(pin)
            h.addWidget(no)
            v.addLayout(h)

    def _dismiss(self, tid):
        d = list(prefs.get("usage_dismissed", []) or [])
        if tid not in d:
            d.append(tid)
        prefs.set("usage_dismissed", d)
        QtCore.QTimer.singleShot(0, self._show_home)       # pas pendant le clic du bouton détruit

    def _show_home(self):
        favs = [t for t in (registry.get_tool(i) for i in self.favorites) if t is not None]
        rec_ids = prefs.get(launcher.RECENT_KEY, []) or []
        recents = [t for t in (registry.get_tool(i) for i in rec_ids) if t is not None and t.id not in self.favorites]
        v = self._show_cards(u"Accueil", u"Tes favoris et tes derniers outils. En haut : tes gestes épinglés "
                                         u"(clic droit sur un bouton ou une carte, ou clic molette sur une carte, pour changer la barre).",
                             style.C["accent"], [])
        self._section(v, u"FAVORIS", u"" if favs else u"Clique l'étoile d'un outil pour le retrouver ici.")
        self._add_cards(v, favs, compact=True)
        self._section(v, u"RÉCENTS", u"" if recents else u"Les outils que tu ouvres apparaîtront ici.")
        self._add_cards(v, recents, compact=True)
        self._suggest_strip(v)
        self._section(v, u"PAR CATÉGORIE", u"")
        grid = QtWidgets.QGridLayout()
        grid.setSpacing(6)
        cats = [c for c in registry.CATEGORIES if c.id not in HIDDEN_CATEGORIES]
        for n, c in enumerate(cats):
            b = QtWidgets.QPushButton(_icon(c.icon), u"  %s  (%d)" % (c.name.replace("&", "&&"),
                                                                   len(registry.tools_in(c.id))))
            b.setToolTip(c.tagline)
            b.setCursor(QtCore.Qt.PointingHandCursor)
            b.setStyleSheet("QPushButton{text-align:left;padding:7px 10px;border-left:3px solid %s;}" % c.color)
            b.clicked.connect(lambda *_, i=c.id: self.select_category(i))
            cols = 1 if self._narrow() else 2
            grid.addWidget(b, n // cols, n % cols)
        v.addLayout(grid)
        v.addStretch(1)

    def _section(self, v, title, hint):
        t = QtWidgets.QLabel(title)
        t.setObjectName("sectionTitle")
        v.addWidget(t)
        if hint:
            e = QtWidgets.QLabel(hint)
            e.setObjectName("faint")
            e.setWordWrap(True)
            v.addWidget(e)

    def _open_first_result(self):
        """Entrée dans la recherche : ouvre le premier outil trouvé."""
        text = self.search.text().strip()
        if not text:
            return
        from jerem_toolbox.core import usage
        found = registry.search(text, usage.load())
        if found:
            launcher.run_tool(found[0].id)

    def _on_search(self, text):
        text = _fold(text.strip())
        if not text:
            self._on_category(self.sidebar.currentRow())
            return
        from jerem_toolbox.core import usage
        found = registry.search(text, usage.load())
        v = self._show_cards(u"Recherche : %s" % text, u"%d outil(s)%s" % (
            len(found), u"  ·  Entrée = ouvrir le premier" if found else u""),
                             style.C["accent"], found, empty=u"Aucun outil ne correspond.")
        v.addStretch(1)

    def _show_cards(self, title, subtitle, color, tools, empty=""):
        host = QtWidgets.QWidget()
        host.setObjectName("cardsHost")
        v = QtWidgets.QVBoxLayout(host)
        v.setContentsMargins(14, 12, 14, 14)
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
        self._add_cards(v, tools)
        self.scroll.setWidget(host)
        return v

    def _add_cards(self, v, tools, compact=None):
        """compact=None : les actions d'un clic en petit, les outils à fenêtre en grand."""
        quick = set(t.id for t in registry.QUICK_ACTIONS) | set(t.id for t in registry.VIEW_ACTIONS)
        for tool in tools:
            card = ToolCard(tool, tool.id in self.favorites,
                            compact=(tool.id in quick) if compact is None else compact,
                            pinned=tool.id in self.pins)
            card.hovered.connect(self._show_help)
            card.fav_toggled.connect(self._toggle_fav)
            card.pin_toggled.connect(lambda t: self.toggle_pin(t.id))
            v.addWidget(card)

    def _toggle_fav(self, tool):
        if tool.id in self.favorites:
            self.favorites.remove(tool.id)
        else:
            self.favorites.append(tool.id)
        prefs.set(FAV_KEY, self.favorites)

    # ------------------------------------------------------------------ santé (v0.15)
    def _apply_health(self, result):
        text, sev, tip = _health().pill(result)
        col = {"error": style.C["danger"], "warn": style.C["edit"], "ok": style.C["safe"]}.get(
            sev, style.C["text_dim"])
        from jerem_toolbox.ui.widgets import rgba
        self.health_pill.setText(text)
        self.health_pill.setToolTip(tip)
        self.health_pill.setStyleSheet("QToolButton#healthPill{color:%s;background:%s;border:1px solid %s;}"
                                       "QToolButton#healthPill:hover{background:%s;}"
                                       % (col, rgba(col, 0.12), rgba(col, 0.45), rgba(col, 0.25)))

    # ------------------------------------------------------------------ aide
    def _idle_help(self):
        self.help_panel.setHtml(
            u"<span style='color:#A8A8A8'>Survole un outil pour savoir <b>quand</b> l'utiliser. "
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
            u"<span style='color:#A8A8A8'>Quand :</span> %s"
            % (cat.color if cat else "#fff", tool.name, tool.short, tool.when))

    def _open_docs(self):
        """Documentation DANS Maya (v0.14) : jamais de navigateur ni d'internet (studio hors ligne)."""
        from jerem_toolbox.ui.widgets import show_docs
        self._docs = show_docs(self)


# =========================================================================== API
_WINDOW = {"w": None}


def refresh_pins():
    """Relit les épingles (après « Épingler » depuis une autre fenêtre, ex. Enchaînements)."""
    w = _WINDOW["w"]
    if w is None:
        return
    try:
        w.pins = _pins.load()
        w._rebuild_bar()
    except RuntimeError:          # fenêtre détruite par Maya
        _WINDOW["w"] = None


def _health():
    from jerem_toolbox.tools.scene import health
    return health


def health_changed(result):
    """Appelé par la fenêtre Santé après un contrôle : la pastille suit tout de suite."""
    w = _WINDOW.get("w")
    if w is not None:
        try:
            w._apply_health(result)
        except RuntimeError:        # fenêtre détruite entre-temps
            _WINDOW["w"] = None


def _auto_health():
    """Pastille automatique : contrôles rapides avec un plafond de temps (jamais de gel)."""
    from jerem_toolbox.core import settings
    if not settings.get("health_auto") or _WINDOW.get("w") is None:
        return
    h = _health()
    try:
        h.remember(h.scan(budget=h.AUTO_BUDGET))
    except Exception as e:
        print("[Jerem Toolbox] Santé : %s" % e)


_JOBS = []


def _start_health_jobs():
    """Recalcule la pastille à l'ouverture / la sauvegarde / une nouvelle scène (tués à la fermeture)."""
    _kill_health_jobs()
    for ev in ("SceneOpened", "SceneSaved", "NewSceneOpened"):
        try:
            _JOBS.append(cmds.scriptJob(event=[ev, lambda: QtCore.QTimer.singleShot(300, _auto_health)]))
        except Exception:
            pass


def _kill_health_jobs():
    while _JOBS:
        j = _JOBS.pop()
        try:
            if cmds.scriptJob(exists=j):
                cmds.scriptJob(kill=j, force=True)
        except Exception:
            pass


def close():
    _kill_health_jobs()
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
