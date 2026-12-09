# -*- coding: utf-8 -*-
"""
Grunge - la fenêtre : bibliothèque à vignettes, « deux clics », couches réglables.

    1er clic : une vignette (matériau intelligent ou couche seule)
    2e clic  : AJOUTER SUR LA SÉLECTION      (double-clic sur la vignette = les deux d'un coup)

Puis la liste « Couches du shader » montre ce qui est posé ; une couche choisie = ses curseurs.
Charte : docs/DESIGN.md (ToolDialog, un seul gros bouton, statut après chaque clic, français).
"""
from __future__ import division, print_function

import math
import os
import random

from jerem_grunge import spec

TOOL = "Grunge"


# =========================================================================== vignettes (dessinées, aucune image tierce)
def _bruit(w, h, ech, graine):
    """Bruit de valeur lissé w x h (0-1), pur Python : assez rapide pour des vignettes 96 px."""
    r = random.Random(graine)
    gx, gy = int(w / ech) + 2, int(h / ech) + 2
    g = [[r.random() for _ in range(gx)] for _ in range(gy)]
    out = []
    for y in range(h):
        fy = y / ech
        y0 = int(fy)
        ty = fy - y0
        ty = ty * ty * (3 - 2 * ty)
        ligne = []
        for x in range(w):
            fx = x / ech
            x0 = int(fx)
            tx = fx - x0
            tx = tx * tx * (3 - 2 * tx)
            a = g[y0][x0] + (g[y0][x0 + 1] - g[y0][x0]) * tx
            b = g[y0 + 1][x0] + (g[y0 + 1][x0 + 1] - g[y0 + 1][x0]) * tx
            ligne.append(a + (b - a) * ty)
        out.append(ligne)
    return out


# Matière de base de chaque vignette (dessinée ici, aucune image tierce)
BASES = {"SMT_Metal_Rouille": "metal", "SMT_Metal_Peint_Use": "peint", "SMT_Beton_Sale": "beton",
         "SMT_Brique_Ancienne": "brique", "SMT_Bois_Abime": "bois", "SMT_Platre_Vieux": "platre",
         "SMT_Entrepot_Poussiere": "metal"}


def motif(nom, u, v, n):
    """(couleur linéaire, creux 0-1) de la matière de base au point (u, v). n = bruit 0-1. Pur."""
    if nom == "metal":
        joint = max(0.0, 1.0 - min(abs(u - 0.5), abs(v - 0.34), abs(v - 0.68)) / 0.012)
        g = 0.2 + 0.05 * n
        return (g, g * 1.02, g * 1.08), joint
    if nom == "peint":
        joint = max(0.0, 1.0 - abs(v - 0.5) / 0.012)
        return (0.07 + 0.02 * n, 0.17 + 0.03 * n, 0.24 + 0.03 * n), joint
    if nom == "beton":
        g = 0.36 + 0.1 * n
        return (g, g * 0.98, g * 0.93), max(0.0, 1.0 - n / 0.25)
    if nom == "brique":
        rang = int(v * 6)
        uu = u * 3 + (0.5 if rang % 2 else 0.0)
        joint = max(max(0.0, 1.0 - abs(v * 6 - round(v * 6)) / 0.12), max(0.0, 1.0 - abs(uu - round(uu)) / 0.05))
        joint = min(1.0, joint)
        teinte = 0.8 + 0.3 * ((int(uu) * 7 + rang * 3) % 5) / 5.0
        brique = (0.3 * teinte + 0.04 * n, 0.09 * teinte, 0.06 * teinte)
        mortier = (0.3, 0.28, 0.25)
        return tuple(b + (m - b) * joint for b, m in zip(brique, mortier)), joint
    if nom == "bois":
        planche = u * 4
        joint = max(0.0, 1.0 - abs(planche - round(planche)) / 0.06)
        fibre = 0.5 + 0.5 * math.sin(v * 60.0 + int(planche) * 2.0 + n * 6.0)
        return (0.2 + 0.06 * fibre, 0.12 + 0.035 * fibre, 0.06 + 0.02 * fibre), joint
    if nom == "platre":
        g = 0.55 + 0.06 * n
        return (g, g * 0.95, g * 0.85), max(0.0, 1.0 - n / 0.2) * 0.6
    g = 0.3 + 0.06 * n
    return (g, g, g * 1.03), max(0.0, 1.0 - n / 0.25)


def masque_vignette(famille, u, v, n, creux):
    """Forme illustrative de chaque famille (même logique que le réseau). u, v en 0-1. Pur."""
    if famille == "aretes":
        return max(0.0, 1.0 - min(u, v, 1 - u, 1 - v) / 0.14)
    if famille == "creux":
        return min(1.0, creux * 1.2 + max(0.0, 0.35 - n) * 1.5)
    if famille == "dessus":
        return max(0.0, 1.0 - v / 0.42)
    if famille == "coulures":
        return max(0.0, 1.0 - v / 0.95) * (0.5 + 0.5 * math.sin(u * 41.0 + n * 4.0)) ** 2
    if famille == "sol":
        return max(0.0, (v - 0.6) / 0.4)
    return 0.8


