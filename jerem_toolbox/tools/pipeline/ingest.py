# -*- coding: utf-8 -*-
"""
Ingest - importe N'IMPORTE QUEL asset et le rend propre : geo, noms, echelle,
textures, shaders Arnold. Sketchfab, Blender, Kitbash, sites gratuits, autres DCC.

Entrees acceptees
    .fbx  .obj  .abc  .ma  .mb  .usd .usda .usdc  (selon les plugins charges)
    .zip  (Sketchfab...) : extrait a cote, puis le modele est trouve dedans
    un DOSSIER : le modele est cherche dedans
    (.glb / .gltf / .blend : pas d'importeur natif dans Maya 2022 -> message clair)

Etapes (chacune desactivable dans la fenetre)
    1. Import dans un namespace temporaire : seuls les NOUVEAUX noeuds sont touches.
    2. Echelle : auto (une source en metres est detectee par sa taille) ou forcee.
    3. Nettoyage : cameras / lights importees, historique, noms (FBXASC, pasted,
       namespace), shapes, UV sets vides, groupes vides, noeuds inconnus.
    4. Rangement : tout sous <Asset>_grp, pivot en bas, pose a l'origine (option).
    5. Textures : fichiers manquants retrouves dans le dossier source (et ses
       sous-dossiers, .fbm, textures/...), maps PBR trouvees par nom de materiau.
    6. Shaders : chaque materiau importe devient un aiStandardSurface propre
       (<Mat>_MAT) avec les bons colorspaces : couleur sRGB, donnees Raw.
       Packs glTF/Sketchfab geres : metallicRoughness (G = rough, B = metal), ORM.
    7. Rapport.

Garde-fous : un seul Ctrl+Z annule tout l'ingest ; la scene existante n'est
jamais modifiee ; extraction zip protegee (aucun fichier ecrit hors du dossier).
"""
from __future__ import print_function

import os
import re
import zipfile

import maya.cmds as cmds
import maya.mel as mel

from jerem_toolbox.core import colorspace, naming, nomenclature
from jerem_toolbox.core.maya_utils import (ensure_plugin, info, is_referenced, short_name,
                                           undo_chunk)

TOOL = "Ingest"


def GRP():  # noqa: N802 - suffixe de groupe de la nomenclature
    return nomenclature.suffix("group") or "_grp"
MODEL_EXT = (".fbx", ".obj", ".abc", ".usd", ".usda", ".usdc", ".ma", ".mb")
NO_IMPORTER = (".glb", ".gltf", ".blend", ".3ds", ".dae", ".stl", ".ply")
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".tga", ".tif", ".tiff", ".exr", ".tx", ".bmp", ".hdr",
             ".psd", ".webp")
SCALES = [(u"Auto (recommandé)", "auto"), (u"x1 (garder)", 1.0),
          (u"x100 : source en mètres", 100.0), (u"x10 : source en décimètres", 10.0),
          (u"x2.54 : source en pouces", 2.54), (u"x0.1 : source en millimètres", 0.1),
          (u"x0.01", 0.01)]
MAX_TEXTURE_FILES = 5000

# type de map -> mots (tokens). Les lettres seules ne comptent qu'en DERNIER token.
MAP_TOKENS = {
    "orm": ("orm", "arm", "aorm", "rma", "mra", "occlusionroughnessmetallic"),
    "metalrough": ("metallicroughness", "metalroughness", "roughnessmetallic"),
    "basecolor": ("basecolor", "basecolour", "albedo", "diffuse", "diff", "color", "colour",
                  "col"),
    "normal": ("normal", "normalgl", "normalopengl", "nrm", "nor", "norm", "normalmap"),
    "roughness": ("roughness", "rough", "rgh"),
    "metallic": ("metallic", "metalness", "metal", "mtl"),
    "emissive": ("emissive", "emission", "emit", "glow", "illum"),
    "opacity": ("opacity", "alpha", "transparency", "transparent", "cutout"),
    "ignore": ("ao", "occlusion", "ambientocclusion", "height", "displacement", "disp",
               "bump", "cavity", "curvature", "specular", "spec", "gloss", "glossiness",
               "thickness", "id"),
}
LETTER_TOKENS = {"d": "basecolor", "bc": "basecolor", "c": "basecolor", "n": "normal",
                 "r": "roughness", "m": "metallic", "e": "emissive", "o": "opacity"}
DATA_TYPES = {"normal", "roughness", "metallic", "metalrough", "orm", "opacity"}


# =========================================================================== fichiers
def safe_extract(zip_path, dest=None):
    """Extrait un zip a cote de lui. Refuse tout chemin qui sortirait du dossier."""
    dest = dest or os.path.splitext(zip_path)[0]
    dest_real = os.path.realpath(dest)
    with zipfile.ZipFile(zip_path) as z:
        for member in z.infolist():
            target = os.path.realpath(os.path.join(dest, member.filename))
            if not (target == dest_real or target.startswith(dest_real + os.sep)):
                raise ValueError(u"Zip refusé : chemin suspect '%s'" % member.filename)
        if not os.path.isdir(dest):
            z.extractall(dest)
    return dest


def find_models(folder, max_depth=4):
    """Modeles importables dans un dossier, le plus probable en premier."""
    found = []
    base_depth = folder.rstrip("/\\").count(os.sep)
    for root, dirs, files in os.walk(folder):
        if root.count(os.sep) - base_depth >= max_depth:
            dirs[:] = []
        for f in files:
            ext = os.path.splitext(f)[1].lower()
            if ext in MODEL_EXT or ext in NO_IMPORTER:
                p = os.path.join(root, f)
                found.append(p)
    order = {e: i for i, e in enumerate(MODEL_EXT + NO_IMPORTER)}
    found.sort(key=lambda p: (order.get(os.path.splitext(p)[1].lower(), 99),
                              -os.path.getsize(p)))
    return found


