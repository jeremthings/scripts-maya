# -----------------------------------------------------------------------------
# Jerem Toolbox | Export par Asset
# Categorie : pipeline    Lancement : main()   (ou via la fenetre Toolbox)
# Origine   : Export par asset v1.1 (hello2.txt)
# Integration : auto-lancement retire, chemins/prefixes studio neutralises,
#               logique d'origine conservee. Doc : docs/TOOLS.md#export-assets
# -----------------------------------------------------------------------------
"""
=============================================================================
Export par asset  ->  un fichier .ma par element        v1.1
=============================================================================

A lancer APRES l'import des FBX et la construction des shaders Arnold.

NOUVEAU EN 1.1
  - On demande d'abord le dossier de destination.
  - Puis une fenetre repertorie TOUS les assets de la scene, avec une case
    a cocher par asset : on choisit ce que l'on exporte / reexporte.
  - Code couleur identique au shader builder :
        vert  = nouveau, aucun fichier sur disque       -> sera cree
        jaune = deja exporte mais a reexporter          -> sera ecrase
        bleu  = deja exporte et a jour                  -> decoche par defaut
        gris  = sans geometrie, non exportable
  - Filtre par nom, tri par nom ou par etat, rapport CSV de l'inventaire.

Pour chaque asset coche :
  - le ramene a l'origine (optionnel)
  - selectionne sa geometrie + ses shading groups
  - exporte un .ma autonome contenant le reseau de shaders
  - remet le groupe a sa place

Les textures ne sont pas copiees : chaque .ma pointe vers les fichiers
sur disque. Le poids d'un .ma reste donc de l'ordre de quelques Mo.

USAGE
  Script Editor > onglet Python > tout coller > executer.
=============================================================================
"""

import os
import re
import time
import maya.cmds as cmds

# =========================================================================
# OPTIONS
# =========================================================================

VERSION = "1.1"

# Fenetre de choix des assets.
#   True  -> dossier demande, puis fenetre de selection des assets
#   False -> comportement 1.0 : tout est exporte sans fenetre
SHOW_UI = True

# Demander le dossier de destination avant d'ouvrir la fenetre
ASK_DESTINATION_FIRST = True

# Ou chercher les assets ?
#   'AUTO'          -> enfants de ROOT_GROUP s'il existe, sinon ASSEMBLIES
#   'ROOT_CHILDREN' -> les enfants directs du groupe ROOT_GROUP
#   'SELECTION'     -> les transforms selectionnes au lancement
#   'ASSEMBLIES'    -> tous les groupes de premier niveau de la scene
SOURCE = 'AUTO'

ROOT_GROUP = ""   # groupe racine optionnel (ex: "KB3D_Refineries")

# Ramener chaque asset a l'origine avant export (puis le remettre en place)
ZERO_TRANSFORM = True

# 'PIVOT'  -> place le pivot du groupe sur l'origine
# 'BOUNDS' -> centre la boite englobante en X/Z, base sur Y=0
ZERO_MODE = 'BOUNDS'

# Forcer les chemins de textures en absolu avant export.
# Indispensable si les .ma doivent etre ouverts depuis d'autres projets.
ABSOLUTE_TEXTURE_PATHS = True

# Format : "mayaAscii" (.ma) ou "mayaBinary" (.mb)
FILE_TYPE = "mayaAscii"

# Ne pas reecrire un fichier deja present (case "ignorer les existants")
SKIP_EXISTING = False

# Retirer ce prefixe des noms de fichier ("" pour desactiver)
STRIP_PREFIX = ""   # ex: "KB3D_RFS_"

# Nettoyer la scene des noeuds inutilises avant le premier export
OPTIMIZE_BEFORE = False   # Optimize Scene Size touchait TOUTE la scène sans prévenir

# Afficher aussi les assets sans geometrie (ils restent non exportables)
SHOW_EMPTY_ASSETS = True

# Compter les triangles de chaque asset (plus lent sur grosse scene)
COUNT_TRIANGLES = False

# Nom du rapport ecrit par le bouton "Rapport CSV"
REPORT_NAME = "inventaire_assets.csv"

# Couleurs des lignes, meme code que le shader builder
COLOR_NEW = (0.24, 0.40, 0.26)      # vert  : nouveau
COLOR_STALE = (0.46, 0.42, 0.20)    # jaune : a reexporter
COLOR_FRESH = (0.22, 0.32, 0.46)    # bleu  : a jour
COLOR_EMPTY = (0.28, 0.28, 0.28)    # gris  : non exportable

WINDOW = "JTB_ASSET_EXPORTER"
OPTION_VAR_DIR = "kb3dAssetExportDir"

# =========================================================================

EXTENSION = ".ma" if FILE_TYPE == "mayaAscii" else ".mb"


def refresh_file_type():
    """Format d'export lu dans Paramètres > Export & versions."""
    global FILE_TYPE, EXTENSION
    try:
        from jerem_toolbox.core import settings
        FILE_TYPE = settings.get("export_file_type")
    except Exception:
        pass
    EXTENSION = ".ma" if FILE_TYPE == "mayaAscii" else ".mb"
    return FILE_TYPE

# Etat vivant de l'interface
STATE = {
    "dir": "",
    "assets": [],     # liste de dict decrivant chaque asset
    "rows": [],       # liste de (checkBox, dict asset)
    "ui": {},         # controles nommes
}


# =========================================================================
# NOMS ET CHEMINS
# =========================================================================

def safe_filename(name):
    if STRIP_PREFIX and name.startswith(STRIP_PREFIX):
        name = name[len(STRIP_PREFIX):]
    name = name.split("|")[-1].split(":")[-1]
    if STRIP_PREFIX and name.startswith(STRIP_PREFIX):
        name = name[len(STRIP_PREFIX):]
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name)
    return name.strip(" .") or "asset"


def make_texture_paths_absolute():
    """Repasse tous les file nodes en chemin absolu resolu."""
    root = cmds.workspace(query=True, rootDirectory=True) or ""
    fixed = 0
    missing = []

    for node in cmds.ls(type="file") or []:
        try:
            path = cmds.getAttr(node + ".fileTextureName") or ""
        except Exception:
            continue
        if not path:
            continue

        if not os.path.isabs(path):
            candidate = os.path.normpath(os.path.join(root, path))
            if os.path.exists(candidate):
                cmds.setAttr(node + ".fileTextureName", candidate,
                             type="string")
                fixed += 1
                path = candidate

        # les chemins UDIM contiennent des jetons non resolus, on ne teste pas
        if "<" not in path and not os.path.exists(path):
            missing.append((node, path))

    return fixed, missing


# =========================================================================
# INVENTAIRE DES ASSETS
# =========================================================================

def collect_assets():
    """Liste brute des transforms candidats, selon SOURCE."""
    source = SOURCE

    if source == 'AUTO':
        # Toolbox : la selection d'abord (1 groupe = ses enfants, plusieurs
        # objets = ces objets), puis ROOT_GROUP, puis la scene entiere.
        picked = cmds.ls(selection=True, long=True, type="transform") or []
        if len(picked) == 1:
            kids = cmds.listRelatives(picked[0], children=True, fullPath=True,
                                      type="transform") or []
            if kids:
                return kids
            return picked
        if len(picked) > 1:
            return picked
        source = 'ROOT_CHILDREN' if (ROOT_GROUP and cmds.objExists("|" + ROOT_GROUP)) \
            else 'ASSEMBLIES'

    if source == 'SELECTION':
        return cmds.ls(selection=True, long=True, type="transform") or []

    if source == 'ROOT_CHILDREN':
        root = "|" + ROOT_GROUP
        if not cmds.objExists(root):
            cmds.warning("Groupe racine introuvable : %s -> bascule sur les "
                         "groupes de premier niveau." % ROOT_GROUP)
        else:
            return cmds.listRelatives(root, children=True, fullPath=True,
                                      type="transform") or []

    assemblies = cmds.ls(assemblies=True, long=True) or []
    skip = {"|persp", "|top", "|front", "|side"}
    return [n for n in assemblies if n not in skip]


def mesh_shapes(node):
    shapes = cmds.listRelatives(node, allDescendents=True, fullPath=True,
                                type="mesh", noIntermediate=True) or []
    if cmds.nodeType(node) == "mesh":
        shapes.append(node)
    return shapes


def shading_groups_of_shapes(shapes):
    if not shapes:
        return []
    sgs = cmds.listConnections(shapes, type="shadingEngine") or []
    return [sg for sg in sorted(set(sgs)) if sg != "initialShadingGroup"]


def triangle_count(shapes):
    if not shapes or not COUNT_TRIANGLES:
        return -1
    try:
        value = cmds.polyEvaluate(shapes, triangle=True)
    except Exception:
        return -1
    if isinstance(value, (list, tuple)):
        value = sum(v for v in value if isinstance(v, int))
    return value if isinstance(value, int) else -1


def scene_reference_time():
    """(date de la scene, scene modifiee depuis sa sauvegarde)."""
    path = cmds.file(query=True, sceneName=True) or ""
    stamp = None
    if path and os.path.exists(path):
        try:
            stamp = os.path.getmtime(path)
        except Exception:
            stamp = None
    try:
        dirty = bool(cmds.file(query=True, modified=True))
    except Exception:
        dirty = True
    return stamp, dirty


def describe(node, out_dir, used_names, scene_stamp, scene_dirty):
    """Construit le dict decrivant un asset."""
    shapes = mesh_shapes(node)
    sgs = shading_groups_of_shapes(shapes)

    short = safe_filename(node)
    base = short
    index = 1
    duplicate = False
    while short.lower() in used_names:
        duplicate = True
        index += 1
        short = "%s_%02d" % (base, index)
    used_names.add(short.lower())

    filename = short + EXTENSION
    filepath = os.path.join(out_dir, filename) if out_dir else ""

    exists = bool(filepath) and os.path.isfile(filepath)
    size = 0.0
    stamp = None
    if exists:
        try:
            size = os.path.getsize(filepath) / (1024.0 * 1024.0)
            stamp = os.path.getmtime(filepath)
        except Exception:
            exists = False

    tokens = []

    if not shapes:
        state = "empty"
    elif not out_dir:
        state = "new"
    elif not exists:
        state = "new"
    elif scene_stamp is None or scene_dirty or stamp < scene_stamp:
        state = "stale"
    else:
        state = "fresh"

    if state == "stale":
        if scene_dirty:
            tokens.append("SCENE MODIFIEE")
        elif scene_stamp is None:
            tokens.append("SCENE NON ENREGISTREE")
        else:
            tokens.append("SCENE PLUS RECENTE")
    if exists:
        tokens.append("%.1f Mo" % size)
        tokens.append(time.strftime("%Y-%m-%d %H:%M", time.localtime(stamp)))
    if duplicate:
        tokens.append("NOM DUPLIQUE")
    if not sgs and shapes:
        tokens.append("AUCUN SHADER DEDIE")

    return {
        "node": node,
        "short": short,
        "file": filename,
        "path": filepath,
        "shapes": len(shapes),
        "materials": len(sgs),
        "triangles": triangle_count(shapes),
        "exists": exists,
        "size": size,
        "stamp": stamp,
        "state": state,
        "tokens": tokens,
    }


