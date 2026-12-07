# -*- coding: utf-8 -*-
"""
Brume 3D (volumes Arnold + OSL) - une scène de démo : de la VRAIE brume en volume, éclairée par la scène.

Quand : pour voir ce qu'un volume Arnold et un bout d'OSL peuvent sortir (rayons de soleil entre des
colonnes, nappe basse qui roule, nuage qui tourbillonne), avant de le mettre dans un plan.
Comment : LANCER construit la scène dans une SCÈNE NEUVE (on te propose d'enregistrer la tienne avant).
Regarde par demo_cam, IPR Arnold. Sur le transform BRUME_basse / NUAGE_osl : quelques attributs en haut de
la Channel Box (densité, échelle, couverture, vent / torsion, décalage, direction) ; tout le reste est calculé
derrière. Lighting > Fog 3D > ANIMER LES FOGS les retrouve (vitesse au hasard, décalage).

Comment c'est fait (et pourquoi c'est rapide) :
  - Ce sont des boîtes (polyCube) rendues en VOLUME par Arnold (Step Size sur la shape) avec un
    aiStandardVolume : Arnold fait lui-même le raymarching, la lumière, les ombres, la diffusion vers
    l'avant (anisotropie : les rayons de soleil). Toutes les lumières de la scène l'éclairent.
  - BRUME_basse : densité = bruit 3D monde (aiNoise) x fondu en hauteur x fondu aux bords de la boîte
    (jamais de bord net). 100 % noeuds natifs : rien à compiler, sûr en rendu batch / ferme.
  - NUAGE_osl : la densité vient d'un petit shader OSL (code dans le noeud aiOslShader, il voyage avec la
    scène) : bruit fractal « tordu » (domain warping) dans une sphère molle, qui tourbillonne avec le temps.
    L'OSL ne fait QUE la forme ; la lumière reste celle d'Arnold. Si le noeud OSL ne compile pas (version
    de MtoA), la scène se rabat sur un bruit natif : elle rend toujours.

Optimisé : step size adapté à la taille, rebonds de volume coupés (GI Volume = 0), échantillons modérés.
Rendu : réglé pour la QUALITÉ (1920x1080, AA 6, pas de volume fins) : compter quelques minutes ;
pour des essais rapides, baisse Camera (AA) à 3 dans les Render Settings.
"""
from __future__ import print_function

import maya.cmds as cmds

TITRE = u"Brume 3D"
MARQUEUR = "jtbBrume3d"

OSL_CODE = u"""
// Brume 3D - densite d'un nuage qui tourbillonne (Jerem Toolbox, Labo). Domain warping + fBm dans une sphere.
shader jtb_nuage_osl(
    float Temps = 0,
    float Echelle = 1,
    float Torsion = 0.7,
    float Couverture = 0.42,
    float Douceur = 0.22,
    output float outValue = 0)
{
    point po = transform("object", P);                 // la boite unite : -0.5 .. 0.5
    float r = length(po) * 2.0;                        // 0 au centre, 1 sur la sphere inscrite
    float bord = 1.0 - smoothstep(0.45, 1.0, r);
    if (bord <= 0.0) {
        outValue = 0;
        return;
    }
    point q = po * (3.0 / max(Echelle, 0.01)) + vector(0, -0.12 * Temps, 0);
    float wx = noise("perlin", q + vector(0, 0, 0.15 * Temps));
    float wy = noise("perlin", q + vector(5.2, 1.3, 2.8));
    float wz = noise("perlin", q + vector(1.7, 9.2, 4.1 - 0.1 * Temps));
    q += vector(wx, wy, wz) * Torsion;
    float f = 0;
    float a = 0.5;
    float tot = 0;
    for (int i = 0; i < 5; i++) {
        float n = noise("uperlin", q);
        f += a * n;
        tot += a;
        q *= 2.03;
        a *= 0.5;
    }
    f /= tot;
    outValue = bord * smoothstep(Couverture, Couverture + Douceur, f);
}
"""


def _ok(fn, *a, **k):
    """Une commande qui ne doit jamais casser la démo : None si elle échoue (le détail est imprimé)."""
    try:
        return fn(*a, **k)
    except Exception as e:  # noqa
        print(u"[%s] ignoré : %s" % (TITRE, e))
        return None


