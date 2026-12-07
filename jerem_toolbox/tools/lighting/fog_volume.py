# -*- coding: utf-8 -*-
"""
Fog 3D - le fog procédural de Jérémie (fog_procedural.ma) : une vraie brume en VOLUME, posée en un clic.

C'est un fluide Maya SANS simulation (rien à cacher, rien à calculer) : sa densité vient d'une texture
Perlin 3D (« Textured opacity »), découpée par une courbe d'opacité, et l'origine de la texture glisse avec
le temps : la brume bouge. Arnold le rend en volume (step size, diffusion vers l'avant) : il prend toute la
lumière de la scène, les ombres des objets, les rayons de soleil.

Les réglages d'origine sont repris EXACTEMENT (relevés dans le .ma de Jérémie, sans les plugins studio
listés dans le fichier) ; la fenêtre n'en montre que quelques-uns :
    Densité          transparence du fluide (1 = l'original)
    Taille du bruit  fréquence de la texture (1 = l'original : des formes d'environ 7 m)
    Détail           octaves de la texture (7 = l'original)
    Couverture       biais d'entrée de l'opacité (-0.44 = l'original) : plus haut = plus de brume
    Animation        oui / non, et Vitesse (1 = l'original)
    Couleur          la couleur de la brume
Tout le reste : Attribute Editor du fluide (Textures, Shading), rien n'est caché.
"""
from __future__ import print_function

import maya.cmds as cmds

TOOL = "Fog 3D"
MARQUEUR = "jtbFog3d"
TAILLE = (20000.0, 1500.0, 15000.0)          # largeur, hauteur, profondeur (cm) : 200 x 15 x 150 m

# Réglages du fluidShape de fog_procedural.ma (noms courts Maya, valeurs exactes)
ORIGINE = [
    ("rt", 1), ("iss", True), ("sqvx", True), ("ots", 1027), ("dmt", 3),
    ("cl[0].clp", 0.0), ("cl[0].clc", (1.0, 1.0, 1.0)), ("cl[0].cli", 1),
    ("opa[0].opp", 0.0), ("opa[0].opfv", 0.0), ("opa[0].opi", 1),
    ("opa[1].opp", 1.0), ("opa[1].opfv", 1.0), ("opa[1].opi", 1),
    ("opa[2].opp", 0.15483871), ("opa[2].opfv", 0.066225164), ("opa[2].opi", 1),
    ("oib", -0.44289693236351013), ("t", (0.9972145, 0.9972145, 0.9972145)),
    ("i[0].ip", 0.0), ("i[0].ic", (0.0, 0.0, 0.0)), ("i[0].ii", 1),
    ("i[1].ip", 0.8), ("i[1].ic", (0.9, 0.2, 0.0)), ("i[1].ii", 1),
    ("i[2].ip", 1.0), ("i[2].ic", (1.5, 1.0, 0.0)), ("i[2].ii", 1),
    ("env[0].envp", 0.0), ("env[0].envc", (0.0, 0.0, 0.0)), ("env[0].envi", 1),
    ("dos", 2), ("tty", 1), ("otx", True), ("ivt", True), ("ra", 0.69916433095932007),
    ("txsc", (1.0, 0.75, 1.0)), ("tor", (29.805014, 29.805014, 27.019499)),
    ("dm", 7), ("fq", 0.001500000013038516), ("fr", 2.604456901550293),
    ("ai_step_size", 100.0), ("aiPhaseFunc", 0.30000001192092896),
]
# l'animation d'origine : textureOriginZ de 27.0195 (image 1001) à 27.13 (image 1193)
VITESSE_ORIGINE = (27.13 - 27.019498825073242) / (1193 - 1001)       # unités de texture par image
TRANSPARENCE_ORIGINE = 0.9972145
FREQUENCE_ORIGINE = 0.001500000013038516

# (clé, libellé, min, max, décimales, bulle) : tout ce que la fenêtre montre
SIMPLES = [
    ("densite", u"Densité", 0.0, 5.0, 2, u"1 = ton fog d'origine. Plus haut = plus épais."),
    ("taille", u"Taille du bruit", 0.1, 5.0, 2, u"1 = l'original (formes d'environ 7 m). Plus haut = plus gros."),
    ("detail", u"Détail", 1, 10, 0, u"Octaves du bruit : 7 = l'original. Moins = plus doux et plus rapide."),
    ("couverture", u"Couverture", -1.0, 1.0, 2, u"-0.44 = l'original. Plus haut = la brume remplit plus."),
    ("vitesse", u"Vitesse", 0.0, 10.0, 2, u"1 = la vitesse d'origine (la brume glisse lentement)."),
]


