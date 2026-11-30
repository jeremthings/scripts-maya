"""
Regles de noms partagees (pas d'import Maya : testable hors Maya).

Conventions de la toolbox (voir docs/CONVENTIONS.md) :
    <Asset>_<Variante>_<Type>      ex : Barrel_A_grp, Barrel_A_mesh
    shaders : <Materiau>_MAT  +  <Materiau>_SG
    jamais de chiffre colle ajoute par Maya (Barrel1, pasted__Barrel)
"""
import re

FBXASC_RE = re.compile(r"FBXASC(\d{3})", re.IGNORECASE)
PASTED_RE = re.compile(r"^(pasted__)+")
TRAIL_DIGITS_RE = re.compile(r"(?<=[A-Za-z])\d+$")
SEP_RE = re.compile(r"[^A-Za-z0-9_]+")
MULTI_UNDERSCORE_RE = re.compile(r"_+")


def decode_fbxasc(name):
    """'Wall_07FBXASC04508' -> 'Wall_07-08'  (le FBX encode les caracteres interdits)."""
    return FBXASC_RE.sub(lambda m: chr(int(m.group(1))), name)


def strip_namespace(name):
    return name.split("|")[-1].split(":")[-1]


def strip_pasted(name):
    return PASTED_RE.sub("", name)


def strip_trailing_digits(name, keep_padded=True):
    """'Barrel12' -> 'Barrel'. Avec keep_padded, 'Barrel_01' et 'A01' sont gardes."""
    m = TRAIL_DIGITS_RE.search(name)
    if not m:
        return name
    if keep_padded and m.group(0).startswith("0"):
        return name
    return name[:m.start()]


def legalize(name):
    """Caracteres legaux Maya, underscores simples, ne commence pas par un chiffre."""
    name = SEP_RE.sub("_", name)
    name = MULTI_UNDERSCORE_RE.sub("_", name).strip("_")
    if not name:
        return "unnamed"
    if name[0].isdigit():
        name = "_" + name
    return name


def clean_import_name(name, strip_digits=False):
    """Nettoyage complet d'un nom importe (FBX / copier-coller)."""
    name = strip_namespace(name)
    name = strip_pasted(name)
    name = decode_fbxasc(name)
    name = legalize(name)
    if strip_digits:
        name = strip_trailing_digits(name)
    return name


def add_affix(name, prefix="", suffix=""):
    if prefix and not name.startswith(prefix):
        name = prefix + name
    if suffix and not name.endswith(suffix):
        name = name + suffix
    return name


def remove_affix(name, prefix="", suffix=""):
    if prefix and name.startswith(prefix):
        name = name[len(prefix):]
    if suffix and name.endswith(suffix):
        name = name[:-len(suffix)]
    return name


def numbered(base, index, padding=2, sep="_"):
    """numbered('Rock', 3) -> 'Rock_03'."""
    return "{}{}{:0{}d}".format(base, sep, index, padding)
