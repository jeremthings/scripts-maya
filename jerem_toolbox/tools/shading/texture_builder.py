# -----------------------------------------------------------------------------
# Jerem Toolbox | Arnold Texture Builder
# Categorie : shading    Lancement : launch()   (ou via la fenetre Toolbox)
# Origine   : KB3D -> Arnold Shader Builder v1.4 (hello2.txt)
# Integration : auto-lancement retire, chemins/prefixes studio neutralises,
#               logique d'origine conservee. Doc : docs/TOOLS.md#texture-builder
# -----------------------------------------------------------------------------
"""
=============================================================================
Arnold Texture Builder   v1.4   (Maya 2022 / MtoA)
(ex "KB3D -> Arnold Shader Builder" : marche avec tout dossier de textures)
=============================================================================

Construit un aiStandardSurface par jeu de textures, avec les correcteurs
exposes pour pouvoir ajuster sans replonger dans le reseau :

    basecolor  -> file -> aiColorCorrect -> baseColor
    roughness  -> file -> aiRange        -> specularRoughness
    metallic   -> file -> aiRange        -> metalness
    normal     -> file -> aiNormalMap    -> normalCamera
    opacity    -> file                   -> opacity      (+ aiOpaque off)
               ou, si le nom dit 'leak', -> masque d'un 2e aiColorCorrect
    emissive   -> file                   -> emissionColor (+ emission 1)
    refraction -> file -> aiRange        -> transmission (canal R, Raw)

    height / displacement / ao / curvature : ignores volontairement

VERRE / TRANSMISSION
  - Une map *_refraction (ou *_transmission) est analysee avant branchement
    (REFRACTION_MODE = "auto") : la texture est echantillonnee et, selon sa
    saturation moyenne, elle part soit dans transmission (niveaux de gris,
    canal R via aiRange) soit dans transmissionColor (teinte, outColor).
    Le doublon KB3D '*.inverted' est detecte et la variante adaptee est
    choisie automatiquement. Une map de poids est lue
    en Raw, exactement comme roughness / metallic / normal.
  - Si le jeu est identifie comme du verre (token GLASS : nom contenant
    glass / window / verre..., ou presence d'une map refraction) MAIS qu'il
    n'y a pas de map de refraction, le fallback generique s'applique :
        roughness.outColorR -> aiRange dedie (_TransRange) -> transmission
    (plage inversee 1 -> 0 : lisse = transmissif, et bornes reglables a la
     main pour retaper un verre sans toucher a specularRoughness)
  - Les materiaux d'eau (NO_TRANSMISSION_PATTERNS, token NOTRANS) sont
    volontairement prives de transmission pour des raisons de perfs, meme
    s'ils portent une map de refraction.
  - Faute de roughness, transmission est mise a une valeur constante.
  - Toute geometrie verre ou opacity passe en aiOpaque = off. Une coulure
    detournee en masque ne compte pas : elle reste opaque.
  - Les materiaux d'eau recoivent specularIOR = 1.33 (WATER_IOR) au lieu
    du 1.52 par defaut, qui est une valeur de verre. Casse indifferente :
    water, Water, WATER, WaterPuddle, UnderWater...

COULURES (LEAKS)
  Une map *_opacity dont le nom porte un token de LEAK_PATTERNS (Leaks,
  leak, drip, streak, stain...) n'est pas une decoupe alpha : c'est une
  trace verticale en demi-teintes. La brancher dans opacity trouerait le
  mur en le rendant transparent la ou il est simplement sale.
  Elle est donc detournee vers un DEUXIEME aiColorCorrect insere apres
  celui de la basecolor :
      BaseColor_FILE -> _CC -> _LeakCC -> baseColor
      <base>_LeakMask_FILE.outColorR -> _LeakCC.mask
  Le slot opacity reste debranche a 1,1,1, le shader reste opaque, et la
  coulure assombrit / desature la basecolor la ou le masque est clair.
  Le _LeakCC recoit LEAK_CC_DEFAULTS a sa creation seulement : un reglage
  fait a la main survit aux rebuilds.

SIGNALEMENT DES MATERIAUX SPECIAUX
  La liste de materiaux colore le fond de chaque ligne :
      ROUGE  emissive
      VERT   opacity et/ou transmission effective
      BLEU   coulures detournees en masque (shader opaque)
      AMBRE  les deux (les Lights KB3D avec refraction)
  La couleur decrit ce qui sera CONSTRUIT : une eau dont la refraction est
  ignoree pour raisons de perfs reste neutre (voir
  FLAG_NOTRANS_AS_TRANSPARENT). La console, qui ne colore pas, reprend les
  memes classes sous forme de marqueurs [E] / [T] / [ET] / [L].

MODES DE (RE)CONSTRUCTION
  Ajuster   : le shader existant est REUTILISE. Les noeuds manquants sont
              crees, les connexions manquantes ajoutees, les chemins et
              colorspaces des file nodes mis a jour, les entrees devenues
              inutiles debranchees. Aucun doublon _MAT1 / _FILE1.
              Un noeud qui porte le bon nom mais le mauvais type est
              supprime puis recree proprement.
  Recreer   : le reseau est detruit puis reconstruit a neuf.
  Ignorer   : les jeux deja construits sont laisses tels quels.

  La liste de l'interface affiche pour chaque jeu les tokens <GLASS>,
  <BUILT> (shader deja present dans la scene) et TRANS:<source>.

Puis, en option :
  - reassigne la geometrie FBX sur les nouveaux shaders
  - genere les .tx via maketx et active la substitution automatique Arnold

USAGE
  Script Editor > onglet Python > executer.
  Un selecteur de dossier s'ouvre, puis une fenetre d'options.

A PROPOS DES .TX
  Les .tx sont ecrits A COTE des sources. Les file nodes continuent de
  pointer vers les JPG : le viewport de Maya ne sait pas afficher le .tx.
  C'est l'option Arnold "use_existing_tiled_textures" qui fait la
  substitution au moment du rendu. Ne jamais repointer les file nodes
  vers les .tx.

NOTES
  - Le type de map est detecte sur le token le plus a DROITE du nom de
    fichier. Le nom du materiau est tout ce qui precede. Un materiau
    nomme "MetalRusted" n'est donc jamais confondu avec une map metallic.
  - Les colorspaces sont lus dans la config OCIO active, pas codes en dur.
    Config Maya par defaut comme config ACES fonctionnent sans modification.
  - Textures JPG KB3D : basecolor et emissive en sRGB, le reste en Raw.
  - Tout le run tient dans un seul undo (Ctrl+Z annule l'ensemble).
=============================================================================
"""

import os
import re
import glob
import subprocess
import maya.cmds as cmds

# =========================================================================
# OPTIONS
# =========================================================================

# Extensions scannees, par ordre de preference si plusieurs coexistent
SUPPORTED_EXTENSIONS = (".exr", ".tif", ".tiff", ".png", ".jpg", ".jpeg", ".tx")

# Scanner les sous-dossiers
RECURSIVE = True

# Suffixe des noeuds crees
SHADER_SUFFIX = "_MAT"   # remplacé par la nomenclature (sync_nomenclature)
SG_SUFFIX = "_SG"

# Retire ce prefixe des NOMS DE NOEUDS uniquement (la cle de correspondance
# avec les materiaux FBX reste le nom complet). "" pour desactiver.
STRIP_PREFIX_IN_NODE_NAMES = ""   # ex: "KB3D_RFS_" pour raccourcir les noms de noeuds

# file node : filterType 0 = pas de filtrage, textures nettes
SET_FILTER_OFF = True

# Inserer aiColorCorrect sur la basecolor
USE_COLOR_CORRECT = True

# Inserer aiRange sur roughness, metallic et refraction
USE_RANGE_ON_ROUGHNESS = True
USE_RANGE_ON_METALLIC = True
USE_RANGE_ON_REFRACTION = True

# --- verre / transmission ---

# Sans map de refraction sur un materiau verre :
# roughness -> aiRange dedie (inverse) -> transmission
# L'aiRange est un noeud a part (_TransRange), distinct du _RoughRange qui
# alimente specularRoughness : on peut donc retaper le verre sans toucher
# a la rugosite speculaire.
TRANSMISSION_FROM_ROUGHNESS = True

# Bornes de sortie du _TransRange. Par defaut inverse (1 -> 0) :
# roughness 0 (lisse) = transmission 1, roughness 1 (rugueux) = 0.
TRANS_RANGE_OUT_MIN = 1.0
TRANS_RANGE_OUT_MAX = 0.0

# Sans map de refraction NI de roughness : valeur constante de transmission.
# None pour ne rien toucher.
GLASS_FALLBACK_TRANSMISSION = 1.0

# Poids de transmission quand une map de refraction COLOREE pilote
# transmissionColor : la teinte fait tout le travail, le poids reste plein.
GLASS_COLOR_TRANSMISSION = 1.0

# Tokens qui identifient un jeu de textures comme du verre.
# Recherche en sous-chaine : 'GlassDirty' est bien detecte.
GLASS_PATTERNS = [r"glass", r"verre", r"window", r"windshield", r"vitre",
                  r"acrylic", r"plexi", r"perspex"]

# Materiaux volontairement PRIVES de transmission, pour raisons de perfs :
# l'eau coute cher a tracer pour un gain visuel faible sur des plans larges.
# Prioritaire sur tout le reste, meme si une map de refraction existe.
NO_TRANSMISSION_PATTERNS = [r"water", r"puddle", r"eau", r"ocean", r"sea",
                            r"river", r"lake", r"pool", r"wet"]

# --- maps de refraction ---

# KB3D livre des refraction tantot en niveaux de gris (poids de transmission)
# tantot teintees (couleur de transmission).
#   "auto"   echantillonne la texture et decide seul  <- recommande
#   "weight" force -> transmission (float)
#   "color"  force -> transmissionColor (RGB)
#   "off"    ignore les maps de refraction
REFRACTION_MODE = "auto"

# Saturation moyenne au-dela de laquelle la map est jugee coloree.
REFRACTION_COLOR_SATURATION = 0.10

# KB3D fournit souvent un doublon '*_refraction.inverted.jpg'.
# Pour un POIDS : la version normale est la bonne (blanc = transparent).
# Pour une COULEUR : l'inversee donne la teinte reelle (eau bleue, etc.).
USE_INVERTED_FOR_WEIGHT = False
USE_INVERTED_FOR_COLOR = True

# --- coulures (leaks) ---

# Certaines maps KB3D nommees *_opacity ne sont pas des decoupes alpha mais
# des coulures / traces verticales en demi-teintes. Les brancher dans
# opacity troue la geometrie sans raison et coute cher au rendu.
# LEAK_AS_MASK = True detourne ces maps : la basecolor traverse un DEUXIEME
# aiColorCorrect (_LeakCC) place apres le premier, et le canal rouge de la
# map pilote son 'input mask' :
#     BaseColor_FILE -> _CC -> _LeakCC -> baseColor
#     <base>_LeakMask_FILE.outColorR -> _LeakCC.mask
# Le slot opacity reste debranche et la geometrie reste opaque.
LEAK_AS_MASK = True

