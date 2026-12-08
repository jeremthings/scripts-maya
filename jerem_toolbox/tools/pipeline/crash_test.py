# -*- coding: utf-8 -*-
"""
Crash Test - fabrique une scene NEUVE remplie de problemes connus, pour eprouver
la toolbox en quelques minutes (scenarios : docs/TESTS.md, checklist "Test de la toolbox").

Groupes crees (un par famille de tests) :
    TEST_SceneDoctor   pasted__, FBXASC, doublons, shapes mal nommees, historique,
                       groupes vides, scale negatif, objet cache, UV set vide, sans UV,
                       sans shader, namespace vide, layer vide, script node suspect (inoffensif)
    TEST_Renamer       noms sales a nettoyer / numeroter
    TEST_SetDress      terrain bossele + props qui flottent, copies a instancier
    TEST_UV            bande aux UV courbes (arc), a redresser
    TEST_Modeling      cylindre a capuchons n-gons, forme en L, sphere trouee (Grid Fill)
    TEST_Shading       shaders + textures introuvables + colorspace suspect, batiment pour la pluie,
                       Tangled_Box (assignation emmelee), HDRI_Orphan_SG + Orphan_Target (SG hors
                       renderPartition : « cannot make assignment to 'X_SG' shader »)
    TEST_Lighting      deux area lights
"""
from __future__ import print_function

import math
import random

import maya.cmds as cmds

from jerem_toolbox.core.maya_utils import info, set_outliner_color

TOOL = "Crash Test"


def _grp(name, color):
    g = cmds.group(empty=True, name=name, world=True)
    set_outliner_color(g, color)
    return g


def _shader(name, color=(0.5, 0.5, 0.5)):
    t = "aiStandardSurface" if cmds.pluginInfo("mtoa", query=True, loaded=True) else "lambert"
    m = cmds.shadingNode(t, asShader=True, name=name)
    cmds.setAttr(m + (".baseColor" if t == "aiStandardSurface" else ".color"), *color, type="double3")
    sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=name + "SG")
    cmds.connectAttr(m + ".outColor", sg + ".surfaceShader", force=True)
    return m, sg


def _assign(objs, sg):
    cmds.sets(objs, edit=True, forceElement=sg)


