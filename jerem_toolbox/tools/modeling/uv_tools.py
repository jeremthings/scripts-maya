# -*- coding: utf-8 -*-
"""
UV Straighten - redresser, ranger, trier, verifier et transferer des UV en un clic.

    STRAIGHT UVs     chaque ile selectionnee est redressee : l'outil trouve tout seul
                     son grand cote (le plus long bord entre deux coins), le redresse
                     avec la commande native de Maya (texStraightenShell) puis oriente
                     l'ile a l'horizontale ou a la verticale. Marche sur les bandes
                     droites, courbes, en arc (ourlet de jupe, corniche, trottoir...).
    Rectify          redresse la RANGEE d'aretes que TU as selectionnee, le reste de
                     l'ile suit (Straighten Shell natif).
    Rotate 90 / 180  chaque ile tourne sur son propre centre.
    Arrange          range les iles dans le carre 0-1 sans chevauchement (u3dLayout).
    Sort             aligne les iles sur une ligne propre, de gauche a droite.
    Damier UV        8 motifs livres + texture perso + repetition ; retirable a l'identique.
    Transfert        UV d'un objet pilote (1er selectionne) vers tous les autres.

Selection acceptee : objets, faces, UV ou aretes. Un seul Ctrl+Z par clic.
"""
from __future__ import print_function

import glob
import json
import math
import os

import maya.api.OpenMaya as om
import maya.cmds as cmds
import maya.mel as mel

from jerem_toolbox import PACKAGE_DIR
from jerem_toolbox.core import prefs
from jerem_toolbox.core.maya_utils import info, mesh_shapes, short_name, undo_chunk, warn

TOOL = "UV Straighten"
CHECKER_DIR = os.path.join(PACKAGE_DIR, "resources", "uv_checkers")
CHECKER_MAT = "JTB_UVChecker_MAT"
CHECKER_BACKUP = "JTB_UVChecker_backup"


# =========================================================================== selection
def _fn(shape):
    sl = om.MSelectionList()
    sl.add(shape)
    return om.MFnMesh(sl.getDagPath(0))


def selection_shells():
    """{shape: set(shell_id)} d'apres la selection (objets, faces, UV, aretes)."""
    sel = cmds.ls(selection=True, long=True, flatten=False) or []
    out = {}
    objects = [s for s in sel if "." not in s]
    comps = [s for s in sel if "." in s]
    for obj in objects:
        for sh in mesh_shapes(obj):
            fn = _fn(sh)
            n, _ids = fn.getUvShellsIds()
            out.setdefault(sh, set()).update(range(n))
    if comps:
        uvs = cmds.ls(cmds.polyListComponentConversion(comps, toUV=True) or [], flatten=True, long=True) or []
        for uv in uvs:
            node, idx = uv.split(".map[")
            idx = int(idx.rstrip("]"))
            shape = node if cmds.nodeType(node) == "mesh" else (mesh_shapes(node) or [node])[0]
            fn = _fn(shape)
            _n, ids = fn.getUvShellsIds()
            out.setdefault(shape, set()).add(ids[idx])
    return out


def shell_uvs(shape, shell_id):
    fn = _fn(shape)
    _n, ids = fn.getUvShellsIds()
    return [i for i, s in enumerate(ids) if s == shell_id]


def _uv_names(shape, indices):
    return ["%s.map[%d]" % (shape, i) for i in indices]


def _bbox(shape, indices):
    us, vs = _fn(shape).getUVs()
    u = [us[i] for i in indices]
    v = [vs[i] for i in indices]
    return min(u), min(v), max(u), max(v)


# =========================================================================== grand cote
def _shell_topology(shape, shell_id):
    """Aretes de bord UV de l'ile : [(uv_a, uv_b, edge_id, longueur3d)], usage des UV."""
    fn = _fn(shape)
    _n, ids = fn.getUvShellsIds()
    pts = fn.getPoints(om.MSpace.kWorld)
    sl = om.MSelectionList()
    sl.add(shape)
    dag = sl.getDagPath(0)
    edge_of = {}
    it_e = om.MItMeshEdge(dag)
    while not it_e.isDone():
        a, b = it_e.vertexId(0), it_e.vertexId(1)
        edge_of[(min(a, b), max(a, b))] = it_e.index()
        it_e.next()
    count = {}
    info_edge = {}
    usage = {}
    it_f = om.MItMeshPolygon(dag)
    while not it_f.isDone():
        try:
            uv0 = it_f.getUVIndex(0)
        except RuntimeError:
            it_f.next()
            continue
        if ids[uv0] != shell_id:
            it_f.next()
            continue
        verts = list(it_f.getVertices())
        uvs = [it_f.getUVIndex(k) for k in range(len(verts))]
        for k in range(len(verts)):
            ua, ub = uvs[k], uvs[(k + 1) % len(verts)]
            va, vb = verts[k], verts[(k + 1) % len(verts)]
            key = (min(ua, ub), max(ua, ub))
            count[key] = count.get(key, 0) + 1
            info_edge[key] = (edge_of.get((min(va, vb), max(va, vb))),
                              pts[va].distanceTo(pts[vb]))
            usage[ua] = usage.get(ua, 0) + 1
        it_f.next()
    border = [(k[0], k[1], info_edge[k][0], info_edge[k][1]) for k, c in count.items() if c == 1]
    return border, usage


