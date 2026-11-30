# -*- coding: utf-8 -*-
"""
Wetness - ajoute de la pluie / de l'humidite sur les shaders Arnold d'un asset,
automatiquement et de facon REVERSIBLE.

Ce que fait "Mouiller" sur chaque aiStandardSurface (ou standardSurface) de la
selection :
    baseColor         -> assombrie la ou c'est mouille (une surface mouillee est plus sombre)
    specularRoughness -> descend vers une roughness d'eau (reflets nets)
    coat              -> fine couche d'eau vernie (IOR 1.33)
Le tout pilote par UN masque partage par toute la scene :

    humidite de base  (murs, surfaces verticales : un peu mouilles)
        +  flaques     (surfaces tournees vers le ciel x bruit monde)
        x  intensite globale (le "bouton pluie")

Reseau partage (noeuds JTB_Wet_*) :
    aiStateVector(N).Y -> aiRange (seuil sol) ---------------\
    aiNoise (monde) -> aiRange (couverture des flaques) ---- multiplyDivide
                                       blendColors(base -> 1) -> multiplyDivide(intensite) = MASQUE

Par shader : multiplyDivide (assombrir) + 2 blendColors (couleur, roughness).
Les branchements d'origine sont memorises sur le shader (attribut jtbWetOrig) :
[Secher] remet tout exactement comme avant et supprime les noeuds ajoutes.
"""
from __future__ import print_function

import json

import maya.cmds as cmds

from jerem_toolbox.core.maya_utils import (ensure_arnold, info, mesh_shapes, short_name,
                                           undo_chunk, warn)

TOOL = "Wetness"
SHADER_TYPES = ("aiStandardSurface", "standardSurface")
TAG = "jtbWet"            # attribut string pose sur chaque noeud cree (role)
ORIG = "jtbWetOrig"       # JSON des branchements d'origine, sur le shader
PREFIX = "JTB_Wet_"

DEFAULTS = {
    "amount": 1.0,        # intensite globale
    "base": 0.25,         # humidite des surfaces non tournees vers le ciel
    "ground_min": 0.35,   # normale Y a partir de laquelle on parle de "sol"
    "ground_max": 0.85,
    "coverage": 0.5,      # part de la surface couverte de flaques (0..1)
    "softness": 0.15,     # douceur du bord des flaques
    "size": 1.0,          # taille des flaques (unites scene / 100)
    "darken": 0.55,       # multiplicateur de couleur la ou c'est mouille
    "wet_rough": 0.06,    # roughness de l'eau
    "coat": 1.0,          # poids max du coat (couche d'eau)
}


# =========================================================================== utils
def _set(plug, *values, **kw):
    try:
        cmds.setAttr(plug, *values, **kw)
        return True
    except (RuntimeError, TypeError, ValueError):
        return False


def _tag(node, role):
    if not cmds.attributeQuery(TAG, node=node, exists=True):
        cmds.addAttr(node, longName=TAG, dataType="string")
    cmds.setAttr(node + "." + TAG, role, type="string")


def _node(ntype, name, role, utility=True):
    if cmds.objExists(name):
        return name
    n = cmds.shadingNode(ntype, asUtility=utility, name=name)
    _tag(n, role)
    return n


def _enum_index(node, attr, wanted):
    try:
        names = cmds.attributeQuery(attr, node=node, listEnum=True)[0].split(":")
    except (RuntimeError, TypeError, IndexError):
        return None
    for i, n in enumerate(names):
        if n.split("=")[0].lower() == wanted.lower():
            return int(n.split("=")[1]) if "=" in n else i
    return None


def _source(plug):
    src = cmds.listConnections(plug, source=True, destination=False, plugs=True,
                               skipConversionNodes=True)
    return src[0] if src else None


# =========================================================================== masque partage
def mask_plug():
    return PREFIX + "amount.outputX"


