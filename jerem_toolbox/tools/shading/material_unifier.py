# -----------------------------------------------------------------------------
# Jerem Toolbox | Material Unifier
# Categorie : shading    Lancement : launch()   (ou via la fenetre Toolbox)
# Origine   : BMS -> Maya Shader Builder v1.4 (hello2.txt)
# Integration : auto-lancement retire, chemins/prefixes studio neutralises,
#               logique d'origine conservee. Doc : docs/TOOLS.md#material-unifier
# -----------------------------------------------------------------------------
"""
=============================================================================
Material Unifier   v1.4   (Maya 2022 / MtoA)
(ex "BMS -> Maya Shader Builder")
=============================================================================

Deux etapes, deux onglets dans la meme fenetre :

  1  NETTOYAGE     ramene chaque materiau de la scene a un nom canonique,
                   puis fusionne tous ceux qui retombent sur le meme nom en
                   UN materiau et UN shadingEngine.
  2  CONSTRUCTION  construit un aiStandardSurface par materiau, a partir
                   d'un DOSSIER PARENT de textures :

    <racine>/UVmapping   textures mappees UV   -> file + place2dTexture
    <racine>/Triplanar   textures projetees    -> file + aiTriplanar
    <racine>/Baked       textures cuites       -> file + place2dTexture
    <racine>/Mask        masques RGB           -> file (Raw), canaux r/g/b

-----------------------------------------------------------------------------
NOUVEAU EN 1.4 - NETTOYAGE ET UNIFICATION
-----------------------------------------------------------------------------
    Metal_panel_large_UVmapping3            -> Metal_panel_large_UVmapping
    yellow_basic_Triplanar_mapping39        -> yellow_basic_Triplanar_mapping
    Greeble_B3                              -> Greeble_B
    Lights_B5                               -> Light_B      (NAME_ALIASES)
    Warehouse_03FBXASC04504_rusty1          -> Warehouse_03_rusty
    Mega_pipes_07FBXASC04508_chrome_ncl1_2  -> Mega_pipes_07_08_chrome

  Regles, appliquees en boucle :
    FBXASC   le FBX encode les caracteres interdits en FBXASCnnn (code
             ASCII). FBXASC045 est un tiret : 07FBXASC04508 = "07-08".
    RANGE    une plage 07-08 donne trois candidats : 07_08, 07 et 08.
             Le tiret est interdit dans un nom Maya ; cote textures il vaut
             "_" : Mega_pipes_07-08_chrome_metal.jpg a pour cle
             Mega_pipes_07_08_chrome.
    NCL/SG   suffixes FBX : _ncl1_2, SG, _mat ...
    DUP      chiffres colles au dernier mot par Maya : rusty1, B3,
             UVmapping3. Un nombre qui commence par 0 (A01) est garde.
    PLURIEL  Lights -> Light, seulement si une preuve le justifie.
    ALIAS    table NAME_ALIASES, prioritaire sur tout.

  Le candidat retenu est celui que les PREUVES designent, dans cet ordre :
    alias > textures du dossier (exact > approche) > nom des meshes
    assignes > preference (RANGE_FALLBACK)
  Warehouse_05-06 devient Warehouse_05 si les textures s'appellent
  Warehouse_05_*, Mega_pipes_07-08 reste 07_08 si les textures ou le mesh
  portent 07-08.

  Unification, par groupe de meme nom :
    - un survivant est choisi (un shader deja construit par ce script,
      sinon celui qui porte deja le bon nom, sinon le plus utilise)
    - les faces des autres shadingEngine passent dans le sien
      (sets -forceElement) : les assignations par face sont conservees
    - SG vides, materiaux en double et reseaux devenus orphelins sont
      supprimes
    - le survivant devient <nom>, son SG <nom>SG. Si <nom> est deja porte
      par un autre noeud (un mesh du meme nom), le materiau prend
      CLASH_SUFFIX. Jamais de numero ajoute par Maya.

  Chaque ligne a un nom editable et un bouton "alt" qui fait defiler les
  autres candidats et les noms des meshes. Deux lignes renommees pareil
  sont fusionnees a l'application. Un seul undo pour tout le nettoyage.

-----------------------------------------------------------------------------
NOUVEAU EN 1.4 - CONSTRUCTION
-----------------------------------------------------------------------------
  - memes regles de nom que le nettoyage, meme si on le saute
  - UVmapping / Triplanar_mapping sont neutres pour la recherche :
    Yellow_panel_UVmapping trouve Yellow_panel_color.jpg en "exact"
  - la projection se lit sur le nom du materiau (PROJECTION_FROM_NAME) :
    *_Triplanar_mapping recoit un aiTriplanar meme si la texture vient de
    UVmapping, et inversement. Le fichier du bon dossier est prefere quand
    il existe. Le mask garde sa propre projection.
  - selection vide = scene entiere ; portee modifiable dans la fenetre

-----------------------------------------------------------------------------
RAPPEL 1.0 - 1.3
-----------------------------------------------------------------------------
  Chaine de mask sur la basecolor, un correcteur par canal :
    Basecolor_FILE -> CC_Base -> CC_MaskR -> CC_MaskG -> CC_MaskB -> baseColor
  (bascule sur des blendColors si aiColorCorrect.mask n'existe pas)

    roughness   -> file.outColorR -> specularRoughness
    metalness   -> file.outColorR -> metalness
    normal      -> file -> aiNormalMap -> normalCamera
    opacity     -> file.outColor -> opacity
    emissive    -> file.outColor -> emissionColor  (+ emission)
    refraction  -> file.outColorR -> transmission
    ao / height : indexes puis ignores

  Le type de map est lu sur le DERNIER token du nom de fichier
  ("Metal_panel_color.jpg" est une basecolor). Le mask a sa propre
  recherche (exact, base, variante, prefixe) et peut porter son type au
  milieu du nom (Cooling_tower_mask_main.jpg). Les doublons FBX d'un meme
  materiau sont fusionnes en une ligne (x14).

  La construction ne cree aucun shadingEngine : le shader est branche sur
  le surfaceShader des SG en place.

USAGE
  Script Editor > onglet Python > coller > executer.
  Le dossier parent des textures est demande, puis la fenetre s'ouvre sur
  le nettoyage s'il y a quelque chose a nettoyer, sinon sur la
  construction.
=============================================================================
"""

import os
import re
from functools import partial

import maya.cmds as cmds


# =========================================================================
# OPTIONS
# =========================================================================

# Racine des textures. "" pour la demander au lancement.
TEXTURE_ROOT = ""

# Toujours demander le dossier au lancement, meme si un dossier est memorise
ASK_TEXTURE_ROOT_FIRST = True

# optionVar qui memorise le dernier dossier utilise
OPTION_VAR_ROOT = "bmsShaderTextureRoot"

# Sous-dossiers scannes, dans cet ordre. [] pour scanner la racine seule.
SCAN_SUBFOLDERS = ["UVmapping", "Triplanar", "Baked", "Mask"]

# Descendre dans les sous-sous-dossiers
SCAN_RECURSIVE = True

# Extensions scannees
TEXTURE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".exr", ".tga")

# Sous-dossiers qui declenchent un aiTriplanar (comparaison en minuscules)
TRIPLANAR_FOLDERS = ["triplanar"]

# Tokens qui declenchent un aiTriplanar meme hors du dossier Triplanar
TRIPLANAR_NAME_TOKENS = ["triplanar", "tri"]

# "SELECTION" = materiaux de la selection, "ALL" = toute la scene.
# Une selection vide bascule sur la scene entiere. Modifiable dans la fenetre.
TARGET = "SELECTION"

# Afficher la fenetre. False = nettoie puis construit tout ce qui peut l'etre.
SHOW_UI = True

# Ignorer initialShadingGroup
SKIP_DEFAULT_SG = True

# "REUSE"   reutilise les noeuds deja crees et met a jour les branchements
# "REPLACE" supprime le reseau precedent portant nos noms puis reconstruit
# "SKIP"    laisse tranquille tout materiau deja equipe d'un shader a nous
REBUILD = "REUSE"

# Etat par defaut de la case "mask" quand un mask est trouve
USE_MASK_CHAIN_DEFAULT = True

# Canaux du mask utilises, dans l'ordre de la chaine
MASK_CHANNELS = ["r", "g", "b"]

# "AUTO" teste aiColorCorrect.mask, sinon "CC_MASK" ou "BLEND" en force
MASK_MODE = "AUTO"

# Valeurs posees sur le correcteur de base
BASE_CC_DEFAULTS = {}

# Valeurs posees sur les correcteurs de canaux. Placeholders a figer apres
# reglage dans l'Attribute Editor.
MASK_CC_DEFAULTS = {
    "r": {"saturation": 0.60, "exposure": -0.30},
    "g": {"saturation": 1.15, "exposure": 0.25},
    "b": {"saturation": 0.50, "exposure": -0.60},
}

# Creer un place2dTexture par file node UV / Baked
CREATE_PLACE2D = True

# aiTriplanar
TRIPLANAR_DEFAULT_SCALE = 100.0
TRIPLANAR_BLEND = 0.5
TRIPLANAR_COORD_SPACE = 1
# {"cle_materiau_en_minuscules": scale}
TRIPLANAR_SCALE_OVERRIDES = {}

# Colorspaces (noms de la config OCIO par defaut de Maya 2022)
COLORSPACE_SRGB = "sRGB"
COLORSPACE_RAW = "Raw"

# Valeur posee sur emission quand une emissive est trouvee
EMISSION_STRENGTH = 1.0

# Valeurs posees sur le aiStandardSurface
SHADER_DEFAULTS = {"base": 1.0, "specular": 1.0, "coatRoughness": 0.03}

# Passer aiOpaque a off sur les shapes quand une opacity est branchee
SET_AI_OPAQUE_OFF = True

# Nombre maximum de tokens retires pour trouver une cle plus courte
MAX_KEY_STRIP = 3

# Nombre minimum de tokens de tete communs pour accepter une cle floue
FUZZY_MIN_TOKENS = 1

# Recherche de mask dediee : retrait d'un token quelconque du nom du
# materiau pour retomber sur la cle du mask (gestion des variantes).
MASK_SEARCH_VARIANTS = True

# Tokens de variante testes en priorite lors de cette recherche
MASK_VARIANT_TOKENS = [
    "chrome", "clean", "dirty", "grimy", "rust", "rusty", "worn",
    "weathered", "damaged", "broken", "paint", "painted", "new", "old",
    "shiny", "matte", "wet", "dry", "alt", "var", "variant", "version",
]

# Tokens de tete communs exiges pour accepter un mask par simple prefixe
MASK_MIN_COMMON_TOKENS = 2

# S'il n'existe qu'un seul mask dans tout le scan, le donner a tout le
# monde. Pratique sur un asset unique, dangereux sur une bibliotheque.
MASK_SINGLE_FALLBACK = False

# Types dont le token peut se trouver AU MILIEU du nom, suivi d'un
# qualificatif : Cooling_tower_mask_main.jpg -> cle Cooling_tower + mask.
MIDWORD_TYPES = ("mask",)

# Nombre maximum de tokens toleres APRES le token de type
MIDWORD_MAX_TAIL = 2

# Nombre de tokens de queue parasites tolere avant le token de type
# ('..._mask_01.jpg', '..._mask_v2.jpg'). 0 pour revenir au comportement 1.0
CLASSIFY_SCAN_DEPTH = 2

# Tokens de fin ignores avant lecture du type (resolutions, UDIM)
STRIP_TOKENS = ["1k", "2k", "4k", "8k", "16k", "udim", "tx"]

# Nettoyer les suffixes ajoutes par l'import FBX. False = noms bruts.
STRIP_FBX_NOISE = True

# Suffixes parasites retires en boucle : (motif, flags, etiquette).
# 1.4 : _mat / _shader exigent un "_" ou une majuscule collee, pour ne plus
# couper "Format" en "For" ou "Doormat" en "Door".
FBX_NOISE_RES = (
    (r"_?ncl\d+(?:_\d+)*$", re.IGNORECASE, "NCL"),
    (r"(?:_[Ss][Gg]|SG)\d*$", 0, "SG"),
    (r"_(?:mat|mtl|material|shader|shd|sh|surf)\d*$", re.IGNORECASE, "MAT"),
    (r"(?<=[a-z0-9])(?:Mat|Mtl|Material|Shader)\d*$", 0, "MAT"),
    (r"_fbx\d*$", re.IGNORECASE, "FBX"),
)

# Nom retenu quand le materiau et son shadingEngine ne disent pas la meme
# chose. "AUTO" = celui qui trouve le plus de textures (recommande),
# "MAT" = toujours le materiau, "SG" = toujours le shadingEngine.
PREFER_SG_NAME = "AUTO"

# Fusionner les materiaux qui retombent sur le meme nom (une ligne, un
# shader branche sur tous les SG du groupe).
MERGE_DUPLICATES = True

# Exiger la meme cle de texture pour fusionner deux materiaux.
MERGE_REQUIRE_SAME_KEY = True

# Suffixes des noeuds crees
SHADER_SUFFIX = "_MAT"
FILE_SUFFIX = "_FILE"
P2D_SUFFIX = "_P2D"
TRI_SUFFIX = "_TRI"
CC_SUFFIX = "_CC"
NORMALMAP_SUFFIX = "_NormalMap"

# Journal detaille
VERBOSE = True

# -------------------------------------------------------------------------
# NETTOYAGE / UNIFICATION (1.4)
# -------------------------------------------------------------------------

# Ouvrir la fenetre sur l'onglet Nettoyage quand il y a quelque chose a faire
OPEN_ON_SANITIZE = True

# Sans fenetre (SHOW_UI = False) : nettoyer avant de construire
SANITIZE_BEFORE_BUILD = True

# Decoder FBXASCnnn (caractere encode par le FBX, 045 = "-")
DECODE_FBXASC = True

# Retirer les chiffres colles au dernier mot par Maya (rusty1, B3,
# UVmapping3). Un nombre qui commence par 0 (A01) n'est jamais retire, et
# le nom brut reste candidat : si les textures le confirment, il gagne.
STRIP_DUP_DIGITS = True

# Plage "07-08" quand rien ne tranche (ni texture ni mesh) :
# "FIRST" -> 07     "KEEP" -> 07_08     "LAST" -> 08
RANGE_FALLBACK = "FIRST"

# Tester le singulier des mots en -s (Lights -> Light). Ne gagne que sur
# preuve : une texture ou un mesh qui porte le singulier.
TRY_SINGULAR = True

# Renommages forces, prioritaires sur tout (cle sans casse imposee).
NAME_ALIASES = {
    "Lights_B": "Light_B",
}

# Mots de projection neutres pour la recherche de textures :
# Yellow_panel_UVmapping cherche aussi Yellow_panel en "exact".
MAPPING_TOKENS_NEUTRAL = True
MAPPING_TOKEN_SEQS = (
    ("triplanar", "mapping"),
    ("uv", "mapping"),
    ("triplanarmapping",),
    ("uvmapping",),
    ("triplanar",),
)

# Lire la projection sur le nom du materiau : *Triplanar* -> aiTriplanar,
# *UVmapping* -> place2dTexture, quel que soit le dossier de la texture.
PROJECTION_FROM_NAME = True

# Fusionner les shadingEngine d'un meme groupe (faces deplacees).
# False = un seul materiau branche sur plusieurs SG.
UNIFY_MERGE_SG = True

# Supprimer les file / place2d / bump ... qui n'alimentaient plus que les
# materiaux supprimes
PURGE_ORPHAN_NETWORK = True

# Renommer le shadingEngine survivant en <nom> + SG_SUFFIX
RENAME_SG = True
SG_SUFFIX = "SG"

# Noms generiques de Maya : lambert7, phong3, blinn2 ... ne sont jamais
# nettoyes ni fusionnes (ce sont des materiaux differents).
GENERIC_NAMES = (
    "lambert", "phong", "phonge", "blinn", "anisotropic", "surfaceshader",
    "layeredshader", "rampshader", "standardsurface", "aistandardsurface",
    "aiflat", "aiutility", "aishadowmatte", "aimix", "usdpreviewsurface",
    "material", "shader", "initialshadinggroup", "initialparticlese",
)

# Suffixe pris par le materiau quand son nom est deja porte par un autre
# noeud (typiquement un mesh du meme nom). Reconnu et retire par les regles.
CLASH_SUFFIX = "_mtl"

# =========================================================================
# TABLES DE TYPES
# =========================================================================

# Dernier token du nom de fichier -> type interne
TYPE_BY_SUFFIX = {
    "color": "basecolor",
    "colour": "basecolor",
    "basecolor": "basecolor",
    "basecolour": "basecolor",
    "albedo": "basecolor",
    "diffuse": "basecolor",
    "diff": "basecolor",
    "base": "basecolor",
    "normal": "normal",
    "nrm": "normal",
    "norm": "normal",
    "nrml": "normal",
    "rough": "roughness",
    "roughness": "roughness",
    "rgh": "roughness",
    "metal": "metalness",
    "metalness": "metalness",
    "metallic": "metalness",
    "mtl": "metalness",
    "alpha": "opacity",
    "opacity": "opacity",
    "transparency": "opacity",
    "emission": "emissive",
    "emissive": "emissive",
    "emit": "emissive",
    "mask": "mask",
    "masks": "mask",
    "refraction": "refraction",
    "refract": "refraction",
    "transmission": "refraction",
    "ao": "ao",
    "occlusion": "ao",
    "ambientocclusion": "ao",
    "height": "height",
    "disp": "height",
    "displacement": "height",
}