def longest_side(shape, shell_id):
    """Aretes du plus long cote de bord entre deux coins (None si introuvable)."""
    border, usage = _shell_topology(shape, shell_id)
    return pick_longest_side(border, usage)


def pick_longest_side(border, usage):
    """Logique pure (testee hors Maya) : border = [(uv_a, uv_b, edge, longueur)],
    usage = {uv: nb de faces}. Les coins sont les UV de bord utilises par 1 seule face."""
    if not border:
        return None
    adj = {}
    for a, b, e, ln in border:
        adj.setdefault(a, []).append((b, e, ln))
        adj.setdefault(b, []).append((a, e, ln))
    corners = [uv for uv in adj if usage.get(uv, 0) == 1]
    if len(corners) < 2:
        return None
    best, best_len = None, -1.0
    corner_set = set(corners)
    for start in corners:
        for nxt, e, ln in adj[start]:
            path, length, prev, cur = [e], ln, start, nxt
            guard = 0
            while cur not in corner_set and guard < 100000:
                guard += 1
                options = [(n2, e2, l2) for n2, e2, l2 in adj.get(cur, []) if n2 != prev]
                if not options:
                    break
                n2, e2, l2 = options[0]
                path.append(e2)
                length += l2
                prev, cur = cur, n2
            if cur in corner_set and length > best_len:
                best, best_len = path, length
    return [e for e in best if e is not None] if best else None


def _straighten_edges(shape, edges):
    cmds.select(["%s.e[%d]" % (shape, e) for e in edges], replace=True)
    for cmd in ("texStraightenShell", "texStraightenShell;"):
        try:
            mel.eval(cmd)
            return True
        except RuntimeError:
            continue
    try:
        uvs = cmds.polyListComponentConversion(toUV=True)
        cmds.select(uvs, replace=True)
        mel.eval("polyStraightenUVBorder -ch 1 -blendOriginal 0 -curvature 0 -preserveLength 1 -gapTolerance 5;")
        return True
    except RuntimeError:
        return False


def _path_angle(shape, edges):
    """Angle (degres) du segment entre les extremites UV de la rangee."""
    us, vs = _fn(shape).getUVs()
    uvs = cmds.ls(cmds.polyListComponentConversion(["%s.e[%d]" % (shape, e) for e in edges],
                                                  toUV=True) or [], flatten=True) or []
    idx = [int(u.split("[")[-1].rstrip("]")) for u in uvs]
    if len(idx) < 2:
        return 0.0
    pts = [(us[i], vs[i]) for i in idx]
    # les deux points les plus eloignes
    a = min(pts, key=lambda p: (p[0], p[1]))
    b = max(pts, key=lambda p: math.hypot(p[0] - a[0], p[1] - a[1]))
    return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))


def _rotate_shell(shape, indices, angle):
    if abs(angle) < 1e-4:
        return
    u0, v0, u1, v1 = _bbox(shape, indices)
    cmds.polyEditUV(_uv_names(shape, indices), pivotU=(u0 + u1) * .5, pivotV=(v0 + v1) * .5,
                    angle=angle, relative=True)


def _norm180(a):
    return ((a + 90.0) % 180.0) - 90.0


def _orient(shape, edges, shell_id, target):
    """Tourne l'ile pour que la rangee soit a target degres (sens de rotation verifie)."""
    idx = shell_uvs(shape, shell_id)
    d = _norm180(target - _path_angle(shape, edges))
    _rotate_shell(shape, idx, d)
    if abs(_norm180(_path_angle(shape, edges) - target)) > 1.0:   # Maya a tourne a l'envers
        _rotate_shell(shape, idx, -2.0 * d)


