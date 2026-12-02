"""
Jerem Toolbox - boite a outils Maya pour le set dress, le nettoyage de scene
et la reconstruction de shaders Arnold.

Point d'entree :
    import jerem_toolbox
    jerem_toolbox.show()

Cible : Maya 2022 (Python 3.7, PySide2). Compatible Maya 2023-2025.
Documentation : docs/TOOLS.md a la racine du depot.
"""
import os

_HERE = os.path.dirname(os.path.abspath(__file__))


def _read_version():
    try:
        with open(os.path.join(_HERE, "VERSION"), "r") as f:
            return f.read().strip()
    except (IOError, OSError):
        return "0.0.0"


__version__ = _read_version()
__author__ = "Jeremie"

PACKAGE_DIR = _HERE
ROOT_DIR = os.path.dirname(_HERE)


def show(category=None):
    """Ouvre la fenetre principale (category="modeling" : directement sur Modeling & UV)."""
    from jerem_toolbox import launcher
    return launcher.show(category=category)


def run_set(index):
    """Sélectionne le N-ième Quick Set (1 = le premier) : pour un raccourci clavier."""
    from jerem_toolbox.tools.scene import quick_sets
    return quick_sets.select_by_index(int(index))


def run_labo(name):
    """Lance un script du Labo par son nom de fichier (étagère, raccourci)."""
    from jerem_toolbox.tools.labo import labo
    return labo.run_by_name(name)


def run_chain(name):
    """Lance un Enchaînement par son nom, sans fenêtre (étagère, script)."""
    from jerem_toolbox.tools.pipeline import chains
    return chains.run_by_name(name)


def run(tool_id):
    """Lance un outil par son identifiant (voir registry.py)."""
    from jerem_toolbox import launcher
    return launcher.run_tool(tool_id)
