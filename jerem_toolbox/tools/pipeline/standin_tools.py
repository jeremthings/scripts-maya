# -*- coding: utf-8 -*-
"""
StandIn Tools - tout le cycle des StandIns Arnold (.ass) au même endroit.

    EXPORTER   chaque objet sélectionné / chaque enfant du groupe / tout en un fichier,
               dans un dossier retenu, recentré à l'origine (option), .ass ou .ass.gz,
               une image ou une plage d'images, version _v001 dans le nom (option),
               et (option) REMPLACER par des StandIns posés au même endroit (originaux cachés).
    SCÈNE      tous les StandIns : fichier, version, dernière version sur le disque.
               [Dernière version] met à jour d'un clic ; [Nouvelle version] ré-exporte la
               source vers _v+1 et y pointe le StandIn ; mode d'affichage pour tous.
    BOUCLE     une séquence .ass qui boucle (frame % N), avec décalage aléatoire par StandIn
               pour que 50 arbres ne bougent pas en même temps.

Réunit : ASS_increment (nouvelle version, gestion .ass.gz), nb_assExporter (export par objet
ou par enfant), nb_ass_loop (boucle). Un clic = un Ctrl+Z pour ce qui modifie la scène
(les fichiers écrits restent sur le disque).
"""
from __future__ import print_function

import glob
import gzip
import os
import random
import re
import shutil

TOOL = "StandIn Tools"
VERSION_RE = re.compile(r"_v(\d+)", re.IGNORECASE)
# geometrie + shaders + overrides + color manager + operators (pas de camera / lights / options)
MASK_ASSET = 0x08 | 0x10 | 0x20 | 0x800 | 0x1000
MASK_ALL = 6399                                  # comme nb_assExporter


# =========================================================================== pur (teste)
def version_of(path):
    """(numéro, nb de chiffres) de la DERNIÈRE mention _vNNN du nom de fichier, ou (None, 0)."""
    base = os.path.basename(path or "")
    m = list(VERSION_RE.finditer(base))
    if not m:
        return None, 0
    return int(m[-1].group(1)), len(m[-1].group(1))


def with_version(path, number):
    """Même chemin avec la version du nom remplacée (largeur gardée)."""
    folder, base = os.path.split(path)
    m = list(VERSION_RE.finditer(base))
    if not m:
        return path
    g = m[-1]
    width = len(g.group(1))
    base = base[:g.start(1)] + str(number).zfill(width) + base[g.end(1):]
    return os.path.join(folder, base).replace("\\", "/") if folder else base


def next_version(path):
    v, _w = version_of(path)
    return with_version(path, (v or 0) + 1) if v is not None else None


def versions_on_disk(path):
    """{version: chemin} des fichiers voisins qui ne diffèrent que par la version."""
    folder, base = os.path.split(path)
    m = list(VERSION_RE.finditer(base))
    if not m or not os.path.isdir(folder or "."):
        return {}
    g = m[-1]
    pat = re.compile("^" + re.escape(base[:g.start(1)]) + r"(\d+)" + re.escape(base[g.end(1):]) + "$",
                     re.IGNORECASE)
    out = {}
    for f in os.listdir(folder or "."):
        mm = pat.match(f)
        if mm:
            out[int(mm.group(1))] = os.path.join(folder, f).replace("\\", "/")
    return out


def latest_version(path):
    found = versions_on_disk(path)
    if not found:
        return None, None
    v = max(found)
    return v, found[v]


def loop_expression(standin, frames, offset=0):
    """Expression Maya : la séquence boucle sur `frames` images, décalée de `offset`."""
    return "%s.frameNumber = (frame + %d) %% %d;" % (standin, int(offset), max(1, int(frames)))


def _padding():
    try:
        from jerem_toolbox.core import settings
        return int(settings.get("version_padding"))
    except Exception:
        return 3