# Tokens qui declenchent le detournement. Testes sans tenir compte de la
# casse (Leaks, leak, LEAK...), sur le nom du materiau ET sur le nom du
# fichier d'opacity.
LEAK_PATTERNS = [r"leak", r"coulure", r"drip", r"streak", r"stain"]

# Noms des noeuds crees.
LEAK_CC_SUFFIX = "_LeakCC"
LEAK_MASK_SUFFIX = "_LeakMask"

# Valeurs posees sur le _LeakCC A SA CREATION SEULEMENT : un reglage fait a
# la main n'est jamais ecrase par un rebuild.
LEAK_CC_DEFAULTS = {"saturation": 0.75, "exposure": -0.45}

# --- eau ---

# L'eau reste privee de transmission (perfs, cf. NO_TRANSMISSION_PATTERNS)
# mais son speculaire doit rester juste : IOR 1.33 pour l'eau, contre 1.52
# par defaut sur aiStandardSurface (valeur verre).
# None = ne pas toucher a l'attribut.
WATER_IOR = 1.33

# Tokens d'eau. Le nom est passe en minuscules avant le test : water, Water,
# WATER, WaterPuddle, UnderWater, KB3D_RFS_WATER_A... sont tous reconnus.
# Liste distincte de NO_TRANSMISSION_PATTERNS : on peut vouloir l'IOR sans
# l'exclusion de transmission, et inversement.
WATER_PATTERNS = [r"water", r"puddle", r"eau", r"ocean", r"sea", r"river",
                  r"lake", r"pond", r"pool", r"wet", r"aqua"]

# IOR pose sur le verre. None par defaut : aiStandardSurface est deja a 1.52
# et on ne veut pas ecraser un reglage manuel.
GLASS_IOR = None

# --- signalement des materiaux speciaux ---

# Couleurs de fond des lignes dans la liste de materiaux (RGB 0-1) :
#   ROUGE  emissive
#   VERT   opacity et/ou transmission (refraction, verre)
#   BLEU   coulures : map d'opacity detournee en masque, shader opaque
#   AMBRE  les deux a la fois, typiquement les Lights KB3D qui portent
#          une emissive ET une refraction
# Les materiaux ordinaires gardent le fond par defaut de l'UI.
FLAG_COLOR_EMISSIVE = (0.52, 0.20, 0.20)
FLAG_COLOR_TRANSPARENT = (0.19, 0.42, 0.25)
FLAG_COLOR_BOTH = (0.54, 0.37, 0.14)
FLAG_COLOR_LEAK = (0.20, 0.33, 0.48)

# Un materiau prive de transmission pour raisons de perfs (eau) doit-il
# quand meme etre signale en vert parce qu'une map de refraction existe ?
# False = il reste neutre, la couleur ne decrit que ce qui est construit.
FLAG_NOTRANS_AS_TRANSPARENT = False

# Comportement par defaut face a un shader deja construit :
#   "update"  ajuste l'existant (non destructif)
#   "replace" supprime puis reconstruit
#   "skip"    ignore
DEFAULT_REBUILD_MODE = "update"

# --- generation des .tx ---
# Arguments passes a maketx. '-u' saute les .tx deja a jour.
MAKETX_ARGS = ["-v", "-u", "--unpremult", "--oiio"]

# Chemin force vers maketx. Laisser "" pour detection automatique.
MAKETX_PATH = ""

# =========================================================================
# TYPES DE MAPS
# =========================================================================

TEXTURE_PATTERNS = {
    # map packee (core/texmaps.py) : ORM / ARM / AORM = R occlusion, V roughness, B metallic
    "packed":   [r"aorm", r"orm", r"arm", r"rma", r"mra", r"occlusionroughnessmetallic",
                 r"metallicroughness", r"metalroughness", r"roughnessmetallic"],
    "refraction": [r"refraction", r"refract", r"refr", r"transmission",
                   r"transmittance"],
    "normal":   [r"normal", r"nrml", r"nrm", r"nml", r"norm"],
    "metallic": [r"metalness", r"metallic", r"metallness", r"metal", r"mtl"],
    "roughness": [r"roughness", r"rough", r"rgh"],
    "opacity":  [r"opacity", r"alpha", r"transparency"],
    "emissive": [r"emissive", r"emission", r"emit"],
    "basecolor": [r"basecolor", r"base_color", r"basecolour", r"albedo",
                  r"diffuse", r"diff", r"colour", r"color", r"alb"],
}

# Ordre de priorite si deux tokens sont a la meme position (rare)
TYPE_PRIORITY = ["packed", "refraction", "normal", "metallic", "roughness", "opacity",
                 "emissive", "basecolor"]

# Detectes puis ignores, sans polluer le rapport
IGNORED_PATTERNS = [r"height", r"displacement", r"disp", r"ao",
                    r"ambientocclusion", r"occlusion", r"curvature",
                    r"cavity", r"bump", r"thickness"]

# Maps interpretees comme donnees (Raw) plutot que comme couleur
DATA_MAPS = {"roughness", "metallic", "normal", "opacity", "refraction", "packed"}

INVERTED_RE = re.compile(r"[._-]invert(?:ed)?$", re.IGNORECASE)

UDIM_RE = re.compile(r"[._]1\d{3}(?=[._]|$)")
RES_RE = re.compile(r"[._](\d+)k$", re.IGNORECASE)


# =========================================================================
# COLORSPACES  (lus dans la config OCIO active)
# =========================================================================

def available_spaces():
    try:
        return cmds.colorManagementPrefs(query=True, inputSpaceNames=True) or []
    except Exception:
        return []


def get_colorspace(target, spaces):
    """Retrouve le nom exact du colorspace dans la config courante."""
    low_map = [(s, s.lower()) for s in spaces]

    if target == "acescg":
        for s, low in low_map:
            if "acescg" in low:
                return s

    if target == "srgb":
        for s, low in low_map:
            if "srgb" in low and "texture" in low:
                return s
        for s, low in low_map:
            if "srgb" in low:
                return s

    if target == "rec709":
        for s, low in low_map:
            if ("rec709" in low or "rec.709" in low or "rec 709" in low) \
                    and ("22" in low or "2.2" in low or "gamma" in low):
                return s
        for s, low in low_map:
            if "rec709" in low or "rec.709" in low or "rec 709" in low:
                return s

    if target == "raw":
        for s, low in low_map:
            if low == "raw":
                return s
        for s, low in low_map:
            if "raw" in low:
                return s

    return None


# =========================================================================
# PARSING DES NOMS DE FICHIER
# =========================================================================

def token_finditer(pattern, text):
    """Trouve le pattern uniquement s'il forme un token isole."""
    regex = r"(?:^|(?<=[._\-\s]))" + pattern + r"(?=$|[._\-\s])"
    return list(re.finditer(regex, text, flags=re.IGNORECASE))


def strip_udim(name):
    return UDIM_RE.sub("", name)


def get_udim(name):
    match = UDIM_RE.search(name)
    return int(match.group(0)[1:]) if match else None


def get_resolution(name):
    """_4k -> 4, _2k -> 2, rien -> 0."""
    match = RES_RE.search(name)
    return int(match.group(1)) if match else 0


def strip_resolution(name):
    return RES_RE.sub("", name)


def detect_type_and_material(basename):
    """
    Retourne (maptype, nom_materiau, inverted) ou (None, raison, False).
    Le type est le token le plus a DROITE ; le materiau est ce qui precede.
    Le suffixe '.inverted' de KB3D est retire et signale a part.
    """
    clean = strip_resolution(strip_udim(basename))

    inverted = bool(INVERTED_RE.search(clean))
    if inverted:
        clean = INVERTED_RE.sub("", clean)

    for pattern in IGNORED_PATTERNS:
        matches = token_finditer(pattern, clean)
        if matches:
            ignored_at = max(m.start() for m in matches)
            best_wanted = -1
            for maptype in TYPE_PRIORITY:
                for pat in TEXTURE_PATTERNS[maptype]:
                    for m in token_finditer(pat, clean):
                        best_wanted = max(best_wanted, m.start())
            if ignored_at > best_wanted:
                return None, "map ignoree (height/ao/displacement)", False

    best = None  # (position, maptype)
    for maptype in TYPE_PRIORITY:
        for pattern in TEXTURE_PATTERNS[maptype]:
            for m in token_finditer(pattern, clean):
                if best is None or m.start() > best[0]:
                    best = (m.start(), maptype)

    if best is None:
        return None, "aucun type de map detecte", False

    material = clean[:best[0]].strip("._- ")
    if not material:
        return None, "nom de materiau vide", False

    return best[1], material, inverted


# =========================================================================
# SCAN
# =========================================================================

def scan_textures(folder):
    """Retourne (texture_sets, skipped). texture_sets = {mat: {maptype: path}}"""
    texture_sets = {}
    resolutions = {}
    skipped = []

    if RECURSIVE:
        walker = os.walk(folder)
    else:
        walker = [(folder, [], os.listdir(folder))]

    for root, _dirs, files in walker:
        for filename in sorted(files):
            stem, ext = os.path.splitext(filename)
            if ext.lower() not in SUPPORTED_EXTENSIONS or ext.lower() == ".tx":
                continue

            maptype, material, inverted = detect_type_and_material(stem)
            if maptype is None:
                skipped.append((filename, material))
                continue

            # la variante '.inverted' occupe son propre slot
            if inverted:
                if maptype == "refraction":
                    maptype = "refraction_inverted"
                else:
                    skipped.append((filename, "variante inverted de '%s' %s"
                                    % (material, maptype)))
                    continue

            path = os.path.join(root, filename)
            res = get_resolution(stem)
            udim = get_udim(stem)

            slot = texture_sets.setdefault(material, {})
            res_slot = resolutions.setdefault(material, {})

            if maptype not in slot:
                slot[maptype] = path
                res_slot[maptype] = (res, udim)
                continue

            old_res, old_udim = res_slot[maptype]

            # UDIM : garder la tuile la plus basse comme chemin de reference
            if udim is not None and old_udim is not None:
                if udim < old_udim:
                    slot[maptype] = path
                    res_slot[maptype] = (res, udim)
                continue

            # sinon : garder la plus haute resolution
            if res > old_res:
                slot[maptype] = path
                res_slot[maptype] = (res, udim)
            elif res == old_res and os.path.normpath(path) != os.path.normpath(slot[maptype]):
                skipped.append((filename, "doublon de '%s' %s, ignore"
                                % (material, maptype)))

    return texture_sets, skipped


def uses_udim(texture_sets, material):
    for path in texture_sets[material].values():
        if get_udim(os.path.splitext(os.path.basename(path))[0]) is not None:
            return True
    return False


# =========================================================================
# GENERATION DES .TX
# =========================================================================

