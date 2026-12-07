# -----------------------------------------------------------------------------
# Jerem Toolbox | Roughness Gamma
# Categorie : shading    Lancement : launch()   (ou via la fenetre Toolbox)
# Origine   : Maya Prep -> Roughness Gamma v1.0 (hello3.txt)
# Integration : auto-lancement retire, chemins/prefixes studio neutralises,
#               logique d'origine conservee. Doc : docs/TOOLS.md#roughness-gamma
# -----------------------------------------------------------------------------
import colorsys
import maya.cmds as cmds
import maya.mel as mel

MESH_SUFFIX = "_mesh"
GRP_SUFFIX = "_grp"

# Mets -90 si tes meshes Blender arrivent couch



"""
=============================================================================
Maya Prep -> Roughness Gamma   v1.0   (Maya 2022 / MtoA)
=============================================================================

Reglage rapide du GAMMA de l'aiColorCorrect de roughness, pour monter ou
baisser la roughness en un clic sur les meshes / groupes selectionnes.

Marche meme si les shaders sont tous differents : le script ne se fie ni au
nom du shader ni a son type. Pour chaque materiau de la selection il remonte
le reseau a partir de l'entree de roughness (specularRoughness, roughness...)
et prend l'aiColorCorrect qu'il y trouve. Si le shader vient du builder, le
repere 'mpRoughCC' est utilise en premier.

  Gamma > 1  -> roughness plus haute (map plus claire)
  Gamma < 1  -> roughness plus basse

  [Slider / champ]   gamma absolu
  [x1.25] [/1.25]    relatif : multiplie le gamma actuel de chaque shader
                     (les shaders gardent leurs ecarts entre eux)
  [Reset 1.0]        gamma = 1

Un aiColorCorrect partage par plusieurs shaders n'est traite qu'une fois.
Si la roughness est en mode constante (chaine debranchee), le gamma est
quand meme regle mais n'aura d'effet qu'une fois repasse en mode Map.
Rien n'est cree ni supprime. Un seul undo par clic.
=============================================================================
"""

import maya.cmds as cmds

WINDOW = "MAYAPREP_ROUGH_GAMMA"
VERSION = "1.0"

# Entrees de roughness testees, dans l'ordre, selon le type de shader
ROUGH_PLUGS = ("specularRoughness", "roughness", "reflectionRoughness",
               "eccentricity")

GAMMA_MIN = 0.01
STEP = 1.25


# =========================================================================
# DETECTION
# =========================================================================

def selected_shapes():
    sel = cmds.ls(selection=True, long=True) or []
    shapes = []
    for node in sel:
        node = node.split(".")[0]          # selection de faces -> objet
        if not cmds.objExists(node):
            continue
        if cmds.nodeType(node) == "mesh":
            candidates = [node]
        else:
            candidates = cmds.listRelatives(node, allDescendents=True,
                                            type="mesh", fullPath=True) or []
        for s in candidates:
            if s in shapes:
                continue
            try:
                if cmds.getAttr(s + ".intermediateObject"):
                    continue
            except Exception:
                pass
            shapes.append(s)
    return shapes


def shaders_of(shapes):
    shaders = []
    for shape in shapes:
        for sg in set(cmds.listConnections(shape, type="shadingEngine") or []):
            for mat in cmds.listConnections(sg + ".surfaceShader", source=True,
                                            destination=False) or []:
                if mat not in shaders:
                    shaders.append(mat)
    return shaders


def upstream_color_correct(shader):
    """aiColorCorrect en amont d'une entree de roughness, ou None.

    On part du plug de roughness et on remonte tout le reseau : le premier
    aiColorCorrect rencontre (le plus proche du shader) est le bon, meme
    s'il y a un aiRange ou autre entre les deux.
    """
    for attr in ROUGH_PLUGS:
        plug = "%s.%s" % (shader, attr)
        if not cmds.objExists(plug):
            continue
        try:
            sources = cmds.listConnections(plug, source=True,
                                           destination=False) or []
        except Exception:
            continue
        # parcours en largeur : le plus proche d'abord
        seen = set()
        queue = list(sources)
        while queue:
            node = queue.pop(0)
            if node in seen:
                continue
            seen.add(node)
            if cmds.nodeType(node) == "aiColorCorrect":
                return node
            queue.extend(cmds.listConnections(node, source=True,
                                              destination=False) or [])
    return None


def find_rough_cc(shader):
    """Retourne (aiColorCorrect, branche). branche=False : repere seulement."""
    if cmds.attributeQuery("mpRoughCC", node=shader, exists=True):
        name = cmds.getAttr(shader + ".mpRoughCC")
        if name and cmds.objExists(name) \
                and cmds.nodeType(name) == "aiColorCorrect":
            live = upstream_color_correct(shader)
            return name, live == name

    live = upstream_color_correct(shader)
    if live:
        return live, True

    # dernier recours : convention de nom du builder
    from jerem_toolbox.core import nomenclature
    base, kind, _t = nomenclature.split_suffix(shader)
    if kind == "material":
        guess = base + "_RoughCC"
        if cmds.objExists(guess) and cmds.nodeType(guess) == "aiColorCorrect":
            return guess, False
    return None, False


