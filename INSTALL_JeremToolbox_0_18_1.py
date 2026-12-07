# -*- coding: utf-8 -*-
"""
JEREM TOOLBOX - installation en 10 secondes
===========================================

GLISSE-DEPOSE ce fichier dans le viewport de Maya.

Son nom change a chaque version (INSTALL_JeremToolbox_<version>.py) : Maya garde en memoire
le dernier installeur glisse SOUS SON NOM ; un nom unique garantit que c'est bien celui-ci
qui s'execute, meme si une ancienne version a ete installee dans la meme session.

Ce qui se passe :
    1. Une etagere (shelf) "JeremToolbox" est creee avec 7 boutons :
       - le logo : la toolbox complete ;
       - le cube vert "JTB Modeling" : la toolbox ouverte sur Modeling & UV ;
       - Assign+, Sante, Save +1, Ingest, Brick Wall : les outils de tous les jours.
       (Parametres > Interface > Remettre les boutons d'etagere les repose plus tard.)
    2. Le bouton sait ou se trouve la toolbox (ce dossier) : rien a copier.
    3. La toolbox s'ouvre.

Le dossier peut etre n'importe ou (disque local, autre disque, reseau). Ne le
deplace plus ensuite : le bouton retient son emplacement. Si tu le deplaces,
refais simplement le glisser-deposer.

Pour mettre a jour : remplace / git pull le dossier, puis clique le bouton
"Recharger" (fleche ronde) en haut de la toolbox. Pas besoin de reinstaller.

Pour desinstaller : supprime l'etagere "JeremToolbox" (clic droit sur l'onglet).
"""
from __future__ import print_function

import os
import sys

SHELF = "JeremToolbox"


def _repo_dir():
    try:
        return os.path.dirname(os.path.abspath(__file__)).replace("\\", "/")
    except NameError:
        import maya.cmds as cmds
        picked = cmds.fileDialog2(fileMode=3, caption="Dossier de la Jerem Toolbox (scripts-maya)")
        return picked[0].replace("\\", "/") if picked else None


BOOTSTRAP = """# --- toujours CE dossier et la version qui est SUR LE DISQUE (jamais une version restee en memoire)
import os, sys
p = %r
sys.path[:] = [x for x in sys.path if os.path.normcase(os.path.abspath(x or ".")) != os.path.normcase(p)
               and not os.path.isfile(os.path.join(x or ".", "jerem_toolbox", "__init__.py"))]
sys.path.insert(0, p)
_m = sys.modules.get("jerem_toolbox")
if _m is not None:
    try:
        _disk = open(os.path.join(p, "jerem_toolbox", "VERSION")).read().strip()
    except (IOError, OSError):
        _disk = None
    _here = os.path.normcase(os.path.dirname(os.path.dirname(os.path.abspath(_m.__file__))))
    if _here != os.path.normcase(p) or _disk != getattr(_m, "__version__", None):
        for _n in [n for n in list(sys.modules) if n == "jerem_toolbox" or n.startswith("jerem_toolbox.")]:
            del sys.modules[_n]
"""


def _same(a, b):
    return os.path.normcase(os.path.abspath(a or ".")) == os.path.normcase(os.path.abspath(b))


def _is_toolbox_dir(p):
    try:
        return os.path.isfile(os.path.join(p or ".", "jerem_toolbox", "__init__.py"))
    except (TypeError, ValueError):
        return False


def _remove_old_installers(repo):
    """Supprime les installeurs d'anciennes versions restes dans CE dossier (copie par-dessus :
    l'ancien INSTALL_DRAG_DROP.py n'est pas efface, et le glisser relancerait l'ancienne version)."""
    me = os.path.basename(__file__) if "__file__" in globals() else ""
    for f in os.listdir(repo):
        if f.startswith("INSTALL_") and f.endswith(".py") and f != me:
            try:
                os.remove(os.path.join(repo, f))
                print("[Jerem Toolbox] ancien installeur supprime : %s" % f)
            except OSError as e:
                print("[Jerem Toolbox] impossible de supprimer %s : %s" % (f, e))


