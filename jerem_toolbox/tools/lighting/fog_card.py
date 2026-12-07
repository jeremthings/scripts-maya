# -*- coding: utf-8 -*-
"""
Fog Card - des nappes de brume sur des planes (la logique de la fog card EasyFog d'Unreal), pour Arnold.

Ingéré depuis l'outil Fog Card 1.7 de Jérémie (EasyFogMaya/scripts/fogcard.py) : le MOTEUR est repris
tel quel (réseau de shader, lumières dans la brume, industries, lueur, mise à jour des vieilles cartes) ;
la fenêtre cmds est remplacée par une fenêtre Qt de la toolbox (un clic = un Ctrl+Z, la liste suit la
sélection, les curseurs règlent en direct).

LES TEXTURES ne sont PAS dans la toolbox : celles d'EasyFog viennent d'un pack Unreal (licence du pack,
dépôt public). L'outil lit le dossier choisi dans la fenêtre (la « racine », qui contient textures/),
mémorisé dans Maya (même réglage que l'outil d'origine : un dossier déjà réglé est repris). Sans
textures, « Créer des textures de secours » écrit des bruits, une flowmap, un masque de bord et une forme
de brume générés ici (aucun fichier tiers), dans Documents/maya/jerem_toolbox/fog_card/.

Ce que fait une carte (même logique que M_BP_EasyFog) :

  opacité   = map d'opacité (la FORME) lue DEUX fois, décalée par la flowmap à deux phases, mélangées :
              c'est ce qui anime le CONTOUR de la nappe
            x Fog Density x fondu au contact du décor (AO le long du rayon caméra) x fondu près de la
              caméra x fondu rasant x masque de bord x vent x détail (bruit à sa taille, 1.7)
  normale   = la _N de la forme, lue aux MÊMES UV que l'opacité
  couleur   = CheapContrast(Base Color Map) x intensité x teinte ; émission + lueur
  lumières  = les vraies lumières Arnold éclairent la carte (diffus + translucence).

Les réglages vivent sur le TRANSFORM de la carte (Channel Box > Extra Attributes pour le reste) ; le
temps est lu par une expression : le contour bouge tout seul, en lecture comme au rendu batch.
"""
from __future__ import print_function

import math
import os
import random
import struct

import maya.cmds as cmds

VERSION = "1.7 (toolbox)"
OPTVAR = "fogCardRacine"
OPTVAR_FORME = "fogCardForme"
MARQUEUR = "fogCardTool"
TRACE_SET = "fogcard"
# pas de .tx : Arnold en ecrit un a cote de chaque texture (autotx), le menu les montrait en double
EXTENSIONS = (".tga", ".png", ".exr", ".tif", ".tiff", ".jpg", ".jpeg", ".hdr")



def _racine_defaut():
    """Sans dossier réglé : Documents/maya/jerem_toolbox/fog_card (les textures de secours y vont)."""
    from jerem_toolbox.core import prefs
    return os.path.join(prefs.user_dir(), "fog_card").replace("\\", "/")


# les textures par defaut du materiau Unreal (par NOM de fichier, cherchees sous textures/)
TEXTURES_DEFAUT = {
    "opacityMap": "T_smoothCloudsNoise_01_D",
    "baseColorMap": "T_smoothCloudsNoise_02_D",
    "phaseMap": "T_smoothCloudsNoise_02_D",
    "flowMap": "T_Flowmap_04_Generic",
    "normalMap": "T_normalProxy_N",
    "borderMap": "System/T_borderMask",             # il y en a un autre, vert, sous System/Flowmaps/
}
LARGEUR_DEFAUT = 300.0                              # cm : une nappe, pas un mur
# textures de remplacement (textures/_provisoires/, textures_provisoires.py) : le repli si une vraie manque
PROVISOIRES = {
    "opacityMap": "P_nuages_01", "baseColorMap": "P_nuages_02", "phaseMap": "P_nuages_02",
    "flowMap": "P_flow", "normalMap": "", "borderMap": "P_bord",
}
# la couleur rendue quand la texture manque : la carte reste lisible
MANQUANTE = {
    "opacityMap": (1.0, 1.0, 1.0), "baseColorMap": (1.0, 1.0, 1.0), "phaseMap": (0.0, 0.0, 0.0),
    "flowMap": (0.5, 0.5, 0.5), "normalMap": (0.5, 0.5, 1.0), "borderMap": (1.0, 1.0, 1.0),
}

# (attribut, type, defaut, min, max, nom affiche). Defauts = ceux du materiau Unreal, sauf :
# fadingDistance (sens different, voir LISEZMOI), le flow V (repere UV de Maya), normalIntensity
# (0 dans Unreal : la normale ne se voyait pas ; 1 depuis la 1.3) et glowDecay (1.3).
REGLAGES = [
    ("opacityMap", "string", "", None, None, "Opacity Map"),
    ("fogDensity", "double", 1.0, 0.0, 20.0, "Fog Density"),
    ("animate", "bool", True, None, None, "Animate"),
    ("timeOffset", "double", 0.0, None, None, "Time Offset"),
    ("flowMap", "string", "", None, None, "Flow Map"),
    ("phaseMap", "string", "", None, None, "Phase Noise Map"),
    ("flowTiling", "double", 1.0, 0.0, 20.0, "Flow Map Tiling"),
    # 1.4 (sa remarque du 20/10 : « c'est normal que la deformation deforme le fog ? une sensation de deplacement,
    # mais ca ne se deplace pas vraiment ») : 1 poussait la forme jusqu'a une LARGEUR DE CARTE par cycle -> 0.2
    ("flowIntensity", "double", 0.2, 0.0, 10.0, "Flow Map Intensity"),
    ("flowSpeed", "double", 0.3, 0.0, 5.0, "Flow Map Speed"),
    ("flowDirection", "double", 0.0, 0.0, 1.0, "Flow Map Direction"),
    ("flowInvertV", "bool", True, None, None, "Flow Invert V"),
    ("baseColorMap", "string", "", None, None, "Base Color Map"),
    ("baseColorContrast", "double", 0.0, -1.0, 2.0, "Base Color Contrast"),
    ("baseColorIntensity", "double", 1.0, 0.0, 10.0, "Base Color Intensity"),
    ("tint", "color", (1.0, 1.0, 1.0), None, None, "Base Color Tint"),
    # 1.5 (sa remarque du 20/10 : « on ne ressent pas la normale dans les nuages ») : l'emission (1 dans Unreal)
    # eclairait la nappe A PLAT et noyait l'eclairage, donc la normale -> 0.3
    # toolbox : 0.1 (au lieu de 0.3) : la nappe prend surtout l'éclairage AMBIANT de la scène
    ("emissiveIntensity", "double", 0.1, 0.0, 20.0, "Emissive Intensity"),
    ("useAtmosphere", "double", 0.0, 0.0, 1.0, "Use Atmosphere Color"),
    ("atmosphereColor", "color", (1.0, 1.0, 1.0), None, None, "Atmosphere Color"),
    ("translucency", "double", 0.5, 0.0, 1.0, "Translucency"),
    # toolbox : combien la nappe prend les VRAIES lumières (ciel, soleil, area...) : le poids du diffus
    ("sceneLight", "double", 1.0, 0.0, 2.0, "Scene Light"),
    ("normalMap", "string", "", None, None, "Normal Map"),
    ("normalIntensity", "double", 1.0, 0.0, 1.0, "Normal Intensity"),
    ("textureSoftness", "long", 2, 0, 6, "Texture Softness"),
    ("geoFade", "bool", True, None, None, "Geometry Fade"),
    ("fadingDistance", "double", 100.0, 0.0, 10000.0, "Fading Distance"),
    ("fadeSpread", "double", 0.5, 0.0, 1.0, "Fade Spread"),
    ("fadeSamples", "long", 3, 1, 16, "Fade Samples"),
    ("fadeFlip", "bool", False, None, None, "Fade Flip"),
    ("cameraFadeDistance", "double", 1024.0, 0.0, 100000.0, "Camera Fading Distance"),
    ("viewAngleFade", "double", 0.0, 0.0, 1.0, "View Angle Fade"),
    ("borderMask", "bool", False, None, None, "Border Mask"),
    ("borderMap", "string", "", None, None, "Border Map"),
    ("wind", "bool", False, None, None, "Wind"),
    ("windTiling", "double", 0.02, 0.0, 1.0, "Wind Noise Tiling"),
    ("windSpeedX", "double", 100.0, None, None, "Wind Speed X"),
    ("windSpeedY", "double", 100.0, None, None, "Wind Speed Y"),
    ("windContrast", "double", -8.854681, -20.0, 20.0, "Wind Noise Contrast"),
    ("glowIntensity", "double", 0.0, 0.0, 100.0, "Glow Intensity"),
    ("glowColor", "color", (1.0, 0.8, 0.6), None, None, "Glow Color"),
    ("glowRadius", "double", 100.0, 0.001, 100000.0, "Glow Radius"),
    ("glowDecay", "double", 2.0, 0.0, 4.0, "Glow Decay"),
    ("glowPosition", "double3", (0.0, 0.0, 0.0), None, None, "Glow Position"),
    # 1.4 (« je dois jamais voir la seam de la card ») : la part de la carte qui s'efface a ses bords
    ("edgeFade", "double", 0.15, 0.0, 0.5, "Edge Fade"),
    # 1.7 (sa demande du 20/10 : « un noise de patch autour de l'opacity, a SA taille, qui fasse des patchs qui
    # bougent : la j'ai juste les contours et c'est assez uniforme ») : le DETAIL, un aiNoise lu aux UV du flow
    ("detailStrength", "double", 0.5, 0.0, 1.0, "Detail Strength"),
    ("detailColor", "double", 0.4, 0.0, 1.0, "Detail On Color"),
    ("detailSize", "double", 40.0, 1.0, 1000.0, "Detail Size"),
    ("detailContrast", "double", 0.3, -1.0, 2.0, "Detail Contrast"),
    ("detailDistortion", "double", 0.6, 0.0, 3.0, "Detail Distortion"),
    ("detailEvolve", "double", 0.15, 0.0, 5.0, "Detail Evolve"),
    ("detailDriftX", "double", 0.0, -200.0, 200.0, "Detail Drift X"),
    ("detailDriftY", "double", 8.0, -200.0, 200.0, "Detail Drift Y"),
]
# calcules par l'expression (caches)
INTERNES = [
    ("flowTime", "double"), ("flowTimeHalf", "double"), ("flowUvScale", "double"),
    ("flowMulX", "double"), ("flowMulY", "double"), ("ccMin", "double"), ("ccMax", "double"),
    ("tintScaled", "color"), ("atmosEmit", "color"), ("invCamDist", "double"), ("glowInvR", "double"),
    ("glowEmit", "color"), ("windOffX", "double"), ("windOffZ", "double"), ("windMin", "double"),
    ("windMax", "double"), ("cardWidth", "double"), ("cardHeight", "double"), ("edgeW", "double"),
    ("detailScaleU", "double"), ("detailScaleV", "double"), ("detailOffX", "double"), ("detailOffY", "double"),
    ("detailTime", "double"), ("detailMin", "double"), ("detailMax", "double"),
]

EXPRESSION = """
float $t = {c}.animate ? time : 0;
{c}.flowTime = $t * {c}.flowSpeed + {c}.timeOffset;
{c}.flowTimeHalf = {c}.flowTime + 0.5;
{c}.flowUvScale = 0.5 * {c}.flowTiling;
{c}.flowMulX = 2 * (1 - 2 * {c}.flowDirection) * {c}.flowIntensity;
{c}.flowMulY = 2 * {c}.flowIntensity * ({c}.flowInvertV ? -1 : 1);
{c}.ccMin = -{c}.baseColorContrast;
{c}.ccMax = 1 + {c}.baseColorContrast;
{c}.tintScaledR = {c}.tintR * {c}.baseColorIntensity;
{c}.tintScaledG = {c}.tintG * {c}.baseColorIntensity;
{c}.tintScaledB = {c}.tintB * {c}.baseColorIntensity;
float $l = 0.3 * (0.3 * {c}.atmosphereColorR + 0.59 * {c}.atmosphereColorG + 0.11 * {c}.atmosphereColorB);
{c}.atmosEmitR = 0.75 * 0.3 * {c}.atmosphereColorR + 0.25 * $l;
{c}.atmosEmitG = 0.75 * 0.3 * {c}.atmosphereColorG + 0.25 * $l;
{c}.atmosEmitB = 0.75 * 0.3 * {c}.atmosphereColorB + 0.25 * $l;
{c}.invCamDist = {c}.cameraFadeDistance > 0 ? 1.0 / {c}.cameraFadeDistance : 1000000;
{c}.glowInvR = 1.0 / max({c}.glowRadius, 0.001);
{c}.glowEmitR = {c}.glowColorR * {c}.glowIntensity;
{c}.glowEmitG = {c}.glowColorG * {c}.glowIntensity;
{c}.glowEmitB = {c}.glowColorB * {c}.glowIntensity;
{c}.windOffX = -$t * {c}.windSpeedX * {c}.windTiling;
{c}.windOffZ = -$t * {c}.windSpeedY * {c}.windTiling;
{c}.windMin = -{c}.windContrast;
{c}.windMax = 1 + {c}.windContrast;
{c}.edgeW = max({c}.edgeFade, 0.0005);
float $ds = max({c}.detailSize, 0.01);
{c}.detailScaleU = {c}.cardWidth * {c}.scaleX / $ds;
{c}.detailScaleV = {c}.cardHeight * {c}.scaleY / $ds;
{c}.detailOffX = -$t * {c}.detailDriftX / $ds;
{c}.detailOffY = -$t * {c}.detailDriftY / $ds;
{c}.detailTime = $t * {c}.detailEvolve + {c}.timeOffset;
{c}.detailMin = -{c}.detailContrast;
{c}.detailMax = 1 + {c}.detailContrast;
"""

