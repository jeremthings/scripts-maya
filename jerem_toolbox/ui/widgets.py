# -*- coding: utf-8 -*-
"""
Widgets partages par les outils Qt de la toolbox.

ToolDialog donne a chaque outil la meme tete :
    [icone] Nom de l'outil              [pastille niveau] [?]
    | Quand l'utiliser : ...
    ... contenu de l'outil ...
    barre de statut (resultat du dernier clic)

Usage dans un outil :

    class MonOutil(ToolDialog):
        TOOL_ID = "mon_outil"            # id du registry
        def build(self, layout): ...     # remplir l'interface

    def show():
        return MonOutil.launch()
"""
from jerem_toolbox import registry
from jerem_toolbox.core.qt import QtCore, QtGui, QtWidgets, maya_main_window
from jerem_toolbox.ui import style


def button(text, slot=None, kind=None, tip=None, icon=None, min_width=None):
    b = QtWidgets.QPushButton(text)
    b.setAutoDefault(False)          # v0.17.1 : Entrée dans un champ ne « clique » plus ce bouton
    if kind:
        b.setProperty("kind", kind)
    if tip:
        b.setToolTip(tip)
    if icon:
        p = style.icon_path(icon)
        if p:
            b.setIcon(QtGui.QIcon(p))
            b.setIconSize(QtCore.QSize(16, 16))
    if min_width:
        b.setMinimumWidth(min_width)
    if slot:
        b.clicked.connect(lambda *_: slot())
    b.setCursor(QtCore.Qt.PointingHandCursor)
    return b


LOAD_QSS = ("QProgressBar#loadBar{background:#1E1E1E;border:none;border-radius:8px;color:#CFCFCF;font-size:10px;"
            "text-align:center;}QProgressBar#loadBar::chunk{border-radius:8px;background:qlineargradient("
            "x1:0,y1:0,x2:1,y2:0,stop:0 %s, stop:1 %s);}" % style.BIG_GRADIENT)

BIG_QSS = ("QPushButton{border:none;border-radius:8px;color:white;font-size:14px;font-weight:700;"
           "letter-spacing:1px;padding:12px;background:qlineargradient(x1:0,y1:0,x2:1,y2:0,"
           "stop:0 %s, stop:1 %s);} QPushButton:hover{background:qlineargradient("
           "x1:0,y1:0,x2:1,y2:0,stop:0 %s, stop:1 %s);} QPushButton:pressed{"
           "background:#12648A;} QPushButton:disabled{background:#3A3A3A;color:#777;}"
           % (style.BIG_GRADIENT + style.BIG_GRADIENT_HOVER))


def big_button(text, slot=None, tip=None):
    """Le bouton principal d'un outil (degrade), un seul par fenetre."""
    b = QtWidgets.QPushButton(text)
    b.setAutoDefault(False)
    b.setStyleSheet(BIG_QSS)
    b.setCursor(QtCore.Qt.PointingHandCursor)
    b.setMinimumHeight(44)
    if tip:
        b.setToolTip(tip)
    if slot:
        b.clicked.connect(lambda *_: slot())
    return b


class StatBox(QtWidgets.QFrame):
    """Compteur : grand chiffre + legende (ex : N-GONS TROUVES)."""

    def __init__(self, caption, parent=None):
        super(StatBox, self).__init__(parent)
        self.setStyleSheet("QFrame{background:#232323;border:1px solid #4A4A4A;border-radius:6px;}"
                           "QLabel{border:none;}")
        v = QtWidgets.QVBoxLayout(self)
        v.setContentsMargins(6, 6, 6, 6)
        v.setSpacing(0)
        self.value = QtWidgets.QLabel(u"-")
        self.value.setAlignment(QtCore.Qt.AlignCenter)
        self.value.setStyleSheet("font-size:18px;font-weight:700;color:#E6E6E6;")
        cap = QtWidgets.QLabel(caption)
        cap.setAlignment(QtCore.Qt.AlignCenter)
        cap.setStyleSheet("font-size:9px;color:#A8A8A8;letter-spacing:1px;")
        v.addWidget(self.value)
        v.addWidget(cap)

    def set_value(self, v):
        self.value.setText(u"%s" % v)


