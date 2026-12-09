# -*- coding: utf-8 -*-
"""
Exemples (v0.21) : des scènes de démonstration à charger depuis la toolbox, chacune avec SA démarche.

Le but n'est pas de travailler dans ces scènes, mais de voir une façon de faire : ouvrir l'exemple,
suivre les étapes, puis refaire la même chose sur sa propre scène. Rien n'est imposé à ta scène :
« Ouvrir la scène » propose toujours d'enregistrer la scène en cours avant.

Chaque exemple : un fichier .ma du dossier exemple/ (à côté de jerem_toolbox/), ou un « constructeur »
qui fabrique la scène dans Maya (toujours disponible, même si le dossier exemple/ n'a pas été copié).
"""
from __future__ import print_function

import os

TOOL = "Exemples"

# (id, titre, niveau, outils montrés, à quoi ça sert, démarche, fichier relatif à exemple/, constructeur)
EXAMPLES = [
    {"id": "render_passes_mine", "title": u"Render Passes sur TA scène", "level": u"Simple",
     "tools": ["render_passes"], "file": None, "builder": None,
     "why": u"La démarche à suivre sur ta propre scène : tes groupes, tes noms, tes passes.",
     "steps": [u"Ouvre ta scène, puis Render Passes.",
               u"« Remplir avec la scène » : une ligne par groupe du haut, une par lumière.",
               u"Sélectionne ton sujet (ex : le perso) dans Maya, tape « CHARS », départ « Sélection "
               u"visible, reste en matte », « + Créer ma pass ».",
               u"Laisse le nom vide : il est deviné depuis la sélection (CHAR_grp -> CHAR).",
               u"Clique les cases pour affiner, règle atmosphère / AOV sous les pastilles.",
               u"Lis les alertes, APPLIQUER, puis « Rendre la pass »."]},
    {"id": "render_passes_demo", "title": u"Render Passes : 9 cas Arnold", "level": u"Complexe",
     "tools": ["render_passes"], "file": "render_passes/scene_render_passes.ma", "builder": "render_passes",
     "why": u"Voir chaque type de pass rendu : beauty, matte, ombres au sol, brouillard seul, utilitaires, "
            u"lumière solo, StandIn en matte, FX.",
     "steps": [u"Ouvre la scène, puis Render Passes : 9 passes déjà prêtes (c'est une démo, pas un modèle "
               u"imposé).",
               u"APPLIQUER, puis « Rendre la pass » sur chacune.",
               u"Compare avec exemple/render_passes/LISEZMOI.md (rendu attendu, ce qu'Arnold reçoit).",
               u"Change une case ou l'atmosphère d'une pass, réapplique, rends : vois la différence."]},
    {"id": "brick_wall_demo", "title": u"Brick Wall : coins, faces, mur freezé", "level": u"Standard",
     "tools": ["brick_wall"], "file": None, "builder": "brick_wall",
     "why": u"Les 4 situations qui posent problème d'habitude : maison (faces), murs en L, mur tourné "
            u"puis freezé, groupe de murets.",
     "steps": [u"MAISON_geo : sélectionne ses 4 faces de côté, Brick Wall, CONSTRUIRE : 4 coins harpés.",
               u"MUR_A + MUR_B (en L) : sélectionne les deux objets, construire : 1 coin harpé.",
               u"MUR_tourne (tourné puis freezé) : construire, les briques suivent le mur.",
               u"MURETS_grp : sélectionne le groupe, construire : un mur par muret.",
               u"Usure, Abîmées, 🎲 Nouveau tirage ; ⋯ > Harpage des coins pour comparer."]},
    {"id": "breakup_edges_demo", "title": u"Breakup Edges : bâtiment + cube", "level": u"Simple",
     "tools": ["breakup_edges"], "file": None, "builder": "breakup_edges",
     "why": u"Le breakup de ton breakup_edges.ma, prêt à rendre : un bâtiment qui partage UN shader (comme ta "
            u"scène), et un cube parti de lambert1 (shader créé par l'outil).",
     "steps": [u"Regarde par exemple_cam, lance l'IPR Arnold : arêtes usées sur le bâtiment et le cube.",
               u"Sélectionne le bâtiment, ouvre Breakup Edges : les curseurs règlent son breakup en direct.",
               u"Essaie Léger puis Abîmé ; coche « bruit large ».",
               u"Hypershade : batiment_SH -> batiment_SH_brk_bump : le même réseau que ton fichier.",
               u"Retirer sur le cube, puis AJOUTER à nouveau.",
               u"Refais-le sur ton asset : sélection, Moyen, AJOUTER."]},
    {"id": "wetness_demo", "title": u"Wetness : un sol et un cube sous la pluie", "level": u"Simple",
     "tools": ["wetness"], "file": None, "builder": "wetness",
     "why": u"Le résultat à obtenir, prêt à rendre : flaques au sol, taches et coulures sur le cube, "
            u"éclairage pensé pour que l'eau se voie (ciel pour les reflets, soleil rasant à contre-jour).",
     "steps": [u"Regarde par exemple_cam (déjà active), lance l'IPR Arnold.",
               u"Ouvre Wetness : la scène est mouillée avec le preset Averse. Essaie Bruine puis Après la pluie.",
               u"Bouge Intensité, Assombrir, Roughness de l'eau : l'IPR suit en direct.",
               u"« Voir le masque au rendu » : en blanc, là où va l'eau. Puis « Retour aux shaders ».",
               u"Sélectionne le cube, « Sécher la sélection » : il redevient exactement comme avant. Re-mouille-le.",
               u"Sur ton asset : sélection, preset, MOUILLER LA SÉLECTION ; garde un ciel (sinon l'eau n'a rien à refléter)."]},
    {"id": "grunge_banc_couches", "title": u"Grunge : banc d'essai, une station par couche", "level": u"Simple",
     "tools": ["grunge"], "file": None, "builder": "grunge_banc", "mode": "couches",
     "why": u"9 stations sol + cube (usure, rouille, saleté, crasse, poussière, mousse, coulures, terre, taches), "
            u"chacune avec sa caméra : régler chaque couche sur un cas simple, contact au sol compris.",
     "steps": [u"Lance l'IPR Arnold sur banc_vue_ensemble, puis regarde par cam_03_salete, cam_04_crasse...",
               u"Sélectionne un cube (ou sa dalle), ouvre Grunge : sa couche s'affiche, règle-la en direct.",
               u"Couleur…, Variations (grand · moyen · petit), Voir le masque.",
               u"Retirer puis Ctrl+Z : la couche part puis revient."]},
    {"id": "grunge_banc_smart", "title": u"Grunge : banc d'essai, matériaux intelligents", "level": u"Simple",
     "tools": ["grunge"], "file": None, "builder": "grunge_banc", "mode": "smart",
     "why": u"Une station sol + cube par matériau intelligent (Sali, Métal rouillé, Béton sale...) : comparer, "
            u"puis doser.",
     "steps": [u"IPR sur banc_vue_ensemble, puis la caméra de la station qui t'intéresse.",
               u"Sélectionne le cube, Grunge : toutes les couches du matériau, règle-les une à une.",
               u"Monte / descends une couche (▲ ▼) : la couche du dessus couvre les autres."]},
    {"id": "grunge_banc_mur", "title": u"Grunge : murs de briques enduits (mélange par hauteur)", "level": u"Simple",
     "tools": ["grunge"], "file": None, "builder": "grunge_banc", "mode": "mur",
     "why": u"3 murs de briques (textures générées par la toolbox) avec un enduit léger / moyen / fort posé "
            u"PAR-DESSUS : il remplit d'abord les joints et les briques en retrait (carte de hauteur), bord net, "
            u"un peu de crasse.",
     "steps": [u"IPR sur banc_vue_ensemble, puis cam_02_mur_enduit_moyen.",
               u"Sélectionne un mur, Grunge : Enduit, bouge Quantité / Douceur / Variations en direct.",
               u"Cartes ▾ : la texture de l'enduit et la carte de hauteur des briques sont déjà branchées.",
               u"Monte / descends l'enduit (▲ ▼), Retirer puis Ctrl+Z."]},
    {"id": "grunge_banc_shaders", "title": u"Grunge : enduit sur tous les types de shader", "level": u"Moyen",
     "tools": ["grunge"], "file": None, "builder": "grunge_banc", "mode": "shaders",
     "why": u"Le même mur de briques (UV) en 5 versions : albédo seul, + bump, + normal map, + displacement, normal "
            u"map + displacement. Enduit + crasse par-dessus : la couleur, la normale et le displacement de "
            u"l'enduit lisent LE MÊME masque, sur les mêmes UV que les briques. Tout doit coïncider.",
     "steps": [u"IPR sur cam_03_shader_normal : sous l'enduit, la normal map des briques disparaît (enduit lisse), "
               u"au bord de l'enduit un petit bourrelet.",
               u"cam_04_shader_displacement : l'enduit REMPLIT les joints en vrai relief (displacement), pile là "
               u"où il est peint.",
               u"Sélectionne un mur, Grunge : bouge Quantité de l'enduit, couleur, relief et displacement suivent "
               u"ensemble.",
               u"Monte / descends l'enduit (▲ ▼) : la normale suit l'ordre. Retirer tout : le shader revient "
               u"exactement (normale et displacement compris)."]},
    {"id": "grunge_banc_intemperies", "title": u"Grunge : asset poussiéreux et patiné (weathering)",
     "level": u"Simple", "tools": ["grunge"], "file": None, "builder": "grunge_banc", "mode": "intemperies",
     "why": u"Un petit asset resté dehors (socle, colonne, boule, caisse penchée) : le matériau Intempéries "
            u"en léger / moyen / abîmé, puis la poussière seule avec 3 pentes. La poussière lit la NORMALE : "
            u"elle tombe sur ce qui regarde le ciel.",
     "steps": [u"IPR sur banc_vue_ensemble, puis cam_02_intemperies_moyen.",
               u"Sélectionne l'asset, Grunge : Poussière, bouge « Pente (dépôts) » : 0 = seulement le dessus, 1 = "
               u"elle descend sur les côtés.",
               u"Quantité, Taille des taches, Variations (grand · moyen · petit), Couleur… sur chaque couche.",
               u"Sur ton asset : vignette « Intempéries (weathering) », Léger / Moyen / Abîmé, AJOUTER."]},
    {"id": "grunge_banc_vierge", "title": u"Grunge : banc d'essai vierge (sol + cube)", "level": u"Simple",
     "tools": ["grunge"], "file": None, "builder": "grunge_banc", "mode": "vierge",
     "why": u"6 stations sol + cube texturées SANS grunge : pose tes propres couches et compare.",
     "steps": [u"Sélectionne un cube (et sa dalle), Grunge : une vignette, Léger / Moyen / Abîmé, AJOUTER.",
               u"Une recette différente par station, puis compare-les dans l'IPR."]},
    {"id": "fog_card_demo", "title": u"Fog Card : nappes de brume dans un sous-bois", "level": u"Simple",
     "tools": ["fog_card"], "file": None, "builder": "fog_card",
     "why": u"Des nappes au sol, contre des rochers et au pied des troncs, éclairées par le ciel et un soleil bas, "
            u"animées ; une caméra qui avance (240 images). Tes formes EasyFog si le dossier est réglé, sinon la "
            u"forme de secours.",
     "steps": [u"Regarde par camDemo, lance l'IPR Arnold : les nappes ondulent sur place.",
               u"Sélectionne une nappe, ouvre Fog Card : Densité, Relief, Vitesse, Bruit en direct.",
               u"Décoche Animation : la nappe se fige. Recoche.",
               u"Clique une autre forme : la nappe sélectionnée la prend.",
               u"Sur ta scène : une forme, CRÉER UNE CARTE, place-la (le bas dans le sol), c'est fini."]},
    {"id": "fog_volume_demo", "title": u"Fog 3D : une forêt dans la brume", "level": u"Simple",
     "tools": ["fog_volume"], "file": None, "builder": "fog_volume",
     "why": u"Ton fog procédural posé sur une forêt de sapins, soleil bas à contre-jour entre les troncs, "
            u"réglé pour la qualité (1920x1080) : de quoi juger le rendu.",
     "steps": [u"Regarde par fog_cam, lance l'IPR Arnold : la brume, les rayons entre les arbres.",
               u"Fog 3D (le fog est sélectionné) : Densité, Taille du bruit, Couverture en direct.",
               u"Joue la timeline (1001-1193) : la brume glisse. Décoche Animation : figée.",
               u"Sur ta scène : sélectionne le décor, AJOUTER LE FOG."]},
    {"id": "crash_test", "title": u"Scène reçue sale : Santé et Scene Doctor", "level": u"Standard",
     "tools": ["health", "scene_doctor", "model_check"], "file": None, "builder": "crash_test",
     "why": u"Une scène pleine de problèmes volontaires : apprendre à la remettre propre en quelques clics.",
     "steps": [u"Regarde la pastille Santé en haut de la toolbox : clique-la.",
               u"Scene Doctor : lis chaque carte, « Tout réparer (sûr) », puis les réparations manuelles.",
               u"Model Check sur un asset avant de le livrer.",
               u"Suis docs/TESTS.md pour le reste."]},
]


