# -*- coding: utf-8 -*-
"""
Exemple Labo - affiche les objets sélectionnés et leur nombre de faces.

Quand : pour voir comment un script apparaît dans le Labo (titre, description, LANCER).
Comment : sélectionne des meshes, puis LANCER. Copie ce fichier dans ton dossier Labo
pour t'en servir de modèle (ou utilise [+ Nouveau script]).
"""
import maya.cmds as cmds

sel = cmds.ls(selection=True, long=True) or []
if not sel:
    cmds.warning("[Exemple Labo] Sélectionne des meshes d'abord.")
for node in sel:
    shapes = cmds.listRelatives(node, shapes=True, type="mesh", fullPath=True) or []
    faces = sum(cmds.polyEvaluate(s, face=True) for s in shapes)
    print("%-40s %d face(s)" % (node.split("|")[-1], faces))