def stat_box(caption):
    return StatBox(caption)


def remember_recent(key, path, n=8):
    """Ajoute un dossier / fichier en tête de la liste des récents (préférences)."""
    from jerem_toolbox.core import prefs
    path = (path or u"").strip()
    if not path:
        return
    items = [p for p in (prefs.get("recent_" + key, []) or []) if p != path]
    prefs.set("recent_" + key, ([path] + items)[:n])


def recent_button(edit, key, on_pick=None):
    """Petit bouton ▾ : les derniers dossiers / fichiers utilisés dans ce champ."""
    from jerem_toolbox.core import prefs
    b = QtWidgets.QToolButton()
    b.setText(u"▾")
    b.setToolTip(u"Récents")
    b.setPopupMode(QtWidgets.QToolButton.InstantPopup)
    b.setCursor(QtCore.Qt.PointingHandCursor)
    menu = QtWidgets.QMenu(b)

    def fill():
        menu.clear()
        items = prefs.get("recent_" + key, []) or []
        if not items:
            menu.addAction(u"(aucun récent)").setEnabled(False)
        for p in items:
            a = menu.addAction(p)
            a.triggered.connect(lambda *_, p=p: (edit.setText(p), on_pick() if on_pick else None))
        if items:
            menu.addSeparator()
            menu.addAction(u"Vider la liste", lambda: prefs.set("recent_" + key, []))
    menu.aboutToShow.connect(fill)
    b.setMenu(menu)
    return b