def get(eid):
    return next((e for e in EXAMPLES if e["id"] == eid), None)


def examples_dir():
    """Dossier exemple/ à côté du paquet jerem_toolbox (là où le zip a été copié)."""
    import jerem_toolbox
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(jerem_toolbox.__file__))), "exemple")


def example_file(ex):
    if not ex.get("file"):
        return None
    path = os.path.join(examples_dir(), *ex["file"].split("/"))
    return path if os.path.isfile(path) else None


# =========================================================================== Maya
def _cmds():
    import maya.cmds as cmds
    return cmds


def build_brick_wall_demo():
    """Maison (cube), murs en L, mur tourné puis freezé, groupe de murets. Scène neuve déjà ouverte."""
    cmds = _cmds()
    house = cmds.polyCube(name="MAISON_geo", width=400, height=250, depth=300)[0]
    cmds.xform(house, translation=(0, 125, 0))
    a = cmds.polyCube(name="MUR_A", width=400, height=200, depth=30)[0]
    cmds.xform(a, translation=(700, 100, -135))
    b = cmds.polyCube(name="MUR_B", width=30, height=200, depth=300)[0]
    cmds.xform(b, translation=(885, 100, 0))
    t = cmds.polyCube(name="MUR_tourne", width=350, height=180, depth=25)[0]
    cmds.xform(t, translation=(0, 90, 600), rotation=(0, 30, 0))
    cmds.makeIdentity(t, apply=True, translate=True, rotate=True, scale=True)
    murets = []
    for i in range(3):
        m = cmds.polyCube(name="muret_%d" % (i + 1), width=150, height=80, depth=25)[0]
        cmds.xform(m, translation=(600 + i * 190, 40, 600))
        murets.append(m)
    cmds.group(murets, name="MURETS_grp")
    cmds.select(clear=True)
    return [house, a, b, t, "MURETS_grp"]