def ensure_mask(settings=None):
    """Cree (ou retrouve) le reseau de masque partage. Retourne le plug du masque."""
    s = dict(DEFAULTS, **(settings or {}))
    up_ok = True
    up = _node("aiStateVector", PREFIX + "normal", "mask")
    idx = _enum_index(up, "variable", "N")
    if idx is not None:
        _set(up + ".variable", idx)
    up_out = up + ".outValueY"
    if not cmds.objExists(up_out):
        up_ok = False
        warn(u"aiStateVector sans sortie Y : flaques partout (pas de détection du sol).", TOOL)

    up_rng = _node("aiRange", PREFIX + "groundRange", "mask")
    noise = _node("aiNoise", PREFIX + "noise", "mask")
    idx = _enum_index(noise, "coordSpace", "world")
    if idx is not None:
        _set(noise + ".coordSpace", idx)
    _set(noise + ".octaves", 4)
    noise_rng = _node("aiRange", PREFIX + "puddleRange", "mask")
    puddles = _node("multiplyDivide", PREFIX + "puddles", "mask")
    blend = _node("blendColors", PREFIX + "baseBlend", "mask")
    amount = _node("multiplyDivide", PREFIX + "amount", "mask")

    def link(src, dst):
        if _source(dst) != src:
            cmds.connectAttr(src, dst, force=True)

    if up_ok:
        link(up_out, up_rng + ".inputR")
        link(up_rng + ".outColorR", puddles + ".input1X")
    else:
        _set(puddles + ".input1X", 1.0)
    link(noise + ".outColor", noise_rng + ".input")
    link(noise_rng + ".outColorR", puddles + ".input2X")
    _set(blend + ".color1", 1, 1, 1, type="double3")
    link(puddles + ".outputX", blend + ".blender")
    link(blend + ".outputR", amount + ".input1X")
    update_mask(s)
    return mask_plug()


def update_mask(s):
    """Applique les reglages globaux sur le reseau partage."""
    s = dict(DEFAULTS, **s)
    _set(PREFIX + "groundRange.inputMin", s["ground_min"])
    _set(PREFIX + "groundRange.inputMax", max(s["ground_max"], s["ground_min"] + 0.01))
    _set(PREFIX + "groundRange.smoothstep", 1)
    size = max(s["size"], 0.001)
    _set(PREFIX + "noise.scale", 0.01 / size, 0.01 / size, 0.01 / size)
    # couverture : on monte le seuil du bruit quand la couverture baisse
    low = 1.0 - s["coverage"]
    _set(PREFIX + "puddleRange.inputMin", max(0.0, low - s["softness"] * 0.5))
    _set(PREFIX + "puddleRange.inputMax", min(1.0, low + s["softness"] * 0.5 + 0.001))
    _set(PREFIX + "puddleRange.smoothstep", 1)
    _set(PREFIX + "baseBlend.color2", s["base"], s["base"], s["base"], type="double3")
    _set(PREFIX + "amount.input2X", s["amount"])


def read_settings():
    """Relit les reglages depuis la scene (pour l'UI)."""
    s = dict(DEFAULTS)
    try:
        s["amount"] = cmds.getAttr(PREFIX + "amount.input2X")
        s["base"] = cmds.getAttr(PREFIX + "baseBlend.color2R")
        s["ground_min"] = cmds.getAttr(PREFIX + "groundRange.inputMin")
        s["ground_max"] = cmds.getAttr(PREFIX + "groundRange.inputMax")
        lo = cmds.getAttr(PREFIX + "puddleRange.inputMin")
        hi = cmds.getAttr(PREFIX + "puddleRange.inputMax")
        s["softness"] = max(0.0, hi - lo - 0.001)
        s["coverage"] = 1.0 - (lo + hi) * 0.5
        s["size"] = 0.01 / max(cmds.getAttr(PREFIX + "noise.scaleX"), 1e-6)
    except (RuntimeError, ValueError, TypeError):
        pass
    for n in wet_shaders()[:1]:
        base = short_name(n)
        if cmds.objExists(base + "_wetDarken"):
            s["darken"] = cmds.getAttr(base + "_wetDarken.input2X")
        if cmds.objExists(base + "_wetRough"):
            s["wet_rough"] = cmds.getAttr(base + "_wetRough.color1R")
        if cmds.objExists(base + "_wetCoat"):
            s["coat"] = cmds.getAttr(base + "_wetCoat.input2X")
    return s


