# -*- coding: utf-8 -*-
"""
Grunge perfs - chronomètre 5 façons de faire la même rouille et affiche le tableau des temps.

Quand : pour décider avec des chiffres (pas à l'intuition) quelle construction de grunge garder,
et pour vérifier qu'une nouvelle couche ne coûte pas trop cher. docs/GRUNGE.md §4-5.
Comment : scène neuve (ou sauvegardée : le labo crée sa propre scène et ne touche pas à la tienne),
LANCER. Il construit 36 caisses, rend 5 fois en 640x360 (environ 1 à 3 minutes), puis imprime
dans le Script Editor :
  A  shader seul (référence)
  B  outil Grunge, calcul au rendu     (aiCurvature partagée, 1 BSDF)
  C  outil Grunge, asset préparé       (colorSet, aucun rayon pour les arêtes)
  D  aiLayerShader métal + rouille     (2 BSDF : la recette « classique »)
  E  comme B mais bump AU-DESSUS du masque (l'erreur à éviter : 3x la courbure)
Rien n'est testé tant que tu ne l'as pas lancé dans Maya (🧪) : envoie le tableau à Claude.
"""
from __future__ import print_function

import time

import maya.cmds as cmds

RES = (640, 360)
N = 6                                   # 6 x 6 caisses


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
        print(u"[Grunge perfs] %s : %s" % (getattr(fn, "__name__", fn), e))
        return None


def scene():
    if not _scene_neuve():
        return
    _ok(cmds.loadPlugin, "mtoa", quiet=True)
    sh = cmds.shadingNode("aiStandardSurface", asShader=True, name="caisse_SH")
    cmds.setAttr(sh + ".baseColor", 0.08, 0.16, 0.22, type="double3")
    cmds.setAttr(sh + ".metalness", 1.0)
    cmds.setAttr(sh + ".specularRoughness", 0.35)
    tex = cmds.shadingNode("aiNoise", asTexture=True, name="caisse_texture")      # « texture » de l'artiste
    cmds.setAttr(tex + ".color1", 0.07, 0.14, 0.2, type="double3")
    cmds.setAttr(tex + ".color2", 0.1, 0.19, 0.26, type="double3")
    cmds.connectAttr(tex + ".outColor", sh + ".baseColor", force=True)
    sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name="caisse_SG")
    cmds.connectAttr(sh + ".outColor", sg + ".surfaceShader", force=True)
    objs = []
    for i in range(N):
        for j in range(N):
            b = cmds.polyCube(width=40, height=40, depth=40, subdivisionsX=8, subdivisionsY=8, subdivisionsZ=8,
                              name="caisse_%02d_%02d" % (i, j))[0]
            _ok(cmds.polyBevel3, b, offset=1.5, segments=2)
            cmds.move(i * 55 - N * 27, 20, j * 55 - N * 27, b)
            cmds.rotate(0, (i * 37 + j * 11) % 90, 0, b)
            cmds.sets(b, edit=True, forceElement=sg)
            objs.append(b)
    cmds.polyPlane(width=600, height=600, name="sol")
    cam = cmds.camera(name="perf_cam")[0]
    cmds.move(0, 260, 420, cam)
    cmds.rotate(-32, 0, 0, cam)
    _ok(cmds.shadingNode, "aiSkyDomeLight", asLight=True, name="ciel")
    _ok(cmds.setAttr, "defaultArnoldRenderOptions.AASamples", 3)
    return sh, objs, cam


def rendre(cam):
    t = time.time()
    try:
        cmds.arnoldRender(width=RES[0], height=RES[1], camera=cam, batch=True)
    except Exception:
        cmds.arnoldRender(width=RES[0], height=RES[1], camera=cam)
    return time.time() - t


