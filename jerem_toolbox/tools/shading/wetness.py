# -*- coding: utf-8 -*-
"""
Wetness - pluie, taches d'humidite et COULURES, en noeuds natifs Arnold / Maya,
appliquees automatiquement aux shaders d'un asset. Reversible.

Sur chaque aiStandardSurface (ou standardSurface) de la selection :
    baseColor         -> assombrie la ou c'est mouille
    specularRoughness -> descend vers une roughness d'eau
    coat              -> fine couche d'eau (IOR 1.33)
Le tout pilote par UN masque partage par toute la scene (noeuds JTB_Wet_*).

LE MASQUE (apercu hors Maya : dev/preview_wetness.py -> docs/img/wetness_masks.png)

  1. TACHES (look "marbre")   aiNoise monde, 6 octaves + distorsion -> aiRange
  2. FLAQUES                  taches x (normale tournee vers le ciel)
  3. HUMIDITE DES MURS        taches x humidite de base
  4. COULURES                 depuis le HAUT de chaque objet/asset :
        distance au sommet   = (jtbTop - P.y) / (jtbHeight x longueur x variation par colonne)
        fondu                = aiRange(distance) 1 -> 0
        stries               = aiNoise etire en vertical (ou TA texture de coulures en aiTriplanar)
        coulures             = fondu x stries, + bande saturee sous le sommet, x grain
     jtbTop / jtbHeight sont des attributs mtoa_constant_* poses sur les shapes par
     l'outil, lus par aiUserDataFloat : chaque objet a ses propres coulures.
     Repere au choix (v0.13) : MONDE (P, motif continu, defaut) ou OBJET (v0.13.2 : P - ancre de
     l'asset : un motif par objet, mais taille et sens haut -> bas du monde). Taches, stries,
     coulures et calques suivent TOUS le meme repere.
     Recalcul automatique a chaque Mouiller / apercu / changement de repere.
  4b. FLAQUES PLATES          le relief (normal / bump) est attenue dans les flaques
  5. FINAL = intensite x ecran(murs + flaques, coulures)

[Secher] remet chaque shader exactement comme avant (branchements memorises).
"""
from __future__ import print_function

import json

import maya.cmds as cmds

from jerem_toolbox.core.maya_utils import (ensure_arnold, info, keep_selection, mesh_shapes, short_name,
                                           undo_chunk, warn)

TOOL = "Wetness"
SHADER_TYPES = ("aiStandardSurface", "standardSurface")
TAG = "jtbWet"            # attribut string pose sur chaque noeud cree (role)
ORIG = "jtbWetOrig"       # JSON des branchements d'origine, sur le shader
PREVIEW_ORIG = "jtbWetPreviewOrig"   # sur le SG pendant l'apercu du masque
PREFIX = "JTB_Wet_"
TOP_ATTR = "mtoa_constant_jtbTop"
HEIGHT_ATTR = "mtoa_constant_jtbHeight"
NO_LEAK_TOP = 1.0e9       # valeur par defaut : objet sans coulures

# Echelle du monde : les bruits sont regles pour 1 unite = 1 cm (standard Maya).
# Geometrie importee a 1 unite = 1 m (Blender, Houdini, Unreal...) : 0.01.
SCALE_PRESETS = [
    (u"Standard : 1 unité = 1 cm", 1.0),
    (u"Importée en mètres : 1 unité = 1 m", 0.01),
    (u"Importée en décimètres : 1 unité = 10 cm", 0.1),
    (u"Importée en millimètres : 1 unité = 1 mm", 10.0),
]
SCALE_ATTR = "jtbWorldScale"
SPACE_ATTR = "jtbSpace"        # sur JTB_Wet_amount : repère de la pluie (v0.13)
SPACES = [("world", u"Monde : la pluie tombe du ciel (conseillé)"),
          ("object", u"Objet : suit chaque bâtiment (motif, orientation) ; haut et taille du monde")]
DEFAULT_SPACE = "world"
# Conversion unite de travail Maya -> cm (unite interne, celle que voit Arnold)
UNIT_TO_CM = {"mm": 0.1, "cm": 1.0, "m": 100.0, "km": 100000.0,
              "in": 2.54, "ft": 30.48, "yd": 91.44, "mi": 160934.4}

DEFAULTS = {
    # general
    "amount": 1.0,        # intensite globale (le "bouton pluie")
    "world_scale": 1.0,   # voir SCALE_PRESETS
    # taches
    "base": 0.35,         # humidite des murs (dans les taches)
    "coverage": 0.5,      # part de surface couverte par les taches
    "softness": 0.6,      # douceur des taches (0 net, 1 tres doux)
    "size": 1.0,          # taille des taches (x 100 unites)
    "turbulence": 0.9,    # distorsion du bruit (look marbre)
    "stretch_x": 1.0,     # etirement des taches en X (monde)
    "stretch_y": 1.0,     # etirement des taches en Y (vertical : coulees sur les murs)
    "puddle_stretch_x": 1.0,   # etirement des flaques en X
    "puddle_stretch_y": 1.0,   # etirement des flaques en Y de la map (= profondeur Z au sol)
    "puddle_coverage": 0.5,    # part du sol couverte par les flaques
    "puddle_softness": 0.6,    # falloff du bord des flaques (0 net, 1 tres doux)
    # flaques
    "ground_min": 0.35,   # pente a partir de laquelle on parle de "sol"
    # coulures
    "leak_amount": 1.0,
    "leak_length": 0.6,   # longueur max, en fraction de la hauteur de l'objet
    "leak_density": 0.5,  # nombre de stries
    "leak_width": 0.5,    # largeur des stries
    "leak_band": 0.06,    # bande saturee sous le sommet
    "leak_grain": 0.45,   # bords ronges
    "leak_tex_scale": 1.0,
    # materiau mouille
    "darken": 0.55,       # multiplicateur de couleur la ou c'est mouille
    "wet_rough": 0.06,    # roughness de l'eau
    "coat": 1.0,          # poids max du coat
    # relief des flaques (v0.36.7) : par shader, à cocher, jamais par défaut (assets sans bump au rendu)
    "puddle_bump": 0.3,   # force du relief là où il est coché
    "puddle_bump_on": False,
}

# Presets fournis (l'artiste peut en sauver d'autres : Documents/maya/jerem_toolbox/presets/wetness.json)
PRESETS = {
    u"Bruine": dict(DEFAULTS, amount=0.6, base=0.2, coverage=0.35, softness=0.8, leak_amount=0.4,
                    leak_length=0.3, darken=0.75, coat=0.5),
    u"Averse": dict(DEFAULTS, amount=1.0, base=0.55, coverage=0.75, softness=0.5, leak_amount=1.0,
                    leak_length=0.85, leak_density=0.7, darken=0.45, wet_rough=0.03, coat=1.0),
    u"Pied de mur mouillé (calques)": dict(DEFAULTS, amount=0.8, base=0.2, coverage=0.4, layers=[
        {"name": u"Remontée en pied de mur", "type": "height", "mode": "add", "opacity": 0.9,
         "low": 0.0, "high": 60.0, "invert": True},
        {"name": u"Casse le bord", "type": "noise", "mode": "multiply", "opacity": 0.6,
         "scale": 0.3, "octaves": 5, "distortion": 1.0, "low": 0.3, "high": 0.7}]),
    u"Après la pluie": dict(DEFAULTS, amount=0.8, base=0.25, coverage=0.45, softness=0.7,
                            ground_min=0.3, leak_amount=0.7, leak_length=0.5, darken=0.6,
                            wet_rough=0.12, coat=0.7),
    # v0.36.7 : météos réalistes en plus. Repères : un matériau poreux mouillé fonce de 30 à 50 % (darken 0.5-0.7),
    # un film d'eau est très lisse (roughness 0.02-0.08), les flaques ne viennent qu'avec une vraie pluie.
    u"Rosée du matin": dict(DEFAULTS, amount=0.35, base=0.15, coverage=0.65, softness=0.9, size=0.6,
                            puddle_coverage=0.0, leak_amount=0.0, darken=0.85, wet_rough=0.2, coat=0.25),
    u"Pluie fine": dict(DEFAULTS, amount=0.75, base=0.4, coverage=0.6, softness=0.6, puddle_coverage=0.3,
                        puddle_softness=0.6, leak_amount=0.6, leak_length=0.45, leak_density=0.55,
                        darken=0.62, wet_rough=0.07, coat=0.8),
    u"Orage": dict(DEFAULTS, amount=1.0, base=0.75, coverage=0.9, softness=0.4, turbulence=1.2,
                   puddle_coverage=0.7, puddle_softness=0.35, leak_amount=1.0, leak_length=1.1,
                   leak_density=0.85, leak_width=0.8, leak_band=0.1, darken=0.4, wet_rough=0.02, coat=1.0),
    u"Sol détrempé": dict(DEFAULTS, amount=0.9, base=0.1, coverage=0.25, softness=0.7, puddle_coverage=0.75,
                          puddle_softness=0.45, puddle_stretch_x=1.6, leak_amount=0.2, leak_length=0.2,
                          darken=0.5, wet_rough=0.03, coat=1.0),
}
# la rangée « Météo » de la fenêtre, de la plus légère à la plus forte (un clic = tous les réglages)
METEOS = (u"Rosée du matin", u"Bruine", u"Pluie fine", u"Averse", u"Orage", u"Après la pluie", u"Sol détrempé")


# =========================================================================== utils
def same_value(cur, values):
    """La valeur lue (getAttr) vaut-elle déjà values ? Tolère l'arrondi float32. Pur, testé."""
    def close(a, b):
        try:
            return abs(float(a) - float(b)) <= 1e-6 * max(1.0, abs(float(b)))
        except (TypeError, ValueError):
            return a == b
    if len(values) == 1:
        v = values[0]
        if isinstance(cur, (list, tuple)) or cur is None:
            return False
        if isinstance(v, (int, float)) and not isinstance(v, bool) and isinstance(cur, (int, float)):
            return close(cur, v)
        return cur == v
    if isinstance(cur, list) and len(cur) == 1 and isinstance(cur[0], tuple) and len(cur[0]) == len(values):
        return all(close(a, b) for a, b in zip(cur[0], values))
    return False


def _set(plug, *values, **kw):
    """setAttr seulement si la valeur change (v0.13.1) : réécrire un chemin de texture à chaque
    mouvement de slider faisait recharger l'image par l'IPR."""
    try:
        if same_value(cmds.getAttr(plug), values):
            return True
    except (RuntimeError, TypeError, ValueError):
        pass
    try:
        cmds.setAttr(plug, *values, **kw)
        return True
    except (RuntimeError, TypeError, ValueError):
        return False


def _tag(node, role):
    if not cmds.attributeQuery(TAG, node=node, exists=True):
        cmds.addAttr(node, longName=TAG, dataType="string")
    cmds.setAttr(node + "." + TAG, role, type="string")


def _node(ntype, name, role="mask", utility=True):
    if cmds.objExists(name):
        return name
    if utility:
        n = cmds.shadingNode(ntype, asUtility=True, name=name)
    else:
        n = cmds.shadingNode(ntype, asTexture=True, name=name)
    _tag(n, role)
    return n


def _enum(node, attr, wanted):
    """Regle un enum par son nom ('N', 'P', 'world'...). True si trouve."""
    try:
        names = cmds.attributeQuery(attr, node=node, listEnum=True)[0].split(":")
    except (RuntimeError, TypeError, IndexError):
        return False
    for i, n in enumerate(names):
        label, _, val = n.partition("=")
        if label.lower() == wanted.lower():
            return _set("%s.%s" % (node, attr), int(val) if val else i)
    return False


def _first_plug(node, candidates):
    for a in candidates:
        if cmds.attributeQuery(a.split(".")[0], node=node, exists=True):
            return "%s.%s" % (node, a)
    return None


def _source(plug):
    src = cmds.listConnections(plug, source=True, destination=False, plugs=True,
                               skipConversionNodes=True)
    return src[0] if src else None


def _link(src, dst):
    if src and _source(dst) != src:
        cmds.connectAttr(src, dst, force=True)


def _noise(name, octaves=4, distortion=0.0):
    n = _node("aiNoise", PREFIX + name)
    _enum(n, "coordSpace", space_plan(get_space())["coordSpace"])
    _set(n + ".octaves", octaves)
    _set(n + ".distortion", distortion)
    return n


def _range(name, src, lo=0.0, hi=1.0, out_lo=0.0, out_hi=1.0, smooth=True):
    r = _node("aiRange", PREFIX + name)
    if src.endswith("outColor"):
        _link(src, r + ".input")
    else:
        _link(src, r + ".inputR")
    _set(r + ".inputMin", lo)
    _set(r + ".inputMax", max(hi, lo + 1e-4))
    _set(r + ".outputMin", out_lo)
    _set(r + ".outputMax", out_hi)
    _set(r + ".smoothstep", 1 if smooth else 0)
    return r + ".outColorR"


def _mult(name, a, b):
    """a, b : plug (str) ou valeur (float). Retourne le plug de sortie."""
    m = _node("multiplyDivide", PREFIX + name)
    for val, dst in ((a, m + ".input1X"), (b, m + ".input2X")):
        if isinstance(val, str):
            _link(val, dst)
        else:
            _set(dst, val)
    return m + ".outputX"


def _screen(name, a, b):
    """1 - (1-a)(1-b) : combine deux masques sans depasser 1 (blendColors)."""
    bc = _node("blendColors", PREFIX + name)
    _set(bc + ".color1", 1, 1, 1, type="double3")
    _link(a, bc + ".color2R")
    _link(b, bc + ".blender")
    return bc + ".outputR"


# =========================================================================== masque partage
def mask_plug():
    """Sortie FINALE du masque (base + calques, bornée 0-1). Stable : les shaders s'y branchent."""
    return PREFIX + "mask.outputR"


def base_plug():
    """Masque de base (taches + flaques + coulures, x intensité), avant les calques."""
    return PREFIX + "amount.outputX"