# =========================================================================== calculs purs (testés)
def densite_vers_transparence(d):
    """Densité (1 = l'original) -> transparence du fluide. 0 = vide, jamais négatif."""
    return max(0.0, min(1.0, 1.0 - (1.0 - TRANSPARENCE_ORIGINE) * max(0.0, float(d))))


def transparence_vers_densite(t):
    return max(0.0, (1.0 - float(t)) / (1.0 - TRANSPARENCE_ORIGINE))


def taille_vers_frequence(s):
    return FREQUENCE_ORIGINE / max(0.01, float(s))


def frequence_vers_taille(f):
    return FREQUENCE_ORIGINE / max(1e-9, float(f))


def cadrage(bbox, hauteur=None, marge=1.1):
    """bbox monde (xmin, ymin, zmin, xmax, ymax, zmax) -> (largeur, hauteur, profondeur), centre : le fog
    couvre la sélection (avec une marge) ; posé à la base de la sélection comme l'original (centre au sol)."""
    x0, y0, z0, x1, y1, z1 = bbox
    l = max(100.0, (x1 - x0) * marge)
    p = max(100.0, (z1 - z0) * marge)
    h = hauteur if hauteur else max(TAILLE[1], (y1 - y0) * 0.5)
    return (l, h, p), ((x0 + x1) / 2.0, y0, (z0 + z1) / 2.0)


def expression(fluide, ctl):
    """Le temps fait glisser la texture (même sens et même vitesse que l'original à Vitesse 1)."""
    return ("{f}.textureOriginZ = {ctl}.jtbOrigineZ + ({ctl}.jtbAnime ? (frame - 1001) * {v!r} * {ctl}.jtbVitesse"
            " : 0);"
            .format(f=fluide, ctl=ctl, v=VITESSE_ORIGINE))


# =========================================================================== Maya
# repli : le même attribut par son nom long (si un nom court venait à manquer dans une version de Maya)
LONGS = {"opp": "opacity_Position", "opfv": "opacity_FloatValue", "opi": "opacity_Interp",
         "clp": "color_Position", "clc": "color_Color", "cli": "color_Interp",
         "ip": "incandescence_Position", "ic": "incandescence_Color", "ii": "incandescence_Interp"}
LONGS_RACINE = {"opa": "opacity", "cl": "color", "i": "incandescence"}


def nom_long(attr):
    """« opa[2].opfv » -> « opacity[2].opacity_FloatValue » ; un nom sans équivalent revient tel quel. Pur."""
    if "." not in attr or "[" not in attr:
        return attr
    tete, enfant = attr.split(".", 1)
    racine, idx = tete.split("[", 1)
    if racine not in LONGS_RACINE or enfant not in LONGS:
        return attr
    return "%s[%s.%s" % (LONGS_RACINE[racine], idx, LONGS[enfant])


def _set(plug, v):
    if isinstance(v, (tuple, list)):
        cmds.setAttr(plug, *v, type="float3")
    else:
        cmds.setAttr(plug, v)


def fogs():
    return sorted(cmds.ls("*." + MARQUEUR, recursive=True, objectsOnly=True) or [])


def fogs_selection():
    out = []
    for s in cmds.ls(selection=True) or []:
        t = s if cmds.nodeType(s) == "transform" else (cmds.listRelatives(s, parent=True) or [s])[0]
        if cmds.attributeQuery(MARQUEUR, node=t, exists=True) and t not in out:
            out.append(t)
    return out


def fluide_de(t):
    return (cmds.listRelatives(t, shapes=True, type="fluidShape", fullPath=True) or [None])[0]


