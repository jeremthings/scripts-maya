# -*- coding: utf-8 -*-
"""
Shader Library - ta bibliotheque de shaders preferes : enregistrer, ranger, importer.

Dossier par defaut : <depot>/shader_library/<Categorie>/<Nom>.ma (+ .json, + .png)
(modifiable : un dossier perso ou un partage studio ; memorise dans les preferences).

ENREGISTRER (selection = shaders ou objets)
    export du reseau du shader -> NETTOYE (core/ma_sanitize) : aucun reglage de scene,
    aucun plugin etranger, namespaces retires. Chemins de textures : complets, ou
    reduits au nom de fichier (partage / depot public ; les dossiers d'origine sont
    retenus en local pour retrouver les textures a l'import). Vignette du viewport.
IMPORTER
    le .ma est re-nettoye a la volee (meme un vieux fichier ne peut pas ecraser tes
    reglages), importe, colorspaces adaptes a la config OCIO de la scene, textures
    manquantes cherchees, et (option) assigne a la selection. Un seul Ctrl+Z.
"""
from __future__ import print_function

import io
import json
import os
import re
import tempfile
import time

import maya.cmds as cmds

from jerem_toolbox import ROOT_DIR
from jerem_toolbox.core import colorspace, prefs
from jerem_toolbox.core.ma_sanitize import sanitize_ma, summarize
from jerem_toolbox.core.maya_utils import info, mesh_shapes, short_name, undo_chunk

TOOL = "Shader Library"
LIB_PREF = "shader_library_dir"
TEXDIR_PREF = "shader_library_texdirs"      # {nom: [dossiers d'origine]} (local, jamais publie)
TEXROOT_PREF = "shader_library_texroot"     # dossier ou chercher les textures manquantes
DEFAULT_LIB = os.path.join(ROOT_DIR, "shader_library")


# =========================================================================== bibliotheque
def library_dir():
    d = prefs.get(LIB_PREF, "") or DEFAULT_LIB
    if not os.path.isdir(d):
        try:
            os.makedirs(d)
        except OSError:
            pass
    return d.replace("\\", "/")


def inside_repo(path):
    try:
        return os.path.realpath(path).startswith(os.path.realpath(ROOT_DIR))
    except OSError:
        return False


def entries(lib=None):
    """[{name, category, ma, json, png, meta}] tries par categorie puis nom."""
    lib = lib or library_dir()
    out = []
    for root, dirs, files in os.walk(lib):
        dirs[:] = [d for d in dirs if not d.startswith((".", "_")) and d != "textures"]
        for f in files:
            if not f.lower().endswith(".ma"):
                continue
            base = os.path.join(root, f[:-3])
            meta = {}
            if os.path.isfile(base + ".json"):
                try:
                    with io.open(base + ".json", encoding="utf-8") as fh:
                        meta = json.load(fh)
                except (IOError, OSError, ValueError):
                    pass
            cat = os.path.relpath(root, lib).replace("\\", "/")
            out.append({"name": f[:-3], "category": "" if cat == "." else cat,
                        "ma": base + ".ma", "png": base + ".png" if os.path.isfile(base + ".png") else "",
                        "meta": meta})
    out.sort(key=lambda e: (e["category"].lower(), e["name"].lower()))
    return out


def categories(lib=None):
    return sorted({e["category"] for e in entries(lib) if e["category"]} |
                  {"Glass", "Metal", "Rock", "Wood", "Concrete", "Fabric", "Vegetation", "Misc"})


# =========================================================================== enregistrer
def selected_materials():
    sel = cmds.ls(selection=True, long=True) or []
    mats = []
    for s in sel:
        if cmds.ls(s, materials=True):
            mats.append(s)
            continue
        if cmds.nodeType(s) == "shadingEngine":
            mats += cmds.listConnections(s + ".surfaceShader", source=True, destination=False) or []
            continue
        for sg in set(cmds.listConnections(mesh_shapes(s), type="shadingEngine") or []):
            mats += cmds.listConnections(sg + ".surfaceShader", source=True, destination=False) or []
    seen = []
    for m in mats:
        if m not in seen and m not in ("lambert1", "standardSurface1"):
            seen.append(m)
    return seen


def safe_name(name):
    return re.sub(r"[^A-Za-z0-9_]+", "_", name).strip("_") or "Shader"


