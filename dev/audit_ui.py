# -*- coding: utf-8 -*-
"""
Audit UI/UX automatique (v0.17.1) : ouvre CHAQUE fenêtre d'outil (hors Maya, PySide6 offscreen) et
enchaîne des vérifications de mise en page, de texte, de cohérence et d'accessibilité.

    python dev/audit_ui.py            # rapport complet (erreurs + avertissements)
    python dev/audit_ui.py --errors   # erreurs seulement (utilisé par dev/check.py)

ERREUR = défaut visible (champ écrasé, texte coupé, débordement) : check.py échoue.
AVERT. = à regarder (fenêtre très vide, bouton sans info-bulle...) : n'échoue pas.

Familles de vérifications :
  G géométrie   G1 champ écrasé · G2 débordement à droite · G3 cible de clic < 22 px · G4 fenêtre > 1280x900
  T textes      T1 texte de bouton coupé · T2 libellé non replié coupé · T3 en-tête de tableau coupé
                T4 mot anglais dans l'interface · T5 gros bouton pas en MAJUSCULES · T6 liste déroulante trop étroite
  C cohérence   C1 plus d'un gros bouton visible · C2 deux boutons au même texte · C3 marges hors gabarit
                C4 fenêtre vide à plus de 45 % · C5 bouton icône seule sans info-bulle
  K clavier     K1 Entrée dans un champ texte ne déclenche aucun bouton · K2 Échap ferme la fenêtre
  O onglets     chaque onglet (QTabWidget) et chaque page de Paramètres est audité, pas seulement le 1er
  M principale  fenêtre principale : accueil, chaque catégorie, recherche (« canette »), 360 px de large
  A accessib.   A1 contraste des couleurs de texte (WCAG AA 4.5:1)
  R registre    R1 question finit par « ? » et <= 60 car. · R2 « Quand » présent · R3 icône présente · R4 nom <= 26 car.
  S étagère     S1 icônes des boutons d'étagère par défaut présentes
"""
from __future__ import print_function

import importlib
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ENGLISH = (u"Reset", u"Apply", u"Cancel", u"Browse", u"Settings", u"Delete", u"Save", u"Load", u"Refresh",
           u"Clear", u"Run", u"Select", u"Import all", u"Close", u"Remove", u"Add", u"Undo", u"Open", u"Rename")
# « Export » est aussi du français d'atelier (un export) : accepté.
ENGLISH_OK = (u"Save +1",)            # nom d'outil assumé
CLICKABLE = None


def _text(w):
    try:
        return w.text()
    except Exception:
        return u""


def _in_item_view(w, QtWidgets):
    p = w.parentWidget()
    while p is not None:
        if isinstance(p, QtWidgets.QAbstractItemView):
            return True
        p = p.parentWidget()
    return False


def _is_big(w):
    return "letter-spacing:1px" in (w.styleSheet() or "")


