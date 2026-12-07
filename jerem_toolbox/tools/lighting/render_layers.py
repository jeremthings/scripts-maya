# -*- coding: utf-8 -*-
"""
Render Layers (v0.24) - TES render layers dans un seul tableau, lus tels que Maya les rend.

    lignes   = ta hiérarchie (groupes dépliables, lumières comprises)
    colonnes = TES layers, quels que soient leurs noms (l'outil n'en impose aucun)
    case     = ce que l'objet devient dans ce layer :
               ● Visible   ◐ Matte   ◌ Ombres seules   ▢ Attrape-ombres   ◆ Clay   · Absent

LECTURE (« ce que Maya rend vraiment ») : l'outil affiche chaque layer un par un et lit les valeurs
réellement appliquées par Render Setup (membres du layer, visibility, primaryVisibility, castsShadows,
aiMatte, shader), puis revient sur ton layer de départ. Il ne devine rien à partir des collections :
expressions, collections désactivées, solo, overrides de toutes sortes sont pris en compte par Maya.

ÉCRITURE : un clic change une case (✎). APPLIQUER écrit, dans chaque layer touché, une collection
JTB_<état>__<objet> par objet changé, ajoutée APRÈS tes collections (dans Render Setup, la dernière
gagne). Tes collections ne sont jamais modifiées. Les collections JTB_ du layer sont refaites dans
l'ordre de la hiérarchie (un enfant gagne sur son groupe). Puis l'outil relit et vérifie chaque case.

Moteur pur (testé hors Maya) : shape_state, build_tree, Table, plan_layer.
"""
from __future__ import print_function

import re

TOOL = "Render Layers"
OWN = "JTB_"
CATCHER = "JTB_shadowCatcher_mat"
CLAY = "JTB_clay_mat"

STATES = ["on", "matte", "shadow", "catcher", "clay", "off"]
LIGHT_STATES = ["on", "off"]
# libellé, symbole, couleur, aide
INFO = {
    "on": (u"Visible", u"●", "#6CC17A", u"rendu normalement"),
    "matte": (u"Matte", u"◐", "#61AFEF", u"cache ce qui est derrière, alpha à 0 (aiMatte)"),
    "shadow": (u"Ombres seules", u"◌", "#C3A6FF", u"invisible à la caméra, projette ses ombres"),
    "catcher": (u"Attrape-ombres", u"▢", "#E5C07B", u"ne montre que les ombres reçues (aiShadowMatte)"),
    "clay": (u"Clay", u"◆", "#B9A48A", u"shader gris neutre"),
    "off": (u"Absent", u"·", "#7A7A7A", u"pas rendu dans ce layer"),
}
_ON = [("visibility", 1), ("primaryVisibility", 1), ("castsShadows", 1), ("aiMatte", 0)]
SHAPE_OVERRIDES = {
    "on": _ON,
    "matte": [("visibility", 1), ("primaryVisibility", 1), ("castsShadows", 1), ("aiMatte", 1)],
    "shadow": [("visibility", 1), ("primaryVisibility", 0), ("castsShadows", 1), ("aiMatte", 0)],
    "catcher": _ON,
    "clay": _ON,
    "off": [("visibility", 0)],
}
SHADER_OF = {"catcher": CATCHER, "clay": CLAY}
GEO_TYPES = ("mesh", "nurbsSurface", "aiStandIn", "gpuCache", "subdiv")
LIGHT_TYPES = ("light", "aiAreaLight", "aiSkyDomeLight", "aiMeshLight", "aiPhotometricLight",
               "aiLightPortal")
STARTS = [("empty", u"Vide (je remplis ensuite)"), ("on", u"Tout visible"), ("clay", u"Tout en clay"),
          ("matte", u"Tout en matte")]


# =========================================================================== moteur pur
def shape_state(a):
    """État d'une shape dans un layer, d'après les valeurs LUES. a : dict member, hidden, vis, prim,
    casts, matte, shader, shader_type, base_shader, light. Retour (état, note)."""
    if a.get("light"):
        return ("on" if a.get("member") and not a.get("hidden") and a.get("vis", True) else "off"), u""
    if not a.get("member") or a.get("hidden") or not a.get("vis", True):
        return "off", u""
    prim, casts = a.get("prim", True), a.get("casts", True)
    if not prim and not casts:
        return "off", u""
    sh, base = a.get("shader") or u"", a.get("base_shader") or u""
    note = u""
    if a.get("shader_type") == "aiShadowMatte":
        return "catcher", u""
    if sh and base and sh != base:
        if sh == CLAY or "clay" in sh.lower():
            return "clay", u""
        note = u"shader : %s" % sh
    if a.get("matte"):
        return "matte", note
    if not prim:
        return "shadow", note
    return "on", note


def _parents(path):
    parts = path.split("|")[1:]
    return ["|" + "|".join(parts[:i]) for i in range(1, len(parts))]


def build_tree(transforms):
    """transforms : chemins longs des transforms qui portent une shape. Retour (nodes, roots) :
    nodes[path] = {"name", "parent", "children": [...]} ; les ancêtres sont créés."""
    nodes = {}
    for t in sorted(set(transforms)):
        chain = _parents(t) + [t]
        parent = None
        for p in chain:
            if p not in nodes:
                nodes[p] = {"name": p.split("|")[-1], "parent": parent, "children": []}
                if parent:
                    nodes[parent]["children"].append(p)
            parent = p
    for n in nodes.values():
        n["children"].sort(key=lambda c: c.split("|")[-1].lower())
    roots = sorted((p for p, n in nodes.items() if n["parent"] is None), key=lambda c: c.split("|")[-1].lower())
    return nodes, roots


def depth(path):
    return path.count("|")


