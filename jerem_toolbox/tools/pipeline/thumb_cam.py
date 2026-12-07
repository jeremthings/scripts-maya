# -----------------------------------------------------------------------------
# Jerem Toolbox | Thumb Cam
# Categorie : pipeline    Lancement : launch()   (ou via la fenetre Toolbox)
# Origine   : THUMB CAM v1.4 + patchs v1.5 (hello3.txt)
# Integration : auto-lancement retire, chemins/prefixes studio neutralises,
#               logique d'origine conservee. Doc : docs/TOOLS.md#thumb-cam
# -----------------------------------------------------------------------------
# =============================================================================
# THUMB CAM v1.4
# Generateur de thumbnail carree d'asset pour Maya
# - rig camera automatique (pivot + camera enfant)
# - cadrage automatique exact sur les vertices, marge en % de chaque cote
# - rig de lumieres Arnold (skydome + key + rim, HDRI optionnel)
# - sortie jpg / png / exr / tif, resolution carree, dossier et nom au choix
# - rendu Arnold, capture viewport, turntable (Arnold ou viewport)
#
# Nouveautes v1.4 :
# - batch : une thumbnail par asset (enfants directs du groupe selectionne,
#   ou chaque objet si plusieurs sont selectionnes), chaque asset isole,
#   cadre et nomme d'apres son groupe, dans le dossier de sortie
#
# Nouveautes v1.3 :
# - render settings de la scene regles en permanence : Arnold + resolution carree
#   (512x512 par defaut), mis a jour quand on change le champ Resolution
# - la creation de la camera / des lumieres ne perd plus la selection
#   (avant : la camera etait selectionnee -> cadrage de toute la scene)
# - la cible est memorisee : deselectionner ne fait plus sauter le cadrage
# - cadrage exact sur les vertices (plus sur les coins de bbox) et silhouette
#   centree : padding 10 = exactement 10% de marge sur l'axe limitant
# - overscan viewport uniquement a l'affichage, force a 1.0 pendant rendu / capture
#
# Commentaires en francais sans accents (compatibilite encodage Maya).
# =============================================================================
import os
import sys
import math
import subprocess
from contextlib import contextmanager

import maya.cmds as cmds
import maya.mel as mel
import maya.api.OpenMaya as om


# -----------------------------------------------------------------------------
# CONSTANTES
# -----------------------------------------------------------------------------
VERSION    = "1.4"
WIN        = "thumbCamWin"
CAM_NAME   = "THUMB_cam"
PIV_NAME   = "THUMB_camPivot"
LIGHT_GRP  = "THUMB_lightRig_GRP"
SKY_TR     = "THUMB_sky"
KEY_TR     = "THUMB_key"
RIM_TR     = "THUMB_rim"
HDRI_NODE  = "THUMB_hdri"
SKY_SWITCH = "THUMB_skySwitch"
AIM_TMP    = "THUMB_aimTmp"
COMP_ATTR  = "thumbExpoComp"

# film gate carre : le FOV horizontal et vertical sont identiques
FILM_APERTURE = 1.417

# resolution par defaut (render settings)
RES_DEFAULT = 512

# padding : marge de chaque cote, en % de l'image
PAD_DEFAULT = 10.0
PAD_MAX     = 45.0

# overscan viewport (affichage seulement, remis a 1.0 pendant rendu / capture)
VIEW_OVERSCAN = 1.1

# nombre max de points utilises pour le cadrage (au dela : echantillonnage)
MAX_FIT_POINTS = 40000

# lumieres : (azimut relatif a la camera, elevation, taille en demi-diagonales)
KEY_SETUP = (40.0, 35.0, 1.5)
RIM_SETUP = (190.0, 25.0, 1.2)
RIM_EXPO_OFFSET = -1.5
LIGHT_DIST = 3.0

RAY_SLOTS = ("shadow", "diffuseReflection", "diffuseTransmission",
             "specularReflection", "specularTransmission", "volume")

UI = {}
# (Toolbox v0.23) fenetre Qt : quand elle est ouverte, _ui/_ui_set lisent et
# ecrivent ses widgets au lieu des controles cmds. Le moteur ne change pas.
QT = {"get": None, "set": None, "count": None}


def _qt_reset(*_):
    QT.update({"get": None, "set": None, "count": None})

# format : nom -> (imageFormat, aiTranslator Arnold, compression playblast)
IMG_FORMATS = {
    "jpg": (8,  "jpeg", "jpg"),
    "png": (32, "png",  "png"),
    "exr": (51, "exr",  "exr"),
    "tif": (3,  "tif",  "tif"),
}
FORMAT_ORDER = ("jpg", "png", "exr", "tif")
DISPLAY_FORMATS = ("jpg", "png", "tif")

# reglages restaures apres rendu (la resolution et le moteur restent, voulu)
GLOBAL_ATTRS = (
    ("defaultRenderGlobals.imageFormat", None),
    ("defaultRenderGlobals.imfPluginKey", "string"),
    ("defaultArnoldDriver.aiTranslator", "string"),
    ("defaultArnoldRenderOptions.AASamples", None),
    ("defaultArnoldRenderOptions.GIDiffuseSamples", None),
    ("defaultArnoldRenderOptions.GISpecularSamples", None),
)

PRESETS = (
    ("3/4 iso",   45.0, 30.0,   135.0, False),
    ("3/4 ortho", 45.0, 35.264,  85.0, True),
    ("Face",       0.0,  0.0,    85.0, False),
    ("Top",        0.0, 88.0,    85.0, False),
)

# cible memorisee et cache des points
_LAST_TARGETS = []
_FORCE_TARGETS = []     # rempli pendant le batch : prioritaire sur la selection
_PTS_CACHE = {"key": None, "pts": None}


# -----------------------------------------------------------------------------
# HELPERS BAS NIVEAU
# -----------------------------------------------------------------------------
def _set(attr, value, typ=None):
    """setAttr protege : ne plante jamais, retourne True si ecrit."""
    try:
        if not cmds.objExists(attr):
            return False
        if cmds.getAttr(attr, lock=True):
            return False
        if typ == "string":
            cmds.setAttr(attr, value, type="string")
        elif typ == "double3":
            cmds.setAttr(attr, value[0], value[1], value[2], type="double3")
        else:
            cmds.setAttr(attr, value)
        return True
    except Exception:
        return False


def _set_any(node, names, value, typ=None):
    for n in names:
        if _set(node + "." + n, value, typ):
            return True
    return False


def _get_attr(attr, default=None):
    try:
        if cmds.objExists(attr):
            return cmds.getAttr(attr)
    except Exception:
        pass
    return default


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _norm(v):
    l = math.sqrt(_dot(v, v))
    if l < 1e-9:
        return [0.0, 0.0, 1.0]
    return [v[0] / l, v[1] / l, v[2] / l]


def _wrap(angle):
    return ((angle + 180.0) % 360.0) - 180.0


def _bbox_info(bb):
    center = [(bb[0] + bb[3]) * 0.5, (bb[1] + bb[4]) * 0.5, (bb[2] + bb[5]) * 0.5]
    diag = math.sqrt((bb[3] - bb[0]) ** 2 + (bb[4] - bb[1]) ** 2 + (bb[5] - bb[2]) ** 2) * 0.5
    if diag < 1e-5:
        diag = 1.0
    return center, diag


def _shape_of(tr):
    if not cmds.objExists(tr):
        return None
    sh = cmds.listRelatives(tr, shapes=True, fullPath=True) or []
    return sh[0] if sh else None


@contextmanager
def _keep_selection():
    """createNode / camera / spaceLocator changent la selection : on la restaure."""
    sel = cmds.ls(sl=True, long=True) or []
    try:
        yield
    finally:
        try:
            if sel:
                cmds.select(sel, r=True)
            else:
                cmds.select(clear=True)
        except Exception:
            pass


# -----------------------------------------------------------------------------
# LECTURE / ECRITURE TOLERANTE DE L'INTERFACE
# -----------------------------------------------------------------------------
def _ui(key, cmd, default, **query):
    if QT["get"]:
        try:
            return QT["get"](key, default)
        except RuntimeError:    # fenetre Qt detruite sans closeEvent
            _qt_reset()
    ctrl = UI.get(key)
    if not ctrl:
        return default
    try:
        if not cmd(ctrl, exists=True):
            return default
        return cmd(ctrl, q=True, **query)
    except Exception:
        return default


def _ui_set(key, cmd, **edit):
    if QT["set"]:
        try:
            for v in edit.values():
                QT["set"](key, v)
            return
        except RuntimeError:
            _qt_reset()
    ctrl = UI.get(key)
    if not ctrl:
        return
    try:
        if cmd(ctrl, exists=True):
            cmd(ctrl, e=True, **edit)
    except Exception:
        pass


def _fval(key, default=0.0):
    return _ui(key, cmds.floatSliderGrp, default, value=True)


def _ival(key, default=0):
    return _ui(key, cmds.intFieldGrp, default, value1=True)


def _bval(key, default=False):
    return _ui(key, cmds.checkBox, default, value=True)


def _menu(key, default=""):
    return _ui(key, cmds.optionMenuGrp, default, value=True)


# -----------------------------------------------------------------------------
# RENDER SETTINGS (persistants)
# -----------------------------------------------------------------------------
def _load_mtoa():
    try:
        if not cmds.pluginInfo("mtoa", q=True, loaded=True):
            cmds.loadPlugin("mtoa")
        from mtoa.core import createOptions
        createOptions()
        return True
    except Exception:
        return False


def apply_render_settings(*_):
    """Render settings de la scene : Arnold + resolution carree. Reste en place."""
    if _load_mtoa():
        _set("defaultRenderGlobals.currentRenderer", "arnold", "string")
    res = max(16, int(_ival("res", RES_DEFAULT)))
    # ordre important : deverrouiller le ratio avant d'ecrire largeur / hauteur
    _set("defaultResolution.lockDeviceAspectRatio", 0)
    _set("defaultResolution.aspectLock", 0)
    _set("defaultResolution.width", res)
    _set("defaultResolution.height", res)
    _set("defaultResolution.pixelAspect", 1.0)
    _set("defaultResolution.deviceAspectRatio", 1.0)
    return res


# -----------------------------------------------------------------------------
# SCENE : CIBLES, BOUNDING BOX, POINTS
# -----------------------------------------------------------------------------
def _selected_shapes():
    """Shapes mesh / nurbs sous la selection (noeuds THUMB ignores)."""
    sel = [s for s in (cmds.ls(sl=True, long=True, objectsOnly=True) or [])
           if "THUMB_" not in s]
    shapes = []
    if sel:
        for typ in ("mesh", "nurbsSurface"):
            try:
                shapes += cmds.listRelatives(sel, ad=True, type=typ, f=True) or []
            except Exception:
                pass
        for s in sel:
            if cmds.nodeType(s) in ("mesh", "nurbsSurface"):
                shapes.append(s)
    return shapes


def get_targets(use_sel=True):
    """Shapes a cadrer : selection, sinon derniere cible memorisee, sinon toute la scene."""
    shapes = []
    if _FORCE_TARGETS:
        shapes = [s for s in _FORCE_TARGETS if cmds.objExists(s)]
    elif use_sel:
        shapes = _selected_shapes()
        if shapes:
            _LAST_TARGETS[:] = shapes
        else:
            shapes = [s for s in _LAST_TARGETS if cmds.objExists(s)]

    if not shapes:
        shapes = cmds.ls(type="mesh", long=True) or []
        shapes += cmds.ls(type="nurbsSurface", long=True) or []

    clean = []
    seen = set()
    for s in shapes:
        if s in seen or "THUMB_" in s:
            continue
        seen.add(s)
        try:
            if cmds.getAttr(s + ".intermediateObject"):
                continue
        except Exception:
            pass
        clean.append(s)

    if not clean:
        return []
    vis = cmds.ls(clean, visible=True, long=True) or []
    return vis if vis else clean


