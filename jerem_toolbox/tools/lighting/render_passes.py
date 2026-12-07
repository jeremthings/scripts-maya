# -*- coding: utf-8 -*-
"""
Render Passes (🧪 expérimental, v0.19) : les render layers de Maya vus comme un TABLEAU.

Idée (adaptée des passes de rendu à la Karma) : on ne fabrique plus des collections à la main dans
Render Setup. On décrit les passes dans un seul tableau :

             | BEAUTY | CHARS | BG    | FX
    CHAR_grp |   ●    |   ●   |   ◌   |  ◐
    SET_grp  |   ●    |   ◐   |   ●   |  ◐
    LIGHTS   |   ●    |   ●   |   ●   |  ●

    ● Visible   ◐ Matte (trou noir, aiMatte)   ◌ Ombres seules (invisible caméra)   · Absent

Un clic sur une case change son état. Les alertes disent tout de suite ce qui cloche (un élément
rendu nulle part, une pass sans lumière, deux passes identiques). [APPLIQUER] fabrique les render
layers Maya (un layer par pass, préfixe rp_) ; réappliquer remplace ceux qu'on avait créés, et ne
touche jamais aux autres layers.

Le tableau est enregistré DANS la scène (noeud JTB_renderPasses) : il voyage avec le fichier.
Statut 🧪 : rien n'a encore tourné dans Maya (API renderSetup de Maya 2022).
"""
from __future__ import print_function

import json
import re

TOOL = "Render Passes"
NODE = "JTB_renderPasses"
ATTR = "jtbPasses"
PREFIX = "rp_"

STATES = ["on", "matte", "shadow", "off"]
STATE_INFO = {
    "on": (u"●", u"Visible", "#6CC17A", u"Rendu normalement."),
    "matte": (u"◐", u"Matte", "#C3A6FF", u"Trou noir (aiMatte) : cache ce qui est derrière, alpha à 0."),
    "shadow": (u"◌", u"Ombres seules", "#61AFEF",
               u"Invisible pour la caméra, mais projette ombres et reflets (primaryVisibility 0)."),
    "off": (u"·", u"Absent", "#7A7A7A", u"Pas dans la pass."),
}
LIGHT_STATES = ["on", "off"]               # une lumière est allumée ou pas : ni matte ni « ombres seules »
OVERRIDES = {"matte": ("aiMatte", 1), "shadow": ("primaryVisibility", 0)}

PALETTE = ["#61AFEF", "#E5C07B", "#C3A6FF", "#6CC17A", "#EB8A92", "#4FC1A6", "#D19A66", "#56B6C2"]

PRESETS = [
    ("beauty", u"Beauty : tout visible"),
    ("chars", u"Personnages : la sélection visible, le reste en matte"),
    ("bg", u"Décor : la sélection en ombres seules, le reste visible"),
    ("empty", u"Vide : tout absent (on coche ensuite)"),
]


# =========================================================================== modèle (pur, testé)
def new_model():
    return {"version": 1, "items": [], "passes": [], "applied": []}


def safe_name(name):
    """Nom de layer Maya valide : lettres, chiffres, _ ; jamais vide ni commençant par un chiffre."""
    n = re.sub(r"[^A-Za-z0-9_]+", "_", (name or u"").strip()).strip("_") or "pass"
    return ("p_" + n) if n[0].isdigit() else n


def layer_name(p):
    return PREFIX + safe_name(p["name"])


def is_light(item):
    return item.get("kind") == "light"


def state_of(p, item):
    st = p["states"].get(item["node"], p.get("default", "off"))
    if is_light(item) and st not in LIGHT_STATES:
        return "on"
    return st


def cycle(state, light=False):
    order = LIGHT_STATES if light else STATES
    return order[(order.index(state) + 1) % len(order)] if state in order else order[0]


def unique_name(model, base):
    names = set(p["name"].upper() for p in model["passes"])
    base = safe_name(base).upper()
    if base not in names:
        return base
    i = 2
    while "%s_%d" % (base, i) in names:
        i += 1
    return "%s_%d" % (base, i)


def add_pass(model, preset="beauty", name=None, selected=()):
    """Nouvelle pass (préréglage + sélection d'éléments) ; retour : la pass."""
    sel = set(selected or ())
    defaults = {"beauty": "on", "chars": "matte", "bg": "on", "empty": "off"}
    base = name or {"beauty": "BEAUTY", "chars": "CHARS", "bg": "BG", "empty": "PASS"}.get(preset, "PASS")
    p = {"name": unique_name(model, base), "color": PALETTE[len(model["passes"]) % len(PALETTE)],
         "enabled": True, "default": "off", "states": {}}
    for it in model["items"]:
        st = defaults.get(preset, "on")
        if it["node"] in sel:
            st = {"chars": "on", "bg": "shadow"}.get(preset, st)
        if is_light(it):
            st = "off" if preset == "empty" else "on"
        p["states"][it["node"]] = st
    model["passes"].append(p)
    return p


