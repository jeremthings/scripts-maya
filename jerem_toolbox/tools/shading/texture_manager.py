# -*- coding: utf-8 -*-
"""
Texture & Colorspace Manager - toutes les textures de la scene dans un tableau.

Colonnes : file node | fichier | trouve ? | role devine | colorspace | UDIM | filtre
Lignes rouges  = fichier introuvable
Lignes orange  = colorspace suspect (donnee en sRGB, couleur en Raw)

Actions (sur les lignes selectionnees, ou toutes si aucune) :
    Colorspace AUTO      couleur -> sRGB / ACEScg (au choix), donnees -> Raw
    Colorspace force     n'importe quel espace de la config OCIO
    UDIM on / off        uvTilingMode + <UDIM> dans le chemin
    Filtre off / mipmap
    Repath               chercher / remplacer dans le chemin
    Retrouver            cherche les fichiers manquants dans un dossier (recursif)

Toujours : "ignore color space file rules" est active sur les noeuds modifies,
sinon Maya peut remettre son colorspace a lui quand le chemin change.

Remplace : colorspace_batch.py, colorspace_wish.py, setup_filenodes.py,
set_udim.py, convert_paths.py.
"""
from __future__ import print_function

import os
import re

import maya.cmds as cmds

from jerem_toolbox.core import colorspace
from jerem_toolbox.core.maya_utils import undo_chunk

UDIM_NUM_RE = re.compile(r"(?<=[._])1\d{3}(?=[._])")
TILE_RE = re.compile(r"<udim>|<uvtile>|u<u>_v<v>", re.IGNORECASE)


def file_nodes():
    return sorted(cmds.ls(type="file") or [])


def resolve(path):
    if not path:
        return ""
    if os.path.isabs(path):
        return path
    try:
        return cmds.workspace(expandName=path)
    except RuntimeError:
        return path


def exists(path):
    path = resolve(path)
    if not path:
        return False
    folder, base = os.path.split(path)
    if TILE_RE.search(base):
        pat = ".*".join(re.escape(p) for p in TILE_RE.split(base)) + "$"
        try:
            return any(re.match(pat, f, re.IGNORECASE) for f in os.listdir(folder))
        except OSError:
            return False
    return os.path.isfile(path)


def info_of(node):
    path = cmds.getAttr(node + ".fileTextureName") or ""
    try:
        cs = cmds.getAttr(node + ".colorSpace") or ""
    except (RuntimeError, ValueError):
        cs = ""
    role = colorspace.guess_role(path)
    udim = cmds.getAttr(node + ".uvTilingMode") if cmds.attributeQuery(
        "uvTilingMode", node=node, exists=True) else 0
    filt = cmds.getAttr(node + ".filterType")
    suspect = (role == "data" and cs and not colorspace.is_raw(cs)) or \
              (role == "color" and colorspace.is_raw(cs))
    return dict(node=node, path=path, exists=exists(path), cs=cs, role=role,
                udim=udim, filter=filt, suspect=bool(suspect))


def _set_cs(node, space):
    cmds.setAttr(node + ".ignoreColorSpaceFileRules", 1)
    cmds.setAttr(node + ".colorSpace", space, type="string")


def auto_colorspace(nodes, color_role="srgb"):
    """Couleur -> color_role (srgb / acescg / rec709 / linear), donnees -> Raw."""
    spaces = colorspace.available_spaces()
    raw = colorspace.find("raw", spaces)
    col = colorspace.find(color_role, spaces)
    done, unknown = 0, []
    with undo_chunk("tmAutoColorspace"):
        for n in nodes:
            role = colorspace.guess_role(cmds.getAttr(n + ".fileTextureName") or "")
            target = raw if role == "data" else col if role == "color" else ""
            if not target:
                unknown.append(n)
                continue
            try:
                _set_cs(n, target)
                cmds.setAttr(n + ".alphaIsLuminance", 1 if role == "data" else 0)
                done += 1
            except RuntimeError as e:
                print("[Texture Manager] %s : %s" % (n, e))
    return done, unknown