def _activate(repo):
    """Rend CE dossier prioritaire et oublie une toolbox deja chargee depuis un autre dossier
    (sinon Maya garde l'ancienne version en memoire : on reinstalle et on voit l'ancienne).

    Retire aussi du sys.path les AUTRES dossiers de toolbox (anciennes versions) et oublie les
    anciens installeurs (INSTALL_*) restes en memoire."""
    for name in [n for n in list(sys.modules) if n.startswith("INSTALL_") and n != __name__]:
        del sys.modules[name]
    old = sys.modules.get("jerem_toolbox")
    if old is not None:
        # TOUJOURS oublier la version en memoire : meme dossier ne veut pas dire meme version
        # (cas courant : la nouvelle version copiee PAR-DESSUS l'ancienne, dans le meme dossier)
        try:                                   # fermer les fenetres de l'ancienne version
            from jerem_toolbox import launcher
            launcher.close_tool_windows()
            from jerem_toolbox.ui import main_window
            main_window.close()
        except Exception:
            pass
        for name in [n for n in list(sys.modules) if n == "jerem_toolbox" or n.startswith("jerem_toolbox.")]:
            del sys.modules[name]
    _remove_old_installers(repo)
    sys.path[:] = [x for x in sys.path if not _same(x, repo) and not _is_toolbox_dir(x)]
    sys.path.insert(0, repo)
    return old is not None


def install(repo=None):
    import maya.cmds as cmds
    import maya.mel as mel

    repo = repo or _repo_dir()
    if not repo or not os.path.isdir(os.path.join(repo, "jerem_toolbox")):
        cmds.confirmDialog(title="Jerem Toolbox",
                           message="Dossier 'jerem_toolbox' introuvable a cote de ce fichier.",
                           button=["OK"])
        return

    _activate(repo)

    # repr() : chemin correctement echappe meme avec apostrophes / accents / espaces
    def command(cmd):
        return BOOTSTRAP % repo + "import jerem_toolbox\n" + cmd + "\n"

    def icon(name):
        path = os.path.join(repo, "jerem_toolbox", "resources", "icons", name).replace("\\", "/")
        return path if os.path.isfile(path) else "pythonFamily.png"

    buttons = (("JeremToolbox", u"Ouvrir la Jerem Toolbox", "logo.png", "jerem_toolbox.show()"),
               ("JTB Modeling", u"Jerem Toolbox : Modeling & UV (UV, n-gons, trous)",
                "shelf_modeling_128.png", 'jerem_toolbox.show(category="modeling")'))
    try:   # v0.18 : liste complete (toolbox, Modeling, Assign+, Sante, Save +1, Ingest, Brick Wall)
        from jerem_toolbox.core import shelf_defaults
        buttons = tuple(shelf_defaults.BUTTONS)
    except Exception:
        pass
    top = mel.eval("$tmp = $gShelfTopLevel")
    if not cmds.shelfLayout(SHELF, exists=True):
        mel.eval('addNewShelfTab "%s";' % SHELF)
    labels = [b[0] for b in buttons]
    for child in cmds.shelfLayout(SHELF, query=True, childArray=True) or []:
        if cmds.shelfButton(child, query=True, exists=True) and \
                cmds.shelfButton(child, query=True, label=True) in labels:
            cmds.deleteUI(child)
    for label, tip, image, cmd in buttons:
        cmds.shelfButton(parent=SHELF, label=label, annotation=tip, image=icon(image),
                         sourceType="python", command=command(cmd))
    cmds.tabLayout(top, edit=True, selectTab=SHELF)
    try:
        mel.eval("saveAllShelves $gShelfTopLevel;")
    except RuntimeError:
        pass

    import jerem_toolbox
    print("[Jerem Toolbox] Installee depuis %s (v%s)" % (jerem_toolbox.ROOT_DIR, jerem_toolbox.__version__))
    jerem_toolbox.show()


def onMayaDroppedPythonFile(*args):  # appele par Maya au glisser-deposer
    install()


if __name__ == "__main__":
    install()