def get_bbox(targets):
    if targets:
        try:
            return list(cmds.exactWorldBoundingBox(targets))
        except Exception:
            pass
    return [-1.0, -1.0, -1.0, 1.0, 1.0, 1.0]


def _world_points(targets, bb):
    """Points monde des cibles (vertices / CVs), en cache tant que rien ne bouge."""
    key = (tuple(targets), tuple(round(v, 5) for v in bb))
    if _PTS_CACHE["key"] == key and _PTS_CACHE["pts"]:
        return _PTS_CACHE["pts"]

    pts = []
    for s in targets:
        try:
            sl = om.MSelectionList()
            sl.add(s)
            dag = sl.getDagPath(0)
            if dag.hasFn(om.MFn.kMesh):
                arr = om.MFnMesh(dag).getPoints(om.MSpace.kWorld)
            elif dag.hasFn(om.MFn.kNurbsSurface):
                arr = om.MFnNurbsSurface(dag).cvPositions(om.MSpace.kWorld)
            else:
                continue
            pts.extend((p.x, p.y, p.z) for p in arr)
        except Exception:
            pass

    if not pts:
        # fallback : coins de la bbox
        pts = [(bb[ix], bb[iy], bb[iz]) for ix in (0, 3) for iy in (1, 4) for iz in (2, 5)]
    elif len(pts) > MAX_FIT_POINTS:
        # echantillonnage + points extremes sur chaque axe monde
        step = int(math.ceil(len(pts) / float(MAX_FIT_POINTS)))
        extremes = []
        for i in range(3):
            extremes.append(min(pts, key=lambda p: p[i]))
            extremes.append(max(pts, key=lambda p: p[i]))
        pts = pts[::step] + extremes

    _PTS_CACHE["key"] = key
    _PTS_CACHE["pts"] = pts
    return pts


def _fit(pts, center, right, up, fwd, s):
    """Projette les points dans le repere camera.
    s = demi-ouverture utile (tan_half / P). Renvoie les bornes utiles au cadrage."""
    rx, ry, rz = right
    ux, uy, uz = up
    fx, fy, fz = fwd
    c0, c1, c2 = center
    big = 1e30
    ax = ay = -big
    bx = by = big
    xmin = ymin = zmin = big
    xmax = ymax = zmax = -big
    for (px, py, pz) in pts:
        vx = px - c0
        vy = py - c1
        vz = pz - c2
        x = vx * rx + vy * ry + vz * rz
        y = vx * ux + vy * uy + vz * uz
        z = vx * fx + vy * fy + vz * fz
        sz = s * z
        if x + sz > ax: ax = x + sz
        if x - sz < bx: bx = x - sz
        if y + sz > ay: ay = y + sz
        if y - sz < by: by = y - sz
        if x < xmin: xmin = x
        if x > xmax: xmax = x
        if y < ymin: ymin = y
        if y > ymax: ymax = y
        if z < zmin: zmin = z
        if z > zmax: zmax = z
    return dict(ax=ax, bx=bx, ay=ay, by=by, xmin=xmin, xmax=xmax,
                ymin=ymin, ymax=ymax, zmin=zmin, zmax=zmax)

# -----------------------------------------------------------------------------
# NOM D'ASSET ET CHEMIN DE SORTIE
# -----------------------------------------------------------------------------
def _clean_node_name(node):
    """Nom court sans namespace ni suffixe (_grp, _mesh, _GEO...)."""
    n = node.split("|")[-1].split(":")[-1]
    for suf in ("_GRP", "_grp", "_Grp", "_GEO", "_geo", "_ASSET", "_asset",
                "_MSH", "_msh", "_MESH", "_mesh", "_Mesh"):
        if n.endswith(suf) and len(n) > len(suf):
            n = n[:-len(suf)]
            break
    for bad in ("|", ":", "*", "?", "\"", "<", ">", "/", "\\"):
        n = n.replace(bad, "_")
    return n.strip()


def _cm_find(names, *mots):
    for n in names or []:
        if all(m.lower() in n.lower() for m in mots):
            return n
    return None


# -----------------------------------------------------------------------------
# ESPACE COULEUR DE SORTIE (menu)
# -----------------------------------------------------------------------------
CM_OPT = "thumbCam_outputCS"
CM_VIEWPORT = "Comme le viewport"
CM_RAW = "Aucun (lineaire brut)"


def _cm_q(**kw):
    try:
        return cmds.colorManagementPrefs(q=True, **kw) or []
    except Exception:
        return []


def _cm_choices():
    items = [CM_VIEWPORT]
    for v in _cm_q(viewTransformNames=True):
        items.append("Vue : " + v)
    for s in _cm_q(inputSpaceNames=True):
        items.append("Espace : " + s)
    items.append(CM_RAW)
    return items


def _cm_set(target, **kw):
    for k, v in kw.items():
        try:
            cmds.colorManagementPrefs(e=True, outputTarget=target, **{k: v})
        except Exception as e:
            print("THUMB CAM : %s / %s ignore (%s)" % (target, k, e))


def _cm_choix():
    # lit le menu si la fenetre existe, sinon le dernier choix memorise
    if QT["get"]:
        try:
            v = QT["get"]("outCS", "")
        except RuntimeError:
            v = _qt_reset()
        if v:
            return v
    try:
        if UI.get("outCS") and cmds.optionMenu(UI["outCS"], exists=True):
            return cmds.optionMenu(UI["outCS"], q=True, value=True)
    except Exception:
        pass
    if cmds.optionVar(exists=CM_OPT):
        return cmds.optionVar(q=CM_OPT)
    return CM_VIEWPORT


def _cm_aces(*_):
    # applique l espace couleur de sortie choisi dans le menu
    choix = _cm_choix()
    cmds.optionVar(sv=(CM_OPT, choix))
    try:
        cmds.colorManagementPrefs(e=True, cmEnabled=True)
    except Exception:
        pass
    for target in ("renderer", "playblast"):
        if choix == CM_RAW:
            _cm_set(target, outputTransformEnabled=False)
            continue
        _cm_set(target, outputTransformEnabled=True)
        if choix == CM_VIEWPORT:
            _cm_set(target, outputUseViewTransform=True)
        elif choix.startswith("Vue : "):
            _cm_set(target, outputUseViewTransform=False)
            _cm_set(target, outputTransformUseColorConversion=False)
            _cm_set(target, outputTransformName=choix[len("Vue : "):])
        elif choix.startswith("Espace : "):
            _cm_set(target, outputUseViewTransform=False)
            _cm_set(target, outputTransformUseColorConversion=True)
            _cm_set(target, outputTransformName=choix[len("Espace : "):])
    print("THUMB CAM : sortie couleur = %s" % choix)
    return choix


def asset_name():
    node = None
    for s in cmds.ls(sl=True, long=True, objectsOnly=True) or []:
        if "THUMB_" in s:
            continue
        if not cmds.ls(s, transforms=True):
            par = cmds.listRelatives(s, parent=True, fullPath=True) or []
            if not par:
                continue
            s = par[0]
        node = s
        break

    if not node:
        t = get_targets(False)
        if t:
            full = cmds.ls(t[0], long=True)
            if full:
                node = "|" + full[0].strip("|").split("|")[0]

    if node:
        n = _clean_node_name(node)
        if n:
            return n

    scene = cmds.file(q=True, sn=True, shn=True)
    return os.path.splitext(scene)[0] if scene else "asset"


def refresh_name(*_):
    _ui_set("name", cmds.textFieldGrp, text=asset_name())


def _sel_changed_job():
    try:
        if _bval("autoName", False):
            refresh_name()
    except Exception:
        pass

def cur_format():
    fmt = _menu("fmt", "jpg")
    return fmt if fmt in IMG_FORMATS else "jpg"


def _out_folder():
    folder = (_ui("dir", cmds.textFieldButtonGrp, "", text=True) or "").strip()
    if folder:
        folder = os.path.expandvars(os.path.expanduser(folder))
    else:
        folder = os.path.join(cmds.workspace(q=True, rd=True), "images")
    return os.path.normpath(folder)


def _out_name():
    if _bval("autoName", True):
        name = asset_name()
        _ui_set("name", cmds.textFieldGrp, text=name)
    else:
        name = (_ui("name", cmds.textFieldGrp, "", text=True) or "").strip() or asset_name()
    for bad in ("|", ":", "*", "?", "\"", "<", ">", "/", "\\"):
        name = name.replace(bad, "_")
    return name.strip() or "asset"


def out_path(suffix="", name=None):
    folder = _out_folder()
    if name is None:
        name = _out_name()
    if not os.path.isdir(folder):
        try:
            os.makedirs(folder)
        except Exception as e:
            cmds.warning("Impossible de creer le dossier : %s" % e)
    path = os.path.join(folder, name + suffix + "." + cur_format())
    return path.replace("\\", "/")


# -----------------------------------------------------------------------------
# RIG CAMERA
# -----------------------------------------------------------------------------
def _cam_shape():
    if not cmds.objExists(CAM_NAME):
        return None
    sh = cmds.listRelatives(CAM_NAME, shapes=True, type="camera", fullPath=True) or []
    return sh[0] if sh else None


def build_camera(*_):
    """Cree le rig camera s'il n'existe pas, regle les render settings, cadre."""
    if cmds.objExists(CAM_NAME) and not _cam_shape():
        cmds.warning("THUMB CAM : '%s' existe mais n'est pas une camera, renomme-le." % CAM_NAME)
        return None, None, None

    # on memorise la cible AVANT de creer quoi que ce soit
    get_targets(_bval("useSel", True))

    with _keep_selection():
        if cmds.objExists(PIV_NAME):
            piv = PIV_NAME
        else:
            piv = cmds.createNode("transform", name=PIV_NAME)

        if not cmds.objExists(CAM_NAME):
            cam = cmds.camera()[0]
            cam = cmds.rename(cam, CAM_NAME)
            cmds.parent(cam, piv)
        else:
            par = cmds.listRelatives(CAM_NAME, parent=True) or []
            if not par or par[0] != PIV_NAME:
                cmds.parent(CAM_NAME, piv)

    cam = CAM_NAME
    shp = _cam_shape()

    _set(piv + ".rotateOrder", 0)
    _set(cam + ".rotateOrder", 0)

    # film gate carre, aucune deformation d'objectif
    _set(shp + ".horizontalFilmAperture", FILM_APERTURE)
    _set(shp + ".verticalFilmAperture", FILM_APERTURE)
    for a, v in (("lensSqueezeRatio", 1.0), ("cameraScale", 1.0), ("preScale", 1.0),
                 ("postScale", 1.0), ("horizontalFilmOffset", 0.0),
                 ("verticalFilmOffset", 0.0), ("filmTranslateH", 0.0),
                 ("filmTranslateV", 0.0)):
        _set(shp + "." + a, v)
    _set(shp + ".filmFit", 3)
    _set(shp + ".overscan", VIEW_OVERSCAN)
    _set(shp + ".displayResolution", 1)
    _set(shp + ".displayGateMask", 1)
    _set(shp + ".displayFilmGate", 0)
    _set(shp + ".renderable", 1)

    apply_render_settings()
    update_camera()
    look_through()
    link_lights()
    print("THUMB CAM : rig camera pret (%s / %s)" % (PIV_NAME, CAM_NAME))
    return piv, cam, shp


def _ensure_camera():
    if not _cam_shape() or not cmds.objExists(PIV_NAME):
        build_camera()
    return _cam_shape()