def component_plugs():
    """Plugs des etapes du masque, pour l'apercu."""
    return {"final": mask_plug(), "base": base_plug(), "blotches": PREFIX + "blotchRange.outColorR",
            "puddles": PREFIX + "puddles.outputX", "leaks": PREFIX + "leakAmount.outputX",
            "walls": PREFIX + "wallWet.outputX"}


# aperçu « Couleurs » : un canal par étape du masque
PREVIEW_COLORS = (("R", "walls"), ("G", "leaks"), ("B", "puddles"))


def ensure_mask(s=None, leak_texture=""):
    """Cree (ou complete) le reseau de masque partage. Retourne le plug du masque final."""
    space = (s or {}).get("space") or get_space()
    s = dict(DEFAULTS, **(s or {}))

    # --- vecteurs d'etat : normale (toujours monde : le ciel est en haut) et position
    nrm = _node("aiStateVector", PREFIX + "normal")
    _enum(nrm, "variable", "N")
    _node("aiStateVector", PREFIX + "position")
    _space_nodes(space)
    n_y = _first_plug(nrm, ["outValueY"])
    p_y = pos_y_plug(space)
    if not n_y or not p_y:
        warn(u"aiStateVector sans sortie Y : flaques et coulures désactivées.", TOOL)

    # --- 1. taches
    blotch = _noise("blotchNoise", 6, s["turbulence"])
    blotches = _range("blotchRange", blotch + ".outColor")
    # --- 2. flaques = sol x LEUR bruit (v0.11 : etirable en X / Y sans deformer les murs)
    ground = _range("groundRange", n_y) if n_y else 1.0
    pnoise = _noise("puddleNoise", 6, s["turbulence"])
    puddle_spots = _range("puddleRange", pnoise + ".outColor")
    puddles = _mult("puddles", ground, puddle_spots)
    # --- 3. murs = taches x humidite de base
    walls = _mult("wallWet", blotches, s["base"])
    wet = _screen("wetBlend", walls, puddles)
    # normale aplatie dans les flaques : normale lisse (sans bump) x masque des flaques
    smooth = _node("aiStateVector", PREFIX + "normalSmooth")
    _enum(smooth, "variable", "Ns")
    _mult("puddleFlat", puddles, s["amount"])

    # --- 4. coulures
    leaks = 0.0
    if p_y:
        top = _user_float("leakTop", "jtbTop", NO_LEAK_TOP)
        hgt = _user_float("leakHeight", "jtbHeight", 1.0)
        top_out = _first_plug(top, ["outValue", "outFloat", "outColorR"])
        hgt_out = _first_plug(hgt, ["outValue", "outFloat", "outColorR"])
        dist = _node("plusMinusAverage", PREFIX + "leakDist")
        _set(dist + ".operation", 2)                       # soustraction
        _link(top_out, dist + ".input1D[0]")
        _link(p_y, dist + ".input1D[1]")
        col = _noise("leakColumns", 3)                     # varie seulement en X/Z
        col_len = _range("leakColumnRange", col + ".outColor", 0.3, 0.75, 0.15, 1.0)
        length = _mult("leakLength", hgt_out, s["leak_length"])
        length = _mult("leakLengthVar", length, col_len)
        t = _node("multiplyDivide", PREFIX + "leakT")
        _set(t + ".operation", 2)                          # division
        _link(dist + ".output1D", t + ".input1X")
        _link(length, t + ".input2X")
        fade = _range("leakFade", t + ".outputX", 0.0, 1.0, 1.0, 0.0)
        band = _range("leakBand", t + ".outputX", 0.0, 0.1, 1.0, 0.0)
        streaks = _leak_streaks(s, leak_texture)
        drips = _mult("leakDrips", fade, streaks)
        drips = _screen("leakWithBand", drips, band)
        grain = _noise("leakGrain", 2)
        grain_m = _range("leakGrainRange", grain + ".outColor", 0.3, 0.7, 0.55, 1.0)
        drips = _mult("leakGrainMul", drips, grain_m)
        leaks = _mult("leakAmount", drips, s["leak_amount"])

    final = _screen("finalBlend", wet, leaks) if isinstance(leaks, str) else wet
    _mult("amount", final, s["amount"])
    _ensure_output()
    set_space(space)
    update_mask(s)
    return mask_plug()


# =========================================================================== repère (v0.13)
# Avant la v0.13 : fondu des coulures en espace OBJET, stries et taches en espace MONDE. Sur un
# objet tourné (asset Z-up, objet couché), les deux axes se croisaient : pluie « de gauche à
# droite ET de haut en bas ». Désormais TOUT suit le même repère, au choix.
def get_space():
    amount = PREFIX + "amount"
    try:
        if cmds.objExists(amount) and cmds.attributeQuery(SPACE_ATTR, node=amount, exists=True):
            v = cmds.getAttr(amount + "." + SPACE_ATTR)
            if v in dict(SPACES):
                return v
    except (RuntimeError, ValueError):
        pass
    return DEFAULT_SPACE


def space_plan(space):
    """Ce que le repère impose aux noeuds (pur, testé).

    Monde : position P du monde, motif continu d'un objet à l'autre.
    Objet (v0.13.2, rotation v0.13.3) : P MOINS l'ancre de l'asset, tourné autour de la verticale
    comme l'asset (ses étirements X / Y le suivent) ; ancre = bas-centre de sa boîte,
    posée par l'outil sur chaque shape : chaque objet a son propre motif, mais la TAILLE reste celle du monde (agrandir
    l'objet n'agrandit pas les taches) et le SENS reste haut -> bas (tourner l'objet ne fait pas
    couler la pluie de côté). Avant : coordonnées propres à l'objet (Po), qui suivaient l'échelle
    et la rotation."""
    space = space if space in dict(SPACES) else DEFAULT_SPACE
    return {"position": "P", "local": space == "object", "coordSpace": "world", "space": space}


PIVOT_AXES = "XYZ"          # mtoa_constant_jtbPivotX/Y/Z sur chaque shape (cm)
PIVOT_ATTR = "mtoa_constant_jtbPivotX"


def _local_pos():
    """Noeud P - ancre de l'asset (lu par shape via aiUserDataFloat)."""
    lp = PREFIX + "localPos"
    if cmds.objExists(lp):
        return lp
    lp = _node("plusMinusAverage", lp)
    _set(lp + ".operation", 2)                                    # soustraction
    _link(_first_plug(PREFIX + "position", ["outValue"]), lp + ".input3D[0]")
    for ax in PIVOT_AXES:
        u = _user_float("pivot" + ax, "jtbPivot" + ax, 0.0)
        _link(_first_plug(u, ["outValue", "outFloat", "outColorR"]), "%s.input3D[1].input3D%s" % (lp, ax.lower()))
    return lp


def yaw_cs(m):
    """Orientation d'un objet autour de la verticale, depuis sa matrice monde (16 floats, xform).
    Retourne (cos, sin) tels que x' = c.x + s.z suive l'axe X de l'objet projeté au sol.
    Asset couché (son X pointe vers le ciel) : on prend son axe Z. Pur, testé."""
    import math
    ax, az = m[0], m[2]
    n = math.hypot(ax, az)
    if n > 1e-3:
        return ax / n, az / n
    wx, wz = m[8], m[10]
    n = math.hypot(wx, wz)
    if n > 1e-3:
        return wz / n, -wx / n
    return 1.0, 0.0


def _rot_pos():
    """(P - ancre) tourné autour de la verticale selon l'orientation de l'asset (v0.13.3) :
    les étirements X / Y suivent le bâtiment, le haut reste le ciel, l'échelle reste le monde."""
    rp = PREFIX + "rotPos"
    if cmds.objExists(rp):
        return rp
    lp = _local_pos()
    c = _first_plug(_user_float("yawCos", "jtbCos", 1.0), ["outValue", "outFloat", "outColorR"])
    sn = _first_plug(_user_float("yawSin", "jtbSin", 0.0), ["outValue", "outFloat", "outColorR"])
    a = _node("multiplyDivide", PREFIX + "rotA")                 # (c.x, c.z, s.z)
    for src, dst in ((lp + ".output3Dx", "input1X"), (lp + ".output3Dz", "input1Y"), (lp + ".output3Dz", "input1Z"),
                     (c, "input2X"), (c, "input2Y"), (sn, "input2Z")):
        _link(src, a + "." + dst)
    b = _node("multiplyDivide", PREFIX + "rotB")                 # s.x
    _link(lp + ".output3Dx", b + ".input1X")
    _link(sn, b + ".input2X")
    px = _node("plusMinusAverage", PREFIX + "rotX")              # x' = c.x + s.z
    _set(px + ".operation", 1)
    _link(a + ".outputX", px + ".input1D[0]")
    _link(a + ".outputZ", px + ".input1D[1]")
    pz = _node("plusMinusAverage", PREFIX + "rotZ")              # z' = c.z - s.x
    _set(pz + ".operation", 2)
    _link(a + ".outputY", pz + ".input1D[0]")
    _link(b + ".outputX", pz + ".input1D[1]")
    rp = _node("multiplyDivide", rp)                             # (x', y, z')
    _set(rp + ".input2", 1, 1, 1, type="double3")
    _link(px + ".output1D", rp + ".input1X")
    _link(lp + ".output3Dy", rp + ".input1Y")
    _link(pz + ".output1D", rp + ".input1Z")
    return rp


def pos_y_plug(space=None):
    """La hauteur lue par les coulures et le calque Hauteur, selon le repère."""
    if space_plan(space or get_space())["local"]:
        return _local_pos() + ".output3Dy"
    return _first_plug(PREFIX + "position", ["outValueY"])


def _space_nodes(space):
    plan = space_plan(space)
    pos = PREFIX + "position"
    if not cmds.objExists(pos):
        return
    _enum(pos, "variable", plan["position"])
    world_y = _first_plug(pos, ["outValueY"])
    y = pos_y_plug(plan["space"])
    for src in (world_y, PREFIX + "localPos.output3Dy"):          # rebrancher ce qui lit la hauteur
        if src and src != y and cmds.objExists(src.split(".")[0]):
            for dst in cmds.listConnections(src, source=False, destination=True, plugs=True) or []:
                cmds.connectAttr(y, dst, force=True)
    vec = _rot_pos() + ".output" if plan["local"] else None
    for n in cmds.ls(PREFIX + "*", type="aiNoise") or []:
        _enum(n, "coordSpace", plan["coordSpace"])
        if not cmds.attributeQuery("P", node=n, exists=True):
            continue
        if vec:
            _link(vec, n + ".P")                    # le bruit lit (P - ancre) tourné comme l'asset
        else:
            for cur in cmds.listConnections(n + ".P", source=True, destination=False, plugs=True) or []:
                cmds.disconnectAttr(cur, n + ".P")
    for n in cmds.ls(PREFIX + "*", type="aiTriplanar") or []:
        _enum(n, "coordSpace", plan["coordSpace"])


def set_space(space):
    """Change le repère de TOUTE la pluie (taches, flaques, coulures, calques). Un Ctrl+Z."""
    space = space_plan(space)["space"]
    amount = PREFIX + "amount"
    with undo_chunk("wetSpace"), keep_selection():
        if cmds.objExists(amount):
            if not cmds.attributeQuery(SPACE_ATTR, node=amount, exists=True):
                cmds.addAttr(amount, longName=SPACE_ATTR, dataType="string")
            cmds.setAttr(amount + "." + SPACE_ATTR, space, type="string")
        _space_nodes(space)
        refresh_leak_sources()                 # sommets des coulures dans le nouveau repère
    return space


# =========================================================================== calques (v0.11)
# Pile illimitée de calques par-dessus le masque de base. Chaque calque :
#   {"name", "type": texture | noise | slope | height, "mode": add | subtract | multiply | screen,
#    "opacity", "enabled", + réglages du type}
# Stockée en JSON sur le noeud JTB_Wet_mask (dans la scène) et dans les presets.
LAYERS_ATTR = "jtbLayers"
LAYER_TYPES = [("texture", u"Texture perso"), ("noise", u"Bruit"), ("slope", u"Pente (sol / murs)"),
               ("height", u"Hauteur (bas / haut)"), ("ao", u"Occlusion (AO)")]
# Entrées du menu [+ Calque] : (texte, type, réglages imposés)
LAYER_MENU = [(u"Texture perso", "texture", {}), (u"Bruit", "noise", {}), (u"Pente", "slope", {}),
              (u"Hauteur (bas / haut)", "height", {}),
              (u"Occlusion : creux mouillés (l'eau stagne)", "ao", {"mode": "add", "invert": True,
                                                                    "name": u"Creux mouillés"}),
              (u"Occlusion : abri au sec (sous les avancées)", "ao", {"mode": "multiply",
                                                                       "name": u"Abri au sec"})]
LAYER_MODES = [("add", u"Ajouter"), ("subtract", u"Soustraire"), ("multiply", u"Multiplier"),
               ("screen", u"Écran (ajout doux)")]
LAYER_DEFAULTS = {
    "common": {"name": u"Calque", "enabled": True, "mode": "add", "opacity": 1.0, "uid": u"",
               "low": 0.0, "high": 1.0, "invert": False, "bias": 0.5},
    "texture": {"path": u"", "projection": "triplanar", "scale": 1.0, "channel": "lum",
                "stretch_x": 1.0, "stretch_y": 1.0},
    "noise": {"scale": 1.0, "octaves": 4, "distortion": 0.5, "stretch_x": 1.0, "stretch_y": 1.0},
    "slope": {"low": 0.4, "high": 0.9},
    "height": {"low": 0.0, "high": 100.0},     # = 0.11.1 (la 0.12.1 avait affaibli les calques)
    "ao": {"distance": 50.0, "spread": 0.8, "samples": 3},      # v0.13 (aiAmbientOcclusion)
}


