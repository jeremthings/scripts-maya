# -*- coding: utf-8 -*-
"""
Santé : « est-ce que ma scène est propre ? » en un coup d'oeil (v0.15).

- Une pastille dans l'en-tête de la toolbox (✔ / ● n / ✖ n), calculée sur les contrôles RAPIDES
  de Scene Doctor seulement, avec un plafond de temps : jamais de gel sur une grosse scène.
- Une fenêtre au design de Model Check : verdict, compteurs, une carte par problème
  (Voir / Corriger / → outil), puis les trois portes pour aller plus loin :
  Scene Doctor (toute la scène), Model Check (le modèle), Checklists (avant livraison).

Rien ne sort du poste : lecture de la scène ouverte, aucun réseau, aucun fichier écrit.
"""
from __future__ import print_function

import time

from jerem_toolbox.core.maya_utils import undo_chunk

TOOL = "Santé"

# Contrôles rapides (pas de parcours de faces ni d'UV) : ce qui casse une livraison ou une
# ouverture chez quelqu'un d'autre. L'ordre = du plus grave au moins grave, et du plus rapide
# au plus lent (si le budget est dépassé, ce sont les derniers qui sautent).
FAST = ("suspect_scripts", "unknown_plugins", "unknown_nodes", "turtle", "orphan_sgs",
        "empty_meshes", "pasted", "missing_textures")
AUTO_BUDGET = 1.0      # secondes, pour la pastille automatique (ouverture, sauvegarde)
SEV_RANK = {"error": 0, "warn": 1, "info": 2}


def _checks(ids):
    from jerem_toolbox.tools.scene import scene_doctor as sd
    return [c for c in (sd.get_check(i) for i in ids) if c is not None]


def scan(ids=FAST, budget=None, checks=None, clock=time.time, progress=None):
    """Lance les contrôles rapides sur TOUTE la scène.
    budget = secondes max (None = pas de limite) : au-delà, les contrôles restants sont « non
    vérifiés » au lieu de geler Maya. checks = objets Check (tests) ; sinon ceux de Scene Doctor.
    progress(i, n, libellé) : appelé avant chaque contrôle (barre de chargement), puis (n, n).
    Retourne {"found": [(check, noeuds)], "ok": [ids], "skipped": [ids], "failed": [ids],
    "counts": {"error": n, "warn": n, "info": n}, "seconds": s}."""
    if checks is None:
        checks = _checks(ids)
    scope = None
    try:
        from jerem_toolbox.tools.scene import scene_doctor as sd
        scope = sd._SCOPE.get("roots")
        sd._SCOPE["roots"] = None                  # la pastille parle de toute la scène
    except Exception:
        sd = None
    out = {"found": [], "ok": [], "skipped": [], "failed": [],
           "counts": {"error": 0, "warn": 0, "info": 0}, "seconds": 0.0}
    t0 = clock()
    try:
        for i, c in enumerate(checks):
            if progress:
                progress(i, len(checks), c.label)
            if budget is not None and clock() - t0 > budget:
                out["skipped"].append(c.id)
                continue
            try:
                nodes = list(c.find() or [])
            except Exception as e:                 # un contrôle qui casse ne casse pas la pastille
                print("[%s] %s : %s" % (TOOL, c.id, e))
                out["failed"].append(c.id)
                continue
            if nodes:
                out["found"].append((c, nodes))
                out["counts"][c.severity] = out["counts"].get(c.severity, 0) + 1
            else:
                out["ok"].append(c.id)
    finally:
        if sd is not None:
            sd._SCOPE["roots"] = scope
        if progress:
            progress(len(checks), len(checks), u"")
    out["found"].sort(key=lambda cn: SEV_RANK.get(cn[0].severity, 3))
    out["seconds"] = clock() - t0
    return out


