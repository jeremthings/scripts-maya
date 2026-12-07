# -*- coding: utf-8 -*-
"""
Test « singe » (v0.18.2) : ouvre chaque fenêtre d'outil hors Maya (fake_maya) et CLIQUE chaque bouton,
chaque case, chaque onglet, chaque entrée de liste déroulante et de menu ⋯, puis rapporte toute
exception Python levée par un clic (NameError, AttributeError, TypeError...).

    python dev/monkey_ui.py           # rapport
    python dev/monkey_ui.py --strict  # code de sortie 1 s'il y a des erreurs

Les boîtes de dialogue (fichier, couleur, question, saisie) sont neutralisées : elles répondent « Annuler ».
Limite : fake_maya ne simule pas une vraie scène ; une erreur qui vient d'une donnée Maya absente est
signalée « maya » (à vérifier) et pas comptée comme bug certain.
"""
from __future__ import print_function

import importlib
import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

SKIP_TEXT = ("?",)                 # l'aide : fenêtre modale déjà testée ailleurs
CODE_ERRORS = (NameError, AttributeError, TypeError, KeyError, IndexError, ValueError, UnboundLocalError,
               ZeroDivisionError, ImportError)


def neutralize(QtWidgets, QtCore):
    QMB = QtWidgets.QMessageBox
    for n in ("question", "warning", "information", "critical"):
        setattr(QMB, n, staticmethod(lambda *a, **k: QMB.No))
    QMB.exec_ = QMB.exec = lambda self, *a: 0
    QFD = QtWidgets.QFileDialog
    for n in ("getOpenFileName", "getSaveFileName"):
        setattr(QFD, n, staticmethod(lambda *a, **k: ("", "")))
    QFD.getOpenFileNames = staticmethod(lambda *a, **k: ([], ""))
    QFD.getExistingDirectory = staticmethod(lambda *a, **k: "")
    QtWidgets.QColorDialog.getColor = staticmethod(lambda *a, **k: __import__(
        "jerem_toolbox.core.qt", fromlist=["QtGui"]).QtGui.QColor())
    QID = QtWidgets.QInputDialog
    QID.getText = staticmethod(lambda *a, **k: ("", False))
    QID.getItem = staticmethod(lambda *a, **k: ("", False))
    QID.getInt = staticmethod(lambda *a, **k: (0, False))
    QID.getDouble = staticmethod(lambda *a, **k: (0.0, False))
    QtWidgets.QDialog.exec_ = QtWidgets.QDialog.exec = lambda self, *a: 0
    QtWidgets.QMenu.exec_ = QtWidgets.QMenu.exec = lambda self, *a, **k: None


def classify(exc_type, tb_text):
    if issubclass(exc_type, CODE_ERRORS) and "fake_maya" not in tb_text:
        return "bug"
    return "maya"


def run(verbose=True):
    import fake_maya
    fake_maya.install()
    from jerem_toolbox.core.qt import QtWidgets, QtCore
    from jerem_toolbox import registry
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    neutralize(QtWidgets, QtCore)
    caught = []

    def hook(t, v, tb):
        caught.append((t, v, "".join(traceback.format_exception(t, v, tb))))
    sys.excepthook = hook
    report = {}
    clicks = 0
    for t in registry.TOOLS:
        path = os.path.join(ROOT, *t.module.split(".")) + ".py"
        if "ToolDialog" not in open(path, encoding="utf-8").read():
            continue
        found = []
        try:
            d = getattr(importlib.import_module(t.module), t.entry)()
        except Exception as e:  # noqa
            report[t.id] = [("bug", u"ouverture", repr(e), traceback.format_exc())]
            continue
        if d is None or not hasattr(d, "findChildren"):
            continue
        app.processEvents()

        def act(label, fn):
            del caught[:]
            try:
                fn()
                app.processEvents()
            except Exception as e:  # noqa
                caught.append((type(e), e, traceback.format_exc()))
            for et, ev, tb in caught:
                found.append((classify(et, tb), label, "%s: %s" % (et.__name__, ev), tb))

        widgets = []
        try:
            widgets = list(d.findChildren(QtWidgets.QWidget))
        except RuntimeError:
            pass
        for w in widgets:
            try:
                if not w.isVisibleTo(d) or not w.isEnabled():
                    continue
            except RuntimeError:
                continue
            if isinstance(w, QtWidgets.QAbstractButton) and not isinstance(w.parentWidget(), (
                    QtWidgets.QAbstractSpinBox, QtWidgets.QTabBar)):
                txt = (w.text() or w.toolTip() or w.objectName() or "?")[:30]
                if txt.strip() in SKIP_TEXT:
                    continue
                act(u"bouton « %s »" % txt, w.click)
                clicks += 1
            elif isinstance(w, QtWidgets.QComboBox):
                for i in range(w.count()):
                    act(u"liste « %s »" % w.itemText(i)[:25], lambda w=w, i=i: w.setCurrentIndex(i))
                    clicks += 1
            elif isinstance(w, QtWidgets.QTabWidget):
                for i in range(w.count()):
                    act(u"onglet « %s »" % w.tabText(i), lambda w=w, i=i: w.setCurrentIndex(i))
                    clicks += 1
            elif isinstance(w, QtWidgets.QAbstractSlider) and not isinstance(w, QtWidgets.QScrollBar):
                act(u"curseur", lambda w=w: (w.setValue(w.maximum()), w.sliderReleased.emit()))
                clicks += 1
        menu = getattr(d, "more_menu", None)
        if menu is not None:
            for a in list(menu.actions()):
                if a.isSeparator() or not a.isEnabled():
                    continue
                act(u"⋯ « %s »" % a.text()[:30], a.trigger)
                clicks += 1
        report[t.id] = found
        try:
            d.close()
        except RuntimeError:
            pass
    sys.excepthook = sys.__excepthook__
    n_bug = sum(1 for v in report.values() for f in v if f[0] == "bug")
    n_maya = sum(1 for v in report.values() for f in v if f[0] == "maya")
    if verbose:
        for tid, items in sorted(report.items()):
            seen = set()
            for kind, label, msg, tb in items:
                if (kind, msg) in seen:
                    continue
                seen.add((kind, msg))
                print(u"%-18s %s %s -> %s" % (tid, "✖" if kind == "bug" else "·", label, msg))
                if kind == "bug":
                    print("    " + tb.strip().splitlines()[-3].strip())
        print(u"\nSinge : %d clic(s), %d bug(s) de code, %d erreur(s) liées à la fausse scène Maya."
              % (clicks, n_bug, n_maya))
    return n_bug, report


if __name__ == "__main__":
    nb, _r = run()
    sys.stdout.flush()
    os._exit(1 if (nb and "--strict" in sys.argv) else 0)