# type interne -> (attribut du shader, nature, colorspace)
TYPE_TARGET = {
    "basecolor":  ("baseColor", "color", COLORSPACE_SRGB),
    "roughness":  ("specularRoughness", "float", COLORSPACE_RAW),
    "metalness":  ("metalness", "float", COLORSPACE_RAW),
    "opacity":    ("opacity", "color", COLORSPACE_RAW),
    "emissive":   ("emissionColor", "color", COLORSPACE_SRGB),
    "normal":     ("normalCamera", "vector", COLORSPACE_RAW),
    "refraction": ("transmission", "float", COLORSPACE_RAW),
    "mask":       (None, "data", COLORSPACE_RAW),
}

# Indexes mais jamais branches
IGNORED_TYPES = ["ao", "height"]

# Ordre d'affichage dans les rapports
TYPE_ORDER = ["basecolor", "mask", "roughness", "metalness", "normal",
              "opacity", "emissive", "refraction", "ao", "height"]

UDIM_RE = re.compile(r"^1\d{3}$")
SEP_RE = re.compile(r"[\s\-\.]+")

# Tokens de queue tolerables entre le type et la fin du nom de fichier
TAIL_NOISE_RE = re.compile(r"^(\d{1,4}|v\d{1,3}|[a-z]|copy|final|new)$",
                           re.IGNORECASE)

DEFAULT_MATERIALS = ("lambert1", "standardSurface1", "particleCloud1")

# Rempli a l'execution
MASK_MODE_ACTIVE = ""
TRIPLANAR_SCALE_VARIANT = ""


# =========================================================================
# JOURNAL
# =========================================================================

def log(msg):
    if VERBOSE:
        print("  " + msg)


def title(msg):
    print("")
    print("=" * 74)
    print(msg)
    print("=" * 74)



# =========================================================================
# NOMS ET TOKENS
# =========================================================================

def normalize(name):
    """Ramene tous les separateurs sur '_'."""
    return SEP_RE.sub("_", name).strip("_")


def tokens_of(name):
    return [t for t in normalize(name).split("_") if t]


def strip_trailing_noise(toks):
    """Retire les tokens de fin sans interet (resolution, UDIM)."""
    out = list(toks)
    changed = True
    while changed and len(out) > 1:
        changed = False
        low = out[-1].lower()
        if low in STRIP_TOKENS or UDIM_RE.match(low):
            out.pop()
            changed = True
    return out


def classify(filename):
    """Retourne (cle_materiau, type) en lisant le dernier token utile.

    'Metal_panel_color.jpg'     -> ('Metal_panel', 'basecolor')
    'Generator_A_01_mask.jpg'   -> ('Generator_A_01', 'mask')
    'Generator_A_01_mask_01.jpg'-> ('Generator_A_01', 'mask')
    'Red_panel_UVmapping_001_roughness.jpg' -> ('Red_panel_UVmapping_001',
                                                'roughness')

    Seuls des tokens de queue clairement parasites (chiffres, v2, lettre
    isolee, copy, final) sont franchis, au plus CLASSIFY_SCAN_DEPTH fois.
    Un token porteur de sens ne l'est jamais : 'Metal_panel_chrome.jpg'
    reste sans type, comme en 1.0.
    """
    stem = os.path.splitext(os.path.basename(filename))[0]
    toks = strip_trailing_noise(tokens_of(stem))
    back = 0
    while len(toks) >= 2:
        mtype = TYPE_BY_SUFFIX.get(toks[-1].lower())
        if mtype:
            return ("_".join(toks[:-1]), mtype)
        if back >= CLASSIFY_SCAN_DEPTH:
            return classify_midword(stem)
        if not TAIL_NOISE_RE.match(toks[-1]):
            return classify_midword(stem)
        toks = toks[:-1]
        back += 1
    return classify_midword(stem)


def classify_midword(stem):
    """Rattrapage des noms <cle>_<type>_<qualificatif>.

    'Cooling_tower_mask_main.jpg' -> ('Cooling_tower', 'mask')
    Seuls les types de MIDWORD_TYPES sont acceptes au milieu du nom, et
    seulement si au plus MIDWORD_MAX_TAIL tokens suivent, aucun n'etant
    lui-meme un type.
    """
    if not MIDWORD_TYPES:
        return (None, None)
    toks = strip_trailing_noise(tokens_of(stem))
    for i in range(len(toks) - 1, 0, -1):
        mtype = TYPE_BY_SUFFIX.get(toks[i].lower())
        if not mtype or mtype not in MIDWORD_TYPES:
            continue
        tail = toks[i + 1:]
        if not tail or len(tail) > MIDWORD_MAX_TAIL:
            continue
        if [t for t in tail if TYPE_BY_SUFFIX.get(t.lower())]:
            continue
        return ("_".join(toks[:i]), mtype)
    return (None, None)


def candidate_keys(name):
    """Cles candidates par retrait progressif des tokens de fin.

    'Red_panel_UVmapping_001' -> ['Red_panel_UVmapping_001',
                                  'Red_panel_UVmapping',
                                  'Red_panel',
                                  'Red']
    """
    toks = tokens_of(name)
    keys = []
    for i in range(0, MAX_KEY_STRIP + 1):
        if len(toks) - i < 1:
            break
        keys.append("_".join(toks[:len(toks) - i]))
    seen = []
    for k in keys:
        if k and k not in seen:
            seen.append(k)
    return seen


def mask_search_keys(name):
    """Cles candidates pour le mask, de la plus precise a la plus vague.

    Retourne une liste de tuples (cle, origine). Le classement se fait sur
    le nombre de tokens conserves : une cle longue obtenue par retrait
    d'une variante passe devant une cle courte obtenue par retrait de fin.
    """
    toks = tokens_of(name)
    if not toks:
        return []
    prio = {"exact": 0, "base": 1, "variante": 2}
    found = {}

    def add(parts, how):
        if not parts:
            return
        key = "_".join(parts)
        low = key.lower()
        old = found.get(low)
        rank = (-len(parts), prio[how])
        if old is None or rank < old[0]:
            found[low] = (rank, key, how)

    # 1. cle exacte puis retrait progressif des tokens de fin
    for i in range(len(toks), 0, -1):
        add(toks[:i], "exact" if i == len(toks) else "base")

    # 2. retrait d'un token, variantes connues d'abord
    if MASK_SEARCH_VARIANTS and len(toks) > 1:
        known = [i for i, t in enumerate(toks)
                 if t.lower() in MASK_VARIANT_TOKENS]
        others = [i for i in range(len(toks) - 1, -1, -1) if i not in known]
        for i in known + others:
            rest = toks[:i] + toks[i + 1:]
            for j in range(len(rest), 0, -1):
                add(rest[:j], "variante")

    ordered = sorted(found.values(), key=lambda v: v[0])
    return [(key, how) for rank, key, how in ordered]


def mask_index(index):
    """Sous-index {cle_minuscule: entree} limite aux masks."""
    masks = {}
    for key, slot in index.items():
        entry = slot.get("mask")
        if entry:
            masks[key] = entry
    return masks


def find_mask(mat_name, masks):
    """Retourne (entree, origine, cle) ou (None, '', '')."""
    if not masks:
        return (None, "", "")

    for key, how in mask_search_keys(mat_name):
        entry = masks.get(key.lower())
        if entry:
            return (entry, how, entry.get("key", key))

    # plus longue tete commune, dans les deux sens
    mtoks = tokens_of(mat_name)
    best = None
    best_key = ""
    best_common = 0
    best_len = 0
    for key in sorted(masks.keys()):
        ktoks = tokens_of(key)
        common = common_head(mtoks, ktoks)
        if common < MASK_MIN_COMMON_TOKENS or common < 1:
            continue
        if common > best_common or (common == best_common
                                    and len(ktoks) < best_len):
            best = masks[key]
            best_key = key
            best_common = common
            best_len = len(ktoks)
    if best:
        return (best, "prefixe", best.get("key", best_key))

    if MASK_SINGLE_FALLBACK and len(masks) == 1:
        only = list(sorted(masks.keys()))[0]
        return (masks[only], "unique",
                masks[only].get("key", only))

    return (None, "", "")


def short_name(name):
    """Nom court, sans chemin DAG ni namespace."""
    return str(name).split("|")[-1].split(":")[-1]


def base_material_name(name):
    """Retire notre suffixe de shader pour rendre les relances idempotentes."""
    short = short_name(name)
    if SHADER_SUFFIX and short.endswith(SHADER_SUFFIX):
        short = short[:-len(SHADER_SUFFIX)]
    return short


# =========================================================================
# NOM CANONIQUE (1.4)
# =========================================================================

FBXASC_RE = re.compile(r"FBXASC(\d{3})", re.IGNORECASE)
RANGE_RE = re.compile(r"(?<![0-9])(\d+)\s*-\s*(\d+)(?![0-9])")
DUP_DIGITS_RE = re.compile(r"(?<=[A-Za-z])[1-9]\d*$")
SHAPE_RE = re.compile(r"Shape\d*$")
NOISE_RES = [(re.compile(p, f), tag) for p, f, tag in FBX_NOISE_RES]

RANGE_SUBS = {"KEEP": r"\1_\2", "FIRST": r"\1", "LAST": r"\2"}
RANGE_ORDERS = {
    "FIRST": ("FIRST", "KEEP", "LAST"),
    "KEEP": ("KEEP", "FIRST", "LAST"),
    "LAST": ("LAST", "KEEP", "FIRST"),
}

# caches, vides a chaque lancement
_TEX_CACHE = {}
_KEY_TOKS = {}
_SG_MESH_CACHE = {}


def reset_caches():
    _TEX_CACHE.clear()
    _KEY_TOKS.clear()
    _SG_MESH_CACHE.clear()


def decode_fbxasc(name):
    """FBXASC045 -> '-', FBXASC032 -> ' ' ..."""
    def rep(m):
        code = int(m.group(1))
        return chr(code) if 32 <= code < 127 else "_"
    return FBXASC_RE.sub(rep, name)


def legalize(name):
    """Caracteres legaux Maya, separateurs ramenes a un seul '_'."""
    out = re.sub(r"[^0-9A-Za-z_]+", "_", name or "")
    return re.sub(r"_+", "_", out).strip("_")


def strip_noise(name, dup=True):
    """Retire en boucle le bruit FBX et, si dup, les chiffres de doublon.

    Retourne (nom, etiquettes).
    """
    out = name
    tags = []
    changed = True
    while changed and out:
        changed = False
        if STRIP_FBX_NOISE:
            for rx, tag in NOISE_RES:
                new = rx.sub("", out).strip("_- .")
                if new and new != out:
                    out = new
                    changed = True
                    if tag not in tags:
                        tags.append(tag)
        if dup and STRIP_DUP_DIGITS:
            new = DUP_DIGITS_RE.sub("", out)
            if new and new != out and re.search("[A-Za-z]", new):
                out = new
                changed = True
                if "DUP" not in tags:
                    tags.append("DUP")
    return out, tags


def singular_variants(name):
    """Lights_B -> ['Light_B']. Un seul mot mis au singulier a la fois."""
    toks = name.split("_")
    out = []
    for i, t in enumerate(toks):
        low = t.lower()
        if len(t) > 3 and t.isalpha() and low.endswith("s") \
                and not low.endswith("ss"):
            nt = list(toks)
            nt[i] = t[:-1]
            out.append("_".join(nt))
    return out


def alias_of(name):
    low = name.lower()
    for src, dst in NAME_ALIASES.items():
        if legalize(src).lower() == low:
            return legalize(dst)
    return ""


def name_variants(raw):
    """Candidats [(nom, etiquettes)] du plus prefere au moins prefere.

    Aucune preuve n'est consultee ici : l'ordre ne sert qu'a departager
    des candidats que les textures et les meshes ne distinguent pas.
    """
    short = base_material_name(raw)
    head = []
    txt = short
    if DECODE_FBXASC and FBXASC_RE.search(txt):
        txt = decode_fbxasc(txt)
        head.append("FBXASC")

    forms = []
    if RANGE_RE.search(txt):
        order = RANGE_ORDERS.get(str(RANGE_FALLBACK).upper(),
                                 RANGE_ORDERS["FIRST"])
        for mode in order:
            forms.append((RANGE_RE.sub(RANGE_SUBS[mode], txt),
                          ["RANGE:" + mode.lower()]))
    else:
        forms.append((txt, []))

    base = []
    for form, ftags in forms:
        legal = legalize(form)
        if not legal:
            continue
        for dup in (True, False):
            clean, ntags = strip_noise(legal, dup)
            base.append((clean, head + ftags + ntags))

    # retraits partiels (Tank_V82 -> Tank_V8), departages par les preuves
    partial_cuts = []
    if STRIP_DUP_DIGITS:
        for name, tags in base:
            m = DUP_DIGITS_RE.search(name)
            if not m or "DUP" in tags:
                continue
            digits = m.group(0)
            for k in range(1, len(digits)):
                partial_cuts.append((name[:-k], tags + ["DUP"]))

    out = []
    for name, tags in base:
        al = alias_of(name)
        if al:
            out.append((al, tags + ["ALIAS"]))
    out += base
    out += partial_cuts
    if TRY_SINGULAR:
        for name, tags in base:
            for s in singular_variants(name):
                out.append((s, tags + ["PLURIEL"]))

    final = []
    seen = set()
    for name, tags in out:
        if name and name[0].isdigit():
            name = "m_" + name
        if name and name.lower() not in seen:
            seen.add(name.lower())
            final.append((name, tags))
    if not final:
        final = [(legalize(short) or short, [])]
    return final


def key_tokens(key):
    toks = _KEY_TOKS.get(key)
    if toks is None:
        toks = _KEY_TOKS[key] = [t.lower() for t in tokens_of(key)]
    return toks


def texture_rank(name, index):
    """(rang de niveau, profondeur de cle, niveau) pour un nom candidat."""
    if not index:
        return (0, 0, "none")
    low = name.lower()
    hit = _TEX_CACHE.get(low)
    if hit is None:
        maps, level, score, key = match_material(name, index, None)
        depth = len(tokens_of(key)) if level in ("exact", "approx") else 0
        hit = (LEVEL_RANK.get(level, 0), depth, level or "none")
        _TEX_CACHE[low] = hit
    return hit


def mesh_forms(raw):
    """Formes nettoyees d'un nom de mesh (plage gardee, doublon retire)."""
    short = short_name(raw)
    short = SHAPE_RE.sub("", short) or short
    if DECODE_FBXASC:
        short = decode_fbxasc(short)
    legal = legalize(RANGE_RE.sub(r"\1_\2", short))
    out = []
    if STRIP_DUP_DIGITS:
        dup = DUP_DIGITS_RE.sub("", legal)
        if dup and re.search("[A-Za-z]", dup):
            out.append(dup)
    if legal and legal not in out:
        out.append(legal)
    return out


def mesh_token_lists(mesh_names):
    out = []
    for m in mesh_names or []:
        for form in mesh_forms(m):
            toks = [t.lower() for t in form.split("_") if t]
            if toks and toks not in out:
                out.append(toks)
    return out


def mesh_rank(name, mesh_toks):
    """2 = un mesh porte exactement ce nom, 1 = un mesh commence par ce nom."""
    toks = [t.lower() for t in name.split("_") if t]
    best = 0
    for m in mesh_toks or []:
        if m == toks:
            return 2
        if len(m) > len(toks) and m[:len(toks)] == toks:
            best = 1
    return best


def resolve_name(raw, index=None, mesh_toks=None):
    """Choisit le nom canonique d'un materiau ou d'un SG.

    Retourne {"name", "tags", "level", "alts"}. Classement :
    alias > niveau texture > profondeur de cle > mesh > preference.
    """
    scored = []
    for pref, (name, tags) in enumerate(name_variants(raw)):
        tex = texture_rank(name, index)
        rank = (1 if "ALIAS" in tags else 0, tex[0], tex[1],
                mesh_rank(name, mesh_toks), -pref)
        scored.append((rank, name, tags, tex[2]))
    scored.sort(key=lambda s: s[0], reverse=True)
    top = scored[0]
    return {"name": top[1], "tags": list(top[2]), "level": top[3],
            "alts": [s[1] for s in scored]}


def is_generic_name(name, ntype=""):
    """Vrai pour lambert, phong, blinn ... (et le type du noeud)."""
    low = (name or "").lower()
    return low in GENERIC_NAMES or (ntype and low == ntype.lower())


def material_key_name(name):
    """Nom exploitable pour la recherche de textures (sans preuve)."""
    return resolve_name(name)["name"] or short_name(name)