# Timeline fluide : l'expression est coupée en deux. TEMPS (7 lignes) suit la timeline ; FIXE (le reste :
# couleurs, contraste, lueur, tailles) ne se recalcule que quand un réglage change, plus à chaque image.
def _couper(texte):
    lignes = [l for l in texte.strip().split("\n") if l.strip()]
    du_temps = [l for l in lignes if "$t" in l or "flowTime" in l or l.startswith("float $ds")]
    fixes = [l for l in lignes if l not in du_temps or l.startswith("float $ds")]
    return "\n".join(fixes) + "\n", "\n".join(du_temps) + "\n"


EXPRESSION_FIXE, EXPRESSION_TEMPS = _couper(EXPRESSION)


def poser_expressions(ctl):
    """Les deux expressions de la carte (FIXE évaluée seulement quand un réglage change)."""
    base = ctl.split("|")[-1]
    cmds.expression(name=base + "_reglages", string=EXPRESSION_FIXE.format(c=ctl), alwaysEvaluate=False)
    cmds.expression(name=base + "_temps", string=EXPRESSION_TEMPS.format(c=ctl), alwaysEvaluate=True)


def _expressions_carte(ctl):
    return [e for e in set(cmds.listConnections(ctl, type="expression") or [])
            if any(k in (cmds.expression(e, q=True, string=True) or "") for k in (".flowTime =", ".ccMin ="))]


def alleger(ctl):
    """Une carte d'avant (UNE grosse expression recalculée à chaque image) passe aux deux expressions : la
    timeline redevient fluide, le rendu est identique. Rend True si la carte a changé."""
    vieilles = _expressions_carte(ctl)
    textes = [cmds.expression(e, q=True, string=True) or "" for e in vieilles]
    if len(vieilles) == 1 and ".flowTime =" in textes[0] and ".ccMin =" in textes[0]:
        cmds.delete(vieilles)
        poser_expressions(ctl)
        return True
    return False


# les lumieres qu'on sait relier a la lueur (une position dans l'espace ; pas le soleil ni le dome)
TYPES_LUMIERES = ("pointLight", "spotLight", "areaLight", "volumeLight", "aiAreaLight", "aiPhotometricLight",
                  "aiMeshLight")
# les noeuds que la carte fabrique pour son shader : seuls ceux-la sont refaits par mettre_a_jour()
TYPES_GRAPHE = ("aiStateFloat", "aiStateVector", "aiAdd", "aiSubtract", "aiMultiply", "aiDivide", "aiPow",
                "aiImage", "aiFraction", "aiAbs", "aiAmbientOcclusion", "aiSwitch", "aiLength", "aiClamp",
                "aiFacingRatio", "aiNoise", "aiRange", "aiNormalMap", "aiStandardSurface", "lambert", "file",
                "place2dTexture", "shadingEngine")


# ---------------------------------------------------------------------------
# racine, textures

def racine():
    r = cmds.optionVar(q=OPTVAR) if cmds.optionVar(exists=OPTVAR) else ""
    return r if r else _racine_defaut()


def regler_racine(chemin):
    chemin = os.path.normpath(chemin) if chemin else ""
    cmds.optionVar(sv=(OPTVAR, chemin))
    return chemin


def dossier_textures(r=None):
    """<racine>/textures ; la racine peut AUSSI être le dossier textures lui-même (choisi directement)."""
    r = r or racine()
    if os.path.basename(os.path.normpath(r)).lower() == "textures" or not os.path.isdir(os.path.join(r, "textures")) \
            and any(f.lower().endswith(EXTENSIONS) for f in _lister(r)):
        return r
    return os.path.join(r, "textures")


def _lister(d):
    try:
        return os.listdir(d)
    except OSError:
        return []


def textures(r=None):
    """Les images sous <racine>/textures (liste de chemins, tries par nom)."""
    d = dossier_textures(r)
    out = []
    if os.path.isdir(d):
        for base, dossiers, fichiers in os.walk(d):
            dossiers[:] = [x for x in dossiers if x.lower() != "vignettes"]   # nos vignettes ne sont pas des formes
            for f in fichiers:
                if f.lower().endswith(EXTENSIONS):
                    out.append(os.path.join(base, f).replace("\\", "/"))
    return sorted(out, key=lambda p: os.path.basename(p).lower())


def _morceaux(chemin):
    return os.path.splitext(chemin.replace("\\", "/").lower())[0].split("/")


def trouver(nom, r=None):
    """Une texture par nom -> fichier, ou ''. Accepte « T_x », « System/T_x » ou un chemin existant.
    On compare la FIN du chemin, du plus long au plus court ; a egalite, le chemin le plus court
    gagne (T_borderMask existe sous System/ et sous System/Flowmaps/)."""
    if not nom:
        return ""
    if os.path.isfile(nom):
        return nom.replace("\\", "/")
    voulu = nom.replace("\\", "/")
    if "/" in voulu and "." in voulu.split("/")[-1]:
        voulu = voulu.rsplit(".", 1)[0]
    voulu = [m for m in voulu.lower().split("/") if m]
    tous = [(p, _morceaux(p)) for p in textures(r)]
    for k in range(len(voulu), 0, -1):
        ok = [(len(m), p) for p, m in tous if m[-k:] == voulu[-k:]]
        if ok:
            return min(ok)[1]
    return ""


def normale_de(fichier, r=None):
    """La normale qui va avec une forme : T_mountainFog_03_mask -> T_mountainFog_03_N."""
    tige = os.path.splitext(os.path.basename(fichier or ""))[0]
    for fin in ("_mask", "_D"):
        if tige.lower().endswith(fin.lower()):
            return trouver(tige[:-len(fin)] + "_N", r)
    return ""


def flowmaps(r=None):
    """Les flowmaps sous textures/ (T_Flowmap_*) : le menu Mouvement de la fenetre."""
    return [p for p in textures(r) if "flowmap" in os.path.basename(p).lower()]


# le nom affiche d'une flowmap (le mot d'EasyFog -> ce que ca fait a la nappe)
MOUVEMENTS = (("generic", "Tourbillon (Generic)"), ("directional", "Derive (Directional)"),
              ("warp", "Ondulation (Warp)"))


def nom_mouvement(fichier):
    b = os.path.basename(fichier).lower()
    for mot, libelle in MOUVEMENTS:
        if mot in b:
            return libelle
    return court(fichier)


def taille_image(fichier):
    """(largeur, hauteur) lue dans l'en-tete d'un PNG ou d'un TGA, sans charger l'image."""
    try:
        with open(fichier, "rb") as f:
            tete = f.read(24)
        if tete[:8] == b"\x89PNG\r\n\x1a\n":
            return struct.unpack(">II", tete[16:24])
        if fichier.lower().endswith(".tga"):
            return struct.unpack("<HH", tete[12:16])
    except Exception:
        pass
    return None


# ---------------------------------------------------------------------------
# petits outils de graphe

def _enfants(noeud, attr):
    try:
        return cmds.attributeQuery(attr, node=noeud, listChildren=True) or []
    except Exception:
        return []


def _compose(plug):
    n, a = plug.split(".", 1)
    return bool(_enfants(n, a))


def brancher(noeud, attr, v):
    """Branche ou regle noeud.attr : nombre, tuple (par canal), ou plug (mono diffuse sur les canaux)."""
    enf = _enfants(noeud, attr)
    if isinstance(v, (list, tuple)):
        for c, x in zip(enf, v):
            brancher(noeud, c, x)
    elif isinstance(v, str) and "." in v:
        if enf and not _compose(v):
            for c in enf:
                cmds.connectAttr(v, "%s.%s" % (noeud, c), force=True)
        else:
            cmds.connectAttr(v, "%s.%s" % (noeud, attr), force=True)
    elif isinstance(v, str):
        cmds.setAttr("%s.%s" % (noeud, attr), v, type="string")
    elif enf:
        for c in enf:
            cmds.setAttr("%s.%s" % (noeud, c), float(v))
    else:
        cmds.setAttr("%s.%s" % (noeud, attr), v)


class Graphe(object):
    def __init__(self, prefixe):
        self.p = prefixe
        self.noeuds = []

    def n(self, genre, nom, **entrees):
        x = cmds.shadingNode(genre, asUtility=True, name="%s_%s" % (self.p, nom))
        self.noeuds.append(x)
        for k, v in entrees.items():
            brancher(x, k, v)
        return x

    def etat(self, genre, variable):
        """aiStateFloat / aiStateVector regle sur une variable (u, v, P, Ro, Rd...) par son NOM."""
        x = self.n(genre, variable)
        noms = cmds.attributeQuery("variable", node=x, listEnum=True)[0].split(":")
        cmds.setAttr(x + ".variable", noms.index(variable))
        return x

    def op(self, genre, nom, a, b=None):
        x = self.n(genre, nom, **({"input1": a, "input2": b} if b is not None else {"input": a}))
        return x + ".outColor"

    def lerp(self, nom, a, b, t):
        d = self.op("aiSubtract", nom + "_d", b, a)
        m = self.op("aiMultiply", nom + "_m", d, t)
        return self.op("aiAdd", nom, a, m)

    def image(self, nom, ctl, cle, uv, colorspace):
        x = self.n("aiImage", nom)
        cmds.connectAttr("%s.%s" % (ctl, cle), x + ".filename", force=True)
        cmds.setAttr(x + ".ignoreColorSpaceFileRules", 1)
        cmds.setAttr(x + ".colorSpace", colorspace, type="string")
        cmds.setAttr(x + ".ignoreMissingTextures", 1)
        brancher(x, "missingTextureColor", MANQUANTE[cle])
        # UV calcules = Arnold ne peut plus choisir le mip : on le force (sinon grain de loin)
        cmds.connectAttr("%s.textureSoftness" % ctl, x + ".mipmapBias", force=True)
        if uv is not None:
            cmds.connectAttr(uv + "R", x + ".uvcoordsX", force=True)
            cmds.connectAttr(uv + "G", x + ".uvcoordsY", force=True)
        return x


# les noms « raw » des configs OCIO, du plus sur au plus vague (Maya par defaut : Raw ; ACES 1.x : Utility - Raw)
RAW_CONNUS = ("Raw", "Utility - Raw", "raw", "utility_raw")
SRGB_CONNUS = ("sRGB", "sRGB Encoded Rec.709 (sRGB)", "Utility - sRGB - Texture", "srgb_texture")


def choisir_espace(noms, srgb=False):
    """Le colorspace a ecrire, parmi ceux que la config propose (`noms`). Raw : le nom connu d'abord,
    sinon le premier qui CONTIENT « raw » ; la config ne propose rien (gestion couleur coupee) : Raw."""
    for voulu in (SRGB_CONNUS if srgb else RAW_CONNUS):
        if voulu in noms:
            return voulu
    if not srgb:
        for n in noms:
            if "raw" in n.lower():
                return n
    return "sRGB" if srgb else "Raw"


def _espace(srgb=False):
    return choisir_espace(cmds.colorManagementPrefs(q=True, inputSpaceNames=True) or [], srgb)