def resolve_source(path, model=None):
    """(fichier_modele, dossier_racine, [autres modeles]) a partir d'un fichier / zip / dossier.

    model : un des modeles trouves, choisi par l'artiste (sinon le plus probable).
    """
    path = path.strip().strip('"')
    if not path or not os.path.exists(path):
        raise ValueError(u"Fichier ou dossier introuvable : %s" % path)
    root = path
    if os.path.isfile(path) and path.lower().endswith(".zip"):
        root = safe_extract(path)
    if os.path.isdir(root):
        models = find_models(root)
        if not models:
            raise ValueError(u"Aucun modèle 3D trouvé dans %s" % root)
        if model:
            hit = [m for m in models if os.path.normcase(os.path.normpath(m)) ==
                   os.path.normcase(os.path.normpath(model))]
            if not hit:
                raise ValueError(u"Modèle introuvable dans la source : %s" % model)
            return hit[0], root, models
        return models[0], root, models
    return path, os.path.dirname(path), [path]


def importable_models(path):
    """(racine, [modeles importables]) d'une source : pour proposer un choix quand il y en a plusieurs."""
    _m, root, models = resolve_source(path)
    return root, [m for m in models if os.path.splitext(m)[1].lower() in MODEL_EXT]


def batch_sources(folder):
    """Un asset par entree du dossier : chaque .zip, chaque modele 3D, chaque sous-dossier qui
    contient un modele. Trie par nom."""
    out = []
    for name in sorted(os.listdir(folder), key=lambda n: n.lower()):
        p = os.path.join(folder, name)
        ext = os.path.splitext(name)[1].lower()
        if os.path.isfile(p) and (ext == ".zip" or ext in MODEL_EXT):
            out.append(p)
        elif os.path.isdir(p) and not name.startswith((".", "_")) and not name.lower().endswith(".fbm"):
            if os.path.isfile(p + ".zip"):
                continue                                  # dossier d'extraction d'un zip deja liste
            if [m for m in find_models(p) if os.path.splitext(m)[1].lower() in MODEL_EXT]:
                out.append(p)
    return out


def ingest_batch(sources, options=None, on_item=None):
    """Ingest de plusieurs assets, ranges cote a cote sur X. Un seul Ctrl+Z pour tout.

    sources : chemins, ou (chemin, modele) pour un modele precis d'une source.
    Retourne [(source, groupe ou None, lignes)].
    """
    o = dict(options or {})
    o.pop("review", None)                                 # pas de tableau par asset en lot
    results = []
    cursor = 0.0
    with undo_chunk("ingestBatch"):
        for i, src in enumerate(sources):
            path, model = src if isinstance(src, (tuple, list)) else (src, None)
            try:
                grp, rep = ingest(path, dict(o, model=model) if model else o)
                bb = cmds.exactWorldBoundingBox(grp)
                width = bb[3] - bb[0]
                cmds.move(cursor - bb[0], 0, 0, grp, relative=True, worldSpace=True)
                cursor += width + max(width * 0.2, 1.0)
                results.append((src, grp, rep))
            except Exception as e:  # noqa - un asset casse ne bloque pas le lot
                results.append((src, None, [u"ERREUR : %s" % e]))
            if on_item:
                on_item(i, len(sources), results[-1])
    grps = [r[1] for r in results if r[1] and cmds.objExists(r[1])]
    if grps:
        cmds.select(grps, replace=True)
    return results


def texture_index(roots, limit=MAX_TEXTURE_FILES):
    """{nom_minuscule: chemin} de toutes les images sous les dossiers donnes."""
    idx = {}
    n = 0
    for r in roots:
        if not r or not os.path.isdir(r):
            continue
        for root, dirs, files in os.walk(r):
            for f in files:
                if os.path.splitext(f)[1].lower() in IMAGE_EXT:
                    idx.setdefault(f.lower(), os.path.join(root, f).replace("\\", "/"))
                    n += 1
                    if n >= limit:
                        return idx
    return idx


def tokens(name):
    base = os.path.splitext(os.path.basename(name))[0]
    base = re.sub(r"([a-z])([A-Z])", r"\1_\2", base)          # BaseColor -> Base_Color
    toks = [t.lower() for t in re.split(r"[^A-Za-z0-9]+", base) if t]
    # retire UDIM / resolution en fin
    while toks and re.match(r"^1\d{3}$", toks[-1]):
        toks.pop()
    toks = [t for t in toks if not re.match(r"^\d+k$", t)]   # resolution (4k) ou qu'elle soit
    # prefixes de convention (T_Rock_D, Tex_Rock_N) : ignores pour la cle
    while len(toks) > 2 and toks[0] in ("t", "tex", "texture", "tx"):
        toks.pop(0)
    return toks


def map_type(filename):
    """(type, cle_du_set) d'une texture : 'Wood_BaseColor.png' -> ('basecolor', 'wood')."""
    toks = tokens(filename)
    if not toks:
        return None, ""
    joined = "".join(toks)
    for t in ("orm", "metalrough"):
        for w in MAP_TOKENS[t]:
            if joined.endswith(w):
                return t, joined[:-len(w)]
    for i in range(len(toks) - 1, -1, -1):
        tok = toks[i]
        two = toks[i - 1] + tok if i > 0 else ""
        for kind in ("basecolor", "normal", "roughness", "metallic", "emissive", "opacity", "ignore"):
            if two in MAP_TOKENS[kind]:
                return kind, "".join(toks[:i - 1])
            if tok in MAP_TOKENS[kind]:
                return kind, "".join(toks[:i])
        if i == len(toks) - 1 and tok in LETTER_TOKENS and len(toks) > 1:
            return LETTER_TOKENS[tok], "".join(toks[:i])
    return None, joined


def texture_sets(index):
    """{cle: {type: chemin}} a partir de l'index de textures."""
    sets = {}
    for low, path in index.items():
        kind, key = map_type(path)
        if kind and kind != "ignore":
            sets.setdefault(key, {}).setdefault(kind, path)
    return sets


def norm_key(name):
    name = naming.strip_namespace(name)
    name = re.sub(r"(_(mat|mtl|material|sg|sh|shader))+$", "", name, flags=re.I)
    stripped = re.sub(r"^(m|mi|mat|mtl|material)_", "", name, flags=re.I)   # M_Rock -> Rock
    if re.search(r"[A-Za-z]{2,}", stripped):          # mais material_0 reste material_0
        name = stripped
    return re.sub(r"[^a-z0-9]", "", name.lower())


