# -*- coding: utf-8 -*-
"""
Path Mapper - remapper TOUS les chemins de la scène avec une table de règles.

    Scène ouverte sur un autre poste, un autre OS, un autre disque, une archive :
        D:/projets/          ->  /mnt/projets/
        //serveur/banque/    ->  P:/banque/
    La table s'applique d'un coup aux textures, textures Arnold, StandIns, volumes,
    caches Alembic / GPU, image planes, profils IES et (option) références.

    - APERÇU avant d'appliquer : avant / après / le nouveau fichier existe-t-il ?
    - Par défaut, on ne change un chemin que si le nouveau fichier EXISTE (garde-fou).
    - « Deviner » : montre un fichier introuvable et l'endroit où il est vraiment,
      la règle est calculée toute seule (dossiers communs en fin de chemin).
    - Table gardée dans tes préférences, import / export JSON (une table par studio, projet...).
    - Un seul Ctrl+Z (sauf références : Maya ne sait pas annuler un rechargement).

Nectar de jj_convertFilePath (Linux <-> Windows codé en dur pour un studio), rendu générique :
aucun chemin n'est écrit dans l'outil, tout est dans TA table.
"""
from __future__ import print_function

import glob
import os
import re

TOOL = "Path Mapper"
PREF = "path_rules"
FORMAT = "jerem_toolbox_path_rules"

# (type de noeud, attribut, famille, libelle)
KINDS = [
    ("file", "fileTextureName", "textures", u"Texture"),
    ("aiImage", "filename", "textures", u"Texture Arnold"),
    ("aiStandIn", "dso", "standins", u"StandIn"),
    ("aiVolume", "filename", "volumes", u"Volume"),
    ("AlembicNode", "abc_File", "caches", u"Alembic"),
    ("gpuCache", "cacheFileName", "caches", u"GPU cache"),
    ("imagePlane", "imageName", "planes", u"Image plane"),
    ("aiPhotometricLight", "aiFilename", "ies", u"IES"),
]
FAMILIES = [("textures", u"Textures"), ("standins", u"StandIns"), ("volumes", u"Volumes"),
            ("caches", u"Caches"), ("planes", u"Image planes"), ("ies", u"IES"),
            ("references", u"Références")]
TOKENS_RE = re.compile(r"(<udim>|<UDIM>|<f>|<F>|<frame>|<UVTILE>|<uvtile>|#+|%0\dd|\$F\d?)")


# =========================================================================== pur (teste)
def norm(path):
    return (path or u"").replace("\\", "/")


def clean_rules(rules):
    """Règles valides : {"from", "to", "enabled"} ; vides et doublons retirés."""
    out, seen = [], set()
    for r in rules or []:
        src = norm((r or {}).get("from", u"")).strip()
        if not src or src in seen:
            continue
        seen.add(src)
        out.append({"from": src, "to": norm(r.get("to", u"")).strip(), "enabled": bool(r.get("enabled", True))})
    return out


def apply_rules(path, rules, sep="/"):
    """Nouveau chemin (ou le même). Première règle qui correspond, insensible à la casse
    (lettres de lecteur Windows), le reste du chemin est gardé tel quel."""
    p = norm(path)
    if not p:
        return path
    for r in rules:
        if not r.get("enabled", True):
            continue
        src = norm(r["from"])
        if p.lower().startswith(src.lower()):
            dst, rest = norm(r["to"]), p[len(src):]
            if dst.endswith("/") and rest.startswith("/"):
                rest = rest[1:]
            elif dst and not dst.endswith("/") and rest and not rest.startswith("/") and src.endswith("/"):
                rest = "/" + rest
            new = dst + rest
            return new.replace("/", "\\") if sep == "\\" else new
    return path