def export_name(node_name, template=u"{name}", version=None):
    """Nom de fichier propre d'après le template ({name}, {scene})."""
    short = node_name.split("|")[-1].split(":")[-1]
    name = template.replace("{name}", short)
    name = re.sub(r"[^\w\-.]+", "_", name, flags=re.UNICODE).strip("_") or "standin"
    if version and not VERSION_RE.search(name):
        name += "_v%s" % str(int(version)).zfill(_padding())
    return name


# =========================================================================== Maya
def standins(scope=None):
    """Shapes aiStandIn (de la sélection, sinon de toute la scène)."""
    import maya.cmds as cmds
    if scope:
        out = []
        for n in scope:
            if cmds.nodeType(n) == "aiStandIn":
                out.append(n)
            out += cmds.listRelatives(n, allDescendents=True, type="aiStandIn", fullPath=True) or []
        return sorted(set(cmds.ls(out, long=True) or []))
    return cmds.ls(type="aiStandIn", long=True) or []


def _ensure_mtoa():
    import maya.cmds as cmds
    if not cmds.pluginInfo("mtoa", query=True, loaded=True):
        try:
            cmds.loadPlugin("mtoa", quiet=True)
        except RuntimeError:
            raise RuntimeError(u"Arnold (mtoa) n'est pas chargé.")


def _export(nodes, path, compressed=False, bbox=True, mask=MASK_ASSET, frames=None):
    """arnoldExportAss robuste (gz géré à la main si MtoA l'oublie, cf. ASS_increment)."""
    import maya.cmds as cmds
    folder = os.path.dirname(path)
    if folder and not os.path.isdir(folder):
        os.makedirs(folder)
    ass_path = path[:-3] if path.lower().endswith(".gz") else path
    kw = dict(filename=ass_path, selected=True, mask=mask, lightLinks=False, shadowLinks=False,
              boundingBox=bbox, compressed=compressed)
    if frames:
        kw.update(startFrame=frames[0], endFrame=frames[1], frameStep=1)
    cmds.select(nodes, replace=True)
    cmds.arnoldExportAss(**kw)
    if frames:
        return ass_path
    if compressed and not os.path.exists(path) and os.path.exists(ass_path):
        with open(ass_path, "rb") as f_in, gzip.open(path, "wb") as f_out:
            shutil.copyfileobj(f_in, f_out)
        try:
            os.remove(ass_path)
        except OSError as e:          # le .ass.gz est écrit : le .ass en trop n'est pas grave
            print("[StandIn Tools] .ass temporaire gardé : %s" % e)
    if not compressed and not os.path.exists(path) and os.path.exists(path + ".gz"):
        with gzip.open(path + ".gz", "rb") as f_in, open(path, "wb") as f_out:
            shutil.copyfileobj(f_in, f_out)
        try:
            os.remove(path + ".gz")
        except OSError as e:
            print("[StandIn Tools] .gz temporaire gardé : %s" % e)
    if not os.path.exists(path):
        raise RuntimeError(u"Export lancé mais fichier absent : %s" % path)
    return path


def _first_frame_file(ass_path, start):
    """Fichier réellement écrit pour une plage (MtoA ajoute .0001 avant .ass)."""
    stem = ass_path[:-4] if ass_path.lower().endswith(".ass") else ass_path
    hits = sorted(glob.glob(stem + ".*.ass*")) or sorted(glob.glob(stem + "*.ass*"))
    return hits[0].replace("\\", "/") if hits else ass_path


def make_standin(path, name, matrix=None, parent=None, seq=False):
    import maya.cmds as cmds
    from jerem_toolbox.core import nomenclature
    suf = nomenclature.suffix("standin") or "_SI"
    tr = cmds.createNode("transform", name=name + suf)
    shape = cmds.createNode("aiStandIn", name=name + suf + "Shape", parent=tr)
    cmds.setAttr(shape + ".dso", path, type="string")
    if seq:
        cmds.setAttr(shape + ".useFrameExtension", 1)
    if parent:
        tr = cmds.parent(tr, parent)[0]
    if matrix:
        cmds.xform(tr, worldSpace=True, matrix=matrix)
    return cmds.ls(tr, long=True)[0]


