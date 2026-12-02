# -*- coding: utf-8 -*-
"""
Smart Assign - mode UDIM : un materiau par tuile UDIM, assigne aux faces de la tuile.

    Texture d'un modele en UDIM, mais chaque tuile doit etre un shader A PART
    (lookdev par piece, variations, debug d'une tuile) :

        Rock_BaseColor.1001.png  Rock_Roughness.1001.png  Rock_Normal.1001.png
        Rock_BaseColor.1002.png  ...
        -> Rock_1001_MAT (faces dont les UV sont dans 0-1)
        -> Rock_1002_MAT (faces dont les UV sont dans 1-2) ...

Colorspaces : role devine par le nom (table de suffixes du Texture Manager),
nom reel lu dans la config OCIO de la scene. Normal -> aiNormalMap.
Un clic = un Ctrl+Z. [Reset] remet les shaders d'avant (memorises sur le mesh).
"""
from __future__ import division, print_function

import json
import math
import os
import re

TOOL = "Smart Assign (UDIM)"
UDIM_RE = re.compile(r"(?:^|[._])(1\d{3})(?=[._]|$)")
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".exr", ".tga", ".tx", ".hdr")
TAG = "jtbUdimTile"            # attribut pose sur chaque materiau cree
BACKUP = "jtbUdimBackup"       # attribut JSON pose sur le transform : assignations d'avant

# type de map -> (attribut aiStandardSurface, role colorspace, sortie)
SLOTS = {
    "basecolor": ("baseColor", "color", "outColor"),
    "roughness": ("specularRoughness", "data", "outAlpha"),
    "metalness": ("metalness", "data", "outAlpha"),
    "normal": ("normalCamera", "data", "outColor"),
    "emissive": ("emissionColor", "color", "outColor"),
    "opacity": ("opacity", "data", "outColor"),
}
TYPE_WORDS = (
    ("packed", ("aorm", "orm", "arm", "rma", "mra", "occlusionroughnessmetallic", "metallicroughness",
                "metalroughness", "roughnessmetallic")),
    ("basecolor", ("basecolor", "base_color", "albedo", "diffuse", "diff", "color", "col", "d", "bc", "c")),
    ("roughness", ("roughness", "rough", "rgh", "r")),
    ("metalness", ("metalness", "metallic", "metal", "mtl", "m")),
    ("normal", ("normal", "nrm", "nor", "n", "normalgl", "normal_opengl")),
    ("emissive", ("emissive", "emission", "emit", "e")),
    ("opacity", ("opacity", "alpha", "o")),
)


# ------------------------------------------------------------------ pur (teste)
def tile_of(u, v):
    """Tuile UDIM d'un point UV : 1001 + U + 10 * V."""
    return 1001 + int(math.floor(u)) + 10 * int(math.floor(v))


def map_type(stem):
    """Type de map d'apres le dernier mot reconnu du nom (sans la tuile)."""
    tokens = [t for t in re.split(r"[._\-\s]+", UDIM_RE.sub("", stem).lower()) if t]
    for tok in reversed(tokens):
        for kind, words in TYPE_WORDS:
            if tok in words:
                return kind
    return None


def scan_names(filenames):
    """{tuile: {type: nom_fichier}} + base commune (ex 'Rock')."""
    tiles = {}
    bases = {}
    for name in filenames:
        stem, ext = os.path.splitext(os.path.basename(name))
        if ext.lower() not in IMAGE_EXT:
            continue
        m = UDIM_RE.search(stem)
        kind = map_type(stem)
        if not m or not kind:
            continue
        tile = int(m.group(1))
        prev = tiles.setdefault(tile, {}).get(kind)
        # on garde l'image source (Arnold prend le .tx voisin tout seul)
        if prev is None or (prev.lower().endswith(".tx") and ext.lower() != ".tx"):
            tiles[tile][kind] = name
        base = re.split(r"[._\-]", stem)[0]
        bases[base] = bases.get(base, 0) + 1
    base = max(bases, key=bases.get) if bases else "UDIM"
    return tiles, base