def save(name, category="Misc", description="", tags=None, anonymize=None, thumbnail="render",
         materials=None, overwrite=False):
    """Enregistre les shaders selectionnes. Retourne le chemin du .ma."""
    materials = materials or selected_materials()
    if not materials:
        raise ValueError(u"Sélectionne un shader ou un objet qui en porte un.")
    lib = library_dir()
    name = safe_name(name)
    folder = os.path.join(lib, safe_name(category) if category else "Misc")
    if not os.path.isdir(folder):
        os.makedirs(folder)
    target = os.path.join(folder, name + ".ma").replace("\\", "/")
    if os.path.exists(target) and not overwrite:
        raise ValueError(u"'%s' existe déjà dans %s." % (name, category))
    if anonymize is None:
        anonymize = inside_repo(lib)

    # textures d'origine (memorisees en LOCAL pour retrouver les fichiers)
    tex_dirs = set()
    for m in materials:
        for n in cmds.listHistory(m, pruneDagObjects=True) or []:
            if cmds.nodeType(n) == "file":
                p = cmds.getAttr(n + ".fileTextureName") or ""
                if p:
                    tex_dirs.add(os.path.dirname(p).replace("\\", "/"))

    tmp = os.path.join(tempfile.mkdtemp(prefix="jtb_shlib_"), name + ".ma").replace("\\", "/")
    sel = cmds.ls(selection=True, long=True) or []
    try:
        cmds.select(materials, replace=True, noExpand=True)
        cmds.file(tmp, exportSelected=True, type="mayaAscii", shader=True,
                  constructionHistory=True, channels=False, constraints=False,
                  expressions=False, preserveReferences=False, force=True)
    finally:
        if sel:
            cmds.select([s for s in sel if cmds.objExists(s)], replace=True)
        else:
            cmds.select(clear=True)
    with io.open(tmp, encoding="utf-8", errors="replace") as fh:
        clean, rep = sanitize_ma(fh.read(), anonymize_paths=anonymize)
    clean = re.sub(r"^//Name: .*$", "//Name: %s.ma" % name, clean, count=1, flags=re.M)
    with io.open(target, "w", encoding="utf-8") as fh:
        fh.write(clean)
    meta = {"name": name, "category": category, "description": description,
            "tags": tags or [], "textures": rep["textures"], "nodes": rep["nodes"],
            "materials": [short_name(m).split(":")[-1] for m in materials],
            "maya": cmds.about(version=True), "renderer": "arnold",
            "created": time.strftime("%Y-%m-%d"), "sanitized": True,
            "paths": "filename" if anonymize else "absolute"}
    with io.open(target[:-3] + ".json", "w", encoding="utf-8") as fh:
        fh.write(json.dumps(meta, ensure_ascii=False, indent=2))
    dirs = prefs.get(TEXDIR_PREF, {}) or {}
    dirs[name] = sorted(tex_dirs)
    prefs.set(TEXDIR_PREF, dirs)
    if thumbnail:
        make_thumbnail(materials[0], target[:-3] + ".png", thumbnail)
    info(u"Shader '%s' enregistré dans %s (%s)." % (name, category, summarize(rep)), TOOL)
    return target


def make_thumbnail(material, path, mode="render", size=256):
    """mode 'render' : sphere rendue par Arnold (kick, en arriere-plan) ;
    'viewport' : capture de l'objet selectionne (ou de la vue). Repli automatique."""
    from jerem_toolbox.core import thumbnail as th
    if mode == "render":
        if th.render_material_sphere(material, path, size):
            return path
        print("[%s] rendu Arnold indisponible (kick introuvable ?) : capture viewport." % TOOL)
    objs = [o for o in (cmds.ls(selection=True, long=True, type="transform") or []) if mesh_shapes(o)]
    if objs and th.capture_node(objs[0], path, size):
        return path
    try:
        cmds.playblast(frame=[cmds.currentTime(query=True)], format="image", compression="png",
                       viewer=False, showOrnaments=False, percent=100, widthHeight=(size, size),
                       completeFilename=path, forceOverwrite=True, offScreen=True)
        return path
    except RuntimeError as e:
        print("[%s] vignette impossible : %s" % (TOOL, e))
        return None