def export(nodes, folder, mode="each", template=u"{name}", compressed=False, bbox=True,
           to_origin=True, frames=None, mask=MASK_ASSET, replace=False, version=None):
    """Exporte. mode : each (chaque objet) | children (chaque enfant) | single (un fichier).

    Retourne [(source, fichier, standin ou None)].
    """
    import maya.cmds as cmds
    from jerem_toolbox.core.maya_utils import undo_chunk
    _ensure_mtoa()
    nodes = cmds.ls(nodes, long=True, type="transform") or []
    if mode == "children":
        items = []
        for n in nodes:
            items += cmds.listRelatives(n, children=True, type="transform", fullPath=True) or []
    else:
        items = nodes
    if not items:
        return []
    ext = ".ass.gz" if compressed else ".ass"
    results = []
    keep_sel = cmds.ls(selection=True, long=True) or []
    with undo_chunk("standinExport"):
        groups = [items] if mode == "single" else [[x] for x in items]
        si_grp = None
        for grp in groups:
            head = grp[0]
            fname = export_name(head if mode != "single" else (nodes[0] if nodes else head), template, version)
            path = os.path.join(folder, fname + ext).replace("\\", "/")
            matrix = None
            if to_origin and mode != "single":
                matrix = cmds.xform(head, query=True, worldSpace=True, matrix=True)
                cmds.xform(head, worldSpace=True, matrix=[1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1])
            try:
                written = _export(grp, path, compressed, bbox, mask, frames)
            finally:
                if matrix:
                    cmds.xform(head, worldSpace=True, matrix=matrix)
            dso = _first_frame_file(written, frames[0]) if frames else written
            si = None
            if replace:
                if si_grp is None:
                    si_grp = cmds.ls(cmds.group(empty=True, name="STANDINS_grp", world=True), long=True)[0] \
                        if not cmds.objExists("|STANDINS_grp") else "|STANDINS_grp"
                si = make_standin(dso, fname, matrix, si_grp, seq=bool(frames))
                for g in grp:
                    cmds.setAttr(g + ".visibility", 0)
            results.append((grp if mode == "single" else head, dso, si))
    if keep_sel:
        cmds.select([x for x in keep_sel if cmds.objExists(x)], replace=True)
    return results


def status_rows(scope=None):
    """[(shape, transform, fichier, existe, version, dernière version, chemin dernière)]."""
    import maya.cmds as cmds
    rows = []
    for sh in standins(scope):
        tr = (cmds.listRelatives(sh, parent=True, fullPath=True) or [sh])[0]
        path = cmds.getAttr(sh + ".dso") or ""
        v, _w = version_of(path)
        lv, lpath = latest_version(path) if v is not None else (None, None)
        rows.append((sh, tr, path, os.path.exists(path), v, lv, lpath))
    return rows


def update_to_latest(shapes):
    import maya.cmds as cmds
    from jerem_toolbox.core.maya_utils import undo_chunk
    n = 0
    with undo_chunk("standinLatest"):
        for sh, _tr, path, _ok, v, lv, lpath in status_rows(shapes):
            if lv is not None and v is not None and lv > v and lpath:
                cmds.setAttr(sh + ".dso", lpath, type="string")
                n += 1
    return n


def version_up(source, standin_shape, compressed=None):
    """ASS_increment : exporte `source` vers la version suivante du fichier du StandIn et y pointe."""
    import maya.cmds as cmds
    _ensure_mtoa()
    current = cmds.getAttr(standin_shape + ".dso") or ""
    if not current.lower().endswith((".ass", ".ass.gz")):
        raise RuntimeError(u"Le StandIn ne pointe pas sur un .ass / .ass.gz : %s" % current)
    new = next_version(current)
    if not new:
        raise RuntimeError(u"Pas de version (_v001) dans le nom : %s" % os.path.basename(current))
    if os.path.exists(new):
        raise RuntimeError(u"%s existe déjà : utilise [Dernière version]." % os.path.basename(new))
    gz = current.lower().endswith(".gz") if compressed is None else compressed
    keep = cmds.ls(selection=True, long=True) or []
    try:
        _export([source], new, gz, True, MASK_ASSET)
    finally:
        if keep:
            cmds.select(keep, replace=True)
    cmds.setAttr(standin_shape + ".dso", new, type="string")
    return new


