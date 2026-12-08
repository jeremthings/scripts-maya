# -*- coding: utf-8 -*-
"""
Anti-tiling & OSL - casser la repetition des textures, et une bibliotheque OSL.

ANTI-TILING (100 % noeuds natifs, rendu partout, ferme et GPU compris)
    Chaque objet selectionne recoit deux valeurs aleatoires (mtoa_constant_jtbTileRandA/B).
    Sur les shaders de la selection, chaque file node passe par un aiUvTransform :
        rotation = A x 360 deg (ou aucune)     decalage = (A, B) x amplitude
    Toutes les maps d'un meme objet recoivent le MEME tirage, donc basecolor,
    roughness et normal restent alignees entre elles. Deux copies d'un mur ou d'un
    sol ne montrent plus le meme motif. Retirable a l'identique.

    C'est l'equivalent natif de randomUVW (docs/OSL.md), sans OSL a installer.

BIBLIOTHEQUE OSL
    Pointe vers un dossier de .osl, liste les shaders, cree un aiOslShader avec le
    code charge. Dans l'Attribute Editor, clique "Compile" pour voir ses parametres.
"""
from __future__ import print_function

import glob
import io
import os
import random

import maya.cmds as cmds

from jerem_toolbox.core import prefs
from jerem_toolbox.core.maya_utils import info, mesh_shapes, short_name, undo_chunk, warn

TOOL = "Anti-tiling"
TAG = "jtbAntiTiling"
PREFIX = "JTB_Tile_"
RAND_A, RAND_B = "mtoa_constant_jtbTileRandA", "mtoa_constant_jtbTileRandB"
OSL_DIR_PREF = "osl_dir"


# =========================================================================== helpers
def _set(plug, *v, **kw):
    try:
        cmds.setAttr(plug, *v, **kw)
        return True
    except (RuntimeError, TypeError, ValueError):
        return False


def _tag(node):
    if not cmds.attributeQuery(TAG, node=node, exists=True):
        cmds.addAttr(node, longName=TAG, attributeType="bool")
    cmds.setAttr(node + "." + TAG, True)


def _children(node, attr):
    try:
        return cmds.attributeQuery(attr, node=node, listChildren=True) or []
    except RuntimeError:
        return []


def _shared_nodes(rotation=True, amplitude=1.0):
    """Noeuds partages : 2 aiUserDataFloat + range de rotation + amplitude du decalage."""
    def user_float(name, attr):
        n = PREFIX + name
        if not cmds.objExists(n):
            n = cmds.shadingNode("aiUserDataFloat", asUtility=True, name=n)
            _tag(n)
        for a in ("attribute", "attributeName"):
            if _set("%s.%s" % (n, a), attr, type="string"):
                break
        for a in ("default", "defaultValue"):
            if _set("%s.%s" % (n, a), 0.0):
                break
        for o in ("outValue", "outFloat", "outColorR"):
            if cmds.attributeQuery(o.split(".")[0], node=n, exists=True):
                return "%s.%s" % (n, o)
        return n + ".outValue"
    a = user_float("randA", "jtbTileRandA")
    b = user_float("randB", "jtbTileRandB")
    rot = PREFIX + "rotate"
    if not cmds.objExists(rot):
        rot = cmds.shadingNode("multiplyDivide", asUtility=True, name=rot)
        _tag(rot)
    cmds.connectAttr(a, rot + ".input1X", force=True)
    cmds.connectAttr(b, rot + ".input1Y", force=True)
    cmds.connectAttr(a, rot + ".input1Z", force=True)
    _set(rot + ".input2X", amplitude)
    _set(rot + ".input2Y", amplitude)
    _set(rot + ".input2Z", 360.0 if rotation else 0.0)
    return rot