def scan_assets(out_dir):
    """Inventaire complet, trie selon l'interface."""
    refresh_file_type()
    scene_stamp, scene_dirty = scene_reference_time()
    used = set()
    assets = []

    for node in collect_assets():
        if not cmds.objExists(node):
            continue
        assets.append(describe(node, out_dir, used, scene_stamp, scene_dirty))

    assets.sort(key=lambda a: a["short"].lower())

    if STATE["ui"].get("sort") and cmds.optionMenu(STATE["ui"]["sort"],
                                                   query=True, exists=True):
        if cmds.optionMenu(STATE["ui"]["sort"], query=True, select=True) == 2:
            order = {"new": 0, "stale": 1, "fresh": 2, "empty": 3}
            assets.sort(key=lambda a: (order.get(a["state"], 9),
                                       a["short"].lower()))
    return assets


# =========================================================================
# CODE COULEUR
# =========================================================================

def state_color(state):
    return {
        "new": COLOR_NEW,
        "stale": COLOR_STALE,
        "fresh": COLOR_FRESH,
        "empty": COLOR_EMPTY,
    }.get(state, COLOR_EMPTY)


def state_mark(state):
    return {
        "new": "[N]",
        "stale": "[R]",
        "fresh": "[A]",
        "empty": "[X]",
    }.get(state, "[?]")


def state_word(state):
    return {
        "new": "nouveau",
        "stale": "a reexporter",
        "fresh": "a jour",
        "empty": "non exportable",
    }.get(state, "inconnu")


def default_checked(asset):
    if asset["state"] == "empty":
        return False
    if asset["state"] == "fresh":
        return False
    return True


# =========================================================================
# EXPORT
# =========================================================================

def zero_offset(node):
    """Vecteur a appliquer pour ramener l'asset a l'origine."""
    if ZERO_MODE == 'PIVOT':
        pivot = cmds.xform(node, query=True, worldSpace=True,
                           rotatePivot=True)
        return [-pivot[0], -pivot[1], -pivot[2]]

    try:
        box = cmds.exactWorldBoundingBox(node)
    except RuntimeError:
        return [0.0, 0.0, 0.0]

    center_x = (box[0] + box[3]) * 0.5
    center_z = (box[2] + box[5]) * 0.5
    return [-center_x, -box[1], -center_z]


def export_one(asset, out_dir, zero=True, skip_existing=False):
    node = asset["node"]
    filepath = os.path.join(out_dir, asset["file"])

    if skip_existing and os.path.exists(filepath):
        return None, "existe deja"

    shapes = mesh_shapes(node)
    if not shapes:
        return None, "aucune geometrie"

    original = cmds.xform(node, query=True, worldSpace=True, matrix=True)
    moved = False

    try:
        if zero:
            offset = zero_offset(node)
            if any(abs(v) > 1e-6 for v in offset):
                cmds.xform(node, worldSpace=True, relative=True,
                           translation=offset)
                moved = True

        targets = [node] + shading_groups_of_shapes(shapes)
        cmds.select(clear=True)
        cmds.select(targets, replace=True, noExpand=True)

        cmds.file(filepath, force=True, type=FILE_TYPE,
                  exportSelected=True, preserveReferences=True,
                  constructionHistory=False, channels=True,
                  expressions=False, shader=True, options="v=0;")

        size = os.path.getsize(filepath) / (1024.0 * 1024.0)
        return size, None

    except Exception as err:
        return None, str(err)

    finally:
        if moved:
            cmds.xform(node, worldSpace=True, matrix=original)


def export_batch(assets, out_dir, zero=True, absolute=True,
                 skip_existing=False, optimize=False):
    """Boucle d'export commune a l'interface et au mode sans fenetre. Un seul Ctrl+Z (chemins rendus absolus,
    optimisation eventuelle)."""
    from jerem_toolbox.core.maya_utils import undo_chunk
    with undo_chunk("jtbExportAssets"):
        return _export_batch(assets, out_dir, zero, absolute, skip_existing, optimize)


def _export_batch(assets, out_dir, zero, absolute, skip_existing, optimize):
    if not assets:
        cmds.warning("Aucun asset a exporter.")
        return 0, 0, 0

    print("\n" + "=" * 70)
    print("EXPORT PAR ASSET  ->  %s" % out_dir)
    print("%d asset(s), format %s, recentrage %s"
          % (len(assets), EXTENSION, ZERO_MODE if zero else "desactive"))
    print("=" * 70)

    if absolute:
        fixed, missing = make_texture_paths_absolute()
        print("Chemins de textures : %d converti(s) en absolu" % fixed)
        if missing:
            print("ATTENTION - %d texture(s) introuvable(s) sur disque :"
                  % len(missing))
            for node, path in missing[:15]:
                print("   ! %-30s %s" % (node, path))
            if len(missing) > 15:
                print("   ... et %d autre(s)" % (len(missing) - 15))
            print("   -> ces .ma s'ouvriront avec des textures manquantes")
        print("-" * 70)

    if optimize:
        try:
            import maya.mel as mel
            mel.eval('cleanUpScene 3')
        except Exception:
            pass

    previous_selection = cmds.ls(selection=True, long=True) or []

    exported = skipped = failed = 0
    total_size = 0.0

    cmds.progressWindow(title="Export des assets", progress=0,
                        max=len(assets), status="Preparation...",
                        isInterruptable=True)
    try:
        for index, asset in enumerate(assets, 1):
            if cmds.progressWindow(query=True, isCancelled=True):
                print("\n>>> Interrompu par l'utilisateur.")
                break

            short = asset["short"]
            cmds.progressWindow(edit=True, progress=index - 1,
                                status="Export : " + short)

            size, error = export_one(asset, out_dir, zero=zero,
                                     skip_existing=skip_existing)

            if error == "existe deja":
                print("[%d/%d] SKIP  %s" % (index, len(assets), short))
                skipped += 1
            elif error:
                print("[%d/%d] ECHEC %s -> %s"
                      % (index, len(assets), short, error))
                failed += 1
            else:
                print("[%d/%d] OK    %-34s %.1f Mo"
                      % (index, len(assets), short, size))
                exported += 1
                total_size += size
    finally:
        cmds.progressWindow(endProgress=True)
        cmds.select(clear=True)
        if previous_selection:
            try:
                cmds.select(previous_selection, replace=True)
            except Exception:
                pass

    print("-" * 70)
    print("%d exporte(s), %d ignore(s), %d echec(s) - total %.1f Mo"
          % (exported, skipped, failed, total_size))
    print("=" * 70 + "\n")
    return exported, skipped, failed


# =========================================================================
# DOSSIER DE DESTINATION
# =========================================================================

def remembered_dir():
    try:
        if cmds.optionVar(exists=OPTION_VAR_DIR):
            path = cmds.optionVar(query=OPTION_VAR_DIR)
            if path and os.path.isdir(path):
                return path
    except Exception:
        pass
    return cmds.workspace(query=True, rootDirectory=True) or ""


def remember_dir(path):
    try:
        cmds.optionVar(stringValue=(OPTION_VAR_DIR, path))
    except Exception:
        pass


def ask_destination():
    """Selecteur de dossier. Retourne "" si annule."""
    start = remembered_dir()
    picked = cmds.fileDialog2(dialogStyle=2, fileMode=3,
                              startingDirectory=start,
                              caption="Dossier de destination des %s"
                                      % EXTENSION,
                              okCaption="Choisir")
    if not picked:
        return ""
    out_dir = os.path.normpath(picked[0])
    if not os.path.isdir(out_dir):
        cmds.warning("Dossier invalide : %s" % out_dir)
        return ""
    remember_dir(out_dir)
    return out_dir


# =========================================================================
# INTERFACE
# =========================================================================

def ui_flag(key, default):
    control = STATE["ui"].get(key)
    if control and cmds.checkBox(control, query=True, exists=True):
        return cmds.checkBox(control, query=True, value=True)
    return default


def visible_assets():
    """Assets filtres par le champ de recherche et l'option 'vides'."""
    pattern = ""
    field = STATE["ui"].get("filter")
    if field and cmds.textField(field, query=True, exists=True):
        pattern = (cmds.textField(field, query=True, text=True) or "").strip()
    pattern = pattern.lower()

    show_empty = ui_flag("show_empty", SHOW_EMPTY_ASSETS)

    result = []
    for asset in STATE["assets"]:
        if asset["state"] == "empty" and not show_empty:
            continue
        if pattern and pattern not in asset["short"].lower() \
                and pattern not in asset["node"].lower():
            continue
        result.append(asset)
    return result


def row_info(asset):
    bits = ["%3d mesh" % asset["shapes"]]
    if asset["triangles"] >= 0:
        bits.append("%8d tris" % asset["triangles"])
    bits.append("%2d mat" % asset["materials"])
    bits.append(asset["file"])
    if asset["exists"]:
        bits.append("%.1f Mo" % asset["size"])
    else:
        bits.append("absent")
    return "   ".join(bits)


def fill_rows():
    """Reconstruit les lignes de la liste."""
    column = STATE["ui"]["list"]
    for child in cmds.columnLayout(column, query=True,
                                   childArray=True) or []:
        cmds.deleteUI(child)

    STATE["rows"] = []
    cmds.setParent(column)

    assets = visible_assets()
    if not assets:
        cmds.text(label="   aucun asset ne correspond au filtre",
                  align="left", height=22)
        update_counts()
        return

    warned = [False]

    for asset in assets:
        cmds.rowLayout(numberOfColumns=3, columnWidth3=(24, 250, 460),
                       columnAlign3=("left", "left", "left"),
                       columnAttach3=("both", "both", "both"),
                       adjustableColumn=3, height=20, parent=column)

        enabled = asset["state"] != "empty"
        check = cmds.checkBox(label="", value=default_checked(asset),
                              enable=enabled,
                              changeCommand=lambda *_: update_counts())

        label = "%s %s" % (state_mark(asset["state"]), asset["short"])
        tip = "%s - %s" % (state_word(asset["state"]), asset["node"])
        if asset["tokens"]:
            tip += "  |  " + "  ".join(asset["tokens"])

        name_text = cmds.text(label=" " + label, align="left", height=18,
                              annotation=tip)
        info_text = cmds.text(label=row_info(asset), align="left", height=18,
                              annotation=tip)

        color = state_color(asset["state"])
        for control in (name_text, info_text):
            try:
                cmds.text(control, edit=True, enableBackground=True,
                          backgroundColor=color)
            except Exception:
                if not warned[0]:
                    print("    ! fond colore refuse par cette version de "
                          "Maya : les marqueurs [N]/[R]/[A]/[X] restent "
                          "affiches")
                    warned[0] = True

        cmds.setParent(column)
        STATE["rows"].append((check, asset))

    update_counts()