def derive_rule(missing, found):
    """Règle déduite d'un chemin introuvable et de l'endroit où le fichier est vraiment.

    D:/old/proj/tex/wood.png + /mnt/new/proj/tex/wood.png -> ("D:/old/", "/mnt/new/")
    Retourne None si les noms de fichier diffèrent.
    """
    a = [x for x in norm(missing).split("/")]
    b = [x for x in norm(found).split("/")]
    if not a or not b or a[-1].lower() != b[-1].lower():
        return None
    k = 0
    while k < min(len(a), len(b)) - 1 and a[-1 - k].lower() == b[-1 - k].lower():
        k += 1
    src = "/".join(a[:len(a) - k])
    dst = "/".join(b[:len(b) - k])
    if src.lower() == dst.lower():
        return None
    return (src + "/" if src else src), (dst + "/" if dst else dst)


def pattern_of(path):
    """Chemin avec ses jetons (UDIM, frame, ####) remplacés par * pour vérifier l'existence."""
    return TOKENS_RE.sub("*", norm(path))


def exists_any(path):
    if not path:
        return False
    p = norm(path)
    if TOKENS_RE.search(p):
        return bool(glob.glob(pattern_of(p)))
    return os.path.exists(p)


# =========================================================================== Maya
def load_rules():
    from jerem_toolbox.core import prefs
    return clean_rules(prefs.get(PREF, []) or [])


def save_rules(rules):
    from jerem_toolbox.core import prefs
    prefs.set(PREF, clean_rules(rules))


def export_rules(path, rules):
    from jerem_toolbox.core import settings_io
    settings_io.write_json(path, {"format": FORMAT, "rules": clean_rules(rules)})


def import_rules(path):
    from jerem_toolbox.core import settings_io
    doc = settings_io.read_json(path, {}) or {}
    if doc.get("format") != FORMAT:
        raise ValueError(u"Ce fichier n'est pas une table de Path Mapper.")
    return clean_rules(doc.get("rules"))


def scene_paths(families=None):
    """[(noeud, attribut, libelle, chemin)] des chemins de la scène (références à part)."""
    import maya.cmds as cmds
    fams = set(families or [f for f, _l in FAMILIES])
    known = set(cmds.allNodeTypes() or [])
    out = []
    for ntype, attr, fam, lab in KINDS:
        if fam not in fams or ntype not in known:     # plugin absent (mtoa, Alembic...)
            continue
        for node in cmds.ls(type=ntype) or []:
            try:
                if cmds.referenceQuery(node, isNodeReferenced=True):
                    continue
            except RuntimeError:
                pass
            try:
                p = cmds.getAttr("%s.%s" % (node, attr))
            except (RuntimeError, ValueError):
                continue
            if p:
                out.append((node, attr, lab, p))
    if "references" in fams:
        for ref in cmds.ls(type="reference") or []:
            if ref.endswith("sharedReferenceNode"):
                continue
            try:
                p = cmds.referenceQuery(ref, filename=True, withoutCopyNumber=True)
            except RuntimeError:
                continue
            out.append((ref, None, u"Référence", p))
    return out


def plan(rules, families=None, sep="/"):
    """[(noeud, attribut, libelle, avant, après, existe_avant, existe_après)] des chemins touchés."""
    rules = clean_rules(rules)
    out = []
    for node, attr, lab, old in scene_paths(families):
        new = apply_rules(old, rules, sep)
        if new == old:
            continue
        out.append((node, attr, lab, old, new, exists_any(old), exists_any(new)))
    return out


def apply(rows, only_existing=True):
    """Applique un plan. Retourne (changés, ignorés, références rechargées)."""
    import maya.cmds as cmds
    from jerem_toolbox.core.maya_utils import undo_chunk
    done = skipped = refs = 0
    with undo_chunk("pathMapper"):
        for node, attr, _lab, _old, new, _eo, en in rows:
            if attr is None:
                continue
            if only_existing and not en:
                skipped += 1
                continue
            try:
                cmds.setAttr("%s.%s" % (node, attr), new, type="string")
                done += 1
            except RuntimeError as e:
                print("[%s] %s : %s" % (TOOL, node, e))
                skipped += 1
    for node, attr, _lab, _old, new, _eo, en in rows:          # hors undo : Maya ne sait pas
        if attr is not None:
            continue
        if only_existing and not en:
            skipped += 1
            continue
        try:
            cmds.file(new, loadReference=node)
            refs += 1
        except RuntimeError as e:
            print("[%s] référence %s : %s" % (TOOL, node, e))
            skipped += 1
    return done, skipped, refs


