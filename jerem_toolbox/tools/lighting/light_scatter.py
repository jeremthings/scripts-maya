# -*- coding: utf-8 -*-
# -----------------------------------------------------------------------------
# Jerem Toolbox | Light Scatter
# Categorie : lighting    Lancement : show_ui()   (ou via la fenetre Toolbox)
# Origine   : LightScatterTool (hello1.txt)
# Integration : auto-lancement retire, chemins/prefixes studio neutralises,
#               logique d'origine conservee. Doc : docs/TOOLS.md#light-scatter
# -----------------------------------------------------------------------------
"""
LightScatterTool - Scatter de lumieres Arnold sur des meshes
Maya 2022+ (Python 3, module maya.api.OpenMaya)

Modes de scatter :
  - Centre       : 1 lumiere au centre du bounding box de chaque mesh
  - Surface      : N lumieres par mesh, reparties uniformement sur la surface
  - Vertices     : N lumieres par mesh, posees sur des vertices aleatoires

Modes de couleur :
  - Temperature  : gradient de temperature Kelvin (min -> max)
  - Gradient     : degrade entre 2 couleurs au choix
  - Palette      : 2 ou 3 couleurs uniques

Distribution de la couleur :
  - Aleatoire    : chaque lumiere tire sa valeur au hasard dans la range
  - Lineaire     : la couleur evolue le long d'un axe monde (X, Y ou Z)
  - Radiale      : la couleur evolue selon la distance au centre du scatter
  (en Lineaire/Radiale, la Palette forme des bandes de couleur)

Autres features :
  - Alignement sur les normales + offset, ranges d'orientation
  - Exposure / taille / samples aleatoires, seed reproductible
  - Densite en pourcentage, undo en un coup, "Supprimer le dernier scatter"
"""

import random
import bisect

import maya.cmds as cmds
import maya.api.OpenMaya as om2


# ---------------------------------------------------------------------------
# Etat du module
# ---------------------------------------------------------------------------
UI = {}
LAST_GROUPS = []
WINDOW_NAME = "lightScatterWin"


# ---------------------------------------------------------------------------
# Echantillonnage de mesh (API OpenMaya 2)
# ---------------------------------------------------------------------------
def _get_fn_mesh(mesh_transform):
    sel = om2.MSelectionList()
    sel.add(mesh_transform)
    dag = sel.getDagPath(0)
    dag.extendToShape()
    return om2.MFnMesh(dag)


def sample_surface(mesh_transform, count):
    """'count' tuples (position, normale) uniformes sur la surface (monde)."""
    fn = _get_fn_mesh(mesh_transform)
    points = fn.getPoints(om2.MSpace.kWorld)
    tri_counts, tri_verts = fn.getTriangles()

    triangles = []
    cumulative = []
    total_area = 0.0
    it = iter(tri_verts)
    for a, b, c in zip(it, it, it):
        pa, pb, pc = points[a], points[b], points[c]
        e1 = om2.MVector(pb - pa)
        e2 = om2.MVector(pc - pa)
        cross = e1 ^ e2
        area = cross.length() * 0.5
        if area <= 1e-9:
            continue
        total_area += area
        triangles.append((pa, pb, pc, cross.normalize()))
        cumulative.append(total_area)

    if not triangles:
        return []

    samples = []
    for _ in range(count):
        r = random.uniform(0.0, total_area)
        idx = min(bisect.bisect_left(cumulative, r), len(triangles) - 1)
        pa, pb, pc, normal = triangles[idx]

        r1 = random.random()
        r2 = random.random()
        if r1 + r2 > 1.0:
            r1 = 1.0 - r1
            r2 = 1.0 - r2
        pos = om2.MVector(pa) + (om2.MVector(pb) - om2.MVector(pa)) * r1 \
                              + (om2.MVector(pc) - om2.MVector(pa)) * r2
        samples.append((pos, om2.MVector(normal)))
    return samples


def sample_vertices(mesh_transform, count):
    """'count' tuples (position, normale) sur des vertices aleatoires."""
    fn = _get_fn_mesh(mesh_transform)
    points = fn.getPoints(om2.MSpace.kWorld)
    if not len(points):
        return []

    indices = list(range(len(points)))
    random.shuffle(indices)
    indices = indices[:min(count, len(points))]

    samples = []
    for i in indices:
        normal = fn.getVertexNormal(i, True, om2.MSpace.kWorld)
        samples.append((om2.MVector(points[i]), om2.MVector(normal)))
    return samples


def sample_center(mesh_transform):
    bb = cmds.exactWorldBoundingBox(mesh_transform)
    center = om2.MVector((bb[0] + bb[3]) / 2.0,
                         (bb[1] + bb[4]) / 2.0,
                         (bb[2] + bb[5]) / 2.0)
    return [(center, None)]