def match_set(material, sets):
    """Jeu de textures pour un materiau (exact, puis inclusion, puis set unique)."""
    key = norm_key(material)
    if key in sets:
        return sets[key], "exact"
    for k, v in sets.items():
        if k and (k in key or key in k) and min(len(k), len(key)) >= 3:
            return v, "approche"
    key2 = re.sub(r"\d+$", "", key)
    for k, v in sets.items():
        if k and key2 and re.sub(r"\d+$", "", k) == key2:
            return v, "approche"
    return None, ""


# =========================================================================== import
def import_file(path, namespace):
    """Importe path dans namespace. Retourne la liste des nouveaux noeuds."""
    ext = os.path.splitext(path)[1].lower()
    if ext in NO_IMPORTER:
        raise ValueError(u"Maya 2022 n'importe pas les %s nativement. Ouvre le fichier dans "
                         u"Blender puis File > Export > FBX (ou installe un plugin glTF)." % ext)
    kw = dict(i=True, namespace=namespace, returnNewNodes=True, ignoreVersion=True,
              mergeNamespacesOnClash=False, preserveReferences=True, force=True)
    if ext == ".fbx":
        if not ensure_plugin("fbxmaya"):
            raise ValueError(u"Plugin FBX (fbxmaya) indisponible.")
        for c in ("FBXImportMode -v add", "FBXImportCameras -v false", "FBXImportLights -v false",
                  "FBXImportShapes -v true", "FBXImportSkins -v true",
                  "FBXImportGenerateLog -v false"):
            try:
                mel.eval(c)
            except RuntimeError:
                pass
        kw["type"] = "FBX"
    elif ext == ".obj":
        ensure_plugin("objExport")
        kw["type"] = "OBJ"
        kw["options"] = "mo=1"
    elif ext == ".abc":
        if not ensure_plugin("AbcImport"):
            raise ValueError(u"Plugin Alembic (AbcImport) indisponible.")
        kw["type"] = "Alembic"
    elif ext in (".usd", ".usda", ".usdc"):
        if not ensure_plugin("mayaUsdPlugin"):
            raise ValueError(u"Plugin USD (mayaUsdPlugin) indisponible.")
        kw["type"] = "USD Import"
    elif ext == ".ma":
        # garde-fou : un .ma recu peut ecraser OCIO / resolution / AOVs de la scene
        import tempfile
        from jerem_toolbox.core.ma_sanitize import sanitize_ma
        with open(path, "r") as fh:
            clean, _ = sanitize_ma(fh.read(), anonymize_paths=False, strip_namespaces=False)
        tmp = os.path.join(tempfile.mkdtemp(prefix="jtb_ingest_"), os.path.basename(path))
        with open(tmp, "w") as fh:
            fh.write(clean)
        path = tmp
        kw["type"] = "mayaAscii"
    elif ext == ".mb":
        kw["type"] = "mayaBinary"
    return cmds.file(path, **kw) or []


def asset_name(path):
    base = os.path.splitext(os.path.basename(path))[0]
    if base.lower() in ("scene", "model", "source", "untitled", "export", "mesh"):
        base = os.path.basename(os.path.dirname(path)) or base
        if base.lower() in ("source", "sources", "models", "model"):
            base = os.path.basename(os.path.dirname(os.path.dirname(path))) or base
    return naming.legalize(naming.decode_fbxasc(base)) or "Asset"


# =========================================================================== nettoyage
def _top_level(nodes):
    dags = cmds.ls(nodes, long=True, dag=True, type="transform") or []
    dagset = set(dags)
    tops = []
    for d in dags:
        parent = cmds.listRelatives(d, parent=True, fullPath=True)
        if not parent or parent[0] not in dagset:
            tops.append(d)
    return tops


def delete_cameras_lights(nodes):
    n = 0
    for shape in cmds.ls(nodes, long=True, type=("camera", "light")) or []:
        t = cmds.listRelatives(shape, parent=True, fullPath=True)
        if t and t[0] not in ("|persp", "|top", "|front", "|side") and cmds.objExists(t[0]):
            try:
                cmds.delete(t[0])
                n += 1
            except RuntimeError:
                pass
    for shape in cmds.ls(nodes, long=True) or []:
        if cmds.objExists(shape) and cmds.objectType(shape, isAType="light"):
            t = cmds.listRelatives(shape, parent=True, fullPath=True)
            if t:
                cmds.delete(t[0])
                n += 1
    return n


def measure_height(tops):
    if not tops:
        return 0.0
    bb = cmds.exactWorldBoundingBox(tops)
    return bb[4] - bb[1]


def auto_scale(height, ext):
    """Un asset 'humain' fait entre ~20 cm et ~50 m. Plus petit que 5 unites en
    venant d'un FBX/OBJ/USD : il a presque surement ete exporte en metres."""
    if height <= 0:
        return 1.0
    if height < 5.0 and ext in (".fbx", ".obj", ".usd", ".usda", ".usdc", ".abc"):
        return 100.0
    if height > 50000.0:
        return 0.01
    return 1.0


def clean_names(nodes):
    n = 0
    trs = cmds.ls(nodes, long=True, type="transform") or []
    for node in sorted(trs, key=lambda x: x.count("|"), reverse=True):
        if not cmds.objExists(node) or is_referenced(node):
            continue
        old = short_name(node)
        new = naming.legalize(naming.decode_fbxasc(naming.strip_pasted(old.split(":")[-1])))
        if new != old:
            try:
                node = cmds.rename(node, new)
                n += 1
            except RuntimeError:
                continue
        node = (cmds.ls(node, long=True) or [node])[0]
        shapes = cmds.listRelatives(node, shapes=True, fullPath=True, noIntermediate=True) or []
        if len(shapes) == 1 and short_name(shapes[0]) != short_name(node) + "Shape":
            try:
                cmds.rename(shapes[0], short_name(node) + "Shape")
            except RuntimeError:
                pass
    return n


def delete_empty_transforms(root):
    n = 0
    for _ in range(6):
        kids = cmds.listRelatives(root, allDescendents=True, fullPath=True, type="transform") or []
        empties = [k for k in kids if cmds.nodeType(k) == "transform"
                   and not cmds.listRelatives(k, children=True)]
        if not empties:
            break
        cmds.delete(empties)
        n += len(empties)
    return n


