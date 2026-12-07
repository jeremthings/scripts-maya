# -*- coding: utf-8 -*-
"""
Transform Tools - les gestes du set dress, regroupes par onglet.

    Pivots    : centre, bas, monde, aligner sur le dernier, freeze, reset, lock
    Poser     : au sol (Y=0), sur une surface (raycast), match transform, a l'origine
    Random    : translate / rotate / scale aleatoires avec seed, offset cumulatif
    Instances : remplacer des copies par des instances du premier
    Selection : par nom (wildcards), par shader, meshes identiques, meshes du groupe

Toutes les fonctions sont scriptables :
    from jerem_toolbox.tools.setdress import transform_tools as tt
    tt.drop_on_surface()

Remplace : pivots/*, lock/unlock_transform, ungroup, scatter_randomize, random_*,
batch_offset, batch_copy_transform, match_transform, to_instances,
select_by_meshname, select_by_shader, Snap to Surface (hello3).
"""
from __future__ import print_function

import random

import maya.api.OpenMaya as om
import maya.cmds as cmds

from jerem_toolbox.core.maya_utils import (info, mesh_shapes, selected_transforms,
                                           short_name, undoable, warn)

TOOL = "Transform Tools"
TRS = ("translate", "rotate", "scale")


# =========================================================================== pivots
@undoable
def pivot_to_world():
    sel = selected_transforms()
    for n in sel:
        cmds.xform(n, worldSpace=True, pivots=(0, 0, 0))
    info(u"Pivot à l'origine du monde : %d objet(s)." % len(sel), TOOL)


@undoable
def align_pivot_to_last():
    sel = selected_transforms()
    if len(sel) < 2:
        warn(u"Sélectionne les objets, puis la référence EN DERNIER.", TOOL)
        return
    piv = cmds.xform(sel[-1], query=True, worldSpace=True, rotatePivot=True)
    for n in sel[:-1]:
        cmds.xform(n, worldSpace=True, pivots=piv)
    info(u"%d pivot(s) alignés sur %s." % (len(sel) - 1, short_name(sel[-1])), TOOL)


@undoable
def reset_transforms():
    sel = selected_transforms()
    for n in sel:
        for attr, val in (("translate", 0), ("rotate", 0), ("scale", 1)):
            for ax in "XYZ":
                plug = "%s.%s%s" % (n, attr, ax)
                if cmds.getAttr(plug, settable=True):
                    cmds.setAttr(plug, val)
    info(u"Transforms remis à zéro : %d objet(s)." % len(sel), TOOL)


@undoable
def set_lock(lock=True):
    sel = selected_transforms()
    for n in sel:
        for attr in TRS:
            for ax in "XYZ":
                try:
                    cmds.setAttr("%s.%s%s" % (n, attr, ax), lock=lock)
                except RuntimeError:
                    pass
    info(u"%s T/R/S : %d objet(s)." % (u"Lock" if lock else u"Unlock", len(sel)), TOOL)


@undoable
def ungroup_keep():
    """Ungroup en gardant la position monde des enfants."""
    sel = selected_transforms()
    n = 0
    for grp in sel:
        if cmds.objExists(grp) and cmds.listRelatives(grp, children=True, type="transform"):
            cmds.ungroup(grp)
            n += 1
    info(u"%d groupe(s) défait(s)." % n, TOOL)


# =========================================================================== poser
@undoable
def drop_to_ground(height=0.0):
    """Pose le bas de la bounding box a Y = height."""
    sel = selected_transforms()
    for n in sel:
        bb = cmds.exactWorldBoundingBox(n)
        cmds.move(0, height - bb[1], 0, n, relative=True, worldSpace=True)
    info(u"%d objet(s) posés à Y=%g." % (len(sel), height), TOOL)