def clean_fbx_noise(name):
    """Compatibilite 1.3 : nom nettoye, sans chiffres de doublon retires."""
    return strip_noise(legalize(short_name(name)), dup=False)[0]


def noise_tag(raw):
    """Partie retiree par le nettoyage, utilisable comme discriminant."""
    short = base_material_name(raw)
    clean = material_key_name(raw)
    tag = ""
    if clean and short.lower().startswith(clean.lower()):
        tag = short[len(clean):]
    return re.sub(r"[^0-9A-Za-z_]+", "_", tag).strip("_")


def sanitize_base(name):
    """Base de noeud legale pour Maya."""
    out = re.sub(r"[^0-9A-Za-z_]+", "_", short_name(name)).strip("_")
    if out and out[0].isdigit():
        out = "m_" + out
    return out


def name_projection(name):
    """'tri', 'uv' ou '' selon ce que le nom du materiau annonce."""
    low = [t.lower() for t in tokens_of(name)]
    if any("triplanar" in t for t in low) or \
            any(t in TRIPLANAR_NAME_TOKENS for t in low):
        return "tri"
    if "uv" in low or any(t.startswith("uvmapping") for t in low):
        return "uv"
    return ""


def apply_projection(maps, proj):
    """Force la projection annoncee par le nom (sauf pour le mask).

    Parmi les fichiers trouves pour un type, celui du bon dossier est
    prefere ; sinon le premier est repris avec la projection forcee.
    """
    if not proj or not maps:
        return maps
    want = proj == "tri"
    out = {}
    for mtype, entry in maps.items():
        if mtype == "mask":
            out[mtype] = entry
            continue
        pick = entry
        for cand in [entry] + list(entry.get("alts") or []):
            if bool(cand.get("triplanar")) == want:
                pick = cand
                break
        new = dict(pick)
        if bool(new.get("triplanar")) != want:
            new["forced"] = True
        new["triplanar"] = want
        out[mtype] = new
    return out


# =========================================================================
# SCAN DU DOSSIER
# =========================================================================

def collect_files(root):
    """Retourne une liste de (chemin, etiquette_sous_dossier)."""
    out = []
    subs = []
    for s in SCAN_SUBFOLDERS:
        p = os.path.join(root, s)
        if os.path.isdir(p):
            subs.append((s, p))

    def add_dir(path, label, recursive):
        if recursive:
            for cur, dirs, names in os.walk(path):
                for n in sorted(names):
                    if n.lower().endswith(tuple(TEXTURE_EXTENSIONS)):
                        out.append((os.path.join(cur, n), label))
        else:
            for n in sorted(os.listdir(path)):
                full = os.path.join(path, n)
                if os.path.isfile(full) and \
                        n.lower().endswith(tuple(TEXTURE_EXTENSIONS)):
                    out.append((full, label))

    if subs:
        for label, path in subs:
            add_dir(path, label, SCAN_RECURSIVE)
        # fichiers poses directement dans la racine
        add_dir(root, "", False)
    else:
        if SCAN_RECURSIVE:
            for cur, dirs, names in os.walk(root):
                rel = os.path.relpath(cur, root)
                label = "" if rel == "." else rel.split(os.sep)[0]
                for n in sorted(names):
                    if n.lower().endswith(tuple(TEXTURE_EXTENSIONS)):
                        out.append((os.path.join(cur, n), label))
        else:
            add_dir(root, "", False)
    return out


def is_triplanar(label, filename):
    if label and label.lower() in TRIPLANAR_FOLDERS:
        return True
    low = [t.lower() for t in tokens_of(os.path.basename(filename))]
    for t in TRIPLANAR_NAME_TOKENS:
        if t in low:
            return True
    return False


def scan_textures(root):
    """Construit l'index {cle_minuscule: {type: entree}}.

    1.4 : les fichiers de meme cle et meme type trouves dans d'autres
    dossiers sont gardes dans entree["alts"] (choix de la projection).
    """
    index = {}
    if not root:
        title("SCAN DES TEXTURES")
        print("Aucun dossier : le nettoyage tourne sans preuve de texture.")
        return index
    files = collect_files(root)
    kept = 0
    skipped = []
    labels = {}
    for path, label in files:
        key, mtype = classify(path)
        if not key or not mtype:
            skipped.append(os.path.basename(path))
            continue
        entry = {
            "path": path.replace("\\", "/"),
            "type": mtype,
            "key": key,
            "folder": label,
            "triplanar": is_triplanar(label, path),
        }
        slot = index.setdefault(key.lower(), {})
        if mtype in slot:
            # premiere trouvee gardee, l'ordre de SCAN_SUBFOLDERS decide
            slot[mtype].setdefault("alts", []).append(entry)
            continue
        slot[mtype] = entry
        labels[label] = labels.get(label, 0) + 1
        kept += 1

    title("SCAN DES TEXTURES")
    print("Racine : " + root)
    print("%d texture(s) indexee(s) / %d sous-dossier(s)"
          % (kept, len([l for l in labels if l])))
    for label in sorted(labels.keys()):
        print("   %-12s %d fichier(s)" % (label or "<racine>", labels[label]))
    if skipped:
        print("%d fichier(s) sans type reconnaissable, ignore(s)"
              % len(skipped))
        for n in skipped[:10]:
            log("ignore : " + n)
    return index


# =========================================================================
# CORRESPONDANCE MATERIAU -> TEXTURES
# =========================================================================

def common_head(a, b):
    n = 0
    for x, y in zip(a, b):
        if x.lower() != y.lower():
            break
        n += 1
    return n


def strip_mapping_tokens(name):
    """Yellow_panel_UVmapping -> Yellow_panel (jamais vide)."""
    toks = tokens_of(name)
    low = [t.lower() for t in toks]
    for seq in MAPPING_TOKEN_SEQS:
        n = len(seq)
        i = 0
        while i + n <= len(low):
            if tuple(low[i:i + n]) == tuple(seq) and len(low) > n:
                del toks[i:i + n]
                del low[i:i + n]
            else:
                i += 1
    return "_".join(toks)


def search_keys(name):
    """[(cle, exacte)] : nom complet, nom sans mots de projection, puis
    retraits progressifs des deux."""
    full = candidate_keys(name)
    alt = []
    if MAPPING_TOKENS_NEUTRAL:
        stripped = strip_mapping_tokens(name)
        if stripped and stripped.lower() != "_".join(tokens_of(name)).lower():
            alt = candidate_keys(stripped)
    pairs = []
    if full:
        pairs.append((full[0], True))
    if alt:
        pairs.append((alt[0], True))
    pairs += [(k, False) for k in full[1:]]
    pairs += [(k, False) for k in alt[1:]]
    out = []
    seen = set()
    for key, exact in pairs:
        if key.lower() not in seen:
            seen.add(key.lower())
            out.append((key, exact))
    return out


def match_material(mat_name, index, masks=None):
    """Retourne (maps, niveau, score, cle_retenue).

    Trois niveaux : 'exact', 'approx' (cle plus courte), 'fuzzy'.
    Les types sont fusionnes : une cle courte ne remplace jamais ce qu'une
    cle plus longue a deja fourni.
    """
    maps = {}
    level = ""
    used_key = ""

    for key, exact in search_keys(mat_name):
        slot = index.get(key.lower())
        if not slot:
            continue
        for mtype, entry in slot.items():
            if mtype not in maps:
                maps[mtype] = entry
        if not used_key:
            used_key = key
            level = "exact" if exact else "approx"

    if maps:
        score = 1.0 if level == "exact" else 0.75
        attach_mask(mat_name, maps, masks)
        return (maps, level, score, used_key)

    # rien : on tente la cle partageant le plus de tokens de tete
    mtoks = tokens_of(mat_name)
    best = None
    best_score = 0.0
    for key in index.keys():
        ktoks = key_tokens(key)
        common = common_head(mtoks, ktoks)
        if common < FUZZY_MIN_TOKENS:
            continue
        score = float(common) / float(max(len(mtoks), len(ktoks)))
        if score > best_score:
            best_score = score
            best = key
    if best:
        for mtype, entry in index[best].items():
            maps[mtype] = entry
        attach_mask(mat_name, maps, masks)
        return (maps, "fuzzy", round(best_score, 2), best)

    attach_mask(mat_name, maps, masks)
    if maps:
        return (maps, "approx", 0.5, maps["mask"].get("key", ""))
    return ({}, "none", 0.0, "")


def attach_mask(mat_name, maps, masks):
    """Complete maps avec un mask trouve par la recherche dediee.

    Le mask deja present par la cle normale est marque 'exact'. Sinon la
    recherche dediee tourne et l'origine est memorisee dans l'entree.
    """
    if maps.get("mask"):
        entry = dict(maps["mask"])
        if "how" not in entry:
            same = entry.get("key", "").lower() == \
                "_".join(tokens_of(mat_name)).lower()
            entry["how"] = "exact" if same else "base"
        maps["mask"] = entry
        return maps
    if masks is None:
        return maps
    entry, how, key = find_mask(mat_name, masks)
    if not entry:
        return maps
    found = dict(entry)
    found["how"] = how
    found["key"] = key
    maps["mask"] = found
    return maps


def buildable_types(maps):
    return [t for t in maps.keys()
            if t not in IGNORED_TYPES and t in TYPE_TARGET]


def sorted_types(maps):
    out = [t for t in TYPE_ORDER if t in maps]
    for t in sorted(maps.keys()):
        if t not in out:
            out.append(t)
    return out


# =========================================================================
# COLLECTE DES MATERIAUX ET DES SG
# =========================================================================

SKIP_SGS = ("initialShadingGroup", "initialParticleSE")

# Etat de la session (dossier, index, portee)
STATE = {"root": "", "index": None, "target": TARGET, "effective": ""}


def is_surface_shader(node):
    try:
        cls = cmds.getClassification(cmds.nodeType(node)) or []
    except Exception:
        return False
    for c in cls:
        if "shader/surface" in c:
            return True
    return False


def is_referenced(node):
    try:
        return bool(cmds.referenceQuery(node, isNodeReferenced=True))
    except Exception:
        return False


def is_default_material(node):
    return base_material_name(node) in DEFAULT_MATERIALS


def materials_of_sg(sg):
    return cmds.listConnections(sg + ".surfaceShader",
                                source=True, destination=False) or []


def sg_members(sg):
    try:
        return cmds.sets(sg, query=True) or []
    except Exception:
        return []


def mesh_names_of_sg(sg):
    """Noms courts des transforms assignes a ce SG (cache)."""
    if not sg:
        return []
    hit = _SG_MESH_CACHE.get(sg)
    if hit is not None:
        return hit
    names = []
    for m in sg_members(sg):
        node = m.split(".")[0]
        short = short_name(node)
        try:
            if cmds.objectType(node, isAType="shape"):
                par = cmds.listRelatives(node, parent=True) or []
                if par:
                    short = short_name(par[0])
        except Exception:
            pass
        if short and short not in names:
            names.append(short)
    _SG_MESH_CACHE[sg] = names
    return names


def mesh_names_of_sgs(sgs):
    out = []
    for sg in sgs or []:
        for n in mesh_names_of_sg(sg):
            if n not in out:
                out.append(n)
    return out


def sgs_of_node(node):
    out = []
    ntype = cmds.nodeType(node)
    if ntype == "shadingEngine":
        out.append(node)
        return out
    if is_surface_shader(node):
        for sg in cmds.listConnections(node, type="shadingEngine") or []:
            out.append(sg)
        return out
    shapes = []
    if ntype in ("mesh", "nurbsSurface"):
        shapes.append(node)
    shapes += cmds.listRelatives(node, allDescendents=True,
                                 type="mesh", fullPath=True) or []
    for s in shapes:
        for sg in cmds.listConnections(s, type="shadingEngine") or []:
            out.append(sg)
    return out


def effective_target():
    """La portee demandee, ou la scene entiere si la selection est vide."""
    want = STATE.get("target") or TARGET
    if want != "ALL" and not (cmds.ls(selection=True) or []):
        want = "ALL"
    STATE["effective"] = want
    return want


def collect_sgs(target):
    """Retourne une liste de (sg, materiau_courant) dedoublonnee."""
    found = []
    if target == "ALL":
        sgs = cmds.ls(type="shadingEngine") or []
    else:
        sel = cmds.ls(selection=True, long=True) or []
        sgs = []
        for n in sel:
            for sg in sgs_of_node(n):
                if sg not in sgs:
                    sgs.append(sg)
        # materiaux selectionnes sans aucun SG : on les garde quand meme
        for n in sel:
            if is_surface_shader(n) and not \
                    (cmds.listConnections(n, type="shadingEngine") or []):
                found.append((None, n.split("|")[-1]))

    for sg in sgs:
        if SKIP_DEFAULT_SG and sg in SKIP_SGS:
            continue
        mats = materials_of_sg(sg)
        cur = mats[0] if mats else ""
        found.append((sg, cur))

    seen = []
    out = []
    for sg, cur in found:
        key = (sg or "") + "|" + (cur or "")
        if key in seen:
            continue
        seen.append(key)
        out.append((sg, cur))
    return out


LEVEL_RANK = {"exact": 3, "approx": 2, "fuzzy": 1, "none": 0, "": 0}


def name_candidates(sg, cur, index, mesh_toks):
    """Noms canoniques a tester pour ce SG, du plus prioritaire au moins."""
    raws = [sg, cur] if PREFER_SG_NAME == "SG" else [cur, sg]
    out = []
    seen = []
    for raw in raws:
        if not raw:
            continue
        res = resolve_name(raw, index, mesh_toks)
        name = res["name"]
        if is_generic_name(name):
            name = base_material_name(raw)
            res["tags"] = []
        if not name or name.lower() in seen:
            continue
        seen.append(name.lower())
        out.append((base_material_name(raw), name, res["tags"]))
        if PREFER_SG_NAME in ("MAT", "SG"):
            break
    return out


def best_match(sg, cur, index, masks, mesh_toks):
    """Teste les noms candidats et garde celui qui trouve le plus."""
    best = None
    for raw, name, tags in name_candidates(sg, cur, index, mesh_toks):
        maps, level, score, key = match_material(name, index, masks)
        types = buildable_types(maps)
        rank = (LEVEL_RANK.get(level, 0), len(types), score,
                1 if "mask" in maps else 0)
        if best is None or rank > best[0]:
            best = (rank, raw, name, maps, level, score, key, types, tags)
    return best


def assign_bases(plan):
    """Donne a chaque item une base de noeuds unique et stable."""
    counts = {}
    for item in plan:
        low = item["name"].lower()
        counts[low] = counts.get(low, 0) + 1
    used = []
    for item in plan:
        base = sanitize_base(item["name"])
        if counts[item["name"].lower()] > 1:
            tag = noise_tag(item["raw"])
            tries = [item["raw"],
                     item["name"] + ("_" + tag if tag else ""),
                     item["sg"] or "",
                     item["current"] or ""]
            for cand in tries:
                cand = sanitize_base(cand)
                if cand and cand.lower() not in used:
                    base = cand
                    break
        final = base or "material"
        bump = 2
        while final.lower() in used:
            final = "%s_%d" % (base or "material", bump)
            bump += 1
        used.append(final.lower())
        item["base"] = final
        item["uid"] = final
    return plan


def merge_duplicates(plan):
    """Fusionne les materiaux qui retombent sur le meme nom canonique.

    Tous les SG du groupe sont conserves : le shader unique sera branche
    sur chacun d'eux, les assignations par face restent intactes.
    """
    if not MERGE_DUPLICATES:
        return plan
    index = {}
    out = []
    for item in plan:
        key = item["name"].lower()
        if MERGE_REQUIRE_SAME_KEY:
            key += "|" + (item["key"] or "").lower()
        head = index.get(key)
        if head is None:
            index[key] = item
            out.append(item)
            continue
        for sg in item["sgs"]:
            if sg not in head["sgs"]:
                head["sgs"].append(sg)
        head["merged"] = len(head["sgs"]) or (head["merged"] + 1)
        for t in item.get("tags") or []:
            if t not in head["tags"]:
                head["tags"].append(t)
        # on garde la meilleure correspondance du groupe
        if LEVEL_RANK.get(item["level"], 0) > LEVEL_RANK.get(
                head["level"], 0):
            for f in ("maps", "types", "level", "score", "key", "has_mask",
                      "mask_how", "mask_key", "build", "mask", "tri"):
                head[f] = item[f]
    return out


