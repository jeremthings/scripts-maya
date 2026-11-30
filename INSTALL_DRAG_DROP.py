# -*- coding: utf-8 -*-
"""
JEREM TOOLBOX - installation en 10 secondes
===========================================

GLISSE-DEPOSE ce fichier dans le viewport de Maya.

Ce qui se passe :
    1. Une etagere (shelf) "JeremToolbox" est creee avec deux boutons :
       - le logo : la toolbox complete ;
       - le cube vert "JTB Modeling" : la toolbox ouverte directement sur
         Modeling & UV (UV Straighten, NGon Fixer, Grid Fill).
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


def install(repo=None):
    import maya.cmds as cmds
    import maya.mel as mel

    repo = repo or _repo_dir()
    if not repo or not os.path.isdir(os.path.join(repo, "jerem_toolbox")):
        cmds.confirmDialog(title="Jerem Toolbox",
                           message="Dossier 'jerem_toolbox' introuvable a cote de ce fichier.",
                           button=["OK"])
        return

    if repo not in sys.path:
        sys.path.insert(0, repo)

    # repr() : chemin correctement echappe meme avec apostrophes / accents / espaces
    def command(arg=""):
        return ("import sys\n"
                "p = %r\n"
                "if p not in sys.path:\n"
                "    sys.path.insert(0, p)\n"
                "import jerem_toolbox\n"
                "jerem_toolbox.show(%s)\n" % (repo, arg))

    def icon(name):
        path = os.path.join(repo, "jerem_toolbox", "resources", "icons", name).replace("\\", "/")
        return path if os.path.isfile(path) else "pythonFamily.png"

    buttons = (("JeremToolbox", u"Ouvrir la Jerem Toolbox", "logo.png", ""),
               ("JTB Modeling", u"Jerem Toolbox : Modeling & UV (UV, n-gons, trous)",
                "shelf_modeling_128.png", 'category="modeling"'))
    top = mel.eval("$tmp = $gShelfTopLevel")
    if not cmds.shelfLayout(SHELF, exists=True):
        mel.eval('addNewShelfTab "%s";' % SHELF)
    labels = [b[0] for b in buttons]
    for child in cmds.shelfLayout(SHELF, query=True, childArray=True) or []:
        if cmds.shelfButton(child, query=True, exists=True) and \
                cmds.shelfButton(child, query=True, label=True) in labels:
            cmds.deleteUI(child)
    for label, tip, image, arg in buttons:
        cmds.shelfButton(parent=SHELF, label=label, annotation=tip, image=icon(image),
                         sourceType="python", command=command(arg))
    cmds.tabLayout(top, edit=True, selectTab=SHELF)
    try:
        mel.eval("saveAllShelves $gShelfTopLevel;")
    except RuntimeError:
        pass

    import jerem_toolbox
    print("[Jerem Toolbox] Installee depuis %s (v%s)" % (repo, jerem_toolbox.__version__))
    jerem_toolbox.show()


def onMayaDroppedPythonFile(*args):  # appele par Maya au glisser-deposer
    install()


if __name__ == "__main__":
    install()