def update_counts(*_):
    counts = {"new": 0, "stale": 0, "fresh": 0, "empty": 0}
    for asset in STATE["assets"]:
        counts[asset["state"]] = counts.get(asset["state"], 0) + 1

    checked = len(checked_assets())
    text = ("%d coche(s)  |  %d asset(s) : %d nouveau(x), %d a reexporter, "
            "%d a jour, %d non exportable(s)"
            % (checked, len(STATE["assets"]), counts["new"], counts["stale"],
               counts["fresh"], counts["empty"]))

    label = STATE["ui"].get("counts")
    if label and cmds.text(label, query=True, exists=True):
        cmds.text(label, edit=True, label=text)

    button = STATE["ui"].get("export")
    if button and cmds.button(button, query=True, exists=True):
        cmds.button(button, edit=True,
                    label="Exporter les %d asset(s) coche(s)" % checked,
                    enable=bool(checked) and bool(STATE["dir"]))


def checked_assets():
    result = []
    for check, asset in STATE["rows"]:
        if not cmds.checkBox(check, query=True, exists=True):
            continue
        if cmds.checkBox(check, query=True, value=True) \
                and asset["state"] != "empty":
            result.append(asset)
    return result


def set_all(states=None, value=True):
    """Coche / decoche, eventuellement en filtrant sur des etats."""
    for check, asset in STATE["rows"]:
        if asset["state"] == "empty":
            continue
        if states is None:
            cmds.checkBox(check, edit=True, value=value)
        elif asset["state"] in states:
            cmds.checkBox(check, edit=True, value=True)
        else:
            cmds.checkBox(check, edit=True, value=False)
    update_counts()


def check_from_selection(*_):
    selected = cmds.ls(selection=True, long=True) or []
    if not selected:
        cmds.warning("Rien de selectionne dans la scene.")
        return
    wanted = set()
    for node in selected:
        for check, asset in STATE["rows"]:
            if node == asset["node"] or node.startswith(asset["node"] + "|"):
                wanted.add(asset["node"])
    for check, asset in STATE["rows"]:
        if asset["state"] == "empty":
            continue
        cmds.checkBox(check, edit=True, value=asset["node"] in wanted)
    update_counts()


def select_in_scene(*_):
    nodes = [a["node"] for a in checked_assets() if cmds.objExists(a["node"])]
    if not nodes:
        cmds.warning("Aucun asset coche.")
        return
    cmds.select(nodes, replace=True)
    print("%d asset(s) selectionne(s) dans la scene." % len(nodes))


def refresh(*_):
    STATE["assets"] = scan_assets(STATE["dir"])
    fill_rows()


def change_dir(*_):
    out_dir = ask_destination()
    if not out_dir:
        return
    STATE["dir"] = out_dir
    field = STATE["ui"].get("dir")
    if field:
        cmds.textField(field, edit=True, text=out_dir)
    refresh()


def write_report(*_):
    if not STATE["dir"]:
        cmds.warning("Choisir d'abord un dossier de destination.")
        return
    path = os.path.join(STATE["dir"], REPORT_NAME)
    try:
        handle = open(path, "w")
    except Exception as err:
        cmds.warning("Rapport impossible : %s" % err)
        return
    try:
        handle.write("asset;noeud;fichier;etat;mesh;materiaux;"
                     "taille_mo;date_fichier;remarques\n")
        for asset in STATE["assets"]:
            date = ""
            if asset["stamp"]:
                date = time.strftime("%Y-%m-%d %H:%M",
                                     time.localtime(asset["stamp"]))
            handle.write("%s;%s;%s;%s;%d;%d;%.2f;%s;%s\n"
                         % (asset["short"], asset["node"], asset["file"],
                            state_word(asset["state"]), asset["shapes"],
                            asset["materials"], asset["size"], date,
                            " ".join(asset["tokens"])))
    finally:
        handle.close()
    print("Rapport ecrit : %s" % path)


def do_export(*_):
    if not STATE["dir"]:
        cmds.warning("Choisir d'abord un dossier de destination.")
        return
    assets = checked_assets()
    if not assets:
        cmds.warning("Aucun asset coche.")
        return

    export_batch(assets, STATE["dir"],
                 zero=ui_flag("zero", ZERO_TRANSFORM),
                 absolute=ui_flag("absolute", ABSOLUTE_TEXTURE_PATHS),
                 skip_existing=ui_flag("skip", SKIP_EXISTING),
                 optimize=OPTIMIZE_BEFORE)
    refresh()


def launch(out_dir=""):
    refresh_file_type()
    if cmds.window(WINDOW, exists=True):
        cmds.deleteUI(WINDOW)

    STATE["dir"] = out_dir
    STATE["ui"] = {}

    cmds.window(WINDOW, title="Export par Asset - %s" % VERSION,
                widthHeight=(820, 640), sizeable=True)

    form = cmds.formLayout()

    # ---- entete -------------------------------------------------------
    head = cmds.columnLayout(adjustableColumn=True, rowSpacing=4,
                             parent=form)

    cmds.rowLayout(numberOfColumns=3, columnWidth3=(120, 520, 140),
                   adjustableColumn=2,
                   columnAttach3=("both", "both", "both"))
    cmds.text(label="Destination :", align="left")
    STATE["ui"]["dir"] = cmds.textField(text=out_dir, editable=False)
    cmds.button(label="Changer...", command=change_dir)
    cmds.setParent(head)

    cmds.text(label="Code couleur des lignes :", align="left")
    cmds.text(label="   vert  = nouveau, aucun fichier sur disque",
              align="left")
    cmds.text(label="   jaune = deja exporte, a reexporter "
                    "(scene modifiee ou plus recente)", align="left")
    cmds.text(label="   bleu  = deja exporte et a jour "
                    "(decoche par defaut)", align="left")
    cmds.text(label="   gris  = sans geometrie, non exportable",
              align="left")
    cmds.text(label="   marqueurs : [N] nouveau  [R] a reexporter  "
                    "[A] a jour  [X] non exportable", align="left")

    cmds.separator(height=6, style="in")

    cmds.rowLayout(numberOfColumns=6,
                   columnWidth6=(60, 180, 110, 110, 110, 130),
                   adjustableColumn=2,
                   columnAttach6=("both",) * 6)
    cmds.text(label="Filtre :", align="left")
    STATE["ui"]["filter"] = cmds.textField(
        placeholderText="nom d'asset", alwaysInvokeEnterCommandOnReturn=True,
        textChangedCommand=lambda *_: fill_rows())
    cmds.text(label="Tri :", align="left")
    STATE["ui"]["sort"] = cmds.optionMenu(changeCommand=lambda *_: refresh())
    cmds.menuItem(label="nom")
    cmds.menuItem(label="etat")
    cmds.setParent("..")
    STATE["ui"]["show_empty"] = cmds.checkBox(
        label="assets vides", value=SHOW_EMPTY_ASSETS,
        changeCommand=lambda *_: fill_rows())
    cmds.button(label="Rafraichir", command=refresh)
    cmds.setParent(head)

    cmds.rowLayout(numberOfColumns=6,
                   columnWidth6=(110, 110, 150, 150, 160, 120),
                   columnAttach6=("both",) * 6)
    cmds.button(label="Tout cocher",
                command=lambda *_: set_all(None, True))
    cmds.button(label="Tout decocher",
                command=lambda *_: set_all(None, False))
    cmds.button(label="Nouveaux seuls",
                command=lambda *_: set_all(("new",)))
    cmds.button(label="A reexporter seuls",
                command=lambda *_: set_all(("stale",)))
    cmds.button(label="Nouveaux + a reexporter",
                command=lambda *_: set_all(("new", "stale")))
    cmds.button(label="Selection Maya", command=check_from_selection)
    cmds.setParent(head)

    cmds.setParent(form)

    # ---- liste --------------------------------------------------------
    scroll = cmds.scrollLayout(childResizable=True, parent=form)
    STATE["ui"]["list"] = cmds.columnLayout(adjustableColumn=True,
                                            rowSpacing=1, parent=scroll)
    cmds.setParent(form)

    # ---- pied ---------------------------------------------------------
    foot = cmds.columnLayout(adjustableColumn=True, rowSpacing=4,
                             parent=form)

    cmds.rowLayout(numberOfColumns=4,
                   columnWidth4=(210, 210, 210, 160),
                   columnAttach4=("both",) * 4)
    STATE["ui"]["zero"] = cmds.checkBox(
        label="Recentrer a l'origine (%s)" % ZERO_MODE,
        value=ZERO_TRANSFORM)
    STATE["ui"]["absolute"] = cmds.checkBox(
        label="Chemins de textures absolus", value=ABSOLUTE_TEXTURE_PATHS)
    STATE["ui"]["skip"] = cmds.checkBox(
        label="Ignorer les fichiers existants", value=SKIP_EXISTING)
    cmds.button(label="Rapport CSV", command=write_report)
    cmds.setParent(foot)

    STATE["ui"]["counts"] = cmds.text(label="", align="left", height=18)

    cmds.rowLayout(numberOfColumns=2, columnWidth2=(600, 200),
                   adjustableColumn=1, columnAttach2=("both", "both"))
    STATE["ui"]["export"] = cmds.button(label="Exporter", height=36,
                                        backgroundColor=(0.30, 0.42, 0.30),
                                        command=do_export)
    cmds.button(label="Selectionner dans la scene", height=36,
                command=select_in_scene)
    cmds.setParent(foot)

    cmds.setParent(form)

    cmds.formLayout(
        form, edit=True,
        attachForm=[(head, 'top', 6), (head, 'left', 6), (head, 'right', 6),
                    (scroll, 'left', 6), (scroll, 'right', 6),
                    (foot, 'left', 6), (foot, 'right', 6),
                    (foot, 'bottom', 6)],
        attachControl=[(scroll, 'top', 6, head),
                       (scroll, 'bottom', 6, foot)])

    refresh()
    cmds.showWindow(WINDOW)


# =========================================================================
# POINT D'ENTREE
# =========================================================================

def main():
    print("\n" + "=" * 70)
    print("Export par Asset - version %s" % VERSION)
    print("=" * 70)

    out_dir = ""
    if ASK_DESTINATION_FIRST or not SHOW_UI:
        out_dir = ask_destination()
        if not out_dir:
            print("Export annule : aucun dossier de destination.")
            return

    if SHOW_UI:
        launch(out_dir)
        print("Fenetre ouverte : cocher les assets a exporter / reexporter.")
        return

    scene_stamp, scene_dirty = scene_reference_time()
    used = set()
    assets = []
    for node in collect_assets():
        asset = describe(node, out_dir, used, scene_stamp, scene_dirty)
        if asset["state"] != "empty":
            assets.append(asset)

    export_batch(assets, out_dir, zero=ZERO_TRANSFORM,
                 absolute=ABSOLUTE_TEXTURE_PATHS,
                 skip_existing=SKIP_EXISTING, optimize=OPTIMIZE_BEFORE)


# =========================================================================
# FENÊTRE QT AU GABARIT (v0.16) : même moteur (scan_assets / export_batch)
# =========================================================================
STATE_COL = {"new": "#7FD08A", "stale": "#E3C25A", "fresh": "#8FB8E8", "empty": "#8A8A8A"}
STATE_ORDER = {"new": 0, "stale": 1, "fresh": 2, "empty": 3}