# ---------------------------------------------------------------------------
# Distribution de la couleur : calcul du parametre t (0..1) par lumiere
# ---------------------------------------------------------------------------
def compute_t_values(positions, distribution, axis_index, invert):
    """
    Retourne une liste de t (0..1), un par position.
    - random  : t aleatoire
    - linear  : t = position normalisee le long de l'axe monde choisi
    - radial  : t = distance normalisee au centroide de toutes les positions
    """
    n = len(positions)
    if n == 0:
        return []

    if distribution == "random":
        ts = [random.random() for _ in range(n)]

    elif distribution == "linear":
        vals = [p[axis_index] for p in positions]
        lo, hi = min(vals), max(vals)
        span = hi - lo
        if span < 1e-9:
            ts = [0.5] * n
        else:
            ts = [(v - lo) / span for v in vals]

    else:  # radial
        center = om2.MVector(0, 0, 0)
        for p in positions:
            center += p
        center /= float(n)
        dists = [(p - center).length() for p in positions]
        lo, hi = min(dists), max(dists)
        span = hi - lo
        if span < 1e-9:
            ts = [0.5] * n
        else:
            ts = [(d - lo) / span for d in dists]

    if invert:
        ts = [1.0 - t for t in ts]
    return ts


def lerp_color(c1, c2, t):
    return [c1[i] + (c2[i] - c1[i]) * t for i in range(3)]


def apply_color(shape, t, cs):
    """Applique temperature ou couleur sur le shape selon les settings cs."""
    if cs["color_mode"] == "temp":
        temp = cs["temp_min"] + (cs["temp_max"] - cs["temp_min"]) * t
        try:
            cmds.setAttr(shape + ".aiUseColorTemperature", True)
            cmds.setAttr(shape + ".aiColorTemperature", temp)
        except RuntimeError:
            pass
        return

    if cs["color_mode"] == "gradient":
        rgb = lerp_color(cs["grad_a"], cs["grad_b"], t)
    else:  # palette
        colors = cs["palette"]
        if cs["distribution"] == "random":
            rgb = random.choice(colors)
        else:
            # bandes de couleur le long du gradient
            idx = min(int(t * len(colors)), len(colors) - 1)
            rgb = colors[idx]

    try:
        cmds.setAttr(shape + ".aiUseColorTemperature", False)
    except RuntimeError:
        pass
    cmds.setAttr(shape + ".color", rgb[0], rgb[1], rgb[2], type="double3")


# ---------------------------------------------------------------------------
# Creation de lumiere
# ---------------------------------------------------------------------------
def create_light(light_type, ai_shape, base_name):
    shape = cmds.shadingNode(light_type, asLight=True, name=base_name + "Shape")
    parents = cmds.listRelatives(shape, parent=True, fullPath=True)
    transform = parents[0] if parents else shape
    transform = cmds.rename(transform, base_name)
    shape = cmds.listRelatives(transform, shapes=True, fullPath=True)[0]

    if light_type == "aiAreaLight" and ai_shape:
        try:
            cmds.setAttr(shape + ".aiTranslator", ai_shape, type="string")
        except RuntimeError:
            pass
    return transform, shape


def aim_along_normal(transform, normal):
    rot = cmds.angleBetween(euler=True, v1=(0.0, 0.0, -1.0),
                            v2=(normal.x, normal.y, normal.z))
    cmds.setAttr(transform + ".rotate", rot[0], rot[1], rot[2], type="double3")