def find_maketx():
    """Localise l'executable maketx livre avec MtoA."""
    if MAKETX_PATH and os.path.isfile(MAKETX_PATH):
        return MAKETX_PATH

    exe = "maketx.exe" if os.name == "nt" else "maketx"
    candidates = []

    for var in ("MTOA_PATH", "MTOA_HOME"):
        value = os.environ.get(var)
        if value:
            for part in value.split(os.pathsep):
                candidates.append(os.path.join(part, "bin"))

    try:
        plugin = cmds.pluginInfo("mtoa", query=True, path=True)
        if plugin:
            root = os.path.dirname(os.path.dirname(plugin))
            candidates.append(os.path.join(root, "bin"))
    except Exception:
        pass

    maya_loc = os.environ.get("MAYA_LOCATION")
    if maya_loc:
        candidates.append(os.path.join(maya_loc, "bin"))

    for folder in candidates:
        full = os.path.join(folder, exe)
        if os.path.isfile(full):
            return full

    try:
        from shutil import which
        found = which(exe)
        if found:
            return found
    except Exception:
        pass

    return None


def expand_udim(path):
    """Pour une tuile UDIM, retourne toutes les tuiles du set."""
    folder = os.path.dirname(path)
    stem, ext = os.path.splitext(os.path.basename(path))
    match = UDIM_RE.search(stem)
    if not match:
        return [path]

    separator = match.group(0)[0]
    pattern = stem[:match.start()] + separator + "1???" + stem[match.end():]
    found = sorted(glob.glob(os.path.join(folder, pattern + ext)))
    return found if found else [path]


def collect_source_textures(texture_sets, materials):
    """Liste dedoublonnee des fichiers reellement utilises."""
    sources = []
    seen = set()
    for material in materials:
        for path in texture_sets[material].values():
            for tile in expand_udim(path):
                key = os.path.normpath(tile).lower()
                if key not in seen and os.path.isfile(tile):
                    seen.add(key)
                    sources.append(tile)
    return sources


def generate_tx(sources):
    """Lance maketx sur chaque source. Retourne (generes, a_jour, echecs)."""
    maketx = find_maketx()
    if not maketx:
        cmds.warning("maketx introuvable. Verifier l'installation de MtoA "
                     "ou renseigner MAKETX_PATH en haut du script.")
        return 0, 0, len(sources)

    print("\n" + "-" * 70)
    print("GENERATION DES .TX")
    print("maketx : %s" % maketx)
    print("%d texture(s) source(s)" % len(sources))
    print("-" * 70)

    no_window = 0
    if os.name == "nt":
        no_window = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)

    ok = uptodate = failed = 0

    cmds.progressWindow(title="Generation des .tx", progress=0,
                        max=max(len(sources), 1), status="Preparation...",
                        isInterruptable=True)
    try:
        for index, source in enumerate(sources):
            if cmds.progressWindow(query=True, isCancelled=True):
                print(">>> Interrompu.")
                break

            name = os.path.basename(source)
            cmds.progressWindow(edit=True, progress=index,
                                status="maketx : " + name)

            target = os.path.splitext(source)[0] + ".tx"

            if os.path.exists(target) and \
                    os.path.getmtime(target) >= os.path.getmtime(source):
                uptodate += 1
                continue

            command = [maketx] + MAKETX_ARGS + ["-o", target, source]
            try:
                process = subprocess.Popen(
                    command, stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT, creationflags=no_window)
                output, _ = process.communicate()

                if process.returncode == 0 and os.path.exists(target):
                    ok += 1
                else:
                    failed += 1
                    detail = "code %s" % process.returncode
                    if output:
                        lines = output.decode("utf-8", "replace").strip().splitlines()
                        if lines:
                            detail = lines[-1]
                    print("  ! echec %s : %s" % (name, detail))
            except Exception as err:
                failed += 1
                print("  ! echec %s : %s" % (name, err))
    finally:
        cmds.progressWindow(endProgress=True)

    print("%d genere(s), %d deja a jour, %d echec(s)" % (ok, uptodate, failed))
    print("-" * 70)
    return ok, uptodate, failed


def enable_tx_substitution():
    """Active use_existing_tiled_textures dans les options Arnold."""
    try:
        import mtoa.core as mtoa_core
        mtoa_core.createOptions()
    except Exception:
        pass

    node = "defaultArnoldRenderOptions"
    if not cmds.objExists(node):
        cmds.warning("defaultArnoldRenderOptions absent. Activer a la main : "
                     "Render Settings > Arnold Renderer > System > "
                     "Use Existing .tx Textures.")
        return False

    attr = node + ".use_existing_tiled_textures"
    if cmds.objExists(attr):
        try:
            cmds.setAttr(attr, 1)
            print("Arnold : substitution automatique des .tx activee.")
            return True
        except Exception as err:
            cmds.warning("Activation impossible : %s" % err)
    else:
        cmds.warning("Attribut use_existing_tiled_textures absent de cette "
                     "version de MtoA. Activer a la main dans Render Settings.")
    return False


# =========================================================================
# HELPERS MAYA
# =========================================================================

def safe_connect(src, dst):
    try:
        cmds.connectAttr(src, dst, force=True)
        return True
    except Exception as err:
        print("    ! connexion refusee %s -> %s : %s" % (src, dst, err))
        return False


def node_base(material):
    if STRIP_PREFIX_IN_NODE_NAMES and material.startswith(STRIP_PREFIX_IN_NODE_NAMES):
        return material[len(STRIP_PREFIX_IN_NODE_NAMES):]
    return material


def normalize(name):
    """Nom comparable : sans namespace, sans suffixe de doublon Maya."""
    name = name.split(":")[-1]
    name = re.sub(r"[._]\d+$", "", name)
    stripped = re.sub(r"\d+$", "", name)
    if stripped:
        name = stripped
    return name.lower()


def material_matches(candidate, target):
    """Le materiau de la scene correspond-il a ce jeu de textures ?

    Maya nomme frequemment les materiaux importes par FBX sous la forme
    <Asset>_<Materiau>, par exemple :
        BldgLgCoalRefinery_A_KB3D_RFS_MetalRedA
    pour le jeu de textures KB3D_RFS_MetalRedA.

    On accepte donc l'egalite stricte ET le suffixe, a condition qu'il soit
    precede d'un separateur. Cette contrainte evite qu'une cible courte
    ('RedA') morde sur un nom plus long ('MetalRedA'), et le suffixe exact
    empeche de confondre 'ConcreteBase' avec 'ConcreteBaseB'.
    """
    cand = normalize(candidate)
    tgt = normalize(target)

    if not tgt:
        return False
    if cand == tgt:
        return True
    if cand.endswith(tgt) and len(cand) > len(tgt):
        return cand[-len(tgt) - 1] in "_.-:"
    return False


def connect_place2d(place2d, file_node):
    attrs = ["coverage", "translateFrame", "rotateFrame", "mirrorU", "mirrorV",
             "stagger", "wrapU", "wrapV", "repeatUV", "offset", "rotateUV",
             "noiseUV", "vertexUvOne", "vertexUvTwo", "vertexUvThree",
             "vertexCameraOne"]
    for attr in attrs:
        try:
            cmds.connectAttr("%s.%s" % (place2d, attr),
                             "%s.%s" % (file_node, attr), force=True)
        except Exception:
            pass
    try:
        cmds.connectAttr(place2d + ".outUV", file_node + ".uvCoord", force=True)
        cmds.connectAttr(place2d + ".outUvFilterSize",
                         file_node + ".uvFilterSize", force=True)
    except Exception:
        pass


def ensure_node(name, nodetype, kind="asUtility", **extra):
    """Retourne (noeud, cree_maintenant).

    - le noeud existe deja au bon type  -> il est REUTILISE
    - il existe au mauvais type         -> supprime puis recree
    - il n'existe pas                   -> cree
    Jamais de doublon numerote (_MAT1, _FILE1, _CC1...).
    """
    if cmds.objExists(name):
        if cmds.nodeType(name) == nodetype:
            return name, False
        print("    ~ %s etait un '%s' : recree en '%s'"
              % (name, cmds.nodeType(name), nodetype))
        delete_node(name)

    kwargs = {kind: True}
    kwargs.update(extra)
    node = cmds.shadingNode(nodetype, name=name, **kwargs)
    return node, True


_NODE_TYPES_CACHE = None


def node_type_available(nodetype):
    """L'installation MtoA courante connait-elle ce type de noeud ?"""
    global _NODE_TYPES_CACHE
    if _NODE_TYPES_CACHE is None:
        try:
            _NODE_TYPES_CACHE = set(cmds.allNodeTypes() or [])
        except Exception:
            _NODE_TYPES_CACHE = set()
    if not _NODE_TYPES_CACHE:
        return True
    return nodetype in _NODE_TYPES_CACHE


def clear_plug(plug):
    """Debranche ce qui alimente un attribut (et ses enfants R/G/B)."""
    broken = False
    for target in [plug] + [plug + c for c in ("R", "G", "B", "X", "Y", "Z")]:
        try:
            if not cmds.objExists(target):
                continue
            sources = cmds.listConnections(target, source=True,
                                           destination=False, plugs=True) or []
        except Exception:
            continue
        for src in sources:
            try:
                cmds.disconnectAttr(src, target)
                broken = True
            except Exception:
                pass
    return broken


def set_color_attr(node, attr, value):
    plug = "%s.%s" % (node, attr)
    try:
        cmds.setAttr(plug, value, value, value, type="double3")
    except Exception:
        try:
            cmds.setAttr(plug, value)
        except Exception:
            pass


def ensure_file_node(name, path, colorspace, udim):
    """Cree le file node + son place2dTexture, ou met a jour l'existant."""
    file_node, _new = ensure_node(name + "_FILE", "file", "asTexture",
                                  isColorManaged=True)
    place2d, _p_new = ensure_node(name + "_P2D", "place2dTexture", "asUtility")
    connect_place2d(place2d, file_node)

    try:
        current = cmds.getAttr(file_node + ".fileTextureName")
    except Exception:
        current = None
    if current != path:
        cmds.setAttr(file_node + ".fileTextureName", path, type="string")

    if udim:
        try:
            cmds.setAttr(file_node + ".uvTilingMode", 3)
        except Exception:
            pass

    if SET_FILTER_OFF:
        try:
            cmds.setAttr(file_node + ".filterType", 0)
        except Exception:
            pass

    try:
        cmds.setAttr(file_node + ".ignoreColorSpaceFileRules", True)
    except Exception:
        pass

    if colorspace:
        try:
            if cmds.getAttr(file_node + ".colorSpace") != colorspace:
                cmds.setAttr(file_node + ".colorSpace", colorspace,
                             type="string")
        except Exception:
            print("    ! colorspace '%s' refuse sur %s" % (colorspace, file_node))

    return file_node


# Conserve pour compatibilite avec d'anciens appels.
def create_file_node(name, path, colorspace, udim):
    return ensure_file_node(name, path, colorspace, udim)


def delete_network(material):
    """Supprime shader, SG et tout leur historique amont."""
    base = node_base(material)
    shader = base + SHADER_SUFFIX
    sg = base + SG_SUFFIX

    if cmds.objExists(shader):
        history = cmds.listHistory(shader) or []
        for node in set(history + [shader]):
            if cmds.objExists(node) and node not in ("lambert1", "initialShadingGroup"):
                try:
                    cmds.delete(node)
                except Exception:
                    pass

    if cmds.objExists(sg):
        try:
            cmds.delete(sg)
        except Exception:
            pass