def build_plan(index, target):
    """Assemble la liste des items a construire."""
    plan = []
    masks = mask_index(index)
    for sg, cur in collect_sgs(target):
        if not cur and not sg:
            continue
        if cur and is_default_material(cur) and target == "ALL":
            # lambert1 & co : on ignore le nom du materiau, mais si le
            # shadingEngine porte un nom d'asset on continue sur lui.
            if not sg or sg in SKIP_SGS:
                continue
            cur = ""
        mesh_toks = mesh_token_lists(mesh_names_of_sg(sg))
        best = best_match(sg, cur, index, masks, mesh_toks)
        if not best:
            continue
        rank, raw, name, maps, level, score, key, types, tags = best
        proj = name_projection(name) if PROJECTION_FROM_NAME else ""
        maps = apply_projection(maps, proj)
        tri = bool([t for t, e in maps.items()
                    if t != "mask" and e.get("triplanar")])
        item = {
            "name": name,
            "raw": raw or name,
            "sg": sg,
            "sgs": [sg] if sg else [],
            "merged": 1,
            "current": cur,
            "maps": maps,
            "types": types,
            "level": level,
            "score": score,
            "key": key,
            "tags": list(tags),
            "tri": tri,
            "has_mask": "mask" in maps,
            "mask_how": maps.get("mask", {}).get("how", ""),
            "mask_key": maps.get("mask", {}).get("key", ""),
            "build": bool(types),
            "mask": bool("mask" in maps and USE_MASK_CHAIN_DEFAULT),
        }
        plan.append(item)
    plan.sort(key=lambda i: i["name"].lower())
    plan = merge_duplicates(plan)
    return assign_bases(plan)


# =========================================================================
# OUTILS DE NOEUDS
# =========================================================================

def attr_on_type(ntype, attr):
    try:
        return bool(cmds.attributeQuery(attr, type=ntype, exists=True))
    except Exception:
        return False


def attr_on_node(node, attr):
    try:
        return bool(cmds.attributeQuery(attr, node=node, exists=True))
    except Exception:
        return False


def drop_node(name):
    if cmds.objExists(name):
        try:
            cmds.delete(name)
        except Exception:
            pass


def ensure_node(name, ntype, kind="utility"):
    """Cree ou reutilise un noeud a ce nom exact. Jamais de suffixe 1."""
    if cmds.objExists(name):
        if cmds.nodeType(name) == ntype:
            return name
        drop_node(name)
    if kind == "shader":
        node = cmds.shadingNode(ntype, asShader=True, name=name)
    elif kind == "texture":
        node = cmds.shadingNode(ntype, asTexture=True,
                                isColorManaged=True, name=name)
    elif kind == "place":
        node = cmds.shadingNode(ntype, asUtility=True, name=name)
    else:
        node = cmds.shadingNode(ntype, asUtility=True, name=name)
    if node != name:
        try:
            node = cmds.rename(node, name)
        except Exception:
            pass
    return node


def set_attr_safe(plug, *value, **kwargs):
    try:
        cmds.setAttr(plug, *value, **kwargs)
        return True
    except Exception:
        return False


def connect_force(src, dst):
    """Branche src sur dst en liberant d'abord l'entree de dst."""
    if cmds.isConnected(src, dst):
        return
    existing = cmds.listConnections(dst, source=True, destination=False,
                                    plugs=True) or []
    for e in existing:
        try:
            cmds.disconnectAttr(e, dst)
        except Exception:
            pass
    cmds.connectAttr(src, dst, force=True)


P2D_PAIRS = ["coverage", "translateFrame", "rotateFrame", "mirrorU",
             "mirrorV", "stagger", "wrapU", "wrapV", "repeatUV", "offset",
             "rotateUV", "noiseUV", "vertexUvOne", "vertexUvTwo",
             "vertexUvThree", "vertexCameraOne"]


def connect_place2d(p2d, fnode):
    for a in P2D_PAIRS:
        if attr_on_node(p2d, a) and attr_on_node(fnode, a):
            try:
                cmds.connectAttr(p2d + "." + a, fnode + "." + a, force=True)
            except Exception:
                pass
    try:
        cmds.connectAttr(p2d + ".outUV", fnode + ".uvCoord", force=True)
        cmds.connectAttr(p2d + ".outUvFilterSize",
                         fnode + ".uvFilterSize", force=True)
    except Exception:
        pass


def make_file_node(base, mtype, entry, colorspace):
    """file node + place2dTexture ou aiTriplanar selon l'origine."""
    fname = "%s_%s%s" % (base, mtype, FILE_SUFFIX)
    fnode = ensure_node(fname, "file", "texture")
    set_attr_safe(fnode + ".fileTextureName", entry["path"], type="string")
    set_attr_safe(fnode + ".ignoreColorSpaceFileRules", 1)
    set_attr_safe(fnode + ".colorSpace", colorspace, type="string")
    set_attr_safe(fnode + ".filterType", 0)
    if "<" in entry["path"] or "<UDIM>" in entry["path"]:
        set_attr_safe(fnode + ".uvTilingMode", 3)

    out = fnode + ".outColor"
    if entry.get("triplanar"):
        tri = ensure_node("%s_%s%s" % (base, mtype, TRI_SUFFIX),
                          "aiTriplanar", "utility")
        connect_force(fnode + ".outColor", tri + ".input")
        scale = TRIPLANAR_SCALE_OVERRIDES.get(base.lower(),
                                              TRIPLANAR_DEFAULT_SCALE)
        apply_triplanar_scale(tri, scale)
        set_attr_safe(tri + ".blend", TRIPLANAR_BLEND)
        set_attr_safe(tri + ".coordSpace", TRIPLANAR_COORD_SPACE)
        out = tri + ".outColor"
    elif CREATE_PLACE2D:
        p2d = ensure_node("%s_%s%s" % (base, mtype, P2D_SUFFIX),
                          "place2dTexture", "place")
        connect_place2d(p2d, fnode)
    return (fnode, out)


def apply_triplanar_scale(tri, scale):
    """aiTriplanar expose scaleX/Y/Z, ou scale en double3, ou scale float."""
    global TRIPLANAR_SCALE_VARIANT
    variant = ""
    triples = ["scaleX", "scaleY", "scaleZ"]
    if all(attr_on_node(tri, a) for a in triples):
        ok = True
        for a in triples:
            ok = set_attr_safe(tri + "." + a, scale) and ok
        if ok:
            variant = "scaleX/Y/Z"
    if not variant and attr_on_node(tri, "scale"):
        if set_attr_safe(tri + ".scale", scale, scale, scale, type="double3"):
            variant = "scale (double3)"
        elif set_attr_safe(tri + ".scale", scale):
            variant = "scale (float)"
    if not variant:
        variant = "aucun (attribut scale introuvable)"
    if variant != TRIPLANAR_SCALE_VARIANT:
        TRIPLANAR_SCALE_VARIANT = variant
        log("aiTriplanar : scale ecrit via " + variant)
    return variant


def apply_defaults(node, values):
    for attr, val in values.items():
        if attr_on_node(node, attr):
            set_attr_safe(node + "." + attr, val)


# =========================================================================
# MODE DE MASQUE
# =========================================================================

def detect_mask_mode():
    """CC_MASK si aiColorCorrect expose 'mask', sinon BLEND (blendColors)."""
    global MASK_MODE_ACTIVE
    if MASK_MODE in ("CC_MASK", "BLEND"):
        MASK_MODE_ACTIVE = MASK_MODE
    elif attr_on_type("aiColorCorrect", "mask"):
        MASK_MODE_ACTIVE = "CC_MASK"
    else:
        MASK_MODE_ACTIVE = "BLEND"
    print("mode masque retenu : " + MASK_MODE_ACTIVE)
    return MASK_MODE_ACTIVE


def mask_channel_plug(mask_file, channel):
    return "%s.outColor%s" % (mask_file, channel.upper())


def build_mask_chain(base, incoming, mask_file):
    """Chaine un correcteur par canal. Retourne le plug de sortie."""
    prev = incoming
    for ch in MASK_CHANNELS:
        CH = ch.upper()
        cc = ensure_node("%s%s_Mask%s" % (base, CC_SUFFIX, CH),
                         "aiColorCorrect", "utility")
        apply_defaults(cc, MASK_CC_DEFAULTS.get(ch, {}))
        plug = mask_channel_plug(mask_file, ch)
        if MASK_MODE_ACTIVE == "CC_MASK":
            connect_force(prev, cc + ".input")
            connect_force(plug, cc + ".mask")
            prev = cc + ".outColor"
        else:
            bl = ensure_node("%s_Blend%s" % (base, CH),
                             "blendColors", "utility")
            connect_force(prev, cc + ".input")
            connect_force(cc + ".outColor", bl + ".color1")
            connect_force(prev, bl + ".color2")
            connect_force(plug, bl + ".blender")
            prev = bl + ".output"
        log("canal %s : %s -> %s" % (CH, plug, cc))
    return prev


# =========================================================================
# CONSTRUCTION D'UN SHADER
# =========================================================================

def our_node_names(base):
    """Tous les noms que ce script peut creer pour ce materiau."""
    names = [base + SHADER_SUFFIX,
             base + CC_SUFFIX + "_Base",
             base + NORMALMAP_SUFFIX]
    for ch in MASK_CHANNELS:
        names.append("%s%s_Mask%s" % (base, CC_SUFFIX, ch.upper()))
        names.append("%s_Blend%s" % (base, ch.upper()))
    for mtype in TYPE_BY_SUFFIX.values():
        names.append("%s_%s%s" % (base, mtype, FILE_SUFFIX))
        names.append("%s_%s%s" % (base, mtype, P2D_SUFFIX))
        names.append("%s_%s%s" % (base, mtype, TRI_SUFFIX))
    out = []
    for n in names:
        if n not in out:
            out.append(n)
    return out


def drop_stale(base):
    for n in our_node_names(base):
        drop_node(n)


def assign_to_sg(shader, sg):
    """Branche le shader sur le SG EXISTANT. Aucun SG n'est cree."""
    if not sg:
        return "aucun SG (shader laisse non assigne)"
    connect_force(shader + ".outColor", sg + ".surfaceShader")
    return "branche sur " + sg + ".surfaceShader"


def item_sgs(item):
    """Tous les shadingEngine que ce shader doit alimenter."""
    sgs = [s for s in (item.get("sgs") or []) if s]
    if not sgs and item.get("sg"):
        sgs = [item["sg"]]
    return sgs


def assign_to_sgs(shader, sgs):
    """Branche le meme shader sur chaque SG EXISTANT. Aucun SG n'est cree."""
    if not sgs:
        return "aucun SG (shader laisse non assigne)"
    for sg in sgs:
        if cmds.objExists(sg):
            connect_force(shader + ".outColor", sg + ".surfaceShader")
    if len(sgs) == 1:
        return "branche sur " + sgs[0] + ".surfaceShader"
    return "branche sur %d shadingEngine (%s ...)" % (len(sgs), sgs[0])


def set_ai_opaque_off(sg):
    if not sg or not SET_AI_OPAQUE_OFF:
        return
    members = cmds.sets(sg, query=True) or []
    shapes = []
    for m in members:
        node = m.split(".")[0]
        if not cmds.objExists(node):
            continue
        if cmds.nodeType(node) == "mesh":
            shapes.append(node)
        else:
            shapes += cmds.listRelatives(node, shapes=True,
                                         fullPath=True) or []
    for s in set(shapes):
        if attr_on_node(s, "aiOpaque"):
            set_attr_safe(s + ".aiOpaque", 0)


def build_shader(item):
    """Construit le reseau d'un item du plan. Retourne (ok, message)."""
    base = item.get("base") or item["name"]
    maps = item["maps"]
    types = item["types"]
    if not types:
        return (False, "aucune texture exploitable")

    shader_name = base + SHADER_SUFFIX
    if REBUILD == "SKIP" and cmds.objExists(shader_name):
        return (True, "deja construit, ignore (REBUILD = SKIP)")
    if REBUILD == "REPLACE":
        drop_stale(base)

    shader = ensure_node(shader_name, "aiStandardSurface", "shader")
    apply_defaults(shader, SHADER_DEFAULTS)
    done = []

    # ---- basecolor, avec ou sans chaine de mask
    if "basecolor" in maps:
        attr, nature, cs = TYPE_TARGET["basecolor"]
        fnode, out = make_file_node(base, "basecolor", maps["basecolor"], cs)
        cc = ensure_node(base + CC_SUFFIX + "_Base",
                         "aiColorCorrect", "utility")
        apply_defaults(cc, BASE_CC_DEFAULTS)
        connect_force(out, cc + ".input")
        chain_out = cc + ".outColor"
        if item["mask"] and "mask" in maps:
            mattr, mnature, mcs = TYPE_TARGET["mask"]
            mfile, mout = make_file_node(base, "mask", maps["mask"], mcs)
            chain_out = build_mask_chain(base, chain_out, mfile)
            done.append("basecolor + mask %s" % "".join(
                [c.upper() for c in MASK_CHANNELS]))
        else:
            done.append("basecolor")
        connect_force(chain_out, shader + "." + attr)

    # ---- autres maps
    for mtype in sorted_types(maps):
        if mtype in ("basecolor", "mask") or mtype in IGNORED_TYPES:
            continue
        if mtype not in TYPE_TARGET:
            continue
        attr, nature, cs = TYPE_TARGET[mtype]
        fnode, out = make_file_node(base, mtype, maps[mtype], cs)
        if nature == "float":
            src = out + "R" if out.endswith("outColor") else out
            connect_force(src, shader + "." + attr)
            done.append(mtype)
        elif nature == "vector":
            nm = ensure_node(base + NORMALMAP_SUFFIX,
                             "aiNormalMap", "utility")
            connect_force(out, nm + ".input")
            connect_force(nm + ".outValue", shader + "." + attr)
            done.append(mtype)
        else:
            connect_force(out, shader + "." + attr)
            done.append(mtype)
            if mtype == "emissive":
                set_attr_safe(shader + ".emission", EMISSION_STRENGTH)
            if mtype == "opacity":
                for sg in item_sgs(item):
                    set_ai_opaque_off(sg)

    where = assign_to_sgs(shader, item_sgs(item))
    return (True, "%s | %s | %s" % (shader, ", ".join(done), where))


# =========================================================================
# EXECUTION
# =========================================================================

def run_build(plan):
    selected = [i for i in plan if i["build"] and i["types"]]
    if not selected:
        print("Rien a construire.")
        return

    detect_mask_mode()
    title("CONSTRUCTION")
    ok = 0
    fail = 0
    cmds.undoInfo(openChunk=True, chunkName="bmsShaderBuilder")
    try:
        for item in selected:
            label = item.get("base") or item["name"]
            if item.get("raw") and item["raw"] != label:
                label += "   (" + item["raw"] + ")"
            print("- " + label)
            try:
                good, msg = build_shader(item)
            except Exception as exc:
                good, msg = (False, "erreur : %s" % exc)
            log(msg)
            if good:
                ok += 1
            else:
                fail += 1
    finally:
        cmds.undoInfo(closeChunk=True)

    print("")
    print("%d shader(s) construit(s), %d echec(s)." % (ok, fail))
    touched = 0
    for item in selected:
        touched += len(item_sgs(item))
    print("%d shadingEngine alimente(s). Aucun shadingEngine n'a ete cree "
          "ni supprime : les assignations par face du FBX sont intactes."
          % touched)
    if TRIPLANAR_SCALE_VARIANT:
        print("aiTriplanar scale : " + TRIPLANAR_SCALE_VARIANT)
    print("mode masque : " + (MASK_MODE_ACTIVE or "non evalue"))


def print_report(plan, root):
    title("PLAN DE CONSTRUCTION")
    print("Racine : " + root)
    print("%-34s %-7s %-6s %s" % ("MATERIAU", "NIVEAU", "SCORE", "TYPES"))
    print("-" * 74)
    for item in plan:
        flag = " [FUZZY]" if item["level"] == "fuzzy" else ""
        print("%-34s %-7s %-6s %s%s" % (
            item["name"][:34], item["level"], item["score"],
            ", ".join(sorted_types(item["maps"])) or "-", flag))
        if item.get("merged", 1) > 1:
            sgs = item.get("sgs") or []
            log("%d shadingEngine fusionne(s) : %s"
                % (len(sgs), ", ".join(sgs[:4])
                   + (" ..." if len(sgs) > 4 else "")))
        elif item.get("raw") and item["raw"] != item["name"]:
            log("nom d'origine : " + item["raw"])
        if item.get("tags"):
            log("regles : " + " ".join(item["tags"]))
        if item.get("tri"):
            log("projection : aiTriplanar")
        base = item.get("base") or item["name"]
        if base != item["name"]:
            log("base des noeuds : " + base)
        if item["key"] and item["key"].lower() != item["name"].lower():
            log("cle retenue : " + item["key"])
        for mtype in sorted_types(item["maps"]):
            entry = item["maps"][mtype]
            extra = "   [TRI]" if entry.get("triplanar") else ""
            if mtype == "mask":
                how = entry.get("how", "exact")
                extra += "   [%s]" % how
                if how != "exact" and entry.get("key"):
                    extra += " via " + entry["key"]
            log("%-10s %s%s" % (
                mtype, os.path.basename(entry["path"]), extra))
    print("-" * 74)
    total = len(plan)
    ready = len([i for i in plan if i["types"]])
    masked = len([i for i in plan if i["has_mask"]])
    cleaned = len([i for i in plan if i.get("raw")
                   and i["raw"] != i["name"]])
    print("%d materiau(x), %d constructible(s), %d avec mask."
          % (total, ready, masked))
    if cleaned:
        print("%d nom(s) ramene(s) a leur forme canonique." % cleaned)
    grouped = [i for i in plan if i.get("merged", 1) > 1]
    if grouped:
        extra = sum(i["merged"] for i in grouped) - len(grouped)
        print("%d groupe(s) de doublons FBX fusionne(s) : %d materiau(x) "
              "en moins." % (len(grouped), extra))
    origins = {}
    for item in plan:
        if item["has_mask"]:
            how = item["mask_how"] or "exact"
            origins[how] = origins.get(how, 0) + 1
    if origins:
        print("origine des masks : " + ", ".join(
            "%s %d" % (k, origins[k]) for k in sorted(origins.keys())))
    orphans = [i["name"] for i in plan if i["types"] and not i["has_mask"]]
    if orphans:
        print("%d materiau(x) sans mask :" % len(orphans))
        for n in orphans[:12]:
            log(n)
        if len(orphans) > 12:
            log("... et %d autre(s)" % (len(orphans) - 12))


