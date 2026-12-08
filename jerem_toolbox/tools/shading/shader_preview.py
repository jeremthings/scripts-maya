# -*- coding: utf-8 -*-
# -----------------------------------------------------------------------------
# Jerem Toolbox | Shader Split Preview
# Categorie : shading    Lancement : launch()   (ou via la fenetre Toolbox)
# Origine   : bms_random_sg_colors v1.0 (hello2.txt)
# Integration : auto-lancement retire, chemins/prefixes studio neutralises,
#               logique d'origine conservee. Doc : docs/TOOLS.md#shader-preview
# -----------------------------------------------------------------------------
"""
bms_random_sg_colors - v1.0
Colore chaque shadingEngine de l'asset selectionne avec une couleur aleatoire
pour visualiser le decoupage des parties.

Principe : on ne touche NI aux noms de materiaux, NI aux assignations (y compris
par face). On branche temporairement un lambert de preview sur l'attribut
surfaceShader du shadingEngine existant, et on memorise la connexion d'origine
sur le node de preview. Le bouton "Restaurer" remet tout en place et supprime
les previews.

Maya 2022 / Python 2 et 3. A coller directement dans le Script Editor.
"""

import random
import colorsys

import maya.cmds as cmds

from jerem_toolbox.core.maya_utils import undoable  # un clic = un Ctrl+Z


# =========================================================================
# OPTIONS
# =========================================================================

TARGET = "SELECTION"        # "SELECTION" ou "ALL"
SHOW_UI = True              # fenetre avec une ligne par shadingEngine

COLOR_MODE = "GOLDEN"       # "GOLDEN" = teintes bien separees, "RANDOM" = pur hasard
SEED = None                 # None = nouveau tirage a chaque lancement, sinon un entier
SATURATION = 0.72           # saturation des couleurs de preview
VALUE = 0.92                # luminosite des couleurs de preview
LINEARIZE = True            # compense le gamma du viewport (couleurs plus justes)

PREVIEW_SUFFIX = "_RNDVIEW"  # suffixe des lambert de preview
PREVIEW_TYPE = "lambert"    # "lambert" (rapide) ou "surfaceShader" (aplat pur)
SKIP_DEFAULT_SG = True      # ignore initialShadingGroup
SET_VIEWPORT_SHADED = True  # bascule les vues en shaded sans textures

ATTR_ORIG_NODE = "bmsOrigShader"  # message vers le materiau d'origine
ATTR_ORIG_PLUG = "bmsOrigPlug"    # nom du plug d'origine (ex: outColor)

VERBOSE = True

WINDOW = "bmsRandomSgColorsWin"


# =========================================================================
# OUTILS
# =========================================================================

def log(msg):
    if VERBOSE:
        print("[rndcolor] " + msg)


def short(name):
    return name.split("|")[-1].split(":")[-1]


def is_surface_shader(node):
    if not cmds.objExists(node):
        return False
    classif = cmds.getClassification(cmds.nodeType(node)) or []
    for c in classif:
        if "shader/surface" in c.lower():
            return True
    return False


def materials_of_sg(sg):
    return cmds.listConnections(sg + ".surfaceShader",
                                source=True, destination=False) or []


def source_plug_of_sg(sg):
    """Retourne (node, plug) branche sur sg.surfaceShader, sinon (None, None)."""
    conn = cmds.listConnections(sg + ".surfaceShader", source=True,
                                destination=False, plugs=True) or []
    if not conn:
        return None, None
    node, plug = conn[0].split(".", 1)
    return node, plug


def sgs_of_node(node):
    out = []
    ntype = cmds.nodeType(node)
    if ntype == "shadingEngine":
        return [node]
    if is_surface_shader(node):
        return cmds.listConnections(node, type="shadingEngine") or []
    shapes = []
    if ntype in ("mesh", "nurbsSurface"):
        shapes.append(node)
    shapes += cmds.listRelatives(node, allDescendents=True,
                                 type="mesh", fullPath=True) or []
    shapes += cmds.listRelatives(node, allDescendents=True,
                                 type="nurbsSurface", fullPath=True) or []
    for s in shapes:
        for sg in cmds.listConnections(s, type="shadingEngine") or []:
            if sg not in out:
                out.append(sg)
    return out


