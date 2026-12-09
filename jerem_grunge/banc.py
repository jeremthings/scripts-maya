# -*- coding: utf-8 -*-
"""
Banc d'essai Grunge : des stations « sol + cube » pour tester et régler les couches et les matériaux
intelligents dans l'IPR, chacune avec sa caméra.

Une station = une dalle (sol) + un cube posé dessus, légèrement tourné : arêtes, creux, dessus, pied et
contact au sol, tout ce que les masques lisent. Les deux sont texturés (un bruit tient lieu de texture) pour
voir que la salissure TEINTE la texture. La couche est posée sur le cube ET sur la dalle.

Modes : « couches » (une station par couche), « smart » (une par matériau intelligent), « vierge » (stations
sans grunge, pour tes propres réglages). La scène neuve est demandée par l'appelant (question avant).
"""
from __future__ import print_function

import math

from jerem_grunge import spec

PAS = 420.0          # cm entre deux stations
COLONNES = 3
DALLE = 300.0        # cm
CUBE = 100.0         # cm
VIERGES = 6
MODES = (("couches", u"Une station par couche"), ("smart", u"Une station par matériau intelligent"),
         ("vierge", u"%d stations vierges (tes réglages)" % VIERGES))
# couleurs de base des cubes (texturés), en boucle : clair, bleu, rouge, bois, vert, métal
TEINTES = ((0.62, 0.58, 0.52), (0.12, 0.22, 0.32), (0.45, 0.10, 0.06), (0.30, 0.18, 0.09),
           (0.20, 0.30, 0.16), (0.40, 0.40, 0.42))


# =========================================================================== pur (testé)
def position(i, colonnes=COLONNES, pas=PAS):
    """(x, z) du centre de la station i : grille centrée en X, rangées vers l'arrière."""
    col, rang = i % colonnes, i // colonnes
    return ((col - (colonnes - 1) / 2.0) * pas, -rang * pas)


def regard(oeil, cible):
    """Rotation (rx, ry, 0) d'une caméra Maya en `oeil` qui regarde `cible` (degrés)."""
    dx, dy, dz = (cible[0] - oeil[0], cible[1] - oeil[1], cible[2] - oeil[2])
    ry = math.degrees(math.atan2(-dx, -dz))
    rx = math.degrees(math.atan2(dy, math.hypot(dx, dz)))
    return (rx, ry, 0.0)


def ident(texte):
    """Morceau de nom Maya propre (« SMT_Metal_Rouille » -> « Metal_Rouille »). Pur."""
    t = texte[4:] if texte.startswith("SMT_") else texte
    return "".join(c if c.isalnum() else "_" for c in t).strip("_") or "station"


def plan(mode="couches"):
    """[{id, titre, couches: [(couche, valeurs)], x, z}] : ce que le banc va construire. Pur."""
    if mode == "couches":
        brut = [(c, spec.COUCHES[c]["nom"], [(c, spec.valeurs(c))]) for c in spec.ORDRE_COUCHES]
    elif mode == "smart":
        brut = [(sid, nom, spec.smart(sid)) for sid, nom, _t, _c in spec.SMART]
    else:
        brut = [("vierge_%02d" % (i + 1), u"Vierge %d" % (i + 1), []) for i in range(VIERGES)]
    out = []
    for i, (sid, titre, couches) in enumerate(brut):
        x, z = position(i)
        out.append({"id": "%02d_%s" % (i + 1, ident(sid)), "titre": titre, "couches": couches, "x": x, "z": z})
    return out


# =========================================================================== Maya
def _cmds():
    import maya.cmds as cmds
    return cmds


def _ok(fn, *a, **k):
    try:
        return fn(*a, **k)
    except Exception as e:  # noqa
        print(u"[Grunge banc] %s : %s" % (getattr(fn, "__name__", fn), e))
        return None


def _shader(nom, couleur, rough, metal=0.0):
    cmds = _cmds()
    sh = cmds.shadingNode("aiStandardSurface", asShader=True, name=nom + "_SH")
    tex = cmds.shadingNode("aiNoise", asTexture=True, name=nom + "_texture")        # tient lieu de texture
    cmds.setAttr(tex + ".color1", *[c * 0.75 for c in couleur], type="double3")
    cmds.setAttr(tex + ".color2", *couleur, type="double3")
    cmds.setAttr(tex + ".scale", 0.06, 0.06, 0.06, type="double3")
    cmds.connectAttr(tex + ".outColor", sh + ".baseColor", force=True)
    cmds.setAttr(sh + ".specularRoughness", rough)
    cmds.setAttr(sh + ".metalness", metal)
    sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=nom + "_SG")
    cmds.connectAttr(sh + ".outColor", sg + ".surfaceShader", force=True)
    return sh, sg