def set_display_mode(shapes, mode_index):
    import maya.cmds as cmds
    from jerem_toolbox.core.maya_utils import undo_chunk
    with undo_chunk("standinMode"):
        for sh in shapes:
            cmds.setAttr(sh + ".mode", mode_index)
    return len(shapes)


def display_modes():
    import maya.cmds as cmds
    try:
        enum = cmds.attributeQuery("mode", type="aiStandIn", listEnum=True)[0]
        return [e.split("=")[0] for e in enum.split(":")]
    except (RuntimeError, TypeError, IndexError):
        return [u"Bounding Box", u"Per Object Bounding Box", u"Polywire", u"Wireframe", u"Point Cloud",
                u"Shaded"]


def make_loop(shapes, frames, random_offset=False, seed=1):
    import maya.cmds as cmds
    from jerem_toolbox.core.maya_utils import undo_chunk
    rng = random.Random(seed)
    with undo_chunk("standinLoop"):
        for sh in shapes:
            clear_loop([sh], undo=False)
            cmds.setAttr(sh + ".useFrameExtension", 1)
            off = rng.randint(0, max(0, int(frames) - 1)) if random_offset else 0
            cmds.expression(string=loop_expression(sh, frames, off), object="", alwaysEvaluate=True,
                            unitConversion="all", name=sh.split("|")[-1] + "_loop")
    return len(shapes)


def clear_loop(shapes, undo=True):
    import maya.cmds as cmds
    from jerem_toolbox.core.maya_utils import undo_chunk

    def run():
        n = 0
        for sh in shapes:
            for src in cmds.listConnections(sh + ".frameNumber", source=True, destination=False) or []:
                if cmds.nodeType(src) == "expression":
                    cmds.delete(src)
                    n += 1
                else:
                    plug = cmds.connectionInfo(sh + ".frameNumber", sourceFromDestination=True)
                    if plug:
                        cmds.disconnectAttr(plug, sh + ".frameNumber")
                        n += 1
        return n
    if not undo:
        return run()
    with undo_chunk("standinUnloop"):
        return run()