def update_camera(az=None):
    """Oriente la camera puis la place pour que l'asset tienne exactement dans le
    cadre avec pad % de marge de chaque cote (sur l'axe limitant)."""
    shp = _cam_shape()
    if not shp or not cmds.objExists(PIV_NAME):
        return None, None, None
    piv, cam = PIV_NAME, CAM_NAME

    if az is None:
        az = _fval("az", 45.0)
    elev  = _fval("elev", 30.0)
    roll  = _fval("roll", 0.0)
    focal = max(1.0, _fval("focal", 85.0))
    pad   = min(PAD_MAX, max(0.0, _fval("pad", PAD_DEFAULT)))
    ortho = _bval("ortho", False)

    targets = get_targets(_bval("useSel", True))
    bb = get_bbox(targets)
    center, diag = _bbox_info(bb)
    pts = _world_points(targets, bb)

    # orientation : pivot au centre, azimut sur Y, elevation sur X
    cmds.xform(piv, ws=True, t=center)
    _set(piv + ".rotateX", -elev)
    _set(piv + ".rotateY", az)
    _set(piv + ".rotateZ", 0.0)
    _set(cam + ".rotateX", 0.0)
    _set(cam + ".rotateY", 0.0)
    _set(cam + ".rotateZ", roll)
    _set(shp + ".focalLength", focal)
    _set(shp + ".orthographic", 1 if ortho else 0)

    # axes camera (roll inclus) et axes du pivot, en monde
    m = cmds.xform(cam, q=True, ws=True, matrix=True)
    right = _norm(m[0:3])
    up    = _norm(m[4:7])
    fwd   = _norm(m[8:11])          # du sujet vers la camera
    pm = cmds.xform(piv, q=True, ws=True, matrix=True)
    p_right = _norm(pm[0:3])
    p_up    = _norm(pm[4:7])

    # pad % de chaque cote -> l'asset occupe 1/P du cadre
    P = 1.0 / (1.0 - 2.0 * pad / 100.0)
    tan_half = (FILM_APERTURE * 25.4 * 0.5) / focal
    s = tan_half / P

    f = _fit(pts, center, right, up, fwd, s)

    if ortho:
        ox = (f["xmin"] + f["xmax"]) * 0.5
        oy = (f["ymin"] + f["ymax"]) * 0.5
        extent = max(f["xmax"] - f["xmin"], f["ymax"] - f["ymin"], 1e-4)
        _set(shp + ".orthographicWidth", extent * P)
        dist = f["zmax"] + diag
    else:
        # camera en (ox, oy, D) : un point (x, y, z) se projette en (x - ox) / (D - z).
        # |projection| <= s pour tous les points <=> D >= (A - B) / 2s, ox = (A + B) / 2
        ox = (f["ax"] + f["bx"]) * 0.5
        oy = (f["ay"] + f["by"]) * 0.5
        dist = max(f["ax"] - f["bx"], f["ay"] - f["by"]) / (2.0 * s)
        dist = max(dist, f["zmax"] + diag * 0.01)

    # decalage lateral (centre la silhouette) exprime dans l'espace du pivot
    off = [ox * right[i] + oy * up[i] for i in range(3)]
    _set(cam + ".translateX", _dot(off, p_right))
    _set(cam + ".translateY", _dot(off, p_up))
    _set(cam + ".translateZ", dist)

    # plans de clipping : profondeur des points = dist - z
    near = max((dist - f["zmax"]) * 0.5, dist * 1e-4, 1e-4)
    far  = (dist - f["zmin"]) * 2.0 + diag
    _set(shp + ".nearClipPlane", near)
    _set(shp + ".farClipPlane", far)

    return piv, cam, shp


def reframe(*_):
    if not _cam_shape():
        build_camera()
    else:
        _PTS_CACHE["key"] = None      # force la relecture des points
        update_camera()


def _model_panel():
    try:
        p = cmds.getPanel(withFocus=True)
        if p and cmds.getPanel(typeOf=p) == "modelPanel":
            return p
        for p in cmds.getPanel(visiblePanels=True) or []:
            if cmds.getPanel(typeOf=p) == "modelPanel":
                return p
        panels = cmds.getPanel(type="modelPanel") or []
        return panels[0] if panels else None
    except Exception:
        return None


def look_through(*_):
    if not cmds.objExists(CAM_NAME):
        return None
    panel = _model_panel()
    if not panel:
        cmds.warning("THUMB CAM : aucun viewport disponible.")
        return None
    try:
        cmds.modelPanel(panel, e=True, camera=CAM_NAME)
    except Exception as e:
        cmds.warning("Impossible de regarder dans la camera : %s" % e)
    return panel


def delete_rig(*_):
    for n in (LIGHT_GRP, PIV_NAME, CAM_NAME, AIM_TMP, HDRI_NODE, SKY_SWITCH):
        if cmds.objExists(n):
            try:
                cmds.delete(n)
            except Exception:
                pass
    rest = cmds.ls("THUMB_*") or []
    if rest:
        try:
            cmds.delete(rest)
        except Exception:
            pass
    print("THUMB CAM : rig supprime.")


# -----------------------------------------------------------------------------
# RIG DE LUMIERES ARNOLD
# -----------------------------------------------------------------------------
def _make_light(ltype, name, parent):
    sh = cmds.createNode(ltype)
    tr = cmds.listRelatives(sh, parent=True, fullPath=True)[0]
    tr = cmds.rename(tr, name)
    sh = cmds.listRelatives(tr, shapes=True, fullPath=True)[0]
    cmds.rename(sh, name + "Shape")
    tr = cmds.parent(tr, parent, relative=True)[0]
    try:
        cmds.sets(tr, add="defaultLightSet")
    except Exception:
        pass
    return tr, _shape_of(tr)


def _aim_at(node, target_pos):
    if cmds.objExists(AIM_TMP):
        cmds.delete(AIM_TMP)
    loc = cmds.spaceLocator(name=AIM_TMP)[0]
    cmds.xform(loc, ws=True, t=target_pos)
    try:
        con = cmds.aimConstraint(loc, node, aimVector=(0, 0, -1), upVector=(0, 1, 0),
                                 worldUpType="scene")
        cmds.delete(con)
    finally:
        if cmds.objExists(loc):
            cmds.delete(loc)


def _make_sky_switch(sky_sh):
    try:
        sw = cmds.shadingNode("aiRaySwitch", asUtility=True, name=SKY_SWITCH)
    except Exception:
        return None
    ok = all(cmds.attributeQuery(a, node=sw, exists=True)
             for a in ("camera", "diffuseReflection", "outColor"))
    if ok:
        for slot in RAY_SLOTS:
            _set(sw + "." + slot, (1.0, 1.0, 1.0), "double3")
        try:
            cmds.connectAttr(sw + ".outColor", sky_sh + ".color", force=True)
        except Exception:
            ok = False
    if not ok:
        try:
            cmds.delete(sw)
        except Exception:
            pass
        return None
    return sw


def build_lights(*_):
    if not _load_mtoa():
        cmds.warning("MtoA introuvable : rig de lumieres annule.")
        return

    for n in (LIGHT_GRP, HDRI_NODE, SKY_SWITCH):
        if cmds.objExists(n):
            cmds.delete(n)

    center, diag = _bbox_info(get_bbox(get_targets(_bval("useSel", True))))
    d  = diag * LIGHT_DIST
    az = _fval("az", 45.0)
    hdri = (_ui("hdri", cmds.textFieldButtonGrp, "", text=True) or "").strip()
    hdri = os.path.expandvars(os.path.expanduser(hdri)) if hdri else ""

    with _keep_selection():
        grp = cmds.createNode("transform", name=LIGHT_GRP)
        cmds.xform(grp, ws=True, t=center)
        _set(grp + ".rotateY", az)
        cmds.addAttr(grp, longName=COMP_ATTR, attributeType="double",
                     defaultValue=2.0 * math.log(d, 2))

        sky_tr, sky_sh = _make_light("aiSkyDomeLight", SKY_TR, grp)
        _set_any(sky_sh, ("camera", "aiCamera"), 0.0)
        _set_any(sky_sh, ("aiSamples", "samples"), 3)

        if hdri:
            if os.path.isfile(hdri):
                img = cmds.shadingNode("aiImage", asTexture=True, name=HDRI_NODE)
                _set(img + ".filename", hdri, "string")
                try:
                    cmds.connectAttr(img + ".outColor", sky_sh + ".color", force=True)
                except Exception as e:
                    cmds.warning("Branchement HDRI impossible : %s" % e)
            else:
                cmds.warning("HDRI introuvable : %s" % hdri)
        elif not _make_sky_switch(sky_sh):
            print("THUMB CAM : aiRaySwitch indisponible, la couleur de fond teintera l'eclairage.")

        for name, setup in ((KEY_TR, KEY_SETUP), (RIM_TR, RIM_SETUP)):
            a_rel, el, size = setup
            tr, sh = _make_light("aiAreaLight", name, grp)
            a = math.radians(a_rel)
            e = math.radians(el)
            cmds.setAttr(tr + ".translate",
                         d * math.cos(e) * math.sin(a),
                         d * math.sin(e),
                         d * math.cos(e) * math.cos(a))
            _aim_at(tr, center)
            sz = diag * size
            cmds.setAttr(tr + ".scale", sz, sz, sz)
            _set(sh + ".intensity", 1.0)
            _set_any(sh, ("aiSamples", "samples"), 2)
            _set_any(sh, ("normalize", "aiNormalize"), 1)

    link_lights()
    update_light_levels()
    print("THUMB CAM : rig de lumieres cree (%s)." % LIGHT_GRP)


def link_lights(*_):
    if not cmds.objExists(LIGHT_GRP) or not cmds.objExists(PIV_NAME):
        return
    follow = _bval("followCam", True)
    for a in ("translate", "rotateY"):
        src = PIV_NAME + "." + a
        dst = LIGHT_GRP + "." + a
        try:
            linked = cmds.isConnected(src, dst)
            if follow and not linked:
                cmds.connectAttr(src, dst, force=True)
            elif not follow and linked:
                cmds.disconnectAttr(src, dst)
        except Exception as e:
            cmds.warning("THUMB CAM : liaison lumieres / camera impossible : %s" % e)


def update_light_levels(*_):
    if not cmds.objExists(LIGHT_GRP):
        return
    comp = _get_attr(LIGHT_GRP + "." + COMP_ATTR, 0.0) or 0.0
    expo = _fval("expo", 1.0)
    key_sh = _shape_of(KEY_TR)
    rim_sh = _shape_of(RIM_TR)
    sky_sh = _shape_of(SKY_TR)
    if key_sh:
        _set_any(key_sh, ("exposure", "aiExposure"), expo + comp)
    if rim_sh:
        _set_any(rim_sh, ("exposure", "aiExposure"), expo + RIM_EXPO_OFFSET + comp)
    if sky_sh:
        _set(sky_sh + ".intensity", _fval("skyInt", 0.8))
    apply_background()


def apply_background(*_):
    sky_sh = _shape_of(SKY_TR)
    if not sky_sh:
        return
    on = _bval("bg", True) or cur_format() == "jpg"
    _set_any(sky_sh, ("camera", "aiCamera"), 1.0 if on else 0.0)
    col = _ui("bgCol", cmds.colorSliderGrp, [0.18, 0.18, 0.18], rgbValue=True) or [0.18, 0.18, 0.18]
    if cmds.objExists(SKY_SWITCH):
        inten = max(1e-3, float(_get_attr(sky_sh + ".intensity", 1.0) or 1.0))
        _set(SKY_SWITCH + ".camera", [c / inten for c in col], "double3")
    elif not (cmds.listConnections(sky_sh + ".color", s=True, d=False) or []):
        _set(sky_sh + ".color", col if on else (1.0, 1.0, 1.0), "double3")


