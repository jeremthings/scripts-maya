# -*- coding: utf-8 -*-
# -----------------------------------------------------------------------------
# Jerem Toolbox | Area Lights -> Planes
# Categorie : lighting    Lancement : area_lights_to_planes()   (ou via la fenetre Toolbox)
# Origine   : AreaLightToPlane (hello1.txt)
# Integration : auto-lancement retire, chemins/prefixes studio neutralises,
#               logique d'origine conservee. Doc : docs/TOOLS.md#light-tools (bouton Area lights -> planes)
# -----------------------------------------------------------------------------
"""
AreaLightToPlane - Cree un polyPlane calque sur chaque area light selectionnee
(memes translate / rotate / scale).

Usage : selectionner une ou plusieurs area lights (aiAreaLight ou areaLight),
puis executer le script. Les planes sont ranges dans GRP_PlanesFromLights.

Note : une area light par defaut fait 2x2 unites, d'ou le polyPlane w=2 h=2 ;
le scale de la lumiere est ensuite copie tel quel, donc le plane colle
exactement a la taille visible de la lumiere.
"""

import maya.cmds as cmds

LIGHT_TYPES = ("aiAreaLight", "areaLight")


def area_lights_to_planes():
    selection = cmds.ls(sl=True, long=True, type="transform")

    lights = []
    for obj in selection:
        shapes = cmds.listRelatives(obj, shapes=True, fullPath=True) or []
        if shapes and cmds.objectType(shapes[0]) in LIGHT_TYPES:
            lights.append(obj)

    if not lights:
        cmds.warning("Selectionnez au moins une area light.")
        return

    cmds.undoInfo(openChunk=True)
    try:
        group = cmds.group(em=True, name="GRP_PlanesFromLights_01")
        planes = []

        for light in lights:
            short_name = light.split("|")[-1].replace(":", "_")

            # Plane 2x2 = taille par defaut d'une area light (de -1 a +1)
            plane = cmds.polyPlane(name="PLN_{}_01".format(short_name),
                                   width=2, height=2,
                                   subdivisionsX=1, subdivisionsY=1)[0]

            # Un polyPlane nait a plat (normale +Y) alors que le quad d'une
            # area light vit dans le plan XY (emission vers -Z).
            # On le bascule puis on freeze pour que ses axes locaux
            # correspondent a ceux de la lumiere.
            cmds.rotate(-90, 0, 0, plane)
            cmds.makeIdentity(plane, apply=True, rotate=True)

            # Copie translate + rotate + scale de la lumiere
            cmds.matchTransform(plane, light,
                                position=True, rotation=True, scale=True)

            plane = cmds.parent(plane, group)[0]
            planes.append(plane)

        cmds.select(planes)
        cmds.inViewMessage(
            amg="<hl>{}</hl> plane(s) cree(s)".format(len(planes)),
            pos="midCenter", fade=True)

    finally:
        cmds.undoInfo(closeChunk=True)
