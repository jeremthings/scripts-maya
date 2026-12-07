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

import jerem_toolbox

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
        if tool.level == "danger" and not _offer_snapshot(tool):
            return None
        print("[Toolbox] > %s  (%s)" % (tool.name, tool.dotted))
        _remember_recent(tool.id)
        from jerem_toolbox.core import usage
        usage.record(tool.id)                       # compteur local (phase 4), jamais de réseau
        before = _windows_before(tool)
        result = func()
        if before is not None:                     # outil en fenetre Maya cmds : meme habillage
            from jerem_toolbox.ui import cmds_skin
            cmds_skin.skin_new_windows(before, tool)
        return result
    except Exception:
        tb = traceback.format_exc()
        print("[Toolbox] ERREUR dans '%s' :\n%s" % (tool.name, tb))
        last = tb.strip().splitlines()[-1] if tb else "?"
        cmds.confirmDialog(
            title="%s - erreur" % tool.name,
            message=(u"L'outil s'est arrêté sur une erreur :\n\n%s\n\n"
                     u"Le détail complet est dans le Script Editor.\n"
                     u"Ctrl+Z annule ce qui a pu être fait." % last),
            button=["OK"])
        return None


def _windows_before(tool):
    """Fenetres Maya ouvertes avant un outil a fenetre cmds (None pour les autres outils)."""
    if tool.id in CMDS_WINDOW_TOOLS:
        try:
            from jerem_toolbox.ui import cmds_skin
            return cmds_skin.open_windows()
        except Exception:
            return None
    return None


# outils integres dont la fenetre est encore en cmds (habilles par ui/cmds_skin.py)
CMDS_WINDOW_TOOLS = ("setdress_organizer", "group_per_asset", "asset_layout", "color_tags",
                     "texture_builder", "material_unifier", "roughness_gamma", "shader_preview",
                     "tx_converter", "light_scatter", "export_assets", "thumb_cam", "maya_clipboard")


SNAPSHOT_PREF = "snapshot_before_danger"   # "ask" | "always" | "never"


def _offer_snapshot(tool):
    """Avant un outil 'SAUVEGARDE AVANT' : propose un snapshot. False = annule."""
    from jerem_toolbox.core import prefs
    mode = prefs.get(SNAPSHOT_PREF, "ask")
    if mode == "never":
        return True
    if mode == "ask":
        r = cmds.confirmDialog(
            title=tool.name,
            message=(u"%s peut supprimer ou fusionner des noeuds.\n\n"
                     u"Faire un snapshot de la scène avant (copie de secours datée, "
                     u"ton fichier ne change pas) ?" % tool.name),
            button=[u"Snapshot + ouvrir", u"Ouvrir", u"Toujours snapshot", u"Annuler"],
            defaultButton=u"Snapshot + ouvrir", cancelButton=u"Annuler",
            dismissString=u"Annuler")
        if r == u"Annuler":
            return False
        if r == u"Ouvrir":
            return True
        if r == u"Toujours snapshot":
            prefs.set(SNAPSHOT_PREF, "always")
    try:
        from jerem_toolbox.tools.scene import quick_actions
        quick_actions.snapshot()
    except Exception as e:
        cmds.warning(u"[Toolbox] Snapshot impossible : %s" % e)
    return True


RECENT_KEY = "recent"
RECENT_MAX = 8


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


MIN_MAYA_API = 20220000


def other_installs(paths=None, here=None):
    """Autres dossiers du sys.path qui contiennent une toolbox (ancienne version oubliée)."""
    import os
    import jerem_toolbox
    here = os.path.normcase(os.path.abspath(here or jerem_toolbox.ROOT_DIR))
    out = []
    for p in (sys.path if paths is None else paths):
        try:
            ap = os.path.normcase(os.path.abspath(p or "."))
        except (TypeError, ValueError):
            continue
        if ap != here and ap not in [os.path.normcase(o) for o in out] and \
                os.path.isfile(os.path.join(ap, "jerem_toolbox", "__init__.py")):
            out.append(os.path.abspath(p))
    return out


def environment_warnings():
    """Garde-fou : signale ce qui empechera des outils de marcher (version, plugins)."""
    out = []
    if sys.version_info < (3, 7):
        out.append(u"Python %d.%d : la toolbox demande Python 3.7+ (Maya 2022 ou plus)."
                   % sys.version_info[:2])
    try:
        if int(cmds.about(apiVersion=True)) < MIN_MAYA_API:
            out.append(u"Maya %s : la toolbox est faite pour Maya 2022+, certains outils "
                       u"peuvent ne pas marcher." % cmds.about(version=True))
    except (TypeError, ValueError, RuntimeError):
        pass
    others = other_installs()
    if others:
        out.append(u"Plusieurs dossiers de toolbox dans Maya : celle-ci (v%s) vient de %s ; "
                   u"autre(s) : %s. Si ce n'est pas la bonne, glisse l'INSTALL_JeremToolbox_<version>.py du bon "
                   u"dossier." % (jerem_toolbox.__version__, jerem_toolbox.ROOT_DIR, u", ".join(others)))
    try:
        if not cmds.pluginInfo("mtoa", query=True, loaded=True):
            out.append(u"Arnold (mtoa) n'est pas chargé : les outils Shading le chargeront "
                       u"au besoin (Plug-in Manager sinon).")
    except RuntimeError:
        pass
    return out


def show(category=None):
    from jerem_toolbox.ui import main_window
    print(u"[Toolbox] v%s depuis %s" % (jerem_toolbox.__version__, jerem_toolbox.ROOT_DIR))
    for w in environment_warnings():
        cmds.warning(u"[Toolbox] " + w)
    return main_window.show(category=category)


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