def collect():
    """(liste de {cc, shaders, branche}, shaders sans CC)."""
    shaders = shaders_of(selected_shapes())
    by_cc = {}
    order = []
    missing = []
    for shader in shaders:
        cc, live = find_rough_cc(shader)
        if not cc:
            missing.append(shader)
            continue
        if cc not in by_cc:
            by_cc[cc] = {"cc": cc, "shaders": [], "live": live}
            order.append(cc)
        by_cc[cc]["shaders"].append(shader)
        by_cc[cc]["live"] = by_cc[cc]["live"] or live
    return [by_cc[c] for c in order], missing, len(shaders)


# =========================================================================
# GAMMA
# =========================================================================

def get_gamma(cc):
    """Gamma courant. Sur aiColorCorrect c'est un float unique ; les
    variantes gammaR/G/B sont gerees au cas ou la version de MtoA differe."""
    for attr in ("gamma", "gammaR"):
        plug = "%s.%s" % (cc, attr)
        if cmds.objExists(plug):
            try:
                value = cmds.getAttr(plug)
                if isinstance(value, (list, tuple)):
                    value = value[0]
                    if isinstance(value, (list, tuple)):
                        value = value[0]
                return float(value)
            except Exception:
                pass
    return None


def set_gamma(cc, value):
    value = max(GAMMA_MIN, float(value))
    done = False
    for attr in ("gamma", "gammaR", "gammaG", "gammaB"):
        plug = "%s.%s" % (cc, attr)
        if not cmds.objExists(plug):
            continue
        # un plug alimente par une connexion ne se regle pas
        if cmds.listConnections(plug, source=True, destination=False):
            continue
        try:
            cmds.setAttr(plug, value)
            done = True
        except Exception:
            pass
    return done


def apply(mode, value=None, quiet=False):
    """mode : 'set' (absolu), 'mul' (relatif)."""
    groups, missing, total = collect()
    if not total:
        cmds.warning("Aucun shader sur la selection "
                     "(selectionne des meshes ou leurs groupes).")
        return
    if not groups:
        cmds.warning("Aucun aiColorCorrect de roughness trouve sur %d "
                     "shader(s)." % total)
        return

    changed = 0
    detached = []
    failed = []
    cmds.undoInfo(openChunk=True)
    try:
        for g in groups:
            cc = g["cc"]
            if mode == "mul":
                current = get_gamma(cc)
                if current is None:
                    failed.append(cc)
                    continue
                new = current * value
            else:
                new = value
            if set_gamma(cc, new):
                changed += 1
                if not g["live"]:
                    detached.append(g)
            else:
                failed.append(cc)
    finally:
        cmds.undoInfo(closeChunk=True)

    if quiet:
        return changed

    if mode == "mul":
        label = "gamma x%.3g" % value
    else:
        label = "gamma = %.3g" % value
    msg = "Roughness %s : %d correcteur(s) / %d shader(s)" % (
        label, changed, total)
    print(msg)
    for shader in missing:
        print("  - %s : pas d'aiColorCorrect de roughness (ignore)" % shader)
    for cc in failed:
        print("  ! %s : attribut gamma introuvable ou connecte" % cc)
    for g in detached:
        print("  ~ %s : roughness en constante (chaine debranchee), "
              "sans effet tant que le mode Map n'est pas remis" % g["cc"])
    if missing:
        msg += "  (%d ignore(s))" % len(missing)
    cmds.inViewMessage(amg=msg, pos="midCenter", fade=True)
    return changed


def read_selection_gamma():
    """Gamma moyen de la selection, ou None."""
    groups, _missing, _total = collect()
    values = [get_gamma(g["cc"]) for g in groups]
    values = [v for v in values if v is not None]
    if not values:
        return None, 0
    return sum(values) / len(values), len(values)


# =========================================================================
# INTERFACE
# =========================================================================

