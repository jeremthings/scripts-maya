"""
Charte graphique de la toolbox : couleurs, tailles, feuille de style Qt.

Base sombre alignee sur Maya 2022 (#444 / #373737 / #2b2b2b) pour ne pas
"sortir" de l'interface Maya, avec une couleur d'accent par categorie.
"""
import os

from jerem_toolbox import PACKAGE_DIR

ICON_DIR = os.path.join(PACKAGE_DIR, "resources", "icons").replace("\\", "/")

C = {
    "bg": "#2B2B2B",        # fond fenetre
    "panel": "#333333",     # panneaux
    "card": "#3C3C3C",      # cartes outils
    "card_hover": "#464646",
    "line": "#4A4A4A",
    "text": "#E6E6E6",
    "text_dim": "#BDBDBD",     # v0.15 : contrastes AA (>= 4.5:1 sur fond et cartes, voir contrast())
    "text_faint": "#A8A8A8",  # v0.17.1 : 4.64:1 sur les cartes (audit A1)
    "accent": "#4FC1A6",
    "safe": "#6CC17A",
    "edit": "#E5A54B",
    "danger": "#EB8A92",
    "info": "#61AFEF",
}

# Dégradé du gros bouton : texte blanc lisible (>= 4.5:1) sur les deux bouts.
BIG_GRADIENT = ("#16759F", "#1F7A66")
BIG_GRADIENT_HOVER = ("#1B84B2", "#238A73")


def _lum(hex_color):
    h = hex_color.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * out[0] + 0.7152 * out[1] + 0.0722 * out[2]


def contrast(fg, bg):
    """Rapport de contraste WCAG (1 à 21). Texte normal : 4.5 minimum (AA)."""
    a, b = sorted((_lum(fg), _lum(bg)), reverse=True)
    return (a + 0.05) / (b + 0.05)


LEVEL_LABEL = {
    "safe": u"SÛR",
    "edit": u"MODIFIE",
    "danger": u"SAUVEGARDE AVANT",
}
LEVEL_TIP = {
    "safe": u"Ne détruit rien.",
    "edit": u"Modifie la scène. Ctrl+Z annule tout le clic.",
    "danger": u"Supprime ou fusionne des noeuds : fais un Save +1 avant.",
}


PREVIEW_DIR = os.path.join(PACKAGE_DIR, "resources", "previews").replace("\\", "/")


def preview_path(tool_id):
    """GIF d'apercu d'un outil : perso (Documents/maya/jerem_toolbox/previews) puis livre."""
    try:
        from jerem_toolbox.core import prefs
        user = os.path.join(prefs.user_dir(), "previews", tool_id + ".gif")
        if os.path.isfile(user):
            return user.replace("\\", "/")
    except Exception:
        pass
    p = os.path.join(PREVIEW_DIR, tool_id + ".gif")
    return p.replace("\\", "/") if os.path.isfile(p) else ""


def icon_path(name):
    """Chemin d'une icone PNG de la toolbox ('' si absente)."""
    p = os.path.join(ICON_DIR, name + ".png").replace("\\", "/")
    return p if os.path.isfile(p) else ""