class Table(object):
    """Lecture + changements en attente. reading = {"layers": [{"name", "renderable", "visible"}],
    "shapes": {shape: {"transform", "light"}}, "cells": {layer: {shape: [état, note]}}}."""

    def __init__(self, reading):
        self.reading = reading
        self.layers = [l["name"] for l in reading.get("layers", [])]
        self.shapes = reading.get("shapes", {})
        by_t = {}
        for s, info in self.shapes.items():
            by_t.setdefault(info["transform"], []).append(s)
        self.nodes, self.roots = build_tree(by_t)
        self.under = {}                                  # noeud -> shapes dessous
        for t, shapes in by_t.items():
            for p in _parents(t) + [t]:
                self.under.setdefault(p, []).extend(shapes)
        self.edits = {}                                  # (layer, noeud) -> état
        self._cache = {}

    # ---------------------------------------------------------------- lecture
    def read_state(self, layer, shape):
        return (self.reading.get("cells", {}).get(layer, {}).get(shape) or ["off", u""])[0]

    def wanted(self, layer, shape):
        """État voulu d'une shape : le changement du plus proche ancêtre, sinon ce qui est lu."""
        t = self.shapes[shape]["transform"]
        for p in [t] + list(reversed(_parents(t))):
            st = self.edits.get((layer, p))
            if st:
                return self._fit(shape, st)
        return self.read_state(layer, shape)

    def is_light_only(self, node):
        sh = self.under.get(node, [])
        return bool(sh) and all(self.shapes[s].get("light") for s in sh)

    def cell(self, layer, node):
        """(état dominant, compte par état, modifié ?, notes)."""
        key = (layer, node)
        if key in self._cache:
            return self._cache[key]
        counts = {}
        notes = []
        changed = False
        cells = self.reading.get("cells", {}).get(layer, {})
        for s in self.under.get(node, []):
            st = self.wanted(layer, s)
            counts[st] = counts.get(st, 0) + 1
            read = cells.get(s) or ["off", u""]
            if st != read[0]:
                changed = True
            if read[1] and read[1] not in notes:
                notes.append(read[1])
        best = max(STATES, key=lambda k: (counts.get(k, 0), -STATES.index(k))) if counts else "off"
        res = (best, counts, changed, notes)
        self._cache[key] = res
        return res

    # ------------------------------------------------------------ changements
    def _fit(self, shape, state):
        return "on" if self.shapes[shape].get("light") and state not in LIGHT_STATES else state

    def set(self, layer, node, state):
        """Change une case. Les changements plus profonds de ce layer sous ce noeud sont absorbés ;
        si la case redevient ce que Maya rend déjà, le changement disparaît (rien à écrire)."""
        for k in [k for k in self.edits if k[0] == layer and k[1].startswith(node + "|")]:
            del self.edits[k]
        self.edits.pop((layer, node), None)
        self._cache = {}
        if all(self.wanted(layer, s) == self._fit(s, state) for s in self.under.get(node, [])):
            return
        self.edits[(layer, node)] = state

    def cycle(self, layer, node):
        light = self.is_light_only(node)
        seq = LIGHT_STATES if light else STATES
        cur = self.cell(layer, node)[0]
        nxt = seq[(seq.index(cur) + 1) % len(seq)] if cur in seq else seq[0]
        self.set(layer, node, nxt)
        return nxt

    def revert(self, layer=None):
        for k in [k for k in self.edits if layer is None or k[0] == layer]:
            del self.edits[k]
        self._cache = {}

    def pending(self, layer=None):
        return sorted(k for k in self.edits if layer is None or k[0] == layer)

    def mismatches(self, other):
        """Après APPLIQUER : cases voulues ici, relues autrement dans other (Table relue)."""
        bad = []
        for (layer, node) in self.pending():
            for s in self.under.get(node, []):
                if s in other.shapes and other.read_state(layer, s) != self.wanted(layer, s):
                    bad.append((layer, node))
                    break
        return bad


def _safe(path):
    return re.sub(r"[^A-Za-z0-9_]", "_", "_".join(path.split("|")[-2:]).strip("_")) or "obj"


def collection_name(state, node):
    return "%s%s__%s" % (OWN, state, _safe(node))


def parse_collection(name):
    """'JTB_matte__grp_rock' -> 'matte' (None si ce n'est pas une collection de l'outil)."""
    m = re.match(r"^%s([a-z]+)__" % OWN, name or "")
    return m.group(1) if m and m.group(1) in STATES else None


def plan_layer(existing, edits, light_nodes=()):
    """Collections JTB_ d'UN layer. existing : {noeud: état} déjà écrits ; edits : {noeud: état} nouveaux.
    Tout est refait, trié du groupe vers l'enfant (l'enfant, écrit après, gagne)."""
    merged = dict(existing)
    merged.update(edits)
    out = []
    for node in sorted(merged, key=lambda n: (depth(n), n)):
        st = merged[node]
        out.append({"name": collection_name(st, node), "node": node, "state": st,
                    "overrides": [] if node in light_nodes else SHAPE_OVERRIDES[st],
                    "light_vis": 0 if st == "off" else 1,
                    "shader": None if node in light_nodes else SHADER_OF.get(st)})
    return out