# ---------------------------------------------------------------------------
# Lecture des valeurs UI
# ---------------------------------------------------------------------------
def read_settings():
    s = {}
    s["mode"] = cmds.radioCollection(UI["modeCollection"], q=True, sl=True)
    s["lights_per_mesh"] = max(1, cmds.intField(UI["countField"], q=True, v=True))

    lt = cmds.radioCollection(UI["typeCollection"], q=True, sl=True)
    if lt == "rbPoint":
        s["light_type"], s["ai_shape"] = "pointLight", None
    elif lt == "rbDisk":
        s["light_type"], s["ai_shape"] = "aiAreaLight", "disk"
    elif lt == "rbCylinder":
        s["light_type"], s["ai_shape"] = "aiAreaLight", "cylinder"
    else:
        s["light_type"], s["ai_shape"] = "aiAreaLight", "quad"

    s["align_normal"] = cmds.checkBox(UI["alignNormal"], q=True, v=True)
    s["offset"] = cmds.floatField(UI["offsetField"], q=True, v=True)

    s["base_rot"] = [cmds.floatField(UI["rotX"], q=True, v=True),
                     cmds.floatField(UI["rotY"], q=True, v=True),
                     cmds.floatField(UI["rotZ"], q=True, v=True)]
    s["rot_range"] = [(cmds.floatField(UI["rngXMin"], q=True, v=True),
                       cmds.floatField(UI["rngXMax"], q=True, v=True)),
                      (cmds.floatField(UI["rngYMin"], q=True, v=True),
                       cmds.floatField(UI["rngYMax"], q=True, v=True)),
                      (cmds.floatField(UI["rngZMin"], q=True, v=True),
                       cmds.floatField(UI["rngZMax"], q=True, v=True))]

    # --- couleur -----------------------------------------------------------
    cmode = cmds.radioCollection(UI["colorModeCollection"], q=True, sl=True)
    s["color_mode"] = {"rbColTemp": "temp",
                       "rbColGradient": "gradient",
                       "rbColPalette": "palette"}.get(cmode, "temp")

    dist = cmds.radioCollection(UI["distCollection"], q=True, sl=True)
    s["distribution"] = {"rbDistRandom": "random",
                         "rbDistLinear": "linear",
                         "rbDistRadial": "radial"}.get(dist, "random")

    s["axis_index"] = cmds.optionMenu(UI["axisMenu"], q=True, sl=True) - 1
    s["invert"] = cmds.checkBox(UI["invertGrad"], q=True, v=True)

    s["temp_min"] = cmds.floatField(UI["tempMin"], q=True, v=True)
    s["temp_max"] = cmds.floatField(UI["tempMax"], q=True, v=True)

    s["grad_a"] = cmds.colorSliderGrp(UI["gradA"], q=True, rgb=True)
    s["grad_b"] = cmds.colorSliderGrp(UI["gradB"], q=True, rgb=True)

    palette = [cmds.colorSliderGrp(UI["pal1"], q=True, rgb=True),
               cmds.colorSliderGrp(UI["pal2"], q=True, rgb=True)]
    if cmds.checkBox(UI["usePal3"], q=True, v=True):
        palette.append(cmds.colorSliderGrp(UI["pal3"], q=True, rgb=True))
    s["palette"] = palette

    # --- attributs ---------------------------------------------------------
    s["exposure"] = (cmds.floatField(UI["expMin"], q=True, v=True),
                     cmds.floatField(UI["expMax"], q=True, v=True))
    s["size"] = (cmds.floatField(UI["sizeMin"], q=True, v=True),
                 cmds.floatField(UI["sizeMax"], q=True, v=True))
    s["samples"] = cmds.intField(UI["samplesField"], q=True, v=True)

    s["keep_pct"] = cmds.floatSliderGrp(UI["keepSlider"], q=True, v=True)
    s["seed"] = cmds.intField(UI["seedField"], q=True, v=True)
    s["delete_meshes"] = cmds.checkBox(UI["deleteMeshes"], q=True, v=True)
    s["hide_meshes"] = cmds.checkBox(UI["hideMeshes"], q=True, v=True)
    return s


# ---------------------------------------------------------------------------
# Action principale
# ---------------------------------------------------------------------------
def do_scatter(*args, **kw):
    """kw settings = dict de réglages (fenêtre Qt, v0.16) ; sinon lus dans l'ancienne fenêtre cmds.
    Retourne le nombre de lumières créées."""
    selection = cmds.ls(sl=True, long=True, type="transform")
    meshes = [obj for obj in selection
              if cmds.listRelatives(obj, shapes=True, type="mesh")]

    if not meshes:
        cmds.warning("Selectionnez au moins un mesh.")
        return

    s = kw.get("settings") or read_settings()

    if s["seed"] >= 0:
        random.seed(s["seed"])

    # ------- 1) Collecte de tous les points d'abord ------------------------
    # (necessaire pour normaliser les gradients lineaire / radial sur
    #  l'ensemble du scatter, tous meshes confondus)
    all_samples = []   # (short_name, position, normale)
    for obj in meshes:
        short_name = obj.split("|")[-1].replace(":", "_")
        if s["mode"] == "modeSurface":
            samples = sample_surface(obj, s["lights_per_mesh"])
        elif s["mode"] == "modeVertices":
            samples = sample_vertices(obj, s["lights_per_mesh"])
        else:
            samples = sample_center(obj)

        for pos, normal in samples:
            if random.uniform(0.0, 100.0) > s["keep_pct"]:
                continue
            all_samples.append((short_name, pos, normal))

    if not all_samples:
        cmds.warning("Aucune lumiere a creer (pourcentage trop bas ?).")
        return

    # ------- 2) Parametre t (0..1) par lumiere pour la couleur --------------
    positions = [smp[1] for smp in all_samples]
    ts = compute_t_values(positions, s["distribution"],
                          s["axis_index"], s["invert"])

    # ------- 3) Creation ----------------------------------------------------
    cmds.undoInfo(openChunk=True)
    try:
        group = cmds.group(em=True, name="GRP_LightScatter_01")
        created = 0

        for (short_name, pos, normal), t in zip(all_samples, ts):
            base_name = "LGT_{}_01".format(short_name)
            transform, shape = create_light(s["light_type"],
                                            s["ai_shape"], base_name)

            # Position (+ offset le long de la normale)
            p = om2.MVector(pos)
            if normal is not None and s["offset"] != 0.0:
                p += normal * s["offset"]
            cmds.setAttr(transform + ".translate",
                         p.x, p.y, p.z, type="double3")

            # Orientation
            if s["align_normal"] and normal is not None:
                aim_along_normal(transform, normal)
                base = cmds.getAttr(transform + ".rotate")[0]
            else:
                base = s["base_rot"]
            rot = [base[i] + random.uniform(*s["rot_range"][i])
                   for i in range(3)]
            cmds.setAttr(transform + ".rotate",
                         rot[0], rot[1], rot[2], type="double3")

            # Taille
            size = random.uniform(*s["size"])
            if s["light_type"] == "pointLight":
                try:
                    cmds.setAttr(shape + ".aiRadius", size)
                except RuntimeError:
                    pass
            else:
                cmds.setAttr(transform + ".scale",
                             size, size, size, type="double3")

            # Couleur / temperature (pilotee par t)
            apply_color(shape, t, s)

            # Exposure + samples
            exposure = random.uniform(*s["exposure"])
            exp_attr = ".exposure" if s["light_type"] == "aiAreaLight" \
                       else ".aiExposure"
            try:
                cmds.setAttr(shape + exp_attr, exposure)
                cmds.setAttr(shape + ".aiSamples", s["samples"])
            except RuntimeError:
                pass

            cmds.parent(transform, group)
            created += 1

        # Nettoyage des meshes sources
        if s["delete_meshes"]:
            cmds.delete(meshes)
        elif s["hide_meshes"]:
            for obj in meshes:
                if cmds.objExists(obj):
                    cmds.setAttr(obj + ".visibility", 0)

        LAST_GROUPS.append(group)
        cmds.select(group)
        cmds.inViewMessage(
            amg="<hl>{}</hl> lumieres creees dans {}".format(created, group),
            pos="midCenter", fade=True)
        return created

    finally:
        cmds.undoInfo(closeChunk=True)