def duplicate_pass(model, index):
    src = model["passes"][index]
    p = json.loads(json.dumps(src))
    p["name"] = unique_name(model, src["name"])
    p["color"] = PALETTE[len(model["passes"]) % len(PALETTE)]
    model["passes"].insert(index + 1, p)
    return p


def add_items(model, items):
    """Ajoute des éléments {node, label, kind} (sans doublon). Dans les passes existantes, un nouvel
    élément est Absent, sauf une lumière : allumée partout (sinon rendu noir surprise)."""
    known = set(it["node"] for it in model["items"])
    added = []
    for it in items:
        if it["node"] in known:
            continue
        model["items"].append(dict(it))
        known.add(it["node"])
        added.append(it)
        for p in model["passes"]:
            p["states"][it["node"]] = "on" if is_light(it) else "off"
    return added


def remove_item(model, node):
    model["items"] = [it for it in model["items"] if it["node"] != node]
    for p in model["passes"]:
        p["states"].pop(node, None)


def signature(model, p):
    return tuple(state_of(p, it) for it in model["items"])


def validate(model, existing=None):
    """Alertes (niveau, texte) : ce qui cloche AVANT de lancer un rendu. `existing` : noeuds présents
    dans la scène (None = pas vérifié)."""
    out = []
    items, passes = model["items"], [p for p in model["passes"] if p.get("enabled", True)]
    if not items:
        return [("info", u"Ajoute des éléments : sélectionne des groupes ou des lumières, puis « + Sélection ».")]
    if not passes:
        return [("info", u"Ajoute une pass avec « + Pass ».")]
    if existing is not None:
        gone = [it["label"] for it in items if it["node"] not in existing]
        if gone:
            out.append(("error", u"Introuvable(s) dans la scène : %s (renommé ou supprimé ?)." % u", ".join(gone[:4])))
    nowhere = [it["label"] for it in items if not is_light(it)
               and all(state_of(p, it) in ("off", "matte") for p in passes)]
    if nowhere:
        out.append(("warn", u"Visible dans aucune pass : %s." % u", ".join(nowhere[:4])))
    has_lights = any(is_light(it) for it in items)
    for p in passes:
        vis = [it for it in items if not is_light(it) and state_of(p, it) in ("on", "shadow")]
        if not vis:
            out.append(("warn", u"%s : rien de visible, la pass sortira vide." % p["name"]))
        if has_lights and vis and not any(is_light(it) and state_of(p, it) == "on" for it in items):
            out.append(("error", u"%s : aucune lumière allumée, le rendu sera noir." % p["name"]))
    seen = {}
    for p in passes:
        sig = signature(model, p)
        if sig in seen:
            out.append(("warn", u"%s et %s sont identiques : une des deux est en trop ?" % (seen[sig], p["name"])))
        else:
            seen[sig] = p["name"]
    names = [layer_name(p) for p in passes]
    dup = sorted(set(n for n in names if names.count(n) > 1))
    if dup:
        out.append(("error", u"Deux passes donnent le même nom de layer : %s." % u", ".join(dup)))
    return out


def plan(model):
    """Ce que [APPLIQUER] va créer : un layer par pass active, une collection par état utilisé.
    [{layer, color, collections: [{name, state, members, override}]}] (pur, testé)."""
    out = []
    for p in model["passes"]:
        if not p.get("enabled", True):
            continue
        lname = layer_name(p)
        cols = []
        for st in ("on", "shadow", "matte"):
            members = [it["node"] for it in model["items"] if state_of(p, it) == st]
            if members:
                cols.append({"name": "%s_%s" % (lname, {"on": "visible", "shadow": "ombres", "matte": "matte"}[st]),
                             "state": st, "members": members, "override": OVERRIDES.get(st)})
        out.append({"layer": lname, "color": p["color"], "collections": cols})
    return out


def counts(model, p):
    c = dict((s, 0) for s in STATES)
    for it in model["items"]:
        c[state_of(p, it)] += 1
    return c


def kind_icon(kind):
    return {"group": u"▣", "mesh": u"◆", "light": u"☀", "camera": u"◎"}.get(kind, u"•")


# =========================================================================== Maya
def _cmds():
    import maya.cmds as cmds
    return cmds


def describe(node):
    """Noeud -> élément {node, label, kind}."""
    cmds = _cmds()
    kind = "other"
    shapes = cmds.listRelatives(node, shapes=True, fullPath=True) or []
    types = set(cmds.nodeType(s) for s in shapes)
    if any("Light" in t or t.startswith("ai") and "light" in t.lower() for t in types):
        kind = "light"
    elif "camera" in types:
        kind = "camera"
    elif "mesh" in types:
        kind = "mesh"
    elif not shapes and cmds.listRelatives(node, children=True):
        kind = "group"
    return {"node": node, "label": node.split("|")[-1], "kind": kind}


