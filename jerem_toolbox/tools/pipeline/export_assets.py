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
OPTIMIZE_BEFORE = True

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
                 skip_existing=False, optimize=True):
    """Boucle d'export commune a l'interface et au mode sans fenetre."""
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
            self.show_empty = self.add_option(u"Afficher les assets vides", SHOW_EMPTY_ASSETS)
            self.show_empty.toggled.connect(lambda *_: self._apply_filter())
            self.add_more(u"Sélectionner les cochés dans la scène", self._select_checked, separator=True)
            self.add_more(u"Rapport CSV (inventaire) dans la destination", self._report)
            self.add_more(u"Rafraîchir", self._refresh)
            self.items = []
            from jerem_toolbox.core import prefs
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
                                               skip_existing=self.skip.isChecked(), optimize=OPTIMIZE_BEFORE)
            self._refresh()
            self.status(u"%d exporté(s), %d ignoré(s), %d échec(s). Détail : Script Editor." % (
                ok, skipped, failed), "error" if failed else "ok")

    return ExportAssets.launch()