def rouille_classique(sh, bump_sur_masque=False):
    """D (et E) : le réseau « à la main », pour comparer."""
    curv = cmds.shadingNode("aiCurvature", asUtility=True, name="D_curv")
    _ok(cmds.setAttr, curv + ".output", 1)
    nz = cmds.shadingNode("aiNoise", asUtility=True, name="D_bruit")
    mul = cmds.shadingNode("aiMultiply", asUtility=True, name="D_mul")
    rng = cmds.shadingNode("aiRange", asUtility=True, name="D_masque")
    cmds.connectAttr(curv + ".outColor", mul + ".input1", force=True)
    cmds.connectAttr(nz + ".outColor", mul + ".input2", force=True)
    cmds.connectAttr(mul + ".outColor", rng + ".input", force=True)
    cmds.setAttr(rng + ".inputMin", 0.35)
    cmds.setAttr(rng + ".inputMax", 0.65)
    bump = cmds.shadingNode("bump2d", asUtility=True, name="D_relief")
    cmds.setAttr(bump + ".bumpDepth", 0.02)
    src = rng + ".outColorR" if bump_sur_masque else nz + ".outColorR"
    cmds.connectAttr(src, bump + ".bumpValue", force=True)
    if bump_sur_masque:
        return rng, bump
    rouille = cmds.shadingNode("aiStandardSurface", asShader=True, name="D_rouille_SH")
    cmds.setAttr(rouille + ".baseColor", 0.2, 0.075, 0.03, type="double3")
    cmds.setAttr(rouille + ".specularRoughness", 0.8)
    cmds.connectAttr(bump + ".outNormal", rouille + ".normalCamera", force=True)
    lay = cmds.shadingNode("aiLayerShader", asShader=True, name="D_layer")
    cmds.connectAttr(sh + ".outColor", lay + ".input1", force=True)
    cmds.connectAttr(rouille + ".outColor", lay + ".input2", force=True)
    _ok(cmds.setAttr, lay + ".enable2", 1)
    cmds.connectAttr(rng + ".outColorR", lay + ".mix2", force=True)
    sg = "caisse_SG"
    cmds.connectAttr(lay + ".outColor", sg + ".surfaceShader", force=True)
    return lay, bump


def lancer():
    try:
        from jerem_grunge import maya_grunge as mg, spec
        from jerem_grunge import preparer
    except ImportError:
        cmds.warning(u"[Grunge perfs] jerem_grunge introuvable : installe la toolbox (le paquet est à côté).")
        return
    construit = scene()
    if not construit:                     # scène actuelle gardée (Annuler) : on ne mesure rien
        return
    sh, objs, cam = construit
    temps = []
    temps.append(("A  shader seul", rendre(cam)))
    couches = spec.smart("SMT_Metal_Rouille")
    for c, v in couches:
        mg.ajouter(sh, c, v, prepare=False)
    temps.append(("B  Grunge, calcul au rendu", rendre(cam)))
    mg.retirer_tout(sh)
    shapes = cmds.listRelatives(objs, shapes=True, fullPath=True, type="mesh") or []
    t = time.time()
    ok, rates, pieces = preparer.preparer(shapes)
    prep = time.time() - t
    for c, v in couches:
        mg.ajouter(sh, c, v, prepare=True)
    temps.append(("C  Grunge, asset préparé (préparation %.1f s)" % prep, rendre(cam)))
    mg.retirer_tout(sh)
    rouille_classique(sh)
    temps.append(("D  aiLayerShader 2 BSDF", rendre(cam)))
    cmds.connectAttr(sh + ".outColor", "caisse_SG.surfaceShader", force=True)
    for c, v in couches:
        mg.ajouter(sh, c, v, prepare=False)
    _rng, bump = rouille_classique(sh, bump_sur_masque=True)
    cmds.connectAttr(bump + ".outNormal", sh + ".normalCamera", force=True)
    temps.append(("E  bump au-dessus du masque", rendre(cam)))
    ref = temps[0][1] or 1e-6
    lignes = [u"[Grunge perfs] %s, %d caisses, %dx%d, AA 3" % (time.strftime("%Y-%m-%d %H:%M"), len(objs),
                                                                 RES[0], RES[1])]
    for nom, s in temps:
        lignes.append(u"  %-52s %6.1f s   x%.2f" % (nom, s, s / ref))
    print(u"\n" + u"\n".join(lignes))
    _ok(cmds.optionVar, stringValue=("jtbGrungePerf", u"\n".join(lignes)))   # repris par le Rapport Grunge
    print(u"Envoie ce tableau à Claude : il décide de la construction par défaut (docs/GRUNGE.md §4, O5).")


lancer()