# =========================================================================== shaders
def _src(plug):
    s = cmds.listConnections(plug, source=True, destination=False, plugs=True)
    return s[0] if s else None


def _file_of(plug):
    """File node qui alimente un plug (directement ou via un noeud simple)."""
    s = _src(plug)
    if not s:
        return None
    node = s.split(".")[0]
    if cmds.nodeType(node) in ("file", "aiImage"):
        return node
    for h in cmds.listHistory(node, pruneDagObjects=True) or []:
        if cmds.nodeType(h) == "file":
            return h
    return None


def _new_file(path, name, data):
    f = cmds.shadingNode("file", asTexture=True, isColorManaged=True, name=name)
    p2 = cmds.shadingNode("place2dTexture", asUtility=True, name=name + "_place2d")
    for a in ("coverage", "translateFrame", "rotateFrame", "mirrorU", "mirrorV", "stagger",
              "wrapU", "wrapV", "repeatUV", "offset", "rotateUV", "noiseUV", "vertexUvOne",
              "vertexUvTwo", "vertexUvThree", "vertexCameraOne"):
        try:
            cmds.connectAttr(p2 + "." + a, f + "." + a, force=True)
        except RuntimeError:
            pass
    cmds.connectAttr(p2 + ".outUV", f + ".uvCoord", force=True)
    cmds.connectAttr(p2 + ".outUvFilterSize", f + ".uvFilterSize", force=True)
    cmds.setAttr(f + ".fileTextureName", path, type="string")
    set_cs(f, data)
    return f


def set_cs(fnode, data):
    spaces = colorspace.available_spaces()
    target = colorspace.find("raw" if data else colorspace.color_role(), spaces)
    try:
        cmds.setAttr(fnode + ".ignoreColorSpaceFileRules", 1)
        if target:
            cmds.setAttr(fnode + ".colorSpace", target, type="string")
        if data:
            cmds.setAttr(fnode + ".alphaIsLuminance", 1)
    except RuntimeError:
        pass


def convert_material(mat, sg, sets, report, keep_old=False, forced_key=False):
    """Construit <mat>_MAT (aiStandardSurface) a la place de mat sur sg.

    forced_key : False = correspondance automatique ; une cle de 'sets' = jeu choisi par
    l'artiste dans le tableau de verification ; None = aucune texture (couleur importee).
    """
    base = naming.legalize(naming.strip_namespace(mat))
    base = re.sub(r"(_(mat|mtl|material))+$", "", base, flags=re.I) or "material"
    if forced_key is False:
        texset, how = match_set(mat, sets)
    elif forced_key is None:
        texset, how = None, u"aucune (choix manuel)"
    else:
        texset, how = sets.get(forced_key), u"choix manuel : %s" % forced_key
    texset = dict(texset or {})
    ai = cmds.shadingNode("aiStandardSurface", asShader=True,
                          name=base + (nomenclature.suffix("material") or "_SH"))
    used = []

    # --- couleur : texture branchee dans le materiau importe, sinon le jeu trouve
    color_plug = None
    for attr in ("color", "baseColor", "TEX_color_map", "diffuseColor"):
        if cmds.attributeQuery(attr, node=mat, exists=True):
            color_plug = attr
            break
    f = _file_of("%s.%s" % (mat, color_plug)) if color_plug else None
    if f:
        set_cs(f, False)
        cmds.connectAttr(f + ".outColor", ai + ".baseColor", force=True)
        used.append("basecolor(import)")
    elif "basecolor" in texset:
        f = _new_file(texset["basecolor"], base + "_BaseColor", False)
        cmds.connectAttr(f + ".outColor", ai + ".baseColor", force=True)
        used.append("basecolor")
    elif color_plug:
        try:
            c = cmds.getAttr("%s.%s" % (mat, color_plug))[0]
            cmds.setAttr(ai + ".baseColor", c[0], c[1], c[2], type="double3")
        except (RuntimeError, TypeError, IndexError):
            pass

    # --- normal : bump2d importe (tangent -> aiNormalMap) ou map trouvee
    nplug = _src(mat + ".normalCamera") if cmds.attributeQuery("normalCamera", node=mat, exists=True) else None
    if nplug and cmds.nodeType(nplug.split(".")[0]) == "bump2d":
        b2d = nplug.split(".")[0]
        nf = _file_of(b2d + ".bumpValue")
        if nf and cmds.getAttr(b2d + ".bumpInterp") != 0:
            set_cs(nf, True)
            nm = cmds.shadingNode("aiNormalMap", asUtility=True, name=base + "_normalMap")
            cmds.connectAttr(nf + ".outColor", nm + ".input", force=True)
            cmds.connectAttr(nm + ".outValue", ai + ".normalCamera", force=True)
            used.append("normal(import)")
        else:
            cmds.connectAttr(b2d + ".outNormal", ai + ".normalCamera", force=True)
            if nf:
                set_cs(nf, True)
            used.append("bump(import)")
    elif "normal" in texset:
        nf = _new_file(texset["normal"], base + "_Normal", True)
        nm = cmds.shadingNode("aiNormalMap", asUtility=True, name=base + "_normalMap")
        cmds.connectAttr(nf + ".outColor", nm + ".input", force=True)
        cmds.connectAttr(nm + ".outValue", ai + ".normalCamera", force=True)
        used.append("normal")

    # --- roughness / metal (separees, ou packees glTF / ORM)
    if "metalrough" in texset or "orm" in texset:
        kind = "metalrough" if "metalrough" in texset else "orm"
        pf = _new_file(texset[kind], base + "_" + ("MetalRough" if kind == "metalrough" else "ORM"), True)
        from jerem_toolbox.core import texmaps
        layout = texmaps.packed_layout(texset[kind]) or {"G": "roughness", "B": "metalness"}
        for ch, k in layout.items():
            cmds.connectAttr("%s.outColor%s" % (pf, ch),
                             ai + (".specularRoughness" if k == "roughness" else ".metalness"), force=True)
        used.append(kind + " (" + ", ".join("%s=%s" % (c, k) for c, k in sorted(layout.items())) + ")")
    else:
        if "roughness" in texset:
            rf = _new_file(texset["roughness"], base + "_Roughness", True)
            cmds.connectAttr(rf + ".outColorR", ai + ".specularRoughness", force=True)
            used.append("roughness")
        if "metallic" in texset:
            mf = _new_file(texset["metallic"], base + "_Metalness", True)
            cmds.connectAttr(mf + ".outColorR", ai + ".metalness", force=True)
            used.append("metallic")

    # --- emissive
    if "emissive" in texset:
        ef = _new_file(texset["emissive"], base + "_Emissive", False)
        cmds.connectAttr(ef + ".outColor", ai + ".emissionColor", force=True)
        cmds.setAttr(ai + ".emission", 1.0)
        used.append("emissive")

    # --- opacite : transparence importee, map trouvee, ou alpha de la basecolor
    opaque_off = False
    tf = _file_of(mat + ".transparency") if cmds.attributeQuery("transparency", node=mat, exists=True) else None
    if tf:
        for ch in "RGB":
            cmds.connectAttr(tf + ".outAlpha", "%s.opacity%s" % (ai, ch), force=True)
        opaque_off = True
        used.append("opacity(import)")
    elif "opacity" in texset:
        of = _new_file(texset["opacity"], base + "_Opacity", True)
        cmds.connectAttr(of + ".outColor", ai + ".opacity", force=True)
        opaque_off = True
        used.append("opacity")

    cmds.connectAttr(ai + ".outColor", sg + ".surfaceShader", force=True)
    if opaque_off:
        for m in cmds.sets(sg, query=True) or []:
            shape = m.split(".")[0]
            if cmds.objExists(shape) and cmds.attributeQuery("aiOpaque", node=shape, exists=True):
                cmds.setAttr(shape + ".aiOpaque", 0)
    if not keep_old and cmds.objExists(mat) and not cmds.listConnections(mat, type="shadingEngine"):
        from jerem_toolbox.tools.scene import scene_doctor
        try:
            cmds.delete([n for n in scene_doctor.exclusive_network(mat)
                         if cmds.objExists(n) and cmds.nodeType(n) != "file"])
        except RuntimeError:
            pass
    report.append(u"  %s -> %s  [%s]%s" % (mat, ai, ", ".join(used) or u"couleur unie",
                                           u" (textures : correspondance %s)" % how if how else ""))
    return ai