def _station(st, i):
    """Dalle + cube + caméra d'une station. Retour (groupe, [shaders], caméra)."""
    cmds = _cmds()
    nom = "ST_" + st["id"]
    dalle = cmds.polyPlane(name=nom + "_sol", width=DALLE, height=DALLE, subdivisionsX=12, subdivisionsY=12)[0]
    cube = cmds.polyCube(name=nom + "_cube", width=CUBE, height=CUBE, depth=CUBE, sx=8, sy=8, sz=8)[0]
    _ok(cmds.polyBevel3, cube, offset=1.5, segments=2)
    cmds.xform(cube, translation=(0, CUBE / 2.0, 0), rotation=(0, 22, 0))
    sh_sol, sg_sol = _shader(nom + "_sol", (0.32, 0.31, 0.29), 0.7)
    teinte = TEINTES[i % len(TEINTES)]
    sh_cube, sg_cube = _shader(nom + "_cube", teinte, 0.45, 1.0 if teinte == TEINTES[5] else 0.0)
    cmds.sets(dalle, edit=True, forceElement=sg_sol)
    cmds.sets(cube, edit=True, forceElement=sg_cube)
    grp = cmds.group(dalle, cube, name=nom + "_grp")
    cmds.xform(grp, translation=(st["x"], 0, st["z"]))
    oeil = (st["x"] + 230.0, 150.0, st["z"] + 260.0)
    cam, cam_s = cmds.camera(name="cam_" + st["id"], focalLength=35)
    cmds.xform(cam, translation=oeil, rotation=regard(oeil, (st["x"], 45.0, st["z"])))
    return grp, [sh_cube, sh_sol], cam


def build(mode="couches"):
    """Construit le banc dans la scène OUVERTE (scène neuve demandée avant). Retour (stations, bilan, caméra)."""
    from jerem_grunge import maya_grunge as mg
    cmds = _cmds()
    _ok(cmds.loadPlugin, "mtoa", quiet=True)
    _ok(cmds.setAttr, "defaultRenderGlobals.currentRenderer", "arnold", type="string")
    stations = plan(mode)
    bilan, cams = [], []
    for i, st in enumerate(stations):
        try:
            grp, shaders, cam = _station(st, i)
            cams.append(cam)
            for sh in shaders:
                for couche, v in st["couches"]:
                    uid, msg = mg.ajouter(sh, couche, v, prepare=False)
                    if uid is None:
                        bilan.append(u"%s : %s" % (st["titre"], msg))
            bilan.append(u"%-28s %d couche(s) sur le cube et le sol, caméra cam_%s" % (
                st["titre"], len(st["couches"]), st["id"]))
        except Exception as e:  # noqa : une station ratée n'empêche pas les autres
            bilan.append(u"%-28s ÉCHEC : %s" % (st["titre"], e))
    # lumière : ciel (reflets, remplissage) + soleil rasant (relief, creux lisibles)
    sky = _ok(cmds.shadingNode, "aiSkyDomeLight", asLight=True, name="banc_ciel")
    if sky:
        _ok(cmds.setAttr, (cmds.listRelatives(sky, shapes=True) or [sky])[0] + ".intensity", 0.7)
    sun = _ok(cmds.directionalLight, name="banc_soleilShape", intensity=2.5, rgb=(1.0, 0.92, 0.8))
    if sun:
        _ok(cmds.xform, (cmds.listRelatives(sun, parent=True) or [sun])[0], rotation=(-35, 140, 0))
    # vue d'ensemble
    rangs = (len(stations) - 1) // COLONNES + 1
    centre = (0.0, 40.0, -(rangs - 1) * PAS / 2.0)
    oeil = (0.0, 260.0 + rangs * 140.0, PAS * 0.9 + rangs * 260.0)
    vue, _s = cmds.camera(name="banc_vue_ensemble", focalLength=30)
    cmds.xform(vue, translation=oeil, rotation=regard(oeil, centre))
    for a, v in (("defaultArnoldRenderOptions.AASamples", 4), ("defaultResolution.width", 1280),
                 ("defaultResolution.height", 720)):
        _ok(cmds.setAttr, a, v)
    _ok(cmds.lookThru, vue)
    cmds.select(clear=True)
    print(u"[Grunge banc] %s\n  " % dict(MODES).get(mode, mode) + u"\n  ".join(bilan))
    return stations, bilan, vue