def delete_last(*args):
    while LAST_GROUPS:
        group = LAST_GROUPS.pop()
        if cmds.objExists(group):
            cmds.delete(group)
            cmds.inViewMessage(amg="{} supprime".format(group),
                               pos="midCenter", fade=True)
            return group
    cmds.warning("Aucun scatter a supprimer.")
    return None


def _exclusive_checkbox(changed, other, *args):
    if cmds.checkBox(UI[changed], q=True, v=True):
        cmds.checkBox(UI[other], e=True, v=False)


def _update_color_ui(*args):
    """Active/desactive les widgets selon le mode couleur et la distribution."""
    cmode = cmds.radioCollection(UI["colorModeCollection"], q=True, sl=True)
    dist = cmds.radioCollection(UI["distCollection"], q=True, sl=True)

    is_temp = (cmode == "rbColTemp")
    is_grad = (cmode == "rbColGradient")
    is_pal = (cmode == "rbColPalette")

    cmds.floatField(UI["tempMin"], e=True, enable=is_temp)
    cmds.floatField(UI["tempMax"], e=True, enable=is_temp)
    cmds.colorSliderGrp(UI["gradA"], e=True, enable=is_grad)
    cmds.colorSliderGrp(UI["gradB"], e=True, enable=is_grad)
    cmds.colorSliderGrp(UI["pal1"], e=True, enable=is_pal)
    cmds.colorSliderGrp(UI["pal2"], e=True, enable=is_pal)
    use3 = cmds.checkBox(UI["usePal3"], q=True, v=True)
    cmds.checkBox(UI["usePal3"], e=True, enable=is_pal)
    cmds.colorSliderGrp(UI["pal3"], e=True, enable=(is_pal and use3))

    cmds.optionMenu(UI["axisMenu"], e=True, enable=(dist == "rbDistLinear"))
    cmds.checkBox(UI["invertGrad"], e=True,
                  enable=(dist != "rbDistRandom"))


# ---------------------------------------------------------------------------
# Interface
# ---------------------------------------------------------------------------
def _min_max_row(label, key_min, key_max, val_min, val_max):
    cmds.rowLayout(numberOfColumns=3, columnWidth3=(140, 90, 90),
                   adjustableColumn=1)
    cmds.text(label=label, align="left")
    UI[key_min] = cmds.floatField(value=val_min, precision=2)
    UI[key_max] = cmds.floatField(value=val_max, precision=2)
    cmds.setParent("..")