def _set(plug, *v, **k):
    return _ok(cmds.setAttr, plug, *v, **k)


def _n(genre, nom, **attrs):
    n = cmds.shadingNode(genre, asUtility=True, name=nom)
    for a, v in attrs.items():
        if isinstance(v, (tuple, list)):
            _set("%s.%s" % (n, a), *v, type="float3")
        else:
            _set("%s.%s" % (n, a), v)
    return n


def _ctrl(t, nom, dv, mini=0.0, maxi=None):
    kw = dict(ln=nom, at="double", dv=dv, keyable=True, softMinValue=mini)
    if maxi is not None:
        kw["softMaxValue"] = maxi
    cmds.addAttr(t, **kw)
    return "%s.%s" % (t, nom)


def _volume_box(nom, taille, pos, step):
    t = cmds.polyCube(name=nom, width=taille[0], height=taille[1], depth=taille[2], ch=False)[0]
    cmds.xform(t, translation=pos)
    sh = cmds.listRelatives(t, shapes=True, fullPath=True)[0]
    cmds.addAttr(t, ln=MARQUEUR, at="bool", dv=True, hidden=True)      # Fog 3D > ANIMER LES FOGS la retrouve
    _set(sh + ".aiStepSize", step)                     # > 0 : Arnold rend la boîte en VOLUME
    _set(sh + ".castsShadows", 1)
    vol = cmds.shadingNode("aiStandardVolume", asShader=True, name=nom + "_VOL")
    sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=nom + "_SG")
    cmds.connectAttr(vol + ".outColor", sg + ".surfaceShader", force=True)
    _ok(cmds.connectAttr, vol + ".outColor", sg + ".volumeShader", force=True)
    cmds.sets(t, edit=True, forceElement=sg)
    return t, vol


def _fondu_bords(prefixe, largeur=0.12):
    """1 au coeur de la boîte, 0 sur ses faces (espace objet) : la boîte ne se voit jamais."""
    po = _n("aiStateVector", prefixe + "_Po")
    noms = cmds.attributeQuery("variable", node=po, listEnum=True)[0].split(":")
    cmds.setAttr(po + ".variable", noms.index("Po"))
    ab = _n("aiAbs", prefixe + "_abs")
    cmds.connectAttr(po + ".outValue", ab + ".input", force=True)
    d = _n("aiSubtract", prefixe + "_dist", input1=(0.5, 0.5, 0.5))
    cmds.connectAttr(ab + ".outColor", d + ".input2", force=True)
    rg = _n("aiRange", prefixe + "_bords", inputMin=0.0, inputMax=largeur, outputMin=0.0, outputMax=1.0,
            smoothstep=True)
    cmds.connectAttr(d + ".outColor", rg + ".input", force=True)
    xy = _n("aiMultiply", prefixe + "_bordsXY")
    cmds.connectAttr(rg + ".outColorR", xy + ".input1R", force=True)
    cmds.connectAttr(rg + ".outColorG", xy + ".input2R", force=True)
    xyz = _n("aiMultiply", prefixe + "_bordsXYZ")
    cmds.connectAttr(xy + ".outColorR", xyz + ".input1R", force=True)
    cmds.connectAttr(rg + ".outColorB", xyz + ".input2R", force=True)
    return xyz + ".outColorR", po