def pill(result):
    """(texte, gravité, infobulle) de la pastille d'en-tête. Pur : testable hors Maya.
    gravité : "error" | "warn" | "ok" | "none" (rien encore vérifié)."""
    if not result:
        return u"Santé", "none", u"Santé de la scène : clic pour vérifier."
    k = result["counts"]
    lines = [u"%s : %d" % (c.label, len(n)) for c, n in result["found"]]
    if result["skipped"]:
        lines.append(u"Non vérifiés (scène lourde, clic pour tout voir) : %d" % len(result["skipped"]))
    tip = u"\n".join(lines) or u"Contrôles rapides : rien à signaler."
    tip += u"\n\nClic : la fenêtre Santé (Voir / Corriger, puis Scene Doctor, Model Check, Checklists)."
    if k.get("error"):
        return u"Santé  ✖ %d" % (k["error"] + k.get("warn", 0)), "error", tip
    if k.get("warn"):
        return u"Santé  ● %d" % k["warn"], "warn", tip
    return u"Santé  ✔", "ok", tip


def safe_fixable(result):
    """Contrôles trouvés que Scene Doctor sait réparer sans risque (« auto »)."""
    return [(c, n) for c, n in (result or {}).get("found", []) if c.fix and c.auto]


def fix_safe(result):
    """Répare tout le sûr en UN Ctrl+Z. Retourne {id: nombre}."""
    done = {}
    with undo_chunk("healthFixSafe"):
        for c, nodes in safe_fixable(result):
            try:
                done[c.id] = c.fix(nodes)
            except Exception as e:
                print("[%s] %s : %s" % (TOOL, c.id, e))
    return done


def select_nodes(nodes):
    """Sélectionne ce qui est sélectionnable (les plugins / namespaces ne le sont pas)."""
    import maya.cmds as cmds
    real = cmds.ls([n for n in nodes if isinstance(n, str)], long=True) or []
    if real:
        cmds.select(real, replace=True, noExpand=True)
    return len(real)


# --------------------------------------------------------------------------- pastille partagée
_LAST = {"result": None}


def last():
    return _LAST["result"]


def remember(result):
    _LAST["result"] = result
    try:
        from jerem_toolbox.ui import main_window
        main_window.health_changed(result)
    except Exception:
        pass
    return result