def creer(nom="FOG_3D", cibles=None):
    """Pose le fog. cibles (objets) : il couvre leur boîte englobante ; sinon la taille d'origine à
    l'origine. Rend le transform."""
    if not cmds.pluginInfo("mtoa", q=True, loaded=True):
        cmds.loadPlugin("mtoa")
    cibles = [c for c in (cibles or []) if cmds.objExists(c) and not cmds.attributeQuery(MARQUEUR, node=c,
                                                                                          exists=True)]
    if cibles:
        (l, h, p), centre = cadrage(cmds.exactWorldBoundingBox(cibles))
    else:
        (l, h, p), centre = TAILLE, (0.0, 0.0, 0.0)
    t = cmds.createNode("transform", name=nom)
    sh = cmds.createNode("fluidShape", name=t.split("|")[-1] + "Shape", parent=t)
    cmds.connectAttr("time1.outTime", sh + ".currentTime", force=True)
    for a, v in ORIGINE:
        for nom in (a, nom_long(a)):
            try:
                _set("%s.%s" % (sh, nom), v)
                break
            except Exception as e:  # noqa : une version sans cet attribut ne bloque pas le reste
                err = e
        else:
            print(u"[%s] %s.%s ignoré : %s" % (TOOL, sh, a, err))
    cmds.setAttr(sh + ".dimensionsW", l)
    cmds.setAttr(sh + ".dimensionsH", h)
    cmds.setAttr(sh + ".dimensionsD", p)
    cmds.xform(t, translation=centre, worldSpace=True)
    sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=t.split("|")[-1] + "_SG")
    cmds.connectAttr(sh + ".outColor", sg + ".volumeShader", force=True)
    cmds.sets(t, edit=True, forceElement=sg)
    cmds.addAttr(t, ln=MARQUEUR, at="bool", dv=True, hidden=True)
    cmds.addAttr(t, ln="jtbAnime", nn="Animation", at="bool", dv=True, keyable=True)
    cmds.addAttr(t, ln="jtbVitesse", nn="Vitesse", at="double", dv=1.0, keyable=True)
    cmds.addAttr(t, ln="jtbOrigineZ", nn="Origine Z", at="double", dv=ORIGINE_Z, keyable=True)
    cmds.expression(name=t.split("|")[-1] + "_temps", string=expression(sh, t), alwaysEvaluate=True)
    cmds.select(t)
    return t


ORIGINE_Z = dict(ORIGINE)["tor"][2]          # la valeur d'origine, atteinte à l'image 1001 (comme dans ton .ma)


def lire(t):
    sh = fluide_de(t)
    return {"densite": transparence_vers_densite(cmds.getAttr(sh + ".transparency")[0][0]),
            "taille": frequence_vers_taille(cmds.getAttr(sh + ".frequency")),
            "detail": cmds.getAttr(sh + ".depthMax"),
            "couverture": cmds.getAttr(sh + ".opacityInputBias"),
            "vitesse": cmds.getAttr(t + ".jtbVitesse"),
            "anime": bool(cmds.getAttr(t + ".jtbAnime")),
            "couleur": tuple(cmds.getAttr(sh + ".color[0].color_Color")[0])}


def regler(cle, valeur, cibles=None):
    """Un réglage de la fenêtre sur les fogs (sélectionnés par défaut). Rend les fogs réglés."""
    faits = []
    for t in (cibles if cibles is not None else fogs_selection()):
        sh = fluide_de(t)
        if not sh:
            continue
        if cle == "densite":
            x = densite_vers_transparence(valeur)
            cmds.setAttr(sh + ".transparency", x, x, x, type="float3")
        elif cle == "taille":
            cmds.setAttr(sh + ".frequency", taille_vers_frequence(valeur))
        elif cle == "detail":
            cmds.setAttr(sh + ".depthMax", int(round(valeur)))
        elif cle == "couverture":
            cmds.setAttr(sh + ".opacityInputBias", float(valeur))
        elif cle == "vitesse":
            cmds.setAttr(t + ".jtbVitesse", float(valeur))
        elif cle == "anime":
            cmds.setAttr(t + ".jtbAnime", bool(valeur))
        elif cle == "couleur":
            cmds.setAttr(sh + ".color[0].color_Color", *valeur, type="float3")
        faits.append(t)
    return faits


# =========================================================================== scène d'exemple
def _mat(nom, rgb, rough=0.8):
    m = cmds.shadingNode("aiStandardSurface", asShader=True, name=nom)
    cmds.setAttr(m + ".baseColor", *rgb, type="double3")
    cmds.setAttr(m + ".specularRoughness", rough)
    sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=nom + "SG")
    cmds.connectAttr(m + ".outColor", sg + ".surfaceShader")
    return sg