def set_random_values(objects, seed=0):
    """Deux valeurs aleatoires par shape (stables : derivees du nom + seed)."""
    n = 0
    for obj in objects:
        for sh in mesh_shapes(obj):
            rng = random.Random("%s|%s" % (short_name(sh), seed))
            for attr in (RAND_A, RAND_B):
                if not cmds.attributeQuery(attr, node=sh, exists=True):
                    cmds.addAttr(sh, longName=attr, attributeType="double")
                cmds.setAttr(sh + "." + attr, rng.random())
            n += 1
    return n


def _shaders_of(objects):
    out = []
    for obj in objects:
        for sg in set(cmds.listConnections(mesh_shapes(obj), type="shadingEngine") or []):
            for m in cmds.listConnections(sg + ".surfaceShader", source=True,
                                          destination=False) or []:
                if m not in out:
                    out.append(m)
    return out


def _file_nodes(shader):
    return [n for n in (cmds.listHistory(shader, pruneDagObjects=True) or [])
            if cmds.nodeType(n) == "file"]


def wrap_file(fnode, rot):
    """Insere un aiUvTransform apres fnode. Retourne (ok, raison)."""
    outs = cmds.listConnections(fnode, source=False, destination=True, plugs=True,
                                connections=True) or []
    pairs = [(outs[i], outs[i + 1]) for i in range(0, len(outs), 2)]
    pairs = [(s, d) for s, d in pairs if not cmds.nodeType(d.split(".")[0]).startswith("default")
             and cmds.nodeType(d.split(".")[0]) not in ("materialInfo", "nodeGraphEditorInfo")]
    if any(cmds.nodeType(d.split(".")[0]) == "aiUvTransform" for _, d in pairs):
        return False, u"déjà traité"
    allowed = {"outColor", "outColorR", "outColorG", "outColorB"}
    bad = [s for s, _ in pairs if s.split(".", 1)[1] not in allowed]
    if bad:
        return False, u"sortie %s utilisée (alpha...) : ignorée" % bad[0].split(".", 1)[1]
    if not pairs:
        return False, u"non branchée"
    uvt = cmds.shadingNode("aiUvTransform", asUtility=True, name=short_name(fnode) + "_antiTile")
    _tag(uvt)
    cmds.connectAttr(fnode + ".outColor", uvt + ".passthrough", force=True)
    if cmds.attributeQuery("rotate", node=uvt, exists=True):
        cmds.connectAttr(rot + ".outputZ", uvt + ".rotate", force=True)
    off = _children(uvt, "offset")
    if len(off) >= 2:
        cmds.connectAttr(rot + ".outputX", "%s.%s" % (uvt, off[0]), force=True)
        cmds.connectAttr(rot + ".outputY", "%s.%s" % (uvt, off[1]), force=True)
    for s, d in pairs:
        chan = s.split(".", 1)[1].replace("outColor", "")
        cmds.connectAttr("%s.outColor%s" % (uvt, chan), d, force=True)
    return True, ""


def apply(objects=None, rotation=True, amplitude=1.0, seed=0):
    objects = objects or cmds.ls(selection=True, long=True, type="transform") or []
    if not objects:
        warn(u"Sélectionne les objets à varier (murs, sols, modules...).", TOOL)
        return 0, []
    done, skipped = 0, []
    with undo_chunk("antiTiling"):
        rot = _shared_nodes(rotation, amplitude)
        set_random_values(objects, seed)
        for sh in _shaders_of(objects):
            for f in _file_nodes(sh):
                ok, why = wrap_file(f, rot)
                if ok:
                    done += 1
                elif why != u"déjà traité":
                    skipped.append((f, why))
    for f, why in skipped:
        print("[%s] %s : %s" % (TOOL, f, why))
    info(u"Anti-tiling : %d texture(s) traitée(s), %d ignorée(s)." % (done, len(skipped)), TOOL)
    return done, skipped


def update_shared(rotation=True, amplitude=1.0):
    if cmds.objExists(PREFIX + "rotate"):
        _set(PREFIX + "rotate.input2X", amplitude)
        _set(PREFIX + "rotate.input2Y", amplitude)
        _set(PREFIX + "rotate.input2Z", 360.0 if rotation else 0.0)