def drop_stale(*names):
    """Supprime les noeuds devenus inutiles apres un changement de role.

    Appelee quand une map d'opacity passe de decoupe a coulure (ou
    l'inverse) : l'ancien file node, son place2d et l'ancien correcteur
    n'ont plus de raison d'exister. delete_node protege les noeuds
    referencees ou proteges, rien ne peut etre casse.
    """
    for name in names:
        for node in (name + "_FILE", name + "_P2D", name):
            if cmds.objExists(node):
                delete_node(node)


def apply_leak_defaults(node):
    """Pose LEAK_CC_DEFAULTS sur un _LeakCC tout juste cree."""
    for attr, value in LEAK_CC_DEFAULTS.items():
        plug = "%s.%s" % (node, attr)
        if not cmds.objExists(plug):
            continue
        try:
            cmds.setAttr(plug, value)
        except Exception:
            pass


def connect_leak_mask(mask_tex, leak_cc):
    """Branche le canal rouge de la map de coulures dans l'input mask.

    L'attribut s'appelle 'mask' sur aiColorCorrect ; les autres noms sont
    des filets de securite au cas ou la version de MtoA differe.
    """
    for attr in ("mask", "alphaMask", "maskInput"):
        plug = "%s.%s" % (leak_cc, attr)
        if cmds.objExists(plug):
            return safe_connect(mask_tex + ".outColorR", plug)
    print("    ! %s : pas d'attribut mask sur aiColorCorrect - "
          "brancher la coulure a la main" % leak_cc)
    return False


# =========================================================================
# VERRE / TRANSMISSION
# =========================================================================

def has_refraction(maps):
    return ("refraction" in maps) or ("refraction_inverted" in maps)


def is_no_transmission(material):
    """Materiau exclu de la transmission par choix d'optimisation (eau).

    Teste sur le nom seul et prioritaire sur tout : une map de refraction
    presente sera ignoree pour le slot transmission.
    """
    low = material.lower()
    return any(re.search(pattern, low)
               for pattern in NO_TRANSMISSION_PATTERNS)


def is_glass(material, maps):
    """Jeu de textures a traiter comme du verre ?

    Verre si le nom contient un token GLASS (n'importe ou : 'GlassDirty',
    'KB3D_window_A'...) OU s'il existe une map de refraction. Le 'ou' sert
    aux cas sans token dans le nom, typiquement les lights qui portent une
    refraction. L'eau est exclue quoi qu'il arrive.
    """
    if is_no_transmission(material):
        return False
    if has_refraction(maps):
        return True
    low = material.lower()
    return any(re.search(pattern, low) for pattern in GLASS_PATTERNS)


def plan_transmission(material, maps, glass):
    """Source prevue pour 'transmission', sans rien construire.

    'refraction' : map dediee -> aiRange -> transmission
    'roughness'  : fallback verre, roughness -> aiRange inverse -> transmission
    'constant'   : verre sans aucune map exploitable
    None         : pas de transmission (dont tous les materiaux 'eau')
    """
    if is_no_transmission(material):
        return None
    if has_refraction(maps) and REFRACTION_MODE != "off":
        return "refraction"
    if not glass:
        return None
    if TRANSMISSION_FROM_ROUGHNESS and "roughness" in maps:
        return "roughness"
    if GLASS_FALLBACK_TRANSMISSION is not None:
        return "constant"
    return None


def is_water(material):
    """Materiau d'eau, quelle que soit la casse.

    Le nom est mis en minuscules avant le test : 'water', 'Water', 'WATER',
    'WaterPuddle_A', 'UnderWater' ou 'KB3D_RFS_WATER' matchent tous.
    """
    low = material.lower()
    return any(re.search(pattern, low) for pattern in WATER_PATTERNS)


def is_leak(material, maps):
    """La map d'opacity est-elle une coulure plutot qu'une decoupe alpha ?

    Detection par le NOM - celui du materiau et celui du fichier - et non
    par analyse d'image : une coulure et une decoupe sont toutes deux tres
    sombres, seul le nommage est fiable. Explicable et reversible.
    """
    if not LEAK_AS_MASK:
        return False
    names = [material]
    path = maps.get("opacity")
    if path:
        names.append(os.path.basename(path))
    for name in names:
        low = name.lower()
        for pattern in LEAK_PATTERNS:
            if re.search(pattern, low):
                return True
    return False


def opacity_plan(material, maps):
    """Role prevu pour la map d'opacity : 'opacity', 'leak' ou None."""
    if "opacity" not in maps:
        return None
    if is_leak(material, maps):
        return "leak"
    return "opacity"


def is_transparent(material, maps):
    """Le shader construit aura-t-il de l'opacity ou de la transmission ?

    Decrit le resultat du build, pas seulement les fichiers presents :
    une eau dont la refraction est ignoree ne compte pas comme transparente,
    sauf si FLAG_NOTRANS_AS_TRANSPARENT est active.
    """
    if opacity_plan(material, maps) == "opacity":
        return True
    if is_no_transmission(material):
        return bool(FLAG_NOTRANS_AS_TRANSPARENT and has_refraction(maps))
    if has_refraction(maps) and REFRACTION_MODE != "off":
        return True
    return plan_transmission(material, maps,
                             is_glass(material, maps)) is not None


def flag_class(material, maps):
    """Classe de signalement : 'emissive', 'transparent', 'both', 'leak'
    ou None."""
    emissive = "emissive" in maps
    transparent = is_transparent(material, maps)
    if emissive and transparent:
        return "both"
    if emissive:
        return "emissive"
    if transparent:
        return "transparent"
    if opacity_plan(material, maps) == "leak":
        return "leak"
    return None


def flag_color(flag):
    """Couleur de fond de la ligne, None pour un materiau ordinaire."""
    return {
        "emissive": FLAG_COLOR_EMISSIVE,
        "transparent": FLAG_COLOR_TRANSPARENT,
        "both": FLAG_COLOR_BOTH,
        "leak": FLAG_COLOR_LEAK,
    }.get(flag)


def flag_mark(flag):
    """Equivalent texte de la couleur, pour la console qui ne colore pas."""
    return {"emissive": "[E]", "transparent": "[T]", "both": "[ET]",
            "leak": "[L]"}.get(flag, "")


def shader_already_built(material):
    return cmds.objExists(node_base(material) + SHADER_SUFFIX)


def status_tokens(material, maps):
    """Tokens affiches dans l'UI, le plan et le rapport."""
    tokens = []
    glass = is_glass(material, maps)
    if "emissive" in maps:
        tokens.append("EMIT")
    role = opacity_plan(material, maps)
    if role == "opacity":
        tokens.append("OPACITY")
    elif role == "leak":
        tokens.append("LEAK")
    if glass:
        tokens.append("GLASS")
    if is_no_transmission(material):
        tokens.append("NOTRANS")
    if is_water(material) and WATER_IOR is not None:
        tokens.append("IOR:%.2f" % WATER_IOR)
    if shader_already_built(material):
        tokens.append("BUILT")
    if "refraction_inverted" in maps:
        tokens.append("INV")
    source = plan_transmission(material, maps, glass)
    if source:
        tokens.append("TRANS:" + source)
    return tokens


# =========================================================================
# CONSTRUCTION / MISE A JOUR DU SHADER
# =========================================================================

def sample_texture_stats(file_node, grid=6):
    """Echantillonne une texture : (luminance moyenne, saturation moyenne).

    Permet de savoir si une map de refraction est un niveau de gris (poids
    de transmission) ou une teinte (couleur de transmission). Retourne None
    si la texture n'est pas lisible.
    """
    lums = []
    sats = []
    step = 1.0 / (grid + 1)
    for i in range(1, grid + 1):
        for j in range(1, grid + 1):
            try:
                rgb = cmds.colorAtPoint(file_node, o="RGB",
                                        u=i * step, v=j * step)
            except Exception:
                return None
            if not rgb or len(rgb) < 3:
                return None
            r, g, b = rgb[0], rgb[1], rgb[2]
            top, low = max(r, g, b), min(r, g, b)
            lums.append((r + g + b) / 3.0)
            sats.append(0.0 if top <= 1e-6 else (top - low) / top)
    if not lums:
        return None
    return sum(lums) / len(lums), sum(sats) / len(sats)


def set_transmission_constant(shader, value):
    """Poids de transmission fixe, apres avoir libere le plug."""
    if value is None:
        return None
    clear_plug(shader + ".transmission")
    try:
        cmds.setAttr(shader + ".transmission", value)
        return "constant"
    except Exception:
        return None


def connect_transmission_weight(shader, base, rough_tex):
    """Poids de transmission a partir de la roughness, faute de map dediee.

    roughness -> _TransRange (aiRange) -> transmission. L'aiRange est un
    noeud distinct du _RoughRange : ses bornes sont la pour etre retouchees
    a la main quand on retape un verre, sans effet sur specularRoughness.
    Par defaut la plage est inversee (lisse = transmissif).
    Retourne la source utilisee, ou None.
    """
    if TRANSMISSION_FROM_ROUGHNESS and rough_tex:
        rng, _new = ensure_node(base + "_TransRange", "aiRange")
        safe_connect(rough_tex + ".outColorR", rng + ".inputR")
        if _new:
            # bornes posees a la creation seulement : un reglage manuel
            # survit aux rebuilds suivants
            set_color_attr(rng, "outputMin", TRANS_RANGE_OUT_MIN)
            set_color_attr(rng, "outputMax", TRANS_RANGE_OUT_MAX)
        safe_connect(rng + ".outColorR", shader + ".transmission")
        return "roughness"

    return set_transmission_constant(shader, GLASS_FALLBACK_TRANSMISSION)