def straight_uvs(direction="horizontal"):
    shells = selection_shells()
    if not shells:
        warn(u"Sélectionne un mesh, des faces ou des UV.", TOOL)
        return 0, 0
    keep = cmds.ls(selection=True, long=True) or []
    done = skipped = 0
    with undo_chunk("straightUVs"):
        for shape, ids in shells.items():
            for sid in sorted(ids):
                edges = longest_side(shape, sid)
                if not edges or not _straighten_edges(shape, edges):
                    skipped += 1
                    continue
                _orient(shape, edges, sid, 0.0 if direction == "horizontal" else 90.0)
                done += 1
    cmds.select(keep, replace=True) if keep else cmds.select(clear=True)
    info(u"%d île(s) redressée(s), %d ignorée(s) (pas de bord exploitable)." % (done, skipped), TOOL)
    return done, skipped


def rectify_selected(direction="horizontal"):
    edges = cmds.filterExpand(cmds.ls(selection=True, flatten=True) or [], selectionMask=32) or []
    if not edges:
        warn(u"Sélectionne une rangée d'arêtes sur l'île (UV Editor ou viewport).", TOOL)
        return False
    shape = cmds.listRelatives(edges[0].split(".")[0], shapes=True, fullPath=True) or [edges[0].split(".")[0]]
    shape = shape[0]
    ids = [int(e.split("[")[-1].rstrip("]")) for e in edges]
    with undo_chunk("rectifyUVs"):
        ok = _straighten_edges(shape, ids)
        if ok:
            uv0 = cmds.ls(cmds.polyListComponentConversion(edges[0], toUV=True), flatten=True)[0]
            _n, sids = _fn(shape).getUvShellsIds()
            sid = sids[int(uv0.split("[")[-1].rstrip("]"))]
            _orient(shape, ids, sid, 0.0 if direction == "horizontal" else 90.0)
    cmds.select(edges, replace=True)
    info(u"Rangée redressée." if ok else u"Straighten Shell indisponible.", TOOL)
    return ok


def rotate_shells(angle=90.0):
    shells = selection_shells()
    with undo_chunk("rotateShells"):
        for shape, ids in shells.items():
            for sid in ids:
                _rotate_shell(shape, shell_uvs(shape, sid), angle)
    info(u"Îles tournées de %g°." % angle, TOOL, popup=False)


def arrange_shells(spacing=0.004):
    objs = list({cmds.listRelatives(s, parent=True, fullPath=True)[0] for s in selection_shells()})
    if not objs:
        warn(u"Sélectionne des objets.", TOOL)
        return
    with undo_chunk("arrangeShells"):
        try:
            if not cmds.pluginInfo("Unfold3D", query=True, loaded=True):
                cmds.loadPlugin("Unfold3D", quiet=True)
            mel.eval("u3dLayout -res 512 -scl 1 -spc %g -mar %g -box 0 1 0 1 %s;"
                     % (spacing, spacing, " ".join(objs)))
        except RuntimeError:
            cmds.select(objs, replace=True)
            cmds.polyMultiLayoutUV(layoutMethod=1, scale=1, rotateForBestFit=0, flipReversed=1,
                                   percentageSpace=spacing * 100, layout=2, prescale=0)
    info(u"Îles rangées dans 0-1.", TOOL, popup=False)


def sort_shells(gap=0.01):
    shells = selection_shells()
    items = []
    for shape, ids in shells.items():
        for sid in ids:
            idx = shell_uvs(shape, sid)
            items.append((shape, idx, _bbox(shape, idx)))
    if not items:
        return
    items.sort(key=lambda it: (-(it[2][3] - it[2][1]), it[2][0]))   # plus hautes d'abord
    with undo_chunk("sortShells"):
        x = 0.0
        for shape, idx, (u0, v0, u1, v1) in items:
            cmds.polyEditUV(_uv_names(shape, idx), uValue=x - u0, vValue=-v0, relative=True)
            x += (u1 - u0) + gap
        total = max(x - gap, 1e-6)
        if total > 1.0:
            for shape, idx, _ in items:
                cmds.polyEditUV(_uv_names(shape, idx), pivotU=0, pivotV=0,
                                scaleU=1.0 / total, scaleV=1.0 / total, relative=True)
    info(u"%d île(s) alignées sur une ligne." % len(items), TOOL, popup=False)


# =========================================================================== damier
def checker_files():
    return sorted(glob.glob(os.path.join(CHECKER_DIR, "*.png")))