# =========================================================================
# DOSSIER DE TEXTURES
# =========================================================================

def remembered_root():
    try:
        if cmds.optionVar(exists=OPTION_VAR_ROOT):
            return cmds.optionVar(query=OPTION_VAR_ROOT)
    except Exception:
        pass
    return ""


def remember_root(path):
    try:
        cmds.optionVar(stringValue=(OPTION_VAR_ROOT, path))
    except Exception:
        pass


def ask_root(start=""):
    start = start or remembered_root() or ""
    kwargs = {"fileMode": 3, "dialogStyle": 2,
              "caption": "Dossier parent des textures",
              "okCaption": "Choisir"}
    if start and os.path.isdir(start):
        kwargs["startingDirectory"] = start
    res = cmds.fileDialog2(**kwargs)
    if not res:
        return ""
    path = res[0].replace("\\", "/")
    remember_root(path)
    return path


def resolve_root():
    if TEXTURE_ROOT and os.path.isdir(TEXTURE_ROOT):
        return TEXTURE_ROOT.replace("\\", "/")
    if ASK_TEXTURE_ROOT_FIRST:
        return ask_root()
    saved = remembered_root()
    if saved and os.path.isdir(saved):
        return saved
    return ask_root()


# =========================================================================
# NETTOYAGE ET UNIFICATION (1.4)
# =========================================================================

# Destinations qui ne comptent pas pour garder un noeud en vie
PASSIVE_DEST_TYPES = (
    "defaultTextureList", "defaultRenderUtilityList", "defaultShaderList",
    "materialInfo", "nodeGraphEditorInfo",
    "hyperShadePrimaryNodeEditorSavedTabsInfo", "hyperLayout",
)

# Types jamais supprimes par la purge
NEVER_PURGE_TYPES = (
    "colorManagementGlobals", "time", "shadingEngine", "renderPartition",
    "lightLinker", "defaultTextureList", "defaultRenderUtilityList",
    "defaultShaderList", "materialInfo", "nodeGraphEditorInfo",
)


def node_uuid(node):
    try:
        return (cmds.ls(node, uuid=True) or [""])[0]
    except Exception:
        return ""


def is_ours(mat):
    """Shader deja construit par ce script."""
    try:
        return short_name(mat).endswith(SHADER_SUFFIX) and \
            cmds.nodeType(mat) == "aiStandardSurface"
    except Exception:
        return False


def scene_bindings():
    """({materiau: [sg]}, [materiaux orphelins]) pour toute la scene."""
    mat_sgs = {}
    for sg in cmds.ls(type="shadingEngine") or []:
        if sg in SKIP_SGS or is_referenced(sg):
            continue
        mats = materials_of_sg(sg)
        if not mats:
            continue
        mat = mats[0]
        if is_default_material(mat) or is_referenced(mat):
            continue
        mat_sgs.setdefault(mat, []).append(sg)
    loose = []
    for mat in cmds.ls(materials=True) or []:
        if mat in mat_sgs or is_default_material(mat) or is_referenced(mat):
            continue
        if not is_surface_shader(mat):
            continue
        # branche ailleurs (aiSurfaceShader, layered, mix ...) : on n'y
        # touche pas
        if cmds.listConnections(mat, type="shadingEngine"):
            continue
        if not orphan_after(mat, []):
            continue
        loose.append(mat)
    return mat_sgs, loose


def scope_materials(target, mat_sgs):
    if target == "ALL":
        return set(mat_sgs.keys())
    out = set()
    for n in cmds.ls(selection=True, long=True) or []:
        if is_surface_shader(n):
            out.add(n)
        for sg in sgs_of_node(n):
            for m in materials_of_sg(sg):
                out.add(m)
    return out


def name_taken(name, node):
    """Autres noeuds portant deja ce nom court."""
    hits = []
    try:
        hits = cmds.ls(name, long=True) or []
    except Exception:
        return []
    mine = node_uuid(node)
    return [h for h in hits
            if short_name(h) == name and node_uuid(h) != mine]


def pick_survivor(mats, target, mat_sgs):
    tl = target.lower()

    def rank(m):
        s = short_name(m).lower()
        ours = is_ours(m)
        wanted = (tl + SHADER_SUFFIX.lower()) if ours else tl
        exact = s in (wanted, tl + CLASH_SUFFIX.lower())
        members = sum(len(sg_members(sg)) for sg in mat_sgs.get(m, []))
        return (1 if ours else 0, 1 if exact else 0,
                1 if mat_sgs.get(m) else 0, members, -len(s))
    best = None
    for m in mats:
        r = rank(m)
        if best is None or r > best[0]:
            best = (r, m)
    return best[1] if best else None


def pick_sg(sgs, target, survivor, mat_sgs):
    if not sgs:
        return None
    tl = (target + SG_SUFFIX).lower()
    own = mat_sgs.get(survivor, [])
    best = None
    for sg in sgs:
        r = (1 if short_name(sg).lower() == tl else 0,
             1 if sg in own else 0, len(sg_members(sg)))
        if best is None or r > best[0]:
            best = (r, sg)
    return best[1]


def target_material_name(survivor, target):
    return target + SHADER_SUFFIX if is_ours(survivor) else target


def is_clean(group):
    """Rien a faire : un materiau, un SG, deja bien nommes."""
    surv = group["survivor"]
    target = group["target"]
    # les materiaux non assignes (ancien phong remplace par _MAT, doublon
    # orphelin) partent avec le groupe mais ne le rendent pas sale seuls
    if len(group["mats"]) - group.get("loose", 0) > 1:
        return False
    if UNIFY_MERGE_SG and len(group["sgs"]) > 1:
        return False
    want = target_material_name(surv, target)
    cur = short_name(surv)
    if cur != want:
        if not (cur == want + CLASH_SUFFIX and name_taken(want, surv)):
            return False
    keep = group["keep_sg"]
    if RENAME_SG and keep and short_name(keep) != target + SG_SUFFIX:
        if not name_taken(target + SG_SUFFIX, keep):
            return False
    return True


def build_sanitize_plan(index, target):
    """Regroupe tous les materiaux de la scene par nom canonique."""
    mat_sgs, loose = scene_bindings()
    scope = scope_materials(target, mat_sgs)
    groups = {}
    order = []
    for mat in list(mat_sgs.keys()) + loose:
        sgs = mat_sgs.get(mat, [])
        meshes = mesh_names_of_sgs(sgs)
        res = resolve_name(mat, index, mesh_token_lists(meshes))
        try:
            ntype = cmds.nodeType(mat)
        except Exception:
            ntype = ""
        if is_generic_name(res["name"], ntype) or \
                is_generic_name(base_material_name(mat), ntype):
            continue
        key = res["name"].lower()
        g = groups.get(key)
        if g is None:
            g = groups[key] = {
                "uid": key, "casings": {}, "mats": [], "sgs": [],
                "meshes": [], "tags": [], "alts": [], "in_scope": False,
                "loose": 0,
            }
            order.append(key)
        g["mats"].append(mat)
        g["casings"][res["name"]] = g["casings"].get(res["name"], 0) + 1
        if short_name(mat).lower() == key:
            g["casings"][res["name"]] += 1000
        if not sgs:
            g["loose"] += 1
        for sg in sgs:
            if sg not in g["sgs"]:
                g["sgs"].append(sg)
        for m in meshes:
            if m not in g["meshes"]:
                g["meshes"].append(m)
        for t in res["tags"]:
            if t not in g["tags"]:
                g["tags"].append(t)
        for a in res["alts"]:
            if a.lower() not in [x.lower() for x in g["alts"]]:
                g["alts"].append(a)
        if mat in scope:
            g["in_scope"] = True

    plan = []
    for key in order:
        g = groups[key]
        if not g["in_scope"] or not g["sgs"]:
            continue
        name = sorted(g["casings"].items(),
                      key=lambda kv: (-kv[1], kv[0]))[0][0]
        g["name"] = name
        g["target"] = name
        g["level"] = texture_rank(name, index)[2]
        alts = [name]
        for a in g["alts"]:
            if a.lower() not in [x.lower() for x in alts]:
                alts.append(a)
        for m in g["meshes"]:
            form = mesh_forms(m)[0] if mesh_forms(m) else ""
            if form and form.lower() not in [x.lower() for x in alts]:
                alts.append(form)
        g["alts"] = alts
        g["survivor"] = pick_survivor(g["mats"], name, mat_sgs)
        g["keep_sg"] = pick_sg(g["sgs"], name, g["survivor"], mat_sgs)
        g["dirty"] = not is_clean(g)
        g["go"] = g["dirty"]
        plan.append(g)
    plan.sort(key=lambda g: g["name"].lower())
    return plan


# ---- operations ----------------------------------------------------------

def orphan_after(node, doomed):
    """Vrai si node n'alimente plus rien d'utile une fois doomed supprime."""
    outs = cmds.listConnections(node, source=False, destination=True) or []
    for o in outs:
        if o in doomed or o == node:
            continue
        try:
            if cmds.nodeType(o) in PASSIVE_DEST_TYPES:
                continue
        except Exception:
            continue
        return False
    return True


def purge_material(mat, keep):
    """Supprime mat et le reseau amont qui n'alimentait que lui."""
    doomed = [mat]
    if PURGE_ORPHAN_NETWORK:
        hist = cmds.listHistory(mat, pruneDagObjects=True) or []
        cands = []
        for h in hist:
            if h == mat or h in keep or is_referenced(h):
                continue
            try:
                if cmds.nodeType(h) in NEVER_PURGE_TYPES:
                    continue
                if cmds.ls(h, dag=True):
                    continue
            except Exception:
                continue
            cands.append(h)
        changed = True
        while changed:
            changed = False
            for n in cands:
                if n not in doomed and orphan_after(n, doomed):
                    doomed.append(n)
                    changed = True
    for n in reversed(doomed):
        drop_node(n)
    return len(doomed) - 1


def delete_sg(sg):
    infos = cmds.listConnections(sg + ".message", type="materialInfo",
                                 source=False, destination=True) or []
    for n in infos:
        drop_node(n)
    drop_node(sg)


def move_members(src, dst):
    """Deplace les faces / objets de src dans dst. Retourne (n, restes)."""
    members = sg_members(src)
    if not members:
        return (0, [])
    try:
        cmds.sets(members, edit=True, forceElement=dst)
    except Exception:
        for m in members:
            try:
                cmds.sets(m, edit=True, forceElement=dst)
            except Exception as exc:
                log("   impossible de deplacer %s : %s" % (m, exc))
    return (len(members), sg_members(src))


def rename_unique(node, target, clash=""):
    """Renomme sans jamais accepter un numero ajoute par Maya."""
    if short_name(node) == target:
        return node
    original = short_name(node)
    tries = [target] + ([target + clash] if clash else [])
    for name in tries:
        if short_name(node) == name:
            return node
        if name_taken(name, node):
            continue
        try:
            new = cmds.rename(node, name)
        except Exception as exc:
            log("   renommage %s -> %s impossible : %s" % (node, name, exc))
            return node
        if short_name(new) == name:
            if name != target:
                log("   %s est deja pris : materiau nomme %s"
                    % (target, name))
            return new
        try:
            node = cmds.rename(new, original)
        except Exception:
            node = new
    log("   %s deja pris, %s garde son nom" % (target, original))
    return node


def rename_network(old, new):
    """Renomme les noeuds construits par ce script d'une base a l'autre."""
    count = 0
    for o, n in zip(our_node_names(old), our_node_names(new)):
        if o == n or o == old + SHADER_SUFFIX:
            continue
        if cmds.objExists(o) and not cmds.objExists(n):
            try:
                cmds.rename(o, n)
                count += 1
            except Exception:
                pass
    return count


def connect_shader(mat, sg):
    if attr_on_node(mat, "outColor"):
        connect_force(mat + ".outColor", sg + ".surfaceShader")


def unify_bucket(bucket, mat_sgs, stats):
    target = bucket["target"]
    mats = [m for m in bucket["mats"] if cmds.objExists(m)]
    sgs = [s for s in bucket["sgs"] if cmds.objExists(s)]
    if not mats:
        return None
    survivor = pick_survivor(mats, target, mat_sgs)
    keep_sg = pick_sg(sgs, target, survivor, mat_sgs)
    print("- %s   (%d materiau(x), %d SG)  garde : %s / %s"
          % (target, len(mats), len(sgs), survivor, keep_sg or "-"))

    # 1. le survivant alimente le SG garde
    if keep_sg:
        connect_shader(survivor, keep_sg)

    # 2. les autres SG
    for sg in sgs:
        if sg == keep_sg:
            continue
        if UNIFY_MERGE_SG and keep_sg:
            moved, left = move_members(sg, keep_sg)
            stats["faces"] += moved
            if not left:
                delete_sg(sg)
                stats["sg_del"] += 1
                continue
            log("   %s garde %d membre(s) : branche sur %s"
                % (sg, len(left), survivor))
        connect_shader(survivor, sg)

    # 3. les materiaux en double
    keep = set(cmds.listHistory(survivor, pruneDagObjects=True) or [])
    for m in mats:
        if m == survivor or not cmds.objExists(m):
            continue
        stats["net_del"] += purge_material(m, keep)
        stats["mat_del"] += 1

    # 4. noms
    ours = is_ours(survivor)
    old_base = base_material_name(survivor)
    if ours and old_base != target:
        rename_network(old_base, target)
    before = short_name(survivor)
    survivor = rename_unique(survivor, target_material_name(survivor, target),
                             "" if ours else CLASH_SUFFIX)
    if short_name(survivor) != before:
        stats["renamed"] += 1
    if keep_sg and RENAME_SG and cmds.objExists(keep_sg):
        rename_unique(keep_sg, target + SG_SUFFIX)
    return survivor


def run_sanitize(plan, target):
    todo = [g for g in plan if g.get("go")]
    title("NETTOYAGE")
    if not todo:
        print("Rien a nettoyer.")
        return []

    buckets = []
    by_name = {}
    for g in todo:
        tgt = legalize(g.get("target") or g["name"]) or g["name"]
        if tgt[0].isdigit():
            tgt = "m_" + tgt
        b = by_name.get(tgt.lower())
        if b is None:
            b = by_name[tgt.lower()] = {"target": tgt, "mats": [], "sgs": []}
            buckets.append(b)
        for m in g["mats"]:
            if m not in b["mats"]:
                b["mats"].append(m)
        for s in g["sgs"]:
            if s not in b["sgs"]:
                b["sgs"].append(s)

    old_sel = cmds.ls(selection=True, long=True) or []
    mat_sgs, loose = scene_bindings()
    stats = {"mat_del": 0, "sg_del": 0, "net_del": 0, "renamed": 0,
             "faces": 0, "fail": 0}
    survivors = []
    cmds.undoInfo(openChunk=True, chunkName="bmsShaderSanitize")
    try:
        for b in buckets:
            try:
                s = unify_bucket(b, mat_sgs, stats)
                if s:
                    survivors.append(s)
            except Exception as exc:
                stats["fail"] += 1
                print("   ERREUR sur %s : %s" % (b["target"], exc))
        if target != "ALL":
            keep = [n for n in old_sel if cmds.objExists(n)]
            keep += [s for s in survivors if cmds.objExists(s)]
            if keep:
                cmds.select(keep, replace=True)
    finally:
        cmds.undoInfo(closeChunk=True)
    reset_caches()

    print("")
    print("%d groupe(s) traite(s), %d erreur(s)." % (len(buckets),
                                                   stats["fail"]))
    print("%d materiau(x) renomme(s), %d materiau(x) en double supprime(s), "
          "%d noeud(s) de reseau purge(s)."
          % (stats["renamed"], stats["mat_del"], stats["net_del"]))
    print("%d shadingEngine fusionne(s) et supprime(s), %d membre(s) "
          "deplace(s)." % (stats["sg_del"], stats["faces"]))
    print("Ctrl+Z annule tout le nettoyage.")
    return survivors