# -----------------------------------------------------------------------------
# RENDU
# -----------------------------------------------------------------------------
def _snapshot_globals():
    snap = []
    for attr, typ in GLOBAL_ATTRS:
        try:
            if cmds.objExists(attr):
                v = cmds.getAttr(attr)
                if typ == "string" and v is None:
                    v = ""
                snap.append((attr, v, typ))
        except Exception:
            pass
    return snap


def _restore_globals(snap):
    for attr, v, typ in snap:
        _set(attr, v, typ)


def setup_globals(samples, fmt):
    """Format d'image et qualite Arnold (la resolution est geree a part)."""
    code, translator, _ = IMG_FORMATS.get(fmt, IMG_FORMATS["jpg"])
    _set("defaultRenderGlobals.imageFormat", code)
    if code == 51:
        _set("defaultRenderGlobals.imfPluginKey", fmt, "string")
    _set("defaultArnoldDriver.aiTranslator", translator, "string")
    _set("defaultArnoldRenderOptions.AASamples", int(samples))
    _set("defaultArnoldRenderOptions.GIDiffuseSamples", 2)
    _set("defaultArnoldRenderOptions.GISpecularSamples", 2)


def isolate_on(targets):
    keep = set()
    for t in targets:
        full = (cmds.ls(t, long=True) or [t])[0]
        parts = full.split("|")
        for i in range(2, len(parts) + 1):
            keep.add("|".join(parts[:i]))
    hidden = []
    allsh = (cmds.ls(type="mesh", long=True) or []) + (cmds.ls(type="nurbsSurface", long=True) or [])
    for s in allsh:
        if s in keep or "THUMB_" in s:
            continue
        tr = (cmds.listRelatives(s, parent=True, f=True) or [None])[0]
        if not tr or tr in keep:
            continue
        try:
            if cmds.getAttr(tr + ".visibility") and _set(tr + ".visibility", 0):
                hidden.append(tr)
        except Exception:
            pass
    return hidden


def isolate_off(hidden):
    for h in hidden:
        _set(h + ".visibility", 1)


def _write_render_view(path, fmt):
    if fmt in DISPLAY_FORMATS:
        try:
            cmds.renderWindowEditor("renderView", e=True, colorManage=True, writeImage=path)
            return True
        except Exception:
            pass
    try:
        cmds.renderWindowEditor("renderView", e=True, writeImage=path, colorManage=True)
        return True
    except Exception as e:
        cmds.warning("Ecriture de l'image impossible : %s" % e)
        return False


def _render_arnold(shp, path, res, fmt):
    try:
        mel.eval("RenderViewWindow;")
    except Exception:
        pass
    try:
        cmds.arnoldRender(cam=shp, w=int(res), h=int(res))
    except Exception as e:
        cmds.warning("Rendu Arnold echoue (%s), tentative cmds.render..." % e)
        try:
            cmds.render(shp, x=int(res), y=int(res))
        except Exception as e2:
            cmds.warning("Rendu impossible : %s" % e2)
            return False
    return _write_render_view(path, fmt)


def _capture(panel, path, res, fmt):
    """Capture viewport (playblast d'une image) : sans grille ni surbrillance."""
    comp = IMG_FORMATS.get(fmt, IMG_FORMATS["jpg"])[2]
    restore = []
    for flag in ("grid", "selectionHiliteDisplay", "manipulators"):
        try:
            old = cmds.modelEditor(panel, q=True, **{flag: True})
            cmds.modelEditor(panel, e=True, **{flag: False})
            restore.append((flag, old))
        except Exception:
            pass

    f = cmds.currentTime(q=True)
    kw = dict(completeFilename=path, forceOverwrite=True, format="image",
              compression=comp, widthHeight=(int(res), int(res)),
              percent=100, quality=100, viewer=False, offScreen=True,
              showOrnaments=False, startTime=f, endTime=f, framePadding=0)
    try:
        try:
            cmds.playblast(editorPanelName=panel, **kw)
        except TypeError:
            cmds.playblast(**kw)
        return True
    except Exception as e:
        cmds.warning("Capture viewport echouee : %s" % e)
        return False
    finally:
        for flag, old in restore:
            try:
                cmds.modelEditor(panel, e=True, **{flag: old})
            except Exception:
                pass


def _run_job(shots, arnold, isolate=None):
    shp = _ensure_camera()
    if not shp:
        cmds.warning("THUMB CAM : impossible de creer la camera.")
        return 0

    res     = apply_render_settings()
    samples = max(1, int(_ival("aa", 5)))
    fmt     = cur_format()

    snap = []
    panel = None
    if arnold:
        snap = _snapshot_globals()
        setup_globals(samples, fmt)
        apply_background()
        if not cmds.objExists(LIGHT_GRP):
            print("THUMB CAM : pas de rig de lumieres THUMB, eclairage de la scene utilise.")
    else:
        panel = look_through()
        if not panel:
            return 0

    # l'overscan d'affichage ne doit jamais entrer dans l'image
    old_overscan = _get_attr(shp + ".overscan", VIEW_OVERSCAN)
    _set(shp + ".overscan", 1.0)

    targets = get_targets(_bval("useSel", True))
    if isolate is None:
        isolate = _bval("isolate", False)
    hidden = isolate_on(targets) if isolate else []

    multi = len(shots) > 1
    if multi:
        try:
            cmds.progressWindow(endProgress=1)
        except Exception:
            pass
        cmds.progressWindow(title="THUMB CAM", progress=0, maxValue=len(shots),
                            status="Preparation...", isInterruptable=True)

    done = 0
    try:
        for i, (az, path) in enumerate(shots):
            if multi:
                if cmds.progressWindow(q=True, isCancelled=True):
                    cmds.warning("THUMB CAM : annule par l'utilisateur.")
                    break
                cmds.progressWindow(e=True, progress=i,
                                    status="Image %d / %d" % (i + 1, len(shots)))
            update_camera(az=az)
            if arnold:
                ok = _render_arnold(shp, path, res, fmt)
            else:
                ok = _capture(panel, path, res, fmt)
            if not ok:
                break
            done += 1
            print("THUMB CAM : image ecrite -> %s" % path)
    finally:
        if multi:
            cmds.progressWindow(endProgress=1)
        isolate_off(hidden)
        if snap:
            _restore_globals(snap)
        _set(shp + ".overscan", old_overscan)
        update_camera()
    return done


def do_render(*_):
    _run_job([(None, out_path(""))], True)


def do_capture(*_):
    _run_job([(None, out_path("_vp"))], False)


def _asset_shapes(node):
    """Mesh / nurbs (non intermediaires) sous un groupe."""
    shapes = []
    for typ in ("mesh", "nurbsSurface"):
        shapes += cmds.listRelatives(node, ad=True, type=typ, fullPath=True) or []
    return [s for s in shapes if "THUMB_" not in s
            and not _get_attr(s + ".intermediateObject", False)]


def _asset_of(tr):
    """Remonte jusqu'au groupe '_grp' le plus proche. Sinon : le transform du mesh."""
    full = (cmds.ls(tr, long=True) or [tr])[0]
    parts = full.split("|")
    for i in range(len(parts), 1, -1):
        if parts[i - 1].split(":")[-1].lower().endswith("_grp"):
            return "|".join(parts[:i])
    return full


def batch_assets():
    """1 asset = 1 groupe _grp. Marche si on selectionne QuaiScene, des _grp,
    des meshes ou tout. Sans selection : toute la scene. Sans doublons."""
    sel = [s for s in (cmds.ls(sl=True, long=True, objectsOnly=True) or [])
           if "THUMB_" not in s]
    shapes = []
    if sel:
        for typ in ("mesh", "nurbsSurface"):
            shapes += cmds.listRelatives(sel, ad=True, type=typ, fullPath=True) or []
        shapes += [s for s in sel if cmds.nodeType(s) in ("mesh", "nurbsSurface")]
    else:
        shapes = (cmds.ls(type="mesh", long=True) or []) + \
                 (cmds.ls(type="nurbsSurface", long=True) or [])

    assets, seen = [], set()
    for s in shapes:
        if "THUMB_" in s or _get_attr(s + ".intermediateObject", False):
            continue
        tr = (cmds.listRelatives(s, parent=True, fullPath=True) or [None])[0]
        if not tr:
            continue
        a = _asset_of(tr)
        if a in seen:
            continue
        seen.add(a)
        if not cmds.ls(a, visible=True):
            print("THUMB CAM : %s cache, ignore." % a)
            continue
        assets.append(a)
    assets.sort()
    return assets

def _count_label():
    try:
        n = len(batch_assets() or [])
    except Exception as e:
        print("THUMB CAM : erreur comptage (%s)" % e)
        n = 0
    src = "selection" if cmds.ls(sl=True) else "toute la scene"
    return "Assets a rendre : %d   (%s)" % (n, src)


def _refresh_count(*_):
    if QT["count"]:
        try:
            QT["count"](_count_label())
            return
        except RuntimeError:
            _qt_reset()
    w = UI.get("batchCount")
    if w and cmds.text(w, exists=True):
        cmds.text(w, e=True, label=_count_label())

def do_batch(*_):

    assets = batch_assets() or []
    print("THUMB CAM : %d asset(s) trouve(s) :" % len(assets))
    for a in assets:
        print("   - " + a.split("|")[-1])
    try:
        cmds.inViewMessage(amg="THUMB CAM : <hl>%d</hl> asset(s) a rendre" % len(assets),
                           pos="midCenter", fade=True)
    except Exception:
        pass

    """Une thumbnail par asset : isole, cadre, (re)eclaire, rend, nomme d'apres le groupe."""
    assets = batch_assets()
    if not assets:
        cmds.warning("THUMB CAM : selectionne le groupe parent de tes assets "
                     "(ou plusieurs assets).")
        return

    arnold = _menu("batchMode", "Arnold") == "Arnold"
    suffix = "" if arnold else "_vp"
    # le rig de lumieres est dimensionne sur l'asset : on le refait pour chacun
    relight = arnold and cmds.objExists(LIGHT_GRP)

    names = set()
    jobs = []
    for a in assets:
        base = _clean_node_name(a) or "asset"
        name, k = base, 1
        while name in names:            # deux assets du meme nom : pas d'ecrasement
            name = "%s_%d" % (base, k)
            k += 1
        names.add(name)
        jobs.append((a, name))

    liste = "\n".join(n for _, n in jobs[:30])
    if len(jobs) > 30:
        liste += "\n... (+%d)" % (len(jobs) - 30)
    msg = ("%d thumbnail(s) vont etre rendus (%s)\ndans : %s\n\n%s"
           % (len(jobs), "Arnold" if arnold else "Viewport", _out_folder(), liste))
    if cmds.confirmDialog(title="THUMB CAM batch", message=msg,
                          button=["Lancer", "Annuler"], defaultButton="Lancer",
                          cancelButton="Annuler", dismissString="Annuler") != "Lancer":
        return	

    try:
        cmds.progressWindow(endProgress=1)
    except Exception:
        pass
    cmds.progressWindow(title="THUMB CAM batch", progress=0, maxValue=len(jobs),
                        status="Preparation...", isInterruptable=True)
    done = 0
    try:
        for i, (a, name) in enumerate(jobs):
            if cmds.progressWindow(q=True, isCancelled=True):
                cmds.warning("THUMB CAM : batch annule par l'utilisateur.")
                break
            cmds.progressWindow(e=True, progress=i,
                                status="%s  (%d / %d)" % (name, i + 1, len(jobs)))
            _FORCE_TARGETS[:] = _asset_shapes(a)
            _PTS_CACHE["key"] = None
            if relight:
                build_lights()
            done += _run_job([(None, out_path(suffix, name))], arnold, isolate=True)
    finally:
        cmds.progressWindow(endProgress=1)
        _FORCE_TARGETS[:] = []
        _PTS_CACHE["key"] = None
        if relight:
            build_lights()
        update_camera()
    print("THUMB CAM : batch termine (%d / %d thumbnails) -> %s"
          % (done, len(jobs), _out_folder()))