def force_colorspace(nodes, space):
    with undo_chunk("tmForceColorspace"):
        for n in nodes:
            _set_cs(n, space)
    return len(nodes)


def set_udim(nodes, on=True):
    with undo_chunk("tmUdim"):
        for n in nodes:
            path = cmds.getAttr(n + ".fileTextureName") or ""
            if on:
                cmds.setAttr(n + ".uvTilingMode", 3)   # UDIM (Mari)
                new = UDIM_NUM_RE.sub("<UDIM>", path, count=1)
            else:
                cmds.setAttr(n + ".uvTilingMode", 0)
                new = re.sub(r"<udim>", "1001", path, flags=re.IGNORECASE)
            if new != path:
                cmds.setAttr(n + ".fileTextureName", new, type="string")
    return len(nodes)


def set_filter(nodes, filter_type=0):
    """0 = Off, 1 = Mipmap."""
    with undo_chunk("tmFilter"):
        for n in nodes:
            cmds.setAttr(n + ".filterType", filter_type)
    return len(nodes)


def repath(nodes, find, replace):
    """Remplace find par replace dans le chemin (separateurs / et \\ indifferents)."""
    done = 0
    f_norm = find.replace("\\", "/")
    r_norm = replace.replace("\\", "/")
    with undo_chunk("tmRepath"):
        for n in nodes:
            path = (cmds.getAttr(n + ".fileTextureName") or "").replace("\\", "/")
            if f_norm and f_norm in path:
                cs = cmds.getAttr(n + ".colorSpace")
                cmds.setAttr(n + ".fileTextureName", path.replace(f_norm, r_norm), type="string")
                _set_cs(n, cs)   # garder le colorspace choisi
                done += 1
    return done


def relink_missing(nodes, search_root):
    """Pour chaque fichier introuvable, cherche le meme nom dans search_root (recursif)."""
    index = {}
    for root, _, files in os.walk(search_root):
        for f in files:
            index.setdefault(f.lower(), os.path.join(root, f).replace("\\", "/"))
    found, missing = 0, []
    with undo_chunk("tmRelink"):
        for n in nodes:
            path = cmds.getAttr(n + ".fileTextureName") or ""
            if exists(path):
                continue
            base = os.path.basename(path.replace("\\", "/"))
            key = base.lower()
            hit = index.get(key)
            if hit is None and TILE_RE.search(base):
                pat = re.compile(".*".join(re.escape(p) for p in TILE_RE.split(base)) + "$", re.I)
                for k, v in index.items():
                    if pat.match(k):
                        hit = os.path.join(os.path.dirname(v), base).replace("\\", "/")
                        break
            if hit:
                cs = cmds.getAttr(n + ".colorSpace")
                cmds.setAttr(n + ".fileTextureName", hit, type="string")
                _set_cs(n, cs)
                found += 1
            else:
                missing.append(n)
    return found, missing