# =========================================================================== shaders
def shaders_from_selection():
    sel = cmds.ls(selection=True, long=True) or []
    out = []
    for s in sel:
        if cmds.nodeType(s) in SHADER_TYPES:
            out.append(s)
            continue
        shapes = mesh_shapes(s)
        for sg in set(cmds.listConnections(shapes, type="shadingEngine") or []):
            for m in cmds.ls(cmds.listConnections(sg + ".surfaceShader") or [], materials=True) or []:
                if cmds.nodeType(m) in SHADER_TYPES and m not in out:
                    out.append(m)
    return out


def wet_shaders():
    return [m for m in cmds.ls(type=list(SHADER_TYPES)) or []
            if cmds.attributeQuery(ORIG, node=m, exists=True)]


def _remember(shader, attrs):
    data = {}
    for a in attrs:
        plug = "%s.%s" % (shader, a)
        src = _source(plug)
        val = cmds.getAttr(plug)
        if isinstance(val, list) and val and isinstance(val[0], tuple):
            val = list(val[0])
        data[a] = {"plug": src, "value": val}
    if not cmds.attributeQuery(ORIG, node=shader, exists=True):
        cmds.addAttr(shader, longName=ORIG, dataType="string")
    cmds.setAttr(shader + "." + ORIG, json.dumps(data), type="string")
    return data


def _feed(src_info, dst_plug, is_color):
    """Rebranche l'entree d'origine (plug ou valeur) sur dst_plug."""
    if src_info["plug"]:
        cmds.connectAttr(src_info["plug"], dst_plug, force=True)
    elif is_color:
        v = src_info["value"]
        _set(dst_plug, v[0], v[1], v[2], type="double3")
    else:
        _set(dst_plug, src_info["value"])


def wet_shader(shader, mask, s):
    if cmds.attributeQuery(ORIG, node=shader, exists=True):
        return False  # deja mouille
    coat_busy = (_source(shader + ".coat") is not None) or cmds.getAttr(shader + ".coat") > 0.001
    attrs = ["baseColor", "specularRoughness"] + ([] if coat_busy else
                                                  ["coat", "coatRoughness", "coatIOR"])
    orig = _remember(shader, attrs)
    base = short_name(shader)

    # couleur : original -> (x assombrir) -> blend
    dark = _node("multiplyDivide", base + "_wetDarken", "shader")
    _feed(orig["baseColor"], dark + ".input1", True)
    _set(dark + ".input2", s["darken"], s["darken"], s["darken"], type="double3")
    cb = _node("blendColors", base + "_wetColor", "shader")
    cmds.connectAttr(dark + ".output", cb + ".color1", force=True)
    _feed(orig["baseColor"], cb + ".color2", True)
    cmds.connectAttr(mask, cb + ".blender", force=True)
    cmds.connectAttr(cb + ".output", shader + ".baseColor", force=True)

    # roughness : original -> blend vers la roughness d'eau
    rb = _node("blendColors", base + "_wetRough", "shader")
    _set(rb + ".color1", s["wet_rough"], s["wet_rough"], s["wet_rough"], type="double3")
    if orig["specularRoughness"]["plug"]:
        cmds.connectAttr(orig["specularRoughness"]["plug"], rb + ".color2R", force=True)
    else:
        _set(rb + ".color2R", orig["specularRoughness"]["value"])
    cmds.connectAttr(mask, rb + ".blender", force=True)
    cmds.connectAttr(rb + ".outputR", shader + ".specularRoughness", force=True)

    # coat : couche d'eau
    if not coat_busy:
        cw = _node("multiplyDivide", base + "_wetCoat", "shader")
        cmds.connectAttr(mask, cw + ".input1X", force=True)
        _set(cw + ".input2X", s["coat"])
        cmds.connectAttr(cw + ".outputX", shader + ".coat", force=True)
        _set(shader + ".coatRoughness", 0.02)
        _set(shader + ".coatIOR", 1.33)
    return True


