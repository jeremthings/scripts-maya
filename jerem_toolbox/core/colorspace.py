"""
Colorspaces : retrouver le BON nom dans la config OCIO active.

Le nom exact change selon la config (Maya 2022 par defaut, ACES 1.2, studio) :
    sRGB texture : "sRGB" / "Utility - sRGB - Texture" / "sRGB - Texture"
    Raw          : "Raw" / "Utility - Raw"
    ACEScg       : "ACEScg" / "ACES - ACEScg"
On demande donc un ROLE ("srgb", "raw", "acescg", "rec709", "linear") et
ce module renvoie le nom reel, ou "" s'il n'existe pas dans la config.

Regle artiste :
    maps COULEUR (basecolor, diffuse, emissive...) -> sRGB (ou ACEScg si
                                                      la texture est deja en ACEScg)
    maps DONNEES (roughness, metal, normal, height, opacity, mask...) -> Raw
"""
import re

import maya.cmds as cmds

ROLES = ("srgb", "raw", "acescg", "rec709", "linear")

PREFERRED = {
    "srgb": ["sRGB", "Utility - sRGB - Texture", "sRGB - Texture",
             "Input - Generic - sRGB - Texture"],
    "raw": ["Raw", "Utility - Raw", "Non-Color"],
    "acescg": ["ACEScg", "ACES - ACEScg"],
    "rec709": ["Utility - Rec.709 - Display", "Rec.709 - Display", "gamma 2.2 Rec 709"],
    "linear": ["scene-linear Rec 709/sRGB", "Utility - Linear - sRGB",
               "Linear Rec.709 (sRGB)", "scene-linear Rec.709-sRGB"],
}

# Maps "donnees" : jamais de courbe sRGB dessus.
DATA_WORDS = ("rough", "roughness", "gloss", "glossiness", "metal", "metallic",
              "metalness", "normal", "nrm", "nor", "bump", "height", "disp",
              "displacement", "opacity", "alpha", "mask", "ao", "occlusion",
              "cavity", "curvature", "spec", "specular", "transmission",
              "refraction", "weight", "id", "matid", "raw")
COLOR_WORDS = ("basecolor", "base_color", "albedo", "diffuse", "diff", "color",
               "col", "emissive", "emission", "emit", "subsurface", "sss",
               "coat_color", "sheen")


def available_spaces():
    try:
        return cmds.colorManagementPrefs(query=True, inputSpaceNames=True) or []
    except RuntimeError:
        return []


def color_role():
    """Rôle des maps couleur choisi dans Paramètres > Shaders & textures (srgb / acescg)."""
    try:
        from jerem_toolbox.core import settings
        return settings.get("color_maps_role") or "srgb"
    except Exception:
        return "srgb"


def find(role, spaces=None):
    """Nom reel du colorspace pour ce role, "" si absent."""
    spaces = available_spaces() if spaces is None else spaces
    if not spaces:
        return ""
    lower = {s.lower(): s for s in spaces}
    for want in PREFERRED.get(role, []):
        if want.lower() in lower:
            return lower[want.lower()]
    low_list = [(s, s.lower()) for s in spaces]
    if role == "srgb":
        for need_texture in (True, False):
            hits = [s for s, l in low_list if "srgb" in l and "linear" not in l
                    and "display" not in l and (not need_texture or "texture" in l)]
            if hits:
                return sorted(hits, key=len)[0]
    elif role == "raw":
        hits = [s for s, l in low_list if re.search(r"(^|[^a-z])raw([^a-z]|$)", l)]
        if hits:
            return sorted(hits, key=len)[0]
    elif role == "acescg":
        hits = [s for s, l in low_list if "acescg" in l]
        if hits:
            return sorted(hits, key=len)[0]
    elif role == "rec709":
        hits = [s for s, l in low_list if "709" in l and "linear" not in l]
        if hits:
            return sorted(hits, key=len)[0]
    elif role == "linear":
        hits = [s for s, l in low_list if "linear" in l and ("709" in l or "srgb" in l)]
        if hits:
            return sorted(hits, key=len)[0]
    return ""


# Table de suffixes EDITABLE (Texture Manager > Suffixes...) : token -> role.
# Les tokens d'une lettre ne comptent qu'en DERNIERE position (T_Rock_D, Wall_N).
DEFAULT_SUFFIXES = [
    ("d", "color"), ("bc", "color"), ("c", "color"), ("e", "color"), ("emi", "color"),
    ("n", "data"), ("nrm", "data"), ("r", "data"), ("rgh", "data"), ("m", "data"),
    ("mtl", "data"), ("ao", "data"), ("h", "data"), ("o", "data"), ("orm", "data"),
    ("arm", "data"), ("mra", "data"), ("rma", "data"), ("s", "data"), ("g", "data"),
]
SUFFIX_PREF = "texture_suffixes"


def user_suffixes():
    """Table active : celle de l'artiste (preferences) sinon la table par defaut."""
    try:
        from jerem_toolbox.core import prefs
        table = prefs.get(SUFFIX_PREF, None)
        if table:
            return [(str(t).lower(), r) for t, r in table if t and r in ("color", "data")]
    except Exception:
        pass
    return list(DEFAULT_SUFFIXES)


def guess_role(filename, suffixes=None):
    """'color' ou 'data' d'apres les mots du nom de fichier ('' si inconnu).

    On lit les tokens de DROITE a gauche : 'MetalBridge_BaseColor' -> color,
    'Wood_Roughness_raw.1001' -> data. La table de suffixes de l'artiste passe
    en premier (T_Rock_D -> color, T_Rock_N -> data).
    """
    base = re.sub(r"\.[^.]+$", "", filename.split("/")[-1].split("\\")[-1])
    tokens = [t for t in re.split(r"[._\-\s]+", base.lower()) if t]
    joined = "_".join(tokens)
    table = dict(suffixes if suffixes is not None else user_suffixes())
    clean = [t for t in tokens if not (t.isdigit() or re.match(r"^\d+k$", t))]
    if clean and len(clean) > 1:
        last = clean[-1]
        if last in table and (len(last) > 1 or len(clean) > 1):
            return table[last]
    for tok in reversed(tokens):
        if tok.isdigit() or re.match(r"^\d+k$", tok):
            continue
        if len(tok) > 1 and tok in table:
            return table[tok]
        if tok in DATA_WORDS:
            return "data"
        if tok in COLOR_WORDS:
            return "color"
    for word in ("base_color", "basecolor", "albedo", "diffuse"):
        if word in joined:
            return "color"
    for word in ("roughness", "metal", "normal", "height", "opacity", "mask"):
        if word in joined:
            return "data"
    return ""


def is_raw(name):
    low = (name or "").lower()
    return low in ("raw", "utility - raw", "non-color") or bool(
        re.search(r"(^|[^a-z])raw([^a-z]|$)", low))


def settings_summary():
    """Texte court pour l'UI : etat du color management."""
    def q(**kw):
        try:
            return cmds.colorManagementPrefs(query=True, **kw)
        except RuntimeError:
            return None
    if not q(cmEnabled=True):
        return "Color management DESACTIVE"
    render = q(renderingSpaceName=True) or "?"
    cfg = "config OCIO custom" if q(configFileEnabled=True) else "config Maya par defaut"
    return "Rendu : {}  |  {}".format(render, cfg)
