# -*- coding: utf-8 -*-
"""
Quick Sets - des sélections mémorisées, rappelées en UN clic (objets OU faces / arêtes / sommets).

    Barre « SETS » de la toolbox (toujours visible) :
        [+]           crée un set depuis la sélection (nom deviné, couleur auto)
        clic          sélectionne le set          Shift+clic  ajoute à la sélection
        Ctrl+clic     retire de la sélection      double-clic renommer
        Alt+clic      ajoute la sélection AU set  clic molette supprime le set (Ctrl+Z)
        clic droit    ajouter / retirer la sélection, renommer, couleur, isoler,
                      cacher / montrer, supprimer le set (jamais son contenu)
    Fenêtre « Quick Sets » : tous les sets en grandes pastilles, recherche, mêmes gestes.

Ce sont de vrais objectSets Maya (sauvés dans la scène, visibles dans l'Outliner), marqués
jtbQuickSet. Les « Quick Select Sets » créés avec Maya apparaissent aussi.
Un clic qui modifie la scène = un Ctrl+Z.
"""
from __future__ import print_function

import os
import re

TOOL = "Quick Sets"
MARK = "jtbQuickSet"
COLOR = "jtbSetColor"
PALETTE = ["#4FC1A6", "#61AFEF", "#E5A54B", "#C678DD", "#E06C75", "#98C379", "#D19A66", "#56B6C2",
           "#F0C060", "#BE5046"]


# =========================================================================== pur (testé)
def guess_name(items):
    """Nom de set deviné depuis la sélection : préfixe commun, sinon le 1er objet ; faces -> _faces."""
    if not items:
        return u"Set"
    nodes, comp = [], u""
    for it in items:
        node, _sep, rest = it.partition(".")
        nodes.append(node.split("|")[-1].split(":")[-1])
        if rest and not comp:
            comp = {"f": u"faces", "e": u"aretes", "vtx": u"sommets", "map": u"uv"}.get(rest.split("[")[0], u"")
    uniq = sorted(set(nodes))
    pre = os.path.commonprefix(uniq) if len(uniq) > 1 else uniq[0]
    pre = re.sub(r"[_\-]*\d*$", "", pre).strip("_- ") or re.sub(r"[_\-]*\d*$", "", uniq[0]) or u"Set"
    for suf in ("_mesh", "_grp", "_geo", "_MESH", "_GRP", "_GEO"):
        if pre.endswith(suf):
            pre = pre[:-len(suf)]
    name = pre + (u"_" + comp if comp else u"")
    return re.sub(r"[^A-Za-z0-9_]+", "_", name).strip("_") or u"Set"


def next_color(used):
    """Couleur de palette la moins utilisée (les sets restent distincts à l'oeil)."""
    counts = [(list(used).count(c), i, c) for i, c in enumerate(PALETTE)]
    return min(counts)[2]


def short(set_name):
    """Libellé de pastille : sans namespace ni suffixe _set."""
    s = set_name.split(":")[-1]
    return s[:-4] if s.lower().endswith("_set") else s


# =========================================================================== Maya
def _is_quick(s):
    import maya.cmds as cmds
    if cmds.attributeQuery(MARK, node=s, exists=True):
        return True
    try:
        return cmds.sets(s, query=True, text=True) == "gCharacterSet"     # Quick Select Set de Maya
    except RuntimeError:
        return False


def list_sets():
    """[dict(name, label, color, count, components)] des quick sets de la scène, dans l'ordre de création."""
    import maya.cmds as cmds
    out = []
    for s in cmds.ls(type="objectSet") or []:
        if cmds.nodeType(s) != "objectSet" or not _is_quick(s):
            continue
        members = cmds.sets(s, query=True) or []
        col = cmds.getAttr(s + "." + COLOR) if cmds.attributeQuery(COLOR, node=s, exists=True) else ""
        out.append({"name": s, "label": short(s), "color": col or PALETTE[len(out) % len(PALETTE)],
                    "count": len(cmds.ls(members, flatten=True) or []),
                    "components": any("." in m for m in members)})
    return out


def _mark(s, color):
    import maya.cmds as cmds
    if not cmds.attributeQuery(MARK, node=s, exists=True):
        cmds.addAttr(s, longName=MARK, attributeType="bool", defaultValue=True)
    if not cmds.attributeQuery(COLOR, node=s, exists=True):
        cmds.addAttr(s, longName=COLOR, dataType="string")
    cmds.setAttr(s + "." + COLOR, color, type="string")