def dry_shader(shader):
    if not cmds.attributeQuery(ORIG, node=shader, exists=True):
        return False
    orig = json.loads(cmds.getAttr(shader + "." + ORIG) or "{}")
    for attr, data in orig.items():
        plug = "%s.%s" % (shader, attr)
        src = _source(plug)
        if src:
            cmds.disconnectAttr(src, plug)
        if data["plug"] and cmds.objExists(data["plug"].split(".")[0]):
            cmds.connectAttr(data["plug"], plug, force=True)
        elif isinstance(data["value"], list):
            _set(plug, *data["value"], type="double3")
        else:
            _set(plug, data["value"])
    base = short_name(shader)
    for suffix in ("_wetDarken", "_wetColor", "_wetRough", "_wetCoat"):
        if cmds.objExists(base + suffix):
            cmds.delete(base + suffix)
    cmds.deleteAttr(shader + "." + ORIG)
    return True


def delete_mask_if_unused():
    if wet_shaders():
        return
    nodes = [n for n in cmds.ls(PREFIX + "*") or []
             if cmds.attributeQuery(TAG, node=n, exists=True)]
    if nodes:
        cmds.delete(nodes)


# =========================================================================== API
def wet_selection(settings=None):
    if not ensure_arnold():
        return 0
    shaders = shaders_from_selection()
    if not shaders:
        warn(u"Sélectionne un asset (ou ses shaders aiStandardSurface).", TOOL)
        return 0
    s = dict(DEFAULTS, **(settings or {}))
    n = 0
    with undo_chunk("wetness"):
        mask = ensure_mask(s)
        for sh in shaders:
            try:
                n += 1 if wet_shader(sh, mask, s) else 0
            except RuntimeError as e:
                print("[%s] %s : %s" % (TOOL, sh, e))
    info(u"Pluie ajoutée sur %d shader(s) (%d déjà mouillé(s))." % (n, len(shaders) - n), TOOL)
    return n


def dry_selection(all_scene=False):
    shaders = wet_shaders() if all_scene else [s for s in shaders_from_selection()
                                               if s in wet_shaders()]
    n = 0
    with undo_chunk("wetnessDry"):
        for sh in shaders:
            n += 1 if dry_shader(sh) else 0
        delete_mask_if_unused()
    info(u"%d shader(s) séché(s), réseau d'origine restauré." % n, TOOL)
    return n


def apply_settings(s):
    """Reglages en direct : masque partage + valeurs par shader."""
    s = dict(DEFAULTS, **s)
    if cmds.objExists(PREFIX + "amount"):
        update_mask(s)
    for sh in wet_shaders():
        base = short_name(sh)
        _set(base + "_wetDarken.input2", s["darken"], s["darken"], s["darken"], type="double3")
        _set(base + "_wetRough.color1", s["wet_rough"], s["wet_rough"], s["wet_rough"],
             type="double3")
        _set(base + "_wetCoat.input2X", s["coat"])


