# -*- coding: utf-8 -*-
"""
Nomenclature : LA règle de noms de la toolbox, une seule source de vérité.

Tous les outils la lisent :
    - ceux qui CRÉENT (Texture Builder, Ingest, Smart Assign, Material Unifier, Shader Library,
      StandIn Tools, Grouper...) nomment avec tes suffixes ;
    - ceux qui RENOMMENT (Renamer « 5. Convention ») appliquent tes suffixes ;
    - ceux qui CONTRÔLENT (Scene Doctor, Model Check) signalent ce qui ne la respecte pas.

Défauts = les habitudes de Jérémie : _grp, _mesh, _lgt, _cam, _loc, _crv, _SH (shader),
_SG (shading group). Modifiable (Renamer > Nomenclature...), gardée dans tes préférences,
exportable en JSON pour un studio / un projet.

RÈGLES MINIMALES (toutes activables / désactivables) :
    1. suffixe     chaque élément finit par le suffixe de son type (Rock_mesh, Rock_SH)
    2. variante    une variante reconnue est remplacée par TON suffixe (_MAT -> _SH, _GEO -> _mesh)
    3. unique      un seul suffixe de type (pas de Rock_mesh_mesh, ni Rock_grp_mesh)
    4. numéros     numérotation sur N chiffres AVANT le suffixe (Rock1, Rock_mesh1 -> Rock_01_mesh)
    5. défaut      pas de nom par défaut de Maya (pCube1, group3, lambert2, aiStandardSurface1)
    6. caractères  lettres, chiffres, _ ; commence par une lettre ; pas de __ ni d'espace
    7. SG = shader le shading group porte le nom de son shader (Rock_SH -> Rock_SG)
    8. shape       la shape s'appelle <transform>Shape (Scene Doctor)
    9. casse       optionnelle : PascalCase pour la base (Rock_Wall_01_mesh)
"""
from __future__ import print_function

import copy
import re

FORMAT = "jerem_toolbox_nomenclature"
PREF = "nomenclature"

KINDS = [  # (type, libellé)
    ("group", u"Groupe"), ("mesh", u"Mesh"), ("light", u"Light"), ("camera", u"Caméra"),
    ("locator", u"Locator"), ("curve", u"Courbe"), ("joint", u"Joint"), ("standin", u"StandIn"),
    ("material", u"Shader"), ("shading_group", u"Shading group"), ("file", u"Texture (file)"),
    ("place2d", u"place2dTexture"),
]
KIND_LABEL = dict(KINDS)

DEFAULT = {
    "format": FORMAT,
    "suffixes": {"group": "_grp", "mesh": "_mesh", "light": "_lgt", "camera": "_cam",
                 "locator": "_loc", "curve": "_crv", "joint": "_jnt", "standin": "_SI",
                 "material": "_SH", "shading_group": "_SG", "file": "", "place2d": ""},
    "aliases": {"group": ["_GRP", "_Grp", "_group", "_GROUP", "_grp_"],
                "mesh": ["_geo", "_GEO", "_Geo", "_msh", "_MSH", "_Mesh", "_MESH", "_geom", "_GEOM"],
                "light": ["_LGT", "_Lgt", "_light", "_LIGHT", "_lt"],
                "camera": ["_CAM", "_Cam", "_camera"],
                "locator": ["_LOC", "_Loc", "_locator"],
                "curve": ["_CRV", "_Crv", "_curve", "_crve"],
                "joint": ["_JNT", "_Jnt", "_joint", "_bn"],
                "standin": ["_ass", "_ASS", "_standin", "_STANDIN"],
                "material": ["_MAT", "_mat", "_Mat", "_mtl", "_MTL", "_shader", "_SHD", "_sh", "_Shd"],
                "shading_group": ["SG", "_sg", "_Sg", "_SGN", "_shadingGroup"],
                "file": ["_file", "_FILE", "_tex", "_TEX"],
                "place2d": ["_p2d", "_P2D", "_place2d"]},
    "padding": 2,
    "rules": {"suffix": True, "alias": True, "single": True, "numbering": True, "default_name": True,
              "chars": True, "sg_matches": True, "pascal": False},
}
RULE_LABELS = [
    ("suffix", u"Suffixe de type obligatoire"),
    ("alias", u"Variantes (_MAT, _GEO...) remplacées par mon suffixe"),
    ("single", u"Un seul suffixe de type (pas de _mesh_mesh)"),
    ("numbering", u"Numéros sur N chiffres, avant le suffixe (Rock_01_mesh)"),
    ("default_name", u"Pas de nom par défaut de Maya (pCube1, group3, lambert2)"),
    ("chars", u"Lettres, chiffres et _ seulement, commence par une lettre"),
    ("sg_matches", u"Shading group = nom de son shader (Rock_SH -> Rock_SG)"),
    ("pascal", u"Base en PascalCase (Rock_Wall, pas rock_wall)"),
]
DEFAULT_NAME_RE = re.compile(
    r"^(pCube|pSphere|pCylinder|pPlane|pTorus|pCone|pPipe|pPrism|pPyramid|pHelix|pDisc|pSolid|"
    r"polySurface|group|null|transform|nurbsCircle|nurbsSquare|curve|locator|camera|"
    r"lambert|blinn|phong|phongE|surfaceShader|aiStandardSurface|standardSurface|aiFlat|"
    r"file|place2dTexture|aiAreaLight|pointLight|spotLight|directionalLight|areaLight|ambientLight|"
    r"aiSkyDomeLight|aiStandIn|joint|blinnSG|lambertSG|aiStandardSurfaceSG|standardSurfaceSG)\d*$",
    re.IGNORECASE)