def _checker_nodes():
    if cmds.objExists(CHECKER_MAT):
        f = cmds.listConnections(CHECKER_MAT + ".color", source=True, destination=False) or []
        p2 = cmds.listConnections(f[0] + ".uvCoord", source=True, destination=False) if f else []
        sg = cmds.listConnections(CHECKER_MAT + ".outColor", type="shadingEngine") or []
        if f and p2 and sg:
            return f[0], p2[0], sg[0]
    mat = cmds.shadingNode("lambert", asShader=True, name=CHECKER_MAT)
    f = cmds.shadingNode("file", asTexture=True, isColorManaged=True, name="JTB_UVChecker_file")
    p2 = cmds.shadingNode("place2dTexture", asUtility=True, name="JTB_UVChecker_place2d")
    for a in ("coverage", "translateFrame", "rotateFrame", "mirrorU", "mirrorV", "stagger",
              "wrapU", "wrapV", "repeatUV", "offset", "rotateUV", "noiseUV", "vertexUvOne",
              "vertexUvTwo", "vertexUvThree", "vertexCameraOne"):
        cmds.connectAttr(p2 + "." + a, f + "." + a, force=True)
    cmds.connectAttr(p2 + ".outUV", f + ".uvCoord", force=True)
    cmds.connectAttr(p2 + ".outUvFilterSize", f + ".uvFilterSize", force=True)
    cmds.connectAttr(f + ".outColor", mat + ".color", force=True)
    sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=CHECKER_MAT + "SG")
    cmds.connectAttr(mat + ".outColor", sg + ".surfaceShader", force=True)
    return f, p2, sg


def apply_checker(path=None, repeat=4.0):
    objs = [o for o in (cmds.ls(selection=True, long=True, type="transform") or []) if mesh_shapes(o)]
    if not objs:
        warn(u"Sélectionne les objets à vérifier.", TOOL)
        return
    path = path or (checker_files() or [""])[0]
    with undo_chunk("uvChecker"):
        backup = _load_backup()
        for o in objs:
            for sh in mesh_shapes(o):
                if sh in backup:
                    continue
                entry = {}
                for sg in set(cmds.listConnections(sh, type="shadingEngine") or []):
                    if sg == CHECKER_MAT + "SG":
                        continue
                    members = []
                    for m in cmds.ls(cmds.sets(sg, query=True) or [], long=True) or []:
                        node = m.split(".")[0]
                        if node in (sh, o):                 # objet entier ou faces de cet objet
                            members.append(m)
                    if members:
                        entry[sg] = members
                backup[sh] = entry
        _save_backup(backup)
        f, p2, sg = _checker_nodes()
        cmds.setAttr(f + ".fileTextureName", path, type="string")
        cmds.setAttr(p2 + ".repeatU", repeat)
        cmds.setAttr(p2 + ".repeatV", repeat)
        cmds.sets(objs, edit=True, forceElement=sg)
    try:
        from jerem_toolbox.tools.scene import viewport
        for p in viewport.panels():
            cmds.modelEditor(p, edit=True, displayTextures=True)
    except Exception:
        pass
    info(u"Damier '%s' (x%g) sur %d objet(s)." % (os.path.basename(path), repeat, len(objs)), TOOL)


def set_checker(path=None, repeat=None):
    if not cmds.objExists(CHECKER_MAT):
        return
    f, p2, _sg = _checker_nodes()
    if path:
        cmds.setAttr(f + ".fileTextureName", path, type="string")
    if repeat:
        cmds.setAttr(p2 + ".repeatU", repeat)
        cmds.setAttr(p2 + ".repeatV", repeat)


def _load_backup():
    if not cmds.objExists(CHECKER_BACKUP):
        return {}
    try:
        return json.loads(cmds.getAttr(CHECKER_BACKUP + ".data") or "{}")
    except (ValueError, RuntimeError):
        return {}


def _save_backup(data):
    if not cmds.objExists(CHECKER_BACKUP):
        cmds.createNode("network", name=CHECKER_BACKUP)
        cmds.addAttr(CHECKER_BACKUP, longName="data", dataType="string")
    cmds.setAttr(CHECKER_BACKUP + ".data", json.dumps(data), type="string")