def scene_top_items():
    """Les groupes du haut de la scène (hors caméras par défaut) : un bon point de départ."""
    cmds = _cmds()
    out = []
    for n in cmds.ls(assemblies=True, long=True) or []:
        if n.split("|")[-1] in ("persp", "top", "front", "side") or n.split("|")[-1] == NODE:
            continue
        d = describe(n)
        if d["kind"] == "camera":
            continue
        out.append(d)
    return out


def load():
    cmds = _cmds()
    if cmds.objExists(NODE) and cmds.attributeQuery(ATTR, node=NODE, exists=True):
        try:
            m = json.loads(cmds.getAttr(NODE + "." + ATTR) or "{}")
            if isinstance(m.get("passes"), list) and isinstance(m.get("items"), list):
                m.setdefault("applied", [])
                return m
        except ValueError:
            pass
    return new_model()


def save(model):
    """Écrit le tableau dans la scène SANS entrée d'undo (chaque clic ne doit pas polluer Ctrl+Z)."""
    cmds = _cmds()
    state = cmds.undoInfo(query=True, stateWithoutFlush=True)
    cmds.undoInfo(stateWithoutFlush=False)
    try:
        if not cmds.objExists(NODE):
            cmds.createNode("network", name=NODE, skipSelect=True)
        if not cmds.attributeQuery(ATTR, node=NODE, exists=True):
            cmds.addAttr(NODE, longName=ATTR, dataType="string")
        cmds.setAttr(NODE + "." + ATTR, json.dumps(model), type="string")
    finally:
        cmds.undoInfo(stateWithoutFlush=state)


def existing_nodes(model):
    cmds = _cmds()
    return set(it["node"] for it in model["items"] if cmds.objExists(it["node"]))


def _rs():
    import maya.app.renderSetup.model.renderSetup as renderSetup
    return renderSetup.instance()


def _set_members(col, members):
    sel = col.getSelector()
    try:
        sel.staticSelection.set(members)
    except AttributeError:                     # versions plus anciennes : motif par noms
        sel.setPattern(" ".join(m.split("|")[-1] for m in members))


def _first_shape(members):
    cmds = _cmds()
    for m in members:
        for s in cmds.listRelatives(m, allDescendents=True, type="shape", fullPath=True) or []:
            if not cmds.getAttr(s + ".intermediateObject"):
                return s
    return None


def _add_override(col, cname, members, attr, value, problems):
    """Sous-collection « shapes » + override absolu (aiMatte / primaryVisibility)."""
    try:
        import maya.app.renderSetup.model.selector as selector
        sub = col.createCollection(cname + "_shapes")
        sub.getSelector().setFilterType(selector.Filters.kShapes)
        shape = _first_shape(members)
        if shape is None:
            problems.append(u"%s : pas de shape pour l'override %s" % (cname, attr))
            return
        ov = sub.createAbsoluteOverride(shape, attr)
        ov.setAttrValue(value)
    except Exception as e:  # noqa : un override raté ne casse pas le reste
        problems.append(u"%s : override %s non créé (%s)" % (cname, attr, e))


def apply(model):
    """Fabrique les render layers. Remplace UNIQUEMENT les layers créés par l'outil (liste `applied`).
    Retour : (nombre de layers, problèmes)."""
    from jerem_toolbox.core.maya_utils import undo_chunk
    rs = _rs()
    problems = []
    todo = plan(model)
    with undo_chunk("renderPasses"):
        try:
            rs.switchToLayer(rs.getDefaultRenderLayer())
        except Exception:
            pass
        mine = set(model.get("applied") or []) | set(t["layer"] for t in todo)
        for layer in list(rs.getRenderLayers()):
            if layer.name() in mine:
                try:
                    rs.detachRenderLayer(layer)
                    import maya.app.renderSetup.model.renderLayer as renderLayer
                    renderLayer.delete(layer)
                except Exception as e:  # noqa
                    problems.append(u"%s : ancien layer non retiré (%s)" % (layer.name(), e))
        made = []
        for t in todo:
            layer = rs.createRenderLayer(t["layer"])
            for c in t["collections"]:
                col = layer.createCollection(c["name"])
                _set_members(col, c["members"])
                if c["override"]:
                    _add_override(col, c["name"], c["members"], c["override"][0], c["override"][1], problems)
            made.append(t["layer"])
        model["applied"] = made
    save(model)
    return len(made), problems


def remove_layers(model):
    """Retire les layers créés par l'outil (jamais les autres)."""
    rs = _rs()
    n = 0
    from jerem_toolbox.core.maya_utils import undo_chunk
    with undo_chunk("renderPassesRemove"):
        try:
            rs.switchToLayer(rs.getDefaultRenderLayer())
        except Exception:
            pass
        import maya.app.renderSetup.model.renderLayer as renderLayer
        for layer in list(rs.getRenderLayers()):
            if layer.name() in set(model.get("applied") or []):
                rs.detachRenderLayer(layer)
                renderLayer.delete(layer)
                n += 1
    model["applied"] = []
    save(model)
    return n