QSS = """
QWidget { color: %(text)s; font-size: 12px; }
QWidget#jtbRoot, QDialog#jtbDialog, QWidget#jtbPage { background: %(bg)s; }
QScrollArea, QStackedWidget { background: transparent; border: none; }
QScrollArea > QWidget > QWidget { background: transparent; }
QToolTip { background: #1F1F1F; color: %(text)s; border: 1px solid %(line)s; padding: 6px; }

QLabel#h1 { font-size: 15px; font-weight: 600; }
QLabel#h2 { font-size: 13px; font-weight: 600; }
QLabel#dim { color: %(text_dim)s; }
QLabel#section {
    color: %(text_dim)s; font-size: 11px; font-weight: 700; letter-spacing: 1px;
    border-bottom: 1px solid %(line)s; padding: 6px 0 3px 0;
}
QLabel#faint { color: %(text_faint)s; font-size: 11px; }
QLabel#when {
    color: %(text_dim)s; background: %(panel)s; border-left: 3px solid %(accent)s;
    padding: 6px 8px; border-radius: 3px;
}

QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QPlainTextEdit, QTextEdit {
    background: #232323; border: 1px solid %(line)s; border-radius: 4px; padding: 4px 6px;
    selection-background-color: #3d6e63;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus,
QPlainTextEdit:focus { border-color: %(accent)s; }
QComboBox QAbstractItemView { background: #232323; selection-background-color: #3d6e63; }

QPushButton {
    background: #4A4A4A; border: 1px solid #555555; border-radius: 4px;
    padding: 5px 10px; min-height: 18px;
}
QPushButton:hover { background: #575757; border-color: #6A6A6A; }
QPushButton:pressed { background: #3A3A3A; }
QPushButton:disabled { color: #6F6F6F; background: #3A3A3A; }
QPushButton[kind="primary"] { background: #2F6F60; border-color: #3E8C7A; font-weight: 600; }
QPushButton[kind="primary"]:hover { background: #378270; }
QPushButton[kind="danger"] { background: #7A3A40; border-color: #96474F; font-weight: 600; }
QPushButton[kind="danger"]:hover { background: #8C434A; }
QLabel#question { color: %(text_dim)s; font-size: 12px; }
QToolButton#moreBtn { background: transparent; border: 1px solid #4A4A4A; border-radius: 5px; color: #CFCFCF;
    font-size: 14px; font-weight: 700; padding: 0; }
QToolButton#moreBtn:hover { background: #3F3F3F; border-color: #5A5A5A; }
QToolButton#moreBtn::menu-indicator { image: none; width: 0; }
QPushButton[kind="flat"] { background: transparent; border: 1px solid #4A4A4A; color: #CFCFCF; }
QPushButton[kind="flat"]:hover { background: #3F3F3F; border-color: #555555; }
QPushButton[kind="flat"]:checked { background: #2F6F60; border-color: %(accent)s; color: white; font-weight: 600; }
QToolButton {
    background: transparent; border: 1px solid %(line)s; border-radius: 4px; padding: 3px 6px;
    color: #CFCFCF;
}
QToolButton:hover { background: #3F3F3F; border-color: #555555; }
QToolButton::menu-indicator { image: none; width: 0; }

QTabWidget::pane { border: 1px solid %(line)s; border-radius: 4px; top: -1px; background: %(panel)s; }
QTabBar::tab {
    background: #303030; color: %(text_dim)s; padding: 6px 12px; border: 1px solid %(line)s;
    border-bottom: none; border-top-left-radius: 4px; border-top-right-radius: 4px; margin-right: 2px;
}
QTabBar::tab:selected { background: %(panel)s; color: %(text)s; }
QTabBar::tab:hover { color: %(text)s; }

QGroupBox {
    border: 1px solid %(line)s; border-radius: 5px; margin-top: 14px; padding: 8px 6px 6px 6px;
    background: %(panel)s;
}
QGroupBox::title { subcontrol-origin: margin; left: 8px; padding: 0 4px; color: %(text_dim)s;
    font-size: 11px; font-weight: 700; letter-spacing: 1px; }

QTreeWidget, QTableWidget, QListWidget {
    background: #262626; alternate-background-color: #2C2C2C; border: 1px solid %(line)s;
    border-radius: 4px; gridline-color: #333333; outline: 0;
}
QTreeWidget::item, QTableWidget::item, QListWidget::item { padding: 3px; }
QTreeWidget::item:selected, QTableWidget::item:selected, QListWidget::item:selected {
    background: #3d6e63; color: white;
}
QHeaderView::section {
    background: #303030; color: %(text_dim)s; border: none; border-right: 1px solid #262626;
    padding: 4px 6px; font-weight: 600;
}
QScrollBar:vertical { background: transparent; width: 10px; margin: 0; }
QScrollBar::handle:vertical { background: #555555; border-radius: 4px; min-height: 24px; }
QScrollBar::handle:vertical:hover { background: #6A6A6A; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; width: 0; }
QScrollBar:horizontal { background: transparent; height: 10px; }
QScrollBar::handle:horizontal { background: #555555; border-radius: 4px; min-width: 24px; }
QCheckBox::indicator, QTreeWidget::indicator { width: 13px; height: 13px; border-radius: 3px; }
QCheckBox::indicator:unchecked, QTreeWidget::indicator:unchecked { border: 1px solid #707070; background: #232323; }
QCheckBox::indicator:unchecked:hover, QTreeWidget::indicator:unchecked:hover { border-color: %(accent)s; }
QCheckBox::indicator:checked, QTreeWidget::indicator:checked { border: 1px solid %(accent)s; background: %(accent)s; }
QProgressBar {
    background: #232323; border: 1px solid %(line)s; border-radius: 4px; text-align: center; height: 14px;
}
QProgressBar::chunk { background: %(accent)s; border-radius: 3px; }
QSplitter::handle { background: %(bg)s; }
QSlider { min-height: 20px; }
QSlider::groove:horizontal {
    height: 6px; background: #191919; border: 1px solid #6A6A6A; border-radius: 3px;
}
QSlider::sub-page:horizontal { background: #3E9C86; border: 1px solid %(accent)s; border-radius: 3px; }
QSlider::add-page:horizontal { background: #191919; border: 1px solid #6A6A6A; border-radius: 3px; }
QSlider::handle:horizontal {
    width: 14px; height: 14px; margin: -5px 0; border-radius: 7px;
    background: #F0F0F0; border: 2px solid #2B2B2B;
}
QSlider::handle:horizontal:hover { background: white; border-color: %(accent)s; }
QSlider::sub-page:horizontal:disabled { background: #4A4A4A; border-color: #5A5A5A; }
QSlider::handle:horizontal:disabled { background: #7A7A7A; }
QSlider::groove:vertical { width: 6px; background: #191919; border: 1px solid #6A6A6A; border-radius: 3px; }
QSlider::handle:vertical { width: 14px; height: 14px; margin: 0 -5px; border-radius: 7px; background: #F0F0F0;
    border: 2px solid #2B2B2B; }
""" % C
