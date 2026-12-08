# -*- coding: utf-8 -*-
"""
Grunge vitrine - une scène avec un objet par matériau intelligent, prête pour l'IPR.

Quand : pour voir d'un coup d'œil ce que donne chaque matériau intelligent de l'outil Grunge,
régler les couleurs / quantités sur un cas simple, et valider l'outil dans Maya avant de l'utiliser
en production.
Comment : LANCER (crée une scène neuve : sauve la tienne avant). Sept objets texturés (caisse, tuyau,
mur, poutre...) reçoivent chacun un matériau intelligent. Ouvre l'IPR Arnold, sélectionne un objet,
ouvre l'outil Grunge : ses couches s'affichent, règle-les. [Voir le masque] montre où chaque couche
se pose. Moitié des objets sont « préparés » (colorSet), l'autre non : compare.
Rien n'est testé tant que tu ne l'as pas lancé dans Maya (🧪).
"""
from __future__ import print_function

import maya.cmds as cmds

# (smt, forme, couleur de base de l'artiste, métal, préparé ?)
VITRINE = [
    ("SMT_Metal_Rouille", "caisse", (0.09, 0.17, 0.24), 1.0, True),
    ("SMT_Metal_Peint_Use", "tuyau", (0.55, 0.12, 0.06), 0.0, False),
    ("SMT_Beton_Sale", "mur", (0.45, 0.44, 0.41), 0.0, True),
    ("SMT_Brique_Ancienne", "muret", (0.32, 0.1, 0.07), 0.0, False),
    ("SMT_Bois_Abime", "poutre", (0.24, 0.14, 0.07), 0.0, True),
    ("SMT_Platre_Vieux", "colonne", (0.68, 0.64, 0.55), 0.0, False),
    ("SMT_Entrepot_Poussiere", "etagere", (0.2, 0.2, 0.21), 1.0, True),
]


def _scene_neuve():
    """Scène neuve sans jamais perdre la tienne (question si elle a des changements)."""
    try:
        from jerem_toolbox.core.maya_utils import new_scene_safely
        return new_scene_safely(u"Labo Grunge", u"construire la scène de test")
    except ImportError:
        if cmds.file(query=True, modified=True):
            cmds.warning(u"[Labo Grunge] Enregistre ta scène d'abord (elle a des changements).")
            return False
        cmds.file(new=True, force=True)  # audit-ok: scène non modifiée
        return True


def _ok(fn, *a, **k):
    try:
        return fn(*a, **k)
    except Exception as e:  # noqa
        print(u"[Grunge vitrine] %s : %s" % (getattr(fn, "__name__", fn), e))
        return None


def forme(nom, genre):
    if genre == "caisse":
        o = cmds.polyCube(width=60, height=60, depth=60, sx=6, sy=6, sz=6, name=nom)[0]
    elif genre == "tuyau":
        o = cmds.polyCylinder(radius=14, height=140, sx=32, sy=12, name=nom)[0]
        cmds.rotate(0, 0, 90, o)
    elif genre == "mur":
        o = cmds.polyCube(width=120, height=160, depth=20, sx=12, sy=16, sz=2, name=nom)[0]
    elif genre == "muret":
        o = cmds.polyCube(width=120, height=70, depth=30, sx=12, sy=7, sz=3, name=nom)[0]
    elif genre == "poutre":
        o = cmds.polyCube(width=150, height=24, depth=24, sx=15, sy=3, sz=3, name=nom)[0]
    elif genre == "colonne":
        o = cmds.polyCylinder(radius=22, height=180, sx=24, sy=18, name=nom)[0]
    else:
        o = cmds.polyCube(width=100, height=8, depth=40, sx=10, sy=1, sz=4, name=nom)[0]
    _ok(cmds.polyBevel3, o, offset=1.2, segments=2)
    bb = cmds.exactWorldBoundingBox(o)
    cmds.move(0, -bb[1], 0, o, relative=True)                  # posé au sol
    return o


def shader(nom, couleur, metal):
    sh = cmds.shadingNode("aiStandardSurface", asShader=True, name=nom + "_SH")
    tex = cmds.shadingNode("aiNoise", asTexture=True, name=nom + "_texture")   # tient lieu de texture
    cmds.setAttr(tex + ".color1", *[c * 0.8 for c in couleur], type="double3")
    cmds.setAttr(tex + ".color2", *couleur, type="double3")
    cmds.setAttr(tex + ".scale", 0.05, 0.05, 0.05, type="double3")
    cmds.connectAttr(tex + ".outColor", sh + ".baseColor", force=True)
    cmds.setAttr(sh + ".metalness", metal)
    cmds.setAttr(sh + ".specularRoughness", 0.35 if metal else 0.6)
    sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=nom + "_SG")
    cmds.connectAttr(sh + ".outColor", sg + ".surfaceShader", force=True)
    return sh, sg


def lancer():
    try:
        from jerem_grunge import maya_grunge as mg, preparer, spec
    except ImportError:
        cmds.warning(u"[Grunge vitrine] jerem_grunge introuvable : installe la toolbox (le paquet est à côté).")
        return
    if not _scene_neuve():
        return
    _ok(cmds.loadPlugin, "mtoa", quiet=True)
    bilan = []
    for i, (smt, genre, couleur, metal, prep) in enumerate(VITRINE):
        nom = "%s_%s" % (genre, smt.split("_", 1)[1].lower())
        try:
            o = forme(nom, genre)
            cmds.move(i * 170 - 510, 0, 0, o, relative=True)
            sh, sg = shader(nom, couleur, metal)
            cmds.sets(o, edit=True, forceElement=sg)
            if prep:
                shapes = cmds.listRelatives(o, shapes=True, fullPath=True, type="mesh") or []
                preparer.preparer(shapes)
            for c, v in spec.smart(smt):
                mg.ajouter(sh, c, v, prepare=prep)
            bilan.append(u"%-26s %-8s %d couche(s)%s" % (smt, genre, len(mg.chaine(sh)), u", préparé" if prep else u""))
        except Exception as e:  # noqa
            bilan.append(u"%-26s ÉCHEC : %s" % (smt, e))
    cmds.polyPlane(width=1600, height=500, name="sol")
    cam = cmds.camera(name="vitrine_cam")[0]
    cmds.move(0, 160, 820, cam)
    cmds.rotate(-9, 0, 0, cam)
    _ok(cmds.shadingNode, "aiSkyDomeLight", asLight=True, name="ciel")
    soleil = _ok(cmds.directionalLight, name="soleil")
    if soleil:
        _ok(cmds.rotate, -50, 35, 0, soleil)
    _ok(cmds.lookThru, cam)
    print(u"[Grunge vitrine]\n  " + u"\n  ".join(bilan))
    print(u"Ouvre l'IPR Arnold, puis l'outil Grunge sur un objet sélectionné.")


lancer()