def do_turntable(*_):
    n = max(1, int(_ival("turn", 8)))
    arnold = _menu("turnMode", "Arnold") == "Arnold"
    base = _fval("az", 45.0)
    step = 360.0 / float(n)
    name = _out_name()
    tag = "" if arnold else "_vp"
    shots = [(_wrap(base + i * step), out_path("%s_%03d" % (tag, i), name)) for i in range(n)]
    done = _run_job(shots, arnold)
    print("THUMB CAM : turntable termine (%d / %d images)." % (done, n))


# -----------------------------------------------------------------------------
# CALLBACKS UI
# -----------------------------------------------------------------------------
def _cb_camera(*_):
    update_camera()


def _cb_res(*_):
    apply_render_settings()
    update_camera()


def _cb_lights(*_):
    update_light_levels()


def _cb_background(*_):
    apply_background()


def pick_dir(*_):
    r = cmds.fileDialog2(fileMode=3, caption="Dossier de sortie",
                         startingDirectory=_out_folder())
    if r:
        _ui_set("dir", cmds.textFieldButtonGrp, text=r[0])


def pick_file(*_):
    r = cmds.fileDialog2(fileMode=1, caption="Choisir une HDRI",
                         fileFilter="Images (*.hdr *.exr *.tx *.jpg *.png);;Tous (*.*)")
    if r:
        _ui_set("hdri", cmds.textFieldButtonGrp, text=r[0])


def open_folder(*_):
    folder = _out_folder()
    if not os.path.isdir(folder):
        try:
            os.makedirs(folder)
        except Exception as e:
            cmds.warning("Impossible de creer le dossier : %s" % e)
            return
    try:
        if sys.platform.startswith("win"):
            os.startfile(folder)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", folder])
        else:
            subprocess.Popen(["xdg-open", folder])
    except Exception as e:
        cmds.warning("Impossible d'ouvrir le dossier : %s" % e)


def preset(az, elev, focal, ortho):
    def _cb(*_):
        _ui_set("az", cmds.floatSliderGrp, value=az)
        _ui_set("elev", cmds.floatSliderGrp, value=elev)
        _ui_set("focal", cmds.floatSliderGrp, value=focal)
        _ui_set("ortho", cmds.checkBox, value=ortho)
        update_camera()
    return _cb


# -----------------------------------------------------------------------------
# INTERFACE
# -----------------------------------------------------------------------------
def show_cmds():
    """Ancienne fenetre cmds (repli). La fenetre Toolbox est show()."""
    if cmds.window(WIN, exists=True):
        cmds.deleteUI(WIN)
    UI.clear()

    cmds.window(WIN, title="THUMB CAM v%s" % VERSION, widthHeight=(460, 860), sizeable=True)
    form = cmds.formLayout()
    scroll = cmds.scrollLayout(childResizable=True)
    cmds.columnLayout(adjustableColumn=True, rowSpacing=4)

    # ---------------------------------------------------------------- CAMERA
    cmds.frameLayout(label="Camera", collapsable=True, marginHeight=4)
    cmds.columnLayout(adjustableColumn=True, rowSpacing=2)

    UI["useSel"] = cmds.checkBox(label="Cadrer uniquement la selection (memorisee)",
                                 v=True, cc=_cb_camera)
    UI["az"]    = cmds.floatSliderGrp(label="Azimut", field=True, min=-180, max=180,
                                      fieldMinValue=-3600, fieldMaxValue=3600, value=45,
                                      pre=2, cc=_cb_camera, dc=_cb_camera)
    UI["elev"]  = cmds.floatSliderGrp(label="Elevation", field=True, min=-89, max=89,
                                      value=30, pre=2, cc=_cb_camera, dc=_cb_camera)
    UI["roll"]  = cmds.floatSliderGrp(label="Roll", field=True, min=-180, max=180,
                                      value=0, pre=2, cc=_cb_camera, dc=_cb_camera)
    UI["focal"] = cmds.floatSliderGrp(label="Focale (mm)", field=True, min=12, max=300,
                                      fieldMinValue=5, fieldMaxValue=2000, value=85,
                                      pre=1, cc=_cb_camera, dc=_cb_camera)
    UI["pad"]   = cmds.floatSliderGrp(label="Padding (% / bord)", field=True, min=0, max=40,
                                      fieldMinValue=0, fieldMaxValue=PAD_MAX,
                                      value=PAD_DEFAULT, pre=1, cc=_cb_camera, dc=_cb_camera)
    cmds.text(label="  Marge de chaque cote en % de l'image (10 = l'asset occupe 80%).",
              align="left", font="smallObliqueLabelFont")
    UI["ortho"] = cmds.checkBox(label="Camera orthographique", v=False, cc=_cb_camera)

    cmds.separator(height=6, style="in")
    cmds.rowLayout(numberOfColumns=4, adjustableColumn=1,
                   columnWidth4=(110, 110, 110, 110))
    for (lab, p_az, p_el, p_fo, p_or) in PRESETS:
        cmds.button(label=lab, c=preset(p_az, p_el, p_fo, p_or))
    cmds.setParent("..")

    cmds.separator(height=6, style="in")
    cmds.rowLayout(numberOfColumns=3, adjustableColumn=1,
                   columnWidth3=(180, 130, 130))
    cmds.button(label="Creer / cadrer la camera", h=32, bgc=(0.35, 0.5, 0.35), c=build_camera)
    cmds.button(label="Recadrer", h=32, c=reframe)
    cmds.button(label="Regarder dedans", h=32, c=look_through)
    cmds.setParent("..")
    cmds.setParent("..")
    cmds.setParent("..")

    # -------------------------------------------------------------- LUMIERES
    cmds.frameLayout(label="Lumieres (Arnold)", collapsable=True, marginHeight=4)
    cmds.columnLayout(adjustableColumn=True, rowSpacing=2)
    UI["expo"]   = cmds.floatSliderGrp(label="Exposure key", field=True, min=-5, max=10,
                                       fieldMinValue=-30, fieldMaxValue=30, value=1.0,
                                       pre=2, cc=_cb_lights, dc=_cb_lights)
    UI["skyInt"] = cmds.floatSliderGrp(label="Intensite ciel", field=True, min=0, max=5,
                                       fieldMinValue=0, fieldMaxValue=100, value=0.8,
                                       pre=2, cc=_cb_lights, dc=_cb_lights)
    cmds.text(label="  Exposure relative : compensee selon la taille de l'asset.",
              align="left", font="smallObliqueLabelFont")
    UI["hdri"]   = cmds.textFieldButtonGrp(label="HDRI (optionnel)", text="",
                                           buttonLabel="...", adjustableColumn=2,
                                           bc=pick_file)
    UI["followCam"] = cmds.checkBox(label="Les lumieres suivent la camera (azimut)", v=True,
                                    cc=link_lights)
    cmds.rowLayout(numberOfColumns=2, adjustableColumn=1, columnWidth2=(230, 200))
    cmds.button(label="Creer le rig de lumieres", h=30, bgc=(0.45, 0.45, 0.3), c=build_lights)
    cmds.button(label="Supprimer tout le rig", h=30, bgc=(0.5, 0.3, 0.3), c=delete_rig)
    cmds.setParent("..")
    cmds.setParent("..")
    cmds.setParent("..")

    # ---------------------------------------------------------------- SORTIE
    cmds.frameLayout(label="Sortie", collapsable=True, marginHeight=4)
    cmds.columnLayout(adjustableColumn=True, rowSpacing=2)

    UI["res"] = cmds.intFieldGrp(label="Resolution (carre)", numberOfFields=1,
                                 value1=RES_DEFAULT, cc=_cb_res)
    UI["aa"]  = cmds.intFieldGrp(label="AA samples", numberOfFields=1, value1=5)

    UI["fmt"] = cmds.optionMenuGrp(label="Format", cc=_cb_background)
    for f in FORMAT_ORDER:
        cmds.menuItem(label=f)
    cmds.optionMenuGrp(UI["fmt"], e=True, v="jpg")

    UI["dir"]  = cmds.textFieldButtonGrp(label="Dossier", text="", buttonLabel="...",
                                         adjustableColumn=2, bc=pick_dir)
    UI["name"] = cmds.textFieldGrp(label="Nom du fichier", text=asset_name(),
                                   adjustableColumn=2)

    cmds.rowLayout(numberOfColumns=2, adjustableColumn=1, columnWidth2=(240, 190))
    UI["autoName"] = cmds.checkBox(label="Nom auto = groupe selectionne", v=True)
    cmds.button(label="Recuperer le nom", c=refresh_name)
    cmds.setParent("..")

    UI["isolate"] = cmds.checkBox(label="Isoler la cible (cacher le reste)", v=False)

    cmds.rowLayout(numberOfColumns=2, adjustableColumn=1, columnWidth2=(260, 170))
    UI["bg"]    = cmds.checkBox(label="Fond opaque (toujours actif en JPG)", v=True,
                                cc=_cb_background)
    UI["bgCol"] = cmds.colorSliderGrp(label="", rgbValue=(0.18, 0.18, 0.18),
                                      columnWidth3=(1, 60, 100), cc=_cb_background)
    cmds.setParent("..")
    cmds.setParent("..")
    cmds.setParent("..")

    # ----------------------------------------------------------------- BATCH
    cmds.frameLayout(label="Batch (une thumbnail par asset)", collapsable=True,
                     marginHeight=4)
    cmds.columnLayout(adjustableColumn=True, rowSpacing=2)
    UI["batchMode"] = cmds.optionMenuGrp(label="Mode")
    cmds.menuItem(label="Arnold")
    cmds.menuItem(label="Viewport")
    cmds.text(label="  Selectionne le groupe parent : chaque enfant direct = un asset.",
              align="left", font="smallObliqueLabelFont")
    cmds.text(label="  Chaque asset est isole, cadre, rendu et nomme d'apres son groupe.",
              align="left", font="smallObliqueLabelFont")
    cmds.button(label="Lancer le batch", h=32, bgc=(0.3, 0.5, 0.5), c=do_batch)
    
 
    UI["batchCount"] = cmds.text(label=_count_label(), align="left", font="boldLabelFont")
    cmds.scriptJob(event=["SelectionChanged", _refresh_count], parent=WIN)
    
    cmds.text(label="Espace couleur sortie (JPG) :", align="left")
    UI["outCS"] = cmds.optionMenu(changeCommand=_cm_aces)
    _items = _cm_choices()
    for _it in _items:
    	cmds.menuItem(label=_it, parent=UI["outCS"])
    _saved = _cm_choix() if cmds.optionVar(exists=CM_OPT) else CM_VIEWPORT
    if _saved in _items:
    	cmds.optionMenu(UI["outCS"], e=True, value=_saved)
    
    cmds.setParent("..")
    cmds.setParent("..")

    # ------------------------------------------------------------- TURNTABLE
    cmds.frameLayout(label="Turntable", collapsable=True, marginHeight=4)
    cmds.columnLayout(adjustableColumn=True, rowSpacing=2)
    UI["turn"] = cmds.intFieldGrp(label="Nombre d'images", numberOfFields=1, value1=8)
    UI["turnMode"] = cmds.optionMenuGrp(label="Mode")
    cmds.menuItem(label="Arnold")
    cmds.menuItem(label="Viewport")
    cmds.text(label="  360 degres a partir de l'azimut courant. Echap pour annuler.",
              align="left", font="smallObliqueLabelFont")
    cmds.button(label="Lancer le turntable", h=32, bgc=(0.45, 0.35, 0.55), c=do_turntable)
    cmds.setParent("..")
    cmds.setParent("..")

    # ----------------------------------------------------------------- ACTIONS
    cmds.frameLayout(label="Actions", collapsable=False, marginHeight=4)
    cmds.columnLayout(adjustableColumn=True, rowSpacing=3)
    cmds.button(label="RENDU  (Arnold)", h=40, bgc=(0.3, 0.45, 0.6), c=do_render)
    cmds.rowLayout(numberOfColumns=2, adjustableColumn=1, columnWidth2=(215, 215))
    cmds.button(label="Capture viewport", h=30, c=do_capture)
    cmds.button(label="Ouvrir le dossier", h=30, c=open_folder)
    cmds.setParent("..")
    cmds.setParent("..")
    cmds.setParent("..")

    cmds.setParent("..")
    cmds.setParent("..")

    cmds.formLayout(form, e=True,
                    attachForm=[(scroll, "top", 4), (scroll, "bottom", 4),
                                (scroll, "left", 4), (scroll, "right", 4)])

    cmds.showWindow(WIN)

    try:
        cmds.scriptJob(event=["SelectionChanged", _sel_changed_job], parent=WIN)
        cmds.text(label="Espace couleur sortie (JPG) :", align="left")
        UI["outCS"] = cmds.optionMenu(changeCommand=_cm_aces)
        _items = _cm_choices()
        for _it in _items:
            cmds.menuItem(label=_it)
        _saved = _cm_choix()
        if _saved in _items:
            cmds.optionMenu(UI["outCS"], e=True, value=_saved)
    except Exception:
        pass

