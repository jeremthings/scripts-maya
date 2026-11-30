# -*- coding: utf-8 -*-
# -----------------------------------------------------------------------------
# Jerem Toolbox | Group per Asset
# Categorie : setdress    Lancement : show()   (ou via la fenetre Toolbox)
# Origine   : maya_group_assets 1.0 (hello2.txt)
# Integration : auto-lancement retire, chemins/prefixes studio neutralises,
#               logique d'origine conservee. Doc : docs/TOOLS.md#group-per-asset
# -----------------------------------------------------------------------------
"""
maya_group_assets 1.0
=====================

Cree un groupe par asset et range tout sous une racine unique.

Pour chaque mesh trouve dans la scene :

    Cooling_tower_01            (transform du mesh)
    Cooling_tower_01_grp        (groupe cree, meme nom + suffixe)

Puis tous les groupes sont parentes sous une racine dont le nom est
demande au lancement (champ de texte, memorise dans un optionVar) :

    KB3D_grp
      |- Cooling_tower_01_grp
      |    |- Cooling_tower_01
      |- Cooling_tower_02_chrome_grp
      |    |- Cooling_tower_02_chrome
      |- Steel_refinery_03_rusty_grp
           |- Steel_refinery_03_rusty

Regles de securite
------------------
- Aucun nom auto-incremente : jamais de "_grp1". Si le groupe existe
  deja, il est reutilise. Si le nom est pris par autre chose qu'un
  groupe vide/transform, l'asset est marque "conflit" et ignore.
- Relance non destructive : un asset deja range est marque "deja fait"
  et n'est pas touche.
- Les transforms sont groupes en place, le pivot du groupe est aligne
  sur celui du mesh, donc aucun deplacement dans la scene.
- Les shading groups et les assignations par face ne sont jamais
  touches : on ne fait que du DAG.

Maya 2022, maya.cmds, Python 2 et 3.
"""

import os

import maya.cmds as cmds


# ============================================================
# OPTIONS
# ============================================================

# Travailler seulement sur la selection courante
SELECTION_ONLY = False

# Suffixe des groupes d'asset
GROUP_SUFFIX = "_grp"

# Nom propose pour la racine si aucun n'a ete memorise
ROOT_GROUP_DEFAULT = "KB3D_grp"

# Suffixe force sur la racine (mis "" pour laisser le nom brut)
ROOT_GROUP_SUFFIX = "_grp"

# optionVar qui retient le nom de racine entre deux sessions
OPTION_VAR_ROOT = "kb3dAssetGroupRoot"

# "transform" : le groupe prend le nom du transform du mesh
# "shape"     : le groupe prend le nom de la shape
NAME_FROM = "transform"

# "mesh" : un groupe par transform portant une shape mesh
# "top"  : un groupe par ancetre de premier niveau (hierarchies FBX)
ASSET_LEVEL = "mesh"

# Enlever le namespace du nom avant de fabriquer le nom de groupe
STRIP_NAMESPACE = True

# Tokens de fin retires du nom du mesh avant d'ajouter le suffixe
# exemple : ("_geo", "_mesh") donne Asset_A_geo -> Asset_A_grp
STRIP_NAME_TOKENS = ()

# Un mesh deja nomme avec le suffixe est ignore (pas de _grp_grp)
SKIP_IF_ALREADY_SUFFIXED = True

# Aligner le pivot du groupe : "object" (pivot du mesh),
# "bbox" (centre de la bounding box), "world" (origine)
PIVOT_MODE = "object"

# Reutiliser un groupe existant qui porte deja le bon nom
REUSE_EXISTING_GROUP = True

# Ignorer les noeuds references
SKIP_REFERENCED = True

# Noeuds jamais consideres comme des assets
SKIP_NAMES = ("persp", "top", "front", "side", "back", "bottom", "left")

# Selectionner la racine a la fin
SELECT_ROOT_AFTER = True

# Interface graphique. False = execution directe avec les options ci-dessus
SHOW_UI = True

# Nombre de lignes detaillees dans le rapport
MAX_REPORT = 60

VERBOSE = True

WINDOW_NAME = "mayaGroupAssetsWin"

# Couleurs des lignes de l'interface
STATE_COLOR = {
    "new": (0.30, 0.55, 0.35),
    "reuse": (0.28, 0.42, 0.58),
    "done": (0.34, 0.34, 0.34),
    "clash": (0.58, 0.28, 0.28),
    "skip": (0.58, 0.48, 0.24),
}

