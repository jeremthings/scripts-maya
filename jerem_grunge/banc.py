# -*- coding: utf-8 -*-
"""
Banc d'essai Grunge : des stations « sol + cube » pour tester et régler les couches et les matériaux
intelligents dans l'IPR, chacune avec sa caméra.

Une station = une dalle (sol) + un cube posé dessus, légèrement tourné : arêtes, creux, dessus, pied et
contact au sol, tout ce que les masques lisent. Les deux sont texturés (un bruit tient lieu de texture) pour
voir que la salissure TEINTE la texture. La couche est posée sur le cube ET sur la dalle.

Modes : « couches » (une station par couche), « smart » (une par matériau intelligent), « mur » (briques
enduites), « shaders » (le même mur en albédo seul, + bump, + normal map, + displacement, tout : l'enduit doit
COÏNCIDER partout, couleur, normale et displacement), « intemperies » (un asset dehors : poussière lue sur la
normale, coulures, crasse ; dosages et pente), « vierge » (stations sans grunge). La scène neuve est demandée
par l'appelant (question avant).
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
         ("mur", u"Murs de briques enduits (mélange par hauteur)"),
         ("shaders", u"Tous les types de shader : albédo, bump, normal map, displacement"),
         ("intemperies", u"Intempéries : un asset poussiéreux et patiné (normale, dosages, pente)"),
         ("vierge", u"%d stations vierges (tes réglages)" % VIERGES))
MUR = (300.0, 200.0, 20.0)       # cm : largeur, hauteur, épaisseur
TUILE = 150.0                    # cm : une répétition des textures de briques générées
DOSAGES_MUR = ((u"léger", 0.4), (u"moyen", 0.55), (u"fort", 0.7))
# (id, titre, ce que porte le shader du mur) : le même mur, chaque type de shader, enduit + crasse dessus
TYPES_SHADER = (("albedo", u"Albédo seul", ()), ("bump", u"Albédo + bump", ("bump",)),
                ("normal", u"Albédo + normal map", ("normal",)),
                ("displacement", u"Albédo + displacement", ("displacement",)),
                ("tout", u"Normal map + displacement", ("normal", "displacement")))
DOSAGES_INTEMPERIES = ((u"léger", 0.6), (u"moyen", 1.0), (u"abîmé", 1.45))
PENTES = (0.0, 0.5, 1.0)          # poussière seule : plat du dessus -> descend loin sur les côtés
DISP_ECHELLE = 3.0                # cm : profondeur du displacement des briques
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
    """Morceau de nom Maya propre, ASCII seulement (« SMT_Metal_Rouille » -> « Metal_Rouille », « léger » ->
    « leger » : un nom de nœud accentué est refusé par Maya). Pur."""
    import unicodedata
    t = texte[4:] if texte.startswith("SMT_") else texte
    t = unicodedata.normalize("NFKD", u"%s" % t).encode("ascii", "ignore").decode("ascii")
    return "".join(c if (c.isalnum() and ord(c) < 128) else "_" for c in t).strip("_") or "station"


def plan(mode="couches"):
    """[{id, titre, couches: [(couche, valeurs)], x, z}] : ce que le banc va construire. Pur."""
    if mode == "couches":
        brut = [(c, spec.COUCHES[c]["nom"], [(c, spec.valeurs(c))]) for c in spec.ORDRE_COUCHES]
    elif mode == "smart":
        brut = [(sid, nom, spec.smart(sid)) for sid, nom, _t, _c in spec.SMART]
    elif mode == "mur":
        brut = [("mur_enduit_%s" % nom, u"Mur enduit (%s)" % nom,
                 [("enduit", spec.valeurs("enduit", {"quantite": q})), ("crasse", spec.valeurs("crasse",
                                                                                                {"quantite": 0.3}))])
                for nom, q in DOSAGES_MUR]
    elif mode == "shaders":
        couches = [("enduit", spec.valeurs("enduit", {"quantite": 0.55})),
                   ("crasse", spec.valeurs("crasse", {"quantite": 0.3}))]
        brut = [("shader_%s" % tid, titre, couches, {"types": types}) for tid, titre, types in TYPES_SHADER]
    elif mode == "intemperies":
        brut = [("intemperies_%s" % nom, u"Intempéries (%s)" % nom, spec.smart("SMT_Intemperies", d))
                for nom, d in DOSAGES_INTEMPERIES]
        brut += [("poussiere_pente_%02d" % int(pe * 10), u"Poussière, pente %.1f" % pe,
                  [("poussiere", spec.valeurs("poussiere", {"quantite": 0.55, "pente": pe}))]) for pe in PENTES]
    else:
        brut = [("vierge_%02d" % (i + 1), u"Vierge %d" % (i + 1), []) for i in range(VIERGES)]
    out = []
    for i, b in enumerate(brut):
        sid, titre, couches = b[:3]
        x, z = position(i)
        st = {"id": "%02d_%s" % (i + 1, ident(sid)), "titre": titre, "couches": couches, "x": x, "z": z,
              "mur": mode == "mur", "genre": mode if mode in ("shaders", "intemperies") else ""}
        st.update(b[3] if len(b) > 3 else {})
        out.append(st)
    return out


# =========================================================================== textures générées (pur Python)
def _hash(ix, iy, graine):
    n = (ix * 374761393 + iy * 668265263 + graine * 2147483647) & 0xffffffff
    n = ((n ^ (n >> 13)) * 1274126177) & 0xffffffff
    return ((n ^ (n >> 16)) & 0xffff) / 65535.0


def bruit(x, y, cellule, graine=1):
    """Bruit de valeur lissé 0..1 (cellule en pixels), qui se répète sur 512 px. Pur."""
    per = max(1, int(512 // cellule))
    gx, gy = x / float(cellule), y / float(cellule)
    x0, y0 = int(gx), int(gy)
    fx, fy = gx - x0, gy - y0
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    v = [_hash((x0 + a) % per, (y0 + b) % per, graine) for b in (0, 1) for a in (0, 1)]
    return (v[0] * (1 - fx) + v[1] * fx) * (1 - fy) + (v[2] * (1 - fx) + v[3] * fx) * fy


def brique_en(x, y, taille=512, rangs=8, par_rang=4, joint=6):
    """(n° de brique ou None si joint, distance au joint en px) au pixel (x, y). Pur, se répète."""
    h = taille // rangs
    w = taille // par_rang
    r = y // h
    dx = (x + (w // 2 if r % 2 else 0)) % taille
    c = dx // w
    lx, ly = dx - c * w, y - r * h
    d = min(lx, w - 1 - lx, ly, h - 1 - ly) - joint // 2
    return (None if d < 0 else r * par_rang + c), d


def textures_mur(taille=512):
    """(albédo RGB, hauteur, enduit RGB) : listes de lignes 0..1. Briques rouges variées, quelques-unes EN
    RETRAIT (l'enduit les remplit d'abord), joints creux ; enduit gris clair nuageux. Pur."""
    albedo, hauteur, enduit = [], [], []
    for y in range(taille):
        la, lh, le = [], [], []
        for x in range(taille):
            b, d = brique_en(x, y, taille)
            n1, n2 = bruit(x, y, 16, 3), bruit(x, y, 64, 5)
            if b is None:                                            # joint
                g = 0.42 + 0.1 * n1
                la += [g, g * 0.97, g * 0.92]
                lh.append(0.12 + 0.06 * n1)
            else:
                t = _hash(b, 7, 11)
                r_, v_, b_ = 0.45 + 0.17 * t, 0.15 + 0.06 * t, 0.10 + 0.04 * t
                k = 0.78 + 0.3 * n1 * n2 + 0.1 * _hash(b, 3, 2)
                la += [r_ * k, v_ * k, b_ * k]
                bord = min(1.0, d / 5.0)                             # arêtes arrondies
                retrait = 0.55 if _hash(b, 1, 9) < 0.18 else 1.0      # ~1 brique sur 6 en retrait
                lh.append((0.45 + 0.45 * bord + 0.1 * n1) * retrait)
            gr = 0.6 + 0.12 * bruit(x, y, 96, 7) + 0.06 * n1
            le += [gr, gr * 0.98, gr * 0.94]
        albedo.append(la)
        hauteur.append(lh)
        enduit.append(le)
    return albedo, hauteur, enduit


def normal_map(hauteur, force=4.0):
    """Normal map tangente (OpenGL, Y = haut de l'image = +V) calculée depuis une carte de hauteur (lignes 0..1),
    raccord sur les bords (la texture se répète). Lignes RGB 0..1. Pur."""
    h = len(hauteur)
    w = len(hauteur[0]) if h else 0
    out = []
    for y in range(h):
        ligne = []
        for x in range(w):
            du = (hauteur[y][(x + 1) % w] - hauteur[y][(x - 1) % w]) * 0.5 * force
            dv = (hauteur[(y - 1) % h][x] - hauteur[(y + 1) % h][x]) * 0.5 * force    # ligne 0 = haut = +V
            nx, ny, nz = -du, -dv, 1.0
            n = (nx * nx + ny * ny + nz * nz) ** 0.5
            ligne += [nx / n * 0.5 + 0.5, ny / n * 0.5 + 0.5, nz / n * 0.5 + 0.5]
        out.append(ligne)
    return out


def ecrire_textures(dossier, taille=512):
    """Écrit (une fois) briques_albedo.png, briques_hauteur.png, briques_normal.png, enduit_albedo.png.
    Retour {nom: chemin}."""
    import os
    from jerem_toolbox.tools.lighting.fog_card import _png
    if not os.path.isdir(dossier):
        os.makedirs(dossier)
    noms = {"albedo": "briques_albedo.png", "hauteur": "briques_hauteur.png", "enduit": "enduit_albedo.png",
            "normal": "briques_normal.png"}
    chemins = dict((k, os.path.join(dossier, n).replace("\\", "/")) for k, n in noms.items())
    if not all(os.path.isfile(c) for c in chemins.values()):
        a, h, e = textures_mur(taille)
        _png(chemins["albedo"], taille, taille, a, 3)
        _png(chemins["hauteur"], taille, taille, h, 1)
        _png(chemins["enduit"], taille, taille, e, 3)
        _png(chemins["normal"], taille, taille, normal_map(h, force=taille / 64.0), 3)
    return chemins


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


def _tri(nom, chemin, couleur):
    """Fichier en triplanaire (repère objet, une répétition tous les TUILE cm) : même projection que la carte de
    hauteur posée par l'enduit, pour que l'enduit tombe pile dans les joints."""
    cmds = _cmds()
    f = cmds.shadingNode("file", asTexture=True, name=nom + "_file")
    cmds.setAttr(f + ".fileTextureName", chemin, type="string")
    _ok(cmds.setAttr, f + ".ignoreColorSpaceFileRules", 1)
    try:
        from jerem_toolbox.core import colorspace
        cs = colorspace.find("srgb" if couleur else "raw")
        if cs:
            cmds.setAttr(f + ".colorSpace", cs, type="string")
    except Exception:
        pass
    t = cmds.shadingNode("aiTriplanar", asUtility=True, name=nom + "_tri")
    cmds.connectAttr(f + ".outColor", t + ".input", force=True)
    _ok(cmds.setAttr, t + ".scale", 1.0 / TUILE, 1.0 / TUILE, 1.0 / TUILE, type="double3")
    from jerem_grunge import maya_grunge as mg
    mg._set(t + ".coordSpace", "object")
    return t


def _station_mur(st, i, tex):
    """Un mur de briques texturé (albédo + relief de la carte de hauteur) debout sur sa dalle."""
    cmds = _cmds()
    nom = "ST_" + st["id"]
    dalle = cmds.polyPlane(name=nom + "_sol", width=DALLE + 100, height=DALLE, subdivisionsX=12, subdivisionsY=12)[0]
    mur = cmds.polyCube(name=nom + "_mur", width=MUR[0], height=MUR[1], depth=MUR[2], sx=12, sy=8, sz=1)[0]
    cmds.xform(mur, translation=(0, MUR[1] / 2.0, 0))
    sh_sol, sg_sol = _shader(nom + "_sol", (0.32, 0.31, 0.29), 0.7)
    sh = cmds.shadingNode("aiStandardSurface", asShader=True, name=nom + "_mur_SH")
    sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=nom + "_mur_SG")
    cmds.connectAttr(sh + ".outColor", sg + ".surfaceShader", force=True)
    cmds.connectAttr(_tri(nom + "_alb", tex["albedo"], True) + ".outColor", sh + ".baseColor", force=True)
    cmds.setAttr(sh + ".specularRoughness", 0.78)
    b = cmds.shadingNode("bump2d", asUtility=True, name=nom + "_briques_bump")
    cmds.connectAttr(_tri(nom + "_haut", tex["hauteur"], False) + ".outColorR", b + ".bumpValue", force=True)
    cmds.setAttr(b + ".bumpDepth", 0.6)
    cmds.connectAttr(b + ".outNormal", sh + ".normalCamera", force=True)     # la normale « de l'artiste »
    cmds.sets(dalle, edit=True, forceElement=sg_sol)
    cmds.sets(mur, edit=True, forceElement=sg)
    grp = cmds.group(dalle, mur, name=nom + "_grp")
    cmds.xform(grp, translation=(st["x"], 0, st["z"]))
    oeil = (st["x"] + 60.0, 120.0, st["z"] + 360.0)
    cam, _s = cmds.camera(name="cam_" + st["id"], focalLength=35)
    cmds.xform(cam, translation=oeil, rotation=regard(oeil, (st["x"], 95.0, st["z"])))
    return grp, [sh], cam


def _fichier_uv(nom, chemin, couleur, p2d):
    """Fichier lu par les UV (place2d partagé de la station) : toutes les cartes du mur tombent pile ensemble."""
    cmds = _cmds()
    f = cmds.shadingNode("file", asTexture=True, name=nom + "_file")
    cmds.setAttr(f + ".fileTextureName", chemin, type="string")
    _ok(cmds.setAttr, f + ".ignoreColorSpaceFileRules", 1)
    try:
        from jerem_toolbox.core import colorspace
        cs = colorspace.find("srgb" if couleur else "raw")
        if cs:
            cmds.setAttr(f + ".colorSpace", cs, type="string")
    except Exception:
        pass
    for a, b in (("outUV", "uvCoord"), ("outUvFilterSize", "uvFilterSize")):
        cmds.connectAttr("%s.%s" % (p2d, a), "%s.%s" % (f, b), force=True)
    return f


def _station_types(st, i, tex):
    """Un mur UV (plan vertical 3 x 2 m) dont le shader a un type : albédo, bump, normal map, displacement."""
    from jerem_grunge import maya_grunge as mg
    cmds = _cmds()
    nom = "ST_" + st["id"]
    dalle = cmds.polyPlane(name=nom + "_sol", width=DALLE + 100, height=DALLE, subdivisionsX=12, subdivisionsY=12)[0]
    mur = cmds.polyPlane(name=nom + "_mur", width=MUR[0], height=MUR[1], subdivisionsX=90, subdivisionsY=60,
                         axis=(0, 0, 1))[0]
    cmds.xform(mur, translation=(0, MUR[1] / 2.0, 0))
    sh_sol, sg_sol = _shader(nom + "_sol", (0.32, 0.31, 0.29), 0.7)
    sh = cmds.shadingNode("aiStandardSurface", asShader=True, name=nom + "_mur_SH")
    sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=nom + "_mur_SG")
    cmds.connectAttr(sh + ".outColor", sg + ".surfaceShader", force=True)
    p2d = cmds.shadingNode("place2dTexture", asUtility=True, name=nom + "_place2d")
    _ok(cmds.setAttr, p2d + ".repeatU", MUR[0] / TUILE)            # une répétition = TUILE cm, comme au mode mur
    _ok(cmds.setAttr, p2d + ".repeatV", MUR[1] / TUILE)
    cmds.connectAttr(_fichier_uv(nom + "_alb", tex["albedo"], True, p2d) + ".outColor", sh + ".baseColor",
                     force=True)
    cmds.setAttr(sh + ".specularRoughness", 0.78)
    types = st.get("types", ())
    if "bump" in types:
        b = cmds.shadingNode("bump2d", asUtility=True, name=nom + "_briques_bump")
        cmds.connectAttr(_fichier_uv(nom + "_haut", tex["hauteur"], False, p2d) + ".outColorR", b + ".bumpValue",
                         force=True)
        _ok(cmds.setAttr, b + ".bumpDepth", 0.6)
        cmds.connectAttr(b + ".outNormal", sh + ".normalCamera", force=True)
    if "normal" in types:
        f = _fichier_uv(nom + "_nrm", tex["normal"], False, p2d)
        if mg.type_dispo("aiNormalMap"):
            n = cmds.shadingNode("aiNormalMap", asUtility=True, name=nom + "_normalMap")
            cmds.connectAttr(f + ".outColor", n + ".input", force=True)
            cmds.connectAttr(n + ".outValue", sh + ".normalCamera", force=True)
        else:                                       # repli : bump2d en mode « tangent space normals »
            n = cmds.shadingNode("bump2d", asUtility=True, name=nom + "_normalMap")
            _ok(cmds.setAttr, n + ".bumpInterp", 1)
            cmds.connectAttr(f + ".outAlpha", n + ".bumpValue", force=True)
            cmds.connectAttr(n + ".outNormal", sh + ".normalCamera", force=True)
    if "displacement" in types:
        f = _fichier_uv(nom + "_disp", tex["hauteur"], False, p2d)
        d = cmds.shadingNode("displacementShader", asShader=True, name=nom + "_displacement")
        cmds.connectAttr(f + ".outColorR", d + ".displacement", force=True)   # PNG gris : pas d'alpha
        _ok(cmds.setAttr, d + ".scale", DISP_ECHELLE)
        cmds.connectAttr(d + ".displacement", sg + ".displacementShader", force=True)
        for forme in cmds.listRelatives(mur, shapes=True) or []:
            for a, v in (("aiSubdivType", 1), ("aiSubdivIterations", 2), ("aiDispZeroValue", 0.5),
                         ("aiDispHeight", 1.0)):
                _ok(cmds.setAttr, forme + "." + a, v)
    cmds.sets(dalle, edit=True, forceElement=sg_sol)
    cmds.sets(mur, edit=True, forceElement=sg)
    grp = cmds.group(dalle, mur, name=nom + "_grp")
    cmds.xform(grp, translation=(st["x"], 0, st["z"]))
    oeil = (st["x"] + 80.0, 110.0, st["z"] + 330.0)
    cam, _s = cmds.camera(name="cam_" + st["id"], focalLength=35)
    cmds.xform(cam, translation=oeil, rotation=regard(oeil, (st["x"], 95.0, st["z"])))
    return grp, [sh], cam


def _station_asset(st, i):
    """Un petit asset resté dehors (socle biseauté, colonne, boule, caisse penchée) : faces vers le ciel, côtés,
    dessous, recoins : tout ce que lisent les masques par la normale et l'occlusion."""
    cmds = _cmds()
    nom = "ST_" + st["id"]
    dalle = cmds.polyPlane(name=nom + "_sol", width=DALLE, height=DALLE, subdivisionsX=12, subdivisionsY=12)[0]
    socle = cmds.polyCube(name=nom + "_socle", width=120, height=30, depth=120, sx=6, sy=2, sz=6)[0]
    _ok(cmds.polyBevel3, socle, offset=2.0, segments=2)
    cmds.xform(socle, translation=(0, 15, 0))
    col = cmds.polyCylinder(name=nom + "_colonne", radius=22, height=90, sx=24, sy=6)[0]
    cmds.xform(col, translation=(0, 75, 0))
    boule = cmds.polySphere(name=nom + "_boule", radius=28, sx=24, sy=16)[0]
    cmds.xform(boule, translation=(0, 148, 0))
    caisse = cmds.polyCube(name=nom + "_caisse", width=45, height=45, depth=45, sx=4, sy=4, sz=4)[0]
    _ok(cmds.polyBevel3, caisse, offset=1.5, segments=2)
    cmds.xform(caisse, translation=(75, 21, 55), rotation=(8, 30, 12))
    sh_sol, sg_sol = _shader(nom + "_sol", (0.32, 0.31, 0.29), 0.7)
    sh, sg = _shader(nom + "_asset", TEINTES[(i + 1) % len(TEINTES)], 0.4)
    cmds.sets(dalle, edit=True, forceElement=sg_sol)
    for o in (socle, col, boule, caisse):
        cmds.sets(o, edit=True, forceElement=sg)
    grp = cmds.group(dalle, socle, col, boule, caisse, name=nom + "_grp")
    cmds.xform(grp, translation=(st["x"], 0, st["z"]))
    oeil = (st["x"] + 210.0, 170.0, st["z"] + 250.0)
    cam, _s = cmds.camera(name="cam_" + st["id"], focalLength=35)
    cmds.xform(cam, translation=oeil, rotation=regard(oeil, (st["x"], 60.0, st["z"])))
    return grp, [sh], cam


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
    tex = None
    if mode in ("mur", "shaders"):
        import os
        from jerem_toolbox.core import prefs
        tex = ecrire_textures(os.path.join(prefs.user_dir(), "grunge_demo"))
    for i, st in enumerate(stations):
        try:
            if st.get("genre") == "shaders":
                grp, shaders, cam = _station_types(st, i, tex)
            elif st.get("genre") == "intemperies":
                grp, shaders, cam = _station_asset(st, i)
            else:
                grp, shaders, cam = _station_mur(st, i, tex) if st.get("mur") else _station(st, i)
            cams.append(cam)
            for sh in shaders:
                for couche, v in st["couches"]:
                    if couche == "enduit" and tex and st.get("genre") == "shaders":
                        # mêmes UV que les briques (place2d de l'artiste retrouvé : projection auto)
                        v = dict(v, hauteur=tex["hauteur"], texture=tex["enduit"], projection="auto")
                    elif couche == "enduit" and tex:            # l'enduit lit la hauteur des briques, même tuile
                        v = dict(v, hauteur=tex["hauteur"], hauteur_taille=TUILE, texture=tex["enduit"])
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
