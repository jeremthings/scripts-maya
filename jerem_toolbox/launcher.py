"""
Lancement des outils + fenetre principale.

    from jerem_toolbox import launcher
    launcher.show()                 # fenetre principale (dockable)
    launcher.run_tool("scene_doctor")
    launcher.reload_toolbox()       # dev : recharge tout le package
"""
from __future__ import print_function

import importlib
import sys
import traceback

import maya.cmds as cmds

from jerem_toolbox import registry

DEV_RELOAD = False  # True : recharge le module de l'outil a chaque clic


def run_tool(tool_id):
    """Importe le module de l'outil et appelle sa fonction d'entree."""
    tool = registry.get_tool(tool_id)
    if tool is None:
        cmds.warning("[Toolbox] Outil inconnu : %s" % tool_id)
        return None
    try:
        mod = importlib.import_module(tool.module)
        if DEV_RELOAD:
            mod = importlib.reload(mod)
        func = getattr(mod, tool.entry)
        print("[Toolbox] > %s  (%s)" % (tool.name, tool.dotted))
        _remember_recent(tool.id)
        return func()
    except Exception:
        tb = traceback.format_exc()
        print("[Toolbox] ERREUR dans '%s' :\n%s" % (tool.name, tb))
        last = tb.strip().splitlines()[-1] if tb else "?"
        cmds.confirmDialog(
            title="%s - erreur" % tool.name,
            message=(u"L'outil s'est arrete sur une erreur :\n\n%s\n\n"
                     u"Le detail complet est dans le Script Editor.\n"
                     u"Ctrl+Z annule ce qui a pu etre fait." % last),
            button=["OK"])
        return None


RECENT_KEY = "recent"
RECENT_MAX = 6


def _remember_recent(tool_id):
    """Garde les derniers outils lances (section 'Recents' de la fenetre)."""
    try:
        from jerem_toolbox.core import prefs
        recent = [t for t in (prefs.get(RECENT_KEY, []) or []) if t != tool_id]
        prefs.set(RECENT_KEY, [tool_id] + recent[:RECENT_MAX - 1])
    except Exception:
        pass


def close_tool_windows():
    """Ferme les fenetres d'outils Qt ouvertes (avant un rechargement)."""
    try:
        from jerem_toolbox.ui.widgets import ToolDialog
    except Exception:
        return
    for dlg in list(ToolDialog._instances.values()):
        try:
            dlg.close()
        except RuntimeError:
            pass
    ToolDialog._instances.clear()


def show():
    from jerem_toolbox.ui import main_window
    return main_window.show()


def reload_toolbox():
    """Oublie tous les modules jerem_toolbox puis rouvre la fenetre."""
    close_tool_windows()   # sinon leurs boutons pointeraient vers l'ancien code
    try:
        from jerem_toolbox.ui import main_window
        main_window.close()
    except Exception:
        pass
    for name in sorted(sys.modules, reverse=True):
        if name == "jerem_toolbox" or name.startswith("jerem_toolbox."):
            del sys.modules[name]
    import jerem_toolbox
    print("[Toolbox] Recharge v%s" % jerem_toolbox.__version__)
    return jerem_toolbox.show()