def normalize_layer(d):
    """Calque complet et valide (champs manquants = défauts, valeurs bornées). Pur, testé."""
    d = dict(d or {})
    kind = d.get("type") if d.get("type") in dict(LAYER_TYPES) else "noise"
    out = dict(LAYER_DEFAULTS["common"])
    out.update(LAYER_DEFAULTS[kind])
    out.update({k: v for k, v in d.items() if k in out or k == "type"})
    out["type"] = kind
    if out["mode"] not in dict(LAYER_MODES):
        out["mode"] = "add"
    out["opacity"] = max(0.0, min(1.0, float(out["opacity"])))
    out["bias"] = max(0.01, min(0.99, float(out["bias"])))
    out["enabled"] = bool(out["enabled"])
    out["invert"] = bool(out["invert"])
    if kind == "texture":
        out["projection"] = out["projection"] if out["projection"] in ("uv", "triplanar") else "triplanar"
        out["channel"] = out["channel"] if out["channel"] in ("lum", "r", "g", "b", "a") else "lum"
    return out


def combine(base, values, layers):
    """Ce que calcule le réseau, en Python (pour les tests et la doc) : base 0-1, puis chaque
    calque actif dans l'ordre, borné 0-1 à chaque étape."""
    v = max(0.0, min(1.0, base))
    for x, lay in zip(values, layers):
        lay = normalize_layer(lay)
        if not lay["enabled"]:
            continue
        x = max(0.0, min(1.0, x))
        o = lay["opacity"]
        if lay["mode"] == "add":
            v = v + x * o
        elif lay["mode"] == "subtract":
            v = v - x * o
        elif lay["mode"] == "multiply":
            v = v * (1.0 - o + x * o)
        else:
            v = 1.0 - (1.0 - v) * (1.0 - x * o)
        v = max(0.0, min(1.0, v))
    return v


def _ensure_output():
    """Noeud de sortie stable JTB_Wet_mask (clamp 0-1). Migration : ce qui lisait l'ancien plug
    (amount.outputX) est rebranché sur la sortie, pour que les calques s'appliquent partout."""
    out = _node("clamp", PREFIX + "mask")
    _set(out + ".minR", 0.0)
    _set(out + ".maxR", 1.0)
    if not cmds.attributeQuery(LAYERS_ATTR, node=out, exists=True):
        cmds.addAttr(out, longName=LAYERS_ATTR, dataType="string")
        cmds.setAttr(out + "." + LAYERS_ATTR, "[]", type="string")
    if not _source(out + ".inputR"):
        _link(base_plug(), out + ".inputR")
    for dst in cmds.listConnections(base_plug(), source=False, destination=True, plugs=True) or []:
        node = dst.split(".")[0]
        if node.startswith(PREFIX + "L") or node == out or node.startswith(PREFIX + "preview"):
            continue
        if cmds.attributeQuery(TAG, node=node, exists=True) and \
                cmds.getAttr(node + "." + TAG) in ("mask", "layer"):
            continue
        cmds.connectAttr(mask_plug(), dst, force=True)          # shader mouillé d'une version < 0.11
    return out


def get_layers():
    out = PREFIX + "mask"
    if not cmds.objExists(out) or not cmds.attributeQuery(LAYERS_ATTR, node=out, exists=True):
        return []
    try:
        return [normalize_layer(l) for l in json.loads(cmds.getAttr(out + "." + LAYERS_ATTR) or "[]")]
    except ValueError:
        return []


def layer_prefix(uid):
    """Noms des noeuds d'un calque : JTB_Wet_L<uid>_* (identité stable, jamais l'index)."""
    return "%sL%s_" % (PREFIX, uid)


def node_uid(node):
    """'JTB_Wet_Lu1a2b3_file' -> 'u1a2b3' ; ancien nommage 'JTB_Wet_L00_file' -> '00'."""
    return node.split("|")[-1][len(PREFIX) + 1:].split("_")[0]


def _layer_source(lay):
    """Plug float 0-1 du calque (avant mode / opacité)."""
    p = layer_prefix(lay["uid"])
    lo, hi = lay["low"], lay["high"]
    out_lo, out_hi = (1.0, 0.0) if lay["invert"] else (0.0, 1.0)
    kind = lay["type"]
    if kind == "texture":
        f = _node("file", p + "file", "layer", utility=False)
        _set(f + ".fileTextureName", lay["path"] or "", type="string")
        try:
            from jerem_toolbox.core import colorspace
            cs = colorspace.find("raw")
            if cs:
                _set(f + ".ignoreColorSpaceFileRules", 1)
                _set(f + ".colorSpace", cs, type="string")
        except Exception:
            pass
        if lay["projection"] == "triplanar" and node_type_ok("aiTriplanar"):
            tri = _node("aiTriplanar", p + "triplanar", "layer")
            _link(f + ".outColor", tri + ".input")
            fq = 0.01 / max(float(lay["scale"]), 1e-4)             # 1 = une image tous les 100 unités
            _set(tri + ".scale", fq / max(lay["stretch_x"], 0.01), fq, fq / max(lay["stretch_y"], 0.01),
                 type="double3")
            _enum(tri, "coordSpace", space_plan(get_space())["coordSpace"])
            col = tri + ".outColor"
            chans = {"r": tri + ".outColorR", "g": tri + ".outColorG", "b": tri + ".outColorB"}
        else:
            p2 = _node("place2dTexture", p + "p2d", "layer")
            _link(p2 + ".outUV", f + ".uvCoord")
            _link(p2 + ".outUvFilterSize", f + ".uvFilterSize")
            _set(p2 + ".repeatU", float(lay["scale"]) / max(lay["stretch_x"], 0.01))
            _set(p2 + ".repeatV", float(lay["scale"]) / max(lay["stretch_y"], 0.01))
            col = f + ".outColor"
            chans = {"r": f + ".outColorR", "g": f + ".outColorG", "b": f + ".outColorB", "a": f + ".outAlpha"}
        if lay["channel"] == "lum" or lay["channel"] not in chans:
            lum = _node("luminance", p + "lum", "layer")
            _link(col, lum + ".value")
            src = lum + ".outValue"
        else:
            src = chans[lay["channel"]]
    elif kind == "noise":
        n = _node("aiNoise", p + "noise", "layer")
        _enum(n, "coordSpace", space_plan(get_space())["coordSpace"])
        _set(n + ".octaves", int(lay["octaves"]))
        _set(n + ".distortion", float(lay["distortion"]))
        sc = 0.01 / max(float(lay["scale"]), 1e-4)                # 1 = taches de ~100 unités
        _set(n + ".scale", sc / max(lay["stretch_x"], 0.01), sc, sc / max(lay["stretch_y"], 0.01),
             type="double3")
        src = n + ".outColor"
    elif kind == "ao":
        a = _node("aiAmbientOcclusion", p + "ao", "layer")     # blanc = à l'air libre, noir = creux
        src = a + ".outColor"
    elif kind == "slope":
        src = _first_plug(PREFIX + "normal", ["outValueY"]) if cmds.objExists(PREFIX + "normal") else None
    else:
        src = pos_y_plug() if cmds.objExists(PREFIX + "position") else None
    if not src:
        return None
    r = _node("aiRange", p + "range", "layer")
    if src.endswith("outColor"):
        _link(src, r + ".input")
    else:
        _link(src, r + ".inputR")
    _set(r + ".inputMin", lo)
    _set(r + ".inputMax", max(hi, lo + 1e-4))
    _set(r + ".outputMin", out_lo)
    _set(r + ".outputMax", out_hi)
    _set(r + ".smoothstep", 1)
    _set(r + ".bias", lay["bias"])                                # forme du contour
    return r + ".outColorR"


def edge_to_range(threshold, falloff):
    """Seuil + largeur du contour -> (bas, haut) du dégradé. Pur, testé."""
    f = max(float(falloff), 1e-4)
    return threshold - f * 0.5, threshold + f * 0.5


def range_to_edge(low, high):
    return (low + high) * 0.5, max(high - low, 0.0)


def node_type_ok(t):
    try:
        return t in (cmds.allNodeTypes() or [])
    except RuntimeError:
        return False


def _prev_plug(lay):
    """Entrée « calque précédent » du mélange (pour rebrancher sans reconstruire)."""
    p = layer_prefix(lay["uid"])
    return {"multiply": p + "blend.input1X", "screen": p + "blend.color2R"}.get(
        lay["mode"], p + "blend.input1D[0]")


def _layer_blend(prev, src, lay):
    """prev (plug) combiné à src selon le mode et l'opacité ; borné 0-1. Retourne le plug."""
    p = layer_prefix(lay["uid"])
    o = lay["opacity"]
    mode = lay["mode"]
    if mode == "multiply":
        f = _node("blendColors", p + "factor", "layer")           # o*src + (1-o)*1
        _set(f + ".color2", 1, 1, 1, type="double3")
        _link(src, f + ".color1R")
        _set(f + ".blender", o)
        m = _node("multiplyDivide", p + "blend", "layer")
        _link(prev, m + ".input1X")
        _link(f + ".outputR", m + ".input2X")
        out = m + ".outputX"
    else:
        w = _node("multiplyDivide", p + "weight", "layer")         # src * opacité
        _link(src, w + ".input1X")
        _set(w + ".input2X", o)
        if mode == "screen":
            bc = _node("blendColors", p + "blend", "layer")
            _set(bc + ".color1", 1, 1, 1, type="double3")
            _link(prev, bc + ".color2R")
            _link(w + ".outputX", bc + ".blender")
            out = bc + ".outputR"
        else:
            pm = _node("plusMinusAverage", p + "blend", "layer")
            _set(pm + ".operation", 1 if mode == "add" else 2)
            _link(prev, pm + ".input1D[0]")
            _link(w + ".outputX", pm + ".input1D[1]")
            out = pm + ".output1D"
    c = _node("clamp", p + "clamp", "layer")
    _set(c + ".minR", 0.0)
    _set(c + ".maxR", 1.0)
    _link(out, c + ".inputR")
    return c + ".outputR"


def layer_signature(lay):
    """Ce qui impose de NOUVEAUX noeuds pour un calque (type, mode, projection, canal). Tout le
    reste (échelle, opacité, seuils, chemin, ordre, actif) se règle ou se rebranche SUR PLACE."""
    lay = normalize_layer(lay)
    return (lay["type"], lay["mode"], lay.get("projection"), lay.get("channel"))


def plan_layers(old_layers, layers, new_uid):
    """Donne à chaque calque son identité (uid). Pur, testé.

    Garde l'uid si le calque existait avec la même signature ; sinon (nouveau calque, copie,
    changement de mode / type...) un uid NEUF : on ne recrée jamais un noeud sous le nom d'un noeud
    qu'on vient de supprimer (MtoA retrouve ses noeuds par leur nom : fatal error en IPR).
    Retourne (calques avec uid, uids à garder)."""
    old = dict((l.get("uid"), normalize_layer(l)) for l in old_layers or [] if l.get("uid"))
    seen = set()
    out = []
    for lay in layers or []:
        lay = normalize_layer(lay)
        u = lay.get("uid") or u""
        if not u or u in seen or u not in old or layer_signature(old[u]) != layer_signature(lay):
            u = new_uid(seen)
        lay["uid"] = u
        seen.add(u)
        out.append(lay)
    return out, seen


def _new_uid(taken):
    import uuid
    while True:
        u = u"u" + uuid.uuid4().hex[:6]
        if u not in taken and not cmds.ls(layer_prefix(u) + "*"):
            return u


def _layer_values(lay):
    """Règle les valeurs d'un calque déjà construit (setAttr seulement : sans danger pour l'IPR)."""
    p = layer_prefix(lay["uid"])
    out_lo, out_hi = (1.0, 0.0) if lay["invert"] else (0.0, 1.0)
    if lay["type"] == "texture":
        _set(p + "file.fileTextureName", lay["path"] or "", type="string")
        fq = 0.01 / max(float(lay["scale"]), 1e-4)
        _set(p + "triplanar.scale", fq / max(lay["stretch_x"], 0.01), fq, fq / max(lay["stretch_y"], 0.01),
             type="double3")
        _set(p + "p2d.repeatU", float(lay["scale"]) / max(lay["stretch_x"], 0.01))
        _set(p + "p2d.repeatV", float(lay["scale"]) / max(lay["stretch_y"], 0.01))
    elif lay["type"] == "noise":
        sc = 0.01 / max(float(lay["scale"]), 1e-4)
        _set(p + "noise.scale", sc / max(lay["stretch_x"], 0.01), sc, sc / max(lay["stretch_y"], 0.01),
             type="double3")
        _set(p + "noise.octaves", int(lay["octaves"]))
        _set(p + "noise.distortion", float(lay["distortion"]))
    elif lay["type"] == "ao":
        _set(p + "ao.farClip", max(float(lay["distance"]), 0.01))
        _set(p + "ao.spread", max(0.0, min(1.0, float(lay["spread"]))))
        _set(p + "ao.samples", int(max(1, min(10, lay["samples"]))))
    _set(p + "range.inputMin", lay["low"])
    _set(p + "range.inputMax", max(lay["high"], lay["low"] + 1e-4))
    _set(p + "range.outputMin", out_lo)
    _set(p + "range.outputMax", out_hi)
    _set(p + "range.bias", lay["bias"])
    _set(p + "weight.input2X", lay["opacity"])
    _set(p + "factor.blender", lay["opacity"])