def _ajouter_reglages(ctl):
    """Les attributs de la carte. Un attribut qui existe deja est garde (mise a jour d'une vieille carte)."""
    def existe(nom):
        return cmds.attributeQuery(nom, node=ctl, exists=True)

    if not existe(MARQUEUR):
        cmds.addAttr(ctl, ln=MARQUEUR, at="bool", dv=True, hidden=True)
    for nom, genre, dv, mini, maxi, joli in REGLAGES:
        if existe(nom):
            continue
        if genre == "string":
            cmds.addAttr(ctl, ln=nom, nn=joli, dt="string", usedAsFilename=True)
        elif genre in ("color", "double3"):
            fils = "RGB" if genre == "color" else "XYZ"
            cmds.addAttr(ctl, ln=nom, nn=joli, at="float3" if genre == "color" else "double3",
                         usedAsColor=genre == "color")
            for f in fils:
                cmds.addAttr(ctl, ln=nom + f, at="float" if genre == "color" else "double", parent=nom)
            cmds.setAttr("%s.%s" % (ctl, nom), *dv, type=genre if genre == "double3" else "float3")
        else:
            kw = {"ln": nom, "nn": joli, "at": genre, "dv": dv, "keyable": True}
            if mini is not None:
                kw["softMinValue" if genre == "double" else "min"] = mini
            if maxi is not None:
                kw["softMaxValue" if genre == "double" else "max"] = maxi
            cmds.addAttr(ctl, **kw)
    for nom, genre in INTERNES:
        if existe(nom):
            continue
        if genre == "color":
            cmds.addAttr(ctl, ln=nom, at="float3", hidden=True)
            for f in "RGB":
                cmds.addAttr(ctl, ln=nom + f, at="float", parent=nom, hidden=True)
        else:
            cmds.addAttr(ctl, ln=nom, at=genre, hidden=True)


def _shape(ctl):
    return (cmds.listRelatives(ctl, shapes=True, fullPath=True) or [None])[0]


# ---------------------------------------------------------------------------
# la carte

def _ratio(fichier):
    t = taille_image(fichier) if fichier else None
    return float(t[1]) / t[0] if t and t[0] else 1.0


def noeuds_manquants():
    """Les types de noeuds du réseau que ce MtoA ne connaît pas ([] = tout va bien, ou liste illisible)."""
    try:
        connus = set(cmds.allNodeTypes() or [])
    except Exception:
        return []
    return [t for t in TYPES_GRAPHE if connus and t not in connus]


def _textes(opacite=None, r=None):
    textes = {}
    for cle, tex in TEXTURES_DEFAUT.items():
        textes[cle] = trouver(tex, r) or trouver(PROVISOIRES[cle], r)
    if opacite:
        textes["opacityMap"] = trouver(opacite, r) or textes["opacityMap"]
    textes["normalMap"] = normale_de(textes["opacityMap"], r) or textes["normalMap"]
    return textes


def taille_carte(dims):
    """Taille locale d'un mesh (x, y, z) -> (largeur, hauteur) de la carte : ses deux plus grandes dimensions
    (un plane couché ou debout, peu importe). Pur, testé."""
    a, b = sorted((abs(float(d)) for d in dims), reverse=True)[:2]
    return max(a, 1.0), max(b, 1.0)


def convertir(cibles, fichier=None, r=None):
    """Tes meshes (planes posés à la main...) deviennent des fog cards : même shader, mêmes réglages. Ils
    gardent leur place, leur forme et leurs UV (la nappe suit les UV). Rend les cartes."""
    if not cmds.pluginInfo("mtoa", q=True, loaded=True):
        cmds.loadPlugin("mtoa")
    manquants = noeuds_manquants()
    if manquants:
        raise RuntimeError(u"Arnold (MtoA) ne connaît pas : %s. Mets MtoA à jour." % ", ".join(manquants))
    textes = _textes(fichier or forme_choisie(r) or None, r)
    faites = []
    for t in cibles:
        sh = (cmds.listRelatives(t, shapes=True, type="mesh", noIntermediate=True, fullPath=True) or [None])[0]
        if not sh:
            continue
        try:
            _convertir_un(t, sh, textes)
        except Exception as e:  # noqa : un mesh verrouillé / référencé ne bloque pas les autres
            print(u"[Fog Card] %s sauté : %s" % (t, e))
            continue
        faites.append(t)
    if faites:
        cmds.select(faites)
    return faites


def _convertir_un(t, sh, textes):
    largeur, hauteur = taille_carte(cmds.getAttr(sh + ".boundingBoxSize")[0])
    cmds.setAttr(sh + ".aiOpaque", 0)
    cmds.setAttr(sh + ".castsShadows", 0)
    cmds.setAttr(sh + ".aiTraceSets", TRACE_SET, type="string")
    _ajouter_reglages(t)
    if not cmds.attributeQuery(CONVERTI, node=t, exists=True):
        cmds.addAttr(t, ln=CONVERTI, at="bool", dv=True, hidden=True)
    cmds.setAttr(t + ".cardWidth", largeur)
    cmds.setAttr(t + ".cardHeight", hauteur)
    for cle, f in textes.items():
        cmds.setAttr("%s.%s" % (t, cle), f, type="string")
    construire_shader(t)
    regler_simple("vitesse", VITESSE_DEFAUT, [t])


CONVERTI = "fogCardConverti"        # un mesh de l'artiste : sa taille n'est jamais touchée (pas de ratio)


def creer_carte(nom="fogCard", largeur=LARGEUR_DEFAUT, hauteur=None, opacite=None, r=None):
    """Un plane vertical (face a +Z) portant UNE nappe : la forme vient de la map d'opacite.
    hauteur=None : prise sur le ratio de la map (2048x1024 -> deux fois plus large que haut).
    opacite : un nom de forme (ou un chemin) ; sa normale _N est branchee avec. Rend le transform."""
    if not cmds.pluginInfo("mtoa", q=True, loaded=True):
        cmds.loadPlugin("mtoa")
    manquants = noeuds_manquants()
    if manquants:                                   # rien de créé : pas de carte à moitié construite
        raise RuntimeError(u"Arnold (MtoA) ne connaît pas : %s. Mets MtoA à jour." % ", ".join(manquants))
    textes = _textes(opacite, r)
    if hauteur is None:
        hauteur = largeur * _ratio(textes["opacityMap"])
    ctl = cmds.polyPlane(name=nom, width=largeur, height=hauteur, sx=1, sy=1, axis=(0, 0, 1), ch=False)[0]
    sh = _shape(ctl)
    cmds.setAttr(sh + ".aiOpaque", 0)                 # Arnold 6/7.0 (Maya 2022) : sans ca, opacite ignoree
    cmds.setAttr(sh + ".castsShadows", 0)             # comme EasyFog (Cast Shadow? = non)
    cmds.setAttr(sh + ".aiTraceSets", TRACE_SET, type="string")
    _ajouter_reglages(ctl)
    cmds.setAttr(ctl + ".cardWidth", largeur)
    cmds.setAttr(ctl + ".cardHeight", hauteur)
    for cle, f in textes.items():
        cmds.setAttr("%s.%s" % (ctl, cle), f, type="string")
    construire_shader(ctl)
    cmds.select(ctl)
    return ctl