# =========================================================================== importer
def _fix_colorspaces(files):
    """Colorspaces inconnus dans la config OCIO de la scene -> equivalent sRGB / Raw."""
    spaces = colorspace.available_spaces()
    fixed = 0
    for f in files:
        try:
            cs = cmds.getAttr(f + ".colorSpace") or ""
        except (RuntimeError, ValueError):
            continue
        if not spaces or cs in spaces:
            continue
        role = "raw" if colorspace.is_raw(cs) or colorspace.guess_role(
            cmds.getAttr(f + ".fileTextureName") or "") == "data" else "srgb"
        target = colorspace.find(role, spaces)
        if target:
            cmds.setAttr(f + ".ignoreColorSpaceFileRules", 1)
            cmds.setAttr(f + ".colorSpace", target, type="string")
            fixed += 1
    return fixed


def _relink(files, name, entry_dir):
    """Textures introuvables -> cherchees (par nom) dans les dossiers connus."""
    dirs = [os.path.join(entry_dir, "textures"), os.path.join(library_dir(), "textures")]
    dirs += (prefs.get(TEXDIR_PREF, {}) or {}).get(name, [])
    root = prefs.get(TEXROOT_PREF, "")
    if root:
        dirs.append(root)
    index = {}
    for d in dirs:
        if not d or not os.path.isdir(d):
            continue
        depth0 = d.rstrip("/\\").count(os.sep)
        for r, sub, fs in os.walk(d):
            if r.count(os.sep) - depth0 > 4:
                sub[:] = []
            for fn in fs:
                index.setdefault(fn.lower(), os.path.join(r, fn).replace("\\", "/"))
    found = missing = 0
    for f in files:
        p = cmds.getAttr(f + ".fileTextureName") or ""
        if p and os.path.isfile(p):
            continue
        hit = index.get(os.path.basename(p.replace("\\", "/")).lower())
        if hit:
            cs = cmds.getAttr(f + ".colorSpace")
            cmds.setAttr(f + ".fileTextureName", hit, type="string")
            cmds.setAttr(f + ".ignoreColorSpaceFileRules", 1)
            cmds.setAttr(f + ".colorSpace", cs, type="string")
            found += 1
        elif p:
            missing += 1
    return found, missing


def _main_material(nodes):
    mats = cmds.ls(nodes, materials=True) or []
    for m in mats:                                    # celui qui est branche sur un SG
        if cmds.listConnections(m + ".outColor", type="shadingEngine"):
            return m
    for m in mats:                                    # celui qui n'alimente aucun autre shader
        outs = cmds.listConnections(m, source=False, destination=True) or []
        if not [o for o in outs if cmds.ls(o, materials=True)]:
            return m
    return mats[0] if mats else None


def selection_shading_groups():
    """Shading groups de la selection (objets, faces, shaders ou SG), sans ceux par defaut."""
    out = []
    for s in cmds.ls(selection=True, long=True) or []:
        node = s.split(".")[0]
        if cmds.nodeType(node) == "shadingEngine":
            sgs = [node]
        elif cmds.ls(node, materials=True):
            sgs = cmds.listConnections(node + ".outColor", type="shadingEngine") or []
        else:
            shapes = mesh_shapes(node) if cmds.nodeType(node) != "mesh" else [node]
            sgs = cmds.listConnections(shapes, type="shadingEngine") or []
        for sg in sgs:
            if sg not in out and sg not in ("initialShadingGroup", "initialParticleSE"):
                out.append(sg)
    return out