STATE_TAG = {
    "new": "NOUVEAU",
    "reuse": "GROUPE EXISTANT",
    "done": "DEJA FAIT",
    "clash": "CONFLIT DE NOM",
    "skip": "IGNORE",
}


# ============================================================
# OUTILS
# ============================================================

def log(msg):
    if VERBOSE:
        print(msg)


def title(msg):
    print("")
    print("=" * 60)
    print(msg)
    print("=" * 60)


def short_name(node):
    """Nom court, sans chemin complet."""
    return node.split("|")[-1]


def base_name(node):
    """Nom court, sans chemin et sans namespace si demande."""
    name = short_name(node)
    if STRIP_NAMESPACE and ":" in name:
        name = name.split(":")[-1]
    return name


def exists(node):
    return bool(cmds.objExists(node))


def node_type(node):
    try:
        return cmds.nodeType(node)
    except Exception:
        return ""


def is_referenced(node):
    if not SKIP_REFERENCED:
        return False
    try:
        return bool(cmds.referenceQuery(node, isNodeReferenced=True))
    except Exception:
        return False


def full_path(node):
    got = cmds.ls(node, long=True) or []
    return got[0] if got else node


def parent_of(node):
    got = cmds.listRelatives(node, parent=True, fullPath=True) or []
    return got[0] if got else ""


def top_ancestor(node):
    """Premier niveau sous le monde pour un chemin complet."""
    path = full_path(node)
    parts = [p for p in path.split("|") if p]
    if not parts:
        return path
    return "|" + parts[0]


def is_empty_transform(node):
    """Transform sans shape : candidat valable comme groupe."""
    if node_type(node) != "transform":
        return False
    shapes = cmds.listRelatives(node, shapes=True, fullPath=True) or []
    return not shapes


# ============================================================
# NOMS
# ============================================================

def strip_tokens(name):
    """Retire les tokens de fin listes dans STRIP_NAME_TOKENS."""
    out = name
    for tok in STRIP_NAME_TOKENS:
        if not tok:
            continue
        low = out.lower()
        if low.endswith(tok.lower()) and len(out) > len(tok):
            out = out[:-len(tok)]
            break
    return out.rstrip("_")


def group_name_for(node):
    """Nom de groupe attendu pour un asset."""
    name = base_name(node)
    if NAME_FROM == "shape":
        shapes = cmds.listRelatives(node, shapes=True, noIntermediate=True,
                                    fullPath=True) or []
        if shapes:
            name = base_name(shapes[0])
    name = strip_tokens(name)
    if name.lower().endswith(GROUP_SUFFIX.lower()):
        return name
    return name + GROUP_SUFFIX


def clean_root_name(raw):
    """Nettoie le nom saisi pour la racine."""
    name = (raw or "").strip()
    name = name.replace(" ", "_")
    keep = []
    for ch in name:
        if ch.isalnum() or ch in "_":
            keep.append(ch)
    name = "".join(keep)
    if not name:
        name = ROOT_GROUP_DEFAULT
    if name[0].isdigit():
        name = "g_" + name
    if ROOT_GROUP_SUFFIX:
        if not name.lower().endswith(ROOT_GROUP_SUFFIX.lower()):
            name = name + ROOT_GROUP_SUFFIX
    return name


# ============================================================
# COLLECTE
# ============================================================

def mesh_transforms():
    """Transforms portant une shape mesh visible."""
    if SELECTION_ONLY:
        sel = cmds.ls(selection=True, long=True) or []
        shapes = cmds.ls(sel, dagObjects=True, type="mesh",
                         noIntermediate=True, long=True) or []
    else:
        shapes = cmds.ls(type="mesh", noIntermediate=True, long=True) or []

    out = []
    seen = set()
    for shp in shapes:
        if is_referenced(shp):
            continue
        par = parent_of(shp)
        if not par:
            continue
        if base_name(par) in SKIP_NAMES:
            continue
        if par in seen:
            continue
        seen.add(par)
        out.append(par)
    return out


def collect_assets():
    """Liste des transforms a grouper, selon ASSET_LEVEL."""
    meshes = mesh_transforms()
    if ASSET_LEVEL != "top":
        return meshes

    out = []
    seen = set()
    for node in meshes:
        top = top_ancestor(node)
        if not exists(top):
            continue
        if top in seen:
            continue
        seen.add(top)
        out.append(top)
    return out