# =============================================================================
# THUMB CAM - PATCH v1.5 : ESPACE COULEUR + GROUPE __LIGHTING__
# A coller JUSTE AVANT la toute derniere ligne "show()" du script,
# colle au bord gauche (0 espace). Rien d'autre a modifier.
# =============================================================================
LIGHTING_GRP = "__LIGHTING__"
LIGHTING_RGB = (1.0, 0.85, 0.0)
_TC = {"mode": None, "depth": 0}


# -----------------------------------------------------------------------------
# ESPACE COULEUR
# Une image jpg/png ecrite depuis la Render View utilise la view transform
# DE LA RENDER VIEW. On la regle donc nous-memes juste avant d'ecrire.
# -----------------------------------------------------------------------------
def _tc_cmq(**kw):
    try:
        return cmds.colorManagementPrefs(q=True, **kw)
    except Exception:
        return None


def _tc_choice():
    """Texte choisi dans le menu couleur (ou le dernier memorise)."""
    if QT["get"]:
        try:
            v = QT["get"]("outCS", "")
        except RuntimeError:
            v = _qt_reset()
        if v:
            return v
    try:
        if UI.get("outCS") and cmds.optionMenu(UI["outCS"], exists=True):
            return cmds.optionMenu(UI["outCS"], q=True, value=True) or ""
    except Exception:
        pass
    if cmds.optionVar(exists=CM_OPT):
        return cmds.optionVar(q=CM_OPT) or ""
    return ""


def _tc_view():
    """View transform a utiliser. None = lineaire brut."""
    c = _tc_choice()
    low = c.lower()
    if "brut" in low or "raw" in low or "aucun" in low:
        return None
    for prefix in ("Vue : ", "Espace : "):
        if c.startswith(prefix):
            return c[len(prefix):]
    return _tc_cmq(viewTransformName=True)


def _cm_aces(*_):
    """Menu couleur : memorise juste le choix (ne touche plus au viewport)."""
    c = _tc_choice()
    if c:
        cmds.optionVar(sv=(CM_OPT, c))


def _tc_rv(**kw):
    try:
        cmds.renderWindowEditor("renderView", e=True, **kw)
        return True
    except Exception:
        return False


def _tc_prepare_color(ext):
    """Regle Render View + driver Arnold + playblast. Renvoie un texte de diag."""
    vt = _tc_view()
    raw = (ext == "exr") or (vt is None)
    try:
        cmds.colorManagementPrefs(e=True, cmEnabled=True)
    except Exception:
        pass
    ok_rv = True
    if not raw:
        _tc_rv(cmEnabled=True)
        ok_rv = _tc_rv(viewTransformName=vt)
        _tc_rv(exposure=0.0)
        _tc_rv(gamma=1.0)
    # driver Arnold (si Arnold ecrit lui-meme le fichier) : 0 brut, 1 view transform
    _set("defaultArnoldDriver.colorManagement", 0 if raw else 1)
    # sortie renderer : pas de transform en plus (sinon double correction)
    for tgt, on in (("renderer", False), ("playblast", not raw)):
        try:
            cmds.colorManagementPrefs(e=True, outputTarget=tgt, outputTransformEnabled=on)
            if on:
                cmds.colorManagementPrefs(e=True, outputTarget=tgt, outputUseViewTransform=True)
        except Exception:
            pass
    # format d'image force selon l'extension (evite un EXR deguise en .jpg)
    fmt = IMG_FORMATS.get(ext) if "IMG_FORMATS" in globals() else None
    if fmt:
        _set("defaultRenderGlobals.imageFormat", fmt[0])
        _set("defaultRenderGlobals.imfPluginKey", fmt[2], "string")
        _set("defaultArnoldDriver.aiTranslator", fmt[1], "string")
    diag = "brut (lineaire)" if raw else vt
    if not ok_rv:
        cmds.warning("THUMB CAM : view transform inconnue pour la Render View : %s" % vt)
    return diag


_TC_MAGIC = {"jpg": (b"\xff\xd8",), "png": (b"\x89PNG",),
             "exr": (b"\x76\x2f\x31\x01",), "tif": (b"II*\x00", b"MM\x00*")}


def _tc_check(path):
    ext = os.path.splitext(path)[1].lower().lstrip(".").replace("jpeg", "jpg")
    if not os.path.isfile(path):
        cmds.warning("THUMB CAM : fichier non ecrit : %s" % path)
        return
    try:
        with open(path, "rb") as f:
            head = f.read(4)
        if ext in _TC_MAGIC and not any(head.startswith(m) for m in _TC_MAGIC[ext]):
            cmds.warning("THUMB CAM : %s n'est pas un vrai %s (mauvais format)" % (path, ext))
    except Exception:
        pass


def _tc_wrap_write(orig):
    def _write_render_view(*a, **k):
        path = ""
        for v in list(a) + list(k.values()):
            if isinstance(v, str) and "." in v:
                path = v
                break
        ext = os.path.splitext(path)[1].lower().lstrip(".").replace("jpeg", "jpg") or "jpg"
        diag = _tc_prepare_color(ext)
        if path and os.path.isfile(path):
            try:
                os.remove(path)   # pas de vieille image gardee si l'ecriture rate
            except Exception:
                pass
        res = orig(*a, **k)
        if path:
            _tc_check(path)
        print("THUMB CAM : couleur = %s  ->  %s" % (diag, path))
        return res
    return _write_render_view


# -----------------------------------------------------------------------------
# GROUPE __LIGHTING__ (jaune)
# -----------------------------------------------------------------------------
def _lighting_color(node):
    _set(node + ".useOutlinerColor", 1)
    _set(node + ".outlinerColor", LIGHTING_RGB, "double3")
    _set(node + ".overrideEnabled", 1)
    _set(node + ".overrideColor", 17)   # jaune viewport
    try:
        mel.eval("AEdagNodeCommonRefreshOutliners();")
    except Exception:
        pass


def _lighting_create():
    if not cmds.objExists(LIGHTING_GRP):
        with _keep_selection():
            cmds.group(empty=True, world=True, name=LIGHTING_GRP)
    _lighting_color(LIGHTING_GRP)
    return LIGHTING_GRP


def _lighting_lights():
    if not cmds.objExists(LIGHTING_GRP):
        return []
    found = []
    for t in ("light", "aiAreaLight", "aiSkyDomeLight", "aiMeshLight",
              "aiPhotometricLight"):
        try:
            found += cmds.listRelatives(LIGHTING_GRP, ad=True, type=t, f=True) or []
        except Exception:
            pass
    return found


def _lighting_grp():
    """(Toolbox 0.3.0) Groupe __LIGHTING__ s'il existe, sinon None.

    Le fix v1.5 'IMAGE = ARNOLD RENDERVIEW' appelait cette fonction sans qu'elle
    soit definie : le choix d'eclairage etait ignore a l'ecriture de l'image.
    """
    return LIGHTING_GRP if cmds.objExists(LIGHTING_GRP) else None


def _lighting_propose():
    """A l'ouverture : propose de creer __LIGHTING__ s'il n'existe pas."""
    if cmds.objExists(LIGHTING_GRP):
        _lighting_color(LIGHTING_GRP)
        return
    r = cmds.confirmDialog(
        title="THUMB CAM",
        message="Pas de groupe %s dans la scene.\n"
                "Le creer (jaune) pour y ranger tes lights ?" % LIGHTING_GRP,
        button=["Creer", "Non"], defaultButton="Creer",
        cancelButton="Non", dismissString="Non")
    if r == "Creer":
        _lighting_create()
        print("THUMB CAM : groupe %s cree. Mets tes lights dedans." % LIGHTING_GRP)


def _lighting_ask():
    """Avant un rendu : quel light rig ? 'lighting' / 'thumb' / None (annule)."""
    lights = _lighting_lights()
    if not lights:
        return "thumb"
    r = cmds.confirmDialog(
        title="THUMB CAM - Light rig",
        message="%s contient %d light(s).\nQuel eclairage pour le rendu ?"
                % (LIGHTING_GRP, len(lights)),
        button=["__LIGHTING__", "Rig THUMB", "Annuler"],
        defaultButton="__LIGHTING__", cancelButton="Annuler",
        dismissString="Annuler")
    if r == "Annuler":
        return None
    return "lighting" if r == "__LIGHTING__" else "thumb"


def _tc_vis(node, value, saved):
    if cmds.objExists(node):
        attr = node + ".visibility"
        saved.append((attr, _get_attr(attr, 1)))
        _set(attr, value)


def _tc_wrap_render(orig):
    def _render_arnold(*a, **k):
        mode = _TC["mode"] or _lighting_ask()
        if mode is None:
            return None
        saved = []
        if mode == "lighting":
            _tc_vis(LIGHT_GRP, 0, saved)
            _tc_vis(LIGHTING_GRP, 1, saved)
        else:
            _tc_vis(LIGHTING_GRP, 0, saved)
        try:
            return orig(*a, **k)
        finally:
            for attr, v in saved:
                _set(attr, v)
    return _render_arnold


def _tc_wrap_entry(orig):
    """do_render / do_batch : on demande le light rig UNE seule fois."""
    def entry(*a, **k):
        first = _TC["depth"] == 0
        if first:
            _TC["mode"] = _lighting_ask()
            if _TC["mode"] is None:
                return None
        _TC["depth"] += 1
        try:
            return orig(*a, **k)
        finally:
            _TC["depth"] -= 1
            if first:
                _TC["mode"] = None
    entry.__name__ = orig.__name__
    return entry


# branchement sur les fonctions existantes du script
if "_write_render_view" in globals():
    _write_render_view = _tc_wrap_write(_write_render_view)
if "_render_arnold" in globals():
    _render_arnold = _tc_wrap_render(_render_arnold)
if "do_render" in globals():
    do_render = _tc_wrap_entry(do_render)
if "do_batch" in globals():
    do_batch = _tc_wrap_entry(do_batch)

# (Toolbox) _lighting_propose() est appele dans launch(), plus a l'import.
# ============================ FIN DU PATCH ===================================