def collect_sgs():
    """Liste dedoublonnee de shadingEngine a colorer."""
    if TARGET == "ALL":
        sgs = cmds.ls(type="shadingEngine") or []
    else:
        sel = cmds.ls(selection=True, long=True) or []
        if not sel:
            print("Rien de selectionne. Selectionne ton asset (ou passe "
                  "TARGET = \"ALL\").")
            return []
        sgs = []
        for n in sel:
            for sg in sgs_of_node(n):
                if sg not in sgs:
                    sgs.append(sg)

    out = []
    for sg in sgs:
        if SKIP_DEFAULT_SG and sg == "initialShadingGroup":
            continue
        out.append(sg)
    return out


# =========================================================================
# COULEURS
# =========================================================================

def make_palette(count, offset=None):
    """Retourne une liste de (r, g, b) en 0-1."""
    rng = random.Random(SEED) if SEED is not None else random.Random()
    if offset is None:
        offset = rng.random()
    cols = []
    for i in range(count):
        if COLOR_MODE == "GOLDEN":
            hue = (offset + i * 0.6180339887498949) % 1.0
            sat = SATURATION
            val = VALUE
        else:
            hue = rng.random()
            sat = max(0.0, min(1.0, SATURATION + rng.uniform(-0.15, 0.15)))
            val = max(0.0, min(1.0, VALUE + rng.uniform(-0.15, 0.10)))
        cols.append(colorsys.hsv_to_rgb(hue, sat, val))
    return cols


def to_scene(rgb):
    """Couleur d'affichage -> couleur a poser sur le shader."""
    if not LINEARIZE:
        return rgb
    return tuple([pow(max(0.0, c), 2.2) for c in rgb])


def to_ui(rgb):
    """Couleur posee sur le shader -> couleur du swatch dans l'UI."""
    if not LINEARIZE:
        return rgb
    return tuple([pow(max(0.0, c), 1.0 / 2.2) for c in rgb])


def hexa(rgb):
    return "#%02X%02X%02X" % tuple([int(round(255.0 * max(0.0, min(1.0, c))))
                                    for c in rgb])


# =========================================================================
# PREVIEW : POSE ET RETRAIT
# =========================================================================

def is_preview(node):
    return bool(node) and cmds.objExists(node + "." + ATTR_ORIG_NODE)


def preview_of_sg(sg):
    for m in materials_of_sg(sg):
        if is_preview(m):
            return m
    return None


def preview_name(sg, mat):
    base = short(mat) if mat else short(sg)
    return base + PREVIEW_SUFFIX


def make_preview_node(name):
    """Cree (ou reutilise) le lambert de preview, sans jamais suffixer en 1."""
    if cmds.objExists(name) and is_preview(name):
        return name
    if cmds.objExists(name):
        name = name + "_2"
    node = cmds.shadingNode(PREVIEW_TYPE, asShader=True, name=name)
    if node != name:
        try:
            node = cmds.rename(node, name)
        except Exception:
            pass
    cmds.addAttr(node, longName=ATTR_ORIG_NODE, attributeType="message")
    cmds.addAttr(node, longName=ATTR_ORIG_PLUG, dataType="string")
    if PREVIEW_TYPE == "lambert":
        for attr, val in (("diffuse", 1.0), ("ambientColor", 0.0)):
            try:
                if attr == "ambientColor":
                    cmds.setAttr(node + ".ambientColor", 0, 0, 0,
                                 type="double3")
                else:
                    cmds.setAttr(node + "." + attr, val)
            except Exception:
                pass
    return node


@undoable
def set_preview_color(node, rgb):
    """Pose la couleur sur l'attribut adapte au type de preview."""
    scene = to_scene(rgb)
    for attr in ("color", "outColor"):
        plug = node + "." + attr
        if not cmds.objExists(plug):
            continue
        try:
            cmds.setAttr(plug, scene[0], scene[1], scene[2], type="double3")
            return attr
        except Exception:
            continue
    print("Impossible de poser la couleur sur %s." % node)
    return None