def launch():
    """Point d'entree Toolbox : fenêtre Qt au gabarit (v0.16). L'ancienne reste : launch_cmds()."""
    from jerem_toolbox.core.qt import QtCore, QtWidgets
    from jerem_toolbox.ui.widgets import ToolDialog, button, label, row

    class RoughGamma(ToolDialog):
        TOOL_ID = "roughness_gamma"
        DEFAULT_SIZE = (440, 360)

        def build(self, lay):
            lay.addWidget(label(u"Sélectionne des meshes ou leurs groupes : le gamma de l'aiColorCorrect de "
                                u"roughness de chaque shader est réglé, quel que soit le shader.", "faint"))
            plus = button(u"▲  Plus rugueux", lambda: self._apply("mul", STEP), kind="primary",
                          tip=u"Multiplie le gamma de chaque shader par %.2f (les écarts entre shaders "
                              u"sont gardés)." % STEP)
            minus = button(u"▼  Plus brillant", lambda: self._apply("mul", 1.0 / STEP), kind="primary",
                           tip=u"Divise le gamma de chaque shader par %.2f." % STEP)
            for b in (plus, minus):
                b.setMinimumHeight(44)
            lay.addLayout(row(plus, minus))
            self.slider = QtWidgets.QSlider(QtCore.Qt.Horizontal)
            self.slider.setRange(20, 300)
            self.slider.setValue(100)
            self.spin = QtWidgets.QDoubleSpinBox()
            self.spin.setRange(GAMMA_MIN, 10.0)
            self.spin.setDecimals(2)
            self.spin.setSingleStep(0.05)
            self.spin.setValue(1.0)
            self.slider.valueChanged.connect(lambda v: self.spin.setValue(v / 100.0))
            self.slider.sliderReleased.connect(lambda: self._apply("set", self.spin.value()))
            self.spin.editingFinished.connect(self._from_spin)
            lay.addLayout(row(label(u"Gamma (absolu)", "dim", False), self.slider, self.spin))
            lay.addWidget(label(u"Gamma > 1 = plus rugueux · < 1 = plus brillant. Le réglage s'applique quand "
                                u"tu relâches le curseur : un geste = un Ctrl+Z.", "faint"))
            lay.addLayout(row(button(u"Lire le gamma de la sélection", self._read, kind="flat"), None,
                              button(u"Remettre à 1.0", self._reset, kind="flat")))
            lay.addStretch(1)

        def _apply(self, mode, value):
            n = apply(mode, value)
            if n:
                self.status(u"%d correcteur(s) réglé(s). Ctrl+Z pour annuler (détail : Script Editor)." % n,
                            "ok")
            else:
                self.status(u"Aucun aiColorCorrect de roughness sur la sélection.", "warn")

        def _from_spin(self):
            self.slider.blockSignals(True)
            self.slider.setValue(int(round(self.spin.value() * 100)))
            self.slider.blockSignals(False)
            self._apply("set", self.spin.value())

        def _reset(self):
            self.spin.setValue(1.0)
            self._from_spin()

        def _read(self):
            value, count = read_selection_gamma()
            if value is None:
                self.status(u"Aucun aiColorCorrect de roughness sur la sélection.", "warn")
                return
            self.spin.setValue(value)
            self.slider.blockSignals(True)
            self.slider.setValue(int(round(value * 100)))
            self.slider.blockSignals(False)
            self.status(u"Gamma moyen de la sélection : %.3f (%d correcteur(s))." % (value, count), "info")

    return RoughGamma.launch()


def launch_cmds():
    if cmds.window(WINDOW, exists=True):
        cmds.deleteUI(WINDOW)
    cmds.window(WINDOW, title="Roughness Gamma %s" % VERSION,
                widthHeight=(330, 190))
    cmds.columnLayout(adjustableColumn=True, rowSpacing=6,
                      columnOffset=("both", 10))
    cmds.text(label="", height=4)
    cmds.text(label="Gamma du aiColorCorrect de roughness "
                    "(selection) :", align="left")

    slider = cmds.floatSliderGrp(
        field=True, label="Gamma", columnWidth3=(45, 55, 150),
        minValue=0.2, maxValue=3.0, fieldMinValue=GAMMA_MIN,
        fieldMaxValue=10.0, value=1.0, precision=2, step=0.05)

    def from_slider(quiet):
        def _cb(*_a):
            apply("set", cmds.floatSliderGrp(slider, q=True, value=True),
                  quiet=quiet)
        return _cb

    cmds.floatSliderGrp(slider, e=True, dragCommand=from_slider(True),
                        changeCommand=from_slider(False))

    cmds.rowLayout(numberOfColumns=2, adjustableColumn=1,
                   columnWidth2=(150, 150))
    cmds.button(label="Roughness + (x%.2f)" % STEP, height=30,
                command=lambda *_a: apply("mul", STEP))
    cmds.button(label="Roughness - (/%.2f)" % STEP, height=30,
                command=lambda *_a: apply("mul", 1.0 / STEP))
    cmds.setParent("..")

    def reset(*_a):
        cmds.floatSliderGrp(slider, e=True, value=1.0)
        apply("set", 1.0)

    cmds.button(label="Reset gamma = 1.0", height=26, command=reset)

    def read(*_a):
        value, count = read_selection_gamma()
        if value is None:
            cmds.warning("Aucun aiColorCorrect de roughness sur la "
                         "selection.")
            return
        cmds.floatSliderGrp(slider, e=True, value=value)
        print("Gamma moyen de la selection : %.3f (%d correcteur(s))"
              % (value, count))

    cmds.button(label="Lire le gamma de la selection", height=24,
                command=read)
    cmds.showWindow(WINDOW)