def build(new_scene=True):
    if new_scene:
        if cmds.file(query=True, modified=True):
            r = cmds.confirmDialog(title=TOOL, message=u"La scène actuelle a des modifications.\n"
                                   u"La sauvegarder avant de créer la scène de test ?",
                                   button=[u"Sauver", u"Ne pas sauver", u"Annuler"],
                                   defaultButton=u"Sauver", cancelButton=u"Annuler",
                                   dismissString=u"Annuler")
            if r == u"Annuler":
                return None
            if r == u"Sauver":
                if cmds.file(query=True, sceneName=True):
                    cmds.file(save=True)
                else:
                    cmds.SaveSceneAs()
                if cmds.file(query=True, modified=True):
                    # « Enregistrer sous » annulé ou raté : surtout ne pas jeter la scène
                    cmds.warning(u"[Crash Test] Scène pas enregistrée : rien n'est fait.")
                    return None
        cmds.file(new=True, force=True)
    for p in ("mtoa", "Unfold3D"):
        try:
            cmds.loadPlugin(p, quiet=True)
        except RuntimeError:
            pass
    rng = random.Random(7)
    wood, wood_sg = _shader("Wood_MAT", (0.45, 0.3, 0.18))
    metal, metal_sg = _shader("Metal_MAT", (0.6, 0.6, 0.62))
    red, red_sg = _shader("RedPaint_MAT", (0.7, 0.1, 0.1))

    # ------------------------------------------------------------- Scene Doctor
    sd = _grp("TEST_SceneDoctor", (1.0, 0.45, 0.45))
    a = cmds.polyCylinder(name="pasted__Barrel1")[0]
    b = cmds.polyCylinder(name="pasted__Barrel2")[0]
    c = cmds.polyCube(name="Wall_07FBXASC04508")[0]
    hist = cmds.polyCube(name="Bevelled_Box")[0]
    cmds.polyBevel3(hist + ".e[0:3]", offset=0.1)            # historique
    neg = cmds.polyCube(name="Mirrored_Box")[0]
    cmds.setAttr(neg + ".scaleX", -1)                         # scale negatif
    hidden = cmds.polySphere(name="Hidden_Ball")[0]
    cmds.setAttr(hidden + ".visibility", 0)                   # objet cache
    no_uv = cmds.polyCube(name="NoUV_Box")[0]
    cmds.polyMapDel(no_uv + ".f[*]")                          # sans UV
    cmds.delete(no_uv, constructionHistory=True)
    extra_uv = cmds.polyCube(name="ExtraUVSet_Box")[0]
    cmds.polyUVSet(extra_uv, create=True, uvSet="map_empty")  # UV set vide
    bad_shape = cmds.polyCube(name="BadShape_Box")[0]
    cmds.rename(cmds.listRelatives(bad_shape, shapes=True)[0], "polySurfaceShape99")
    sub1 = cmds.group(empty=True, name="Crate_A_grp", parent=sd)
    sub2 = cmds.group(empty=True, name="Crate_B_grp", parent=sd)
    d1 = cmds.polyCube(name="Crate")[0]
    d2 = cmds.polyCube(name="Crate")[0]                       # doublon de nom
    cmds.parent(d1, sub1)
    cmds.parent(d2, sub2)
    no_shader = cmds.polyCone(name="NoShader_Cone")[0]        # reste sur lambert1
    cmds.group(empty=True, name="group1", parent=sd)          # groupe vide
    cmds.group(empty=True, name="empty_grp", parent=sd)
    objs = [a, b, c, hist, neg, hidden, no_uv, extra_uv, bad_shape, no_shader]
    cmds.parent(objs, sd)
    for i, o in enumerate(cmds.listRelatives(sd, allDescendents=True, type="transform", fullPath=True) or []):
        if cmds.listRelatives(o, shapes=True):
            cmds.move(i * 2.5, 0.5, 0, o, absolute=True)
    _assign([x for x in cmds.listRelatives(sd, allDescendents=True, type="mesh", fullPath=True) or []
             if "NoShader" not in x], wood_sg)
    if not cmds.namespace(exists="OLD_IMPORT"):
        cmds.namespace(add="OLD_IMPORT")                      # namespace vide
    cmds.createDisplayLayer(name="unused_layer", empty=True)  # layer vide
    sn = cmds.scriptNode(name="breed_gene_TEST", scriptType=0, sourceType="python",
                         beforeScript="# TEST INOFFENSIF : nom de virus connu pour le Scene Doctor")
    cmds.setAttr(sn + ".scriptType", 0)

    # ------------------------------------------------------------- Renamer
    rn = _grp("TEST_Renamer", (0.45, 0.75, 1.0))
    for i, n in enumerate(("pCube1", "pCube2", "rock12", "my rock-03", "pasted__lamp", "polySurface7")):
        o = cmds.polyCube(name=n.replace(" ", "_").replace("-", "_"))[0]
        cmds.move(i * 2, 0.5, 6, o)
        cmds.parent(o, rn)
    _assign(cmds.listRelatives(rn, allDescendents=True, type="mesh", fullPath=True), metal_sg)

    # ------------------------------------------------------------- Set dress
    sdr = _grp("TEST_SetDress", (0.9, 0.65, 0.3))
    terrain = cmds.polyPlane(name="Terrain", width=20, height=20, subdivisionsX=30, subdivisionsY=30)[0]
    cmds.delete(terrain, constructionHistory=True)
    for vi in range(cmds.polyEvaluate(terrain, vertex=True)):
        p = cmds.pointPosition("%s.vtx[%d]" % (terrain, vi), world=True)
        y = math.sin(p[0] * 0.5) * 0.6 + math.cos(p[2] * 0.4) * 0.5 + rng.uniform(-0.1, 0.1)
        cmds.move(p[0], y, p[2], "%s.vtx[%d]" % (terrain, vi), absolute=True)
    cmds.move(0, 0, 14, terrain, relative=True)
    cmds.parent(terrain, sdr)
    for i in range(4):
        prop = cmds.polyCube(name="Prop_Floating_%02d" % (i + 1), width=0.8, height=1.2, depth=0.8)[0]
        cmds.move(-6 + i * 4, 4 + i, 14 + rng.uniform(-3, 3), prop)
        cmds.rotate(0, rng.uniform(0, 90), 0, prop)
        cmds.parent(prop, sdr)
    for i in range(3):
        cp = cmds.polyCube(name="Crate_copy_%02d" % (i + 1))[0]
        cmds.move(-6 + i * 2.5, 0.5, 22, cp)
        cmds.parent(cp, sdr)
    odd = cmds.polyCube(name="Crate_copy_DIFFERENT_SHADER")[0]
    cmds.move(2, 0.5, 22, odd)
    cmds.parent(odd, sdr)
    _assign(cmds.listRelatives(sdr, allDescendents=True, type="mesh", fullPath=True), wood_sg)
    _assign([odd], red_sg)

    # ------------------------------------------------------------- UV
    uvg = _grp("TEST_UV", (0.55, 0.9, 0.5))
    strip = cmds.polyPlane(name="UV_CurvedStrip", width=10, height=1, subdivisionsX=20, subdivisionsY=2)[0]
    cmds.delete(strip, constructionHistory=True)
    nu = cmds.polyEvaluate(strip, uvcoord=True)
    us = [cmds.polyEditUV("%s.map[%d]" % (strip, i), query=True) for i in range(nu)]
    for i, (u, v) in enumerate(us):
        ang = math.pi * (0.15 + 0.7 * u)
        rad = 0.25 + 0.2 * v
        cmds.polyEditUV("%s.map[%d]" % (strip, i), uValue=0.5 - math.cos(ang) * rad,
                        vValue=0.15 + math.sin(ang) * rad, relative=False)
    cmds.move(0, 0.5, -6, strip)
    cmds.parent(strip, uvg)
    _assign([strip], metal_sg)

    # ------------------------------------------------------------- Modeling
    mg = _grp("TEST_Modeling", (0.6, 0.76, 0.47))
    cap = cmds.polyCylinder(name="NGon_Cylinder", subdivisionsAxis=16, subdivisionsCaps=0)[0]
    cmds.move(-4, 1, -10, cap)                                # 2 capuchons de 16 cotes
    lshape = cmds.polyCube(name="NGon_LShape", width=2, height=0.4, depth=2)[0]
    cmds.polyExtrudeFacet(lshape + ".f[4]", localTranslateZ=1.5)
    cmds.polyMergeVertex(lshape, distance=0.001)
    cmds.move(0, 0.2, -10, lshape)
    holed = cmds.polySphere(name="Hole_Sphere", subdivisionsAxis=16, subdivisionsHeight=12)[0]
    cmds.delete(["%s.f[%d]" % (holed, i) for i in range(160, 176)])   # un trou rond en haut
    cmds.move(4, 1, -10, holed)
    pipe = cmds.polyPipe(name="Hole_Pipe", subdivisionsAxis=12)[0]
    cmds.move(8, 1, -10, pipe)
    for o in (cap, lshape, holed, pipe):
        cmds.delete(o, constructionHistory=True)
        cmds.parent(o, mg)
    _assign(cmds.listRelatives(mg, allDescendents=True, type="mesh", fullPath=True), metal_sg)

    # ------------------------------------------------------------- Shading
    shg = _grp("TEST_Shading", (0.78, 0.47, 0.87))
    building = cmds.polyCube(name="Building_A", width=4, height=10, depth=4)[0]
    cmds.move(-10, 5, 0, building)
    cmds.parent(building, shg)
    tex_mat, tex_sg = _shader("Facade_MAT", (0.6, 0.55, 0.5))
    for kind, attr, cs in (("BaseColor", "baseColor" if cmds.nodeType(tex_mat) == "aiStandardSurface"
                            else "color", "sRGB"), ("Roughness", None, "sRGB")):
        f = cmds.shadingNode("file", asTexture=True, isColorManaged=True, name="Facade_%s_file" % kind)
        cmds.setAttr(f + ".fileTextureName", "/missing/textures/Facade_%s.png" % kind, type="string")
        try:
            cmds.setAttr(f + ".colorSpace", cs, type="string")   # Roughness en sRGB = suspect
        except RuntimeError:
            pass
        if attr:
            cmds.connectAttr(f + ".outColor", tex_mat + "." + attr, force=True)
        elif cmds.nodeType(tex_mat) == "aiStandardSurface":
            cmds.connectAttr(f + ".outColorR", tex_mat + ".specularRoughness", force=True)
    _assign([building], tex_sg)
    # mesh « emmêlé » : par face ET en entier (reproduit « Connection not made ») -> Assign+ / Scene Doctor
    tangled = cmds.polyCube(name="Tangled_Box")[0]
    cmds.move(-14, 0.5, 0, tangled)
    cmds.parent(tangled, shg)
    tshape = cmds.listRelatives(tangled, shapes=True, fullPath=True)[0]
    cmds.sets(["%s.f[0:2]" % tshape], edit=True, forceElement=red_sg)
    cmds.sets(["%s.f[3:5]" % tshape], edit=True, forceElement=metal_sg)
    try:
        cmds.connectAttr(tshape + ".instObjGroups[0]", wood_sg + ".dagSetMembers", nextAvailable=True)
    except RuntimeError:
        pass
    # SG « orphelin » : hors renderPartition (reproduit « cannot make assignment to 'X_SG' shader »)
    orphan, orphan_sg = _shader("HDRI_Orphan_SH", (0.2, 0.5, 0.9))
    for plug in cmds.listConnections(orphan_sg + ".partition", plugs=True, source=False) or []:
        cmds.disconnectAttr(orphan_sg + ".partition", plug)
    victim = cmds.polySphere(name="Orphan_Target")[0]
    cmds.move(-18, 1, 0, victim)
    cmds.parent(victim, shg)

    # ------------------------------------------------------------- Lighting
    lg = _grp("TEST_Lighting", (1.0, 0.85, 0.0))
    if cmds.pluginInfo("mtoa", query=True, loaded=True):
        for i in range(2):
            l = cmds.shadingNode("aiAreaLight", asLight=True, name="Key_%02d_lgt" % (i + 1))
            cmds.move(-4 + i * 8, 6, 4, l)
            cmds.parent(l, lg)

    cmds.select(clear=True)
    cmds.viewFit(allObjects=True)
    info(u"Scène de test prête : suis docs/TESTS.md ou la checklist 'Test de la toolbox'.", TOOL)
    return True


def show():
    from jerem_toolbox.core.maya_utils import confirm
    if confirm(TOOL, u"Créer une scène de test NEUVE, pleine de problèmes volontaires ?\n\n"
                     u"(La scène actuelle sera fermée ; tu pourras la sauver avant.)",
               ok=u"Créer la scène de test"):
        return build(True)
    return None