@undoable
def move_to_origin():
    """Centre X/Z de la bbox a l'origine, base a Y=0."""
    sel = selected_transforms()
    for n in sel:
        bb = cmds.exactWorldBoundingBox(n)
        cmds.move(-(bb[0] + bb[3]) * 0.5, -bb[1], -(bb[2] + bb[5]) * 0.5, n,
                  relative=True, worldSpace=True)
    info(u"%d objet(s) ramenés à l'origine." % len(sel), TOOL)


def _fn_mesh(shape):
    sl = om.MSelectionList()
    sl.add(shape)
    return om.MFnMesh(sl.getDagPath(0))


MAX_RAYS = 1500


def _lowest_points(pts, band=0.15):
    """Garde les vertices du bas de l'objet (15 % de sa hauteur), au plus MAX_RAYS.

    Le point de contact est forcement en bas : inutile de lancer 100 000 rayons
    pour un rocher detaille.
    """
    if len(pts) <= MAX_RAYS:
        return pts
    ys = [p.y for p in pts]
    lo, hi = min(ys), max(ys)
    limit = lo + (hi - lo) * band
    low = [p for p in pts if p.y <= limit]
    step = max(1, len(low) // MAX_RAYS)
    return low[::step]


@undoable
def drop_on_surface():
    """Pose chaque objet sur la surface selectionnee EN DERNIER (rayon vertical).

    Pour chaque objet on lance un rayon vers le bas depuis chacun de ses vertices :
    l'objet descend (ou monte) jusqu'a ce que son point le plus bas touche.
    """
    sel = selected_transforms()
    if len(sel) < 2:
        warn(u"Sélectionne les objets, puis la surface EN DERNIER.", TOOL)
        return
    target, objects = sel[-1], sel[:-1]
    fns = []
    for shape in mesh_shapes(target):
        fn = _fn_mesh(shape)
        try:
            accel = fn.autoUniformGridParams()
        except Exception:
            accel = None
        fns.append((fn, accel))
    if not fns:
        warn(u"La dernière sélection n'est pas un mesh.", TOOL)
        return
    bb = cmds.exactWorldBoundingBox(target)
    top = bb[4] + 1000.0
    maxd = (top - bb[1]) + 1000.0
    down = om.MFloatVector(0.0, -1.0, 0.0)

    def height_at(x, z):
        src = om.MFloatPoint(x, top, z)
        best = None
        for fn, accel in fns:
            try:
                hit = fn.closestIntersection(src, down, om.MSpace.kWorld, maxd,
                                             False, None, None, False, accel, 1e-4)
            except Exception:
                hit = None
            if not hit or hit[2] is None or hit[2] < 0:
                continue
            if best is None or hit[0].y > best:
                best = hit[0].y
        return best

    done, missed = 0, []
    for obj in objects:
        pts = []
        for shape in mesh_shapes(obj):
            pts.extend(_fn_mesh(shape).getPoints(om.MSpace.kWorld))
        pts = _lowest_points(pts)
        if not pts:
            p = cmds.xform(obj, query=True, worldSpace=True, rotatePivot=True)
            pts = [om.MPoint(p[0], p[1], p[2])]
        offset = None
        for p in pts:
            h = height_at(p.x, p.z)
            if h is not None and (offset is None or h - p.y > offset):
                offset = h - p.y
        if offset is None:
            missed.append(short_name(obj))
            continue
        cmds.move(0, offset, 0, obj, relative=True, worldSpace=True)
        done += 1
    cmds.select(sel, replace=True)
    if missed:
        warn(u"%d posé(s) - pas de surface sous : %s" % (done, ", ".join(missed)), TOOL)
    else:
        info(u"%d objet(s) posés sur %s." % (done, short_name(target)), TOOL)


@undoable
def match_transform(t=True, r=True, s=False):
    sel = selected_transforms()
    if len(sel) < 2:
        warn(u"Sélectionne les objets, puis la référence EN DERNIER.", TOOL)
        return
    cmds.matchTransform(sel[:-1], sel[-1], position=t, rotation=r, scale=s)
    info(u"%d objet(s) alignés sur %s." % (len(sel) - 1, short_name(sel[-1])), TOOL)


# =========================================================================== random
@undoable
def randomize(t_range=(0, 0, 0), r_range=(0, 0, 0), s_min=1.0, s_max=1.0,
              uniform=True, seed=None, relative=True):
    """t_range / r_range : amplitude +/- par axe. Scale : facteur entre s_min et s_max."""
    sel = selected_transforms()
    if not sel:
        return
    rng = random.Random(seed)
    for n in sel:
        if any(t_range):
            d = [rng.uniform(-a, a) for a in t_range]
            cmds.move(d[0], d[1], d[2], n, relative=True, objectSpace=False, worldSpace=True)
        if any(r_range):
            d = [rng.uniform(-a, a) for a in r_range]
            cmds.rotate(d[0], d[1], d[2], n, relative=True, objectSpace=True)
        if s_min != 1.0 or s_max != 1.0:
            if uniform:
                f = rng.uniform(s_min, s_max)
                fs = (f, f, f)
            else:
                fs = tuple(rng.uniform(s_min, s_max) for _ in range(3))
            if relative:
                cmds.scale(fs[0], fs[1], fs[2], n, relative=True)
            else:
                cmds.setAttr(n + ".scale", *fs)
    info(u"Random appliqué sur %d objet(s) (seed %s)." % (len(sel), seed), TOOL)


@undoable
def cumulative_offset(axis="X", step=1.0, rotate_step=0.0):
    """1er objet ne bouge pas, 2e +step, 3e +2*step... (escaliers, palissades)."""
    sel = selected_transforms()
    idx = "XYZ".index(axis)
    for i, n in enumerate(sel):
        d = [0.0, 0.0, 0.0]
        d[idx] = step * i
        cmds.move(d[0], d[1], d[2], n, relative=True, worldSpace=True)
        if rotate_step:
            r = [0.0, 0.0, 0.0]
            r[idx] = rotate_step * i
            cmds.rotate(r[0], r[1], r[2], n, relative=True, objectSpace=True)
    info(u"Offset cumulatif %s=%g sur %d objet(s)." % (axis, step, len(sel)), TOOL)


# =========================================================================== instances
def uv_hash(us, vs, decimals=4):
    """Empreinte des UV (ordre des indices, arrondies) : deux vraies copies ont la meme."""
    import hashlib
    h = hashlib.md5()
    for u, v in zip(us, vs):
        h.update(("%.*f,%.*f;" % (decimals, u, decimals, v)).encode("ascii"))
    return "%d:%s" % (len(us), h.hexdigest()[:16])


def mesh_key(shape):
    """(vertices, faces, empreinte UV du set courant) d'une shape."""
    import maya.api.OpenMaya as om2
    sl = om2.MSelectionList()
    sl.add(shape)
    fn = om2.MFnMesh(sl.getDagPath(0))
    try:
        us, vs = fn.getUVs()
    except RuntimeError:
        us, vs = [], []
    return fn.numVertices, fn.numPolygons, uv_hash(us, vs)


def instance_signature(node):
    """Empreinte d'un asset : topologie et UV de chaque mesh, shaders, nombre de sous-objets.

    Deux objets de meme empreinte peuvent etre remplaces l'un par l'autre sans rien
    perdre. Les shaders comptent aussi les assignations par face. Les UV comptent (v0.6) :
    une copie re-depliee n'est plus prise pour le master (sa texture changerait).
    """
    shapes = sorted(mesh_shapes(node))
    keys = [mesh_key(s) for s in shapes]
    topo = tuple(sorted(k[:2] for k in keys))
    uvs = tuple(sorted(k[2] for k in keys))
    sgs = tuple(sorted(set(cmds.listConnections(shapes, type="shadingEngine") or []))) if shapes else ()
    kids = len(cmds.listRelatives(node, allDescendents=True, type="transform") or [])
    return topo, sgs, kids, uvs


def _why_different(a, b):
    if a[0] != b[0]:
        return u"géométrie différente"
    if a[1] != b[1]:
        return u"shader différent (%s)" % (", ".join(b[1]) or u"aucun shader")
    if len(a) > 3 and a[3] != b[3]:
        return u"UV différentes (même géométrie, dépliage différent)"
    return u"hiérarchie différente"


@undoable
def duplicates_to_instances(force=False):
    """Le 1er selectionne est le master ; les autres deviennent ses instances.

    Securite (v0.2) : une copie dont la geometrie, les shaders ou la hierarchie
    different du master est IGNOREE (sinon son shader serait perdu), sauf force=True.
    """
    sel = selected_transforms()
    if len(sel) < 2:
        warn(u"Sélectionne le MASTER en premier, puis les copies.", TOOL)
        return 0, []
    master = sel[0]
    ref = instance_signature(master)
    n, skipped = 0, []
    for tgt in sel[1:]:
        sig = instance_signature(tgt)
        if sig != ref and not force:
            skipped.append((short_name(tgt), _why_different(ref, sig)))
            continue
        matrix = cmds.xform(tgt, query=True, worldSpace=True, matrix=True)
        name = short_name(tgt)
        parent = cmds.listRelatives(tgt, parent=True, fullPath=True)
        cmds.delete(tgt)
        inst = cmds.ls(cmds.instance(master, name=name)[0], long=True)[0]
        cur = cmds.listRelatives(inst, parent=True, fullPath=True)
        want = parent[0] if parent else None
        if want != (cur[0] if cur else None):
            inst = cmds.parent(inst, want)[0] if want else cmds.parent(inst, world=True)[0]
        cmds.xform(inst, worldSpace=True, matrix=matrix)
        n += 1
    if skipped:
        for name, why in skipped:
            print("[%s] ignore %s : %s" % (TOOL, name, why))
        warn(u"%d instance(s) créée(s), %d copie(s) ignorée(s) (différentes du master, "
             u"détail dans le Script Editor)." % (n, len(skipped)), TOOL)
    else:
        info(u"%d copie(s) remplacées par des instances de %s." % (n, short_name(master)), TOOL)
    return n, skipped


# =========================================================================== selection
def select_by_name(pattern):
    """Wildcards Maya : *rock*, Tree_??, *_grp. Plusieurs motifs separes par des espaces."""
    found = []
    for p in pattern.split():
        found += cmds.ls(p, type="transform", long=True) or []
    found = sorted(set(found))
    cmds.select(found, replace=True)
    info(u"%d objet(s) trouvés pour '%s'." % (len(found), pattern), TOOL, popup=False)
    return found


def select_by_shader():
    """Tous les objets qui partagent les shaders de la selection."""
    sel = cmds.ls(selection=True, long=True) or []
    sgs = set()
    for s in sel:
        shapes = mesh_shapes(s) or [s]
        sgs.update(cmds.listConnections(shapes, type="shadingEngine") or [])
    sgs.discard("initialParticleSE")
    if not sgs:
        warn(u"Sélectionne un objet ou un shader.", TOOL)
        return []
    members = []
    for sg in sgs:
        members += cmds.sets(sg, query=True) or []
    cmds.select(members, replace=True)
    info(u"%d élément(s) sur %d shading group(s)." % (len(members), len(sgs)), TOOL, popup=False)
    return members


def select_identical_meshes(same_uvs=True):
    """Copies de la selection : meme nombre de vertices / faces, et memes UV (same_uvs)."""
    sel = selected_transforms()
    if not sel:
        return []
    size = (lambda k: k) if same_uvs else (lambda k: k[:2])
    keys = set()
    for s in sel:
        for sh in mesh_shapes(s):
            keys.add(size(mesh_key(sh)))
    out = []
    for sh in cmds.ls(type="mesh", long=True, noIntermediate=True) or []:
        if size(mesh_key(sh)) in keys:
            t = cmds.listRelatives(sh, parent=True, fullPath=True)
            if t and t[0] not in out:
                out.append(t[0])
    cmds.select(out, replace=True)
    info(u"%d mesh(es) identique(s)." % len(out), TOOL, popup=False)
    return out


def same_size(a, b, tolerance=0.05):
    """Deux tailles de bounding box (x, y, z) égales à `tolerance` près (5 %), dans n'importe
    quel ordre d'axes (un objet tourné de 90° reste « de même taille »)."""
    a, b = sorted(a), sorted(b)
    return all(abs(x - y) <= tolerance * max(abs(x), abs(y), 1e-6) for x, y in zip(a, b))


def _bbox_size(node):
    bb = cmds.exactWorldBoundingBox(node)
    return (bb[3] - bb[0], bb[4] - bb[1], bb[5] - bb[2])


def select_same_size(tolerance=0.05):
    """Objets dont la bounding box a la même taille que la sélection (à 5 % près)."""
    sel = selected_transforms()
    if not sel:
        return []
    refs = [_bbox_size(s) for s in sel]
    out = []
    for sh in cmds.ls(type="mesh", long=True, noIntermediate=True) or []:
        t = cmds.listRelatives(sh, parent=True, fullPath=True)
        if not t or t[0] in out:
            continue
        size = _bbox_size(t[0])
        if any(same_size(size, r, tolerance) for r in refs):
            out.append(t[0])
    cmds.select(out, replace=True)
    info(u"%d objet(s) de même taille (±%d %%)." % (len(out), int(tolerance * 100)), TOOL, popup=False)
    return out


def select_hidden():
    """Tout ce qui est caché (visibility off, ou parent caché) : objets meshes et groupes."""
    out = []
    for t in cmds.ls(type="transform", long=True) or []:
        if t in ("|persp", "|top", "|front", "|side"):
            continue
        try:
            if not cmds.getAttr(t + ".visibility"):
                out.append(t)
        except (RuntimeError, ValueError):
            pass
    if out:
        cmds.select(out, replace=True)
    else:
        cmds.select(clear=True)
    info(u"%d objet(s) caché(s) sélectionné(s)." % len(out), TOOL, popup=False)
    return out


def select_meshes_in_hierarchy():
    sel = selected_transforms()
    out = []
    for s in sel:
        for sh in mesh_shapes(s):
            t = cmds.listRelatives(sh, parent=True, fullPath=True)
            if t and t[0] not in out:
                out.append(t[0])
    cmds.select(out, replace=True)
    info(u"%d mesh(es) dans la hiérarchie." % len(out), TOOL, popup=False)
    return out


# =========================================================================== UI
def show():
    from jerem_toolbox.core.qt import QtWidgets
    from jerem_toolbox.ui.widgets import ToolDialog, button, label, row

    def dspin(val, lo=-1e6, hi=1e6, step=0.1, dec=3):
        w = QtWidgets.QDoubleSpinBox()
        w.setRange(lo, hi)
        w.setDecimals(dec)
        w.setSingleStep(step)
        w.setValue(val)
        return w

    def grid_buttons(items, cols=2):
        g = QtWidgets.QGridLayout()
        g.setSpacing(6)
        for i, (text, slot, tip) in enumerate(items):
            g.addWidget(button(text, slot, tip=tip), i // cols, i % cols)
        return g

    class TransformTools(ToolDialog):
        TOOL_ID = "transform_tools"
        DEFAULT_SIZE = (460, 560)

        def build(self, layout):
            tabs = QtWidgets.QTabWidget()
            layout.addWidget(tabs, 1)
            tabs.addTab(self._tab_pivots(), u"Pivots")
            tabs.addTab(self._tab_place(), u"Poser")
            tabs.addTab(self._tab_random(), u"Random")
            tabs.addTab(self._tab_select(), u"Sélection")

        def _page(self):
            w = QtWidgets.QWidget()
            v = QtWidgets.QVBoxLayout(w)
            v.setSpacing(8)
            return w, v

        def _tab_pivots(self):
            from jerem_toolbox.tools.scene import quick_actions as qa
            w, v = self._page()
            v.addWidget(label(u"Pivots", "section"))
            v.addLayout(grid_buttons([
                (u"Centre bbox", qa.center_pivot, u"Pivot au centre de la bounding box."),
                (u"Bas bbox", qa.bottom_pivot, u"Pivot en bas au centre : idéal pour poser au sol."),
                (u"Origine monde", pivot_to_world, u"Pivot en 0,0,0."),
                (u"Aligner sur le dernier", align_pivot_to_last,
                 u"Sélectionne les objets puis la référence en dernier."),
            ]))
            v.addWidget(label(u"Transforms", "section"))
            v.addLayout(grid_buttons([
                (u"Freeze T/R/S", qa.freeze_transforms, u"Gèle les transforms (les valeurs passent à 0/1)."),
                (u"Remise à zéro T/R/S", reset_transforms, u"Remet translate/rotate à 0 et scale à 1."),
                (u"Supprimer l'historique", qa.delete_history, u"Delete history sur la sélection."),
                (u"Ungroup (garde la position)", ungroup_keep, u"Défait le groupe sans déplacer les enfants."),
                (u"Lock T/R/S", lambda: set_lock(True), u"Verrouille translate/rotate/scale."),
                (u"Unlock T/R/S", lambda: set_lock(False), u"Déverrouille translate/rotate/scale."),
            ]))
            v.addStretch(1)
            return w

        def _tab_place(self):
            w, v = self._page()
            v.addWidget(label(u"Poser", "section"))
            self.ground_h = dspin(0.0)
            v.addLayout(row(button(u"Poser au sol à Y =", lambda: drop_to_ground(self.ground_h.value()),
                                   kind="primary", tip=u"Le bas de chaque objet va à cette hauteur."),
                            self.ground_h, stretch=True))
            v.addWidget(button(u"Poser sur la surface (sélectionnée en dernier)", drop_on_surface,
                               kind="primary",
                               tip=u"Rayon vertical depuis chaque vertex : l'objet touche "
                                   u"le terrain par son point le plus bas."))
            v.addWidget(button(u"Ramener à l'origine (bas-centre en 0,0,0)", move_to_origin))
            v.addWidget(label(u"Match transform (référence en dernier)", "section"))
            self.m_t = QtWidgets.QCheckBox("Position")
            self.m_t.setChecked(True)
            self.m_r = QtWidgets.QCheckBox("Rotation")
            self.m_r.setChecked(True)
            self.m_s = QtWidgets.QCheckBox("Scale")
            v.addLayout(row(self.m_t, self.m_r, self.m_s, None,
                            button(u"Aligner", lambda: match_transform(
                                self.m_t.isChecked(), self.m_r.isChecked(), self.m_s.isChecked()))))
            v.addWidget(label(u"Instances", "section"))
            v.addWidget(button(u"Copies -> instances du 1er sélectionné", duplicates_to_instances,
                               tip=u"Allège la scène : chaque copie devient une instance "
                                   u"du master, à la même place. Les copies qui diffèrent "
                                   u"(géométrie, shader, hiérarchie) sont ignorées."))
            v.addStretch(1)
            return w

        def _tab_random(self):
            w, v = self._page()
            box = QtWidgets.QGroupBox(u"Amplitude (+/-) par axe")
            g = QtWidgets.QGridLayout(box)
            g.addWidget(label("", wrap=False), 0, 0)
            for i, ax in enumerate("XYZ"):
                g.addWidget(label(ax, "dim", False), 0, i + 1)
            self.t = [dspin(0.0, 0, 1e5) for _ in range(3)]
            self.r = [dspin(0.0, 0, 360, 1, 1) for _ in range(3)]
            g.addWidget(label(u"Translate", wrap=False), 1, 0)
            g.addWidget(label(u"Rotate (°)", wrap=False), 2, 0)
            for i in range(3):
                g.addWidget(self.t[i], 1, i + 1)
                g.addWidget(self.r[i], 2, i + 1)
            v.addWidget(box)
            self.r[1].setValue(180.0)
            box2 = QtWidgets.QGroupBox(u"Scale")
            h = QtWidgets.QHBoxLayout(box2)
            self.smin = dspin(0.9, 0.01, 100, 0.05)
            self.smax = dspin(1.1, 0.01, 100, 0.05)
            self.uni = QtWidgets.QCheckBox(u"uniforme")
            self.uni.setChecked(True)
            h.addWidget(label("min", "dim", False))
            h.addWidget(self.smin)
            h.addWidget(label("max", "dim", False))
            h.addWidget(self.smax)
            h.addWidget(self.uni)
            v.addWidget(box2)
            self.seed = QtWidgets.QSpinBox()
            self.seed.setRange(0, 999999)
            self.seed.setValue(1)
            v.addLayout(row(label(u"Seed", wrap=False), self.seed,
                            button(u"Nouvelle seed", lambda: self.seed.setValue(random.randint(0, 999999)),
                                   kind="flat"), None,
                            button(u"Appliquer le random", self._do_random, kind="primary",
                                   tip=u"Relatif à la position actuelle. Même seed = même résultat.")))
            v.addWidget(label(u"Offset cumulatif", "section"))
            self.off_axis = QtWidgets.QComboBox()
            self.off_axis.addItems(["X", "Y", "Z"])
            self.off_step = dspin(1.0)
            self.off_rot = dspin(0.0, -360, 360, 1, 1)
            v.addLayout(row(self.off_axis, label(u"pas", "dim", False), self.off_step,
                            label(u"rot", "dim", False), self.off_rot, None,
                            button(u"Décaler", lambda: cumulative_offset(
                                self.off_axis.currentText(), self.off_step.value(), self.off_rot.value()),
                                tip=u"1er objet fixe, 2e +pas, 3e +2 pas... (escaliers, clôtures)")))
            v.addStretch(1)
            return w

        def _do_random(self):
            randomize([s.value() for s in self.t], [s.value() for s in self.r],
                      self.smin.value(), self.smax.value(), self.uni.isChecked(),
                      self.seed.value())

        def _tab_select(self):
            w, v = self._page()
            v.addWidget(label(u"Par nom", "section"))
            self.pattern = QtWidgets.QLineEdit()
            self.pattern.setPlaceholderText(u"ex : *rock*   Tree_??   *_grp   (plusieurs motifs séparés par un espace)")
            self.pattern.returnPressed.connect(lambda: select_by_name(self.pattern.text()))
            v.addLayout(row(self.pattern, button(u"Sélectionner",
                                                 lambda: select_by_name(self.pattern.text()))))
            v.addWidget(label(u"Par relation", "section"))
            v.addLayout(grid_buttons([
                (u"Même shader", select_by_shader, u"Tous les objets qui partagent les shaders de la sélection."),
                (u"Meshes identiques", select_identical_meshes,
                 u"Mêmes vertices, faces ET UV : retrouve les vraies copies d'un asset."),
                (u"Même géométrie (UV libres)", lambda: select_identical_meshes(False),
                 u"Même nombre de vertices et de faces, même si les UV diffèrent."),
                (u"Même taille", select_same_size,
                 u"Même taille de bounding box (±5 %, même tourné) : toutes les caisses du même modèle."),
                (u"Tout le caché", select_hidden, u"Tout ce qui a visibility off."),
                (u"Meshes du groupe", select_meshes_in_hierarchy,
                 u"Tous les meshes sous les groupes sélectionnés."),
            ]))
            v.addStretch(1)
            return w

    return TransformTools.launch()