# --------------------------------------------------------------------------- UI
def edit_suffixes_dialog(parent=None, on_saved=None):
    """Éditeur de la table des suffixes de textures (Texture Manager et Paramètres)."""
    from jerem_toolbox.core.qt import QtWidgets
    from jerem_toolbox.ui import style
    from jerem_toolbox.ui.widgets import button, label, row
    from jerem_toolbox.core import prefs
    dlg = QtWidgets.QDialog(parent)
    dlg.setWindowTitle(u"Suffixes de textures")
    dlg.setStyleSheet(style.QSS)
    dlg.setObjectName("jtbDialog")
    dlg.resize(360, 460)
    v = QtWidgets.QVBoxLayout(dlg)
    v.addWidget(label(u"Un suffixe par ligne. Les suffixes d'une lettre ne comptent "
                      u"qu'en fin de nom (T_Rock_D, Wall_N). Couleur = sRGB / ACEScg, "
                      u"donnée = Raw.", "dim"))
    table = QtWidgets.QTableWidget(0, 2)
    table.setHorizontalHeaderLabels([u"Suffixe", u"Rôle"])
    table.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Stretch)
    table.verticalHeader().setVisible(False)

    def add_row(tok="", role="data"):
        r = table.rowCount()
        table.insertRow(r)
        table.setItem(r, 0, QtWidgets.QTableWidgetItem(tok))
        cb = QtWidgets.QComboBox()
        cb.addItem(u"couleur", "color")
        cb.addItem(u"donnée", "data")
        cb.setCurrentIndex(0 if role == "color" else 1)
        table.setCellWidget(r, 1, cb)

    def fill(rows):
        table.setRowCount(0)
        for t, r in rows:
            add_row(t, r)
    fill(colorspace.user_suffixes())
    v.addWidget(table, 1)

    def save():
        rows = []
        for r in range(table.rowCount()):
            it = table.item(r, 0)
            tok = (it.text() if it else "").strip().lower().lstrip("_")
            if tok:
                rows.append([tok, table.cellWidget(r, 1).currentData()])
        prefs.set(colorspace.SUFFIX_PREF, rows)
        dlg.accept()
        if on_saved:
            on_saved(len(rows))

    def remove():
        rows = sorted({i.row() for i in table.selectedIndexes()}, reverse=True)
        for r in rows:
            table.removeRow(r)
    v.addLayout(row(button(u"+ Ajouter", lambda: add_row(), kind="flat"),
                    button(u"Retirer", remove, kind="flat"),
                    button(u"Défauts", lambda: fill(colorspace.DEFAULT_SUFFIXES), kind="flat"),
                    None, button(u"Enregistrer", save, kind="primary")))
    dlg.show()
    return dlg