# =========================================================================== UI
def show():
    from jerem_toolbox.core.qt import QtCore, QtWidgets
    from jerem_toolbox.ui.widgets import ToolDialog, button, label, row

    SLIDERS = [
        # cle, libelle, min, max, aide
        ("amount", u"Intensité de la pluie", 0.0, 1.0, u"Le bouton principal : 0 = sec, 1 = trempé."),
        ("base", u"Humidité des murs", 0.0, 1.0, u"Mouillé partout, même sur les surfaces verticales."),
        ("coverage", u"Couverture des flaques", 0.0, 1.0, u"Part du sol couverte de flaques."),
        ("softness", u"Bord des flaques", 0.0, 1.0, u"0 = bord net, 1 = très diffus."),
        ("size", u"Taille des flaques", 0.1, 10.0, u"Échelle du bruit (unités de scène x100)."),
        ("ground_min", u"Seuil 'sol'", 0.0, 1.0, u"À partir de quelle pente une surface "
                                                 u"reçoit des flaques (0 = même les murs)."),
        ("darken", u"Couleur mouillée (x)", 0.1, 1.0, u"Multiplicateur de la basecolor mouillée. "
                                                       u"0.5 = deux fois plus sombre."),
        ("wet_rough", u"Roughness de l'eau", 0.0, 0.5, u"Roughness là où c'est mouillé."),
        ("coat", u"Couche d'eau (coat)", 0.0, 1.0, u"Vernis d'eau par-dessus le matériau."),
    ]

    class Wetness(ToolDialog):
        TOOL_ID = "wetness"
        DEFAULT_SIZE = (460, 560)

        def build(self, layout):
            self.controls = {}
            s = read_settings() if cmds.objExists(PREFIX + "amount") else dict(DEFAULTS)
            layout.addLayout(row(button(u"Mouiller la sélection", self._wet, kind="primary",
                                        tip=u"Ajoute la pluie aux shaders de l'asset sélectionné."),
                                 button(u"Sécher la sélection", lambda: self._dry(False),
                                        tip=u"Restaure exactement les shaders d'origine."),
                                 button(u"Tout sécher", lambda: self._dry(True), kind="danger")))
            box = QtWidgets.QGroupBox(u"Réglages (en direct sur tous les shaders mouillés)")
            g = QtWidgets.QGridLayout(box)
            g.setColumnStretch(1, 1)
            for r, (key, text, lo, hi, tip) in enumerate(SLIDERS):
                lb = label(text, wrap=False)
                lb.setToolTip(tip)
                sl = QtWidgets.QSlider(QtCore.Qt.Horizontal)
                sl.setRange(0, 1000)
                sp = QtWidgets.QDoubleSpinBox()
                sp.setRange(lo, hi)
                sp.setDecimals(3)
                sp.setSingleStep((hi - lo) / 100.0)
                sp.setValue(min(max(s.get(key, DEFAULTS[key]), lo), hi))
                sl.setValue(int((sp.value() - lo) / (hi - lo) * 1000))
                sl.setToolTip(tip)
                sl.valueChanged.connect(lambda v, sp=sp, lo=lo, hi=hi: sp.setValue(lo + (hi - lo) * v / 1000.0))
                sp.valueChanged.connect(lambda v, sl=sl, lo=lo, hi=hi: (
                    sl.blockSignals(True), sl.setValue(int((v - lo) / (hi - lo) * 1000)),
                    sl.blockSignals(False), self._live()))
                g.addWidget(lb, r, 0)
                g.addWidget(sl, r, 1)
                g.addWidget(sp, r, 2)
                self.controls[key] = sp
            layout.addWidget(box)
            layout.addWidget(label(
                u"Astuce : rends une région (IPR Arnold) en bougeant 'Intensité' pour régler "
                u"le look. Les flaques sont en espace monde : elles restent continues d'un "
                u"asset à l'autre.", "faint"))
            layout.addLayout(row(button(u"Sélectionner les shaders mouillés", self._select_wet,
                                        kind="flat"),
                                 button(u"Valeurs par défaut", self._defaults, kind="flat"), None))
            layout.addStretch(1)
            self._refresh_status()

        def settings(self):
            s = {k: sp.value() for k, sp in self.controls.items()}
            s["ground_max"] = min(1.0, s["ground_min"] + 0.5)
            return s

        def _live(self):
            apply_settings(self.settings())

        def _wet(self):
            wet_selection(self.settings())
            self._refresh_status()

        def _dry(self, all_scene):
            dry_selection(all_scene)
            self._refresh_status()

        def _select_wet(self):
            sh = wet_shaders()
            if sh:
                cmds.select(sh, replace=True)
            self._refresh_status()

        def _defaults(self):
            for k, sp in self.controls.items():
                sp.setValue(DEFAULTS[k])

        def _refresh_status(self):
            n = len(wet_shaders())
            self.status(u"%d shader(s) mouillé(s) dans la scène." % n, "ok" if n else "info")

    return Wetness.launch()