# =========================================================================== pipeline
def ingest(path, options=None):
    """Lance l'ingest complet. Retourne (groupe, rapport[str])."""
    o = dict(scale="auto", clean=True, cameras_lights=True, history=True, uv_sets=True,
             to_origin=True, textures=True, shaders=True, keep_old=False)
    o.update(options or {})
    report = []
    model, root, others = resolve_source(path, o.get("model"))
    ext = os.path.splitext(model)[1].lower()
    name = asset_name(model)
    ns = "ING_" + name
    i = 1
    while cmds.namespace(exists=ns):
        i += 1
        ns = "ING_%s_%d" % (name, i)
    report.append(u"Source : %s" % model)
    if len(others) > 1:
        report.append(u"  (autres modèles trouvés : %s)" % ", ".join(os.path.basename(p) for p in others[1:4]))

    with undo_chunk("ingest"):
        new = import_file(model, ns)
        if not new:
            raise ValueError(u"L'import n'a créé aucun noeud.")
        if o["cameras_lights"]:
            n = delete_cameras_lights(new)
            if n:
                report.append(u"Caméras / lights importées supprimées : %d" % n)
        new = [x for x in new if cmds.objExists(x)]
        tops = _top_level(new)
        if not tops:
            raise ValueError(u"Aucun objet 3D dans le fichier importé.")

        grp = cmds.group(tops, name=name + GRP(), world=True)
        grp = cmds.ls(grp, long=True)[0]
        # echelle
        h = measure_height([grp])
        factor = auto_scale(h, ext) if o["scale"] == "auto" else float(o["scale"])
        if factor != 1.0:
            cmds.scale(factor, factor, factor, grp, pivot=(0, 0, 0), relative=True)
            cmds.makeIdentity(grp, apply=True, scale=True)
        report.append(u"Hauteur : %.3g -> %.3g unités (x%g)%s" % (
            h, h * factor, factor, u" [auto]" if o["scale"] == "auto" else ""))

        # namespace -> racine
        try:
            cmds.namespace(removeNamespace=ns, mergeNamespaceWithRoot=True)
        except RuntimeError as e:
            report.append(u"Namespace non fusionné : %s" % e)
        grp = (cmds.ls(name + GRP(), long=True) or [grp])[0] if not cmds.objExists(grp) else grp
        all_dag = [grp] + (cmds.listRelatives(grp, allDescendents=True, fullPath=True) or [])
        meshes = [m for m in cmds.ls(all_dag, type="mesh", long=True, noIntermediate=True) or []]

        if o["history"] and meshes:
            trs = list({cmds.listRelatives(m, parent=True, fullPath=True)[0] for m in meshes})
            try:
                cmds.delete(trs, constructionHistory=True)
            except RuntimeError:
                pass
            report.append(u"Historique supprimé sur %d mesh(es)." % len(trs))
        if o["clean"]:
            n = clean_names(all_dag)
            report.append(u"Noms nettoyés : %d" % n)
            grp = cmds.ls(grp, long=True)[0] if cmds.objExists(grp) else \
                (cmds.ls(name + GRP(), long=True) or [grp])[0]
            n = delete_empty_transforms(grp)
            if n:
                report.append(u"Groupes vides supprimés : %d" % n)
        meshes = cmds.listRelatives(grp, allDescendents=True, fullPath=True, type="mesh") or []
        meshes = [m for m in meshes if not cmds.getAttr(m + ".intermediateObject")]
        if o["uv_sets"] and meshes:
            from jerem_toolbox.tools.scene import scene_doctor
            n = scene_doctor.fix_empty_uv_sets(meshes)
            if n:
                report.append(u"UV sets vides supprimés : %d" % n)

        # rangement
        bb = cmds.exactWorldBoundingBox(grp)
        cmds.xform(grp, worldSpace=True, pivots=((bb[0] + bb[3]) * .5, bb[1], (bb[2] + bb[5]) * .5))
        if o["to_origin"]:
            cmds.move(-(bb[0] + bb[3]) * .5, -bb[1], -(bb[2] + bb[5]) * .5, grp,
                      relative=True, worldSpace=True)

        # textures
        if o["textures"] or o["shaders"]:
            roots = [root, os.path.dirname(model)]
            roots += [os.path.splitext(model)[0] + ".fbm"]
            idx = texture_index(roots)
            fixed = missing = 0
            files = set()
            for sg in set(cmds.listConnections(meshes, type="shadingEngine") or []):
                for h2 in cmds.listHistory(sg, pruneDagObjects=True) or []:
                    if cmds.nodeType(h2) == "file":
                        files.add(h2)
            for fnode in (files if o["textures"] else []):
                p = cmds.getAttr(fnode + ".fileTextureName") or ""
                if p and os.path.isfile(p):
                    continue
                hit = idx.get(os.path.basename(p.replace("\\", "/")).lower())
                if hit:
                    cmds.setAttr(fnode + ".fileTextureName", hit, type="string")
                    fixed += 1
                else:
                    missing += 1
            report.append(u"Textures : %d image(s) dans le dossier source, %d chemin(s) "
                          u"réparé(s), %d introuvable(s)." % (len(idx), fixed, missing))
        # shaders
        LAST.clear()
        LAST.update({"grp": grp, "meshes": meshes, "keep_old": o["keep_old"],
                     "sets": texture_sets(idx) if (o["textures"] or o["shaders"]) else {},
                     "name": name})
        if o["shaders"] and meshes and not o.get("review"):
            convert_shaders(grp, meshes, LAST["sets"], report, o["keep_old"])
        elif o["shaders"] and o.get("review"):
            report.append(u"Shaders : en attente de ta vérification (tableau des correspondances).")
        cmds.select(grp, replace=True)

    report.insert(0, u"Asset : %s" % short_name(grp))
    if o.get("export_dir") and not o.get("review"):
        report += export_asset(grp, o["export_dir"], o.get("thumbnail", True))
    info(u"Ingest terminé : %s" % short_name(grp), TOOL)
    return grp, report