# ------------------------------------------------------------------ Maya
def scan_folder(folder):
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return {}, "UDIM"
    tiles, base = scan_names(names)
    full = {t: {k: os.path.join(folder, f).replace("\\", "/") for k, f in maps.items()}
            for t, maps in tiles.items()}
    return full, base


def faces_by_tile(shape):
    """{tuile: [indices de faces]} d'apres le centre UV de chaque face (UV set courant)."""
    import maya.api.OpenMaya as om
    sl = om.MSelectionList()
    sl.add(shape)
    it = om.MItMeshPolygon(sl.getDagPath(0))
    out = {}
    while not it.isDone():
        try:
            us, vs = it.getUVs()
            tile = tile_of(sum(us) / len(us), sum(vs) / len(vs)) if len(us) else None
        except RuntimeError:
            tile = None
        if tile is not None:
            out.setdefault(tile, []).append(it.index())
        it.next()
    return out


def _backup(transform, shape):
    import maya.cmds as cmds
    if cmds.attributeQuery(BACKUP, node=transform, exists=True):
        return
    data = {}
    for sg in cmds.listConnections(shape, type="shadingEngine") or []:
        members = cmds.sets(sg, query=True) or []
        mine = [m for m in cmds.ls(members, long=True, flatten=False) or []
                if m.split(".")[0] in (shape, transform)]
        if mine:
            data[sg] = [m.split(".", 1)[1] if "." in m else "" for m in mine]
    cmds.addAttr(transform, longName=BACKUP, dataType="string")
    cmds.setAttr(transform + "." + BACKUP, json.dumps(data), type="string")


def _file(name, path, role):
    import maya.cmds as cmds
    from jerem_toolbox.core import colorspace
    f = cmds.shadingNode("file", asTexture=True, isColorManaged=True, name=name)
    p = cmds.shadingNode("place2dTexture", asUtility=True, name=name + "_p2d")
    for a in ("coverage", "translateFrame", "rotateFrame", "mirrorU", "mirrorV", "stagger",
              "wrapU", "wrapV", "repeatUV", "offset", "rotateUV", "noiseUV",
              "vertexUvOne", "vertexUvTwo", "vertexUvThree", "vertexCameraOne"):
        cmds.connectAttr("%s.%s" % (p, a), "%s.%s" % (f, a), force=True)
    cmds.connectAttr(p + ".outUV", f + ".uvCoord", force=True)
    cmds.connectAttr(p + ".outUvFilterSize", f + ".uvFilterSize", force=True)
    cmds.setAttr(f + ".fileTextureName", path, type="string")
    cs = colorspace.find(colorspace.color_role() if role == "color" else "raw")
    if cs:
        try:
            cmds.setAttr(f + ".ignoreColorSpaceFileRules", 1)
            cmds.setAttr(f + ".colorSpace", cs, type="string")
        except RuntimeError:
            pass
    if role == "data":
        cmds.setAttr(f + ".alphaIsLuminance", 1)
    return f, p