def pixels_vignette(couches, w=96, h=96, base="neutre", graine=1):
    """[[(r, g, b)]] : une matière de base, puis chaque couche par-dessus avec son masque. Pur."""
    fond = _bruit(w, h, 9.0, graine + 99)
    grain = _bruit(w, h, 2.0, graine + 7)
    img, creux = [], []
    for y in range(h):
        ligne, cl = [], []
        for x in range(w):
            col, cr = motif(base, x / (w - 1.0), y / (h - 1.0), 0.7 * fond[y][x] + 0.3 * grain[y][x])
            ligne.append(list(col))
            cl.append(cr)
        img.append(ligne)
        creux.append(cl)
    for i, (couche, v) in enumerate(couches):
        c = spec.COUCHES[couche]
        ech = max(2.5, min(12.0, v["echelle"] / 2.5))
        n = _bruit(w, h, ech, graine * 31 + i)
        col = v["couleur"]
        for y in range(h):
            for x in range(w):
                f = masque_vignette(c["famille"], x / (w - 1.0), y / (h - 1.0), n[y][x], creux[y][x])
                m = spec.masque_attendu(f, 0.45 + n[y][x], v["quantite"], v["douceur"])
                if m > 0:
                    p = img[y][x]
                    img[y][x] = [p[j] + (col[j] - p[j]) * m for j in range(3)]
    # léger éclairage : haut un peu plus clair, bords un peu plus sombres (lecture de volume)
    for y in range(h):
        for x in range(w):
            u, vv = x / (w - 1.0), y / (h - 1.0)
            k = 1.12 - 0.25 * vv - 0.35 * max(0.0, 0.06 - min(u, vv, 1 - u, 1 - vv)) / 0.06
            img[y][x] = [ch * k for ch in img[y][x]]
    return img


def _qpixmap(couches, taille=96, graine=1, base="neutre"):
    from jerem_toolbox.core.qt import QtGui
    px = pixels_vignette(couches, taille, taille, base=base, graine=graine)
    im = QtGui.QImage(taille, taille, QtGui.QImage.Format_RGB32)
    for y in range(taille):
        for x in range(taille):
            r, g, b = [max(0, min(255, int(255 * (c ** (1 / 2.2))))) for c in px[y][x]]
            im.setPixel(x, y, QtGui.qRgb(r, g, b))
    return QtGui.QPixmap.fromImage(im)


def _question_existant(deja):
    """Des shaders ont déjà du grunge : True = remplacer leurs couches, False = ajouter par-dessus, None = rien."""
    try:
        import maya.cmds as cmds
        r = cmds.confirmDialog(
            title=u"Grunge", message=u"%d shader(s) ont déjà du grunge (%s).\n\nRemplacer leurs couches par "
            u"celles-ci, ou les ajouter par-dessus (7 couches au maximum) ?" % (
                len(deja), u", ".join(spec.base(s) for s in deja[:3])),
            button=[u"Remplacer", u"Ajouter par-dessus", u"Annuler"], defaultButton=u"Remplacer",
            cancelButton=u"Annuler", dismissString=u"Annuler")
    except Exception:
        return False
    return {u"Remplacer": True, u"Ajouter par-dessus": False}.get(r)


def elements(mode):
    """Vignettes à montrer : [(clé, titre, texte, couches)]. mode = 'smart' ou 'couches'."""
    if mode == "smart":
        return [(sid, n, t, spec.smart(sid)) for sid, n, t, _c in spec.SMART]
    return [(k, spec.COUCHES[k]["nom"], spec.COUCHES[k]["texte"], [(k, spec.valeurs(k))])
            for k in spec.ORDRE_COUCHES]