def brume_basse():
    """Nappe de brume basse, natifs seulement : bruit 3D x hauteur x bords."""
    t, vol = _volume_box("BRUME_basse", (3000, 500, 2800), (0, 250, 0), 10.0)
    dens = _ctrl(t, "densite", 0.004, 0.0, 0.03)            # par cm : 0.004 = une brume, pas un mur
    ech = _ctrl(t, "echelle", 1.0, 0.1, 5.0)
    couv = _ctrl(t, "couverture", 0.35, 0.0, 1.0)
    vent = _ctrl(t, "vent", 1.0, 0.0, 5.0)
    decal = _ctrl(t, "decalage", 0.0, 0.0, 10.0)            # secondes : deux brumes ne roulent pas en phase
    sens = _ctrl(t, "direction", 0.0, 0.0, 360.0)           # degrés, vu de dessus : 0 = le vent d'origine
    bords, po = _fondu_bords("BRUME_basse")
    nz = _n("aiNoise", "BRUME_basse_bruit", octaves=5, distortion=0.6, lacunarity=2.1, coordSpace=0)
    cmds.expression(name="BRUME_basse_echelle", alwaysEvaluate=True, string=(
        "float $s = 0.004 / max(%s, 0.01);\n%s.scaleX = $s;\n%s.scaleY = $s;\n%s.scaleZ = $s;" % (ech, nz, nz, nz)))
    cmds.expression(name="BRUME_basse_vent", alwaysEvaluate=True, string=(
        "float $t = time * %s + %s;\nfloat $a = deg_to_rad(%s);\n%s.time = $t * 0.08;\n"
        "%s.offsetX = -$t * 0.12 * cos($a);\n%s.offsetZ = $t * 0.12 * sin($a);" % (vent, decal, sens, nz, nz, nz)))
    cv = _n("aiRange", "BRUME_basse_couv", outputMin=0.0, outputMax=1.0, smoothstep=True)
    cmds.connectAttr(nz + ".outColor", cv + ".input", force=True)
    cmds.connectAttr(couv, cv + ".inputMin", force=True)
    cmds.expression(name="BRUME_basse_couvMax", alwaysEvaluate=True,
                    string="%s.inputMax = %s + 0.35;" % (cv, couv))
    # hauteur : 1 en bas, 0 en haut (Po.y de -0.5 à 0.5), au carré (une nappe qui colle au sol)
    h = _n("aiSubtract", "BRUME_basse_haut", input1=(0.5, 0.5, 0.5))
    cmds.connectAttr(po + ".outValue", h + ".input2", force=True)
    h2 = _n("aiMultiply", "BRUME_basse_haut2")
    cmds.connectAttr(h + ".outColorG", h2 + ".input1R", force=True)
    cmds.connectAttr(h + ".outColorG", h2 + ".input2R", force=True)
    m1 = _n("aiMultiply", "BRUME_basse_m1")
    cmds.connectAttr(cv + ".outColorR", m1 + ".input1R", force=True)
    cmds.connectAttr(h2 + ".outColorR", m1 + ".input2R", force=True)
    m2 = _n("aiMultiply", "BRUME_basse_m2")
    cmds.connectAttr(m1 + ".outColorR", m2 + ".input1R", force=True)
    cmds.connectAttr(bords, m2 + ".input2R", force=True)
    m3 = _n("aiMultiply", "BRUME_basse_densite")
    cmds.connectAttr(m2 + ".outColorR", m3 + ".input1R", force=True)
    cmds.connectAttr(dens, m3 + ".input2R", force=True)
    cmds.connectAttr(m3 + ".outColorR", vol + ".density", force=True)
    _set(vol + ".scatter", 1.0)
    _set(vol + ".scatterColor", 0.85, 0.88, 0.95, type="float3")
    _set(vol + ".scatterAnisotropy", 0.55)            # diffusion vers l'avant : les rayons de soleil
    return t


def _plug(node, noms):
    for a in noms:
        if _ok(cmds.attributeQuery, a, node=node, exists=True):
            return "%s.%s" % (node, a)
    return None


