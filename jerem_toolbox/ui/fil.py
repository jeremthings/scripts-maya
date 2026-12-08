# -*- coding: utf-8 -*-
"""
Fil animé : deux bornes reliées par une courbe ; une impulsion lumineuse la parcourt quand une
action aboutit (script lancé, couche ajoutée, étape d'une recette).

Léger par construction (il partage le fil d'exécution de Maya, donc du viewport et de l'IPR) :
- il ne bouge QUE pendant play() / fin() (~0,8 s), puis le minuteur s'arrête : au repos, il ne coûte rien ;
- Enchaînements : une borne par étape, allumée par etape() pendant le lancement (un simple dessin, pas de
  minuteur : Maya est occupé), puis fin() fait courir l'impulsion jusqu'à la dernière étape faite ;
- le halo est une petite image floue dessinée UNE fois, puis collée (jamais d'effet de flou Qt) ;
- minuteur arrêté dès que la fenêtre est cachée ; Paramètres > Interface > Animations pour couper ;
- une erreur de dessin coupe l'animation, le fil reste dessiné fixe : jamais d'exception.
Chaque animation imprime son coût dans le Script Editor (ms par image) : pour mesurer dans Maya.
"""
from __future__ import print_function

import math
import time

DUREE = 0.8            # secondes
IMAGE_MS = 33          # ~30 images / s
TRAINE = 7             # points de la traîne


def bezier(p0, p1, p2, p3, t):
    u = 1.0 - t
    a, b, c, d = u * u * u, 3 * u * u * t, 3 * u * t * t, t * t * t
    return (a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0],
            a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1])


def controles(w, h, marge=34):
    """Les 4 points de la courbe en S, dans un widget w x h (bornes à gauche et à droite)."""
    y = h * 0.5
    a, d = (marge, y), (w - marge, y)
    dx = (d[0] - a[0]) * 0.45
    return a, (a[0] + dx, y + h * 0.6), (d[0] - dx, y - h * 0.6), d


def adoucir(t):
    """Départ et arrivée en douceur (l'œil suit mieux)."""
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def traine(progres, n=TRAINE, ecart=0.045):
    """[(t sur la courbe, intensité 0-1)] : la tête puis la traîne qui s'efface. Pur, testé."""
    tete = adoucir(progres) * 1.08          # dépasse un peu : la tête « entre » dans la borne
    out = []
    for i in range(n):
        t = tete - i * ecart
        if 0.0 <= t <= 1.0:
            out.append((t, 1.0 - i / float(n)))
    return out


def etincelles(progres, graine=7, n=10):
    """Petites étincelles qui se détachent derrière la tête : [(t, décalage px, intensité)]. Pur."""
    out = []
    tete = adoucir(progres)
    for i in range(n):
        h = math.sin((i + 1) * 12.9898 + graine * 78.233) * 43758.5453
        h -= math.floor(h)
        t = tete - 0.04 - h * 0.25
        if 0.0 <= t <= 1.0:
            age = (tete - t) / 0.3
            out.append((t, (h - 0.5) * 22 * age, max(0.0, 1.0 - age)))
    return out


def segments(n, w, h, marge=34):
    """Courbes entre n bornes : [(p0, p1, p2, p3)]. 2 bornes = un S ; plus = une vague. Pur, testé."""
    if n <= 2:
        return [controles(w, h, marge)]
    pas = (w - 2.0 * marge) / (n - 1)
    pts = [(marge + k * pas, h * 0.5 + h * 0.22 * (1 if k % 2 else -1)) for k in range(n)]
    return [(a, (a[0] + pas * 0.5, a[1]), (b[0] - pas * 0.5, b[1]), b) for a, b in zip(pts, pts[1:])]


def point(segs, t):
    """Point à t (0-1) sur toute la suite de courbes."""
    t = max(0.0, min(1.0, t))
    k = min(len(segs) - 1, int(t * len(segs)))
    return bezier(*(segs[k] + (t * len(segs) - k,)))


def actif():
    try:
        from jerem_toolbox.core import settings
        return bool(settings.get("animations", True))
    except Exception:
        return True