def build_shader(material, maps, cs_color, cs_raw, udim):
    """Construit le reseau, ou ajuste celui qui existe deja.

    Aucune duplication : chaque noeud est retrouve par son nom. Les slots
    qui n'ont plus de texture sont debranches, les autres mis a jour.
    Retourne (shader, sg, info).
    """
    base = node_base(material)
    glass = is_glass(material, maps)

    # role de la map d'opacity : decoupe alpha, coulure detournee en
    # masque de color correct, ou rien. Decide avant la basecolor parce
    # qu'une coulure modifie la chaine de la basecolor.
    opa_role = opacity_plan(material, maps)
    if opa_role == "leak" and "basecolor" not in maps:
        print("    ? %s : coulures detectees mais aucune basecolor - "
              "map d'opacity ignoree" % material)
        opa_role = None

    info = {"created": False, "glass": glass, "transmission": None,
            "refraction": None, "opacity": opa_role, "ior": None}

    shader, info["created"] = ensure_node(base + SHADER_SUFFIX,
                                          "aiStandardSurface", "asShader")

    sg = base + SG_SUFFIX
    if cmds.objExists(sg) and cmds.nodeType(sg) != "shadingEngine":
        delete_node(sg)
    if not cmds.objExists(sg):
        sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True,
                       name=base + SG_SUFFIX)
    safe_connect(shader + ".outColor", sg + ".surfaceShader")

    # --- basecolor (+ coulures) -----------------------------------------
    if "basecolor" in maps:
        tex = ensure_file_node(base + "_BaseColor", maps["basecolor"],
                               cs_color, udim)
        out = tex + ".outColor"

        if USE_COLOR_CORRECT:
            cc, _new = ensure_node(base + "_CC", "aiColorCorrect")
            safe_connect(out, cc + ".input")
            out = cc + ".outColor"

        if opa_role == "leak":
            # deuxieme correcteur, en aval du premier, masque par la map
            leak_cc, leak_new = ensure_node(base + LEAK_CC_SUFFIX,
                                            "aiColorCorrect")
            safe_connect(out, leak_cc + ".input")
            if leak_new:
                apply_leak_defaults(leak_cc)
            mask_tex = ensure_file_node(base + LEAK_MASK_SUFFIX,
                                        maps["opacity"], cs_raw, udim)
            connect_leak_mask(mask_tex, leak_cc)
            out = leak_cc + ".outColor"

        safe_connect(out, shader + ".baseColor")
    else:
        clear_plug(shader + ".baseColor")

    # --- map packee (ORM / ARM / AORM...) : roughness + metallic dans les canaux -----
    packed = {}
    if "packed" in maps:
        from jerem_toolbox.core import texmaps
        packed = texmaps.packed_layout(maps["packed"]) or {"G": "roughness", "B": "metalness"}
        ptex = ensure_file_node(base + "_ORM", maps["packed"], cs_raw, udim)
        for ch, kind in packed.items():
            if kind == "roughness" and "roughness" not in maps:
                safe_connect("%s.outColor%s" % (ptex, ch), shader + ".specularRoughness")
            elif kind == "metalness" and "metallic" not in maps:
                safe_connect("%s.outColor%s" % (ptex, ch), shader + ".metalness")

    # --- roughness ------------------------------------------------------
    rough_tex = None
    if "roughness" in maps:
        rough_tex = ensure_file_node(base + "_Roughness", maps["roughness"],
                                     cs_raw, udim)
        if USE_RANGE_ON_ROUGHNESS:
            rng, _new = ensure_node(base + "_RoughRange", "aiRange")
            safe_connect(rough_tex + ".outColorR", rng + ".inputR")
            safe_connect(rng + ".outColorR", shader + ".specularRoughness")
        else:
            safe_connect(rough_tex + ".outColorR",
                         shader + ".specularRoughness")
    elif "roughness" not in packed.values():
        clear_plug(shader + ".specularRoughness")

    # --- metallic -------------------------------------------------------
    if "metallic" in maps:
        tex = ensure_file_node(base + "_Metallic", maps["metallic"],
                               cs_raw, udim)
        if USE_RANGE_ON_METALLIC:
            rng, _new = ensure_node(base + "_MetalRange", "aiRange")
            safe_connect(tex + ".outColorR", rng + ".inputR")
            safe_connect(rng + ".outColorR", shader + ".metalness")
        else:
            safe_connect(tex + ".outColorR", shader + ".metalness")
    elif "metalness" not in packed.values():
        clear_plug(shader + ".metalness")

    # --- normal ---------------------------------------------------------
    if "normal" in maps:
        tex = ensure_file_node(base + "_Normal", maps["normal"], cs_raw, udim)
        nrm, _new = ensure_node(base + "_NormalMap", "aiNormalMap")
        safe_connect(tex + ".outColor", nrm + ".input")
        safe_connect(nrm + ".outValue", shader + ".normalCamera")
    else:
        clear_plug(shader + ".normalCamera")

    # --- opacity --------------------------------------------------------
    if opa_role == "opacity":
        tex = ensure_file_node(base + "_Opacity", maps["opacity"],
                               cs_raw, udim)
        safe_connect(tex + ".outColor", shader + ".opacity")
    else:
        if opa_role == "leak":
            print("    . %s : LEAK - opacity detournee en masque de %s"
                  % (material, base + LEAK_CC_SUFFIX))
        if clear_plug(shader + ".opacity"):
            try:
                cmds.setAttr(shader + ".opacity", 1, 1, 1, type="double3")
            except Exception:
                pass

    # --- emissive -------------------------------------------------------
    if "emissive" in maps:
        tex = ensure_file_node(base + "_Emissive", maps["emissive"],
                               cs_color, udim)
        safe_connect(tex + ".outColor", shader + ".emissionColor")
        try:
            cmds.setAttr(shader + ".emission", 1.0)
        except Exception:
            pass
    else:
        if clear_plug(shader + ".emissionColor"):
            try:
                cmds.setAttr(shader + ".emission", 0.0)
            except Exception:
                pass

    # --- transmission ---------------------------------------------------
    source = None
    ref_paths = {}
    if "refraction" in maps:
        ref_paths["normal"] = maps["refraction"]
    if "refraction_inverted" in maps:
        ref_paths["inverted"] = maps["refraction_inverted"]

    no_trans = is_no_transmission(material)
    if no_trans:
        # choix d'optimisation : pas de transmission sur l'eau, meme si une
        # map de refraction existe. Les autres slots restent branches.
        clear_plug(shader + ".transmissionColor")
        clear_plug(shader + ".transmission")
        try:
            cmds.setAttr(shader + ".transmission", 0.0)
        except Exception:
            pass
        if ref_paths:
            print("    . %s : NOTRANS (perfs) - map de refraction ignoree"
                  % material)

    elif ref_paths and REFRACTION_MODE != "off":
        # 1. noeud provisoire pour echantillonner la texture
        probe_path = ref_paths.get("normal") or ref_paths.get("inverted")
        tex = ensure_file_node(base + "_Refraction", probe_path, cs_raw, udim)

        ref_mode = REFRACTION_MODE
        stats = None
        if ref_mode == "auto":
            stats = sample_texture_stats(tex)
            if stats is None:
                ref_mode = "weight"
                print("    ? %s : refraction non echantillonnable, "
                      "traitee en poids" % material)
            else:
                ref_mode = ("color"
                            if stats[1] >= REFRACTION_COLOR_SATURATION
                            else "weight")
                print("    . %s : refraction lum=%.2f sat=%.2f -> %s"
                      % (material, stats[0], stats[1], ref_mode))

        # 2. version normale ou inversee, selon l'usage
        want_inv = (USE_INVERTED_FOR_COLOR if ref_mode == "color"
                    else USE_INVERTED_FOR_WEIGHT)
        key = "inverted" if (want_inv and "inverted" in ref_paths) else "normal"
        if key not in ref_paths:
            key = "inverted"
        chosen = ref_paths[key]

        # une map de teinte est une couleur : sRGB. un poids reste Raw.
        tex = ensure_file_node(base + "_Refraction", chosen,
                               cs_color if ref_mode == "color" else cs_raw,
                               udim)
        info["refraction"] = {"mode": ref_mode, "variant": key,
                              "stats": stats, "path": chosen}

        if ref_mode == "color":
            # teinte -> transmissionColor, poids gere separement
            clear_plug(shader + ".transmissionColor")
            safe_connect(tex + ".outColor", shader + ".transmissionColor")
            # la teinte porte l'info : le poids reste plein. Brancher la
            # roughness ici assombrirait un verre sans raison physique.
            weight = set_transmission_constant(shader,
                                               GLASS_COLOR_TRANSMISSION)
            source = "refraction-color"
            if weight:
                source += "+full"
        else:
            clear_plug(shader + ".transmissionColor")
            if USE_RANGE_ON_REFRACTION:
                rng, _new = ensure_node(base + "_RefractRange", "aiRange")
                safe_connect(tex + ".outColorR", rng + ".inputR")
                safe_connect(rng + ".outColorR", shader + ".transmission")
            else:
                safe_connect(tex + ".outColorR", shader + ".transmission")
            source = "refraction"
        if key == "inverted":
            source += "(inv)"

    elif glass:
        clear_plug(shader + ".transmissionColor")
        source = connect_transmission_weight(shader, base, rough_tex)

    else:
        clear_plug(shader + ".transmissionColor")
        if clear_plug(shader + ".transmission"):
            try:
                cmds.setAttr(shader + ".transmission", 0.0)
            except Exception:
                pass

    # --- IOR ------------------------------------------------------------
    # l'eau n'a pas de transmission ici, mais un IOR de 1.33 garde ses
    # reflexions speculaires justes (1.52 par defaut = du verre).
    ior = None
    if is_water(material) and WATER_IOR is not None:
        ior = WATER_IOR
    elif glass and GLASS_IOR is not None:
        ior = GLASS_IOR
    if ior is not None:
        plug = shader + ".specularIOR"
        if cmds.objExists(plug):
            if cmds.listConnections(plug, source=True, destination=False):
                print("    . %s : specularIOR pilote par une connexion, "
                      "IOR non pose" % material)
            else:
                try:
                    cmds.setAttr(plug, ior)
                    info["ior"] = ior
                except Exception as err:
                    print("    ! %s : IOR non pose (%s)" % (material, err))

    # --- noeuds devenus inutiles ----------------------------------------
    # bascule d'un role a l'autre lors d'un rebuild : on ne laisse pas
    # trainer le file node de l'ancien montage.
    if opa_role == "leak":
        drop_stale(base + "_Opacity")
    else:
        drop_stale(base + LEAK_MASK_SUFFIX, base + LEAK_CC_SUFFIX)

    info["transmission"] = source
    return shader, sg, info


# =========================================================================
# REASSIGNATION
# =========================================================================

def reassign(material, sg, non_opaque):
    """Deplace la geometrie des materiaux FBX correspondants vers sg.

    non_opaque : opacity ou transmission -> aiOpaque passe a off, sinon
    Arnold traite la surface comme opaque et les ombres sont fausses.
    """
    target = material
    new_shader_names = {normalize(node_base(material) + SHADER_SUFFIX)}
    moved = 0
    orphans = []

    for mat in cmds.ls(materials=True) or []:
        if mat in ("lambert1", "particleCloud1", "standardSurface1"):
            continue
        if normalize(mat) in new_shader_names:
            continue
        if not material_matches(mat, target):
            continue

        for old_sg in set(cmds.listConnections(mat, type="shadingEngine") or []):
            if old_sg == sg:
                continue
            members = cmds.sets(old_sg, q=True) or []
            if not members:
                continue
            try:
                cmds.sets(members, edit=True, forceElement=sg)
                moved += len(members)
            except Exception as err:
                print("    ! reassignation echouee sur %s : %s" % (old_sg, err))
                continue

            if non_opaque:
                for member in members:
                    shape = member.split(".")[0]
                    if cmds.objExists(shape + ".aiOpaque"):
                        try:
                            cmds.setAttr(shape + ".aiOpaque", 0)
                        except Exception:
                            pass

        orphans.append(mat)

    return moved, orphans


# =========================================================================
# RUN
# =========================================================================