def demo_reading():
    """Scène de démonstration (tests, captures) : noms neutres, aucun nom de layer imposé."""
    shapes, cells = {}, {}
    geo = ["|set_grp|sol_grp|sol_mesh", "|set_grp|murs_grp|mur_%02d_mesh", "|set_grp|props_grp|caisse_%02d_mesh",
           "|perso_grp|perso_body_mesh", "|perso_grp|perso_cheveux_mesh", "|fx_grp|fumee_mesh"]
    paths = []
    for g in geo:
        if "%02d" in g:
            paths += [g % i for i in range(1, 5)]
        else:
            paths.append(g)
    for p in paths:
        shapes[p + "Shape"] = {"transform": p, "light": False}
    for l in ("|lights_grp|key_lgt", "|lights_grp|rim_lgt", "|lights_grp|sky_lgt"):
        shapes[l + "Shape"] = {"transform": l, "light": True}
    layers = [{"name": "beauty", "renderable": True, "visible": True},
              {"name": "perso_seul", "renderable": True, "visible": False},
              {"name": "ombres_sol", "renderable": True, "visible": False},
              {"name": "clay_check", "renderable": False, "visible": False}]
    for L in layers:
        c = cells[L["name"]] = {}
        for s, info in shapes.items():
            if L["name"] == "beauty":
                c[s] = ["on", u""]
            elif L["name"] == "perso_seul":
                c[s] = ["on", u""] if ("perso" in s or info["light"]) else ["matte", u""]
                if "fumee" in s:
                    c[s] = ["off", u""]
            elif L["name"] == "ombres_sol":
                c[s] = ["catcher", u""] if "sol" in s else (["shadow", u""] if "perso" in s else
                                                            ["on" if info["light"] else "off", u""])
            else:
                c[s] = ["on", u""] if info["light"] else ["clay", u""]
        if L["name"] == "beauty":
            c["|set_grp|props_grp|caisse_03_meshShape"] = ["on", u"shader : caisse_alt_SH"]
    return {"layers": layers, "shapes": shapes, "cells": cells}


# =========================================================================== Maya
def _cmds():
    import maya.cmds as cmds
    return cmds


def _rs():
    import maya.app.renderSetup.model.renderSetup as renderSetup
    return renderSetup.instance()


def scene_shapes():
    """(géométries, lumières) : chemins longs, sans les shapes intermédiaires."""
    cmds = _cmds()
    geo, lights = [], []
    for t in GEO_TYPES:
        try:
            geo += cmds.ls(type=t, long=True, noIntermediate=True) or []
        except Exception:
            pass
    for t in LIGHT_TYPES:
        try:
            lights += cmds.ls(type=t, long=True) or []
        except Exception:
            pass
    return sorted(set(geo)), sorted(set(lights))


def _shader_of(shape):
    cmds = _cmds()
    sgs = cmds.listConnections(shape, type="shadingEngine") or []
    if not sgs:
        return u"", u""
    sh = (cmds.listConnections(sgs[0] + ".surfaceShader") or [u""])[0]
    try:
        return sh, (cmds.nodeType(sh) if sh else u"")
    except Exception:
        return sh, u""


def _get(cmds, plug, default):
    try:
        return bool(cmds.getAttr(plug))
    except Exception:
        return default


def read_scene(progress=None):
    """Affiche chaque layer, lit les valeurs réellement appliquées, revient au layer de départ.
    N'écrit rien et ne remplit pas l'annulation (undo coupé pendant la lecture)."""
    cmds = _cmds()
    rs = _rs()
    geo, lights = scene_shapes()
    shapes = {}
    light_set = set(lights)
    for s in geo + lights:
        t = s.rsplit("|", 1)[0]
        if t:
            shapes[s] = {"transform": t, "light": s in light_set}
    start = rs.getVisibleRenderLayer()
    layers = list(rs.getRenderLayers())
    reading = {"layers": [], "shapes": shapes, "cells": {}}
    undo = cmds.undoInfo(q=True, state=True)
    cmds.undoInfo(stateWithoutFlush=False)
    try:
        rs.switchToLayer(rs.getDefaultRenderLayer())
        base = dict((s, _shader_of(s)[0]) for s in shapes if not shapes[s]["light"])
        for i, layer in enumerate(layers):
            if progress:
                progress(i, len(layers), layer.name())
            rs.switchToLayer(layer)
            cur = cmds.editRenderLayerGlobals(q=True, currentRenderLayer=True)
            members = set(cmds.editRenderLayerMembers(cur, q=True, fullNames=True) or [])
            hidden = {}

            def is_hidden(t):
                if t not in hidden:
                    hidden[t] = not _get(cmds, t + ".visibility", True) or not _get(cmds, t + ".lodVisibility", True)
                return hidden[t]
            cells = {}
            for s, info in shapes.items():
                t = info["transform"]
                chain = _parents(t) + [t]
                a = {"light": info["light"],
                     "member": s in members or any(p in members for p in chain),
                     "hidden": any(is_hidden(p) for p in chain),
                     "vis": _get(cmds, s + ".visibility", True)}
                if not info["light"]:
                    a["prim"] = _get(cmds, s + ".primaryVisibility", True)
                    a["casts"] = _get(cmds, s + ".castsShadows", True)
                    a["matte"] = _get(cmds, s + ".aiMatte", False)
                    a["shader"], a["shader_type"] = _shader_of(s)
                    a["base_shader"] = base.get(s, u"")
                cells[s] = list(shape_state(a))
            reading["cells"][layer.name()] = cells
            reading["layers"].append({"name": layer.name(), "renderable": bool(layer.isRenderable()),
                                      "visible": layer.name() == start.name()})
    finally:
        try:
            rs.switchToLayer(start)
        finally:
            cmds.undoInfo(stateWithoutFlush=undo)
    return reading


def _find(rs, name):
    for layer in rs.getRenderLayers():
        if layer.name() == name:
            return layer
    return None


def _add_members(col, nodes):
    sel = col.getSelector()
    try:
        sel.staticSelection.add(list(nodes))       # API 2022 (StaticSelection.add)
        return
    except AttributeError:
        pass
    sel.setStaticSelection("\n".join(nodes))       # dépréciée, versions anciennes