COULEURS = {"ok": "accent", "warn": "edit", "error": "danger", "stop": "danger", "skip": "line"}


def creer(parent=None, gauche=u"SCRIPT", droite=u"SCÈNE", hauteur=56, noms=None):
    """Fil animé. noms = liste de bornes (Enchaînements : une par étape) ; sinon gauche -> droite.
    2 bornes : play(ok). N bornes : depart(noms), etape(i, statut) pendant le lancement, fin(ok)."""
    from jerem_toolbox.core.qt import QtCore, QtGui, QtWidgets
    from jerem_toolbox.ui import style

    class Fil(QtWidgets.QWidget):
        _halo = {}

        def __init__(self):
            super(Fil, self).__init__(parent)
            self.setFixedHeight(hauteur)
            self.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
            self.noms = list(noms) if noms else [gauche, droite]
            self.etats = [None] * len(self.noms)     # statut de chaque borne (None = pas encore)
            self.couleur = QtGui.QColor(style.C["accent"])
            self.progres = None           # None = au repos
            self.jusqu = 1.0              # l'impulsion s'arrête là (étapes faites)
            self.debut = 0.0
            self.mesures = []
            self.timer = QtCore.QTimer(self)
            self.timer.setInterval(IMAGE_MS)
            self.timer.timeout.connect(self._image)

        # ---------------------------------------------------------------- public
        def depart(self, noms_):
            """Nouveau lancement : une borne par étape, toutes éteintes."""
            self.timer.stop()
            self.progres = None
            self.noms = list(noms_) or [u""]
            if len(self.noms) < 2:
                self.noms = [u""] + self.noms
            self.etats = [None] * len(self.noms)
            self.setToolTip(u"\n".join(u"%d. %s" % (k + 1, n) for k, n in enumerate(self.noms)))
            self.update()

        def etape(self, i, statut):
            """Allume la borne i (pendant le lancement : pas de minuteur, juste un dessin)."""
            if 0 <= i < len(self.etats):
                self.etats[i] = statut
                self.repaint() if self.isVisible() else None

        def fin(self, ok=True):
            faites = [k for k, e in enumerate(self.etats) if e is not None]
            n = len(self.noms)
            self.jusqu = (max(faites) / float(n - 1)) if faites and n > 1 else 0.0
            self.play(ok, marquer=False)

        def play(self, ok=True, marquer=True):
            self.couleur = QtGui.QColor(style.C["accent" if ok else "danger"])
            if marquer:
                self.etats = ["ok"] + [None] * (len(self.noms) - 2) + ["ok" if ok else "error"]
                self.jusqu = 1.0
            if not actif() or not self.isVisible():
                self.update()
                return
            self.debut = time.time()
            self.progres = 0.0
            self.mesures = []
            self.timer.start()

        def stop(self):
            self.timer.stop()
            if self.progres is not None and self.mesures:
                ms = sorted(self.mesures)
                print(u"[Fil animé] %d images, %.2f ms / image (max %.2f ms)"
                      % (len(ms), sum(ms) / len(ms), ms[-1]))
            self.progres = None
            self.update()

        # ---------------------------------------------------------------- interne
        def _image(self):
            p = (time.time() - self.debut) / DUREE
            if p >= 1.25:                 # petit temps pour l'éclat de la borne d'arrivée
                self.stop()
                return
            self.progres = p
            self.update()

        def hideEvent(self, e):
            self.stop()
            super(Fil, self).hideEvent(e)

        def _sprite(self, c, r):
            cle = (c.name(), r)
            if cle not in self._halo:
                px = QtGui.QPixmap(r * 2, r * 2)
                px.fill(QtCore.Qt.transparent)
                g = QtGui.QRadialGradient(r, r, r)
                c0, c1 = QtGui.QColor(c), QtGui.QColor(c)
                c0.setAlpha(230)
                c1.setAlpha(0)
                g.setColorAt(0.0, QtGui.QColor(255, 255, 255, 240))
                g.setColorAt(0.18, c0)
                g.setColorAt(1.0, c1)
                pa = QtGui.QPainter(px)
                pa.setPen(QtCore.Qt.NoPen)
                pa.setBrush(QtGui.QBrush(g))
                pa.drawEllipse(0, 0, r * 2, r * 2)
                pa.end()
                self._halo[cle] = px
            return self._halo[cle]

        def paintEvent(self, _e):
            t0 = time.time()
            pa = QtGui.QPainter(self)
            try:
                self._dessin(pa)
            except Exception as e:  # noqa : jamais d'exception dans un paintEvent
                self.timer.stop()
                self.progres = None
                print(u"[Fil animé] dessin coupé : %s" % e)
            finally:
                pa.end()
            if self.progres is not None:
                self.mesures.append((time.time() - t0) * 1000.0)

        def _col(self, statut):
            return QtGui.QColor(style.C[COULEURS.get(statut, "line")])

        def _dessin(self, pa):
            pa.setRenderHint(QtGui.QPainter.Antialiasing)
            n = len(self.noms)
            w, h = self.width(), self.height() - 14     # 14 px en bas pour les noms
            segs = segments(n, w, h)
            repos = QtGui.QColor(style.C["line"])
            vivant = self.progres is not None
            # courbes : allumées jusqu'à la dernière borne faite
            for k, sg in enumerate(segs):
                chemin = QtGui.QPainterPath(QtCore.QPointF(*sg[0]))
                chemin.cubicTo(QtCore.QPointF(*sg[1]), QtCore.QPointF(*sg[2]), QtCore.QPointF(*sg[3]))
                fait = self.etats[k + 1] is not None if k + 1 < len(self.etats) else False
                pa.setPen(QtGui.QPen(self._col(self.etats[k + 1]) if fait else repos, 1.6))
                pa.setBrush(QtCore.Qt.NoBrush)
                pa.drawPath(chemin)
            bornes = [sg[0] for sg in segs] + [segs[-1][3]]
            r = 7 if n <= 2 or (w - 68) / float(n - 1) >= 22 else 4
            f = pa.font()
            f.setPointSizeF(7.5)
            pa.setFont(f)
            fm = QtGui.QFontMetrics(f)
            fin_t = self.jusqu
            for i, pt in enumerate(bornes):
                etat = self.etats[i] if i < len(self.etats) else None
                arrivee = vivant and n > 0 and abs(i / float(n - 1) - fin_t) < 1e-6 and self.progres >= 0.95
                if arrivee:
                    k = max(0.0, 1.0 - (self.progres - 0.95) / 0.3)
                    pa.setOpacity(k)
                    pa.drawPixmap(QtCore.QPointF(pt[0] - 22, pt[1] - 22), self._sprite(self.couleur, 22))
                    pa.setOpacity(1.0)
                pa.setPen(QtGui.QPen(self._col(etat) if etat else repos, 2))
                pa.setBrush(QtGui.QColor(style.C["bg"]))
                pa.drawEllipse(QtCore.QPointF(*pt), r, r)
                nom = self.noms[i] if n <= 2 else (u"%d" % (i + 1) if n <= 14 else u"")
                if nom:
                    pa.setPen(QtGui.QColor(style.C["text_faint"]))
                    tw = fm.horizontalAdvance(nom) if hasattr(fm, "horizontalAdvance") else fm.width(nom)
                    x = max(0, min(w - tw, pt[0] - tw / 2.0))
                    pa.drawText(QtCore.QPointF(x, h + 12), nom)
            if not vivant:
                return
            # étincelles puis traîne (halo collé, jamais de flou calculé), jusqu'à la dernière borne faite
            pa.setPen(QtCore.Qt.NoPen)
            for t, dy, k in etincelles(self.progres):
                x, y = point(segs, t * fin_t)
                c = QtGui.QColor(self.couleur)
                c.setAlphaF(0.8 * k)
                pa.setBrush(c)
                pa.drawEllipse(QtCore.QPointF(x, y + dy), 1.8, 1.8)
            for t, k in traine(self.progres):
                x, y = point(segs, min(t, 1.0) * fin_t)
                rr = int(6 + 6 * k)
                pa.setOpacity(k)
                pa.drawPixmap(QtCore.QPointF(x - rr, y - rr), self._sprite(self.couleur, rr))
            pa.setOpacity(1.0)

    return Fil()
