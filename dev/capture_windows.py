# -*- coding: utf-8 -*-
"""Captures des fenêtres d'outils Qt (hors Maya, PySide6 offscreen) -> docs/img/fenetres/<id>.png.
Servent à l'aperçu interactif (dev/gen_ui_mock.py). Lancer : python dev/capture_windows.py"""
import importlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import fake_maya  # noqa: E402
fake_maya.install()
from jerem_toolbox.core.qt import QtWidgets  # noqa: E402

OUT = os.path.join(ROOT, "docs", "img", "fenetres")


def main():
    from jerem_toolbox import registry
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    if not os.path.isdir(OUT):
        os.makedirs(OUT)
    n = 0
    for t in registry.TOOLS:
        src = open(os.path.join(ROOT, *t.module.split(".")) + ".py", encoding="utf-8").read()
        if "ToolDialog" not in src:
            continue
        try:
            d = getattr(importlib.import_module(t.module), t.entry)()
            if d is None or not hasattr(d, "grab"):
                continue
            app.processEvents()
            d.grab().save(os.path.join(OUT, t.id + ".png"))
            d.close()
            n += 1
        except Exception as e:  # noqa
            print("  ! %s : %s" % (t.id, e))
    print("%d capture(s) dans %s" % (n, OUT))
    sys.stdout.flush()
    os._exit(0)          # évite un plantage PySide6 à la fermeture (hors Maya seulement)


if __name__ == "__main__":
    main()