def run(materials_to_build, texture_sets, cs_color, cs_raw,
        do_reassign, cleanup, do_tx, mode=None):
    """mode : 'update' (ajuste l'existant), 'replace' (recree), 'skip'."""
    mode = mode or DEFAULT_REBUILD_MODE

    built = []
    updated = []
    skipped = []
    flagged = {"emissive": [], "transparent": [], "both": [], "leak": []}
    unmatched = []
    orphans = []
    protected = set()
    total_moved = 0

    print("\n>>> Mode : %s" % {
        "update": "ajuster les shaders existants (non destructif)",
        "replace": "reconstruire a neuf (suppression prealable)",
        "skip": "ignorer les shaders deja construits",
    }.get(mode, mode))

    cmds.undoInfo(openChunk=True)
    try:
        count = len(materials_to_build)
        cmds.progressWindow(title="Arnold Texture Builder", progress=0,
                            max=max(count, 1), status="Preparation...",
                            isInterruptable=True)

        for index, material in enumerate(materials_to_build):
            if cmds.progressWindow(query=True, isCancelled=True):
                print("\n>>> Interrompu par l'utilisateur.")
                break

            cmds.progressWindow(edit=True, progress=index,
                                status="Construction : " + material)

            maps = texture_sets[material]
            existed = shader_already_built(material)

            if existed:
                if mode == "skip":
                    skipped.append(material)
                    print("  = %-34s deja construit, ignore" % material)
                    continue
                if mode == "replace":
                    delete_network(material)
                    existed = False

            shader, sg, info = build_shader(material, maps, cs_color, cs_raw,
                                            uses_udim(texture_sets, material))

            if existed and not info["created"]:
                updated.append(material)
                mark = "  ~"
            else:
                built.append(material)
                mark = "  +"

            protected.update([shader, sg])
            protected.update(cmds.listHistory(shader) or [])

            flag = flag_class(material, maps)
            if flag:
                flagged[flag].append(material)

            line = "%s %-4s %-34s [%s]" % (mark, flag_mark(flag), material,
                                           ", ".join(sorted(maps)))
            if info["glass"]:
                line += "  <GLASS"
                if info["transmission"]:
                    line += "/" + info["transmission"]
                line += ">"
            elif info["transmission"]:
                line += "  <TRANS:%s>" % info["transmission"]
            if info["opacity"] == "leak":
                line += "  <LEAK>"
            if info["ior"]:
                line += "  <IOR %.2f>" % info["ior"]

            if do_reassign:
                # une coulure detournee en masque ne troue rien :
                # le shader reste opaque, aiOpaque n'est pas touche.
                non_opaque = ((info["opacity"] == "opacity")
                              or bool(info["transmission"]))
                moved, old = reassign(material, sg, non_opaque)
                total_moved += moved
                orphans.extend(old)
                if moved:
                    line += "  -> %d objet(s)" % moved
                else:
                    line += "  -> aucune geometrie"
                    unmatched.append(material)

            print(line)

    finally:
        cmds.progressWindow(endProgress=True)
        cmds.undoInfo(closeChunk=True)

    cleanup_report = None
    if cleanup:
        cleanup_report = scene_cleanup(protected)

    tx_report = None
    if do_tx and (built or updated):
        sources = collect_source_textures(texture_sets, built + updated)
        tx_report = generate_tx(sources)
        enable_tx_substitution()

    print("\n" + "=" * 70)
    print("RAPPORT")
    print("=" * 70)
    print("Shaders construits   : %d" % len(built))
    print("Shaders ajustes      : %d" % len(updated))
    if skipped:
        print("Shaders ignores      : %d" % len(skipped))
    if do_reassign:
        print("Objets reassignes    : %d" % total_moved)
        print("Sans geometrie       : %d" % len(unmatched))
        for material in unmatched:
            print("   - %s" % material)
        if unmatched:
            print("   (asset non importe, ou nom de materiau different cote FBX)")
    if any(flagged.values()):
        print("-" * 70)
        print("MATERIAUX SPECIAUX  (a verifier au rendu)")
        groups = [
            ("both", "[ET] emissive + transparence"),
            ("emissive", "[E]  emissive"),
            ("transparent", "[T]  opacity / transmission"),
            ("leak", "[L]  coulures -> masque de color correct"),
        ]
        for key, label in groups:
            if flagged[key]:
                print("  %s : %d" % (label, len(flagged[key])))
                for material in flagged[key]:
                    print("        %s" % material)

    if cleanup_report:
        mats, sgs, utils, stranded = cleanup_report
        print("-" * 70)
        print("NETTOYAGE")
        print("  materiaux FBX supprimes   : %d" % mats)
        print("  shading groups vides      : %d" % sgs)
        print("  noeuds orphelins          : %d" % utils)
        if stranded:
            print("  ATTENTION - %d mesh(es) encore sur lambert1 :" % len(stranded))
            for shape in stranded[:15]:
                print("     ~ %s" % shape)
            if len(stranded) > 15:
                print("     ... et %d autre(s)" % (len(stranded) - 15))
            print("     -> ces objets n'ont trouve aucun jeu de textures")
        else:
            print("  Aucune geometrie sur lambert1 : scene propre.")
    if tx_report:
        print("TX generes           : %d" % tx_report[0])
        print("TX deja a jour       : %d" % tx_report[1])
        print("TX en echec          : %d" % tx_report[2])
    print("=" * 70 + "\n")


# =========================================================================
# NETTOYAGE DE SCENE
# =========================================================================

# Noeuds Maya par defaut : ne jamais supprimer.
PROTECTED_NODES = {
    "lambert1", "particleCloud1", "standardSurface1", "shaderGlow1",
    "initialShadingGroup", "initialParticleSE",
}

# Types utilitaires susceptibles de rester orphelins apres un import FBX.
UTILITY_TYPES = (
    "file", "place2dTexture", "place3dTexture", "bump2d", "projection",
    "layeredTexture", "remapValue", "remapColor", "gammaCorrect", "reverse",
    "multiplyDivide", "luminance", "blendColors", "samplerInfo",
    "aiNormalMap", "aiRange", "aiColorCorrect", "aiImage", "aiBump2d",
)


def real_outputs(node):
    """Connexions sortantes, hors listes globales defaultShaderList & co."""
    outs = cmds.listConnections(node, source=False, destination=True) or []
    return [o for o in outs if o != node and not o.startswith("default")]


def is_assigned(material):
    """Le materiau est-il relie a un shading group contenant de la geometrie ?"""
    for sg in set(cmds.listConnections(material, type="shadingEngine") or []):
        if cmds.sets(sg, q=True):
            return True
    return False


def delete_node(node):
    if not cmds.objExists(node) or node in PROTECTED_NODES:
        return False
    try:
        if cmds.referenceQuery(node, isNodeReferenced=True):
            return False
    except Exception:
        pass
    try:
        cmds.lockNode(node, lock=False)
    except Exception:
        pass
    try:
        cmds.delete(node)
        return True
    except Exception:
        return False


def scene_cleanup(protected):
    """Supprime shaders FBX, SG vides et noeuds orphelins.

    'protected' contient les shaders et SG construits pendant ce run : ils
    survivent meme si aucune geometrie ne leur est encore assignee.
    """
    removed_sg = removed_mat = removed_util = 0

    # --- 1. shading groups vides (laisses par le FBX apres reassignation)
    for sg in cmds.ls(type="shadingEngine") or []:
        if sg in PROTECTED_NODES or sg in protected:
            continue
        if cmds.sets(sg, q=True):
            continue
        if delete_node(sg):
            removed_sg += 1

    # --- 2. materiaux sans geometrie (phong / lambert / blinn du FBX)
    for mat in cmds.ls(materials=True) or []:
        if mat in PROTECTED_NODES or mat in protected:
            continue
        if is_assigned(mat):
            continue
        for node in set((cmds.listHistory(mat) or []) + [mat]):
            if node in protected:
                continue
            if delete_node(node):
                if node == mat:
                    removed_mat += 1
                else:
                    removed_util += 1

    # --- 3. noeuds utilitaires orphelins, en plusieurs passes :
    #        supprimer un file node libere son place2dTexture, etc.
    for _pass in range(4):
        found = False
        for node_type in UTILITY_TYPES:
            for node in cmds.ls(type=node_type) or []:
                if node in protected or node in PROTECTED_NODES:
                    continue
                if real_outputs(node):
                    continue
                if delete_node(node):
                    removed_util += 1
                    found = True
        if not found:
            break

    # --- 4. geometrie restee sur lambert1
    stranded = []
    default_members = cmds.sets("initialShadingGroup", q=True) or []
    for member in default_members:
        shape = member.split(".")[0]
        if cmds.objExists(shape) and cmds.nodeType(shape) == "mesh":
            stranded.append(shape)

    return removed_mat, removed_sg, removed_util, stranded


# =========================================================================
# TEST DE CORRESPONDANCE  (aucune modification de la scene)
# =========================================================================

def preview_matching(materials, texture_sets):
    """Liste ce que chaque jeu de textures va capturer, sans rien construire."""
    scene_materials = [m for m in (cmds.ls(materials=True) or [])
                       if m not in ("lambert1", "particleCloud1",
                                    "standardSurface1")
                       and not m.endswith(SHADER_SUFFIX)]

    print("\n" + "=" * 70)
    print("TEST DE CORRESPONDANCE  (rien n'est modifie)")
    print("=" * 70)
    print("%d materiau(x) dans la scene, %d jeu(x) de textures"
          % (len(scene_materials), len(materials)))
    print("[E] emissive   [T] opacity / transmission   [ET] les deux"
          "   [L] coulures")
    print("-" * 70)

    claimed = {}
    matched_total = 0
    empty = []

    for material in materials:
        hits = [m for m in scene_materials if material_matches(m, material)]

        objects = 0
        for mat in hits:
            claimed.setdefault(mat, []).append(material)
            for sg in set(cmds.listConnections(mat, type="shadingEngine") or []):
                objects += len(cmds.sets(sg, q=True) or [])

        if hits:
            matched_total += 1
            print("  + %-4s %-34s %d materiau(x), %d objet(s)"
                  % (flag_mark(flag_class(material, texture_sets[material])),
                     material, len(hits), objects))
            for mat in hits[:3]:
                print("        %s" % mat)
            if len(hits) > 3:
                print("        ... et %d autre(s)" % (len(hits) - 3))
        else:
            empty.append(material)

    print("-" * 70)
    print("Jeux de textures avec correspondance : %d / %d"
          % (matched_total, len(materials)))

    if empty:
        print("\nSANS CORRESPONDANCE (%d) :" % len(empty))
        for material in empty:
            print("   - %s" % material)
        print("   -> asset non importe, ou nomenclature differente")

    ambiguous = {m: t for m, t in claimed.items() if len(t) > 1}
    if ambiguous:
        print("\nAMBIGU (%d) - un materiau capte par plusieurs jeux :"
              % len(ambiguous))
        for mat, targets in list(ambiguous.items())[:10]:
            print("   ! %s" % mat)
            for target in targets:
                print("       <- %s" % target)
        print("   -> le dernier construit gagnerait l'assignation")

    orphan_materials = [m for m in scene_materials if m not in claimed]
    if orphan_materials:
        print("\nMATERIAUX DE SCENE NON CAPTES (%d) :" % len(orphan_materials))
        for mat in orphan_materials[:20]:
            print("   ~ %s" % mat)
        if len(orphan_materials) > 20:
            print("   ... et %d autre(s)" % (len(orphan_materials) - 20))
        print("   -> ces objets garderont leur shader actuel")

    print("=" * 70 + "\n")