def open_example(eid, asked=False):
    """Ouvre l'exemple (fichier .ma, sinon constructeur). asked=True : l'interface a déjà demandé quoi faire de
    la scène en cours ; sinon on refuse de jeter une scène modifiée. Retour : (ok, message)."""
    cmds = _cmds()
    ex = get(eid)
    if ex is None:
        return False, u"Exemple inconnu : %s" % eid
    try:
        dirty = cmds.file(query=True, modified=True)
    except Exception:
        dirty = False
    if dirty and not asked:
        return False, u"Ta scène a des changements non enregistrés : enregistre-la avant d'ouvrir un exemple."
    path = example_file(ex)
    if path:
        cmds.file(path, open=True, force=True)  # audit-ok: open_example vérifie modified
        return True, u"Scène ouverte : %s" % path
    if ex["builder"] == "render_passes":
        from jerem_toolbox.tools.lighting import render_passes as rp
        cmds.file(new=True, force=True)  # audit-ok: open_example vérifie modified
        folder = os.path.join(cmds.internalVar(userAppDir=True), "jerem_toolbox", "exemple_render_passes")
        rp.build_example_scene(folder)
        return True, u"Scène construite dans Maya (dossier exemple/ introuvable). StandIn : %s" % folder
    if ex["builder"] == "brick_wall":
        cmds.file(new=True, force=True)  # audit-ok: open_example vérifie modified
        build_brick_wall_demo()
        return True, u"Scène construite : MAISON_geo, MUR_A / MUR_B, MUR_tourne, MURETS_grp."
    if ex["builder"] == "breakup_edges":
        from jerem_toolbox.tools.shading import breakup_edges
        cmds.file(new=True, force=True)  # audit-ok: open_example vérifie modified
        breakup_edges.build_example()
        return True, u"Scène construite : batiment_grp (batiment_SH), cube_geo (cube_SH), regarde par exemple_cam."
    if ex["builder"] == "wetness":
        from jerem_toolbox.tools.shading import wetness
        cmds.file(new=True, force=True)  # audit-ok: open_example vérifie modified
        shaders, cam = wetness.build_example()
        if not shaders:
            return False, u"Arnold (mtoa) n'a pas pu être chargé : la scène Wetness en a besoin."
        return True, u"Scène construite : sol_geo et cube_geo mouillés (Averse), ciel + soleil, regarde par exemple_cam."
    if ex["builder"] == "grunge_banc":
        from jerem_grunge import banc
        cmds.file(new=True, force=True)  # audit-ok: open_example vérifie modified
        stations, _bilan, vue = banc.build(ex.get("mode", "couches"))
        return True, u"Banc construit : %d stations sol + cube, une caméra chacune (cam_…), vue : %s." % (
            len(stations), vue)
    if ex["builder"] == "fog_card":
        from jerem_toolbox.tools.lighting import fog_card
        cmds.file(new=True, force=True)  # audit-ok: open_example vérifie modified
        faites = fog_card.build_example()
        return True, u"Scène construite : %d nappes (FOG_CARDS), DECOR, ciel + soleil, regarde par camDemo." % len(faites)
    if ex["builder"] == "fog_volume":
        from jerem_toolbox.tools.lighting import fog_volume
        cmds.file(new=True, force=True)  # audit-ok: open_example vérifie modified
        fog = fog_volume.build_example()
        return True, u"Scène construite : forêt (DECOR), %s, ciel + soleil, regarde par fog_cam." % fog
    if ex["builder"] == "crash_test":
        from jerem_toolbox.tools.pipeline import crash_test
        cmds.file(new=True, force=True)  # audit-ok: open_example vérifie modified
        crash_test.build(new_scene=False)
        return True, u"Scène Crash Test construite."
    return False, u"Cet exemple n'a pas de scène : suis la démarche sur ta propre scène."