def nuage_osl():
    """Un nuage qui tourbillonne : densité calculée en OSL, lumière d'Arnold. Repli natif si l'OSL ne compile pas."""
    t, vol = _volume_box("NUAGE_osl", (700, 700, 700), (750, 480, 250), 4.0)
    dens = _ctrl(t, "densite", 0.008, 0.0, 0.05)
    ech = _ctrl(t, "echelle", 1.0, 0.2, 4.0)
    tors = _ctrl(t, "torsion", 0.7, 0.0, 2.0)
    couv = _ctrl(t, "couverture", 0.42, 0.0, 1.0)
    vit = _ctrl(t, "vitesse", 1.0, 0.0, 5.0)
    decal = _ctrl(t, "decalage", 0.0, 0.0, 10.0)
    osl = cmds.shadingNode("aiOslShader", asUtility=True, name="NUAGE_osl_densite")
    _set(osl + ".code", OSL_CODE, type="string")
    _ok(cmds.dgdirty, osl)
    sortie = _plug(osl, ("outValue", "param_outValue", "outColorR", "outValueX"))
    entree = dict((k, _plug(osl, ("param_" + k, k))) for k in ("Temps", "Echelle", "Torsion", "Couverture"))
    m = _n("aiMultiply", "NUAGE_osl_m")
    if sortie and all(entree.values()):
        cmds.expression(name="NUAGE_osl_temps", alwaysEvaluate=True,
                        string="%s = time * %s + %s;" % (entree["Temps"], vit, decal))
        for k, src in (("Echelle", ech), ("Torsion", tors), ("Couverture", couv)):
            cmds.connectAttr(src, entree[k], force=True)
        cmds.connectAttr(sortie, m + ".input1R", force=True)
        mode = u"OSL"
    else:                                              # MtoA n'a pas compilé : bruit natif dans une sphère molle
        nz = _n("aiNoise", "NUAGE_osl_repli", octaves=5, distortion=1.2, coordSpace=1, scale=(3.0, 3.0, 3.0))
        cmds.expression(name="NUAGE_osl_repliTemps", alwaysEvaluate=True,
                        string="%s.time = (time * %s + %s) * 0.15;" % (nz, vit, decal))
        bords, _po = _fondu_bords("NUAGE_osl", 0.25)
        cv = _n("aiRange", "NUAGE_osl_couv", outputMin=0.0, outputMax=1.0, smoothstep=True, inputMax=0.8)
        cmds.connectAttr(nz + ".outColor", cv + ".input", force=True)
        cmds.connectAttr(couv, cv + ".inputMin", force=True)
        mb = _n("aiMultiply", "NUAGE_osl_mb")
        cmds.connectAttr(cv + ".outColorR", mb + ".input1R", force=True)
        cmds.connectAttr(bords, mb + ".input2R", force=True)
        cmds.connectAttr(mb + ".outColorR", m + ".input1R", force=True)
        mode = u"repli natif (Attribute Editor du noeud NUAGE_osl_densite > Compile, puis relance la démo)"
    cmds.connectAttr(dens, m + ".input2R", force=True)
    cmds.connectAttr(m + ".outColorR", vol + ".density", force=True)
    _set(vol + ".scatter", 1.0)
    _set(vol + ".scatterColor", 1.0, 0.96, 0.92, type="float3")
    _set(vol + ".scatterAnisotropy", 0.35)
    return t, mode


def decor():
    sol = cmds.polyPlane(name="sol_geo", width=6000, height=6000, sx=1, sy=1, ch=False)[0]
    m = cmds.shadingNode("aiStandardSurface", asShader=True, name="sol_SH")
    _set(m + ".baseColor", 0.12, 0.12, 0.11, type="double3")
    _set(m + ".specularRoughness", 0.8)
    sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name="sol_SG")
    cmds.connectAttr(m + ".outColor", sg + ".surfaceShader")
    cmds.sets(sol, edit=True, forceElement=sg)
    pierre = cmds.shadingNode("aiStandardSurface", asShader=True, name="pierre_SH")
    _set(pierre + ".baseColor", 0.35, 0.33, 0.3, type="double3")
    _set(pierre + ".specularRoughness", 0.7)
    sgp = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name="pierre_SG")
    cmds.connectAttr(pierre + ".outColor", sgp + ".surfaceShader")
    cols = []
    for i in range(7):                                 # une colonnade : le soleil passe entre les colonnes
        c = cmds.polyCylinder(name="colonne_%02d" % (i + 1), radius=45, height=900, sx=16, ch=False)[0]
        cmds.xform(c, translation=(-900 + i * 300, 450, -300))
        cmds.sets(c, edit=True, forceElement=sgp)
        cols.append(c)
    for i, c in enumerate(list(cols)):                 # bases et chapiteaux : la silhouette lit « temple »
        x = -900 + i * 300
        for nom, y, rr, hh in (("base", 25, 70, 50), ("chapiteau", 875, 65, 50)):
            b = cmds.polyCylinder(name="%s_%02d" % (nom, i + 1), radius=rr, height=hh, sx=16, ch=False)[0]
            cmds.xform(b, translation=(x, y, -300))
            cmds.sets(b, edit=True, forceElement=sgp)
            cols.append(b)
    for k, (w, d, y) in enumerate(((2500, 500, 0), (2350, 420, 30))):    # deux marches
        m = cmds.polyCube(name="marche_%d" % (k + 1), width=w, height=30, depth=d, ch=False)[0]
        cmds.xform(m, translation=(0, y + 15, -300))
        cmds.sets(m, edit=True, forceElement=sgp)
        cols.append(m)
    toit = cmds.polyCube(name="linteau_geo", width=2100, height=60, depth=160, ch=False)[0]
    cmds.xform(toit, translation=(0, 930, -300))
    cmds.sets(toit, edit=True, forceElement=sgp)
    cmds.group([sol, toit] + cols, name="DECOR")