def sort_assets(assets, by_state=False):
    """Tri par nom, ou par état (nouveaux, à réexporter, à jour, vides). Pur, testé hors Maya."""
    if by_state:
        return sorted(assets, key=lambda a: (STATE_ORDER.get(a["state"], 9), a["short"].lower()))
    return sorted(assets, key=lambda a: a["short"].lower())


def show():
    """Point d'entree Toolbox (v0.16). L'ancienne fenêtre reste : main()."""
    from jerem_toolbox.core.qt import QtCore, QtGui, QtWidgets
    from jerem_toolbox.ui.widgets import ToolDialog, big_button, button, label, row

    class ExportAssets(ToolDialog):
        TOOL_ID = "export_assets"
        DEFAULT_SIZE = (860, 640)

        def build(self, lay):
            refresh_file_type()
            self.dir_label = label(u"", "h2", wrap=False)
            lay.addLayout(row(self.dir_label, None,
                              button(u"Choisir la destination...", self._change_dir, kind="primary")))
            self.filter = QtWidgets.QLineEdit()
            self.filter.setPlaceholderText(u"Filtrer (nom d'asset)...")
            self.filter.textChanged.connect(lambda *_: self._apply_filter())
            from jerem_toolbox.core import prefs
            self.by_state = QtWidgets.QComboBox()
            self.by_state.addItems([u"Tri : nom", u"Tri : état"])
            self.by_state.currentIndexChanged.connect(lambda i: (prefs.set("export_assets_sort", i), self._fill()))
            lay.addLayout(row(self.filter, self.by_state))
            self.tree = QtWidgets.QTreeWidget()
            self.tree.setHeaderLabels([u"Asset", u"État", u"Meshes", u"Mat.", u"Fichier"])
            self.tree.setRootIsDecorated(False)
            self.tree.setUniformRowHeights(True)
            self.tree.setColumnWidth(0, 280)
            self.tree.setColumnWidth(1, 100)
            self.tree.setColumnWidth(2, 60)
            self.tree.setColumnWidth(3, 50)
            self.tree.itemChanged.connect(lambda *_: self._counts())
            self.tree.itemDoubleClicked.connect(self._select_one)
            lay.addWidget(self.tree, 1)
            self.summary = label(u"", "faint")
            lay.addLayout(row(button(u"Tout", lambda: self._set(None, True), kind="flat"),
                              button(u"Rien", lambda: self._set(None, False), kind="flat"),
                              button(u"Nouveaux + à réexporter", lambda: self._set(("new", "stale")),
                                     kind="flat"),
                              button(u"Sélection Maya", self._from_selection, kind="flat",
                                     tip=u"Coche les assets sélectionnés dans la scène."),
                              None, self.summary))
            lay.addWidget(label(u"Vert = nouveau · jaune = à réexporter · bleu = à jour (décoché) · gris = sans "
                                u"géométrie.  Double-clic : sélectionner l'asset dans la scène.", "faint"))
            self.go = big_button(u"EXPORTER", self._export, tip=u"Un fichier %s par asset coché. Annulable."
                                 % EXTENSION)
            lay.addWidget(self.go)
            self.zero = self.add_option(u"Recentrer chaque asset à l'origine (%s)" % ZERO_MODE, ZERO_TRANSFORM)
            self.absolute = self.add_option(u"Chemins de textures en absolu", ABSOLUTE_TEXTURE_PATHS)
            self.skip = self.add_option(u"Ignorer les fichiers existants", SKIP_EXISTING)
            self.optimize = self.add_option(u"Optimiser la scène avant (supprime les nodes inutilisés de TOUTE la "
                                            u"scène)", OPTIMIZE_BEFORE,
                                            tip=u"Optimize Scene Size de Maya : retire aussi les shaders non "
                                                u"assignés et casse les aperçus Shader Preview / Thumb Cam.")
            self.show_empty = self.add_option(u"Afficher les assets vides", SHOW_EMPTY_ASSETS)
            self.show_empty.toggled.connect(lambda *_: self._apply_filter())
            self.add_more(u"Sélectionner les cochés dans la scène", self._select_checked, separator=True)
            self.add_more(u"Rapport CSV (inventaire) dans la destination", self._report)
            self.add_more(u"Rafraîchir", self._refresh)
            self.items = []
            self.by_state.blockSignals(True)
            self.by_state.setCurrentIndex(1 if prefs.get("export_assets_sort", 0) else 0)
            self.by_state.blockSignals(False)
            self.filter.setText(prefs.get("export_assets_filter", u"") or u"")      # tri et filtre retenus
            self.filter.textChanged.connect(lambda t: prefs.set("export_assets_filter", t))
            STATE["dir"] = remembered_dir()
            self._refresh()

        def _refresh(self):
            STATE["ui"] = {}
            self.loading(0, 1, u"Inventaire des assets...")
            try:
                STATE["assets"] = scan_assets(STATE["dir"])
            finally:
                self.loading(1, 1)
            self._fill()

        def _fill(self):
            self.dir_label.setText(STATE["dir"] or u"Aucune destination choisie")
            self.tree.blockSignals(True)
            self.tree.clear()
            self.items = []
            for a in sort_assets(STATE["assets"], self.by_state.currentIndex() == 1):
                it = QtWidgets.QTreeWidgetItem([a["short"], state_word(a["state"]), str(a["shapes"]),
                                                str(a["materials"]), a["file"] + (u"  ·  %.1f Mo" % a["size"]
                                                                                  if a["exists"] else u"")])
                tip = a["node"] + (u"\n" + u"  ".join(a["tokens"]) if a["tokens"] else u"")
                for c in range(5):
                    it.setToolTip(c, tip)
                it.setForeground(1, QtGui.QBrush(QtGui.QColor(STATE_COL.get(a["state"], "#BDBDBD"))))
                if a["state"] == "empty":
                    it.setFlags(QtCore.Qt.ItemIsUserCheckable)
                else:
                    it.setFlags(it.flags() | QtCore.Qt.ItemIsUserCheckable)
                it.setCheckState(0, QtCore.Qt.Checked if default_checked(a) else QtCore.Qt.Unchecked)
                self.tree.addTopLevelItem(it)
                self.items.append((it, a))
            self.tree.blockSignals(False)
            self._apply_filter()

        def _apply_filter(self):
            pat = self.filter.text().strip().lower()
            for it, a in self.items:
                vis = (a["state"] != "empty" or self.show_empty.isChecked()) and \
                    (not pat or pat in a["short"].lower() or pat in a["node"].lower())
                it.setHidden(not vis)
            self._counts()

        def _checked(self):
            return [a for it, a in self.items if not it.isHidden() and a["state"] != "empty"
                    and it.checkState(0) == QtCore.Qt.Checked]

        def _counts(self):
            c = {}
            for a in STATE["assets"]:
                c[a["state"]] = c.get(a["state"], 0) + 1
            n = len(self._checked())
            self.summary.setText(u"%d coché(s) · %d nouveau(x) · %d à réexporter · %d à jour" % (
                n, c.get("new", 0), c.get("stale", 0), c.get("fresh", 0)))
            self.go.setText(u"EXPORTER %d ASSET(S)" % n if n else u"EXPORTER")
            self.go.setEnabled(bool(n) and bool(STATE["dir"]))

        def _set(self, states=None, value=True):
            self.tree.blockSignals(True)
            for it, a in self.items:
                if a["state"] == "empty":
                    continue
                on = value if states is None else a["state"] in states
                it.setCheckState(0, QtCore.Qt.Checked if on else QtCore.Qt.Unchecked)
            self.tree.blockSignals(False)
            self._counts()

        def _from_selection(self):
            sel = cmds.ls(selection=True, long=True) or []
            if not sel:
                self.status(u"Rien de sélectionné dans la scène.", "warn")
                return
            want = set(a["node"] for _it, a in self.items for n in sel
                       if n == a["node"] or n.startswith(a["node"] + "|"))
            self.tree.blockSignals(True)
            for it, a in self.items:
                if a["state"] != "empty":
                    it.setCheckState(0, QtCore.Qt.Checked if a["node"] in want else QtCore.Qt.Unchecked)
            self.tree.blockSignals(False)
            self._counts()

        def _select_one(self, it, _col=0):
            for item, a in self.items:
                if item is it and cmds.objExists(a["node"]):
                    cmds.select(a["node"], replace=True)

        def _select_checked(self):
            nodes = [a["node"] for a in self._checked() if cmds.objExists(a["node"])]
            if nodes:
                cmds.select(nodes, replace=True)
            self.status(u"%d asset(s) sélectionné(s)." % len(nodes), "info")

        def _change_dir(self):
            d = ask_destination()
            if d:
                STATE["dir"] = d
                self._refresh()

        def _report(self):
            if not STATE["dir"]:
                self.status(u"Choisis d'abord une destination.", "warn")
                return
            write_report()
            self.status(u"Inventaire écrit : %s" % os.path.join(STATE["dir"], REPORT_NAME), "ok")

        def _export(self):
            if not STATE["dir"]:
                self._change_dir()
                if not STATE["dir"]:
                    return
            ok, skipped, failed = export_batch(self._checked(), STATE["dir"], zero=self.zero.isChecked(),
                                               absolute=self.absolute.isChecked(),
                                               skip_existing=self.skip.isChecked(),
                                               optimize=self.optimize.isChecked())
            self._refresh()
            self.status(u"%d exporté(s), %d ignoré(s), %d échec(s). Détail : Script Editor." % (
                ok, skipped, failed), "error" if failed else "ok")

    return ExportAssets.launch()


# =========================================================================
# EXTRAIRE L'ASSET PROPRE (v0.34, 🧪)
# Sélection -> COPIE temporaire nettoyée -> un fichier par asset. L'original
# ne bouge jamais : seule la copie est recentrée, figée, renommée, puis
# supprimée. Les renommages de shaders et chemins de textures faits pour
# l'export sont remis comme avant juste après l'écriture du fichier.
# =========================================================================
CLEAN_PREF = "export_clean"
CLEAN_DEFAULTS = {
    "pivot": "bottom",          # bottom = bas-centre posé en 0,0,0 ; center = centre de la boîte en 0,0,0
    "keep_rx": True,            # rotation de la racine GARDÉE sur X (assets Sketchfab couchés : -90 en X)
    "keep_ry": False,           # Y, Z non gardées : l'asset tourné dans le décor ressort droit
    "keep_rz": False,
    "names": True,              # pasted__, FBXASC, caractères, shapes
    "nomenclature": True,       # suffixes de Paramètres > Nomenclature (objets)
    "shaders": True,            # shaders et SG renommés selon la nomenclature (dans le fichier seulement)
    "absolute": True,           # chemins de textures absolus dans le fichier
    "copy_textures": False,     # textures copiées dans <dossier>/textures
    "per_child": False,         # un groupe sélectionné = un fichier par enfant
    "overwrite": False,         # False = jamais écraser : Rock_grp.ma existe -> Rock_grp_2.ma
    "single_file": False,       # True = toute la sélection dans UN fichier (disposition gardée, ensemble en 0,0,0)
    "file_type": "",            # vide = Paramètres > Export & versions
}
TEX_SUBDIR = "textures"
_TOL = 1e-4