def construire_shader(ctl):
    """Le reseau Arnold de la carte (et son apercu viewport, et l'expression du temps), lu sur ses
    attributs. Appele a la creation, et par mettre_a_jour() sur une carte d'une version d'avant."""
    c = ctl
    base = ctl.split("|")[-1]                        # noms de noeuds : jamais de « | » (carte dans un groupe)
    g = Graphe(base)
    p = "%s.%s" % (c, "%s")
    raw = _espace(False)

    # coordonnees de surface
    su = g.etat("aiStateFloat", "u")
    sv = g.etat("aiStateFloat", "v")
    uv = g.op("aiAdd", "uv", (su + ".outValue", sv + ".outValue", 0.0), 0.0)
    # la branche « option eteinte » des aiSwitch : un NOEUD constant, pas une valeur. MtoA n'exporte
    # pas une constante posee sur inputN d'un aiSwitch : Arnold lisait 0 et l'opacite tombait a 0.
    un = g.op("aiAdd", "un", 1.0, 0.0)

    # flow : (flowmap.rg - 0,5) x 2 x intensite (x -1 en X si Direction), lue a UV x 0,5 x tiling
    uv_flow = g.op("aiMultiply", "uvFlow", uv, p % "flowUvScale")
    i_flow = g.image("flowMap", c, "flowMap", uv_flow, raw)
    centre = g.op("aiSubtract", "flowCentre", i_flow + ".outColor", 0.5)
    vec = g.op("aiMultiply", "flowVec", centre, (p % "flowMulX", p % "flowMulY", 0.0))
    # deux phases : frac(temps x vitesse + bruit) et frac(... + 0,5) ; le bruit est lu a UV x 0,5
    uv_phase = g.op("aiMultiply", "uvPhase", uv, 0.5)
    i_phase = g.image("phase", c, "phaseMap", uv_phase, raw)
    somme = g.op("aiAdd", "phaseT", (i_phase + ".outColorR", i_phase + ".outColorR", 0.0),
                 (p % "flowTime", p % "flowTimeHalf", 0.0))
    frac = g.op("aiFraction", "phaseFrac", somme)
    centre_a = g.op("aiSubtract", "alphaC", frac + "R", 0.5)
    double_a = g.op("aiMultiply", "alphaX2", centre_a + "R", 2.0)
    alpha = g.op("aiAbs", "alpha", double_a) + "R"
    uv_a = g.op("aiAdd", "uvA", uv, g.op("aiMultiply", "offA", vec, frac + "R"))
    uv_b = g.op("aiAdd", "uvB", uv, g.op("aiMultiply", "offB", vec, frac + "G"))
    i_a = g.image("opacityA", c, "opacityMap", uv_a, raw)
    i_b = g.image("opacityB", c, "opacityMap", uv_b, raw)
    # 1.4, LA SEAM (sa capture du 20/10 : la nappe coupee net au bord de la carte) : le flow pousse les UV hors
    # de 0..1 et la forme se REPETAIT (wrap periodic) jusqu'au bord du plane. Hors de l'image : du noir, pas de brume.
    for img in (i_a, i_b):
        cmds.setAttr(img + ".swrap", 1)
        cmds.setAttr(img + ".twrap", 1)
    opa = g.lerp("opacityFlow", i_a + ".outColorR", i_b + ".outColorR", alpha) + "R"

    # 1.7, LE DETAIL (sa demande : « des patchs qui bougent, pas juste les contours ») : un aiNoise a SA taille
    # (Detail Size, en cm), lu aux MEMES UV que la forme (il suit le flow, deux lectures relayees comme l'opacite),
    # qui EVOLUE sur place (time) et derive (Drift X / Y, cm/s). Il creuse l'opacite et module la couleur a
    # l'interieur de la nappe.
    def lecture_detail(nom, uv_x):
        pd = g.op("aiMultiply", nom + "P", uv_x, (p % "detailScaleU", p % "detailScaleV", 0.0))
        pd = g.op("aiAdd", nom + "Off", pd, (p % "detailOffX", p % "detailOffY", 0.0))
        nz = g.n("aiNoise", nom, octaves=4, distortion=p % "detailDistortion", time=p % "detailTime")
        cmds.connectAttr(pd, nz + ".P", force=True)
        return nz + ".outColorR"

    d_flow = g.lerp("detailFlow", lecture_detail("detailA", uv_a), lecture_detail("detailB", uv_b), alpha) + "R"
    d_rng = g.n("aiRange", "detailContrast", input=d_flow, outputMin=p % "detailMin", outputMax=p % "detailMax")
    d_val = g.n("aiClamp", "detailClamp", input=d_rng + ".outColor", min=0.0, max=1.0) + ".outColorR"
    op_detail = g.lerp("detailOpacity", 1.0, d_val, p % "detailStrength") + "R"

    # le decay au contact : fondu (AO tire le long du rayon camera, borne par fadingDistance)
    rd = g.etat("aiStateVector", "Rd")
    # normalCamera et PAS normal : MtoA n'exporte que normalCamera vers le « normal » d'Arnold (mesure)
    ao = g.n("aiAmbientOcclusion", "geoFadeAO", normalCamera=rd + ".outValue", farClip=p % "fadingDistance",
             spread=p % "fadeSpread", samples=p % "fadeSamples", invertNormals=p % "fadeFlip",
             falloff=0.0, white=1.0, black=0.0, inclusive=False)
    cmds.setAttr(ao + ".traceSet", TRACE_SET, type="string")
    sw_geo = g.n("aiSwitch", "geoFade", index=p % "geoFade", input0=un, input1=ao + ".outColor")
    # fondu camera : saturate(|P - Ro| / Camera Fading Distance)
    sp = g.etat("aiStateVector", "P")
    ro = g.etat("aiStateVector", "Ro")
    l_cam = g.n("aiLength", "camDist", input=g.op("aiSubtract", "camVec", sp + ".outValue", ro + ".outValue"))
    cam = g.n("aiClamp", "camFade", input=g.op("aiMultiply", "camNorm", l_cam + ".outValue", p % "invCamDist"),
              min=0.0, max=1.0)
    # fondu rasant : lerp(1, facing ratio, View Angle Fade)
    fr = g.n("aiFacingRatio", "facing")
    vue = g.lerp("viewFade", 1.0, fr + ".outValue", p % "viewAngleFade") + "R"
    # masque de bord
    i_bord = g.image("border", c, "borderMap", None, raw)
    sw_bord = g.n("aiSwitch", "borderMask", index=p % "borderMask", input0=un, input1=i_bord + ".outColor")
    # vent : bruit 3D monde, panne par Wind Speed (X Unreal -> X Maya, Y Unreal -> Z Maya)
    bruit = g.n("aiNoise", "wind", scale=(p % "windTiling", p % "windTiling", p % "windTiling"),
                offset=(p % "windOffX", 0.0, p % "windOffZ"))
    cmds.setAttr(bruit + ".coordSpace", 0)            # world
    w_range = g.n("aiRange", "windContrast", input=bruit + ".outColor", outputMin=p % "windMin",
                  outputMax=p % "windMax")
    w_clamp = g.n("aiClamp", "windClamp", input=w_range + ".outColor", min=0.0, max=1.0)
    sw_vent = g.n("aiSwitch", "windOn", index=p % "wind", input0=un, input1=w_clamp + ".outColor")

    # 1.4 : les BORDS de la carte s'effacent toujours (smoothstep sur Edge Fade, UV fixes : le contour peut
    # bouger, le bord du plane ne se voit jamais), quelle que soit la forme
    bord_bas = g.n("aiRange", "edgeLow", input=uv, inputMin=0.0, inputMax=p % "edgeW", outputMin=0.0,
                   outputMax=1.0, smoothstep=True)
    bord_haut = g.n("aiRange", "edgeHigh", input=g.op("aiSubtract", "edgeInv", 1.0, uv), inputMin=0.0,
                    inputMax=p % "edgeW", outputMin=0.0, outputMax=1.0, smoothstep=True)
    bords = g.op("aiMultiply", "edgeUV", bord_bas + ".outColor", bord_haut + ".outColor")
    bord = g.op("aiMultiply", "edgeFade", bords + "R", bords + "G") + "R"

    o = g.op("aiMultiply", "opDensity", opa, p % "fogDensity") + "R"
    for nom, facteur in (("opDetail", op_detail), ("opEdge", bord), ("opGeo", sw_geo + ".outColorR"),
                         ("opCam", cam + ".outColorR"), ("opView", vue), ("opBorder", sw_bord + ".outColorR"),
                         ("opWind", sw_vent + ".outColorR")):
        o = g.op("aiMultiply", nom, o, facteur) + "R"
    opa_finale = g.n("aiClamp", "opacity", input=o, min=0.0, max=1.0)

    # couleur : CheapContrast(map, c) x intensite x teinte. La map est un BRUIT gris (une donnee) : Raw.
    i_base = g.image("baseColor", c, "baseColorMap", None, raw)
    cc = g.n("aiRange", "contrast", input=i_base + ".outColor", outputMin=p % "ccMin", outputMax=p % "ccMax")
    cc_clamp = g.n("aiClamp", "contrastClamp", input=cc + ".outColor", min=0.0, max=1.0)
    base = g.op("aiMultiply", "baseTint", cc_clamp + ".outColor", p % "tintScaled")
    # 1.7 : le detail module aussi la couleur (la ou l'opacite est pleine, il reste visible)
    base = g.op("aiMultiply", "baseDetail", base, g.lerp("detailCouleur", 1.0, d_val, p % "detailColor"))
    # emission : lerp(couleur, atmosphere, Use Atmosphere) x Emissive Intensity + lueur
    em = g.lerp("emAtmos", base, p % "atmosEmit", p % "useAtmosphere")
    em = g.op("aiMultiply", "emIntensity", em, p % "emissiveIntensity")
    l_glow = g.n("aiLength", "glowDist", input=g.op("aiSubtract", "glowVec", sp + ".outValue", p % "glowPosition"))
    d_glow = g.op("aiMultiply", "glowNorm", l_glow + ".outValue", p % "glowInvR")
    # 1.3 : la decroissance se regle (Glow Decay : 2 = quadratique, comme une vraie lumiere ; 1 = plus large)
    puissance = g.n("aiPow", "glowPow", base=d_glow, exponent=p % "glowDecay") + ".outColor"
    decay = g.op("aiDivide", "glowDecay", 1.0, g.op("aiAdd", "glowDen", puissance, 1.0))
    glow = g.op("aiMultiply", "glow", decay, p % "glowEmit")
    emission = g.op("aiAdd", "emission", em, glow)

    # la normale de la forme, lue aux MEMES UV que l'opacite (1.3) : elle suit le contour anime
    i_na = g.image("normalA", c, "normalMap", uv_a, raw)
    i_nb = g.image("normalB", c, "normalMap", uv_b, raw)
    for img in (i_na, i_nb):                         # hors de l'image : le bord de la normale, pas sa repetition
        cmds.setAttr(img + ".swrap", 2)
        cmds.setAttr(img + ".twrap", 2)
    n_flow = g.lerp("normalFlow", i_na + ".outColor", i_nb + ".outColor", alpha)
    nm = g.n("aiNormalMap", "normalMap", input=n_flow, strength=p % "normalIntensity", invertY=True)

    surf = cmds.shadingNode("aiStandardSurface", asShader=True, name=base + "_MAT")
    sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=base + "_SG")
    # Arnold rend aiSurfaceShader ; le viewport montre surfaceShader : une lambert avec la FORME en
    # transparence, pour voir et placer la nappe sans rendu (le flow et les fondus : au rendu seulement)
    cmds.connectAttr(surf + ".outColor", sg + ".aiSurfaceShader", force=True)
    vp = cmds.shadingNode("lambert", asShader=True, name=base + "_VP")
    vp_f = cmds.shadingNode("file", asTexture=True, isColorManaged=True, name=base + "_VPforme")
    vp_p = cmds.shadingNode("place2dTexture", asUtility=True, name=base + "_VPplace")
    cmds.connectAttr(vp_p + ".outUV", vp_f + ".uvCoord")
    cmds.connectAttr(vp_p + ".outUvFilterSize", vp_f + ".uvFilterSize")
    cmds.connectAttr(p % "opacityMap", vp_f + ".fileTextureName", force=True)
    cmds.setAttr(vp_f + ".ignoreColorSpaceFileRules", 1)
    cmds.setAttr(vp_f + ".colorSpace", raw, type="string")
    cmds.setAttr(vp_f + ".invert", 1)                 # blanc = brume -> transparence 0
    cmds.connectAttr(vp_f + ".outColor", vp + ".transparency", force=True)
    cmds.connectAttr(p % "tint", vp + ".color", force=True)
    cmds.setAttr(vp + ".diffuse", 1.0)
    cmds.connectAttr(vp + ".outColor", sg + ".surfaceShader", force=True)
    brancher(surf, "base", p % "sceneLight")
    cmds.setAttr(surf + ".specular", 0.0)
    cmds.setAttr(surf + ".thinWalled", 1)
    brancher(surf, "baseColor", base)
    brancher(surf, "subsurfaceColor", base)
    brancher(surf, "subsurface", p % "translucency")
    cmds.setAttr(surf + ".emission", 1.0)
    brancher(surf, "emissionColor", emission)
    brancher(surf, "opacity", opa_finale + ".outColorR")
    cmds.connectAttr(nm + ".outValue", surf + ".normalCamera", force=True)
    cmds.sets(ctl, edit=True, forceElement=sg)

    poser_expressions(ctl)
    return sg


# ---------------------------------------------------------------------------
# actions sur des cartes existantes

def _racines(selection=None):
    """Les transforms sélectionnés (chemins longs) : une shape ou une face sélectionnée donne son objet."""
    sel = cmds.ls(selection if selection is not None else cmds.ls(selection=True), objectsOnly=True, long=True) or []
    out = []
    for s in sel:
        if cmds.nodeType(s) != "transform":
            s = (cmds.listRelatives(s, parent=True, fullPath=True) or [None])[0]
        if s and s not in out:
            out.append(s)
    return out


def _sous(racines, **filtre):
    """Tout ce qui est sous les racines (elles comprises), en UN appel Maya : rapide même sur un gros groupe
    (la fenêtre relit la sélection à chaque clic dans le viewport)."""
    return cmds.ls(racines, dag=True, long=True, **filtre) or [] if racines else []


def _court(longs):
    """Chemins longs -> noms courts uniques (ceux de cmds.ls), sans « Plus d'un objet porte ce nom »."""
    return [(cmds.ls(x) or [x])[0] for x in longs]


def _marquees():
    return set(cmds.ls("*." + MARQUEUR, recursive=True, objectsOnly=True, long=True) or [])


def cartes(selection=None):
    """Les fog cards d'une sélection (un groupe sélectionné donne toutes celles qu'il contient). Les cartes de
    l'outil d'origine (EasyFogMaya) sont reconnues : même marqueur."""
    racines = _racines(selection)
    if not racines:
        return []
    marquees = _marquees()
    vus = []
    for t in _sous(racines, type="transform"):
        if t in marquees and t not in vus:
            vus.append(t)
    return _court(vus)


def _meshes_longs(selection=None):
    racines = _racines(selection)
    if not racines:
        return []
    shapes = _sous(racines, type="mesh", noIntermediate=True)
    parents = cmds.listRelatives(shapes, parent=True, fullPath=True) or [] if shapes else []
    marquees = _marquees()
    out = []
    for t in parents:
        if t not in marquees and t not in out:
            out.append(t)
    return out


def meshes_a_convertir(selection=None):
    """Les meshes de la sélection (groupes compris) qui ne sont pas encore des fog cards."""
    return _court(_meshes_longs(selection))


def compter_a_convertir(selection=None):
    """Combien de meshes à convertir (sans rien nommer : pour le compteur de la fenêtre)."""
    return len(_meshes_longs(selection))


def sans_direction(liste):
    """Cartes d'un ancien outil sans décalage ni dérive : à « mettre à jour » pour que tout marche."""
    return [c for c in liste if not (cmds.attributeQuery("timeOffset", node=c, exists=True)
                                     and cmds.attributeQuery("detailDriftX", node=c, exists=True))]


def regler_texture(ctl, cle, fichier, ratio=True):
    """Change une map. Pour l'opacite (la FORME) : branche sa normale _N si elle existe,
    et recale la hauteur du plane sur le ratio de l'image (ratio=False pour garder la taille)."""
    fichier = fichier.replace("\\", "/")
    cmds.setAttr("%s.%s" % (ctl, cle), fichier, type="string")
    if cle != "opacityMap":
        return
    # sans _N : la normale PLATE, jamais celle de la forme d'avant (elle ne lui correspond pas)
    n = normale_de(fichier) or trouver(TEXTURES_DEFAUT["normalMap"])
    cmds.setAttr(ctl + ".normalMap", n, type="string")
    if ratio:
        ajuster_ratio(ctl)


def ajuster_ratio(ctl):
    """scaleY pour que hauteur / largeur du plane = celui de la map d'opacite (scaleX garde)."""
    if cmds.attributeQuery(CONVERTI, node=ctl, exists=True):
        return                                      # ton mesh : on ne le déforme pas
    l, h = cmds.getAttr(ctl + ".cardWidth"), cmds.getAttr(ctl + ".cardHeight")
    if l and h:
        voulu = l * _ratio(cmds.getAttr(ctl + ".opacityMap"))
        cmds.setAttr(ctl + ".scaleY", cmds.getAttr(ctl + ".scaleX") * voulu / h)


def relier(r=None, cibles=None):
    """Repointe les maps des cartes vers <racine>/textures (par nom de fichier).
    Une texture provisoire est remplacee par la vraie EasyFog si elle est la. Rend [(carte, map, avant, apres)]."""
    faits = []
    for ctl in cartes(cibles if cibles is not None else cmds.ls("*." + MARQUEUR, objectsOnly=True)):
        for cle in TEXTURES_DEFAUT:
            avant = cmds.getAttr("%s.%s" % (ctl, cle)) or ""
            nom = os.path.splitext(os.path.basename(avant))[0]
            if nom == PROVISOIRES[cle] or not nom:
                apres = trouver(TEXTURES_DEFAUT[cle], r) or trouver(nom, r)
            else:
                apres = trouver(nom, r)
            if apres and apres != avant:
                regler_texture(ctl, cle, apres, ratio=False)
                faits.append((ctl, cle, avant, apres))
    return faits


def _graphe_de(ctl):
    """Les noeuds du shader de la carte (ceux que construire_shader fabrique) et son expression du temps.
    Rien d'autre : une courbe d'animation, un locator, une lumiere reliee restent."""
    sh = _shape(ctl)
    sgs = list(set(cmds.listConnections(sh, type="shadingEngine") or [])) if sh else []
    noeuds = set()
    for sg in sgs:
        # NOTRE SG : les deux shaders (Arnold + apercu). Un materiau pose a la main par l'artiste n'est pas touche.
        if not (cmds.listConnections(sg + ".aiSurfaceShader") and cmds.listConnections(sg + ".surfaceShader")):
            continue
        noeuds.add(sg)
        for n in cmds.listHistory(sg) or []:
            if cmds.ls(n, dag=True):
                continue
            if cmds.nodeType(n) in TYPES_GRAPHE:
                noeuds.add(n)
    noeuds.update(_expressions_carte(ctl))
    return sorted(noeuds)