# =========================================================================
# INTERFACE
# =========================================================================

# Version affichee dans le titre de la fenetre et dans la console : elle
# permet de verifier d'un coup d'oeil quel script tourne reellement.
VERSION = "1.4"

WINDOW = "KB3D_ARNOLD_BUILDER"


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


def launch_cmds():
    """Ancienne fenetre cmds (repli). La fenetre Toolbox est launch()."""
    sync_nomenclature()
    print("\n" + "=" * 70)
    print("Arnold Texture Builder - version %s" % VERSION)
    print("=" * 70)
    if not cmds.pluginInfo("mtoa", q=True, loaded=True):
        try:
            cmds.loadPlugin("mtoa")
        except RuntimeError:
            cmds.error("MtoA (Arnold) indisponible.")

    picked = cmds.fileDialog2(dialogStyle=2, fileMode=3,
                              caption="Dossier de textures")
    if not picked:
        return
    folder = picked[0]

    texture_sets, skipped = scan_textures(folder)
    if not texture_sets:
        cmds.warning("Aucun jeu de textures exploitable dans %s" % folder)
        return

    spaces = available_spaces()
    if not spaces:
        cmds.warning("Gestion des couleurs desactivee ou illisible. "
                     "Les colorspaces ne seront pas forces.")

    detected = {
        "sRGB": get_colorspace("srgb", spaces),
        "ACEScg": get_colorspace("acescg", spaces),
        "Rec709": get_colorspace("rec709", spaces),
        "Raw": get_colorspace("raw", spaces),
    }

    maketx = find_maketx()

    print("\n" + "=" * 70)
    print("ARNOLD TEXTURE BUILDER")
    print("=" * 70)
    print("Dossier : %s" % folder)
    print("Colorspaces detectes dans la config active :")
    for label, value in detected.items():
        print("   %-8s -> %s" % (label, value if value else "INTROUVABLE"))
    print("maketx  : %s" % (maketx if maketx else "INTROUVABLE"))
    print("%d materiau(x), %d fichier(s) ecarte(s)" % (len(texture_sets), len(skipped)))
    if skipped:
        print("-" * 70)
        for filename, reason in skipped[:40]:
            print("   ~ %-44s %s" % (filename, reason))
        if len(skipped) > 40:
            print("   ... et %d autre(s)" % (len(skipped) - 40))
    print("=" * 70 + "\n")

    if cmds.window(WINDOW, exists=True):
        cmds.deleteUI(WINDOW)

    cmds.window(WINDOW,
                title="Arnold Texture Builder - %s" % VERSION,
                widthHeight=(540, 700), sizeable=True)
    main_col = cmds.columnLayout(adjustableColumn=True, rowSpacing=6,
                                 columnOffset=("both", 10))

    cmds.text(label="", height=4)
    cmds.text(label="Colorspace des maps couleur (basecolor / emissive)",
              align="left")

    choices = [label for label in ("sRGB", "ACEScg", "Rec709", "Raw")
               if detected[label]]
    cs_menu = cmds.optionMenu()
    for label in choices:
        cmds.menuItem(label=label)
    # JPG KB3D : sRGB est le bon choix par defaut
    if "sRGB" in choices:
        cmds.optionMenu(cs_menu, edit=True, value="sRGB")

    reassign_cb = cmds.checkBox(
        label="Reassigner la geometrie FBX sur les nouveaux shaders",
        value=True)
    cleanup_cb = cmds.checkBox(
        label="Nettoyer la scene a la fin (phong FBX, SG vides, orphelins)",
        value=True)

    cmds.separator(height=8, style="in")

    tx_cb = cmds.checkBox(
        label="Generer les .tx (maketx) pour les textures utilisees",
        value=False, enable=bool(maketx))
    if maketx:
        cmds.text(align="left",
                  label="   Ecrits a cote des sources. Les file nodes restent")
        cmds.text(align="left",
                  label="   sur les JPG : le viewport ne lit pas le .tx.")
        cmds.text(align="left",
                  label="   Arnold substitue au rendu.")
    else:
        cmds.text(align="left",
                  label="   maketx introuvable - renseigner MAKETX_PATH.")

    cmds.separator(height=8, style="in")
    cmds.text(label="Materiaux detectes (rien de coche = tout)", align="left")
    cmds.text(align="left",
              label="   rouge = emissive     vert = opacity / transmission")
    cmds.text(align="left",
              label="   ambre = les deux (lights avec refraction)")
    cmds.text(align="left",
              label="   bleu = coulures (opacity detournee en masque)")
    cmds.text(align="left",
              label="   marqueurs : [E] emissive  [T] transparent"
                    "  [ET] les deux  [L] coulures")

    # textScrollList ne sait pas colorer ses lignes : une ligne = un
    # rowLayout avec sa checkBox et son texte au fond colore.
    cmds.scrollLayout(height=260, childResizable=True)
    cmds.columnLayout(adjustableColumn=True, rowSpacing=1)

    mat_checks = {}
    for material in sorted(texture_sets):
        maps = texture_sets[material]
        flag = flag_class(material, maps)
        tokens = status_tokens(material, maps)
        label = "%s   [%s]" % (material, ", ".join(sorted(maps)))

        cmds.rowLayout(numberOfColumns=2, adjustableColumn=2,
                       columnWidth2=(24, 460),
                       columnAlign2=("center", "left"),
                       columnAttach=[(1, "both", 0), (2, "both", 0)])
        mat_checks[material] = cmds.checkBox(label="", value=False)

        # le marqueur texte reste lisible meme si le fond colore est
        # refuse (theme sombre, Qt sans enableBackground, etc.)
        mark = flag_mark(flag)
        if mark:
            label = "%s %s" % (mark, label)

        color = flag_color(flag)
        row_text = cmds.text(label=" " + label, align="left", height=18,
                             annotation=" ".join(tokens) or material)
        if color:
            try:
                cmds.text(row_text, edit=True, enableBackground=True,
                          backgroundColor=color)
            except Exception:
                print("    ! fond colore refuse par cette version de Maya : "
                      "les marqueurs [E]/[T]/[ET]/[L] restent affiches")
        cmds.setParent("..")

    cmds.setParent(main_col)

    def resolve(*_args):
        """Materiaux coches, ou tous si aucun n'est coche."""
        picked = [material for material, box in mat_checks.items()
                  if cmds.checkBox(box, query=True, value=True)]
        return sorted(picked) if picked else sorted(texture_sets)

    def set_all(state):
        for box in mat_checks.values():
            cmds.checkBox(box, edit=True, value=state)

    cmds.rowLayout(numberOfColumns=2, adjustableColumn=1,
                   columnWidth2=(255, 255))
    cmds.button(label="Tout cocher", height=22,
                command=lambda *_a: set_all(True))
    cmds.button(label="Tout decocher", height=22,
                command=lambda *_a: set_all(False))
    cmds.setParent(main_col)

    def do_build(*_args):
        label = cmds.optionMenu(cs_menu, query=True, value=True)
        cs_color = detected.get(label)
        cs_raw = detected.get("Raw") or "Raw"

        if label in ("sRGB", "Rec709") and not cs_color:
            cmds.warning("Colorspace '%s' absent de la config OCIO." % label)

        targets = resolve()

        run(targets, texture_sets, cs_color, cs_raw,
            cmds.checkBox(reassign_cb, query=True, value=True),
            cmds.checkBox(cleanup_cb, query=True, value=True),
            cmds.checkBox(tx_cb, query=True, value=True))

    def do_preview(*_args):
        preview_matching(resolve(), texture_sets)

    cmds.separator(height=8, style="in")
    cmds.button(label="Tester la correspondance (ne modifie rien)",
                height=28, command=do_preview)
    cmds.text(label="", height=2)
    cmds.button(label="Construire", height=36, command=do_build)
    cmds.text(label="", height=6)

    cmds.showWindow(WINDOW)


# =========================================================================
# FENETRE QT (Toolbox v0.23) : meme moteur (scan_textures / preview_matching /
# run). L'ancienne fenetre reste : launch_cmds().
# =========================================================================
CS_LABELS = ("sRGB", "ACEScg", "Rec709", "Raw")
MODES_UI = (("update", u"Mettre à jour l'existant (non destructif)"),
            ("replace", u"Reconstruire à neuf"),
            ("skip", u"Ignorer les shaders déjà construits"))
FLAG_TEXT = {"emissive": u"émissif", "transparent": u"verre / opacité", "both": u"émissif + verre",
             "leak": u"coulures"}


def detect_spaces():
    spaces = available_spaces()
    return {lab: get_colorspace(lab.lower(), spaces) for lab in CS_LABELS}


def _hex(rgb):
    return "#%02x%02x%02x" % tuple(int(max(0.0, min(1.0, c)) * 255) for c in rgb)


class _Tee(object):
    """Copie les print du moteur dans le journal de la fenetre (la console garde tout)."""
    def __init__(self, out, sink):
        self.out, self.sink = out, sink

    def write(self, text):
        try:
            self.out.write(text)
        except Exception:
            pass
        self.sink(text)

    def flush(self):
        try:
            self.out.flush()
        except Exception:
            pass