def _template(node, attr, light=False):
    """Une shape sous node qui porte l'attribut : modèle de l'override."""
    cmds = _cmds()
    kids = [node] if cmds.objectType(node, isAType="shape") else []
    kids += cmds.listRelatives(node, allDescendents=True, fullPath=True, type="shape") or []
    for s in kids:
        try:
            if cmds.getAttr(s + ".intermediateObject"):
                continue
        except Exception:
            pass
        is_light = cmds.nodeType(s) in LIGHT_TYPES or cmds.objectType(s, isAType="light")
        if is_light == light and cmds.attributeQuery(attr, node=s, exists=True):
            return s
    return None


def shared_shader(name):
    """aiShadowMatte (attrape-ombres) ou aiStandardSurface gris (clay), créés une fois, réglables ensuite."""
    cmds = _cmds()
    if not cmds.objExists(name):
        if name == CATCHER:
            cmds.shadingNode("aiShadowMatte", asShader=True, name=name)
        else:
            cmds.shadingNode("aiStandardSurface", asShader=True, name=name)
            cmds.setAttr(name + ".baseColor", 0.5, 0.5, 0.5, type="double3")
            cmds.setAttr(name + ".specular", 0.3)
            cmds.setAttr(name + ".specularRoughness", 0.55)
    return name


def _existing(layer):
    """{noeud: état} des collections JTB_ déjà dans le layer, et la liste de ces collections."""
    cmds = _cmds()
    found, cols = {}, []
    for col in list(layer.getCollections()):
        st = parse_collection(col.name())
        if not st:
            continue
        cols.append(col)
        try:
            nodes = list(col.getSelector().staticSelection.asList())
        except Exception:
            nodes = []
        for n in nodes:
            full = cmds.ls(n, long=True) or []
            if full:
                found[full[0]] = st
    return found, cols


def _write(layer, item, problems):
    import maya.app.renderSetup.model.selector as selector
    import maya.app.renderSetup.model.typeIDs as typeIDs
    name, node = item["name"], item["node"]
    col = layer.createCollection(name)
    _add_members(col, [node])
    if item["overrides"]:
        sub = col.createCollection(name + "_shapes")
        sub.getSelector().setFilterType(selector.Filters.kShapes)
        for attr, value in item["overrides"]:
            tpl = _template(node, attr)
            if not tpl:
                continue                                  # aiMatte absent (MtoA non chargé) : sauté
            try:
                sub.createAbsoluteOverride(tpl, attr).setAttrValue(value)
            except Exception as e:  # noqa
                problems.append(u"%s : %s non écrit (%s)" % (name, attr, e))
        if item["shader"]:
            try:
                ov = sub.createOverride(name + "_shader", typeIDs.shaderOverride)
                ov.setShader(shared_shader(item["shader"]))
            except Exception as e:  # noqa
                problems.append(u"%s : shader non écrit (%s)" % (name, e))
    tpl = _template(node, "visibility", light=True)
    if tpl:
        lcol = col.createCollection(name + "_lights")
        lcol.getSelector().setFilterType(selector.Filters.kLights)
        try:
            lcol.createAbsoluteOverride(tpl, "visibility").setAttrValue(item["light_vis"])
        except Exception as e:  # noqa
            problems.append(u"%s : lumières non écrites (%s)" % (name, e))


def apply(table):
    """Écrit les changements. Retour : (layers touchés, problèmes). Un clic = un Ctrl+Z."""
    import maya.app.renderSetup.model.collection as collection
    from jerem_toolbox.core.maya_utils import undo_chunk
    rs = _rs()
    problems, done = [], []
    by_layer = {}
    for (layer, node) in table.pending():
        by_layer.setdefault(layer, {})[node] = table.edits[(layer, node)]
    lights = set(n for n in table.nodes if table.is_light_only(n))
    with undo_chunk("renderLayersApply"):
        for lname, edits in sorted(by_layer.items()):
            layer = _find(rs, lname)
            if layer is None:
                problems.append(u"%s : layer introuvable (renommé ?)" % lname)
                continue
            old, cols = _existing(layer)
            for col in cols:
                try:
                    layer.detachCollection(col)
                    collection.delete(col)
                except Exception as e:  # noqa
                    problems.append(u"%s : %s non retirée (%s)" % (lname, col.name(), e))
            for item in plan_layer(old, edits, lights):
                try:
                    _write(layer, item, problems)
                except Exception as e:  # noqa
                    problems.append(u"%s : %s non créée (%s)" % (lname, item["name"], e))
            done.append(lname)
    return done, problems


def forget(lname):
    """Retire les collections JTB_ d'un layer (tes collections restent)."""
    import maya.app.renderSetup.model.collection as collection
    from jerem_toolbox.core.maya_utils import undo_chunk
    layer = _find(_rs(), lname)
    if layer is None:
        return 0
    _old, cols = _existing(layer)
    with undo_chunk("renderLayersForget"):
        for col in cols:
            layer.detachCollection(col)
            collection.delete(col)
    return len(cols)


def create_layer(name, start, roots, lights_only=()):
    """Nouveau layer à TON nom. start : empty / on / clay / matte (les groupes du haut, lumières allumées)."""
    from jerem_toolbox.core.maya_utils import undo_chunk
    rs = _rs()
    if _find(rs, name) is not None:
        return False, [u"Le layer %s existe déjà." % name]
    problems = []
    with undo_chunk("renderLayersNew"):
        layer = rs.createRenderLayer(name)
        if start != "empty":
            edits = dict((r, "on" if r in lights_only else start) for r in roots)
            for item in plan_layer({}, edits, set(lights_only)):
                try:
                    _write(layer, item, problems)
                except Exception as e:  # noqa
                    problems.append(u"%s : %s" % (item["name"], e))
    return True, problems