def create(name=None, items=None, color=None):
    """Nouveau set depuis la sélection (ou items). Retourne son nom, ou None si rien n'est sélectionné."""
    import maya.cmds as cmds
    from jerem_toolbox.core.maya_utils import undo_chunk, warn
    items = items if items is not None else (cmds.ls(selection=True, long=True, flatten=False) or [])
    if not items:
        warn(u"Sélectionne d'abord des objets ou des faces, puis [+].", TOOL)
        return None
    name = name or guess_name(items) + u"_set"
    color = color or next_color([d["color"] for d in list_sets()])
    with undo_chunk("quickSetCreate"):
        s = cmds.sets(items, name=name)
        _mark(s, color)
    return s


def select(set_name, mode="replace"):
    """mode : replace | add | remove. Les composants passent le viewport en mode composant."""
    import maya.cmds as cmds
    members = cmds.sets(set_name, query=True) or []
    members = [m for m in members if cmds.objExists(m.split(".")[0])]
    if not members:
        if mode == "replace":
            cmds.select(clear=True)
        return 0
    if mode == "add":
        cmds.select(members, add=True)
    elif mode == "remove":
        cmds.select(members, deselect=True)
    else:
        cmds.select(members, replace=True)
    if any("." in m for m in members) and mode != "remove":
        try:
            cmds.hilite(list({m.split(".")[0] for m in members if "." in m}))
            cmds.selectMode(component=True)
        except RuntimeError:
            pass
    return len(cmds.ls(members, flatten=True) or [])


def add_selection(set_name):
    import maya.cmds as cmds
    from jerem_toolbox.core.maya_utils import undo_chunk
    sel = cmds.ls(selection=True, long=True) or []
    if sel:
        with undo_chunk("quickSetAdd"):
            cmds.sets(sel, add=set_name)
    return len(sel)


def remove_selection(set_name):
    import maya.cmds as cmds
    from jerem_toolbox.core.maya_utils import undo_chunk
    sel = cmds.ls(selection=True, long=True) or []
    if sel:
        with undo_chunk("quickSetRemove"):
            cmds.sets(sel, remove=set_name)
    return len(sel)


def rename(set_name, new):
    import maya.cmds as cmds
    new = re.sub(r"[^A-Za-z0-9_]+", "_", new or "").strip("_")
    if not new:
        return set_name
    return cmds.rename(set_name, new if new.lower().endswith("_set") else new + "_set")


def set_color(set_name, color):
    from jerem_toolbox.core.maya_utils import undo_chunk
    with undo_chunk("quickSetColor"):
        _mark(set_name, color)


def delete(set_name):
    """Supprime le SET (pas son contenu)."""
    import maya.cmds as cmds
    from jerem_toolbox.core.maya_utils import undo_chunk
    with undo_chunk("quickSetDelete"):
        cmds.delete(set_name)


IGNORED = ("defaultLightSet", "defaultObjectSet", "initialShadingGroup", "initialParticleSE",
           "initialTextureBakeSet", "initialVertexBakeSet")


def adoptable():
    """Tes sets Maya qui ne sont pas encore dans la barre (ni sets de Maya, ni shading groups)."""
    import maya.cmds as cmds
    out = []
    for s in cmds.ls(type="objectSet") or []:
        if cmds.nodeType(s) != "objectSet" or s in IGNORED or _is_quick(s) or s.startswith("JTB_"):
            continue
        try:
            if cmds.sets(s, query=True, renderable=True) or cmds.listConnections(s, type="renderSetupLayer"):
                continue
        except Exception:
            pass
        out.append(s)
    return out


def adopt(names=None):
    """Met tes sets Maya existants dans la barre (couleur auto). Un clic = un Ctrl+Z."""
    from jerem_toolbox.core.maya_utils import undo_chunk
    names = adoptable() if names is None else names
    used = [d["color"] for d in list_sets()]
    with undo_chunk("quickSetAdopt"):
        for n in names:
            c = next_color(used)
            used.append(c)
            _mark(n, c)
    return len(names)


def isolate(set_name):
    import maya.cmds as cmds
    import maya.mel as mel
    select(set_name)
    panel = cmds.getPanel(withFocus=True)
    if not panel or cmds.getPanel(typeOf=panel) != "modelPanel":
        panels = [p for p in cmds.getPanel(visiblePanels=True) or [] if cmds.getPanel(typeOf=p) == "modelPanel"]
        panel = panels[0] if panels else None
    if panel:
        if cmds.isolateSelect(panel, query=True, state=True):
            cmds.isolateSelect(panel, state=0)
        else:
            mel.eval('enableIsolateSelect "%s" 1;' % panel)