# --------------------------------------------------------------------------- UI
def show():
    from jerem_toolbox import launcher, registry
    from jerem_toolbox.core.qt import QtWidgets
    from jerem_toolbox.ui import style
    from jerem_toolbox.ui.widgets import (ToolDialog, big_button, button, clear_layout, issue_card, label, row,
                                          set_verdict, sev_color, stat_box, verdict_label)

    class Health(ToolDialog):
        TOOL_ID = "health"
        DEFAULT_SIZE = (540, 700)

        def build(self, layout):
            self.result = last()
            layout.addWidget(big_button(u"VÉRIFIER LA SCÈNE", self._run,
                                        tip=u"Contrôles rapides sur toute la scène (quelques secondes au plus)."))
            self.verdict = verdict_label()
            layout.addWidget(self.verdict)
            self.s_err, self.s_warn, self.s_ok = stat_box(u"ERREURS"), stat_box(u"À VÉRIFIER"), stat_box(u"OK")
            layout.addLayout(row(self.s_err, self.s_warn, self.s_ok))
            self.safe_btn = button(u"", self._fix_safe, kind="primary",
                                   tip=u"Répare ce que Scene Doctor sait réparer sans risque, en un Ctrl+Z.")
            layout.addLayout(row(self.safe_btn, None))
            scroll = QtWidgets.QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
            host = QtWidgets.QWidget()
            host.setObjectName("jtbPage")
            self.cards = QtWidgets.QVBoxLayout(host)
            self.cards.setContentsMargins(0, 0, 4, 0)
            self.cards.setSpacing(8)
            scroll.setWidget(host)
            layout.addWidget(scroll, 1)
            layout.addWidget(label(u"ALLER PLUS LOIN", "faint", False))
            doors = QtWidgets.QHBoxLayout()
            doors.setSpacing(6)
            for tid, text, tip in (
                    ("scene_doctor", u"Toute la scène", u"Scene Doctor : les %d contrôles de scène, aperçus, "
                                                       u"réparations." % self._n_doctor()),
                    ("model_check", u"Le modèle", u"Model Check : topologie, UV, noms, transforms du modèle "
                                                 u"sélectionné."),
                    ("checklist", u"Avant livraison", u"Checklists : ce qu'il faut cocher avant de livrer.")):
                t = registry.get_tool(tid)
                b = button(text, lambda i=tid: launcher.run_tool(i), kind="flat", icon=t.icon if t else None,
                           tip=tip)
                b.setMinimumHeight(34)
                doors.addWidget(b)
            layout.addLayout(doors)
            self._render()
            if self.result is None:
                self._run()

        @staticmethod
        def _n_doctor():
            from jerem_toolbox.tools.scene import scene_doctor as sd
            return len(sd.CHECKS)

        def _run(self):
            self.result = remember(scan(progress=self.loading))
            self._render()
            self.status(u"Vérifié en %.1f s : %d contrôle(s) rapide(s)." % (
                self.result["seconds"], len(FAST)), "ok")

        def _render(self):
            clear_layout(self.cards)
            r = self.result
            if r is None:
                set_verdict(self.verdict, u"Pas encore vérifié.", style.C["text_dim"])
                for b in (self.s_err, self.s_warn, self.s_ok):
                    b.set_value(u"-")
                self.safe_btn.hide()
                return
            k = r["counts"]
            self.s_err.set_value(k.get("error", 0))
            self.s_warn.set_value(k.get("warn", 0) + k.get("info", 0))
            self.s_ok.set_value(len(r["ok"]))
            if k.get("error"):
                set_verdict(self.verdict, u"✖  %d erreur(s) à corriger" % k["error"], sev_color("error"))
            elif r["found"]:
                set_verdict(self.verdict, u"●  %d point(s) à vérifier  ·  aucune erreur" % len(r["found"]),
                            sev_color("warn"))
            else:
                set_verdict(self.verdict, u"✔  Scène propre (contrôles rapides)", sev_color("ok"))
            for c, nodes in r["found"]:
                self.cards.addWidget(self._card(c, nodes))
            if r["skipped"]:
                self.cards.addWidget(label(u"Non vérifiés (budget de temps dépassé) : %s. "
                                           u"[VÉRIFIER LA SCÈNE] les fait tous." % u", ".join(r["skipped"]),
                                           "faint"))
            if r["ok"] and not r["found"]:
                self.cards.addWidget(label(u"✔ %d contrôle(s) OK. Pour aller au fond des choses : "
                                           u"Scene Doctor ou Model Check ci-dessous." % len(r["ok"]), "faint"))
            self.cards.addStretch(1)
            safe = safe_fixable(r)
            self.safe_btn.setText(u"Corriger le sûr (%d)" % len(safe))
            self.safe_btn.setVisible(bool(safe))

        def _card(self, c, nodes):
            from jerem_toolbox.tools.scene import scene_doctor as sd
            btns = [button(u"Voir", lambda n=nodes, c=c: self._see(c, n), kind="flat",
                           tip=u"Sélectionne les noeuds en cause (quand ils sont sélectionnables).")]
            if c.fix and c.auto:
                btns.append(button(u"Corriger", lambda c=c, n=nodes: self._fix(c, n), kind="flat",
                                   tip=u"Réparation sûre de Scene Doctor (un seul Ctrl+Z)."))
            else:
                link = sd.TOOL_LINKS.get(c.id) or "scene_doctor"
                t = registry.get_tool(link)
                btns.append(button(u"→ " + (t.name if t else link), lambda l=link: launcher.run_tool(l),
                                   kind="flat", tip=u"Ouvre l'outil qui règle ça."))
            return issue_card(c.label, len(nodes), c.severity, c.group, c.help, btns)

        def _see(self, c, nodes):
            n = select_nodes(nodes)
            self.status(u"%s : %d sélectionné(s)%s." % (c.label, n, u"" if n else u" (rien de sélectionnable)"),
                        "warn" if n else "info")

        def _fix(self, c, nodes):
            with undo_chunk("healthFix_" + c.id):
                done = c.fix(nodes)
            self._run()
            self.status(u"%s : %s réparé(s) (Ctrl+Z pour annuler)." % (c.label, done), "ok")

        def _fix_safe(self):
            done = fix_safe(self.result)
            self._run()
            self.status(u"Corrigé (un seul Ctrl+Z) : " + u", ".join(u"%s %s" % (k, v) for k, v in done.items()),
                        "ok")

    return Health.launch()