class FlowLayout(QtWidgets.QLayout):
    """Disposition qui passe à la ligne (pastilles, tags) : jamais de défilement horizontal."""

    def __init__(self, parent=None, spacing=5):
        super(FlowLayout, self).__init__(parent)
        self._items = []
        self._space = spacing
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, i):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):
        return QtCore.Qt.Orientations(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self._layout(QtCore.QRect(0, 0, width, 0), True)

    def setGeometry(self, rect):
        super(FlowLayout, self).setGeometry(rect)
        self._layout(rect, False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        size = QtCore.QSize()
        for it in self._items:
            size = size.expandedTo(it.minimumSize())
        return size

    def _layout(self, rect, test):
        x, y, line = rect.x(), rect.y(), 0
        for it in self._items:
            hint = it.sizeHint()
            nx = x + hint.width() + self._space
            if nx - self._space > rect.right() and line > 0:
                x, y = rect.x(), y + line + self._space
                nx, line = x + hint.width() + self._space, 0
            if not test:
                it.setGeometry(QtCore.QRect(QtCore.QPoint(x, y), hint))
            x, line = nx, max(line, hint.height())
        return y + line - rect.y()


def log_panel(placeholder=u"", min_height=70):
    """Journal monospace en lecture seule (compte rendu des moteurs qui font des print)."""
    log = QtWidgets.QPlainTextEdit()
    log.setReadOnly(True)
    log.setLineWrapMode(QtWidgets.QPlainTextEdit.NoWrap)
    f = QtGui.QFont("Consolas")
    f.setStyleHint(QtGui.QFont.Monospace)
    log.setFont(f)
    log.setPlaceholderText(placeholder)
    log.setMinimumHeight(min_height)
    return log


class _Tee(object):
    def __init__(self, out, sink):
        self.out, self.sink = out, sink

    def write(self, text):
        try:
            self.out.write(text)
        except Exception:
            pass
        self.sink(text)

    def flush(self):
        try:
            self.out.flush()
        except Exception:
            pass


def run_logged(log, fn, *args, **kwargs):
    """Lance fn en copiant ses print dans log (la console Maya garde tout). Vide le journal avant."""
    import sys
    log.clear()

    def sink(text):
        log.moveCursor(QtGui.QTextCursor.End)
        log.insertPlainText(text)
    old = sys.stdout
    sys.stdout = _Tee(old, sink)
    try:
        return fn(*args, **kwargs)
    finally:
        sys.stdout = old
        log.moveCursor(QtGui.QTextCursor.Start)
        log.ensureCursorVisible()


def dot_icon(color, size=12):
    """Pastille ronde (icone de ligne de tableau)."""
    pm = QtGui.QPixmap(size, size)
    pm.fill(QtCore.Qt.transparent)
    p = QtGui.QPainter(pm)
    p.setRenderHint(QtGui.QPainter.Antialiasing)
    p.setBrush(QtGui.QColor(color))
    p.setPen(QtCore.Qt.NoPen)
    p.drawEllipse(1, 1, size - 2, size - 2)
    p.end()
    return QtGui.QIcon(pm)


def rgba(hex_color, alpha):
    """'#61AFEF', 0.2 -> 'rgba(97,175,239,0.2)' (Qt lit #RRGGBBAA comme #AARRGGBB : à éviter)."""
    h = hex_color.lstrip("#")
    return "rgba(%d,%d,%d,%s)" % (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), alpha)


def hline():
    f = QtWidgets.QFrame()
    f.setFrameShape(QtWidgets.QFrame.HLine)
    f.setStyleSheet("color: #4A4A4A;")
    return f


def label(text, obj=None, wrap=True):
    lb = QtWidgets.QLabel(text)
    if obj:
        lb.setObjectName(obj)
    lb.setWordWrap(wrap)
    return lb


def row(*widgets, **kw):
    """Ligne horizontale de widgets (stretch=True ajoute un ressort a la fin)."""
    h = QtWidgets.QHBoxLayout()
    h.setSpacing(kw.get("spacing", 6))
    for w in widgets:
        if w is None:
            h.addStretch(1)
        elif isinstance(w, QtWidgets.QLayout):
            h.addLayout(w)
        else:
            h.addWidget(w)
    if kw.get("stretch"):
        h.addStretch(1)
    return h


# --------------------------------------------------------------------------- cartes de problème
# Le langage commun des écrans « où regarder » (Model Check, Santé) : rouge = à corriger,
# orange = à vérifier, gris = info, vert = propre. Toujours les mêmes couleurs et les mêmes mots.
SEV_TXT = {"error": u"Erreur", "warn": u"À vérifier", "info": u"Info"}


def sev_color(sev):
    return {"error": style.C["danger"], "warn": style.C["edit"], "info": style.C["text_dim"],
            "ok": style.C["safe"]}.get(sev, style.C["text_dim"])


def issue_card(title, count, sev, group, help_text, buttons=()):
    """Carte d'un problème : titre + nombre + gravité · rubrique, une ligne d'explication, et les
    boutons d'action à droite (Voir, Corriger, → outil). buttons = widgets déjà construits."""
    col = sev_color(sev)
    f = QtWidgets.QFrame()
    f.setObjectName("issueCard")
    f.setAttribute(QtCore.Qt.WA_StyledBackground, True)
    f.setStyleSheet("#issueCard{background:%s;border:1px solid %s;border-left:3px solid %s;"
                    "border-radius:6px;}" % (rgba(col, 0.07), rgba(col, 0.25), col))
    h = QtWidgets.QHBoxLayout(f)
    h.setContentsMargins(12, 8, 8, 8)
    h.setSpacing(6)
    v = QtWidgets.QVBoxLayout()
    v.setSpacing(2)
    t = QtWidgets.QLabel(u"<b>%s</b> &nbsp;<span style='color:%s'>%s</span> &nbsp;"
                         u"<span style='color:%s;font-size:10px'>%s%s</span>" % (
                             title, col, count, style.C["text_faint"], SEV_TXT.get(sev, sev),
                             (u" · " + group) if group else u""))
    t.setStyleSheet("background:transparent;")
    v.addWidget(t)
    if help_text:
        hl = QtWidgets.QLabel(help_text)
        hl.setWordWrap(True)
        hl.setStyleSheet("color:%s;font-size:11px;background:transparent;" % style.C["text_dim"])
        v.addWidget(hl)
    h.addLayout(v, 1)
    for b in buttons:
        if b is not None:
            h.addWidget(b)
    return f


def verdict_label():
    lb = QtWidgets.QLabel()
    lb.setObjectName("verdict")
    lb.setWordWrap(True)
    return lb


def set_verdict(lb, text, col):
    lb.setText(text)
    lb.setStyleSheet("#verdict{font-size:15px;font-weight:700;color:%s;background:%s;border-radius:8px;"
                     "padding:10px 12px;}" % (col, rgba(col, 0.12)))


def clear_layout(layout):
    """Vide un layout tout de suite (les widgets disparaissent avant le prochain affichage)."""
    while layout.count():
        it = layout.takeAt(0)
        w = it.widget() if it is not None else None
        if w is not None:
            w.setParent(None)
            w.deleteLater()


def level_badge(level):
    color = style.C.get(level, style.C["text_dim"])
    lb = QtWidgets.QLabel(style.LEVEL_LABEL.get(level, level.upper()))
    lb.setToolTip(style.LEVEL_TIP.get(level, ""))
    lb.setStyleSheet(
        "QLabel { color: %s; border: 1px solid %s; border-radius: 8px;"
        " padding: 1px 7px; font-size: 10px; font-weight: 700; }" % (color, color))
    lb.setSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed)   # jamais étirée (v0.17.1)
    return lb