def launch():
    """Point d'entree Toolbox : fenetre Qt au gabarit (v0.23)."""
    import sys as _sys
    from jerem_toolbox.core import prefs
    from jerem_toolbox.core.qt import QtCore, QtGui, QtWidgets
    from jerem_toolbox.ui import style
    from jerem_toolbox.ui.widgets import (ToolDialog, big_button, button, label, recent_button,
                                          remember_recent)

    sync_nomenclature()

    class Builder(ToolDialog):
        TOOL_ID = "texture_builder"
        DEFAULT_SIZE = (560, 820)

        def build(self, layout):
            self.sets = {}
            self.skipped = []
            self.setAcceptDrops(True)
            row = QtWidgets.QHBoxLayout()
            self.folder = QtWidgets.QLineEdit(prefs.get("texture_builder_dir", "") or "")
            self.folder.setPlaceholderText(u"Dossier de textures (ou glisse-le ici)")
            self.folder.returnPressed.connect(self._scan)
            row.addWidget(self.folder, 1)
            row.addWidget(recent_button(self.folder, "texture_builder", self._scan))
            row.addWidget(button(u"Parcourir…", self._browse, kind="flat"))
            layout.addLayout(row)
            self.info = label(u"", "faint")
            layout.addWidget(self.info)

            head = QtWidgets.QHBoxLayout()
            self.count = label(u"Matériaux détectés", "h2", wrap=False)
            head.addWidget(self.count, 1)
            self.filter = QtWidgets.QLineEdit()
            self.filter.setPlaceholderText(u"Filtrer…")
            self.filter.setFixedWidth(150)
            self.filter.textChanged.connect(self._apply_filter)
            head.addWidget(self.filter)
            layout.addLayout(head)
            self.list = QtWidgets.QTreeWidget()
            self.list.setHeaderLabels([u"Matériau", u"Maps", u"État"])
            self.list.setRootIsDecorated(False)
            self.list.setAlternatingRowColors(True)
            self.list.setUniformRowHeights(True)
            self.list.header().setStretchLastSection(True)
            self.list.setColumnWidth(0, 200)
            self.list.setColumnWidth(1, 180)
            self.list.itemChanged.connect(lambda *_: self._paint_count())
            self.list.setMinimumHeight(150)
            layout.addWidget(self.list, 3)
            leg = QtWidgets.QHBoxLayout()
            leg.setSpacing(10)
            for flag in ("emissive", "transparent", "both", "leak"):
                leg.addWidget(label(u"<span style='color:%s'>●</span> %s"
                                    % (_hex(flag_color(flag)), FLAG_TEXT[flag]), "faint", wrap=False))
            leg.addStretch(1)
            sel = QtWidgets.QHBoxLayout()
            sel.addLayout(leg, 1)
            sel.addWidget(button(u"Tout", lambda: self._check_all(True), kind="flat"))
            sel.addWidget(button(u"Aucun", lambda: self._check_all(False), kind="flat"))
            layout.addLayout(sel)

            form = QtWidgets.QFormLayout()
            form.setHorizontalSpacing(10)
            self.detected = detect_spaces()
            self.cs = QtWidgets.QComboBox()
            self.cs.setMinimumHeight(30)
            self.cs.addItems([lab for lab in CS_LABELS if self.detected.get(lab)] or list(CS_LABELS))
            i = self.cs.findText(prefs.get("texture_builder_cs", "sRGB") or "sRGB")
            self.cs.setCurrentIndex(max(i, 0))
            self.cs.currentTextChanged.connect(lambda t: prefs.set("texture_builder_cs", t))
            self.cs.setToolTip(u"Colorspace des maps couleur (basecolor / emissive). Le reste est en Raw.")
            form.addRow(u"Maps couleur", self.cs)
            self.mode = QtWidgets.QComboBox()
            self.mode.setMinimumHeight(30)
            for key, text in MODES_UI:
                self.mode.addItem(text, key)
            keys = [k for k, _t in MODES_UI]
            cur = prefs.get("texture_builder_mode", DEFAULT_REBUILD_MODE)
            self.mode.setCurrentIndex(keys.index(cur) if cur in keys else 0)
            self.mode.currentIndexChanged.connect(lambda i: prefs.set("texture_builder_mode", keys[i]))
            form.addRow(u"Si le shader existe", self.mode)
            layout.addLayout(form)
            self.reassign = self._opt(u"Réassigner la géométrie FBX sur les nouveaux shaders", "reassign", True)
            self.cleanup = self._opt(u"Nettoyer la scène à la fin (phong FBX, SG vides, orphelins)", "cleanup", True)
            self.maketx = find_maketx()
            self.tx = self._opt(u"Générer les .tx (maketx) à côté des sources", "tx", False)
            self.tx.setEnabled(bool(self.maketx))
            self.tx.setToolTip(u"Les file nodes restent sur les sources : Arnold substitue le .tx au rendu."
                               if self.maketx else u"maketx introuvable (MtoA chargé ?).")
            for cb in (self.reassign, self.cleanup, self.tx):
                layout.addWidget(cb)

            layout.addWidget(button(u"Tester la correspondance (ne modifie rien)", self._preview,
                                    tip=u"Quel matériau de la scène chaque jeu de textures va capter."))
            layout.addWidget(big_button(u"CONSTRUIRE LES SHADERS", self._build,
                                        tip=u"Cochés seulement, ou tous si rien n'est coché. Un clic = un Ctrl+Z."))
            self.log = QtWidgets.QPlainTextEdit()
            self.log.setReadOnly(True)
            self.log.setLineWrapMode(QtWidgets.QPlainTextEdit.NoWrap)
            f = QtGui.QFont("Consolas")
            f.setStyleHint(QtGui.QFont.Monospace)
            self.log.setFont(f)
            self.log.setPlaceholderText(u"Le compte rendu du test et de la construction s'affiche ici.")
            self.log.setMinimumHeight(70)
            layout.addWidget(self.log, 1)
            self.add_more(u"Ancienne fenêtre (cmds)", launch_cmds, separator=True)
            self._paint_info()
            if self.folder.text() and os.path.isdir(self.folder.text()):
                QtCore.QTimer.singleShot(0, self._scan)

        # ---------------------------------------------------------------- outils
        def _opt(self, text, key, default):
            cb = QtWidgets.QCheckBox(text)
            cb.setChecked(bool(prefs.get("texture_builder_" + key, default)))
            cb.toggled.connect(lambda on: prefs.set("texture_builder_" + key, bool(on)))
            return cb

        def _paint_info(self):
            cs = u" · ".join(u"%s %s" % (lab, u"✓" if self.detected.get(lab) else u"✗") for lab in CS_LABELS)
            tx = u"maketx ✓" if self.maketx else u"maketx introuvable"
            extra = u" · %d fichier(s) écarté(s)" % len(self.skipped) if self.skipped else u""
            self.info.setText(u"OCIO : %s · %s%s" % (cs, tx, extra))

        def _browse(self):
            d = QtWidgets.QFileDialog.getExistingDirectory(self, u"Dossier de textures", self.folder.text())
            if d:
                self.folder.setText(d)
                self._scan()

        def dragEnterEvent(self, e):
            if e.mimeData().hasUrls():
                e.acceptProposedAction()

        def dropEvent(self, e):
            for u in e.mimeData().urls():
                p = u.toLocalFile()
                if p:
                    self.folder.setText(p if os.path.isdir(p) else os.path.dirname(p))
                    self._scan()
                    return

        def _scan(self):
            folder = self.folder.text().strip()
            if not os.path.isdir(folder):
                self.status(u"Dossier introuvable : %s" % folder, "warn")
                return
            prefs.set("texture_builder_dir", folder)
            remember_recent("texture_builder", folder)
            self.sets, self.skipped = scan_textures(folder)
            self.list.blockSignals(True)
            self.list.clear()
            for mat in sorted(self.sets):
                maps = self.sets[mat]
                flag = flag_class(mat, maps)
                try:
                    tokens = status_tokens(mat, maps)
                except Exception:
                    tokens = []
                it = QtWidgets.QTreeWidgetItem([mat, u", ".join(sorted(maps)), u" ".join(tokens)])
                it.setFlags(it.flags() | QtCore.Qt.ItemIsUserCheckable)
                it.setCheckState(0, QtCore.Qt.Unchecked)
                it.setData(0, QtCore.Qt.UserRole, mat)
                it.setToolTip(1, u"\n".join(u"%s : %s" % (k, os.path.basename(v) if isinstance(v, str) else v)
                                            for k, v in sorted(maps.items())))
                if flag:
                    col = QtGui.QColor(_hex(flag_color(flag)))
                    it.setForeground(2, QtGui.QBrush(col.lighter(170)))
                    it.setIcon(0, self._dot(col))
                    it.setToolTip(0, FLAG_TEXT.get(flag, u""))
                self.list.addTopLevelItem(it)
            self.list.blockSignals(False)
            self._apply_filter(self.filter.text())
            self._paint_info()
            self._paint_count()
            if self.sets:
                self.status(u"%d jeu(x) de textures trouvé(s)." % len(self.sets), "ok")
            else:
                self.status(u"Aucun jeu de textures exploitable dans ce dossier.", "warn")

        def _dot(self, col):
            pm = QtGui.QPixmap(12, 12)
            pm.fill(QtCore.Qt.transparent)
            p = QtGui.QPainter(pm)
            p.setRenderHint(QtGui.QPainter.Antialiasing)
            p.setBrush(col)
            p.setPen(QtCore.Qt.NoPen)
            p.drawEllipse(1, 1, 10, 10)
            p.end()
            return QtGui.QIcon(pm)

        def _items(self):
            return [self.list.topLevelItem(i) for i in range(self.list.topLevelItemCount())]

        def _apply_filter(self, text):
            t = (text or u"").lower()
            for it in self._items():
                it.setHidden(bool(t) and t not in it.text(0).lower() and t not in it.text(2).lower())

        def _check_all(self, on):
            st = QtCore.Qt.Checked if on else QtCore.Qt.Unchecked
            self.list.blockSignals(True)
            for it in self._items():
                if not it.isHidden():
                    it.setCheckState(0, st)
            self.list.blockSignals(False)
            self._paint_count()

        def _targets(self):
            picked = [it.data(0, QtCore.Qt.UserRole) for it in self._items()
                      if it.checkState(0) == QtCore.Qt.Checked]
            return sorted(picked) if picked else sorted(self.sets)

        def _paint_count(self):
            n = len(self.sets)
            c = sum(1 for it in self._items() if it.checkState(0) == QtCore.Qt.Checked)
            self.count.setText(u"Matériaux détectés : %d%s" % (n, u" · %d coché(s)" % c if c else u" · tous"))

        def _capture(self, fn, *a):
            self.log.clear()
            old = _sys.stdout
            _sys.stdout = _Tee(old, lambda t: (self.log.moveCursor(QtGui.QTextCursor.End),
                                               self.log.insertPlainText(t)))
            try:
                return fn(*a)
            finally:
                _sys.stdout = old

        def _preview(self):
            if not self.sets:
                self.status(u"Choisis d'abord un dossier de textures.", "warn")
                return
            try:
                self._capture(preview_matching, self._targets(), self.sets)
                self.status(u"Test terminé : rien n'a été modifié.", "ok")
            except Exception as e:
                self.status(u"Erreur : %s" % e, "error")

        def _build(self):
            if not self.sets:
                self.status(u"Choisis d'abord un dossier de textures.", "warn")
                return
            lab = self.cs.currentText()
            cs_color = self.detected.get(lab)
            cs_raw = self.detected.get("Raw") or "Raw"
            if lab in ("sRGB", "Rec709") and not cs_color:
                self.status(u"Colorspace '%s' absent de la config OCIO." % lab, "warn")
            try:
                if not cmds.pluginInfo("mtoa", q=True, loaded=True):
                    cmds.loadPlugin("mtoa")
            except Exception:
                self.status(u"MtoA (Arnold) indisponible.", "error")
                return
            targets = self._targets()
            try:
                self._capture(run, targets, self.sets, cs_color, cs_raw, self.reassign.isChecked(),
                              self.cleanup.isChecked(), self.tx.isChecked() and bool(self.maketx),
                              self.mode.currentData())
                self.status(u"%d shader(s) traité(s). Ctrl+Z pour annuler." % len(targets), "ok")
                self._scan_keep()
            except Exception as e:
                self.status(u"Erreur : %s (détail dans le journal)" % e, "error")

        def _scan_keep(self):
            """Relit les états (BUILT...) sans perdre les coches."""
            on = set(m for m in self._targets()) if any(
                it.checkState(0) == QtCore.Qt.Checked for it in self._items()) else set()
            log = self.log.toPlainText()
            self._scan()
            self.list.blockSignals(True)
            for it in self._items():
                if it.data(0, QtCore.Qt.UserRole) in on:
                    it.setCheckState(0, QtCore.Qt.Checked)
            self.list.blockSignals(False)
            self._paint_count()
            self.log.setPlainText(log)

    return Builder.launch()