# =============================================================================
# THUMB CAM v1.5 - FIX "IMAGE = ARNOLD RENDERVIEW"
# A coller a la FIN du script, JUSTE AVANT la derniere ligne "show()",
# colle au bord gauche (0 espace).
# Remplace l'ecriture de l'image : rendu frais + meme vue couleur que l'ARV.
# =============================================================================
def _arv_editor():
    eds = cmds.getPanel(scriptType="renderWindowPanel") or []
    if not eds:
        try:
            mel.eval("RenderViewWindow;")
        except Exception:
            pass
        eds = cmds.getPanel(scriptType="renderWindowPanel") or []
    return eds[0] if eds else "renderView"


def _arv_camera():
    if cmds.objExists(CAM_NAME):
        sh = cmds.listRelatives(CAM_NAME, shapes=True, type="camera", fullPath=True) or []
        if sh:
            return sh[0]
    return CAM_NAME + "Shape"


def _arv_path(args, kwargs):
    for v in list(args) + list(kwargs.values()):
        if isinstance(v, str):
            ext = os.path.splitext(v)[1].lower().lstrip(".").replace("jpeg", "jpg")
            if ext in IMG_FORMATS:
                return v
    return None


_ARV_MAGIC = {"jpg": (b"\xff\xd8",), "png": (b"\x89PNG",),
              "exr": (b"\x76\x2f\x31\x01",), "tif": (b"II*\x00", b"MM\x00*")}


def _arv_check(path, ext):
    """Verifie que le fichier existe et que son vrai format = l'extension."""
    if not os.path.isfile(path):
        cmds.warning("THUMB CAM : fichier non ecrit : %s" % path)
        return False
    try:
        with open(path, "rb") as f:
            head = f.read(4)
        magic = _ARV_MAGIC.get(ext)
        if magic and not any(head.startswith(m) for m in magic):
            cmds.warning("THUMB CAM : %s n'est pas un vrai %s" % (path, ext))
    except Exception:
        pass
    return True


def _write_render_view(*args, **kwargs):
    """Ecrit l'image EXACTEMENT comme l'Arnold RenderView."""
    path = _arv_path(args, kwargs) or out_path()
    path = path.replace("\\", "/")
    ext = os.path.splitext(path)[1].lower().lstrip(".").replace("jpeg", "jpg")
    if ext not in IMG_FORMATS:
        ext = "jpg"
    raw = (ext == "exr")

    # vue couleur = celle du viewport / ARV
    vue = None
    try:
        vue = cmds.colorManagementPrefs(q=True, viewTransformName=True)
    except Exception:
        pass

    ed = _arv_editor()

    # sauvegarde des reglages
    fmt0 = _get_attr("defaultRenderGlobals.imageFormat", 8)
    try:
        otE0 = cmds.colorManagementPrefs(q=True, outputTarget="renderer",
                                         outputTransformEnabled=True)
    except Exception:
        otE0 = None
    try:
        vt0 = cmds.renderWindowEditor(ed, q=True, viewTransformName=True)
    except Exception:
        vt0 = None

    # eclairage : meme choix que le patch (groupe LIGHTING ou rig THUMB)
    saved_vis = []
    g = globals()
    if "_TC" in g and "_lighting_grp" in g and "_tc_vis" in g:
        try:
            grp = _lighting_grp()
            if _TC.get("mode") == "lighting" and grp:
                _tc_vis(LIGHT_GRP, 0, saved_vis)
                _tc_vis(grp, 1, saved_vis)
            elif grp:
                _tc_vis(grp, 0, saved_vis)
        except Exception as e:
            cmds.warning("THUMB CAM : choix eclairage ignore : %s" % e)

    ok = False
    try:
        # pas de transform en plus a l'ecriture (sinon double correction)
        try:
            cmds.colorManagementPrefs(e=True, cmEnabled=True)
            cmds.colorManagementPrefs(e=True, outputTarget="renderer",
                                      outputTransformEnabled=False)
        except Exception:
            pass
        _set("defaultRenderGlobals.imageFormat", IMG_FORMATS[ext][0])

        # rendu FRAIS dans la Render View (plus jamais une vieille image)
        w = int(_get_attr("defaultResolution.width", 512))
        h = int(_get_attr("defaultResolution.height", 512))
        cmds.arnoldRender(cam=_arv_camera(), x=w, y=h)

        # meme reglage d'affichage que l'ARV
        if not raw and vue:
            try:
                cmds.renderWindowEditor(ed, e=True, cmEnabled=True)
            except Exception:
                pass
            try:
                cmds.renderWindowEditor(ed, e=True, viewTransformName=vue)
            except Exception:
                cmds.warning("THUMB CAM : vue inconnue pour la Render View : %s" % vue)
            for k, v in (("exposure", 0.0), ("gamma", 1.0)):
                try:
                    cmds.renderWindowEditor(ed, e=True, **{k: v})
                except Exception:
                    pass

        # ecriture
        folder = os.path.dirname(path)
        if folder and not os.path.isdir(folder):
            os.makedirs(folder)
        if os.path.isfile(path):
            os.remove(path)
        cmds.renderWindowEditor(ed, e=True, writeImage=path, colorManage=(not raw))
        ok = os.path.isfile(path)
    except Exception as e:
        cmds.warning("THUMB CAM : erreur ecriture image : %s" % e)
    finally:
        for attr, v in saved_vis:
            _set(attr, v)
        _set("defaultRenderGlobals.imageFormat", fmt0)
        if otE0 is not None:
            try:
                cmds.colorManagementPrefs(e=True, outputTarget="renderer",
                                          outputTransformEnabled=otE0)
            except Exception:
                pass
        if vt0:
            try:
                cmds.renderWindowEditor(ed, e=True, viewTransformName=vt0)
            except Exception:
                pass

    if ok:
        _arv_check(path, ext)
    print("THUMB CAM : vue couleur = %s -> %s (%s)"
          % ("lineaire brut (exr)" if raw else vue, path, "OK" if ok else "ECHEC"))
    return path if ok else None
# ============================ FIN DU FIX =====================================


# =============================================================================
# FENETRE QT (Toolbox v0.23) : meme moteur, controles Qt branches via QT.
# L'ancienne fenetre cmds reste : show_cmds().
# =============================================================================
QT_PREF = "thumbcam_"
QT_DEFAULTS = {
    "useSel": True, "az": 45.0, "elev": 30.0, "roll": 0.0, "focal": 85.0, "pad": PAD_DEFAULT,
    "ortho": False, "expo": 1.0, "skyInt": 0.8, "hdri": "", "followCam": True,
    "res": RES_DEFAULT, "aa": 5, "fmt": "jpg", "dir": "", "autoName": True, "isolate": False,
    "bg": True, "bgCol": [0.18, 0.18, 0.18], "batchMode": "Arnold", "turn": 8, "turnMode": "Arnold",
}
# (cle, libelle, min slider, max slider, min champ, max champ, decimales, info-bulle)
QT_SLIDERS = {
    "camera": (
        ("az", u"Azimut", -180, 180, -3600, 3600, 1, u"Tour autour de l'asset (degrés)."),
        ("elev", u"Élévation", -89, 89, -89, 89, 1, u"Hauteur de la caméra (degrés)."),
        ("roll", u"Roll", -180, 180, -180, 180, 1, u"Bascule de l'image."),
        ("focal", u"Focale (mm)", 12, 300, 5, 2000, 1, u"85 = portrait neutre ; 135 = plus plat."),
        ("pad", u"Marge (% / bord)", 0, 40, 0, PAD_MAX, 1,
         u"Marge de chaque côté en % de l'image (10 = l'asset occupe 80 %)."),
    ),
    "lights": (
        ("expo", u"Exposure key", -5, 10, -30, 30, 2, u"Relative : compensée selon la taille de l'asset."),
        ("skyInt", u"Intensité ciel", 0, 5, 0, 100, 2, u"Skydome (ou HDRI si renseignée)."),
    ),
}