def print_sanitize_report(plan):
    title("PLAN DE NETTOYAGE")
    dirty = [g for g in plan if g["dirty"]]
    print("%-40s %-5s %-5s %-7s %s" % ("NOM FINAL", "MAT", "SG", "TEX",
                                       "REGLES"))
    print("-" * 74)
    for g in plan:
        if not g["dirty"]:
            continue
        print("%-40s x%-4d x%-4d %-7s %s" % (
            g["name"][:40], len(g["mats"]), len(g["sgs"]), g["level"],
            " ".join(g["tags"]) or "-"))
        raws = [short_name(m) for m in g["mats"]]
        log("   %s%s" % (", ".join(raws[:5]),
                         " ..." if len(raws) > 5 else ""))
        if g["meshes"]:
            log("   meshes : %s%s" % (", ".join(g["meshes"][:4]),
                                      " ..." if len(g["meshes"]) > 4 else ""))
    print("-" * 74)
    extra_m = sum(len(g["mats"]) - 1 for g in dirty)
    extra_s = sum(max(len(g["sgs"]) - 1, 0) for g in dirty)
    print("%d groupe(s), %d a nettoyer : %d materiau(x) et %d SG en trop."
          % (len(plan), len(dirty), extra_m, extra_s))


# =========================================================================
# INTERFACE
# =========================================================================

WIN = "bmsShaderBuilderWin"
WIN_TITLE = "Material Unifier   1.4"
WIN_W = 1040
WIN_H = 740

# Couleurs de statut (sobres, lisibles sur le theme sombre de Maya)
COLOR_READY_MASK = (0.26, 0.40, 0.29)   # pret avec mask / confirme textures
COLOR_READY = (0.24, 0.32, 0.42)        # pret sans mask / textures approchees
COLOR_APPROX = (0.45, 0.39, 0.23)       # approximatif / a verifier
COLOR_DEAD = (0.26, 0.26, 0.26)         # rien trouve / deja propre
COLOR_BAR = (0.22, 0.22, 0.22)          # bandeaux
COLOR_HEAD = (0.17, 0.17, 0.17)         # entete de tableau
COLOR_GO = (0.28, 0.50, 0.31)           # bouton d'action

# Colonnes de l'onglet Construction
CW_BUILD = 44
CW_MASK = 44
CW_NAME = 250
CW_TYPES = 430
CW_TAGS = 170

# Colonnes de l'onglet Nettoyage
SW = (32, 250, 40, 70, 230, 200, 170)


def short_path(path, keep=86):
    path = (path or "").replace("\\", "/")
    if len(path) <= keep:
        return path
    return "..." + path[-(keep - 3):]


def short_list(names, keep=2):
    names = list(names or [])
    txt = ", ".join(names[:keep])
    if len(names) > keep:
        txt += "  (+%d)" % (len(names) - keep)
    return txt


def relaunch(tab=0, rescan=False):
    root = STATE.get("root") or ""
    cmds.evalDeferred(partial(launch, root, tab, rescan))


def ui_close(*_):
    if cmds.window(WIN, exists=True):
        cmds.deleteUI(WIN)


def ui_change_root(*_):
    new_root = ask_root(STATE.get("root") or "")
    if not new_root:
        return
    STATE["root"] = new_root
    relaunch(0, True)


def ui_set_target(target, *_):
    if STATE.get("effective") == target and STATE.get("target") == target:
        return
    STATE["target"] = target
    relaunch(0, False)


def ui_top_bar(root, target):
    top = cmds.rowLayout(
        numberOfColumns=6, adjustableColumn=1, backgroundColor=COLOR_BAR,
        height=30,
        columnWidth=[(2, 140), (3, 60), (4, 90), (5, 110), (6, 90)],
        columnAttach=[(1, "left", 6), (2, "both", 4), (3, "right", 4),
                      (4, "left", 2), (5, "left", 2), (6, "both", 4)])
    label = short_path(root, 70) if root else "-- aucun dossier de textures --"
    cmds.text(label="Textures : " + label, align="left",
              font="boldLabelFont", annotation=root or "")
    cmds.button(label="Changer de dossier", command=ui_change_root)
    cmds.text(label="Portee :", align="right")
    cmds.radioCollection()
    note = ""
    if STATE.get("target") != "ALL" and target == "ALL":
        note = "La selection est vide : toute la scene est traitee."
    cmds.radioButton(label="Selection", select=(target != "ALL"),
                     annotation="Materiaux des objets selectionnes",
                     onCommand=partial(ui_set_target, "SELECTION"))
    cmds.radioButton(label="Scene entiere", select=(target == "ALL"),
                     annotation=note or "Tous les materiaux de la scene",
                     onCommand=partial(ui_set_target, "ALL"))
    cmds.button(label="Rafraichir", command=lambda *a: relaunch(0, True),
                annotation="Relit la scene et le dossier de textures")
    cmds.setParent("..")
    return top


def table_head(widths, labels, aligns):
    n = len(widths)
    cmds.rowLayout(numberOfColumns=n, backgroundColor=COLOR_HEAD,
                   columnWidth=[(i + 1, w) for i, w in enumerate(widths)],
                   columnAlign=[(i + 1, a) for i, a in enumerate(aligns)],
                   columnAttach=[(i + 1, "both" if a == "center" else "left",
                                  0 if a == "center" else 6)
                                 for i, a in enumerate(aligns)])
    for lab, al in zip(labels, aligns):
        cmds.text(label=lab, align=al, font="smallBoldLabelFont")
    cmds.setParent("..")


def attach_tab(form, head, bar, thead, scroll, foot):
    cmds.formLayout(
        form, edit=True,
        attachForm=[(head, "top", 4), (head, "left", 4), (head, "right", 4),
                    (bar, "left", 4), (bar, "right", 4),
                    (thead, "left", 4), (thead, "right", 4),
                    (scroll, "left", 4), (scroll, "right", 4),
                    (foot, "left", 4), (foot, "right", 4),
                    (foot, "bottom", 4)],
        attachControl=[(bar, "top", 4, head),
                       (thead, "top", 6, bar),
                       (scroll, "top", 2, thead),
                       (scroll, "bottom", 6, foot)])


def filter_bar(label_only, only_default):
    bar = cmds.rowLayout(numberOfColumns=4,
                         columnWidth4=(60, 300, 200, 380),
                         columnAlign4=("right", "left", "left", "left"),
                         columnAttach4=("both", "both", "both", "both"),
                         columnOffset4=(0, 6, 10, 10))
    cmds.text(label="Filtre :")
    fld = cmds.textField()
    try:
        cmds.textField(fld, edit=True, placeholderText="mots du nom...")
    except Exception:
        pass
    only = cmds.checkBox(label=label_only, value=only_default)
    status = cmds.text(label="", align="left")
    cmds.setParent("..")
    return bar, fld, only, status


# ---- onglet 1 : NETTOYAGE -----------------------------------------------

def san_color(g):
    if not g["dirty"]:
        return COLOR_DEAD
    if g["level"] == "exact":
        return COLOR_READY_MASK
    if g["level"] == "approx":
        return COLOR_READY
    return COLOR_APPROX


def san_state(g):
    if not g["dirty"]:
        return "OK"
    bits = []
    if len(g["mats"]) > 1:
        bits.append("FUSION")
    bits += [t for t in g["tags"] if t != "FBXASC"]
    if "FBXASC" in g["tags"]:
        bits.insert(0, "FBXASC")
    bits.append("TEX:" + g["level"])
    return "  ".join(bits)


def san_tip(g):
    lines = ["nom final : " + g["name"],
             "textures : " + g["level"],
             "garde : %s / %s" % (g["survivor"], g["keep_sg"] or "-"),
             "regles : " + (" ".join(g["tags"]) or "-"),
             "",
             "materiaux (%d) :" % len(g["mats"])]
    lines += ["   " + short_name(m) for m in g["mats"][:12]]
    if len(g["mats"]) > 12:
        lines.append("   ... et %d autre(s)" % (len(g["mats"]) - 12))
    lines.append("meshes (%d) :" % len(g["meshes"]))
    lines += ["   " + m for m in g["meshes"][:12]]
    if len(g["meshes"]) > 12:
        lines.append("   ... et %d autre(s)" % (len(g["meshes"]) - 12))
    lines.append("")
    lines.append("alt : " + ", ".join(g["alts"][:8]))
    return "\n".join(lines)


def san_ctrl(controls, g):
    return controls.get(g["uid"])


def san_read(plan, controls):
    for g in plan:
        c = san_ctrl(controls, g)
        if not c:
            continue
        g["go"] = bool(cmds.checkBox(c["go"], query=True, value=True))
        txt = cmds.textField(c["field"], query=True, text=True) or ""
        g["target"] = legalize(txt) or g["name"]


def san_status(plan, controls):
    st = controls.get("__status")
    if not st:
        return
    shown = len([g for g in plan if g.get("visible", True)])
    checked = 0
    for g in plan:
        c = san_ctrl(controls, g)
        if c and cmds.checkBox(c["go"], query=True, value=True):
            checked += 1
    cmds.text(st, edit=True, label="%d ligne(s) affichee(s) sur %d   |   "
              "%d cochee(s)" % (shown, len(plan), checked))


def san_filter(plan, controls, *_):
    txt = (cmds.textField(controls["__filter"], query=True, text=True)
           or "").strip().lower()
    dirty_only = bool(cmds.checkBox(controls["__only"], query=True,
                                    value=True))
    for g in plan:
        c = san_ctrl(controls, g)
        if not c:
            continue
        vis = not (dirty_only and not g["dirty"])
        if vis and txt:
            hay = " ".join([g["name"]] + [short_name(m) for m in g["mats"]]
                           + g["meshes"] + g["tags"]).lower()
            vis = all(bit in hay for bit in txt.split())
        g["visible"] = vis
        cmds.control(c["row"], edit=True, visible=vis)
    san_status(plan, controls)


def san_set(plan, controls, mode, *_):
    for g in plan:
        c = san_ctrl(controls, g)
        if not c or not g.get("visible", True):
            continue
        cur = cmds.checkBox(c["go"], query=True, value=True)
        if mode == "all":
            val = True
        elif mode == "dirty":
            val = g["dirty"]
        elif mode == "none":
            val = False
        else:
            val = not cur
        cmds.checkBox(c["go"], edit=True, value=val)
    san_status(plan, controls)


def san_cycle_alt(plan, controls, uid, *_):
    c = controls.get(uid)
    if not c:
        return
    g = c["group"]
    alts = g["alts"] or [g["name"]]
    cur = (cmds.textField(c["field"], query=True, text=True) or "").lower()
    low = [a.lower() for a in alts]
    i = low.index(cur) if cur in low else -1
    nxt = alts[(i + 1) % len(alts)]
    cmds.textField(c["field"], edit=True, text=nxt)
    cmds.checkBox(c["go"], edit=True, value=True)
    san_status(plan, controls)


def san_field_changed(plan, controls, uid, *_):
    c = controls.get(uid)
    if c:
        cmds.checkBox(c["go"], edit=True, value=True)
        san_status(plan, controls)


def san_select_meshes(plan, controls, *_):
    san_read(plan, controls)
    members = []
    for g in plan:
        if g["go"] and g.get("visible", True):
            for sg in g["sgs"]:
                members += sg_members(sg)
    members = [m for m in members if cmds.objExists(m)]
    if not members:
        log("Rien a selectionner.")
        return
    cmds.select(members, replace=True)
    log("%d element(s) selectionne(s)." % len(members))


def san_apply(plan, controls, *_):
    global UNIFY_MERGE_SG, PURGE_ORPHAN_NETWORK, RENAME_SG
    san_read(plan, controls)
    UNIFY_MERGE_SG = bool(cmds.checkBox(controls["__merge"], query=True,
                                        value=True))
    PURGE_ORPHAN_NETWORK = bool(cmds.checkBox(controls["__purge"],
                                              query=True, value=True))
    RENAME_SG = bool(cmds.checkBox(controls["__rensg"], query=True,
                                   value=True))
    if not [g for g in plan if g["go"]]:
        cmds.warning("Aucune ligne cochee.")
        return
    run_sanitize(plan, STATE.get("effective") or "ALL")
    relaunch(2, False)


def san_report(plan, controls, *_):
    san_read(plan, controls)
    print_sanitize_report(plan)


def ui_sanitize_tab(plan, controls):
    form = cmds.formLayout()
    dirty = [g for g in plan if g["dirty"]]
    extra_m = sum(len(g["mats"]) - 1 for g in dirty)
    extra_s = sum(max(len(g["sgs"]) - 1, 0) for g in dirty)

    head = cmds.columnLayout(adjustableColumn=True, backgroundColor=COLOR_BAR)
    cmds.text(label="  %d nom(s) de materiau   |   %d a nettoyer   |   "
                    "%d materiau(x) en double   |   %d SG en double"
                    % (len(plan), len(dirty), extra_m, extra_s),
              align="left", height=22, font="boldLabelFont")
    cmds.text(label="  Le nom est editable ; 'alt' fait defiler les autres "
                    "candidats et les noms des meshes. Meme nom = fusion.",
              align="left", height=18)
    cmds.setParent("..")

    bar, fld, only, status = filter_bar("a nettoyer seuls", True)

    thead = cmds.columnLayout(adjustableColumn=True)
    table_head(SW, ["go", "NOM FINAL", "", "MAT / SG", "MATERIAUX D'ORIGINE",
                    "MESHES", "REGLES"],
               ["center", "left", "center", "left", "left", "left", "left"])
    cmds.setParent("..")

    scroll = cmds.scrollLayout(childResizable=True)
    cmds.columnLayout(adjustableColumn=True, rowSpacing=1)
    controls.update({"__filter": fld, "__only": only, "__status": status})
    if not plan:
        cmds.text(label="   Aucun materiau dans la portee.", align="left",
                  height=30)
    for g in plan:
        g["visible"] = True
        tip = san_tip(g)
        row = cmds.rowLayout(
            numberOfColumns=7, backgroundColor=san_color(g), height=24,
            columnWidth=[(i + 1, w) for i, w in enumerate(SW)],
            columnAttach=[(1, "both", 0), (2, "both", 2), (3, "both", 2),
                          (4, "left", 6), (5, "left", 6), (6, "left", 6),
                          (7, "left", 6)])
        cb = cmds.checkBox(label="", value=g["go"],
                           changeCommand=lambda *a: san_status(plan, controls))
        tf = cmds.textField(text=g["target"], annotation=tip)
        cmds.button(label="alt", height=20,
                    annotation="Candidat suivant : " + ", ".join(g["alts"][:6]),
                    command=partial(san_cycle_alt, plan, controls, g["uid"]))
        cmds.text(label="x%d / x%d" % (len(g["mats"]), len(g["sgs"])),
                  align="left", annotation=tip)
        cmds.text(label=short_list([short_name(m) for m in g["mats"]]),
                  align="left", annotation=tip)
        cmds.text(label=short_list(g["meshes"]) or "-", align="left",
                  annotation=tip)
        cmds.text(label=san_state(g), align="left", annotation=tip)
        cmds.setParent("..")
        cmds.textField(tf, edit=True,
                       changeCommand=partial(san_field_changed, plan,
                                             controls, g["uid"]))
        controls[g["uid"]] = {"go": cb, "field": tf, "row": row, "group": g}
    cmds.setParent("..")
    cmds.setParent("..")

    cmds.textField(fld, edit=True,
                   textChangedCommand=partial(san_filter, plan, controls))
    cmds.checkBox(only, edit=True,
                  changeCommand=partial(san_filter, plan, controls))

    foot = cmds.columnLayout(adjustableColumn=True, rowSpacing=5)
    cmds.rowLayout(numberOfColumns=5,
                   columnWidth5=(110, 110, 110, 110, 220),
                   columnAttach5=("both", "both", "both", "both", "both"),
                   columnOffset5=(0, 4, 4, 4, 12))
    cmds.button(label="Tout", command=partial(san_set, plan, controls, "all"))
    cmds.button(label="A nettoyer",
                command=partial(san_set, plan, controls, "dirty"))
    cmds.button(label="Rien", command=partial(san_set, plan, controls, "none"))
    cmds.button(label="Inverser",
                command=partial(san_set, plan, controls, "invert"))
    cmds.button(label="Selectionner les meshes coches",
                command=partial(san_select_meshes, plan, controls))
    cmds.setParent("..")
    cmds.rowLayout(numberOfColumns=3, columnWidth3=(300, 300, 300),
                   columnAttach3=("left", "left", "left"),
                   columnOffset3=(4, 4, 4))
    controls["__merge"] = cmds.checkBox(
        label="Fusionner les shadingEngine (faces deplacees)",
        value=UNIFY_MERGE_SG)
    controls["__purge"] = cmds.checkBox(
        label="Purger les reseaux devenus orphelins",
        value=PURGE_ORPHAN_NETWORK)
    controls["__rensg"] = cmds.checkBox(
        label="Renommer le SG en <nom>" + SG_SUFFIX, value=RENAME_SG)
    cmds.setParent("..")
    cmds.separator(height=6, style="in")
    cmds.rowLayout(numberOfColumns=4, columnWidth4=(330, 170, 230, 150),
                   columnAttach4=("both", "both", "both", "both"),
                   columnOffset4=(0, 6, 6, 6))
    cmds.button(label="APPLIQUER LE NETTOYAGE", backgroundColor=COLOR_GO,
                height=30,
                annotation="Renomme et fusionne les lignes cochees "
                           "(un seul Ctrl+Z), puis passe a la construction",
                command=partial(san_apply, plan, controls))
    cmds.button(label="Rapport", height=30,
                command=partial(san_report, plan, controls))
    cmds.button(label="Passer a la construction  >", height=30,
                command=lambda *a: cmds.tabLayout(
                    controls["__tabs"], edit=True, selectTabIndex=2))
    cmds.button(label="Fermer", height=30, command=ui_close)
    cmds.setParent("..")
    cmds.text(label="Legende :  vert = confirme par les textures   |   bleu = "
                    "textures approchees   |   ocre = a verifier   |   "
                    "gris = deja propre", align="left", height=18)
    cmds.setParent("..")

    attach_tab(form, head, bar, thead, scroll, foot)
    cmds.setParent("..")
    san_filter(plan, controls)
    return form


