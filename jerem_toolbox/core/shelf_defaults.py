# -*- coding: utf-8 -*-
"""
Boutons d'étagère posés à l'installation (v0.18). Pur : lu par l'installeur, Paramètres et dev/check.py.

Choix (voir docs/AMELIORATIONS.md, itération 0.18.0) : l'étagère sert quand la toolbox est FERMÉE.
On y met les portes d'entrée et les 5 outils qu'un artiste d'environnement ouvre tous les jours ; les
gestes d'un clic (Freeze, Pivot bas, Combiner...) restent dans la barre d'épingles de la toolbox,
personnalisable. Chaque outil peut s'ajouter en plus : clic droit sur sa carte > Ajouter à l'étagère.

(libellé du bouton, info-bulle, icône, commande python)
"""
SHELF = "JeremToolbox"

BUTTONS = [
    ("JeremToolbox", u"Ouvrir la Jerem Toolbox", "logo.png", "jerem_toolbox.show()"),
    ("JTB Modeling", u"Jerem Toolbox : Modeling & UV (UV, n-gons, trous, briques)", "shelf_modeling_128.png",
     'jerem_toolbox.show(category="modeling")'),
    ("Assign+", u"Assign+ : mettre un shader sur ces objets, quoi qu'il arrive", "assign_plus.png",
     'jerem_toolbox.run("assign_plus")'),
    ("Sante", u"Santé : ma scène est-elle propre ? (vérification rapide)", "health.png",
     'jerem_toolbox.run("health")'),
    ("Save +1", u"Save +1 : sauver en version suivante (scene_v003 -> v004)", "save_incremental.png",
     'jerem_toolbox.run("save_incremental")'),
    ("Ingest", u"Ingest : importer un asset propre (FBX, OBJ, ABC, USD, zip)", "ingest.png",
     'jerem_toolbox.run("ingest")'),
    ("Brick Wall", u"Brick Wall : ce volume ou ces faces -> mur de briques (Houdini prêt)", "brick_wall.png",
     'jerem_toolbox.run("brick_wall")'),
]