PROTECTED = {"lambert1", "standardSurface1", "particleCloud1", "shaderGlow1", "initialShadingGroup",
             "initialParticleSE", "initialMaterialInfo", "persp", "top", "front", "side"}


# =========================================================================== réglages
def clean(conv):
    """Nomenclature valide et complète (champs manquants = défauts)."""
    out = copy.deepcopy(DEFAULT)
    if not isinstance(conv, dict):
        return out
    for k, v in (conv.get("suffixes") or {}).items():
        if k in out["suffixes"] and isinstance(v, str):
            out["suffixes"][k] = v.strip()
    for k, v in (conv.get("aliases") or {}).items():
        if k in out["aliases"] and isinstance(v, (list, tuple)):
            out["aliases"][k] = [a.strip() for a in v if a and a.strip()]
    try:
        out["padding"] = max(1, min(6, int(conv.get("padding", out["padding"]))))
    except (TypeError, ValueError):
        pass
    for k, v in (conv.get("rules") or {}).items():
        if k in out["rules"]:
            out["rules"][k] = bool(v)
    return out


def load():
    try:
        from jerem_toolbox.core import prefs
        return clean(prefs.get(PREF, None) or DEFAULT)
    except Exception:
        return clean(DEFAULT)


def save(conv):
    from jerem_toolbox.core import prefs
    prefs.set(PREF, clean(conv))


def suffix(kind, conv=None):
    """Suffixe de ce type dans la nomenclature (ex : suffix("material") -> "_SH")."""
    conv = conv or load()
    return conv["suffixes"].get(kind, "")


def sg_name(material, conv=None):
    """Nom du shading group d'un shader : Rock_SH -> Rock_SG."""
    conv = conv or load()
    base, _k, _s = split_suffix(material.split(":")[-1], conv)
    return base + (conv["suffixes"].get("shading_group") or "SG")


# =========================================================================== analyse (pure)
def _all_suffixes(conv):
    """[(texte, type, est_variante)] du plus long au plus court."""
    items = []
    for kind, suf in conv["suffixes"].items():
        if suf:
            items.append((suf, kind, False))
        for a in conv["aliases"].get(kind, []):
            items.append((a, kind, True))
    return sorted(items, key=lambda x: -len(x[0]))


def split_suffix(name, conv=None):
    """(base, type du suffixe ou None, texte du suffixe) ; « Rock_01_MAT » -> ("Rock_01", "material", "_MAT")."""
    conv = conv or load()
    for text, kind, _alias in _all_suffixes(conv):
        if name.endswith(text) and len(name) > len(text):
            return name[:-len(text)], kind, text
    return name, None, ""


def _strip_all_suffixes(name, conv):
    """Retire TOUS les suffixes de type empilés (Rock_grp_mesh -> Rock) ; garde les numéros."""
    found = []
    while True:
        m = re.search(r"(\d+)$", name)
        digits = ""
        if m and found == [] and not re.search(r"_\d+$", name):
            # Rock_mesh1 : le chiffre colle par Maya apres un suffixe
            head = name[:m.start()]
            b, k, t = split_suffix(head, conv)
            if k:
                digits = m.group(1)
                name = head
        base, kind, text = split_suffix(name, conv)
        if not kind:
            return name, found, digits
        found.append((kind, text))
        name = base
        if digits:
            return name, found, digits