def missing_paths(families=None):
    return [(n, a, l, p) for n, a, l, p in scene_paths(families) if not exists_any(p)]


def guess_rules(folder, families=None, limit=20000):
    """Cherche dans un dossier les fichiers introuvables de la scène ; règles proposées
    [(de, vers, nb de fichiers expliqués)], la plus utile en premier."""
    index = {}
    n = 0
    for root, _dirs, files in os.walk(folder):
        for f in files:
            index.setdefault(f.lower(), os.path.join(root, f))
            n += 1
            if n > limit:
                break
        if n > limit:
            break
    votes = {}
    for _node, _attr, _lab, p in missing_paths(families):
        base = os.path.basename(norm(p))
        if TOKENS_RE.search(base):                         # UDIM / sequence : une tuile suffit
            hits = [k for k in index if re.match(pattern_of(base).lower().replace(".", r"\.")
                                                  .replace("*", ".*") + "$", k)]
            hit = index[hits[0]] if hits else None
            if hit:
                hit = os.path.join(os.path.dirname(hit), base)
        else:
            hit = index.get(base.lower())
        if not hit:
            continue
        rule = derive_rule(p, hit)
        if rule:
            votes[rule] = votes.get(rule, 0) + 1
    return sorted(((a, b, c) for (a, b), c in votes.items()), key=lambda x: -x[2])