# ============================================================
# PLAN
# ============================================================

def state_of(node, gname, root_name, taken):
    """Etat de l'asset : new, reuse, done, clash ou skip."""
    name = base_name(node)

    if SKIP_IF_ALREADY_SUFFIXED and \
            name.lower().endswith(GROUP_SUFFIX.lower()):
        return ("skip", "nom deja suffixe")

    if gname == root_name:
        return ("skip", "nom identique a la racine")

    if gname in taken:
        return ("clash", "nom de groupe deja prevu pour un autre asset")

    par = parent_of(node)
    if par and base_name(par) == gname:
        return ("done", "deja dans son groupe")

    if exists(gname):
        if not REUSE_EXISTING_GROUP:
            return ("clash", "le groupe existe et la reutilisation est off")
        if is_empty_transform(gname):
            return ("reuse", "groupe existant reutilise")
        if node_type(gname) == "transform":
            return ("reuse", "transform existant reutilise")
        return ("clash", "nom pris par un " + (node_type(gname) or "noeud"))

    return ("new", "groupe a creer")


def build_plan(root_name):
    """Construit la liste des lignes du plan."""
    assets = collect_assets()
    plan = []
    taken = set()
    for node in assets:
        gname = group_name_for(node)
        state, why = state_of(node, gname, root_name, taken)
        if state in ("new", "reuse", "done"):
            taken.add(gname)
        plan.append({
            "node": node,
            "label": base_name(node),
            "group": gname,
            "state": state,
            "why": why,
            "on": state in ("new", "reuse"),
            "result": "",
        })
    if True:
        plan.sort(key=lambda it: it["label"].lower())
    return plan


# ============================================================
# CREATION
# ============================================================

def ensure_root(root_name):
    """Cree ou retrouve la racine. Retourne le chemin ou "" si conflit."""
    if exists(root_name):
        if node_type(root_name) != "transform":
            log("[racine] nom pris par un " + (node_type(root_name) or "?"))
            return ""
        return full_path(root_name)
    grp = cmds.group(empty=True, name=root_name)
    return full_path(grp)


def pivot_of(node):
    """Pivot monde a poser sur le groupe."""
    if PIVOT_MODE == "world":
        return (0.0, 0.0, 0.0)
    if PIVOT_MODE == "bbox":
        bb = cmds.exactWorldBoundingBox(node)
        return ((bb[0] + bb[3]) * 0.5,
                (bb[1] + bb[4]) * 0.5,
                (bb[2] + bb[5]) * 0.5)
    piv = cmds.xform(node, query=True, worldSpace=True, rotatePivot=True)
    return (piv[0], piv[1], piv[2])


def make_group(node, gname):
    """Cree le groupe autour du noeud, ou l'y parente s'il existe."""
    piv = pivot_of(node)

    if exists(gname):
        grp = full_path(gname)
        if parent_of(node) != grp:
            cmds.parent(node, grp)
    else:
        grp = cmds.group(node, name=gname)
        grp = full_path(grp)

    try:
        cmds.xform(grp, worldSpace=True, pivots=piv)
    except Exception:
        pass
    return grp


def park_under_root(grp, root):
    """Parente le groupe sous la racine si ce n'est pas deja le cas."""
    if parent_of(grp) == root:
        return full_path(grp)
    got = cmds.parent(grp, root)
    if got:
        return full_path(got[0])
    return full_path(grp)


def run_group(plan, root_name):
    """Execute le plan. Retourne (racine, nombre d'actions)."""
    todo = [it for it in plan if it["on"] and it["state"] in ("new", "reuse")]
    if not todo:
        log("rien a faire")
        return ("", 0)

    root = ensure_root(root_name)
    if not root:
        log("racine impossible a creer, arret")
        return ("", 0)

    done = 0
    for item in todo:
        node = item["node"]
        if not exists(node):
            item["result"] = "noeud disparu"
            continue
        try:
            grp = make_group(node, item["group"])
            grp = park_under_root(grp, root)
            item["result"] = "ok"
            item["node"] = full_path(
                (cmds.listRelatives(grp, children=True, fullPath=True)
                 or [node])[0])
            done += 1
            log("  " + item["label"] + " -> " + short_name(grp))
        except Exception as exc:
            item["result"] = "echec : " + str(exc)
            log("  echec sur " + item["label"] + " : " + str(exc))

    if SELECT_ROOT_AFTER and exists(root):
        cmds.select(root, replace=True)
    return (root, done)