def set_layers(layers):
    """Applique la pile de calques, SANS jamais tout reconstruire (v0.13.1).

    Les shaders ne bougent jamais (sortie stable JTB_Wet_mask). Chaque calque a une identité
    (uid) et ses propres noeuds JTB_Wet_L<uid>_* :
      - régler un calque       -> setAttr sur ses noeuds (seulement si la valeur change) ;
      - ajouter un calque      -> seuls SES noeuds sont créés ;
      - réordonner / (dés)activer -> on rebranche, rien n'est créé ni supprimé ;
      - retirer / changer de mode -> ses anciens noeuds sont supprimés APRÈS avoir été débranchés,
        les nouveaux ont un nom neuf (jamais celui d'un noeud supprimé).
    Les uid sont réécrits dans les dicts reçus (l'UI les garde). La sélection n'est pas touchée."""
    src_list = layers if isinstance(layers, list) else list(layers or [])
    with undo_chunk("wetLayers"), keep_selection():
        if not cmds.objExists(base_plug().split(".")[0]):
            ensure_mask()
        out = _ensure_output()
        planned, keep = plan_layers(get_layers(), src_list, _new_uid)
        for src, lay in zip(src_list, planned):
            if isinstance(src, dict):
                src["uid"] = lay["uid"]
        prev = base_plug()
        for lay in planned:
            if not lay["enabled"]:
                continue
            p = layer_prefix(lay["uid"])
            if cmds.objExists(p + "clamp"):
                _link(prev, _prev_plug(lay))                      # déjà construit : rebrancher
            else:
                src = _layer_source(lay)
                if not src:
                    continue
                _layer_blend(prev, src, lay)
            _layer_values(lay)
            prev = p + "clamp.outputR"
        _link(prev, out + ".inputR")
        stale = [n for n in cmds.ls(PREFIX + "L*") or []
                 if cmds.attributeQuery(TAG, node=n, exists=True) and cmds.getAttr(n + "." + TAG) == "layer"
                 and node_uid(n) not in keep]
        if stale:
            cmds.delete(stale)                                    # déjà débranchés de la sortie
        cmds.setAttr(out + "." + LAYERS_ATTR, json.dumps(planned), type="string")
    return len([l for l in planned if l["enabled"]])


def _user_float(name, attribute, default):
    """aiUserDataFloat : lit mtoa_constant_<attribute> sur la shape rendue."""
    n = _node("aiUserDataFloat", PREFIX + name)
    for a in ("attribute", "attributeName"):
        if _set("%s.%s" % (n, a), attribute, type="string"):
            break
    for a in ("default", "defaultValue"):
        if _set("%s.%s" % (n, a), default):
            break
    return n


def _leak_streaks(s, leak_texture=""):
    """Stries verticales : bruit etire (procedural) ou texture de coulures en triplanaire."""
    if leak_texture:
        f = _node("file", PREFIX + "leakTexture", utility=False)
        _set(f + ".fileTextureName", leak_texture, type="string")
        _set(f + ".ignoreColorSpaceFileRules", 1)
        from jerem_toolbox.core import colorspace
        raw = colorspace.find("raw")
        if raw:
            _set(f + ".colorSpace", raw, type="string")
        tri = _node("aiTriplanar", PREFIX + "leakTriplanar")
        _enum(tri, "coordSpace", space_plan(get_space())["coordSpace"])
        _link(f + ".outColor", tri + ".input")
        # texture : sombre = coulure -> on inverse
        return _range("leakTexRange", tri + ".outColor", 0.0, 1.0, 1.0, 0.0, smooth=False)
    wide = _noise("leakStreakWide", 3, 0.08)
    thin = _noise("leakStreakThin", 3, 0.12)
    w = _range("leakStreakWideRange", wide + ".outColor")
    th = _range("leakStreakThinRange", thin + ".outColor", out_hi=0.7)
    return _screen("leakStreaks", w, th)


def update_mask(s):
    """Reglages globaux -> noeuds partages (en direct depuis l'UI)."""
    if s.get("space") and s["space"] != get_space():
        set_space(s["space"])
    s = dict(DEFAULTS, **s)
    P = PREFIX
    w = max(s["world_scale"], 1e-6)                    # frequences / echelle du monde
    size = max(s["size"], 0.01)
    k = 0.012 / size / w                               # taches ~ 1 m pour size 1
    sx, sy = max(s["stretch_x"], 0.01), max(s["stretch_y"], 0.01)
    _set(P + "blotchNoise.scale", k / sx, k / sy, k)          # etirer = frequence plus basse
    _set(P + "blotchNoise.distortion", s["turbulence"])
    px, pz = max(s["puddle_stretch_x"], 0.01), max(s["puddle_stretch_y"], 0.01)
    _set(P + "puddleNoise.scale", k / px, k, k / pz)          # au sol : X et profondeur Z
    _set(P + "puddleNoise.distortion", s["turbulence"])
    lo = 1.0 - s["coverage"]
    soft = max(s["softness"], 0.02)
    _set(P + "blotchRange.inputMin", lo - soft * 0.5)
    _set(P + "blotchRange.inputMax", lo + soft * 0.5)
    plo = 1.0 - s["puddle_coverage"]                          # flaques : leur propre bord (falloff)
    psoft = max(s["puddle_softness"], 0.02)
    _set(P + "puddleRange.inputMin", plo - psoft * 0.5)
    _set(P + "puddleRange.inputMax", plo + psoft * 0.5)
    _set(P + "groundRange.inputMin", s["ground_min"])
    _set(P + "groundRange.inputMax", min(1.0, s["ground_min"] + 0.4))
    _set(P + "wallWet.input2X", s["base"])
    # coulures
    _set(P + "leakLength.input2X", max(s["leak_length"], 0.01))
    c = 0.05 / w                                       # colonnes ~ 20 cm
    _set(P + "leakColumns.scale", c, 0.0, c)
    fw = 0.08 * (0.6 + s["leak_width"]) ** -1 / w
    _set(P + "leakStreakWide.scale", fw, fw * 0.04, fw)
    _set(P + "leakStreakThin.scale", fw * 3.5, fw * 0.12, fw * 3.5)
    d = s["leak_density"]
    _set(P + "leakStreakWideRange.inputMin", 0.55 - d * 0.3)
    _set(P + "leakStreakWideRange.inputMax", 0.75 - d * 0.2)
    _set(P + "leakStreakThinRange.inputMin", 0.62 - d * 0.3)
    _set(P + "leakStreakThinRange.inputMax", 0.80 - d * 0.2)
    _set(P + "leakBand.inputMax", max(s["leak_band"], 0.001))
    _set(P + "leakGrain.scale", 0.6 / w, 0.35 / w, 0.6 / w)
    _set(P + "leakGrainRange.outputMin", 1.0 - s["leak_grain"])
    ts = 0.01 / max(s["leak_tex_scale"], 0.01) / w
    _set(P + "leakTriplanar.scale", ts, ts, ts)
    _set(P + "leakAmount.input2X", s["leak_amount"])
    _set(P + "amount.input2X", s["amount"])
    _set(P + "puddleFlat.input2X", s["amount"])
    amount = P + "amount"
    if cmds.objExists(amount):
        if not cmds.attributeQuery(SCALE_ATTR, node=amount, exists=True):
            cmds.addAttr(amount, longName=SCALE_ATTR, attributeType="double", defaultValue=1.0)
        cmds.setAttr(amount + "." + SCALE_ATTR, w)


def read_settings():
    """Relit les reglages depuis la scene (pour l'UI)."""
    s = dict(DEFAULTS)
    P = PREFIX

    def g(plug, key, fn=lambda v: v):
        try:
            s[key] = fn(cmds.getAttr(plug))
        except (RuntimeError, ValueError, TypeError):
            pass
    g(P + "amount.input2X", "amount")
    g(P + "amount." + SCALE_ATTR, "world_scale")
    g(P + "wallWet.input2X", "base")
    g(P + "blotchNoise.distortion", "turbulence")
    g(P + "blotchNoise.scaleZ", "size",
      lambda v: 0.012 / max(v, 1e-6) / max(s.get("world_scale", 1.0), 1e-6))
    try:
        k = cmds.getAttr(P + "blotchNoise.scaleZ")
        s["stretch_x"] = k / max(cmds.getAttr(P + "blotchNoise.scaleX"), 1e-9)
        s["stretch_y"] = k / max(cmds.getAttr(P + "blotchNoise.scaleY"), 1e-9)
        if cmds.objExists(P + "puddleRange"):
            plo = cmds.getAttr(P + "puddleRange.inputMin")
            phi = cmds.getAttr(P + "puddleRange.inputMax")
            s["puddle_softness"] = phi - plo
            s["puddle_coverage"] = 1.0 - (plo + phi) * 0.5
        if cmds.objExists(P + "puddleNoise"):
            k = cmds.getAttr(P + "puddleNoise.scaleY")
            s["puddle_stretch_x"] = k / max(cmds.getAttr(P + "puddleNoise.scaleX"), 1e-9)
            s["puddle_stretch_y"] = k / max(cmds.getAttr(P + "puddleNoise.scaleZ"), 1e-9)
    except (RuntimeError, ValueError, TypeError):
        pass
    g(P + "groundRange.inputMin", "ground_min")
    g(P + "leakLength.input2X", "leak_length")
    g(P + "leakBand.inputMax", "leak_band")
    g(P + "leakGrainRange.outputMin", "leak_grain", lambda v: 1.0 - v)
    g(P + "leakAmount.input2X", "leak_amount")
    try:
        lo = cmds.getAttr(P + "blotchRange.inputMin")
        hi = cmds.getAttr(P + "blotchRange.inputMax")
        s["softness"] = hi - lo
        s["coverage"] = 1.0 - (lo + hi) * 0.5
    except (RuntimeError, ValueError):
        pass
    for n in wet_shaders()[:1]:
        base = short_name(n)
        g(base + "_wetDarken.input2X", "darken")
        g(base + "_wetRough.color1R", "wet_rough")
        g(base + "_wetCoat.input2X", "coat")
    s["space"] = get_space()
    return s


# =========================================================================== coulures par objet
ROOT_ATTR = "jtbLeakRoot"      # sur la shape : l'element dont on prend le sommet


def leak_top_world(bb, to_cm=1.0):
    """Repère monde : sommet et hauteur de la boîte (en cm). Pur, testé."""
    return bb[4] * to_cm, max((bb[4] - bb[1]) * to_cm, 1e-3)


def leak_anchor(bb, to_cm=1.0):
    """Ancre de l'asset pour le repère Objet : bas-centre de sa boîte monde (cm). Pur, testé."""
    return ((bb[0] + bb[3]) * 0.5 * to_cm, bb[1] * to_cm, (bb[2] + bb[5]) * 0.5 * to_cm)


def _write_leak_attrs(shape, root, leaks=True):
    """Sommet, hauteur et ancre de root (en cm), dans le repère choisi.

    Monde : sommet en Y monde. Objet : tout est relatif à l'ancre (bas-centre de l'asset), le sens
    et l'échelle restent ceux du monde. Recalcul : Mouiller, aperçu, changement de repère,
    [Coulures : recalculer] (à refaire si l'asset a été déplacé en mode Objet).
    """
    to_cm = UNIT_TO_CM.get(cmds.currentUnit(query=True, linear=True), 1.0)
    bb = cmds.exactWorldBoundingBox(root)
    top_y, height = leak_top_world(bb, to_cm)
    anchor = leak_anchor(bb, to_cm)
    if space_plan(get_space())["local"]:
        top_y -= anchor[1]
    vals = [(TOP_ATTR, top_y), (HEIGHT_ATTR, height)] if leaks else []
    vals += [("mtoa_constant_jtbPivot" + ax, v) for ax, v in zip(PIVOT_AXES, anchor)]
    try:
        cs = yaw_cs(cmds.xform(root, query=True, worldSpace=True, matrix=True))
    except (RuntimeError, TypeError, IndexError):
        cs = (1.0, 0.0)
    vals += [("mtoa_constant_jtbCos", cs[0]), ("mtoa_constant_jtbSin", cs[1])]
    for attr, val in vals:
        if not cmds.attributeQuery(attr, node=shape, exists=True):
            cmds.addAttr(shape, longName=attr, attributeType="double")
        cmds.setAttr(shape + "." + attr, val)
    if not cmds.attributeQuery(ROOT_ATTR, node=shape, exists=True):
        cmds.addAttr(shape, longName=ROOT_ATTR, dataType="string")
    cmds.setAttr(shape + "." + ROOT_ATTR, root, type="string")


def set_leak_source(nodes=None, per="group"):
    """Pose jtbTop / jtbHeight (mtoa_constant_*) sur les shapes.

    per = "group"  : le sommet de chaque element SELECTIONNE (un batiment entier)
    per = "object" : le sommet de chaque mesh (chaque piece a ses coulures)
    """
    roots = nodes or cmds.ls(selection=True, long=True, type="transform") or []
    n = 0
    with undo_chunk("wetLeakSource"):
        for root in roots:
            for sh in mesh_shapes(root):
                src = root if per == "group" else cmds.listRelatives(sh, parent=True, fullPath=True)[0]
                _write_leak_attrs(sh, src)
                n += 1
    return n


def refresh_leak_sources():
    """Recalcule les coulures de TOUTE la scene, avec l'element d'origine memorise."""
    n = 0
    for sh in cmds.ls(type="mesh", long=True) or []:
        leaks = cmds.attributeQuery(TOP_ATTR, node=sh, exists=True)
        if not leaks and not cmds.attributeQuery(PIVOT_ATTR, node=sh, exists=True):
            continue
        root = ""
        if cmds.attributeQuery(ROOT_ATTR, node=sh, exists=True):
            root = cmds.getAttr(sh + "." + ROOT_ATTR) or ""
        if not root or not cmds.objExists(root):
            root = cmds.listRelatives(sh, parent=True, fullPath=True)[0]
        try:
            _write_leak_attrs(sh, root, leaks)        # sans coulures : seulement l'ancre
            n += 1
        except RuntimeError:
            pass
    return n


def clear_leak_source(nodes=None):
    roots = nodes or cmds.ls(selection=True, long=True, type="transform") or []
    n = 0
    with undo_chunk("wetLeakClear"):
        for root in roots:
            for sh in mesh_shapes(root):
                for attr in (TOP_ATTR, HEIGHT_ATTR):
                    if cmds.attributeQuery(attr, node=sh, exists=True):
                        cmds.deleteAttr(sh + "." + attr)
                        n += 1
    return n


# =========================================================================== shaders
def shaders_from_selection():
    sel = cmds.ls(selection=True, long=True) or []
    out = []
    for s in sel:
        if cmds.nodeType(s) in SHADER_TYPES:
            out.append(s)
            continue
        shapes = mesh_shapes(s)
        for sg in set(cmds.listConnections(shapes, type="shadingEngine") or []):
            for m in cmds.ls(cmds.listConnections(sg + ".surfaceShader") or [], materials=True) or []:
                if cmds.nodeType(m) in SHADER_TYPES and m not in out:
                    out.append(m)
    return out