def show_ui():
    """Ancienne fenêtre Maya (avant v0.16)."""
    if cmds.window(WINDOW_NAME, exists=True):
        cmds.deleteUI(WINDOW_NAME)

    window = cmds.window(WINDOW_NAME, title="Light Scatter Tool",
                         widthHeight=(380, 820), bgc=[0.2, 0.2, 0.2])
    cmds.scrollLayout(childResizable=True)
    cmds.columnLayout(adjustableColumn=True, rowSpacing=4,
                      columnOffset=("both", 8))

    # --- Mode de scatter -------------------------------------------------
    cmds.frameLayout(label="Mode de scatter", collapsable=True,
                     bgc=[0.15, 0.45, 0.45])
    cmds.columnLayout(adjustableColumn=True, rowSpacing=2)
    UI["modeCollection"] = cmds.radioCollection()
    cmds.radioButton("modeCenter", label="Centre des meshes (1 par mesh)")
    cmds.radioButton("modeSurface", label="Surface (aleatoire uniforme)",
                     select=True)
    cmds.radioButton("modeVertices", label="Vertices (aleatoires)")
    cmds.rowLayout(numberOfColumns=2, columnWidth2=(140, 90),
                   adjustableColumn=1)
    cmds.text(label="Lumieres par mesh :", align="left")
    UI["countField"] = cmds.intField(value=10, minValue=1)
    cmds.setParent("..")
    cmds.setParent("..")
    cmds.setParent("..")

    # --- Type de lumiere -------------------------------------------------
    cmds.frameLayout(label="Type de lumiere", collapsable=True,
                     bgc=[0.15, 0.45, 0.45])
    cmds.columnLayout(adjustableColumn=True)
    cmds.rowLayout(numberOfColumns=4)
    UI["typeCollection"] = cmds.radioCollection()
    cmds.radioButton("rbQuad", label="Area", select=True)
    cmds.radioButton("rbDisk", label="Disk")
    cmds.radioButton("rbCylinder", label="Cylindre")
    cmds.radioButton("rbPoint", label="Point")
    cmds.setParent("..")
    cmds.setParent("..")
    cmds.setParent("..")

    # --- Couleur ---------------------------------------------------------
    cmds.frameLayout(label="Couleur", collapsable=True,
                     bgc=[0.55, 0.35, 0.15])
    cmds.columnLayout(adjustableColumn=True, rowSpacing=2)

    cmds.text(label="Mode :", align="left")
    cmds.rowLayout(numberOfColumns=3)
    UI["colorModeCollection"] = cmds.radioCollection()
    cmds.radioButton("rbColTemp", label="Temperature", select=True,
                     changeCommand=_update_color_ui)
    cmds.radioButton("rbColGradient", label="Gradient",
                     changeCommand=_update_color_ui)
    cmds.radioButton("rbColPalette", label="Palette",
                     changeCommand=_update_color_ui)
    cmds.setParent("..")

    cmds.text(label="Distribution :", align="left")
    cmds.rowLayout(numberOfColumns=3)
    UI["distCollection"] = cmds.radioCollection()
    cmds.radioButton("rbDistRandom", label="Aleatoire", select=True,
                     changeCommand=_update_color_ui)
    cmds.radioButton("rbDistLinear", label="Lineaire",
                     changeCommand=_update_color_ui)
    cmds.radioButton("rbDistRadial", label="Radiale",
                     changeCommand=_update_color_ui)
    cmds.setParent("..")

    cmds.rowLayout(numberOfColumns=3, columnWidth3=(140, 90, 110),
                   adjustableColumn=1)
    cmds.text(label="Axe (lineaire) :", align="left")
    UI["axisMenu"] = cmds.optionMenu()
    cmds.menuItem(label="X")
    cmds.menuItem(label="Y")
    cmds.menuItem(label="Z")
    UI["invertGrad"] = cmds.checkBox(label="Inverser")
    cmds.setParent("..")

    cmds.separator(h=4, style="in")
    _min_max_row("Temperature (K) :", "tempMin", "tempMax", 2500, 8000)

    UI["gradA"] = cmds.colorSliderGrp(label="Couleur A",
                                      rgb=(1.0, 0.45, 0.15),
                                      columnWidth3=(70, 60, 160))
    UI["gradB"] = cmds.colorSliderGrp(label="Couleur B",
                                      rgb=(0.15, 0.45, 1.0),
                                      columnWidth3=(70, 60, 160))

    UI["pal1"] = cmds.colorSliderGrp(label="Palette 1",
                                     rgb=(1.0, 0.25, 0.35),
                                     columnWidth3=(70, 60, 160))
    UI["pal2"] = cmds.colorSliderGrp(label="Palette 2",
                                     rgb=(0.2, 0.9, 0.7),
                                     columnWidth3=(70, 60, 160))
    cmds.rowLayout(numberOfColumns=1)
    UI["usePal3"] = cmds.checkBox(label="Utiliser une 3e couleur",
                                  value=False,
                                  changeCommand=_update_color_ui)
    cmds.setParent("..")
    UI["pal3"] = cmds.colorSliderGrp(label="Palette 3",
                                     rgb=(0.7, 0.3, 1.0),
                                     columnWidth3=(70, 60, 160))
    cmds.setParent("..")
    cmds.setParent("..")

    # --- Orientation -----------------------------------------------------
    cmds.frameLayout(label="Orientation", collapsable=True, collapse=True,
                     bgc=[0.15, 0.45, 0.45])
    cmds.columnLayout(adjustableColumn=True, rowSpacing=2)
    UI["alignNormal"] = cmds.checkBox(
        label="Aligner sur la normale de la surface", value=True)
    cmds.rowLayout(numberOfColumns=2, columnWidth2=(140, 90),
                   adjustableColumn=1)
    cmds.text(label="Offset (normale) :", align="left")
    UI["offsetField"] = cmds.floatField(value=0.5, precision=2)
    cmds.setParent("..")

    cmds.rowLayout(numberOfColumns=4, columnWidth4=(80, 70, 70, 70),
                   adjustableColumn=1)
    cmds.text(label="Base XYZ :", align="left")
    UI["rotX"] = cmds.floatField(value=0)
    UI["rotY"] = cmds.floatField(value=0)
    UI["rotZ"] = cmds.floatField(value=0)
    cmds.setParent("..")

    _min_max_row("Range X :", "rngXMin", "rngXMax", 0, 0)
    _min_max_row("Range Y :", "rngYMin", "rngYMax", 0, 0)
    _min_max_row("Range Z :", "rngZMin", "rngZMax", 0, 0)
    cmds.setParent("..")
    cmds.setParent("..")

    # --- Attributs -------------------------------------------------------
    cmds.frameLayout(label="Attributs", collapsable=True,
                     bgc=[0.15, 0.45, 0.45])
    cmds.columnLayout(adjustableColumn=True, rowSpacing=2)
    _min_max_row("Exposure :", "expMin", "expMax", 1, 3)
    _min_max_row("Taille :", "sizeMin", "sizeMax", 0.2, 1.0)
    cmds.rowLayout(numberOfColumns=2, columnWidth2=(140, 90),
                   adjustableColumn=1)
    cmds.text(label="Samples :", align="left")
    UI["samplesField"] = cmds.intField(value=2, minValue=1)
    cmds.setParent("..")
    cmds.setParent("..")
    cmds.setParent("..")

    # --- Densite / options ----------------------------------------------
    cmds.frameLayout(label="Densite et options", collapsable=True,
                     bgc=[0.15, 0.45, 0.45])
    cmds.columnLayout(adjustableColumn=True, rowSpacing=2)
    cmds.text(label="Pourcentage de lumieres conservees :", align="left")
    UI["keepSlider"] = cmds.floatSliderGrp(
        field=True, minValue=0, maxValue=100, value=100)

    cmds.rowLayout(numberOfColumns=2, columnWidth2=(140, 90),
                   adjustableColumn=1)
    cmds.text(label="Seed (-1 = aleatoire) :", align="left")
    UI["seedField"] = cmds.intField(value=-1, minValue=-1)
    cmds.setParent("..")

    UI["deleteMeshes"] = cmds.checkBox(
        label="Supprimer les meshes sources",
        changeCommand=lambda *a: _exclusive_checkbox("deleteMeshes",
                                                     "hideMeshes"))
    UI["hideMeshes"] = cmds.checkBox(
        label="Cacher les meshes sources", value=False,
        changeCommand=lambda *a: _exclusive_checkbox("hideMeshes",
                                                     "deleteMeshes"))
    cmds.setParent("..")
    cmds.setParent("..")

    # --- Boutons ---------------------------------------------------------
    cmds.separator(h=8, style="none")
    cmds.button(label="SCATTER  LIGHTS", bgc=(1, 0.3, 0.5),
                command=do_scatter, height=50)
    cmds.button(label="Supprimer le dernier scatter", bgc=(0.4, 0.4, 0.4),
                command=delete_last, height=28)
    cmds.separator(h=8, style="none")

    cmds.showWindow(window)
    _update_color_ui()