# ============================================================
# RAPPORT
# ============================================================

def print_report(plan, root_name):
    title("RAPPORT GROUPES D'ASSETS")
    print("racine        : " + root_name)
    print("suffixe       : " + GROUP_SUFFIX)
    print("niveau        : " + ASSET_LEVEL)
    print("pivot         : " + PIVOT_MODE)
    print("assets trouves: " + str(len(plan)))

    counts = {}
    for item in plan:
        counts[item["state"]] = counts.get(item["state"], 0) + 1
    order = ("new", "reuse", "done", "skip", "clash")
    line = []
    for key in order:
        if counts.get(key):
            line.append(STATE_TAG[key].lower() + " " + str(counts[key]))
    print("etats         : " + (", ".join(line) if line else "aucun"))

    print("")
    shown = 0
    for item in plan:
        if shown >= MAX_REPORT:
            print("  ... " + str(len(plan) - shown) + " ligne(s) de plus")
            break
        mark = "x" if item["on"] else " "
        txt = "  [" + mark + "] " + item["label"] + " -> " + item["group"]
        txt += "   [" + STATE_TAG.get(item["state"], "?") + "]"
        if item["result"]:
            txt += "   " + item["result"]
        print(txt)
        shown += 1

    bad = [it for it in plan if it["state"] == "clash"]
    if bad:
        print("")
        print("a regler a la main :")
        for item in bad[:12]:
            print("  " + item["label"] + " : " + item["why"])
    print("")


# ============================================================
# MEMOIRE DU NOM DE RACINE
# ============================================================

def remembered_root():
    try:
        if cmds.optionVar(exists=OPTION_VAR_ROOT):
            got = cmds.optionVar(query=OPTION_VAR_ROOT)
            if got:
                return got
    except Exception:
        pass
    return ROOT_GROUP_DEFAULT


def remember_root(name):
    try:
        cmds.optionVar(stringValue=(OPTION_VAR_ROOT, name))
    except Exception:
        pass


def ask_root_name(default=""):
    """Boite de dialogue de saisie du nom de racine."""
    start = default or remembered_root()
    try:
        got = cmds.promptDialog(
            title="Racine des groupes",
            message="Nom du groupe qui contiendra tous les assets :",
            text=start,
            button=("Valider", "Annuler"),
            defaultButton="Valider",
            cancelButton="Annuler",
            dismissString="Annuler")
    except Exception:
        return ""
    if got != "Valider":
        return ""
    return clean_root_name(cmds.promptDialog(query=True, text=True))


# ============================================================
# INTERFACE
# ============================================================

def row_label(item):
    txt = item["label"] + "  ->  " + item["group"]
    txt += "   [" + STATE_TAG.get(item["state"], "?") + "]"
    return txt


def ui_read(plan, controls):
    for item, ctl in zip(plan, controls):
        if ctl and cmds.checkBox(ctl, exists=True):
            item["on"] = bool(cmds.checkBox(ctl, query=True, value=True))
    return plan


def ui_set(plan, controls, mode):
    for item, ctl in zip(plan, controls):
        if not (ctl and cmds.checkBox(ctl, exists=True)):
            continue
        if mode == "all":
            val = item["state"] in ("new", "reuse")
        elif mode == "none":
            val = False
        else:
            val = item["state"] == "new"
        cmds.checkBox(ctl, edit=True, value=val)
        item["on"] = val