# ---- onglet 2 : CONSTRUCTION --------------------------------------------

def row_color(item):
    if not item["types"]:
        return COLOR_DEAD
    if item["level"] in ("approx", "fuzzy"):
        return COLOR_APPROX
    if item["has_mask"]:
        return COLOR_READY_MASK
    return COLOR_READY


def row_cells(item):
    """(nom, types, tags) pour les trois colonnes de texte du tableau."""
    name = item["name"]
    if item.get("merged", 1) > 1:
        name += "   x%d" % item["merged"]
    types = ", ".join(sorted_types(item["maps"])) or "-- aucune texture --"
    tags = []
    if item.get("tri"):
        tags.append("TRI")
    if item.get("raw") and item["raw"] != item["name"]:
        tags.append("FBX")
    if item["level"] in ("approx", "fuzzy"):
        tags.append("FUZZY" if item["level"] == "fuzzy" else "APPROX")
    how = item.get("mask_how", "")
    if item["has_mask"] and how and how != "exact":
        tags.append("MSK:" + how)
    return name, types, "  ".join(tags)


def row_tip(item):
    bits = ["score : %s" % item["score"], "niveau : %s" % item["level"],
            "cle : %s" % (item["key"] or "-")]
    if item.get("raw") and item["raw"] != item["name"]:
        bits.append("nom d'origine : %s" % item["raw"])
    if item.get("tags"):
        bits.append("regles : %s" % " ".join(item["tags"]))
    sgs = item_sgs(item)
    bits.append("SG (%d) : %s" % (len(sgs), ", ".join(sgs[:6])))
    if len(sgs) > 6:
        bits.append("... et %d autre(s)" % (len(sgs) - 6))
    for mtype in sorted_types(item["maps"]):
        e = item["maps"][mtype]
        bits.append("%-10s %s%s" % (mtype, os.path.basename(e["path"]),
                                    "  [TRI]" if e.get("triplanar") else ""))
    return "\n".join(bits)


def ui_ctrl(controls, item):
    return controls.get(item.get("uid") or item["name"])


def ui_read(plan, controls):
    for item in plan:
        c = ui_ctrl(controls, item)
        if not c:
            continue
        item["build"] = bool(cmds.checkBox(c["build"], query=True, value=True))
        if c["mask"]:
            item["mask"] = bool(cmds.checkBox(c["mask"], query=True,
                                              value=True))


def ui_set(plan, controls, mode, *_):
    """Agit uniquement sur les lignes actuellement affichees."""
    for item in plan:
        c = ui_ctrl(controls, item)
        if not c or not item.get("visible", True):
            continue
        cur = cmds.checkBox(c["build"], query=True, value=True)
        if mode == "all":
            val = bool(item["types"])
        elif mode == "none":
            val = False
        elif mode == "masks":
            val = bool(item["types"]) and item["has_mask"]
        else:
            val = (not cur) and bool(item["types"])
        cmds.checkBox(c["build"], edit=True, value=val)
    ui_status(plan, controls)


def ui_status(plan, controls, *_):
    if not controls.get("__status"):
        return
    shown = len([i for i in plan if i.get("visible", True)])
    n = 0
    for item in plan:
        c = ui_ctrl(controls, item)
        if c and cmds.checkBox(c["build"], query=True, value=True):
            n += 1
    cmds.text(controls["__status"], edit=True,
              label="%d ligne(s) affichee(s) sur %d   |   %d cochee(s)"
              % (shown, len(plan), n))


def ui_filter(plan, controls, *_):
    txt = (cmds.textField(controls["__filter"], query=True, text=True)
           or "").strip().lower()
    ready_only = bool(cmds.checkBox(controls["__only"], query=True,
                                    value=True))
    for item in plan:
        c = ui_ctrl(controls, item)
        if not c:
            continue
        vis = True
        if ready_only and not item["types"]:
            vis = False
        if vis and txt:
            hay = (item["name"] + " " + (item.get("raw") or "") + " " +
                   " ".join(sorted_types(item["maps"]))).lower()
            vis = all(bit in hay for bit in txt.split())
        item["visible"] = vis
        cmds.control(c["row"], edit=True, visible=vis)
    ui_status(plan, controls)


def ui_select_meshes(plan, controls, *_):
    """Selectionne dans la scene les objets des lignes cochees."""
    ui_read(plan, controls)
    members = []
    for item in plan:
        if not item["build"]:
            continue
        for sg in item_sgs(item):
            members += sg_members(sg)
    members = [m for m in members if cmds.objExists(m)]
    if not members:
        log("Rien a selectionner.")
        return
    cmds.select(members, replace=True)
    log("%d objet(s) selectionne(s)." % len(members))


def ui_build(plan, controls, *_):
    ui_read(plan, controls)
    run_build(plan)


def ui_report(plan, controls, *_):
    ui_read(plan, controls)
    print_report(plan, STATE.get("root") or "")


def ui_build_tab(plan, root, controls):
    form = cmds.formLayout()
    ready = [i for i in plan if i["types"]]
    masked = [i for i in plan if i["has_mask"]]
    extra = sum(i.get("merged", 1) for i in plan) - len(plan)

    head = cmds.columnLayout(adjustableColumn=True, backgroundColor=COLOR_BAR)
    stats = "  %d materiau(x)   |   %d constructible(s)   |   %d avec mask" % (
        len(plan), len(ready), len(masked))
    if extra:
        stats += "   |   %d SG regroupe(s) sur un meme shader" % extra
    cmds.text(label=stats, align="left", height=22, font="boldLabelFont")
    if not root:
        cmds.text(label="  Aucun dossier de textures : utilise 'Changer de "
                        "dossier' en haut.", align="left", height=18)
    cmds.setParent("..")

    bar, fld, only, status = filter_bar("constructibles seuls", False)

    thead = cmds.columnLayout(adjustableColumn=True)
    table_head((CW_BUILD, CW_MASK, CW_NAME, CW_TYPES, CW_TAGS),
               ["go", "msk", "MATERIAU", "TEXTURES TROUVEES", "ETAT"],
               ["center", "center", "left", "left", "left"])
    cmds.setParent("..")

    scroll = cmds.scrollLayout(childResizable=True)
    cmds.columnLayout(adjustableColumn=True, rowSpacing=1)
    controls.update({"__filter": fld, "__only": only, "__status": status})
    for item in plan:
        item["visible"] = True
        name, types, tags = row_cells(item)
        tip = row_tip(item)
        row = cmds.rowLayout(
            numberOfColumns=5, backgroundColor=row_color(item),
            columnWidth5=(CW_BUILD, CW_MASK, CW_NAME, CW_TYPES, CW_TAGS),
            columnAlign5=("center", "center", "left", "left", "left"),
            columnAttach5=("both", "both", "left", "left", "left"),
            columnOffset5=(0, 0, 6, 6, 6), height=22)
        cb_build = cmds.checkBox(
            label="", value=item["build"], enable=bool(item["types"]),
            annotation="Construire ce shader",
            changeCommand=partial(ui_status, plan, controls))
        cb_mask = cmds.checkBox(
            label="", value=item["mask"], enable=bool(item["has_mask"]),
            annotation="Utiliser le mask (color correct pilote par le mask)")
        cmds.text(label=name, align="left", annotation=tip)
        cmds.text(label=types, align="left", annotation=tip)
        cmds.text(label=tags, align="left", annotation=tip)
        cmds.setParent("..")
        controls[item.get("uid") or item["name"]] = {
            "build": cb_build, "mask": cb_mask, "row": row}
    cmds.setParent("..")
    cmds.setParent("..")

    cmds.textField(fld, edit=True,
                   textChangedCommand=partial(ui_filter, plan, controls))
    cmds.checkBox(only, edit=True,
                  changeCommand=partial(ui_filter, plan, controls))

    foot = cmds.columnLayout(adjustableColumn=True, rowSpacing=5)
    cmds.rowLayout(numberOfColumns=5,
                   columnWidth5=(110, 110, 150, 110, 380),
                   columnAttach5=("both", "both", "both", "both", "both"),
                   columnOffset5=(0, 4, 4, 4, 12))
    cmds.button(label="Tout", command=partial(ui_set, plan, controls, "all"))
    cmds.button(label="Rien", command=partial(ui_set, plan, controls, "none"))
    cmds.button(label="Masks seuls",
                command=partial(ui_set, plan, controls, "masks"))
    cmds.button(label="Inverser",
                command=partial(ui_set, plan, controls, "invert"))
    cmds.button(label="Selectionner les objets coches",
                command=partial(ui_select_meshes, plan, controls))
    cmds.setParent("..")
    cmds.separator(height=6, style="in")
    cmds.rowLayout(numberOfColumns=4, columnWidth4=(330, 170, 230, 150),
                   columnAttach4=("both", "both", "both", "both"),
                   columnOffset4=(0, 6, 6, 6))
    cmds.button(label="CONSTRUIRE", backgroundColor=COLOR_GO, height=30,
                annotation="Construit les shaders coches et les branche "
                           "sur les shadingEngine existants",
                command=partial(ui_build, plan, controls))
    cmds.button(label="Rapport", height=30,
                command=partial(ui_report, plan, controls))
    cmds.button(label="<  Retour au nettoyage", height=30,
                command=lambda *a: cmds.tabLayout(
                    controls["__tabs"], edit=True, selectTabIndex=1))
    cmds.button(label="Fermer", height=30, command=ui_close)
    cmds.setParent("..")
    cmds.text(label="Legende :  vert = pret avec mask   |   bleu = pret sans "
                    "mask   |   ocre = correspondance approximative   |   "
                    "gris = aucune texture", align="left", height=18)
    cmds.setParent("..")

    attach_tab(form, head, bar, thead, scroll, foot)
    cmds.setParent("..")
    ui_status(plan, controls)
    return form


def show_ui(san, plan, root, tab, target):
    ui_close()
    cmds.window(WIN, title=WIN_TITLE, widthHeight=(WIN_W, WIN_H),
                sizeable=True)
    form = cmds.formLayout()
    top = ui_top_bar(root, target)
    tabs = cmds.tabLayout(innerMarginWidth=2, innerMarginHeight=2)
    san_controls = {"__tabs": tabs}
    build_controls = {"__tabs": tabs}
    t1 = ui_sanitize_tab(san, san_controls)
    t2 = ui_build_tab(plan, root, build_controls)
    n_dirty = len([g for g in san if g["dirty"]])
    n_ready = len([i for i in plan if i["types"]])
    cmds.tabLayout(tabs, edit=True, selectTabIndex=tab or 1,
                   tabLabel=((t1, "  1   NETTOYAGE  (%d)  " % n_dirty),
                             (t2, "  2   CONSTRUCTION  (%d)  " % n_ready)))
    cmds.setParent(form)
    cmds.formLayout(
        form, edit=True,
        attachForm=[(top, "top", 6), (top, "left", 6), (top, "right", 6),
                    (tabs, "left", 6), (tabs, "right", 6),
                    (tabs, "bottom", 6)],
        attachControl=[(tabs, "top", 6, top)])
    cmds.showWindow(WIN)


# =========================================================================
# POINT D'ENTREE
# =========================================================================

def launch(root, tab=0, rescan=True):
    if rescan or STATE.get("index") is None or STATE.get("root") != root:
        reset_caches()
        STATE["index"] = scan_textures(root)
        STATE["root"] = root
    reset_caches()
    index = STATE["index"] or {}
    target = effective_target()
    if target == "ALL" and STATE.get("target") != "ALL":
        print("Portee : scene entiere (la selection est vide)")
    else:
        print("Portee : %s" % ("scene entiere" if target == "ALL"
                               else "selection"))

    san = build_sanitize_plan(index, target)
    plan = build_plan(index, target)
    print_sanitize_report(san)
    print_report(plan, root)

    if SHOW_UI:
        if not tab:
            dirty = [g for g in san if g["dirty"]]
            tab = 1 if (OPEN_ON_SANITIZE and dirty) else 2
        show_ui(san, plan, root, tab, target)
        return

    if SANITIZE_BEFORE_BUILD and [g for g in san if g["dirty"]]:
        run_sanitize(san, target)
        target = effective_target()
        plan = build_plan(index, target)
    run_build(plan)


def sync_nomenclature():
    """Suffixes des shaders / SG créés = ceux de Paramètres > Nomenclature (_SH, _MAT...)."""
    global SHADER_SUFFIX, SG_SUFFIX
    try:
        from jerem_toolbox.core import nomenclature
        conv = nomenclature.load()
        SHADER_SUFFIX = conv["suffixes"].get("material") or SHADER_SUFFIX
        SG_SUFFIX = conv["suffixes"].get("shading_group") or SG_SUFFIX
    except Exception:
        pass


sync_nomenclature()


def main_cmds():
    """Ancienne fenetre cmds (repli). La fenetre Toolbox est main()."""
    sync_nomenclature()
    title("MATERIAL UNIFIER  1.4")
    STATE["target"] = TARGET
    root = resolve_root()
    if not root or not os.path.isdir(root):
        print("Aucun dossier de textures : le nettoyage fonctionne sans "
              "preuve de texture, la construction sera vide.")
        root = ""
    launch(root, 0, True)



# =========================================================================
# FENETRE QT (Toolbox v0.23) : meme moteur (build_sanitize_plan / run_sanitize
# / build_plan / run_build). L'ancienne fenetre reste : main_cmds().
# =========================================================================
def analyse(root, target, rescan=False):
    """(nettoyage, construction, portee effective). Ne modifie pas la scene."""
    root = root if root and os.path.isdir(root) else ""
    if rescan or STATE.get("index") is None or STATE.get("root") != root:
        reset_caches()
        STATE["index"] = scan_textures(root) if root else {}
        STATE["root"] = root
    reset_caches()
    STATE["target"] = target
    index = STATE["index"] or {}
    eff = effective_target()
    return build_sanitize_plan(index, eff), build_plan(index, eff), eff


def _hex(rgb):
    return "#%02x%02x%02x" % tuple(int(max(0.0, min(1.0, c)) * 255) for c in rgb)