def build_material(name, tile, maps):
    """aiStandardSurface + textures de la tuile. Retourne le SG."""
    import maya.cmds as cmds
    from jerem_toolbox.core import nomenclature
    conv = nomenclature.load()
    mat = cmds.shadingNode("aiStandardSurface", asShader=True,
                           name="%s_%d%s" % (name, tile, conv["suffixes"]["material"] or "_SH"))
    sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True,
                   name=nomenclature.sg_name(mat, conv))
    cmds.connectAttr(mat + ".outColor", sg + ".surfaceShader", force=True)
    cmds.addAttr(mat, longName=TAG, attributeType="long")
    cmds.setAttr(mat + "." + TAG, tile)
    # la tuile est une image seule, mais ses faces ont des UV dans [n, n+1] :
    # wrap actif = l'image se repete, elle tombe donc juste sur la tuile.
    for kind, path in sorted(maps.items()):
        if kind == "packed":
            from jerem_toolbox.core import texmaps
            f, _p = _file("%s_%d_ORM" % (name, tile), path, "data")
            for ch, k in (texmaps.packed_layout(path) or {"G": "roughness", "B": "metalness"}).items():
                if k == "roughness" and "roughness" not in maps:
                    cmds.connectAttr("%s.outColor%s" % (f, ch), mat + ".specularRoughness", force=True)
                elif k == "metalness" and "metalness" not in maps:
                    cmds.connectAttr("%s.outColor%s" % (f, ch), mat + ".metalness", force=True)
            continue
        attr, role, out = SLOTS[kind]
        f, _p = _file("%s_%d_%s" % (name, tile, kind), path, role)
        if kind == "normal":
            nm = cmds.shadingNode("aiNormalMap", asUtility=True, name="%s_%d_normalMap" % (name, tile))
            cmds.connectAttr(f + ".outColor", nm + ".input", force=True)
            cmds.connectAttr(nm + ".outValue", mat + ".normalCamera", force=True)
        elif kind == "emissive":
            cmds.connectAttr(f + ".outColor", mat + ".emissionColor", force=True)
            cmds.setAttr(mat + ".emission", 1)
        else:
            cmds.connectAttr("%s.%s" % (f, out), "%s.%s" % (mat, attr), force=True)
    return sg


def assign(meshes, folder, name=None):
    """Cree un materiau par tuile et l'assigne aux faces. Retourne (tuiles, faces, sans_texture)."""
    from jerem_toolbox.core.maya_utils import ensure_arnold, mesh_shapes, undo_chunk, warn
    tiles, base = scan_folder(folder)
    if not tiles:
        warn(u"Aucune texture UDIM (nom.1001.ext) reconnue dans ce dossier.", TOOL)
        return 0, 0, []
    if not ensure_arnold():
        return 0, 0, []
    name = name or base
    made = {}
    n_faces = 0
    missing = set()
    with undo_chunk("smartAssignUdim"):
        for tr in meshes:
            for sh in mesh_shapes(tr):
                _backup(tr, sh)
                for tile, faces in sorted(faces_by_tile(sh).items()):
                    if tile not in tiles:
                        missing.add(tile)
                        continue
                    if tile not in made:
                        made[tile] = build_material(name, tile, tiles[tile])
                    from jerem_toolbox.core import shading
                    shading.force_assign(["%s.f[%d]" % (sh, f) for f in faces], made[tile])
                    n_faces += len(faces)
    return len(made), n_faces, sorted(missing)


def reset(meshes):
    """Remet les assignations d'avant et supprime les materiaux UDIM devenus inutiles."""
    import maya.cmds as cmds
    from jerem_toolbox.core.maya_utils import undo_chunk
    n = 0
    with undo_chunk("smartAssignReset"):
        for tr in meshes:
            if not cmds.attributeQuery(BACKUP, node=tr, exists=True):
                continue
            data = json.loads(cmds.getAttr(tr + "." + BACKUP) or "{}")
            restored = False
            for sg, comps in data.items():
                if not cmds.objExists(sg):
                    continue
                targets = [tr + "." + c if c else tr for c in comps]
                cmds.sets(targets, edit=True, forceElement=sg)
                restored = True
            if not restored:
                cmds.sets(tr, edit=True, forceElement="initialShadingGroup")
            cmds.deleteAttr(tr + "." + BACKUP)
            n += 1
        for mat in cmds.ls(type="aiStandardSurface") or []:
            if not cmds.attributeQuery(TAG, node=mat, exists=True):
                continue
            sgs = cmds.listConnections(mat + ".outColor", type="shadingEngine") or []
            if any(cmds.sets(sg, query=True) for sg in sgs):
                continue
            hist = cmds.listHistory(mat) or []
            doomed = [x for x in hist if cmds.nodeType(x) in ("file", "place2dTexture", "aiNormalMap")]
            cmds.delete(doomed + sgs + [mat])
    return n