def show_ui(plan, root_name):
    if cmds.window(WINDOW_NAME, exists=True):
        cmds.deleteUI(WINDOW_NAME)

    win = cmds.window(WINDOW_NAME, title="Groupes d'assets 1.0",
                      widthHeight=(560, 620), sizeable=True)
    form = cmds.formLayout(parent=win)

    head = cmds.columnLayout(parent=form, adjustableColumn=True,
                             rowSpacing=4)
    cmds.text(label="Un groupe " + GROUP_SUFFIX + " par asset, tout sous "
                    "une racine unique.", align="left")
    field = cmds.textFieldGrp(label="Racine :", text=root_name,
                              columnWidth2=(60, 440), adjustableColumn=2)
    cmds.setParent("..")

    btn_top = cmds.rowLayout(parent=form, numberOfColumns=3,
                             columnWidth3=(180, 180, 180))
    b_all = cmds.button(label="Tout cocher")
    b_new = cmds.button(label="Nouveaux seulement")
    b_none = cmds.button(label="Tout decocher")
    cmds.setParent("..")

    scroll = cmds.scrollLayout(parent=form, childResizable=True)
    col = cmds.columnLayout(parent=scroll, adjustableColumn=True,
                            rowSpacing=2)

    controls = []
    for item in plan:
        row = cmds.rowLayout(parent=col, numberOfColumns=1,
                             adjustableColumn=1,
                             backgroundColor=STATE_COLOR.get(
                                 item["state"], (0.3, 0.3, 0.3)))
        ctl = cmds.checkBox(label=row_label(item),
                            value=item["on"],
                            enable=item["state"] in ("new", "reuse"),
                            annotation=item["why"])
        controls.append(ctl)
        cmds.setParent("..")
        del row

    cmds.setParent("..")
    cmds.setParent("..")

    btn_bot = cmds.rowLayout(parent=form, numberOfColumns=3,
                             columnWidth3=(280, 130, 130))
    b_go = cmds.button(label="Creer les groupes",
                       backgroundColor=(0.30, 0.55, 0.35))
    b_rep = cmds.button(label="Rapport")
    b_close = cmds.button(label="Fermer")
    cmds.setParent("..")

    cmds.formLayout(
        form, edit=True,
        attachForm=[(head, "top", 8), (head, "left", 8), (head, "right", 8),
                    (btn_top, "left", 8), (btn_top, "right", 8),
                    (scroll, "left", 8), (scroll, "right", 8),
                    (btn_bot, "left", 8), (btn_bot, "right", 8),
                    (btn_bot, "bottom", 8)],
        attachControl=[(btn_top, "top", 6, head),
                       (scroll, "top", 6, btn_top),
                       (scroll, "bottom", 6, btn_bot)])

    cmds.button(b_all, edit=True,
                command=lambda *a: ui_set(plan, controls, "all"))
    cmds.button(b_new, edit=True,
                command=lambda *a: ui_set(plan, controls, "new"))
    cmds.button(b_none, edit=True,
                command=lambda *a: ui_set(plan, controls, "none"))
    cmds.button(b_go, edit=True,
                command=lambda *a: ui_go(plan, controls, field))
    cmds.button(b_rep, edit=True,
                command=lambda *a: print_report(
                    ui_read(plan, controls),
                    clean_root_name(cmds.textFieldGrp(field, query=True,
                                                      text=True))))
    cmds.button(b_close, edit=True, command=lambda *a: ui_close())

    cmds.showWindow(win)
    return win


def ui_go(plan, controls, field):
    root_name = clean_root_name(
        cmds.textFieldGrp(field, query=True, text=True))
    cmds.textFieldGrp(field, edit=True, text=root_name)
    remember_root(root_name)
    ui_read(plan, controls)
    title("CREATION DES GROUPES")
    root, done = run_group(plan, root_name)
    print_report(plan, root_name)
    print("groupes traites : " + str(done))
    ui_close()
    relaunch(root_name)


def ui_close():
    if cmds.window(WINDOW_NAME, exists=True):
        cmds.deleteUI(WINDOW_NAME)


def relaunch(root_name):
    """Reconstruit le plan apres un passage, pour verifier le resultat."""
    plan = build_plan(root_name)
    if not plan:
        log("plus aucun asset a traiter")
        return
    if SHOW_UI:
        show_ui(plan, root_name)


# ============================================================
# ENTREE
# ============================================================

def main():
    title("MAYA GROUP ASSETS  1.0")

    root_name = remembered_root()
    if not SHOW_UI:
        root_name = clean_root_name(ask_root_name(root_name))
        if not root_name:
            log("annule")
            return
        remember_root(root_name)

    plan = build_plan(clean_root_name(root_name))
    log("assets trouves : " + str(len(plan)))
    if not plan:
        log("aucun mesh a grouper, verifier SELECTION_ONLY et la scene")
        return

    if SHOW_UI:
        show_ui(plan, clean_root_name(root_name))
        return

    root, done = run_group(plan, clean_root_name(root_name))
    print_report(plan, clean_root_name(root_name))
    print("groupes traites : " + str(done))


def show():
    """Point d'entree Toolbox."""
    return main()