def toggle_visibility(set_name):
    """Cache / montre les OBJETS du set (les composants ne se cachent pas)."""
    import maya.cmds as cmds
    from jerem_toolbox.core.maya_utils import undo_chunk
    objs = list({m.split(".")[0] for m in cmds.sets(set_name, query=True) or []})
    trs = []
    for o in objs:
        t = o if cmds.nodeType(o) == "transform" else (cmds.listRelatives(o, parent=True, fullPath=True) or [o])[0]
        trs.append(t)
    if not trs:
        return 0
    vis = not all(cmds.getAttr(t + ".visibility") for t in trs)
    with undo_chunk("quickSetVisibility"):
        for t in trs:
            try:
                cmds.setAttr(t + ".visibility", vis)
            except RuntimeError:
                pass
    return len(trs)


def select_by_index(i):
    """jerem_toolbox.run_set(1) : sélectionne le 1er set (raccourcis clavier perso)."""
    sets = list_sets()
    if 1 <= i <= len(sets):
        return select(sets[i - 1]["name"])
    return 0


def new_from_selection():
    """Action rapide (barre Plus, raccourci) : set depuis la sélection."""
    from jerem_toolbox.core.maya_utils import info
    s = create()
    if s:
        info(u"Set « %s » créé : un clic sur sa pastille (barre SETS) le resélectionne." % short(s), TOOL)
    return s


# =========================================================================== UI
def chip(data, owner):
    """Pastille d'un set : couleur, nom, nombre ; gestes (clic, Shift, Ctrl, double-clic, clic droit)."""
    from jerem_toolbox.core.qt import QtCore, QtWidgets

    class Chip(QtWidgets.QToolButton):
        def __init__(self):
            super(Chip, self).__init__()
            self.data = data
            self.setText(u"%s  %d" % (data["label"], data["count"]))
            self.setCursor(QtCore.Qt.PointingHandCursor)
            self.setToolTip(u"<b>%s</b>%s<br>Clic : sélectionner · Shift : ajouter · Ctrl : retirer<br>"
                            u"Alt+clic : ajouter la sélection AU set · Molette : supprimer le set<br>"
                            u"Double-clic : renommer · Clic droit : plus" % (
                                data["name"], u" (faces / composants)" if data["components"] else u""))
            from jerem_toolbox.ui.widgets import rgba
            c = data["color"]
            self.setStyleSheet(
                "QToolButton{background:%s;border:1px solid %s;border-radius:11px;color:#EDEDED;"
                "padding:3px 10px;font-weight:600;}"
                "QToolButton:hover{background:%s;}QToolButton:pressed{background:%s;}" % (
                    rgba(c, 0.16), c, rgba(c, 0.32), rgba(c, 0.5)))

        def mouseReleaseEvent(self, e):
            if e.button() == QtCore.Qt.LeftButton and self.rect().contains(e.pos()):
                mods = e.modifiers()
                if mods & QtCore.Qt.AltModifier:          # Alt+clic : la sélection rejoint le set
                    n = add_selection(self.data["name"])
                    owner.refresh()
                    owner.flash(u"%d ajouté(s) à %s" % (n, self.data["label"]) if n else
                                u"Sélectionne d'abord ce qu'il faut ajouter à %s" % self.data["label"])
                    return
                mode = "add" if mods & QtCore.Qt.ShiftModifier else "remove" if mods & QtCore.Qt.ControlModifier \
                    else "replace"
                n = select(self.data["name"], mode)
                owner.flash(u"%s : %s (%d)" % (self.data["label"], {"replace": u"sélectionné", "add": u"ajouté",
                                                                    "remove": u"retiré"}[mode], n))
            elif e.button() == QtCore.Qt.MiddleButton and self.rect().contains(e.pos()):
                delete(self.data["name"])                 # le set seulement, jamais son contenu
                owner.refresh()
                owner.flash(u"Set %s supprimé (Ctrl+Z le ramène)" % self.data["label"])
                return
            super(Chip, self).mouseReleaseEvent(e)

        def mouseDoubleClickEvent(self, e):
            owner.rename_set(self.data)

        def contextMenuEvent(self, e):
            owner.set_menu(self.data, e.globalPos())

    return Chip()