def help_html(tool):
    """Fiche d'aide d'un outil en HTML (meme texte que docs/TOOLS.md)."""
    cat = registry.get_category(tool.category)
    color = cat.color if cat else style.C["accent"]
    how = tool.how.replace("\n", "<br>")
    parts = [
        "<h2 style='color:%s;margin:0'>%s</h2>" % (color, tool.name),
        "<p style='color:#cfcfcf'>%s</p>" % tool.short,
        "<h3>Quand l'utiliser</h3><p>%s</p>" % tool.when,
        "<h3>Comment</h3><p>%s</p>" % how,
    ]
    if tool.notes:
        parts.append("<h3>A savoir</h3><p>%s</p>" % tool.notes)
    parts.append("<p style='color:#A8A8A8'>Niveau : <b>%s</b> - %s</p>" % (
        style.LEVEL_LABEL.get(tool.level, tool.level), style.LEVEL_TIP.get(tool.level, "")))
    if tool.origin:
        parts.append("<p style='color:#A8A8A8;font-size:10px'>Origine : %s<br>Module : %s</p>"
                     % (tool.origin, tool.dotted))
    return "".join(parts)


def preview_label(tool_id, width=320):
    """QLabel qui joue le GIF d'apercu de l'outil (None si pas de GIF ou GIF desactives)."""
    from jerem_toolbox.core import settings
    if not settings.get("help_gifs"):
        return None
    path = style.preview_path(tool_id)
    if not path:
        return None
    lb = QtWidgets.QLabel()
    movie = QtGui.QMovie(path)
    movie.setScaledSize(QtCore.QSize(width, int(width * 9 / 16)))
    lb.setMovie(movie)
    lb.setAlignment(QtCore.Qt.AlignCenter)
    lb._movie = movie          # garder une reference
    movie.start()
    return lb


DOC_FILES = [(u"Les outils", "TOOLS.md"), (u"Tests à faire", "TESTS.md"), (u"Installation", "INSTALL.md"),
             (u"Feuille de route UX", "ROADMAP_UX.md")]