def clean_options(opts=None):
    """Options complètes (clés inconnues ignorées). Pur."""
    out = dict(CLEAN_DEFAULTS)
    for k, v in (opts or {}).items():
        if k in out:
            out[k] = v
    if out["pivot"] not in ("bottom", "center"):
        out["pivot"] = "bottom"
    if (opts or {}).get("unrotate") is False:     # ancien réglage « ne pas remettre droit » = tout garder
        out["keep_rx"] = out["keep_ry"] = out["keep_rz"] = True
    if out["file_type"] not in ("", "mayaAscii", "mayaBinary"):
        out["file_type"] = ""
    return out


def pivot_point(bbox, mode="bottom"):
    """Point posé en 0,0,0 : bas-centre (défaut) ou centre de la boîte [xmin,ymin,zmin,xmax,ymax,zmax]. Pur."""
    cx = (bbox[0] + bbox[3]) * 0.5
    cz = (bbox[2] + bbox[5]) * 0.5
    cy = bbox[1] if mode == "bottom" else (bbox[1] + bbox[4]) * 0.5
    return (cx, cy, cz)


def clean_root_name(short):
    """Nom propre de la racine (sans namespace ni chemin, pasted__, FBXASC, caractères). Pur."""
    from jerem_toolbox.core import naming
    name = short.split("|")[-1].split(":")[-1]
    return naming.legalize(naming.decode_fbxasc(naming.strip_pasted(name))) or "asset"


def extract_file_name(root_name, ext, taken):
    """Nom de fichier d'après la racine, unique dans le lot (taken : noms déjà pris, en minuscules). Pur."""
    base = safe_filename(root_name)
    name = base + ext
    i = 2
    while name.lower() in taken:
        name = "%s_%d%s" % (base, i, ext)
        i += 1
    taken.add(name.lower())
    return name


def top_roots(paths):
    """Garde les racines les plus hautes, dans l'ordre (un enfant d'une racine déjà prise est ignoré). Pur."""
    out = []
    for p in paths:
        if p in out or any(p != q and p.startswith(q + "|") for q in paths):
            continue
        out.append(p)
    return out


def file_base(text):
    """Nom de fichier tapé par l'artiste -> base propre sans extension (« Rock v2.ma » -> « Rock_v2 »). Pur."""
    t = (text or u"").strip()
    low = t.lower()
    for ext in (".ma", ".mb"):
        if low.endswith(ext):
            t = t[:-len(ext)]
    t = re.sub(r"\s+", "_", t.strip())
    return safe_filename(t) if t else u""


def extract_plan(roots, out_dir, ext, existing=None, overwrite=False, names=None):
    """[{node, name, file, path, exists, bumped, custom}] : un fichier par racine. Pur.

    existing  : noms de fichiers déjà dans le dossier (minuscules).
    overwrite : False (défaut) = un fichier existant n'est JAMAIS écrasé : nom suivant libre (_2, _3...),
                bumped = le nom voulu était pris. True = on écrase (exists = sera écrasé).
    names     : {racine: nom de fichier choisi par l'artiste} (sinon le nom propre de la racine)."""
    taken = set()
    existing = set(existing or ())
    names = names or {}
    plan = []
    for node in roots:
        name = clean_root_name(node)
        custom = file_base(names.get(node, u""))
        base = custom or safe_filename(name)
        blocked = taken if overwrite else (taken | existing)
        f = base + ext
        i = 2
        while f.lower() in blocked:
            f = "%s_%d%s" % (base, i, ext)
            i += 1
        taken.add(f.lower())
        plan.append({"node": node, "name": name, "file": f, "path": os.path.join(out_dir, f) if out_dir else f,
                     "exists": overwrite and f.lower() in existing,
                     "bumped": (not overwrite) and (base + ext).lower() in existing,
                     "custom": bool(custom)})
    return plan


def kept_rotation(rot, keep):
    """Rotation de la racine après le choix : axes gardés tels quels, les autres à 0. Pur.
    rot = (rx, ry, rz) ; keep = (garder X, garder Y, garder Z)."""
    return [float(r) if k else 0.0 for r, k in zip(rot, keep)]


def rotation_text(rot, tol=0.01):
    """« X -90 · Y 37 » (seulement les axes non nuls), « 0 » si droit. Pur."""
    parts = [u"%s %s" % (a, (u"%.1f" % r).rstrip("0").rstrip(".")) for a, r in zip("XYZ", rot) if abs(r) > tol]
    return u" · ".join(parts) or u"0"


SINGLE_KEY = u"__un_seul_fichier__"     # clé du nom choisi quand tout part dans un seul fichier


def set_name(roots):
    """Nom du fichier unique : le groupe parent commun s'il y en a un (« SET »), sinon « Assets_<n> ». Pur."""
    parents = set(r.rsplit("|", 1)[0] for r in roots)
    if len(parents) == 1:
        par = parents.pop()
        if par:
            return clean_root_name(par)
    return u"Assets_%d" % len(roots)


def single_plan(roots, out_dir, ext, existing=None, overwrite=False, names=None):
    """Plan d'UN fichier pour toute la sélection : [{..., nodes: [racines]}] (même règles de nom que
    extract_plan : jamais d'écrasement par défaut, nom choisi sous SINGLE_KEY). Pur."""
    if not roots:
        return []
    pseudo = u"|" + set_name(roots)
    custom = (names or {}).get(SINGLE_KEY, u"")
    item = extract_plan([pseudo], out_dir, ext, existing, overwrite, {pseudo: custom} if custom else None)[0]
    item.update(node=roots[0], nodes=list(roots))
    return [item]


def same_matrix(a, b, tol=_TOL):
    """Deux matrices monde (16 nombres) égales à la tolérance près. Pur."""
    if not a or not b or len(a) != len(b):
        return False
    return all(abs(x - y) <= tol * max(1.0, abs(x), abs(y)) for x, y in zip(a, b))


def moved_nodes(before, after, tol=_TOL):
    """Clés dont la matrice a changé (ou disparu) entre deux relevés {clé: matrice}. Pur."""
    return sorted(k for k, m in before.items() if not same_matrix(m, after.get(k), tol))


def texture_target(src, tex_dir, used):
    """Chemin de la copie d'une texture dans tex_dir ; deux sources au même nom ne s'écrasent pas. Pur.

    used : {nom de fichier en minuscules: source déjà copiée sous ce nom}."""
    name = os.path.basename(src.replace("\\", "/"))
    stem, ext = os.path.splitext(name)
    i = 2
    while name.lower() in used and used[name.lower()] != src:
        name = "%s_%d%s" % (stem, i, ext)
        i += 1
    used[name.lower()] = src
    return os.path.join(tex_dir, name).replace("\\", "/")


_TILE_RE = re.compile(r"<udim>|<uvtile>|u<u>_v<v>|<f>", re.IGNORECASE)


def tile_files(path, listing):
    """Fichiers d'un dossier qui correspondent à un chemin à tuiles (<UDIM>...). listing : noms du dossier. Pur."""
    base = os.path.basename(path.replace("\\", "/"))
    if not _TILE_RE.search(base):
        return [base] if base in listing else []
    pat = re.compile(".*".join(re.escape(p) for p in _TILE_RE.split(base)) + "$", re.IGNORECASE)
    return sorted(f for f in listing if pat.match(f))


def status_line(results):
    """(texte, niveau) de la ligne de statut après une extraction. Pur.

    results : [{name, file, error, moved}] ; moved = noeuds de l'original qui ont bougé (doit rester vide)."""
    ok = [r for r in results if not r.get("error")]
    bad = [r for r in results if r.get("error")]
    moved = [r for r in results if r.get("moved")]
    if not results:
        return u"Rien à exporter : sélectionne un asset ou un groupe.", "warn"
    txt = u"%d asset(s) exporté(s)" % len(ok)
    if ok:
        txt += u" (%s)" % u", ".join(r["file"] for r in ok[:3]) + (u"..." if len(ok) > 3 else u"")
    if bad:
        txt += u" · %d échec(s) : %s" % (len(bad), u", ".join(r["name"] for r in bad[:3]))
    if moved:
        txt += u" · ATTENTION : l'original a bougé (%s), Ctrl+Z" % u", ".join(r["name"] for r in moved[:3])
        return txt, "error"
    bumped = [r for r in ok if r.get("bumped")]
    if bumped:
        txt += u" · %d nom(s) changé(s) pour ne rien écraser" % len(bumped)
    over = [r for r in ok if r.get("overwritten")]
    if over:
        txt += u" · %d fichier(s) écrasé(s)" % len(over)
    txt += u" · original intact (vérifié)" if ok else u""
    return txt, ("error" if bad and not ok else "warn" if bad else "ok")


# ------------------------------------------------------------------ Maya
def extract_roots(per_child=False):
    """Racines à extraire : la sélection (transforms, shapes -> leur parent), les plus hautes seulement."""
    sel = cmds.ls(selection=True, long=True, objectsOnly=True) or []
    trs = []
    for n in sel:
        if cmds.nodeType(n) != "transform":
            p = cmds.listRelatives(n, parent=True, fullPath=True) or []
            if not p:
                continue
            n = p[0]
        if n not in trs:
            trs.append(n)
    roots = top_roots(trs)
    if per_child:
        out = []
        for r in roots:
            kids = [k for k in cmds.listRelatives(r, children=True, fullPath=True, type="transform") or []
                    if cmds.listRelatives(k, allDescendents=True, type="mesh")]   # caméras, lights : sautées
            out.extend(kids or [r])
        roots = out
    return roots


def _uuid(node):
    return (cmds.ls(node, uuid=True) or [None])[0]


def _by_uuid(uid):
    return (cmds.ls(uid, long=True) or [None])[0] if uid else None


def _world_matrices(root):
    """{uuid: matrice monde} de la racine et de tous ses transforms."""
    nodes = [root] + (cmds.listRelatives(root, allDescendents=True, fullPath=True, type="transform") or [])
    out = {}
    for n in nodes:
        try:
            out[_uuid(n)] = cmds.xform(n, query=True, worldSpace=True, matrix=True)
        except RuntimeError:
            pass
    return out


def _hierarchy(root):
    """Transforms de la copie, racine comprise, du plus profond au plus haut."""
    kids = cmds.listRelatives(root, allDescendents=True, fullPath=True, type="transform") or []
    return sorted(kids, key=lambda x: -x.count("|")) + [root]


def _unlock(nodes):
    for n in nodes:
        for a in ("t", "r", "s", "tx", "ty", "tz", "rx", "ry", "rz", "sx", "sy", "sz", "v"):
            try:
                cmds.setAttr(n + "." + a, lock=False)
            except (RuntimeError, ValueError):
                pass


