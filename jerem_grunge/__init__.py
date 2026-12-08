# -*- coding: utf-8 -*-
"""
Jerem Grunge - couches d'usure (rouille, saleté, poussière, mousse, coulures...) ajoutées en deux
clics PAR-DESSUS les textures d'un asset, dans Maya / Arnold. Outil à côté de la Jerem Toolbox :
il réutilise son socle (undo, style, garde-fous) mais vit dans son propre paquet.

    import jerem_grunge
    jerem_grunge.show()

Architecture et règles : docs/GRUNGE.md. Statut : 🧪 (rien n'a encore tourné dans Maya).
"""
import os

_HERE = os.path.dirname(os.path.abspath(__file__))
try:
    with open(os.path.join(_HERE, "VERSION")) as _f:
        __version__ = _f.read().strip()
except (IOError, OSError):
    __version__ = "0.0.0"


def show():
    from jerem_grunge import fenetre
    return fenetre.show()