def wet_shaders():
    return [m for m in cmds.ls(type=list(SHADER_TYPES)) or []
            if cmds.attributeQuery(ORIG, node=m, exists=True)]


def _remember(shader, attrs):
    data = {}
    for a in attrs:
        plug = "%s.%s" % (shader, a)
        val = cmds.getAttr(plug)
        if isinstance(val, list) and val and isinstance(val[0], tuple):
            val = list(val[0])
        data[a] = {"plug": _source(plug), "value": val}
    if not cmds.attributeQuery(ORIG, node=shader, exists=True):
        cmds.addAttr(shader, longName=ORIG, dataType="string")
    cmds.setAttr(shader + "." + ORIG, json.dumps(data), type="string")
    return data


def _feed(src_info, dst_plug, is_color):
    if src_info["plug"]:
        cmds.connectAttr(src_info["plug"], dst_plug, force=True)
    elif is_color:
        v = src_info["value"]
        _set(dst_plug, v[0], v[1], v[2], type="double3")
    else:
        _set(dst_plug, src_info["value"])


def wet_shader(shader, mask, s):
    if cmds.attributeQuery(ORIG, node=shader, exists=True):
        return False
    coat_busy = (_source(shader + ".coat") is not None) or cmds.getAttr(shader + ".coat") > 0.001
    has_normal = _source(shader + ".normalCamera") is not None
    attrs = ["baseColor", "specularRoughness"] + ([] if coat_busy else
                                                  ["coat", "coatRoughness", "coatIOR"])
    if has_normal:
        attrs.append("normalCamera")
    orig = _remember(shader, attrs)
    base = short_name(shader)

    dark = _node("multiplyDivide", base + "_wetDarken", "shader")
    _feed(orig["baseColor"], dark + ".input1", True)
    _set(dark + ".input2", s["darken"], s["darken"], s["darken"], type="double3")
    cb = _node("blendColors", base + "_wetColor", "shader")
    cmds.connectAttr(dark + ".output", cb + ".color1", force=True)
    _feed(orig["baseColor"], cb + ".color2", True)
    cmds.connectAttr(mask, cb + ".blender", force=True)
    cmds.connectAttr(cb + ".output", shader + ".baseColor", force=True)

    rb = _node("blendColors", base + "_wetRough", "shader")
    _set(rb + ".color1", s["wet_rough"], s["wet_rough"], s["wet_rough"], type="double3")
    if orig["specularRoughness"]["plug"]:
        cmds.connectAttr(orig["specularRoughness"]["plug"], rb + ".color2R", force=True)
    else:
        _set(rb + ".color2R", orig["specularRoughness"]["value"])
    cmds.connectAttr(mask, rb + ".blender", force=True)
    cmds.connectAttr(rb + ".outputR", shader + ".specularRoughness", force=True)

    # flaques : la surface de l'eau est plate -> on attenue le relief (normal / bump)
    flat_out = _first_plug(PREFIX + "normalSmooth", ["outValue"]) if \
        cmds.objExists(PREFIX + "normalSmooth") else None
    if has_normal and flat_out and cmds.objExists(PREFIX + "puddleFlat"):
        nb = _node("blendColors", base + "_wetNormal", "shader")
        cmds.connectAttr(flat_out, nb + ".color1", force=True)
        cmds.connectAttr(orig["normalCamera"]["plug"], nb + ".color2", force=True)
        cmds.connectAttr(PREFIX + "puddleFlat.outputX", nb + ".blender", force=True)
        cmds.connectAttr(nb + ".output", shader + ".normalCamera", force=True)

    if not coat_busy:
        cw = _node("multiplyDivide", base + "_wetCoat", "shader")
        cmds.connectAttr(mask, cw + ".input1X", force=True)
        _set(cw + ".input2X", s["coat"])
        cmds.connectAttr(cw + ".outputX", shader + ".coat", force=True)
        _set(shader + ".coatRoughness", 0.02)
        _set(shader + ".coatIOR", 1.33)
    if s.get("puddle_bump_on"):
        set_puddle_bump(shader, True, s.get("puddle_bump", 0.3))
    return True


BUMP_SUFFIX = "_wetBump"


def bump_depth(force):
    """Force du curseur (0-1) -> bumpDepth du bump2d (le masque des flaques passe de 0 à 1 sur quelques
    dizaines de cm : il faut de la profondeur pour que le bord se lise). Pur."""
    return max(0.0, float(force)) * 3.0


def has_puddle_bump(shader):
    return cmds.objExists(short_name(shader) + BUMP_SUFFIX)


def set_puddle_bump(shader, on, force=0.3):
    """Relief des flaques sur CE shader (sol : le masque des flaques n'existe que sur les faces tournées vers
    le haut). on=False : retiré, la normale d'avant est rebranchée. Retour True si l'état a changé."""
    bump = short_name(shader) + BUMP_SUFFIX
    if on and not cmds.objExists(bump):
        if not cmds.objExists(PREFIX + "puddles"):
            return False
        bump = _node("bump2d", bump, "shader")
        _set(bump + ".bumpInterp", 0)
        cmds.connectAttr(PREFIX + "puddles.outputX", bump + ".bumpValue", force=True)
        src = _source(shader + ".normalCamera")
        if src:
            cmds.connectAttr(src, bump + ".normalCamera", force=True)
        cmds.connectAttr(bump + ".outNormal", shader + ".normalCamera", force=True)
        _set(bump + ".bumpDepth", bump_depth(force))
        return True
    if not on and cmds.objExists(bump):
        src = _source(bump + ".normalCamera")
        if src:
            cmds.connectAttr(src, shader + ".normalCamera", force=True)
        elif _source(shader + ".normalCamera") == bump + ".outNormal":
            cmds.disconnectAttr(bump + ".outNormal", shader + ".normalCamera")
        cmds.delete(bump)
        return True
    if on:
        _set(bump + ".bumpDepth", bump_depth(force))
    return False


def dry_shader(shader):
    if not cmds.attributeQuery(ORIG, node=shader, exists=True):
        return False
    # le relief part AVANT la remise en place : sinon il rebrancherait la normale de la pluie (supprimée
    # juste après) par-dessus la normal map d'origine
    set_puddle_bump(shader, False)
    orig = json.loads(cmds.getAttr(shader + "." + ORIG) or "{}")
    for attr, data in orig.items():
        plug = "%s.%s" % (shader, attr)
        src = _source(plug)
        if src:
            cmds.disconnectAttr(src, plug)
        if data["plug"] and cmds.objExists(data["plug"].split(".")[0]):
            cmds.connectAttr(data["plug"], plug, force=True)
        elif isinstance(data["value"], list):
            _set(plug, *data["value"], type="double3")
        else:
            _set(plug, data["value"])
    base = short_name(shader)
    for suffix in ("_wetDarken", "_wetColor", "_wetRough", "_wetCoat", "_wetNormal", BUMP_SUFFIX):
        if cmds.objExists(base + suffix):
            cmds.delete(base + suffix)
    cmds.deleteAttr(shader + "." + ORIG)
    return True


def delete_mask_if_unused():
    if wet_shaders():
        return
    preview_mask(None)
    nodes = [n for n in cmds.ls(PREFIX + "*") or []
             if cmds.attributeQuery(TAG, node=n, exists=True)]
    if nodes:
        cmds.delete(nodes)


# =========================================================================== apercu du masque
PREVIEW_PLUGS = ("surfaceShader", "aiSurfaceShader")   # Arnold lit aiSurfaceShader en priorité


def preview_sgs():
    """Shading groups à basculer en aperçu : ceux des shaders mouillés (même via un mix /
    aiSurfaceShader), ceux de la sélection, et ceux déjà en aperçu."""
    sgs = set(sg for sg in cmds.ls(type="shadingEngine") or []
              if cmds.attributeQuery(PREVIEW_ORIG, node=sg, exists=True))
    for sh in wet_shaders():
        sgs.update(cmds.listHistory(sh, future=True, type="shadingEngine") or [])
    shapes = cmds.ls(selection=True, dagObjects=True, shapes=True, noIntermediate=True, long=True) or []
    if shapes:
        sgs.update(cmds.listConnections(shapes, type="shadingEngine") or [])
    return sorted(sg for sg in sgs if sg not in ("initialParticleSE",))


def _preview_store(sg):
    """Mémorise les branchements d'origine du SG (JSON {plug: source})."""
    if cmds.attributeQuery(PREVIEW_ORIG, node=sg, exists=True):
        return
    data = {}
    for a in PREVIEW_PLUGS:
        if cmds.attributeQuery(a, node=sg, exists=True):
            data[a] = _source(sg + "." + a) or ""
    cmds.addAttr(sg, longName=PREVIEW_ORIG, dataType="string")
    cmds.setAttr(sg + "." + PREVIEW_ORIG, json.dumps(data), type="string")


def _preview_restore(sg):
    raw = cmds.getAttr(sg + "." + PREVIEW_ORIG) or ""
    try:
        data = json.loads(raw)
    except ValueError:
        data = {"surfaceShader": raw}                    # apercu d'une version < 0.12.2
    for a, src in data.items():
        if not cmds.attributeQuery(a, node=sg, exists=True):
            continue
        if src and cmds.objExists(src.split(".")[0]):
            cmds.connectAttr(src, sg + "." + a, force=True)
        else:
            for cur in cmds.listConnections(sg + "." + a, source=True, destination=False, plugs=True) or []:
                cmds.disconnectAttr(cur, sg + "." + a)
    cmds.deleteAttr(sg + "." + PREVIEW_ORIG)


PREVIEW_SH = "jtbWetPreviewSh"       # sur le shader pendant l'aperçu : JSON de ce qui a été éteint
# l'aperçu passe PAR LE SHADER (émission = masque, le reste éteint) : l'IPR recharge à coup sûr un changement
# d'attribut du shader, pas toujours un changement de shading group (« je ne vois toujours pas le masque »)
PREVIEW_SH_ATTRS = ("base", "specular", "coat", "transmission", "subsurface", "sheen", "emission", "emissionColor")


def preview_shaders():
    out = list(wet_shaders())
    for sh in shaders_from_selection():
        if sh not in out:
            out.append(sh)
    for sh in cmds.ls(materials=True) or []:
        if cmds.attributeQuery(PREVIEW_SH, node=sh, exists=True) and sh not in out:
            out.append(sh)
    return out


def _preview_shader_on(sh, color_plug):
    attrs = [a for a in PREVIEW_SH_ATTRS if cmds.attributeQuery(a, node=sh, exists=True)]
    if "emission" not in attrs or "emissionColor" not in attrs:
        return False
    if not cmds.attributeQuery(PREVIEW_SH, node=sh, exists=True):
        data = {}
        for a in attrs:
            val = cmds.getAttr("%s.%s" % (sh, a))
            if isinstance(val, list) and val and isinstance(val[0], tuple):
                val = list(val[0])
            data[a] = {"plug": _source("%s.%s" % (sh, a)), "value": val}
        cmds.addAttr(sh, longName=PREVIEW_SH, dataType="string")
        cmds.setAttr(sh + "." + PREVIEW_SH, json.dumps(data), type="string")
    for a in attrs:
        plug = "%s.%s" % (sh, a)
        src = _source(plug)
        if a == "emissionColor":
            cmds.connectAttr(color_plug, plug, force=True)
            continue
        if src:
            cmds.disconnectAttr(src, plug)
        _set(plug, 1.0 if a == "emission" else 0.0)
    return True


def _preview_shader_off(sh):
    try:
        data = json.loads(cmds.getAttr(sh + "." + PREVIEW_SH) or "{}")
    except ValueError:
        data = {}
    for a, info_ in data.items():
        plug = "%s.%s" % (sh, a)
        if not cmds.attributeQuery(a, node=sh, exists=True):
            continue
        src = _source(plug)
        if src and src != info_.get("plug"):
            cmds.disconnectAttr(src, plug)
        if info_.get("plug") and cmds.objExists(info_["plug"].split(".")[0]):
            cmds.connectAttr(info_["plug"], plug, force=True)
        elif isinstance(info_.get("value"), list):
            _set(plug, *info_["value"], type="double3")
        else:
            _set(plug, info_.get("value", 0.0))
    cmds.deleteAttr(sh + "." + PREVIEW_SH)


def preview_mask(component="final"):
    """Affiche une etape du masque au rendu (IPR), en émission sur les shaders mouillés (et ceux de la
    sélection) ; le reste du shader est éteint le temps de l'aperçu, puis remis exactement.

    component : 'final', 'base', 'blotches', 'puddles', 'leaks', 'colors' (R taches, V coulures, B flaques) ;
    None = retour aux shaders. Retourne le nombre de shaders en aperçu (0 = rien à montrer, message expliqué).
    """
    flat = PREFIX + "preview"
    with undo_chunk("wetPreview"), keep_selection():
        if component is None:
            n = 0
            for sh in cmds.ls(materials=True) or []:
                if cmds.attributeQuery(PREVIEW_SH, node=sh, exists=True):
                    _preview_shader_off(sh)
                    n += 1
            for sg in cmds.ls(type="shadingEngine") or []:      # aperçus d'avant la 0.36.7 (shading group)
                if cmds.attributeQuery(PREVIEW_ORIG, node=sg, exists=True):
                    _preview_restore(sg)
                    n += 1
            if cmds.objExists(flat):
                cmds.delete(flat)
            return n
        refresh_leak_sources()
        plugs = component_plugs()
        if component == "colors":
            chans = [(ch, plugs[k]) for ch, k in PREVIEW_COLORS]
        else:
            chans = [(ch, plugs.get(component)) for ch in "RGB"]
        if not any(p and cmds.objExists(p.split(".")[0]) for _c, p in chans):
            warn(u"Cette étape du masque n'existe pas encore (mouille d'abord un asset).", TOOL)
            return 0
        shaders = preview_shaders()
        if not shaders:
            warn(u"Aucun shader à montrer : mouille un asset, ou sélectionne-le avant l'aperçu.", TOOL)
            return 0
        if not cmds.objExists(flat):
            flat = cmds.shadingNode("aiFlat", asShader=True, name=flat)
            _tag(flat, "preview")
        for ch, p in chans:
            dst = "%s.color%s" % (flat, ch)
            if p and cmds.objExists(p.split(".")[0]):
                cmds.connectAttr(p, dst, force=True)
            else:
                for cur in cmds.listConnections(dst, source=True, destination=False, plugs=True) or []:
                    cmds.disconnectAttr(cur, dst)
                _set(dst, 0.0)
        n = 0
        for sh in shaders:
            try:
                n += 1 if _preview_shader_on(sh, flat + ".outColor") else 0
            except RuntimeError as e:          # un shader verrouillé / référencé : les autres passent
                print("[%s] aperçu %s : %s" % (TOOL, sh, e))
        info(u"Aperçu '%s' sur %d shader(s) : %s" % (component, n, ", ".join(shaders[:6])), TOOL)
    return n