LAST = {}   # contexte du dernier ingest (pour le tableau de verification)


def material_plan(meshes, sets):
    """[(sg, materiau, cle_auto, qualite, types_de_maps)] des materiaux a convertir."""
    plan, done = [], set()
    for sg in sorted(set(cmds.listConnections(meshes, type="shadingEngine") or [])):
        if sg == "initialShadingGroup":
            continue
        mats = cmds.listConnections(sg + ".surfaceShader", source=True, destination=False) or []
        if not mats or mats[0] in done or cmds.nodeType(mats[0]) == "aiStandardSurface":
            continue
        done.add(mats[0])
        texset, how = match_set(mats[0], sets)
        key = None
        if texset:
            key = next((k for k, v in sets.items() if v is texset), None)
        plan.append((sg, mats[0], key, how, sorted((texset or {}).keys())))
    return plan


def convert_shaders(grp, meshes, sets, report, keep_old=False, overrides=None):
    """Convertit les materiaux de l'asset. overrides = {materiau: cle | None}."""
    overrides = overrides or {}
    if not ensure_plugin("mtoa"):
        report.append(u"Arnold non chargé : shaders non convertis.")
        return
    report.append(u"Shaders (jeux de textures détectés : %d) :" % len(sets))
    done = set()
    for sg in sorted(set(cmds.listConnections(meshes, type="shadingEngine") or [])):
        if sg == "initialShadingGroup":
            continue
        mats = cmds.listConnections(sg + ".surfaceShader", source=True, destination=False) or []
        if not mats or mats[0] in done:
            continue
        mat = mats[0]
        done.add(mat)
        if cmds.nodeType(mat) == "aiStandardSurface":
            report.append(u"  %s : déjà aiStandardSurface, gardé" % mat)
            continue
        try:
            convert_material(mat, sg, sets, report, keep_old, overrides.get(mat, False))
        except Exception as e:
            report.append(u"  %s : conversion impossible (%s)" % (mat, e))
    orphans = [m for m in meshes if cmds.objExists(m) and "initialShadingGroup" in
               (cmds.listConnections(m, type="shadingEngine") or [])]
    if orphans:
        report.append(u"  %d mesh(es) sans materiau : laissé(s) sur lambert1." % len(orphans))


def export_asset(grp, folder, thumbnail=True):
    """<folder>/<Asset>/<Asset>.ma (+ .png) : l'asset propre, pret pour la bibliotheque."""
    rep = []
    name = short_name(grp)
    for suf in ("_grp", "_GRP"):
        if name.endswith(suf):
            name = name[:-len(suf)]
    out_dir = os.path.join(folder, name)
    if not os.path.isdir(out_dir):
        os.makedirs(out_dir)
    path = os.path.join(out_dir, name + ".ma").replace("\\", "/")
    keep = cmds.ls(selection=True, long=True) or []
    try:
        cmds.select(grp, replace=True)
        cmds.file(path, exportSelected=True, type="mayaAscii", shader=True,
                  constructionHistory=False, channels=True, constraints=False,
                  expressions=False, preserveReferences=False, force=True)
        rep.append(u"Exporté : %s" % path)
        if thumbnail:
            from jerem_toolbox.core import thumbnail as th
            if th.capture_node(grp, path[:-3] + ".png", 512):
                rep.append(u"Vignette : %s.png" % path[:-3])
    except RuntimeError as e:
        rep.append(u"Export impossible : %s" % e)
    finally:
        if keep:
            cmds.select([k for k in keep if cmds.objExists(k)], replace=True)
    return rep