def _strip_namespaces(root):
    """La copie sort des namespaces (ref:Rock -> Rock). Retourne la racine (chemin à jour)."""
    uid = _uuid(root)
    for n in _hierarchy(_by_uuid(uid)):
        short = n.split("|")[-1]
        if ":" in short:
            try:
                cmds.rename(n, ":" + short.split(":")[-1])
            except RuntimeError:
                pass
        for s in cmds.listRelatives(_by_uuid(_uuid(n)) or n, shapes=True, fullPath=True) or []:
            ss = s.split("|")[-1]
            if ":" in ss:
                try:
                    cmds.rename(s, ":" + ss.split(":")[-1])
                except RuntimeError:
                    pass
    return _by_uuid(uid)


def _clean_names(root):
    """pasted__, FBXASC, caractères (sous la racine ; la racine est nommée à part)."""
    from jerem_toolbox.core import naming
    uid = _uuid(root)
    for n in _hierarchy(root)[:-1]:
        if not cmds.objExists(n):
            continue
        old = n.split("|")[-1]
        new = naming.legalize(naming.decode_fbxasc(naming.strip_pasted(old)))
        if new and new != old:
            try:
                cmds.rename(n, new)
            except RuntimeError:
                pass
    return _by_uuid(uid)


def _apply_nomenclature(root):
    """Suffixes de la nomenclature sur les objets SOUS la racine (la copie seulement)."""
    from jerem_toolbox.core import nomenclature
    uid = _uuid(root)
    kids = cmds.listRelatives(root, allDescendents=True, fullPath=True, type="transform") or []
    if kids:
        rows = nomenclature.plan([k for k in kids if nomenclature.node_kind(k)])
        for n, _k, old, new, _p in sorted(rows, key=lambda r: -r[0].count("|")):
            if cmds.objExists(n) and new.split(":")[-1] != old:
                try:
                    cmds.rename(n, new.split(":")[-1])
                except RuntimeError:
                    pass
    return _by_uuid(uid)


def _fix_shapes(root):
    """Chaque shape s'appelle <transform>Shape (ou ShapeN s'il y en a plusieurs)."""
    for t in _hierarchy(root):
        shapes = cmds.listRelatives(t, shapes=True, fullPath=True, noIntermediate=True) or []
        base = t.split("|")[-1].split(":")[-1]
        for i, s in enumerate(shapes):
            want = base + "Shape" + (str(i + 1) if i else "")
            if s.split("|")[-1] != want:
                try:
                    cmds.rename(s, want)
                except RuntimeError:
                    pass


def _remove_empty_groups(root):
    """Groupes vides de la copie retirés (plusieurs passes). Retourne le nombre."""
    n = 0
    for _ in range(10):
        empty = [t for t in _hierarchy(root)[:-1] if cmds.objExists(t) and cmds.nodeType(t) == "transform"
                 and not cmds.listRelatives(t, children=True)]
        if not empty:
            break
        for t in empty:
            try:
                cmds.delete(t)
                n += 1
            except RuntimeError:
                pass
    return n


def _delete_history(root):
    nodes = _hierarchy(root)
    shapes = cmds.listRelatives(nodes, shapes=True, fullPath=True) or []
    try:
        cmds.delete(nodes + shapes, constructionHistory=True)
    except RuntimeError as e:
        print("[Asset propre] historique : %s" % e)
    inter = cmds.ls(cmds.listRelatives(nodes, shapes=True, fullPath=True) or [], intermediateObjects=True,
                    long=True) or []
    if inter:
        try:
            cmds.delete(inter)
        except RuntimeError:
            pass


def _place_and_freeze(root, mode, keep=(True, False, False)):
    """Rotation de la racine : axes gardés (keep X, Y, Z) tels quels, les autres à 0 ; puis pivot (bas-centre ou
    centre) posé en 0,0,0 et transforms figés. La copie est déjà sortie de son groupe : rotate = rotation monde."""
    if not all(keep):
        r = cmds.getAttr(root + ".rotate")[0]
        cmds.setAttr(root + ".rotate", *kept_rotation(r, keep))
        if not any(keep):
            try:
                cmds.setAttr(root + ".rotateAxis", 0, 0, 0)
            except RuntimeError:
                pass
    bb = cmds.exactWorldBoundingBox(root)
    p = pivot_point(bb, mode)
    cmds.move(-p[0], -p[1], -p[2], root, relative=True, worldSpace=True)
    cmds.makeIdentity(root, apply=True, translate=True, rotate=True, scale=True, normal=False,
                      preserveNormals=True)
    # pivots propres : la racine en 0,0,0, chaque objet au même endroit relatif de sa boîte
    for t in _hierarchy(root):
        try:
            if t == root:
                cmds.xform(t, worldSpace=True, pivots=(0, 0, 0))
            else:
                cmds.xform(t, worldSpace=True, pivots=pivot_point(cmds.exactWorldBoundingBox(t), mode))
        except RuntimeError:
            pass
    return p


def _shading_of(root):
    """(shading groups, shaders, file nodes) branchés à la copie."""
    shapes = cmds.listRelatives(root, allDescendents=True, fullPath=True, type="mesh", noIntermediate=True) or []
    sgs = shading_groups_of_shapes(shapes)
    mats = []
    for sg in sgs:
        for m in cmds.listConnections(sg + ".surfaceShader", source=True, destination=False) or []:
            if m not in mats:
                mats.append(m)
    srcs = list(mats)
    for sg in sgs:      # displacement et volume font aussi partie du réseau exporté
        srcs += cmds.listConnections([sg + ".displacementShader", sg + ".volumeShader"], source=True,
                                     destination=False) or []
    files = cmds.ls(cmds.listHistory(srcs) or [], type="file") if srcs else []
    return sgs, mats, sorted(set(files or []))


def _temp_rename_shading(sgs, mats, undo):
    """Shaders et SG renommés selon la nomenclature, le temps de l'export (undo : liste à défaire)."""
    from jerem_toolbox.core import nomenclature
    nodes = [n for n in list(mats) + list(sgs) if not cmds.referenceQuery(n, isNodeReferenced=True)
             and n not in nomenclature.PROTECTED]
    for n, _k, old, new, _p in nomenclature.plan(nodes):
        new = new.split(":")[-1]
        if old == new or cmds.objExists(new):
            continue
        uid = _uuid(n)
        try:
            cmds.rename(n, new)
            undo.append(("name", uid, old))
        except RuntimeError:
            pass


def _temp_strip_namespaces(sgs, mats, undo):
    """Shaders, SG et tout leur réseau (file, place2d...) sans namespace dans le fichier (ns:Rock_SH -> Rock_SH).
    Les nodes référencés ne peuvent pas être renommés par Maya : ils gardent le leur. Retourne ce nombre."""
    net = list(sgs) + list(mats)
    srcs = list(mats)
    for sg in sgs:
        srcs += cmds.listConnections([sg + ".displacementShader", sg + ".volumeShader"], source=True,
                                     destination=False) or []
    for n in (cmds.listHistory(srcs) or []) if srcs else []:
        if n not in net and cmds.nodeType(n) not in ("mesh", "transform"):
            net.append(n)
    kept = 0
    for n in net:
        short = n.split("|")[-1]
        if ":" not in short or not cmds.objExists(n):
            continue
        if cmds.referenceQuery(n, isNodeReferenced=True):
            kept += 1
            continue
        base = short.split(":")[-1]
        if cmds.objExists(base):
            continue                      # un homonyme hors namespace : on ne l'écrase pas
        uid = _uuid(n)
        try:
            cmds.rename(n, ":" + base)
            undo.append(("name", uid, short))
        except RuntimeError:
            pass
    return kept


def _temp_textures(files, out_dir, copy_files, absolute, undo, used):
    """Chemins de textures pour l'export : absolus, ou copiés dans <dossier>/textures. Retourne le nombre copié."""
    import shutil
    root = cmds.workspace(query=True, rootDirectory=True) or ""
    tex_dir = os.path.join(out_dir, TEX_SUBDIR)
    copied = 0
    for f in files:
        try:
            path = cmds.getAttr(f + ".fileTextureName") or ""
        except (RuntimeError, ValueError):
            continue
        if not path:
            continue
        src = path if os.path.isabs(path) else os.path.normpath(os.path.join(root, path))
        new = src if absolute else path
        if copy_files:
            folder = os.path.dirname(src)
            try:
                listing = os.listdir(folder)
            except OSError:
                listing = []
            tiles = tile_files(src, listing)
            if tiles:
                if not os.path.isdir(tex_dir):
                    os.makedirs(tex_dir)
                if _TILE_RE.search(os.path.basename(src)):      # <UDIM> : toutes les tuiles, mêmes noms
                    new = os.path.join(tex_dir, os.path.basename(src)).replace("\\", "/")
                    pairs = [(t, t) for t in tiles]
                else:
                    new = texture_target(src, tex_dir, used)
                    pairs = [(tiles[0], os.path.basename(new))]
                for s_name, d_name in pairs:
                    s_path, d_path = os.path.join(folder, s_name), os.path.join(tex_dir, d_name)
                    if not os.path.exists(d_path) or os.path.getmtime(d_path) < os.path.getmtime(s_path):
                        shutil.copy2(s_path, d_path)
                        copied += 1
            else:
                print("[Asset propre] texture introuvable, chemin gardé : %s" % path)
        if new != path:
            cmds.setAttr(f + ".fileTextureName", new, type="string")
            undo.append(("tex", f, path))
    return copied


def _restore(undo):
    """Défait les changements temporaires (noms de shaders, chemins), du dernier au premier."""
    for kind, key, old in reversed(undo):
        try:
            if kind == "name":
                node = _by_uuid(key)
                if node and node.split("|")[-1] != old:
                    cmds.rename(node, old)
            elif kind == "tex" and cmds.objExists(key):
                cmds.setAttr(key + ".fileTextureName", old, type="string")
        except RuntimeError as e:
            print("[Asset propre] remise en place %s : %s" % (key, e))
    del undo[:]


