# -*- coding: utf-8 -*-
"""
Fil animé : deux bornes reliées par une courbe ; une impulsion lumineuse la parcourt quand une
action aboutit (script lancé, couche ajoutée, étape d'une recette).

Léger par construction (il partage le fil d'exécution de Maya, donc du viewport et de l'IPR) :
- il ne bouge QUE pendant play() (~0,8 s), puis le minuteur s'arrête : au repos, il ne coûte rien ;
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


def actif():
    try:
        from jerem_toolbox.core import settings
        return bool(settings.get("animations", True))
    except Exception:
        return True


def creer(parent=None, gauche=u"SCRIPT", droite=u"SCÈNE", hauteur=56):
    from jerem_toolbox.core.qt import QtCore, QtGui, QtWidgets
    from jerem_toolbox.ui import style

    class Fil(QtWidgets.QWidget):
        _halo = {}

        def __init__(self):
            super(Fil, self).__init__(parent)
            self.setFixedHeight(hauteur)
            self.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
            self.noms = (gauche, droite)
            self.couleur = QtGui.QColor(style.C["accent"])
            self.progres = None           # None = au repos
            self.debut = 0.0
            self.mesures = []
            self.timer = QtCore.QTimer(self)
            self.timer.setInterval(IMAGE_MS)
            self.timer.timeout.connect(self._image)

        # ---------------------------------------------------------------- public
        def play(self, ok=True):
            self.couleur = QtGui.QColor(style.C["accent" if ok else "danger"])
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

        def _dessin(self, pa):
            pa.setRenderHint(QtGui.QPainter.Antialiasing)
            w, h = self.width(), self.height() - 14     # 14 px en bas pour les noms
            p0, p1, p2, p3 = controles(w, h)
            chemin = QtGui.QPainterPath(QtCore.QPointF(*p0))
            chemin.cubicTo(QtCore.QPointF(*p1), QtCore.QPointF(*p2), QtCore.QPointF(*p3))
            repos = QtGui.QColor(style.C["line"])
            vivant = self.progres is not None
            pen = QtGui.QPen(self.couleur if vivant else repos, 1.6)
            pa.setPen(pen)
            pa.setBrush(QtCore.Qt.NoBrush)
            pa.drawPath(chemin)
            # bornes
            arrivee = vivant and self.progres >= 0.95
            for i, (pt, nom) in enumerate(((p0, self.noms[0]), (p3, self.noms[1]))):
                eclat = (i == 1 and arrivee)
                if eclat:
                    k = max(0.0, 1.0 - (self.progres - 0.95) / 0.3)
                    pa.setOpacity(k)
                    s = self._sprite(self.couleur, 22)
                    pa.drawPixmap(QtCore.QPointF(pt[0] - 22, pt[1] - 22), s)
                    pa.setOpacity(1.0)
                pa.setPen(QtGui.QPen(self.couleur if (vivant and (i == 0 or eclat)) else repos, 2))
                pa.setBrush(QtGui.QColor(style.C["bg"]))
                pa.drawEllipse(QtCore.QPointF(*pt), 7, 7)
                pa.setPen(QtGui.QColor(style.C["text_faint"]))
                f = pa.font()
                f.setPointSizeF(7.5)
                pa.setFont(f)
                fm = QtGui.QFontMetrics(f)
                tw = fm.horizontalAdvance(nom) if hasattr(fm, "horizontalAdvance") else fm.width(nom)
                x = max(0, min(w - tw, pt[0] - tw / 2.0))
                pa.drawText(QtCore.QPointF(x, h + 12), nom)
            if not vivant:
                return
            # étincelles puis traîne (halo collé, jamais de flou calculé)
            pa.setPen(QtCore.Qt.NoPen)
            for t, dy, k in etincelles(self.progres):
                x, y = bezier(p0, p1, p2, p3, t)
                c = QtGui.QColor(self.couleur)
                c.setAlphaF(0.8 * k)
                pa.setBrush(c)
                pa.drawEllipse(QtCore.QPointF(x, y + dy), 1.8, 1.8)
            for t, k in traine(self.progres):
                x, y = bezier(p0, p1, p2, p3, t)
                r = int(6 + 6 * k)
                pa.setOpacity(k)
                pa.drawPixmap(QtCore.QPointF(x - r, y - r), self._sprite(self.couleur, r))
            pa.setOpacity(1.0)

    return Fil()