# =========================================================================== fenêtre
def show():
    from jerem_toolbox.core import prefs
    from jerem_toolbox.core.qt import QtCore, QtGui, QtWidgets
    from jerem_toolbox.ui import style
    from jerem_toolbox.ui.widgets import ToolDialog, big_button, button, label

    def sur(fn):
        """Un clic ne fait JAMAIS tomber la fenêtre : l'erreur est dite, le détail imprimé."""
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
        return garde

    CACHE = {}

    class Grunge(ToolDialog):
        TOOL_ID = "grunge"
        DEFAULT_SIZE = (470, 880)

        def build(self, layout):
            self.mode = prefs.get("grunge_mode", "smart")
            self.dosage = prefs.get("grunge_dosage", "moyen")
            self._sel_cle = None
            self._shader = None
            self._couches = []
            self._sig = None
            self._loading = False
            self._drag = False

            # --- 1. la cible
            card = QtWidgets.QFrame()
            card.setObjectName("grgCard")
            card.setStyleSheet("#grgCard{background:%s;border:1px solid %s;border-left:4px solid %s;"
                               "border-radius:8px;}" % (style.C["card"], style.C["line"], style.C["accent"]))
            cl = QtWidgets.QVBoxLayout(card)
            cl.setContentsMargins(12, 8, 12, 8)
            self.cible = label(u"Cible : sélectionne un asset texturé", "h2", wrap=False)
            self.detail = label(u"", "dim")
            cl.addWidget(self.cible)
            cl.addWidget(self.detail)
            layout.addWidget(card)

            # --- 2. la bibliothèque
            onglets = QtWidgets.QHBoxLayout()
            self.btn_modes = {}
            for cle, txt, tip in (("smart", u"Matériaux intelligents", u"Plusieurs couches réglées ensemble."),
                                  ("couches", u"Couches seules", u"Une couche à la fois : rouille, saleté...")):
                b = button(txt, (lambda k=cle: self._mode(k)), kind="flat", tip=tip,
                           min_width=self.fontMetrics().horizontalAdvance(txt) + 34
                           if hasattr(self.fontMetrics(), "horizontalAdvance") else 170)
                b.setCheckable(True)
                self.btn_modes[cle] = b
                onglets.addWidget(b)
            onglets.addStretch(1)
            layout.addLayout(onglets)

            self.liste = QtWidgets.QListWidget()
            self.liste.setViewMode(QtWidgets.QListView.IconMode)
            self.liste.setIconSize(QtCore.QSize(84, 84))
            self.liste.setGridSize(QtCore.QSize(102, 116))
            self.liste.setMovement(QtWidgets.QListView.Static)
            self.liste.setFlow(QtWidgets.QListView.LeftToRight)     # un bandeau qui défile : la fenêtre
            self.liste.setWrapping(False)                           # tient sur un écran 1080p
            self.liste.setWordWrap(True)
            self.liste.setHorizontalScrollMode(QtWidgets.QAbstractItemView.ScrollPerPixel)
            self.liste.setFixedHeight(140)
            self.liste.setToolTip(u"Un clic choisit ; double-clic = ajouter tout de suite sur la sélection.")
            self.liste.itemSelectionChanged.connect(self._choisi)
            self.liste.itemDoubleClicked.connect(lambda *_: self._ajouter())
            layout.addWidget(self.liste)

            bloc_dosage = QtWidgets.QWidget()           # conteneur à hauteur fixe : jamais sous la grille
            bloc_dosage.setFixedHeight(34)
            dos = QtWidgets.QHBoxLayout(bloc_dosage)
            dos.setContentsMargins(0, 0, 0, 0)
            dos.addWidget(label(u"Dosage :", "dim", wrap=False))
            self.btn_dosage = {}
            for cle, txt, _f in spec.PRESETS_DOSAGE:
                b = button(txt, (lambda k=cle: self._dose(k)), kind="flat",
                           tip=u"Multiplie la quantité de chaque couche du matériau intelligent.")
                b.setCheckable(True)
                self.btn_dosage[cle] = b
                dos.addWidget(b)
            dos.addStretch(1)
            layout.addWidget(bloc_dosage)
            self.descr = label(u"Choisis une vignette.", "faint")
            layout.addWidget(self.descr)

            # --- 3. l'action
            self.big = big_button(u"AJOUTER SUR LA SÉLECTION", self._ajouter,
                                  tip=u"Pose la vignette choisie PAR-DESSUS les textures des shaders sélectionnés "
                                      u"(objets, faces ou shaders). Rien n'est remplacé. Un clic = un Ctrl+Z.")
            layout.addWidget(self.big)

            # --- 4. le résultat : couches du shader
            layout.addWidget(label(u"Couches du shader", "section"))
            self.couches = QtWidgets.QListWidget()
            self.couches.setFixedHeight(76)
            self.couches.setToolTip(u"De haut en bas : la couche du dessus en premier. Choisis-en une pour la régler.")
            self.couches.itemSelectionChanged.connect(self._couche_choisie)
            layout.addWidget(self.couches)
            r = QtWidgets.QHBoxLayout()
            r.addWidget(button(u"▲", lambda: self._deplacer(1), kind="flat", tip=u"Monter la couche (passe par-dessus)."))
            r.addWidget(button(u"▼", lambda: self._deplacer(-1), kind="flat", tip=u"Descendre la couche."))
            self.btn_masque = button(u"Voir le masque", self._masque, kind="flat",
                                     tip=u"Le mesh rend le masque de la couche en noir et blanc dans l'IPR Arnold. "
                                         u"Ton shader n'est pas touché ; reclique pour revenir.")
            self.btn_masque.setCheckable(True)
            r.addWidget(self.btn_masque)
            self.btn_couleur = button(u"Couleur...", self._couleur, kind="flat",
                                      tip=u"Couleur de la couche (la rugosité et le métal suivent la couche).")
            r.addWidget(self.btn_couleur)
            # cartes perso : n'importe quelle texture N&B (masque), une texture couleur (double texture mélangée
            # par le masque), la carte de hauteur du matériau du dessous (enduit : mélange par hauteur)
            self.btn_cartes = QtWidgets.QToolButton()
            self.btn_cartes.setText(u"Cartes ▾")
            self.btn_cartes.setPopupMode(QtWidgets.QToolButton.InstantPopup)
            self.btn_cartes.setToolTip(u"Tes textures dans la couche : carte N&B qui découpe le masque, texture "
                                       u"couleur à la place de la couleur unie, carte de hauteur (enduit).")
            mc = QtWidgets.QMenu(self.btn_cartes)
            self.act_carte = mc.addAction(u"Carte N&B (découpe le masque)…", lambda: self._carte("carte"))
            self.act_tex = mc.addAction(u"Texture couleur (remplace la couleur unie)…", lambda: self._carte("texture"))
            self.act_haut = mc.addAction(u"Carte de hauteur du dessous (enduit)…", lambda: self._carte("hauteur"))
            mc.addSeparator()
            self.act_carte_x = mc.addAction(u"Retirer la carte N&B", lambda: self._cartes_set({"carte": u""}))
            self.act_tex_x = mc.addAction(u"Retirer la texture couleur", lambda: self._cartes_set({"texture": u""}))
            self.act_haut_x = mc.addAction(u"Retirer la carte de hauteur", lambda: self._cartes_set({"hauteur": u""}))
            self.btn_cartes.setMenu(mc)
            r.addWidget(self.btn_cartes)
            r.addStretch(1)
            r.addWidget(button(u"Retirer", self._retirer, kind="flat",
                               tip=u"Retire la couche choisie ; celles du dessus et du dessous se recollent. Ctrl+Z."))
            layout.addLayout(r)

            self.grille = QtWidgets.QGridLayout()
            self.grille.setHorizontalSpacing(8)
            self.grille.setVerticalSpacing(4)
            self.grille.setColumnStretch(1, 1)
            self.grille.setColumnMinimumWidth(0, 150)
            self.spins = {}
            VAR = ("grand", "moyen", "petit")
            i = 0
            for k in spec.ORDRE_REGLAGES:
                if k not in VAR:
                    self._ligne(i, k)
                    i += 1
            # les 3 variations de bruit sur UNE ligne (fenêtre qui tient sur un portable)
            lbv = label(u"Variations (grand · moyen · petit)", wrap=False)
            lbv.setToolTip(u"Trois bruits mélangés : grandes taches, taille des taches, petits détails. "
                           u"Chaque curseur dose le sien.")
            self._var_row = QtWidgets.QHBoxLayout()
            self._var_row.setSpacing(6)
            self.grille.addWidget(lbv, i, 0)
            self.grille.addLayout(self._var_row, i, 1, 1, 2)
            for k in VAR:
                self._ligne(i, k, compact=lbv)
            layout.addLayout(self.grille)

            r2 = QtWidgets.QHBoxLayout()
            r2.addWidget(button(u"Préparer l'asset", self._preparer, kind="flat",
                                tip=u"Calcule une fois arêtes / haut / bas de chaque pièce dans un colorSet : "
                                    u"rendu plus rapide et plus précis sur les maillages denses. Les couches "
                                    u"déjà posées sont reconstruites. Ctrl+Z."))
            r2.addWidget(button(u"Voir en IPR", self._ipr, kind="flat",
                                tip=u"Ouvre l'Arnold RenderView : le grunge ne se voit pas dans le viewport."))
            r2.addStretch(1)
            r2.addWidget(button(u"Rapport…", self._rapport, kind="flat",
                                tip=u"Un dossier + zip à envoyer à Claude : versions, nœuds Arnold, tes couches, "
                                    u"liens cassés, rendu de la vue, ta note. Pour corriger l'outil à distance."))
            layout.addLayout(r2)
            self.opt_vitres = self.add_option(u"Grunge aussi sur les vitres", False,
                                              tip=u"Par défaut, les shaders glass / window / verre / vitre (ou "
                                                  u"transparents) d'un asset sont sautés.")
            self.add_more(u"Tout retirer de la sélection", self._tout_retirer,
                          tip=u"Retire toutes les couches des shaders sélectionnés (un seul Ctrl+Z).")
            self.add_more(u"Sélectionner les nœuds de la couche", self._select_noeuds,
                          tip=u"Pour les ouvrir dans l'Hypershade.")
            from jerem_grunge import banc
            for i, (mode, txt) in enumerate(banc.MODES):
                self.add_more(u"Banc d'essai sol + cube : %s…" % txt.lower(), lambda m=mode: self._banc(m),
                              separator=(i == 0))
            self.add_more(u"Convertir les anciennes couches (layers RGBA)", self._convertir, separator=True)
            self.add_more(u"Diagnostic (Script Editor)", self._diagnostic)
            self.add_more(u"Rapport pour Claude…", self._rapport)

            self._mode(self.mode)
            self._dose(self.dosage)
            self._activer_reglages(False)
            self._timer = QtCore.QTimer(self)
            self._timer.timeout.connect(self._tick)
            self._timer.start(800)
            # après Ctrl+Z / Ctrl+Y la sélection ne change pas : sans ça, la liste des couches resterait périmée
            # et le clic suivant agirait sur un état qui n'existe plus
            self._jobs = []
            try:
                import maya.cmds as cmds
                for ev in ("Undo", "Redo"):
                    self._jobs.append(cmds.scriptJob(event=[ev, self._relire]))
            except Exception:
                pass
            self._tick()

        def _relire(self):
            self._sig = None
            QtCore.QTimer.singleShot(0, self._tick)

        # ------------------------------------------------------------------ bibliothèque
        def _ligne(self, i, k, compact=None):
            txt, lo, hi, dec, tip = spec.REGLAGES[k]
            lb = compact or label(txt, wrap=False)
            if not compact:
                lb.setToolTip(tip)
            sl = QtWidgets.QSlider(QtCore.Qt.Horizontal)
            sl.setRange(0, 1000)
            sp = QtWidgets.QDoubleSpinBox()
            sp.setRange(lo, hi)
            sp.setDecimals(dec)
            sp.setFixedWidth(84)
            sp.setMinimumHeight(30)
            sp.setSingleStep((hi - lo) / 100.0)
            log = k in ("echelle", "portee")            # cm : curseur logarithmique, lisible de 0.5 à 500

            def vers_sl(val):
                if log:
                    return int(round(1000 * math.log(val / lo) / math.log(hi / lo)))
                return int(round(1000 * (val - lo) / (hi - lo)))

            def depuis_sl(pos):
                if log:
                    return lo * math.exp(math.log(hi / lo) * pos / 1000.0)
                return lo + (hi - lo) * pos / 1000.0

            def slot_sl(*_a):
                sp.setValue(depuis_sl(sl.value()))
                if compact:
                    sl.setToolTip(u"%s : %.2f" % (txt, sp.value()))

            def slot_sp(*_a):
                sl.blockSignals(True)
                sl.setValue(vers_sl(float(sp.value())))
                sl.blockSignals(False)
                self._change(k, float(sp.value()))

            sl.valueChanged.connect(slot_sl)
            sp.valueChanged.connect(slot_sp)
            sl.sliderPressed.connect(self._drag_debut)
            sl.sliderReleased.connect(self._drag_fin)
            if compact:                                  # ligne partagée : curseur seul, valeur en infobulle
                sl.setToolTip(u"%s : %s" % (txt, tip))
                sl.setAccessibleName(txt)
                self._var_row.addWidget(sl, 1)
                sp.hide()
                sp.setParent(self)
            else:
                self.grille.addWidget(lb, i, 0)
                self.grille.addWidget(sl, i, 1)
                self.grille.addWidget(sp, i, 2)
            self.spins[k] = (sp, sl, lb)

        @sur
        def _mode(self, k):
            self.mode = k if k in ("smart", "couches") else "smart"
            prefs.set("grunge_mode", self.mode)
            for c, b in self.btn_modes.items():
                b.setChecked(c == self.mode)
            for b in self.btn_dosage.values():
                b.setEnabled(self.mode == "smart")
            self._remplir()

        @sur
        def _dose(self, k):
            self.dosage = k if k in [d[0] for d in spec.PRESETS_DOSAGE] else "moyen"
            prefs.set("grunge_dosage", self.dosage)
            for c, b in self.btn_dosage.items():
                b.setChecked(c == self.dosage)

        def _facteur(self):
            return dict((c, f) for c, _t, f in spec.PRESETS_DOSAGE).get(self.dosage, 1.0)

        def _remplir(self):
            self.liste.clear()
            for i, (cle, titre, texte, couches) in enumerate(elements(self.mode)):
                if cle not in CACHE:
                    CACHE[cle] = _qpixmap(couches, 84, graine=i + 3, base=BASES.get(cle, "neutre"))
                it = QtWidgets.QListWidgetItem(QtGui.QIcon(CACHE[cle]), titre)
                it.setData(QtCore.Qt.UserRole, cle)
                it.setToolTip(u"%s\n%s" % (titre, texte))
                self.liste.addItem(it)
            self._sel_cle = None
            self.descr.setText(u"Choisis une vignette.")

        @sur
        def _choisi(self):
            its = self.liste.selectedItems()
            if not its:
                return
            self._sel_cle = its[0].data(QtCore.Qt.UserRole)
            for cle, titre, texte, couches in elements(self.mode):
                if cle == self._sel_cle:
                    noms = u", ".join(spec.COUCHES[c]["nom"].lower() for c, _v in couches)
                    self.descr.setText(u"%s : %s (%s)" % (titre, texte, noms) if self.mode == "smart"
                                       else u"%s : %s" % (titre, texte))

        def _couches_choisies(self):
            if not self._sel_cle:
                return []
            if self.mode == "smart":
                return spec.smart(self._sel_cle, self._facteur())
            return [(self._sel_cle, spec.valeurs(self._sel_cle))]

        # ------------------------------------------------------------------ actions
        @sur
        def _ajouter(self):
            from jerem_grunge import maya_grunge as mg
            couches = self._couches_choisies()
            if not couches:
                self.status(u"Choisis d'abord une vignette (1er clic), puis ajoute (2e clic).", "warn")
                return
            shaders, bare = mg.shaders_selection()
            sautees = [] if self.opt_vitres.isChecked() else mg.vitres(shaders)
            shaders = [s for s in shaders if s not in sautees]
            if not shaders:
                self.status(u"Sélectionne un asset texturé (objets, faces ou shaders aiStandardSurface)." if not
                            sautees else u"Seulement des vitres dans la sélection (%s) : ⋯ > « Grunge aussi sur "
                            u"les vitres » pour les salir quand même." % u", ".join(spec.base(s) for s in sautees[:3]),
                            "warn")
                return
            remplacer = False
            deja = [s for s in shaders if mg.chaine(s)]
            if deja:
                r = _question_existant(deja)
                if r is None:
                    self.status(u"Rien fait.", "warn")
                    return
                remplacer = r
            partages = [s for s in shaders if len(mg.utilisateurs(s)) > 1]
            faits, rates = mg.appliquer(shaders, couches, remplacer)
            msg = u"%d couche(s) %s sur %d shader(s)." % (len(couches) * len(faits),
                                                          u"posée(s) (anciennes remplacées)" if remplacer
                                                          else u"ajoutée(s)", len(faits))
            if sautees:
                msg += u" Vitres sautées : %s." % u", ".join(spec.base(s) for s in sautees[:4])
            if partages:
                msg += u" Attention : %s sert à plusieurs objets, ils changent tous." % u", ".join(
                    spec.base(s) for s in partages[:3])
            if bare:
                msg += u" %d objet(s) sans shader ignoré(s)." % len(bare)
            if rates:
                msg += u" Sauté : %s." % u" ; ".join(rates[:3])
            self.status(msg + u" Ctrl+Z pour annuler.", "warn" if (rates or partages) else "ok")
            self._sig = None
            self._tick()

        def _uid(self):
            its = self.couches.selectedItems()
            return its[0].data(QtCore.Qt.UserRole) if its else None

        @sur
        def _retirer(self):
            from jerem_grunge import maya_grunge as mg
            from jerem_toolbox.core.maya_utils import undo_chunk
            uid = self._uid()
            if not (uid and self._shader):
                self.status(u"Choisis une couche dans la liste.", "warn")
                return
            with undo_chunk("grungeRetirer"):
                ok = mg.retirer(self._shader, uid)
            self.status(u"Couche retirée, le reste est recollé. Ctrl+Z pour la remettre." if ok
                        else u"Couche introuvable (déjà retirée ?).", "ok" if ok else "warn")
            self._sig = None
            self._tick()

        @sur
        def _deplacer(self, sens):
            from jerem_grunge import maya_grunge as mg
            from jerem_toolbox.core.maya_utils import undo_chunk
            uid = self._uid()
            if not (uid and self._shader):
                self.status(u"Choisis une couche dans la liste.", "warn")
                return
            with undo_chunk("grungeOrdre"):
                ok = mg.deplacer(self._shader, uid, sens)
            self.status(u"Ordre changé (la couche du dessus couvre les autres)." if ok else
                        u"Déjà tout en haut / tout en bas.", "ok" if ok else "info")
            self._sig = None
            self._tick()

        @sur
        def _tout_retirer(self):
            from jerem_grunge import maya_grunge as mg
            from jerem_toolbox.core.maya_utils import undo_chunk
            shaders, _b = mg.shaders_selection()
            n = 0
            with undo_chunk("grungeToutRetirer"):
                for s in shaders:
                    n += mg.retirer_tout(s)
            self.status(u"%d couche(s) retirée(s), shaders rendus comme avant. Ctrl+Z pour annuler." % n,
                        "ok" if n else "info")
            self._sig = None
            self._tick()

        @sur
        def _preparer(self):
            from jerem_grunge import maya_grunge as mg
            ok, rates, pieces, n = mg.preparer_selection()
            if not ok and rates:
                self.status(rates[0], "warn")
                return
            msg = u"%d mesh(es) préparé(s), %d pièce(s) repérée(s)" % (ok, pieces)
            if n:
                msg += u", %d couche(s) reconstruite(s) sur le colorSet" % n
            if rates:
                msg += u". Sauté : %s" % u" ; ".join(rates[:2])
            self.status(msg + u". Ctrl+Z pour annuler.", "warn" if rates else "ok")
            self._sig = None
            self._tick()

        @sur
        def _masque(self):
            from jerem_grunge import maya_grunge as mg
            from jerem_toolbox.core.maya_utils import undo_chunk
            if not self._shader:
                self.btn_masque.setChecked(False)
                self.status(u"Sélectionne un asset qui a des couches.", "warn")
                return
            with undo_chunk("grungeMasque"):
                if self.btn_masque.isChecked():
                    uid = self._uid() or (self._couches[-1]["uid"] if self._couches else None)
                    n = mg.apercu_on(self._shader, uid) if uid else 0
                    if not n:
                        self.btn_masque.setChecked(False)
                        self.status(u"Rien à montrer : choisis une couche.", "warn")
                        return
                    self.status(u"Masque affiché (blanc = la couche est là). Reclique pour revenir.", "ok")
                else:
                    mg.apercu_off(self._shader)
                    self.status(u"Retour au shader.", "ok")

        @sur
        def _ipr(self):
            from jerem_toolbox.tools.shading import breakup_edges
            ok = breakup_edges.open_ipr()
            self.status(u"RenderView ouverte : lance l'IPR (▶) si besoin." if ok else
                        u"RenderView introuvable (MtoA chargé ?).", "info" if ok else "warn")

        @sur
        def _rapport(self):
            import os
            from jerem_grunge import rapport
            dlg = QtWidgets.QDialog(self)
            dlg.setWindowTitle(u"Rapport Grunge")
            lay = QtWidgets.QVBoxLayout(dlg)
            lay.addWidget(label(u"Ce que tu vois, ce qui ne va pas (facultatif) :"))
            note = QtWidgets.QPlainTextEdit()
            note.setPlaceholderText(u"ex. la rouille est trop orange ; rien sur les arêtes du coffre ; "
                                    u"l'IPR a ramé en bougeant Taille")
            note.setMinimumHeight(90)
            lay.addWidget(note)
            c_rendu = QtWidgets.QCheckBox(u"Rendre la vue (image + temps de rendu)")
            c_rendu.setChecked(True)
            c_masq = QtWidgets.QCheckBox(u"Rendre aussi le masque de chaque couche (plus long)")
            lay.addWidget(c_rendu)
            lay.addWidget(c_masq)
            lay.addWidget(label(u"Sélectionne d'abord l'objet ou le shader concerné. Aucun chemin complet "
                                u"n'est écrit ; rien ne part tout seul.", "faint"))
            go = big_button(u"GÉNÉRER LE RAPPORT", dlg.accept)
            lay.addWidget(go)
            if dlg.exec_() != QtWidgets.QDialog.Accepted:
                return
            dossier = rapport.dossier_defaut()
            p_md, p_zip, d = rapport.collecter(dossier, note.toPlainText(), c_rendu.isChecked(),
                                               c_rendu.isChecked() and c_masq.isChecked(), on_step=self.loading)
            try:
                with open(p_md, "rb") as f:
                    QtWidgets.QApplication.clipboard().setText(f.read().decode("utf-8"))
            except Exception:
                pass
            QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(os.path.dirname(p_md)))
            n_err = len(d.get("erreurs", []))
            self.status(u"Rapport prêt (texte copié) : envoie %s%s" % (
                os.path.basename(p_zip or os.path.dirname(p_md)),
                u" (%d erreur(s) notée(s) dedans)" % n_err if n_err else u""), "warn" if n_err else "ok")

        @sur
        def _couleur(self):
            uid = self._uid()
            c = [x for x in self._couches if x["uid"] == uid]
            if not c:
                self.status(u"Choisis une couche dans la liste.", "warn")
                return
            r, g, b = c[0]["valeurs"]["couleur"]
            q = QtWidgets.QColorDialog.getColor(QtGui.QColor.fromRgbF(r, g, b), self, u"Couleur de la couche")
            if q.isValid():
                self._change("couleur", (q.redF(), q.greenF(), q.blueF()))

        @sur
        def _select_noeuds(self):
            from jerem_grunge import maya_grunge as mg
            uid = self._uid()
            nds = []
            for mixc in mg.chaine(self._shader) if self._shader else []:
                if mg._attr(mixc, "jtbUid") == uid:
                    nds = list(mg.noeuds_couche(self._shader, mixc).values())
            if nds:
                mg._cmds().select(nds, replace=True)
                self.status(u"%d nœud(s) sélectionné(s)." % len(nds), "ok")
            else:
                self.status(u"Choisis une couche dans la liste.", "warn")

        @sur
        def _banc(self, mode):
            from jerem_grunge import banc
            from jerem_toolbox.core.maya_utils import new_scene_safely
            if not new_scene_safely(u"Grunge", u"construire le banc d'essai"):
                self.status(u"Banc d'essai annulé : ta scène est gardée.", "info")
                return
            stations, bilan, vue = banc.build(mode)
            rates = [b for b in bilan if u"ÉCHEC" in b]
            self.status(u"Banc : %d station(s), une caméra chacune (cam_…), vue %s.%s" % (
                len(stations), vue, u" %d échec(s) : Script Editor." % len(rates) if rates else u""),
                "warn" if rates else "ok")
            self._sig = None
            self._tick()

        @sur
        def _diagnostic(self):
            from jerem_grunge import maya_grunge as mg
            shaders, bare = mg.shaders_selection()
            lignes = [u"[Grunge] %d shader(s), %d objet(s) sans shader" % (len(shaders), len(bare))]
            for s in shaders:
                lignes.append(u"  %s : préparé=%s, utilisé par %d objet(s)" % (
                    s, mg.shader_prepare(s), len(mg.utilisateurs(s))))
                for c in mg.lire(s):
                    lignes.append(u"    %s %s %s" % (c["uid"], c["couche"], c["valeurs"]))
            print(u"\n".join(lignes))
            self.status(u"Diagnostic écrit dans le Script Editor.", "info")

        # ------------------------------------------------------------------ réglages en direct
        def closeEvent(self, event):
            self._drag_fin()                  # fenêtre fermée en plein glissé : jamais de bloc d'annulation ouvert
            try:
                import maya.cmds as cmds
                for j in getattr(self, "_jobs", []):
                    if cmds.scriptJob(exists=j):
                        cmds.scriptJob(kill=j, force=True)
            except Exception:
                pass
            super(Grunge, self).closeEvent(event)

        def _drag_debut(self):
            if not self._drag:
                try:
                    import maya.cmds as cmds
                    cmds.undoInfo(openChunk=True, chunkName="grungeReglage")
                    self._drag = True
                except Exception:
                    self._drag = False

        def _drag_fin(self):
            if self._drag:
                self._drag = False
                try:
                    import maya.cmds as cmds
                    cmds.undoInfo(closeChunk=True)
                except Exception:
                    pass

        @sur
        def _change(self, k, val):
            if self._loading:
                return
            from jerem_grunge import maya_grunge as mg
            uid = self._uid()
            c = [x for x in self._couches if x["uid"] == uid]
            if not (c and self._shader):
                return
            v = dict(c[0]["valeurs"])
            v[k] = val
            v = spec.valeurs(c[0]["couche"], v)
            c[0]["valeurs"] = v
            if self._drag:
                mg.regler(self._shader, uid, v)
            else:
                from jerem_toolbox.core.maya_utils import undo_chunk
                with undo_chunk("grungeReglage"):
                    mg.regler(self._shader, uid, v)
            it = self.couches.selectedItems()
            if it:
                it[0].setText(self._texte_couche(c[0]))

        def _activer_reglages(self, on, couche=None):
            for k, (sp, sl, lb) in self.spins.items():
                ok = on and (not couche or spec.reglage_utile(couche, k))
                for w in (sp, sl, lb):
                    w.setEnabled(ok)
            self.btn_couleur.setEnabled(on)
            self.btn_cartes.setEnabled(on)
            hauteur = bool(couche and spec.COUCHES[couche]["famille"] == "hauteur")
            self.act_haut.setEnabled(hauteur)
            self.act_haut_x.setEnabled(hauteur)

        def _couche_actuelle(self):
            uid = self._uid()
            c = [x for x in self._couches if x["uid"] == uid]
            return c[0] if c else None

        @sur
        def _carte(self, cle):
            c = self._couche_actuelle()
            if not c:
                self.status(u"Choisis une couche dans la liste.", "warn")
                return
            titres = {"carte": u"Carte N&B : blanc = la couche est là", "texture": u"Texture couleur de la couche",
                      "hauteur": u"Carte de hauteur du matériau du dessous (blanc = haut)"}
            chemin, _f = QtWidgets.QFileDialog.getOpenFileName(
                self, titres[cle], c["valeurs"].get(cle) or u"",
                u"Images (*.png *.jpg *.jpeg *.tif *.tiff *.exr *.tx *.tga *.bmp);;Tous (*)")
            if not chemin:
                return
            d = {cle: chemin}
            if cle == "hauteur":
                taille, ok_ = QtWidgets.QInputDialog.getDouble(
                    self, u"Carte de hauteur", u"Taille d'une répétition de TA texture du dessous (cm) :\n"
                    u"la même que sa projection, pour que l'enduit tombe pile dans les joints.",
                    float(c["valeurs"].get("hauteur_taille", 100.0)), 1.0, 100000.0, 1)
                if not ok_:
                    return
                d["hauteur_taille"] = taille
            self._cartes_set(d)

        @sur
        def _cartes_set(self, d):
            from jerem_grunge import maya_grunge as mg
            from jerem_toolbox.core.maya_utils import undo_chunk
            c = self._couche_actuelle()
            if not (c and self._shader):
                self.status(u"Choisis une couche dans la liste.", "warn")
                return
            if c.get("ancien"):
                self.status(u"Couche de l'ancien format : ⋯ > Convertir les anciennes couches, puis recommence.",
                            "warn")
                return
            v = dict(c["valeurs"], **d)
            with undo_chunk("grungeCartes"):
                mg.regler(self._shader, c["uid"], v)
            c["valeurs"] = spec.valeurs(c["couche"], v)
            noms = [u"%s : %s" % (k, os.path.basename(x) if x else u"retirée") for k, x in d.items()
                    if k in ("carte", "texture", "hauteur")]
            self.status(u"Cartes : %s. Ctrl+Z pour annuler." % u", ".join(noms), "ok")
            it = self.couches.selectedItems()
            if it:
                it[0].setText(self._texte_couche(c))

        @sur
        def _convertir(self):
            from jerem_grunge import maya_grunge as mg
            from jerem_toolbox.core.maya_utils import undo_chunk
            shaders, _b = mg.shaders_selection()
            n = 0
            with undo_chunk("grungeConvertir"):
                for sh in shaders:
                    n += mg.convertir_v1(sh)
            self.status(u"%d couche(s) de l'ancien format passées en layers RGBA. Ctrl+Z pour annuler." % n
                        if n else u"Aucune couche de l'ancien format dans la sélection.", "ok" if n else "info")
            self._sig = None
            self._tick()

        @sur
        def _couche_choisie(self):
            uid = self._uid()
            c = [x for x in self._couches if x["uid"] == uid]
            if not c:
                self._activer_reglages(False)
                return
            self._loading = True
            try:
                for k, (sp, sl, lb) in self.spins.items():
                    sp.setValue(float(c[0]["valeurs"].get(k, 0.0)))
            finally:
                self._loading = False
            self._activer_reglages(True, c[0]["couche"])

        @staticmethod
        def _texte_couche(c):
            v = c["valeurs"]
            extra = u"".join(u" · " + t for k, t in (("carte", u"carte"), ("texture", u"texture"),
                                                     ("hauteur", u"hauteur")) if v.get(k))
            return u"%s · %d %%%s%s%s" % (spec.COUCHES[c["couche"]]["nom"], round(v["quantite"] * 100),
                                          u" · préparé" if c.get("prepare") else u"", extra,
                                          u" · ancien format" if c.get("ancien") else u"")

        # ------------------------------------------------------------------ lecture de la sélection
        @sur
        def _tick(self):
            from jerem_grunge import maya_grunge as mg
            try:
                import maya.cmds as cmds
                sel = tuple(cmds.ls(selection=True) or [])
            except Exception:
                sel = ()
            if sel == self._sig and self._sig is not None:
                return
            self._sig = sel
            try:
                shaders, bare = mg.shaders_selection()
            except Exception:
                shaders, bare = [], []
            garde = self._uid()
            self.couches.clear()
            self._couches = []
            self._shader = shaders[0] if shaders else None
            if not shaders:
                self.cible.setText(u"Cible : sélectionne un asset texturé")
                self.detail.setText(u"%d objet(s) sans shader aiStandardSurface." % len(bare) if bare else u"")
                self._activer_reglages(False)
                return
            self.cible.setText(u"Cible : %s%s" % (spec.base(shaders[0]),
                                                  u" (+%d)" % (len(shaders) - 1) if len(shaders) > 1 else u""))
            self._couches = mg.lire(self._shader)
            prep = mg.shader_prepare(self._shader)
            n_obj = len(mg.utilisateurs(self._shader))
            self.detail.setText(u"%d couche(s) · %s · %d objet(s) utilisent ce shader" % (
                len(self._couches), u"préparé (rendu rapide)" if prep else u"calcul au rendu", n_obj))
            for c in reversed(self._couches):
                it = QtWidgets.QListWidgetItem(self._texte_couche(c))
                it.setData(QtCore.Qt.UserRole, c["uid"])
                self.couches.addItem(it)
                if c["uid"] == garde:
                    it.setSelected(True)
            if not self.couches.selectedItems():
                self._activer_reglages(False)

    return Grunge.launch()