# =========================================================================== API
def wet_selection(settings=None, leak_texture="", leaks_per="group"):
    """Mouille les shaders de la selection. leaks_per : 'group', 'object' ou None."""
    if not ensure_arnold():
        return 0
    roots = cmds.ls(selection=True, long=True, type="transform") or []
    shaders = shaders_from_selection()
    if not shaders:
        warn(u"Sélectionne un asset (ou ses shaders aiStandardSurface).", TOOL)
        return 0
    s = dict(DEFAULTS, **(settings or {}))
    n = 0
    with undo_chunk("wetness"), keep_selection():
        preview_mask(None)          # un shader en aperçu (tout éteint) ne doit pas être mémorisé comme l'origine
        mask = ensure_mask(s, leak_texture)
        if "layers" in s:
            set_layers(s["layers"])
        for sh in shaders:
            try:
                n += 1 if wet_shader(sh, mask, s) else 0
            except RuntimeError as e:
                print("[%s] %s : %s" % (TOOL, sh, e))
        if leaks_per and roots:
            set_leak_source(roots, leaks_per)
        else:                                   # sans coulures : l'ancre du repère Objet seulement
            for root in roots:
                for sh in mesh_shapes(root):
                    _write_leak_attrs(sh, root, leaks=False)
        refresh_leak_sources()      # garde-fou : toute la scene a jour (ex : reseau v0.2)
    info(u"Pluie ajoutée sur %d shader(s) (%d déjà mouillé(s))." % (n, len(shaders) - n), TOOL)
    return n


def dry_selection(all_scene=False):
    shaders = wet_shaders() if all_scene else [s for s in shaders_from_selection()
                                               if s in wet_shaders()]
    n = 0
    with undo_chunk("wetnessDry"):
        preview_mask(None)
        for sh in shaders:
            n += 1 if dry_shader(sh) else 0
        delete_mask_if_unused()
    info(u"%d shader(s) séché(s), réseau d'origine restauré." % n, TOOL)
    return n


def apply_settings(s):
    """Reglages en direct : masque partage + valeurs par shader."""
    s = dict(DEFAULTS, **s)
    if cmds.objExists(PREFIX + "amount"):
        update_mask(s)
        if "layers" in s:
            set_layers(s["layers"])
    for sh in wet_shaders():
        base = short_name(sh)
        _set(base + "_wetDarken.input2", s["darken"], s["darken"], s["darken"], type="double3")
        _set(base + "_wetRough.color1", s["wet_rough"], s["wet_rough"], s["wet_rough"],
             type="double3")
        _set(base + "_wetCoat.input2X", s["coat"])
        if has_puddle_bump(sh):
            _set(base + BUMP_SUFFIX + ".bumpDepth", bump_depth(s["puddle_bump"]))


def set_leak_texture(path):
    """Change la source des stries (texture ou '' = bruit) sur un reseau existant."""
    if not cmds.objExists(PREFIX + "leakDrips"):
        return
    with undo_chunk("wetLeakTexture"):
        plug = _leak_streaks(read_settings(), path)
        cmds.connectAttr(plug, PREFIX + "leakDrips.input2X", force=True)
        update_mask(read_settings())


# =========================================================================== UI
# (cle, libelle, min, max, aide, valeur CONSEILLEE, avance ?)
# 2-3 reglages visibles par bloc ; le reste derriere « Réglages avancés ».
SECTIONS = [
    (u"Pluie", [
        ("amount", u"Intensité", 0.0, 1.0, u"0 = sec, 1 = trempé.", 0.8, False),
    ]),
    (u"Taches d'humidité", [
        ("coverage", u"Couverture", 0.0, 1.0, u"Part de la surface couverte.", 0.5, False),
        ("softness", u"Bord (falloff)", 0.0, 1.0, u"0 = bord net, 1 = fondu très large.", 0.6, False),
        ("size", u"Taille", 0.1, 10.0, u"Taille des taches (x 100 unités).", 1.0, False),
        ("base", u"Humidité des murs", 0.0, 1.0, u"Force sur les surfaces verticales.", 0.35, True),
        ("turbulence", u"Turbulence", 0.0, 3.0, u"0 = nuages, 1+ = marbre.", 0.9, True),
        ("stretch_x", u"Étirement X", 0.1, 10.0, u"Allonge les taches en largeur.", 1.0, True),
        ("stretch_y", u"Étirement Y (vertical)", 0.1, 10.0, u"Traînées verticales sur les murs.", 1.0, True),
    ]),
    (u"Flaques", [
        ("puddle_coverage", u"Couverture", 0.0, 1.0, u"Part du sol couverte.", 0.45, False),
        ("puddle_softness", u"Bord (falloff)", 0.0, 1.0, u"0 = bord net, 1 = fondu large.", 0.5, False),
        ("puddle_stretch_x", u"Étirement", 0.1, 10.0, u"Allonge les flaques (X) : trottoirs, ornières.", 1.0, False),
        ("puddle_stretch_y", u"Étirement Y (profondeur)", 0.1, 10.0, u"L'autre direction du sol.", 1.0, True),
        ("ground_min", u"Seuil 'sol'", 0.0, 1.0, u"Pente à partir de laquelle c'est un sol.", 0.35, True),
        ("puddle_bump", u"Force du relief", 0.0, 1.0, u"Relief des flaques, là où la case est cochée.", 0.3, False),
    ]),
    (u"Coulures", [
        ("leak_amount", u"Force", 0.0, 1.0, u"0 = pas de coulures.", 0.8, False),
        ("leak_length", u"Longueur", 0.02, 1.5, u"En fraction de la hauteur de l'objet.", 0.5, False),
        ("leak_width", u"Largeur", 0.0, 2.0, u"Largeur des stries.", 0.5, False),
        ("leak_density", u"Densité", 0.0, 1.0, u"Nombre de stries.", 0.5, True),
        ("leak_band", u"Bande sous le sommet", 0.0, 0.3, u"Zone saturée sous l'arête du haut.", 0.06, True),
        ("leak_grain", u"Grain", 0.0, 1.0, u"Bords rongés.", 0.45, True),
        ("leak_tex_scale", u"Échelle texture", 0.1, 10.0, u"Si une texture de coulures est utilisée.", 1.0, True),
    ]),
    (u"Matériau mouillé", [
        ("darken", u"Assombrir", 0.1, 1.0, u"0.5 = deux fois plus sombre là où c'est mouillé.", 0.55, False),
        ("wet_rough", u"Roughness de l'eau", 0.0, 0.5, u"Roughness là où c'est mouillé.", 0.06, False),
        ("coat", u"Couche d'eau (coat)", 0.0, 1.0, u"Vernis d'eau par-dessus le matériau.", 1.0, True),
    ]),
]


def _demo_shader(cmds, name, color, rough):
    sh = cmds.shadingNode("aiStandardSurface", asShader=True, name=name)
    cmds.setAttr(sh + ".baseColor", color[0], color[1], color[2], type="double3")
    cmds.setAttr(sh + ".specularRoughness", rough)
    sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=name + "SG")
    cmds.connectAttr(sh + ".outColor", sg + ".surfaceShader", force=True)
    return sh, sg


def _try_set(plug, *values, **kw):
    try:
        cmds.setAttr(plug, *values, **kw)
        return True
    except Exception:
        return False


EXAMPLE_PRESET = u"Averse"


def build_example(preset=EXAMPLE_PRESET):
    """Scène d'exemple (scène neuve déjà ouverte) : un sol et un cube mouillés, éclairés pour que l'eau se
    voie (ciel = reflets dans les flaques, soleil rasant = coat qui brille). Unités : cm.
    Retour : (shaders mouillés, caméra)."""
    if not ensure_arnold():
        return [], None
    _try_set("defaultRenderGlobals.currentRenderer", "arnold", type="string")
    # sol : 20 m x 20 m, béton/asphalte gris foncé, assez rugueux pour que les flaques tranchent
    sol = cmds.polyPlane(name="sol_geo", width=2000, height=2000, subdivisionsX=20, subdivisionsY=20)[0]
    sol_sh, sol_sg = _demo_shader(cmds, "sol_SH", (0.18, 0.18, 0.17), 0.65)
    cmds.sets(sol, edit=True, forceElement=sol_sg)
    # cube : 2 m, posé au sol, enduit clair (les taches et les coulures se lisent mieux sur du clair)
    cube = cmds.polyCube(name="cube_geo", width=200, height=200, depth=200)[0]
    cmds.xform(cube, translation=(0, 100, 0))
    cube_sh, cube_sg = _demo_shader(cmds, "cube_SH", (0.62, 0.58, 0.52), 0.55)
    cmds.sets(cube, edit=True, forceElement=cube_sg)
    # ciel : remplit et donne les reflets (sans lui, l'eau n'a rien à refléter)
    sky = cmds.shadingNode("aiSkyDomeLight", asLight=True, name="ciel_lgt")
    sky_s = (cmds.listRelatives(sky, shapes=True, fullPath=True) or [sky])[0]
    _try_set(sky_s + ".intensity", 0.8)
    _try_set(sky_s + ".color", 0.75, 0.82, 1.0, type="double3")     # ciel couvert, un peu froid
    # soleil : rasant et chaud, ombre douce ; c'est lui qui fait briller le coat mouillé
    sun = cmds.directionalLight(name="soleil_lgtShape", intensity=3.0, rgb=(1.0, 0.9, 0.78))
    sun_t = (cmds.listRelatives(sun, parent=True) or [sun])[0]
    cmds.xform(sun_t, rotation=(-25, 145, 0))
    _try_set(sun + ".aiAngle", 3.0)
    # caméra basse, face au soleil : le contre-jour fait ressortir les flaques et l'eau du cube
    cam, cam_s = cmds.camera(name="exemple_cam", focalLength=35)
    cmds.xform(cam, translation=(420, 140, 520), rotation=(-9, 39, 0))
    _try_set(cam_s + ".renderable", True)
    _try_set("perspShape.renderable", False)
    # qualité de rendu propre sans être lente
    _try_set("defaultArnoldRenderOptions.AASamples", 5)
    _try_set("defaultArnoldRenderOptions.GISpecularSamples", 3)
    _try_set("defaultResolution.width", 1280)
    _try_set("defaultResolution.height", 720)
    _try_set("defaultResolution.deviceAspectRatio", 1280.0 / 720.0)
    # pluie : coulures par objet (chaque objet coule depuis SON sommet) ; contact au sol = calque d'occlusion
    # (l'eau stagne là où le cube touche le sol) ; relief des flaques sur le SOL seulement, pas sur le cube
    s = dict(PRESETS.get(preset, DEFAULTS))
    s["layers"] = [normalize_layer({"name": u"Contact au sol (l'eau stagne)", "type": "ao", "mode": "add",
                                    "invert": True, "opacity": 0.9, "distance": 40.0})]
    cmds.select(sol, replace=True)
    wet_selection(dict(s, puddle_bump_on=True, puddle_bump=0.35), leaks_per="object")
    cmds.select(cube, replace=True)
    wet_selection(dict(s, puddle_bump_on=False), leaks_per="object")
    cmds.select(clear=True)
    try:
        cmds.lookThru(cam)
    except Exception:
        pass
    return [sol_sh, cube_sh], cam