def remove_checker():
    """Remet les shaders d'origine (assignations par face comprises) et nettoie."""
    backup = _load_backup()
    with undo_chunk("uvCheckerRemove"):
        for sh, entry in backup.items():
            for sg, members in entry.items():
                members = [m for m in members if cmds.objExists(m.split(".")[0])]
                if members and cmds.objExists(sg):
                    try:
                        cmds.sets(members, edit=True, forceElement=sg)
                    except RuntimeError:
                        pass
        for n in (CHECKER_MAT + "SG", CHECKER_MAT, "JTB_UVChecker_file", "JTB_UVChecker_place2d",
                  CHECKER_BACKUP):
            if cmds.objExists(n):
                cmds.delete(n)
    info(u"Damier retiré, shaders d'origine remis (%d shape(s))." % len(backup), TOOL)


# =========================================================================== transfert
def transfer_uvs(sample_space="topology", delete_history=True):
    sel = [o for o in (cmds.ls(orderedSelection=True, long=True, type="transform") or []) if mesh_shapes(o)]
    if len(sel) < 2:
        warn(u"Sélectionne l'objet PILOTE en premier, puis les cibles.", TOOL)
        return 0
    driver, targets = sel[0], sel[1:]
    space = {"topology": 4, "world": 0, "local": 1, "uv": 3}.get(sample_space, 4)
    n = 0
    with undo_chunk("transferUVs"):
        for t in targets:
            try:
                cmds.transferAttributes(driver, t, transferPositions=0, transferNormals=0,
                                        transferUVs=2, transferColors=0, sampleSpace=space,
                                        searchMethod=3, flipUVs=0, colorBorders=1)
                if delete_history:
                    cmds.delete(t, constructionHistory=True)
                n += 1
            except RuntimeError as e:
                print("[%s] %s : %s" % (TOOL, short_name(t), e))
    info(u"UV transférées de %s vers %d objet(s)." % (short_name(driver), n), TOOL)
    return n