def switch_to(name):
    """Affiche un layer dans le viewport (None = masterLayer). Retour : True si trouvé."""
    rs = _rs()
    if name is None:
        rs.switchToLayer(rs.getDefaultRenderLayer())
        return True
    for layer in rs.getRenderLayers():
        if layer.name() == name:
            rs.switchToLayer(layer)
            return True
    return False


def import_layers(model):
    """Render layers déjà là -> passes (membres des collections ; matte / ombres devinés par leurs
    overrides). Au mieux : un layer fait à la main peut contenir des choses que le tableau ne montre pas."""
    cmds = _cmds()
    rs = _rs()
    n = 0
    for layer in rs.getRenderLayers():
        name = layer.name()
        if any(layer_name(p) == name for p in model["passes"]):
            continue
        states = {}
        for col in layer.getCollections():
            st = "on"
            for sub in [col] + list(getattr(col, "getCollections", lambda: [])()):
                for ov in getattr(sub, "getOverrides", lambda: [])():
                    attr = getattr(ov, "attributeName", lambda: "")()
                    st = "matte" if attr == "aiMatte" else ("shadow" if attr == "primaryVisibility" else st)
            try:
                members = list(col.getSelector().staticSelection.asList())
            except Exception:
                members = []
            for m in members:
                long_ = (cmds.ls(m, long=True) or [m])[0]
                states[long_] = st
        add_items(model, [describe(m) for m in states if cmds.objExists(m)])
        p = {"name": unique_name(model, name[len(PREFIX):] if name.startswith(PREFIX) else name),
             "color": PALETTE[len(model["passes"]) % len(PALETTE)], "enabled": True, "default": "off",
             "states": dict((it["node"], states.get(it["node"], "on" if is_light(it) else "off"))
                            for it in model["items"])}
        model["passes"].append(p)
        n += 1
    return n