def lumieres_camera():
    ciel = cmds.shadingNode("aiSkyDomeLight", asLight=True, name="ciel_lgt")
    cs = (cmds.listRelatives(ciel, shapes=True, fullPath=True) or [ciel])[0]
    _set(cs + ".intensity", 0.35)
    _set(cs + ".color", 0.55, 0.65, 0.85, type="double3")
    sun = cmds.directionalLight(name="soleil_lgtShape", intensity=4.0, rgb=(1.0, 0.82, 0.6))
    st = (cmds.listRelatives(sun, parent=True) or [sun])[0]
    cmds.xform(st, rotation=(-18, 180, 0))              # bas, DERRIÈRE la colonnade : contre-jour
    _set(sun + ".aiAngle", 1.0)
    _set(sun + ".aiVolume", 1.0)
    cam, cs = cmds.camera(name="demo_cam", focalLength=28)
    cmds.xform(cam, translation=(250, 170, 1900), rotation=(3, 4, 0))   # HORS des volumes
    _set(cs + ".farClipPlane", 100000)
    for c in cmds.ls(type="camera") or []:
        _set(c + ".renderable", c == cs)
    _ok(cmds.lookThru, cam)
    return cam


def reglages_rendu():
    try:
        import mtoa.core
        mtoa.core.createOptions()
    except Exception:
        pass
    _set("defaultRenderGlobals.currentRenderer", "arnold", type="string")
    _set("defaultResolution.width", 1920)
    _set("defaultResolution.height", 1080)
    _set("defaultResolution.deviceAspectRatio", 1920 / 1080.0)
    o = "defaultArnoldRenderOptions."
    # qualité démo : on montre ce que ça donne (baisse AASamples à 3 pour les essais)
    for attr, v in (("AASamples", 6), ("GIDiffuseSamples", 3), ("GISpecularSamples", 3), ("GIVolumeSamples", 3),
                    ("GIVolumeDepth", 0), ("autoTransparencyDepth", 10)):
        _set(o + attr, v)
    cmds.playbackOptions(minTime=1, maxTime=120)


def scene_neuve():
    """Propose d'enregistrer la scène en cours ; False = l'artiste annule."""
    try:
        if cmds.file(query=True, modified=True):
            r = cmds.confirmDialog(title=TITRE, message=u"La démo se construit dans une scène neuve.\n"
                                   u"Enregistrer ta scène avant ?", button=[u"Enregistrer", u"Ne pas enregistrer",
                                                                            u"Annuler"],
                                   defaultButton=u"Enregistrer", cancelButton=u"Annuler", dismissString=u"Annuler")
            if r == u"Annuler":
                return False
            if r == u"Enregistrer":
                cmds.file(save=True)
    except Exception as e:  # noqa : scène jamais enregistrée -> on n'écrase rien
        cmds.warning(u"[%s] Enregistre ta scène toi-même d'abord (%s)." % (TITRE, e))
        return False
    cmds.file(new=True, force=True)
    return True


def construire():
    if not scene_neuve():
        print(u"[%s] Annulé : ta scène n'a pas bougé." % TITRE)
        return None
    if not _ok(cmds.pluginInfo, "mtoa", q=True, loaded=True):
        if _ok(cmds.loadPlugin, "mtoa") is None:
            cmds.warning(u"[%s] Arnold (mtoa) introuvable : la démo en a besoin." % TITRE)
            return None
    cmds.currentUnit(linear="cm")
    decor()
    brume_basse()
    _t, mode = nuage_osl()
    lumieres_camera()
    reglages_rendu()
    cmds.select(clear=True)
    print(u"[%s] Scène prête : regarde par demo_cam, lance l'IPR Arnold. Nuage : %s." % (TITRE, mode))
    return mode


if __name__ == "__main__":
    construire()