def show():
    """Point d'entree Toolbox : fenetre Qt au gabarit (v0.23)."""
    from jerem_toolbox.core import prefs
    from jerem_toolbox.core.qt import QtCore, QtGui, QtWidgets
    from jerem_toolbox.ui import style
    from jerem_toolbox.ui.widgets import ToolDialog, big_button, button, label

    class ThumbCam(ToolDialog):
        TOOL_ID = "thumb_cam"
        DEFAULT_SIZE = (440, 700)

        def build(self, layout):
            self.w = {}
            self._sl = {}
            self._sel = None
            card = QtWidgets.QFrame()
            card.setObjectName("tcTarget")
            card.setStyleSheet("#tcTarget{background:%s;border:1px solid %s;border-left:4px solid %s;"
                               "border-radius:8px;}" % (style.C["card"], style.C["line"], style.C["accent"]))
            cl = QtWidgets.QVBoxLayout(card)
            cl.setContentsMargins(12, 8, 12, 8)
            cl.setSpacing(2)
            self.cible = label(u"Asset : -", "h2", wrap=False)
            self.count = label(u"Assets à rendre : -", "dim", wrap=False)
            cl.addWidget(self.cible)
            cl.addWidget(self.count)
            layout.addWidget(card)

            self.tabs = QtWidgets.QTabWidget()
            self.tabs.addTab(self._tab_camera(), u"Caméra")
            self.tabs.addTab(self._tab_lights(), u"Lumières")
            self.tabs.addTab(self._tab_output(), u"Sortie")
            self.tabs.addTab(self._tab_batch(), u"Batch / Turntable")
            self.tabs.setCurrentIndex(int(prefs.get(QT_PREF + "tab", 0) or 0))
            self.tabs.currentChanged.connect(lambda i: prefs.set(QT_PREF + "tab", int(i)))
            layout.addWidget(self.tabs, 1)

            layout.addWidget(big_button(u"RENDU ARNOLD", lambda: self._run(do_render),
                                        tip=u"Rend l'asset cadré avec Arnold et écrit l'image dans le dossier "
                                            u"de sortie, nommée d'après l'asset."))
            r = QtWidgets.QHBoxLayout()
            r.addWidget(button(u"Capture viewport", lambda: self._run(do_capture),
                               tip=u"Image instantanée du viewport (sans Arnold), même cadrage."))
            r.addWidget(button(u"Ouvrir le dossier", lambda: self._run(open_folder), kind="flat",
                               tip=u"Ouvre le dossier de sortie dans l'explorateur."))
            layout.addLayout(r)
            self.add_more(u"Supprimer tout le rig (caméra + lumières)", lambda: self._run(delete_rig))
            self.add_more(u"Ancienne fenêtre (cmds)", show_cmds, separator=True)

            QT.update({"get": self._get, "set": self._set, "count": self.count.setText})
            self.destroyed.connect(_qt_reset)
            self._timer = QtCore.QTimer(self)
            self._timer.timeout.connect(self._tick)
            self._timer.start(700)
            self._tick()

        # ------------------------------------------------------------ helpers
        def _pref(self, key):
            v = prefs.get(QT_PREF + key, None)
            return QT_DEFAULTS.get(key) if v is None else v

        def _run(self, fn, *a):
            try:
                fn(*a)
            except Exception as e:  # le moteur imprime deja le detail
                self.status(u"Erreur : %s" % e, "error")

        def _form(self):
            w = QtWidgets.QWidget()
            v = QtWidgets.QVBoxLayout(w)
            v.setContentsMargins(8, 10, 8, 8)
            v.setSpacing(8)
            return w, v

        def _check(self, key, text, slot=None, tip=None):
            cb = QtWidgets.QCheckBox(text)
            cb.setChecked(bool(self._pref(key)))
            if tip:
                cb.setToolTip(tip)
            cb.toggled.connect(lambda on: prefs.set(QT_PREF + key, bool(on)))
            if slot:
                cb.toggled.connect(lambda *_: self._run(slot))
            self.w[key] = cb
            return cb

        def _combo(self, key, items, slot=None, tip=None):
            c = QtWidgets.QComboBox()
            c.setMinimumHeight(30)
            c.addItems(list(items))
            i = c.findText(str(self._pref(key) or ""))
            c.setCurrentIndex(max(i, 0))
            if tip:
                c.setToolTip(tip)
            c.currentTextChanged.connect(lambda t: prefs.set(QT_PREF + key, t))
            if slot:
                c.currentTextChanged.connect(lambda *_: self._run(slot))
            self.w[key] = c
            return c

        def _int(self, key, lo, hi, slot=None, tip=None):
            sp = QtWidgets.QSpinBox()
            sp.setMinimumHeight(30)
            sp.setRange(lo, hi)
            sp.setValue(int(self._pref(key)))
            if tip:
                sp.setToolTip(tip)
            sp.valueChanged.connect(lambda n: prefs.set(QT_PREF + key, int(n)))
            if slot:
                sp.editingFinished.connect(lambda: self._run(slot))
            self.w[key] = sp
            return sp

        def _path(self, key, pick, placeholder):
            e = QtWidgets.QLineEdit(str(self._pref(key) or ""))
            e.setPlaceholderText(placeholder)
            e.textChanged.connect(lambda t: prefs.set(QT_PREF + key, t))
            self.w[key] = e
            b = button(u"…", lambda: self._run(pick), kind="flat", tip=u"Parcourir.")
            b.setFixedWidth(34)
            h = QtWidgets.QHBoxLayout()
            h.addWidget(e, 1)
            h.addWidget(b)
            return h

        def _sliders(self, grid, specs, slot):
            for r, (key, text, lo, hi, flo, fhi, dec, tip) in enumerate(specs):
                lb = label(text, wrap=False)
                lb.setToolTip(tip)
                sl = QtWidgets.QSlider(QtCore.Qt.Horizontal)
                sl.setRange(int(lo * 10), int(hi * 10))
                sl.setToolTip(tip)
                sp = QtWidgets.QDoubleSpinBox()
                sp.setMinimumHeight(30)
                sp.setRange(flo, fhi)
                sp.setDecimals(dec)
                sp.setFixedWidth(84)
                sp.setValue(float(self._pref(key)))
                sl.setValue(int(round(sp.value() * 10)))
                sl.valueChanged.connect(lambda *_a, sp=sp, sl=sl: sp.setValue(sl.value() / 10.0))
                sp.valueChanged.connect(lambda *_a, sp=sp, sl=sl, key=key, slot=slot: (
                    sl.blockSignals(True), sl.setValue(int(round(sp.value() * 10))), sl.blockSignals(False),
                    prefs.set(QT_PREF + key, float(sp.value())), self._run(slot)))
                grid.addWidget(lb, r, 0)
                grid.addWidget(sl, r, 1)
                grid.addWidget(sp, r, 2)
                self.w[key] = sp
                self._sl[key] = sl

        # ------------------------------------------------------------- onglets
        def _tab_camera(self):
            w, v = self._form()
            v.addWidget(self._check("useSel", u"Cadrer uniquement la sélection (mémorisée)", _cb_camera,
                                    u"Désélectionner ne fait pas sauter le cadrage : la cible est mémorisée."))
            pr = QtWidgets.QHBoxLayout()
            pr.setSpacing(6)
            for (lab, p_az, p_el, p_fo, p_or) in PRESETS:
                pr.addWidget(button(lab, lambda *_a, c=preset(p_az, p_el, p_fo, p_or): self._run(c), kind="flat",
                                    tip=u"Azimut %g°, élévation %g°, %g mm%s." % (p_az, p_el, p_fo,
                                                                               u", ortho" if p_or else u"")))
            v.addLayout(pr)
            g = QtWidgets.QGridLayout()
            g.setHorizontalSpacing(8)
            g.setColumnStretch(1, 1)
            self._sliders(g, QT_SLIDERS["camera"], _cb_camera)
            v.addLayout(g)
            v.addWidget(self._check("ortho", u"Caméra orthographique", _cb_camera))
            r = QtWidgets.QHBoxLayout()
            r.addWidget(button(u"Créer / cadrer la caméra", lambda: self._run(build_camera), kind="primary",
                               tip=u"Crée le rig caméra (pivot + caméra) et cadre la cible au vertex près."))
            r.addWidget(button(u"Recadrer", lambda: self._run(reframe), kind="flat"))
            r.addWidget(button(u"Regarder dedans", lambda: self._run(look_through), kind="flat",
                               tip=u"Le viewport actif regarde par la caméra Thumb Cam."))
            v.addLayout(r)
            v.addStretch(1)
            return w

        def _tab_lights(self):
            w, v = self._form()
            g = QtWidgets.QGridLayout()
            g.setHorizontalSpacing(8)
            g.setColumnStretch(1, 1)
            self._sliders(g, QT_SLIDERS["lights"], _cb_lights)
            v.addLayout(g)
            v.addWidget(label(u"HDRI (optionnel)", "dim", wrap=False))
            v.addLayout(self._path("hdri", pick_file, u"Vide = skydome uni"))
            v.addWidget(self._check("followCam", u"Les lumières suivent la caméra (azimut)", link_lights))
            r = QtWidgets.QHBoxLayout()
            r.addWidget(button(u"Créer le rig de lumières", lambda: self._run(build_lights), kind="primary",
                               tip=u"Skydome + key + rim Arnold, rangés dans __LIGHTING__."))
            r.addWidget(button(u"Supprimer le rig", lambda: self._run(delete_rig), kind="flat",
                               tip=u"Supprime caméra et lumières Thumb Cam."))
            v.addLayout(r)
            v.addStretch(1)
            return w

        def _tab_output(self):
            w, v = self._form()
            f = QtWidgets.QFormLayout()
            f.setHorizontalSpacing(10)
            f.addRow(u"Résolution (carré)", self._int("res", 16, 8192, _cb_res,
                                                       u"Règle aussi les render settings de la scène."))
            f.addRow(u"AA samples", self._int("aa", 1, 20))
            f.addRow(u"Format", self._combo("fmt", FORMAT_ORDER, _cb_background))
            v.addLayout(f)
            v.addWidget(label(u"Dossier", "dim", wrap=False))
            v.addLayout(self._path("dir", pick_dir, u"Vide = images/ du projet"))
            v.addWidget(label(u"Nom du fichier", "dim", wrap=False))
            nm = QtWidgets.QHBoxLayout()
            self.w["name"] = QtWidgets.QLineEdit(asset_name())
            nm.addWidget(self.w["name"], 1)
            nm.addWidget(button(u"↻", lambda: self._run(refresh_name), kind="flat",
                                tip=u"Reprendre le nom du groupe sélectionné."))
            v.addLayout(nm)
            v.addWidget(self._check("autoName", u"Nom auto = groupe sélectionné"))
            v.addWidget(self._check("isolate", u"Isoler la cible (cacher le reste)"))
            bg = QtWidgets.QHBoxLayout()
            bg.addWidget(self._check("bg", u"Fond opaque (toujours en JPG)", _cb_background), 1)
            self.col = QtWidgets.QPushButton()
            self.col.setFixedSize(64, 28)
            self.col.setToolTip(u"Couleur du fond.")
            self.col.clicked.connect(self._pick_color)
            self._rgb = [float(c) for c in self._pref("bgCol")]
            self._paint_color()
            bg.addWidget(self.col)
            v.addLayout(bg)
            v.addStretch(1)
            return w

        def _tab_batch(self):
            w, v = self._form()
            v.addWidget(label(u"Batch : une thumbnail par asset", "h2", wrap=False))
            v.addWidget(label(u"Sélectionne le groupe parent : chaque enfant direct = un asset, isolé, cadré, "
                              u"rendu et nommé d'après son groupe.", "dim"))
            f = QtWidgets.QFormLayout()
            f.addRow(u"Mode", self._combo("batchMode", ("Arnold", "Viewport")))
            items = _cm_choices()
            cs = self._combo("outCS", items, _cm_aces, u"Espace couleur des JPG/PNG écrits.")
            saved = _cm_choix() if not prefs.get(QT_PREF + "outCS", None) else None
            if saved and saved in items:
                cs.setCurrentIndex(items.index(saved))
            f.addRow(u"Couleur de sortie", cs)
            v.addLayout(f)
            v.addWidget(button(u"Lancer le batch", lambda: self._run(do_batch), kind="primary"))
            v.addWidget(label(u"Turntable", "h2", wrap=False))
            v.addWidget(label(u"360° à partir de l'azimut courant. Échap pour annuler.", "dim"))
            f2 = QtWidgets.QFormLayout()
            f2.addRow(u"Nombre d'images", self._int("turn", 2, 720))
            f2.addRow(u"Mode", self._combo("turnMode", ("Arnold", "Viewport")))
            v.addLayout(f2)
            v.addWidget(button(u"Lancer le turntable", lambda: self._run(do_turntable), kind="primary"))
            v.addStretch(1)
            return w

        # -------------------------------------------------------------- valeurs
        def _get(self, key, default):
            if key == "bgCol":
                return list(self._rgb)
            wd = self.w.get(key)
            if wd is None:
                return default
            if isinstance(wd, QtWidgets.QCheckBox):
                return wd.isChecked()
            if isinstance(wd, QtWidgets.QComboBox):
                return wd.currentText()
            if isinstance(wd, QtWidgets.QLineEdit):
                return wd.text()
            return wd.value()

        def _set(self, key, value):
            wd = self.w.get(key)
            if wd is None:
                return
            wd.blockSignals(True)
            try:
                if isinstance(wd, QtWidgets.QCheckBox):
                    wd.setChecked(bool(value))
                elif isinstance(wd, QtWidgets.QLineEdit):
                    wd.setText(str(value))
                elif isinstance(wd, QtWidgets.QComboBox):
                    wd.setCurrentIndex(max(wd.findText(str(value)), 0))
                else:
                    wd.setValue(value)
            finally:
                wd.blockSignals(False)
            sl = self._sl.get(key)
            if sl is not None:  # resynchronise le slider (signaux bloques ci-dessus)
                sl.blockSignals(True)
                sl.setValue(int(round(float(value) * 10)))
                sl.blockSignals(False)
                prefs.set(QT_PREF + key, float(value))

        def _paint_color(self):
            c = QtGui.QColor.fromRgbF(*[min(max(x, 0.0), 1.0) for x in self._rgb])
            self.col.setStyleSheet("QPushButton{background:%s;border:2px solid %s;border-radius:6px;}"
                                   "QPushButton:hover{border-color:%s;}"
                                   % (c.name(), style.C["text_faint"],
                                      style.C["accent"]))

        def _pick_color(self):
            c = QtWidgets.QColorDialog.getColor(QtGui.QColor.fromRgbF(*self._rgb), self, u"Couleur du fond")
            if c.isValid():
                self._rgb = [c.redF(), c.greenF(), c.blueF()]
                prefs.set(QT_PREF + "bgCol", self._rgb)
                self._paint_color()
                self._run(_cb_background)

        def _tick(self):
            try:
                sel = tuple(cmds.ls(sl=True) or ())
            except Exception:
                sel = ()
            if sel == self._sel:
                return
            self._sel = sel
            _sel_changed_job()
            try:
                self.cible.setText(u"Asset : %s" % asset_name())
                self.count.setText(_count_label())
            except Exception:
                pass

        def closeEvent(self, e):
            _qt_reset()
            super(ThumbCam, self).closeEvent(e)

    return ThumbCam.launch()


def launch():
    """Point d'entree Toolbox : propose __LIGHTING__ puis ouvre la fenetre."""
    _lighting_propose()
    return show()