def import_entry(entry, assign=False):
    """Importe une entree. Retourne (materiau, rapport[str]).

    assign : False | True (assigner a la selection) | "replace" (remplacer le shader de la
    selection : le nouveau est branche sur ses shading groups, toutes les assignations restent).
    """
    old_sgs = selection_shading_groups() if assign == "replace" else []
    if assign == "replace" and not old_sgs:
        return None, [u"Sélectionne un objet (ou un shader) qui a déjà un shader à remplacer."]
    with io.open(entry["ma"], encoding="utf-8", errors="replace") as fh:
        clean, rep = sanitize_ma(fh.read(), anonymize_paths=False)
    tmp = os.path.join(tempfile.mkdtemp(prefix="jtb_shlib_"), entry["name"] + ".ma")
    with io.open(tmp, "w", encoding="utf-8") as fh:
        fh.write(clean)
    targets = cmds.ls(selection=True, long=True) or []
    report = []
    ns = "SHLIB_" + entry["name"]
    i = 1
    while cmds.namespace(exists=ns):
        i += 1
        ns = "SHLIB_%s_%d" % (entry["name"], i)
    if not cmds.pluginInfo("mtoa", query=True, loaded=True):
        try:
            cmds.loadPlugin("mtoa", quiet=True)
        except RuntimeError:
            report.append(u"Arnold non chargé : certains noeuds peuvent manquer.")
    with undo_chunk("shaderLibraryImport"):
        new = cmds.file(tmp, i=True, type="mayaAscii", namespace=ns, returnNewNodes=True,
                        ignoreVersion=True, mergeNamespacesOnClash=False, force=True) or []
        uuids = cmds.ls(new, uuid=True) or []           # suivre les noeuds malgre les renommages
        try:
            cmds.namespace(removeNamespace=ns, mergeNamespaceWithRoot=True)
        except RuntimeError:
            pass
        new = cmds.ls(uuids) or []
        files = cmds.ls(new, type="file") or []
        n_cs = _fix_colorspaces(files)
        found, missing = _relink(files, entry["name"], os.path.dirname(entry["ma"]))
        mat = _main_material(new)
        report.append(u"Importé : %s (%d noeuds)" % (entry["name"], len(new)))
        if n_cs:
            report.append(u"Colorspaces adaptés à la config de la scène : %d" % n_cs)
        report.append(u"Textures : %d retrouvée(s), %d introuvable(s)" % (found, missing))
        if assign == "replace" and mat:
            own = cmds.listConnections(mat + ".outColor", type="shadingEngine") or []
            olds = []
            for sg in old_sgs:
                olds += cmds.listConnections(sg + ".surfaceShader", source=True, destination=False) or []
                cmds.connectAttr(mat + ".outColor", sg + ".surfaceShader", force=True)
            for sg in own:                                  # SG importe devenu inutile
                if sg not in old_sgs and not cmds.sets(sg, query=True):
                    cmds.delete(sg)
            report.append(u"Remplacé dans %d shading group(s) (%s) : assignations gardées. "
                          u"Ancien shader gardé, débranché (Scene Doctor > Shaders inutilisés "
                          u"pour le supprimer)." % (len(old_sgs), ", ".join(sorted(set(olds)))))
        elif assign and mat:
            sgs = cmds.listConnections(mat + ".outColor", type="shadingEngine") or []
            if sgs:
                sg = sgs[0]
            else:
                from jerem_toolbox.core import nomenclature
                sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True,
                               name=nomenclature.sg_name(mat))
                cmds.connectAttr(mat + ".outColor", sg + ".surfaceShader", force=True)
            objs = [t for t in targets if cmds.objExists(t) and mesh_shapes(t)]
            if objs:
                from jerem_toolbox.core import shading
                ok, fixed, failed = shading.force_assign(objs, sg, True, report)
                report.append(u"Assigné à %d objet(s)%s." % (ok + fixed, u" (%d réparé(s))" % fixed if fixed else u""))
            else:
                report.append(u"Rien de sélectionné à assigner.")
    if mat:
        cmds.select(mat, replace=True)
    info(u"Shader '%s' importé." % entry["name"], TOOL)
    return mat, report


# =========================================================================== UI
def show():
    return dialog_class().launch()