def main():
    """Point d'entree Toolbox : fenetre Qt au gabarit (v0.23)."""
    from jerem_toolbox.core import prefs
    from jerem_toolbox.core.qt import QtCore, QtGui, QtWidgets
    from jerem_toolbox.ui.widgets import (ToolDialog, big_button, button, dot_icon, label, log_panel,
                                          recent_button, remember_recent, run_logged)

    sync_nomenclature()
    UID = QtCore.Qt.UserRole

    class Unifier(ToolDialog):
        TOOL_ID = "material_unifier"
        DEFAULT_SIZE = (900, 760)

        def build(self, layout):
            self.san, self.plan, self.eff = [], [], "ALL"
            # ---- portee + dossier de textures
            top = QtWidgets.QHBoxLayout()
            self.scope = QtWidgets.QComboBox()
            self.scope.setMinimumHeight(30)
            self.scope.addItem(u"Sélection", "SELECTION")
            self.scope.addItem(u"Scène entière", "ALL")
            self.scope.setCurrentIndex(1 if prefs.get("unifier_scope", "SELECTION") == "ALL" else 0)
            self.scope.setToolTip(u"Sélection vide = scène entière.")
            self.scope.currentIndexChanged.connect(lambda *_: (
                prefs.set("unifier_scope", self.scope.currentData()), self._analyse()))
            top.addWidget(label(u"Portée", "dim", wrap=False))
            top.addWidget(self.scope)
            top.addSpacing(10)
            self.root = QtWidgets.QLineEdit(remembered_root())
            self.root.setPlaceholderText(u"Dossier parent des textures (optionnel pour le nettoyage)")
            self.root.returnPressed.connect(lambda: self._analyse(True))
            top.addWidget(self.root, 1)
            top.addWidget(recent_button(self.root, "material_unifier", lambda: self._analyse(True)))
            top.addWidget(button(u"Parcourir…", self._browse, kind="flat"))
            top.addWidget(button(u"↻ Analyser", lambda: self._analyse(True), kind="flat",
                                 tip=u"Relit la scène et le dossier de textures. Ne modifie rien."))
            layout.addLayout(top)

            self.tabs = QtWidgets.QTabWidget()
            self.tabs.addTab(self._tab_clean(), u"1  Nettoyage")
            self.tabs.addTab(self._tab_build(), u"2  Construction")
            layout.addWidget(self.tabs, 4)
            self.log = log_panel(u"Le compte rendu (analyse, nettoyage, construction) s'affiche ici.")
            self.log.setMaximumHeight(170)
            layout.addWidget(self.log, 1)
            self.add_more(u"Ancienne fenêtre (cmds)", main_cmds, separator=True)
            QtCore.QTimer.singleShot(0, self._analyse)

        # ------------------------------------------------------------ communs
        def _tree(self, headers, widths):
            t = QtWidgets.QTreeWidget()
            t.setHeaderLabels(headers)
            t.setRootIsDecorated(False)
            t.setAlternatingRowColors(True)
            t.setUniformRowHeights(True)
            t.setSelectionMode(QtWidgets.QAbstractItemView.ExtendedSelection)
            for i, w in enumerate(widths):
                t.setColumnWidth(i, w)
            t.header().setStretchLastSection(True)
            return t

        def _bar(self, tree, only_text, modes, refilter):
            h = QtWidgets.QHBoxLayout()
            flt = QtWidgets.QLineEdit()
            flt.setPlaceholderText(u"Filtrer (nom, mesh, map…)")
            flt.textChanged.connect(refilter)
            only = QtWidgets.QCheckBox(only_text)
            only.setChecked(True)
            only.toggled.connect(refilter)
            h.addWidget(flt, 1)
            h.addWidget(only)
            for text, mode in modes:
                h.addWidget(button(text, lambda *_a, m=mode, t=tree: self._set_checks(t, m), kind="flat"))
            return h, flt, only

        def _items(self, tree):
            return [tree.topLevelItem(i) for i in range(tree.topLevelItemCount())]

        def _set_checks(self, tree, mode):
            tree.blockSignals(True)
            for it in self._items(tree):
                if it.isHidden() or not (it.flags() & QtCore.Qt.ItemIsUserCheckable):
                    continue
                d = it.data(0, UID)
                if mode == "all":
                    on = True
                elif mode == "none":
                    on = False
                elif mode == "dirty":
                    on = bool(d.get("dirty"))
                elif mode == "masks":
                    on = bool(d.get("has_mask"))
                else:
                    on = it.checkState(0) != QtCore.Qt.Checked
                it.setCheckState(0, QtCore.Qt.Checked if on else QtCore.Qt.Unchecked)
            tree.blockSignals(False)
            self._counts()

        def _browse(self):
            d = QtWidgets.QFileDialog.getExistingDirectory(self, u"Dossier parent des textures", self.root.text())
            if d:
                self.root.setText(d)
                self._analyse(True)

        def _select(self, tree, sgs_of):
            members = []
            for it in self._items(tree):
                if it.isHidden() or it.checkState(0) != QtCore.Qt.Checked:
                    continue
                for sg in sgs_of(it.data(0, UID)):
                    members += sg_members(sg)
            members = [m for m in members if cmds.objExists(m)]
            if members:
                cmds.select(members, replace=True)
                self.status(u"%d objet(s) sélectionné(s)." % len(members), "ok")
            else:
                self.status(u"Rien à sélectionner : coche des lignes.", "warn")

        # ---------------------------------------------------------- nettoyage
        def _tab_clean(self):
            w = QtWidgets.QWidget()
            v = QtWidgets.QVBoxLayout(w)
            v.setContentsMargins(8, 10, 8, 8)
            v.setSpacing(6)
            self.clean_stats = label(u"", "h2", wrap=False)
            v.addWidget(self.clean_stats)
            v.addWidget(label(u"Le nom final se modifie (double-clic). Clic droit : autres candidats. "
                              u"Même nom = fusion.", "faint"))
            self.clean = self._tree([u"Nom final", u"Mat / SG", u"Matériaux d'origine", u"Meshes", u"Règles"],
                                    (210, 70, 220, 190))
            self.clean.itemChanged.connect(self._clean_edited)
            self.clean.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
            self.clean.customContextMenuRequested.connect(self._clean_menu)
            bar, self.clean_flt, self.clean_only = self._bar(
                self.clean, u"À nettoyer seuls",
                ((u"Tout", "all"), (u"À nettoyer", "dirty"), (u"Rien", "none"), (u"Inverser", "invert")),
                self._filter_clean)
            v.addLayout(bar)
            v.addWidget(self.clean, 1)
            opts = QtWidgets.QHBoxLayout()
            self.o_merge = self._opt(u"Fusionner les SG", "merge", UNIFY_MERGE_SG,
                                     u"Un seul shadingEngine par nom final (faces réassignées).")
            self.o_purge = self._opt(u"Purger les réseaux orphelins", "purge", PURGE_ORPHAN_NETWORK,
                                     u"Supprime les textures / utilitaires qui ne servent plus à rien.")
            self.o_rensg = self._opt(u"Renommer les SG", "rensg", RENAME_SG, u"SG = nom du matériau + suffixe.")
            for cb in (self.o_merge, self.o_purge, self.o_rensg):
                opts.addWidget(cb)
            opts.addStretch(1)
            opts.addWidget(button(u"Sélectionner les objets", lambda: self._select(self.clean, lambda g: g["sgs"]),
                                  kind="flat"))
            opts.addWidget(button(u"Rapport", self._clean_report, kind="flat"))
            v.addLayout(opts)
            v.addWidget(big_button(u"NETTOYER ET FUSIONNER", self._clean_apply,
                                   tip=u"Un matériau + un SG par nom final, faces réassignées. "
                                       u"Un seul Ctrl+Z pour tout le nettoyage."))
            return w

        def _opt(self, text, key, default, tip):
            cb = QtWidgets.QCheckBox(text)
            cb.setChecked(bool(prefs.get("unifier_" + key, default)))
            cb.setToolTip(tip)
            cb.toggled.connect(lambda on: prefs.set("unifier_" + key, bool(on)))
            return cb

        def _fill_clean(self):
            t = self.clean
            t.blockSignals(True)
            t.clear()
            for g in self.san:
                n_sg = len(g["sgs"])
                it = QtWidgets.QTreeWidgetItem([
                    g["target"], u"%d / %d" % (len(g["mats"]), n_sg), short_list([short_name(m) for m in g["mats"]]),
                    short_list(g["meshes"]), san_state(g)])
                it.setFlags(it.flags() | QtCore.Qt.ItemIsUserCheckable | QtCore.Qt.ItemIsEditable)
                it.setCheckState(0, QtCore.Qt.Checked if g["go"] else QtCore.Qt.Unchecked)
                it.setData(0, UID, g)
                it.setIcon(0, dot_icon(_hex(san_color(g))))
                tip = san_tip(g)
                for c in range(5):
                    it.setToolTip(c, tip)
                if not g["dirty"]:
                    for c in range(5):
                        it.setForeground(c, QtGui.QBrush(QtGui.QColor("#8a8a8a")))
                t.addTopLevelItem(it)
            t.blockSignals(False)
            dirty = [g for g in self.san if g["dirty"]]
            self.clean_stats.setText(u"%d nom(s) · %d à nettoyer · %d matériau(x) en double · %d SG en double" % (
                len(self.san), len(dirty), sum(len(g["mats"]) - 1 for g in dirty),
                sum(max(len(g["sgs"]) - 1, 0) for g in dirty)))
            self._filter_clean()

        def _clean_edited(self, it, col):
            if col != 0:
                return
            g = it.data(0, UID)
            txt = legalize(it.text(0)) or g["name"]
            if txt != g.get("target"):
                g["target"] = txt
                self.clean.blockSignals(True)
                it.setText(0, txt)
                it.setCheckState(0, QtCore.Qt.Checked)
                self.clean.blockSignals(False)
            self._counts()

        def _clean_menu(self, pos):
            it = self.clean.itemAt(pos)
            if it is None:
                return
            g = it.data(0, UID)
            m = QtWidgets.QMenu(self)
            for alt in (g["alts"] or [g["name"]])[:20]:
                a = m.addAction(alt)
                a.setCheckable(True)
                a.setChecked(alt == it.text(0))
                a.triggered.connect(lambda *_a, alt=alt, it=it: it.setText(0, alt))
            m.addSeparator()
            m.addAction(u"Revenir au nom proposé", lambda: it.setText(0, g["name"]))
            m.exec_(self.clean.viewport().mapToGlobal(pos))

        def _filter_clean(self, *_):
            txt = self.clean_flt.text().strip().lower()
            only = self.clean_only.isChecked()
            for it in self._items(self.clean):
                g = it.data(0, UID)
                vis = not (only and not g["dirty"])
                if vis and txt:
                    hay = u" ".join([g["name"], it.text(0)] + [short_name(m) for m in g["mats"]]
                                    + g["meshes"] + g["tags"]).lower()
                    vis = all(bit in hay for bit in txt.split())
                it.setHidden(not vis)
            self._counts()

        def _read_clean(self):
            for it in self._items(self.clean):
                g = it.data(0, UID)
                g["go"] = it.checkState(0) == QtCore.Qt.Checked
                g["target"] = legalize(it.text(0)) or g["name"]

        def _clean_report(self):
            self._read_clean()
            run_logged(self.log, print_sanitize_report, self.san)

        def _clean_apply(self):
            global UNIFY_MERGE_SG, PURGE_ORPHAN_NETWORK, RENAME_SG
            self._read_clean()
            todo = [g for g in self.san if g["go"]]
            if not todo:
                self.status(u"Aucune ligne cochée.", "warn")
                return
            UNIFY_MERGE_SG = self.o_merge.isChecked()
            PURGE_ORPHAN_NETWORK = self.o_purge.isChecked()
            RENAME_SG = self.o_rensg.isChecked()
            try:
                run_logged(self.log, run_sanitize, self.san, self.eff or "ALL")
            except Exception as e:
                self.status(u"Erreur : %s (détail dans le journal)" % e, "error")
                return
            self._analyse(keep_log=True)
            self.tabs.setCurrentIndex(1)
            self.status(u"%d nom(s) nettoyé(s). Ctrl+Z annule tout le nettoyage." % len(todo), "ok")

        # -------------------------------------------------------- construction
        def _tab_build(self):
            w = QtWidgets.QWidget()
            v = QtWidgets.QVBoxLayout(w)
            v.setContentsMargins(8, 10, 8, 8)
            v.setSpacing(6)
            self.build_stats = label(u"", "h2", wrap=False)
            v.addWidget(self.build_stats)
            self.build_hint = label(u"", "faint")
            v.addWidget(self.build_hint)
            self.bld = self._tree([u"Shader", u"Mask", u"Maps", u"Notes"], (230, 60, 330))
            self.bld.itemChanged.connect(lambda it, col: self._bld_changed(it, col))
            bar, self.bld_flt, self.bld_only = self._bar(
                self.bld, u"Prêts seuls",
                ((u"Tout", "all"), (u"Masks seuls", "masks"), (u"Rien", "none"), (u"Inverser", "invert")),
                self._filter_bld)
            v.addLayout(bar)
            v.addWidget(self.bld, 1)
            leg = QtWidgets.QHBoxLayout()
            leg.setSpacing(10)
            for col, text in ((COLOR_READY_MASK, u"prêt avec mask"), (COLOR_READY, u"prêt sans mask"),
                              (COLOR_APPROX, u"approximatif"), (COLOR_DEAD, u"aucune texture")):
                leg.addWidget(label(u"<span style='color:%s'>●</span> %s"
                                    % (QtGui.QColor(_hex(col)).lighter(150).name(), text), "faint", wrap=False))
            leg.addStretch(1)
            leg.addWidget(button(u"Sélectionner les objets", lambda: self._select(self.bld, item_sgs), kind="flat"))
            leg.addWidget(button(u"Rapport", self._bld_report, kind="flat"))
            v.addLayout(leg)
            v.addWidget(big_button(u"CONSTRUIRE LES SHADERS", self._bld_apply,
                                   tip=u"aiStandardSurface par ligne cochée, textures branchées. "
                                       u"Aucun SG créé ni supprimé : les assignations par face restent."))
            return w

        def _fill_bld(self):
            t = self.bld
            t.blockSignals(True)
            t.clear()
            for item in self.plan:
                name, types, tags = row_cells(item)
                it = QtWidgets.QTreeWidgetItem([name, u"", types, tags])
                it.setData(0, UID, item)
                it.setIcon(0, dot_icon(QtGui.QColor(_hex(row_color(item))).lighter(150).name()))
                tip = row_tip(item)
                for c in range(4):
                    it.setToolTip(c, tip)
                if item["types"]:
                    it.setFlags(it.flags() | QtCore.Qt.ItemIsUserCheckable)
                    it.setCheckState(0, QtCore.Qt.Checked if item["build"] else QtCore.Qt.Unchecked)
                else:
                    it.setFlags(it.flags() & ~QtCore.Qt.ItemIsUserCheckable)
                    for c in range(4):
                        it.setForeground(c, QtGui.QBrush(QtGui.QColor("#8a8a8a")))
                if item["has_mask"]:
                    it.setFlags(it.flags() | QtCore.Qt.ItemIsUserCheckable)
                    it.setCheckState(1, QtCore.Qt.Checked if item["mask"] else QtCore.Qt.Unchecked)
                t.addTopLevelItem(it)
            t.blockSignals(False)
            ready = [i for i in self.plan if i["types"]]
            extra = sum(i.get("merged", 1) for i in self.plan) - len(self.plan)
            txt = u"%d matériau(x) · %d constructible(s) · %d avec mask" % (
                len(self.plan), len(ready), len([i for i in self.plan if i["has_mask"]]))
            if extra:
                txt += u" · %d SG regroupé(s)" % extra
            self.build_stats.setText(txt)
            self.build_hint.setText(u"" if STATE.get("root") else
                                    u"Aucun dossier de textures : choisis-le en haut pour construire.")
            self.build_hint.setVisible(not STATE.get("root"))
            self._filter_bld()

        def _bld_changed(self, it, col):
            self._counts()

        def _filter_bld(self, *_):
            txt = self.bld_flt.text().strip().lower()
            only = self.bld_only.isChecked()
            for it in self._items(self.bld):
                item = it.data(0, UID)
                vis = not (only and not item["types"])
                if vis and txt:
                    hay = (item["name"] + " " + (item.get("raw") or "") + " " +
                           " ".join(sorted_types(item["maps"]))).lower()
                    vis = all(bit in hay for bit in txt.split())
                it.setHidden(not vis)
            self._counts()

        def _read_bld(self):
            for it in self._items(self.bld):
                item = it.data(0, UID)
                item["build"] = bool(item["types"]) and it.checkState(0) == QtCore.Qt.Checked
                if item["has_mask"]:
                    item["mask"] = it.checkState(1) == QtCore.Qt.Checked

        def _bld_report(self):
            self._read_bld()
            run_logged(self.log, print_report, self.plan, STATE.get("root") or "")

        def _bld_apply(self):
            self._read_bld()
            todo = [i for i in self.plan if i["build"] and i["types"]]
            if not todo:
                self.status(u"Rien à construire : coche des lignes (dossier de textures requis).", "warn")
                return
            try:
                if not cmds.pluginInfo("mtoa", q=True, loaded=True):
                    cmds.loadPlugin("mtoa")
            except Exception:
                self.status(u"MtoA (Arnold) indisponible.", "error")
                return
            try:
                run_logged(self.log, run_build, self.plan)
            except Exception as e:
                self.status(u"Erreur : %s (détail dans le journal)" % e, "error")
                return
            self.status(u"%d shader(s) construit(s). Ctrl+Z pour annuler." % len(todo), "ok")

        # ------------------------------------------------------------- analyse
        def _counts(self):
            for i, (tree, name) in enumerate(((self.clean, u"Nettoyage"), (self.bld, u"Construction"))):
                n = sum(1 for it in self._items(tree) if not it.isHidden()
                        and it.checkState(0) == QtCore.Qt.Checked)
                self.tabs.setTabText(i, u"%d  %s (%d)" % (i + 1, name, n))

        def _analyse(self, rescan=False, keep_log=False):
            root = self.root.text().strip().replace("\\", "/")
            if root and not os.path.isdir(root):
                self.status(u"Dossier introuvable : %s" % root, "warn")
                root = ""
            if root:
                remember_root(root)
                remember_recent("material_unifier", root)
            try:
                log = self.log.toPlainText() if keep_log else None
                self.san, self.plan, self.eff = run_logged(self.log, analyse, root,
                                                           self.scope.currentData(), rescan)
                if log is not None:
                    self.log.setPlainText(log)
            except Exception as e:
                self.status(u"Analyse impossible : %s" % e, "error")
                return
            self._fill_clean()
            self._fill_bld()
            if not keep_log:
                dirty = [g for g in self.san if g["dirty"]]
                self.tabs.setCurrentIndex(0 if (OPEN_ON_SANITIZE and dirty) else 1)
            self.status(u"Portée : %s · %d nom(s) à nettoyer · %d shader(s) constructible(s)." % (
                u"scène entière" if self.eff == "ALL" else u"sélection",
                len([g for g in self.san if g["dirty"]]), len([i for i in self.plan if i["types"]])), "info")

    return Unifier.launch()
