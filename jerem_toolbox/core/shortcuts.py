# -*- coding: utf-8 -*-
"""
Raccourcis vers un outil : bouton d'etagere, raccourci clavier, commande Python.
(Menu clic droit sur une carte de la toolbox.)

Raccourci clavier : le jeu de raccourcis "Maya_Default" est verrouille par Maya. S'il
est actif, on cree (une fois) le jeu "JeremToolbox_Hotkeys", copie du defaut, et on
l'active : les raccourcis de Maya restent tous la, on ajoute juste les notres.
"""
from __future__ import print_function

import os

import maya.cmds as cmds

from jerem_toolbox.core.maya_utils import info, warn

SHELF = "JeremToolbox"
HOTKEY_SET = "JeremToolbox_Hotkeys"
TOOL = "Raccourcis"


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


def python_command(tool):
    return "import jerem_toolbox\njerem_toolbox.run(%r)" % tool.id


def _repo_bootstrap():
    """Lignes qui rendent la commande autonome (chemin du depot dans sys.path)."""
    import jerem_toolbox
    return BOOTSTRAP % jerem_toolbox.ROOT_DIR.replace("\\", "/")


def add_command_to_shelf(label, tip, icon_name, command):
    """Bouton d'etagere JeremToolbox (remplace un bouton de meme nom)."""
    import maya.mel as mel
    from jerem_toolbox.ui import style
    if not cmds.shelfLayout(SHELF, exists=True):
        mel.eval('addNewShelfTab "%s";' % SHELF)
    for child in cmds.shelfLayout(SHELF, query=True, childArray=True) or []:
        try:
            if cmds.shelfButton(child, query=True, label=True) == label:
                cmds.deleteUI(child)
        except RuntimeError:
            pass
    icon = style.icon_path(icon_name)
    cmds.shelfButton(parent=SHELF, label=label, annotation=tip,
                     image=icon if icon and os.path.isfile(icon) else "pythonFamily.png",
                     imageOverlayLabel=label[:6] if icon_name == "chains" else "",
                     sourceType="python", command=_repo_bootstrap() + command)
    try:
        mel.eval("saveAllShelves $gShelfTopLevel;")
    except RuntimeError:
        pass
    info(u"'%s' ajouté à l'étagère %s." % (label, SHELF), TOOL)


def install_default_shelf():
    """(Re)pose les boutons d'étagère par défaut (core/shelf_defaults.py). Les autres boutons restent."""
    from jerem_toolbox.core import shelf_defaults
    for label, tip, image, cmd in shelf_defaults.BUTTONS:
        add_command_to_shelf(label, tip, image.replace(".png", ""), "import jerem_toolbox\n" + cmd)
    return len(shelf_defaults.BUTTONS)


def add_to_shelf(tool):
    add_command_to_shelf(tool.name, tool.short, tool.icon, python_command(tool))


def parse_keys(text):
    """'Ctrl+Alt+D' -> ('d', ctl, alt, sht). None si invalide."""
    parts = [p.strip().lower() for p in text.replace("-", "+").split("+") if p.strip()]
    if not parts:
        return None
    key = parts[-1]
    mods = set(parts[:-1])
    if len(key) != 1 and key not in ("f1", "f2", "f3", "f4", "f5", "f6", "f7", "f8",
                                     "f9", "f10", "f11", "f12"):
        return None
    return (key.upper() if key.startswith("f") and len(key) > 1 else key,
            "ctrl" in mods or "ctl" in mods, "alt" in mods, "shift" in mods or "sht" in mods)


def existing_hotkey(key, ctl, alt, sht):
    try:
        return cmds.hotkey(key, query=True, ctl=ctl, alt=alt, sht=sht, name=True) or ""
    except RuntimeError:
        return ""


def assign_hotkey(tool, text, force=False):
    """Assigne un raccourci clavier a l'outil. Retourne (ok, message)."""
    parsed = parse_keys(text)
    if parsed is None:
        return False, u"Raccourci invalide. Exemple : Ctrl+Alt+D, Alt+Shift+F5"
    key, ctl, alt, sht = parsed
    current = existing_hotkey(key, ctl, alt, sht)
    rtc = "JTB_" + tool.id
    if current and current != rtc + "NameCommand" and not force:
        return False, u"Déjà utilisé par '%s'." % current
    if cmds.hotkeySet(query=True, current=True) == "Maya_Default":
        if cmds.hotkeySet(HOTKEY_SET, exists=True):
            cmds.hotkeySet(HOTKEY_SET, edit=True, current=True)
        else:
            cmds.hotkeySet(HOTKEY_SET, source="Maya_Default", current=True)
    if cmds.runTimeCommand(rtc, exists=True):
        cmds.runTimeCommand(rtc, edit=True, delete=True)
    cmds.runTimeCommand(rtc, annotation=tool.short, category="Custom Scripts.JeremToolbox",
                        commandLanguage="python",
                        command=_repo_bootstrap() + python_command(tool))
    nc = cmds.nameCommand(rtc + "NameCommand", annotation=tool.name, sourceType="mel",
                          command=rtc)
    cmds.hotkey(keyShortcut=key, ctl=ctl, alt=alt, sht=sht, name=nc)
    msg = u"%s -> %s" % (text, tool.name)
    info(u"Raccourci %s" % msg, TOOL)
    return True, msg


def copy_command(tool):
    from jerem_toolbox.core.qt import QtWidgets
    QtWidgets.QApplication.clipboard().setText(python_command(tool))
    info(u"Commande copiée : jerem_toolbox.run(%r)" % tool.id, TOOL, popup=False)


def ask_hotkey(tool, parent=None):
    from jerem_toolbox.core.qt import QtWidgets
    text, ok = QtWidgets.QInputDialog.getText(
        parent, u"Raccourci clavier - %s" % tool.name,
        u"Tape le raccourci (ex : Ctrl+Alt+D, Alt+Shift+R, Ctrl+F5) :")
    if not ok or not text.strip():
        return
    done, msg = assign_hotkey(tool, text.strip())
    if not done and msg.startswith(u"Déjà"):
        r = QtWidgets.QMessageBox.question(parent, u"Raccourci déjà pris",
                                           msg + u"\nLe remplacer pour %s ?" % tool.name)
        if r == QtWidgets.QMessageBox.Yes:
            done, msg = assign_hotkey(tool, text.strip(), force=True)
    if not done:
        warn(msg, TOOL)