def apply_to_sg(sg, rgb):
    """Branche un preview colore sur le SG. Retourne (preview, materiau)."""
    node, plug = source_plug_of_sg(sg)

    if node and is_preview(node):
        set_preview_color(node, rgb)
        orig = cmds.listConnections(node + "." + ATTR_ORIG_NODE,
                                    source=True, destination=False) or []
        return node, (orig[0] if orig else None)

    prev = make_preview_node(preview_name(sg, node))
    if node:
        try:
            cmds.connectAttr(node + ".message",
                             prev + "." + ATTR_ORIG_NODE, force=True)
        except Exception:
            pass
        cmds.setAttr(prev + "." + ATTR_ORIG_PLUG, plug or "outColor",
                     type="string")
    else:
        cmds.setAttr(prev + "." + ATTR_ORIG_PLUG, "", type="string")

    set_preview_color(prev, rgb)
    cmds.connectAttr(prev + ".outColor", sg + ".surfaceShader", force=True)
    return prev, node


def restore_sg(sg):
    """Rebranche le materiau d'origine et supprime le preview."""
    prev = preview_of_sg(sg)
    if not prev:
        return False
    orig = cmds.listConnections(prev + "." + ATTR_ORIG_NODE,
                                source=True, destination=False) or []
    plug = ""
    try:
        plug = cmds.getAttr(prev + "." + ATTR_ORIG_PLUG) or ""
    except Exception:
        plug = ""
    if orig:
        if not plug or not cmds.objExists(orig[0] + "." + plug):
            plug = "outColor"
        try:
            cmds.connectAttr(orig[0] + "." + plug, sg + ".surfaceShader",
                             force=True)
        except Exception as exc:
            print("Echec du rebranchement sur %s : %s" % (sg, exc))
            return False
    else:
        try:
            cmds.disconnectAttr(prev + ".outColor", sg + ".surfaceShader")
        except Exception:
            pass
    if cmds.objExists(prev):
        cmds.delete(prev)
    return True


def all_previews():
    out = []
    for node in cmds.ls(materials=True) or []:
        if is_preview(node):
            out.append(node)
    return out


@undoable
def restore_all():
    done = 0
    for prev in all_previews():
        sgs = cmds.listConnections(prev, type="shadingEngine") or []
        if not sgs:
            cmds.delete(prev)
            done += 1
            continue
        for sg in sgs:
            if restore_sg(sg):
                done += 1
    print("Restauration : %d shadingEngine remis d'origine." % done)
    return done


# =========================================================================
# VIEWPORT
# =========================================================================

def set_viewport_shaded():
    if not SET_VIEWPORT_SHADED:
        return
    for panel in cmds.getPanel(type="modelPanel") or []:
        try:
            cmds.modelEditor(panel, edit=True,
                             displayAppearance="smoothShaded",
                             displayTextures=False)
        except Exception:
            pass


# =========================================================================
# ACTION PRINCIPALE
# =========================================================================

@undoable
def colorize(sgs=None, offset=None):
    """Pose des couleurs aleatoires. Retourne la liste des records."""
    if sgs is None:
        sgs = collect_sgs()
    if not sgs:
        return []

    palette = make_palette(len(sgs), offset=offset)
    records = []
    for sg, rgb in zip(sgs, palette):
        prev, mat = apply_to_sg(sg, rgb)
        records.append({"sg": sg, "material": mat, "preview": prev,
                        "color": rgb})
        log("%-28s %-28s %s" % (short(sg), short(mat) if mat else "(aucun)",
                                hexa(rgb)))

    set_viewport_shaded()
    print("%d shadingEngine colore(s). Les materiaux et les assignations "
          "sont intacts." % len(records))
    return records


def report(records):
    print("-" * 74)
    print("%-28s %-28s %s" % ("SHADING GROUP", "MATERIAU D'ORIGINE",
                              "COULEUR"))
    print("-" * 74)
    for rec in records:
        print("%-28s %-28s %s" % (
            short(rec["sg"]),
            short(rec["material"]) if rec["material"] else "(aucun)",
            hexa(rec["color"])))
    print("-" * 74)
    print("%d shadingEngine." % len(records))
    print("Rappel : ne lance pas Optimize Scene Size / Remove unused nodes "
          "tant que les previews sont en place.")


# =========================================================================
# INTERFACE
# =========================================================================

STATE = {"records": [], "rows": {}}


def refresh_row(rec):
    row = STATE["rows"].get(rec["sg"])
    if not row or not cmds.button(row["swatch"], exists=True):
        return
    ui = to_ui(to_scene(rec["color"]))
    cmds.button(row["swatch"], edit=True, backgroundColor=ui,
                label=hexa(rec["color"]))