def extract_one(item, out_dir, opts, used_textures=None):
    """Exporte UNE racine (ou, avec item["nodes"], plusieurs dans un seul fichier, disposition gardée) via des
    copies. Retourne {name, file, error, moved, size, textures}."""
    opts = clean_options(opts)
    ftype = opts["file_type"] or refresh_file_type()
    nodes = list(item.get("nodes") or [item["node"]])
    res = {"name": item["name"], "file": item["file"], "error": None, "moved": [], "size": 0.0, "textures": 0,
           "bumped": bool(item.get("bumped")), "overwritten": bool(item.get("exists"))}
    missing = [n for n in nodes if not cmds.objExists(n)]
    if missing:
        res["error"] = u"introuvable : %s" % missing[0].split("|")[-1]
        return res
    nodes = [n for n in nodes if cmds.listRelatives(n, allDescendents=True, type="mesh")]
    if not nodes:
        res["error"] = u"aucune géométrie"
        return res
    before = {}
    for n in nodes:
        before.update(_world_matrices(n))
    origs = [(_uuid(n), n.split("|")[-1]) for n in nodes]
    undo = []
    cuid = None
    copies = []                                    # toutes les copies, suivies dès leur création (finally)
    try:
        for n in nodes:
            c = cmds.duplicate(n, returnRootsOnly=True)[0]
            c = (cmds.ls(c, long=True) or [c])[0]
            copies.append(_uuid(c))
            _unlock(_hierarchy(c))                 # un canal verrouillé bloquerait parent / freeze
            if cmds.listRelatives(c, parent=True):
                cmds.parent(c, world=True)         # garde la place et la taille monde
        if len(copies) == 1:
            cuid = copies[0]
        else:                                      # un seul fichier : un groupe, chacun à sa place
            grp = cmds.group(empty=True, world=True, name="jtbExtractGrp#")
            cuid = _uuid(grp)
            for (_ouid, oname), cu in zip(origs, copies):
                cmds.parent(_by_uuid(cu), _by_uuid(cuid))
                try:
                    cmds.rename(_by_uuid(cu), clean_root_name(oname))   # « Crate1 » de la copie -> « Crate »
                except RuntimeError:
                    pass
        copy = _by_uuid(cuid)
        copy = _strip_namespaces(copy)
        _delete_history(copy)
        _place_and_freeze(copy, opts["pivot"], (opts["keep_rx"], opts["keep_ry"], opts["keep_rz"]))
        if opts["names"]:
            copy = _clean_names(copy)
        if opts["nomenclature"]:
            copy = _apply_nomenclature(copy)
        _remove_empty_groups(copy)
        # la racine prend le nom propre de l'original ; un homonyme à la racine de la scène
        # (souvent l'original lui-même) est renommé le temps de l'export
        want = item["name"]
        if opts["nomenclature"]:
            from jerem_toolbox.core import nomenclature
            kind = nomenclature.node_kind(copy) or "group"
            if nomenclature.issues(want, kind):
                want = nomenclature.expected(want, kind).split(":")[-1]
        for other in cmds.ls(want, long=True) or []:
            if other != copy and other.count("|") == 1:
                uid = _uuid(other)
                old = other.split("|")[-1]
                if cmds.referenceQuery(other, isNodeReferenced=True):
                    raise RuntimeError(u"« %s » existe déjà à la racine de la scène (référencé) : décoche "
                                       u"Nomenclature ou renomme l'asset" % old)
                cmds.rename(other, old + "_JTBtmp#")
                undo.append(("name", uid, old))
        copy = _by_uuid(cuid)
        if copy.split("|")[-1] != want:
            cmds.rename(copy, want)
        copy = _by_uuid(cuid)
        _fix_shapes(copy)
        sgs, mats, files = _shading_of(copy)
        res["ns_kept"] = _temp_strip_namespaces(sgs, mats, undo)
        sgs, mats, files = _shading_of(copy)
        if opts["shaders"]:
            _temp_rename_shading(sgs, mats, undo)
        if opts["absolute"] or opts["copy_textures"]:
            res["textures"] = _temp_textures(files, out_dir, bool(opts["copy_textures"]), bool(opts["absolute"]),
                                             undo, used_textures if used_textures is not None else {})
        cmds.select(copy, replace=True)
        cmds.file(item["path"], force=True, type=ftype, exportSelected=True, preserveReferences=False,
                  constructionHistory=False, channels=True, expressions=False, constraints=False,
                  shader=True, options="v=0;")
        res["size"] = os.path.getsize(item["path"]) / (1024.0 * 1024.0)
    except Exception as e:  # un asset qui échoue n'arrête pas les autres
        res["error"] = u"%s" % e
        print("[Asset propre] %s : %s" % (item["name"], e))
    finally:
        for uid in [cuid] + copies:                # le groupe, puis toute copie encore là
            c = _by_uuid(uid)
            if c:
                try:
                    cmds.delete(c)
                except RuntimeError as e:
                    print("[Asset propre] copie non supprimée (%s) : %s" % (c, e))
        _restore(undo)
        after = {}
        for ouid, oname in origs:
            n = _by_uuid(ouid)
            if n and n.split("|")[-1] != oname:
                try:
                    cmds.rename(n, oname)
                except RuntimeError:
                    pass
            n = _by_uuid(ouid)
            if n:
                after.update(_world_matrices(n))
            else:
                res["moved"].append(u"original disparu : %s" % oname)
        res["moved"] += moved_nodes(before, after)
    return res


def extract_batch(roots, out_dir, opts=None, on_step=None, names=None):
    """Exporte chaque racine dans son propre fichier (un seul Ctrl+Z). names : {racine: nom de fichier choisi}.
    Sans l'option overwrite, aucun fichier existant n'est écrasé. Retourne [résultats]."""
    from jerem_toolbox.core.maya_utils import undo_chunk
    opts = clean_options(opts)
    ftype = opts["file_type"] or refresh_file_type()
    ext = ".ma" if ftype == "mayaAscii" else ".mb"
    if not os.path.isdir(out_dir):
        os.makedirs(out_dir)
    existing = [f.lower() for f in os.listdir(out_dir)]
    if opts["single_file"] and len(roots) > 1:
        plan = single_plan(roots, out_dir, ext, existing, bool(opts["overwrite"]), names)
    else:
        plan = extract_plan(roots, out_dir, ext, existing, bool(opts["overwrite"]), names)
    prev = cmds.ls(selection=True, long=True) or []
    results = []
    used = {}
    with undo_chunk("jtbExtractClean"):
        try:
            for i, item in enumerate(plan):
                if on_step:
                    on_step(i, len(plan), item["name"])
                results.append(extract_one(item, out_dir, dict(opts, file_type=ftype), used))
        finally:
            try:
                cmds.select(prev, replace=True) if prev else cmds.select(clear=True)
            except (RuntimeError, ValueError):
                pass
    for r in results:
        print("[Asset propre] %-30s %s" % (r["name"], r["error"] or u"OK  %s  %.2f Mo%s" % (
            r["file"], r["size"], u"  (ORIGINAL A BOUGÉ : %d noeud(s))" % len(r["moved"]) if r["moved"] else u"")))
        if r.get("ns_kept"):
            print("[Asset propre]    %d node(s) de shading référencé(s) : namespace gardé (Maya refuse de "
                  "renommer un node référencé ; importe la référence pour l'enlever)" % r["ns_kept"])
    return results


def clean_dir_start(last, scene_path, workspace):
    """Dossier où ouvrir le sélecteur : le dernier utilisé s'il existe, sinon celui de la scène, sinon le projet.
    Pur (l'existence est testée par os.path.isdir)."""
    for d in (last, os.path.dirname(scene_path or u""), workspace):
        if d and os.path.isdir(d):
            return d
    return u""


def remember_clean_dir(path, n=8):
    """Retient le dossier d'Asset propre (fenêtre, recettes) et l'ajoute aux récents ▾."""
    from jerem_toolbox.core import prefs
    prefs.set("export_clean_dir", path)
    items = [p for p in (prefs.get("recent_export_clean", []) or []) if p != path]
    prefs.set("recent_export_clean", ([path] + items)[:n])


def ask_clean_dir():
    """Demande le dossier d'export (sélecteur de Maya) et le retient. u"" si annulé ou Maya sans interface."""
    from jerem_toolbox.core import prefs
    try:
        if cmds.about(batch=True):
            return u""
    except Exception:
        pass
    start = clean_dir_start(prefs.get("export_clean_dir", u"") or u"",
                            cmds.file(query=True, sceneName=True) or u"",
                            cmds.workspace(query=True, rootDirectory=True) or u"")
    try:
        picked = cmds.fileDialog2(fileMode=3, caption=u"Asset propre : dossier d'export",
                                  startingDirectory=start) or []
    except Exception as e:
        print("[Asset propre] sélecteur de dossier : %s" % e)
        return u""
    if not picked:
        return u""
    remember_clean_dir(picked[0])
    return picked[0]


def load_clean_options():
    try:
        from jerem_toolbox.core import prefs
        return clean_options(prefs.get(CLEAN_PREF, None) or {})
    except Exception:
        return clean_options()


def save_clean_options(opts):
    try:
        from jerem_toolbox.core import prefs
        prefs.set(CLEAN_PREF, clean_options(opts))
    except Exception:
        pass


PIVOT_CHOICES = [("bottom", u"Pivot en bas au centre, posé en 0,0,0"), ("center", u"Pivot au centre, posé en 0,0,0")]
CLEAN_BOXES = [  # (clé, libellé, infobulle)
    ("names", u"Noms propres (pasted__, FBXASC, caractères, shapes)", u""),
    ("nomenclature", u"Nomenclature sur les objets (_grp, _mesh...)", u"Paramètres > Nomenclature."),
    ("shaders", u"Shaders et SG à la nomenclature (dans le fichier seulement)",
     u"Ta scène garde ses noms : le renommage est défait juste après l'écriture du fichier."),
    ("absolute", u"Chemins de textures en absolu", u"Le fichier retrouve ses textures depuis n'importe quel projet."),
    ("copy_textures", u"Copier les textures à côté (dossier textures)",
     u"Les textures sont copiées dans <dossier>/textures et le fichier pointe vers ces copies. "
     u"Les tuiles UDIM suivent."),
]