def audit_window(tid, d, QtWidgets, QtCore):
    out = []                                   # (sev, code, message)

    def err(code, msg):
        out.append(("E", code, msg))

    def warn(code, msg):
        out.append(("W", code, msg))

    W_INPUT = (QtWidgets.QAbstractSpinBox, QtWidgets.QCheckBox, QtWidgets.QRadioButton, QtWidgets.QPushButton,
               QtWidgets.QComboBox, QtWidgets.QLineEdit, QtWidgets.QToolButton)
    if d.width() > 1280 or d.height() > 900:
        warn("G4", u"fenêtre %dx%d : trop grande pour un portable" % (d.width(), d.height()))
    m = d.layout().contentsMargins() if d.layout() else None
    if m is not None and (m.left(), m.top(), m.right(), m.bottom()) != (14, 12, 14, 10):
        warn("C3", u"marges %s au lieu du gabarit (14, 12, 14, 10)" % ((m.left(), m.top(), m.right(), m.bottom()),))

    bigs, labels_seen, lowest = [], {}, 0
    for w in d.findChildren(QtWidgets.QWidget):
        if not w.isVisibleTo(d) or w.width() <= 0:
            continue
        txt = _text(w) if isinstance(w, (QtWidgets.QAbstractButton, QtWidgets.QLabel)) else u""
        short = (txt or u"").replace(u"\n", u" ")[:30]
        in_view = _in_item_view(w, QtWidgets) or isinstance(w.parentWidget(), QtWidgets.QLineEdit)
        try:
            bottom = w.mapTo(d, QtCore.QPoint(0, w.height())).y()
            right = w.mapTo(d, QtCore.QPoint(w.width(), 0)).x()
        except Exception:
            continue
        if not isinstance(w, (QtWidgets.QScrollBar,)) and w.objectName() not in ("qt_scrollarea_viewport",):
            if w is not getattr(d, "status_label", None) and isinstance(w, W_INPUT + (QtWidgets.QAbstractItemView,)):
                lowest = max(lowest, bottom)
        # G1
        if isinstance(w, W_INPUT) and not in_view:
            need = w.minimumSizeHint().height()
            if w.height() < need - 3:
                err("G1", u"champ écrasé %s « %s » (%d px au lieu de %d)" % (type(w).__name__, short, w.height(), need))
        # G2
        if isinstance(w, W_INPUT + (QtWidgets.QLabel,)) and right > d.width() + 1 and not in_view:
            err("G2", u"déborde à droite : %s « %s »" % (type(w).__name__, short))
        # G3
        if isinstance(w, (QtWidgets.QPushButton, QtWidgets.QToolButton)) and not in_view:
            if w.height() < 22 or w.width() < 22:
                warn("G3", u"cible de clic petite (%dx%d) : « %s »" % (w.width(), w.height(), short))
        # T1 / C1 / C2 / C5 / T4 / T5
        if isinstance(w, QtWidgets.QPushButton) and txt and not in_view:
            fm = w.fontMetrics()
            adv = fm.horizontalAdvance(txt) if hasattr(fm, "horizontalAdvance") else fm.width(txt)
            pad = 14 + (w.iconSize().width() + 4 if not w.icon().isNull() else 0)
            if _is_big(w):
                bigs.append(txt)
                f = w.font()
                f.setPointSizeF(max(f.pointSizeF(), 10.5))
                f.setBold(True)
                adv = adv * 1.2
                if txt != txt.upper():
                    warn("T5", u"gros bouton pas en majuscules : « %s »" % short)
            if adv + pad > w.width() + 2:
                err("T1", u"texte de bouton coupé : « %s » (%d px pour %d)" % (short, adv + pad, w.width()))
            key = txt.strip().lower()
            labels_seen[key] = labels_seen.get(key, 0) + 1
        if isinstance(w, (QtWidgets.QAbstractButton,)) and not txt and not w.toolTip() and not in_view \
                and not isinstance(w, (QtWidgets.QCheckBox, QtWidgets.QRadioButton)) and w.objectName() != "moreBtn":
            if w.parentWidget() is not None and not isinstance(w.parentWidget(), (QtWidgets.QTabBar,
                                                                                QtWidgets.QAbstractSpinBox,
                                                                                QtWidgets.QComboBox)):
                if not w.icon().isNull():
                    warn("C5", u"bouton icône seule sans info-bulle")
        if txt and isinstance(w, (QtWidgets.QAbstractButton, QtWidgets.QLabel)):
            plain = re.sub(r"<[^>]+>", u"", txt)
            for en in ENGLISH:
                if re.search(u"(^|[^\\wÀ-ÿ])%s([^\\wÀ-ÿ]|$)" % re.escape(en), plain) and \
                        not any(ok in plain for ok in ENGLISH_OK):
                    err("T4", u"mot anglais « %s » dans « %s »" % (en, plain[:40]))
        # T2
        if isinstance(w, QtWidgets.QLabel) and txt and not w.wordWrap() and not in_view \
                and w.pixmap() is None if hasattr(w, "pixmap") else False:
            pass
        if isinstance(w, QtWidgets.QLabel) and txt and not w.wordWrap() and not in_view and "<" not in txt:
            fm = w.fontMetrics()
            adv = fm.horizontalAdvance(txt) if hasattr(fm, "horizontalAdvance") else fm.width(txt)
            if adv > w.width() + 3 and w.width() > 10:
                err("T2", u"libellé coupé « %s » (%d px pour %d)" % (short, adv, w.width()))
        # T6
        if isinstance(w, QtWidgets.QComboBox) and not in_view and w.count() and not w.isEditable():
            fm = w.fontMetrics()
            widest = max((fm.horizontalAdvance(w.itemText(i)) if hasattr(fm, "horizontalAdvance")
                          else fm.width(w.itemText(i))) for i in range(w.count()))
            if widest + 34 > w.width() + 2:
                warn("T6", u"liste trop étroite (%d px, texte le plus long %d) : « %s »"
                     % (w.width(), widest, w.currentText()[:25]))
        # T3
        if isinstance(w, QtWidgets.QHeaderView) and w.orientation() == QtCore.Qt.Horizontal:
            model = w.model()
            if model is not None:
                fm = w.fontMetrics()
                for c in range(model.columnCount()):
                    if w.isSectionHidden(c):
                        continue
                    t = model.headerData(c, QtCore.Qt.Horizontal) or u""
                    t = u"%s" % t
                    adv = fm.horizontalAdvance(t) if hasattr(fm, "horizontalAdvance") else fm.width(t)
                    if t and adv + 12 > w.sectionSize(c) + 2:
                        warn("T3", u"en-tête de colonne coupé : « %s »" % t)
    if len(bigs) > 1:
        err("C1", u"%d gros boutons visibles : %s" % (len(bigs), u", ".join(bigs)))
    for k, n in labels_seen.items():
        if n > 1 and k not in (u"...", u"…", u"▾", u"?") and not k.startswith(u"↺"):
            warn("C2", u"%d boutons « %s »" % (n, k))
    content_bottom = max(lowest, 1)
    sl = getattr(d, "status_label", None)
    usable = d.height() - ((sl.height() if sl is not None else 0) + 20)
    if usable > 0 and (usable - content_bottom) > 0.45 * usable:
        warn("C4", u"%d %% de la fenêtre vide sous le contenu (taille par défaut trop haute ?)"
             % (100 * (usable - content_bottom) // usable))
    return out


def audit_keyboard(d, app, QtWidgets, QtCore, QtGui):
    out = []
    eds = [e for e in d.findChildren(QtWidgets.QLineEdit) if e.isVisibleTo(d) and not e.isReadOnly()
           and not isinstance(e.parentWidget(), (QtWidgets.QAbstractSpinBox, QtWidgets.QComboBox))]
    if eds:
        hit = []
        conns = []
        for b in d.findChildren(QtWidgets.QPushButton):
            f = (lambda *_a, b=b: hit.append(b.text() or u"(icône)"))
            b.clicked.connect(f)
            conns.append((b, f))
        e = eds[0]
        e.setFocus()
        app.processEvents()
        QtWidgets.QApplication.sendEvent(e, QtGui.QKeyEvent(QtCore.QEvent.KeyPress, QtCore.Qt.Key_Return,
                                                             QtCore.Qt.NoModifier))
        app.processEvents()
        for b, f in conns:
            try:
                b.clicked.disconnect(f)
            except Exception:
                pass
        if hit:
            out.append(("E", "K1", u"Entrée dans « %s » clique « %s »" % (
                (e.placeholderText() or e.text())[:25], hit[0])))
    QtWidgets.QApplication.sendEvent(d, QtGui.QKeyEvent(QtCore.QEvent.KeyPress, QtCore.Qt.Key_Escape,
                                                        QtCore.Qt.NoModifier))
    app.processEvents()
    try:
        still = d.isVisible()
    except RuntimeError:              # WA_DeleteOnClose : fermée ET détruite = OK
        still = False
    if still:
        out.append(("W", "K2", u"Échap ne ferme pas la fenêtre"))
    return out


def _with_tabs(d, app, QtWidgets, QtCore):
    """Audite l'état initial puis chaque onglet de chaque QTabWidget (et chaque page de Paramètres)."""
    found = list(audit_window(None, d, QtWidgets, QtCore))
    for tabs in d.findChildren(QtWidgets.QTabWidget):
        if not tabs.isVisibleTo(d):
            continue
        cur = tabs.currentIndex()
        for i in range(tabs.count()):
            tabs.setCurrentIndex(i)
            app.processEvents()
            found += [f for f in audit_window(None, d, QtWidgets, QtCore) if f[1] != "C4"]
        tabs.setCurrentIndex(cur)
    if hasattr(d, "pages") and isinstance(d.pages, QtWidgets.QStackedWidget):
        for i in range(d.pages.count()):
            d.pages.setCurrentIndex(i)
            app.processEvents()
            found += [f for f in audit_window(None, d, QtWidgets, QtCore) if f[1] != "C4"]
    return sorted(set(found))


def audit_main(app, QtWidgets, QtCore):
    """Fenêtre principale : accueil, chaque catégorie, une recherche, et très étroite (dock)."""
    from jerem_toolbox.ui import main_window as mw
    out = []
    w = mw.MainWindow()
    for size in ((640, 780), (420, 600)):
        w.resize(*size)
        w.show()
        app.processEvents()
        out += [(s, c, u"[%dpx, accueil] %s" % (size[0], m)) for s, c, m in audit_window(None, w, QtWidgets, QtCore)
                if c not in ("C4", "C2", "C3")]
        for r in range(w.sidebar.count()):
            w.sidebar.setCurrentRow(r)
            app.processEvents()
            name = w.sidebar.item(r).data(QtCore.Qt.UserRole + 1) or w.sidebar.item(r).text().strip()
            out += [(s, c, u"[%dpx, %s] %s" % (size[0], name, m))
                    for s, c, m in audit_window(None, w, QtWidgets, QtCore) if c not in ("C4", "C2", "C3")]
        if hasattr(w, "search"):
            w.search.setText(u"canette")
            app.processEvents()
            out += [(s, c, u"[%dpx, recherche] %s" % (size[0], m))
                    for s, c, m in audit_window(None, w, QtWidgets, QtCore) if c not in ("C4", "C2", "C3")]
            w.search.setText(u"")
    w.close()
    return sorted(set(out))


def audit_global():
    from jerem_toolbox import registry
    from jerem_toolbox.ui import style
    out = []
    # A1
    for fg in ("text", "text_dim", "text_faint", "accent", "safe", "edit", "danger", "info"):
        for bg in ("bg", "panel", "card"):
            r = style.contrast(style.C[fg], style.C[bg])
            if r < 4.5:
                out.append(("E", "A1", u"contraste %s sur %s = %.2f (< 4.5)" % (fg, bg, r)))
    for t in registry.TOOLS:
        q = registry.question(t.id)
        if not q or not q.strip().endswith(u"?"):
            out.append(("E", "R1", u"%s : question absente ou sans « ? »" % t.id))
        elif len(q) > 60:
            out.append(("W", "R1", u"%s : question longue (%d car.) : « %s »" % (t.id, len(q), q)))
        if not (t.when or u"").strip():
            out.append(("E", "R2", u"%s : pas de « Quand »" % t.id))
        if not style.icon_path(t.icon):
            out.append(("E", "R3", u"%s : icône « %s » absente" % (t.id, t.icon)))
        if len(t.name) > 26:
            out.append(("W", "R4", u"%s : nom long (%d car.) « %s »" % (t.id, len(t.name), t.name)))
    # S1
    try:
        from jerem_toolbox.core import shelf_defaults
        for b in shelf_defaults.BUTTONS:
            if not style.icon_path(b[2].replace(".png", "")) and not os.path.isfile(
                    os.path.join(ROOT, "jerem_toolbox", "resources", "icons", b[2])):
                out.append(("E", "S1", u"étagère : icône %s absente" % b[2]))
    except ImportError:
        pass
    return out


def run(errors_only=False, verbose=True):
    import fake_maya
    fake_maya.install()
    from jerem_toolbox.core.qt import QtWidgets, QtCore, QtGui
    from jerem_toolbox import registry
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    results = {}
    for t in registry.TOOLS:
        path = os.path.join(ROOT, *t.module.split(".")) + ".py"
        if "ToolDialog" not in open(path, encoding="utf-8").read():
            continue
        try:
            d = getattr(importlib.import_module(t.module), t.entry)()
        except Exception as e:  # noqa
            results[t.id] = [("E", "X0", u"ne s'ouvre pas : %s" % e)]
            continue
        if d is None or not hasattr(d, "grab"):
            continue
        app.processEvents()
        results[t.id] = _with_tabs(d, app, QtWidgets, QtCore) + audit_keyboard(d, app, QtWidgets, QtCore, QtGui)
        try:
            d.close()
        except RuntimeError:
            pass
    try:
        results["(fenêtre principale)"] = audit_main(app, QtWidgets, QtCore)
    except Exception as e:  # noqa
        results["(fenêtre principale)"] = [("E", "M0", u"ne s'ouvre pas : %s" % e)]
    results["(global)"] = audit_global()
    n_err = n_warn = 0
    for tid, items in results.items():
        items = [i for i in items if i[0] == "E" or not errors_only]
        n_err += sum(1 for i in items if i[0] == "E")
        n_warn += sum(1 for i in items if i[0] == "W")
        if items and verbose:
            print(u"%s" % tid)
            for sev, code, msg in sorted(set(items)):
                print(u"   %s %-3s %s" % ("✖" if sev == "E" else "·", code, msg))
    if verbose:
        print(u"\nAudit UI : %d fenêtre(s), %d erreur(s), %d avertissement(s)."
              % (len(results) - 2, n_err, n_warn))
    return n_err, n_warn, results


if __name__ == "__main__":
    e, _w, _r = run(errors_only="--errors" in sys.argv)
    sys.stdout.flush()
    os._exit(1 if e else 0)