def on_row_shuffle(sg):
    for rec in STATE["records"]:
        if rec["sg"] == sg:
            rgb = make_palette(1)[0]
            rec["color"] = rgb
            set_preview_color(rec["preview"], rgb)
            refresh_row(rec)
            return


def on_shuffle(*args):
    sgs = [r["sg"] for r in STATE["records"]]
    STATE["records"] = colorize(sgs=sgs, offset=random.random())
    for rec in STATE["records"]:
        refresh_row(rec)


def on_restore(*args):
    restore_all()
    STATE["records"] = []
    if cmds.window(WINDOW, exists=True):
        cmds.deleteUI(WINDOW)


def on_report(*args):
    report(STATE["records"])


def on_rescan(*args):
    STATE["records"] = colorize()
    build_ui()


def build_ui():
    if not SHOW_UI:
        return
    if cmds.window(WINDOW, exists=True):
        cmds.deleteUI(WINDOW)

    win = cmds.window(WINDOW, title="Couleurs aleatoires par shading group",
                      widthHeight=(460, 520), sizeable=True)
    form = cmds.formLayout(parent=win)
    top = cmds.columnLayout(parent=form, adjustableColumn=True, rowSpacing=2)
    cmds.text(label=" %d shading group(s). Clique un swatch pour retirer "
                    "cette couleur seule." % len(STATE["records"]),
              align="left", height=22)
    cmds.setParent("..")

    scroll = cmds.scrollLayout(parent=form, childResizable=True)
    col = cmds.columnLayout(parent=scroll, adjustableColumn=True,
                            rowSpacing=1)
    STATE["rows"] = {}
    for rec in STATE["records"]:
        row = cmds.rowLayout(parent=col, numberOfColumns=2,
                             columnWidth2=(96, 340),
                             columnAttach=[(1, "both", 2), (2, "both", 4)])
        sg = rec["sg"]
        swatch = cmds.button(
            parent=row, label=hexa(rec["color"]), height=22,
            command=lambda x=None, s=sg: on_row_shuffle(s))
        label = "%s   [%s]" % (short(rec["material"]) if rec["material"]
                               else "(aucun materiau)", short(sg))
        cmds.text(parent=row, label=label, align="left", height=22)
        cmds.setParent("..")
        STATE["rows"][sg] = {"swatch": swatch}
        refresh_row(rec)
    cmds.setParent("..")
    cmds.setParent("..")

    btns = cmds.columnLayout(parent=form, adjustableColumn=True, rowSpacing=3)
    r1 = cmds.rowLayout(parent=btns, numberOfColumns=2,
                        columnWidth2=(228, 228),
                        columnAttach=[(1, "both", 2), (2, "both", 2)],
                        adjustableColumn=2)
    cmds.button(parent=r1, label="Nouveau tirage", height=30,
                backgroundColor=(0.30, 0.52, 0.72), command=on_shuffle)
    cmds.button(parent=r1, label="Rescanner la selection", height=30,
                backgroundColor=(0.34, 0.40, 0.46), command=on_rescan)
    cmds.setParent("..")
    r2 = cmds.rowLayout(parent=btns, numberOfColumns=3,
                        columnWidth3=(152, 152, 152),
                        columnAttach=[(1, "both", 2), (2, "both", 2),
                                      (3, "both", 2)],
                        adjustableColumn=3)
    cmds.button(parent=r2, label="Rapport", height=28,
                backgroundColor=(0.38, 0.38, 0.42), command=on_report)
    cmds.button(parent=r2, label="Restaurer", height=28,
                backgroundColor=(0.72, 0.46, 0.22), command=on_restore)
    cmds.button(parent=r2, label="Fermer", height=28,
                backgroundColor=(0.30, 0.30, 0.34),
                command=lambda x=None: cmds.deleteUI(WINDOW))
    cmds.setParent("..")
    cmds.setParent("..")

    cmds.formLayout(
        form, edit=True,
        attachForm=[(top, "top", 4), (top, "left", 4), (top, "right", 4),
                    (scroll, "left", 4), (scroll, "right", 4),
                    (btns, "left", 4), (btns, "right", 4),
                    (btns, "bottom", 6)],
        attachControl=[(scroll, "top", 4, top),
                       (scroll, "bottom", 6, btns)])
    cmds.showWindow(win)