# =========================================================================== UI
def show():
    from jerem_toolbox.core.qt import QtCore, QtWidgets
    from jerem_toolbox.ui.widgets import ToolDialog, button, label, recent_button, remember_recent, row

    class Ingest(ToolDialog):
        TOOL_ID = "ingest"
        DEFAULT_SIZE = (600, 680)

        def build(self, layout):
            self.setAcceptDrops(True)
            self.path = QtWidgets.QLineEdit()
            self.path.setPlaceholderText(u"Glisse ici un fichier .fbx / .obj / .abc / .usd / .zip "
                                         u"ou un dossier...")
            layout.addLayout(row(self.path, recent_button(self.path, "ingest_src"),
                                 button(u"Fichier...", self._pick_file, kind="flat"),
                                 button(u"Dossier...", self._pick_dir, kind="flat")))
            box = QtWidgets.QGroupBox(u"Étapes")
            g = QtWidgets.QGridLayout(box)
            self.opts = {}
            items = [("cameras_lights", u"Supprimer caméras et lights importées", True),
                     ("history", u"Supprimer l'historique", True),
                     ("clean", u"Nettoyer les noms + groupes vides", True),
                     ("uv_sets", u"Supprimer les UV sets vides", True),
                     ("to_origin", u"Poser à l'origine (pivot en bas)", True),
                     ("textures", u"Retrouver les textures", True),
                     ("shaders", u"Convertir en aiStandardSurface", True),
                     ("keep_old", u"Garder les anciens matériaux", False),
                     ("review", u"Vérifier les correspondances avant de convertir", False),
                     ("export", u"Exporter l'asset en .ma + vignette", False),
                     ("batch", u"PAR LOT : chaque zip / dossier / fichier du dossier = un asset", False)]
            for i, (k, text, val) in enumerate(items):
                cb = QtWidgets.QCheckBox(text)
                cb.setChecked(val)
                g.addWidget(cb, i // 2, i % 2)
                self.opts[k] = cb
            self.scale = QtWidgets.QComboBox()
            for t, v in SCALES:
                self.scale.addItem(t, v)
            self.scale.setToolTip(u"Auto : un asset de moins de 5 unités venant d'un FBX/OBJ "
                                  u"est considéré en mètres (x100).")
            self.opts["batch"].setToolTip(u"Glisse un DOSSIER qui contient plusieurs assets (zips, "
                                          u"fichiers ou sous-dossiers) : tout est ingéré et rangé côte "
                                          u"à côte. Un seul Ctrl+Z.")
            g.addWidget(label(u"Échelle", wrap=False), 6, 0)
            g.addWidget(self.scale, 6, 1)
            from jerem_toolbox.core import prefs as _prefs
            self.export_dir = QtWidgets.QLineEdit(_prefs.get("ingest_export_dir", "") or "")
            self.export_dir.setPlaceholderText(u"Dossier d'export des assets (.ma + vignette)")
            g.addLayout(row(self.export_dir, recent_button(self.export_dir, "ingest_export"),
                            button(u"...", self._pick_export, kind="flat",
                                                    tip=u"Choisir le dossier d'export")), 7, 0, 1, 2)
            layout.addWidget(box)
            from jerem_toolbox.ui.widgets import big_button
            layout.addWidget(big_button(u"IMPORTER PROPRE", self._run,
                                        tip=u"Un seul Ctrl+Z annule tout l'import."))
            self.report = QtWidgets.QTextBrowser()
            self.report.setStyleSheet("QTextBrowser{background:#262626;border:1px solid #4A4A4A;"
                                      "border-radius:4px;padding:6px;font-family:Consolas,monospace;}")
            layout.addWidget(self.report, 1)
            layout.addLayout(row(button(u"Scene Doctor sur l'asset", self._doctor, kind="flat"),
                                 button(u"Texture Manager", self._texman, kind="flat"), None))

        def dragEnterEvent(self, e):
            if e.mimeData().hasUrls():
                e.acceptProposedAction()

        def dropEvent(self, e):
            urls = e.mimeData().urls()
            if urls:
                p = urls[0].toLocalFile()
                self.path.setText(p)
                import os as _os
                if _os.path.isdir(p):
                    n = len(batch_sources(p))
                    if n > 1:
                        self.opts["batch"].setChecked(True)
                        self.status(u"Dossier avec %d assets : mode PAR LOT coché (décoche pour un seul "
                                    u"asset)." % n, "info")

        def _pick_file(self):
            p = cmds.fileDialog2(fileMode=1, caption=u"Asset à ingérer",
                                 fileFilter="3D (*.fbx *.obj *.abc *.usd *.usda *.usdc *.ma *.mb *.zip);;Tous (*.*)")
            if p:
                self.path.setText(p[0])

        def _pick_dir(self):
            p = cmds.fileDialog2(fileMode=3, caption=u"Dossier de l'asset")
            if p:
                self.path.setText(p[0])

        def _pick_export(self):
            p = cmds.fileDialog2(fileMode=3, caption=u"Dossier d'export des assets")
            if p:
                self.export_dir.setText(p[0])

        def _options(self):
            o = {k: cb.isChecked() for k, cb in self.opts.items()}
            o["scale"] = self.scale.currentData()
            if o.pop("export"):
                d = self.export_dir.text().strip()
                if not d:
                    self.status(u"Choisis le dossier d'export (ou décoche l'export).", "warn")
                    return None
                from jerem_toolbox.core import prefs as _prefs
                _prefs.set("ingest_export_dir", d)
                o["export_dir"] = d
            return o

        def _pick_model(self, root, models):
            """Plusieurs modeles dans la source : lequel ? (ou tous, un asset chacun)."""
            import os as _os
            from jerem_toolbox.core.qt import qexec
            from jerem_toolbox.ui import style as _style
            dlg = QtWidgets.QDialog(self)
            dlg.setWindowTitle(u"Plusieurs modèles trouvés")
            dlg.setStyleSheet(_style.QSS)
            dlg.setObjectName("jtbDialog")
            dlg.resize(560, 360)
            v = QtWidgets.QVBoxLayout(dlg)
            v.addWidget(label(u"La source contient %d modèles. Choisis celui à importer "
                              u"(le premier est le plus probable : format, taille)." % len(models), "dim"))
            lst = QtWidgets.QListWidget()
            for m in models:
                size = _os.path.getsize(m) / 1048576.0
                it = QtWidgets.QListWidgetItem(u"%s    (%s, %.1f Mo)" % (
                    _os.path.relpath(m, root), _os.path.splitext(m)[1][1:].upper(), size))
                it.setData(QtCore.Qt.UserRole, m)
                lst.addItem(it)
            lst.setCurrentRow(0)
            lst.itemDoubleClicked.connect(lambda *_: dlg.accept())
            v.addWidget(lst, 1)
            every = QtWidgets.QCheckBox(u"Importer TOUS ces modèles (un asset chacun, côte à côte)")
            v.addWidget(every)
            v.addLayout(row(None, button(u"Annuler", dlg.reject, kind="flat"),
                            button(u"Importer", dlg.accept, kind="primary")))
            if not qexec(dlg):
                return None
            if every.isChecked():
                return "all"
            return lst.currentItem().data(QtCore.Qt.UserRole) if lst.currentItem() else None

        def _run(self):
            import os as _os
            o = self._options()
            if o is None:
                return
            path = self.path.text().strip().strip('"')
            remember_recent("ingest_src", path)
            if o.get("export_dir"):
                remember_recent("ingest_export", o["export_dir"])
            batch = o.pop("batch")
            sources = None
            try:
                if batch:
                    if not _os.path.isdir(path):
                        self.status(u"Le mode PAR LOT attend un dossier.", "warn")
                        return
                    sources = batch_sources(path)
                    if not sources:
                        self.status(u"Aucun asset trouvé dans ce dossier.", "warn")
                        return
                else:
                    root, models = importable_models(path)
                    if len(models) > 1:
                        choice = self._pick_model(root, models)
                        if choice is None:
                            return
                        if choice == "all":
                            sources = [(path, m) for m in models]
                        else:
                            o["model"] = choice
            except Exception as e:
                self.status(u"%s" % e, "error")
                return
            QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.WaitCursor)
            try:
                if sources:
                    self._run_batch(sources, o)
                    return
                grp, rep = ingest(path, o)
                self.report.setPlainText("\n".join(rep))
                self.status(u"Ingest terminé : %s. Ctrl+Z annule tout." % short_name(grp), "ok")
                if o.get("review"):
                    QtWidgets.QApplication.restoreOverrideCursor()
                    self._review(o.get("export_dir"))
                    QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.WaitCursor)
            except Exception as e:
                self.report.setPlainText(u"ERREUR : %s" % e)
                self.status(u"Ingest arrêté : %s" % e, "error")
                import traceback
                traceback.print_exc()
            finally:
                QtWidgets.QApplication.restoreOverrideCursor()

        def _run_batch(self, sources, o):
            import os as _os
            self.report.clear()

            def on_item(i, n, res):
                src, grp, rep = res
                name = _os.path.basename(src[1] if isinstance(src, (tuple, list)) else src)
                self.report.append(u"[%d/%d] %s : %s" % (i + 1, n, name, short_name(grp) if grp else rep[-1]))
                self.status(u"Lot : %d / %d..." % (i + 1, n), "info")
                QtWidgets.QApplication.processEvents()

            results = ingest_batch(sources, o, on_item)
            ok = [r for r in results if r[1]]
            bad = [r for r in results if not r[1]]
            self.report.append(u"\n%d asset(s) ingéré(s), %d en erreur. Détail par asset dans le "
                               u"Script Editor." % (len(ok), len(bad)))
            for _src, _g, rep in results:
                print(u"\n".join(rep))
            self.status(u"Lot terminé : %d / %d. Ctrl+Z annule tout le lot." % (len(ok), len(results)),
                        "warn" if bad else "ok")

        def _review(self, export_dir=None):
            """Tableau materiau -> jeu de textures, modifiable avant conversion."""
            from jerem_toolbox.ui import style as _style
            sets = LAST.get("sets", {})
            plan = material_plan(LAST.get("meshes", []), sets)
            if not plan:
                self.status(u"Aucun matériau à convertir.", "info")
                return
            dlg = QtWidgets.QDialog(self)
            dlg.setWindowTitle(u"Vérifier les correspondances")
            dlg.setStyleSheet(_style.QSS)
            dlg.setObjectName("jtbDialog")
            dlg.resize(720, 420)
            v = QtWidgets.QVBoxLayout(dlg)
            v.addWidget(label(u"Pour chaque matériau importé, choisis le jeu de textures à utiliser. "
                              u"« auto » = proposition de l'outil.", "dim"))
            table = QtWidgets.QTableWidget(len(plan), 3)
            table.setHorizontalHeaderLabels([u"Matériau", u"Jeu de textures", u"Maps du jeu"])
            table.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Stretch)
            table.verticalHeader().setVisible(False)
            keys = sorted(sets.keys())
            combos = []
            for r, (sg, mat, key, how, kinds) in enumerate(plan):
                table.setItem(r, 0, QtWidgets.QTableWidgetItem(mat))
                cb = QtWidgets.QComboBox()
                cb.addItem(u"(aucune texture : couleur importée)", None)
                for k in keys:
                    cb.addItem((u"%s   ← auto (%s)" % (k, how)) if k == key else k, k)
                cb.setCurrentIndex(keys.index(key) + 1 if key in keys else 0)
                maps = QtWidgets.QTableWidgetItem(", ".join(kinds) or u"-")

                def upd(_i, cb=cb, it=maps):
                    k = cb.currentData()
                    it.setText(", ".join(sorted(sets.get(k, {}).keys())) if k else u"-")
                cb.currentIndexChanged.connect(upd)
                table.setCellWidget(r, 1, cb)
                table.setItem(r, 2, maps)
                combos.append((mat, cb))
            v.addWidget(table, 1)
            v.addLayout(row(None, button(u"Annuler (garder les matériaux importés)", dlg.reject, kind="flat"),
                            button(u"Convertir", dlg.accept, kind="primary")))
            from jerem_toolbox.core.qt import qexec
            if not qexec(dlg):
                return
            overrides = {mat: cb.currentData() for mat, cb in combos}
            rep = []
            with undo_chunk("ingestShaders"):
                convert_shaders(LAST["grp"], LAST["meshes"], sets, rep, LAST.get("keep_old"), overrides)
            if export_dir:
                rep += export_asset(LAST["grp"], export_dir, True)
            self.report.append("\n".join(rep))
            self.status(u"Shaders convertis selon ton choix. Ctrl+Z annule la conversion.", "ok")

        def _doctor(self):
            from jerem_toolbox import launcher
            launcher.run_tool("scene_doctor")

        def _texman(self):
            from jerem_toolbox import launcher
            launcher.run_tool("texture_manager")

    return Ingest.launch()