def delete_layer(name):
    import maya.app.renderSetup.model.renderLayer as renderLayer
    from jerem_toolbox.core.maya_utils import undo_chunk
    rs = _rs()
    layer = _find(rs, name)
    if layer is None:
        return False
    with undo_chunk("renderLayersDelete"):
        if rs.getVisibleRenderLayer().name() == name:
            rs.switchToLayer(rs.getDefaultRenderLayer())
        rs.detachRenderLayer(layer)
        renderLayer.delete(layer)
    return True


def set_renderable(name, on):
    layer = _find(_rs(), name)
    if layer is not None:
        layer.setRenderable(bool(on))


def switch(name):
    rs = _rs()
    layer = _find(rs, name) if name else rs.getDefaultRenderLayer()
    if layer is not None:
        rs.switchToLayer(layer)
    return layer is not None


def select_nodes(table, node):
    cmds = _cmds()
    nodes = [n for n in ([node] if node else []) if cmds.objExists(n)]
    if nodes:
        cmds.select(nodes, replace=True)


# =========================================================================== fenêtre
def show():
    """Fenêtre Toolbox (v0.24). L'ancienne version (Render Passes v0.22) reste dans ⋯."""
    from jerem_toolbox.core.qt import QtCore, QtGui, QtWidgets
    from jerem_toolbox.ui import style
    from jerem_toolbox.ui.widgets import ToolDialog, big_button, button, label

    NODE = QtCore.Qt.UserRole

    class Delegate(QtWidgets.QStyledItemDelegate):
        def __init__(self, win):
            super(Delegate, self).__init__(win)
            self.win = win

        def paint(self, painter, option, index):
            if index.column() == 0:
                return super(Delegate, self).paint(painter, option, index)
            t = self.win.table
            node = index.sibling(index.row(), 0).data(NODE)
            if t is None or not node or index.column() - 1 >= len(t.layers):
                return
            layer = t.layers[index.column() - 1]
            st, counts, changed, notes = t.cell(layer, node)
            r = option.rect.adjusted(4, 3, -4, -3)
            painter.save()
            painter.setRenderHint(QtGui.QPainter.Antialiasing)
            if option.state & QtWidgets.QStyle.State_Selected:
                painter.fillRect(option.rect, QtGui.QColor(style.C["card_hover"]))
            col = QtGui.QColor(INFO[st][2])
            fill = QtGui.QColor(col)
            fill.setAlpha(60 if st != "off" else 25)
            painter.setBrush(fill)
            pen = QtGui.QPen(QtGui.QColor(style.C["accent"]) if changed else col)
            pen.setWidthF(2.0 if changed else 1.0)
            if changed:
                pen.setStyle(QtCore.Qt.DashLine)
            painter.setPen(pen)
            painter.drawRoundedRect(r, 6, 6)
            painter.setPen(QtGui.QColor(style.C["text"] if st != "off" else style.C["text_faint"]))
            mixed = len([k for k, v in counts.items() if v]) > 1
            txt = u"%s %s%s" % (INFO[st][1], INFO[st][0], u" +" if mixed else u"")
            painter.drawText(r, QtCore.Qt.AlignCenter, txt)
            if notes:
                painter.setBrush(QtGui.QColor("#E5A54B"))
                painter.setPen(QtCore.Qt.NoPen)
                painter.drawEllipse(QtCore.QPointF(r.right() - 6, r.top() + 6), 3, 3)
            painter.restore()

        def sizeHint(self, option, index):
            s = super(Delegate, self).sizeHint(option, index)
            return QtCore.QSize(max(s.width(), 110), 30)

    class Win(ToolDialog):
        TOOL_ID = "render_passes"
        DEFAULT_SIZE = (900, 640)

        def build(self, layout):
            self.table = None
            top = QtWidgets.QHBoxLayout()
            self.summary = label(u"", "h2", wrap=False)
            top.addWidget(self.summary, 1)
            self.flt = QtWidgets.QLineEdit()
            self.flt.setPlaceholderText(u"Filtrer les objets…")
            self.flt.setFixedWidth(170)
            self.flt.textChanged.connect(self._filter)
            top.addWidget(self.flt)
            top.addWidget(button(u"Ma sélection", self._show_selection, kind="flat",
                                 tip=u"Déplie le tableau jusqu'aux objets sélectionnés dans Maya."))
            top.addWidget(button(u"↻ Relire", self._read, kind="flat",
                                 tip=u"Relit tes layers tels que Maya les rend (chaque layer est affiché un "
                                     u"instant, puis l'outil revient sur ton layer)."))
            top.addWidget(button(u"+ Layer", self._new_layer, kind="primary"))
            layout.addLayout(top)

            self.tree = QtWidgets.QTreeWidget()
            self.tree.setItemDelegate(Delegate(self))
            self.tree.setSelectionMode(QtWidgets.QAbstractItemView.ExtendedSelection)
            self.tree.setUniformRowHeights(True)
            self.tree.setMouseTracking(True)
            self.tree.itemClicked.connect(self._clicked)
            self.tree.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
            self.tree.customContextMenuRequested.connect(self._cell_menu)
            self.tree.itemExpanded.connect(self._expand)
            h = self.tree.header()
            h.setSectionsClickable(True)
            h.sectionClicked.connect(self._header_clicked)
            h.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
            h.customContextMenuRequested.connect(self._layer_menu)
            self.tree.viewport().installEventFilter(self)
            self.tree.installEventFilter(self)
            layout.addWidget(self.tree, 1)

            leg = QtWidgets.QHBoxLayout()
            leg.setSpacing(12)
            for i, st in enumerate(STATES):
                lb = label(u"<span style='color:%s'>%s</span> %s <span style='color:%s'>(%d)</span>"
                           % (INFO[st][2], INFO[st][1], INFO[st][0], style.C["text_faint"], i + 1), "faint", wrap=False)
                lb.setToolTip(INFO[st][3])
                leg.addWidget(lb)
            leg.addStretch(1)
            leg.addWidget(label(u"clic = suivant · clic droit = choisir · « + » = mélangé · "
                                u"<span style='color:#E5A54B'>●</span> = autre shader", "faint", wrap=False))
            layout.addLayout(leg)

            bot = QtWidgets.QHBoxLayout()
            self.undo_btn = button(u"Annuler mes changements", self._revert, kind="flat")
            bot.addWidget(self.undo_btn)
            self.apply_btn = big_button(u"APPLIQUER", self._apply,
                                        tip=u"Écrit les cases ✎ dans tes layers (collections JTB_ à la fin, tes "
                                            u"collections ne bougent pas), puis relit et vérifie. Un clic = un Ctrl+Z.")
            bot.addWidget(self.apply_btn, 1)
            layout.addLayout(bot)
            self.add_more(u"Copier ce que l'outil lit (diagnostic)", self._diagnostic)
            self.add_more(u"Ancienne version (Render Passes v0.22)", self._old, separator=True)
            QtCore.QTimer.singleShot(0, self._read)

        # ---------------------------------------------------------------- données
        def load(self, reading):
            self.table = Table(reading)
            self._rebuild()

        def _read(self):
            QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.WaitCursor)
            try:
                reading = read_scene(lambda i, n, name: self.status(u"Lecture %d/%d : %s…" % (i + 1, n, name)))
            except ImportError:
                self.status(u"Render Setup indisponible (Maya 2017+ requis).", "error")
                return
            except Exception as e:
                self.status(u"Lecture impossible : %s" % e, "error")
                return
            finally:
                QtWidgets.QApplication.restoreOverrideCursor()
            keep = dict(self.table.edits) if self.table else {}
            self.load(reading)
            self.table.edits = dict((k, v) for k, v in keep.items() if k[0] in self.table.layers
                                    and k[1] in self.table.nodes)
            self.table._cache = {}
            self._refresh()
            self.status(u"%d layer(s) lu(s) tels que Maya les rend." % len(self.table.layers), "ok")

        def _rebuild(self):
            t = self.table
            self.tree.clear()
            self.tree.setColumnCount(1 + len(t.layers))
            heads = [u"Objet"]
            for l in t.reading["layers"]:
                mark = u"● " if l.get("visible") else u""
                heads.append(mark + l["name"] + (u"  ⏸" if not l.get("renderable", True) else u""))
            self.tree.setHeaderLabels(heads)
            for i, l in enumerate(t.reading["layers"]):
                it = self.tree.headerItem()
                it.setToolTip(i + 1, u"%s\nclic = l'afficher dans Maya · clic droit = options du layer%s"
                              % (l["name"], u"\n⏸ non rendu (renderable coupé)" if not l.get("renderable", True)
                                 else u""))
            self.tree.setColumnWidth(0, 240)
            for c in range(1, len(heads)):
                self.tree.setColumnWidth(c, 130)
            for r in t.roots:
                self.tree.addTopLevelItem(self._item(r))
            if not t.layers:
                self.summary.setText(u"Aucun render layer : + Layer pour en créer un")
            self._refresh()

        def _item(self, node):
            n = self.table.nodes[node]
            it = QtWidgets.QTreeWidgetItem([n["name"]])
            it.setData(0, NODE, node)
            it.setToolTip(0, node)
            if n["children"]:
                it.addChild(QtWidgets.QTreeWidgetItem([u"…"]))      # rempli au dépliage
            return it

        def _expand(self, it):
            if it.childCount() == 1 and it.child(0).data(0, NODE) is None:
                it.takeChild(0)
                for c in self.table.nodes[it.data(0, NODE)]["children"]:
                    it.addChild(self._item(c))
                self._filter(self.flt.text())

        def _refresh(self):
            t = self.table
            n = len(t.pending()) if t else 0
            self.apply_btn.setText(u"APPLIQUER  (✎ %d)" % n if n else u"APPLIQUER")
            self.apply_btn.setEnabled(bool(n))
            self.undo_btn.setEnabled(bool(n))
            if t and t.layers:
                vis = [l["name"] for l in t.reading["layers"] if l.get("visible")]
                self.summary.setText(u"%d layer(s) · affiché dans Maya : %s" % (len(t.layers), vis[0] if vis
                                                                                 else u"masterLayer"))
            self.tree.viewport().update()

        # ---------------------------------------------------------------- cases
        def _targets(self, item):
            sel = self.tree.selectedItems()
            items = sel if item in sel else [item]
            return [i.data(0, NODE) for i in items if i.data(0, NODE)]

        def _clicked(self, item, col):
            if col < 1 or not self.table or not item.data(0, NODE):
                return
            layer = self.table.layers[col - 1]
            nodes = self._targets(item)
            st = self.table.cycle(layer, nodes[0])
            for n in nodes[1:]:
                self.table.set(layer, n, st if (st in LIGHT_STATES or not self.table.is_light_only(n)) else "on")
            self._refresh()

        def _cell_menu(self, pos):
            item = self.tree.itemAt(pos)
            col = self.tree.columnAt(pos.x())
            if item is None or not item.data(0, NODE) or not self.table:
                return
            m = QtWidgets.QMenu(self)
            if col >= 1:
                layer = self.table.layers[col - 1]
                nodes = self._targets(item)
                seq = LIGHT_STATES if all(self.table.is_light_only(n) for n in nodes) else STATES
                for i, st in enumerate(seq):
                    a = m.addAction(u"%s  %s   (%d)" % (INFO[st][1], INFO[st][0], STATES.index(st) + 1))
                    a.triggered.connect(lambda *_a, st=st, nodes=nodes, layer=layer: self._set(layer, nodes, st))
                m.addSeparator()
                m.addAction(u"Même état dans tous les layers", lambda: self._same_everywhere(item, col))
            m.addAction(u"Sélectionner dans Maya", lambda: select_nodes(self.table, item.data(0, NODE)))
            st, counts, _c, notes = self.table.cell(self.table.layers[col - 1], item.data(0, NODE)) \
                if col >= 1 else (None, {}, False, [])
            if counts and len(counts) > 1:
                m.addSeparator()
                for k in STATES:
                    if counts.get(k):
                        m.addAction(u"%d × %s" % (counts[k], INFO[k][0])).setEnabled(False)
            for n in notes:
                m.addAction(n).setEnabled(False)
            m.exec_(self.tree.viewport().mapToGlobal(pos))

        def _set(self, layer, nodes, st):
            for n in nodes:
                self.table.set(layer, n, st if (st in LIGHT_STATES or not self.table.is_light_only(n)) else "on")
            self._refresh()

        def _same_everywhere(self, item, col):
            layer = self.table.layers[col - 1]
            for n in self._targets(item):
                st = self.table.cell(layer, n)[0]
                for other in self.table.layers:
                    if other != layer:
                        self.table.set(other, n, st)
            self._refresh()

        def eventFilter(self, obj, ev):
            if ev.type() == QtCore.QEvent.KeyPress and self.table:
                k = ev.key()
                if QtCore.Qt.Key_1 <= k <= QtCore.Qt.Key_6:
                    col = self.tree.currentColumn()
                    item = self.tree.currentItem()
                    if col >= 1 and item is not None:
                        self._set(self.table.layers[col - 1], self._targets(item), STATES[k - QtCore.Qt.Key_1])
                        return True
            if ev.type() == QtCore.QEvent.ToolTip and obj is self.tree.viewport() and self.table:
                item = self.tree.itemAt(ev.pos())
                col = self.tree.columnAt(ev.pos().x())
                if item is not None and col >= 1 and item.data(0, NODE):
                    st, counts, changed, notes = self.table.cell(self.table.layers[col - 1], item.data(0, NODE))
                    lines = [u"%s %s : %s" % (INFO[st][1], INFO[st][0], INFO[st][3])]
                    if len(counts) > 1:
                        lines.append(u"mélangé : " + u", ".join(u"%d %s" % (counts[k], INFO[k][0].lower())
                                                                for k in STATES if counts.get(k)))
                    lines += notes
                    if changed:
                        lines.append(u"✎ changé ici, pas encore écrit (APPLIQUER)")
                    QtWidgets.QToolTip.showText(ev.globalPos(), u"\n".join(lines), self.tree)
                    return True
            return super(Win, self).eventFilter(obj, ev)

        # ---------------------------------------------------------------- layers
        def _header_clicked(self, col):
            if col < 1 or not self.table:
                return
            name = self.table.layers[col - 1]
            try:
                switch(name)
            except Exception as e:
                self.status(u"Impossible d'afficher %s : %s" % (name, e), "error")
                return
            for l in self.table.reading["layers"]:
                l["visible"] = l["name"] == name
            self._rebuild_headers()
            self.status(u"%s affiché dans Maya." % name, "ok")

        def _rebuild_headers(self):
            it = self.tree.headerItem()
            for i, l in enumerate(self.table.reading["layers"]):
                it.setText(i + 1, (u"● " if l.get("visible") else u"") + l["name"]
                           + (u"  ⏸" if not l.get("renderable", True) else u""))
            self._refresh()

        def _layer_menu(self, pos):
            col = self.tree.header().logicalIndexAt(pos)
            if col < 1 or not self.table:
                return
            info = self.table.reading["layers"][col - 1]
            name = info["name"]
            m = QtWidgets.QMenu(self)
            m.addAction(u"Afficher dans Maya", lambda: self._header_clicked(col))
            a = m.addAction(u"Rendu (renderable)")
            a.setCheckable(True)
            a.setChecked(bool(info.get("renderable", True)))
            a.toggled.connect(lambda on: self._renderable(col, on))
            m.addSeparator()
            n = len(self.table.pending(name))
            m.addAction(u"Annuler mes changements de ce layer (%d)" % n,
                        lambda: (self.table.revert(name), self._refresh())).setEnabled(bool(n))
            m.addAction(u"Retirer les collections JTB_ de ce layer", lambda: self._forget(name))
            m.addSeparator()
            m.addAction(u"Supprimer ce layer…", lambda: self._delete(name))
            m.exec_(self.tree.header().mapToGlobal(pos))

        def _renderable(self, col, on):
            info = self.table.reading["layers"][col - 1]
            try:
                set_renderable(info["name"], on)
                info["renderable"] = bool(on)
                self._rebuild_headers()
            except Exception as e:
                self.status(u"Erreur : %s" % e, "error")

        def _forget(self, name):
            try:
                n = forget(name)
            except Exception as e:
                self.status(u"Erreur : %s" % e, "error")
                return
            self.status(u"%d collection(s) JTB_ retirée(s) de %s. Ctrl+Z pour annuler." % (n, name), "ok")
            self._read()

        def _delete(self, name):
            r = QtWidgets.QMessageBox.question(self, TOOL, u"Supprimer le layer %s ?\n(Ctrl+Z annule)" % name)
            if r != QtWidgets.QMessageBox.Yes:
                return
            try:
                delete_layer(name)
            except Exception as e:
                self.status(u"Erreur : %s" % e, "error")
                return
            self._read()

        def _new_layer(self):
            d = QtWidgets.QDialog(self)
            d.setWindowTitle(u"Nouveau render layer")
            f = QtWidgets.QFormLayout(d)
            name = QtWidgets.QLineEdit()
            name.setPlaceholderText(u"le nom que tu veux")
            start = QtWidgets.QComboBox()
            start.setMinimumHeight(30)
            for key, text in STARTS:
                start.addItem(text, key)
            f.addRow(u"Nom", name)
            f.addRow(u"Départ", start)
            bb = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
            bb.accepted.connect(d.accept)
            bb.rejected.connect(d.reject)
            f.addRow(bb)
            if d.exec_() != QtWidgets.QDialog.Accepted:
                return
            n = re.sub(r"[^A-Za-z0-9_]", "_", name.text().strip())
            if not n:
                self.status(u"Donne un nom au layer.", "warn")
                return
            t = self.table
            roots = list(t.roots) if t else []
            lights = [r for r in roots if t and t.is_light_only(r)]
            try:
                ok, problems = create_layer(n, start.currentData(), roots, lights)
            except Exception as e:
                self.status(u"Erreur : %s" % e, "error")
                return
            if not ok:
                self.status(problems[0], "warn")
                return
            self._read()
            if problems:
                self._report(problems)

        # ---------------------------------------------------------------- appliquer
        def _apply(self):
            t = self.table
            if not t or not t.pending():
                return
            layers = sorted(set(k[0] for k in t.pending()))
            r = QtWidgets.QMessageBox.question(
                self, TOOL, u"Écrire %d changement(s) dans : %s ?\n\nTes collections ne bougent pas : l'outil ajoute "
                            u"des collections JTB_ à la fin des layers. Ctrl+Z annule tout."
                % (len(t.pending()), u", ".join(layers)))
            if r != QtWidgets.QMessageBox.Yes:
                return
            try:
                done, problems = apply(t)
            except Exception as e:
                self.status(u"Erreur : %s" % e, "error")
                return
            wanted = t
            self.table = None
            self._read()
            if self.table is None:
                return
            bad = wanted.mismatches(self.table)
            if bad:
                problems.append(u"%d case(s) relue(s) autrement qu'écrite(s) :" % len(bad))
                problems += [u"   %s / %s" % (l, n.split("|")[-1]) for l, n in bad[:20]]
                for k in bad:                       # restent en ✎ pour réessayer
                    self.table.edits[k] = wanted.edits[k]
                self.table._cache = {}
                self._refresh()
            if problems:
                self._report(problems)
                self.status(u"Écrit dans %d layer(s), avec des soucis (détail affiché)." % len(done), "warn")
            else:
                self.status(u"Écrit et vérifié dans %d layer(s). Ctrl+Z annule." % len(done), "ok")

        def _report(self, lines):
            print(u"[%s]\n  %s" % (TOOL, u"\n  ".join(lines)))
            QtWidgets.QMessageBox.information(self, TOOL, u"\n".join(lines[:30]))

        def _revert(self):
            if self.table:
                self.table.revert()
                self._refresh()

        # ---------------------------------------------------------------- divers
        def _filter(self, text=u""):
            txt = (text or u"").strip().lower()

            def walk(it):
                vis_child = False
                for i in range(it.childCount()):
                    vis_child = walk(it.child(i)) or vis_child
                node = it.data(0, NODE) or u""
                vis = not txt or txt in node.split("|")[-1].lower() or vis_child
                it.setHidden(not vis)
                return vis
            for i in range(self.tree.topLevelItemCount()):
                walk(self.tree.topLevelItem(i))

        def _show_selection(self):
            try:
                sel = _cmds().ls(sl=True, long=True) or []
            except Exception:
                sel = []
            if not sel or not self.table:
                self.status(u"Sélectionne des objets dans Maya.", "warn")
                return
            first = None
            for s in sel:
                chain = [p for p in _parents(s) + [s] if p in self.table.nodes]
                parent = None
                for p in chain:
                    it = self._find_item(p, parent)
                    if it is None:
                        break
                    it.setExpanded(True)
                    parent = it
                if parent is not None:
                    parent.setSelected(True)
                    first = first or parent
            if first is not None:
                self.tree.scrollToItem(first)

        def _find_item(self, node, parent):
            items = ([parent.child(i) for i in range(parent.childCount())] if parent is not None
                     else [self.tree.topLevelItem(i) for i in range(self.tree.topLevelItemCount())])
            for it in items:
                if it.data(0, NODE) == node:
                    return it
            return None

        def _diagnostic(self):
            t = self.table
            if not t:
                return
            lines = [u"%s : ce que l'outil lit (valeurs appliquées par Maya)" % TOOL]
            for l in t.reading["layers"]:
                lines.append(u"\n[%s]%s" % (l["name"], u" (non rendu)" if not l.get("renderable", True) else u""))
                for r in t.roots:
                    st, counts, _c, notes = t.cell(l["name"], r)
                    lines.append(u"  %-30s %s %s" % (r.split("|")[-1], INFO[st][0],
                                                     u", ".join(u"%d %s" % (counts[k], k) for k in STATES
                                                                if counts.get(k))))
            txt = u"\n".join(lines)
            print(txt)
            QtWidgets.QApplication.clipboard().setText(txt)
            self.status(u"Diagnostic copié (et dans le Script Editor).", "ok")

        def _old(self):
            from jerem_toolbox.tools.lighting import render_passes
            render_passes.show()

    return Win.launch()