def dialog_class():
    """La classe de fenêtre (aussi intégrée comme onglet dans Assign+, v0.16)."""
    from jerem_toolbox.core.qt import QtCore, QtGui, QtWidgets, qexec
    from jerem_toolbox.ui import style
    from jerem_toolbox.ui.widgets import ToolDialog, big_button, button, label, row

    class SaveDialog(QtWidgets.QDialog):
        def __init__(self, parent):
            super(SaveDialog, self).__init__(parent)
            self.setWindowTitle(u"Enregistrer dans la bibliothèque")
            self.setStyleSheet(style.QSS)
            self.setObjectName("jtbDialog")
            f = QtWidgets.QFormLayout(self)
            mats = selected_materials()
            self.name = QtWidgets.QLineEdit(safe_name(short_name(mats[0]).split(":")[-1]) if mats else "")
            self.cat = QtWidgets.QComboBox()
            self.cat.setEditable(True)
            self.cat.addItems(categories())
            self.desc = QtWidgets.QPlainTextEdit()
            self.desc.setPlaceholderText(u"À quoi il sert, comment il est construit, réglages clés...")
            self.desc.setFixedHeight(80)
            self.tags = QtWidgets.QLineEdit()
            self.tags.setPlaceholderText(u"verre, façade, jitter")
            self.anon = QtWidgets.QCheckBox(u"Chemins de textures réduits au nom de fichier")
            self.anon.setChecked(inside_repo(library_dir()))
            self.anon.setToolTip(u"Coché par défaut quand la bibliothèque est dans le dépôt GitHub "
                                 u"(public) : aucun chemin studio publié. Les dossiers d'origine "
                                 u"restent mémorisés sur ta machine pour retrouver les textures.")
            self.thumb = QtWidgets.QComboBox()
            self.thumb.addItem(u"Vignette : rendu Arnold d'une sphère (recommandé)", "render")
            self.thumb.addItem(u"Vignette : capture de l'objet sélectionné", "viewport")
            self.thumb.addItem(u"Pas de vignette", None)
            f.addRow(label(u"Shaders : %s" % ", ".join(short_name(m) for m in mats[:4]) if mats
                           else u"Sélectionne d'abord un shader ou un objet.", "dim"))
            f.addRow(u"Nom", self.name)
            f.addRow(u"Catégorie", self.cat)
            f.addRow(u"Description", self.desc)
            f.addRow(u"Tags", self.tags)
            f.addRow(self.anon)
            f.addRow(self.thumb)
            f.addRow(row(None, button(u"Annuler", self.reject, kind="flat"),
                         button(u"Enregistrer", self.accept, kind="primary")))

    class Library(ToolDialog):
        TOOL_ID = "shader_library"
        DEFAULT_SIZE = (760, 600)

        def build(self, layout):
            self.dir_label = label("", "faint")
            layout.addLayout(row(self.dir_label, None,
                                 button(u"Changer de dossier...", self._change_dir, kind="flat"),
                                 button(u"Ouvrir le dossier", self._open_dir, kind="flat")))
            self.search = QtWidgets.QLineEdit()
            self.search.setPlaceholderText(u"Rechercher (nom, tag, description)...")
            self.search.textChanged.connect(self._fill)
            layout.addWidget(self.search)
            split = QtWidgets.QSplitter(QtCore.Qt.Horizontal)
            self.tree = QtWidgets.QTreeWidget()
            self.tree.setHeaderHidden(True)
            self.tree.setIconSize(QtCore.QSize(40, 40))
            self.tree.currentItemChanged.connect(self._select)
            self.tree.itemDoubleClicked.connect(lambda *_: self._import(False))
            split.addWidget(self.tree)
            right = QtWidgets.QWidget()
            rv = QtWidgets.QVBoxLayout(right)
            self.thumb = QtWidgets.QLabel()
            self.thumb.setFixedSize(180, 180)
            self.thumb.setAlignment(QtCore.Qt.AlignCenter)
            self.thumb.setStyleSheet("background:#232323;border:1px solid #4A4A4A;border-radius:6px;")
            rv.addWidget(self.thumb, 0, QtCore.Qt.AlignHCenter)
            self.info = QtWidgets.QTextBrowser()
            self.info.setStyleSheet("QTextBrowser{background:#262626;border:none;padding:6px;}")
            rv.addWidget(self.info, 1)
            rv.addWidget(big_button(u"IMPORTER", lambda: self._import(False),
                                    tip=u"Double-clic sur un shader = importer."))
            rv.addLayout(row(
                             button(u"Importer + assigner", lambda: self._import(True),
                                    tip=u"Assigne le shader importé aux objets sélectionnés.")))
            rv.addWidget(button(u"⇄ Remplacer le shader de la sélection", lambda: self._import("replace"),
                                tip=u"Le shader de l'objet sélectionné est remplacé PARTOUT où il est "
                                    u"utilisé, assignations par face comprises. Un seul Ctrl+Z."))
            split.addWidget(right)
            split.setSizes([300, 440])
            layout.addWidget(split, 1)
            layout.addLayout(row(button(u"Enregistrer la sélection...", self._save, kind="primary",
                                        tip=u"Sélectionne un shader ou un objet."),
                                 button(u"Dossier de textures...", self._texroot, kind="flat",
                                        tip=u"Où chercher les textures introuvables à l'import."),
                                 None, button(u"Rafraîchir", self._fill, kind="flat")))
            self._fill()

        def _fill(self, *_):
            self.dir_label.setText(u"Bibliothèque : %s" % library_dir())
            q = self.search.text().strip().lower()
            self.tree.clear()
            cats = {}
            n = 0
            for e in entries():
                hay = " ".join([e["name"], e["category"], e["meta"].get("description", ""),
                                " ".join(e["meta"].get("tags", []))]).lower()
                if q and q not in hay:
                    continue
                cat = e["category"] or u"(racine)"
                parent = cats.get(cat)
                if parent is None:
                    parent = QtWidgets.QTreeWidgetItem([cat])
                    f = parent.font(0)
                    f.setBold(True)
                    parent.setFont(0, f)
                    self.tree.addTopLevelItem(parent)
                    parent.setExpanded(True)
                    cats[cat] = parent
                it = QtWidgets.QTreeWidgetItem([e["name"]])
                it.setData(0, QtCore.Qt.UserRole, e)
                it.setToolTip(0, e["meta"].get("description", ""))
                if e["png"]:
                    it.setIcon(0, QtGui.QIcon(e["png"]))
                else:
                    p = style.icon_path("shader_library")
                    if p:
                        it.setIcon(0, QtGui.QIcon(p))
                parent.addChild(it)
                n += 1
            self.status(u"%d shader(s) dans la bibliothèque." % n)

        def _current(self):
            it = self.tree.currentItem()
            return it.data(0, QtCore.Qt.UserRole) if it else None

        def _select(self, *_):
            e = self._current()
            if not e:
                self.info.clear()
                self.thumb.clear()
                return
            m = e["meta"]
            pix = QtGui.QPixmap(e["png"] or style.icon_path("shader_library"))
            self.thumb.setPixmap(pix.scaled(172, 172, QtCore.Qt.KeepAspectRatio,
                                            QtCore.Qt.SmoothTransformation))
            tex = "<br>".join(m.get("textures", [])) or u"<i>aucune (procédural)</i>"
            self.info.setHtml(
                u"<h3 style='margin:0'>%s</h3><p style='color:#9a9a9a'>%s · %s noeuds</p>"
                u"<p>%s</p><p><b>Tags :</b> %s</p><p><b>Textures :</b><br>%s</p>"
                % (e["name"], e["category"], m.get("nodes", "?"), m.get("description", ""),
                   ", ".join(m.get("tags", [])), tex))

        def _import(self, assign):
            e = self._current()
            if not e:
                self.status(u"Choisis un shader dans la liste.", "warn")
                return
            try:
                mat, rep = import_entry(e, assign)
                self.status(u" · ".join(rep), "ok" if mat else "warn")
            except Exception as ex:
                self.status(u"Import impossible : %s" % ex, "error")
                import traceback
                traceback.print_exc()

        def _save(self):
            if not selected_materials():
                self.status(u"Sélectionne d'abord un shader ou un objet.", "warn")
                return
            d = SaveDialog(self)
            if qexec(d):
                try:
                    tags = [t.strip() for t in d.tags.text().split(",") if t.strip()]
                    path = save(d.name.text(), d.cat.currentText(), d.desc.toPlainText().strip(),
                                tags, d.anon.isChecked(), d.thumb.currentData())
                except ValueError as ex:
                    if u"existe déjà" in u"%s" % ex:
                        from jerem_toolbox.core.maya_utils import confirm
                        if not confirm(TOOL, u"%s\nLe remplacer ?" % ex):
                            return
                        path = save(d.name.text(), d.cat.currentText(), d.desc.toPlainText().strip(),
                                    tags, d.anon.isChecked(), d.thumb.currentData(), overwrite=True)
                    else:
                        self.status(u"%s" % ex, "error")
                        return
                self.status(u"Enregistré : %s" % path, "ok")
                self._fill()

        def _change_dir(self):
            p = cmds.fileDialog2(fileMode=3, caption=u"Dossier de la bibliothèque de shaders")
            if p:
                prefs.set(LIB_PREF, p[0])
                self._fill()

        def _open_dir(self):
            from jerem_toolbox.tools.pipeline import workflow
            workflow.open_path(library_dir())

        def _texroot(self):
            p = cmds.fileDialog2(fileMode=3, caption=u"Dossier racine des textures")
            if p:
                prefs.set(TEXROOT_PREF, p[0])
                self.status(u"Textures cherchées aussi dans : %s" % p[0], "ok")

    return Library