def show_docs(parent=None, name="TOOLS.md"):
    """Lecteur de documentation intégré : lit les .md de docs/ (hors ligne). Aucun lien externe
    ne s'ouvre (pas de navigateur au studio) ; les liens entre docs locales restent cliquables."""
    import os
    import re
    import jerem_toolbox
    docs = os.path.join(jerem_toolbox.ROOT_DIR, "docs")
    dlg = QtWidgets.QDialog(parent)
    dlg.setWindowTitle(u"Jerem Toolbox - documentation")
    dlg.resize(760, 720)
    v = QtWidgets.QVBoxLayout(dlg)
    pick = QtWidgets.QComboBox()
    for title, fn in DOC_FILES:
        if os.path.isfile(os.path.join(docs, fn)):
            pick.addItem(title, fn)
    find = QtWidgets.QLineEdit()
    find.setPlaceholderText(u"Chercher dans la page (Entrée = suivant)")
    v.addLayout(row(pick, find))
    view = QtWidgets.QTextBrowser()
    view.setOpenExternalLinks(False)
    view.setOpenLinks(False)
    view.setSearchPaths([docs])

    def load(fn):
        path = os.path.join(docs, fn)
        try:
            with open(path, "rb") as f:
                text = f.read().decode("utf-8")
        except (IOError, OSError):
            text = u"Introuvable : %s" % path
        if hasattr(view, "setMarkdown"):
            # le Markdown de Qt avale la page sur du HTML mêlé (<a id>, <sub>, <img>) ou un « <nom> »
            # du texte pris pour une balise : on retire les balises et on échappe le reste
            text = re.sub(r"</?(?:a|sub|sup|img|br|details|summary)\b[^>\n]*>", "", text)
            text = text.replace("<", "&lt;")
            view.document().setBaseUrl(QtCore.QUrl.fromLocalFile(path))
            view.setMarkdown(text)
        else:
            view.setPlainText(text)

    def link(url):
        target = url.toString()
        if target.startswith("#"):
            view.scrollToAnchor(target[1:])
        elif target.endswith(".md") and "://" not in target:
            i = pick.findData(os.path.basename(target))
            if i >= 0:
                pick.setCurrentIndex(i)
        else:
            QtWidgets.QToolTip.showText(QtGui.QCursor.pos(), u"Lien externe : pas d'ouverture (hors ligne).")

    view.anchorClicked.connect(link)
    pick.currentIndexChanged.connect(lambda *_: load(pick.currentData()))
    find.returnPressed.connect(lambda: view.find(find.text()) or (
        view.moveCursor(QtGui.QTextCursor.Start), view.find(find.text())))
    v.addWidget(view, 1)
    i = pick.findData(name)
    pick.setCurrentIndex(max(0, i))
    load(pick.currentData() or name)
    dlg.show()
    return dlg


def show_help(tool, parent=None):
    dlg = QtWidgets.QDialog(parent or maya_main_window())
    dlg.setObjectName("jtbDialog")
    dlg.setStyleSheet(style.QSS)
    dlg.setWindowTitle(u"Aide - %s" % tool.name)
    dlg.resize(460, 420)
    v = QtWidgets.QVBoxLayout(dlg)
    gif = preview_label(tool.id)
    if gif is not None:
        dlg.resize(460, 640)
        v.addWidget(gif)
    txt = QtWidgets.QTextBrowser()
    txt.setOpenExternalLinks(True)
    txt.setHtml(help_html(tool))
    txt.setStyleSheet("QTextBrowser { background:#262626; border:none; padding:8px; }")
    v.addWidget(txt)
    v.addLayout(row(None, button("Fermer", dlg.accept)))
    dlg.show()
    return dlg