def _variant_ok(base, m, conv):
    """« A01 », « Barrel_B02 » : une lettre de variante majuscule + numéro complet = correct."""
    return len(m.group(1)) >= conv["padding"] and bool(re.search(r"(^|_)[A-Z]$", base[:m.start()]))


def to_pascal(base):
    parts = [p for p in base.split("_") if p]
    return "_".join(p[:1].upper() + p[1:] if not p.isdigit() else p for p in parts)


def expected(name, kind, conv=None):
    """Nom attendu par la nomenclature pour un noeud de ce type (namespace gardé)."""
    conv = conv or load()
    rules = conv["rules"]
    ns, _, short = name.rpartition(":")
    ns = ns + ":" if ns else ""
    new = short
    if rules["chars"]:
        new = re.sub(r"[^A-Za-z0-9_]+", "_", new)
        new = re.sub(r"_+", "_", new).strip("_") or "unnamed"
        if new[0].isdigit():
            new = "n" + new
    base, found, digits = _strip_all_suffixes(new, conv)
    want = conv["suffixes"].get(kind, "")
    if not rules["suffix"] and not rules["alias"] and not rules["single"]:
        base = new if not found else base
    if rules["numbering"]:
        m = re.search(r"(?<![0-9])_?(\d+)$", base)
        num = digits or (m.group(1) if m else "")
        if m and not digits and _variant_ok(base, m, conv):
            num = ""                                       # Barrel_A01 : variante + numéro, gardé
        elif m and not digits:
            base = base[:m.start()]
        if num:
            base = "%s_%s" % (base.rstrip("_"), num.zfill(conv["padding"]))
    elif digits:
        base = base + digits
    if rules["pascal"]:
        base = to_pascal(base)
    if want and (rules["suffix"] or (found and rules["alias"])):
        new = base + want
    elif found and not rules["single"]:
        new = base + "".join(t for _k, t in reversed(found))
    elif found:
        kept = [t for k, t in found if k == kind] or [found[0][1]]
        new = base + kept[0]
    else:
        new = base
    return ns + new


def issues(name, kind, conv=None):
    """[(règle, message)] des écarts d'un nom à la nomenclature ([] = conforme)."""
    conv = conv or load()
    rules = conv["rules"]
    short = name.split("|")[-1].split(":")[-1]
    if short in PROTECTED:
        return []
    out = []
    base, found, digits = _strip_all_suffixes(short, conv)
    want = conv["suffixes"].get(kind, "")
    if rules["default_name"] and DEFAULT_NAME_RE.match(base) or rules["default_name"] and DEFAULT_NAME_RE.match(short):
        out.append(("default_name", u"nom par défaut de Maya"))
    if rules["chars"] and (re.search(r"[^A-Za-z0-9_]|__", short) or short[:1].isdigit()):
        out.append(("chars", u"caractères à nettoyer"))
    if found:
        kinds = [k for k, _t in found]
        if rules["single"] and len(found) > 1:
            out.append(("single", u"plusieurs suffixes (%s)" % "".join(t for _k, t in reversed(found))))
        last_kind, last_text = found[0]
        if want and last_kind == kind and last_text != want and rules["alias"]:
            out.append(("alias", u"%s au lieu de %s" % (last_text, want)))
        elif want and kind not in kinds and rules["suffix"]:
            out.append(("suffix", u"suffixe %s pour un %s" % (last_text, KIND_LABEL.get(kind, kind).lower())))
    elif want and rules["suffix"]:
        out.append(("suffix", u"suffixe %s manquant" % want))
    if rules["numbering"]:
        if digits:
            out.append(("numbering", u"numéro après le suffixe"))
        else:
            m = re.search(r"(\d+)$", base)
            if m and not _variant_ok(base, m, conv) and \
                    (len(m.group(1)) < conv["padding"] or not base[:m.start()].endswith("_")) \
                    and not DEFAULT_NAME_RE.match(base):
                out.append(("numbering", u"numéro sur %d chiffres attendu (_%s)" % (
                    conv["padding"], m.group(1).zfill(conv["padding"]))))
    if rules["pascal"] and base and to_pascal(base) != base:
        out.append(("pascal", u"base en PascalCase attendue"))
    return out