# =========================================================================== UI
def show():
    from jerem_toolbox.core import prefs
    from jerem_toolbox.core.qt import QtCore, QtGui, QtWidgets
    from jerem_toolbox.ui import style
    from jerem_toolbox.ui.widgets import ToolDialog, big_button, button, row, stat_box

    class PathMapper(ToolDialog):
        TOOL_ID = "path_mapper"
        DEFAULT_SIZE = (760, 700)

        def build(self, layout):
            self.rows = []
            box = QtWidgets.QGroupBox(u"Règles (la première qui correspond gagne)")
            bv = QtWidgets.QVBoxLayout(box)
            self.rules = QtWidgets.QTableWidget(0, 3)
            self.rules.setHorizontalHeaderLabels([u"", u"De (début du chemin actuel)", u"Vers"])
            hh = self.rules.horizontalHeader()
            hh.setSectionResizeMode(0, QtWidgets.QHeaderView.ResizeToContents)
            hh.setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
            hh.setSectionResizeMode(2, QtWidgets.QHeaderView.Stretch)
            self.rules.verticalHeader().setVisible(False)
            self.rules.setMaximumHeight(150)
            self.rules.itemChanged.connect(lambda *_: self._rules_changed())
            bv.addWidget(self.rules)
            bv.addLayout(row(button(u"+ Règle", self._add_rule, kind="flat"),
                             button(u"Retirer", self._del_rule, kind="flat"),
                             button(u"✨ Deviner depuis un dossier...", self._guess, kind="primary",
                                    tip=u"Indique où sont VRAIMENT les fichiers : les règles sont "
                                        u"calculées d'après les fichiers introuvables de la scène."),
                             None,
                             button(u"Importer...", self._import, kind="flat"),
                             button(u"Exporter...", self._export, kind="flat")))
            layout.addWidget(box)

            fam = QtWidgets.QHBoxLayout()
            self.fams = {}
            on = set(prefs.get("path_families", [f for f, _l in FAMILIES if f != "references"]) or [])
            for key, txt in FAMILIES:
                cb = QtWidgets.QCheckBox(txt)
                cb.setChecked(key in on)
                cb.toggled.connect(lambda *_: self._preview())
                if key == "references":
                    cb.setToolTip(u"Les références sont RECHARGÉES depuis le nouveau chemin "
                                  u"(pas annulable par Ctrl+Z).")
                fam.addWidget(cb)
                self.fams[key] = cb
            fam.addStretch(1)
            layout.addLayout(fam)
            self.only_ok = QtWidgets.QCheckBox(u"Changer seulement si le nouveau fichier existe (conseillé)")
            self.only_ok.setChecked(True)
            self.only_ok.toggled.connect(lambda *_: self._preview())
            self.sep = QtWidgets.QComboBox()
            self.sep.addItem(u"Séparateur /  (recommandé, Windows et Linux)", "/")
            self.sep.addItem(u"Séparateur \\  (Windows seulement)", "\\")
            self.sep.currentIndexChanged.connect(lambda *_: self._preview())
            layout.addLayout(row(self.only_ok, None, self.sep))

            self.s_hit = stat_box(u"CHEMINS TOUCHÉS")
            self.s_ok = stat_box(u"TROUVÉS APRÈS")
            self.s_missing = stat_box(u"INTROUVABLES DANS LA SCÈNE")
            layout.addLayout(row(self.s_hit, self.s_ok, self.s_missing))
            self.table = QtWidgets.QTableWidget(0, 4)
            self.table.setHorizontalHeaderLabels([u"Type", u"Avant", u"Après", u""])
            th = self.table.horizontalHeader()
            th.setSectionResizeMode(0, QtWidgets.QHeaderView.ResizeToContents)
            th.setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
            th.setSectionResizeMode(2, QtWidgets.QHeaderView.Stretch)
            th.setSectionResizeMode(3, QtWidgets.QHeaderView.ResizeToContents)
            self.table.verticalHeader().setVisible(False)
            self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
            self.table.setAlternatingRowColors(True)
            self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
            self.table.itemSelectionChanged.connect(self._select_nodes)
            layout.addWidget(self.table, 1)
            layout.addWidget(big_button(u"REMAPPER", self._apply,
                                        tip=u"Un seul Ctrl+Z (sauf références rechargées)."))
            self._load_rules()
            self._preview()

        # ------------------------------------------------------ règles
        def _load_rules(self, rules=None):
            rules = load_rules() if rules is None else rules
            self.rules.blockSignals(True)
            self.rules.setRowCount(0)
            for r in rules:
                self._append(r)
            self.rules.blockSignals(False)

        def _append(self, r):
            i = self.rules.rowCount()
            self.rules.insertRow(i)
            chk = QtWidgets.QTableWidgetItem()
            chk.setFlags(QtCore.Qt.ItemIsEnabled | QtCore.Qt.ItemIsUserCheckable)
            chk.setCheckState(QtCore.Qt.Checked if r.get("enabled", True) else QtCore.Qt.Unchecked)
            self.rules.setItem(i, 0, chk)
            self.rules.setItem(i, 1, QtWidgets.QTableWidgetItem(r.get("from", u"")))
            self.rules.setItem(i, 2, QtWidgets.QTableWidgetItem(r.get("to", u"")))

        def _current_rules(self):
            out = []
            for i in range(self.rules.rowCount()):
                a, b = self.rules.item(i, 1), self.rules.item(i, 2)
                out.append({"from": a.text() if a else u"", "to": b.text() if b else u"",
                            "enabled": self.rules.item(i, 0).checkState() == QtCore.Qt.Checked})
            return out

        def _rules_changed(self):
            save_rules(self._current_rules())
            self._preview()

        def _add_rule(self):
            self.rules.blockSignals(True)
            self._append({"from": u"", "to": u""})
            self.rules.blockSignals(False)
            self.rules.editItem(self.rules.item(self.rules.rowCount() - 1, 1))

        def _del_rule(self):
            r = self.rules.currentRow()
            if r >= 0:
                self.rules.removeRow(r)
                self._rules_changed()

        def _guess(self):
            d = QtWidgets.QFileDialog.getExistingDirectory(self, u"Où sont vraiment les fichiers ?",
                                                           prefs.get("path_guess_dir", "") or "")
            if not d:
                return
            prefs.set("path_guess_dir", d)
            QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.WaitCursor)
            try:
                found = guess_rules(d, self._families())
            finally:
                QtWidgets.QApplication.restoreOverrideCursor()
            if not found:
                self.status(u"Aucun fichier introuvable de la scène n'a été retrouvé dans ce dossier.", "warn")
                return
            have = {norm(r["from"]).lower() for r in self._current_rules()}
            added = 0
            self.rules.blockSignals(True)
            for src, dst, n in found[:5]:
                if src.lower() not in have:
                    self._append({"from": src, "to": dst})
                    added += 1
            self.rules.blockSignals(False)
            self._rules_changed()
            self.status(u"%d règle(s) proposée(s) (la 1re explique %d fichier(s)). Vérifie l'aperçu, "
                        u"puis REMAPPER." % (added, found[0][2]), "ok")

        def _import(self):
            p, _f = QtWidgets.QFileDialog.getOpenFileName(self, u"Importer une table", "", "JSON (*.json)")
            if p:
                try:
                    self._load_rules(import_rules(p))
                    self._rules_changed()
                except ValueError as e:
                    self.status(u"%s" % e, "error")

        def _export(self):
            p, _f = QtWidgets.QFileDialog.getSaveFileName(
                self, u"Exporter la table", os.path.join(prefs.user_dir(), "path_rules.json"), "JSON (*.json)")
            if p:
                export_rules(p, self._current_rules())
                self.status(u"Table exportée : %s" % p, "ok")

        # ------------------------------------------------------ aperçu
        def _families(self):
            fams = [k for k, cb in self.fams.items() if cb.isChecked()]
            prefs.set("path_families", fams)
            return fams

        def _preview(self):
            try:
                self.rows = plan(self._current_rules(), self._families(), self.sep.currentData())
                missing = len(missing_paths(self._families()))
            except Exception as e:  # noqa - un noeud exotique ne doit pas casser la fenetre
                self.status(u"Aperçu impossible : %s" % e, "error")
                return
            self.table.setRowCount(len(self.rows))
            ok_n = 0
            for i, (node, _a, lab, old, new, eo, en) in enumerate(self.rows):
                self.table.setItem(i, 0, QtWidgets.QTableWidgetItem(lab))
                a = QtWidgets.QTableWidgetItem(old)
                a.setToolTip(u"%s\n%s" % (node, old))
                a.setForeground(QtGui.QBrush(QtGui.QColor(style.C["text_dim" if eo else "danger"])))
                b = QtWidgets.QTableWidgetItem(new)
                b.setToolTip(new)
                state = QtWidgets.QTableWidgetItem(u"✔ trouvé" if en else u"✖ introuvable")
                state.setForeground(QtGui.QBrush(QtGui.QColor(style.C["safe" if en else "danger"])))
                b.setForeground(QtGui.QBrush(QtGui.QColor(style.C["text" if en else "text_faint"])))
                self.table.setItem(i, 1, a)
                self.table.setItem(i, 2, b)
                self.table.setItem(i, 3, state)
                ok_n += 1 if en else 0
            self.s_hit.set_value(len(self.rows))
            self.s_ok.set_value(ok_n)
            self.s_missing.set_value(missing)
            if not self._current_rules():
                self.status(u"Ajoute une règle, ou [✨ Deviner depuis un dossier...].", "info")
            else:
                self.status(u"%d chemin(s) touché(s), %d trouvé(s) après remap." % (len(self.rows), ok_n),
                            "ok" if self.rows else "info")

        def _select_nodes(self):
            import maya.cmds as cmds
            nodes = [self.rows[i.row()][0] for i in self.table.selectionModel().selectedRows()
                     if i.row() < len(self.rows)]
            nodes = [n for n in nodes if cmds.objExists(n) and cmds.nodeType(n) != "reference"]
            if nodes:
                cmds.select(nodes, replace=True)

        def _apply(self):
            if not self.rows:
                self.status(u"Rien à remapper avec ces règles.", "info")
                return
            if any(r[1] is None for r in self.rows):
                from jerem_toolbox.core.maya_utils import confirm
                if not confirm(TOOL, u"Des références vont être RECHARGÉES depuis leur nouveau chemin.\n"
                                     u"Ce rechargement ne s'annule pas par Ctrl+Z. Continuer ?",
                               ok=u"Remapper"):
                    return
            done, skipped, refs = apply(self.rows, self.only_ok.isChecked())
            self._preview()
            self.status(u"%d chemin(s) remappé(s), %d référence(s) rechargée(s), %d ignoré(s). "
                        u"Ctrl+Z pour annuler." % (done, refs, skipped), "ok" if not skipped else "warn")

    return PathMapper.launch()