# =========================================================================== UI
def show():
    import maya.cmds as cmds
    from jerem_toolbox.core import prefs, settings
    from jerem_toolbox.core.qt import QtCore, QtGui, QtWidgets
    from jerem_toolbox.ui import style
    from jerem_toolbox.ui.widgets import (ToolDialog, big_button, button, label, recent_button,
                                          remember_recent, row)

    class StandInTools(ToolDialog):
        TOOL_ID = "standin_tools"
        DEFAULT_SIZE = (640, 640)

        def build(self, layout):
            self.tabs = QtWidgets.QTabWidget()
            self.tabs.addTab(self._tab_export(), u"Exporter")
            self.tabs.addTab(self._tab_scene(), u"StandIns de la scène")
            self.tabs.addTab(self._tab_loop(), u"Boucle")
            self.tabs.setCurrentIndex(int(prefs.get("standin_tab", 0) or 0))
            self.tabs.currentChanged.connect(self._tab_changed)
            layout.addWidget(self.tabs, 1)

        def _tab_changed(self, i):
            prefs.set("standin_tab", i)
            if i == 1:
                self._refresh()

        # ------------------------------------------------------ exporter
        def _tab_export(self):
            w = QtWidgets.QWidget()
            v = QtWidgets.QVBoxLayout(w)
            self.mode = QtWidgets.QComboBox()
            for t, k in ((u"Un fichier par objet sélectionné", "each"),
                         (u"Un fichier par enfant du groupe sélectionné", "children"),
                         (u"Toute la sélection dans un seul fichier", "single")):
                self.mode.addItem(t, k)
            self.mode.setCurrentIndex(max(0, self.mode.findData(prefs.get("standin_mode", "each"))))
            v.addLayout(row(label(u"Mode", "dim", False), self.mode))
            self.folder = QtWidgets.QLineEdit(prefs.get("standin_dir", "") or "")
            self.folder.setPlaceholderText(u"Dossier des .ass")
            v.addLayout(row(self.folder, recent_button(self.folder, "standin_dir"),
                            button(u"...", self._pick_dir, kind="flat", tip=u"Choisir le dossier")))
            self.template = QtWidgets.QLineEdit(prefs.get("standin_template", u"{name}") or u"{name}")
            self.template.setToolTip(u"{name} = nom de l'objet. Ex : SET_{name}")
            self.ver = QtWidgets.QCheckBox(u"Ajouter _v001 au nom")
            self.ver.setChecked(bool(prefs.get("standin_version", True)))
            v.addLayout(row(label(u"Nom", "dim", False), self.template, self.ver))
            grid = QtWidgets.QGridLayout()
            self.o_origin = QtWidgets.QCheckBox(u"Recentrer à l'origine")
            self.o_origin.setToolTip(u"L'objet est exporté à l'origine ; le StandIn reprend sa position.")
            self.o_gz = QtWidgets.QCheckBox(u"Compresser (.ass.gz)")
            self.o_bbox = QtWidgets.QCheckBox(u"Bounding box dans le fichier")
            self.o_all = QtWidgets.QCheckBox(u"Tout exporter (lights, caméra...)")
            self.o_all.setToolTip(u"Par défaut : géométrie + shaders seulement (ce qu'un StandIn doit contenir).")
            self.o_replace = QtWidgets.QCheckBox(u"Remplacer par des StandIns (originaux cachés)")
            self.o_replace.setToolTip(u"Crée un StandIn au même endroit pour chaque fichier, sous STANDINS_grp.")
            for i, (cb, key, dflt) in enumerate(((self.o_origin, "origin", True), (self.o_gz, "gz", settings.get("standin_compress")),
                                                 (self.o_bbox, "bbox", True), (self.o_all, "all", False),
                                                 (self.o_replace, "replace", False))):
                cb.setChecked(bool(prefs.get("standin_" + key, dflt)))
                cb.toggled.connect(lambda val, k=key: prefs.set("standin_" + k, bool(val)))
                grid.addWidget(cb, i // 2, i % 2)
            v.addLayout(grid)
            self.anim = QtWidgets.QCheckBox(u"Séquence (plage d'images)")
            self.f0 = QtWidgets.QSpinBox()
            self.f1 = QtWidgets.QSpinBox()
            for sp in (self.f0, self.f1):
                sp.setRange(-100000, 100000)
            try:
                self.f0.setValue(int(cmds.playbackOptions(query=True, minTime=True)))
                self.f1.setValue(int(cmds.playbackOptions(query=True, maxTime=True)))
            except Exception:
                self.f1.setValue(24)
            v.addLayout(row(self.anim, label(u"de", "dim", False), self.f0, label(u"à", "dim", False), self.f1,
                            None))
            v.addStretch(1)
            v.addWidget(big_button(u"EXPORTER EN .ASS", self._export,
                                   tip=u"Sur la sélection. Fichiers écrits sur le disque ; Ctrl+Z annule "
                                       u"seulement le remplacement par StandIns."))
            return w

        def _pick_dir(self):
            d = QtWidgets.QFileDialog.getExistingDirectory(self, u"Dossier des .ass", self.folder.text())
            if d:
                self.folder.setText(d)

        def _export(self):
            folder = self.folder.text().strip()
            sel = cmds.ls(selection=True, long=True, type="transform") or []
            if not folder:
                self.status(u"Choisis le dossier des .ass.", "warn")
                return
            if not sel:
                self.status(u"Sélectionne ce qu'il faut exporter.", "warn")
                return
            prefs.set("standin_dir", folder)
            remember_recent("standin_dir", folder)
            prefs.set("standin_mode", self.mode.currentData())
            prefs.set("standin_template", self.template.text())
            prefs.set("standin_version", self.ver.isChecked())
            frames = (self.f0.value(), self.f1.value()) if self.anim.isChecked() else None
            QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.WaitCursor)
            try:
                res = export(sel, folder, self.mode.currentData(), self.template.text() or u"{name}",
                             self.o_gz.isChecked(), self.o_bbox.isChecked(), self.o_origin.isChecked(),
                             frames, MASK_ALL if self.o_all.isChecked() else MASK_ASSET,
                             self.o_replace.isChecked(), 1 if self.ver.isChecked() else None)
            except Exception as e:
                self.status(u"Export arrêté : %s" % e, "error")
                import traceback
                traceback.print_exc()
                return
            finally:
                QtWidgets.QApplication.restoreOverrideCursor()
            for _src, path, _si in res:
                print("[%s] -> %s" % (TOOL, path))
            self.status(u"%d fichier(s) .ass dans %s%s" % (
                len(res), folder, u", remplacés par des StandIns (Ctrl+Z pour revenir)"
                if self.o_replace.isChecked() else u""), "ok" if res else "warn")

        # ------------------------------------------------------ scene
        def _tab_scene(self):
            w = QtWidgets.QWidget()
            v = QtWidgets.QVBoxLayout(w)
            self.table = QtWidgets.QTableWidget(0, 4)
            self.table.setHorizontalHeaderLabels([u"StandIn", u"Fichier", u"Version", u"État"])
            hh = self.table.horizontalHeader()
            hh.setSectionResizeMode(QtWidgets.QHeaderView.ResizeToContents)
            hh.setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
            self.table.verticalHeader().setVisible(False)
            self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
            self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
            self.table.setAlternatingRowColors(True)
            self.table.itemSelectionChanged.connect(self._select_rows)
            v.addWidget(self.table, 1)
            v.addWidget(big_button(u"↑  TOUT METTRE À LA DERNIÈRE VERSION", self._latest,
                                   tip=u"Les lignes sélectionnées, sinon tous les StandIns en retard."))
            self.modes = QtWidgets.QComboBox()
            for i, m in enumerate(display_modes()):
                self.modes.addItem(m, i)
            v.addLayout(row(button(u"Rafraîchir", self._refresh, kind="flat"),
                            button(u"Nouvelle version (exporter)...", self._version_up, kind="flat",
                                   tip=u"Sélectionne la SOURCE puis le StandIn : la source est exportée "
                                       u"en _v+1 et le StandIn pointe dessus."),
                            None, label(u"Affichage", "dim", False), self.modes,
                            button(u"Appliquer", self._mode, kind="flat")))
            return w

        def _refresh(self):
            self.rows = status_rows()
            self.table.setRowCount(len(self.rows))
            late = missing = 0
            for i, (sh, tr, path, ok, v, lv, _lp) in enumerate(self.rows):
                self.table.setItem(i, 0, QtWidgets.QTableWidgetItem(tr.split("|")[-1]))
                it = QtWidgets.QTableWidgetItem(os.path.basename(path))
                it.setToolTip(path)
                self.table.setItem(i, 1, it)
                self.table.setItem(i, 2, QtWidgets.QTableWidgetItem(u"v%03d" % v if v is not None else u"-"))
                if not ok:
                    txt, col = u"✖ introuvable", "danger"
                    missing += 1
                elif lv is not None and v is not None and lv > v:
                    txt, col = u"↑ v%03d disponible" % lv, "edit"
                    late += 1
                else:
                    txt, col = u"✔ à jour", "safe"
                st = QtWidgets.QTableWidgetItem(txt)
                st.setForeground(QtGui.QBrush(QtGui.QColor(style.C[col])))
                self.table.setItem(i, 3, st)
            self.status(u"%d StandIn(s) : %d en retard, %d introuvable(s)%s." % (
                len(self.rows), late, missing, u" (Path Mapper pour les chemins)" if missing else u""),
                "warn" if (late or missing) else "ok")

        def _picked(self):
            rows = sorted({i.row() for i in self.table.selectionModel().selectedRows()})
            return [self.rows[r][0] for r in rows if r < len(self.rows)]

        def _select_rows(self):
            sel = [cmds.listRelatives(s, parent=True, fullPath=True)[0] for s in self._picked()]
            if sel:
                cmds.select(sel, replace=True)

        def _latest(self):
            shapes = self._picked() or [r[0] for r in getattr(self, "rows", [])]
            n = update_to_latest(shapes)
            self._refresh()
            self.status(u"%d StandIn(s) passé(s) à la dernière version. Ctrl+Z pour annuler." % n,
                        "ok" if n else "info")

        def _version_up(self):
            sel = cmds.ls(orderedSelection=True, long=True) or []
            si = [s for s in sel if standins([s])]
            src = [s for s in sel if not standins([s])]
            if len(si) != 1 or len(src) != 1:
                self.status(u"Sélectionne la SOURCE (l'objet) puis UN StandIn.", "warn")
                return
            try:
                new = version_up(src[0], standins(si)[0])
            except Exception as e:
                self.status(u"%s" % e, "error")
                return
            self._refresh()
            self.status(u"Nouvelle version : %s" % os.path.basename(new), "ok")

        def _mode(self):
            shapes = self._picked() or standins(cmds.ls(selection=True, long=True)) or \
                [r[0] for r in getattr(self, "rows", [])]
            n = set_display_mode(shapes, self.modes.currentData())
            self.status(u"Affichage « %s » sur %d StandIn(s)." % (self.modes.currentText(), n), "ok")

        # ------------------------------------------------------ boucle
        def _tab_loop(self):
            w = QtWidgets.QWidget()
            v = QtWidgets.QVBoxLayout(w)
            v.addWidget(label(u"Une séquence .ass (arbres au vent, drapeaux, foule) qui boucle à l'infini. "
                              u"Sélectionne les StandIns.", "faint"))
            self.frames = QtWidgets.QSpinBox()
            self.frames.setRange(1, 100000)
            self.frames.setValue(int(prefs.get("standin_loop", 24) or 24))
            self.frames.setSuffix(u" images")
            self.rand = QtWidgets.QCheckBox(u"Décalage aléatoire par StandIn (désynchroniser)")
            self.rand.setChecked(True)
            self.seed = QtWidgets.QSpinBox()
            self.seed.setRange(0, 9999)
            self.seed.setValue(1)
            self.seed.setPrefix(u"seed ")
            v.addLayout(row(label(u"Longueur de la boucle", "dim", False), self.frames, None))
            v.addLayout(row(self.rand, self.seed, None))
            v.addStretch(1)
            v.addWidget(big_button(u"BOUCLER LA SÉLECTION", self._loop))
            v.addLayout(row(None, button(u"Retirer la boucle", self._unloop, kind="flat")))
            return w

        def _loop(self):
            shapes = standins(cmds.ls(selection=True, long=True))
            if not shapes:
                self.status(u"Sélectionne des StandIns.", "warn")
                return
            prefs.set("standin_loop", self.frames.value())
            n = make_loop(shapes, self.frames.value(), self.rand.isChecked(), self.seed.value())
            self.status(u"%d StandIn(s) en boucle sur %d images. Ctrl+Z pour annuler." % (
                n, self.frames.value()), "ok")

        def _unloop(self):
            n = clear_loop(standins(cmds.ls(selection=True, long=True)))
            self.status(u"%d boucle(s) retirée(s)." % n, "ok" if n else "info")

    return StandInTools.launch()