# =========================================================================== Maya
def node_kind(node):
    """Type de nomenclature d'un noeud Maya (None = pas concerné)."""
    import maya.cmds as cmds
    t = cmds.nodeType(node)
    if t == "shadingEngine":
        return "shading_group"
    if t == "file":
        return "file"
    if t == "place2dTexture":
        return "place2d"
    if t == "joint":
        return "joint"
    if cmds.ls(node, materials=True):
        return "material"
    if t != "transform":
        return None
    shapes = cmds.listRelatives(node, shapes=True, fullPath=True, noIntermediate=True) or []
    if not shapes:
        return "group"
    st = cmds.nodeType(shapes[0])
    if st == "mesh":
        return "mesh"
    if st == "camera":
        return "camera"
    if st == "locator":
        return "locator"
    if st in ("nurbsCurve", "bezierCurve"):
        return "curve"
    if st == "aiStandIn":
        return "standin"
    if cmds.objectType(shapes[0], isAType="light") or (st.startswith("ai") and "Light" in st):
        return "light"
    return None


def scene_nodes(roots=None, shading=True):
    """Noeuds concernés : transforms (de la sélection + enfants, ou de la scène) + shaders + SG."""
    import maya.cmds as cmds
    if roots:
        trs = list(roots) + (cmds.listRelatives(roots, allDescendents=True, fullPath=True,
                                                type="transform") or [])
    else:
        trs = cmds.ls(type="transform", long=True) or []
    out = []
    for n in trs:
        if n.split("|")[-1] in PROTECTED or cmds.referenceQuery(n, isNodeReferenced=True):
            continue
        if node_kind(n):
            out.append(n)
    if shading:
        if roots:
            shapes = cmds.listRelatives(trs, shapes=True, fullPath=True) or []
            sgs = set(cmds.listConnections(shapes, type="shadingEngine") or []) if shapes else set()
        else:
            sgs = set(cmds.ls(type="shadingEngine") or [])
        for sg in sorted(sgs):
            if sg in PROTECTED or cmds.referenceQuery(sg, isNodeReferenced=True):
                continue
            out.append(sg)
            for m in cmds.listConnections(sg + ".surfaceShader", source=True, destination=False) or []:
                if m not in PROTECTED and m not in out:
                    out.append(m)
    return out


def plan(nodes, conv=None):
    """[(noeud, type, avant, après, [écarts])] pour les noeuds qui ne respectent pas la nomenclature."""
    import maya.cmds as cmds
    conv = conv or load()
    out = []
    taken = set()
    for n in nodes:
        if not cmds.objExists(n):
            continue
        kind = node_kind(n)
        if not kind:
            continue
        short = n.split("|")[-1]
        if kind == "shading_group" and conv["rules"]["sg_matches"]:
            mats = cmds.listConnections(n + ".surfaceShader", source=True, destination=False) or []
            if mats:
                mat_new = expected(mats[0], "material", conv)
                want = sg_name(mat_new, conv)
                probs = issues(short, kind, conv)
                if short.split(":")[-1] != want.split(":")[-1] and not probs:
                    probs = [("sg_matches", u"ne suit pas son shader (%s)" % mats[0])]
                if probs:
                    out.append((n, kind, short, want, probs))
                continue
        probs = issues(short, kind, conv)
        if probs:
            new = expected(short, kind, conv)
            i = 2
            base = new
            while new in taken:
                new = "%s%d" % (base, i)
                i += 1
            taken.add(new)
            out.append((n, kind, short, new, probs))
    return out


def apply(rows):
    """Renomme selon un plan (les plus profonds d'abord). Un seul Ctrl+Z. Retourne le nombre."""
    import maya.cmds as cmds
    from jerem_toolbox.core.maya_utils import undo_chunk
    done = 0
    with undo_chunk("nomenclature"):
        items = [((cmds.ls(n, uuid=True) or [None])[0], new) for n, _k, old, new, _p in rows if old != new]
        items.sort(key=lambda x: -((cmds.ls(x[0], long=True) or [""])[0].count("|")) if x[0] else 0)
        for uid, new in items:
            node = (cmds.ls(uid, long=True) or [None])[0] if uid else None
            if not node:
                continue
            try:
                node = cmds.rename(node, new.split(":")[-1])
                done += 1
                shapes = cmds.listRelatives(node, shapes=True, fullPath=True, noIntermediate=True) or []
                if len(shapes) == 1 and shapes[0].split("|")[-1] != node.split("|")[-1] + "Shape":
                    cmds.rename(shapes[0], node.split("|")[-1].split(":")[-1] + "Shape")
            except RuntimeError as e:
                print("[Nomenclature] %s -> %s : %s" % (node, new, e))
    return done