# =========================================================================== interface
def show(select=None):
    from jerem_toolbox.core.qt import QtCore, QtWidgets
    from jerem_toolbox import launcher, registry
    from jerem_toolbox.ui import style
    from jerem_toolbox.ui.widgets import ToolDialog, button, label, row, rgba

    LEVEL_COLOR = {u"Simple": style.C["safe"], u"Standard": style.C["info"], u"Complexe": style.C["edit"]}

    class Examples(ToolDialog):
        TOOL_ID = "examples"
        DEFAULT_SIZE = (640, 640)

        def build(self, layout):
            layout.addWidget(label(u"Une scène de démonstration et sa démarche : regarde comment faire, puis "
                                   u"refais-le sur ta scène. Rien n'est imposé à tes fichiers.", "faint"))
            scroll = QtWidgets.QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
            host = QtWidgets.QWidget()
            host.setObjectName("jtbPage")
            v = QtWidgets.QVBoxLayout(host)
            v.setContentsMargins(0, 0, 4, 0)
            v.setSpacing(10)
            for ex in EXAMPLES:
                v.addWidget(self._card(ex))
            v.addStretch(1)
            scroll.setWidget(host)
            layout.addWidget(scroll, 1)
            self.add_more(u"Ouvrir le dossier des exemples", self._open_folder)

        def _card(self, ex):
            col = LEVEL_COLOR.get(ex["level"], style.C["accent"])
            card = QtWidgets.QFrame()
            card.setObjectName("exCard")
            card.setStyleSheet("QFrame#exCard{background:%s;border:1px solid %s;border-left:4px solid %s;"
                               "border-radius:8px;}" % (style.C["card"], style.C["line"], col))
            v = QtWidgets.QVBoxLayout(card)
            v.setContentsMargins(12, 10, 12, 10)
            v.setSpacing(6)
            lvl = label(ex["level"].upper(), None, False)
            lvl.setStyleSheet("color:%s;background:%s;border-radius:8px;padding:1px 8px;font-size:10px;"
                              "font-weight:700;" % (col, rgba(col, 0.15)))
            v.addLayout(row(label(ex["title"], "h2", False), None, lvl))
            v.addWidget(label(ex["why"], "dim"))
            names = [registry.get_tool(t).name for t in ex["tools"] if registry.get_tool(t)]
            v.addWidget(label(u"Outils : " + u", ".join(names), "faint"))
            steps = label(u"".join(u"<p style='margin:2px 0'><b>%d.</b> %s</p>" % (i + 1, s)
                                   for i, s in enumerate(ex["steps"])), "dim")
            steps.setTextFormat(QtCore.Qt.RichText)
            steps.setVisible(False)
            more = button(u"Démarche ▾", None, kind="flat", tip=u"Les étapes, une par une.")
            more.clicked.connect(lambda *_: (steps.setVisible(not steps.isVisible()),
                                             more.setText(u"Démarche ▴" if steps.isVisible() else u"Démarche ▾")))
            btns = [more]
            if ex["file"] or ex["builder"]:
                btns.append(button(u"Ouvrir la scène", lambda e=ex: self._open(e), kind="primary",
                                   tip=u"Ouvre la scène d'exemple (propose d'enregistrer la tienne avant)."))
            first = ex["tools"][0]
            btns.append(button(u"Ouvrir %s" % (registry.get_tool(first).name if registry.get_tool(first) else first),
                               lambda t=first: launcher.run_tool(t), kind="flat"))
            v.addLayout(row(*(btns + [None])))
            v.addWidget(steps)
            return card

        def _open(self, ex):
            cmds = _cmds()
            try:
                dirty = cmds.file(query=True, modified=True)
            except Exception:
                dirty = False
            if dirty:
                box = QtWidgets.QMessageBox(self)
                box.setWindowTitle(TOOL)
                box.setText(u"Ta scène a des changements non enregistrés. Les enregistrer avant d'ouvrir l'exemple ?")
                save = box.addButton(u"Enregistrer", QtWidgets.QMessageBox.AcceptRole)
                box.addButton(u"Ne pas enregistrer", QtWidgets.QMessageBox.DestructiveRole)
                cancel = box.addButton(u"Annuler", QtWidgets.QMessageBox.RejectRole)
                box.exec_()
                if box.clickedButton() is cancel or box.clickedButton() is None:
                    return
                if box.clickedButton() is save:
                    try:
                        cmds.file(save=True)
                    except Exception as e:  # noqa : scène jamais enregistrée -> on n'ouvre rien
                        self.status(u"Enregistrement impossible (%s) : enregistre-la toi-même d'abord." % e, "warn")
                        return
            try:
                ok, msg = open_example(ex["id"], asked=True)
            except Exception as e:  # noqa
                import traceback
                traceback.print_exc()
                self.status(u"Exemple non ouvert : %s (détail dans le Script Editor)." % e, "error")
                return
            self.status(msg + (u"  Suis la « Démarche »." if ok else u""), "ok" if ok else "warn")
            if ok:
                try:
                    launcher.run_tool(ex["tools"][0])
                except Exception:
                    pass

        def _open_folder(self):
            from jerem_toolbox.tools.pipeline import workflow
            if not workflow.open_path(examples_dir()):
                self.status(u"Dossier exemple/ introuvable à côté de la toolbox : copie tout le zip. Les "
                            u"exemples à constructeur marchent quand même.", "warn")

    return Examples.launch()