class SetsMixin(object):
    """Gestes communs à la barre SETS et à la fenêtre Quick Sets (owner.flash / refresh)."""

    def rename_set(self, data):
        from jerem_toolbox.core.qt import QtWidgets
        new, ok = QtWidgets.QInputDialog.getText(self, u"Renommer le set", u"Nom :", text=data["label"])
        if ok and new.strip():
            rename(data["name"], new.strip())
            self.refresh()

    def set_menu(self, data, pos):
        from jerem_toolbox.core.qt import QtWidgets, qexec
        m = QtWidgets.QMenu(self)
        m.addAction(u"Sélectionner", lambda: select(data["name"]))
        m.addAction(u"Ajouter la sélection au set", lambda: (add_selection(data["name"]), self.refresh()))
        m.addAction(u"Retirer la sélection du set", lambda: (remove_selection(data["name"]), self.refresh()))
        m.addSeparator()
        m.addAction(u"Isoler (viewport)", lambda: isolate(data["name"]))
        m.addAction(u"Cacher / montrer les objets", lambda: toggle_visibility(data["name"]))
        m.addSeparator()
        m.addAction(u"Renommer...", lambda: self.rename_set(data))
        col = m.addMenu(u"Couleur")
        for c in PALETTE:
            from jerem_toolbox.core.qt import QtGui
            pix = QtGui.QPixmap(12, 12)
            pix.fill(QtGui.QColor(c))
            col.addAction(QtGui.QIcon(pix), c, lambda c=c: (set_color(data["name"], c), self.refresh()))
        m.addSeparator()
        m.addAction(u"Supprimer le set (pas son contenu)", lambda: (delete(data["name"]), self.refresh()))
        qexec(m, pos)

    def create_set(self):
        s = create()
        if s:
            self.refresh()
            self.flash(u"Set « %s » créé" % short(s))

    def adopt_sets(self):
        n = adopt()
        self.refresh()
        self.flash(u"%d set(s) Maya ajouté(s) à la barre" % n if n else u"Aucun autre set Maya dans la scène")


def show():
    from jerem_toolbox.core.qt import QtCore, QtWidgets
    from jerem_toolbox.ui.widgets import ToolDialog, big_button, label

    class QuickSets(SetsMixin, ToolDialog):
        TOOL_ID = "quick_sets"
        DEFAULT_SIZE = (420, 400)

        def build(self, layout):
            layout.addWidget(big_button(u"+  NOUVEAU SET DEPUIS LA SÉLECTION", self.create_set,
                                        tip=u"Objets, groupes ou composants (faces, arêtes, sommets)."))
            self.filter = QtWidgets.QLineEdit()
            self.filter.setPlaceholderText(u"Filtrer les sets...")
            self.filter.textChanged.connect(lambda *_: self.refresh())
            layout.addWidget(self.filter)
            self.host = QtWidgets.QWidget()
            self.grid = QtWidgets.QGridLayout(self.host)
            self.grid.setSpacing(6)
            scroll = QtWidgets.QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
            scroll.setWidget(self.host)
            layout.addWidget(scroll, 1)
            layout.addWidget(label(u"Clic : sélectionner · Shift : ajouter · Ctrl : retirer · Alt : ajouter la "
                                   u"sélection au set · molette : supprimer · double-clic : renommer · clic droit : plus.",
                                   "faint"))
            self.add_more(u"Prendre mes sets Maya existants", self.adopt_sets,
                          tip=u"Les sets déjà dans la scène (Create > Sets) apparaissent dans la barre, couleur auto.")
            self._sig = None
            self._timer = QtCore.QTimer(self)
            self._timer.timeout.connect(self._poll)
            self._timer.start(1500)
            self.refresh()

        def flash(self, text):
            self.status(text, "ok")

        def _poll(self):
            try:
                sig = [(d["name"], d["count"], d["color"]) for d in list_sets()]
            except Exception:
                return
            if sig != self._sig:
                self.refresh()

        def refresh(self):
            while self.grid.count():
                w = self.grid.takeAt(0).widget()
                if w:
                    w.deleteLater()
            sets = list_sets()
            self._sig = [(d["name"], d["count"], d["color"]) for d in sets]
            f = self.filter.text().strip().lower()
            shown = [d for d in sets if not f or f in d["label"].lower()]
            for i, d in enumerate(shown):
                c = chip(d, self)
                c.setMinimumHeight(34)
                c.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
                self.grid.addWidget(c, i // 2, i % 2)
            self.grid.setRowStretch(len(shown) // 2 + 1, 1)
            if not sets:
                self.status(u"Aucun set : sélectionne des objets ou des faces, puis le gros bouton.", "info")

        def closeEvent(self, e):
            self._timer.stop()
            super(QuickSets, self).closeEvent(e)

    return QuickSets.launch()