def build_example():
    """Scène neuve déjà ouverte : une vallée (sol, rangées d'arbres, rochers), un soleil bas qui passe entre
    les troncs, le fog posé dessus, une caméra. Rend le fog."""
    if not cmds.pluginInfo("mtoa", q=True, loaded=True):
        cmds.loadPlugin("mtoa")
    cmds.currentUnit(linear="cm", time="film")
    cmds.playbackOptions(minTime=1001, maxTime=1193, animationStartTime=1001, animationEndTime=1193)
    cmds.currentTime(1001)
    sol = cmds.polyPlane(name="sol_geo", width=24000, height=18000, sx=1, sy=1, ch=False)[0]
    cmds.sets(sol, e=True, forceElement=_mat("sol_SH", (0.08, 0.09, 0.07), 0.9))
    bois = _mat("tronc_SH", (0.07, 0.05, 0.04))
    roche = _mat("roche_SH", (0.14, 0.14, 0.13), 0.75)
    decor = [sol]
    import random
    rnd = random.Random(4)
    feuilles = _mat("sapin_SH", (0.03, 0.06, 0.035), 0.85)
    for i in range(90):                                 # une forêt de sapins : troncs + houppiers
        x, z = rnd.uniform(-10000, 10000), rnd.uniform(-8000, 3500)
        if abs(x) < 900 and z > 0:                      # une clairière dans l'axe de la caméra
            continue
        h = rnd.uniform(1800, 3600)
        r = rnd.uniform(30, 65)
        t = cmds.polyCylinder(name="tronc_%02d" % (i + 1), radius=r, height=h, sx=10, ch=False)[0]
        cmds.xform(t, translation=(x, h / 2.0, z))
        cmds.sets(t, e=True, forceElement=bois)
        c = cmds.polyCone(name="sapin_%02d" % (i + 1), radius=r * rnd.uniform(9, 13), height=h * 0.75, sx=14,
                          ch=False)[0]
        cmds.xform(c, translation=(x, h * 0.62, z))
        cmds.sets(c, e=True, forceElement=feuilles)
        decor += [t, c]
    for i in range(8):
        r = rnd.uniform(150, 450)
        ro = cmds.polySphere(name="rocher_%d" % (i + 1), radius=r, sx=12, sy=8, ch=False)[0]
        cmds.xform(ro, translation=(rnd.uniform(-6000, 6000), r * 0.25, rnd.uniform(-5000, 2500)),
                   scale=(1.5, 0.6, 1.1))
        cmds.sets(ro, e=True, forceElement=roche)
        decor.append(ro)
    cmds.group(decor, name="DECOR")
    fog = creer("FOG_3D", ["DECOR"])
    sh = fluide_de(fog)
    cmds.setAttr(sh + ".dimensionsH", TAILLE[1])         # la nappe garde la hauteur d'origine (15 m)
    cmds.setAttr(sh + ".aiStepSize", 40.0) if cmds.attributeQuery("aiStepSize", node=sh, exists=True) else \
        cmds.setAttr(sh + ".ai_step_size", 40.0)          # qualité démo (100 à l'origine : plus rapide)
    ciel = cmds.shadingNode("aiSkyDomeLight", asLight=True, name="ciel_lgt")
    cs = (cmds.listRelatives(ciel, shapes=True) or [ciel])[0]
    cmds.setAttr(cs + ".intensity", 0.5)
    cmds.setAttr(cs + ".color", 0.6, 0.68, 0.85, type="double3")
    sun = cmds.directionalLight(name="soleil_lgtShape", intensity=3.5, rgb=(1.0, 0.8, 0.55))
    cmds.xform((cmds.listRelatives(sun, parent=True) or [sun])[0], rotation=(-12, 200, 0))   # bas, contre-jour
    for a, v in (("aiAngle", 1.0), ("aiVolume", 1.0)):
        try:
            cmds.setAttr(sun + "." + a, v)
        except Exception:
            pass
    cam, cam_sh = cmds.camera(name="fog_cam", focalLength=32)
    cmds.xform(cam, translation=(0, 260, 6500), rotation=(1, 0, 0))
    cmds.setAttr(cam_sh + ".farClipPlane", 200000)
    for c in cmds.ls(type="camera") or []:
        cmds.setAttr(c + ".renderable", c == cam_sh)
    try:
        import mtoa.core
        mtoa.core.createOptions()
    except Exception:
        pass
    cmds.setAttr("defaultRenderGlobals.currentRenderer", "arnold", type="string")
    cmds.setAttr("defaultResolution.width", 1920)
    cmds.setAttr("defaultResolution.height", 1080)
    cmds.setAttr("defaultResolution.deviceAspectRatio", 1920 / 1080.0)
    for a, v in (("AASamples", 6), ("GIDiffuseSamples", 3), ("GIVolumeSamples", 3), ("GIVolumeDepth", 0)):
        try:
            cmds.setAttr("defaultArnoldRenderOptions." + a, v)
        except Exception:
            pass
    try:
        cmds.lookThru(cam)
    except Exception:
        pass
    cmds.select(fog)
    return fog


