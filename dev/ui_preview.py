# -*- coding: utf-8 -*-
"""Captures d'ecran des fenetres Qt de la toolbox, hors Maya (QT_QPA_PLATFORM=offscreen)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import fake_maya  # noqa: E402
fake_maya.install()

from jerem_toolbox.core.qt import QtWidgets  # noqa: E402

OUT = os.path.join(HERE, "screenshots")


def grab(w, name, size=None):
    if size:
        w.resize(*size)
    w.show()
    for _ in range(5):
        QtWidgets.QApplication.processEvents()
    path = os.path.join(OUT, name + ".png")
    w.grab().save(path)
    print("->", path)


def main():
    if not os.path.isdir(OUT):
        os.makedirs(OUT)
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
    app.setStyle("Fusion")
    from jerem_toolbox.tools.scene import quick_sets as _qs
    if os.environ.get("JTB_DEMO_SETS"):
        _demo = [("Vitres_set", "#61AFEF", 24, False), ("Facade_faces_set", "#E5A54B", 312, True),
                 ("Lights_rue_set", "#F0C060", 8, False), ("Props_zone_A_set", "#4FC1A6", 41, False),
                 ("Vegetation_set", "#98C379", 126, False), ("Sol_faces_set", "#C678DD", 1840, True)]
        _qs.list_sets = lambda: [{"name": n, "label": _qs.short(n), "color": c, "count": k, "components": f}
                                 for n, c, k, f in _demo]
    from jerem_toolbox.ui import main_window
    w = main_window.MainWindow()
    grab(w, "main_window", (600, 760))
    w.favorites = ["wetness", "assign_plus", "qa_combine", "model_check"]
    from jerem_toolbox.core import prefs as _prefs
    _get = _prefs.get
    _prefs.get = lambda k, d=None: (["health", "qa_bottom_pivot", "scene_setup", "wetness", "view_textures"]
                                    if k == "recent" else _get(k, d))
    w.select_category("scene")
    w.select_category("home")
    from jerem_toolbox.tools.scene import health as _h, scene_doctor as _sd
    _g = _sd.get_check
    w._apply_health({"found": [(_g("missing_textures"), ["a", "b"]), (_g("pasted"), ["c"])], "ok": ["turtle"],
                     "skipped": [], "failed": [], "counts": {"error": 1, "warn": 1, "info": 0}, "seconds": 0.2})
    grab(w, "main_window_home", (600, 760))
    w.select_category("pipeline")
    grab(w, "main_window_pipeline", (600, 760))
    w.sidebar.setCurrentRow(3)
    grab(w, "main_window_shading", (600, 760))
    w.select_category("modeling")
    grab(w, "main_window_modeling", (600, 760))
    w.select_category("labo")
    grab(w, "main_window_labo", (600, 760))
    w.search.setText("colorspace")
    grab(w, "main_window_search", (600, 760))
    w.search.setText("")
    w.sidebar.setCurrentRow(2)
    from jerem_toolbox import registry as _reg
    w._show_help(_reg.get_tool("wetness"))
    grab(w, "main_window_gif", (600, 760))
    from jerem_toolbox.ui import cmds_skin
    from jerem_toolbox.core.qt import QtWidgets as _QW
    _mw = _QW.QMainWindow()
    _mw.setMenuWidget(cmds_skin.header(_reg.get_tool("export_assets"), _mw))
    _body = _QW.QLabel(u"   (interface Maya d'origine de l'outil, aux couleurs de la toolbox)")
    _mw.setCentralWidget(_body)
    _mw.setStyleSheet(cmds_skin.SKIN_QSS % __import__("jerem_toolbox.ui.style", fromlist=["C"]).C)
    grab(_mw, "cmds_skin_header", (560, 220))
    from jerem_toolbox.ui.widgets import show_help
    grab(show_help(_reg.get_tool("transform_tools")), "help_transform_tools")
    names = sys.argv[1:] or ["scene_doctor", "renamer", "texture_manager", "transform_tools",
                             "checklist", "scene_setup", "light_tools", "wetness", "ingest", "anti_tiling"]
    import importlib
    from jerem_toolbox import registry
    for tid in names:
        t = registry.get_tool(tid)
        if t is None:
            continue
        mod = importlib.import_module(t.module)
        dlg = getattr(mod, t.entry)()
        if dlg is not None:
            grab(dlg, "tool_" + tid)
            if tid == "settings":
                for i in range(1, dlg.nav.count()):
                    dlg.nav.setCurrentRow(i)
                    grab(dlg, "tool_settings_%d" % i)
            if tid == "model_check":
                MC = __import__("jerem_toolbox.tools.modeling.model_check", fromlist=["x"])
                dlg.trs = ["|bat_A|mur_mesh", "|bat_A|toit_mesh"]
                dlg.results = {"unknown_nodes": ["mtoa_ghost"], "ngons": {"|bat_A|toit_meshShape": [3, 8, 9]},
                               "history": ["|bat_A|mur_mesh"], "hidden": ["|bat_A|toit_mesh"],
                               "intermediate": ["|bat_A|mur_mesh"], "triangles": {"|bat_A|toit_meshShape": [1]}}
                dlg._render()
                grab(dlg, "tool_model_check_results")
                dlg.show_ok.setChecked(True)
                grab(dlg, "tool_model_check_ok")
                dlg.show_ok.setChecked(False)
            if tid == "health":
                _g = __import__("jerem_toolbox.tools.scene.scene_doctor", fromlist=["x"]).get_check
                dlg.result = {"found": [(_g("missing_textures"), ["tex_a", "tex_b"]),
                                        (_g("unknown_nodes"), ["rsMaterial1"]), (_g("pasted"), ["pasted__mur"]),
                                        (_g("orphan_sgs"), ["brique_SG"])],
                              "ok": ["suspect_scripts", "turtle", "unknown_plugins", "empty_meshes"],
                              "skipped": [], "failed": [], "seconds": 0.3,
                              "counts": {"error": 1, "warn": 3, "info": 0}}
                dlg._render()
                grab(dlg, "tool_health_results")
                dlg.loading(3, 8, u"Textures introuvables")
                grab(dlg, "tool_health_loading")
                dlg.loading(0, 0)
            if tid == "wetness":
                dlg.layers = [{"name": u"Pied de mur", "type": "height", "mode": "add", "opacity": 0.9},
                              {"name": u"Taches perso", "type": "texture", "mode": "multiply", "opacity": 0.6,
                               "path": "taches.png"},
                              {"name": u"Creux mouillés", "type": "ao", "mode": "add", "invert": True}]
                dlg.layers = [__import__("jerem_toolbox.tools.shading.wetness", fromlist=["x"]).normalize_layer(l)
                              for l in dlg.layers]
                dlg._layers_fill(2)
            tabs = dlg.findChildren(QtWidgets.QTabWidget)
            for i in range(1, tabs[0].count() if tabs else 0):
                tabs[0].setCurrentIndex(i)
                grab(dlg, "tool_%s_tab%d" % (tid, i))


if __name__ == "__main__":
    main()
    # PySide6 hors écran plante parfois en démontant les widgets à la sortie de Python, une fois
    # toutes les captures écrites (déjà le cas en v0.14, script de dev seulement) : sortie directe.
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(0)