class ToolDialog(QtWidgets.QDialog):
    """Fenetre standard d'un outil de la toolbox (une seule instance a la fois)."""

    TOOL_ID = None
    DEFAULT_SIZE = (520, 600)
    _instances = {}

    def __init__(self, parent=None, embedded=False):
        """embedded=True : la fenêtre devient un simple panneau (onglet d'une autre fenêtre, ex. les
        modes d'Assign+) : ni en-tête ni « Quand », marges nulles, même moteur et mêmes boutons."""
        super(ToolDialog, self).__init__(parent or maya_main_window())
        self.tool = registry.get_tool(self.TOOL_ID) if self.TOOL_ID else None
        self.embedded = embedded
        self.setObjectName("jtbDialog")
        if embedded:
            self.setWindowFlags(QtCore.Qt.Widget)
        else:
            self.setWindowFlags(self.windowFlags() | QtCore.Qt.Window)
            self.setAttribute(QtCore.Qt.WA_DeleteOnClose, True)
            self.setStyleSheet(style.QSS)
            self.resize(*self.DEFAULT_SIZE)
        self.setWindowTitle(self.tool.name if self.tool else "Jerem Toolbox")

        outer = QtWidgets.QVBoxLayout(self)
        if embedded:
            outer.setContentsMargins(0, 10, 0, 0)
        else:
            outer.setContentsMargins(14, 12, 14, 10)  # échelle commune : 4 / 8 / 12 / 14 px
        outer.setSpacing(10)

        if self.tool and not embedded:
            outer.addLayout(self._header())
            when = label(u"<b>Quand :</b> " + self.tool.when, "when")
            outer.addWidget(when)

        self.body = QtWidgets.QVBoxLayout()
        self.body.setSpacing(10)
        outer.addLayout(self.body, 1)

        # barre de chargement fine (v0.15) : visible seulement pendant un calcul long
        self.load_bar = QtWidgets.QProgressBar()
        self.load_bar.setObjectName("loadBar")
        self.load_bar.setTextVisible(True)
        self.load_bar.setFixedHeight(16)
        self.load_bar.setStyleSheet(LOAD_QSS)
        self.load_bar.hide()
        outer.addWidget(self.load_bar)
        self.status_label = label("", "faint")
        outer.addWidget(self.status_label)

        self.build(self.body)

    # -- a surcharger -------------------------------------------------------
    def build(self, layout):
        pass

    def keyPressEvent(self, event):
        """Entrée / Retour ne déclenchent AUCUN bouton par défaut (bug v0.17 : Entrée dans un champ
        texte ouvrait l'aide, premier bouton créé). Échap ferme toujours la fenêtre."""
        if event.key() in (QtCore.Qt.Key_Return, QtCore.Qt.Key_Enter):
            event.accept()
            return
        super(ToolDialog, self).keyPressEvent(event)

    def showEvent(self, event):
        for b in self.findChildren(QtWidgets.QPushButton):     # boutons créés hors des helpers
            b.setAutoDefault(False)
            b.setDefault(False)
        super(ToolDialog, self).showEvent(event)
        if not self.embedded:
            self.fit_height()

    def fit_height(self):
        """Grandit la fenêtre si ses textes sur plusieurs lignes demandent plus de place que
        DEFAULT_SIZE (sinon Qt écrase les champs : bug vu sur Grid Fill / NGon Fixer, v0.17.1).
        Ne rapetisse jamais, ne dépasse pas l'écran."""
        lay = self.layout()
        if lay is None or not lay.hasHeightForWidth():
            return
        need = lay.totalHeightForWidth(self.width())
        if need <= self.height():
            return
        try:
            scr = (self.screen() if hasattr(self, "screen") else None) or QtWidgets.QApplication.primaryScreen()
            need = min(need, scr.availableGeometry().height() - 60)
        except Exception:
            pass
        if need > self.height():
            self.resize(self.width(), need)

    # -- utilitaires --------------------------------------------------------
    def _header(self):
        h = QtWidgets.QHBoxLayout()
        p = style.icon_path(self.tool.icon)
        if p:
            ic = QtWidgets.QLabel()
            ic.setPixmap(QtGui.QPixmap(p).scaled(
                30, 30, QtCore.Qt.KeepAspectRatio, QtCore.Qt.SmoothTransformation))
            h.addWidget(ic)
        col = QtWidgets.QVBoxLayout()
        col.setSpacing(0)
        col.addWidget(label(self.tool.name, "h1", wrap=False))
        q = registry.question(self.tool.id)          # gabarit v0.16 : la question à laquelle l'outil répond
        sub = label(q if q else self.tool.short, "question" if q else "faint")
        sub.setToolTip(self.tool.short)
        col.addWidget(sub)
        h.addLayout(col, 1)
        h.addWidget(level_badge(self.tool.level), 0, QtCore.Qt.AlignTop)
        # « ⋯ » : réglages, presets, import / export, rapports. Caché tant qu'il est vide.
        self.more_menu = QtWidgets.QMenu(self)
        self.more_btn = QtWidgets.QToolButton()
        self.more_btn.setObjectName("moreBtn")
        self.more_btn.setText(u"⋯")
        self.more_btn.setToolTip(u"Réglages, presets, import / export")
        self.more_btn.setPopupMode(QtWidgets.QToolButton.InstantPopup)
        self.more_btn.setMenu(self.more_menu)
        self.more_btn.setCursor(QtCore.Qt.PointingHandCursor)
        self.more_btn.setFixedSize(28, 26)
        self.more_btn.hide()
        h.addWidget(self.more_btn, 0, QtCore.Qt.AlignTop)
        hb = button("?", lambda: show_help(self.tool, self), kind="flat",
                    tip=u"Aide complète de l'outil")
        hb.setFixedWidth(28)
        h.addWidget(hb, 0, QtCore.Qt.AlignTop)
        return h

    def add_more(self, text, slot=None, tip=None, separator=False):
        """Range une action secondaire dans « ⋯ » (en-tête). Retourne la QAction (cochable au besoin)."""
        if not hasattr(self, "more_menu"):
            return None
        if separator and self.more_menu.actions():
            self.more_menu.addSeparator()
        act = self.more_menu.addAction(text)
        if tip:
            act.setToolTip(tip)
        if slot:
            act.triggered.connect(lambda *_: slot())
        self.more_btn.show()
        return act

    def add_option(self, text, default, value=None, tip=None, on_change=None, separator=False):
        """Option cochable dans « ⋯ ». default = la valeur habituelle ; value = valeur de départ
        (mémorisée par l'outil). Quand une option diffère de l'habitude, « ⋯ » porte un point (v0.17) :
        un réglage caché ne s'oublie pas."""
        act = self.add_more(text, tip=tip, separator=separator)
        if act is None:
            return None
        act.setCheckable(True)
        act.setChecked(default if value is None else bool(value))
        act.setData(bool(default))
        act.toggled.connect(lambda *_: self._more_dot())
        if on_change:
            act.toggled.connect(lambda on: on_change(bool(on)))
        self._more_dot()
        return act

    def _more_dot(self):
        if not hasattr(self, "more_btn"):
            return
        off = [a.text() for a in self.more_menu.actions()
               if a.isCheckable() and a.data() is not None and a.isChecked() != bool(a.data())]
        self.more_btn.setText(u"⋯•" if off else u"⋯")
        self.more_btn.setToolTip(u"Réglé autrement que d'habitude : " + u" ; ".join(off) if off
                                 else u"Réglages, presets, import / export")
        self.more_btn.setStyleSheet("QToolButton#moreBtn{color:%s;border-color:%s;}" % (
            style.C["edit"], style.C["edit"]) if off else "")

    def loading(self, i, n, text=u""):
        """Avance la barre de chargement (i sur n) ; i >= n la cache. Rafraîchit l'affichage pour que
        l'artiste voie que ça travaille (et sur quoi), même pendant un long contrôle."""
        if n <= 0 or i >= n:
            self.load_bar.hide()
            if self.load_bar.property("busy"):
                QtWidgets.QApplication.restoreOverrideCursor()
            self.load_bar.setProperty("busy", False)
            return
        if not self.load_bar.property("busy"):
            self.load_bar.setProperty("busy", True)
            QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.WaitCursor)
        self.load_bar.setMaximum(n)
        self.load_bar.setValue(i)
        self.load_bar.setFormat(u"%s  %d / %d" % (text, i + 1, n) if text else u"%d / %d" % (i + 1, n))
        self.load_bar.show()
        QtWidgets.QApplication.processEvents(QtCore.QEventLoop.ExcludeUserInputEvents)

    def status(self, text, level="info"):
        color = {"ok": style.C["safe"], "warn": style.C["edit"],
                 "error": style.C["danger"]}.get(level, style.C["text_dim"])
        self.status_label.setStyleSheet("color: %s;" % color)
        self.status_label.setText(text)
        print("[%s] %s" % (self.tool.name if self.tool else "Toolbox", text))

    @classmethod
    def launch(cls):
        old = cls._instances.get(cls.__name__)
        try:
            if old is not None:
                old.close()
        except RuntimeError:
            pass
        dlg = cls()
        cls._instances[cls.__name__] = dlg
        dlg.show()
        dlg.raise_()
        return dlg