# =========================================================================
# MAIN
# =========================================================================

def main():
    records = colorize()
    if not records:
        return
    STATE["records"] = records
    build_ui()


def launch_cmds():
    """Ancienne fenêtre Maya (avant v0.16)."""
    return main()


def launch():
    """Point d'entree Toolbox : fenêtre Qt au gabarit (v0.16). Colore la sélection dès l'ouverture,
    comme avant ; NOUVEAU TIRAGE, un swatch = une nouvelle couleur pour ce shader seul."""
    from jerem_toolbox.core.qt import QtCore, QtWidgets
    from jerem_toolbox.ui.widgets import ToolDialog, big_button, button, clear_layout, label, row

    class ShaderPreview(ToolDialog):
        TOOL_ID = "shader_preview"
        DEFAULT_SIZE = (500, 560)

        def build(self, lay):
            self.head = label(u"", "h2")
            lay.addWidget(self.head)
            lay.addWidget(big_button(u"NOUVEAU TIRAGE", self._shuffle,
                                     tip=u"De nouvelles couleurs pour tous les shaders listés."))
            scroll = QtWidgets.QScrollArea()
            scroll.setWidgetResizable(True)
            host = QtWidgets.QWidget()
            self.rows = QtWidgets.QVBoxLayout(host)
            self.rows.setSpacing(3)
            self.rows.setContentsMargins(0, 0, 0, 0)
            scroll.setWidget(host)
            lay.addWidget(scroll, 1)
            lay.addLayout(row(button(u"Rescanner la sélection", self._rescan, kind="flat",
                                     tip=u"Colore les shaders de la sélection actuelle."), None,
                              button(u"Restaurer les vrais shaders", self._restore, kind="flat",
                                     tip=u"Retire toutes les couleurs de preview : chaque shading group "
                                         u"retrouve son matériau d'origine.")))
            self.add_more(u"Rapport dans le Script Editor", lambda: report(STATE["records"]))
            STATE["records"] = colorize()
            self._fill()

        def _fill(self):
            clear_layout(self.rows)
            recs = STATE["records"]
            if recs:
                self.head.setText(u"%d shader(s) en couleur de preview. Clique une couleur pour la changer "
                                  u"seule." % len(recs))
            else:
                self.head.setText(u"Rien à colorer : sélectionne ton asset puis Rescanner.")
            for rec in recs:
                sw = QtWidgets.QPushButton(hexa(rec["color"]))
                sw.setFixedSize(92, 24)
                sw.setCursor(QtCore.Qt.PointingHandCursor)
                self._paint(sw, rec["color"])
                sw.clicked.connect(lambda *_a, sg=rec["sg"], b=sw: self._one(sg, b))
                name = u"%s   [%s]" % (short(rec["material"]) if rec["material"] else u"(aucun matériau)",
                                       short(rec["sg"]))
                self.rows.addLayout(row(sw, label(name, None, False), None))
            self.rows.addStretch(1)

        @staticmethod
        def _paint(btn, rgb):
            ui = to_ui(to_scene(rgb))
            lum = 0.2126 * ui[0] + 0.7152 * ui[1] + 0.0722 * ui[2]
            btn.setText(hexa(rgb))
            btn.setStyleSheet("QPushButton{background:rgb(%d,%d,%d);color:%s;border:1px solid #555;"
                              "border-radius:4px;font-family:monospace;}" % (
                                  int(ui[0] * 255), int(ui[1] * 255), int(ui[2] * 255),
                                  "#111" if lum > 0.55 else "#F2F2F2"))

        def _one(self, sg, btn):
            on_row_shuffle(sg)
            for rec in STATE["records"]:
                if rec["sg"] == sg:
                    self._paint(btn, rec["color"])

        def _shuffle(self):
            if not STATE["records"]:
                self._rescan()
                return
            on_shuffle()
            self._fill()
            self.status(u"Nouveau tirage.", "ok")

        def _rescan(self):
            STATE["records"] = colorize()
            self._fill()
            self.status(u"%d shader(s) colorés." % len(STATE["records"]),
                        "ok" if STATE["records"] else "warn")

        def _restore(self):
            restore_all()
            STATE["records"] = []
            self._fill()
            self.status(u"Vrais shaders restaurés.", "ok")

    return ShaderPreview.launch()