def mettre_a_jour(cibles=None):
    """Refait le shader des cartes (une carte d'une version d'avant prend le shader de celle-ci) : les
    reglages, la forme, la position, l'animation des attributs et la lumiere reliee sont gardes. Rend les cartes."""
    faites = []
    for ctl in cartes(cibles):
        vieux = _graphe_de(ctl)
        if vieux:
            cmds.delete(vieux)
        _ajouter_reglages(ctl)
        construire_shader(ctl)
        faites.append(ctl)
    if faites:
        cmds.select(faites)
    return faites



# ---------------------------------------------------------------------------
# formes et vignettes

TAILLE_VIGNETTE = 80


def formes(r=None):
    """Toutes les FORMES sous textures/ : les *_mask, plus la bouffee par defaut d'Unreal."""
    out = []
    for p in textures(r):
        tige = os.path.splitext(os.path.basename(p))[0]
        if tige.lower().endswith("_mask") or tige == TEXTURES_DEFAUT["opacityMap"]:
            out.append(p)
    return out


def court(fichier):
    """T_mountainFog_03_mask -> mountainFog_03 (pour les noms et les etiquettes)."""
    tige = os.path.splitext(os.path.basename(fichier or ""))[0]
    if tige.startswith("T_"):
        tige = tige[2:]
    for fin in ("_mask", "_D"):
        if tige.endswith(fin):
            tige = tige[:-len(fin)]
    return tige


def _qt():
    from jerem_toolbox.core.qt import QtCore, QtGui
    return QtCore, QtGui