def remove(objects=None):
    """Retire l'anti-tiling des shaders de la selection (ou de toute la scene)."""
    objects = objects or cmds.ls(selection=True, long=True, type="transform") or []
    uvts = []
    if objects:
        for sh in _shaders_of(objects):
            uvts += [n for n in (cmds.listHistory(sh, pruneDagObjects=True) or [])
                     if cmds.nodeType(n) == "aiUvTransform"
                     and cmds.attributeQuery(TAG, node=n, exists=True)]
    else:
        uvts = [n for n in cmds.ls(type="aiUvTransform") or []
                if cmds.attributeQuery(TAG, node=n, exists=True)]
    n = 0
    with undo_chunk("antiTilingRemove"):
        for uvt in set(uvts):
            src = cmds.listConnections(uvt + ".passthrough", source=True, destination=False)
            if not src:
                continue
            fnode = src[0]
            outs = cmds.listConnections(uvt, source=False, destination=True, plugs=True,
                                        connections=True) or []
            for i in range(0, len(outs), 2):
                s, d = outs[i], outs[i + 1]
                chan = s.split(".", 1)[1].replace("outColor", "")
                if s.split(".", 1)[1].startswith("outColor"):
                    cmds.connectAttr("%s.outColor%s" % (fnode, chan), d, force=True)
            cmds.delete(uvt)
            n += 1
        if not [x for x in cmds.ls(type="aiUvTransform") or []
                if cmds.attributeQuery(TAG, node=x, exists=True)]:
            leftovers = [x for x in cmds.ls(PREFIX + "*") or [] if cmds.objExists(x)]
            if leftovers:
                cmds.delete(leftovers)
    info(u"Anti-tiling retiré sur %d texture(s)." % n, TOOL)
    return n


# =========================================================================== OSL
def osl_dir():
    return prefs.get(OSL_DIR_PREF, "") or ""


def list_osl(folder=None):
    folder = folder or osl_dir()
    if not folder or not os.path.isdir(folder):
        return []
    return sorted(glob.glob(os.path.join(folder, "*.osl")))


