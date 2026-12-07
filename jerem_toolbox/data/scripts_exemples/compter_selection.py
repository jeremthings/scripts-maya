# -*- coding: utf-8 -*-
"""Exemple de script pour Enchaînements (étape « Mon script », fonction : run).

Copie-le dans Documents/maya/jerem_toolbox/scripts/ et modifie-le : c'est le modèle.
run(selection) reçoit la sélection de travail de l'enchaînement (noms longs).
Retourne : une phrase (écrite au journal), False (arrête l'enchaînement), ou rien.
"""
import maya.cmds as cmds


def run(selection):
    meshes = cmds.ls(selection, dag=True, type="mesh", noIntermediate=True, long=True) or []
    faces = sum(cmds.polyEvaluate(m, face=True) or 0 for m in meshes)
    return u"%d mesh(es), %d faces" % (len(meshes), faces)