# ---------------------------------------------------------------------------
# Fenêtre Qt au gabarit (v0.16)
# ---------------------------------------------------------------------------
DEFAULTS = {
    "mode": "modeSurface", "lights_per_mesh": 10, "light_type": "aiAreaLight", "ai_shape": "quad",
    "align_normal": True, "offset": 0.5, "base_rot": [0.0, 0.0, 0.0],
    "rot_range": [(0.0, 0.0), (0.0, 0.0), (0.0, 0.0)],
    "color_mode": "temp", "distribution": "random", "axis_index": 0, "invert": False,
    "temp_min": 2500.0, "temp_max": 8000.0,
    "grad_a": [1.0, 0.45, 0.15], "grad_b": [0.15, 0.45, 1.0],
    "palette": [[1.0, 0.25, 0.35], [0.2, 0.9, 0.7]],
    "exposure": (1.0, 3.0), "size": (0.2, 1.0), "samples": 2,
    "keep_pct": 100.0, "seed": -1, "delete_meshes": False, "hide_meshes": False,
}
MODES = [("modeSurface", u"Surface (au hasard, uniforme)"), ("modeVertices", u"Vertices (au hasard)"),
         ("modeCenter", u"Centre des meshes (1 par mesh)")]
TYPES = [(("aiAreaLight", "quad"), u"Area"), (("aiAreaLight", "disk"), u"Disk"),
         (("aiAreaLight", "cylinder"), u"Cylindre"), (("pointLight", None), u"Point")]
COLOR_MODES = [("temp", u"Température"), ("gradient", u"Dégradé A → B"), ("palette", u"Palette")]
DISTS = [("random", u"Au hasard"), ("linear", u"Linéaire (axe)"), ("radial", u"Radiale")]


def merged_settings(stored):
    """Réglages mémorisés complétés par les valeurs par défaut (pur, testé hors Maya)."""
    out = dict(DEFAULTS)
    for k, v in (stored or {}).items():
        if k in DEFAULTS:
            out[k] = v
    out["lights_per_mesh"] = max(1, int(out["lights_per_mesh"]))
    if out["delete_meshes"] and out["hide_meshes"]:
        out["hide_meshes"] = False
    return out