def osl_summary(path):
    """Premiere ligne de commentaire ou nom du shader."""
    try:
        with io.open(path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                t = line.strip()
                if t.startswith("//") and len(t) > 3:
                    return t.lstrip("/ ").strip()[:90]
                if t.startswith("shader "):
                    return t[:90]
    except (IOError, OSError):
        pass
    return ""


def create_osl_node(path):
    from jerem_toolbox.core.maya_utils import ensure_arnold
    if not ensure_arnold():               # chargé tout seul ; message seulement s'il est absent
        return None
    with io.open(path, "r", encoding="utf-8", errors="replace") as f:
        code = f.read()
    name = os.path.splitext(os.path.basename(path))[0]
    with undo_chunk("oslNode"):
        n = cmds.shadingNode("aiOslShader", asUtility=True, name="OSL_" + name)
        cmds.setAttr(n + ".code", code, type="string")
    cmds.select(n, replace=True)
    try:
        import maya.mel as mel
        mel.eval("openAEWindow;")
    except Exception:
        pass
    info(u"aiOslShader '%s' créé : clique 'Compile' dans l'Attribute Editor." % n, "OSL")
    return n


# =========================================================================== UI
def show():
    from jerem_toolbox.core.qt import QtWidgets
    from jerem_toolbox.ui.widgets import ToolDialog, big_button, button, label, row

    class AntiTiling(ToolDialog):
        TOOL_ID = "anti_tiling"
        DEFAULT_SIZE = (520, 520)

        def build(self, layout):
            tabs = QtWidgets.QTabWidget()
            layout.addWidget(tabs, 1)

            # --- onglet anti-tiling
            w = QtWidgets.QWidget()
            v = QtWidgets.QVBoxLayout(w)
            v.addWidget(label(u"Sélectionne les objets qui répètent la même texture "
                              u"(dalles, planches, murs, modules), puis Appliquer.", "dim"))
            self.rot = QtWidgets.QCheckBox(u"Rotation aléatoire des UV (360°)")
            self.rot.setChecked(True)
            self.rot.setToolTip(u"À décocher pour les textures orientées (briques, planches "
                                u"avec un sens) : seul le décalage restera.")
            self.amp = QtWidgets.QDoubleSpinBox()
            self.amp.setRange(0.0, 10.0)
            self.amp.setValue(1.0)
            self.amp.setSingleStep(0.1)
            self.seed = QtWidgets.QSpinBox()
            self.seed.setRange(0, 99999)
            v.addWidget(self.rot)
            v.addLayout(row(label(u"Amplitude du décalage (en tuiles)", wrap=False), self.amp,
                            label(u"Seed", wrap=False), self.seed, stretch=True))
            v.addWidget(big_button(u"CASSER LA RÉPÉTITION", self._apply,
                                   tip=u"Rotation / décalage d'UV aléatoires par objet. Un seul Ctrl+Z."))
            v.addLayout(row(
                            button(u"Mettre à jour les réglages", self._update,
                                   tip=u"Rotation / amplitude, sur tous les objets traités."),
                            button(u"Retirer (sélection ou tout)", self._remove, kind="flat")))
            v.addWidget(label(u"Les maps d'un même objet gardent le même tirage : basecolor, "
                              u"roughness et normal restent alignées. Les textures dont "
                              u"l'alpha est utilisé sont ignorées (détail dans le Script Editor).",
                              "faint"))
            v.addStretch(1)
            tabs.addTab(w, u"Anti-tiling (natif)")

            # --- onglet OSL
            w2 = QtWidgets.QWidget()
            v2 = QtWidgets.QVBoxLayout(w2)
            self.dir_edit = QtWidgets.QLineEdit(osl_dir())
            self.dir_edit.setPlaceholderText(u"Dossier contenant tes .osl")
            v2.addLayout(row(self.dir_edit, button(u"...", self._pick_dir, kind="flat"),
                             button(u"Lister", self._list)))
            self.list = QtWidgets.QListWidget()
            v2.addWidget(self.list, 1)
            v2.addLayout(row(button(u"Créer le noeud aiOslShader", self._create, kind="primary"),
                             None))
            v2.addWidget(label(u"Avis sur les shaders reçus (randomUVW, scratch...) : "
                               u"docs/OSL.md. Pour un rendu ferme, préfère l'anti-tiling natif.",
                               "faint"))
            tabs.addTab(w2, u"Bibliothèque OSL")
            self._list()

        def _apply(self):
            done, skipped = apply(None, self.rot.isChecked(), self.amp.value(), self.seed.value())
            self.status(u"%d texture(s) traitée(s), %d ignorée(s)." % (done, len(skipped)),
                        "ok" if not skipped else "warn")

        def _update(self):
            update_shared(self.rot.isChecked(), self.amp.value())
            self.status(u"Réglages appliqués.", "ok")

        def _remove(self):
            n = remove()
            self.status(u"Retiré sur %d texture(s)." % n, "ok")

        def _pick_dir(self):
            p = cmds.fileDialog2(fileMode=3, caption=u"Dossier des shaders OSL")
            if p:
                self.dir_edit.setText(p[0])
                self._list()

        def _list(self):
            folder = self.dir_edit.text().strip()
            if folder:
                prefs.set(OSL_DIR_PREF, folder)
            self.list.clear()
            for p in list_osl(folder):
                it = QtWidgets.QListWidgetItem(os.path.basename(p))
                it.setToolTip(osl_summary(p) or p)
                it.setData(32, p)
                self.list.addItem(it)
            self.status(u"%d shader(s) OSL." % self.list.count())

        def _create(self):
            it = self.list.currentItem()
            if it is None:
                self.status(u"Choisis un shader dans la liste.", "warn")
                return
            n = create_osl_node(it.data(32))
            if n:
                self.status(u"'%s' créé et sélectionné : clique Compile dans l'Attribute Editor." % n, "ok")

    return AntiTiling.launch()