def vignette(fichier, r=None):
    """<racine>/vignettes/<forme>.png, 80 px, la forme sur gris fonce. Faite au premier besoin,
    refaite seulement si la texture est plus recente."""
    d = os.path.join(r or racine(), "vignettes")
    cible = os.path.join(d, os.path.splitext(os.path.basename(fichier))[0] + ".png")
    if os.path.isfile(cible) and os.path.getmtime(cible) >= os.path.getmtime(fichier):
        return cible.replace("\\", "/")
    QtCore, QtGui = _qt()
    im = QtGui.QImage(fichier)
    if im.isNull():
        return ""
    try:
        if not os.path.isdir(d):
            os.makedirs(d)
    except OSError:                                   # racine en lecture seule : dossier perso
        d = os.path.join(_racine_defaut(), "vignettes")
        cible = os.path.join(d, os.path.basename(cible))
        if not os.path.isdir(d):
            os.makedirs(d)
    t = TAILLE_VIGNETTE
    fond = QtGui.QImage(t, t, QtGui.QImage.Format_RGB32)
    fond.fill(QtGui.QColor(43, 43, 43))
    petit = im.convertToFormat(QtGui.QImage.Format_RGB32).scaled(
        t - 6, t - 6, QtCore.Qt.KeepAspectRatio, QtCore.Qt.SmoothTransformation)
    p = QtGui.QPainter(fond)
    p.setCompositionMode(QtGui.QPainter.CompositionMode_Plus)     # noir de la forme = fond visible
    p.drawImage((t - petit.width()) // 2, (t - petit.height()) // 2, petit)
    p.end()
    fond.save(cible)
    return cible.replace("\\", "/")


def forme_choisie(r=None):
    """La forme retenue pour la PROCHAINE carte (le dernier clic dans la galerie, memorise), sinon la
    premiere forme trouvee."""
    f = cmds.optionVar(q=OPTVAR_FORME) if cmds.optionVar(exists=OPTVAR_FORME) else ""
    if f and os.path.isfile(f):
        return f
    tout = formes(r)
    return tout[0] if tout else ""


def choisir_forme(fichier):
    """Clic sur une forme : elle devient la forme de la PROCHAINE carte, et les fog cards selectionnees
    la prennent (avec sa normale et son ratio). Ne cree rien. Rend les cartes changees."""
    cmds.optionVar(sv=(OPTVAR_FORME, fichier.replace("\\", "/")))
    choisies = cartes()
    for ctl in choisies:
        regler_texture(ctl, "opacityMap", fichier)
    if choisies:
        cmds.select(choisies)
    return choisies


def creer_avec_forme(largeur=None, fichier=None):
    """Le bouton Creer une carte : la forme choisie (sinon la premiere), a la largeur donnee."""
    fichier = fichier or forme_choisie()
    return creer_carte("fog_%s_1" % court(fichier) if fichier else "fogCard", largeur=largeur or LARGEUR_DEFAUT,
                       opacite=fichier or None)


def toutes_les_cartes():
    return sorted(cmds.ls("*." + MARQUEUR, recursive=True, objectsOnly=True) or [])


def regler(attr, valeur, cibles=None):
    """Regle un attribut sur les cartes (selectionnees par defaut) qui l'ont. Rend les cartes reglees."""
    faites = []
    for ctl in cartes(cibles):
        if not cmds.attributeQuery(attr, node=ctl, exists=True):
            continue
        plug = "%s.%s" % (ctl, attr)
        if cmds.listConnections(plug, source=True, destination=False):
            continue                                  # branche (une lumiere, une courbe) : on ne l'ecrase pas
        if isinstance(valeur, (list, tuple)):
            cmds.setAttr(plug, *valeur, type="float3")
        elif isinstance(valeur, str):
            cmds.setAttr(plug, valeur, type="string")
        else:
            cmds.setAttr(plug, valeur)
        faites.append(ctl)
    return faites


# =========================================================================== textures de secours
# Générées ici (aucun fichier tiers) : de quoi faire une carte sans le pack EasyFog. Même rôle que les
# P_* de textures_provisoires.py (qui demandait numpy) : pur Python, PNG écrits avec zlib.
SECOURS_DOSSIER = "_provisoires"
SECOURS_FORME = "P_brume_mask"


def _rng(graine):
    return random.Random(graine)


def _bruit_periodique(n, freq, rng):
    """Value noise TUILABLE (n x n, valeurs 0..1) : grille aléatoire périodique, interpolation lissée."""
    grille = [[rng.random() for _ in range(freq)] for _ in range(freq)]
    pas = float(freq) / n
    xs = []
    for i in range(n):
        x = i * pas
        i0 = int(x)
        t = x - i0
        xs.append((i0 % freq, (i0 + 1) % freq, t * t * (3 - 2 * t)))
    out = []
    for y0, y1, ty in xs:
        g0, g1 = grille[y0], grille[y1]
        ligne = []
        for x0, x1, tx in xs:
            a = g0[x0] + (g0[x1] - g0[x0]) * tx
            b = g1[x0] + (g1[x1] - g1[x0]) * tx
            ligne.append(a + (b - a) * ty)
        out.append(ligne)
    return out


def fbm(n, graine, base=4, octaves=5):
    """Bruit fractal tuilable, normalisé 0..1. Pur, testé (check.py)."""
    rng = _rng(graine)
    acc = [[0.0] * n for _ in range(n)]
    amp, total, freq = 1.0, 0.0, base
    for _o in range(octaves):
        b = _bruit_periodique(n, min(freq, n), rng)
        for y in range(n):
            ra, rb = acc[y], b[y]
            for x in range(n):
                ra[x] += rb[x] * amp
        total += amp
        amp *= 0.5
        freq *= 2
    lo = min(min(r) for r in acc)
    hi = max(max(r) for r in acc)
    k = 1.0 / (hi - lo) if hi > lo else 0.0
    return [[(v - lo) * k for v in r] for r in acc]


def _png(chemin, w, h, lignes, canaux):
    """Écrit un PNG 8 bits (canaux 1 = gris, 3 = RGB). lignes : listes de valeurs 0..1 (w x canaux)."""
    import zlib
    brut = bytearray()
    for r in lignes:
        brut.append(0)
        brut.extend(int(max(0.0, min(1.0, v)) * 255 + 0.5) for v in r)

    def bloc(genre, data):
        c = struct.pack(">I", len(data)) + genre + data
        return c + struct.pack(">I", zlib.crc32(genre + data) & 0xffffffff)

    tete = struct.pack(">IIBBBBB", w, h, 8, 0 if canaux == 1 else 2, 0, 0, 0)
    with open(chemin, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + bloc(b"IHDR", tete) + bloc(b"IDAT", zlib.compress(bytes(brut), 9))
                + bloc(b"IEND", b""))


def _lissage(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def _echantillon(img, u, v):
    """Lecture bilinéaire d'une image carrée tuilable (u, v en 0..1)."""
    n = len(img)
    x, y = u * n, v * n
    x0, y0 = int(x) % n, int(y) % n
    x1, y1 = (x0 + 1) % n, (y0 + 1) % n
    tx, ty = x - int(x), y - int(y)
    a = img[y0][x0] + (img[y0][x1] - img[y0][x0]) * tx
    b = img[y1][x0] + (img[y1][x1] - img[y1][x0]) * tx
    return a + (b - a) * ty


def forme_secours(w, h, graine=7):
    """La forme de brume de secours : une nappe large, molle et découpée en haut, posée en bas, noire aux
    bords (comme les _mask d'EasyFog : blanc = brume). Pur, testé."""
    gros = fbm(128, graine, base=3, octaves=3)
    fin = fbm(128, graine + 1, base=6, octaves=4)
    out = []
    for y in range(h):
        v = y / float(h - 1)                           # 0 = haut de l'image
        ligne = []
        for x in range(w):
            u = x / float(w - 1)
            n = _echantillon(gros, u * 0.5, v * 0.25)
            f = _echantillon(fin, u, v * 0.5)
            cote = _lissage(min(u, 1 - u) / 0.25)       # s'efface sur les côtés
            haut = _lissage((v - 0.15 - 0.45 * n) / 0.3)    # le haut est découpé par le gros bruit
            bas = _lissage((1 - v) / 0.1)
            ligne.append(cote * haut * bas * (0.45 + 0.55 * f))
        out.append(ligne)
    return out


def creer_textures_secours(r=None, n=256):
    """Écrit les textures de secours sous <racine>/textures/_provisoires/ (un fichier déjà là est sauté).
    Rend la liste des fichiers écrits."""
    d = os.path.join(dossier_textures(r), SECOURS_DOSSIER)
    if not os.path.isdir(d):
        os.makedirs(d)
    faits = []

    def ecrire(nom, w, h, lignes, canaux):
        p = os.path.join(d, nom + ".png")
        if not os.path.isfile(p):
            _png(p, w, h, lignes, canaux)
            faits.append(p.replace("\\", "/"))

    ecrire(PROVISOIRES["opacityMap"], n, n, fbm(n, 11), 1)
    ecrire(PROVISOIRES["baseColorMap"], n, n, fbm(n, 23), 1)
    # flowmap : la direction suit le gradient tourné d'un bruit doux (des tourbillons lents), rg = 0,5 + 0,5 x dir
    b = fbm(n, 37, base=2, octaves=3)
    flow = []
    for y in range(n):
        ligne = []
        for x in range(n):
            dx = b[y][(x + 1) % n] - b[y][x - 1]
            dy = b[(y + 1) % n][x] - b[y - 1][x]
            k = 0.5 / max(0.5, math.sqrt(dx * dx + dy * dy) * n / 8.0)   # doux, jamais de saut de direction
            ligne.extend((0.5 - dy * n / 8.0 * k, 0.5 + dx * n / 8.0 * k, 0.0))
        flow.append(ligne)
    ecrire(PROVISOIRES["flowMap"], n, n, flow, 3)
    bord = [[_lissage(min(x, n - 1 - x, y, n - 1 - y) / (0.15 * n)) for x in range(n)] for y in range(n)]
    ecrire(PROVISOIRES["borderMap"], n, n, bord, 1)
    forme = forme_secours(2 * n, n)
    ecrire(SECOURS_FORME, 2 * n, n, forme, 1)
    ecrire(SECOURS_FORME[:-len("_mask")] + "_N", 2 * n, n, normale_secours(forme), 3)   # le relief de la forme
    return faits


def etat_textures(r=None):
    """(nombre de formes, nombre de textures, vraies textures EasyFog présentes ?) pour l'en-tête."""
    tex = textures(r)
    vraies = any(SECOURS_DOSSIER not in p for p in tex)
    return len(formes(r)), len(tex), vraies


# =========================================================================== scène d'exemple
# (nom, forme EasyFog, largeur cm, x, z, rotY, enfoncement, réglages) : la démo de creer_scene_demo.py
DEMO_CARTES = [
    ("fog_rocher_a", "T_mountainFog_03_mask", 420, -260, -520, -8, 0.25, {"timeOffset": 0.13}),
    ("fog_rocher_b", "T_mountainFog_02_mask", 380, 520, -760, 12, 0.3, {"timeOffset": 0.52, "fogDensity": 0.8}),
    ("fog_tronc_a", "T_mountainFog_06_mask", 320, -720, -1150, 6, 0.2, {"timeOffset": 0.29}),
    ("fog_milieu", "T_mountainFog_08_mask", 460, 40, -1000, 0, 0.3, {"timeOffset": 0.37}),
    ("fog_vent", "T_mountainFog_01_mask", 520, -120, -1750, 4, 0.25,
     {"timeOffset": 0.83, "wind": True, "windContrast": -1.5, "windTiling": 0.01}),
    ("fog_loin", "T_mountainFog_07_mask", 700, -1100, -2300, 10, 0.25, {"timeOffset": 0.61, "fogDensity": 0.7}),
]
DEMO_COMMUNS = {"tint": (0.82, 0.86, 0.95), "normalIntensity": 1.0, "fadingDistance": 60.0}
# l'outil d'origine mettait 0.1 : en cm, c'est un mur blanc (son LISEZMOI le dit) -> 0.0005 (37 % à 20 m)
DEMO_ATMOSPHERE = 0.0005


def _materiau(nom, couleur, rugosite=0.7):
    m = cmds.shadingNode("aiStandardSurface", asShader=True, name=nom)
    sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=nom + "SG")
    cmds.connectAttr(m + ".outColor", sg + ".surfaceShader")
    cmds.setAttr(m + ".baseColor", *couleur, type="double3")
    cmds.setAttr(m + ".specularRoughness", rugosite)
    return sg


def _cle(noeud, attr, frames_valeurs):
    for f, v in frames_valeurs:
        cmds.setKeyframe(noeud, attribute=attr, time=f, value=v)


def build_example(r=None):
    """Scène neuve déjà ouverte : des nappes au sol, contre des rochers et des troncs, éclairées par le ciel
    et un soleil bas (rien d'autre), animées, une caméra qui avance (240 images). Formes EasyFog si la racine les a, sinon la forme
    de secours (créée au besoin). Rend la liste des cartes."""
    if not cmds.pluginInfo("mtoa", q=True, loaded=True):
        cmds.loadPlugin("mtoa")
    if not formes(r):
        creer_textures_secours(r)
    cmds.currentUnit(linear="cm", time="film")
    cmds.playbackOptions(minTime=1, maxTime=240, animationStartTime=1, animationEndTime=240)
    cmds.currentTime(1)
    sol = cmds.polyPlane(name="sol", width=8000, height=8000, sx=1, sy=1, ch=False)[0]
    cmds.sets(sol, e=True, forceElement=_materiau("solMAT", (0.09, 0.1, 0.08), 0.9))
    sg_bois = _materiau("troncMAT", (0.06, 0.045, 0.035), 0.8)
    sg_roche = _materiau("rocheMAT", (0.12, 0.12, 0.11), 0.75)
    decor = [sol]
    for i, (x, z) in enumerate([(-640, -1250), (840, -1400), (-300, -2100), (1500, -1900)]):
        t = cmds.polyCylinder(name="tronc%d" % (i + 1), radius=35, height=1200, sx=12, ch=False)[0]
        cmds.move(x, 600, z, t)
        cmds.sets(t, e=True, forceElement=sg_bois)
        decor.append(t)
    for i, (x, z, rr) in enumerate([(-200, -560, 110), (560, -820, 90), (-1150, -2350, 160), (160, -1780, 70)]):
        ro = cmds.polySphere(name="rocher%d" % (i + 1), radius=rr, sx=10, sy=8, ch=False)[0]
        cmds.move(x, rr * 0.3, z, ro)
        cmds.scale(1.4, 0.75, 1.0, ro)
        cmds.sets(ro, e=True, forceElement=sg_roche)
        decor.append(ro)
    cmds.group(decor, name="DECOR")
    repli = forme_choisie(r)
    faites = []
    for nom, forme, largeur, x, z, ry, enfonce, reglages in DEMO_CARTES:
        c = creer_carte(nom, largeur=largeur, opacite=trouver(forme, r) or repli, r=r)
        h = cmds.getAttr(c + ".cardHeight")
        cmds.move(x, h * (0.5 - enfonce), z, c)
        cmds.rotate(0, ry, 0, c)
        for a, v in list(DEMO_COMMUNS.items()) + list(reglages.items()):
            if isinstance(v, tuple):
                cmds.setAttr("%s.%s" % (c, a), *v, type="float3")
            else:
                cmds.setAttr("%s.%s" % (c, a), v)
        faites.append(c)
    cmds.group(faites, name="FOG_CARDS")
    ciel = cmds.shadingNode("aiSkyDomeLight", asLight=True, name="ciel")
    ciel_sh = (cmds.listRelatives(ciel, shapes=True) or [ciel])[0]
    cmds.setAttr(ciel_sh + ".color", 0.45, 0.55, 0.75, type="double3")
    cmds.setAttr(ciel_sh + ".intensity", 0.4)
    soleil = cmds.directionalLight(name="soleil", rgb=(1.0, 0.85, 0.65), intensity=1.5)
    cmds.rotate(-15, 150, 0, cmds.listRelatives(soleil, parent=True)[0])
    cam = cmds.rename(cmds.camera(focalLength=35, horizontalFilmAperture=1.417, verticalFilmAperture=0.945)[0],
                      "camDemo")
    cam_sh = cmds.listRelatives(cam, shapes=True)[0]
    cmds.setAttr(cam_sh + ".farClipPlane", 100000)
    _cle(cam, "translateX", [(1, 0), (240, 80)])
    _cle(cam, "translateY", [(1, 170), (240, 160)])
    _cle(cam, "translateZ", [(1, 700), (240, 100)])
    _cle(cam, "rotateX", [(1, -4), (240, -5)])
    _cle(cam, "rotateY", [(1, 0), (240, 3)])
    for cm in cmds.ls(type="camera"):
        cmds.setAttr(cm + ".renderable", cm == cam_sh)
    try:
        import mtoa.core
        mtoa.core.createOptions()
    except Exception:
        pass
    cmds.setAttr("defaultRenderGlobals.currentRenderer", "arnold", type="string")
    cmds.setAttr("defaultResolution.width", 1280)
    cmds.setAttr("defaultResolution.height", 720)
    cmds.setAttr("defaultResolution.deviceAspectRatio", 1280 / 720.0)
    for attr, v in (("autoTransparencyDepth", 24), ("GITransmissionDepth", 24), ("AASamples", 4)):
        if cmds.attributeQuery(attr, node="defaultArnoldRenderOptions", exists=True):
            cmds.setAttr("defaultArnoldRenderOptions." + attr, v)
    atmo = cmds.createNode("aiAtmosphereVolume", name="brume_atmosphere")
    cmds.setAttr(atmo + ".density", DEMO_ATMOSPHERE)
    cmds.connectAttr(atmo + ".message", "defaultArnoldRenderOptions.atmosphere", force=True)
    for panneau in cmds.getPanel(type="modelPanel") or []:
        try:
            cmds.modelEditor(panneau, e=True, displayAppearance="smoothShaded", displayTextures=True)
        except Exception:
            pass
    try:
        cmds.lookThru(cam)
    except Exception:
        pass
    cmds.select(clear=True)
    return faites


def normale_secours(haut, force=12.0):
    """La normale d'une forme (hauteur = la forme elle-même, la brume « gonfle » où elle est dense), au format
    des _N d'EasyFog (Y inversé, lue avec invertY). Rend des lignes RGB 0..1. Pur, testé."""
    h, w = len(haut), len(haut[0])
    out = []
    for y in range(h):
        ligne = []
        for x in range(w):
            dx = (haut[y][min(x + 1, w - 1)] - haut[y][max(x - 1, 0)]) * force
            dy = (haut[min(y + 1, h - 1)][x] - haut[max(y - 1, 0)][x]) * force
            m = math.sqrt(dx * dx + dy * dy + 1.0)
            ligne.extend((0.5 - 0.5 * dx / m, 0.5 - 0.5 * dy / m, 0.5 + 0.5 / m))
        out.append(ligne)
    return out


# =========================================================================== réglages simples
# La fenêtre ne montre que quelques réglages ; les maths de l'outil d'origine tournent derrière, intactes.
#   Animation (case)  : la carte bouge ou est figée
#   Vitesse 0..1      : tout le mouvement (contour qui ondule, détail qui évolue et monte) ; 0.5 = l'origine
#   Bruit 0..1        : le bruit global DANS la nappe (il creuse l'opacité et nuance la couleur)
#   Direction (°)     : le sens dans lequel le bruit dérive DANS la carte : 0 = monte, 90 = droite, 180 = descend,
#                       270 = gauche (le contour, lui, ondule sur place : le principe d'EasyFog)
VITESSE_PLEIN = {"flowSpeed": 0.6, "flowIntensity": 0.4, "detailEvolve": 0.3}
DERIVE_PLEINE = 16.0                 # cm/s à Vitesse 1 (8 cm/s à 0.5 : l'origine)
VITESSE_DEFAUT = 0.5
DIRECTION = "fogCardDirection"       # l'angle, mémorisé sur la carte
DIRECTIONS = ((u"↑", 0.0, u"Monte"), (u"→", 90.0, u"Vers la droite"), (u"↓", 180.0, u"Descend"),
              (u"←", 270.0, u"Vers la gauche"))


def derive(v, angle):
    """Vitesse 0..1 et angle (0 = monte, 90 = droite) -> (detailDriftX, detailDriftY) en cm/s. Pur, testé."""
    import math as _m
    v = max(0.0, min(1.0, float(v))) * DERIVE_PLEINE
    a = _m.radians(float(angle))
    return round(v * _m.sin(a), 6), round(v * _m.cos(a), 6)


def vitesse_valeurs(v, angle=0.0):
    """Vitesse 0..1 (+ direction) -> les attributs du mouvement. Pur, testé."""
    v = max(0.0, min(1.0, float(v)))
    out = dict((k, x * v) for k, x in VITESSE_PLEIN.items())
    out["detailDriftX"], out["detailDriftY"] = derive(v, angle)
    return out


def direction_de(ctl):
    return cmds.getAttr("%s.%s" % (ctl, DIRECTION)) if cmds.attributeQuery(DIRECTION, node=ctl, exists=True) else 0.0


def vitesse_de(valeurs):
    """Les attributs d'une carte -> le curseur Vitesse (lu sur la vitesse du contour). Pur, testé."""
    return max(0.0, min(1.0, float(valeurs.get("flowSpeed", 0.3)) / VITESSE_PLEIN["flowSpeed"]))


def bruit_valeurs(b):
    """Bruit 0..1 -> le détail : opacité creusée, couleur nuancée un peu moins. Pur, testé."""
    b = max(0.0, min(1.0, float(b)))
    return {"detailStrength": b, "detailColor": 0.8 * b}


# (attribut, libellé, min, max, bulle) : TOUT ce que la fenêtre montre ; le reste : Channel Box
SIMPLES = [
    ("fogDensity", u"Densité", 0.0, 3.0, u"Plus haut = brume plus épaisse."),
    ("normalIntensity", u"Relief", 0.0, 2.0, u"La normale de la forme : du volume sous la lumière de la scène "
                                             u"(il se voit sous une lumière de côté ou rasante)."),
    ("sceneLight", u"Lumière de la scène", 0.0, 2.0, u"Combien la nappe prend les vraies lumières : ciel, soleil, "
                                                      u"area light... 0 = elle n'en prend plus (il reste sa légère "
                                                      u"lueur), 1 = normal, 2 = deux fois plus."),
    ("vitesse", u"Vitesse", 0.0, 1.0, u"Tout le mouvement : le contour ondule sur place, le bruit évolue et monte."),
    ("bruit", u"Bruit", 0.0, 1.0, u"Le bruit global dans la nappe : 0 = nappe lisse, 1 = pleine de trous et de "
                                  u"nuances."),
]


def materiau(ctl):
    """L'aiStandardSurface de la carte (None si introuvable)."""
    shapes = cmds.listRelatives(ctl, shapes=True, fullPath=True) or []
    for sg in set(cmds.listConnections(shapes, type="shadingEngine") or []) if shapes else []:
        for m in cmds.listConnections(sg + ".aiSurfaceShader", source=True, destination=False) or []:
            if cmds.nodeType(m) == "aiStandardSurface":
                return m
    return None


def brancher_lumiere(ctl):
    """Une carte d'avant : l'attribut Lumière de la scène est ajouté et branché sur son matériau."""
    if not cmds.attributeQuery("sceneLight", node=ctl, exists=True):
        cmds.addAttr(ctl, ln="sceneLight", nn="Scene Light", at="double", dv=1.0, keyable=True,
                     softMinValue=0.0, softMaxValue=2.0)
    m = materiau(ctl)
    if m and not cmds.listConnections(m + ".base", source=True, destination=False):
        cmds.connectAttr(ctl + ".sceneLight", m + ".base", force=True)


def lire(ctl):
    """Les valeurs de la fenêtre pour une carte (dict : attributs, plus « vitesse », « bruit », « tint »)."""
    v = {}
    for a in ("fogDensity", "normalIntensity", "sceneLight", "animate", "flowSpeed", "detailStrength"):
        if cmds.attributeQuery(a, node=ctl, exists=True):
            v[a] = cmds.getAttr("%s.%s" % (ctl, a))
    v.setdefault("sceneLight", 1.0)                 # carte d'avant : elle prend la lumière normalement
    v["vitesse"] = vitesse_de(v)
    v["bruit"] = v.get("detailStrength", 0.5)
    v["direction"] = direction_de(ctl)
    v["tint"] = tuple(cmds.getAttr(ctl + ".tint")[0])
    return v


def regler_simple(attr, valeur, cibles=None):
    """Un réglage de la fenêtre sur les cartes (sélectionnées par défaut ; une liste = celles-là, par exemple
    toutes les cartes de la scène). Vitesse et Direction : chaque carte garde l'autre réglage."""
    if attr in ("vitesse", "direction"):
        faites = []
        for ctl in cartes(cibles):
            if attr == "direction":
                if not cmds.attributeQuery(DIRECTION, node=ctl, exists=True):
                    cmds.addAttr(ctl, ln=DIRECTION, nn="Direction", at="double", dv=0.0, keyable=True)
                cmds.setAttr("%s.%s" % (ctl, DIRECTION), float(valeur) % 360.0)
                v = vitesse_de({"flowSpeed": cmds.getAttr(ctl + ".flowSpeed")})
            else:
                v = valeur
            for k, x in vitesse_valeurs(v, direction_de(ctl)).items():
                regler(k, x, [ctl])
            faites.append(ctl)
        return faites
    if attr == "sceneLight":
        for ctl in cartes(cibles):
            brancher_lumiere(ctl)
    groupe = bruit_valeurs(valeur) if attr == "bruit" else None
    if groupe is None:
        return regler(attr, valeur, cibles)
    faites = set()
    for k, v in groupe.items():
        faites.update(regler(k, v, cibles))
    return sorted(faites)


def tirages(noms, vmin, vmax, graine=1):
    """Pour chaque carte : (vitesse au hasard entre vmin et vmax, décalage de phase 0..10). Même seed
    = même tirage, et le tirage d'une carte ne dépend que de SON nom (ajouter une carte ne change pas les
    autres). Pur, testé."""
    import zlib
    lo, hi = sorted((max(0.0, min(1.0, float(vmin))), max(0.0, min(1.0, float(vmax)))))
    out = {}
    for n in noms:
        # le chemin entier : deux « fogCard1 » dans deux groupes = deux tirages
        rng = random.Random((zlib.crc32(n.encode("utf-8")) & 0xffffffff) ^ (int(graine) * 7919))
        out[n] = (round(lo + (hi - lo) * rng.random(), 4), round(10.0 * rng.random(), 3))
    return out


def animer_tout(cibles=None, vmin=0.3, vmax=0.7, graine=1):
    """Anime d'un coup les cartes (sélection, groupes compris ; rien de sélectionné = toutes celles de la
    scène) : Animation cochée, vitesse au hasard entre vmin et vmax, décalage dans le temps au hasard (elles ne
    bougent pas en même temps). Chaque carte garde sa direction. Rend {carte: (vitesse, décalage)}."""
    if cibles is not None:
        liste = cartes(cibles)
    elif cmds.ls(selection=True):
        liste = cartes()                            # une sélection sans carte n'anime PAS toute la scène
    else:
        liste = toutes_les_cartes()
    faits = tirages(liste, vmin, vmax, graine)
    for ctl, (v, decal) in list(faits.items()):
        try:
            alleger(ctl)
            regler("animate", True, [ctl])
            regler("timeOffset", decal, [ctl])
            for k, x in vitesse_valeurs(v, direction_de(ctl)).items():
                regler(k, x, [ctl])
        except Exception as e:  # noqa : une carte verrouillée / référencée ne bloque pas les autres
            print(u"[Fog Card] %s sautée : %s" % (ctl, e))
            faits.pop(ctl)
    return faits


def creer_simple(largeur=None, fichier=None):
    """Le bouton CRÉER : la forme choisie, prête à rendre, déjà animée (réglages de l'outil d'origine)."""
    ctl = creer_avec_forme(largeur, fichier)
    regler_simple("vitesse", VITESSE_DEFAUT, [ctl])
    cmds.select(ctl)
    return ctl


# =========================================================================== fenêtre
def show():
    from jerem_toolbox.core.maya_utils import undo_chunk
    from jerem_toolbox.core.qt import QtCore, QtGui, QtWidgets
    from jerem_toolbox.ui import style
    from jerem_toolbox.ui.widgets import ToolDialog, big_button, button, label, row

    def sur(fn):
        """Un bouton / un réglage ne fait JAMAIS tomber la fenêtre : l'erreur est dite, le détail imprimé."""
        def garde(self, *args):
            try:
                return fn(self, *args)
            except RuntimeError as e:
                if "deleted" in str(e) or "already deleted" in str(e):   # fenêtre fermée entre-temps
                    return None
                raise_it = e
            except Exception as e:  # noqa : on veut savoir pourquoi, sans casser l'outil
                raise_it = e
            import traceback
            traceback.print_exc()
            try:
                self.status(u"%s : %s (détail dans le Script Editor)" % (fn.__name__.strip("_"), raise_it), "error")
            except Exception:
                pass
            return None
        garde.__name__ = fn.__name__
        return garde

    class FogCard(ToolDialog):
        TOOL_ID = "fog_card"
        DEFAULT_SIZE = (460, 820)

        def build(self, layout):
            self._drag = False
            self._loading = False
            self.ctrls = {}
            # dossier des textures
            self.root = QtWidgets.QLineEdit(racine())
            self.root.setToolTip(u"Ton dossier de textures (ou celui qui le contient), sur ton disque : il est mémorisé dans Maya.")
            self.root.editingFinished.connect(self._root_typed)
            layout.addLayout(row(label(u"Textures :", wrap=False), self.root,
                                 button(u"...", self._root_pick, kind="flat", tip=u"Choisir le dossier")))
            self.info = label("", "faint", False)
            self.secours = button(u"Créer des textures de secours", self._secours, kind="flat",
                                  tip=u"Pas de pack EasyFog ici : une forme, sa normale, des bruits et une flowmap "
                                      u"générés par la toolbox, pour travailler quand même.")
            layout.addLayout(row(self.info, None, self.secours))
            scroll = QtWidgets.QScrollArea()           # jamais de champ écrasé, même sur un petit écran
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
            host = QtWidgets.QWidget()
            host.setObjectName("jtbPage")
            body = QtWidgets.QVBoxLayout(host)
            body.setContentsMargins(0, 0, 4, 0)
            body.setSpacing(8)
            # 1. forme
            body.addWidget(label(u"1. Forme (clic : la prochaine carte, et les cartes sélectionnées)", "h2"))
            self.gal = QtWidgets.QListWidget()
            self.gal.setViewMode(QtWidgets.QListView.IconMode)
            self.gal.setIconSize(QtCore.QSize(TAILLE_VIGNETTE, TAILLE_VIGNETTE))
            self.gal.setResizeMode(QtWidgets.QListView.Adjust)
            self.gal.setMovement(QtWidgets.QListView.Static)
            self.gal.setSpacing(4)
            self.gal.setFixedHeight(150)
            self.gal.itemClicked.connect(self._shape_clicked)
            body.addWidget(self.gal)
            self.width_sp = QtWidgets.QDoubleSpinBox()
            self.width_sp.setRange(10.0, 100000.0)
            self.width_sp.setDecimals(0)
            self.width_sp.setValue(LARGEUR_DEFAUT)
            self.width_sp.setSuffix(u" cm")
            self.width_sp.setToolTip(u"Largeur de la carte ; la hauteur suit le ratio de la forme.")
            self.width_sp.setMinimumWidth(90)
            body.addLayout(row(label(u"Largeur", wrap=False), self.width_sp, None))
            body.addWidget(big_button(u"CRÉER UNE CARTE", self._create,
                                        tip=u"Un plane à l'origine, face à +Z, déjà animé. Place-le, c'est fini."))
            # 2. cartes
            body.addWidget(label(u"2. Cartes de la scène", "h2"))
            self.cards = QtWidgets.QListWidget()
            self.cards.setSelectionMode(QtWidgets.QAbstractItemView.ExtendedSelection)
            self.cards.setFixedHeight(84)
            self.cards.itemSelectionChanged.connect(self._cards_clicked)
            body.addWidget(self.cards)
            self.sel_info = label(u"", "faint")
            body.addLayout(row(self.sel_info, None,
                               button(u"Convertir en fog cards", self._convert, kind="flat",
                                      tip=u"Tes meshes sélectionnés (des planes posés à la main, un groupe...) "
                                          u"deviennent des fog cards : ils gardent leur place et leurs UV.")))
            # animer d'un coup
            body.addWidget(label(u"Animer d'un coup", "h2"))
            self.vmin = QtWidgets.QDoubleSpinBox()
            self.vmax = QtWidgets.QDoubleSpinBox()
            for sp_, v_ in ((self.vmin, 0.3), (self.vmax, 0.7)):
                sp_.setRange(0.0, 1.0)
                sp_.setDecimals(2)
                sp_.setSingleStep(0.05)
                sp_.setValue(v_)
                sp_.setMinimumWidth(64)
            self.seed = QtWidgets.QSpinBox()
            self.seed.setRange(0, 9999)
            self.seed.setValue(1)
            self.seed.setMinimumWidth(56)
            self.seed.setToolTip(u"Même seed = même tirage. Change-la pour un autre mélange.")
            body.addLayout(row(label(u"Vitesse au hasard entre", wrap=False), self.vmin, label(u"et", wrap=False),
                               self.vmax, label(u"seed", wrap=False), self.seed, None))
            body.addWidget(button(u"ANIMER LES CARTES", self._animate_all, kind="primary",
                                  tip=u"Sélection (groupes compris) ou, si rien n'est sélectionné, TOUTES les cartes "
                                      u"de la scène : animation activée, vitesse au hasard, chacune décalée dans "
                                      u"le temps. Un clic = un Ctrl+Z."))
            # 3. réglages
            self.who = label(u"", "dim")
            body.addWidget(label(u"3. Réglages", "h2"))
            self.all = QtWidgets.QCheckBox(u"Régler toutes les cartes de la scène")
            self.all.setToolTip(u"Coché : chaque réglage part sur toutes les cartes, sélectionnées ou non.")
            self.all.toggled.connect(lambda *_a: self._read())
            body.addWidget(self.all)
            body.addWidget(self.who)
            self.box = QtWidgets.QWidget()
            g = QtWidgets.QGridLayout(self.box)
            g.setContentsMargins(0, 0, 0, 0)
            g.setColumnMinimumWidth(0, 130)
            self.tint = QtWidgets.QPushButton()
            self.tint.setFixedHeight(22)
            self.tint.setToolTip(u"La teinte de la brume.")
            self.tint.clicked.connect(self._pick_tint)
            g.addWidget(label(u"Couleur", wrap=False), 0, 0)
            g.addWidget(self.tint, 0, 1, 1, 2)
            r = 1
            for attr, text, lo, hi, tip in SIMPLES:
                if attr == "vitesse":                  # la case juste au-dessus de la vitesse
                    self.anim = QtWidgets.QCheckBox(u"Animation")
                    self.anim.setToolTip(u"La carte bouge (au rendu, en lecture et en batch) ou reste figée.")
                    self.anim.toggled.connect(self._anim_toggled)
                    g.addWidget(self.anim, r, 1, 1, 2)
                    r += 1
                self._slider(g, r, attr, text, lo, hi, tip)
                r += 1
                if attr == "vitesse":                  # le sens, juste sous la vitesse
                    self.dir_sp = QtWidgets.QDoubleSpinBox()
                    self.dir_sp.setRange(0.0, 359.0)
                    self.dir_sp.setDecimals(0)
                    self.dir_sp.setSuffix(u"°")
                    self.dir_sp.setWrapping(True)
                    self.dir_sp.setMinimumWidth(70)
                    self.dir_sp.setToolTip(u"Le sens dans lequel la brume dérive dans la carte : 0 monte, 90 droite, "
                                           u"180 descend, 270 gauche (le contour ondule sur place).")
                    self.dir_sp.valueChanged.connect(lambda *_a: self._live("direction", self.dir_sp.value()))
                    fleches = QtWidgets.QHBoxLayout()
                    fleches.setSpacing(4)
                    for txt, ang, tip_ in DIRECTIONS:
                        b = button(txt, lambda a=ang: self.dir_sp.setValue(a), kind="flat", tip=tip_)
                        b.setFixedWidth(34)
                        fleches.addWidget(b)
                    fleches.addStretch(1)
                    g.addWidget(label(u"Direction", wrap=False), r, 0)
                    g.addLayout(fleches, r, 1)
                    g.addWidget(self.dir_sp, r, 2)
                    r += 1
            body.addWidget(self.box)
            body.addWidget(label(u"Les cartes prennent l'éclairage de la scène (ciel, soleil). Le reste des "
                                   u"réglages : Channel Box > Extra Attributes de la carte.", "faint"))
            body.addStretch(1)
            scroll.setWidget(host)
            layout.addWidget(scroll, 1)
            self.add_more(u"Scène d'exemple (nappes, ciel, soleil, caméra)", self._example)
            self.add_more(u"Timeline plus fluide (cartes d'avant)", self._lighten)
            self.add_more(u"Mettre à jour le shader des cartes", self._update, separator=True,
                          tip=u"Cartes faites avec une version d'avant : shader refait, réglages gardés.")
            self.add_more(u"Relier les maps au dossier de textures", self._relink,
                          tip=u"Après avoir déplacé le dossier : repointe les maps de toutes les cartes.")
            self.add_more(u"Ouvrir le dossier des textures", self._open_root)
            self.add_more(u"Sélectionner toutes les cartes", lambda: (cmds.select(toutes_les_cartes(), replace=True)))
            self._job = None
            try:
                self._job = cmds.scriptJob(event=["SelectionChanged", self._sel_later])
            except Exception:
                pass
            self._refresh()

        # -- curseurs ---------------------------------------------------------
        def _slider(self, g, r, attr, text, lo, hi, tip):
            lb = label(text, wrap=False)
            lb.setToolTip(tip)
            sl = QtWidgets.QSlider(QtCore.Qt.Horizontal)
            sl.setRange(0, 1000)
            sl.setToolTip(tip)
            sp = QtWidgets.QDoubleSpinBox()
            sp.setRange(lo, hi if attr in ("vitesse", "bruit") else hi * 10)
            sp.setDecimals(2)
            sp.setMinimumWidth(70)
            sp.setSingleStep((hi - lo) / 50.0)
            sl.valueChanged.connect(lambda *_a, sp=sp, sl=sl, lo=lo, hi=hi:
                                    sp.setValue(lo + (hi - lo) * sl.value() / 1000.0))
            sp.valueChanged.connect(lambda *_a, sp=sp, sl=sl, lo=lo, hi=hi, attr=attr: (
                sl.blockSignals(True), sl.setValue(int(round((min(sp.value(), hi) - lo) / (hi - lo) * 1000))),
                sl.blockSignals(False), self._live(attr, sp.value())))
            sl.sliderPressed.connect(self._drag_start)
            sl.sliderReleased.connect(self._drag_end)
            g.addWidget(lb, r, 0)
            g.addWidget(sl, r, 1)
            g.addWidget(sp, r, 2)
            self.ctrls[attr] = (sl, sp)

        def _live(self, attr, value):
            if self._loading:
                return
            try:
                if self._drag:
                    n = regler_simple(attr, value, self._cibles())
                else:
                    with undo_chunk("fogTune"):
                        n = regler_simple(attr, value, self._cibles())
                if not n:
                    self.status(u"Sélectionne une ou plusieurs fog cards.", "warn")
            except Exception as e:  # noqa : on veut savoir pourquoi
                import traceback
                traceback.print_exc()
                self.status(u"Réglage impossible : %s (détail dans le Script Editor)" % e, "error")

        @sur
        def _anim_toggled(self, on):
            if self._loading:
                return
            with undo_chunk("fogAnim"):
                n = regler("animate", bool(self.anim.isChecked()), self._cibles())
            if n:
                self.status(u"Animation %s sur %d carte(s)." % (u"activée" if self.anim.isChecked() else u"coupée",
                                                               len(n)), "ok")
            for w in list(self.ctrls["vitesse"]) + [self.dir_sp]:
                w.setEnabled(self.anim.isChecked())

        def _drag_start(self):
            if not self._drag:
                cmds.undoInfo(openChunk=True, chunkName="fogTune")
                self._drag = True

        def _drag_end(self):
            if self._drag:
                self._drag = False
                cmds.undoInfo(closeChunk=True)

        def closeEvent(self, event):
            self._drag_end()
            try:
                if self._job and cmds.scriptJob(exists=self._job):
                    cmds.scriptJob(kill=self._job, force=True)
            except Exception:
                pass
            super(FogCard, self).closeEvent(event)

        # -- dossier / formes -------------------------------------------------
        @sur
        def _refresh(self):
            nf, nt, vraies = etat_textures(self.root.text().strip() or None)
            self.info.setText(u"%d forme(s), %d texture(s)%s" % (nf, nt, u"" if vraies else
                                                                u" : pas de pack EasyFog ici" if not nt else
                                                                u" (textures de secours)"))
            self.secours.setVisible(not vraies and nf == 0)
            self._gallery()
            self._cards()

        @sur
        def _gallery(self):
            self.gal.clear()
            choisie = os.path.normcase(forme_choisie() or "")
            for f in formes():
                it = QtWidgets.QListWidgetItem(court(f)[:14])
                img = vignette(f)
                if img:
                    it.setIcon(QtGui.QIcon(img))
                it.setData(QtCore.Qt.UserRole, f)
                it.setToolTip(os.path.basename(f))
                self.gal.addItem(it)
                if os.path.normcase(f) == choisie:
                    it.setSelected(True)

        @sur
        def _shape_clicked(self, it):
            f = it.data(QtCore.Qt.UserRole)
            with undo_chunk("fogShape"):
                changees = choisir_forme(f)
            self._cards()
            self.status(u"Forme : %s%s" % (court(f), (u" -> %d carte(s)" % len(changees)) if changees
                                           else u" (CRÉER UNE CARTE pour la poser)"), "ok")

        @sur
        def _root_typed(self):
            regler_racine(self.root.text().strip())
            self._refresh()

        @sur
        def _root_pick(self):
            d = cmds.fileDialog2(fileMode=3, caption=u"Dossier des textures du Fog Card")
            if d:
                self.root.setText(regler_racine(d[0]))
                self._refresh()

        @sur
        def _open_root(self):
            from jerem_toolbox.tools.pipeline import workflow
            workflow.open_path(racine())

        @sur
        def _secours(self):
            QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.WaitCursor)
            try:
                faits = creer_textures_secours()
            finally:
                QtWidgets.QApplication.restoreOverrideCursor()
            self._refresh()
            self.status(u"%d texture(s) de secours écrite(s) dans %s" % (len(faits), dossier_textures()), "ok")

        # -- cartes -------------------------------------------------------------
        @sur
        def _create(self):
            if not formes():
                self.status(u"Aucune forme : règle le dossier de textures, ou crée les textures de secours.", "warn")
                return
            try:
                with undo_chunk("fogCreate"):
                    ctl = creer_simple(self.width_sp.value())
            except Exception as e:  # noqa : on veut savoir pourquoi
                import traceback
                traceback.print_exc()
                self.status(u"Création impossible : %s (détail dans le Script Editor)" % e, "error")
                return
            self._cards()
            self.status(u"Créée : %s (%s). Place-la dans le décor ; elle bouge au rendu." % (
                ctl, court(cmds.getAttr(ctl + ".opacityMap"))), "ok")

        @sur
        def _cards(self):
            self._loading = True
            self.cards.blockSignals(True)
            self.cards.clear()
            sel = set(cartes())
            for c in toutes_les_cartes():
                it = QtWidgets.QListWidgetItem(u"%s    %s" % (c, court(cmds.getAttr(c + ".opacityMap"))))
                it.setData(QtCore.Qt.UserRole, c)
                self.cards.addItem(it)
                it.setSelected(c in sel)
            self.cards.blockSignals(False)
            self._loading = False
            nsel, nmesh = len(cartes()), compter_a_convertir()
            self.sel_info.setText(u"%d carte(s) dans la scène · sélection : %d carte(s)%s" % (
                self.cards.count(), nsel, (u", %d mesh(es) à convertir" % nmesh) if nmesh else u""))
            self._read()

        @sur
        def _cards_clicked(self):
            tags = [it.data(QtCore.Qt.UserRole) for it in self.cards.selectedItems()]
            cmds.select([t for t in tags if cmds.objExists(t)], replace=True)

        def _sel_later(self):
            QtCore.QTimer.singleShot(0, self._sel_sync)

        @sur
        def _sel_sync(self):
            try:
                self._cards()
            except RuntimeError:                     # fenêtre détruite
                pass

        def _cibles(self):
            """Les cartes réglées : toutes celles de la scène si la case est cochée, sinon la sélection."""
            return toutes_les_cartes() if self.all.isChecked() else None

        @sur
        def _read(self):
            sel = cartes(self._cibles())
            self.box.setEnabled(bool(sel))
            self.who.setText((u"%s%d carte(s) : %s" % (u"Toute la scène, " if self.all.isChecked() else u"", len(sel),
                                                       u", ".join(sel[:3]) + (u" ..." if len(sel) > 3 else u"")))
                             if sel else u"Sélectionne des fog cards ou leur groupe (ou coche « toutes les cartes »).")
            if not sel:
                return
            v = lire(sel[0])
            self._loading = True
            for attr, (sl, sp) in self.ctrls.items():
                if attr in v:
                    sp.setValue(float(v[attr]))
            self.dir_sp.setValue(float(v.get("direction", 0.0)))
            on = bool(v.get("animate", True))
            self.anim.setChecked(on)
            for w in list(self.ctrls["vitesse"]) + [self.dir_sp]:
                w.setEnabled(on)
            col = QtGui.QColor.fromRgbF(*[max(0.0, min(1.0, c)) for c in v["tint"]])
            self.tint.setStyleSheet("background:%s;border:1px solid %s;border-radius:4px;" % (
                col.name(), style.C["line"]))
            self._loading = False

        @sur
        def _pick_tint(self):
            sel = cartes(self._cibles())
            if not sel:
                return
            cur = cmds.getAttr(sel[0] + ".tint")[0]
            c = QtWidgets.QColorDialog.getColor(QtGui.QColor.fromRgbF(*[max(0.0, min(1.0, x)) for x in cur]),
                                                self, u"Couleur de la brume")
            if c.isValid():
                with undo_chunk("fogTint"):
                    regler("tint", (c.redF(), c.greenF(), c.blueF()), sel)
                self._read()

        @sur
        def _convert(self):
            meshes = meshes_a_convertir()
            if not meshes:
                self.status(u"Sélectionne des meshes (ou leur groupe) qui ne sont pas encore des fog cards.", "warn")
                return
            with undo_chunk("fogConvert"):
                faites = convertir(meshes)
            self._cards()
            self.status(u"%d mesh(es) devenu(s) fog cards, déjà animé(s). Ctrl+Z pour revenir." % len(faites), "ok")

        @sur
        def _animate_all(self):
            with undo_chunk("fogAnimateAll"):
                faits = animer_tout(self._cibles(), self.vmin.value(), self.vmax.value(), self.seed.value())
            if not faits:
                self.status(u"Aucune fog card dans la sélection (ni dans la scène si rien n'est sélectionné).",
                            "warn")
                return
            vieilles = sans_direction(list(faits))
            if vieilles:
                self.status(u"%d carte(s) d'un ancien outil : ⋯ > Mettre à jour le shader des cartes, puis relance ANIMER "
                            u"(sinon pas de décalage)." % len(vieilles), "warn")
                return
            vs = [v for v, _d in faits.values()]
            self._read()
            self.status(u"%d carte(s) animée(s) : vitesse %.2f à %.2f, chacune décalée dans le temps (seed %d)." % (
                len(faits), min(vs), max(vs), self.seed.value()), "ok")

        @sur
        def _lighten(self):
            liste = cartes() or toutes_les_cartes()
            with undo_chunk("fogLighten"):
                n = sum(1 for c in liste if alleger(c))
            self.status(u"%d carte(s) allégée(s) sur %d : la timeline ne recalcule plus que le mouvement. Rendu "
                        u"identique." % (n, len(liste)) if n else u"Tes cartes sont déjà au format léger.", "ok")

        @sur
        def _update(self):
            with undo_chunk("fogUpdate"):
                faites = mettre_a_jour(cartes() or toutes_les_cartes())
            self._cards()
            self.status(u"Shader refait sur %d carte(s), réglages gardés." % len(faites), "ok")

        @sur
        def _relink(self):
            with undo_chunk("fogRelink"):
                faits = relier()
            for ctl, cle, avant, apres in faits:
                print(u"[Fog Card] %s.%s : %s -> %s" % (ctl, cle, avant, apres))
            self.status(u"%d map(s) repointée(s) vers le dossier (détail : Script Editor)." % len(faits), "ok")

        @sur
        def _example(self):
            from jerem_toolbox.tools.pipeline import examples
            examples.show(select="fog_card_demo")

    return FogCard.launch()
