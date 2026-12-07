# -*- coding: utf-8 -*-
"""Exemple de BARRIÈRE pour Enchaînements (fonction : run).

Retourner False arrête l'enchaînement : les étapes suivantes ne sont pas lancées.
Retourner ("warn", "message") continue en orange.
"""


def run(selection):
    if not selection:
        return False
    if len(selection) > 500:
        return ("warn", u"%d éléments : ça peut être long" % len(selection))
    return u"%d élément(s), on continue" % len(selection)