def show():
    from jerem_toolbox.core.qt import QtCore, QtWidgets
    from jerem_toolbox.ui.widgets import ToolDialog, big_button, button, label, row

    class Wetness(ToolDialog):
        TOOL_ID = "wetness"
        DEFAULT_SIZE = (500, 820)

        def build(self, layout):
            self.controls = {}
            s = read_settings() if cmds.objExists(PREFIX + "amount") else dict(DEFAULTS)

            self.scale = QtWidgets.QComboBox()
            for txt, val in SCALE_PRESETS:
                self.scale.addItem(txt, val)
            cur = s.get("world_scale", 1.0)
            idx = min(range(len(SCALE_PRESETS)), key=lambda i: abs(SCALE_PRESETS[i][1] - cur))
            self.scale.setCurrentIndex(idx)
            self.scale.setToolTip(u"Échelle de la géométrie. Si les taches et coulures sont "
                                  u"énormes ou minuscules, la scène est sans doute importée "
                                  u"à une autre échelle (Blender, Houdini, Unreal : mètres).")
            self.scale.currentIndexChanged.connect(lambda *_: self._live())
            layout.addLayout(row(label(u"Échelle de la scène", "dim", False), self.scale))
            self.space = QtWidgets.QComboBox()
            for k, t in SPACES:
                self.space.addItem(t, k)
            self.space.setCurrentIndex(max(0, self.space.findData(s.get("space", DEFAULT_SPACE))))
            self.space.setToolTip(u"Monde : un seul motif continu sur toute la scène, la pluie coule vers le "
                                  u"sol (conseillé pour le set dress).\n"
                                  u"Objet : chaque bâtiment a SON motif, et les étirements tournent avec lui "
                                  u"(deux bâtiments tournés à 90° ont le même rendu). Le haut reste le ciel et "
                                  u"la taille reste celle du monde : agrandir ou coucher l'objet ne change rien."
                                  u"\nAprès avoir déplacé ou tourné un objet : [Coulures : recalculer].")
            self.space.currentIndexChanged.connect(lambda *_: self._live())
            layout.addLayout(row(label(u"Repère de la pluie", "dim", False), self.space))
            # météos réalistes : un clic = tous les réglages (le relief des flaques reste ton choix par objet)
            meteo = QtWidgets.QWidget()
            from jerem_toolbox.ui.widgets import FlowLayout
            fl = FlowLayout(meteo, spacing=4)
            self.meteo_group = QtWidgets.QButtonGroup(self)
            self.meteo_group.setExclusive(True)
            self.meteo_btns = {}
            for name in METEOS:
                b = QtWidgets.QPushButton(name)
                b.setCheckable(True)
                b.setCursor(QtCore.Qt.PointingHandCursor)
                b.setToolTip(u"Météo « %s » : charge tous les réglages (curseurs, calques). Ctrl+Z pour revenir."
                             % name)
                b.clicked.connect(lambda *_a, n=name: self._meteo(n))
                self.meteo_group.addButton(b)
                fl.addWidget(b)
                self.meteo_btns[name] = b
            from jerem_toolbox.ui import style as _style
            meteo.setStyleSheet("QPushButton:checked{background:%s;color:#1B1B1B;border:1px solid %s;"
                                "font-weight:bold;}" % (_style.C["accent"], _style.C["accent"]))
            layout.addWidget(label(u"Météo", "dim", False))
            layout.addWidget(meteo)
            self.preset = QtWidgets.QComboBox()
            self.preset.setToolTip(u"Toutes les ambiances, les tiennes comprises (JSON, à partager).")
            self._fill_presets()
            self.preset.activated.connect(lambda *_: self._load_preset())
            layout.addLayout(row(label(u"Preset", "dim", False), self.preset,
                                 button(u"Sauver...", self._save_preset, kind="flat",
                                        tip=u"Garde les curseurs actuels sous un nom."),
                                 button(u"Suppr.", self._delete_preset, kind="flat",
                                        tip=u"Supprime un preset à toi (pas ceux fournis).")))
            self.per = QtWidgets.QComboBox()
            self.per.addItem(u"Coulures depuis le haut de chaque élément sélectionné", "group")
            self.per.addItem(u"Coulures depuis le haut de chaque mesh", "object")
            self.per.addItem(u"Pas de coulures", None)
            leak_src = QtWidgets.QWidget()                         # déplacé dans « Réglages avancés »
            leak_v = QtWidgets.QVBoxLayout(leak_src)
            leak_v.setContentsMargins(0, 0, 0, 0)
            leak_v.addWidget(self.per)
            self.tex = QtWidgets.QLineEdit()
            self.tex.setPlaceholderText(u"Texture de coulures (optionnel) - vide = bruit procédural")
            if cmds.objExists(PREFIX + "leakTexture"):
                self.tex.setText(cmds.getAttr(PREFIX + "leakTexture.fileTextureName") or "")
            leak_v.addLayout(row(self.tex, button(u"...", self._pick_tex, kind="flat"),
                                 button(u"Appliquer", self._apply_tex, kind="flat",
                                        tip=u"Change la source des stries sur le réseau existant.")))
            self._leak_src = leak_src
            layout.addWidget(big_button(u"MOUILLER LA SÉLECTION", self._wet,
                                        tip=u"Ajoute la pluie aux shaders de l'asset sélectionné."))
            layout.addLayout(row(button(u"Sécher la sélection", lambda: self._dry(False),
                                        tip=u"Restaure exactement les shaders d'origine."),
                                 button(u"Tout sécher", lambda: self._dry(True), kind="danger")))

            scroll = QtWidgets.QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
            host = QtWidgets.QWidget()
            v = QtWidgets.QVBoxLayout(host)
            v.setContentsMargins(0, 0, 4, 0)
            self.advanced_rows = []
            adv = QtWidgets.QCheckBox(u"Réglages avancés")
            adv.setToolTip(u"Affiche tous les réglages. Les valeurs conseillées sont à droite de chaque curseur.")
            v.addWidget(adv)
            for title, sliders in SECTIONS:
                box = QtWidgets.QGroupBox(title)
                g = QtWidgets.QGridLayout(box)
                g.setColumnStretch(1, 1)
                for r, (key, text, lo, hi, tip, rec, is_adv) in enumerate(sliders):
                    widgets = self._slider(g, r, key, text, lo, hi, tip, s, rec)
                    if is_adv:
                        self.advanced_rows.extend(widgets)
                if title == u"Flaques":
                    self.bump_cb = QtWidgets.QCheckBox(u"Relief dans les flaques (sur la sélection)")
                    self.bump_cb.setToolTip(
                        u"Décoché par défaut : tes assets restent sans bump au rendu. Coche-le pour le SOL : "
                        u"les flaques prennent un relief, seulement sur les faces tournées vers le haut. "
                        u"S'applique aux objets mouillés sélectionnés, et à ceux que tu mouilles ensuite.")
                    self.bump_cb.toggled.connect(self._bump_toggled)
                    g.addWidget(self.bump_cb, len(sliders), 0, 1, 3)
                v.addWidget(box)
            src_box = QtWidgets.QGroupBox(u"Coulures : source")
            QtWidgets.QVBoxLayout(src_box).addWidget(self._leak_src)
            v.addWidget(src_box)
            self.advanced_rows.append(src_box)
            for w_ in self.advanced_rows:
                w_.setVisible(False)
            adv.toggled.connect(lambda on: [w_.setVisible(on) for w_ in self.advanced_rows])
            scroll.setWidget(host)
            tabs = QtWidgets.QTabWidget()
            tabs.addTab(scroll, u"Base : taches, flaques, coulures")
            tabs.addTab(self._layers_tab(), u"Calques (illimités)")
            layout.addWidget(tabs, 1)

            prev = QtWidgets.QGroupBox(u"Voir le masque au rendu (IPR Arnold)")
            ph = QtWidgets.QHBoxLayout(prev)
            for txt, comp in ((u"Final", "final"), (u"Couleurs", "colors"), (u"Taches", "blotches"),
                              (u"Flaques", "puddles"), (u"Coulures", "leaks")):
                ph.addWidget(button(txt, lambda c=comp: self._preview(c), kind="flat",
                                    tip=u"Rouge = taches, vert = coulures, bleu = flaques." if comp == "colors"
                                    else None))
            ph.addWidget(button(u"Retour aux shaders", lambda: self._preview(None), kind="primary"))
            layout.addWidget(prev)
            layout.addLayout(row(button(u"Coulures : recalculer", self._resource,
                                        kind="flat", tip=u"Sélection : nouvelle source des "
                                                         u"coulures. Rien de sélectionné : toute "
                                                         u"la scène. Utile seulement si la "
                                                         u"géométrie elle-même a changé."),
                                 button(u"Coulures : retirer", self._clear_leaks, kind="flat"),
                                 button(u"Défauts", self._defaults, kind="flat")))
            self._refresh_status()

        # ------------------------------------------------------ calques (v0.11)
        def _layers_tab(self):
            w = QtWidgets.QWidget()
            v = QtWidgets.QVBoxLayout(w)
            v.addWidget(label(u"Par-dessus la base, dans l'ordre de la liste : textures perso, bruits, pente, "
                              u"hauteur, occlusion (AO). Chacun ajoute, soustrait, multiplie ou s'ajoute en douceur (écran), "
                              u"avec son opacité. Autant de calques que tu veux.", "faint"))
            self.layers = get_layers()
            self.layer_list = QtWidgets.QListWidget()
            self.layer_list.setMaximumHeight(110)
            self.layer_list.currentRowChanged.connect(lambda *_: self._layer_pick())
            self.layer_list.itemChanged.connect(self._layer_toggled)
            v.addWidget(self.layer_list)
            add = button(u"+ Calque", None, kind="primary", tip=u"Choisis le type de calque.")
            menu = QtWidgets.QMenu(add)
            for txt, key, extra in LAYER_MENU:
                menu.addAction(txt).triggered.connect(lambda *_, k=key, e=extra: self._layer_add(k, e))
            add.setMenu(menu)
            v.addLayout(row(add, button(u"Dupliquer", self._layer_dup, kind="flat"),
                            button(u"↑", lambda: self._layer_move(-1), kind="flat"),
                            button(u"↓", lambda: self._layer_move(1), kind="flat"),
                            button(u"Retirer", self._layer_remove, kind="flat"), None))
            box = QtWidgets.QGroupBox(u"Réglages du calque")
            self.lform = QtWidgets.QFormLayout(box)
            self.lform.setVerticalSpacing(8)
            self.lform.setFieldGrowthPolicy(QtWidgets.QFormLayout.AllNonFixedFieldsGrow)
            lscroll = QtWidgets.QScrollArea()                     # jamais de champs écrasés
            lscroll.setWidgetResizable(True)
            lscroll.setFrameShape(QtWidgets.QFrame.NoFrame)
            lscroll.setWidget(box)
            v.addWidget(lscroll, 1)
            self._layer_timer = QtCore.QTimer(self)
            self._layer_timer.setSingleShot(True)
            self._layer_timer.timeout.connect(self._layers_apply)
            self._layers_fill()
            return w

        def _layers_fill(self, select=None):
            self.layer_list.blockSignals(True)
            self.layer_list.clear()
            modes, types = dict(LAYER_MODES), dict(LAYER_TYPES)
            for i, lay in enumerate(self.layers):
                it = QtWidgets.QListWidgetItem(u"%d. %s  ·  %s  ·  %s  ·  %d %%" % (
                    i + 1, lay["name"], types[lay["type"]], modes[lay["mode"]], round(lay["opacity"] * 100)))
                it.setFlags(it.flags() | QtCore.Qt.ItemIsUserCheckable)
                it.setCheckState(QtCore.Qt.Checked if lay["enabled"] else QtCore.Qt.Unchecked)
                self.layer_list.addItem(it)
            self.layer_list.blockSignals(False)
            if self.layers:
                self.layer_list.setCurrentRow(min(select if select is not None else 0, len(self.layers) - 1))
            self._layer_pick()

        def _layer_toggled(self, it):
            r = self.layer_list.row(it)
            if 0 <= r < len(self.layers):
                self.layers[r]["enabled"] = it.checkState() == QtCore.Qt.Checked
                self._layers_changed(refill=False)

        def _layers_changed(self, refill=True):
            if refill:
                self._layers_fill(self.layer_list.currentRow())
            self._layer_timer.start(300)

        def _layers_apply(self):
            try:
                n = set_layers(self.layers)
                self.status(u"%d calque(s) actif(s) sur la pluie. Ctrl+Z pour annuler." % n, "ok")
            except Exception as e:  # noqa - ne jamais casser la fenêtre
                self.status(u"Calques : %s" % e, "error")

        def _layer_add(self, kind, extra=None):
            lay = normalize_layer(dict({"type": kind, "name": u"%s %d" % (dict(LAYER_TYPES)[kind], len(self.layers) + 1)},
                                       **(extra or {})))
            if kind == "texture":
                p = cmds.fileDialog2(fileMode=1, caption=u"Texture du calque (blanc = mouillé)",
                                     fileFilter="Images (*.png *.jpg *.jpeg *.exr *.tif *.tiff *.tx *.tga)")
                if not p:
                    return
                lay["path"] = p[0]
                lay["name"] = p[0].replace("\\", "/").split("/")[-1].rsplit(".", 1)[0]
            self.layers.append(lay)
            self._layers_fill(len(self.layers) - 1)
            self._layers_changed(refill=False)

        def _layer_dup(self):
            r = self.layer_list.currentRow()
            if 0 <= r < len(self.layers):
                self.layers.insert(r + 1, dict(self.layers[r], name=self.layers[r]["name"] + u" copie"))
                self._layers_fill(r + 1)
                self._layers_changed(refill=False)

        def _layer_move(self, d):
            r = self.layer_list.currentRow()
            if 0 <= r < len(self.layers) and 0 <= r + d < len(self.layers):
                self.layers[r], self.layers[r + d] = self.layers[r + d], self.layers[r]
                self._layers_fill(r + d)
                self._layers_changed(refill=False)

        def _layer_remove(self):
            r = self.layer_list.currentRow()
            if 0 <= r < len(self.layers):
                del self.layers[r]
                self._layers_fill(max(0, r - 1))
                self._layers_changed(refill=False)

        def _layer_pick(self):
            """Réglages du calque : nom, mode, opacité, LE réglage principal du type, falloff.
            Le reste (étirements, projection, canal, forme, inversion...) derrière « Avancé »."""
            while self.lform.rowCount():
                self.lform.removeRow(0)
            r = self.layer_list.currentRow()
            if not (0 <= r < len(self.layers)):
                self.lform.addRow(label(u"Ajoute un calque avec [+ Calque].", "faint"))
                return
            lay = self.layers[r]

            def setter(key, cast=lambda x: x, refill=False):
                def fn(val):
                    lay[key] = cast(val)
                    self._layers_changed(refill=refill)
                return fn

            def rec(widget, value, txt=None):
                """Ajoute « conseillé » à droite d'un champ (clic = appliquer)."""
                b_ = button(txt or (u"%g" % value), lambda: widget.setValue(value), kind="flat",
                            tip=u"Valeur conseillée : clic pour l'appliquer.")
                b_.setFixedWidth(52)
                return row(widget, b_)

            name = QtWidgets.QLineEdit(lay["name"])
            name.editingFinished.connect(lambda: setter("name", refill=True)(name.text().strip() or u"Calque"))
            self.lform.addRow(u"Nom", name)
            mode = QtWidgets.QComboBox()
            for k, t in LAYER_MODES:
                mode.addItem(t, k)
            mode.setCurrentIndex(max(0, mode.findData(lay["mode"])))
            mode.activated.connect(lambda *_: setter("mode", refill=True)(mode.currentData()))
            self.lform.addRow(u"Mode", mode)
            op = self._num(lay["opacity"], 0, 1, 0.05, setter("opacity", float, True))
            self.lform.addRow(u"Opacité", rec(op, 1.0))
            kind = lay["type"]
            if kind == "texture":
                path = QtWidgets.QLineEdit(lay["path"])
                path.editingFinished.connect(lambda: setter("path")(path.text().strip()))
                self.lform.addRow(u"Texture", row(path, button(u"...", lambda: self._pick_layer_tex(
                    path, setter("path")), kind="flat")))
                sc = self._num(lay["scale"], 0.01, 1000, 0.1, setter("scale", float))
                self.lform.addRow(u"Échelle (x 100 unités)", rec(sc, 1.0))
            elif kind == "noise":
                sc = self._num(lay["scale"], 0.01, 100, 0.1, setter("scale", float))
                self.lform.addRow(u"Taille (x 100 unités)", rec(sc, 1.0))
            elif kind == "ao":
                di = self._num(lay["distance"], 0.1, 100000, 5.0, setter("distance", float))
                di.setToolTip(u"Jusqu'où l'occlusion cherche un obstacle (unités de scène). "
                              u"Petit = seulement les creux serrés ; grand = tout l'abri d'un balcon.")
                self.lform.addRow(u"Distance (unités)", rec(di, 50.0))
                spr = self._num(lay["spread"], 0.0, 1.0, 0.05, setter("spread", float))
                spr.setToolTip(u"Ouverture du cône : 1 = toute la demi-sphère, plus bas = plus serré.")
                self.lform.addRow(u"Étalement", rec(spr, 0.8))
            thr, fall = range_to_edge(lay["low"], lay["high"])
            unit = kind == "height"
            big = 100000 if unit else 1

            def set_edge(t=None, f=None):
                t0, f0 = range_to_edge(lay["low"], lay["high"])
                lay["low"], lay["high"] = edge_to_range(t0 if t is None else t, f0 if f is None else f)
                self._layers_changed(refill=False)

            if kind in ("height", "slope"):
                th = self._num(thr, -big, big, 1.0 if unit else 0.05, lambda v: set_edge(t=float(v)))
                self.lform.addRow(u"Hauteur du bord (unités)" if unit else u"Seuil de pente",
                                  rec(th, 30.0 if unit else 0.65))
            fa = self._num(fall, 0.0, big * 2, 1.0 if unit else 0.05, lambda v: set_edge(f=float(v)))
            self.lform.addRow(u"Falloff (bord)" + (u" (unités)" if unit else u""), rec(fa, 40.0 if unit else 0.3))
            # ------------------------------------------------ avancé
            adv = QtWidgets.QCheckBox(u"Avancé")
            self.lform.addRow(u"", adv)
            rows = []

            def add(lab, w):
                self.lform.addRow(lab, w)
                rows.append(w)
                rows.append(self.lform.labelForField(w))

            if kind in ("texture", "noise"):
                add(u"Étirement X", self._num(lay["stretch_x"], 0.05, 50, 0.1, setter("stretch_x", float)))
                add(u"Étirement Y", self._num(lay["stretch_y"], 0.05, 50, 0.1, setter("stretch_y", float)))
                add(u"Seuil du contour", self._num(thr, 0, 1, 0.05, lambda v: set_edge(t=float(v))))
            if kind == "texture":
                proj = QtWidgets.QComboBox()
                proj.addItem(u"Triplanaire (sans UV)", "triplanar")
                proj.addItem(u"UV de l'objet", "uv")
                proj.setCurrentIndex(max(0, proj.findData(lay["projection"])))
                proj.activated.connect(lambda *_: setter("projection")(proj.currentData()))
                add(u"Projection", proj)
                ch = QtWidgets.QComboBox()
                for k, t in (("lum", u"Luminance"), ("r", u"Rouge"), ("g", u"Vert"), ("b", u"Bleu"), ("a", u"Alpha (UV)")):
                    ch.addItem(t, k)
                ch.setCurrentIndex(max(0, ch.findData(lay["channel"])))
                ch.activated.connect(lambda *_: setter("channel")(ch.currentData()))
                add(u"Canal", ch)
            if kind == "ao":
                add(u"Échantillons", self._num(lay["samples"], 1, 10, 1, setter("samples", int), dec=0))
            if kind == "noise":
                add(u"Octaves", self._num(lay["octaves"], 1, 8, 1, setter("octaves", int), dec=0))
                add(u"Distorsion", self._num(lay["distortion"], 0, 5, 0.1, setter("distortion", float)))
            add(u"Forme du contour", self._num(lay["bias"], 0.01, 0.99, 0.05, setter("bias", float)))
            inv = QtWidgets.QCheckBox(u"Inverser (blanc <-> noir)")
            inv.setChecked(lay["invert"])
            inv.toggled.connect(lambda v: setter("invert", bool)(v))
            add(u"", inv)
            for w_ in rows:
                if w_ is not None:
                    w_.setVisible(False)
            adv.toggled.connect(lambda on: [w_.setVisible(on) for w_ in rows if w_ is not None])

        def _num(self, value, lo, hi, step, fn, dec=3):
            sp = QtWidgets.QDoubleSpinBox() if dec else QtWidgets.QSpinBox()
            sp.setRange(lo, hi)
            if dec:
                sp.setDecimals(dec)
                sp.setSingleStep(step)
            sp.setValue(value)
            sp.valueChanged.connect(lambda *_a, sp=sp: fn(sp.value()))   # v0.27.1 : relit le widget
            return sp

        def _pick_layer_tex(self, edit, fn):
            p = cmds.fileDialog2(fileMode=1, caption=u"Texture du calque",
                                 fileFilter="Images (*.png *.jpg *.jpeg *.exr *.tif *.tiff *.tx *.tga)")
            if p:
                edit.setText(p[0])
                fn(p[0])

        def _slider(self, g, r, key, text, lo, hi, tip, s, rec=None):
            lb = label(text, wrap=False)
            lb.setToolTip(tip)
            sl = QtWidgets.QSlider(QtCore.Qt.Horizontal)
            sl.setRange(0, 1000)
            sl.setToolTip(tip)
            sp = QtWidgets.QDoubleSpinBox()
            sp.setRange(lo, hi)
            sp.setDecimals(3)
            sp.setSingleStep((hi - lo) / 100.0)
            sp.setValue(min(max(s.get(key, DEFAULTS[key]), lo), hi))
            sl.setValue(int((sp.value() - lo) / (hi - lo) * 1000))
            # v0.27.1 : les slots relisent les widgets ; un glissé = un seul Ctrl+Z
            sl.valueChanged.connect(lambda *_a, sp=sp, sl=sl, lo=lo, hi=hi:
                                    sp.setValue(lo + (hi - lo) * sl.value() / 1000.0))
            sp.valueChanged.connect(lambda *_a, sp=sp, sl=sl, lo=lo, hi=hi: (
                sl.blockSignals(True), sl.setValue(int(round((sp.value() - lo) / (hi - lo) * 1000))),
                sl.blockSignals(False), self._live()))
            sl.sliderPressed.connect(self._drag_start)
            sl.sliderReleased.connect(self._drag_end)
            g.addWidget(lb, r, 0)
            g.addWidget(sl, r, 1)
            g.addWidget(sp, r, 2)
            self.controls[key] = sp
            widgets = [lb, sl, sp]
            if rec is not None:
                rb = button(u"↺ %g" % rec, lambda sp=sp, rec=rec: sp.setValue(rec), kind="flat",
                            tip=u"Valeur conseillée : clic pour l'appliquer.")
                rb.setFixedWidth(58)
                g.addWidget(rb, r, 3)
                widgets.append(rb)
            return widgets

        def _bump_toggled(self, on):
            shaders = [x for x in shaders_from_selection() if x in wet_shaders()]
            if not shaders:
                self.status(u"Relief des flaques %s pour les prochains objets mouillés (aucun objet mouillé "
                            u"sélectionné)." % (u"activé" if on else u"désactivé"), "info")
                return
            with undo_chunk("wetPuddleBump"):
                n = sum(1 for x in shaders if set_puddle_bump(x, on, self.settings()["puddle_bump"]))
            self.status(u"Relief des flaques %s sur %d shader(s). Ctrl+Z pour annuler." % (
                u"ajouté" if on else u"retiré", n), "ok")

        def settings(self):
            s = {k: sp.value() for k, sp in self.controls.items()}
            s["puddle_bump_on"] = bool(getattr(self, "bump_cb", None) and self.bump_cb.isChecked())
            s["world_scale"] = self.scale.currentData()
            s["space"] = self.space.currentData()
            return s

        def _live(self):
            if getattr(self, "_loading", False):
                return
            try:
                if getattr(self, "_drag", False):
                    apply_settings(self.settings())
                else:
                    with undo_chunk("wetTune"):
                        apply_settings(self.settings())
            except Exception as e:  # noqa : on veut savoir pourquoi, pas un silence
                import traceback
                traceback.print_exc()
                self.status(u"Réglage en direct impossible : %s (détail dans le Script Editor)" % e, "error")

        def closeEvent(self, event):
            self._drag_end()                    # jamais de bloc d'annulation laissé ouvert
            super(Wetness, self).closeEvent(event)

        def _drag_start(self):
            if not getattr(self, "_drag", False):
                cmds.undoInfo(openChunk=True, chunkName="wetTune")
                self._drag = True

        def _drag_end(self):
            if getattr(self, "_drag", False):
                self._drag = False
                cmds.undoInfo(closeChunk=True)

        def _pick_tex(self):
            p = cmds.fileDialog2(fileMode=1, caption=u"Texture de coulures (noir = mouillé)",
                                 fileFilter="Images (*.png *.jpg *.jpeg *.exr *.tif *.tiff *.tx *.webp)")
            if p:
                self.tex.setText(p[0])

        def _apply_tex(self):
            set_leak_texture(self.tex.text().strip())
            self.status(u"Source des coulures : %s" % (self.tex.text().strip() or u"bruit procédural"), "ok")

        def _wet(self):
            wet_selection(self.settings(), self.tex.text().strip(), self.per.currentData())
            self._refresh_status()

        def _dry(self, all_scene):
            dry_selection(all_scene)
            self._refresh_status()

        def _preview(self, comp):
            n = preview_mask(comp)
            if comp and not n:
                self.status(u"Rien à montrer : mouille un asset, ou sélectionne-le, puis réessaie "
                            u"(détail dans le Script Editor).", "error")
            elif comp:
                self.status(u"Aperçu '%s' sur %d shader(s), visible dans l'IPR Arnold%s. [Retour aux shaders] "
                            u"pour revenir." % (comp, n, u" (rouge taches, vert coulures, bleu flaques)"
                                                if comp == "colors" else u""), "warn")
            else:
                self.status(u"Shaders d'origine rebranchés (%d)." % n, "ok")

        def _resource(self):
            if cmds.ls(selection=True, type="transform"):
                n = set_leak_source(None, self.per.currentData() or "group")
            else:
                n = refresh_leak_sources()
            self.status(u"Sommets recalculés sur %d shape(s)." % n, "ok")

        def _clear_leaks(self):
            n = clear_leak_source()
            self.status(u"Coulures retirées (%d attribut(s))." % n, "ok")

        def _fill_presets(self, current=None):
            from jerem_toolbox.core import settings_io
            self.preset.blockSignals(True)
            self.preset.clear()
            self.preset.addItem(u"- choisir -", None)
            for name in sorted(settings_io.load_presets("wetness", PRESETS)):
                self.preset.addItem(name, name)
            if current:
                self.preset.setCurrentIndex(max(0, self.preset.findData(current)))
            self.preset.blockSignals(False)

        def _meteo(self, name):
            i = self.preset.findData(name)
            if i >= 0:
                self.preset.setCurrentIndex(i)
            self._load_preset(name)

        def _load_preset(self, name=None):
            from jerem_toolbox.core import settings_io
            name = name or self.preset.currentData()
            if not name:
                return
            for n, b in getattr(self, "meteo_btns", {}).items():     # la météo choisie reste allumée
                b.setChecked(n == name)
            values = settings_io.load_presets("wetness", PRESETS).get(name, {})
            if "layers" in values:
                self.layers = [normalize_layer(l) for l in values["layers"]]
                self._layers_fill()
                self._layers_changed(refill=False)
            self._loading = True                     # un seul recalcul a la fin
            try:
                for k, sp in self.controls.items():
                    if k in values:
                        sp.setValue(float(values[k]))
                if "world_scale" in values:
                    self.scale.setCurrentIndex(min(range(len(SCALE_PRESETS)), key=lambda i: abs(
                        SCALE_PRESETS[i][1] - values["world_scale"])))
                if values.get("space") in dict(SPACES):
                    self.space.setCurrentIndex(self.space.findData(values["space"]))
            finally:
                self._loading = False
            self._live()
            self.status(u"Preset « %s » chargé." % name, "ok")

        def _save_preset(self):
            from jerem_toolbox.core import settings_io
            name, ok = QtWidgets.QInputDialog.getText(self, u"Sauver le preset", u"Nom du preset :")
            name = (name or u"").strip()
            if not ok or not name:
                return
            path = settings_io.save_preset("wetness", name, dict(self.settings(), layers=self.layers))
            self._fill_presets(name)
            self.status(u"Preset « %s » sauvé (%s)." % (name, path), "ok")

        def _delete_preset(self):
            from jerem_toolbox.core import settings_io
            name = self.preset.currentData()
            if name and settings_io.delete_preset("wetness", name):
                self._fill_presets()
                self.status(u"Preset « %s » supprimé." % name, "ok")
            else:
                self.status(u"Seuls tes presets peuvent être supprimés.", "info")

        def _defaults(self):
            for k, sp in self.controls.items():
                sp.setValue(DEFAULTS[k])
            self.scale.setCurrentIndex(0)
            self.space.setCurrentIndex(self.space.findData(DEFAULT_SPACE))

        def _refresh_status(self):
            n = len(wet_shaders())
            self.status(u"%d shader(s) mouillé(s) dans la scène." % n, "ok" if n else "info")

    return Wetness.launch()