def show():
    """Point d'entree Toolbox : fenêtre Qt au gabarit (v0.16). L'ancienne reste : show_ui()."""
    from jerem_toolbox.core import prefs
    from jerem_toolbox.core.qt import QtGui, QtWidgets
    from jerem_toolbox.ui.widgets import ToolDialog, big_button, button, label, row

    def combo(items, current):
        c = QtWidgets.QComboBox()
        for key, text in items:
            c.addItem(text, key)
        for i, (key, _t) in enumerate(items):
            if key == current:
                c.setCurrentIndex(i)
        return c

    def dspin(v, lo=-100000.0, hi=100000.0, dec=2, step=0.1):
        w = QtWidgets.QDoubleSpinBox()
        w.setRange(lo, hi)
        w.setDecimals(dec)
        w.setSingleStep(step)
        w.setValue(float(v))
        return w

    class ColorBtn(QtWidgets.QPushButton):
        def __init__(self, rgb):
            super(ColorBtn, self).__init__()
            self.setFixedSize(46, 24)
            self.set_rgb(rgb)
            self.clicked.connect(self._pick)

        def set_rgb(self, rgb):
            self.rgb = [float(c) for c in rgb]
            self.setStyleSheet("QPushButton{background:rgb(%d,%d,%d);border:1px solid #666;border-radius:4px;}"
                               % tuple(int(max(0.0, min(1.0, c)) * 255) for c in self.rgb))

        def _pick(self):
            c = QtWidgets.QColorDialog.getColor(QtGui.QColor.fromRgbF(*self.rgb), self)
            if c.isValid():
                self.set_rgb((c.redF(), c.greenF(), c.blueF()))

    class LightScatter(ToolDialog):
        TOOL_ID = "light_scatter"
        DEFAULT_SIZE = (500, 640)

        def build(self, lay):
            st = merged_settings(prefs.get("light_scatter_settings", None))
            lay.addWidget(label(u"Sélectionne un ou plusieurs meshes : les lumières sont posées dessus, "
                                u"rangées dans un groupe GRP_LightScatter.", "faint"))
            form = QtWidgets.QFormLayout()
            form.setSpacing(8)
            self.mode = combo(MODES, st["mode"])
            self.count = QtWidgets.QSpinBox()
            self.count.setRange(1, 100000)
            self.count.setValue(st["lights_per_mesh"])
            form.addRow(u"Où", row(self.mode, label(u"par mesh", "dim", False), self.count))
            self.ltype = combo(TYPES, (st["light_type"], st["ai_shape"]))
            form.addRow(u"Lumière", self.ltype)
            self.cmode = combo(COLOR_MODES, st["color_mode"])
            self.dist = combo(DISTS, st["distribution"])
            form.addRow(u"Couleur", row(self.cmode, self.dist))
            # une ligne par mode de couleur (seule celle du mode choisi est visible)
            self.tmin = dspin(st["temp_min"], 1000, 40000, 0, 100)
            self.tmax = dspin(st["temp_max"], 1000, 40000, 0, 100)
            self.w_temp = QtWidgets.QWidget()
            self.w_temp.setLayout(row(label(u"de", "dim", False), self.tmin, label(u"à", "dim", False),
                                      self.tmax, label(u"K", "dim", False), None))
            self.ga, self.gb = ColorBtn(st["grad_a"]), ColorBtn(st["grad_b"])
            self.axis = QtWidgets.QComboBox()
            self.axis.addItems(["X", "Y", "Z"])
            self.axis.setCurrentIndex(int(st["axis_index"]))
            self.w_grad = QtWidgets.QWidget()
            self.w_grad.setLayout(row(label(u"A", "dim", False), self.ga, label(u"→  B", "dim", False), self.gb,
                                      None))
            pal = list(st["palette"]) + [[0.7, 0.3, 1.0]] * (3 - len(st["palette"]))
            self.p = [ColorBtn(c) for c in pal[:3]]
            self.use3 = QtWidgets.QCheckBox(u"3e couleur")
            self.use3.setChecked(len(st["palette"]) > 2)
            self.w_pal = QtWidgets.QWidget()
            self.w_pal.setLayout(row(self.p[0], self.p[1], self.use3, self.p[2], None))
            for w in (self.w_temp, self.w_grad, self.w_pal):
                w.layout().setContentsMargins(0, 0, 0, 0)
                form.addRow(u"", w)
            self.invert = QtWidgets.QCheckBox(u"Inverser")
            self.invert.setChecked(bool(st["invert"]))
            self.w_axis = QtWidgets.QWidget()
            self.w_axis.setLayout(row(label(u"Axe", "dim", False), self.axis, self.invert, None))
            self.w_axis.layout().setContentsMargins(0, 0, 0, 0)
            form.addRow(u"", self.w_axis)
            self.exp_min, self.exp_max = dspin(st["exposure"][0]), dspin(st["exposure"][1])
            form.addRow(u"Exposure", row(self.exp_min, label(u"à", "dim", False), self.exp_max))
            self.size_min, self.size_max = dspin(st["size"][0]), dspin(st["size"][1])
            form.addRow(u"Taille", row(self.size_min, label(u"à", "dim", False), self.size_max))
            lay.addLayout(form)
            lay.addWidget(big_button(u"SCATTER", self._go, tip=u"Pose les lumières. Un seul Ctrl+Z."))

            # réglages fins : repliés
            self.more_toggle = button(u"▸  Plus de réglages (orientation, densité, samples, meshes sources)",
                                      self._toggle_adv, kind="flat")
            lay.addWidget(self.more_toggle)
            self.adv = QtWidgets.QWidget()
            af = QtWidgets.QFormLayout(self.adv)
            af.setContentsMargins(0, 0, 0, 0)
            self.align = QtWidgets.QCheckBox(u"Aligner sur la normale de la surface")
            self.align.setChecked(bool(st["align_normal"]))
            self.offset = dspin(st["offset"])
            af.addRow(u"Orientation", row(self.align, None, label(u"décalage", "dim", False), self.offset))
            self.rot = [dspin(v, -360, 360, 1, 5) for v in st["base_rot"]]
            af.addRow(u"Rotation XYZ", row(*self.rot))
            self.rng = [(dspin(a, -360, 360, 1, 5), dspin(b, -360, 360, 1, 5)) for a, b in st["rot_range"]]
            for axis, (a, b) in zip("XYZ", self.rng):
                af.addRow(u"Hasard %s" % axis, row(a, label(u"à", "dim", False), b))
            self.samples = QtWidgets.QSpinBox()
            self.samples.setRange(1, 20)
            self.samples.setValue(int(st["samples"]))
            af.addRow(u"Samples", self.samples)
            self.keep = dspin(st["keep_pct"], 0, 100, 0, 5)
            self.keep.setSuffix(u" %")
            af.addRow(u"Gardées", self.keep)
            self.seed = QtWidgets.QSpinBox()
            self.seed.setRange(-1, 999999)
            self.seed.setValue(int(st["seed"]))
            self.seed.setToolTip(u"-1 = un nouveau hasard à chaque fois ; un nombre = toujours le même résultat.")
            af.addRow(u"Graine", self.seed)
            self.src = QtWidgets.QComboBox()
            self.src.addItems([u"Garder les meshes sources", u"Cacher les meshes sources",
                               u"Supprimer les meshes sources"])
            self.src.setCurrentIndex(2 if st["delete_meshes"] else 1 if st["hide_meshes"] else 0)
            af.addRow(u"Après", self.src)
            self.adv.hide()
            lay.addWidget(self.adv)
            lay.addStretch(1)
            self.add_more(u"Supprimer le dernier scatter", self._undo_last)
            self.add_more(u"Réglages par défaut", self._defaults, separator=True)
            for c in (self.cmode, self.dist):
                c.currentIndexChanged.connect(lambda *_: self._sync())
            self.use3.toggled.connect(lambda *_: self._sync())
            self._sync()

        def _toggle_adv(self):
            vis = not self.adv.isVisible()
            self.adv.setVisible(vis)
            self.more_toggle.setText((u"▾" if vis else u"▸") + self.more_toggle.text()[1:])

        def _sync(self):
            cm, d = self.cmode.currentData(), self.dist.currentData()
            self.w_temp.setVisible(cm == "temp")
            self.w_grad.setVisible(cm == "gradient")
            self.w_pal.setVisible(cm == "palette")
            self.p[2].setEnabled(self.use3.isChecked())
            self.w_axis.setVisible(d != "random")
            self.axis.setEnabled(d == "linear")

        def settings(self):
            lt, shape = self.ltype.currentData()
            pal = [self.p[0].rgb, self.p[1].rgb] + ([self.p[2].rgb] if self.use3.isChecked() else [])
            return {
                "mode": self.mode.currentData(), "lights_per_mesh": self.count.value(),
                "light_type": lt, "ai_shape": shape,
                "align_normal": self.align.isChecked(), "offset": self.offset.value(),
                "base_rot": [w.value() for w in self.rot],
                "rot_range": [(a.value(), b.value()) for a, b in self.rng],
                "color_mode": self.cmode.currentData(), "distribution": self.dist.currentData(),
                "axis_index": self.axis.currentIndex(), "invert": self.invert.isChecked(),
                "temp_min": self.tmin.value(), "temp_max": self.tmax.value(),
                "grad_a": self.ga.rgb, "grad_b": self.gb.rgb, "palette": pal,
                "exposure": (self.exp_min.value(), self.exp_max.value()),
                "size": (self.size_min.value(), self.size_max.value()), "samples": self.samples.value(),
                "keep_pct": self.keep.value(), "seed": self.seed.value(),
                "delete_meshes": self.src.currentIndex() == 2, "hide_meshes": self.src.currentIndex() == 1,
            }

        def _go(self):
            s = self.settings()
            prefs.set("light_scatter_settings", s)
            n = do_scatter(settings=s)
            if n:
                self.status(u"%d lumière(s) créée(s). Ctrl+Z pour annuler." % n, "ok")
            else:
                self.status(u"Rien de créé : sélectionne au moins un mesh (ou monte « Gardées »).", "warn")

        def _undo_last(self):
            g = delete_last()
            self.status(u"%s supprimé." % g if g else u"Aucun scatter à supprimer.", "ok" if g else "info")

        def _defaults(self):
            prefs.set("light_scatter_settings", None)
            self.status(u"Réglages par défaut : rouvre la fenêtre.", "info")

    return LightScatter.launch()