# =========================================================================== interface
def show():
    from jerem_toolbox.core.qt import QtCore, QtGui, QtWidgets
    from jerem_toolbox.ui import style
    from jerem_toolbox.ui.widgets import ToolDialog, FlowLayout, big_button, button, label, row, rgba

    class StateDelegate(QtWidgets.QStyledItemDelegate):
        """Case = pastille arrondie de la couleur de l'état ; colonne en focus plus vive ; case
        sélectionnée cerclée. Dessinée à la main : nette sous Maya comme hors Maya."""

        def __init__(self, owner):
            super(StateDelegate, self).__init__(owner.table)
            self.owner = owner

        def paint(self, painter, option, index):
            st = index.data(QtCore.Qt.UserRole) or "off"
            sym, name, col, _tip = STATE_INFO[st]
            painter.save()
            painter.setRenderHint(QtGui.QPainter.Antialiasing, True)
            focus = index.column() == self.owner.focus
            painter.fillRect(option.rect, QtGui.QColor(style.C["card"] if focus else style.C["panel"]))
            r = option.rect.adjusted(5, 4, -5, -4)
            hover = bool(option.state & QtWidgets.QStyle.State_MouseOver)
            fill = QtGui.QColor(col)
            fill.setAlphaF(0.10 if st == "off" else (0.34 if focus or hover else 0.22))
            painter.setBrush(fill)
            pen = QtGui.QColor(col)
            pen.setAlphaF(0.9 if focus else 0.5)
            painter.setPen(QtGui.QPen(pen, 1))
            painter.drawRoundedRect(r, r.height() / 2.0, r.height() / 2.0)
            if option.state & QtWidgets.QStyle.State_Selected:
                painter.setBrush(QtCore.Qt.NoBrush)
                painter.setPen(QtGui.QPen(QtGui.QColor(style.C["accent"]), 2))
                painter.drawRoundedRect(r.adjusted(-2, -2, 2, 2), r.height() / 2.0 + 2, r.height() / 2.0 + 2)
            painter.setPen(QtGui.QColor(style.C["text"] if st != "off" else style.C["text_faint"]))
            f = painter.font()
            f.setBold(st == "on")
            painter.setFont(f)
            short = {"shadow": u"Ombres"}.get(st, name)
            text = u"%s  %s" % (sym, short) if r.width() > 70 else sym
            painter.drawText(r, QtCore.Qt.AlignCenter, text)
            painter.restore()

    class PassChip(QtWidgets.QPushButton):
        """Pastille de pass : couleur, nom, nombre d'éléments visibles. Clic = focus, clic droit = menu."""

        def __init__(self, owner, index):
            p = owner.model["passes"][index]
            c = counts(owner.model, p)
            super(PassChip, self).__init__(u"●  %s   %d" % (p["name"], c["on"] + c["shadow"]))
            self.owner, self.index = owner, index
            self.setCursor(QtCore.Qt.PointingHandCursor)
            self.setAutoDefault(False)
            self.setCheckable(True)
            self.setChecked(index == owner.focus)
            off = not p.get("enabled", True)
            self.setToolTip(u"%s : %d visible(s), %d matte, %d ombres seules. Clic droit : renommer, "
                            u"couleur, dupliquer, rendu on/off, supprimer.%s"
                            % (p["name"], c["on"], c["matte"], c["shadow"],
                               u"\nRendu désactivé : pas de layer créé." if off else u""))
            col = p["color"]
            self.setStyleSheet(
                "QPushButton{background:%s;border:1px solid %s;border-radius:13px;padding:4px 12px;"
                "color:%s;font-weight:600;%s}"
                "QPushButton:hover{background:%s;}"
                "QPushButton:checked{background:%s;border:2px solid %s;color:#FFFFFF;}"
                % (rgba(col, 0.14), rgba(col, 0.55), style.C["text"] if not off else style.C["text_faint"],
                   "text-decoration:line-through;" if off else "",
                   rgba(col, 0.26), rgba(col, 0.42), col))
            self.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
            self.customContextMenuRequested.connect(lambda pos: owner._pass_menu(index, self.mapToGlobal(pos)))
            self.clicked.connect(lambda *_: owner._set_focus(index))

    class RenderPasses(ToolDialog):
        TOOL_ID = "render_passes"
        DEFAULT_SIZE = (760, 640)

        def build(self, layout):
            self.focus = 0
            try:
                self.model = load()
            except Exception:                    # hors scène / hors Maya : tableau vide
                self.model = new_model()

            tag = label(u"🧪 EXPÉRIMENTAL : rien n'a encore tourné dans Maya. Les layers d'origine ne sont "
                        u"jamais touchés.", "faint")
            tag.setStyleSheet("color:%s;" % STATE_INFO["matte"][2])
            layout.addWidget(tag)

            # ---- passes : pastilles colorées + « + Pass »
            head = QtWidgets.QHBoxLayout()
            head.addWidget(label(u"Passes", "h2", False))
            head.addStretch(1)
            self.add_btn = button(u"+ Pass", None, kind="primary",
                                  tip=u"Nouvelle pass : Beauty, Personnages, Décor ou Vide.")
            menu = QtWidgets.QMenu(self.add_btn)
            for key, txt in PRESETS:
                a = menu.addAction(txt)
                a.triggered.connect(lambda *_, k=key: self._new_pass(k))
            self.add_btn.setMenu(menu)
            head.addWidget(self.add_btn)
            layout.addLayout(head)
            self.chips_host = QtWidgets.QWidget()
            self.chips = FlowLayout(self.chips_host, spacing=6)
            layout.addWidget(self.chips_host)

            # ---- le tableau
            ebar = QtWidgets.QHBoxLayout()
            ebar.addWidget(label(u"Éléments × passes", "h2", False))
            ebar.addStretch(1)
            ebar.addWidget(button(u"+ Sélection", self._add_selection, kind="flat",
                                  tip=u"Ajoute les objets / groupes / lumières sélectionnés comme lignes."))
            ebar.addWidget(button(u"Remplir avec la scène", self._fill_scene, kind="flat",
                                  tip=u"Une ligne par groupe du haut de l'Outliner (caméras exclues)."))
            layout.addLayout(ebar)
            self.table = QtWidgets.QTableWidget()
            self.table.setObjectName("passTable")
            self.table.setSelectionMode(QtWidgets.QAbstractItemView.ExtendedSelection)
            self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
            self.table.setMouseTracking(True)
            self.table.verticalHeader().setDefaultSectionSize(30)
            self.table.horizontalHeader().setMinimumSectionSize(86)
            self.table.horizontalHeader().setDefaultSectionSize(104)
            self.table.setShowGrid(False)
            self.table.setItemDelegate(StateDelegate(self))
            self.table.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Stretch)
            self.table.verticalHeader().setDefaultSectionSize(34)
            self.table.setStyleSheet(
                "QTableWidget{background:%(panel)s;border:1px solid %(line)s;border-radius:8px;}"
                "QHeaderView{background:%(panel)s;border:none;}"
                "QHeaderView::section{background:%(panel)s;padding:6px 10px;border:none;"
                "border-bottom:1px solid %(line)s;font-weight:600;}"
                "QHeaderView::section:vertical{border-bottom:none;border-right:1px solid %(line)s;}"
                "QTableCornerButton::section{background:%(panel)s;border:none;"
                "border-bottom:1px solid %(line)s;border-right:1px solid %(line)s;}" % style.C)
            self.table.cellClicked.connect(self._cell_clicked)
            self.table.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
            self.table.customContextMenuRequested.connect(self._cell_menu)
            self.table.horizontalHeader().sectionClicked.connect(self._set_focus)
            self.table.verticalHeader().sectionClicked.connect(self._select_item)
            vh = self.table.verticalHeader()
            vh.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
            vh.customContextMenuRequested.connect(self._item_menu)
            layout.addWidget(self.table, 1)

            # ---- légende cliquable : applique l'état aux cases sélectionnées
            leg = QtWidgets.QHBoxLayout()
            leg.setSpacing(6)
            for st in STATES:
                sym, name, col, tip = STATE_INFO[st]
                b = QtWidgets.QPushButton(u"%s %s" % (sym, name))
                b.setAutoDefault(False)
                b.setCursor(QtCore.Qt.PointingHandCursor)
                b.setToolTip(tip + u"\nClic : applique à toutes les cases sélectionnées (touche %d)."
                             % (STATES.index(st) + 1))
                b.setStyleSheet("QPushButton{background:%s;border:1px solid %s;border-radius:11px;"
                                "padding:3px 10px;color:%s;}QPushButton:hover{background:%s;}"
                                % (rgba(col, 0.16), rgba(col, 0.6), style.C["text"], rgba(col, 0.32)))
                b.clicked.connect(lambda *_, s=st: self._set_selected(s))
                leg.addWidget(b)
            leg.addStretch(1)
            leg.addWidget(label(u"Clic = état suivant · Maj / Ctrl = plusieurs cases · touches 1 à 4", "faint", False))
            layout.addLayout(leg)

            # ---- alertes
            self.alerts = label(u"", "faint")
            self.alerts.setTextFormat(QtCore.Qt.RichText)
            layout.addWidget(self.alerts)

            layout.addWidget(big_button(u"APPLIQUER AUX RENDER LAYERS", self._apply,
                                        tip=u"Un layer rp_<pass> par pass active. Réappliquer remplace "
                                            u"ceux-là seulement. Un clic = un Ctrl+Z."))
            self.view_btn = button(u"Voir la pass dans le viewport", self._view, kind="flat",
                                   tip=u"Bascule Maya sur le layer de la pass en focus (après APPLIQUER).")
            layout.addLayout(row(self.view_btn, button(u"Revenir au masterLayer", lambda: self._view(master=True),
                                                       kind="flat"), None))

            self.add_more(u"Importer les render layers existants", self._import,
                          tip=u"Chaque layer devient une colonne du tableau (au mieux).")
            self.add_more(u"Retirer les layers créés par l'outil", self._remove, separator=True)
            self.add_more(u"Vider le tableau", self._clear)
            self._refresh()

        # -------------------------------------------------- dessin
        def _refresh(self):
            m = self.model
            self.focus = max(0, min(self.focus, len(m["passes"]) - 1))
            while self.chips.count():
                it = self.chips.takeAt(0)
                if it.widget():
                    it.widget().deleteLater()
            for i in range(len(m["passes"])):
                self.chips.addWidget(PassChip(self, i))
            if not m["passes"]:
                self.chips.addWidget(label(u"Aucune pass : « + Pass » pour commencer.", "faint", False))
            t = self.table
            t.blockSignals(True)
            t.clear()
            t.setRowCount(len(m["items"]))
            t.setColumnCount(len(m["passes"]))
            for c, p in enumerate(m["passes"]):
                h = QtWidgets.QTableWidgetItem((u"▸ " if c == self.focus else u"") +
                                               (p["name"] if p.get("enabled", True) else p["name"] + u" (off)"))
                h.setForeground(QtGui.QColor(p["color"]))
                h.setToolTip(u"Clic : focus. Clic droit sur la pastille : options de la pass.")
                t.setHorizontalHeaderItem(c, h)
            for r, it in enumerate(m["items"]):
                h = QtWidgets.QTableWidgetItem(u"%s  %s" % (kind_icon(it["kind"]), it["label"]))
                h.setForeground(QtGui.QColor(style.C["text"]))
                h.setToolTip(u"%s\nClic : sélectionne dans Maya. Clic droit : retirer la ligne, tout visible..."
                             % it["node"])
                t.setVerticalHeaderItem(r, h)
                for c, p in enumerate(m["passes"]):
                    st = state_of(p, it)
                    sym, name, col, tip = STATE_INFO[st]
                    cell = QtWidgets.QTableWidgetItem(u"%s  %s" % (sym, name))
                    cell.setData(QtCore.Qt.UserRole, st)
                    cell.setToolTip(u"%s / %s : %s\n%s\nClic : état suivant. Touches 1 à 4 sur une sélection."
                                    % (it["label"], p["name"], name, tip))
                    t.setItem(r, c, cell)
            t.horizontalHeader().setStretchLastSection(False)
            t.blockSignals(False)
            self._paint_alerts()
            self.view_btn.setEnabled(bool(m["passes"]))

        def _paint_alerts(self):
            try:
                ex = existing_nodes(self.model)
            except Exception:
                ex = None
            al = validate(self.model, ex)
            if not al:
                self.alerts.setText(u"<span style='color:%s'>✔ Tableau cohérent : %d pass(es), %d élément(s).</span>"
                                    % (style.C["safe"], len(self.model["passes"]), len(self.model["items"])))
                return
            col = {"error": style.C["danger"], "warn": style.C["edit"], "info": style.C["text_dim"]}
            self.alerts.setText(u"<br>".join(u"<span style='color:%s'>%s</span> %s"
                                             % (col[lv], u"●" if lv != "info" else u"○", txt) for lv, txt in al[:5]))

        def _changed(self):
            try:
                save(self.model)
            except Exception:
                pass
            self._refresh()

        # -------------------------------------------------- passes
        def _selected_nodes(self):
            try:
                return _cmds().ls(selection=True, long=True) or []
            except Exception:
                return []

        def _new_pass(self, preset):
            add_pass(self.model, preset, selected=self._selected_nodes())
            self.focus = len(self.model["passes"]) - 1
            self._changed()
            self.status(u"Pass %s ajoutée. Clique les cases pour régler chaque élément."
                        % self.model["passes"][self.focus]["name"], "ok")

        def _set_focus(self, index):
            self.focus = index
            self._refresh()

        def _pass_menu(self, index, pos):
            p = self.model["passes"][index]
            menu = QtWidgets.QMenu(self)
            menu.addAction(u"Renommer...", lambda: self._rename(index))
            menu.addAction(u"Changer la couleur", lambda: self._recolor(index))
            menu.addAction(u"Dupliquer", lambda: self._dup(index))
            menu.addAction(u"Désactiver le rendu" if p.get("enabled", True) else u"Activer le rendu",
                           lambda: self._toggle(index))
            menu.addSeparator()
            if index > 0:
                menu.addAction(u"◀ Déplacer à gauche", lambda: self._move(index, -1))
            if index < len(self.model["passes"]) - 1:
                menu.addAction(u"Déplacer à droite ▶", lambda: self._move(index, 1))
            menu.addSeparator()
            for st in STATES:
                menu.addAction(u"Toute la colonne : %s" % STATE_INFO[st][1], lambda s=st: self._fill_column(index, s))
            menu.addSeparator()
            menu.addAction(u"Supprimer la pass", lambda: self._delete(index))
            menu.exec_(pos)

        def _rename(self, index):
            p = self.model["passes"][index]
            txt, ok = QtWidgets.QInputDialog.getText(self, u"Renommer la pass", u"Nom :", text=p["name"])
            if ok and txt.strip():
                p["name"] = safe_name(txt).upper()
                self._changed()

        def _recolor(self, index):
            p = self.model["passes"][index]
            p["color"] = PALETTE[(PALETTE.index(p["color"]) + 1) % len(PALETTE)] if p["color"] in PALETTE else PALETTE[0]
            self._changed()

        def _dup(self, index):
            duplicate_pass(self.model, index)
            self.focus = index + 1
            self._changed()

        def _toggle(self, index):
            p = self.model["passes"][index]
            p["enabled"] = not p.get("enabled", True)
            self._changed()

        def _move(self, index, d):
            ps = self.model["passes"]
            ps[index], ps[index + d] = ps[index + d], ps[index]
            self.focus = index + d
            self._changed()

        def _fill_column(self, index, st):
            p = self.model["passes"][index]
            for it in self.model["items"]:
                p["states"][it["node"]] = st if (st in LIGHT_STATES or not is_light(it)) else "on"
            self._changed()

        def _delete(self, index):
            name = self.model["passes"][index]["name"]
            del self.model["passes"][index]
            self._changed()
            self.status(u"Pass %s supprimée du tableau (son layer reste jusqu'au prochain APPLIQUER)." % name, "info")

        # -------------------------------------------------- cases
        def _cell_clicked(self, r, c):
            if QtWidgets.QApplication.keyboardModifiers() & (QtCore.Qt.ShiftModifier | QtCore.Qt.ControlModifier):
                return                               # sélection multiple : la légende ou 1-4 appliquent
            it, p = self.model["items"][r], self.model["passes"][c]
            p["states"][it["node"]] = cycle(state_of(p, it), is_light(it))
            self.focus = c
            self._changed()
            self.table.setCurrentCell(r, c)

        def _set_selected(self, st):
            cells = self.table.selectedIndexes()
            if not cells:
                self.status(u"Sélectionne des cases (glisser, Maj ou Ctrl), puis choisis l'état.", "warn")
                return
            for ix in cells:
                it, p = self.model["items"][ix.row()], self.model["passes"][ix.column()]
                p["states"][it["node"]] = st if (st in LIGHT_STATES or not is_light(it)) else "on"
            self._changed()

        def keyPressEvent(self, event):
            keys = {QtCore.Qt.Key_1: "on", QtCore.Qt.Key_2: "matte", QtCore.Qt.Key_3: "shadow", QtCore.Qt.Key_4: "off"}
            if event.key() in keys and self.table.selectedIndexes():
                self._set_selected(keys[event.key()])
                return
            super(RenderPasses, self).keyPressEvent(event)

        def _cell_menu(self, pos):
            ix = self.table.indexAt(pos)
            if not ix.isValid():
                return
            if not self.table.selectionModel().isSelected(ix):
                self.table.setCurrentCell(ix.row(), ix.column())
            menu = QtWidgets.QMenu(self)
            for st in STATES:
                sym, name, col, tip = STATE_INFO[st]
                menu.addAction(u"%s  %s" % (sym, name), lambda s=st: self._set_selected(s))
            menu.exec_(self.table.viewport().mapToGlobal(pos))

        # -------------------------------------------------- éléments
        def _add_selection(self):
            sel = self._selected_nodes()
            if not sel:
                self.status(u"Sélectionne des groupes, objets ou lumières dans Maya, puis reclique.", "warn")
                return
            added = add_items(self.model, [describe(n) for n in sel if "." not in n])
            self._changed()
            self.status(u"%d ligne(s) ajoutée(s). Elles sont Absentes des passes existantes (lumières : allumées)."
                        % len(added), "ok")

        def _fill_scene(self):
            try:
                items = scene_top_items()
            except Exception:
                items = []
            added = add_items(self.model, items)
            self._changed()
            self.status(u"%d groupe(s) du haut de la scène ajouté(s)." % len(added), "ok" if added else "info")

        def _select_item(self, r):
            try:
                _cmds().select(self.model["items"][r]["node"], replace=True)
            except Exception as e:  # noqa
                self.status(u"Introuvable dans la scène : %s" % e, "warn")

        def _item_menu(self, pos):
            r = self.table.verticalHeader().logicalIndexAt(pos)
            if r < 0:
                return
            it = self.model["items"][r]
            menu = QtWidgets.QMenu(self)
            menu.addAction(u"Sélectionner dans Maya", lambda: self._select_item(r))
            for st in STATES:
                if is_light(it) and st not in LIGHT_STATES:
                    continue
                menu.addAction(u"Toute la ligne : %s" % STATE_INFO[st][1], lambda s=st: self._fill_row(r, s))
            menu.addSeparator()
            menu.addAction(u"Retirer la ligne", lambda: (remove_item(self.model, it["node"]), self._changed()))
            menu.exec_(self.table.verticalHeader().mapToGlobal(pos))

        def _fill_row(self, r, st):
            it = self.model["items"][r]
            for p in self.model["passes"]:
                p["states"][it["node"]] = st
            self._changed()

        # -------------------------------------------------- Maya
        def _apply(self):
            al = validate(self.model, existing_nodes(self.model))
            errs = [t for lv, t in al if lv == "error"]
            if errs:
                ans = QtWidgets.QMessageBox.question(
                    self, u"Render Passes", u"Le tableau a des erreurs :\n\n- " + u"\n- ".join(errs)
                    + u"\n\nAppliquer quand même ?")
                if ans != QtWidgets.QMessageBox.Yes:
                    self.status(u"Annulé : corrige d'abord les alertes rouges.", "warn")
                    return
            try:
                n, problems = apply(self.model)
            except Exception as e:  # noqa : jamais d'erreur Python brute pour l'artiste
                import traceback
                traceback.print_exc()
                self.status(u"Échec : %s (détail dans le Script Editor). Ctrl+Z annule ce qui a été créé." % e,
                            "error")
                return
            self._refresh()
            if problems:
                for pb in problems:
                    print("[%s] %s" % (TOOL, pb))
                self.status(u"%d layer(s) créés, %d souci(s) (détail dans le Script Editor). Ctrl+Z annule."
                            % (n, len(problems)), "warn")
            else:
                self.status(u"%d layer(s) créés : %s. Ctrl+Z annule." % (n, u", ".join(self.model["applied"][:5])),
                            "ok")

        def _view(self, master=False):
            try:
                if master:
                    switch_to(None)
                    self.status(u"Viewport : masterLayer.", "info")
                    return
                if not self.model["passes"]:
                    return
                name = layer_name(self.model["passes"][self.focus])
                if switch_to(name):
                    self.status(u"Viewport : %s." % name, "ok")
                else:
                    self.status(u"%s n'existe pas encore : clique APPLIQUER." % name, "warn")
            except Exception as e:  # noqa
                self.status(u"Render Setup indisponible : %s" % e, "warn")

        def _import(self):
            try:
                n = import_layers(self.model)
            except Exception as e:  # noqa
                self.status(u"Import impossible : %s" % e, "warn")
                return
            self._changed()
            self.status(u"%d layer(s) importé(s) dans le tableau." % n, "ok" if n else "info")

        def _remove(self):
            try:
                n = remove_layers(self.model)
            except Exception as e:  # noqa
                self.status(u"Retrait impossible : %s" % e, "warn")
                return
            self._refresh()
            self.status(u"%d layer(s) rp_ retirés. Ctrl+Z annule." % n, "ok")

        def _clear(self):
            ans = QtWidgets.QMessageBox.question(self, u"Render Passes", u"Vider le tableau (les layers restent) ?")
            if ans == QtWidgets.QMessageBox.Yes:
                applied = self.model.get("applied", [])
                self.model = new_model()
                self.model["applied"] = applied
                self._changed()

    return RenderPasses.launch()