# =========================================================================== fenêtre
def show():
    from jerem_toolbox.core.maya_utils import undo_chunk
    from jerem_toolbox.core.qt import QtCore, QtGui, QtWidgets
    from jerem_toolbox.ui import style
    from jerem_toolbox.ui.widgets import ToolDialog, big_button, label

    def sur(fn):
        """Un bouton / un réglage ne fait JAMAIS tomber la fenêtre : l'erreur est dite, le détail imprimé."""
        def garde(self, *args):
            try:
                return fn(self, *args)
            except Exception as e:  # noqa
                if isinstance(e, RuntimeError) and "deleted" in str(e):
                    return None
                import traceback
                traceback.print_exc()
                try:
                    self.status(u"%s (détail dans le Script Editor)" % e, "error")
                except Exception:
                    pass
            return None
        garde.__name__ = fn.__name__
        return garde

    class Fog3D(ToolDialog):
        TOOL_ID = "fog_volume"
        DEFAULT_SIZE = (430, 470)

        def build(self, layout):
            self._drag = False
            self._loading = False
            self.ctrls = {}
            layout.addWidget(big_button(u"AJOUTER LE FOG", self._create,
                                        tip=u"Objets sélectionnés : le fog les couvre. Rien : 200 x 15 x 150 m à "
                                            u"l'origine (ton fog d'origine)."))
            self.who = label(u"", "dim")
            layout.addWidget(self.who)
            self.box = QtWidgets.QWidget()
            g = QtWidgets.QGridLayout(self.box)
            g.setContentsMargins(0, 0, 0, 0)
            g.setColumnMinimumWidth(0, 120)
            self.col = QtWidgets.QPushButton()
            self.col.setFixedHeight(22)
            self.col.setToolTip(u"La couleur de la brume.")
            self.col.clicked.connect(self._pick_color)
            g.addWidget(label(u"Couleur", wrap=False), 0, 0)
            g.addWidget(self.col, 0, 1, 1, 2)
            r = 1
            for cle, text, lo, hi, dec, tip in SIMPLES:
                if cle == "vitesse":
                    self.anim = QtWidgets.QCheckBox(u"Animation")
                    self.anim.setToolTip(u"La brume glisse (au rendu, en lecture et en batch) ou reste figée.")
                    self.anim.toggled.connect(self._anim)
                    g.addWidget(self.anim, r, 1, 1, 2)
                    r += 1
                self._slider(g, r, cle, text, lo, hi, dec, tip)
                r += 1
            layout.addWidget(self.box)
            layout.addWidget(label(u"Vrai volume Arnold : il prend la lumière de la scène et les ombres des objets. "
                                   u"Le reste : Attribute Editor du fluide.", "faint"))
            layout.addStretch(1)
            self.add_more(u"Scène d'exemple (forêt dans la brume)", self._example)
            self.add_more(u"Remettre les réglages d'origine", self._reset, separator=True)
            self.add_more(u"Sélectionner tous les fogs", lambda: cmds.select(fogs(), replace=True))
            self._job = None
            try:
                self._job = cmds.scriptJob(event=["SelectionChanged", lambda: QtCore.QTimer.singleShot(0, self._read)])
            except Exception:
                pass
            self._read()

        def _slider(self, g, r, cle, text, lo, hi, dec, tip):
            lb = label(text, wrap=False)
            lb.setToolTip(tip)
            sl = QtWidgets.QSlider(QtCore.Qt.Horizontal)
            sl.setRange(0, 1000)
            sl.setToolTip(tip)
            sp = QtWidgets.QDoubleSpinBox()
            sp.setRange(lo, hi)
            sp.setDecimals(dec)
            sp.setSingleStep(1.0 if dec == 0 else (hi - lo) / 50.0)
            sp.setMinimumWidth(70)
            sl.valueChanged.connect(lambda *_a, sp=sp, sl=sl, lo=lo, hi=hi:
                                    sp.setValue(lo + (hi - lo) * sl.value() / 1000.0))
            sp.valueChanged.connect(lambda *_a, sp=sp, sl=sl, lo=lo, hi=hi, cle=cle: (
                sl.blockSignals(True), sl.setValue(int(round((sp.value() - lo) / (hi - lo) * 1000))),
                sl.blockSignals(False), self._live(cle, sp.value())))
            sl.sliderPressed.connect(self._drag_start)
            sl.sliderReleased.connect(self._drag_end)
            g.addWidget(lb, r, 0)
            g.addWidget(sl, r, 1)
            g.addWidget(sp, r, 2)
            self.ctrls[cle] = (sl, sp)

        @sur
        def _live(self, cle, valeur):
            if self._loading:
                return
            if self._drag:
                n = regler(cle, valeur)
            else:
                with undo_chunk("fog3dTune"):
                    n = regler(cle, valeur)
            if not n:
                self.status(u"Sélectionne un fog (ou AJOUTER LE FOG).", "warn")

        def _drag_start(self):
            if not self._drag:
                cmds.undoInfo(openChunk=True, chunkName="fog3dTune")
                self._drag = True

        def _drag_end(self):
            if self._drag:
                self._drag = False
                cmds.undoInfo(closeChunk=True)

        def closeEvent(self, event):
            self._drag_end()
            try:
                if self._job and cmds.scriptJob(exists=self._job):
                    cmds.scriptJob(kill=self._job, force=True)
            except Exception:
                pass
            super(Fog3D, self).closeEvent(event)

        @sur
        def _read(self):
            sel = fogs_selection()
            self.box.setEnabled(bool(sel))
            self.who.setText((u"Réglage de : %s" % u", ".join(sel)) if sel else
                             u"Sélectionne un fog pour le régler (%d dans la scène)." % len(fogs()))
            if not sel:
                return
            v = lire(sel[0])
            self._loading = True
            try:
                for cle, (sl, sp) in self.ctrls.items():
                    sp.setValue(float(v[cle]))
                self.anim.setChecked(v["anime"])
                for w in self.ctrls["vitesse"]:
                    w.setEnabled(v["anime"])
                c = QtGui.QColor.fromRgbF(*[max(0.0, min(1.0, x)) for x in v["couleur"]])
                self.col.setStyleSheet("background:%s;border:1px solid %s;border-radius:4px;" % (
                    c.name(), style.C["line"]))
            finally:
                self._loading = False

        @sur
        def _anim(self, on):
            if self._loading:
                return
            with undo_chunk("fog3dAnim"):
                regler("anime", bool(on))
            for w in self.ctrls["vitesse"]:
                w.setEnabled(bool(on))

        @sur
        def _create(self):
            cibles = [s for s in cmds.ls(selection=True, transforms=True) or []]
            with undo_chunk("fog3dCreate"):
                t = creer("FOG_3D", cibles)
            self.status(u"%s posé%s. IPR Arnold pour le voir (un fluide se voit mal dans le viewport)." % (
                t, (u" sur %d objet(s)" % len(cibles)) if cibles else u" (taille d'origine)"), "ok")
            self._read()

        @sur
        def _pick_color(self):
            sel = fogs_selection()
            if not sel:
                return
            cur = lire(sel[0])["couleur"]
            c = QtWidgets.QColorDialog.getColor(QtGui.QColor.fromRgbF(*[max(0.0, min(1.0, x)) for x in cur]),
                                                self, u"Couleur de la brume")
            if c.isValid():
                with undo_chunk("fog3dColor"):
                    regler("couleur", (c.redF(), c.greenF(), c.blueF()))
                self._read()

        @sur
        def _reset(self):
            sel = fogs_selection()
            with undo_chunk("fog3dReset"):
                for cle, v in (("densite", 1.0), ("taille", 1.0), ("detail", 7), ("couverture", dict(ORIGINE)["oib"]),
                               ("vitesse", 1.0), ("anime", True), ("couleur", (1.0, 1.0, 1.0))):
                    regler(cle, v, sel)
            self._read()
            self.status(u"Réglages d'origine remis sur %d fog(s)." % len(sel), "ok")

        @sur
        def _example(self):
            from jerem_toolbox.tools.pipeline import examples
            examples.show()

    return Fog3D.launch()