# =========================================================================== UI
def show():
    from jerem_toolbox.core.qt import QtCore, QtGui, QtWidgets
    from jerem_toolbox.ui.widgets import ToolDialog, big_button, button, label, row


    class UVStraighten(ToolDialog):
        TOOL_ID = "uv_tools"
        DEFAULT_SIZE = (380, 640)

        def build(self, layout):
            layout.addWidget(label(u"Sélectionne un mesh, des faces, des UV ou une rangée d'arêtes.", "faint"))
            big = big_button(u"REDRESSER LES UV", lambda: self._do(lambda: straight_uvs(self._dir())),
                             tip=u"Redresse chaque île : trouve son grand côté, le rend droit, "
                                 u"oriente l'île. Un seul Ctrl+Z.")
            layout.addWidget(big)
            self.h = QtWidgets.QRadioButton(u"↔ Horizontal")
            self.v = QtWidgets.QRadioButton(u"↕ Vertical")
            self.h.setChecked(prefs.get("uv_dir", "horizontal") == "horizontal")
            self.v.setChecked(not self.h.isChecked())
            layout.addLayout(row(self.h, self.v, stretch=True))
            g = QtWidgets.QGridLayout()
            g.setSpacing(6)
            items = [
                (u"▦ Ranger (0-1)", lambda: arrange_shells(),
                 u"Range les îles dans le carré 0-1 sans chevauchement."),
                (u"☰ Aligner en ligne", lambda: sort_shells(),
                 u"Aligne les îles sur une ligne propre, les plus hautes à gauche."),
                (u"⟂ Redresser la rangée", lambda: rectify_selected(self._dir()),
                 u"Redresse la rangée d'arêtes sélectionnée ; le reste de l'île suit."),
                (u"↻ Tourner 90°", lambda: rotate_shells(90.0), u"Chaque île tourne de 90° sur elle-même."),
                (u"↻ Tourner 180°", lambda: rotate_shells(180.0), u"Chaque île tourne de 180°."),
                (u"⧉ UV Editor", lambda: mel.eval("TextureViewWindow;"), u"Ouvre l'UV Editor."),
            ]
            for i, (t, fn, tip) in enumerate(items):
                b = button(t, lambda fn=fn: self._do(fn), tip=tip)
                g.addWidget(b, i // 2, i % 2)
            layout.addLayout(g)

            box = QtWidgets.QGroupBox(u"Damier UV")
            bv = QtWidgets.QVBoxLayout(box)
            self.pattern = QtWidgets.QComboBox()
            for p in checker_files():
                self.pattern.addItem(QtGui.QIcon(p), os.path.splitext(os.path.basename(p))[0][3:].replace("_", " "), p)
            self.pattern.setIconSize(QtCore.QSize(24, 24))
            self.pattern.currentIndexChanged.connect(lambda *_: set_checker(self.pattern.currentData()))
            self.repeat = QtWidgets.QDoubleSpinBox()
            self.repeat.setRange(0.1, 64)
            self.repeat.setValue(float(prefs.get("uv_checker_repeat", 4.0) or 4.0))
            self.repeat.valueChanged.connect(lambda v: (set_checker(None, v), prefs.set("uv_checker_repeat", v)))
            idx = self.pattern.findData(prefs.get("uv_checker_pattern", ""))
            if idx >= 0:
                self.pattern.blockSignals(True)
                self.pattern.setCurrentIndex(idx)
                self.pattern.blockSignals(False)
            self.pattern.currentIndexChanged.connect(
                lambda *_: prefs.set("uv_checker_pattern", self.pattern.currentData()))
            bv.addLayout(row(self.pattern, label(u"Répétition", "dim", False), self.repeat))
            bv.addLayout(row(button(u"Appliquer", lambda: self._do(lambda: apply_checker(
                                self.pattern.currentData(), self.repeat.value())), kind="primary"),
                             button(u"Suivant", self._next, kind="flat", tip=u"Motif suivant (8 livrés)."),
                             button(u"Texture perso...", self._custom, kind="flat"),
                             button(u"Retirer", lambda: self._do(remove_checker), kind="flat")))
            self.auto_on = QtWidgets.QCheckBox(u"Poser le damier à l'ouverture (sur la sélection)")
            self.auto_on.setChecked(bool(prefs.get("uv_checker_auto", False)))
            self.auto_on.toggled.connect(lambda v: prefs.set("uv_checker_auto", bool(v)))
            self.auto_off = QtWidgets.QCheckBox(u"Retirer le damier en fermant la fenêtre")
            self.auto_off.setChecked(bool(prefs.get("uv_checker_auto_off", False)))
            self.auto_off.toggled.connect(lambda v: prefs.set("uv_checker_auto_off", bool(v)))
            bv.addSpacing(10)
            bv.addWidget(self.auto_on)
            bv.addWidget(self.auto_off)
            layout.addWidget(box)

            tbox = QtWidgets.QGroupBox(u"Transfert d'UV (pilote = 1er sélectionné)")
            tv = QtWidgets.QVBoxLayout(tbox)
            self.space = QtWidgets.QComboBox()
            for t, k in ((u"Topologie (mêmes meshes)", "topology"), (u"Espace monde", "world"),
                         (u"Espace local", "local")):
                self.space.addItem(t, k)
            self.hist = QtWidgets.QCheckBox(u"Supprimer l'historique après")
            self.hist.setChecked(True)
            tv.addLayout(row(self.space, self.hist))
            tv.addWidget(button(u"Transférer vers les autres", lambda: self._do(lambda: transfer_uvs(
                self.space.currentData(), self.hist.isChecked())), kind="primary"))
            layout.addWidget(tbox)
            layout.addStretch(1)
            if self.auto_on.isChecked() and cmds.ls(selection=True):
                QtCore.QTimer.singleShot(0, lambda: self._do(lambda: apply_checker(
                    self.pattern.currentData(), self.repeat.value())))

        def closeEvent(self, e):
            if self.auto_off.isChecked():
                try:
                    remove_checker()
                except Exception as ex:  # noqa - ne jamais bloquer la fermeture
                    print("[%s] %s" % (TOOL, ex))
            super(UVStraighten, self).closeEvent(e)

        def _dir(self):
            d = "horizontal" if self.h.isChecked() else "vertical"
            prefs.set("uv_dir", d)
            return d

        def _do(self, fn):
            try:
                r = fn()
                if isinstance(r, tuple) and len(r) == 2:
                    self.status(u"%d île(s) redressée(s), %d ignorée(s)." % r, "ok" if not r[1] else "warn")
                else:
                    self.status(u"Fait. Ctrl+Z pour annuler.", "ok")
            except Exception as e:
                self.status(u"Erreur : %s" % e, "error")
                import traceback
                traceback.print_exc()

        def _next(self):
            n = self.pattern.count()
            if n:
                self.pattern.setCurrentIndex((self.pattern.currentIndex() + 1) % n)

        def _custom(self):
            p = cmds.fileDialog2(fileMode=1, caption=u"Texture de damier",
                                 fileFilter="Images (*.png *.jpg *.jpeg *.tif *.exr)")
            if p:
                self.pattern.addItem(os.path.basename(p[0]), p[0])
                self.pattern.setCurrentIndex(self.pattern.count() - 1)

    return UVStraighten.launch()