def show():
    from jerem_toolbox import launcher
    from jerem_toolbox.core.qt import QtCore, QtGui, QtWidgets
    from jerem_toolbox.ui import style
    from jerem_toolbox.ui.widgets import ToolDialog, button, label, row

    COLS = [u"File node", u"Fichier", u"Trouvé", u"Rôle", u"Colorspace", u"UDIM", u"Filtre"]

    class TextureManager(ToolDialog):
        TOOL_ID = "texture_manager"
        DEFAULT_SIZE = (980, 680)

        def build(self, layout):
            self.rows = []
            self.cm_label = label(colorspace.settings_summary(), "faint")
            self.filter_edit = QtWidgets.QLineEdit()
            self.filter_edit.setPlaceholderText(u"Filtrer (nom de node ou chemin)...")
            self.filter_edit.textChanged.connect(self._apply_filter)
            self.only_issues = QtWidgets.QCheckBox(u"Seulement les problèmes")
            self.only_issues.toggled.connect(self._apply_filter)
            layout.addLayout(row(self.filter_edit, self.only_issues,
                                 button(u"Rafraîchir", self.refresh, kind="flat")))
            layout.addWidget(self.cm_label)

            self.table = QtWidgets.QTableWidget(0, len(COLS))
            self.table.setHorizontalHeaderLabels(COLS)
            hh = self.table.horizontalHeader()
            hh.setSectionResizeMode(QtWidgets.QHeaderView.ResizeToContents)
            hh.setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
            self.table.verticalHeader().setVisible(False)
            self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
            self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
            self.table.setAlternatingRowColors(True)
            self.table.setSortingEnabled(True)
            self.table.itemSelectionChanged.connect(self._sel_changed)
            self.table.itemDoubleClicked.connect(lambda *_: self._select_in_maya())
            layout.addWidget(self.table, 1)

            # --- colorspace
            cs_box = QtWidgets.QGroupBox(u"Colorspace")
            g = QtWidgets.QHBoxLayout(cs_box)
            self.color_role = QtWidgets.QComboBox()
            for txt, role in ((u"Couleur en sRGB", "srgb"), (u"Couleur en ACEScg", "acescg"),
                              (u"Couleur en Rec709", "rec709"), (u"Couleur en Linéaire", "linear")):
                self.color_role.addItem(txt, role)
            g.addWidget(button(u"AUTO", self._auto_cs, kind="primary",
                               tip=u"D'après le nom du fichier : basecolor/diffuse/emissive -> "
                                   u"couleur, roughness/metal/normal/height/mask -> Raw."))
            g.addWidget(self.color_role)
            g.addWidget(button(u"Suffixes...", self._edit_suffixes, kind="flat",
                               tip=u"Table des suffixes courts (_D, _N, _R, _ORM...) : "
                                   u"lequel est une couleur, lequel une donnée."))
            g.addSpacing(16)
            self.space_combo = QtWidgets.QComboBox()
            self.space_combo.addItems(colorspace.available_spaces())
            g.addWidget(label(u"Forcer :", "dim", False))
            g.addWidget(self.space_combo, 1)
            g.addWidget(button(u"Appliquer", self._force_cs))
            layout.addWidget(cs_box)

            # --- reglages + chemins
            opt_box = QtWidgets.QGroupBox(u"Réglages et chemins")
            v = QtWidgets.QVBoxLayout(opt_box)
            v.addLayout(row(button(u"UDIM on", lambda: self._do(set_udim, True)),
                            button(u"UDIM off", lambda: self._do(set_udim, False)),
                            button(u"Filtre off", lambda: self._do(set_filter, 0),
                                   tip=u"Recommandé pour Arnold (il filtre lui-même)."),
                            button(u"Filtre mipmap", lambda: self._do(set_filter, 1)),
                            None,
                            button(u"Sélectionner les nodes", self._select_in_maya, kind="flat")))
            self.find_edit = QtWidgets.QLineEdit()
            self.find_edit.setPlaceholderText(u"Remplacer dans le chemin : ancien  (ex : D:/old_project/)")
            self.repl_edit = QtWidgets.QLineEdit()
            self.repl_edit.setPlaceholderText(u"nouveau  (ex : //serveur/projet/)")
            v.addLayout(row(self.find_edit, self.repl_edit, button(u"Remplacer", self._repath, tip=u"Remplace ce texte dans le chemin des textures listées.")))
            v.addLayout(row(button(u"Path Mapper (table De -> Vers, toute la scène)...",
                                   lambda: launcher.run_tool("path_mapper"), kind="flat",
                                   tip=u"Remapper d'un coup textures, StandIns, caches, références.")))
            v.addLayout(row(button(u"Retrouver les fichiers manquants dans un dossier...",
                                   self._relink, tip=u"Cherche chaque fichier manquant par son "
                                                     u"nom dans le dossier choisi et ses sous-dossiers."),
                            stretch=True))
            layout.addWidget(opt_box)
            self.refresh()

        # ---------------------------------------------------------------- data
        def refresh(self):
            self.table.setSortingEnabled(False)
            infos = [info_of(n) for n in file_nodes()]
            self.table.setRowCount(len(infos))
            red = QtGui.QColor(style.C["danger"])
            orange = QtGui.QColor(style.C["edit"])
            dim = QtGui.QColor(style.C["text_dim"])
            missing = suspects = 0
            for r, i in enumerate(infos):
                vals = [i["node"], i["path"], u"oui" if i["exists"] else u"NON",
                        {"color": u"couleur", "data": u"donnée"}.get(i["role"], u"?"),
                        i["cs"], u"oui" if i["udim"] else u"-",
                        {0: u"off", 1: u"mipmap"}.get(i["filter"], str(i["filter"]))]
                for c, val in enumerate(vals):
                    it = QtWidgets.QTableWidgetItem(val)
                    it.setData(QtCore.Qt.UserRole, i["node"])
                    it.setData(QtCore.Qt.UserRole + 1, (not i["exists"]) or i["suspect"])
                    if c == 1:
                        it.setToolTip(resolve(i["path"]))
                    if not i["exists"] and c in (1, 2):
                        it.setForeground(QtGui.QBrush(red))
                    elif i["suspect"] and c in (3, 4):
                        it.setForeground(QtGui.QBrush(orange))
                    elif c in (3, 5, 6):
                        it.setForeground(QtGui.QBrush(dim))
                    self.table.setItem(r, c, it)
                missing += 0 if i["exists"] else 1
                suspects += 1 if i["suspect"] else 0
            self.table.setSortingEnabled(True)
            self.cm_label.setText(colorspace.settings_summary())
            self._apply_filter()
            lvl = "ok" if not (missing or suspects) else "warn"
            self.status(u"%d texture(s) : %d introuvable(s), %d colorspace suspect(s)."
                        % (len(infos), missing, suspects), lvl)

        def _apply_filter(self, *_):
            txt = self.filter_edit.text().lower()
            only = self.only_issues.isChecked()
            for r in range(self.table.rowCount()):
                node = (self.table.item(r, 0).text() or "").lower()
                path = (self.table.item(r, 1).text() or "").lower()
                issue = bool(self.table.item(r, 0).data(QtCore.Qt.UserRole + 1))
                hide = (txt and txt not in node and txt not in path) or (only and not issue)
                self.table.setRowHidden(r, bool(hide))

        def targets(self):
            rows = sorted({i.row() for i in self.table.selectedIndexes()})
            if not rows:
                rows = [r for r in range(self.table.rowCount()) if not self.table.isRowHidden(r)]
            return [self.table.item(r, 0).text() for r in rows]

        def _sel_changed(self):
            n = len({i.row() for i in self.table.selectedIndexes()})
            if n:
                self.status(u"%d ligne(s) sélectionnée(s) : les actions s'appliquent à elles." % n)

        # ---------------------------------------------------------------- actions
        def _do(self, func, *args):
            nodes = self.targets()
            func(nodes, *args)
            self.refresh()
            self.status(u"%d texture(s) modifiée(s). Ctrl+Z pour annuler." % len(nodes), "ok")

        def _auto_cs(self):
            nodes = self.targets()
            done, unknown = auto_colorspace(nodes, self.color_role.currentData())
            self.refresh()
            msg = u"Colorspace AUTO : %d réglée(s)." % done
            if unknown:
                msg += u" %d non devinée(s) (nom ambigu) : règle-les avec 'Forcer'." % len(unknown)
            self.status(msg, "ok" if not unknown else "warn")

        def _edit_suffixes(self):
            edit_suffixes_dialog(self, lambda n: (self.refresh(), self.status(
                u"%d suffixe(s) enregistré(s)." % n, "ok")))

        def _force_cs(self):
            space = self.space_combo.currentText()
            n = force_colorspace(self.targets(), space)
            self.refresh()
            self.status(u"%d texture(s) en '%s'." % (n, space), "ok")

        def _repath(self):
            f, r = self.find_edit.text(), self.repl_edit.text()
            if not f:
                self.status(u"Indique la partie du chemin à remplacer.", "warn")
                return
            n = repath(self.targets(), f, r)
            self.refresh()
            self.status(u"Repath : %d chemin(s) modifié(s)." % n, "ok" if n else "warn")

        def _relink(self):
            folder = cmds.fileDialog2(fileMode=3, caption=u"Dossier où chercher les textures")
            if not folder:
                return
            found, missing = relink_missing(self.targets(), folder[0])
            self.refresh()
            self.status(u"Retrouvé(s) : %d. Toujours introuvable(s) : %d." % (found, len(missing)),
                        "ok" if not missing else "warn")

        def _select_in_maya(self):
            nodes = [n for n in self.targets() if cmds.objExists(n)]
            if nodes:
                cmds.select(nodes, replace=True)

    return TextureManager.launch()