def show_clean():
    """Fenêtre « Asset propre » : la sélection exportée propre, sans toucher la scène."""
    from jerem_toolbox.core.qt import QtCore, QtGui, QtWidgets
    from jerem_toolbox.ui import style
    from jerem_toolbox.ui.widgets import ToolDialog, big_button, button, label, recent_button, row

    class AssetPropre(ToolDialog):
        TOOL_ID = "export_clean"
        DEFAULT_SIZE = (560, 640)

        def build(self, lay):
            from jerem_toolbox.core import prefs
            o = load_clean_options()
            self.setAcceptDrops(True)
            # 1. la cible
            self.target = label(u"", "h2")
            lay.addWidget(self.target)
            self.tree = QtWidgets.QTreeWidget()
            self.tree.setHeaderLabels([u"Asset", u"Fichier", u"Rotation", u"État"])
            self.tree.setRootIsDecorated(False)
            self.tree.setColumnWidth(0, 140)
            self.tree.setColumnWidth(1, 160)
            self.tree.setColumnWidth(2, 100)
            self.tree.setMinimumHeight(110)
            self.tree.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)   # seul _double ouvre l'édition
            self.tree.itemDoubleClicked.connect(self._double)
            self.tree.itemChanged.connect(self._renamed)
            self.tree.setToolTip(u"Double-clic sur le nom de fichier : le changer. Double-clic sur l'asset : le "
                                 u"sélectionner dans la scène.")
            self.custom = {}              # {racine: nom de fichier tapé}, gardé tant que la fenêtre est ouverte
            lay.addWidget(self.tree, 1)
            lay.addWidget(label(u"Double-clic sur un nom de fichier pour le changer. Un fichier qui existe déjà "
                                u"n'est jamais écrasé (nom suivant : _2, _3...), sauf option dans ⋯.", "faint"))
            self.folder = QtWidgets.QLineEdit(prefs.get("export_clean_dir", u"") or u"")
            self.folder.setPlaceholderText(u"Dossier où écrire les fichiers (glisse un dossier ici)")
            self.folder.editingFinished.connect(self._plan)
            lay.addLayout(row(self.folder, recent_button(self.folder, "export_clean", self._plan),
                              button(u"...", self._pick, kind="flat", tip=u"Choisir le dossier d'export.")))
            # 2. la recette
            box = QtWidgets.QGroupBox(u"Recette (appliquée à la copie, jamais à ta scène)")
            g = QtWidgets.QVBoxLayout(box)
            self.pivot = QtWidgets.QComboBox()
            for k, txt in PIVOT_CHOICES:
                self.pivot.addItem(txt, k)
            self.pivot.setCurrentIndex(0 if o["pivot"] == "bottom" else 1)
            g.addWidget(self.pivot)
            self.keep = {}
            rot_row = [label(u"Rotation à garder :", "dim", wrap=False)]
            for ax in "xyz":
                cb = QtWidgets.QCheckBox(ax.upper())
                cb.setChecked(bool(o["keep_r" + ax]))
                cb.setToolTip(u"Coché : la rotation %s de l'asset reste dans le fichier (ex. X -90 d'un asset "
                              u"Sketchfab). Décoché : remise à 0, l'asset ressort droit sur cet axe." % ax.upper())
                cb.toggled.connect(lambda *_: (self._save(), self._plan()))
                self.keep[ax] = cb
                rot_row.append(cb)
            rot_row.append(None)
            g.addLayout(row(*rot_row))
            self.single = QtWidgets.QCheckBox(u"Tout dans un seul fichier (les assets gardent leur disposition)")
            self.single.setToolTip(u"Plusieurs assets sélectionnés -> UN fichier : ils sont rangés sous un groupe, "
                                   u"chacun à sa place par rapport aux autres, et c'est l'ensemble qui est posé "
                                   u"en 0,0,0. Décoché : un fichier par asset.")
            self.single.setChecked(bool(o["single_file"]))
            self.single.toggled.connect(lambda *_: (self._save(), self._plan()))
            g.addWidget(self.single)
            self.boxes = {}
            for k, txt, tip in CLEAN_BOXES:
                cb = QtWidgets.QCheckBox(txt)
                cb.setChecked(bool(o[k]))
                if tip:
                    cb.setToolTip(tip)
                cb.toggled.connect(lambda *_: self._save())
                g.addWidget(cb)
                self.boxes[k] = cb
            self.pivot.currentIndexChanged.connect(lambda *_: self._save())
            g.addWidget(label(u"Toujours : copie, namespaces et historique retirés, freeze, pivots propres, "
                              u"groupes vides retirés, unités de la scène, shaders et textures gardés.", "faint"))
            lay.addWidget(box)
            # 3. un gros bouton
            self.go = big_button(u"EXTRAIRE L'ASSET PROPRE", self._run,
                                 tip=u"Un fichier par asset sélectionné. Ta scène ne bouge pas : tout se fait sur "
                                     u"une copie supprimée après l'export (vérifié). Les fichiers écrits restent.")
            lay.addWidget(self.go)
            lay.addLayout(row(button(u"Ouvrir le dossier", self._open, kind="flat"), None))
            # ⋯
            self.per_child = self.add_option(u"Un groupe sélectionné = un fichier par enfant", False,
                                             o["per_child"], on_change=lambda *_: (self._save(), self._plan()))
            self.binary = self.add_option(u"Format binaire (.mb)", False, o["file_type"] == "mayaBinary",
                                          on_change=lambda *_: (self._save(), self._plan()))
            self.overwrite = self.add_option(u"Écraser les fichiers qui existent déjà", False, o["overwrite"],
                                             tip=u"Décoché (conseillé) : Rock_grp.ma existe -> Rock_grp_2.ma.",
                                             on_change=lambda *_: (self._save(), self._plan()))
            self.add_more(u"Ancien Export par Asset (toute la scène)", lambda: show(), separator=True)
            self._job = None
            try:
                self._job = cmds.scriptJob(event=["SelectionChanged",
                                                  lambda: QtCore.QTimer.singleShot(0, self._plan)])
            except Exception:
                pass
            self._plan()

        def closeEvent(self, event):
            try:
                if self._job and cmds.scriptJob(exists=self._job):
                    cmds.scriptJob(kill=self._job, force=True)
            except Exception:
                pass
            super(AssetPropre, self).closeEvent(event)

        def dragEnterEvent(self, e):
            if e.mimeData().hasUrls():
                e.acceptProposedAction()

        def dropEvent(self, e):
            for u in e.mimeData().urls():
                p = u.toLocalFile()
                if p:
                    self.folder.setText(p if os.path.isdir(p) else os.path.dirname(p))
                    self._plan()
                    return

        def _opts(self):
            o = {k: cb.isChecked() for k, cb in self.boxes.items()}
            for ax, cb in getattr(self, "keep", {}).items():
                o["keep_r" + ax] = cb.isChecked()
            o["pivot"] = self.pivot.currentData() or "bottom"
            o["per_child"] = bool(self.per_child and self.per_child.isChecked())
            o["file_type"] = "mayaBinary" if (self.binary and self.binary.isChecked()) else "mayaAscii"
            o["overwrite"] = bool(getattr(self, "overwrite", None) and self.overwrite.isChecked())
            o["single_file"] = bool(getattr(self, "single", None) and self.single.isChecked())
            return clean_options(o)

        def _save(self):
            save_clean_options(self._opts())

        def _ext(self):
            return ".mb" if self._opts()["file_type"] == "mayaBinary" else ".ma"

        def _plan(self):
            if getattr(self, "_busy", False):
                return                    # pendant l'export la sélection bouge (la copie) : on attend la fin
            try:
                roots = extract_roots(self._opts()["per_child"])
            except Exception:
                roots = []
            d = self.folder.text().strip()
            try:
                existing = [f.lower() for f in os.listdir(d)] if d and os.path.isdir(d) else []
            except OSError:
                existing = []
            o = self._opts()
            self.single_mode = o["single_file"] and len(roots) > 1
            if self.single_mode:
                self.items = single_plan(roots, d, self._ext(), existing, o["overwrite"], self.custom)
            else:
                self.items = extract_plan(roots, d, self._ext(), existing, o["overwrite"], self.custom)
            self.tree.blockSignals(True)
            self.tree.clear()
            for it in self.items:
                if it["exists"]:
                    etat, col = u"sera écrasé", style.C["danger"]
                elif it["bumped"]:
                    etat, col = u"existe : renommé", style.C["edit"]
                else:
                    etat, col = u"nouveau", style.C["safe"]
                try:
                    rot = cmds.xform(it["node"], query=True, worldSpace=True, rotation=True) or [0, 0, 0]
                except Exception:
                    rot = [0, 0, 0]
                keep = [self.keep[a].isChecked() for a in "xyz"] if getattr(self, "keep", None) else [1, 0, 0]
                rtxt = rotation_text(rot)
                if it.get("nodes"):                         # un seul fichier pour toute la sélection
                    rtxt = u"gardées"
                    w = QtWidgets.QTreeWidgetItem([u"%d assets" % len(it["nodes"]), it["file"], rtxt, etat])
                    w.setToolTip(0, u"\n".join(n.split("|")[-1] for n in it["nodes"]))
                else:
                    w = QtWidgets.QTreeWidgetItem([it["name"], it["file"], rtxt, etat])
                w.setFlags(w.flags() | QtCore.Qt.ItemIsEditable)
                if not it.get("nodes"):
                    w.setToolTip(0, it["node"])
                w.setToolTip(1, u"Double-clic pour changer le nom du fichier.")
                w.setToolTip(2, u"Rotation de l'asset dans la scène : %s\nDans le fichier : %s" % (
                    rtxt, rotation_text(kept_rotation(rot, keep))))
                w.setForeground(3, QtGui.QBrush(QtGui.QColor(col)))
                self.tree.addTopLevelItem(w)
            self.tree.blockSignals(False)
            n = len(self.items)
            if n:
                self.target.setText(u"%d asset(s) sélectionné(s)" % n)
            else:
                self.target.setText(u"Sélectionne un asset ou un groupe dans la scène")
            for cb in getattr(self, "keep", {}).values():   # un seul fichier : chacun garde sa rotation
                cb.setEnabled(not self.single_mode)
            if self.single_mode:
                for cb in self.keep.values():
                    cb.setToolTip(u"Un seul fichier : chaque asset garde sa rotation (sinon la disposition "
                                  u"changerait). Décoche « Tout dans un seul fichier » pour choisir.")
                self.target.setText(u"%d assets sélectionnés -> un seul fichier" % len(roots))
                self.go.setText(u"EXTRAIRE EN UN SEUL FICHIER")
            else:
                self.go.setText(u"EXTRAIRE %d ASSETS PROPRES" % n if n > 1 else u"EXTRAIRE L'ASSET PROPRE")
            self.go.setEnabled(bool(n))

        def _double(self, w, col=0):
            if col == 1:
                self.tree.editItem(w, 1)          # renommer le fichier (colonnes : asset, fichier, rotation, état)
            else:
                self._select_one(w, col)

        def _renamed(self, w, col):
            if col != 1:
                return
            i = self.tree.indexOfTopLevelItem(w)
            if not 0 <= i < len(self.items):
                return
            base = file_base(w.text(1))
            node = SINGLE_KEY if self.items[i].get("nodes") else self.items[i]["node"]
            if base:
                self.custom[node] = base
            else:
                self.custom.pop(node, None)       # champ vidé : retour au nom de l'asset
            QtCore.QTimer.singleShot(0, self._plan)

        def _select_one(self, w, _col=0):
            i = self.tree.indexOfTopLevelItem(w)
            if 0 <= i < len(self.items):
                nodes = [n for n in (self.items[i].get("nodes") or [self.items[i]["node"]]) if cmds.objExists(n)]
                if nodes:
                    cmds.select(nodes, replace=True)

        def _pick(self):
            d = QtWidgets.QFileDialog.getExistingDirectory(self, u"Dossier d'export", self.folder.text())
            if d:
                self.folder.setText(d)
                self._plan()

        def _open(self):
            d = self.folder.text().strip()
            if not d or not os.path.isdir(d):
                self.status(u"Choisis d'abord un dossier qui existe.", "warn")
                return
            from jerem_toolbox.tools.pipeline import workflow
            workflow.open_path(d)

        def _run(self):
            d = self.folder.text().strip()
            if not d:
                self._pick()
                d = self.folder.text().strip()
                if not d:
                    self.status(u"Aucun dossier choisi : rien n'est exporté.", "warn")
                    return
            roots = [n for it in self.items for n in (it.get("nodes") or [it["node"]])]
            if not roots:
                self.status(u"Rien à exporter : sélectionne un asset ou un groupe.", "warn")
                return
            remember_clean_dir(d)
            self._busy = True
            try:
                res = extract_batch(roots, d, self._opts(),
                                    on_step=lambda i, n, name: self.loading(i, n, name), names=self.custom)
            except Exception as e:  # dossier interdit, disque plein... : jamais d'erreur Python à l'artiste
                import traceback
                traceback.print_exc()
                self.loading(1, 1)
                self.status(u"Arrêté : %s (détail : Script Editor)." % e, "error")
                return
            finally:
                self._busy = False
            self.loading(1, 1)
            txt, lvl = status_line(res)
            self.status(txt, lvl)
            self._plan()

    return AssetPropre.launch()
